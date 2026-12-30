#!/usr/bin/env python3
"""Hold each reference to a step of a playbook to that playbook (SCHEMA.md, C-16).

    python3 tools/lint/playbook_steps.py    # check, and print how many references there are

A number alone goes stale without a sign, because the step that has it now may be about something
else. So a reference quotes the title of the step, and the first words of an item:

    the `low-delta-t` playbook, Step 2 "Remote fix", item 4 "Check CHW differential pressure reset"

It reads every Markdown file under `faults/`, `routines/` and `playbooks/`, and compares the number and
title of the step and the number and first words of the item. A number stands once in a step, so a
playbook with two items of one number in a step, or with a number left out, is refused. The other forms of a reference that it
knows are refused, and with them some prose that only looks like one; SCHEMA.md lists both.

A section of a playbook that is no step is cited by its title, right after the playbook and a comma.

The text of `vectors.json` is part of what a receipt is about, so it keeps the short forms it has, such
as "playbook step 2.1". VECTOR_WORDS holds the title and the words that such a number has to lead to.

These pass unseen:

- a change of the rest of an item, or of the items of a step that is cited whole;
- a pointer without a number or the word "step", such as "branch E" or "the playbook's remote fix", a
  number in parentheses, "step (2.3)", and "its second entry" with no reference before it in the
  paragraph;
- "original step 3" and "§2.6.3 step 3", which are counted as steps of another document;
- the title of a section in another place than right after its playbook;
- in `vectors.json`, "steps" before a number without a playbook in its sentence, and a pointer without a
  number, such as "the playbook's multi-story warning".
"""

import json
import re
import sys
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

RULE_IDS = r"[A-Z]+-\d{4}(?:(?:, |/)(?:[A-Z]+-)?\d{4})*"
ITEM = r'item\s+(\d+(?:\.\d+)*)\s+"([^"]+)"'
REFERENCE = re.compile(rf'\bStep\s+(\d+[A-Z]?)\s+"([^"]+)"((?:(?:,|,?\s+and)\s+{ITEM})*)')
# White space inside a paragraph: a blank line or a bullet on the next line ends it.
SPACE = r"(?:[^\S\n]|\n(?![ \t]*(?:\n|[-*+][ \t])))"
# A step of a document that is not a playbook of this library, such as "§2.6.3 step 3".
OTHER_DOCUMENT = re.compile(
    rf"(?:§\d+(?:\.\d+)*|\boriginal){SPACE}+step{SPACE}+\d+(?:\.\d+)*", re.IGNORECASE
)
PLAYBOOK_LINK = re.compile(r"\[[^\[\]]*\]\([^)\s]*playbooks/([\w-]+)\.md[^)\s]*\)")
# From one playbook to another, and the playbook that the text stands in.
SIBLING_LINK = re.compile(r"\[[^\[\]]*\]\((?:\./)?([\w-]+)\.md[^)\s]*\)")
THIS_PLAYBOOK = re.compile(r"\bthis\s+(?:playbook|guide)\b")
PLAYBOOK_PATH = re.compile(r"`?(?:\.\./)*playbooks/([\w-]+)\.md`?")
MARKER = re.compile(r"[ \t]*(?:[-*+]|(\d+)[.)])[ \t]+(?=\S)")
HEADING_OR_ROW = re.compile(r"[ \t]*(?:#{1,6}[ \t]|\|.*\|[ \t]*$)")
# A fence, a rule, or the line under a heading: no paragraph goes on after it, nor after a heading.
FENCE_OR_RULE = re.compile(r"[ \t]*(?:```|~~~|(?:-{3,}|={3,})[ \t]*$)")
QUOTE = re.compile(r"[ \t]*>[ \t>]*")
FRONT_MATTER = re.compile(r"---\n.*?^---$", re.DOTALL | re.MULTILINE)
KEY = re.compile(r"[a-z_]+:")
HEADING = re.compile(r" {0,3}(#{1,6})[ \t]+(.*)")
STEP_HEADING = re.compile(r"^ {0,3}#{1,2}[ \t]+Step \d+ — ", re.MULTILINE)
# Three backticks with another one behind them in the line are code inside a sentence.
CODE_FENCE = re.compile(r"[ \t]*(`{3,}(?!.*`)|~{3,})")
# The next sentence begins with anything but a small letter, and no abbreviation ends one.
SENTENCE_END = re.compile(
    r"(?<!\b[Ee]\.g)(?<!\b[Ii]\.e)(?<!\bvs)(?<!\bcf)[.!?][)\]\"”*_]*(?=\s+[^a-z\s]|\s*$)"
)

GAP = rf"(?:{SPACE}|&nbsp;|[#*_-])"
# A number with its unit is a measurement: "a trim step -12 Pa".
MEASUREMENT = (
    rf"\d+(?:\.\d+)?(?:{SPACE}?[–-]{SPACE}?\d+(?:\.\d+)?)?(?:{SPACE}|&nbsp;)?"
    r"(?-i:°[CF]|K|%|k?Pa|psi|in\. ?w\.[gc]\.|k?W|s|min|h|L/s|m³/s|cfm|gpm|Hz|rpm)(?![\w-])"
)
NUMBER = r"(?:one|two|three|four|five|six|seven|eight|nine|ten)"
ORDINAL = r"(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last|next)"
# What joins a second number to a first: "2.1 and 2.9", "2.1-9".
JOINED = r"(?:\s*(?:[,;&+/~…–—-]|\b(?:and|or|to|through|until)\b))+\s*"
SECOND_NUMBER = re.compile(rf"{JOINED}(?!{MEASUREMENT})\d+(?:\.\d+)*[A-Z]?", re.IGNORECASE)
# A pointer to a step or an item in words. Only after a reference is it sure to mean a playbook.
IN_WORDS = re.compile(
    rf"\bentr(?:y|ies)\s+(?:(?:no\b\.?|number)\s*)?\d"
    rf"|\bentr(?:y|ies)\s+(?:(?:no\.|number)\s+)?{NUMBER}\b"
    rf"|\b{ORDINAL}\s+(?:(?:\d+|{NUMBER})\s+)?(?:steps?|items?|entry|entries)\b",
    re.IGNORECASE,
)

# The references in `vectors.json`: "playbook step 2.1", and "playbook Step 3, COP item 1" for entry 1
# below the item of Step 3 whose words in bold begin with "COP".
# A second number behind it, or a letter in parentheses, makes it another form.
IN_VECTORS = re.compile(
    r"\bplaybook [Ss]tep (\d+[A-Z]?)(?:\.(\d+(?:\.\d+)*)|, (\w+) item (\d+))(?![\w.]*\w)"
    rf"(?!{JOINED}\d|\s*\(\w\))"
)
# What else in a sentence of `vectors.json` is a number of a step or an item. "The command steps 20% up" is
# none, so "steps" counts only after a playbook.
OTHER_IN_VECTORS = re.compile(
    rf"\b(?:step|items?)[\s#*_-]*(?:(?:no\b\.?|number)\s*)?(?!{MEASUREMENT})\d"
    rf"|\b(?:step|items?)\s+(?:(?:no\.|number)\s+)?{NUMBER}\b"
    r"|\bentr(?:y|ies)\s+(?:(?:no\b\.?|number)\s*)?\d"
    r"|\b(?:playbook|guide)\b[^.!?]*?\b(?:steps?|items?|entry|entries)\b"
    r"|\b(?:steps?|items?|entry|entries)\s+(?:of|in)\s+(?:[\w-]+\s+){0,3}(?:playbook|guide)\b",
    re.IGNORECASE,
)
# The title of the step and the first words of the item that each of them means.
VECTOR_WORDS = {
    "faults/hp/HP-0001/vectors.json": {
        "playbook Step 3, COP item 1": ("On-site service", "Check refrigerant charge"),
    },
    "faults/hp/HP-0005/vectors.json": {
        "playbook Step 3, COP item 2": ("On-site service", "Check for refrigerant overcharge"),
    },
    "faults/vav/VAV-0001/vectors.json": {
        "playbook step 2.1": ("Remote fix", "Reduce the minimum airflow setpoint"),
    },
}
CARD_PLAYBOOKS = re.compile(r"^playbooks: *\[(.*)\]", re.MULTILINE)


def first_group(match: re.Match) -> str:
    """What the one group of a pattern with alternatives has found."""
    return next(filter(None, match.groups()))


def plain(text: str) -> str:
    """The words of a piece of Markdown, without emphasis, link targets and line breaks."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return " ".join(re.sub(r"[*`]", "", text).split())


def without_quotes(text: str) -> str:
    """The text with spaces for the marks of a block quote, except on the line where it begins."""
    lines, quoted = [], False
    for line in text.splitlines(keepends=True):
        mark = QUOTE.match(line)
        lines.append(line.replace(">", " ", mark[0].count(">")) if mark and quoted else line)
        quoted = mark is not None
    return "".join(lines)


def block_starts(text: str) -> list[int]:
    """Where a paragraph, list entry, heading, table row, quote or key of the front matter begins.

    As in Markdown, a line that begins with a number other than 1 goes on with its paragraph, unless
    the paragraph is an entry of a list, or in a quote, and the line stands further left than its text.
    """
    front = FRONT_MATTER.match(text)
    starts, position = [0], 0
    column, is_open = 0, False  # where the text of the entry or quote begins; whether a paragraph goes on
    for line in text.splitlines(keepends=True):
        quote = QUOTE.match(line)
        if quote:
            line = line.replace(">", " ", quote[0].count(">"))
            is_open, column = False, quote[0].index(">") + 1
        indent = len(line) - len(line.lstrip(" \t"))
        marker = MARKER.match(line)
        if marker and marker[1] not in (None, "1") and is_open and indent >= column:
            marker = None
        if not line.strip():
            is_open, begins = False, True
        elif marker:
            column, is_open, begins = marker.end(), True, True
        else:
            if not is_open and indent < column:
                column = 0
            is_open = not (HEADING_OR_ROW.match(line) or FENCE_OR_RULE.match(line))
            begins = bool(
                quote
                or HEADING_OR_ROW.match(line)
                or (front and position < front.end() and KEY.match(line))
            )
        if begins:
            starts.append(position)
        position += len(line)
    return sorted(set(starts))


def topic(title: str) -> str:
    """A title without the rule ids at its end: they come and go while the step stays the same."""
    return re.sub(rf"\s*(?:—\s*{RULE_IDS}|\({RULE_IDS}\))$", "", plain(title).rstrip(":. "))


@dataclass
class Item:
    number: str
    text: str

    def begins(self, words: str) -> bool:
        return re.match(re.escape(words) + r"(?!\w)", plain(self.text)) is not None

    def lead(self) -> str | None:
        """The words in bold with which some items begin."""
        bold = re.match(r"\*\*(.+?)\*\*", self.text)
        return topic(bold[1]) if bold else None


@dataclass
class Step:
    title: str
    items: list[Item] = field(default_factory=list)


@dataclass
class Playbook:
    """The steps by label: "2" for `## Step 2 — …`, "2D" for `### D. …` below it. The sections are the
    titles of the other headings of that rank."""

    steps: dict[str, Step] = field(default_factory=dict)
    sections: set[str] = field(default_factory=set)

    def misnumbered(self) -> list[str]:
        """The items whose number stands twice in their step, or does not follow the one before it.

        A page numbers a list on from its first entry, whatever the numbers of the others are.
        """
        problems = []
        for label, step in self.steps.items():
            repeated = {n: c for n, c in Counter(item.number for item in step.items).items() if c > 1}
            problems += [
                f"Step {label} has {count} items {number}: a number stands once in a step"
                for number, count in repeated.items()
            ]
            last = Counter()  # the last number of each list, by the numbers around it
            for item in step.items if not repeated else ():
                list_, _, number = item.number.rpartition(".")
                if int(number) != last[list_] + 1:
                    due = item.number.removesuffix(number) + str(last[list_] + 1)
                    problems.append(f"Step {label} has item {item.number} where item {due} is due")
                last[list_] = int(number)
        return problems


def read_playbook(text: str) -> Playbook:
    """The steps and sections of a playbook, with what Markdown makes a heading or an entry of a list.

    An entry has the numbers of the entries around it before its own: "2.1". One below a bullet has no
    number that a text could cite, so it is no item. Code and quotes hold no heading and no item.
    """
    playbook = Playbook()
    label, step, item = "", None, None
    around: list[tuple[int, str | None]] = []  # the entries that are open: where their text begins, number
    is_open, fence = False, ""  # whether a paragraph goes on; the marks that began the code

    def leave(indent: int) -> None:
        while around and around[-1][0] > indent:
            around.pop()

    for line in text.expandtabs(4).splitlines():
        indent = len(line) - len(line.lstrip())
        # Four columns inside the entry it stands in, a line is code, or goes on with a paragraph.
        far_in = indent >= 4 + max((column for column, _ in around if column <= indent), default=0)
        if fence:
            if line.strip().startswith(fence) and not line.strip().strip(fence[0]):
                fence = ""
        elif far_in and line.strip() and not is_open:
            leave(indent)
            item = None
        elif mark := CODE_FENCE.match(line):
            fence, item, is_open = mark[1], None, False
        elif heading := HEADING.match(line):
            item, is_open = None, False
            around.clear()
            if len(heading[1]) <= 2:
                numbered = re.fullmatch(r"Step (\d+) — (.+)", heading[2])
                label, title = numbered.groups() if numbered else ("", "")
                name = label
                if not numbered:
                    playbook.sections.add(topic(heading[2]))
            else:
                lettered = re.fullmatch(r"([A-Z])\. (.+)", heading[2]) if label else None
                if not lettered:
                    continue  # a heading without a letter only groups the items of its step
                name, title = label + lettered[1], lettered[2]
            step = Step(topic(title)) if name else None
            if name in playbook.steps:
                raise ValueError(f"has two steps {name}")
            if step:
                playbook.steps[name] = step
        elif not line.strip() or QUOTE.match(line):
            item, is_open = None, False
        elif (marker := MARKER.match(line)) and not (
            # As in block_starts: this number only begins the next line of a paragraph.
            far_in
            or marker[1] not in (None, "1") and is_open and indent >= (around[-1][0] if around else 0)
        ):
            leave(indent)
            item, is_open = None, True
            numbers = [number for _, number in around] + [marker[1]]
            around.append((marker.end(), marker[1]))
            if step and None not in numbers:
                item = Item(".".join(numbers), line[marker.end() :])
                step.items.append(item)
        else:
            if not is_open:
                leave(indent)
            is_open = True
            if item:
                item.text += " " + line.strip()
    return playbook


def item_problem(step: Step, number: str, words: str) -> str | None:
    """Why the item of this number is not the one that begins with these words, or None."""
    found = [item for item in step.items if item.begins(words)]
    if [item.number for item in found] == [number]:
        if len(words.split()) < 3 and words != found[0].lead():
            return f'quotes only "{words}": quote three words or more, or all of the words in bold'
        return None
    if len(found) > 1:
        return f'"{words}" begins more than one item: quote more words'
    if found:
        return f'"{words}" is item {found[0].number} now'
    held = [" ".join(plain(item.text).split()[:8]) for item in step.items if item.number == number]
    return f'no item begins with "{words}"; item {number} is ' + (
        " or ".join(f'"{words} …"' for words in held) or "missing"
    )


def step_problem(steps: dict[str, Step], label: str, title: str) -> str | None:
    step = steps.get(label)
    if step and step.title == title:
        return None
    moved = [other for other, there in steps.items() if there.title == title]
    return (
        (f'its title is "{step.title}", not "{title}"' if step else "the playbook has no such step")
        + (f'; "{title}" is Step {moved[0]} now' if moved else "")
    )


def section_problem(playbook: Playbook, title: str) -> str | None:
    if title in playbook.sections:
        return None
    for label, step in playbook.steps.items():
        if step.title == title:
            return f'"{title}" is Step {label}: cite it as a step'
    return f'the playbook has no section "{title}"'


@dataclass
class Counts:
    files: int = 0
    steps: int = 0
    items: int = 0
    sections: int = 0
    other_documents: int = 0

    def __str__(self) -> str:
        return (
            f"{self.steps} references checked in {self.files} files, with {self.items} items;"
            f" section titles checked: {self.sections};"
            f" {self.other_documents} steps of other documents not checked"
        )


@dataclass
class Result:
    failures: list[str] = field(default_factory=list)
    cards: Counts = field(default_factory=Counts)
    inside: Counts = field(default_factory=Counts)
    vectors: Counts = field(default_factory=Counts)

    def summary(self) -> str:
        return (
            f"playbook steps: {self.cards}\n"
            f"playbook steps, inside the playbooks: {self.inside}\n"
            f"playbook steps, vectors.json: {self.vectors.steps} references checked in"
            f" {self.vectors.files} files, with {self.vectors.items} items"
        )


def check_text(
    text: str,
    where: str,
    playbooks: dict[str, Playbook],
    failures: list[str],
    counts: Counts,
    own: str | None = None,
) -> None:
    """Check the references of one Markdown text. `own` is the playbook that the text itself is."""
    known = "|".join(map(re.escape, sorted(playbooks))) or "(?!)"
    # `@slug@` stands for a playbook that the text names by its link or path.
    name = rf"(?:@([\w-]+)@|`({known})`|(?<![\w-])({known})(?={SPACE}+playbook))"
    before, after = re.compile(name), re.compile(rf",?\s+(?:of|in|from)\s+(?:the\s+)?{name}")
    # Not "after": "in line with the `x` playbook" does not say that the step is in it.
    almost = re.compile(rf",?\s+((?:of|in|from)\s+(?:[\w-]+\s+){{1,4}}?){name}")
    # A name right before a reference belongs to that one.
    next_one = re.compile(r"(?:\s+playbook)?(?:['’]s)?[,:]?\s+\(?(?=\0)")
    section = re.compile(rf'{name}(?:{SPACE}+playbook)?,{SPACE}+"([^"]+)"')
    called = rf"(?:\bplaybook|\bguide|{name})"
    unknown_form = re.compile(
        rf"\b(?:steps?|items?){GAP}+(?:(?:no\b\.?|number){GAP}*\d|(?!{MEASUREMENT})\d)"
        rf"|\b(?:steps?|items?){SPACE}+(?:(?:no\.|number){SPACE}+)?{NUMBER}\b"
        rf"|\b\d+(?:st|nd|rd|th){SPACE}+(?:steps?|items?|entry|entries)\b"
        rf"|{name}(?:{SPACE}+playbook)?,?{SPACE}+(?!{MEASUREMENT})\d+\.\d"
        rf"|{called}(?:['’]s)?{SPACE}+(?:[\w-]+{SPACE}+){{0,3}}steps?\b"
        rf"|\bsteps?{SPACE}+(?:of|in){SPACE}+(?:(?:the|its|that|this){SPACE}+)?(?:[\w-]+{SPACE}+)?{called}",
        re.IGNORECASE,
    )

    # Line breaks stay where they are, so that a position gives the line.
    def slug(match: re.Match) -> str:
        return f"@{match[1]}@" + "\n" * match[0].count("\n")

    text = text.replace('\\"', '"')
    for link in (PLAYBOOK_LINK, SIBLING_LINK) if own else (PLAYBOOK_LINK,):
        for match in link.finditer(text):
            words = match[0][: match[0].index("](")]
            if form := REFERENCE.search(words) or unknown_form.search(words):
                line = text.count("\n", 0, match.start()) + 1
                failures.append(
                    f'{where}:{line}: "{" ".join(form[0].split())}" is the text of a link:'
                    " write the reference beside the link (C-16)"
                )
    text = PLAYBOOK_PATH.sub(slug, PLAYBOOK_LINK.sub(slug, text))
    if own:
        text = STEP_HEADING.sub(lambda match: " " * len(match[0]), text)
        text = SIBLING_LINK.sub(slug, text)
        text = THIS_PLAYBOOK.sub(lambda match: f"@{own}@" + "\n" * match[0].count("\n"), text)
    text = without_quotes(text)
    starts = block_starts(text)

    def report(position: int, what: str) -> None:
        line = text.count("\n", 0, position) + 1
        failures.append(f"{where}:{line}: {what} (C-16)")

    def report_form(match: re.Match, offset: int = 0) -> None:
        form = " ".join(match[0].replace("@", "").split())
        report(
            offset + match.start(),
            f'"{form}" is no reference that can be checked: write Step <number> "<title>",'
            ' item <number> "<its first words>"',
        )

    def quoted(words: str) -> str:
        return plain(re.sub(r"@([\w-]+)@", r"\1", words))

    def blank(match: re.Match) -> str:
        return re.sub(r"[^\n]", "\0", match[0])

    def playbook_of(match: re.Match, block: str, others: str, cited: str) -> tuple[str, str | None]:
        """The playbook that a reference belongs to, or why that is not sure."""
        if named := after.match(block, match.end()):
            return first_group(named), None
        # Then it belongs to the last one before it, unless its sentence goes on to another.
        earlier = [None, *before.finditer(others, 0, match.start())][-1]
        between = almost.match(others, match.end())
        apart = between and (
            f'{cited}: "{" ".join(between[1].split())}" stands between it and its playbook:'
            ' write "of" or "of the" and then the playbook'
        )
        stop = SENTENCE_END.search(others, match.end())
        sentence_end = stop.start() if stop else len(others)
        playbook = first_group(earlier) if earlier else own
        if not playbook:
            return "", apart or f"{cited}: the paragraph does not name its playbook"
        later = {
            first_group(name)
            for name in before.finditer(others, match.end(), sentence_end)
            if not next_one.match(others, name.end())
        } - {playbook}
        if later:
            return "", (
                apart
                or f"{cited}: it may belong to {' or '.join([playbook, *sorted(later)])}:"
                ' name its playbook right after it, with "of"'
            )
        if own and playbook != own:
            # Here a reference alone means this playbook, so another one stands right before it.
            right_before = next_one.match(others, earlier.end())
            if not right_before or right_before.end() != match.start():
                return "", (
                    f"{cited}: it may belong to {own} or {playbook}:"
                    ' name its playbook right after it, with "of" ("of this playbook")'
                )
        if own:
            # "this playbook" earlier in the paragraph does not say that this reference is in it. A link
            # right before the reference does, unless the sentence goes on to another playbook.
            words = others[0 if playbook == own else match.end() : sentence_end]
            words = re.sub(rf"{name}\s+(?i:playbook|guide)", blank, words)
            if re.search(r"\b(?:playbook|guide)s?\b", words, re.IGNORECASE):
                return "", (
                    f"{cited}: its paragraph names a playbook in words:"
                    " link that playbook, or write \"of this playbook\" after the reference"
                )
        return playbook, None

    references = 0
    rest = ""  # the text without what is a reference or a step of another document
    for start, end in zip(starts, [*starts[1:], len(text)]):
        block = text[start:end]
        others = REFERENCE.sub(blank, block)
        rest += others
        found = list(REFERENCE.finditer(block))
        references += len(found)
        for match in found:
            label, title = match[1], quoted(match[2])
            cited = f'Step {label} "{title}"'
            if second := SECOND_NUMBER.match(block, match.end()):
                form = " ".join(second[0].split())
                report(
                    start + match.start(),
                    f'{cited}: "{form}" after it has no "Step" or "item" and no words of its own',
                )
            items = [(n, quoted(w)) for n, w in re.findall(ITEM, match[3])]
            counts.items += len(items)
            playbook, problem = playbook_of(match, block, others, cited)
            if problem:
                report(start + match.start(), problem)
                continue
            if playbook not in playbooks:
                report(start + match.start(), f"{cited}: there is no playbook {playbook}")
                continue
            steps = playbooks[playbook].steps
            if problem := step_problem(steps, label, title):
                report(start + match.start(), f"{cited} of {playbook}: {problem}")
                continue
            for number, words in items:
                if problem := item_problem(steps[label], number, words):
                    report(start + match.start(), f"{cited}, item {number} of {playbook}: {problem}")
        if found:
            for match in IN_WORDS.finditer(others, found[0].end()):
                report_form(match, start)
        for match in section.finditer(others):
            counts.sections += 1
            *names, title = match.groups()
            playbook = next(filter(None, names))
            if playbook not in playbooks:
                report(start + match.start(), f'"{quoted(title)}": there is no playbook {playbook}')
            elif problem := section_problem(playbooks[playbook], quoted(title)):
                report(start + match.start(), f"{playbook}: {problem}")

    # A number at the start of a line may look like a list entry, so this reads across the blocks.
    counts.other_documents += len(OTHER_DOCUMENT.findall(rest))
    for match in unknown_form.finditer(OTHER_DOCUMENT.sub(blank, rest)):
        report_form(match)
    counts.steps += references
    counts.files += bool(references)


def strings(value: object) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict | list):
        for part in value.values() if isinstance(value, dict) else value:
            yield from strings(part)


def check_vectors(
    path: Path, where: str, playbooks: dict[str, Playbook], failures: list[str], counts: Counts
) -> None:
    """Check the references in the texts of a `vectors.json` against VECTOR_WORDS.

    They name no playbook, so they mean the one that the card beside the file binds.
    """

    def report(what: str) -> None:
        failures.append(f"{where}: {what} (C-16)")

    try:
        texts = list(strings(json.loads(path.read_text(encoding="utf-8"))))
    except ValueError as error:
        report(f"its texts cannot be read: {error}")
        return
    words = VECTOR_WORDS.get(where, {})
    card = path.with_name("card.md")
    bound = CARD_PLAYBOOKS.search(card.read_text(encoding="utf-8")) if card.is_file() else None
    names = [name.strip() for name in bound[1].split(",") if name.strip()] if bound else []
    met = set()
    for text in texts:
        text = " ".join(text.split())
        for match in OTHER_IN_VECTORS.finditer(IN_VECTORS.sub("", text)):
            report(f'"{match[0]}" is no reference that can be checked: write it as "playbook step 2.1"')
        for match in IN_VECTORS.finditer(text):
            cited, label = match[0], match[1]
            met.add(cited)
            counts.steps += 1
            counts.items += 1
            if cited not in words:
                report(f'"{cited}": enter the title of the step and the words of the item in VECTOR_WORDS')
                continue
            if len(names) != 1 or names[0] not in playbooks:
                report(f'"{cited}": the card has to bind the one playbook that is meant')
                continue
            title, first_words = words[cited]
            steps = playbooks[names[0]].steps
            problem = step_problem(steps, label, title)
            if not problem:
                number = match[2]
                if match[3]:
                    groups = [
                        item.number
                        for item in steps[label].items
                        if re.match(rf"{re.escape(match[3])}\b", item.lead() or "")
                    ]
                    number = f"{groups[0]}.{match[4]}" if len(groups) == 1 else None
                    if not number:
                        problem = f'{len(groups)} items have words in bold that begin with "{match[3]}"'
                problem = problem or item_problem(steps[label], number, first_words)
            if problem:
                report(f'"{cited}" of {names[0]}: {problem}')
    for cited in words.keys() - met:
        report(f'VECTOR_WORDS has "{cited}", which the file does not say')
    counts.files += bool(met)


def check(repo: Path) -> Result:
    result = Result()
    playbooks = {}
    # The table is about this library, and not about a small tree that a test makes.
    for where in VECTOR_WORDS if repo.resolve() == REPO else ():
        if not (repo / where).is_file():
            result.failures.append(f"{where}: VECTOR_WORDS has the file, which is not there (C-16)")
    for path in sorted((repo / "playbooks").glob("*.md")):
        try:
            playbooks[path.stem] = playbook = read_playbook(path.read_text(encoding="utf-8"))
            problems = playbook.misnumbered()
        except ValueError as error:
            playbooks[path.stem] = Playbook()
            problems = [str(error)]
        result.failures += [f"playbooks/{path.name}: {problem} (C-16)" for problem in problems]
    for directory in ("faults", "routines", "playbooks"):
        inside = directory == "playbooks"
        for path in sorted((repo / directory).rglob("*.md")):
            check_text(
                path.read_text(encoding="utf-8"),
                path.relative_to(repo).as_posix(),
                playbooks,
                result.failures,
                result.inside if inside else result.cards,
                own=path.stem if inside else None,
            )
        for path in sorted((repo / directory).rglob("vectors.json")):
            where = path.relative_to(repo).as_posix()
            check_vectors(path, where, playbooks, result.failures, result.vectors)
    return result


if __name__ == "__main__":
    outcome = check(REPO)
    print("\n".join([*outcome.failures, outcome.summary()]))
    sys.exit(bool(outcome.failures))

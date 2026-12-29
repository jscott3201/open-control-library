#!/usr/bin/env python3
"""Hold each reference to a step of a playbook to that playbook (SCHEMA.md, C-16).

    python3 tools/lint/playbook_steps.py    # check, and print how many references there are

A number alone goes stale without a sign, because the step that has it now may be about something
else. So a reference quotes the title of the step, and the first words of an item:

    the `low-delta-t` playbook, Step 2 "Remote fix", item 4 "Check CHW differential pressure reset"

It reads every Markdown file under `faults/` and `routines/`, and compares the number and title of the
step and the number and first words of the item. The other forms of a reference that it knows are
refused, and with them some prose that only looks like one; SCHEMA.md lists both. These pass unseen:

- a change of the rest of an item, or of the items of a step that is cited whole;
- an item that moved to the same number in another list of its step;
- a pointer without a number or the word "step", such as "branch E" or "the playbook's remote fix", a
  number in parentheses, "step (2.3)", and "its second entry" with no reference before it in the
  paragraph;
- "original step 3" and "§2.6.3 step 3", which are counted as steps of another document;
- the title of a section that is no step, references inside the playbooks, and `vectors.json`.
"""

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

RULE_IDS = r"[A-Z]+-\d{4}(?:(?:, |/)(?:[A-Z]+-)?\d{4})*"
ITEM = r'item\s+(\d+(?:\.\d+)?)\s+"([^"]+)"'
REFERENCE = re.compile(rf'\bStep\s+(\d+[A-Z]?)\s+"([^"]+)"((?:(?:,|,?\s+and)\s+{ITEM})*)')
# White space inside a paragraph: a blank line or a bullet on the next line ends it.
SPACE = r"(?:[^\S\n]|\n(?![ \t]*(?:\n|[-*+][ \t])))"
# A step of a document that is not a playbook of this library, such as "§2.6.3 step 3".
OTHER_DOCUMENT = re.compile(
    rf"(?:§\d+(?:\.\d+)*|\boriginal){SPACE}+step{SPACE}+\d+(?:\.\d+)*", re.IGNORECASE
)
PLAYBOOK_LINK = re.compile(r"\[[^\[\]]*\]\([^)\s]*playbooks/([\w-]+)\.md[^)\s]*\)")
PLAYBOOK_PATH = re.compile(r"`?(?:\.\./)*playbooks/([\w-]+)\.md`?")
MARKER = re.compile(r"[ \t]*(?:[-*+]|(\d+)[.)])[ \t]+(?=\S)")
HEADING_OR_ROW = re.compile(r"[ \t]*(?:#{1,6}[ \t]|\|.*\|[ \t]*$)")
# A fence, a rule, or the line under a heading: no paragraph goes on after it, nor after a heading.
FENCE_OR_RULE = re.compile(r"[ \t]*(?:```|~~~|(?:-{3,}|={3,})[ \t]*$)")
QUOTE = re.compile(r"[ \t]*>[ \t>]*")
FRONT_MATTER = re.compile(r"---\n.*?^---$", re.DOTALL | re.MULTILINE)
KEY = re.compile(r"[a-z_]+:")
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
# A pointer to a step or an item in words. Only after a reference is it sure to mean a playbook.
IN_WORDS = re.compile(
    rf"\bentr(?:y|ies)\s+(?:(?:no\b\.?|number)\s*)?\d"
    rf"|\bentr(?:y|ies)\s+(?:(?:no\.|number)\s+)?{NUMBER}\b"
    rf"|\b{ORDINAL}\s+(?:(?:\d+|{NUMBER})\s+)?(?:steps?|items?|entry|entries)\b",
    re.IGNORECASE,
)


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


def read_steps(text: str) -> dict[str, Step]:
    """The steps of a playbook by label: "2" for `## Step 2 — …`, "2D" for `### D. …` below it."""
    steps: dict[str, Step] = {}
    label, step, item, outer = "", None, None, ""
    for line in text.splitlines():
        if heading := re.match(r"(#+)\s+(.*)", line):
            item = None
            if len(heading[1]) <= 2:
                numbered = re.fullmatch(r"Step (\d+) — (.+)", heading[2])
                label, title = numbered.groups() if numbered else ("", "")
                name = label
            else:
                lettered = re.fullmatch(r"([A-Z])\. (.+)", heading[2]) if label else None
                if not lettered:
                    continue  # a heading without a letter only groups the items of its step
                name, title = label + lettered[1], lettered[2]
            step = Step(topic(title)) if name else None
            if name in steps:
                raise ValueError(f"has two steps {name}")
            if step:
                steps[name] = step
        elif step and (entry := re.match(r"(\s*)(\d+)\.\s+(.*)", line)):
            if not entry[1]:
                outer = entry[2]
            number = f"{outer}.{entry[2]}" if entry[1] else outer
            item = Item(number, entry[3])
            step.items.append(item)
        elif not line.strip() or re.match(r"\s*[-*+] ", line):
            item = None
        elif item:
            item.text += " " + line.strip()
    return steps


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


@dataclass
class Result:
    failures: list[str] = field(default_factory=list)
    files: int = 0
    steps: int = 0
    items: int = 0
    other_documents: int = 0

    def summary(self) -> str:
        return (
            f"playbook steps: {self.steps} references checked in {self.files} files, with"
            f" {self.items} items; {self.other_documents} steps of other documents not checked"
        )


def check_text(text: str, where: str, playbooks: dict[str, dict[str, Step]], result: Result) -> None:
    known = "|".join(map(re.escape, sorted(playbooks))) or "(?!)"
    # `@slug@` stands for a playbook that the text names by its link or path.
    name = rf"(?:@([\w-]+)@|`({known})`|(?<![\w-])({known})(?={SPACE}+playbook))"
    before, after = re.compile(name), re.compile(rf",?\s+(?:of|in|from)\s+(?:the\s+)?{name}")
    # Not "after": "in line with the `x` playbook" does not say that the step is in it.
    almost = re.compile(rf",?\s+((?:of|in|from)\s+(?:[\w-]+\s+){{1,4}}?){name}")
    # A name right before a reference belongs to that one.
    next_one = re.compile(r"(?:\s+playbook)?(?:['’]s)?[,:]?\s+\(?(?=\0)")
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

    text = PLAYBOOK_PATH.sub(slug, PLAYBOOK_LINK.sub(slug, text.replace('\\"', '"')))
    text = without_quotes(text)
    starts = block_starts(text)

    def report(position: int, what: str) -> None:
        line = text.count("\n", 0, position) + 1
        result.failures.append(f"{where}:{line}: {what} (C-16)")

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
            items = [(n, quoted(w)) for n, w in re.findall(ITEM, match[3])]
            result.items += len(items)
            named = after.match(block, match.end())
            if not named:
                # Then it belongs to the last one before it, unless its sentence goes on to another.
                earlier = [None, *before.finditer(others, 0, match.start())]
                named = earlier[-1]
                between = almost.match(others, match.end())
                apart = between and (
                    f'{cited}: "{" ".join(between[1].split())}" stands between it and its playbook:'
                    ' write "of" or "of the" and then the playbook'
                )
                if not named and apart:
                    report(start + match.start(), apart)
                    continue
                if not named:
                    report(start + match.start(), f"{cited}: the paragraph does not name its playbook")
                    continue
                stop = SENTENCE_END.search(others, match.end())
                playbook = next(filter(None, named.groups()))
                later = {
                    next(filter(None, name.groups()))
                    for name in before.finditer(others, match.end(), stop.start() if stop else end)
                    if not next_one.match(others, name.end())
                } - {playbook}
                if later:
                    report(
                        start + match.start(),
                        apart
                        or f"{cited}: it may belong to {' or '.join([playbook, *sorted(later)])}:"
                        ' name its playbook right after it, with "of"',
                    )
                    continue
            playbook = next(filter(None, named.groups()))
            if playbook not in playbooks:
                report(start + match.start(), f"{cited}: there is no playbook {playbook}")
                continue
            steps = playbooks[playbook]
            if problem := step_problem(steps, label, title):
                report(start + match.start(), f"{cited} of {playbook}: {problem}")
                continue
            for number, words in items:
                if problem := item_problem(steps[label], number, words):
                    report(start + match.start(), f"{cited}, item {number} of {playbook}: {problem}")
        if found:
            for match in IN_WORDS.finditer(others, found[0].end()):
                report_form(match, start)

    # A number at the start of a line may look like a list entry, so this reads across the blocks.
    result.other_documents += len(OTHER_DOCUMENT.findall(rest))
    for match in unknown_form.finditer(OTHER_DOCUMENT.sub(blank, rest)):
        report_form(match)
    result.steps += references
    result.files += bool(references)


def check(repo: Path) -> Result:
    result = Result()
    playbooks = {}
    for path in sorted((repo / "playbooks").glob("*.md")):
        try:
            playbooks[path.stem] = read_steps(path.read_text(encoding="utf-8"))
        except ValueError as error:
            playbooks[path.stem] = {}
            result.failures.append(f"playbooks/{path.name}: {error} (C-16)")
    for directory in ("faults", "routines"):
        for path in sorted((repo / directory).rglob("*.md")):
            where = path.relative_to(repo).as_posix()
            check_text(path.read_text(encoding="utf-8"), where, playbooks, result)
    return result


if __name__ == "__main__":
    outcome = check(REPO)
    print("\n".join([*outcome.failures, outcome.summary()]))
    sys.exit(bool(outcome.failures))

#!/usr/bin/env python3
"""Hold each reference to a step of a playbook to that playbook (SCHEMA.md, C-16).

    python3 tools/lint/playbook_steps.py    # check, and print how many references there are

A number alone goes stale without a sign, because the step that has it now may be about something
else. So a reference quotes the title of the step, and the first words of an item:

    the `low-delta-t` playbook, Step 2 "Remote fix", item 4 "Check CHW differential pressure reset"

It reads every Markdown file under `faults/` and `routines/`. Text that looks like a reference and
has another form is refused, so that nothing is passed over.
"""

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

RULE_IDS = r"[A-Z]+-\d{4}(?:(?:, |/)(?:[A-Z]+-)?\d{4})*"
ITEM = r'item\s+(\d+(?:\.\d+)?)\s+"([^"]+)"'
REFERENCE = re.compile(rf'\bStep\s+(\d+[A-Z]?)\s+"([^"]+)"((?:(?:,|,?\s+and)\s+{ITEM})*)')
# A step of a document that is not a playbook of this library, such as "§2.6.3 step 3".
OTHER_DOCUMENT = re.compile(r"(?:§\d[\d.]*|\boriginal)\s+step\s+\d[\d.]*", re.IGNORECASE)
PLAYBOOK_LINK = re.compile(r"\[[^\[\]]*\]\([^)\s]*playbooks/([\w-]+)\.md[^)\s]*\)")
PLAYBOOK_PATH = re.compile(r"`?(?:\.\./)*playbooks/([\w-]+)\.md`?")
# Where a new paragraph, list entry, heading, table row or front matter key begins.
BLOCK = re.compile(r"(?m)^(?=[ \t]*$|[ \t]*(?:[-*+]|\d+[.)])[ \t]|#|\||[a-z_]+:)")


def plain(text: str) -> str:
    """The words of a piece of Markdown, without emphasis, link targets and line breaks."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return " ".join(re.sub(r"[*`]", "", text).split())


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
    name = rf"(?:@([\w-]+)@|`({known})`|(?<![\w-])({known})(?=\s+playbook))"
    before, after = re.compile(name), re.compile(rf",?\s+of\s+(?:the\s+)?{name}")
    called = rf"(?:\bplaybook|\bguide|{name})"
    unknown_form = re.compile(
        r"\b(?:steps?|items?)[\s#*_-]+(?:no\.\s*)?\d"
        r"|\bsteps?\s+(?:one|two|three|four|five|six|seven|eight|nine|ten)\b"
        rf"|{called}(?:['’]s)?\s+(?:[\w-]+\s+){{0,3}}steps?\b"
        rf"|\bsteps?\s+(?:of|in)\s+(?:(?:the|its|that|this)\s+)?(?:[\w-]+\s+)?{called}",
        re.IGNORECASE,
    )

    # Line breaks stay where they are, so that a position gives the line.
    def slug(match: re.Match) -> str:
        return f"@{match[1]}@" + "\n" * match[0].count("\n")

    text = PLAYBOOK_PATH.sub(slug, PLAYBOOK_LINK.sub(slug, text.replace('\\"', '"')))
    references = 0
    starts = [match.start() for match in BLOCK.finditer(text)]
    for start, end in zip([0, *starts], [*starts, len(text)]):
        block = text[start:end]

        def report(position: int, what: str) -> None:
            line = text.count("\n", 0, start + position) + 1
            result.failures.append(f"{where}:{line}: {what} (C-16)")

        for match in REFERENCE.finditer(block):
            references += 1
            label, title = match[1], " ".join(match[2].split())
            cited = f'Step {label} "{title}"'
            # Without a name right after it, a reference belongs to the last one before it.
            earlier = [None, *before.finditer(block, 0, match.start())]
            named = after.match(block, match.end()) or earlier[-1]
            if not named:
                report(match.start(), f"{cited}: the paragraph does not name its playbook")
                continue
            playbook = next(filter(None, named.groups()))
            items = [(n, " ".join(w.split())) for n, w in re.findall(ITEM, match[3])]
            result.items += len(items)
            if playbook not in playbooks:
                report(match.start(), f"{cited}: there is no playbook {playbook}")
                continue
            steps = playbooks[playbook]
            if problem := step_problem(steps, label, title):
                report(match.start(), f"{cited} of {playbook}: {problem}")
                continue
            for number, words in items:
                if problem := item_problem(steps[label], number, words):
                    report(match.start(), f"{cited}, item {number} of {playbook}: {problem}")

        def blank(match: re.Match) -> str:
            return re.sub(r"[^\n]", "\0", match[0])

        result.other_documents += len(OTHER_DOCUMENT.findall(block))
        rest = OTHER_DOCUMENT.sub(blank, REFERENCE.sub(blank, block))
        for match in unknown_form.finditer(rest):
            form = " ".join(match[0].replace("@", "").split())
            report(
                match.start(),
                f'"{form}" is no reference that can be checked: write Step <number> "<title>",'
                ' item <number> "<its first words>"',
            )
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

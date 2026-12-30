"""Read the Markdown of the documentation line by line, and refuse what cannot be read that way.

The common site reads its pages with a real parser. This reader knows less, so it does not guess:
where the site could read something else than what is found here, the page is refused with the line.
What it knows are headings with #, fenced code, code in a line, links as [text](address), tables
whose rows begin with |, and lists and quotes of text. In a list or a quote, a heading, a block of
code, a table or a directive is refused, because only a parser can say where it ends.

Every step takes a time that grows with the text and not faster. Standard library only.
"""

import re
from bisect import bisect_right
from collections import defaultdict
from functools import lru_cache
from html import unescape
from typing import NamedTuple

MAX_HEADING = 500
MAX_ADDRESS = 2_000
MAX_BRACKETS = 32

FENCE = re.compile(r"( {0,3})(`{3,}|~{3,})(.*)")
# The marks of quotes, list items and footnotes at the start of a line.
MARKS = re.compile(r"(?:[ \t]*(?:>|(?:[-*+]|\d{1,9}[.)])(?=[ \t]|$)|\[\^[^\]\s]+\]:))+")
# What begins another block than text, behind such marks or far from the start of the line.
STARTS = (
    (re.compile(r"`{3}|~{3}"), "a block of code"),
    (re.compile(r"#{1,6}(?:[ \t]|$)"), "a heading"),
    (re.compile(r":::?"), "a directive"),
    (re.compile(r"\|"), "a table"),
    (re.compile(r"(?:(?:=+|-+)[ \t]*|([*_])[ \t]*(?:\1[ \t]*){2,})$"), "a line of =, -, * or _"),
)
# Three or more of one mark alone in a line, which ends a paragraph. The site takes --- there too.
RULE = re.compile(r"([*_-])[ \t]*(?:\1[ \t]*){2,}")
# The name of a link in brackets with a colon behind it, also over more than one line of a paragraph.
DEFINITION = re.compile(r"\[(?!\^)(?:[^\\\[\]\n]|\\.|\\?\n(?![ \t]*\n))*\]:")
TAG_ALONE = re.compile(r"</?[A-Za-z][^<>]*>[ \t]*")
COMMENT_ALONE = re.compile(r" {0,3}<!--(?!-?>)(?:[^-]|-(?!-))*-->[ \t]*")
INLINE = re.compile(r"\\[\s\S]|!?\[|\]")
TICKS = re.compile(r"\\[^`]|\\?`+")
PLAIN_ADDRESS = re.compile(r"[^\s()<>\\]*")
NAME_ADDRESS = re.compile(r"\{\{file: [^{}\s]+\}\}[^\s()<>\\]*")


class Heading(NamedTuple):
    line: int
    level: int
    text: str
    name: str | None


class Link(NamedTuple):
    """The places of a link or an image in the text, and of its two parts."""
    start: int
    end: int
    image: bool
    text: tuple[int, int]
    address: tuple[int, int]


class Reading(NamedTuple):
    fenceless: str                          # the text with its fenced blocks blank
    prose: str                              # and with the code in its lines blank too
    blocks: list[tuple[int, str, str]]      # each fenced block: line, options, content
    code: list[tuple[int, int]]             # where code stands in a line
    headings: list[Heading]
    links: list[Link]
    refused: list[tuple[int, str]]          # what this reader cannot read, with the line


def empty(line: str) -> bool:
    """Markdown ends a paragraph only at a line of spaces and tabs, not at one with another space."""
    return not line.strip(" \t")


def blank(text: str) -> str:
    """The same number of characters and lines without the text."""
    return re.sub(r"[^\n]", " ", text)


def without(text: str, places) -> str:
    """The text with these places blank. They are in order and do not touch each other."""
    parts, end = [], 0
    for start, stop in places:
        parts += [text[end:start], blank(text[start:stop])]
        end = stop
    return "".join([*parts, text[end:]])


class Lines:
    """The number of the line for each place in a text."""

    def __init__(self, text: str):
        self.starts = [0, *(found.end() for found in re.finditer("\n", text))]

    def __call__(self, place: int) -> int:
        return bisect_right(self.starts, place)


def heading_in(line: str) -> tuple[int, str, str | None] | None:
    """The level, the text and the own name, as in {#name}, of a line that is a heading."""
    rest = line.lstrip(" ")
    level = len(rest) - len(rest.lstrip("#"))
    if len(line) - len(rest) > 3 or not 1 <= level <= 6 or rest[level:level + 1] not in ("", " ", "\t"):
        return None
    words = rest[level:].strip(" \t")
    open_end = words.rstrip("#")
    if open_end != words and (not open_end or open_end[-1] in " \t"):
        words = open_end.rstrip(" \t")
    if words.endswith("}") and (start := words.rfind("{#")) >= 0:
        name = words[start + 2:-1]
        if name and not re.search(r"[\s{}]", name):
            return level, words[:start].rstrip(), name
    return level, words, None


def code_in(text: str, start: int = 0):
    """The code in one piece of text, and the places of backticks that begin none."""
    runs = []
    for found in TICKS.finditer(text):
        if found[0].endswith("`"):
            runs.append((found.start() + found[0].startswith("\\"), found.end(), found[0].startswith("\\")))
    # A backslash takes the first backtick out of a run that would begin code, but not out of one
    # that ends it, because in code a backslash is a letter.
    ends = defaultdict(list)
    for index, (begin, end, _) in enumerate(runs):
        ends[end - begin].append(index)
    places, lone, index = [], [], 0
    used = defaultdict(int)
    while index < len(runs):
        begin, end, escaped = runs[index]
        begin += escaped
        if begin == end:
            index += 1
            continue
        candidates = ends[end - begin]
        while used[end - begin] < len(candidates) and candidates[used[end - begin]] <= index:
            used[end - begin] += 1
        if used[end - begin] < len(candidates):
            index = candidates[used[end - begin]]
            places.append((start + begin, start + runs[index][1]))
        else:
            lone.append(start + begin)
        index += 1
    return places, lone


def links_in(prose: str, start: int = 0):
    """The links and images in one piece of text without its code, and the places of other ](."""
    found, odd, opened, place = [], [], [], 0
    while token := INLINE.search(prose, place):
        place = token.end()
        if token[0].startswith("\\"):
            continue
        if token[0].endswith("["):
            opened.append(token)
        elif token[0] == "]":
            begin = opened.pop() if opened else None
            if prose[place:place + 1] != "(":
                continue
            end = address_end(prose, place + 1)
            # A link cannot have another one in its text, but it can have an image.
            nested = begin and begin[0] == "[" and found and not found[-1].image and (
                found[-1].start >= start + begin.start())
            if begin is None or end is None or nested:
                odd.append(start + token.start())
                continue
            found.append(Link(start + begin.start(), start + end + 1, begin[0] == "![",
                              (start + begin.end(), start + token.start()), (start + place + 1, start + end)))
            place = end + 1
    return found, odd


def address_end(prose: str, start: int) -> int | None:
    """Where an address without spaces, <> and backslashes ends, whose brackets come in pairs."""
    if named := NAME_ADDRESS.match(prose, start, start + MAX_ADDRESS):
        return named.end() if prose[named.end():named.end() + 1] == ")" else None
    depth, place = 0, start
    while place - start <= MAX_ADDRESS:
        place = PLAIN_ADDRESS.match(prose, place, start + MAX_ADDRESS + 1).end()
        character = prose[place:place + 1]
        if character == ")" and depth == 0:
            return place
        if character not in ("(", ")") or not character:
            return None
        depth += 1 if character == "(" else -1
        if depth > MAX_BRACKETS:
            return None
        place += 1
    return None


def pieces(lines: list[tuple[int, str, bool]]):
    """The parts of a text that code and links cannot leave: a paragraph, a heading, a cell."""
    piece = []
    for start, line, alone in lines:
        if piece and (alone or empty(line)):
            yield piece[0][0], "\n".join(text for _, text in piece)
            piece = []
        if line.lstrip().startswith("|"):
            place = 0
            for cell in re.finditer(r"(?:\\.|[^\\|])+|\\$", line):
                place = cell.start()
                yield start + place, cell[0]
        elif not empty(line):
            piece.append((start, line))
            if alone and (heading_in(line) or COMMENT_ALONE.fullmatch(line)):
                yield start, line
                piece = []
    if piece:
        yield piece[0][0], "\n".join(text for _, text in piece)


@lru_cache(maxsize=2_048)
def read(text: str) -> Reading:
    """Read a page. The lines count from 1."""
    lines, blocks, headings, refused = [], [], [], []
    opened = None           # the open block of code: its line, indent, mark, options and content
    markup = False          # in lines that begin with a tag, Markdown is not read
    after_blank, item, row = True, None, False  # what the line before was, and where a list item begins
    place, starts = 0, []
    for number, line in enumerate(text.split("\n"), 1):
        fence = FENCE.fullmatch(line)
        start, place = place, place + len(line) + 1
        if opened:
            first, indent, mark, options, content = opened
            if fence and fence[2].startswith(mark) and empty(fence[3]):
                blocks.append((first, options, "\n".join(content)))
                opened, after_blank, row = None, True, False
            else:
                if not empty(line) and not line.startswith(indent):
                    refused.append((number, "a line of code begins left of its block"))
                content.append(line)
            lines.append((start, blank(line), True))
            continue
        if fence and not (fence[2][0] == "`" and "`" in fence[3]):
            if markup:
                refused.append((number, "put an empty line between HTML and a block of code"))
            opened = (number, fence[1], fence[2], fence[3].strip(), [])
            item = item if item and len(fence[1]) >= item else None
            lines.append((start, blank(line), True))
            continue

        marks = MARKS.match(line)
        rest = line[marks.end():] if marks else line
        inner = rest.lstrip(" \t")
        indent = len(rest) - len(inner)
        first_indent = len(line) - len(line.lstrip(" \t"))
        if "\t" in line[:first_indent] or marks and "\t" in marks[0] + rest[:indent]:
            refused.append((number, "write spaces instead of a tab at the start of a line"))
        if empty(line):
            after_blank, markup, row = True, False, False
            lines.append((start, line, True))
            continue
        for pattern, what in STARTS if marks or indent > 3 else ():
            if pattern.match(inner):
                refused.append((number, f"{what} cannot stand in a list or a quote, or so far to the right"))
        if row and not (inner.startswith("|") or marks or heading_in(line)):
            refused.append((number, "put an empty line behind a table"))
        if (marks and (indent > 4 or re.search(r"\S {5}", marks[0]))
                or after_blank and first_indent > 3 and (item is None or first_indent >= item + 4)):
            refused.append((number, "write code between lines of ```"))
        if marks:
            item = None if not inner else item if ">" in marks[0] else marks.end() + indent
        elif item and (after_blank or heading_in(line)) and indent < item:
            item = None

        heading = None if markup else heading_in(line)
        if heading:
            if len(line) > MAX_HEADING:
                refused.append((number, f"a heading has at most {MAX_HEADING} characters"))
                heading = (heading[0], heading[1][:MAX_HEADING], None)
            headings.append(Heading(number, *heading))
        if TAG_ALONE.fullmatch(inner):
            markup = True
        if markup and ("`" in line or "](" in line or heading_in(line)):
            refused.append((number, "put an empty line between HTML and Markdown"))
        if not inner.startswith("|") and "|" in line and row_of_marks(inner):
            refused.append((number, "begin each row of a table with |"))
        if re.match(r"\[(?!\^)", inner) and "]:" in line or DEFINITION.match(text, start + len(line) - len(inner)):
            refused.append((number, "write the address of a link beside its text"))
        lines.append((start, line, bool(marks or heading or inner.startswith(("|", "<!--")) or TAG_ALONE.fullmatch(inner)
                                       or RULE.fullmatch(inner))))
        row = inner.startswith("|")
        # Behind these, too, a line far from the start is code and not the rest of a paragraph.
        after_blank = bool(row or heading or not inner or RULE.fullmatch(inner))
    if opened:
        blocks.append((opened[0], opened[3], "\n".join(opened[4])))
        refused.append((opened[0], "this block of code has no end"))

    fenceless = "\n".join(line for _, line, _ in lines)
    line_of = Lines(text)
    code = []
    for start, piece in pieces(lines):
        found, lone = code_in(piece, start)
        code += found
        refused += [(line_of(place), "a ` has no partner in its paragraph, list item or cell. "
                     "Put a backslash before it") for place in lone]
    prose = without(fenceless, code)
    for (_, line, _), (number, words) in zip(lines, enumerate(prose.split("\n"), 1)):
        # At the start of a line these win over code, and elsewhere code wins.
        if not COMMENT_ALONE.fullmatch(line) and ("<!--" in words or line.lstrip().startswith("<!--")):
            refused.append((number, "a comment has to stand alone in one line"))
        if re.search(r"<(?:\?|!(?!--))", words) or re.match(r"\s*<(?:\?|!(?!--))", line):
            refused.append((number, "write &lt; for the first character of <! and <?"))
    links = []
    for start, piece in pieces([(start, prose[start:start + len(line)], alone) for start, line, alone in lines]):
        found, odd = links_in(piece, start)
        links += found
        refused += [(line_of(place), "write a link as [text](address), without a space, a title, <> or a "
                     "backslash in the address") for place in odd]
    return Reading(fenceless, prose, blocks, code, headings, sorted(links), sorted(set(refused)))


def row_of_marks(line: str) -> bool:
    """Is this the line under the first row of a table, such as |---|:-:|?"""
    cells = line.strip().strip("|").split("|")
    return "-" in line and all(re.fullmatch(r":?-+:?", cell.strip()) for cell in cells)


def shown(text: str) -> str:
    """What a reader sees of one line of Markdown. Two and more - outside of code are drawn as a dash."""
    text = text[:MAX_HEADING]
    code, _ = code_in(text)
    # Code takes no part in the rest. It gets a letter that stands for no other.
    hidden = "".join("\ue000" if any(a <= i < b for a, b in code) else c for i, c in enumerate(text))
    gone = set()
    for link in links_in(hidden)[0]:
        gone |= {*range(link.start, link.text[0]), *range(link.text[1], link.end)}
    for tag in re.finditer(r"(?<!\\)(?:\\\\)*(</?[A-Za-z][^<>]*>)", hidden):
        address = re.match(r"<https?://", tag[1])
        gone |= {tag.start(1), tag.end() - 1} if address else {*range(*tag.span(1))}
    # A mark is a letter unless two of them stand around words. Beside a letter, _ is always one.
    for mark, beside in (("*", r"(?!)"), ("_", r"\w")):
        waiting = []
        for line in re.finditer(rf"(?<![\\{mark}])[{mark}]+", hidden):
            before, after = hidden[:line.start()][-1:], hidden[line.end():line.end() + 1]
            if before.strip() and not re.match(beside, after) and waiting and len(waiting[-1][0]) == len(line[0]):
                gone |= {*range(*waiting.pop().span()), *range(*line.span())}
            elif after.strip() and not re.match(beside, before):
                waiting.append(line)
    dashes = {}
    for run in re.finditer(r"(\\*)(-{2,})", hidden):
        # The last of an odd number of backslashes takes the first - out.
        start = run.start(2) + len(run[1]) % 2
        if run.end() - start > 1 and start not in gone:
            dashes[start] = "–" if run.end() - start == 2 else "—"
            gone |= {*range(start, run.end())}
    result, place = [], 0
    for start, end in [*code, (len(text), len(text))]:
        plain = "".join(dashes.get(i, "" if i in gone else c) for i, c in enumerate(text[place:start], place))
        result.append(re.sub(r"\\([!-/:-@\[-`{-~])|&#?\w+;", lambda found: found[1] or unescape(found[0]), plain))
        ticks = len(text[start:end]) - len(text[start:end].lstrip("`"))
        inside = text[start + ticks:end - ticks]
        if inside.strip(" ") and inside.startswith(" ") and inside.endswith(" "):
            inside = inside[1:-1]
        result.append(inside)
        place = end
    return "".join(result)

"""Write the pages and the list that the common documentation site takes from this repository.

The site is jscott3201/open-control-docs. Its docs/how-the-site-is-built.md, "What a project hands
over", is the contract. The content is that of the mdBook: `generate.py --site` makes the source of
the book in memory, and this module turns it into pages for the site. What the two forms do differently:

* a drawing stands in the page as <svg>, because the site takes no images, and links to its file;
* the vectors of a rule are a link to the file, because the largest have 240,000 bytes;
* a link to a file of the repository that is no page takes the form {{file: path}}, which the site
  turns into its address on GitHub at the commit that it builds;
* a heading has no {#name}, which only mdBook reads.

It reads only the repository and writes only the output folder and, while it runs, one beside it. It
uses no network, takes nothing from the clock but its time limit, and gives the same bytes for the
same commit.
"""

import contextlib
import faulthandler
import fcntl
import json
import os
import posixpath
import re
import shutil
import signal
import sys
import unicodedata
from collections import Counter
from collections.abc import Callable
from functools import lru_cache
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

from tools.book.plain_markdown import Heading, Lines, blank, empty, read, row_of_marks, shown

LIST = "site.json"
SITE = "https://jscott3201.github.io/open-control-docs/"
BOOK = "https://jscott3201.github.io/open-control-library/"

# Bounds of one run. In December 2026 it takes 3 seconds and writes 358 files with 5.0 MB.
MAX_SECONDS = 60
MAX_FILES = 1_000
MAX_BYTES = 10_000_000
# The site takes 50,000 bytes today, for a page and for the list. Some pages are larger, and the
# site has to raise its limit before it can build the section. The command names them.
SITE_PAGE_BYTES = 50_000
MAX_PAGE_BYTES = 200_000
MAX_LIST_BYTES = 200_000
MAX_SOURCE_BYTES = {".md": MAX_PAGE_BYTES}
MAX_OTHER_SOURCE_BYTES = 1_000_000
MAX_DEPTH = 50
# The source of the mdBook. Today its largest page has 313,504 bytes, because it shows the vectors.
MAX_BOOK_PAGE_BYTES = 1_000_000
MAX_BOOK_BYTES = 30_000_000
MAX_CELLS = 5_000
MAX_COLOURED = 5_000
MAX_MISTAKES = 100          # shown for one page
MAX_MESSAGE = 300
MAX_LINE = 2_000
HIDDEN = {"Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"}
# In a drawing. Today the most are 10 styles with 467 characters, and one class.
MAX_STYLES = 100
MAX_STYLE_CHARACTERS = 10_000
MAX_CLASSES = 20

# The languages that the site draws with colours, and those that it leaves plain.
COLOURED = set("bash console diff js json markdown md python rust sh sparql toml ts turtle xml yaml".split())
PLAIN = {"plaintext", "text", "txt"}

SVG = "http://www.w3.org/2000/svg"
SVG_ELEMENTS = set("circle defs desc ellipse g line marker path polygon polyline rect svg text title tspan".split())
SVG_ATTRIBUTES = set("""cx cy d fill fill-opacity font-family font-size font-style font-weight height
    marker-end marker-mid marker-start markerHeight markerUnits markerWidth opacity orient points
    preserveAspectRatio r refX refY rx ry stroke stroke-dasharray stroke-linecap stroke-linejoin
    stroke-opacity stroke-width text-anchor viewBox width x x1 x2 y y1 y2""".split())
SVG_NAMES = {name.lower() for name in SVG_ATTRIBUTES}
SVG_TAGS = {name.lower() for name in SVG_ELEMENTS}
PAINT = re.compile(r"[\w\s.,#%+-]*|url\(#[\w-]+\)", re.ASCII)
TRANSFORM = re.compile(r"(?:(?:matrix|rotate|scale|skewX|skewY|translate)\([\d\s.,e+-]*\)[\s,]*)*")
# The site allows more HTML. A page of the library needs only these beside its drawings.
HTML_ELEMENTS = {"a", "br", "kbd", "sub", "sup"}
HTML_VOID = {"br"}

PLAIN_PATH = re.compile(r"[\w.+@/-]+", re.ASCII)
ADDRESS = re.compile(r"/(?:[a-z0-9]+(?:-[a-z0-9]+)*/)*")
ANCHOR = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*", re.IGNORECASE)
DRAWING = re.compile(r"^\[!\[([^\]\n]*)\]\(([^()\s]+\.svg)\)\]\(\2\)$", re.MULTILINE)
NAMED_FILE = re.compile(r"\{\{file: ([^{}\s]+)\}\}")
VECTORS = "\n<details><summary>vectors.json</summary>\n\n```json\n", "\n```\n</details>\n"
WEB_ADDRESS = r"(?i:https?)://[^\s<>\[\]\\]*"

# One sentence for search engines and link previews, for each page that is not one of many.
DESCRIPTIONS = {
    "index.md": "What the library has: fault detection rules, control routines, point dictionaries and playbooks.",
    "guides/bindings.md": "Bind the points of a building to the inputs of a fault rule.",
    "guides/replay.md": "Replay the vectors of a rule and read its result.",
    "guides/routines.md": "Read a reference routine and replay it with the engine.",
    "routines/index.md": "The Guideline 36 reference routines, with their sources and what each one leaves out.",
    "schema.md": "The files of a rule or routine, their formats, and the check that holds each requirement.",
    "routine-review.md": "The first review of the Guideline 36 routines against their public sources.",
    "handoff.md": "What the reference routines are, what they are not, and which boundaries stay.",
    "registry.md": "Every fault rule by equipment and ID, with its old code and the retired ids.",
    "clusters.md": "Groups of faults that share a cause, and the fault that usually fires first.",
    "playbooks/index.md": "Every remediation playbook, by the problem that it helps with.",
    "documentation.md": "How these pages are made from the files of the library, and where each one stands.",
}
# Pages that only the site has. The book links to this one on GitHub.
OWN_PAGES = {"documentation.md": ("book/README.md", "About these pages")}


# Everything that a run takes its content from. No link can stand on the way to it.
SOURCES = ("README.md", "SCHEMA.md", "Handoff.md", "registry.json", "retired-ids.json", "assets",
           "book/README.md", "book/guides", "clusters", "faults", "playbooks", "points", "routines",
           "tools/book/fault-aliases.json")


# Of these a run reads the text. It only copies any other file, or leaves it alone.
READ_AS_TEXT = (".md", ".json", ".svg")


class SiteError(Exception):
    """What is wrong, one mistake in each argument. A mistake can repeat words of a source, so it is
    printed by `one_line` only."""

    def __str__(self):
        return "\n".join(self.args)


class Unreadable(SiteError):
    """What this module cannot read on one page: the line and the reason."""

    def __init__(self, mistakes):
        super().__init__(*(f"{line}: {message}" for line, message in mistakes))
        self.mistakes = mistakes


def one_line(text: str) -> str:
    """A message as one line, whatever a source has put into it. The site does the same (`logLine`).

    A character that moves the cursor or begins a line could hide the message or write another one,
    and GitHub reads a line that begins with `::`, or has `##[`, as a command.
    """
    if len(text) > MAX_LINE:
        text = f"{text[:MAX_LINE - 300]} … {text[-200:]}"
    text = "".join(f"\\u{{{ord(c):x}}}" if unicodedata.category(c) in HIDDEN else c for c in text)
    return re.sub(r"^(\s*):(?=:)", r"\1\\u{3a}", text.replace("##[", "#\\u{23}["))


def mistakes_on(page: str, mistakes: list[tuple[int, str]], text: str) -> list[str]:
    """Each mistake with the start of its line, because a page with a mistake is not written."""
    lines, said = text.split("\n"), []
    for line, message in mistakes[:MAX_MISTAKES]:
        words = lines[line - 1].strip()[:60]
        said.append(f"{page}:{line}: {message[:MAX_MESSAGE]}" + (f" | {words}" if words else ""))
    if (more := len(mistakes) - MAX_MISTAKES) > 0:
        said.append(f"{page}: {more} more mistakes")
    return said


class TimeIsUp(BaseException):
    """Not an Exception, so that nothing on the way takes it for a mistake in a page."""


class Now:
    """The file that a run is at, for the message of the time limit."""
    at = ""


@contextlib.contextmanager
def time_limit(seconds: float):
    """Stop a run that takes longer, also inside of one call that does not come back.

    The alarm ends the run with a message, and Python looks for it while it matches a pattern. If it
    cannot, a thread of the interpreter ends the process at the limit, or a little later when the limit
    is a few seconds, so that a busy computer does not take the message away. Only the main thread of a
    program can have an alarm.
    """
    def stop(*_):
        raise TimeIsUp

    Now.at = ""
    before = signal.signal(signal.SIGALRM, stop)
    signal.setitimer(signal.ITIMER_REAL, seconds * 0.9)
    faulthandler.dump_traceback_later(max(seconds, seconds * 0.9 + 3), exit=True, file=sys.__stderr__)
    try:
        yield
    except TimeIsUp:
        raise SiteError(f"the run did not end within {seconds} seconds" + (f". It was at {Now.at}" if Now.at else "")) from None
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        faulthandler.cancel_dump_traceback_later()
        signal.signal(signal.SIGALRM, before)


def half_character(value) -> bool:
    """Has a text in here only one half of a pair, such as \\ud800? No file can have it as text."""
    waiting = [value]
    while waiting:
        one = waiting.pop()
        if isinstance(one, str):
            if any("\ud800" <= c <= "\udfff" for c in one):
                return True
        elif isinstance(one, dict):
            waiting += [*one, *one.values()]
        elif isinstance(one, (list, tuple)):
            waiting += one
    return False


def no_source(name: str) -> bool:
    """Is this a file or folder that a program left beside the sources, such as `.DS_Store`, an
    editor's lock `.#card.md` or `__pycache__`? It is not checked, so no step can read or copy it.
    The common reader of the point dictionaries takes each `*.points.json`, so that is a source."""
    return name == "__pycache__" or name.startswith(".") and not name.endswith(".points.json")


def check_source(path: Path) -> str | None:
    """Can this file be read as text, and as JSON if its name says so?"""
    try:
        text = path.read_text(encoding="utf-8")
        if path.suffix == ".json":
            value = json.loads(text)
            if re.search(r"\\u[dD][89a-fA-F]", text) and half_character(value):
                return "has half of a character, such as \\ud800"
    except UnicodeDecodeError:
        return "is not UTF-8"
    except json.JSONDecodeError as error:
        return f"is not JSON: {error}"
    except RecursionError:
        return "has too many values in each other"
    except ValueError:
        return "has a number with too many digits"
    return None


def check_sources(repo: Path):
    """Refuse a source that is a symbolic link, stands behind one, is no file, is too large or cannot
    be read. Every later step can then read it, but nothing that is `no_source`."""
    mistakes = []

    def look(path: str, link: bool, folder: bool, size: int):
        most = MAX_SOURCE_BYTES.get(posixpath.splitext(path)[1], MAX_OTHER_SOURCE_BYTES)
        if link:
            mistakes.append(f"{path} is a symbolic link. The pages are made from files of the repository only")
        elif folder:
            with os.scandir(repo / path) as found:
                for one in sorted((one for one in found if not no_source(one.name)), key=lambda one: one.name):
                    known = not one.is_symlink()
                    look(f"{path}/{one.name}", not known, known and one.is_dir(),
                         one.stat().st_size if known else 0)
        elif not (repo / path).is_file():
            mistakes.append(f"{path} is no file and no folder")
        elif size > most:
            mistakes.append(f"{path} has {size} bytes. At most {most} are possible")
        elif path.endswith(READ_AS_TEXT):
            Now.at = path
            if mistake := check_source(repo / path):
                mistakes.append(f"{path} {mistake}")

    for source in SOURCES:
        parts = source.split("/")
        above = ["/".join(parts[:i]) for i in range(1, len(parts))]
        if behind := [path for path in above if (repo / path).is_symlink()]:
            mistakes.append(f"{behind[0]} is a symbolic link. The pages are made from files of the repository only")
        elif (repo / source).is_symlink() or (repo / source).exists():
            path = repo / source
            look(source, path.is_symlink(), path.is_dir(), 0 if path.is_symlink() else path.stat().st_size)
    Now.at = ""
    if mistakes:
        raise SiteError(*dict.fromkeys(mistakes))


def deeper_than(value, most: int) -> bool:
    """Do more than this many lists and maps stand in each other?"""
    level = [value]
    for _ in range(most + 1):
        level = [inner for one in level if isinstance(one, (dict, list))
                 for inner in (one.values() if isinstance(one, dict) else one)]
    return bool(level)


def for_readers(text: str) -> str:
    """A text without the parts that are for people who work in the repository.

    Each stands between two lines of its own. One without an end would be published, so it is refused.
    """
    begin, end = "\n<!-- repository-only -->\n", "\n<!-- /repository-only -->\n"
    parts, rest = [], "\n" + text
    while begin in rest:
        before, _, rest = rest.partition(begin)
        _, found, rest = ("\n" + rest).partition(end)
        if not found:
            raise SiteError(f"{Now.at}: a part begins with {begin.strip()} and has no end")
        parts.append(before)
        rest = "\n" + rest
    return "".join([*parts, rest])[1:]


def in_repository(repo: Path, path: str) -> bool:
    """Is this the exact path of a file in the repository, without a symbolic link on the way?"""
    return (PLAIN_PATH.fullmatch(path) is not None and posixpath.normpath(path) == path
            and not path.startswith(("../", "/")) and (repo / path).is_file()
            and (repo / path).resolve() == repo.resolve() / path)


# ── Headings ─────────────────────────────────────────────────────────────────────────────────


def headings_of(text: str) -> list[Heading]:
    return read(text).headings


def numbered(names: list[str]) -> list[str]:
    """Add a count to each name that a page has had before, as github-slugger does."""
    seen: dict[str, int] = {}
    result = []
    for name in names:
        unique = name
        while unique in seen:
            seen[name] += 1
            unique = f"{name}-{seen[name]}"
        seen[unique] = 0
        result.append(unique)
    return result


def book_names(headings: list[Heading]) -> list[str]:
    """The names that mdBook gives to the headings of a page."""
    def name(heading):
        kept = "".join(c for c in shown(heading.text).lower() if c.isalnum() or c in "_-" or c.isspace())
        return re.sub(r"\s", "-", kept)
    return numbered([heading.name or name(heading) for heading in headings])


def site_names(headings: list[Heading]) -> list[str]:
    """The names that the site gives them. The title has none, because it is the page itself."""
    def name(heading):
        kept = "".join(c for c in shown(heading.text).lower()
                       if c in "- " or unicodedata.category(c)[0] in "LM"
                       or unicodedata.category(c) in ("Nd", "Nl", "Pc"))
        return kept.replace(" ", "-")
    return numbered([name(heading) for heading in headings])


# ── Drawings ─────────────────────────────────────────────────────────────────────────────────


def styles_of(css: str) -> list[tuple[str, dict[str, str]]]:
    """The rules of a <style> as attributes. Only the plain form of our drawings is read."""
    rules, rest, end = [], [], 0
    if len(css) > MAX_STYLE_CHARACTERS:
        raise SiteError(f"a drawing has a style with {len(css)} characters. At most {MAX_STYLE_CHARACTERS} are possible")
    css = " ".join(css.split())
    for rule in re.finditer(r"\.([\w-]+) ?\{([^{}]*)\}", css):
        rest.append(css[end:rule.start()])
        end = rule.end()
        attributes = {}
        for declaration in filter(str.strip, rule[2].split(";")):
            key, _, value = (part.strip() for part in declaration.partition(":"))
            if key == "font":
                font = re.fullmatch(r"(?:(\d+|bold) )?([\d.]+)px ([\w ,-]+)", value)
                if not font:
                    raise SiteError(f"a drawing has a font that is not known here: {value}")
                attributes |= {"font-size": font[2], "font-family": font[3],
                               "font-weight": font[1] or "normal"}
            else:
                attributes[key] = re.sub(r"(?<=\d)px$", "", value)
        rules.append((rule[1], attributes))
    if rest := "".join([*rest, css[end:]]).strip():
        raise SiteError(f"a drawing has a style that is not known here: {rest[:80]}")
    return rules


def site_drawing(source: str) -> str:
    """A drawing with only what the site allows: shapes and text, styled by attributes."""
    if "<!ENTITY" in source:
        raise SiteError("a drawing cannot define entities")
    try:
        root = ElementTree.fromstring(source)
    except ElementTree.ParseError as error:
        raise SiteError(f"a drawing is not XML: {error}") from error
    styles = [rule for style in root.iter(f"{{{SVG}}}style") for rule in styles_of(style.text or "")]
    if len(styles) > MAX_STYLES:
        raise SiteError(f"a drawing has {len(styles)} styles. At most {MAX_STYLES} are possible")
    pointed = set(re.findall(r"url\(#([\w-]+)\)", source))
    size = 0

    def write(element, depth=1) -> str:
        nonlocal size
        if depth > MAX_DEPTH:
            raise SiteError(f"a drawing has more than {MAX_DEPTH} elements in each other")
        space, _, tag = element.tag.rpartition("}")
        if tag == "style":
            return ""
        if space != "{" + SVG or tag not in SVG_ELEMENTS:
            raise SiteError(f"a drawing cannot have the element <{tag}>")
        attributes = dict(element.attrib)
        classes = attributes.pop("class", "").split()
        if len(classes) > MAX_CLASSES:
            raise SiteError(f"a drawing has <{tag}> with {len(classes)} classes. At most {MAX_CLASSES} are possible")
        for name, style in styles:
            if name in classes:
                attributes |= style
        if attributes.get("id") not in pointed:
            attributes.pop("id", None)
        # The page names a drawing itself, and in a file its <title> does.
        for name in ("version", "role", "aria-labelledby", "{http://www.w3.org/XML/1998/namespace}space"):
            attributes.pop(name, None)
        for name, value in attributes.items():
            if name == "id":
                good = ANCHOR.fullmatch(value)
            elif name == "transform":
                good = TRANSFORM.fullmatch(value)
            else:
                good = name in SVG_ATTRIBUTES and PAINT.fullmatch(value)
            if not good:
                raise SiteError(f'a drawing cannot have {name}="{value}" on <{tag}>')
        written = "".join(f' {name}="{escape(value)}"' for name, value in attributes.items())
        size += len(f"<{tag}{written}/>\n")
        if size > MAX_PAGE_BYTES:   # A short class can stand for a long style, in every element.
            raise SiteError(f"a drawing has more than {MAX_PAGE_BYTES} characters, and no page can have it")
        if tag == "svg":
            written = f' xmlns="{SVG}"{written}'
        inner = []
        if tag in ("text", "tspan", "title", "desc"):
            inner.append(escape(re.sub(r"\s+", " ", element.text or ""), quote=False))
            for child in element:
                inner += [write(child, depth + 1), escape(re.sub(r"\s+", " ", child.tail or ""), quote=False)]
            return f"<{tag}{written}>{''.join(inner)}</{tag}>"
        if (element.text or "").strip() or any((child.tail or "").strip() for child in element):
            raise SiteError(f"a drawing has text in <{tag}>, where nothing shows it")
        lines = [line for child in element if (line := write(child, depth + 1))]
        return "\n".join([f"<{tag}{written}>", *lines, f"</{tag}>"]) if lines else f"<{tag}{written}/>"

    return write(root) + "\n"


# ── The pages ────────────────────────────────────────────────────────────────────────────────


class Site:
    """The pages of the book's source on their way to the site."""

    def __init__(self, repo: Path, pages: dict[str, str]):
        self.repo = repo
        self.pages = dict(sorted(pages.items()))
        self.summary = self.pages.pop("SUMMARY.md")
        for page, (source, _) in OWN_PAGES.items():
            Now.at = source
            self.pages[page] = for_readers((repo / source).read_text(encoding="utf-8"))
        registry = json.loads((repo / "registry.json").read_text(encoding="utf-8"))
        # Where each page comes from, and the bundle whose files stood beside it in the book.
        self.sources = {"index.md": "README.md", "schema.md": "SCHEMA.md", "handoff.md": "Handoff.md",
                        "routine-review.md": "routines/g36/PASS1-REVIEW.md",
                        "routines/index.md": "routines/README.md",
                        **{page: source for page, (source, _) in OWN_PAGES.items()}}
        self.files = {}
        for row in registry["bundles"]:
            if row["kind"] == "fault":
                page, folder = f"{row['path']}.md", posixpath.dirname(row["path"])
                self.files |= {f"{row['path']}.oce": f"{row['path']}/graph.oce",
                               f"{row['path']}.svg": f"{row['path']}/diagram.svg"}
                self.sources[f"{folder}/index.md"] = f"{folder}/README.md"
            else:
                page = f"routines/{row['id']}/index.md"
                self.sources[f"routines/{row['id']}/source.md"] = f"{row['path']}/source.md"
                self.files |= {f"routines/{row['id']}/{file['path']}": f"{row['path']}/{file['path']}"
                               for file in row["files"]}
            self.sources[page] = f"{row['path']}/card.md"
        for page in self.pages:
            if page.startswith("playbooks/") and page != "playbooks/index.md":
                self.sources[page] = page
            elif page.startswith("guides/"):
                self.sources[page] = f"book/{page}"
        self.page_of = {source: page for page, source in self.sources.items() if page in self.pages}
        too_large, together = [], 0
        for page, text in self.pages.items():
            if source := self.sources.get(page):
                vectors = f"{posixpath.dirname(source)}/vectors.json"
                if (start := text.rfind(VECTORS[0])) >= 0 and text.endswith(VECTORS[1]):
                    text = self.pages[page] = f"{text[:start]}\n[vectors.json]({{{{file: {vectors}}}}})\n"
            if (size := len(text.encode())) > MAX_PAGE_BYTES:
                too_large.append(f"{page}: {too_many_bytes(size)}")
            together += size
        if together > MAX_BYTES:
            too_large.append(f"the pages have {together} bytes together. At most {MAX_BYTES} are possible")
        if too_large:       # Before any page is read, which takes many times its size.
            raise SiteError(*too_large)
        self.headings = {}
        for page, text in self.pages.items():
            Now.at = page
            self.headings[page] = headings_of(text)
        # The name in the book, with the heading and its name on the site.
        self.names = {page: dict(reversed([*zip(book_names(found), zip(found, site_names(found)))]))
                      for page, found in self.headings.items()}
        self.drawings: dict[str, str] = {}
        self.bad_drawings: dict[str, str] = {}

    def drawing(self, path: str) -> str:
        if path not in self.drawings and path not in self.bad_drawings:
            source = self.files.get(path)
            if source is None or not in_repository(self.repo, source):
                self.bad_drawings[path] = f"there is no drawing {path}"
            else:
                try:
                    self.drawings[path] = site_drawing((self.repo / source).read_text(encoding="utf-8"))
                except SiteError as error:
                    self.bad_drawings[path] = f"{source}: {error}"
        if path in self.bad_drawings:
            raise SiteError(self.bad_drawings[path])
        return self.drawings[path]

    def fragment(self, page: str, name: str) -> str:
        """The name that a heading of the book has on the site, with # in front."""
        if name not in self.names[page]:
            raise SiteError(f"{page} has no heading #{name}")
        heading, new = self.names[page][name]
        if heading.level == 1:
            return ""
        return "#" + (name if self.keeps(heading, new) else new)

    @staticmethod
    def keeps(heading: Heading, name: str) -> bool:
        """Does a heading need its own name beside the one that the site makes of its text?"""
        return bool(heading.name and heading.name.lower() != name and ANCHOR.fullmatch(heading.name))

    def link(self, page: str, href: str) -> str:
        """The link for the site that leads where a link of the book was meant to lead."""
        if urlsplit(href).scheme or href.startswith("//"):
            return href
        path, _, fragment = href.partition("#")
        fragment = unquote(fragment)
        if not path:
            return self.fragment(page, fragment) or posixpath.basename(page)
        target = posixpath.normpath(posixpath.join(posixpath.dirname(page), unquote(path)))
        if target in self.pages:
            return path + (self.fragment(target, fragment) if fragment else "")
        if target.endswith(".svg") and target in self.files:
            self.drawing(target)
            return path
        file = self.files.get(target)
        if file is None and page in self.sources:
            # The text has the link as it is right beside the file that it comes from.
            file = posixpath.normpath(posixpath.join(posixpath.dirname(self.sources[page]), unquote(path)))
            if other := self.page_of.get(file):
                start = posixpath.dirname(page) or "."
                return posixpath.relpath(other, start) + (self.fragment(other, fragment) if fragment else "")
        if file is None or not in_repository(self.repo, file):
            raise SiteError(f"the link {href} leads nowhere")
        return "{{file: " + file + "}}" + (f"#{fragment}" if fragment else "")

    def convert(self, page: str) -> str:
        """One page of the book as a page for the site."""
        text = self.pages[page]
        lines = text.split("\n")
        for heading, name in zip(self.headings[page], site_names(self.headings[page])):
            if heading.name:
                mark = "#" * heading.level
                anchor = f'<a id="{heading.name}"></a>' if self.keeps(heading, name) else ""
                lines[heading.line - 1] = f"{mark} {anchor}{heading.text}"
        text = "\n".join(lines)

        page_read = read(text)
        if page_read.refused:
            raise Unreadable(page_read.refused)
        line_of = Lines(text)
        changes, mistakes, drawn_size = [], [], 0
        # A picture that links to itself, which is how the book shows each diagram.
        for picture in DRAWING.finditer(page_read.prose):
            path = posixpath.normpath(posixpath.join(posixpath.dirname(page), picture[2]))
            try:
                svg = self.drawing(path).rstrip("\n")
            except SiteError as error:
                mistakes.append((line_of(picture.start()), str(error)))
                continue
            drawn_size += len(svg)
            if drawn_size > MAX_PAGE_BYTES:
                raise Unreadable([(line_of(picture.start()), f"with this drawing, the page has more than {MAX_PAGE_BYTES} bytes")])
            label = escape(text[picture.start(1):picture.end(1)])
            svg = svg.replace("<svg ", f'<svg role="img" aria-label="{label}" ', 1)
            changes.append((*picture.span(), f'<a href="{picture[2]}">\n{svg}\n</a>'))
        drawn = {start for start, _, _ in changes}
        leads: dict[str, tuple[str, str]] = {}  # an address: where it leads, or what is wrong with it
        for link in page_read.links:
            href = text[slice(*link.address)]
            # The picture stands one place behind the link that is made of it.
            if link.start in drawn or link.image and link.start - 1 in drawn or NAMED_FILE.match(href):
                continue
            if href not in leads:
                try:
                    leads[href] = self.link(page, href), ""
                except SiteError as error:
                    leads[href] = "", str(error)
            new, mistake = leads[href]
            if mistake:
                mistakes.append((line_of(link.start), mistake))
            else:
                changes.append((*link.address, new))
        if mistakes:
            raise Unreadable(mistakes)
        # Outside a block of code, the site reads two braces as one of its names.
        for braces in re.finditer(r"\{\{", page_read.fenceless):
            if not NAMED_FILE.match(text, braces.start()):
                changes.append((*braces.span(), "\\{{"))
        parts, end = [], 0
        for start, stop, new in sorted(changes):
            parts += [text[end:start], new]
            end = stop
        return "".join([*parts, text[end:]])


def too_many_bytes(size: int) -> str:
    return f"the page has {size} bytes. At most {MAX_PAGE_BYTES} are possible"


def address_of(page: str) -> str:
    """The address of a page in the section: that of the book in small letters, as a folder.

    `faults/ahu/AHU-0001.html` was the old one, and /faults/ahu/ahu-0001/ is the new one. The
    forwarding of the old addresses relies on this, so it does not change.
    """
    path = page.removesuffix(".md").lower()
    path = "" if path == "index" else path.removesuffix("/index")
    return f"/{path}/" if path else "/"


GROUPS = {"guides": "Worked examples", "routines": "Control routines",
          "playbooks": "Remediation playbooks", "points": "Point dictionaries"}


def site_list(site: Site) -> dict:
    """The pages in the order of the book's contents, in the groups of the left column."""
    entries = [(link[2], shown(link[1])) for link in
               re.finditer(r"^ *(?:- )?\[(.*)\]\(([^()]+)\)$", site.summary, re.MULTILINE)]
    title = {page: shown(headings[0].text) for page, headings in site.headings.items() if headings}
    for page, (_, label) in OWN_PAGES.items():
        after = next(i for i, (other, _) in enumerate(entries) if other == "clusters.md")
        entries.insert(after + 1, (page, label))
    groups: dict[str | None, list[dict]] = {}
    for page, label in entries:
        folder, _, name = page.partition("/")
        if page not in site.pages:
            raise SiteError(f"the contents name {page}, which is no page")
        if folder == "faults":
            group = title[f"{posixpath.dirname(page)}/index.md"]
            rule = posixpath.basename(page).removesuffix(".md")
            about = (f"The rules of the family {rule_family(page)}, with their severity, method and status."
                     if rule == "index" else f"Fault rule {title[page].replace(' — ', ': ', 1)}.")
        else:
            group = None if page == "index.md" else GROUPS.get(folder if name else "", "Reference")
            about = DESCRIPTIONS.get(page)
            if folder == "playbooks" and about is None:
                label = label.removeprefix("Playbook: ")
                about = f"Find and correct the cause: {label}."
            elif folder == "points":
                label = label.removeprefix("Point Dictionary: ")
                about = f"The points that the {label} rules read, with their units and classes."
            elif folder == "routines" and about is None:
                routine = title[f"{posixpath.dirname(page)}/index.md"].partition(" — ")[2]
                source = page.endswith("/source.md")
                label = f"{routine}: source interpretation" if source else label
                about = (f"How the public source was read for the reference routine {routine}." if source
                         else f"Reference routine: {routine}.")
        if about is None:
            raise SiteError(f"{page} needs a sentence in DESCRIPTIONS")
        if page.endswith("/index.md") and page.count("/") + (folder != "faults") == 2:
            label = "Overview"
        groups.setdefault(group, []).append(
            {"label": label, "file": page, "address": address_of(page), "description": about})
    return {
        "pages": [{**({"label": label} if label else {}), "pages": pages}
                  for label, pages in groups.items()],
        "files": sorted(site.drawings),
    }


def rule_family(page: str) -> str:
    return page.split("/")[1].upper()


def list_text(listed: dict) -> str:
    """The list as JSON, with one line for each page and file, and small enough for the site."""
    def line(value):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

    groups = []
    for group in listed["pages"]:
        start = f'"label": {line(group["label"])}, ' if "label" in group else ""
        groups.append(f'{{{start}"pages": [\n' + ",\n".join(map(line, group["pages"])) + "\n]}")
    return ('{"pages": [\n' + ",\n".join(groups) + '\n],\n"files": [\n'
            + ",\n".join(map(line, listed["files"])) + "\n]}\n")


# ── The site's rules ─────────────────────────────────────────────────────────────────────────


def unseen(text: str, code: bool = False) -> str | None:
    """The first character that a reader cannot see and that the site refuses."""
    for character in text:
        kind = unicodedata.category(character)
        if character not in "\n\t" and (
                kind == "Cc" or character in "\u2028\u2029\u061c\u200e\u200f"
                or "\u202a" <= character <= "\u202e" or "\u2066" <= character <= "\u2069"
                or code and (kind == "Cf" or character in "\u034f\u115f\u1160\u3164\uffa0"
                             or "\ufe00" <= character <= "\ufe0f")):
            return f"U+{ord(character):04X}"
    return None


class Tags(HTMLParser):
    """The HTML that a page has outside its drawings, and what is wrong with it."""

    def __init__(self, text: str):
        super().__init__(convert_charrefs=True)
        self.mistakes, self.open, self.ids, self.links = [], [], [], []
        self.drawing = None     # how many elements were open where the drawing began
        self.feed(text)
        self.close()
        self.mistakes += [(line, f"<{tag}> is not closed") for tag, line in self.open]

    def set_cdata_mode(self, *_args, **_kwargs):
        """Read on in every element. In a drawing, a browser finds tags in <title> too."""

    def handle_starttag(self, tag, attrs):
        line = self.getpos()[0]
        drawn = tag == "svg" or self.drawing is not None
        if tag not in (SVG_TAGS if drawn else HTML_ELEMENTS):
            self.mistakes.append((line, f"<{tag}> is not allowed" + (" in a drawing" if drawn else "")))
        if len(self.open) == MAX_DEPTH:
            self.mistakes.append((line, f"more than {MAX_DEPTH} elements stand in each other"))
        if len(dict(attrs)) != len(attrs):
            self.mistakes.append((line, f"<{tag}> has an attribute twice"))
        for name, value in attrs:
            if name == "id":
                self.ids.append((line, value or ""))
                if not ANCHOR.fullmatch(value or ""):
                    self.mistakes.append((line, f'a name has only letters, digits and -, not "{value}"'))
            elif tag == "a" and name == "href":
                self.links.append((line, value or ""))
            elif not drawn or not self.in_drawing(tag, name, value or ""):
                self.mistakes.append((line, f"<{tag}> cannot have the attribute {name}"))
        if tag not in HTML_VOID:
            if tag == "svg" and self.drawing is None:
                self.drawing = len(self.open)
            self.open.append((tag, line))

    @staticmethod
    def in_drawing(tag: str, name: str, value: str) -> bool:
        """Can an element of a drawing have this? The parser gives each name in small letters."""
        if tag == "svg" and name in ("role", "aria-label", "xmlns"):
            return value == {"role": "img", "xmlns": SVG}.get(name, value)
        if name == "transform":
            return TRANSFORM.fullmatch(value) is not None
        return name in SVG_NAMES and PAINT.fullmatch(value) is not None

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in HTML_VOID:
            # Only in a drawing does <path/> have no end tag. A browser reads <a/> as <a>.
            if self.drawing is None:
                self.mistakes.append((self.getpos()[0], f"<{tag}/> is not closed"))
            self.close_last()

    def close_last(self):
        self.open.pop()
        if self.drawing == len(self.open):
            self.drawing = None

    def handle_endtag(self, tag):
        if self.open and self.open[-1][0] == tag:
            self.close_last()
        else:
            self.mistakes.append((self.getpos()[0], f"</{tag}> ends nothing"))


@lru_cache(maxsize=2_048)
def names_on(text: str) -> tuple[str, ...]:
    """Every name on a page that a link can use, without that of the title."""
    headings = headings_of(text)
    own = [name for heading, name in zip(headings, site_names(headings)) if heading.level > 1]
    return (*own, *(name for _, name in tags_on(text).ids))


@lru_cache(maxsize=2_048)
def links_to(text: str) -> frozenset[str]:
    return frozenset(names_on(text))


@lru_cache(maxsize=2_048)
def tags_on(text: str) -> Tags:
    """The tags in the prose, without what looks like one and is an address in Markdown."""
    return Tags(re.sub(r"<https?://[^\s<>]*>", lambda found: blank(found[0]), read(text).prose))


def leads_here(address: str) -> bool:
    """Does an address lead into the common site or into the book, however it is written?"""
    try:
        url = urlsplit(unescape(address))
        host = (url.hostname or "").rstrip(".")
    except ValueError:
        return True     # No browser reads it either.
    path = re.sub(r"/+", "/", unquote(url.path) + "/").lower()
    return any(host == own.hostname and path.startswith(own.path) for own in map(urlsplit, (SITE, BOOK)))


def check_page(page: str, text: str, pages: dict[str, str], files: set[str], repo: Path) -> list[tuple[int, str]]:
    """What the site would refuse on one page, with the line, as far as it can be found without its renderer."""
    page_read = read(text)
    fenceless, prose, blocks, headings = page_read.fenceless, page_read.prose, page_read.blocks, page_read.headings
    mistakes: list[tuple[int, str]] = list(page_read.refused)
    line_of = Lines(text)

    def lines(pattern, source=prose):
        for found in re.finditer(pattern, source, re.MULTILINE):
            yield line_of(found.start()), found

    if not re.match(r"# +\S", text):
        mistakes.append((1, "a page has to start with its title: # Title"))
    mistakes += [(heading.line, "a page has only one title") for heading in headings[1:] if heading.level == 1]
    mistakes += [(line, "write a heading with #") for line, _ in lines(r"(?<=[^ \t\n])[ \t]*\n[ >]*(?:=+|-+)[ \t]*$", fenceless)]
    for heading, name in zip(headings, site_names(headings)):
        if heading.name:
            mistakes.append((heading.line, "the site does not read {#name}"))
        if not name:
            mistakes.append((heading.line, "a heading needs a letter or a digit, for its address"))
        elif name == "_top" or name.startswith("starlight__"):
            mistakes.append((heading.line, f"the site uses the name #{name} itself"))
    size = len(text.encode())
    if size > MAX_PAGE_BYTES:
        mistakes.append((1, too_many_bytes(size)))

    coloured = 0
    for line, options, content in blocks:
        language, _, more = options.partition(" ")
        if language and language not in COLOURED | PLAIN:
            mistakes.append((line, f"a code block cannot have the language {language}"))
        if more:
            mistakes.append((line, f"a code block cannot have the options {more}"))
        if language in COLOURED:
            coloured += len(content) + 1
            if coloured > MAX_COLOURED:
                mistakes.append((line, f"the page has more than {MAX_COLOURED} characters of code with colours"))
        if found := unseen(content, code=True):
            mistakes.append((line, f"the character {found} cannot be seen, and is not allowed in code"))
    for number, line in enumerate(fenceless.split("\n"), 1):
        if found := unseen(line):
            mistakes.append((number, f"the character {found} cannot be seen, and is not allowed"))
    for start, end in page_read.code:
        if found := unseen(text[start:end], code=True):
            mistakes.append((line_of(start),
                             f"the character {found} cannot be seen, and is not allowed in code"))

    cells = columns = 0
    for number, line in enumerate(prose.split("\n"), 1):
        if line.lstrip().startswith("|") and row_of_marks(line):
            columns = len(line.strip().strip("|").split("|"))
            cells += columns
        elif columns and not empty(line):
            cells += columns
        else:
            columns = 0
        if cells > MAX_CELLS:
            mistakes.append((number, f"the page has more than {MAX_CELLS} cells in its tables"))
            break

    # At the start of a line, a directive wins over code around it.
    directives = [*lines(r"(?<![:\\])(?:\\\\)*:[A-Za-z][\w-]*[\[{]"), *lines(r"^[ >]*::+[A-Za-z]", fenceless)]
    for line, _ in directives:
        mistakes.append((line, "a word behind a colon begins a directive here. Put a backslash before the colon"))
    files_there: dict[str, bool] = {}
    for line, found in lines(r"(?<!\\)\{\{(?:[^{}\n]*\}\})?", fenceless):
        named = NAMED_FILE.fullmatch(found[0])
        if named and named[1] not in files_there:
            files_there[named[1]] = in_repository(repo, named[1])
        if not named:
            mistakes.append((line, f"the site does not know the name {found[0]}"))
        elif not files_there[named[1]]:
            mistakes.append((line, f"there is no file {named[1]} in the repository"))
    for line, found in lines(r"(?<![\w/\"(])www\.[^\s<>)]+|(?<=[\w.+-])@[\w-]+\.\w[\w.-]*"):
        mistakes.append((line, f"{found[0]} becomes a link that does not start with https://"))
    links = [(line_of(link.start), text[slice(*link.address)]) for link in page_read.links if not link.image]
    mistakes += [(line_of(link.start), "a page cannot have an image") for link in page_read.links if link.image]

    tags = tags_on(text)
    mistakes += tags.mistakes
    # The site makes a link of an address that stands alone in the text, too.
    own = {link.address[0] for link in page_read.links}
    for line, found in lines(WEB_ADDRESS):
        before, after = prose[max(0, found.start() - 2):found.start()], fenceless[found.end():found.end() + 1]
        if found.start() in own or before.endswith('"'):
            continue
        links.append((line, found[0].split(")")[0].rstrip("\"'.,;:!?*_")))
        # An address that stands alone takes these with it, and what they mean elsewhere is lost.
        if after in ("`", "[", "\\") or after == ">" and (before.startswith("\\") or not before.endswith("<")):
            mistakes.append((line, f"put a space between {found[0]} and what follows"))
        if re.search(r"&#?\w+;", found[0]):
            mistakes.append((line, f"write the character itself in {found[0]}, or a link with a text"))
    times = Counter(names_on(text))
    mistakes += [(line, f"the name #{name} is there twice") for line, name in tags.ids if times[name] > 1]

    for line, href in [*links, *tags.links]:
        if mistake := check_link(page, href, pages, files):
            mistakes.append((line, mistake))
    return sorted(set(mistakes))


def check_link(page: str, href: str, pages: dict[str, str], files: set[str]) -> str | None:
    if NAMED_FILE.match(href):
        return None
    try:
        url = urlsplit(href)
    except ValueError:
        return f"the link {href} has no valid address"
    if url.scheme or url.netloc:
        if url.scheme != "https" or not url.netloc or "@" in url.netloc:
            return f"the link {href} has to start with https:// and name no user"
        if leads_here(href):
            return f"the link {href} leads to this documentation. Link to the Markdown file"
        return None
    if "?" in href.partition("#")[0]:
        return f"the link {href} has a question mark, which only a link that leaves the site can have"
    if href.startswith("/") or not (url.path or url.fragment):
        return f"the link {href!r} names no file and no heading"
    target = posixpath.normpath(posixpath.join(posixpath.dirname(page), unquote(url.path))) if url.path else page
    if target not in pages and target not in files:
        return f"the link {href} leads to no page and no file on the site"
    if url.fragment and unquote(url.fragment) not in links_to(pages.get(target, "")):
        return f"the link {href} leads to a heading that is not there"
    return None


def check_list(listed: dict, pages: dict[str, str], drawings: dict[str, str]) -> list[str]:
    """What the site would refuse in the list."""
    mistakes = []
    entries = [page for group in listed["pages"] for page in group["pages"]]
    labels = [group.get("label") for group in listed["pages"]]
    mistakes += [f"the group {label} is there twice" for label in sorted(
        {str(label) for label in labels if labels.count(label) > 1})]
    for name, values in (("file", [entry["file"] for entry in entries] + listed["files"]),
                         ("address", [entry["address"] for entry in entries])):
        mistakes += [f"the {name} {value} is there twice" for value in sorted(
            {value for value in values if values.count(value) > 1})]
    mistakes += [f"{file} is not on the list" for file in sorted(
        {*pages, *drawings} - {entry["file"] for entry in entries} - set(listed["files"]))]
    mistakes += [f"{file} is on the list and not there" for file in sorted(
        {entry["file"] for entry in entries} - set(pages) | set(listed["files"]) - set(drawings))]
    for entry in entries:
        address = entry["address"]
        if not ADDRESS.fullmatch(address) or address.endswith("/index/") or address.startswith("/api/"):
            mistakes.append(f"{entry['file']}: the address {address} is not possible")
    texts = [(entry["file"], entry[field]) for entry in entries for field in ("label", "description")]
    for file, text in [*texts, *(("a group", label) for label in labels if label is not None)]:
        if not text or text != text.strip() or "\n" in text or "{{" in text or unseen(text):
            mistakes.append(f"{file}: {text!r} has to be a line of text without names")
        elif re.search(r"[`*]|\]\(", text):
            mistakes.append(f"{file}: {text!r} has Markdown, which the site shows as it is")
    mistakes += [f"{file}: a path has only letters, digits and . _ + @ / -"
                 for file in [*pages, *drawings] if not PLAIN_PATH.fullmatch(file)]
    return mistakes


# ── The command ──────────────────────────────────────────────────────────────────────────────


def write_site(repo: Path, out: Path, make_book: Callable[[], "tuple[dict[str, str], str]"]) -> list[str]:
    """Write the pages and the list into `out`, or raise SiteError with every mistake.

    `make_book` gives the Markdown of the book and says what is in it.
    """
    def make():
        contents, said = make_site(repo, make_book)

        def save(folder: Path):
            for path, content in contents.items():
                (folder / path).parent.mkdir(parents=True, exist_ok=True)
                (folder / path).write_text(content, encoding="utf-8", newline="\n")
        return save, said

    return replace_output(repo, out, make)


@contextlib.contextmanager
def one_run(folder: Path, name):
    """Hold a folder for one run, and give what tells whether it is still the same folder.

    A second run is refused and does not wait: its caller shares the output with another one, and
    would find it changed again under its next step. The system frees the folder when the process
    ends, however it ends, and no file is left for it.
    """
    held = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SiteError(f"another run writes into {name}. Start this one again when it has ended") from None
        yield lambda: os.path.samestat(os.fstat(held), os.lstat(folder))
    finally:
        os.close(held)


def replace_output(repo: Path, out: Path, make: Callable[[], "tuple[Callable[[Path], None], list[str]]"]) -> list[str]:
    """Put a new output in the place of an old one, all of it or nothing.

    `make` checks and makes everything in memory, and gives what saves it into a folder and what to
    say. That folder stands beside `out`, so a stop while it is written leaves the old output as it
    was. Two renames then put it in place. If the process is killed between them, the old output is
    still there, whole, as `.old`, and the next run puts it back before it does anything else. No
    folder is removed under that name, because a part of it could then come back: it is `.new` first.
    """
    new, old = out.with_name(f"{out.name}.new"), out.with_name(f"{out.name}.old")

    def name(path: Path):
        return path.relative_to(repo) if path.is_relative_to(repo) else path.name

    def refuse_links():
        """Behind a link, what is removed here could be a folder of somebody else."""
        for folder in (*reversed(Path(os.path.abspath(out)).parents), out, new, old):
            if folder.is_symlink():
                raise SiteError(f"{name(folder)} is a symbolic link. Remove it")
            if folder.exists() and not folder.is_dir():
                raise SiteError(f"{name(folder)} is not a folder. Remove it")

    def remove(folder: Path):
        refuse_links()
        if not same_folder():
            raise SiteError(f"{name(out.parent)} became another folder while this ran")
        try:
            if folder.exists():
                if folder != new:
                    folder.rename(new)
                shutil.rmtree(new)
        except OSError as error:
            raise SiteError(f"{name(folder if folder.exists() else new)} cannot be removed: "
                            f"{error.strerror or error}") from error

    def left_over(folder: Path) -> list[str]:
        """Remove what is no longer needed. That it stays is worth a line and changes no result."""
        try:
            remove(folder)
        except (SiteError, OSError) as error:
            return [str(error)]
        return []

    def put_back():
        if old.exists() and not out.exists():
            old.rename(out)

    def put_in_place() -> list[str]:
        with time_limit(MAX_SECONDS):
            save, said = make()
            remove(new)
            remove(old)     # The output is in its place here, if there is one, so this is an older one.
            new.mkdir()
            save(new)
        # The time limit cannot end a run from here on.
        if out.exists():
            out.rename(old)
        new.rename(out)
        return said

    try:
        refuse_links()
        if not out.parent.exists():
            out.parent.mkdir(parents=True)
        with one_run(out.parent, name(out.parent)) as same_folder:
            refuse_links()
            put_back()
            try:
                said = put_in_place()
            except BaseException as error:
                # What went wrong comes first, and then what could not be put in order.
                try:
                    put_back()
                except OSError:
                    error.add_note(f"the output of the run before is in {name(old)}, whole")
                for line in left_over(new):
                    if line != str(error):
                        error.add_note(line)
                raise
            return [*said, *left_over(old)]
    except OSError as error:
        raise SiteError(f"{name(Path(error.filename or out))}: {error.strerror or error}",
                        *getattr(error, "__notes__", [])) from error


def make_site(repo: Path, make_book) -> tuple[dict[str, str], list[str]]:
    """The content of every file of the output, checked, and what the command says about it."""
    book, made = make_book()
    site = Site(repo, book)
    mistakes, pages = [], {}
    for page in site.pages:
        try:
            Now.at = page
            pages[page] = site.convert(page)
        except Unreadable as error:
            mistakes += mistakes_on(page, error.mistakes, site.pages[page])
        except SiteError as error:
            mistakes += [f"{page}: {mistake}" for mistake in error.args]
    if mistakes:
        raise SiteError(*mistakes)
    listed = site_list(site)
    text = list_text(listed)
    mistakes = check_list(listed, pages, site.drawings)
    for page, content in pages.items():
        Now.at = page
        names_on(content)       # Here, and not when another page links to one of them.
    for page, content in pages.items():
        Now.at = page
        mistakes += mistakes_on(page, check_page(page, content, pages, set(site.drawings), repo), content)
    Now.at = ""
    if len(text.encode()) > MAX_LIST_BYTES:
        mistakes.append(f"{LIST} has {len(text.encode())} bytes. At most {MAX_LIST_BYTES} are possible")
    contents = {**pages, **site.drawings, LIST: text}
    size = sum(len(content.encode()) for content in contents.values())
    if len(contents) > MAX_FILES or size > MAX_BYTES:
        mistakes.append(f"{len(contents)} files with {size} bytes. At most {MAX_FILES} with {MAX_BYTES} are possible")
    if mistakes:
        raise SiteError(*mistakes)
    large = [f"{path} {len(content.encode())}" for path, content in contents.items()
             if len(content.encode()) > SITE_PAGE_BYTES]
    return contents, [f"generated book/site: {made}; {len(pages)} pages and {len(site.drawings)} drawings, "
                      f"{size} bytes",
                      f"over the {SITE_PAGE_BYTES} bytes that the site takes today: {', '.join(large) or 'none'}"]

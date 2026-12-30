"""Write the pages and the list that the common documentation site takes from this repository.

The site is jscott3201/open-control-docs. Its docs/how-the-site-is-built.md, "What a project hands
over", is the contract. The content is that of the mdBook: `generate.py --site` writes the source
tree of the book into the output folder, and this module turns it into pages for the site, in place.
What the two forms do differently:

* a drawing stands in the page as <svg>, because the site takes no images, and links to its file;
* the vectors of a rule are a link to the file, because the largest have 240,000 bytes;
* a link to a file of the repository that is no page takes the form {{file: path}}, which the site
  turns into its address on GitHub at the commit that it builds;
* a heading has no {#name}, which only mdBook reads.

It reads only the repository and writes only the output folder, uses no network and no clock, and
gives the same bytes for the same commit.
"""

import json
import posixpath
import re
import shutil
import unicodedata
from functools import lru_cache
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable, NamedTuple
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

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
MAX_CELLS = 5_000
MAX_COLOURED = 5_000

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
PAINT = re.compile(r"[\w\s.,#%+-]*|url\(#[\w-]+\)", re.ASCII)
TRANSFORM = re.compile(r"(?:(?:matrix|rotate|scale|skewX|skewY|translate)\([\d\s.,e+-]*\)[\s,]*)*")
# The site allows more HTML. A page of the library needs only these beside its drawings.
HTML_ELEMENTS = {"a", "br", "kbd", "sub", "sup"}
HTML_VOID = {"br"}

PLAIN_PATH = re.compile(r"[\w.+@/-]+", re.ASCII)
ADDRESS = re.compile(r"/(?:[a-z0-9]+(?:-[a-z0-9]+)*/)*")
ANCHOR = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*", re.IGNORECASE)
FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
HEADING = re.compile(r" {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*")
CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`)(?:(?!\n\s*\n).)+?(?<!`)\1(?!`)", re.DOTALL)
LINK = re.compile(r"(!?)\[((?:[^\[\]\\]|\\.|\[[^\[\]]*\])*)\]\(([^()\s]*(?:\([^()\s]*\)[^()\s]*)*)\)")
DRAWING = re.compile(r"^\[!\[([^\]\n]*)\]\(([^()\s]+\.svg)\)\]\(\2\)$", re.MULTILINE)
NAMED_FILE = re.compile(r"\{\{file: ([^{}\s]+)\}\}")
VECTORS = re.compile(
    r"\n<details><summary>vectors\.json</summary>\n\n```json\n.*\n```\n</details>\n\Z", re.DOTALL)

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


class SiteError(Exception):
    """What is wrong with the pages, one mistake in each line."""


def in_repository(repo: Path, path: str) -> bool:
    """Is this the exact path of a file in the repository, without a symbolic link on the way?"""
    return (PLAIN_PATH.fullmatch(path) is not None and posixpath.normpath(path) == path
            and not path.startswith(("../", "/")) and (repo / path).is_file()
            and (repo / path).resolve() == repo.resolve() / path)


class Heading(NamedTuple):
    line: int
    level: int
    text: str
    name: str | None


# ── Reading Markdown ─────────────────────────────────────────────────────────────────────────


def blank(text: str) -> str:
    """The same number of characters and lines without the text."""
    return re.sub(r"[^\n]", " ", text)


def without_fences(text: str):
    """The text with its fenced blocks blank, and each block as (line, options, content)."""
    lines, blocks = [], []
    mark = None
    for number, line in enumerate(text.split("\n"), 1):
        fence = FENCE.fullmatch(line)
        if mark is None and fence and not (fence[1][0] == "`" and "`" in fence[2]):
            mark, start, options, content = fence[1], number, fence[2].strip(), []
        elif mark is None:
            lines.append(line)
            continue
        elif fence and fence[1].startswith(mark) and not fence[2].strip():
            blocks.append((start, options, "\n".join(content)))
            mark = None
        else:
            content.append(line)
        lines.append(blank(line))
    if mark is not None:
        blocks.append((start, options, "\n".join(content)))
    return "\n".join(lines), blocks


def prose_of(text: str) -> str:
    """The text with everything blank that Markdown reads as code."""
    return CODE_SPAN.sub(lambda span: blank(span[0]), without_fences(text)[0])


def headings_of(text: str) -> list[Heading]:
    found = []
    for number, line in enumerate(without_fences(text)[0].split("\n"), 1):
        if heading := HEADING.fullmatch(line):
            words = heading[2] or ""
            named = re.fullmatch(r"(.*?)\s*\{#([^{}\s]+)\}", words)
            found.append(Heading(number, len(heading[1]), named[1] if named else words,
                                 named[2] if named else None))
    return found


def shown(text: str) -> str:
    """What a reader sees of one line of Markdown."""
    text = LINK.sub(lambda link: link[2], text)
    parts = re.split(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", text)
    result = []
    for index in range(0, len(parts), 3):
        plain = re.sub(r"<[^>]*>", "", parts[index])
        plain = re.sub(r"(?<!\\)\*+|(?<![\w\\])_+(?=\S)|(?<=[^\s\\])_+(?!\w)", "", plain)
        result.append(unescape(re.sub(r"\\([!-/:-@\[-`{-~])", r"\1", plain)))
        if index + 2 < len(parts):
            result.append(parts[index + 2].strip())
    return "".join(result)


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
    rules = []
    rest = css
    for rule in re.finditer(r"\s*\.([\w-]+)\s*\{([^{}]*)\}\s*", css):
        rest = rest.replace(rule[0], "", 1)
        attributes = {}
        for declaration in filter(str.strip, rule[2].split(";")):
            key, _, value = (part.strip() for part in declaration.partition(":"))
            if key == "font":
                font = re.fullmatch(r"(?:(\d+|bold)\s+)?([\d.]+)px\s+([\w\s,-]+)", value)
                if not font:
                    raise SiteError(f"a drawing has a font that is not known here: {value}")
                attributes |= {"font-size": font[2], "font-family": font[3],
                               "font-weight": font[1] or "normal"}
            else:
                attributes[key] = re.sub(r"(?<=\d)px$", "", value)
        rules.append((rule[1], attributes))
    if rest.strip():
        raise SiteError(f"a drawing has a style that is not known here: {rest.strip()[:80]}")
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
    pointed = set(re.findall(r"url\(#([\w-]+)\)", source))

    def write(element) -> str:
        space, _, tag = element.tag.rpartition("}")
        if tag == "style":
            return ""
        if space != "{" + SVG or tag not in SVG_ELEMENTS:
            raise SiteError(f"a drawing cannot have the element <{tag}>")
        attributes = dict(element.attrib)
        classes = attributes.pop("class", "").split()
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
        if tag == "svg":
            written = f' xmlns="{SVG}"{written}'
        inner = []
        if tag in ("text", "tspan", "title", "desc"):
            inner.append(escape(re.sub(r"\s+", " ", element.text or ""), quote=False))
            for child in element:
                inner += [write(child), escape(re.sub(r"\s+", " ", child.tail or ""), quote=False)]
            return f"<{tag}{written}>{''.join(inner)}</{tag}>"
        if (element.text or "").strip() or any((child.tail or "").strip() for child in element):
            raise SiteError(f"a drawing has text in <{tag}>, where nothing shows it")
        lines = [line for child in element if (line := write(child))]
        return "\n".join([f"<{tag}{written}>", *lines, f"</{tag}>"]) if lines else f"<{tag}{written}/>"

    return write(root) + "\n"


# ── The pages ────────────────────────────────────────────────────────────────────────────────


class Site:
    """The book's source tree on its way to the site."""

    def __init__(self, repo: Path, tree: Path):
        self.repo = repo
        self.pages = {path.relative_to(tree).as_posix(): path.read_text(encoding="utf-8")
                      for path in sorted(tree.rglob("*.md"))}
        self.summary = self.pages.pop("SUMMARY.md")
        for page, (source, _) in OWN_PAGES.items():
            self.pages[page] = (repo / source).read_text(encoding="utf-8")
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
        self.headings = {page: headings_of(text) for page, text in self.pages.items()}
        self.drawings: dict[str, str] = {}

    def drawing(self, path: str) -> str:
        if path not in self.drawings:
            source = self.files.get(path)
            if source is None or not in_repository(self.repo, source):
                raise SiteError(f"there is no drawing {path}")
            try:
                self.drawings[path] = site_drawing((self.repo / source).read_text(encoding="utf-8"))
            except SiteError as error:
                raise SiteError(f"{source}: {error}") from error
        return self.drawings[path]

    def fragment(self, page: str, name: str) -> str:
        """The name that a heading of the book has on the site, with # in front."""
        headings = self.headings[page]
        old = book_names(headings)
        if name not in old:
            raise SiteError(f"{page} has no heading #{name}")
        heading = headings[old.index(name)]
        if heading.level == 1:
            return ""
        new = site_names(headings)[old.index(name)]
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
        if source := self.sources.get(page):
            vectors = f"{posixpath.dirname(source)}/vectors.json"
            text = VECTORS.sub(lambda _: f"\n[vectors.json]({{{{file: {vectors}}}}})\n", text)
        lines = text.split("\n")
        for heading, name in zip(self.headings[page], site_names(self.headings[page])):
            if heading.name:
                mark = "#" * heading.level
                anchor = f'<a id="{heading.name}"></a>' if self.keeps(heading, name) else ""
                lines[heading.line - 1] = f"{mark} {anchor}{heading.text}"
        text = "\n".join(lines)

        prose = prose_of(text)
        changes = []
        # A picture that links to itself, which is how the book shows each diagram.
        for picture in DRAWING.finditer(prose):
            path = posixpath.normpath(posixpath.join(posixpath.dirname(page), picture[2]))
            svg = self.drawing(path).rstrip("\n")
            label = escape(text[picture.start(1):picture.end(1)])
            svg = svg.replace("<svg ", f'<svg role="img" aria-label="{label}" ', 1)
            changes.append((*picture.span(), f'<a href="{picture[2]}">\n{svg}\n</a>'))
        drawn = [(start, end) for start, end, _ in changes]
        for link in LINK.finditer(prose):
            if any(start <= link.start() < end for start, end in drawn) or link[3].startswith("{{"):
                continue
            if not NAMED_FILE.match(text[link.start(3):]):
                changes.append((*link.span(3), self.link(page, link[3])))
        # Outside a block of code, the site reads two braces as one of its names.
        fenceless = without_fences(text)[0]
        for braces in re.finditer(r"\{\{", fenceless):
            if not NAMED_FILE.match(text, braces.start()):
                changes.append((*braces.span(), "\\{{"))
        for start, end, new in sorted(changes, reverse=True):
            text = text[:start] + new + text[end:]
        return text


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
        self.feed(text)
        self.close()
        self.mistakes += [(line, f"<{tag}> is not closed") for tag, line in self.open]

    def handle_starttag(self, tag, attrs):
        line = self.getpos()[0]
        drawn = tag == "svg" or any(name == "svg" for name, _ in self.open)
        if not (tag in HTML_ELEMENTS or drawn and tag.lower() in {name.lower() for name in SVG_ELEMENTS}):
            self.mistakes.append((line, f"<{tag}> is not allowed"))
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
            if not any(name == "svg" for name, _ in self.open):
                self.mistakes.append((self.getpos()[0], f"<{tag}/> is not closed"))
            self.open.pop()

    def handle_endtag(self, tag):
        if self.open and self.open[-1][0] == tag:
            self.open.pop()
        else:
            self.mistakes.append((self.getpos()[0], f"</{tag}> ends nothing"))


@lru_cache(maxsize=None)
def names_on(text: str) -> tuple[str, ...]:
    """Every name on a page that a link can use, without that of the title."""
    headings = headings_of(text)
    own = [name for heading, name in zip(headings, site_names(headings)) if heading.level > 1]
    return (*own, *(name for _, name in Tags(as_html(text)).ids))


def as_html(text: str) -> str:
    """The prose with what looks like a tag to a parser and is a Markdown address left out."""
    return re.sub(r"<https?://[^\s<>]*>", lambda found: blank(found[0]), prose_of(text))


def check_page(page: str, text: str, pages: dict[str, str], files: set[str], repo: Path) -> list[str]:
    """What the site would refuse on one page, as far as it can be found without its renderer."""
    mistakes: list[tuple[int, str]] = []
    prose = prose_of(text)
    fenceless, blocks = without_fences(text)
    headings = headings_of(text)

    def lines(pattern, source=prose):
        for found in re.finditer(pattern, source, re.MULTILINE):
            yield source.count("\n", 0, found.start()) + 1, found

    if not re.match(r"# +\S", text):
        mistakes.append((1, "a page has to start with its title: # Title"))
    mistakes += [(heading.line, "a page has only one title") for heading in headings[1:] if heading.level == 1]
    mistakes += [(line, "write a heading with #") for line, _ in lines(r"(?<=\S)\n {0,3}(?:=+|-+) *$")]
    for heading, name in zip(headings, site_names(headings)):
        if heading.name:
            mistakes.append((heading.line, "the site does not read {#name}"))
        if not name:
            mistakes.append((heading.line, "a heading needs a letter or a digit, for its address"))
        elif name == "_top" or name.startswith("starlight__"):
            mistakes.append((heading.line, f"the site uses the name #{name} itself"))
    size = len(text.encode())
    if size > MAX_PAGE_BYTES:
        mistakes.append((1, f"the page has {size} bytes. At most {MAX_PAGE_BYTES} are possible"))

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
    for span in CODE_SPAN.finditer(fenceless):
        if found := unseen(span[0], code=True):
            mistakes.append((fenceless.count("\n", 0, span.start()) + 1,
                             f"the character {found} cannot be seen, and is not allowed in code"))

    cells = columns = 0
    for number, line in enumerate(prose.split("\n"), 1):
        if re.fullmatch(r" {0,3}\|?(?:\s*:?-+:?\s*\|)+(?:\s*:?-+:?\s*)?", line):
            columns = len(line.strip().strip("|").split("|"))
            cells += columns
        elif columns and line.strip():
            cells += columns
        else:
            columns = 0
        if cells > MAX_CELLS:
            mistakes.append((number, f"the page has more than {MAX_CELLS} cells in its tables"))
            break

    for line, _ in lines(r"(?<![\w:\\]):[A-Za-z][\w-]*[\[{]|^\s*::+[A-Za-z]"):
        mistakes.append((line, "a word behind a colon begins a directive here. Put a backslash before the colon"))
    for line, found in lines(r"(?<!\\)\{\{(?:[^{}\n]*\}\})?", fenceless):
        named = NAMED_FILE.fullmatch(found[0])
        if not named:
            mistakes.append((line, f"the site does not know the name {found[0]}"))
        elif not in_repository(repo, named[1]):
            mistakes.append((line, f"there is no file {named[1]} in the repository"))
    for line, _ in lines(r"^ {0,3}\[(?!\^)[^\]\n]+\]:\s"):
        mistakes.append((line, "write the address of a link beside its text"))
    for line, found in lines(r"(?<![\w/\"(])(?:http://|www\.)[^\s<>)]+|(?<![\w/.])[\w.+-]+@[\w-]+\.[\w.-]+"):
        mistakes.append((line, f"{found[0]} becomes a link that does not start with https://"))

    tags = Tags(as_html(text))
    mistakes += tags.mistakes
    names = names_on(text)
    mistakes += [(line, f"the name #{name} is there twice") for line, name in tags.ids if names.count(name) > 1]

    mistakes += [(line, "a page cannot have an image") for line, _ in lines(r"(?<!\\)!\[[^\]\n]*\][(\[]")]
    links = [(prose.count("\n", 0, link.start()) + 1, text[link.start(3):link.end(3)])
             for link in LINK.finditer(prose) if not link[1]]
    for line, href in [*links, *tags.links]:
        if mistake := check_link(page, href, pages, files):
            mistakes.append((line, mistake))
    return [f"{page}:{line}: {message}" for line, message in sorted(mistakes)]


def check_link(page: str, href: str, pages: dict[str, str], files: set[str]) -> str | None:
    if NAMED_FILE.match(href):
        return None
    url = urlsplit(href)
    if url.scheme or url.netloc:
        if url.scheme != "https" or not url.netloc or "@" in url.netloc:
            return f"the link {href} has to start with https:// and name no user"
        if f"{href}/".startswith((SITE, BOOK)):
            return f"the link {href} leads to this documentation. Link to the Markdown file"
        return None
    if "?" in href.partition("#")[0]:
        return f"the link {href} has a question mark, which only a link that leaves the site can have"
    if href.startswith("/") or not (url.path or url.fragment):
        return f"the link {href!r} names no file and no heading"
    target = posixpath.normpath(posixpath.join(posixpath.dirname(page), unquote(url.path))) if url.path else page
    if target not in pages and target not in files:
        return f"the link {href} leads to no page and no file on the site"
    if url.fragment and unquote(url.fragment) not in names_on(pages.get(target, "")):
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


def write_site(repo: Path, out: Path, write_book: Callable[[Path], str]) -> str:
    """Write the pages and the list into `out`, or raise SiteError with every mistake.

    The list is written last, so a folder without one holds no finished pages.
    """
    made = write_book(out)
    site = Site(repo, out)
    shutil.rmtree(out)
    mistakes, pages = [], {}
    for page in site.pages:
        try:
            pages[page] = site.convert(page)
        except SiteError as error:
            mistakes.append(f"{page}: {error}")
    if mistakes:
        raise SiteError("\n".join(mistakes))
    listed = site_list(site)
    text = list_text(listed)
    mistakes = check_list(listed, pages, site.drawings)
    for page, content in pages.items():
        mistakes += check_page(page, content, pages, set(site.drawings), repo)
    if len(text.encode()) > MAX_PAGE_BYTES:
        mistakes.append(f"{LIST} has more than {MAX_PAGE_BYTES} bytes")
    contents = {**pages, **site.drawings, LIST: text}
    size = sum(len(content.encode()) for content in contents.values())
    if len(contents) > MAX_FILES or size > MAX_BYTES:
        mistakes.append(f"{len(contents)} files with {size} bytes. At most {MAX_FILES} with {MAX_BYTES} are possible")
    if mistakes:
        raise SiteError("\n".join(mistakes))
    for path, content in contents.items():
        (out / path).parent.mkdir(parents=True, exist_ok=True)
        (out / path).write_text(content, encoding="utf-8", newline="\n")
    large = [f"{path} {len(content.encode())}" for path, content in contents.items()
             if len(content.encode()) > SITE_PAGE_BYTES]
    return (f"generated book/site: {made}; {len(pages)} pages and {len(site.drawings)} drawings, "
            f"{size} bytes\nover the {SITE_PAGE_BYTES} bytes that the site takes today: "
            f"{', '.join(large) or 'none'}")

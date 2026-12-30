"""Record every address of the published book, and check that a build still has each of them.

    python3 tools/book/addresses.py record v0.4.1 --texts ENGINE_CHECKOUT --texts SITE_CHECKOUT
    python3 tools/book/addresses.py check [BOOK]

`record` takes the files of a release from Git, builds its book in a temporary folder with the
release's own generator and the pinned mdBook, and writes the list, published-addresses.json. It
also searches the tracked texts of that release, and of each other checkout at the commit it is at,
for links into the book. `check` compares the list with a built book, by default book/book. An
address that goes on purpose stands in removed-addresses.json, which a person writes.

Neither uses a network or the clock, so the same commits give the same list.
"""

import argparse
import io
import json
import posixpath
import re
import subprocess
import sys
import tarfile
import tempfile
from collections import Counter, defaultdict
from functools import cache
from html.parser import HTMLParser
from pathlib import Path
from typing import NamedTuple
from urllib.parse import unquote, urljoin, urlsplit

REPO = Path(__file__).resolve().parents[2]
LIST = REPO / "tools/book/published-addresses.json"
REMOVED = REPO / "tools/book/removed-addresses.json"
MDBOOK = REPO / "target/mdbook-bin/mdbook"
BASE = "https://jscott3201.github.io/open-control-library/"
START, PRINT, CONTENTS = "index.html", "print.html", "toc.html"
# mdBook writes this page itself, so every name on it that is no heading is one of its frame.
FRAME_PAGE = "404.html"

# The v0.4.1 book has 653 files. Its largest page is print.html, with 6.7 MB.
MAX_FILES = 5_000
MAX_PAGE_BYTES = 50_000_000

RELEASE = re.compile(r"v(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})")
# A repository is named by its GitHub address only. The folder of a local clone can name a person.
GITHUB = re.compile(r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
                    r"([\w-][\w.-]*/[\w.-]+?)(?:\.git)?/?", re.ASCII)
REFRESH = re.compile(r"\s*\d+\s*;\s*url\s*=\s*['\"]?([^'\"]+)", re.IGNORECASE)
HEADING = re.compile(r"h[1-6]")
COUNT = re.compile(r"-[0-9]+\Z")
LINK_INTO_BOOK = re.compile(re.escape(BASE.rstrip("/")) + r"(?![\w.-])/?([^\s\"'`<>()\[\]\\|]*)")
# Code and tests that repeat an address do not give it to a reader.
NOT_A_TEXT = (":(exclude)*tests/*", ":(exclude)tools/book/*")


class AddressError(Exception):
    """A message for the person who runs the command."""


class Heading(NamedTuple):
    level: int
    text: str
    id: str | None      # as mdBook wrote it, which a link can fail to reach
    name: str | None    # one that leads to it: its id, or a link that a person put before it


class Page(HTMLParser):
    """The names on one page that a link can use, and what the page links to or shows."""

    def __init__(self, text: str):
        super().__init__()
        self.other, self.links, self.terms = [], [], []
        self.outline: list[Heading] = []        # every heading, in the order of the page
        self.leads: dict[str, int | None] = {}  # a name: the heading in the outline it leads to
        self.open, self.waiting = None, []
        self.put: int | None = None     # where the last link that a person put at the next heading is in `other`
        self.feed(text)
        self.close()
        self.finish()
        self.settle()
        self.headings = {heading.name: [heading.level, heading.text] for heading in self.outline if heading.name}

    def settle(self):
        """The names since the last text stand in the section above them, not at a new heading."""
        for name in self.waiting:
            self.leads[name] = len(self.outline) - 1 if self.outline else None
        self.waiting, self.put = [], None

    def finish(self):
        """The end of a heading. Its id can stand on the page before it, put there by a person to keep
        an old link. Then the heading has the last link that a person put at it, or no name."""
        if self.open is None:
            return
        level, text, name, reached = self.open
        self.open = None
        if reached:
            name_of = name
        else:
            name_of = None if self.put is None else self.other.pop(self.put)
        self.put = None
        self.outline.append(Heading(level, " ".join(text.split()), name, name_of))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        names = [attrs.get("id"), attrs.get("name") if tag == "a" else None]
        # A name that is empty leads nowhere, and a second one with the same name is never reached.
        names = [name for name in dict.fromkeys(names) if name and name not in self.leads]
        if HEADING.fullmatch(tag):
            self.finish()
            self.open = [int(tag[1]), "", attrs.get("id"), bool(names)]
            for name in [*self.waiting, *names]:
                self.leads[name] = len(self.outline)
            self.waiting = []
        else:
            for name in names:
                if tag == "a":
                    self.put = len(self.other)
                self.other.append(name)
                self.leads[name] = len(self.outline)
                if self.open is None:
                    self.waiting.append(name)
            if tag == "dt" and attrs.get("id"):
                self.terms.append(attrs["id"])
        self.links += [attrs[key] for key in ("href", "src") if attrs.get(key) is not None]
        if tag == "meta" and (attrs.get("http-equiv") or "").lower() == "refresh":
            if found := REFRESH.match(attrs.get("content") or ""):
                self.links.append(found[1])

    def handle_data(self, data):
        if self.open is not None:
            self.open[1] += data
        elif data.strip():
            self.settle()

    def handle_endtag(self, tag):
        if HEADING.fullmatch(tag):
            self.finish()


def target(page: str, link: str):
    """The path in the book and the heading that a link on a page leads to, or None outside it."""
    try:
        url = urlsplit(urljoin(BASE + page, link.strip()))
    except ValueError:
        return None
    base = urlsplit(BASE)
    if (url.scheme, url.netloc) != (base.scheme, base.netloc):
        return None
    path = posixpath.normpath(unquote(url.path)) + ("/" if url.path.endswith("/") else "")
    if path + "/" == base.path:
        path = base.path
    if not path.startswith(base.path):
        return None
    path = path[len(base.path):]
    return (path + START if path == "" or path.endswith("/") else path), unquote(url.fragment)


def targets(page: str, content: Page) -> list[str]:
    """The addresses in the book that a page which only forwards leads to, each once."""
    found = [target(page, link) for link in content.links]
    return list(dict.fromkeys(path + (f"#{name}" if name else "") for path, name in filter(None, found)))


def read_book(book: Path):
    """Every page of a built book, parsed, and the path of every other file."""
    if not (book / START).is_file():
        raise AddressError(f"{book} holds no built book. Generate and build it first")
    pages, files = {}, []
    paths = sorted(book.rglob("*"))
    if len(paths) > MAX_FILES:
        raise AddressError(f"{book} has more than {MAX_FILES} files")
    for path in paths:
        name = path.relative_to(book).as_posix()
        if path.is_symlink():
            raise AddressError(f"{name} is a symbolic link")
        if path.is_dir():
            continue
        if not path.is_file():
            raise AddressError(f"{name} is not a regular file")
        if path.suffix != ".html":
            files.append(name)
            continue
        if path.stat().st_size > MAX_PAGE_BYTES:
            raise AddressError(f"{name} has more than {MAX_PAGE_BYTES} bytes")
        try:
            pages[name] = Page(path.read_text(encoding="utf-8"))
        except UnicodeDecodeError as error:
            raise AddressError(f"{name} is not UTF-8") from error
        # mdBook gives a term a name too, and a term above a heading takes the name of that heading.
        if pages[name].terms and name != PRINT:
            raise AddressError(f"{name} has a definition list, with the term #{pages[name].terms[0]}. Its terms "
                               "take the names of headings. Write a table or a list")
    refuse_without_link(pages)
    return pages, files


def refuse_without_link(pages: dict):
    """Refuse a heading of the text that no link leads to, because nothing shows what stands below it.

    The page that shows the names of the frame has its headings too, each once. Those of the page that
    prints all are the headings of the others.
    """
    if FRAME_PAGE not in pages:
        return
    frame = Counter(heading[:2] for heading in pages[FRAME_PAGE].outline if heading.name is None)
    for name, page in pages.items():
        without = Counter(heading[:2] for heading in page.outline if heading.name is None) - frame
        if without and name != PRINT:
            raise AddressError(f"{name}: no link leads to the heading {next(iter(without))[1]!r}, so a heading below it "
                               'looks as if it stood below the one before. Put <a id="a-new-name"></a> on a line '
                               "before it, or {#a-new-name} behind its text")


def print_places(pages: dict) -> dict:
    """Where each heading of the page that prints the whole book stands on a page of its own.

    That page repeats the chapters in the order of the contents, and mdBook adds a count to a name
    that it had before, so `test-vectors-47` moves to another rule with every new heading before it.
    """
    if CONTENTS not in pages:
        raise AddressError(f"{CONTENTS} is missing. It gives the order of the chapters that {PRINT} repeats")
    chapters = dict.fromkeys(
        found[0] for link in pages[CONTENTS].links if (found := target(CONTENTS, link))
    )
    # Only a heading of the text has an id. Those of mdBook's frame have none, and stand there once.
    own = [(name, heading) for name in chapters if name in pages for heading in pages[name].outline
           if heading.id is not None]
    printed = [heading for heading in pages[PRINT].outline if heading.id is not None]
    if [heading[:2] for _, heading in own] != [heading[:2] for heading in printed]:
        first = {name: heading.level for name, heading in reversed(own)}
        for name in chapters:
            if name in pages and first.get(name) != 1:
                raise AddressError(f"{name}: the first heading has to be the title of the page, # and its text. mdBook "
                                   f"gives the page another title on {PRINT}, so its headings are not the same there")
        raise AddressError(f"{PRINT} does not repeat the headings of the chapters in their order")
    return {there.name: f"{page}#{heading.name}" for there, (page, heading) in zip(printed, own) if there.name}


def only_forwards(name: str, framed: bool) -> bool:
    """mdBook gives every page of the book its frame, except the list of contents in it."""
    return not framed and name != CONTENTS


def describe(book: Path, source: Path) -> dict:
    """The addresses of a built book. `source` is the folder that it was built from."""
    pages, files = read_book(book)
    if FRAME_PAGE not in pages:
        raise AddressError(f"{book} has no {FRAME_PAGE}, which shows the names of mdBook's frame")
    frame = pages[FRAME_PAGE].other
    linked = {found[0] for page, content in pages.items() for link in content.links
              if (found := target(page, link))}
    recorded = {}
    for name, page in pages.items():
        framed = bool(frame) and set(frame) <= set(page.other)
        recorded[name] = {
            "frame": framed,
            "headings": print_places(pages) if name == PRINT else page.headings,
            "other": [other for other in page.other if not framed or other not in frame],
        }
        if only_forwards(name, framed):
            recorded[name]["to"] = targets(name, page)
    # The rest is no page's: styles, scripts, fonts, icons and the licences of fonts and scripts.
    ours = [name for name in files if (source / name).is_file()]
    return {
        "frame": frame,
        "pages": recorded,
        "files": {
            "linked": [name for name in ours if name in linked],
            "not_linked": [name for name in ours if name not in linked],
        },
    }


def links_into_book(text: str) -> list[str]:
    """The addresses below the start of the book that a text gives, each once."""
    return sorted({found.rstrip(".,;:") for found in LINK_INTO_BOOK.findall(text)})


def git(root: Path, *args: str, empty_is=()) -> bytes:
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=False)
    if done.returncode in empty_is:
        return b""
    if done.returncode:
        raise AddressError(f"git {args[0]}: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout


def given_by(root: Path, ref: str):
    """The repository of a checkout and the links into the book that its tracked texts have."""
    if git(root, "rev-parse", "--show-prefix").strip():
        raise AddressError(f"{root} is a folder in a checkout. Give the top of the checkout")
    commit = git(root, "rev-parse", "--verify", f"{ref}^{{commit}}").decode().strip()
    # The line in the configuration, which `git remote get-url` could rewrite.
    origin = git(root, "config", "--get", "remote.origin.url", empty_is=(1,)).decode().strip()
    name = GITHUB.fullmatch(origin)
    if not name:
        raise AddressError(f"the origin of {root} is not a repository on GitHub, so it has no name "
                           "for the list: git remote set-url origin https://github.com/OWNER/NAME.git")
    found = git(root, "grep", "-l", "-z", "-I", "-F", BASE.rstrip("/"), commit, "--", ".",
                *NOT_A_TEXT, empty_is=(1,))
    texts = {}
    for entry in found.split(b"\0"):
        path = entry.partition(b":")[2].decode(errors="backslashreplace")
        text = git(root, "show", entry.decode(errors="surrogateescape")) if entry else b""
        if links := links_into_book(text.decode(errors="replace")):
            texts[path] = links
            try:
                text.decode()
            except UnicodeDecodeError:
                print(f"{name[1]}: {path} is not UTF-8, and was read with \ufffd in the place of what is wrong")
    return name[1], {"commit": commit, "texts": dict(sorted(texts.items()))}


def run(command: list[str], where: Path):
    try:
        done = subprocess.run(command, cwd=where, capture_output=True, text=True, errors="replace", check=False)
    except OSError as error:
        raise AddressError(f"cannot run {command[0]}: {error.strerror}") from error
    if done.returncode:
        raise AddressError(f"{Path(command[-1]).name}: {done.stdout}{done.stderr}".strip())
    return done.stdout


def all_given(givers, before) -> dict:
    """The texts of each repository, once, with every repository that the list had before."""
    given = {}
    for repository, giver in givers:
        if repository in given:
            raise AddressError(f"two checkouts are of {repository}")
        given[repository] = giver
    if lacking := [repository for repository in before if repository not in given]:
        raise AddressError(f"the list has the texts of {', '.join(lacking)}. Give a checkout of each "
                           "with --texts")
    return given


def record(release: str, checkouts: list[Path], mdbook: Path, before=()) -> tuple[dict, list[str]]:
    """The list of a release, and what its texts give that its book does not have."""
    if not RELEASE.fullmatch(release):
        raise AddressError(f"{release} is not a release tag, vMAJOR.MINOR.PATCH")
    commit = git(REPO, "rev-parse", "--verify", "--quiet", f"refs/tags/{release}^{{commit}}",
                 empty_is=(1,)).decode().strip()
    if not commit:
        raise AddressError(f"there is no tag {release} here. Fetch it first: git fetch origin --tags")
    given = all_given([given_by(REPO, commit), *(given_by(path, "HEAD") for path in checkouts)], before)
    if not mdbook.is_file():
        raise AddressError("mdBook is missing: bash tools/book/install-mdbook.sh")
    with tempfile.TemporaryDirectory(prefix="ocl-book-") as folder:
        tree = Path(folder)
        with tarfile.open(fileobj=io.BytesIO(git(REPO, "archive", commit))) as archive:
            archive.extractall(tree, filter="data")
        if not all((tree / name).is_file() for name in ("tools/book/mdbook-version", "tools/book/generate.py")):
            raise AddressError(f"{release} has no book that this command can build")
        wanted = (tree / "tools/book/mdbook-version").read_text(encoding="utf-8").strip()
        installed = (run([str(mdbook), "--version"], tree).split() or ["another program"])[-1]
        if installed.lstrip("v") != wanted.lstrip("v"):
            raise AddressError(f"{release} was built with mdBook {wanted}, and {installed} is here")
        run([sys.executable, "tools/book/generate.py"], tree)
        run([str(mdbook), "build", "book"], tree)
        addresses = describe(tree / "book/book", tree / "book/src")
    recorded = {"release": release, "commit": commit, "base": BASE, "given": given, **addresses}
    return recorded, leave_out(recorded)


def leave_out(recorded: dict) -> list[str]:
    """Take out what the texts give and the book of the release does not have, and say what it was.

    Such a link never led anywhere, and the text is fixed in the tag. No build could make it good.
    """
    left_out = []
    for repository, giver in recorded["given"].items():
        kept = {}
        for text, given in giver["texts"].items():
            kept[text] = [address for address in given if gives_a_place(recorded, address)]
            left_out += [f"{repository}: {text} gives {address!r}" for address in given if address not in kept[text]]
        giver["texts"] = {text: given for text, given in kept.items() if given}
    return left_out


def gives_a_place(recorded: dict, address: str) -> bool:
    place = place_of(recorded, address)
    if place is None or not place[1]:
        return place is not None
    entry = recorded["pages"].get(place[0])
    return entry is not None and (place[1] in entry["headings"] or place[1] in entry["other"]
                                  or entry["frame"] and place[1] in recorded["frame"])


def as_text(value: dict) -> str:
    """JSON with one line for each page, file, text and heading of the page that prints all."""
    def line(item):
        return json.dumps(item, ensure_ascii=False)

    def block(items, indent):
        pad = " " * indent
        return "{\n" + ",\n".join(f"{pad}  {line(k)}: {v}" for k, v in items) + f"\n{pad}}}"

    def page(name, entry):
        if name != PRINT:
            return line(entry)
        headings = block([(k, line(v)) for k, v in entry["headings"].items()], 6)
        return block([(k, headings if k == "headings" else line(v)) for k, v in entry.items()], 4)

    parts = []
    for key, item in value.items():
        if key == "pages":
            parts.append((key, block([(k, page(k, v)) for k, v in item.items()], 2)))
        elif key in ("files", "given"):
            parts.append((key, json.dumps(item, indent=2, ensure_ascii=False).replace("\n", "\n  ")))
        else:
            parts.append((key, line(item)))
    return block(parts, 0) + "\n"


def place_of(recorded: dict, address: str):
    """The recorded page or file and the name on it that an address from elsewhere leads to."""
    found = target(START, address)
    if found is None:
        return None
    path, name = found
    known = {*recorded["pages"], *recorded["files"]["linked"], *recorded["files"]["not_linked"]}
    # GitHub Pages also serves /a.html for /a, and /a/index.html for /a.
    for candidate in (path, f"{path}.html", f"{path}/{START}"):
        if candidate in known:
            return candidate, name
    return None


class Loss(NamedTuple):
    """What a build no longer has. An entry for the address, or for its page, accounts for it."""
    address: str
    message: str


def same_text(text: str) -> str:
    """Two headings of this text get one name, which mdBook then numbers."""
    return "".join(filter(str.isalnum, text.lower()))


def above(levels: list[int]) -> list[int | None]:
    """For each heading of a page the one that it stands below, or None."""
    found, path = [], []
    for index, level in enumerate(levels):
        while path and levels[path[-1]] >= level:
            path.pop()
        found.append(path[-1] if path else None)
        path.append(index)
    return found


def is_from_text(heading: Heading, name: str) -> bool:
    """Whether mdBook made this name from the text of the heading. Any other a person put there."""
    return name == heading.id and same_text(heading.text) in (same_text(name), same_text(COUNT.sub("", name)))


def title(levels: list[int]) -> int | None:
    """The heading that every other one on the page stands below."""
    return 0 if levels and all(level > levels[0] for level in levels[1:]) else None


def led_elsewhere(path: str, entry: dict, page: Page, instead: dict) -> list[Loss]:
    """Heading links that exist and lead to another heading than before.

    mdBook makes a name from the text and numbers the headings of one text in their order, so a new
    heading, or one less, hands names on. A name has to lead to a heading of its text below the same
    heading as before, unless someone put the name there by hand. Two of one text below one heading
    cannot be told apart, so there their number has to stay too.
    `instead` has the name that a reader of a removed one on this page is sent to. A name that the page
    did not have before is the heading with a new text, its own name is the heading at a new place,
    and any other is another section.
    """
    ids, headings = list(entry["headings"]), list(entry["headings"].values())
    texts, levels = [same_text(text) for _, text in headings], [level for level, _ in headings]
    parents = above(levels)
    # The list has the headings with a name, so only these are compared.
    named = [index for index, heading in enumerate(page.outline) if heading.name]
    new_levels = [page.outline[index].level for index in named]
    over = {index: None if up is None else named[up] for index, up in zip(named, above(new_levels))}
    now_there, before, everywhere = defaultdict(set), defaultdict(list), defaultdict(list)
    for index, up in over.items():
        text = same_text(page.outline[index].text)
        now_there[text, up].add(index)
        everywhere[text].append(index)
    for index, parent in enumerate(parents):
        before[texts[index], parent].append(index)
    old = Counter(texts)
    lost, elsewhere = [], set()

    def place(index):
        """Where a recorded heading is now: its index, or -1 when it is gone or not known to be the same."""
        if index is None:
            return None
        to, now = instead.get(ids[index]), page.leads.get(ids[index])
        if to is not None and (to == ids[index] or to not in entry["headings"]):
            return page.leads.get(to, -1)
        if now is not None:
            return -1 if index in elsewhere else now
        if to is None and old[texts[index]] == len(everywhere[texts[index]]) == 1:
            return everywhere[texts[index]][0]      # Only its name is gone, and that is a message of its own.
        return named[0] if index == title(levels) == title(new_levels) else -1

    @cache
    def section_of(text, parent):
        """Where the heading above is now, or -1 when it does not have the same headings of this text."""
        there = place(parent)
        twins = [page.leads.get(ids[twin]) for twin in before[text, parent]]
        one_each = None not in twins and len(set(twins)) == len(twins)
        return there if one_each and now_there[text, there] <= set(twins) else -1

    for index, name in enumerate(ids):
        text, parent, now = texts[index], parents[index], page.leads.get(name)
        if now is None or not is_from_text(page.outline[now], name):
            continue
        if over[now] == section_of(text, parent) and same_text(page.outline[now].text) == text:
            continue
        elsewhere.add(index)
        was = repr(headings[index][1]) + ("" if parent is None else f" below {headings[parent][1]!r}")
        where = repr(page.outline[now].text)
        where += "" if over[now] is None else f" below {page.outline[over[now]].text!r}"
        lost.append(Loss(f"{path}#{name}", f"heading link {path}#{name} led to {was}, and leads to {where} now"
                         + (", which may be another one" if where == was else "")))
    return lost


def frame_of(pages: dict) -> list[str]:
    """The names of mdBook's frame in a build. Without its own page they are not known."""
    return pages[FRAME_PAGE].other if FRAME_PAGE in pages else []


def pages_in_frame(recorded: dict, pages: dict) -> set[str]:
    """The pages of a build that mdBook made. A page that only forwards has nothing of its frame."""
    frame = {*recorded["frame"], *frame_of(pages)}
    return {path for path, page in pages.items() if frame & set(page.leads)}


def losses(recorded: dict, pages: dict, files: list[str], instead=None, frame_gone=()) -> list[Loss]:
    """Every recorded address that a build no longer has, or that leads elsewhere in it."""
    lost = []
    present, framed = {*pages, *files}, pages_in_frame(recorded, pages)
    frame = [name for name in recorded["frame"] if name not in frame_gone]
    if built := frame_of(pages):
        if away := [name for name in frame if name not in built]:
            lost.append(Loss("", f"{len(away)} of the {len(recorded['frame'])} names of mdBook's frame are "
                                 "gone from every page. When mdBook was updated on purpose, add them to "
                                 f"frame_gone in {REMOVED.name}: {json.dumps(away)}"))
        frame = [name for name in frame if name in built]
    for path, entry in recorded["pages"].items():
        if path not in pages:
            lost.append(Loss(path, f"page {path} is gone"))
            continue
        leads = pages[path].leads
        if entry["frame"]:
            away = [name for name in frame if name not in leads]
            if path not in framed:
                lost.append(Loss(path, f"page {path} only forwards now, without mdBook's frame"))
            elif away:
                lost.append(Loss("", f"{len(away)} of the {len(recorded['frame'])} names of mdBook's frame are gone "
                                     f"from {path}: {', '.join(away[:3])}{', …' if away[3:] else ''}"))
        elif "to" in entry and not set(entry["to"]) & set(now := targets(path, pages[path])):
            lost.append(Loss(path, f"page {path} led to {', '.join(entry['to'])}, and leads to "
                                   f"{', '.join(now) or 'nothing'} now"))
        lost += [Loss(own_address(recorded, path, name), f"name {path}#{name} is gone")
                 for name in entry["other"] if name not in leads]
        if path != PRINT:
            lost += [Loss(f"{path}#{name}", f"name {path}#{name} was put there by hand, and is now the one that mdBook "
                          f"gives to the heading {pages[path].headings[name][1]!r}")
                     for name in entry["other"] if name in pages[path].headings
                     and is_from_text(pages[path].outline[leads[name]], name)]
            lost += [Loss(f"{path}#{name}", f"heading link {path}#{name} is gone")
                     for name in entry["headings"] if name not in leads]
            lost += led_elsewhere(path, entry, pages[path], (instead or {}).get(path, {}))
            continue
        for name, place in entry["headings"].items():
            page, _, own = place.partition("#")
            # A name with a count moves with every heading before it. Its text has to have a place.
            if name == own and name not in leads:
                lost.append(Loss(place, f"heading link {path}#{name} is gone"))
            elif page not in pages or own and own not in pages[page].leads:
                lost.append(Loss(place, f"heading link {path}#{name} is gone, because {place} is"))
    for kind in ("linked", "not_linked"):
        lost += [Loss(name, f"file {name} is gone") for name in recorded["files"][kind]
                 if name not in present]
    for repository, giver in recorded["given"].items():
        for text, addresses in giver["texts"].items():
            for address in addresses:
                says = f"{repository}: {text} gives {address!r}"
                place = place_of(recorded, address)
                if place is None:
                    lost.append(Loss("", f"{says}, which the list does not have"))
                elif place[0] not in present:
                    lost.append(Loss(place[0], f"{says}, which is gone"))
                elif place[1] and (place[0] not in pages or place[1] not in pages[place[0]].leads):
                    lost.append(Loss("#".join(place), f"{says}, a heading that is gone"))
    # A page that forwards to nothing is a fault of the build, and no entry accounts for it.
    for path, page in pages.items():
        if only_forwards(path, path in framed):
            leads_to = targets(path, page)
            lost += [Loss("", f"page {path} leads to {to}, which this build does not have")
                     for to in leads_to if not is_there(to, pages, present)]
            if not leads_to:
                lost.append(Loss("", f"page {path} is not a page of mdBook and leads nowhere"))
    return lost


def is_there(address: str, pages: dict, present: set) -> bool:
    path, _, name = address.partition("#")
    return path in present and (not name or path in pages and name in pages[path].leads)


def own_address(recorded: dict, path: str, name: str) -> str:
    """The address that stands for a name in the text. The page that prints all repeats those of a page."""
    if path == PRINT:
        path = next((page for page, entry in recorded["pages"].items()
                     if page != PRINT and name in entry["other"]), PRINT)
    return f"{path}#{name}"


def in_list(recorded: dict, address: str) -> bool:
    path, _, name = address.partition("#")
    if name:
        entry = recorded["pages"].get(path)
        return entry is not None and (path != PRINT and name in entry["headings"]
                                      or name in entry["other"] and own_address(recorded, path, name) == address)
    return path in recorded["pages"] or any(path in names for names in recorded["files"].values())


def once_each(pairs: list) -> dict:
    """A JSON object in which no key stands twice. Python would take the last one and say nothing."""
    value = dict(pairs)
    if len(value) < len(pairs):
        twice = next(key for key, number in Counter(key for key, _ in pairs).items() if number > 1)
        raise ValueError(f"{twice!r} stands twice in one object")
    return value


def read_json(path: Path):
    try:
        value = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=once_each)
        json.dumps(value, ensure_ascii=False).encode()  # Half of a surrogate pair cannot be printed.
    except (OSError, ValueError, RecursionError) as error:
        raise AddressError(f"cannot read {path.name}: {error}") from error
    return value


def are_texts(value) -> bool:
    return isinstance(value, list) and all(isinstance(one, str) for one in value)


def read_list(path: Path) -> dict:
    """The recorded list. `record` writes it, and an edit by hand can break its form."""
    def page_is_good(name, entry):
        return (set(entry) - {"to"} == {"frame", "headings", "other"} and isinstance(entry["frame"], bool)
                and are_texts(entry["other"]) and are_texts(entry.get("to", []))
                and all(isinstance(place, str) if name == PRINT else [type(one) for one in place] == [int, str]
                        for place in entry["headings"].values()))

    value = read_json(path)
    try:
        good = (set(value) == {"release", "commit", "base", "given", "frame", "pages", "files"}
                and RELEASE.fullmatch(value["release"]) and isinstance(value["commit"], str)
                and are_texts(value["frame"]) and set(value["files"]) == {"linked", "not_linked"}
                and all(map(are_texts, value["files"].values()))
                and all(isinstance(giver["commit"], str) and all(map(are_texts, giver["texts"].values()))
                        for giver in value["given"].values())
                and all(page_is_good(name, entry) for name, entry in value["pages"].items()))
    except (AttributeError, KeyError, TypeError):
        good = False
    if not good:
        raise AddressError(f"{path.name} does not have the form that `record` writes")
    return value


def read_removed(path: Path) -> tuple[list[dict], list[str]]:
    """The addresses that went on purpose, each group with the place its readers are sent to, and the
    names of mdBook's frame that went with an update of it."""
    value = read_json(path)
    if not isinstance(value, dict) or list(value) not in (["removed"], ["removed", "frame_gone"]) or (
            not isinstance(value["removed"], list)) or not are_texts(value.get("frame_gone", [])):
        raise AddressError(f'{path.name} has to be {{"removed": [ … ]}}, with "frame_gone": [ names ] behind it '
                           "when names of mdBook's frame are gone")
    seen = set()
    for number, entry in enumerate(value["removed"], 1):
        where = f"{path.name}, entry {number}"
        if not isinstance(entry, dict) or set(entry) != {"last_in", "gone", "readers_go_to"}:
            raise AddressError(f"{where}: it has exactly last_in, gone and readers_go_to")
        gone = entry["gone"]
        if not (are_texts(gone) and gone and all(gone)):
            raise AddressError(f"{where}: gone is a list of addresses in the book")
        if not isinstance(entry["last_in"], str) or not RELEASE.fullmatch(entry["last_in"]):
            raise AddressError(f"{where}: last_in is the last release that had them, vMAJOR.MINOR.PATCH")
        if not isinstance(entry["readers_go_to"], str) or not entry["readers_go_to"]:
            raise AddressError(f"{where}: readers_go_to is one address in the book")
        for one in gone:
            # It can go in more than one release: the page of a retired rule forwards, and its successor is
            # retired too. The name of a heading can come back with another heading, and go again.
            if (entry["last_in"], one) in seen:
                raise AddressError(f"{where}: {one} stands twice for {entry['last_in']}")
            seen.add((entry["last_in"], one))
    return value["removed"], value.get("frame_gone", [])


def version(release: str) -> tuple[int, ...]:
    return tuple(int(part) for part in RELEASE.fullmatch(release).groups())


def missing(recorded: dict, book: Path, removed=(), frame_gone=()) -> list[Loss]:
    """What a built book has lost without an entry that accounts for it."""
    pages, files = read_book(book)
    present, framed = {*pages, *files}, pages_in_frame(recorded, pages)
    if back := [name for name in frame_gone if name in frame_of(pages)]:
        raise AddressError(f"{REMOVED.name}: {back[0]} is not gone from mdBook's frame in this build")
    instead, accounted = {}, set()
    for entry in removed:
        to = entry["readers_go_to"]
        if not is_there(to, pages, present):
            raise AddressError(f"{REMOVED.name} sends readers to {to}, which this build does not have")
        if version(entry["last_in"]) > version(recorded["release"]):
            raise AddressError(f"{REMOVED.name} has {entry['last_in']}, and the list is of "
                               f"{recorded['release']}")
        for address in entry["gone"]:
            if entry["last_in"] != recorded["release"]:
                # Kept for the readers of an older release. A page may still be there and forward. A
                # heading is not looked for: mdBook gives a free name to the next heading of its text.
                if "#" in address:
                    continue
                if address in files or address in framed:
                    raise AddressError(f"{REMOVED.name}: {address} is in this build again")
                known = recorded["pages"].get(address)
                if in_list(recorded, address) and (known is None or known["frame"]):
                    raise AddressError(f"{REMOVED.name}: {address} was still in the book of "
                                       f"{recorded['release']}. Write that release as its last_in")
                continue
            if not in_list(recorded, address):
                raise AddressError(f"{REMOVED.name}: {address} is not in the list of {recorded['release']}"
                                   + (". Name it on its own page" if address.startswith(PRINT)
                                      else ""))
            accounted.add(address)
            path, _, name = address.partition("#")
            to_path, _, to_name = to.partition("#")
            if name and to_name and path == to_path:
                instead.setdefault(path, {})[name] = to_name
    lost = losses(recorded, pages, files, instead, frame_gone)
    # The entry that the failing check printed also names what a new name of the heading above mends.
    gone = {loss.address for loss in [*lost, *losses(recorded, pages, files)]}
    for address in sorted(accounted):
        if address in framed:
            raise AddressError(f"{REMOVED.name}: {address} is still a page of the book. Name the "
                               "headings that are gone")
        if address not in gone:
            raise AddressError(f"{REMOVED.name}: {address} is not gone from this build")
    return [loss for loss in lost
            if loss.address not in accounted and loss.address.partition("#")[0] not in accounted]


def to_record(lost: list[Loss]) -> list[str]:
    """The fewest addresses that account for all of these."""
    found = {loss.address for loss in lost} - {""}
    return sorted(one for one in found if "#" not in one or one.partition("#")[0] not in found)


def counts(recorded: dict) -> dict[str, int]:
    pages = recorded["pages"]
    own = [entry for path, entry in pages.items() if path != PRINT]
    given = [(repository, text, address) for repository, giver in recorded["given"].items()
             for text, addresses in giver["texts"].items() for address in addresses]
    return {
        "pages": len(pages),
        "pages that only forward or name a successor": sum(
            not entry["frame"] for path, entry in pages.items() if path != CONTENTS),
        f"heading links outside {PRINT}": sum(len(entry["headings"]) for entry in own),
        f"heading links on {PRINT}": len(pages.get(PRINT, {}).get("headings", ())),
        "other named links in the texts": sum(len(entry["other"]) for entry in pages.values()),
        "named links of mdBook's frame, on each framed page": len(recorded["frame"]),
        "files that a page shows or links to": len(recorded["files"]["linked"]),
        "files that no page links to": len(recorded["files"]["not_linked"]),
        "addresses that a text outside the book gives": len(given),
        "of these, on the cards of the rules": sum(
            text.startswith("faults/") and text.endswith("/card.md") for _, text, _ in given),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("record", help="write the list from a build of a release")
    one.add_argument("release", help="the tag of the release, such as v0.4.1")
    one.add_argument("--texts", action="append", default=[], type=Path, metavar="CHECKOUT",
                     help="another repository whose texts may link into the book, at its HEAD")
    one.add_argument("--mdbook", default=MDBOOK, type=Path)
    one.add_argument("--output", default=LIST, type=Path)
    two = commands.add_parser("check", help="compare the list with a built book")
    two.add_argument("book", nargs="?", default=REPO / "book/book", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "record":
            before = read_list(LIST)["given"] if LIST.is_file() else ()
            if not args.output.parent.is_dir():
                raise AddressError(f"--output: there is no folder {args.output.parent}")
            recorded, left_out = record(args.release, args.texts, args.mdbook.resolve(), before)
            args.output.write_text(as_text(recorded), encoding="utf-8")
            lost = []
        else:
            recorded, left_out = read_list(LIST), []
            lost = missing(recorded, args.book, *read_removed(REMOVED))
            if not lost and PRINT in (pages := read_book(args.book)[0]):
                print_places(pages)     # A book that cannot be recorded would stop its release.
    except (AddressError, OSError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    for repository, giver in recorded["given"].items():
        print(f"links into the book from {repository} at {giver['commit'][:8]}: "
              f"{Counter({text: len(found) for text, found in giver['texts'].items()}).total()}")
    print("\n".join(f"{number:>6}  {kind}" for kind, number in counts(recorded).items()))
    for link in left_out:
        print(f"left out: {link}, which the book of {recorded['release']} does not have")
    if lost:
        print(f"FAIL: {len(lost)} losses against the book of {recorded['release']}:")
        print("\n".join(f"  {loss.message}" for loss in lost))
        print("Keep each address: give a page or a file its old name, and put "
              '<a id="old-name"></a> before a heading that has a new one.')
        if gone := to_record(lost):
            entry = {"last_in": recorded["release"], "gone": gone, "readers_go_to": ""}
            print(f"When they go on purpose, as with a retired rule, add this to {REMOVED.name} and say "
                  "where their readers are sent.\nA section that only moved goes to its own address "
                  "(book/README.md, \"When an address goes on purpose\"):")
            print(json.dumps(entry, indent=2, ensure_ascii=False))
        return 1
    print(f"OK: every address of the book of {recorded['release']} "
          f"({'recorded' if args.command == 'record' else 'is in this build'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

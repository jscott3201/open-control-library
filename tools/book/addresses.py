"""Record every address of the published book, and check that a build still has each of them.

    python3 tools/book/addresses.py record v0.4.1 --texts ENGINE_CHECKOUT --texts SITE_CHECKOUT
    python3 tools/book/addresses.py check [BOOK]

`record` takes the files of a release from Git, builds its book in a temporary folder with the
release's own generator and the pinned mdBook, and writes the list, published-addresses.json. It
also searches the tracked texts of that release, and of each other checkout at the commit it is at,
for links into the book. `check` compares the list with a built book, by default book/book.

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
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

REPO = Path(__file__).resolve().parents[2]
LIST = REPO / "tools/book/published-addresses.json"
MDBOOK = REPO / "target/mdbook-bin/mdbook"
BASE = "https://jscott3201.github.io/open-control-library/"
START, PRINT, CONTENTS = "index.html", "print.html", "toc.html"

# The v0.4.1 book has 653 files. Its largest page is print.html, with 6.7 MB.
MAX_FILES = 5_000
MAX_PAGE_BYTES = 50_000_000

HEADING = re.compile(r"h[1-6]")
LINK_INTO_BOOK = re.compile(re.escape(BASE.rstrip("/")) + r"(?![\w.-])/?([^\s\"'`<>()\[\]\\|]*)")
# Code and tests that repeat an address do not give it to a reader.
NOT_A_TEXT = (":(exclude)*tests/*", ":(exclude)tools/book/*")


class AddressError(Exception):
    """A message for the person who runs the command."""


class Page(HTMLParser):
    """The names on one page that a link can use, and what the page links to or shows."""

    def __init__(self, text: str):
        super().__init__()
        self.headings, self.other, self.links = [], [], []
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        names = self.headings if HEADING.fullmatch(tag) else self.other
        # A name that is empty leads nowhere, and a second one with the same name is never reached.
        candidates = [(names, attrs.get("id"))]
        if tag == "a":
            candidates.append((self.other, attrs.get("name")))
        for found, name in candidates:
            if name and name not in self.headings and name not in self.other:
                found.append(name)
        self.links += [attrs[key] for key in ("href", "src") if attrs.get(key) is not None]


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
        if path.suffix != ".html":
            files.append(name)
            continue
        if path.stat().st_size > MAX_PAGE_BYTES:
            raise AddressError(f"{name} has more than {MAX_PAGE_BYTES} bytes")
        pages[name] = Page(path.read_text(encoding="utf-8"))
    return pages, files


def print_places(pages: dict) -> dict:
    """Where each heading of the page that prints the whole book stands on a page of its own.

    That page repeats the chapters in the order of the contents, and mdBook adds a count to a name
    that it had before, so `test-vectors-47` moves to another rule with every new heading before it.
    """
    chapters = dict.fromkeys(
        found[0] for link in pages[CONTENTS].links if (found := target(CONTENTS, link))
    )
    chapters = [name for name in chapters if name in pages]
    own = [(name, heading) for name in chapters for heading in pages[name].headings]
    printed = pages[PRINT].headings
    if len(own) != len(printed) or any(
        name != heading and not re.fullmatch(re.escape(heading) + r"-\d+", name)
        for name, (_, heading) in zip(printed, own)
    ):
        raise AddressError(f"{PRINT} does not repeat the headings of the chapters in their order")
    return {name: f"{page}#{heading}" for name, (page, heading) in zip(printed, own)}


def describe(book: Path, source: Path) -> dict:
    """The addresses of a built book. `source` is the folder that it was built from."""
    pages, files = read_book(book)
    frame = pages[START].other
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
    # The rest is mdBook's own: styles, scripts, fonts and icons with a checksum in their names.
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
    commit = git(root, "rev-parse", "--verify", f"{ref}^{{commit}}").decode().strip()
    origin = git(root, "remote", "get-url", "origin").decode().strip()
    name = re.search(r"[/:]([\w.-]+/[\w.-]+?)(?:\.git)?/?$", origin)
    if not name:
        raise AddressError("the origin of a checkout names no repository")
    found = git(root, "grep", "-l", "-z", "-I", "-F", BASE.rstrip("/"), commit, "--", ".",
                *NOT_A_TEXT, empty_is=(1,))
    texts = {}
    for entry in found.decode().split("\0"):
        if entry:
            path = entry.partition(":")[2]
            if links := links_into_book(git(root, "show", entry).decode("utf-8")):
                texts[path] = links
    return name[1], {"commit": commit, "texts": dict(sorted(texts.items()))}


def run(command: list[str], where: Path):
    done = subprocess.run(command, cwd=where, capture_output=True, text=True, check=False)
    if done.returncode:
        raise AddressError(f"{Path(command[-1]).name}: {done.stdout}{done.stderr}".strip())
    return done.stdout


def record(release: str, checkouts: list[Path], mdbook: Path) -> dict:
    if not re.fullmatch(r"v\d+\.\d+\.\d+", release):
        raise AddressError(f"{release} is not a release tag, vMAJOR.MINOR.PATCH")
    commit = git(REPO, "rev-parse", "--verify", f"refs/tags/{release}^{{commit}}").decode().strip()
    if not mdbook.is_file():
        raise AddressError("mdBook is missing: bash tools/book/install-mdbook.sh")
    with tempfile.TemporaryDirectory(prefix="ocl-book-") as folder:
        tree = Path(folder)
        with tarfile.open(fileobj=io.BytesIO(git(REPO, "archive", commit))) as archive:
            archive.extractall(tree, filter="data")
        wanted = (tree / "tools/book/mdbook-version").read_text(encoding="utf-8").strip()
        installed = run([str(mdbook), "--version"], tree).split()[-1]
        if installed.lstrip("v") != wanted.lstrip("v"):
            raise AddressError(f"{release} was built with mdBook {wanted}, and {installed} is here")
        run([sys.executable, "tools/book/generate.py"], tree)
        run([str(mdbook), "build", "book"], tree)
        addresses = describe(tree / "book/book", tree / "book/src")
    given = dict([given_by(REPO, commit), *(given_by(path, "HEAD") for path in checkouts)])
    return {"release": release, "commit": commit, "base": BASE, "given": given, **addresses}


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
    found = target(START, urljoin(BASE, address))
    if found is None:
        return None
    path, name = found
    known = {*recorded["pages"], *recorded["files"]["linked"], *recorded["files"]["not_linked"]}
    # GitHub Pages also serves /a.html for /a, and /a/index.html for /a.
    for candidate in (path, f"{path}.html", f"{path}/{START}"):
        if candidate in known:
            return candidate, name
    return None


def missing(recorded: dict, book: Path) -> list[str]:
    """Every recorded address that a built book no longer has, one message for each."""
    pages, files = read_book(book)
    names = {name: {*page.headings, *page.other} for name, page in pages.items()}
    lost = []
    for path, entry in recorded["pages"].items():
        if path not in names:
            lost.append(f"page {path} is gone")
            continue
        others = [*entry["other"], *(recorded["frame"] if entry["frame"] else [])]
        lost += [f"name {path}#{name} is gone" for name in others if name not in names[path]]
        if path != PRINT:
            lost += [f"heading link {path}#{name} is gone"
                     for name in entry["headings"] if name not in names[path]]
            continue
        for name, place in entry["headings"].items():
            page, _, own = place.partition("#")
            # A name with a count moves with every heading before it. Its text has to have a place.
            if name == own and name not in names[path]:
                lost.append(f"heading link {path}#{name} is gone")
            if own not in names.get(page, ()):
                lost.append(f"heading link {path}#{name} is gone, because {place} is")
    present = set(files)
    for kind in ("linked", "not_linked"):
        lost += [f"file {name} is gone" for name in recorded["files"][kind] if name not in present]
    for repository, giver in recorded["given"].items():
        for text, addresses in giver["texts"].items():
            for address in addresses:
                place = place_of(recorded, address)
                if place is None:
                    lost.append(f"{repository}: {text} gives {address!r}, which the list does not have")
                elif not (place[0] in names or place[0] in present):
                    lost.append(f"{repository}: {text} gives {address!r}, which is gone")
                elif place[1] and place[1] not in names.get(place[0], ()):
                    lost.append(f"{repository}: {text} gives {address!r}, a heading that is gone")
    return lost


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
            recorded = record(args.release, args.texts, args.mdbook.resolve())
            args.output.write_text(as_text(recorded), encoding="utf-8")
            lost = []
        else:
            recorded = json.loads(LIST.read_text(encoding="utf-8"))
            lost = missing(recorded, args.book)
    except AddressError as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    for repository, giver in recorded["given"].items():
        print(f"links into the book from {repository} at {giver['commit'][:8]}: "
              f"{Counter({text: len(found) for text, found in giver['texts'].items()}).total()}")
    print("\n".join(f"{number:>6}  {kind}" for kind, number in counts(recorded).items()))
    if lost:
        print(f"FAIL: {len(lost)} addresses of the book of {recorded['release']} are gone:")
        print("\n".join(f"  {message}" for message in lost))
        print("Keep each one: give a page or a file its old name, and put "
              '<a id="old-name"></a> before a heading that has a new one.')
        return 1
    print(f"OK: every address of the book of {recorded['release']} "
          f"({'recorded' if args.command == 'record' else 'is in this build'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

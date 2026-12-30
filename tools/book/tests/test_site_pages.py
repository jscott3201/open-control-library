import contextlib
import errno
import json
import os
import posixpath
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tracemalloc
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock
from xml.etree import ElementTree

import yaml

from tools.book import generate, plain_markdown, site_pages

PRODUCT_ROOT = Path(__file__).resolve().parents[3]
SVG = "{http://www.w3.org/2000/svg}"


def tree(folder: Path) -> dict[str, bytes]:
    return {path.relative_to(folder).as_posix(): path.read_bytes()
            for path in sorted(folder.rglob("*")) if path.is_file()}


def seen_in(source: str) -> list:
    """What an eye can see of a drawing: each element, how it looks and the words in it.

    A class is worth the attributes of its rule. This reads the rules on its own, so that a mistake
    of the generator does not hide in the comparison.
    """
    root = ElementTree.fromstring(source)
    rules = [(name.strip(" \n."), dict(one.strip().split(":", 1) for one in body.split(";") if one.strip()))
             for style in root.iter(f"{SVG}style")
             for name, _, body in (rule.partition("{") for rule in style.text.split("}")[:-1])]
    found = []
    for element in root.iter():
        if element.tag == f"{SVG}style":
            continue
        looks = dict(element.attrib)
        for name, body in rules:
            if name in element.get("class", "").split():
                looks |= body
        if font := re.fullmatch(r"(\d+ )?(\d+)px (\S+)", looks.pop("font", "")):
            looks |= {"font-weight": (font[1] or "normal").strip(), "font-size": font[2], "font-family": font[3]}
        if f'url(#{looks.get("id")})' not in source:
            looks.pop("id", None)
        words = "".join(element.itertext()) if element.tag == f"{SVG}text" else element.text or ""
        found.append((element.tag, " ".join(words.split()), {
            name: value for name, value in looks.items()
            if name not in ("class", "version", "role", "aria-label", "aria-labelledby") and "}" not in name}))
    return found


class Comparison:
    """The two outputs, each page as lines that say the same in both when the content is the same.

    What differs on purpose is brought to one form, and nothing else: where a link leads, how a
    drawing stands in the page, and the vectors, which are a copy in one and a link in the other.
    Empty lines count, because Markdown joins what they keep apart.
    """

    def __init__(self, book: dict[str, str], site: dict[str, str], drawings: dict[str, str]):
        self.book, self.site, self.drawings = book, site, drawings
        bundles = json.loads((PRODUCT_ROOT / "registry.json").read_text(encoding="utf-8"))["bundles"]
        self.bundle_of = {
            (f"{row['path']}.md" if row["kind"] == "fault" else f"routines/{row['id']}/index.md"): row["path"]
            for row in bundles}
        self.routines = {f"routines/{row['id']}": row["path"] for row in bundles if row["kind"] == "routine"}
        self.names = {}
        for form, pages, names_of in (("book", book, site_pages.book_names), ("site", site, site_pages.site_names)):
            for page, text in pages.items():
                headings = site_pages.headings_of(text)
                self.names[form, page] = {
                    name: (heading.level, site_pages.shown(heading.text), headings[:i].count(heading))
                    for i, (heading, name) in enumerate(zip(headings, names_of(headings)))}

    def heading(self, form: str, page: str, name: str):
        """A heading by its text, because its name can differ. The title is the page itself."""
        anchor = re.search(rf'^#+ <a id="{re.escape(name)}"></a>(.*)$', self.site.get(page, ""), re.MULTILINE)
        if form == "site" and anchor:
            return site_pages.shown(anchor[1])
        level, text, _ = self.names[form, page][name]
        return None if level == 1 else text

    def place(self, form: str, page: str, href: str) -> str:
        if re.match(r"[a-z]+:", href):
            return href
        if named := re.fullmatch(r"\{\{file: (\S+)\}\}(.*)", href):
            return f"file {named[1]}{named[2]}"
        path, _, name = href.partition("#")
        target = posixpath.normpath(posixpath.join(posixpath.dirname(page), path)) if path else page
        pages = self.book if form == "book" else self.site
        if target not in pages and form == "book":
            target = self.beside_the_source(page, path, target)
        if target in pages:
            return f"page {target} {self.heading(form, target, name) if name else None}"
        return f"file {target}{'#' + name if name else ''}"

    def beside_the_source(self, page: str, path: str, target: str) -> str:
        """Where a link of the book was meant to lead that is no page there."""
        if found := re.fullmatch(r"(faults/\w+/[A-Z]+-\d+)\.oce", target):
            return f"{found[1]}/graph.oce"
        if target.endswith(".svg"):
            return target
        for folder, bundle in self.routines.items():
            if target.startswith(f"{folder}/") and (PRODUCT_ROOT / bundle / target[len(folder) + 1:]).is_file():
                return bundle + target[len(folder):]
        folder = self.bundle_of.get(page, posixpath.dirname(page))
        source = posixpath.normpath(posixpath.join(folder, path))
        if source.endswith("/card.md"):
            return source.removesuffix("/card.md") + ".md"
        family = re.fullmatch(r"(faults/\w+)/README\.md", source)
        return f"{family[1]}/index.md" if family else source

    def lines(self, form: str, page: str) -> list[str]:
        text = (self.book if form == "book" else self.site)[page]
        if form == "book":
            text = re.sub(r"\[!\[([^\]\n]*)\]\(([^()\s]+)\)\]\(\2\)", r"DRAWING \1 AT \2", text)
            text = re.sub(r"(?m)^(#+ .*?) \{#[^{}\s]+\}$", r"\1", text)
            if copied := re.search(
                    r"<details><summary>vectors\.json</summary>\n\n```json\n(.*)\n```\n</details>", text, re.DOTALL):
                file = f"{self.bundle_of[page]}/vectors.json"
                if json.loads(copied[1]) != json.loads((PRODUCT_ROOT / file).read_text(encoding="utf-8")):
                    raise AssertionError(f"{page} has other vectors than {file}")
                text = text.replace(copied[0], f"[vectors.json]({{{{file: {file}}}}})")
        else:
            text = re.sub(r'<a href="([^"]+)">\n<svg role="img" aria-label="([^"]*)" (.*?</svg>)\n</a>',
                          lambda found: self.drawing(page, *found.groups()), text, flags=re.DOTALL)
            text = re.sub(r'(?m)^(#+ )<a id="[^"]+"></a>', r"\1", text).replace("\\{{", "{{")
        text = re.sub(r"\]\(((?:\{\{[^{}]*\}\}|[^()\s])+)\)",
                      lambda link: f"](=> {self.place(form, page, link[1])})", text)
        return text.split("\n")

    def drawing(self, page: str, href: str, label: str, inner: str) -> str:
        """The drawing that stands in a page has to be the one in the file that it links to."""
        same = f"<svg {inner}\n" == self.drawings.get(posixpath.join(posixpath.dirname(page), href))
        return f"DRAWING {label} AT {href}" if same else f"ANOTHER DRAWING THAN {href}"

    def differences(self) -> list[str]:
        found = [f"{page}: only in the book" for page in sorted(set(self.book) - set(self.site))]
        found += [f"{page}: only on the site" for page in
                  sorted(set(self.site) - set(self.book) - set(site_pages.OWN_PAGES))]
        for page in sorted(set(self.book) & set(self.site)):
            book, site = self.lines("book", page), self.lines("site", page)
            if book != site:
                first = next((i for i, pair in enumerate(zip(book, site)) if pair[0] != pair[1]),
                             min(len(book), len(site)))
                found.append(f"{page}: {(book + ['nothing'])[first][:80]!r} in the book, "
                             f"{(site + ['nothing'])[first][:80]!r} on the site")
        return found


# Headings, each with its name in the book and on the site. The names are those that mdBook 0.5.4 and
# the site's own parser and slugger gave on 2026-12-30, when all 1,864 and 1,871 were compared.
NAMES = (
    ("clusters.md", "CLU-05 — Zone Heating & Cooling Conflict", "clu-05", "clu-05--zone-heating--cooling-conflict"),
    ("points/ahu.md", "Supply_Air_Temperature_Sensor", "Supply_Air_Temperature_Sensor", "supply_air_temperature_sensor"),
    ("guides/routines.md", "Is the zone cooling?", "is-the-zone-cooling", "is-the-zone-cooling"),
    ("playbooks/hot-water-plant-faults.md", "Command/proof mismatch — HW-0009",
     "commandproof-mismatch--hw-0009", "commandproof-mismatch--hw-0009"),
    ("playbooks/simultaneous-hc.md", "Step 3 — On-site service (if remote fix doesn't resolve)",
     "step-3--on-site-service-if-remote-fix-doesnt-resolve", "step-3--on-site-service-if-remote-fix-doesnt-resolve"),
    ("schema.md", "`ENGINE_PIN`", "engine_pin", "engine_pin"),
    ("schema.md", "The graph: `graph.oce` and `graph.cxf.jsonld`",
     "the-graph-graphoce-and-graphcxfjsonld", "the-graph-graphoce-and-graphcxfjsonld"),
    ("schema.md", "Point dictionaries: `points/<family>.points.json`",
     "point-dictionaries-pointsfamilypointsjson", "point-dictionaries-pointsfamilypointsjson"),
    ("schema.md", "Rules", "rules-1", "rules-1"),
)


# Headings with two or more -, each with the name that mdBook 0.5.4 wrote for it on 2026-12-30.
DASHES = (
    ("a -- b", "a--b"), ("a--c", "ac"), ("a --- d", "a--d"), ("a ----- e", "a--e"), (r"a \-- f", "a----f"),
    (r"a \--- g", "a---g"), (r"a \\-- h", "a--h"), ("`a -- i` j", "a----i-j"), ("a <br>-- k", "a--k"),
    ("x [a -- l](https://example.org/a--l)", "x-a--l"), ("*a*--*m*", "am"), ("q `--` -- n", "q-----n"),
    ("a -", "a--"), ("a -- `b--c` -- o", "a--b--c--o"),
)


class OutputTests(unittest.TestCase):
    """Both outputs of this repository."""

    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        root = Path(folder.name)
        generate.write_book(root / "src")
        cls.said = "\n".join(site_pages.write_site(PRODUCT_ROOT, root / "site", generate.book_pages))
        cls.root, cls.files = root, tree(root / "site")
        cls.book = {path: content.decode() for path, content in tree(root / "src").items() if path.endswith(".md")}
        cls.summary = cls.book.pop("SUMMARY.md")
        cls.site = {path: content.decode() for path, content in cls.files.items() if path.endswith(".md")}
        cls.drawings = {path: content.decode() for path, content in cls.files.items() if path.endswith(".svg")}
        cls.listed = json.loads(cls.files["site.json"])
        cls.entries = [page for group in cls.listed["pages"] for page in group["pages"]]

    def test_both_outputs_have_the_same_content_on_every_page(self):
        self.assertEqual(Comparison(self.book, self.site, self.drawings).differences(), [])

    def test_the_comparison_finds_what_only_one_output_has(self):
        rule = "faults/ahu/AHU-0016.md"

        def changed(text, pattern):
            result, count = re.subn(pattern, "", text, count=1, flags=re.DOTALL | re.MULTILINE)
            self.assertEqual(count, 1)
            return result

        for name, pattern in (("a section", r"^## Possible Diagnoses\n.*?(?=^## )"),
                              ("a paragraph", r"(?<=^## Description\n\n).*?\n(?=\n)"),
                              ("a row", r"^\| \*\*Severity\*\* .*?\n"),
                              ("the vectors", r"^(?:<details><summary>vectors.*</details>|\[vectors\.json\].*?)$"),
                              ("an empty line", r"(?<=^## Description\n)\n"),
                              ("the drawing", r"^(?:\[!\[.*?$|<a href=\"AHU-0016\.svg\">\n<svg .*?</a>$)")):
            for form in ("book", "site"):
                with self.subTest(name=name, form=form):
                    outputs = {"book": dict(self.book), "site": dict(self.site)}
                    outputs[form][rule] = changed(outputs[form][rule], pattern)
                    found = Comparison(**outputs, drawings=self.drawings).differences()
                    self.assertEqual(len(found), 1, found)
                    self.assertTrue(found[0].startswith(f"{rule}: "), found)
        for form, message in (("book", "only on the site"), ("site", "only in the book")):
            with self.subTest(name="a rule", form=form):
                outputs = {"book": dict(self.book), "site": dict(self.site)}
                # A page that other pages link to cannot go alone, so the comparison gets the text of one that can.
                extra = "faults/ahu/AHU-9999.md"
                outputs["site" if form == "book" else "book"][extra] = "# AHU-9999\n"
                self.assertEqual(Comparison(**outputs, drawings=self.drawings).differences(), [f"{extra}: {message}"])

    def test_a_link_to_another_place_is_a_difference(self):
        page = "faults/ahu/AHU-0016.md"
        site = dict(self.site)
        self.assertIn("(../../clusters.md#clu-01)", site[page])
        site[page] = site[page].replace("(../../clusters.md#clu-01)", "(../../clusters.md#clu-02)")
        self.assertEqual(len(Comparison(self.book, site, self.drawings).differences()), 1)

    def test_another_drawing_in_a_page_than_in_its_file_is_a_difference(self):
        page = "faults/ahu/AHU-0016.md"
        for name, pattern, new in (("a word", r"(<text [^>]*>)[^<]+", r"\1Other"),
                                   ("a place", r'(<rect [^>]*?\bx=")[\d.]+', r"\g<1>1"),
                                   ("everything", r"(<svg [^>]*>)\n.*?(?=</svg>)", r"\1\n")):
            with self.subTest(name=name):
                text, count = re.subn(pattern, new, self.site[page], count=1, flags=re.DOTALL)
                self.assertEqual(count, 1)
                found = Comparison(self.book, {**self.site, page: text}, self.drawings).differences()
                self.assertEqual(len(found), 1, found)

    def test_only_the_site_has_the_page_about_the_pages(self):
        self.assertEqual(set(self.site) - set(self.book), {"documentation.md"})
        source = (PRODUCT_ROOT / "book/README.md").read_text(encoding="utf-8")
        page = self.site["documentation.md"]
        begin = "\n<!-- repository-only -->\n"
        self.assertEqual(page, source.partition(begin)[0] + "\n")
        self.assertTrue(source.endswith("\n<!-- /repository-only -->\n"))
        self.assertIn("### Addresses", page)
        self.assertNotIn("checklist", page)

    def test_the_list_has_every_page_once_in_the_order_of_the_book(self):
        order = re.findall(r"\]\(([^()]+)\)", self.summary)
        self.assertEqual([entry["file"] for entry in self.entries if entry["file"] in self.book], order)
        self.assertEqual(sorted(entry["file"] for entry in self.entries), sorted(self.site))
        self.assertEqual(sorted(self.listed["files"]), sorted(path for path in self.files if path.endswith(".svg")))
        self.assertEqual({path for path in self.files if not path.endswith((".md", ".svg"))}, {"site.json"})
        self.assertEqual(len({entry["address"] for entry in self.entries}), len(self.entries))
        self.assertEqual([group.get("label") for group in self.listed["pages"]].count(None), 1)

    def test_the_addresses_stay_as_they_were_chosen(self):
        address = {entry["file"]: entry["address"] for entry in self.entries}
        for file, chosen in {
            "index.md": "/",
            "registry.md": "/registry/",
            "schema.md": "/schema/",
            "handoff.md": "/handoff/",
            "routine-review.md": "/routine-review/",
            "clusters.md": "/clusters/",
            "documentation.md": "/documentation/",
            "guides/bindings.md": "/guides/bindings/",
            "faults/ahu/index.md": "/faults/ahu/",
            "faults/ahu/AHU-0016.md": "/faults/ahu/ahu-0016/",
            "playbooks/index.md": "/playbooks/",
            "playbooks/simultaneous-hc.md": "/playbooks/simultaneous-hc/",
            "points/ahu.md": "/points/ahu/",
            "routines/index.md": "/routines/",
            "routines/G36-05-03-ZONE-STATE/index.md": "/routines/g36-05-03-zone-state/",
            "routines/G36-05-03-ZONE-STATE/source.md": "/routines/g36-05-03-zone-state/source/",
        }.items():
            self.assertEqual(address[file], chosen)
        for file, at in address.items():
            old = "/" + file.removesuffix("index.md").removesuffix(".md").lower()
            self.assertEqual(at.rstrip("/"), old.rstrip("/"))

    def test_every_file_that_a_page_names_is_in_git(self):
        tracked = set(subprocess.run(["git", "ls-files", "-z"], cwd=PRODUCT_ROOT, capture_output=True,
                                     text=True, check=True).stdout.split("\0"))
        named = {file for text in self.site.values() for file in site_pages.NAMED_FILE.findall(text)}
        self.assertIn("faults/ahu/AHU-0016/graph.oce", named)
        self.assertEqual(named - tracked, set())

    def test_a_drawing_looks_like_its_source(self):
        registry = json.loads((PRODUCT_ROOT / "registry.json").read_text(encoding="utf-8"))
        sources = {f"{row['path']}.svg": f"{row['path']}/diagram.svg"
                   for row in registry["bundles"] if row["kind"] == "fault"}
        sources |= {f"routines/{row['id']}/{name}.svg": f"{row['path']}/{name}.svg"
                    for row in registry["bundles"] if row["kind"] == "routine" for name in ("diagram", "overview")}
        self.assertEqual(sorted(self.drawings), sorted(sources))
        for path, source in sources.items():
            with self.subTest(path=path):
                self.assertEqual(seen_in(self.drawings[path]),
                                 seen_in((PRODUCT_ROOT / source).read_text(encoding="utf-8")))

    def test_a_drawing_that_looks_different_is_found(self):
        path = "faults/ahu/AHU-0016.svg"
        for pattern, new in ((r"(<text [^>]*>)[^<]+", r"\1Other"), (r'(<rect [^>]*?\bx=")[\d.]+', r"\g<1>1"),
                             (r'fill="[^"]+"', 'fill="#123456"'), (r'font-size="[^"]+"', 'font-size="1"')):
            with self.subTest(pattern=pattern):
                changed, count = re.subn(pattern, new, self.drawings[path], count=1)
                self.assertEqual(count, 1)
                self.assertNotEqual(seen_in(changed), seen_in(self.drawings[path]))

    def test_the_names_of_headings_are_those_that_mdbook_and_the_site_give(self):
        names = site_pages.Site(PRODUCT_ROOT, {**self.book, "SUMMARY.md": ""}).names
        for page, text, old, new in NAMES:
            with self.subTest(page=page, text=text):
                heading, name = names[page][old]
                self.assertEqual((heading.text, name), (text, new))

    def test_two_hyphens_in_a_heading_are_a_dash_and_not_in_its_name(self):
        headings = site_pages.headings_of("".join(f"## {text}\n\n" for text, _ in DASHES))
        names = [name for _, name in DASHES]
        self.assertEqual(site_pages.book_names(headings), names)
        self.assertEqual(site_pages.site_names(headings), names)
        self.assertEqual([site_pages.shown(text) for text in ("a -- b", "a --- b", r"a \-- b", "`a--b`")],
                         ["a – b", "a — b", "a -- b", "a--b"])

    def test_the_command_names_the_pages_that_the_site_cannot_take_yet(self):
        large = [path for path, content in self.files.items() if len(content) > 50_000]
        self.assertIn("schema.md", large)
        for path in large:
            self.assertIn(f"{path} {len(self.files[path])}", self.said)

    def test_the_output_has_a_bound_and_nothing_is_written_beyond_it(self):
        size = len(self.files["site.json"])
        pages = generate.book_pages()
        for bound, value, message in (("MAX_FILES", 357, "358 files with .* At most 357"),
                                      ("MAX_BYTES", 5_000_000, "files with .* bytes. At most .* with 5000000"),
                                      ("MAX_LIST_BYTES", size - 1, f"site.json has {size} bytes. At most {size - 1}")):
            with self.subTest(bound=bound), mock.patch.object(site_pages, bound, value):
                out = self.root / "bounded"
                with self.assertRaisesRegex(site_pages.SiteError, message):
                    site_pages.write_site(PRODUCT_ROOT, out, lambda: pages)
                self.assertFalse(out.exists())


# Runs the command with a watch on what Python does. It stops at a network, another program or the
# clock, and prints each file that was read and each path that was changed.
WATCHED = """
import datetime, json, os, sys, time
from pathlib import Path
out, report = Path(sys.argv[1]), {"read": set(), "changed": set()}
def watch(event, args):
    if event.startswith(("socket.", "subprocess.", "os.system", "os.exec", "os.fork", "os.posix_spawn", "os.spawn", "urllib.")):
        raise SystemExit(f"refused: {event} {args}")
    # shutil.rmtree() opens each folder by its bare name, below one that it holds open.
    if event == "open" and isinstance(args[0], (str, bytes)) and not args[2] & os.O_NONBLOCK:
        writes = args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
        report["changed" if writes else "read"].add(os.path.realpath(os.fsdecode(args[0])))
    elif event in ("os.mkdir", "os.remove", "os.rmdir", "os.rename", "os.link", "os.symlink", "os.truncate", "os.chmod", "os.utime", "shutil.rmtree"):
        path = os.fsdecode(args[0]) if not isinstance(args[0], int) else ""
        # shutil.rmtree() removes names below a folder that it holds open, which it has announced.
        if os.path.isabs(path):
            report["changed"].add(os.path.realpath(path))
def no_clock(*_, **__): raise SystemExit("refused: the clock")
time.time = time.time_ns = time.localtime = time.gmtime = time.strftime = no_clock
class NoDate(datetime.date):
    today = no_clock
class NoDateTime(datetime.datetime):
    now = utcnow = today = no_clock
datetime.date, datetime.datetime = NoDate, NoDateTime
from tools.book import generate
generate.SITE = out
sys.addaudithook(watch)
code = generate.main(["--site"])
print(json.dumps({key: sorted(value) for key, value in report.items()}))
sys.exit(code)
"""


class RunTests(unittest.TestCase):
    def test_a_run_reads_the_repository_writes_its_folder_and_repeats_itself(self):
        tracked = set(subprocess.run(["git", "ls-files", "-z"], cwd=PRODUCT_ROOT, capture_output=True,
                                     text=True, check=True).stdout.split("\0"))
        python = {Path(place).resolve() for place in (sys.prefix, sys.base_prefix, *sys.path) if place}
        with tempfile.TemporaryDirectory() as folder:
            runs = []
            for number, setting in enumerate(({"PYTHONHASHSEED": "1", "TZ": "Asia/Tokyo", "LC_ALL": "C"},
                                              {"PYTHONHASHSEED": "2", "TZ": "America/Denver"})):
                out = Path(folder).resolve() / str(number) / "site"
                out.parent.mkdir()
                runs.append((out, subprocess.Popen(
                    [sys.executable, "-B", "-c", WATCHED, str(out)], cwd=PRODUCT_ROOT, text=True,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    env={"PATH": os.environ["PATH"], "PYTHONPATH": str(PRODUCT_ROOT), **setting})))
                self.addCleanup(runs[-1][1].kill)
            for out, run in runs:
                said, wrong = run.communicate(timeout=site_pages.MAX_SECONDS)
                self.assertEqual(run.returncode, 0, wrong[-2000:] + said[-2000:])
                report = json.loads(said.splitlines()[-1])
                self.assertEqual([path for path in report["changed"] if not any(
                    Path(path).is_relative_to(out.with_name(name)) for name in ("site", "site.new", "site.old"))], [])
                self.assertEqual([path.name for path in out.parent.iterdir()], ["site"])
                read = [Path(path) for path in report["read"]]
                ours = [path.relative_to(PRODUCT_ROOT).as_posix() for path in read
                        if path.is_relative_to(PRODUCT_ROOT) and "gate-venv" not in path.parts]
                self.assertIn("SCHEMA.md", ours)
                data = [path for path in ours if not path.endswith((".py", ".pyc"))]
                self.assertEqual([path for path in data if path not in tracked], [])
                # The sources that are checked for links and size are all that is read.
                self.assertEqual([path for path in data if not any(
                    Path(path).is_relative_to(source) for source in site_pages.SOURCES)], [])
                self.assertEqual([str(path) for path in read if not path.is_relative_to(PRODUCT_ROOT)
                                  and not path.is_relative_to(out.parent)
                                  and not any(path.is_relative_to(place) for place in python)], [])
            self.assertEqual(tree(runs[0][0]), tree(runs[1][0]))


class SmallSite(unittest.TestCase):
    """A repository of one rule and a few pages."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name) / "repo"
        self.pages = {"SUMMARY.md": "- [Start](index.md)\n", "faults/ahu/index.md": "# AHU\n"}
        self.write(self.repo, "registry.json", json.dumps(
            {"bundles": [{"kind": "fault", "path": "faults/ahu/AHU-0001", "id": "AHU-0001"}]}))
        for path in ("book/README.md", "faults/ahu/AHU-0001/graph.oce", "docs/note.md"):
            self.write(self.repo, path, "# X\n")
        self.write(self.repo, "faults/ahu/AHU-0001/diagram.svg",
                   '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"><rect width="9" height="9"/></svg>')

    @staticmethod
    def write(root, path, text):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")

    def convert(self, page="faults/ahu/AHU-0001.md", **pages):
        return site_pages.Site(self.repo, {**self.pages, "index.md": "# Start\n", **pages}).convert(page)

    def links(self, *hrefs, **pages):
        page = "faults/ahu/AHU-0001.md"
        text = "# Rule\n\n## A part\n\n" + "\n".join(f"[x]({href})" for href in hrefs) + "\n"
        return re.findall(r"\[x\]\((.*)\)", self.convert(page, **{page: text, **pages}))


class ConversionTests(SmallSite):
    def test_a_link_to_a_heading_takes_the_name_that_the_site_gives_it(self):
        other = ("# Start\n\n## Notes\n\n## Notes\n\n## Sensor_One {#Sensor_One}\n\n## CLU-01 — Group {#clu-01}\n\n"
                 "## ΔT > 5 K: why? `a_b`\n\n```\n## no heading\n```\n")
        self.assertEqual(
            self.links("../../index.md#notes", "../../index.md#notes-1", "../../index.md#Sensor_One",
                       "../../index.md#clu-01", "../../index.md#%CE%B4t--5-k-why-a_b", "../../index.md#start",
                       "../../index.md", "#a-part", "#rule", **{"index.md": other}),
            ["../../index.md#notes", "../../index.md#notes-1", "../../index.md#sensor_one",
             "../../index.md#clu-01", "../../index.md#δt--5-k-why-a_b", "../../index.md",
             "../../index.md", "#a-part", "AHU-0001.md"])

    def test_a_heading_keeps_its_own_name_where_the_text_does_not_give_it(self):
        page = self.convert("index.md", **{"index.md": "# S\n\n## CLU-01 — A {#clu-01}\n\n### A_b {#A_b}\n"})
        self.assertEqual(page, '# S\n\n## <a id="clu-01"></a>CLU-01 — A\n\n### A_b\n')
        self.assertEqual(site_pages.names_on(page), ("clu-01--a", "a_b", "clu-01"))

    def test_two_headings_that_changed_places_keep_their_links_when_each_has_its_own_text(self):
        for first, second, twice in (("Rules", "Rules", ["rules", "rules-1"]), ("Rules for a card", "Rules for a graph", [])):
            with self.subTest(first=first):
                names = site_pages.names_on(self.convert(
                    "index.md", **{"index.md": f"# S\n\n## {first} {{#rules-1}}\n\n## {second} {{#rules}}\n"}))
                self.assertLessEqual({"rules", "rules-1"}, set(names))
                self.assertEqual(sorted(name for name in set(names) if names.count(name) > 1), twice)

    def test_a_link_to_a_file_of_the_repository_names_it(self):
        self.assertEqual(
            self.links("AHU-0001.oce", "../../../docs/note.md", "../../../docs/note.md#part", "AHU-0001.svg",
                       "../README.md", "https://example.org/a?b#c"),
            ["{{file: faults/ahu/AHU-0001/graph.oce}}", "{{file: docs/note.md}}", "{{file: docs/note.md}}#part",
             "AHU-0001.svg", "index.md", "https://example.org/a?b#c"])

    def test_a_file_that_two_pages_link_to_is_right_on_both(self):
        self.write(self.repo, "faults/ahu/README.md", "# X\n")
        site = site_pages.Site(self.repo, {
            **self.pages, "index.md": "# S\n\n[a](docs/note.md) [b](faults/ahu/AHU-0001.svg)\n",
            "faults/ahu/index.md": "# A\n\n[a](../../docs/note.md) [b](AHU-0001.svg) [c](AHU-0001.svg)\n"})
        self.assertEqual(site.convert("index.md"), "# S\n\n[a]({{file: docs/note.md}}) [b](faults/ahu/AHU-0001.svg)\n")
        self.assertEqual(site.convert("faults/ahu/index.md"),
                         "# A\n\n[a]({{file: docs/note.md}}) [b](AHU-0001.svg) [c](AHU-0001.svg)\n")
        self.assertEqual(list(site.drawings), ["faults/ahu/AHU-0001.svg"])

    def test_a_link_in_a_form_that_is_not_read_here_is_refused_with_its_line(self):
        for link in ('[x](../../../nowhere.md "x")', "[x](../../index.md 'x')", "[x]( ../../index.md )",
                     "[x](<../../index.md>)", "[x](../../in\\dex.md)", "![x](a.svg 'x')", "[a [b](#rule)](#rule)"):
            with self.subTest(link=link), self.assertRaisesRegex(site_pages.SiteError, r"^3: write a link as \[text\]"):
                self.convert("faults/ahu/AHU-0001.md", **{"faults/ahu/AHU-0001.md": f"# Rule\n\nSee {link}.\n"})

    def test_a_link_that_leads_nowhere_or_out_of_the_repository_is_refused(self):
        self.write(self.repo.parent, "outside.md", "x")
        (self.repo / "docs/link.md").symlink_to(self.repo.parent / "outside.md")
        for href in ("../../none.md", "../../index.md#none", "#none", "../../../../outside.md",
                     "../../../docs/link.md", "../../index.md?raw", "/index.md", "none.svg", "../../../docs"):
            with self.subTest(href=href), self.assertRaises(site_pages.SiteError):
                self.links(href)

    def test_code_stays_as_it_is_and_braces_in_text_are_no_name(self):
        page = "faults/ahu/AHU-0001.md"
        code = "```sh\necho '${{ x }}' [a](none.md)\n```\n"
        text = self.convert(page, **{page: f"# Rule\n\nA `[b](none.md)` and {{{{x}}}}, `{{{{y}}}}`.\n\n{code}"})
        self.assertEqual(text, f"# Rule\n\nA `[b](none.md)` and \\{{{{x}}}}, `\\{{{{y}}}}`.\n\n{code}")
        self.assertEqual(site_pages.check_page(page, text, {page: text}, set(), self.repo), [])

    def test_a_drawing_stands_in_the_page_and_links_to_its_file(self):
        page = "faults/ahu/AHU-0001.md"
        text = self.convert(page, **{page: '# Rule\n\n[![A "b" graph](AHU-0001.svg)](AHU-0001.svg)\n'})
        self.assertIn('<a href="AHU-0001.svg">\n<svg role="img" aria-label="A &quot;b&quot; graph" xmlns=', text)
        self.assertEqual(site_pages.check_page(page, text, {page: text}, {"faults/ahu/AHU-0001.svg"}, self.repo), [])

    def test_a_part_for_the_repository_is_left_out(self):
        begin, end = "<!-- repository-only -->\n", "<!-- /repository-only -->\n"
        for text, left in ((f"a\n{begin}b\n{end}c\n", "a\nc\n"), (f"{begin}{end}a\n{begin}b\n{end}", "a\n"),
                           (f"`{begin.strip()}` and `{end.strip()}`\n", None)):
            with self.subTest(text=text):
                self.assertEqual(site_pages.for_readers(text), text if left is None else left)
        with self.assertRaisesRegex(site_pages.SiteError, "has no end"):
            site_pages.for_readers(f"a\n{begin}b\n")

    def test_a_page_without_a_place_in_the_list_or_a_description_is_refused(self):
        site = site_pages.Site(self.repo, self.pages)
        site.summary = "- [New](new.md)\n- [Clusters](clusters.md)\n"
        with self.assertRaisesRegex(site_pages.SiteError, "new.md, which is no page"):
            site_pages.site_list(site)
        site.pages["new.md"] = "# New\n"
        with self.assertRaisesRegex(site_pages.SiteError, "new.md needs a sentence in DESCRIPTIONS"):
            site_pages.site_list(site)


class DrawingTests(unittest.TestCase):
    def draw(self, inner, root=""):
        return site_pages.site_drawing(f'<svg xmlns="http://www.w3.org/2000/svg"{root}>{inner}</svg>')

    def test_a_class_becomes_attributes_and_beats_them(self):
        drawn = self.draw("<style>.a{fill:#123;stroke-width:2px}.b{font:700 12px sans-serif;fill:#456}</style>"
                          '<!-- x --><text class="a b" fill="red" id="t">1 &lt; 2</text><path class="w" d="M0 0"/>')
        self.assertIn('<text fill="#456" stroke-width="2" font-size="12" font-family="sans-serif" '
                      'font-weight="700">1 &lt; 2</text>\n<path d="M0 0"/>', drawn)

    def test_a_name_stays_only_where_the_drawing_uses_it(self):
        drawn = self.draw('<g id="node1"><marker id="end"/><path d="M0 0" marker-end="url(#end)"/></g>')
        self.assertNotIn("node1", drawn)
        self.assertIn('<marker id="end"/>', drawn)

    def test_a_drawing_cannot_grow_beyond_a_page(self):
        long, many = "b" * 9_000, '<rect class="a"/>' * 1_000
        for inner, message in ((f"<style>.a{{font-family:{long}}}</style>{many}", "more than 200000 characters"),
                               ("<g/>" * 90_000, "more than 200000 characters"),
                               ("<style>" + ".a{fill:red}" * 101 + "</style>", "has 101 styles. At most 100"),
                               (f"<style>.a{{x:{long}{long}}}</style>", "a style with 18006 characters. At most 10000"),
                               ('<rect class="' + "a " * 21 + '"/>', "<rect> with 21 classes. At most 20")):
            with self.subTest(message=message), self.assertRaisesRegex(site_pages.SiteError, message):
                self.draw(inner)

    def test_what_the_site_refuses_in_a_drawing_is_refused(self):
        for inner in ("<script>x</script>", '<image href="x.png"/>', "<a><text>x</text></a>", '<rect onclick="x"/>',
                      '<rect style="fill:red"/>', '<rect fill="url(https://example.org/x)"/>', "<foreignObject/>",
                      '<rect transform="url(x)"/>', "<style>rect{fill:red}</style>", "<style>.a{font:inherit}</style>",
                      "<g>loose</g>", "<g>", '<g xmlns="http://example.org/"/>'):
            with self.subTest(inner=inner), self.assertRaises(site_pages.SiteError):
                self.draw(inner)
        with self.assertRaisesRegex(site_pages.SiteError, "entities"):
            site_pages.site_drawing('<!DOCTYPE svg [<!ENTITY a "b">]><svg xmlns="http://www.w3.org/2000/svg"/>')


class ReaderTests(unittest.TestCase):
    """What the reader of the Markdown finds, beside what it refuses (RuleTests)."""

    def test_code_ends_where_markdown_ends_it(self):
        for text, code in ((r"\`a` b`", ["` b`"]), (r"`a\` b", [r"`a\`"]), ("``a`b`` `c`", ["``a`b``", "`c`"]),
                           ("a `b\nc` d", ["`b\nc`"]), ("\\\\`a`", ["`a`"])):
            with self.subTest(text=text):
                self.assertEqual([text[start:end] for start, end in plain_markdown.read(text).code], code)

    def test_a_link_can_have_brackets_in_pairs_and_a_picture(self):
        text = "[a [b] c](x_(1).md) [![d](e.svg)](f.md) \\[g](h.md) `[i](j.md)` [k]"
        found = [(link.image, text[slice(*link.text)], text[slice(*link.address)]) for link in plain_markdown.read(text).links]
        self.assertEqual(found, [(False, "a [b] c", "x_(1).md"), (False, "![d](e.svg)", "f.md"), (True, "d", "e.svg")])

    def test_a_heading_is_read_as_a_reader_sees_it(self):
        for line, seen in (("## A `b_c` *d* __e__ #", "A b_c d e"), ("## f_g_h \\*i\\*", "f_g_h *i*"),
                           ("## [j](k.md) <br>&amp; l", "j & l"), ("## 2 * 3 * 4", "2 * 3 * 4"), ("## a#", "a#"), ("## \\&lt; &lt;", "&lt; <"), (r"## \<a> b <c", "<a> b <c"), (r"## a\\<br>", "a\\")):
            with self.subTest(line=line):
                self.assertEqual(plain_markdown.shown(plain_markdown.heading_in(line)[1]), seen)


class LargeInputTests(SmallSite):
    """A page as large as the bound allows takes a time that grows with its size and not faster."""

    size = 190_000
    # Each of these took more than 6 seconds with the patterns of the first version.
    shapes = {
        "spaces in a heading": "# T\n\n## a" + " " * size + "b\n",
        "growing runs of backticks": "# T\n\n" + " a ".join("`" * i for i in range(1, 610)) + "\n",
        "a backtick before empty lines": "# T\n\n`" + "\n" * size,
        "elements in each other": "# T\n\n" + "<kbd>" * (size // 5) + "\n",
        "pictures that do not end": "# T\n\n" + "[![" * (size // 3) + "\n",
        # And what a reader of this kind gets wrong easily.
        "brackets": "# T\n\n" + "[" * (size // 2) + "](" * (size // 4) + "\n",
        "an address without an end": "# T\n\n[a](" + "(" * size + "\n",
        "many addresses without an end": "# T\n\n" + "[a](b" * (size // 5) + "\n",
        "braces": "# T\n\n" + "{{" * (size // 2) + "\n",
        "names that are open": "# T\n\n" + "{{file: " * (size // 8) + "\n",
        "tags that are open": "# T\n\n" + "<a " * (size // 3) + "\n",
        "comments that are open": "# T\n\n" + "<!--" * (size // 4) + "\n",
        "marks of quotes": "# T\n\n" + ">" * size + "\n",
        "marks of lists": "# T\n\n" + "- " * (size // 2) + "\n",
        "colons": "# T\n\n" + ":a" * (size // 2) + "\n",
        "backslashes": "# T\n\n" + "\\" * size + "\n",
        "asterisks in headings": "# T\n\n" + ("## " + "*a" * 240 + "\n") * (size // 490),
        "the same heading": "# T\n\n" + "## a\n" * (size // 5),
        "pipes": "# T\n\n" + "|" * size + "\n",
        "addresses": "# T\n\n" + "https://a.example/ " * (size // 19) + "\n",
        "letters before an @": "# T\n\n" + "a" * size + "\n",
        "vectors that do not end": "# T\n" + site_pages.VECTORS[0] * (size // 53) + "\n",
        "names without an end": "# T\n\n" + "[a\n" * (size // 3) + "\n",
        "asterisks in a list": "# T\n\n- ***" + " " * size + "a\n",
    }
    # And these have many mistakes, which are all found and not all shown.
    mistakes = {
        "tabs": "# T\n" + "\n\ta" * (size // 3),
        "backticks without a partner": "# T\n" + "\n\na `" * (size // 5),
        "links in another form": "# T\n\n" + "[a](b c)\n" * (size // 9),
        "links to nothing": "# T\n\n" + "[a](n)\n" * (size // 7),
        "unknown languages": "# T\n" + "\n```q\n```\n" * (size // 10),
        "pictures of nothing": "# T\n" + "\n\n[![a](x.svg)](x.svg)" * (size // 23),
    }

    def test_no_shape_of_a_page_takes_long(self):
        page = "faults/ahu/AHU-0001.md"
        for name, text in (self.shapes | self.mistakes).items():
            with self.subTest(shape=name):
                self.assertLess(len(text.encode()), site_pages.MAX_PAGE_BYTES)
                start = time.process_time()
                with site_pages.time_limit(60):
                    found = site_pages.check_page(page, text, {page: text}, set(), self.repo)
                    said = [site_pages.mistakes_on(page, found, text)]
                    try:
                        self.convert(page, **{page: text})
                    except site_pages.Unreadable as error:
                        said.append(site_pages.mistakes_on(page, error.mistakes, text))
                self.assertLess(time.process_time() - start, 5)
                self.assertLessEqual(max(map(len, said)), 101)
                if name in self.mistakes:
                    self.assertRegex(said[-1][-1], rf"^{page}: \d{{4,}} more mistakes$")

    def test_a_page_says_at_most_a_hundred_mistakes_and_how_many_more_there_are(self):
        text = "a\n" * 200
        for count, last in ((100, "p.md:100: wrong | a"), (101, "p.md: 1 more mistakes")):
            said = site_pages.mistakes_on("p.md", [(i, "wrong") for i in range(1, count + 1)], text)
            self.assertEqual(said[-1], last)
        self.assertLess(len(site_pages.mistakes_on("p.md", [(1, "w" * 9_000)], "x" * 9_000)[0]), 400)

    def test_a_page_that_is_too_large_is_refused_before_any_is_read(self):
        with mock.patch.object(site_pages, "read", side_effect=AssertionError("read")), \
                self.assertRaises(site_pages.SiteError) as error:
            self.convert("index.md", **{"index.md": "a" * 200_001, "b.md": "b" * 300_000})
        self.assertEqual(error.exception.args, ("b.md: the page has 300000 bytes. At most 200000 are possible",
                                                "index.md: the page has 200001 bytes. At most 200000 are possible"))

    def test_pages_that_are_too_large_together_are_refused_before_any_is_read(self):
        pages = {f"p{i:02}.md": "a" * 200_000 for i in range(50)}
        with mock.patch.object(site_pages, "read", side_effect=AssertionError("read")), \
                self.assertRaises(site_pages.SiteError) as error:
            self.convert("index.md", **pages)
        size = 10_000_000 + sum(len(text) for text in ("# Start\n", "# AHU\n", "# X\n"))
        self.assertEqual(error.exception.args, (
            f"the pages have {size} bytes together. At most 10000000 are possible",))

    def test_a_drawing_that_a_page_has_many_times_has_a_bound(self):
        self.write(self.repo, "faults/ahu/AHU-0001/diagram.svg",
                   f'<svg xmlns="http://www.w3.org/2000/svg"><text>{"a" * 99_000}</text></svg>')
        page = "faults/ahu/AHU-0001.md"
        picture = "[![a](AHU-0001.svg)](AHU-0001.svg)\n\n"
        self.assertGreater(len(self.convert(page, **{page: "# T\n\n" + picture * 2})), 198_000)
        with self.assertRaisesRegex(site_pages.SiteError, "^7: with this drawing, the page has more than 200000 bytes"):
            self.convert(page, **{page: "# T\n\n" + picture * 3})

    def test_no_shape_of_a_drawing_takes_long(self):
        head = '<svg xmlns="http://www.w3.org/2000/svg">'
        for name, inner in {"groups": "<g>" * 300 + "</g>" * 300, "a style": "<style>" + ".a{" * 60_000 + "</style>",
                            "a colour": f'<rect fill="{"a " * 90_000}!"/>', "words": f"<text>{' ' * 190_000}a</text>",
                            "a place": f'<rect transform="{"scale(1) " * 20_000}!"/>',
                            "styles": "<style>" + ".a{fill:red}" * 12_000 + f'</style><rect class="{"a " * 100_000}"/>',
                            }.items():
            with self.subTest(shape=name):
                start = time.process_time()
                with site_pages.time_limit(60), contextlib.suppress(site_pages.SiteError):
                    site_pages.site_drawing(f"{head}{inner}</svg>")
                self.assertLess(time.process_time() - start, 5)


class TimeLimitTests(unittest.TestCase):
    stuck = "re.match('(a+)+$', 'a' * 60 + 'b')"

    def test_a_pattern_that_is_stuck_is_stopped(self):
        start = time.monotonic()
        with self.assertRaisesRegex(site_pages.SiteError, "did not end within 0.3 seconds"):
            with site_pages.time_limit(0.3):
                re.match("(a+)+$", "a" * 60 + "b")
        self.assertLess(time.monotonic() - start, 10)

    def test_the_message_names_the_page_that_the_run_was_at(self):
        # The page is the last one, and one before it links to a heading in it.
        slow = "# Map\n\n## A\n"
        pages = {"clusters.md": "# Clusters\n\n[a](registry.md#a)\n", "registry.md": slow,
                 "SUMMARY.md": "- [Clusters](clusters.md)\n- [Map](registry.md)\n"}

        for name in ("headings_of", "tags_on", "check_page"):
            real = getattr(site_pages, name)

            def step(*args, real=real):
                time.sleep(10 if slow in args else 0)
                return real(*args)

            site_pages.names_on.cache_clear()
            site_pages.links_to.cache_clear()
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder, \
                    mock.patch.object(site_pages, "MAX_SECONDS", 2), mock.patch.object(site_pages, name, step), \
                    self.assertRaisesRegex(site_pages.SiteError, "within 2 seconds. It was at registry.md$"):
                site_pages.write_site(PRODUCT_ROOT, Path(folder).resolve() / "site", lambda: (dict(pages), ""))

    def test_a_call_that_hears_no_alarm_ends_with_the_process(self):
        code = ("import re, signal\nfrom tools.book import site_pages\nwith site_pages.time_limit(0.5):\n"
                f"    signal.pthread_sigmask(signal.SIG_BLOCK, [signal.SIGALRM])\n    {self.stuck}\n")
        run = subprocess.run([sys.executable, "-B", "-c", code], cwd=PRODUCT_ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode, 1)
        self.assertIn("Timeout", run.stderr)

    def test_the_command_has_the_limit_and_writes_nothing_after_it(self):
        def slow():
            re.match("(a+)+$", "a" * 28 + "b")      # Some seconds, so that the test ends without a limit too.
            return {}, ""

        for options in ((), ("--site",)):
            with self.subTest(options=options), tempfile.TemporaryDirectory() as folder, \
                    mock.patch.object(site_pages, "MAX_SECONDS", 0.3), \
                    mock.patch.multiple(generate, SITE=Path(folder).resolve() / "site", SRC=Path(folder).resolve() / "src",
                                        book_pages=slow, make_book=slow), redirect_stderr(StringIO()) as said:
                self.assertEqual(generate.main(list(options)), 1)
                self.assertEqual(list(Path(folder).iterdir()), [])
                self.assertEqual(said.getvalue(), "FAIL: the run did not end within 0.3 seconds\n")


class MessageTests(unittest.TestCase):
    def test_a_message_is_one_line_that_can_be_seen(self):
        for text, shown in (("a b — é |", "a b — é |"), ("a\nb\r\x1b[2K\x9b", "a\\u{a}b\\u{d}\\u{1b}[2K\\u{9b}"),
                            ("a\u202eb\u2028\u200b\ud800", "a\\u{202e}b\\u{2028}\\u{200b}\\u{d800}"),
                            ("::error::x", "\\u{3a}:error::x"), (" ::x", " \\u{3a}:x"), ("a ::x", "a ::x"),
                            ("##[group]", "#\\u{23}[group]")):
            with self.subTest(text=text):
                self.assertEqual(site_pages.one_line(text), shown)
        self.assertLess(len(site_pages.one_line("\x00" * 9_000_000)), 20_000)


class ReplaceTests(unittest.TestCase):
    """The old output stays as it is until a new one is complete."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name).resolve()
        self.out = self.repo / "site"
        self.put(self.out)
        (self.out / "old.md").write_text("old", encoding="utf-8")

    @staticmethod
    def put(folder):
        (folder / "a").mkdir(parents=True, exist_ok=True)
        (folder / "a/b.md").write_text("new", encoding="utf-8")

    def replace(self, save):
        return site_pages.replace_output(self.repo, self.out, lambda: (save, ["said"]))

    def assert_old(self):
        self.assertEqual(tree(self.repo), {"site/a/b.md": b"new", "site/old.md": b"old"})
        self.assertEqual([path.name for path in self.repo.iterdir()], ["site"])

    def test_a_new_output_takes_the_place_of_the_old_one_and_of_what_a_stopped_run_left(self):
        for left in ("site.new", "site.old"):
            (self.repo / left / "x").mkdir(parents=True)
        self.assertEqual(self.replace(self.put), ["said"])
        self.assertEqual(tree(self.repo), {"site/a/b.md": b"new"})
        self.assertEqual([path.name for path in self.repo.iterdir()], ["site"])

    def test_a_stop_while_the_new_output_is_written_leaves_the_old_one(self):
        def full(folder):
            self.put(folder)
            raise OSError(errno.ENOSPC, "No space left on device", str(folder / "c.md"))

        def slow(folder):
            self.put(folder)
            time.sleep(5)

        with self.assertRaisesRegex(site_pages.SiteError, "^site.new/c.md: No space left on device$"):
            self.replace(full)
        self.assert_old()
        with mock.patch.object(site_pages, "MAX_SECONDS", 0.2), self.assertRaisesRegex(site_pages.SiteError, "did not end"):
            self.replace(slow)
        self.assert_old()

    def test_the_old_output_comes_back_when_the_new_one_cannot_take_its_place(self):
        rename = Path.rename

        def refuse(path, to):
            if path.name == "site.new":
                raise OSError(errno.EACCES, "Permission denied", str(path))
            return rename(path, to)

        with mock.patch.object(Path, "rename", refuse), self.assertRaisesRegex(site_pages.SiteError, "Permission denied"):
            self.replace(self.put)
        self.assert_old()

    def test_a_run_that_is_killed_between_the_renames_leaves_the_old_output_for_the_next_one(self):
        rename = Path.rename
        for save, new in ((lambda folder: (_ for _ in ()).throw(OSError(errno.ENOSPC, "No space left on device")), False),
                          (self.put, True)):
            process = os.fork()
            if not process:
                def killed(path, to):
                    rename(path, to)
                    os.kill(os.getpid(), signal.SIGKILL)
                Path.rename = killed
                try:
                    self.replace(self.put)
                finally:
                    os._exit(0)
            self.assertEqual(os.waitpid(process, 0)[1], signal.SIGKILL)
            self.assertFalse(self.out.exists())
            self.assertEqual(tree(self.repo / "site.old"), {"a/b.md": b"new", "old.md": b"old"})
            with self.subTest(new=new):
                if new:
                    self.assertEqual(self.replace(save), ["said"])
                    self.assertEqual(tree(self.repo), {"site/a/b.md": b"new"})
                else:
                    with self.assertRaisesRegex(site_pages.SiteError, "No space left on device"):
                        self.replace(save)
                    self.assert_old()

    def killed(self, name, change):
        """A run in a process of its own that is killed as soon as `name` of `change` was called for it."""
        process = os.fork()
        if not process:
            try:
                change()
                self.replace(self.put)
            finally:
                os._exit(0)
        self.assertEqual(os.waitpid(process, 0)[1], signal.SIGKILL, name)

    def test_a_second_kill_before_the_new_output_is_in_place_leaves_the_old_one_too(self):
        def change():
            rename = Path.rename

            def kill(path, to):
                if (path.name, Path(to).name) == ("site.new", "site"):
                    os.kill(os.getpid(), signal.SIGKILL)
                return rename(path, to)
            Path.rename = kill

        for time_ in ("first", "second"):
            self.killed(time_, change)
            self.assertFalse(self.out.exists())
            self.assertEqual(tree(self.repo / "site.old"), {"a/b.md": b"new", "old.md": b"old"})

    def test_a_folder_that_was_partly_removed_does_not_come_back(self):
        def change():
            def kill(path, *_, **__):
                (Path(path) / "a/b.md").unlink()
                os.kill(os.getpid(), signal.SIGKILL)
            shutil.rmtree = kill

        def wrong(_):
            raise site_pages.SiteError("wrong")

        for name, make in (("after a new output", lambda: None),
                           ("of a run before", lambda: self.put(self.repo / "site.old"))):
            with self.subTest(name=name):
                make()
                self.killed(name, change)
                self.assertFalse((self.repo / "site.old").exists())
                shutil.rmtree(self.out)     # By a person.
                with self.assertRaisesRegex(site_pages.SiteError, "^wrong$"):
                    self.replace(wrong)
                self.assertEqual(list(self.repo.iterdir()), [])
                self.put(self.out)

    def test_what_cannot_be_removed_comes_after_the_result(self):
        remove = shutil.rmtree

        def stuck(name):
            def refuse(path, *more, **options):
                if Path(path).name == name:
                    raise OSError(errno.EACCES, "Permission denied", "f")
                return remove(path, *more, **options)
            return mock.patch.object(shutil, "rmtree", refuse)

        def wrong(folder):
            self.put(folder)
            raise site_pages.SiteError("first", "second")

        with stuck("site.new"), self.assertRaises(site_pages.SiteError) as error:
            self.replace(wrong)
        self.assertEqual(error.exception.args, ("first", "second"))
        self.assertEqual(error.exception.__notes__, ["site.new cannot be removed: Permission denied"])
        remove(self.repo / "site.new")
        with stuck("site.new"):
            self.assertEqual(self.replace(self.put), ["said", "site.new cannot be removed: Permission denied"])
            self.assertEqual(tree(self.out), {"a/b.md": b"new"})
            # The next one cannot make room for its own, so it changes nothing.
            with self.assertRaisesRegex(site_pages.SiteError, "^site.new cannot be removed: Permission denied$"):
                self.replace(self.put)
        self.assertEqual(sorted(path.name for path in self.repo.iterdir()), ["site", "site.new"])
        self.assertEqual(self.replace(self.put), ["said"])
        self.assertEqual([path.name for path in self.repo.iterdir()], ["site"])

    def test_a_link_that_comes_while_a_run_works_is_refused_before_the_removal(self):
        with tempfile.TemporaryDirectory() as other:
            self.put(Path(other))
            kept = self.repo.with_name(self.repo.name + "-kept")

            def folder_moved():
                self.repo.rename(kept)
                self.addCleanup(shutil.rmtree, kept)
                self.repo.symlink_to(other)

            for name, plant in (("site.new", lambda: (self.repo / "site.new").symlink_to(other)),
                                ("site.old", lambda: (self.repo / "site.old").symlink_to(other)),
                                (self.repo.name, folder_moved)):
                def make():
                    plant()
                    return self.put, ["said"]
                with self.subTest(name=name), self.assertRaisesRegex(site_pages.SiteError, "is a symbolic link. Remove it$"):
                    site_pages.replace_output(self.repo, self.out, make)
                self.assertEqual(tree(Path(other)), {"a/b.md": b"new"})
                if name != self.repo.name:
                    (self.repo / name).unlink()
                    self.assert_old()
            self.repo.unlink()

            def another_folder():
                self.repo.rename(kept.with_name(kept.name + "-2"))
                self.addCleanup(shutil.rmtree, kept.with_name(kept.name + "-2"))
                self.put(self.repo / "site.new")
                return self.put, ["said"]

            self.put(self.repo)
            with self.assertRaisesRegex(site_pages.SiteError, "became another folder while this ran$"):
                site_pages.replace_output(self.repo, self.out, another_folder)
            self.assertEqual(tree(self.repo), {"site.new/a/b.md": b"new"})

    def test_runs_that_start_while_another_one_works_are_refused(self):
        """At each of three places where a run can be, four others start. None of them changes a file."""
        script = (
            "import sys\nfrom pathlib import Path\nfrom tools.book import site_pages\n"
            "out, place, rename = Path(sys.argv[1]), sys.argv[2], Path.rename\n"
            "def stop(here):\n"
            "    if here == place:\n        print('here', flush=True)\n        sys.stdin.readline()\n"
            "def renamed(path, to):\n    rename(path, to)\n    stop(path.name)\n"
            "Path.rename = renamed\n"
            "def save(folder):\n    (folder / 'one').write_text('1')\n    stop('save')\n    (folder / 'two').write_text('2')\n"
            "def make():\n    stop('make')\n    return save, ['said']\n"
            "try:\n    print(*site_pages.replace_output(out.parents[1], out, make))\n"
            "except site_pages.SiteError as error:\n    print(error)\n    sys.exit(1)\n")

        def start(place):
            run = subprocess.Popen([sys.executable, "-B", "-c", script, str(self.out), place], cwd=PRODUCT_ROOT,
                                   text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            self.addCleanup(run.communicate)
            self.addCleanup(run.kill)
            return run

        for place in ("make", "save", "site"):
            with self.subTest(place=place):
                first = start(place)
                self.assertEqual(first.stdout.readline(), "here\n")
                before = tree(self.repo)
                others = [start("") for _ in range(4)]
                for run in others:
                    self.assertEqual(run.communicate(timeout=60)[0],
                                     f"another run writes into {self.repo.name}. Start this one again when it has ended\n")
                    self.assertEqual(run.returncode, 1)
                self.assertEqual(tree(self.repo), before)
                self.assertEqual(first.communicate("\n", timeout=60)[0], "said\n")
                self.assertEqual(first.returncode, 0)
                self.assertEqual(tree(self.repo), {"site/one": b"1", "site/two": b"2"})

    def test_a_folder_beside_it_that_is_a_link_is_refused(self):
        with tempfile.TemporaryDirectory() as other:
            self.put(Path(other))
            for name in ("site.new", "site.old"):
                (self.repo / name).symlink_to(other)
                with self.assertRaisesRegex(site_pages.SiteError, f"^{name} is a symbolic link. Remove it$"):
                    self.replace(self.put)
                (self.repo / name).unlink()
            self.assertEqual(tree(Path(other)), {"a/b.md": b"new"})
        self.assert_old()


class ChangedRepositoryTests(unittest.TestCase):
    """The command in a copy of the sources, with one of them changed."""

    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.outside = Path(folder.name).resolve()
        cls.repo = cls.outside / "repo"
        for source in (*site_pages.SOURCES, "ENGINE_PIN"):
            (cls.repo / source).parent.mkdir(parents=True, exist_ok=True)
            copy = shutil.copytree if (PRODUCT_ROOT / source).is_dir() else shutil.copyfile
            copy(PRODUCT_ROOT / source, cls.repo / source)
        (cls.outside / "secret.md").write_text("# Secret\n", encoding="utf-8")

    def run_command(self, *options):
        """Run it with the folders of the copy, and give its result and what it says."""
        with mock.patch.multiple(generate, REPO=self.repo, SRC=self.repo / "book/src", SITE=self.repo / "book/site"), \
                redirect_stderr(StringIO()) as wrong, redirect_stdout(StringIO()) as self.printed:
            return generate.main(list(options)), wrong.getvalue()

    def changed_json(self, path, change):
        """Put a changed copy of a JSON file in its place."""
        value = json.loads((self.repo / path).read_text(encoding="utf-8"))
        value = change(value) or value
        return self.changed(path, lambda at, _: at.write_text(json.dumps(value), encoding="utf-8"))

    def changed_card(self, path="faults/ahu/AHU-0016/card.md", **fields):
        front, body = (self.repo / path).read_text(encoding="utf-8")[4:].split("\n---\n", 1)
        front = json.dumps(yaml.safe_load(front) | fields, default=str)
        return self.changed(path, lambda at, _: at.write_text(f"---\n{front}\n---\n{body}", encoding="utf-8"))

    def test_a_source_cannot_write_a_line_of_the_command(self):
        card, drawing = "faults/ahu/AHU-0016/card.md", "faults/ahu/AHU-0016/diagram.svg"
        false = "generated book/site: 212 pages and 145 drawings"
        false_name = false.replace("/", " ")
        lines = f"&#10;{false}&#10;::stop-commands::x!"
        words = (self.repo / card).read_text(encoding="utf-8")

        def link(at, kept):
            shutil.copytree(kept, at)
            (at / f"a\n{false_name}\n::stop-commands::x").symlink_to("none")

        for name, path, make, both, shown in (
                ("a card", card, lambda at, _: at.write_text(f"{words}\n\x1b[2K\x1b[G{false} [x](no.md)\n", encoding="utf-8"),
                 False, "\\u{1b}[2K\\u{1b}[G" + false),
                ("a drawing", drawing, lambda at, _: at.write_text(
                    f'<svg xmlns="http://www.w3.org/2000/svg"><rect fill="{lines}"/></svg>', encoding="utf-8"),
                 False, f"\\u{{a}}{false}\\u{{a}}::stop-commands::x!"),
                ("a name", "faults/ahu/AHU-0016", link, True, f"a\\u{{a}}{false_name}\\u{{a}}::stop-commands::x is a symbolic link")):
            for options in ((), ("--site",)) if both else (("--site",),):
                with self.subTest(name=name, options=options), self.changed(path, make):
                    code, said = self.run_command(*options)
                    self.assertEqual((code, self.printed.getvalue()), (1, ""))
                    self.assertIn(shown, said)
                    for line in said.removesuffix("\n").split("\n"):
                        self.assertTrue(line.startswith("FAIL: ") and line.isprintable(), line)

    def test_a_page_is_counted_while_it_is_made(self):
        def labels(value):
            value["points"].append(value["points"][0] | {"name": "A", "label": "L" * 900_000})

        def deep(value):
            value["x"] = json.loads("[" * 47 + "1" + ",1" * 280_000 + "]" * 47)

        card = self.changed_card(points=["A"] * 200)
        for name, changes, last in (
                ("a long label many times", (self.changed_json("points/ahu.points.json", labels), card), "card.md"),
                ("lists in each other", (self.changed_json("faults/ahu/AHU-0016/vectors.json", deep),), "vectors.json")):
            with contextlib.ExitStack() as stack:
                for change in changes:
                    stack.enter_context(change)
                for options in ((), ("--site",)):
                    with self.subTest(name=name, options=options):
                        tracemalloc.start()
                        try:
                            result = self.run_command(*options)
                            most = tracemalloc.get_traced_memory()[1]
                        finally:
                            tracemalloc.stop()
                        self.assertEqual(result, (1, "FAIL: faults/ahu/AHU-0016.md: the page has more than 1000000 bytes. "
                                                     f"The last file that was read for it is faults/ahu/AHU-0016/{last}\n"))
                        self.assertLess(most, 60_000_000)

    def test_each_mistake_has_its_own_line(self):
        first, second = "faults/ahu/AHU-0016/card.md", "faults/ahu/AHU-0016/vectors.json"
        with self.changed(first, lambda at, _: at.write_bytes(b"\xff")), self.changed(second, lambda at, _: at.write_bytes(b"\xff")):
            self.assertEqual(self.run_command("--site"), (1, f"FAIL: {first} is not UTF-8\nFAIL: {second} is not UTF-8\n"))

    def test_the_book_has_a_bound_for_a_page_and_for_all(self):
        book = generate.Book()
        book.write("a.md", "a" * 1_000_000)
        with self.assertRaisesRegex(site_pages.SiteError, "^b.md: the page has more than 1000000 bytes"):
            book.write("b.md", "é" * 500_001)
        for _ in range(29):
            book.write("a.md", "a" * 1_000_000)
        with self.assertRaisesRegex(site_pages.SiteError, "^c.md: the book has more than 30000000 bytes with this page$"):
            book.write("c.md", "a")

    def test_a_source_of_another_shape_is_said_in_one_line(self):
        card, vectors = "faults/ahu/AHU-0016/card.md", "faults/ahu/AHU-0016/vectors.json"
        half = "has half of a character, such as \\ud800"
        for name, change, message in (      # One at a time: each is entered and left before the next.
                ("an unknown point", self.changed_card(points=["Nope"]), f"{card}: PointResolutionError: .*Nope.* \\(tools/point_resolution.py:\\d+\\)"),
                ("a text for a map", self.changed_card(params="x"), f"{card}: AttributeError: .* \\(tools/book/generate.py:\\d+\\)"),
                ("half a character in a card", self.changed_card(name="\ud800"), re.escape(f"{card}: the front matter {half}")),
                ("half a character in JSON", self.changed_json(vectors, lambda d: d.update(x=["\ud800"])), re.escape(f"{vectors} {half}")),
                ("a list for a map", self.changed_json(vectors, lambda _: [1]), f"{vectors}: AttributeError: .*"),
                ("a point without a class", self.changed_json("points/ahu.points.json", lambda d: d["points"][0].pop("class") and None), "points/ahu.points.json.*"),
                ("a cluster without a name", self.changed_json("clusters/clusters.json", lambda _: {"clusters": [{}]}), "clusters/clusters.json: KeyError: .*"),
                ("a registry without rows", self.changed_json("registry.json", lambda _: {"a": 1}), "registry.json: KeyError: .*"),
                ("an alias of nothing", self.changed_json("tools/book/fault-aliases.json", lambda _: {"AHU-FC-001": "X"}), "tools/book/fault-aliases.json: ValueError: invalid fault redirect.*"),
                ("another list of retired ids", self.changed_json("retired-ids.json", lambda _: [1]), "retired-ids.json: .*"),
                ("a guide without a title", self.changed("book/guides/replay.md", lambda at, _: at.write_text("x\n")), "book/guides/replay.md: ValueError: replay.md: expected .*"),
                ("no introduction", self.changed("README.md", lambda *_: None), "README.md: No such file or directory")):
            with change:
                for options in ((), ("--site",)):
                    with self.subTest(name=name, options=options):
                        code, said = self.run_command(*options)
                        self.assertEqual(code, 1)
                        self.assertRegex(said, f"^FAIL: {message}\\n$")
                        self.assertEqual(said.count("\n"), 1)

    @contextlib.contextmanager
    def changed(self, path, make):
        """Put something else in the place of a file or folder, and nothing where output goes."""
        kept = self.outside / f"kept-{path.replace('/', '-')}"
        if there := (self.repo / path).exists():
            (self.repo / path).rename(kept)
        try:
            make(self.repo / path, kept)
            yield
        finally:
            for made in (self.repo / path, *(self.repo / "book" / f"{name}{end}" for name in ("site", "src")
                                             for end in ("", ".new", ".old"))):
                if made.is_dir() and not made.is_symlink():
                    shutil.rmtree(made)
                else:
                    made.unlink(missing_ok=True)
            if there:
                kept.rename(self.repo / path)

    def test_what_a_program_leaves_beside_the_sources_changes_no_output(self):
        """A picture is a source, because a page can show it, and is copied as it is."""
        def outputs():
            # The copy has no file that only a link of a page names.
            with mock.patch.object(site_pages, "in_repository", return_value=True):
                for options in ((), ("--site",)):
                    self.assertEqual(self.run_command(*options), (0, ""))
            made = tree(self.repo / "book/src"), tree(self.repo / "book/site")
            for name in ("src", "site"):
                shutil.rmtree(self.repo / "book" / name)
            return made

        def link(at):
            at.symlink_to("me@computer.1:1")

        def secret(at):
            at.symlink_to(self.outside / "secret.md")

        def data(at):
            at.write_bytes(b"\x89PNG\xff\x00")

        def folder(at):
            at.mkdir()
            for name in ("card.md", "graph.oce", "generate.pyc"):
                data(at / name)

        clean = outputs()
        folders = ("assets", "faults", "faults/ahu", "faults/ahu/AHU-0016", "playbooks", "book/guides")
        for name, files in (
                ("the Finder", [(data, f"{path}/.DS_Store") for path in folders]),
                ("an editor", [(make, f"{path}/{name}") for path in folders
                               for make, name in ((link, ".#card.md"), (secret, ".hidden.md"))]),
                ("Python", [*((folder, f"{path}/__pycache__") for path in folders), (data, "faults/ahu/tool.pyc")]),
                ("a picture", [(data, "assets/picture.png")])):
            with self.subTest(name=name):
                try:
                    for make, path in files:
                        make(self.repo / path)
                    book, site = outputs()
                finally:
                    for _, path in files:
                        at = self.repo / path
                        shutil.rmtree(at) if at.is_dir() else at.unlink(missing_ok=True)
                self.assertEqual(book.pop("assets/picture.png", None), b"\x89PNG\xff\x00" if name == "a picture" else None)
                self.assertTrue((book, site) == clean, sorted(set(book) ^ set(clean[0])))

    def test_a_hidden_dictionary_that_is_a_link_is_refused(self):
        """The common reader of the dictionaries would follow it."""
        with self.changed("points/.x.points.json", lambda at, _: at.symlink_to(self.outside / "secret.md")):
            for options in ((), ("--site",)):
                code, said = self.run_command(*options)
                self.assertEqual((code, said.split(". ")[0]), (1, "FAIL: points/.x.points.json is a symbolic link"))

    def test_the_command_names_the_folder_that_stays_after_its_mistake(self):
        card = "faults/ahu/AHU-0016/card.md"
        remove = shutil.rmtree

        def refuse(path, *more, **options):
            if Path(path).name.endswith(".new"):
                raise OSError(errno.EACCES, "Permission denied", str(path))
            return remove(path, *more, **options)

        for name, change, mistake in (
                ("a known mistake", self.changed(card, lambda at, _: at.write_text("# A\n")), f"{card}: no YAML frontmatter"),
                ("another one", self.changed_card(params="x"), f"{card}: AttributeError")):
            with change:
                for options, folder in (((), "book/src.new"), (("--site",), "book/site.new")):
                    with self.subTest(name=name, options=options):
                        (self.repo / folder).mkdir()
                        with mock.patch.object(shutil, "rmtree", refuse):
                            code, said = self.run_command(*options)
                        self.assertEqual((code, said.count("\n")), (1, 2), said)
                        self.assertTrue(said.startswith(f"FAIL: {mistake}"), said)
                        self.assertTrue(said.endswith(f"\nFAIL: {folder} cannot be removed: Permission denied\n"), said)

    def test_a_source_that_is_a_link_is_refused_by_both_outputs(self):
        for path in ("SCHEMA.md", "README.md", "faults/ahu/AHU-0016/card.md", "faults/ahu/AHU-0016/graph.oce",
                     "faults/ahu/AHU-0016/vectors.json", "playbooks/simultaneous-hc.md", "points/ahu.points.json",
                     "book/README.md", "registry.json", "tools/book/fault-aliases.json",
                     "faults/ahu/AHU-0016", "faults/ahu", "faults", "book/guides", "assets", "routines/g36", "tools", "book"):
            for name, make in (("outside", lambda at, _: at.symlink_to(self.outside / "secret.md")),
                               ("the same content", lambda at, kept: at.symlink_to(kept)),
                               ("nothing", lambda at, _: at.symlink_to(self.outside / "none"))):
                for options in ((), ("--site",)):
                    with self.subTest(path=path, to=name, options=options), self.changed(path, make):
                        code, said = self.run_command(*options)
                        self.assertEqual(code, 1)
                        self.assertIn(f"{path} is a symbolic link", said)
                        self.assertFalse((self.repo / "book/site").exists() or (self.repo / "book/src").exists())

    def test_an_output_behind_a_link_leaves_what_stands_there(self):
        elsewhere = self.outside / "elsewhere"
        for name in ("site/keep.txt", "src/keep.txt"):
            SmallSite.write(elsewhere, name, "keep")
        self.addCleanup(shutil.rmtree, elsewhere)
        before = tree(elsewhere)
        for options in ((), ("--site",)):
            with self.subTest(options=options), self.changed("book", lambda at, _: at.symlink_to(elsewhere)):
                self.assertEqual(self.run_command(*options), (1, "FAIL: book is a symbolic link. Remove it\n"))
                self.assertEqual(tree(elsewhere), before)
                self.assertEqual(sorted(path.name for path in elsewhere.iterdir()), ["site", "src"])

    def test_every_failure_leaves_the_output_of_the_run_before(self):
        card = "faults/ahu/AHU-0016/card.md"
        text = (self.repo / card).read_text(encoding="utf-8")
        for name, path, make, both in (
                ("a link that leads nowhere", card, lambda at, _: at.write_text(f"{text}\n[a](none.md)\n", encoding="utf-8"), False),
                ("a source that is too large", card, lambda at, _: at.write_text(" " * 200_001, encoding="utf-8"), True),
                ("a source that is a link", "SCHEMA.md", lambda at, kept: at.symlink_to(kept), True)):
            for options in ((), ("--site",)) if both else (("--site",),):
                with self.subTest(name=name, options=options), self.changed(path, make):
                    old = {"site.json": "{}", "faults/ahu/AHU-0016.md": "# Old\n"}
                    for file, content in old.items():
                        SmallSite.write(self.repo / "book/site", file, content)
                        SmallSite.write(self.repo / "book/src", file, content)
                    before = tree(self.repo / "book")
                    code, said = self.run_command(*options)
                    self.assertEqual((code, said[:6]), (1, "FAIL: "))
                    self.assertEqual(tree(self.repo / "book"), before)
                    self.assertFalse(list((self.repo / "book").glob("*.new")) + list((self.repo / "book").glob("*.old")))

    def test_a_source_that_cannot_be_read_is_said_in_one_line(self):
        card, vectors = "faults/ahu/AHU-0016/card.md", "faults/ahu/AHU-0016/vectors.json"
        front, body = (self.repo / card).read_text(encoding="utf-8").split("\n---\n", 1)
        line = front.count("\n") + 2
        aliases = "\n".join(["a0: &a0 [x]", *(f"a{i}: &a{i} [{', '.join([f'*a{i - 1}'] * 10)}]" for i in range(1, 12))])
        plain = "a card cannot have an anchor, an alias or a tag"

        def front_with(more):
            return f"{front}\n{more}\n---\n{body}"

        for name, path, content, message in (
                ("not text", card, b"---\n\xff\n---\n", f"{card} is not UTF-8"),
                ("a playbook that is not text", "playbooks/simultaneous-hc.md", b"\xff", "playbooks/simultaneous-hc.md is not UTF-8"),
                ("broken JSON", vectors, "{", f"{vectors} is not JSON: Expecting property name"),
                ("deep JSON", vectors, "[" * 400_000, f"{vectors} has too many values in each other"),
                ("deep JSON that can be read", vectors, "[" * 60 + "]" * 60, f"{vectors}: more than 50 values stand in each other"),
                ("a long number", "registry.json", '{"a": ' + "9" * 5_000 + "}", "registry.json has a number with too many digits"),
                ("aliases", card, front_with(aliases), f"{card}:{line}: {plain}"),
                ("an alias", card, front_with("q: *a"), f"{card}:{line}: {plain}"),
                ("a tag", card, front_with('q: !!int ""'), f"{card}:{line}: {plain}"),
                ("broken YAML", card, front_with("q: ]"), f"{card}:{line}: expected the node content"),
                ("deep YAML", card, front_with("q: " + "[" * 90_000), f"{card}: the front matter has too many values in each other"),
                ("a long number in YAML", card, front_with("q: 1" + ":1" * 9_000), f"{card}: the front matter cannot be read: Exceeds"),
                ("a date that is none", card, front_with("q: 2026-99-99"), f"{card}: the front matter cannot be read: month"),
                ("a list", card, f"---\n- a\n---\n{body}", f"{card}: the front matter is not a map"),
                ("nothing", card, "# A\n", f"{card}: no YAML frontmatter"),
                ("a pipe", card, None, f"{card} is no file and no folder")):
            def make(at, _, content=content):
                if content is None:
                    os.mkfifo(at)
                else:
                    at.write_bytes(content if isinstance(content, bytes) else content.encode())
            for options in ((), ("--site",)):
                with self.subTest(name=name, options=options), self.changed(path, make):
                    code, said = self.run_command(*options)
                    self.assertEqual((code, said.count("\n")), (1, 1), said[-500:])
                    self.assertTrue(said.startswith(f"FAIL: {message}"), said[-500:])

    def test_a_source_that_is_too_large_is_refused_before_it_is_read(self):
        for path, size, message in (("faults/ahu/AHU-0016/card.md", 200_001, "At most 200000"),
                                    ("faults/ahu/AHU-0016/vectors.json", 1_000_001, "At most 1000000"),
                                    ("faults/ahu/AHU-0016/diagram.svg", 1_000_001, "At most 1000000")):
            with self.subTest(path=path), self.changed(
                    path, lambda at, _, size=size: at.write_text(" " * size, encoding="utf-8")):
                self.assertEqual(self.run_command("--site"), (1, f"FAIL: {path} has {size} bytes. {message} are possible\n"))

    def test_a_mistake_in_a_source_names_the_page_and_the_line_and_writes_nothing(self):
        card = (self.repo / "faults/ahu/AHU-0016/card.md").read_text(encoding="utf-8")
        added = ('[x](../../../nowhere.md "x")', "> :::tip", "- # Second title")
        self.assertIn("## Possible Diagnoses\n", card)
        card = card.replace("## Possible Diagnoses\n", "## Possible Diagnoses\n\n" + "\n\n".join(added) + "\n", 1)
        with self.changed("faults/ahu/AHU-0016/card.md", lambda at, _: at.write_text(card, encoding="utf-8")):
            code, said = self.run_command("--site")
            self.assertEqual(code, 1)
            # Of the files that the pages name, the copy has only the sources.
            found = re.findall(r"faults/ahu/AHU-0016\.md:\d+: (?!the link \S+ leads nowhere).* \| (.*)", said)
            self.assertEqual(found, list(added))
            self.assertFalse((self.repo / "book/site").exists())

    def test_a_mistake_that_only_the_finished_page_shows_has_its_words(self):
        pages = {"index.md": "# Start\n\n## _top\n", "SUMMARY.md": "- [Start](index.md)\n- [Clusters](clusters.md)\n",
                 "clusters.md": "# Clusters\n"}
        with self.assertRaises(site_pages.SiteError) as error:
            site_pages.make_site(PRODUCT_ROOT, lambda: (pages, ""))
        self.assertIn("index.md:3: the site uses the name #_top itself | ## _top", str(error.exception).split("\n"))

    def test_an_output_folder_that_cannot_be_written_is_said_in_one_line(self):
        for name, make, message in (
                ("a link", lambda at, _: at.symlink_to(self.outside), "book/site is a symbolic link. Remove it"),
                ("a link to nothing", lambda at, _: at.symlink_to(self.outside / "none"), "book/site is a symbolic link. Remove it"),
                ("a file", lambda at, _: at.write_text(""), "book/site is not a folder. Remove it")):
            with self.subTest(name=name), self.changed("book/site", make):
                self.assertEqual(self.run_command("--site"), (1, f"FAIL: {message}\n"))
        self.assertTrue((self.outside / "secret.md").is_file())


class RuleTests(unittest.TestCase):
    """Each rule of the site that is checked here, with what it accepts and what it refuses."""

    pages = {"a/page.md": "", "a/other.md": '# Other\n\n## Two words\n\n## Two words\n\n## <a id="own"></a>Three\n'}

    def mistakes(self, text, whole=False):
        text = text if whole else f"# Title\n\n{text}\n"
        found = site_pages.check_page("a/page.md", text, {**self.pages, "a/page.md": text}, {"a/x.svg"}, PRODUCT_ROOT)
        return [f"{line}: {message}" for line, message in found]

    def test_what_a_page_can_have(self):
        for text in ("[a](other.md) [b](other.md#two-words-1) [c](#here) [d](x.svg) [e](other.md#own)\n\n## Here",
                     "[a](https://example.org/a_(b)?c=d#e) and <https://example.org/>",
                     "[a]({{file: SCHEMA.md}}) [b]({{file: SCHEMA.md}}#part)", "H<sub>2</sub>O and <kbd>S</kbd><br>",
                     '<svg role="img" aria-label="A: b" viewBox="0 0 9 9"><g transform="scale(2)"><path d="M0 0"/></g></svg>',
                     "`<x>` and `a\n<b>` and a < b, 5 <6, `{{` no", "oce:canon1, brick:Chiller / brick:Loop, 12:30",
                     "```json\n{}\n```\n\n```\n<script>\n```\n\n~~~txt\n![x](y)\n~~~", "- [x] done\n- [ ] open",
                     "| a | b |\n|---|:-:|\n| `x\\|y` | 1 |", "text\n\n---\n\nmore", "a\n***\n`b`", "`a\n\u00a0\nb`", "[a\nb] c: d", "[a\nb](other.md)", "<!-- a comment -->", "`<!-- a -->` and `<?x ?>`"):
            with self.subTest(text=text):
                expected = ["4: the site does not know the name {{"] if "`{{`" in text else []
                self.assertEqual(self.mistakes(text), expected)

    def test_what_a_page_cannot_have(self):
        for message, texts in {
            "needs a letter or a digit": ["## ", "## ?!", "## —"],
            "is not allowed": ["<script>x</script>", "\\`<script>x</script>\\`", "a \\`<script>x</script>` b `c`", "<div>x</div>", "<img src='x'>", "a <name> b", "<details></details>"],
            "cannot have the attribute": ['<svg onload="x"></svg>', '<svg><path fill="url(https://example.org)"/></svg>',
                                          '<svg><g class="wire"></g></svg>', '<svg xmlns="http://example.org/"></svg>',
                                          '<a href="other.md" onclick="x">a</a>', '<kbd class="x">a</kbd>'],
            "is not closed": ["<kbd>a", '<a id="x"/>'],
            "ends nothing": ["a</kbd>"],
            "only letters, digits and -": ['<a id="a_b"></a>', '<a id=""></a>'],
            "is there twice": ['<a id="x"></a><a id="x"></a>', '<a id="one"></a>\n\n## One'],
            "<a> is not allowed in a drawing": ['<svg><a href="https://example.org/"></a></svg>'],
            "stand in each other": ["<kbd>" * 51 + "</kbd>" * 51],
            "cannot have an image": ["![a](x.svg)", "[![a](x.svg)](x.svg)"],
            "a heading that is not there": ["[a](other.md#none)", "[a](#none)", "[a](other.md#other)", "[a](x.svg#a)"],
            "no page and no file": ["[a](none.md)", "[a](../../x.md)", "[a](page)", '<a href="none.md">a</a>'],
            "question mark": ["[a](other.md?raw=1)", "[a](?x)"],
            "names no file and no heading": ["[a]()", "[a](#)", "[a](/a/other.md)"],
            "has to start with https://": ["[a](http://example.org)", "[a](mailto:a@example.org)",
                                           "[a](//example.org/x)", "[a](https://user@example.org/)"],
            "leads to this documentation": [f"[a]({site_pages.BOOK}registry.html)", f"[a]({site_pages.SITE}library/)",
                                            f"[a]({site_pages.BOOK.rstrip('/')})",
                                            f"see {site_pages.SITE}x", f"see <{site_pages.SITE}x>.",
                                            f'<a href="{site_pages.SITE}x">a</a>', "HTTPS://JSCOTT3201.github.io/open-control-docs/x",
                                            "[a](https://jscott3201.github.io//open-control%2Ddocs/x)"],
            "has to start with https:// ": ["see http://example.org/a", "[a](javascript:x)"],
            "does not start with https://": [ "see www.example.org", "write to a@example.org"],
            "beside its text": ["[a]: https://example.org", "- [a]: other.md", "> [a]:\n> other.md", "[a\nb]: none.md", "> [a\n> b]: none.md", "[\na\n]:\nnone.md"],
            "begins a directive": [":::note\nx\n:::", "::x", "a :b[c]", "a :b{c=d}", "\\\\:b[c]", "`a\n::x b`"],
            "a directive cannot stand in a list": ["> :::tip\n> x\n> :::", "- ::x", "1. a\n\n       :::tip"],
            "a block of code cannot stand in a list": ["> ```mermaid\n> x\n> ```", "- ```sh\n  x\n  ```", "> - ~~~\n"],
            "a heading cannot stand in a list": ["- # Second title", "> ## A", "1. > # A"],
            "a table cannot stand in a list": ["> | a |\n> |---|"],
            "a line of =, -, * or _ cannot stand in a list": ["- a\n- ---", "> a\n> ===", "> ***", "- a `\n    ***\n  b `"],
            "far to the right": ["- a\n    ```sh\n    x\n    ```", "a\n     # b"],
            "instead of a tab": ["-\ta", "\ta"],
            "code between lines of ```": ["a\n\n    b", "- a\n\n        b", ">     b", "-\n\n    b", ">\n    b"],
            "has no end": ["```sh\nx", "~~~\nx\n```"],
            "left of its block": ["  ```sh\nx\n  ```"],
            "has no partner": ["a ` b", "a `` b ` c", "| ` | ` |\n|---|---|", "| a | b |\n|---|---|\n| `x|y` | 1 |", "- a `\n- b `", "a `\n***\n[x](none.md) `", "a `\n_ _ _\nb `", "<!-- ` -->\n:a[b] `"],
            "&lt; for the first character": ["<![CDATA[x]]>", "<?php x ?>", "<!DOCTYPE html>"],
            "a comment has to stand alone": ["a `b\n<!-- c\nd`", "<!-- ` --> `", "a <!-- b -->", "<!-- a\nb -->", "<!-- a --> <!-- b -->", "<!-- a"],
            "between HTML and": ["<kbd>\n`a`\n</kbd>", "<br>\n[a](other.md)", "<br>\n## A", "<br>\n```sh\nx\n```"],
            "begin each row of a table with |": ["a | b\n---|---"],
            "an empty line behind a table": ["| a |\n|---|\nb", "| a |\n|---|\n\u00a0\n\nb"],
            "write a link as [text](address)": ['[a](other.md "t")', "[a]( none.md )", "[a](<other.md>)", "[a](b c)"],
            "a space between": ["https://example.org/a`b`", "https://example.org/a[b](other.md)", "https://example.org/a>b"],
            "write the character itself": ["https://example.org/a&lt;", "## https://example.org/?a=b&amp;c"],
            "the site uses the name #_top itself": ["## _top", "## `_top`"],
            "at most 500 characters": ["## " + "a" * 500],
            "does not know the name": ["{{version}}", "{{file:SCHEMA.md}}", "a {{ b"],
            "there is no file": ["[a]({{file: none.md}})", "{{file: ../x}}", "{{file: docs}}", "{{file: ./SCHEMA.md}}"],
            "cannot have the language": ["```mermaid\nx\n```"],
            "cannot have the options": ['```sh title="x"\nx\n```'],
            "characters of code with colours": ["```json\n" + "x" * 5_000 + "\n```", ("```sh\n" + "x" * 2_600 + "\n```\n\n") * 2],
            "only one title": ["# Again"],
            "does not read {#name}": ["## A {#a}"],
            "write a heading with #": ["Words\n=====", "Words\n---"],
            "cannot be seen": ["a\u202eb", "a\x07b", "`a\u200bb`", "```\na\ufeffb\n```"],
            "cells in its tables": ["|" + "a|" * 50 + "\n|" + "-|" * 50 + "\n" + ("|a|\n" * 100)],
        }.items():
            for text in texts:
                with self.subTest(message=message, text=text[:60]):
                    self.assertTrue(any(message in found for found in self.mistakes(text)), self.mistakes(text))

    def test_a_page_starts_with_its_title(self):
        for text in ("", "\n# Title\n", "Title\n", "## Title\n", "#\n", "---\ntitle: x\n---\n# Title\n"):
            with self.subTest(text=text):
                self.assertTrue(any("has to start with its title" in found for found in self.mistakes(text, True)))

    def test_a_mistake_names_the_line(self):
        self.assertEqual(self.mistakes("## A\n\n```\nx\n```\n\n[a](none.md)"), [
            "9: the link none.md leads to no page and no file on the site"])

    def test_a_page_has_at_most_as_many_bytes_as_the_library_asks_for(self):
        self.assertEqual(self.mistakes("é" * 90_000), [])
        self.assertTrue(any("the page has 210010 bytes" in found for found in self.mistakes("é" * 105_000)))

    def test_what_the_list_cannot_have(self):
        def entry(**fields):
            return {"label": "A", "file": "a.md", "address": "/a/", "description": "B.", **fields}

        def mistakes(*entries, files=("x.svg",), pages=("a.md",), groups=("G",)):
            listed = {"pages": [{"label": group, "pages": list(entries)} for group in groups], "files": list(files)}
            return "\n".join(site_pages.check_list(listed, dict.fromkeys(pages, ""), {"x.svg": ""}))

        self.assertEqual(mistakes(entry()), "")
        for address in ("a/", "/a", "/A/", "/a_b/", "/a--b/", "/a/index/", "/api/x/", "//", "/a.html"):
            with self.subTest(address=address):
                self.assertIn("is not possible", mistakes(entry(address=address)))
        for text in ("", " a", "a\nb", "{{tag}}", "a\u202eb"):
            with self.subTest(text=text):
                self.assertIn("has to be a line of text", mistakes(entry(description=text)))
        self.assertIn("has Markdown", mistakes(entry(label="`a`")))
        self.assertIn("the file a.md is there twice", mistakes(entry(), entry(address="/b/")))
        self.assertIn("the address /a/ is there twice", mistakes(entry(), entry(file="b.md"), pages=("a.md", "b.md")))
        self.assertIn("the group G is there twice", mistakes(entry(), groups=("G", "G")))
        self.assertIn("b.md is not on the list", mistakes(entry(), pages=("a.md", "b.md")))
        self.assertIn("a.md is on the list and not there", mistakes(entry(), pages=()))
        self.assertIn("x.svg is not on the list", mistakes(entry(), files=()))
        self.assertIn("a path has only", mistakes(entry(file="a b.md"), pages=("a b.md",)))


if __name__ == "__main__":
    unittest.main()

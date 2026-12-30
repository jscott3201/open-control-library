import json
import os
import posixpath
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from xml.etree import ElementTree

from tools.book import generate, site_pages

PRODUCT_ROOT = Path(__file__).resolve().parents[3]
SVG = "{http://www.w3.org/2000/svg}"


def tree(folder: Path) -> dict[str, bytes]:
    return {path.relative_to(folder).as_posix(): path.read_bytes()
            for path in sorted(folder.rglob("*")) if path.is_file()}


class Comparison:
    """The two outputs, each page as lines that say the same in both when the content is the same.

    What differs on purpose is brought to one form, and nothing else: where a link leads, how a
    drawing stands in the page, and the vectors, which are a copy in one and a link in the other.
    """

    def __init__(self, book: dict[str, str], site: dict[str, str]):
        self.book, self.site = book, site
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
            text = re.sub(r'<a href="([^"]+)">\n<svg role="img" aria-label="([^"]*)" .*?</svg>\n</a>',
                          r"DRAWING \2 AT \1", text, flags=re.DOTALL)
            text = re.sub(r'(?m)^(#+ )<a id="[^"]+"></a>', r"\1", text).replace("\\{{", "{{")
        text = re.sub(r"\]\(((?:\{\{[^{}]*\}\}|[^()\s])+)\)",
                      lambda link: f"](=> {self.place(form, page, link[1])})", text)
        return [line for line in text.split("\n") if line.strip()]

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


class OutputTests(unittest.TestCase):
    """Both outputs of this repository."""

    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        root = Path(folder.name)
        generate.write_book(root / "src")
        cls.said = site_pages.write_site(PRODUCT_ROOT, root / "site", generate.write_book)
        cls.root, cls.files = root, tree(root / "site")
        cls.book = {path: content.decode() for path, content in tree(root / "src").items() if path.endswith(".md")}
        cls.summary = cls.book.pop("SUMMARY.md")
        cls.site = {path: content.decode() for path, content in cls.files.items() if path.endswith(".md")}
        cls.listed = json.loads(cls.files["site.json"])
        cls.entries = [page for group in cls.listed["pages"] for page in group["pages"]]

    def test_both_outputs_have_the_same_content_on_every_page(self):
        self.assertEqual(Comparison(self.book, self.site).differences(), [])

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
                              ("the drawing", r"^(?:\[!\[.*?$|<a href=\"AHU-0016\.svg\">\n<svg .*?</a>$)")):
            for form in ("book", "site"):
                with self.subTest(name=name, form=form):
                    outputs = {"book": dict(self.book), "site": dict(self.site)}
                    outputs[form][rule] = changed(outputs[form][rule], pattern)
                    found = Comparison(**outputs).differences()
                    self.assertEqual(len(found), 1, found)
                    self.assertTrue(found[0].startswith(f"{rule}: "), found)
        for form, message in (("book", "only on the site"), ("site", "only in the book")):
            with self.subTest(name="a rule", form=form):
                outputs = {"book": dict(self.book), "site": dict(self.site)}
                # A page that other pages link to cannot go alone, so the comparison gets the text of one that can.
                extra = "faults/ahu/AHU-9999.md"
                outputs["site" if form == "book" else "book"][extra] = "# AHU-9999\n"
                self.assertEqual(Comparison(**outputs).differences(), [f"{extra}: {message}"])

    def test_a_link_to_another_place_is_a_difference(self):
        page = "faults/ahu/AHU-0016.md"
        site = dict(self.site)
        self.assertIn("(../../clusters.md#clu-01)", site[page])
        site[page] = site[page].replace("(../../clusters.md#clu-01)", "(../../clusters.md#clu-02)")
        self.assertEqual(len(Comparison(self.book, site).differences()), 1)

    def test_only_the_site_has_the_page_about_the_pages(self):
        self.assertEqual(set(self.site) - set(self.book), {"documentation.md"})
        self.assertEqual(self.site["documentation.md"], (PRODUCT_ROOT / "book/README.md").read_text(encoding="utf-8"))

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

    def test_a_drawing_keeps_its_words_and_shapes(self):
        def content(source):
            root = ElementTree.fromstring(source)
            words = [" ".join("".join(found.itertext()).split()) for found in root.iter(f"{SVG}text")]
            shapes = [found.tag for found in root.iter() if found.tag != f"{SVG}style"]
            return words, shapes

        registry = json.loads((PRODUCT_ROOT / "registry.json").read_text(encoding="utf-8"))
        faults = [row["path"] for row in registry["bundles"] if row["kind"] == "fault"]
        self.assertGreater(len(faults), 100)
        for path in faults:
            with self.subTest(path=path):
                self.assertEqual(content(self.files[f"{path}.svg"].decode()),
                                 content((PRODUCT_ROOT / path / "diagram.svg").read_text(encoding="utf-8")))

    def test_the_command_names_the_pages_that_the_site_cannot_take_yet(self):
        large = [path for path, content in self.files.items() if len(content) > 50_000]
        self.assertIn("schema.md", large)
        for path in large:
            self.assertIn(f"{path} {len(self.files[path])}", self.said)

    def test_the_output_has_a_bound(self):
        for bound, value in (("MAX_FILES", 10), ("MAX_BYTES", 1_000)):
            with self.subTest(bound=bound), mock.patch.object(site_pages, bound, value):
                out = self.root / "bounded"
                with self.assertRaisesRegex(site_pages.SiteError, "At most .* are possible"):
                    site_pages.write_site(PRODUCT_ROOT, out, generate.write_book)
                self.assertFalse(out.exists())


# Runs the command with a watch on what Python does. It stops at a network, another program or the
# clock, and prints each file that was read and each path that was changed.
WATCHED = """
import json, os, sys, time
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
from tools.book import generate
def no_clock(*_): raise SystemExit("refused: the clock")
time.time = time.time_ns = time.localtime = time.gmtime = time.strftime = no_clock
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
                self.assertEqual([path for path in report["changed"] if not Path(path).is_relative_to(out)], [])
                read = [Path(path) for path in report["read"]]
                ours = [path.relative_to(PRODUCT_ROOT).as_posix() for path in read
                        if path.is_relative_to(PRODUCT_ROOT) and "gate-venv" not in path.parts]
                self.assertIn("SCHEMA.md", ours)
                self.assertEqual([path for path in ours if path not in tracked and not path.endswith((".py", ".pyc"))], [])
                self.assertEqual([str(path) for path in read if not path.is_relative_to(PRODUCT_ROOT)
                                  and not path.is_relative_to(out)
                                  and not any(path.is_relative_to(place) for place in python)], [])
            self.assertEqual(tree(runs[0][0]), tree(runs[1][0]))


class SmallSite(unittest.TestCase):
    """A repository of one rule and a few pages."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo, self.tree = Path(folder.name) / "repo", Path(folder.name) / "tree"
        self.write(self.repo, "registry.json", json.dumps(
            {"bundles": [{"kind": "fault", "path": "faults/ahu/AHU-0001", "id": "AHU-0001"}]}))
        for path in ("book/README.md", "faults/ahu/AHU-0001/graph.oce", "docs/note.md"):
            self.write(self.repo, path, "# X\n")
        self.write(self.repo, "faults/ahu/AHU-0001/diagram.svg",
                   '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"><rect width="9" height="9"/></svg>')
        self.write(self.tree, "SUMMARY.md", "- [Start](index.md)\n")
        self.write(self.tree, "faults/ahu/index.md", "# AHU\n")

    @staticmethod
    def write(root, path, text):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")

    def convert(self, page="faults/ahu/AHU-0001.md", **pages):
        for path, text in {"index.md": "# Start\n", **pages}.items():
            self.write(self.tree, path, text)
        site = site_pages.Site(self.repo, self.tree)
        return site.convert(page)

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

    def test_a_link_to_a_file_of_the_repository_names_it(self):
        self.assertEqual(
            self.links("AHU-0001.oce", "../../../docs/note.md", "../../../docs/note.md#part", "AHU-0001.svg",
                       "../README.md", "https://example.org/a?b#c"),
            ["{{file: faults/ahu/AHU-0001/graph.oce}}", "{{file: docs/note.md}}", "{{file: docs/note.md}}#part",
             "AHU-0001.svg", "index.md", "https://example.org/a?b#c"])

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

    def test_a_page_without_a_place_in_the_list_or_a_description_is_refused(self):
        site = site_pages.Site(self.repo, self.tree)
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

    def test_what_the_site_refuses_in_a_drawing_is_refused(self):
        for inner in ("<script>x</script>", '<image href="x.png"/>', "<a><text>x</text></a>", '<rect onclick="x"/>',
                      '<rect style="fill:red"/>', '<rect fill="url(https://example.org/x)"/>', "<foreignObject/>",
                      '<rect transform="url(x)"/>', "<style>rect{fill:red}</style>", "<style>.a{font:inherit}</style>",
                      "<g>loose</g>", "<g>", '<g xmlns="http://example.org/"/>'):
            with self.subTest(inner=inner), self.assertRaises(site_pages.SiteError):
                self.draw(inner)
        with self.assertRaisesRegex(site_pages.SiteError, "entities"):
            site_pages.site_drawing('<!DOCTYPE svg [<!ENTITY a "b">]><svg xmlns="http://www.w3.org/2000/svg"/>')


class RuleTests(unittest.TestCase):
    """Each rule of the site that is checked here, with what it accepts and what it refuses."""

    pages = {"a/page.md": "", "a/other.md": '# Other\n\n## Two words\n\n## Two words\n\n## <a id="own"></a>Three\n'}

    def mistakes(self, text, whole=False):
        text = text if whole else f"# Title\n\n{text}\n"
        return site_pages.check_page("a/page.md", text, {**self.pages, "a/page.md": text}, {"a/x.svg"}, PRODUCT_ROOT)

    def test_what_a_page_can_have(self):
        for text in ("[a](other.md) [b](other.md#two-words-1) [c](#here) [d](x.svg) [e](other.md#own)\n\n## Here",
                     "[a](https://example.org/a_(b)?c=d#e) and <https://example.org/>",
                     "[a]({{file: SCHEMA.md}}) [b]({{file: SCHEMA.md}}#part)", "H<sub>2</sub>O and <kbd>S</kbd><br>",
                     '<svg role="img" aria-label="A: b" viewBox="0 0 9 9"><g transform="scale(2)"><path d="M0 0"/></g></svg>',
                     "`<x>` and `a\n<b>` and a < b, 5 <6, `{{` no", "oce:canon1, brick:Chiller / brick:Loop, 12:30",
                     "```json\n{}\n```\n\n```\n<script>\n```\n\n~~~txt\n![x](y)\n~~~", "- [x] done\n- [ ] open",
                     "| a | b |\n|---|:-:|\n| `x|y` | 1 |", "text\n\n---\n\nmore", "<!-- a comment -->"):
            with self.subTest(text=text):
                expected = ["a/page.md:4: the site does not know the name {{"] if "`{{`" in text else []
                self.assertEqual(self.mistakes(text), expected)

    def test_what_a_page_cannot_have(self):
        for message, texts in {
            "needs a letter or a digit": ["## ", "## ?!", "## —"],
            "is not allowed": ["<script>x</script>", "<div>x</div>", "<img src='x'>", "a <name> b", "<details></details>"],
            "cannot have the attribute": ['<svg onload="x"></svg>', '<svg><path fill="url(https://example.org)"/></svg>',
                                          '<svg><g class="wire"></g></svg>', '<svg xmlns="http://example.org/"></svg>',
                                          '<a href="other.md" onclick="x">a</a>', '<kbd class="x">a</kbd>'],
            "is not closed": ["<kbd>a", '<a id="x"/>'],
            "ends nothing": ["a</kbd>"],
            "only letters, digits and -": ['<a id="a_b"></a>', '<a id=""></a>'],
            "is there twice": ['<a id="x"></a><a id="x"></a>', '<a id="one"></a>\n\n## One'],
            "cannot have an image": ["![a](x.svg)", "[![a](x.svg)](x.svg)"],
            "a heading that is not there": ["[a](other.md#none)", "[a](#none)", "[a](other.md#other)", "[a](x.svg#a)"],
            "no page and no file": ["[a](none.md)", "[a](../../x.md)", "[a](page)", '<a href="none.md">a</a>'],
            "question mark": ["[a](other.md?raw=1)", "[a](?x)"],
            "names no file and no heading": ["[a]()", "[a](#)", "[a](/a/other.md)"],
            "has to start with https://": ["[a](http://example.org)", "[a](mailto:a@example.org)",
                                           "[a](//example.org/x)", "[a](https://user@example.org/)"],
            "leads to this documentation": [f"[a]({site_pages.BOOK}registry.html)", f"[a]({site_pages.SITE}library/)",
                                            f"[a]({site_pages.BOOK.rstrip('/')})"],
            "does not start with https://": ["see http://example.org/a", "see www.example.org", "write to a@example.org"],
            "beside its text": ["[a]: https://example.org"],
            "begins a directive": [":::note\nx\n:::", "::x", "a :b[c]", "a :b{c=d}"],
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

    def test_a_mistake_names_the_page_and_the_line(self):
        self.assertEqual(self.mistakes("## A\n\n```\nx\n```\n\n[a](none.md)"), [
            "a/page.md:9: the link none.md leads to no page and no file on the site"])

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

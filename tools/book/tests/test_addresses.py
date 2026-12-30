import copy
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

from tools.book import addresses

FRAME = '<input id="menu"><div id="search"></div>'


class SmallBook(unittest.TestCase):
    """A built book of three chapters, small enough to break in one place."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.book, self.source = self.root / "book", self.root / "src"
        self.write("index.html", FRAME + '<h1 id="start">Start</h1><a href="rules/a.html">A</a>')
        self.write("rules/a.html", FRAME + (
            '<h1 id="rule-a">A</h1><h2 id="notes">Notes</h2><h2 id="notes-1">Notes</h2>'
            '<h2 id="δt--5-k-why">ΔT &gt; 5 K: why?</h2><h3 id="">?</h3><h3>none</h3>'
            '<a name="old-name"></a><img src="a%20b.svg"><a href="../data.json?raw#x">data</a>'
            '<a href="#notes">up</a>'))
        self.write("rules/b.html", FRAME + (
            '<h1 id="rule-b">B</h1><h2 id="notes">Notes</h2><a href="a%20b.svg">drawing</a>'
            '<a href="../data.json">data</a><a href="../../elsewhere.json">out</a>'))
        self.write("toc.html", '<a href="index.html">Start</a><a href="rules/a.html">A</a>'
                   '<a href="rules/a.html#notes">N</a><a href="rules/b.html">B</a>')
        self.write("print.html", FRAME + (
            '<h1 id="start">Start</h1><h1 id="rule-a">A</h1><h2 id="notes">Notes</h2>'
            '<h2 id="notes-1">Notes</h2><h2 id="δt--5-k-why">ΔT</h2><h1 id="rule-b">B</h1>'
            '<h2 id="notes-2">Notes</h2>'))
        self.write("rules/old.html", '<body>Now <a href="a.html">A</a>.</body>')
        self.write("style-1234abcd.css", "")
        for name in ("rules/a b.svg", "data.json", "mutants/m.json"):
            self.write(name, "x")
            (self.source / name).parent.mkdir(parents=True, exist_ok=True)
            (self.source / name).write_text("x")
        self.recorded = {"release": "v1.2.3", "commit": "0" * 40, "base": addresses.BASE,
                         "given": {}, **addresses.describe(self.book, self.source)}

    def write(self, name, text):
        path = self.book / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def edit(self, name, old, new):
        path = self.book / name
        text = path.read_text(encoding="utf-8")
        self.assertEqual(text.count(old), 1)
        path.write_text(text.replace(old, new), encoding="utf-8")

    def lost(self):
        return addresses.missing(self.recorded, self.book)


class RecordTests(SmallBook):
    def test_pages_have_their_names_and_the_frame_stands_once(self):
        page = self.recorded["pages"]["rules/a.html"]
        self.assertEqual(self.recorded["frame"], ["menu", "search"])
        self.assertEqual(page, {
            "frame": True,
            "headings": ["rule-a", "notes", "notes-1", "δt--5-k-why"],
            "other": ["old-name"],
        })
        self.assertEqual(self.recorded["pages"]["rules/old.html"],
                         {"frame": False, "headings": [], "other": []})

    def test_a_file_stands_once_and_the_frame_files_are_left_out(self):
        self.assertEqual(self.recorded["files"], {
            "linked": ["data.json", "rules/a b.svg"], "not_linked": ["mutants/m.json"]})

    def test_a_printed_heading_names_the_page_that_has_its_text(self):
        self.assertEqual(self.recorded["pages"]["print.html"]["headings"], {
            "start": "index.html#start", "rule-a": "rules/a.html#rule-a",
            "notes": "rules/a.html#notes", "notes-1": "rules/a.html#notes-1",
            "δt--5-k-why": "rules/a.html#δt--5-k-why", "rule-b": "rules/b.html#rule-b",
            "notes-2": "rules/b.html#notes"})

    def test_a_print_page_in_another_order_is_refused(self):
        self.edit("print.html", '<h1 id="rule-b">B</h1>', '<h1 id="rule-c">B</h1>')
        with self.assertRaisesRegex(addresses.AddressError, "does not repeat the headings"):
            addresses.describe(self.book, self.source)

    def test_the_list_reads_back_as_written(self):
        self.assertEqual(json.loads(addresses.as_text(self.recorded)), self.recorded)

    def test_a_folder_without_a_book_and_a_symbolic_link_are_refused(self):
        with self.assertRaisesRegex(addresses.AddressError, "no built book"):
            addresses.read_book(self.source)
        (self.book / "link.html").symlink_to(self.root / "outside.html")
        with self.assertRaisesRegex(addresses.AddressError, "link.html is a symbolic link"):
            addresses.read_book(self.book)

    def test_what_is_read_has_a_bound(self):
        with mock.patch.object(addresses, "MAX_FILES", 3), self.assertRaisesRegex(
                addresses.AddressError, "more than 3 files"):
            addresses.read_book(self.book)
        with mock.patch.object(addresses, "MAX_PAGE_BYTES", 10), self.assertRaisesRegex(
                addresses.AddressError, "more than 10 bytes"):
            addresses.read_book(self.book)

    def test_only_a_release_tag_can_be_recorded(self):
        for name in ("development", "v0.4", "--output=x"):
            with self.subTest(name=name), self.assertRaisesRegex(
                    addresses.AddressError, "not a release tag"):
                addresses.record(name, [], addresses.MDBOOK)


class CheckTests(SmallBook):
    def test_an_unchanged_book_and_one_with_more_in_it_pass(self):
        self.assertEqual(self.lost(), [])
        self.write("rules/c.html", '<h1 id="rule-c">C</h1>')
        self.edit("rules/a.html", "<h3>none</h3>", '<h3 id="new">New</h3>')
        self.assertEqual(self.lost(), [])

    def test_a_removed_page_fails(self):
        (self.book / "rules/old.html").unlink()
        self.assertEqual(self.lost(), ["page rules/old.html is gone"])

    def test_a_removed_heading_fails_there_and_on_the_print_page(self):
        self.edit("rules/a.html", '<h2 id="notes-1">Notes</h2>', "")
        self.assertEqual(self.lost(), [
            "heading link print.html#notes-1 is gone, because rules/a.html#notes-1 is",
            "heading link rules/a.html#notes-1 is gone"])

    def test_a_heading_that_leaves_only_the_print_page_fails(self):
        self.edit("print.html", 'id="rule-b"', 'id="rule-x"')
        self.assertEqual(self.lost(), ["heading link print.html#rule-b is gone"])

    def test_a_count_on_the_print_page_may_move(self):
        self.edit("print.html", 'id="notes-2"', 'id="notes-3"')
        self.assertEqual(self.lost(), [])

    def test_a_renamed_file_fails_whether_a_page_links_to_it_or_not(self):
        (self.book / "rules/a b.svg").rename(self.book / "rules/ab.svg")
        (self.book / "mutants/m.json").rename(self.book / "mutants/n.json")
        self.assertEqual(self.lost(), ["file rules/a b.svg is gone", "file mutants/m.json is gone"])

    def test_a_removed_name_of_the_text_or_the_frame_fails(self):
        self.edit("rules/a.html", '<a name="old-name"></a>', "")
        self.edit("rules/b.html", '<input id="menu">', "")
        self.assertEqual(self.lost(), [
            "name rules/a.html#old-name is gone", "name rules/b.html#menu is gone"])

    def test_a_new_heading_can_keep_the_old_name_beside_it(self):
        self.edit("rules/b.html", '<h2 id="notes">Notes</h2>',
                  '<a id="notes"></a><h2 id="remarks">Remarks</h2>')
        self.assertEqual(self.lost(), [])

    def test_an_address_from_elsewhere_needs_its_page_and_heading(self):
        def given(*links):
            self.recorded["given"] = {"a/b": {"commit": "0" * 40, "texts": {"README.md": list(links)}}}
            return self.lost()

        self.assertEqual(given(
            "", "rules/a", "rules/a.html?highlight=x#notes", "rules/a.html#%CE%B4t--5-k-why",
            "data.json", "#start"), [])
        self.assertEqual(given("rules/none.html"), [
            "a/b: README.md gives 'rules/none.html', which the list does not have"])
        self.assertEqual(given("rules/a.html#none"), [
            "a/b: README.md gives 'rules/a.html#none', a heading that is gone"])
        (self.book / "data.json").unlink()
        self.assertEqual(given("data.json"), [
            "file data.json is gone", "a/b: README.md gives 'data.json', which is gone"])

    def test_the_command_fails_and_names_what_is_gone(self):
        listed = self.root / "list.json"
        listed.write_text(addresses.as_text(self.recorded), encoding="utf-8")
        out, err = StringIO(), StringIO()
        with (mock.patch.object(addresses, "LIST", listed), redirect_stdout(out),
              redirect_stderr(err)):
            self.assertEqual(addresses.main(["check", str(self.book)]), 0)
            (self.book / "rules/old.html").unlink()
            self.assertEqual(addresses.main(["check", str(self.book)]), 1)
            self.assertEqual(addresses.main(["check", str(self.source)]), 1)
        self.assertIn("1 addresses of the book of v1.2.3 are gone:\n  page rules/old.html is gone",
                      out.getvalue())
        self.assertIn("holds no built book", err.getvalue())


class LinkTests(unittest.TestCase):
    def test_a_link_leads_to_a_place_in_the_book_or_out_of_it(self):
        base = addresses.BASE
        for link, place in (
            ("b.html", ("rules/b.html", "")),
            ("../data.json?raw=1#top", ("data.json", "top")),
            ("#notes", ("rules/a.html", "notes")),
            ("?q=1", ("rules/a.html", "")),
            ("", ("rules/a.html", "")),
            ("../", ("index.html", "")),
            ("..", ("index.html", "")),
            ("sub/", ("rules/sub/index.html", "")),
            ("a%20b.svg", ("rules/a b.svg", "")),
            (base, ("index.html", "")),
            (base + "registry.html#x", ("registry.html", "x")),
            ("../../other-project/", None),
            ("../../../../x.html", None),
            ("%2e%2e/%2e%2e/%2e%2e/x.html", None),
            ("https://example.org/a.html", None),
            ("//example.org/a.html", None),
            ("mailto:someone@example.org", None),
            ("http://[broken", None),
        ):
            with self.subTest(link=link):
                self.assertEqual(addresses.target("rules/a.html", link), place)

    def test_links_into_the_book_are_found_in_text(self):
        base = addresses.BASE
        text = (f"[book]({base}) and {base}registry.html. <{base}a.html#x> `{base}a.html#x`\n"
                f"{base.rstrip('/')} {base.rstrip('/')}-other/page.html "
                "https://github.com/jscott3201/open-control-library/blob/main/README.md")
        self.assertEqual(addresses.links_into_book(text), ["", "a.html#x", "registry.html"])


class PublishedListTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = addresses.LIST.read_text(encoding="utf-8")
        cls.recorded = json.loads(cls.text)

    def test_the_tracked_list_is_in_the_form_that_the_command_writes(self):
        self.assertEqual(addresses.as_text(copy.deepcopy(self.recorded)), self.text)

    def test_every_given_address_and_every_printed_heading_has_a_place_in_the_list(self):
        for giver in self.recorded["given"].values():
            for links in giver["texts"].values():
                for link in links:
                    self.assertIsNotNone(addresses.place_of(self.recorded, link), link)
        pages = self.recorded["pages"]
        for name, place in pages["print.html"]["headings"].items():
            page, _, heading = place.partition("#")
            self.assertIn(heading, pages[page]["headings"], name)

    def test_the_readme_and_the_fault_index_are_among_the_given_addresses(self):
        texts = self.recorded["given"]["jscott3201/open-control-library"]["texts"]
        self.assertEqual(texts["README.md"], ["", "registry.html"])


if __name__ == "__main__":
    unittest.main()

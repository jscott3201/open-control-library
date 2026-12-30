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

    def lost(self, *removed):
        return [loss.message for loss in addresses.missing(self.recorded, self.book, removed)]

    def refused(self, message, *removed):
        with self.assertRaisesRegex(addresses.AddressError, message):
            self.lost(*removed)

    @staticmethod
    def entry(*gone, to, last_in="v1.2.3"):
        return {"last_in": last_in, "gone": list(gone), "readers_go_to": to}


class RecordTests(SmallBook):
    def test_pages_have_their_names_and_the_frame_stands_once(self):
        page = self.recorded["pages"]["rules/a.html"]
        self.assertEqual(self.recorded["frame"], ["menu", "search"])
        self.assertEqual(page, {
            "frame": True,
            "headings": {"rule-a": [1, "A"], "notes": [2, "Notes"], "notes-1": [2, "Notes"],
                         "δt--5-k-why": [2, "ΔT > 5 K: why?"]},
            "other": ["old-name"],
        })

    def test_a_page_that_only_forwards_has_the_places_it_leads_to(self):
        self.write("rules/older.html", '<meta http-equiv="refresh" content="0; url=b.html#notes">'
                   '<a href="b.html#notes">B</a> <a href="a.html">A</a> <a href="https://example.org/">x</a>')
        pages = addresses.describe(self.book, self.source)["pages"]
        self.assertEqual(pages["rules/old.html"],
                         {"frame": False, "headings": {}, "other": [], "to": ["rules/a.html"]})
        self.assertEqual(pages["rules/older.html"]["to"], ["rules/b.html#notes", "rules/a.html"])
        self.assertNotIn("to", pages["toc.html"])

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


class CheckoutTests(unittest.TestCase):
    """The list names a repository, and says the same whoever records it from whatever folder."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "someone" / "engine-tag"
        self.root.mkdir(parents=True)
        (self.root / "README.md").write_text(f"The book: {addresses.BASE}registry.html\n")
        self.git("init", "--quiet")
        self.git("add", "README.md")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "--quiet", "-m", "x")

    def git(self, *args):
        return addresses.git(self.root, *args)

    def test_a_repository_is_named_by_its_address_on_github(self):
        self.git("remote", "add", "origin", "x")
        for origin in ("https://github.com/a-b/c.d", "https://github.com/a-b/c.d.git",
                       "git@github.com:a-b/c.d.git", "ssh://git@github.com/a-b/c.d.git"):
            with self.subTest(origin=origin):
                self.git("remote", "set-url", "origin", origin)
                name, giver = addresses.given_by(self.root, "HEAD")
                self.assertEqual((name, giver["texts"]), ("a-b/c.d", {"README.md": ["registry.html"]}))

    def test_a_folder_or_another_host_never_becomes_a_name(self):
        with self.assertRaisesRegex(addresses.AddressError, "not a repository on GitHub"):
            addresses.given_by(self.root, "HEAD")
        self.git("remote", "add", "origin", "x")
        for origin in ("/srv/someone/engine-tag", "../engine-tag", "file:///srv/someone/engine-tag",
                       "https://example.org/someone/engine", "https://github.com.example.org/a/b",
                       "/srv/https://github.com/a/b", "https://token@github.com/a/b"):
            with self.subTest(origin=origin), self.assertRaisesRegex(
                    addresses.AddressError, "not a repository on GitHub"):
                self.git("remote", "set-url", "origin", origin)
                addresses.given_by(self.root, "HEAD")

    def test_a_repository_of_the_list_before_has_to_be_given_again_and_once(self):
        givers = [("a/library", {"n": 1}), ("a/docs", {"n": 2})]
        self.assertEqual(addresses.all_given(givers, ["a/docs", "a/library"]), dict(givers))
        with self.assertRaisesRegex(addresses.AddressError, "texts of a/engine. Give a checkout"):
            addresses.all_given(givers, ["a/docs", "a/engine", "a/library"])
        with self.assertRaisesRegex(addresses.AddressError, "two checkouts are of a/docs"):
            addresses.all_given([*givers, givers[1]], [])

    def test_the_command_asks_for_the_repositories_of_the_tracked_list(self):
        with mock.patch.object(addresses, "record", side_effect=addresses.AddressError("x")) as called:
            with redirect_stderr(StringIO()):
                addresses.main(["record", "v0.4.1"])
        self.assertEqual(set(called.call_args.args[3]), {
            "jscott3201/open-control-library", "jscott3201/open-control-engine",
            "jscott3201/open-control-docs"})


class CheckTests(SmallBook):
    def test_an_unchanged_book_and_one_with_more_in_it_pass(self):
        self.assertEqual(self.lost(), [])
        self.write("rules/c.html", FRAME + '<h1 id="rule-c">C</h1>')
        self.edit("rules/a.html", "<h3>none</h3>", '<h3 id="new">New</h3>')
        self.assertEqual(self.lost(), [])

    def test_a_removed_page_fails(self):
        (self.book / "rules/old.html").unlink()
        self.assertEqual(self.lost(), ["page rules/old.html is gone"])

    def test_a_removed_heading_fails_there_and_on_the_print_page(self):
        self.edit("rules/a.html", '<h2 id="notes-1">Notes</h2>', "")
        self.assertEqual(self.lost()[:2], [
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
            "name rules/a.html#old-name is gone",
            "1 of the 2 names of mdBook's frame are gone from rules/b.html: menu"])

    def test_a_new_heading_can_keep_the_old_name_beside_it(self):
        self.edit("rules/b.html", '<h2 id="notes">Notes</h2>',
                  '<a id="notes"></a><h2 id="remarks">Remarks</h2>')
        self.assertEqual(self.lost(), [])

    def test_a_page_that_only_forwards_leads_to_something_that_is_there(self):
        self.write("rules/old.html", 'Now <a href="none.html">A</a>.')
        self.assertEqual(self.lost(), [
            "page rules/old.html led to rules/a.html, and leads to rules/none.html now",
            "page rules/old.html leads to rules/none.html, which this build does not have"])
        self.write("rules/old.html", 'Now <a href="b.html#none">A</a> or <a href="a.html">A</a>.')
        self.assertEqual(self.lost(), [
            "page rules/old.html leads to rules/b.html#none, which this build does not have"])
        self.write("rules/old.html", "Now A.")
        self.assertIn("page rules/old.html is not a page of mdBook and leads nowhere", self.lost())
        # An entry can send its readers elsewhere, but not account for a page that leads nowhere.
        self.write("rules/old.html", 'Now <a href="b.html">B</a>.')
        self.assertEqual(self.lost(self.entry("rules/old.html", to="rules/b.html")), [])
        self.write("rules/old.html", 'Now <a href="none.html">A</a>.')
        self.assertEqual(self.lost(self.entry("rules/old.html", to="rules/b.html")), [
            "page rules/old.html leads to rules/none.html, which this build does not have"])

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
        self.assertIn("1 losses against the book of v1.2.3:\n  page rules/old.html is gone",
                      out.getvalue())
        self.assertIn("holds no built book", err.getvalue())

    def test_a_link_from_outside_that_the_list_does_not_have_is_no_removal(self):
        self.recorded["given"] = {"a/b": {"commit": "0" * 40, "texts": {"README.md": ["none.html"]}}}
        self.assertEqual(addresses.to_record(addresses.missing(self.recorded, self.book)), [])


class RemovalTests(SmallBook):
    """A rule that is retired: its page only forwards, its files go, and print.html loses it."""

    RETIRED = ("data.json", "rules/a b.svg", "rules/a.html")

    def retire(self):
        self.write("rules/a.html", '<body>Retired. Now <a href="b.html">B</a>.</body>')
        self.write("rules/b.html", FRAME + '<h1 id="rule-b">B</h1><h2 id="notes">Notes</h2>')
        self.write("toc.html", '<a href="index.html">Start</a><a href="rules/b.html">B</a>')
        self.write("print.html", FRAME + (
            '<h1 id="start">Start</h1><h1 id="rule-b">B</h1><h2 id="notes">Notes</h2>'))
        for name in ("rules/a b.svg", "data.json"):
            (self.book / name).unlink()

    def test_without_a_record_it_fails_with_the_entry_to_add(self):
        self.retire()
        listed, removed = self.root / "list.json", self.root / "removed.json"
        listed.write_text(addresses.as_text(self.recorded), encoding="utf-8")
        removed.write_text('{"removed": []}')
        out = StringIO()
        with (mock.patch.object(addresses, "LIST", listed), redirect_stdout(out),
              mock.patch.object(addresses, "REMOVED", removed)):
            self.assertEqual(addresses.main(["check", str(self.book)]), 1)
            said = out.getvalue()
            self.assertEqual(said[said.index("FAIL"):].count("frame"), 1)
            self.assertIn("page rules/a.html only forwards now", said)
            self.assertIn("add this to removed.json", said)
            entry = json.loads(said[said.index("{"):])
            self.assertEqual(entry, self.entry(*self.RETIRED, to=""))
            entry["readers_go_to"] = "rules/a.html"
            removed.write_text(json.dumps({"removed": [entry]}))
            self.assertEqual(addresses.main(["check", str(self.book)]), 0)

    def test_a_record_covers_what_it_names_and_nothing_else(self):
        self.retire()
        self.assertEqual(self.lost(self.entry(*self.RETIRED, to="rules/a.html")), [])
        self.assertEqual(self.lost(self.entry("rules/a.html", "data.json", to="rules/b.html")),
                         ["file rules/a b.svg is gone"])
        (self.book / "rules/old.html").unlink()
        self.assertEqual(self.lost(self.entry(*self.RETIRED, to="rules/a.html")),
                         ["page rules/old.html is gone"])

    def test_a_heading_can_go_and_takes_its_name_on_the_print_page_with_it(self):
        self.edit("rules/a.html", '<h2 id="δt--5-k-why">ΔT &gt; 5 K: why?</h2>', "")
        self.assertEqual(len(self.lost()), 2)
        self.assertEqual(self.lost(self.entry("rules/a.html#δt--5-k-why", to="rules/a.html#notes")), [])

    def test_a_record_that_is_not_true_is_refused(self):
        self.refused("rules/a.html is still a page", self.entry("rules/a.html", to="rules/b.html"))
        self.refused("data.json is not gone", self.entry("data.json", to="rules/b.html"))
        self.refused("nome.json is not in the list", self.entry("nome.json", to="rules/b.html"))
        self.refused("Name the heading on its own page", self.entry("print.html#notes-2", to="rules/b.html"))
        self.refused("list is of v1.2.3", self.entry("data.json", to="rules/b.html", last_in="v1.10.0"))
        (self.book / "data.json").unlink()
        for to in ("rules/none.html", "rules/b.html#none", "data.json"):
            self.refused("which this build does not have", self.entry("data.json", to=to))

    def test_a_record_stays_when_the_next_release_is_recorded(self):
        old = self.entry(*self.RETIRED, "rules/b.html#gone", to="rules/a.html", last_in="v1.2.2")
        self.refused("rules/a b.svg is in the book of v1.2.3 again",
                     self.entry("rules/a b.svg", to="rules/a.html", last_in="v1.2.2"))
        self.retire()
        for name in ("rules/a b.svg", "data.json"):
            (self.source / name).unlink()
        self.recorded.update(addresses.describe(self.book, self.source))
        self.assertEqual(self.lost(old), [])

    def test_the_form_of_the_file_is_held(self):
        path = self.root / "removed.json"
        good = self.entry("a.html", to="b.html")
        for value, message in (
            ([], "has to be"), ({"removed": {}}, "has to be"), ({"removed": [], "x": 1}, "has to be"),
            ({"removed": [{**good, "why": "x"}]}, "entry 1: it has exactly"),
            ({"removed": [{**good, "gone": []}]}, "gone is a list"),
            ({"removed": [{**good, "gone": "a.html"}]}, "gone is a list"),
            ({"removed": [{**good, "last_in": "0.4.1"}]}, "last_in is"),
            ({"removed": [{**good, "readers_go_to": ""}]}, "readers_go_to is"),
            ({"removed": [good, good]}, "entry 2: a.html stands twice"),
        ):
            with self.subTest(value=value), self.assertRaisesRegex(addresses.AddressError, message):
                path.write_text(json.dumps(value))
                addresses.read_removed(path)
        path.write_text("{")
        with self.assertRaisesRegex(addresses.AddressError, "cannot read removed.json"):
            addresses.read_removed(path)
        self.assertIsInstance(addresses.read_removed(addresses.REMOVED), list)


class RepeatedHeadingTests(unittest.TestCase):
    """mdBook numbers headings of one text, so a new one can take the name of an older one."""

    PAGE = ('<h1 id="t">T</h1><h2 id="graph">Graph</h2><h3 id="rules">Rules</h3>'
            '<h2 id="card">Card</h2><h3 id="rules-1">Rules</h3><h2 id="last">Last</h2>')

    def moved(self, new, old=PAGE, **instead):
        entry = {"headings": addresses.Page(old).headings}
        return [loss.message for loss in addresses.led_elsewhere("p.html", entry, addresses.Page(new), instead)]

    def test_a_page_that_does_not_change_the_order_passes(self):
        self.assertEqual(self.moved(self.PAGE), [])
        self.assertEqual(self.moved(self.PAGE + '<h3 id="rules-2">Rules</h3>'), [])

    def test_a_heading_put_before_takes_the_name(self):
        new = ('<h1 id="t">T</h1><h2 id="ids">Ids</h2><h3 id="rules">Rules</h3><h2 id="graph">Graph</h2>'
               '<h3 id="rules-1">Rules</h3><h2 id="card">Card</h2><h3 id="rules-2">Rules</h3>')
        self.assertEqual(self.moved(new), [
            "heading link p.html#rules led to 'Rules' below 'Graph', and leads to 'Rules' below 'Ids' now",
            "heading link p.html#rules-1 led to 'Rules' below 'Card', and leads to 'Rules' below 'Graph' now"])

    def test_a_removed_heading_hands_its_name_on_even_when_the_other_name_is_kept(self):
        for kept in ("", '<a id="rules-1"></a>'):
            new = ('<h1 id="t">T</h1><h2 id="graph">Graph</h2><h2 id="card">Card</h2>'
                   f'{kept}<h3 id="rules">Rules</h3><h2 id="last">Last</h2>')
            self.assertEqual(self.moved(new), [
                "heading link p.html#rules led to 'Rules' below 'Graph', and leads to 'Rules' below 'Card' now"])

    def test_a_single_heading_that_moves_with_its_text_is_the_same_heading(self):
        self.assertEqual(self.moved(
            '<h1 id="t">T</h1><h2 id="last">Last</h2><h2 id="graph">Graph</h2><h3 id="rules">Rules</h3>'
            '<h2 id="card">Card</h2><h3 id="rules-1">Rules</h3>'), [])

    def test_a_single_heading_that_gets_a_namesake_before_it_is_found(self):
        old = '<h1 id="t">T</h1><h2 id="a">A</h2><h2 id="b">B</h2><h3 id="notes">Notes</h3>'
        new = ('<h1 id="t">T</h1><h2 id="a">A</h2><h3 id="notes">Notes</h3><h2 id="b">B</h2>'
               '<h3 id="notes-1">Notes</h3>')
        self.assertEqual(len(self.moved(new, old)), 1)

    def test_two_below_one_heading_keep_their_number(self):
        old = '<h1 id="t">T</h1><h2 id="n">N</h2><h2 id="n-1">N</h2>'
        for new in ('<h1 id="t">T</h1><h2 id="n">N</h2>',
                    '<h1 id="t">T</h1><h2 id="n">N</h2><h2 id="n-1">N</h2><h2 id="n-2">N</h2>'):
            self.assertTrue(self.moved(new, old))
        # The name of the one that has a new text is kept by hand.
        self.assertEqual(self.moved(
            '<h1 id="t">T</h1><h2 id="n">N</h2><a id="n-1"></a><h2 id="m">M</h2>', old), [])

    def test_the_heading_above_can_have_a_new_text(self):
        new = self.PAGE.replace('<h2 id="card">Card</h2>', '{}<h2 id="cards">Cards</h2>')
        self.assertEqual(self.moved(new.format('<p><a id="card"></a></p>')), [])
        self.assertEqual(self.moved(new.format(""), **{"card": "cards"}), [])

    def test_another_text_with_the_same_name_is_found(self):
        self.assertEqual(len(self.moved(
            self.PAGE.replace('<h3 id="rules-1">Rules</h3>', '<h3 id="rules-1">Rules 1</h3>'))), 1)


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

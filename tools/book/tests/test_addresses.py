import copy
import json
import os
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

from tools.book import addresses

FRAME = '<input id="menu"><h1>The book</h1><div id="search"></div>'


UNREADABLE = ('{"removed": [], "removed": []}', '{"pages": {"a.html": 1, "a.html": 2}}', "{", "[" * 100_000, '{"removed": ["\\ud800"]}', '{"removed": ' + "9" * 5_000 + "}")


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
            '<h2 id="δt--5-k-why">ΔT &gt; 5 K: why?</h2>'
            '<a name="old-name"></a><img src="a%20b.svg"><a href="../data.json?raw#x">data</a>'
            '<a href="#notes">up</a>'))
        self.write("rules/b.html", FRAME + (
            '<h1 id="rule-b">B</h1><h2 id="notes">Notes</h2><a href="a%20b.svg">drawing</a>'
            '<a href="../data.json">data</a><a href="../../elsewhere.json">out</a>'))
        self.write("toc.html", '<a href="index.html">Start</a><a href="rules/a.html">A</a>'
                   '<a href="rules/a.html#notes">N</a><a href="rules/b.html">B</a>')
        self.write("print.html", FRAME + (
            '<h1 id="start">Start</h1><h1 id="rule-a">A</h1><h2 id="notes">Notes</h2>'
            '<h2 id="notes-1">Notes</h2><h2 id="δt--5-k-why">ΔT &gt; 5 K: why?</h2>'
            '<h1 id="rule-b">B</h1>'
            '<h2 id="notes-2">Notes</h2>'))
        self.write("rules/old.html", '<body>Now <a href="a.html">A</a>.</body>')
        self.write("404.html", FRAME + '<h1 id="not-found">Not found</h1>')
        self.write("style-1234abcd.css", "")
        for name in ("rules/a b.svg", "data.json", "mutants/m.json"):
            self.write(name, "x")
            (self.source / name).parent.mkdir(parents=True, exist_ok=True)
            (self.source / name).write_text("x")
        self.record_again("v1.2.3")

    def record_again(self, release):
        self.recorded = {"release": release, "commit": "0" * 40, "base": addresses.BASE,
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

    def lost(self, *removed, frame_gone=()):
        return [loss.message for loss in addresses.missing(self.recorded, self.book, removed, frame_gone)]

    def printed(self, to):
        """The entry that the failing check prints, with the place for its readers filled in."""
        lost = addresses.missing(self.recorded, self.book)
        return self.entry(*addresses.to_record(lost), to=to, last_in=self.recorded["release"])

    def refused(self, message, *removed, **more):
        with self.assertRaisesRegex(addresses.AddressError, message):
            self.lost(*removed, **more)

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

    def test_a_name_that_a_person_put_on_the_first_page_is_not_one_of_the_frame(self):
        self.edit("index.html", '<h1 id="start">', '<a id="old-start"></a><h1 id="start">')
        described = addresses.describe(self.book, self.source)
        self.assertEqual(described["frame"], ["menu", "search"])
        self.assertEqual(described["pages"]["index.html"]["other"], ["old-start"])
        self.assertEqual({page: entry for page, entry in described["pages"].items() if page != "index.html"},
                         {page: entry for page, entry in self.recorded["pages"].items() if page != "index.html"})
        (self.book / "404.html").unlink()
        with self.assertRaisesRegex(addresses.AddressError, "has no 404.html"):
            addresses.describe(self.book, self.source)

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
        self.edit("print.html", '<h1 id="rule-b">B</h1>', '<h1 id="rule-b">C</h1>')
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

    def test_a_file_that_cannot_be_read_as_a_page_is_named(self):
        page = self.book / "rules/bad.html"
        page.write_bytes(b"<p>caf\xe9</p>")
        with self.assertRaisesRegex(addresses.AddressError, "rules/bad.html is not UTF-8"):
            addresses.read_book(self.book)
        page.unlink()
        for name in ("rules/bad.html", "rules/bad.json"):
            os.mkfifo(self.book / name)     # Reading it would wait for a writer for ever.
            with self.subTest(name=name), self.assertRaisesRegex(
                    addresses.AddressError, f"{name} is not a regular file"):
                addresses.read_book(self.book)
            (self.book / name).unlink()

    def test_a_definition_list_is_refused_because_its_terms_take_the_names_of_headings(self):
        self.edit("rules/a.html", '<h2 id="notes">', '<dl><dt id="notes">Notes</dt><dd>x</dd></dl><h2 id="notes">')
        with self.assertRaisesRegex(addresses.AddressError, "rules/a.html has a definition list, with the term #notes"):
            addresses.read_book(self.book)

    def test_a_heading_whose_name_an_old_link_has_is_found_by_the_link_before_it(self):
        """The heading Notes gets a new text and keeps its link, so the next Notes cannot have that name."""
        self.edit("rules/a.html", '<h2 id="notes">Notes</h2><h2 id="notes-1">Notes</h2>',
                  '<a id="notes"></a><h2 id="remarks">Remarks</h2><a id="notes-1"></a><h2 id="notes">Notes</h2>')
        self.edit("print.html", '<h2 id="notes">Notes</h2><h2 id="notes-1">Notes</h2>',
                  '<a id="notes"></a><h2 id="remarks">Remarks</h2><a id="notes-1"></a><h2 id="notes-2">Notes</h2>')
        self.edit("print.html", '<h1 id="rule-b">B</h1><h2 id="notes-2">',
                  '<h1 id="rule-b">B</h1><h2 id="notes-3">')
        self.assertEqual(self.lost(), [])
        self.record_again("v1.3.0")
        page, printed = (self.recorded["pages"][name] for name in ("rules/a.html", "print.html"))
        self.assertEqual(page["headings"]["notes-1"], [2, "Notes"])
        self.assertEqual(page["other"], ["notes", "old-name"])
        self.assertEqual(printed["headings"]["notes-2"], "rules/a.html#notes-1")
        self.assertEqual(printed["headings"]["notes-3"], "rules/b.html#notes")
        self.assertEqual(self.lost(), [])
        # Without its old link the name goes over to the other heading, which is no removal.
        self.edit("rules/a.html", '<a id="notes"></a>', "")
        self.assertEqual(self.lost(), ["name rules/a.html#notes was put there by hand, and is now the one that "
                                       "mdBook gives to the heading 'Notes'"])
        self.assertEqual(self.lost(self.printed("rules/a.html#remarks")), [])

    def test_a_heading_that_no_link_leads_to_is_refused(self):
        """A heading below it would look as if it stood below the section before."""
        page = self.book / "rules/a.html"
        good = page.read_text(encoding="utf-8")
        for name, heading in (("HTML", "<h2>Windows only</h2>"), ("no letter", '<h2 id="">—</h2>'),
                              ("a name of the frame", '<h2 id="menu">Menu</h2>'),
                              ("a name that an old link has", '<h2 id="old">Old</h2>'),
                              ("a text of the frame", "<h1>The book</h1>"),
                              ("a name that no person put there", '<sup id="fr-n-1"></sup><h2 id="">—</h2>')):
            with self.subTest(name=name):
                text = heading.rpartition("</")[0].rpartition(">")[2]
                page.write_text(good + '<a id="old"></a><h2 id="new">New</h2>' + heading, encoding="utf-8")
                for command in (self.lost, lambda: addresses.describe(self.book, self.source)):
                    with self.assertRaisesRegex(addresses.AddressError,
                                                rf"\Arules/a.html: no link leads to the heading '{text}', .* Put <a id="):
                        command()
                # What the message says to do.
                page.write_text(good + '<a id="a-new-name"></a>' + heading, encoding="utf-8")
                self.assertEqual(self.lost(), [])
                page.write_text(good, encoding="utf-8")

    def test_the_last_link_that_a_person_put_at_a_heading_names_it(self):
        page = addresses.Page('<h1 id="t">T</h1><a id="one"></a><a id="two"></a><sup id="note"></sup><h2 id="t">T</h2>'
                              '<a id="three"></a>text<h2 id="t">T</h2><a id="four"></a><h2 id="own">Own</h2><h2 id="t">T</h2>')
        self.assertEqual([heading.name for heading in page.outline], ["t", "two", None, "own", None])
        self.assertEqual(page.other, ["one", "note", "three", "four"])

    def test_a_page_with_many_links_before_its_headings_is_read_in_one_pass(self):
        start = time.process_time()
        page = addresses.Page("".join(f'<a id="a{i}"></a>' for i in range(40_000)) + '<h2 id="">—</h2>' * 40_000)
        self.assertEqual((len(page.outline), page.outline[0].name), (40_000, "a39999"))
        self.assertLess(time.process_time() - start, 10)

    def test_a_chapter_that_does_not_begin_with_its_title_is_named(self):
        """mdBook then puts the name of the chapter before it on the page that prints all."""
        self.edit("rules/b.html", '<h1 id="rule-b">', '<h2 id="before">Before</h2><h1 id="rule-b">')
        self.edit("print.html", '<h1 id="rule-b">', '<h1 id="vfd">VFD</h1><h2 id="before">Before</h2><h1 id="rule-b">')
        with self.assertRaisesRegex(addresses.AddressError, r"\Arules/b.html: the first heading has to be the title"):
            addresses.describe(self.book, self.source)

    def test_a_heading_with_a_number_in_its_text_does_not_disturb_the_print_page(self):
        """`Step 1` on one page makes mdBook call the second `Step` of another one `step-1-1` there."""
        steps = '<h2 id="step">Step</h2><h2 id="step-1{}">Step</h2>'
        self.edit("rules/a.html", '<h2 id="notes">Notes</h2>', '<h2 id="step-1">Step 1</h2><h2 id="notes">Notes</h2>')
        self.edit("print.html", '<h2 id="notes">Notes</h2>', '<h2 id="step-1">Step 1</h2><h2 id="notes">Notes</h2>')
        self.edit("rules/b.html", '<h2 id="notes">', steps.format("") + '<h2 id="notes">')
        self.edit("print.html", '<h2 id="notes-2">', steps.format("-1") + '<h2 id="notes-2">')
        self.record_again("v1.3.0")
        self.assertEqual(self.recorded["pages"]["print.html"]["headings"]["step-1-1"], "rules/b.html#step-1")

    def test_what_the_released_book_never_had_is_left_out_and_named(self):
        """The text stands in the tag, so no later build could make such a link good."""
        links = ["", "faults/", "rules/a", "rules/a.html#none", "rules/a.html#menu", "rules/a.html#old-name",
                 "rules/b.html#notes", "data.json#x", "//[x", "404.html", "toc.html#menu"]
        texts = {"README.md": links, "other.md": ["none.html"]}
        self.recorded["given"] = {"a/b": {"commit": "0" * 40, "texts": texts}}
        self.assertEqual(addresses.leave_out(self.recorded), [
            f"a/b: README.md gives {link!r}" for link in (
                "faults/", "rules/a.html#none", "data.json#x", "//[x", "toc.html#menu")
        ] + ["a/b: other.md gives 'none.html'"])
        self.assertEqual(self.recorded["given"]["a/b"]["texts"], {"README.md": [
            "", "rules/a", "rules/a.html#menu", "rules/a.html#old-name", "rules/b.html#notes", "404.html"]})
        self.assertEqual(self.lost(), [])

    def test_the_command_prints_what_it_leaves_out(self):
        out, listed = StringIO(), self.root / "list.json"
        with (mock.patch.object(addresses, "record", return_value=(self.recorded, ["a/b: README.md gives 'x'"])),
              redirect_stdout(out)):
            self.assertEqual(addresses.main(["record", "v1.2.3", "--output", str(listed)]), 0)
        self.assertIn("left out: a/b: README.md gives 'x', which the book of v1.2.3 does not have\n", out.getvalue())
        self.assertEqual(addresses.read_list(listed), self.recorded)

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

    def test_a_tag_that_is_not_here_has_to_be_fetched(self):
        with self.assertRaisesRegex(addresses.AddressError, "no tag v999.0.0 here. .* git fetch origin --tags"):
            addresses.record("v999.0.0", [], addresses.MDBOOK)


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

    def test_only_the_top_of_a_checkout_is_searched(self):
        self.git("remote", "add", "origin", "https://github.com/a-b/c.d")
        (self.root / "docs").mkdir()
        with self.assertRaisesRegex(addresses.AddressError, "docs is a folder in a checkout. Give the top"):
            addresses.given_by(self.root / "docs", "HEAD")
        (self.root.parent / "link").symlink_to(self.root)
        self.assertEqual(addresses.given_by(self.root.parent / "link", "HEAD")[0], "a-b/c.d")

    def test_a_text_that_is_not_utf_8_is_read_and_named(self):
        """It stands in a tag, so a refusal would stop the list of that release for ever."""
        self.git("remote", "add", "origin", "https://github.com/a-b/c.d")
        (self.root / "old.md").write_bytes(b"caf\xe9 " + addresses.BASE.encode() + b"a.html")
        (self.root / os.fsdecode(b"\xe9.md")).write_bytes(addresses.BASE.encode() + b"b.html")
        self.git("add", ".")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "--quiet", "-m", "x")
        with redirect_stdout(StringIO()) as said:
            texts = addresses.given_by(self.root, "HEAD")[1]["texts"]
        self.assertEqual(texts, {"README.md": ["registry.html"], "old.md": ["a.html"], "\\xe9.md": ["b.html"]})
        self.assertEqual(said.getvalue(), "a-b/c.d: old.md is not UTF-8, and was read with \ufffd in the place of what is wrong\n")

    def test_a_program_that_does_not_run_and_a_folder_that_is_not_there_are_one_line(self):
        program = self.root / "mdbook"
        program.write_text("x")
        with self.assertRaisesRegex(addresses.AddressError, "cannot run .*mdbook: Permission denied"):
            addresses.run([str(program), "--version"], self.root)
        said = StringIO()
        with redirect_stderr(said):
            self.assertEqual(addresses.main(["record", "v0.4.1", "--output", str(self.root / "no/list.json")]), 1)
        self.assertRegex(said.getvalue(), r"\AFAIL: --output: there is no folder .*/no\n\Z")

    def test_a_tag_without_a_book_and_an_mdbook_that_says_nothing_are_one_line(self):
        self.git("remote", "add", "origin", "https://github.com/a-b/c.d")
        self.git("tag", "v0.1.0")
        silent = self.root / "mdbook"
        silent.write_text("#!/bin/sh\n")
        silent.chmod(0o755)
        with mock.patch.object(addresses, "REPO", self.root):
            with self.assertRaisesRegex(addresses.AddressError, r"\Av0.1.0 has no book that this command can build\Z"):
                addresses.record("v0.1.0", [], silent)
            (self.root / "tools/book").mkdir(parents=True)
            (self.root / "tools/book/mdbook-version").write_text("v0.5.4\n")
            (self.root / "tools/book/generate.py").write_text("")
            self.git("add", "tools")
            self.git("-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "--quiet", "-m", "x")
            self.git("tag", "v0.2.0")
            with self.assertRaisesRegex(addresses.AddressError, "built with mdBook v0.5.4, and another program is here"):
                addresses.record("v0.2.0", [], silent)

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
        self.edit("rules/a.html", '<a name="old-name">', '<h3 id="new">New</h3><a name="old-name">')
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

    def test_a_book_that_could_not_be_recorded_fails_before_its_release(self):
        listed, said = self.root / "list.json", StringIO()
        listed.write_text(addresses.as_text(self.recorded), encoding="utf-8")
        self.edit("print.html", '<h1 id="rule-b">B</h1>', '<h1 id="rule-b">B</h1><h2 id="new">New</h2>')
        with mock.patch.object(addresses, "LIST", listed), redirect_stdout(StringIO()), redirect_stderr(said):
            self.assertEqual(addresses.main(["check", str(self.book)]), 1)
        self.assertIn("FAIL: print.html does not repeat the headings of the chapters", said.getvalue())

    def test_a_book_without_the_page_that_prints_all_can_have_an_entry_for_it(self):
        """Its headings need no place then. Without the contents they have none, and that is said."""
        listed, removed = self.root / "list.json", self.root / "removed.json"
        listed.write_text(addresses.as_text(self.recorded), encoding="utf-8")

        def check(*entries):
            removed.write_text(json.dumps({"removed": entries}))
            with (mock.patch.multiple(addresses, LIST=listed, REMOVED=removed),
                  redirect_stdout(StringIO()) as said, redirect_stderr(said)):
                return addresses.main(["check", str(self.book)]), said.getvalue()

        toc = self.book / "toc.html"
        contents = toc.read_text(encoding="utf-8")
        toc.unlink()
        code, said = check(self.entry("toc.html", to="index.html"))
        self.assertEqual((code, said), (1, "FAIL: toc.html is missing. It gives the order of the chapters that print.html repeats\n"))
        toc.write_text(contents, encoding="utf-8")
        (self.book / "print.html").unlink()
        self.assertIn("page print.html is gone", check()[1])
        self.assertEqual(check(self.entry("print.html", to="index.html"))[0], 0)
        self.record_again("v1.3.0")
        listed.write_text(addresses.as_text(self.recorded), encoding="utf-8")
        self.assertEqual(check()[0], 0)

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
        self.refused("Name it on its own page", self.entry("print.html#notes-2", to="rules/b.html"))
        self.refused("menu is not gone from mdBook's frame", frame_gone=["menu"])
        self.refused("list is of v1.2.3", self.entry("data.json", to="rules/b.html", last_in="v1.10.0"))
        (self.book / "data.json").unlink()
        for to in ("rules/none.html", "rules/b.html#none", "data.json"):
            self.refused("which this build does not have", self.entry("data.json", to=to))

    def test_a_record_stays_when_the_next_release_is_recorded(self):
        old = self.entry(*self.RETIRED, "rules/b.html#gone", to="rules/a.html", last_in="v1.2.2")
        self.refused("rules/a b.svg is in this build again",
                     self.entry("rules/a b.svg", to="rules/b.html", last_in="v1.2.2"))
        self.refused("rules/a.html is in this build again",
                     self.entry("rules/a.html", to="rules/b.html", last_in="v1.2.2"))
        self.retire()
        for name in ("rules/a b.svg", "data.json"):
            (self.source / name).unlink()
        self.record_again("v1.2.3")
        self.assertEqual(self.lost(old), [])

    def test_the_successor_of_a_retired_rule_can_be_retired_in_a_later_release(self):
        self.write("rules/c.html", FRAME + '<h1 id="rule-c">C</h1>')
        self.write("toc.html", '<a href="index.html">Start</a><a href="rules/a.html">A</a>'
                   '<a href="rules/b.html">B</a><a href="rules/c.html">C</a>')
        self.edit("print.html", '<h2 id="notes-2">Notes</h2>', '<h2 id="notes-2">Notes</h2><h1 id="rule-c">C</h1>')
        self.record_again("v1.2.3")
        printed = '<h1 id="start">Start</h1>{}<h1 id="rule-c">C</h1>'
        # A goes to B, and that is released.
        self.write("rules/a.html", '<body>Retired. Now <a href="b.html">B</a>.</body>')
        self.write("toc.html", '<a href="index.html">Start</a><a href="rules/b.html">B</a><a href="rules/c.html">C</a>')
        self.write("print.html", FRAME + printed.format('<h1 id="rule-b">B</h1><h2 id="notes">Notes</h2>'))
        first = self.printed("rules/a.html")
        self.assertEqual(self.lost(first), [])
        self.record_again("v1.3.0")
        # B goes to C, and A has to follow it.
        for old in ("a", "b"):
            self.write(f"rules/{old}.html", '<body>Retired. Now <a href="c.html">C</a>.</body>')
        self.write("rules/old.html", 'Now <a href="a.html">A</a>.')
        self.write("toc.html", '<a href="index.html">Start</a><a href="rules/c.html">C</a>')
        self.write("print.html", FRAME + printed.format(""))
        second = self.printed("rules/c.html")
        self.assertEqual((second["last_in"], second["gone"]), ("v1.3.0", ["rules/a.html", "rules/b.html"]))
        path = self.root / "removed.json"
        path.write_text(json.dumps({"removed": [first, second]}))
        self.assertEqual(self.lost(*addresses.read_removed(path)[0]), [])
        self.record_again("v1.4.0")
        self.assertEqual(self.lost(*addresses.read_removed(path)[0]), [])

    def test_a_removal_that_the_recorded_release_did_not_have_yet_needs_its_last_in(self):
        self.retire()
        self.refused("data.json was still in the book of v1.2.3. Write that release",
                     self.entry("data.json", to="rules/a.html", last_in="v1.2.2"))

    def test_an_anchor_can_go_and_takes_its_name_on_the_print_page_with_it(self):
        self.edit("rules/b.html", '<h2 id="notes">', '<a id="remarks"></a><h2 id="notes">')
        self.edit("print.html", '<h2 id="notes-2">', '<a id="remarks"></a><a id="print-only"></a><h2 id="notes-2">')
        self.record_again("v1.2.3")
        for page in ("rules/b.html", "print.html"):
            self.edit(page, '<a id="remarks"></a>', "")
        self.assertEqual(self.lost(), ["name print.html#remarks is gone", "name rules/b.html#remarks is gone"])
        entry = self.printed("rules/b.html#notes")
        self.assertEqual(entry["gone"], ["rules/b.html#remarks"])
        self.assertEqual(self.lost(entry), [])
        self.refused("Name it on its own page", self.entry("print.html#remarks", to="rules/b.html"))
        # A name that only the print page has stands for itself.
        self.edit("print.html", '<a id="print-only"></a>', "")
        entry = self.printed("rules/b.html#notes")
        self.assertEqual(entry["gone"], ["print.html#print-only", "rules/b.html#remarks"])
        self.assertEqual(self.lost(entry), [])

    def test_names_of_the_frame_can_go_with_an_update_of_mdbook(self):
        for path in self.book.rglob("*.html"):
            path.write_text(path.read_text().replace('id="menu"', 'id="mdbook-menu"'))
        self.assertEqual(self.lost(), [
            "1 of the 2 names of mdBook's frame are gone from every page. When mdBook was updated on purpose, "
            'add them to frame_gone in removed-addresses.json: ["menu"]'])
        self.assertEqual(addresses.to_record(addresses.missing(self.recorded, self.book)), [])
        self.assertEqual(self.lost(frame_gone=["menu"]), [])
        # Every name is new: the pages are still pages of the book, and one that lost its frame is found.
        for path in self.book.rglob("*.html"):
            path.write_text(path.read_text().replace('id="search"', 'id="mdbook-search"'))
        self.assertEqual(len(self.lost()), 1)
        self.assertEqual(self.lost(frame_gone=["menu", "search"]), [])
        self.write("rules/b.html", '<h1 id="rule-b">B</h1><h2 id="notes">Notes</h2><a href="a.html">A</a>')
        self.assertEqual(self.lost(frame_gone=["menu", "search"]), [
            "page rules/b.html only forwards now, without mdBook's frame"])
        # The names stay in the file when the next release is recorded.
        self.setUp()
        self.recorded["frame"] = ["search"]
        self.edit("404.html", '<input id="menu">', "")
        self.assertEqual(self.lost(frame_gone=["menu"]), [])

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
            ({"removed": [good, good]}, "entry 2: a.html stands twice for v1.2.3"),
            ({"removed": [{**good, "gone": ["a.html#b", "a.html#b"]}]}, "a.html#b stands twice"),
            ({"removed": [{**good, "last_in": "v1.0." + "9" * 5_000}]}, "last_in is"),
            ({"removed": [], "frame_gone": "menu"}, "has to be"),
            ({"removed": [], "frame_gone": [1]}, "has to be"),
        ):
            with self.subTest(value=value), self.assertRaisesRegex(addresses.AddressError, message):
                path.write_text(json.dumps(value))
                addresses.read_removed(path)
        for text in UNREADABLE:
            path.write_text(text)
            with self.subTest(text=text[:20]), self.assertRaisesRegex(
                    addresses.AddressError, "cannot read removed.json"):
                addresses.read_removed(path)
        path.write_text(json.dumps({"removed": [good], "frame_gone": ["menu"]}))
        self.assertEqual(addresses.read_removed(path), ([good], ["menu"]))
        # A page can lead to another successor later, and a name can come back and go again.
        for one in ("a.html", "a.html#b"):
            first = {**good, "gone": [one]}
            path.write_text(json.dumps({"removed": [first, {**first, "last_in": "v1.3.0"}]}))
            self.assertEqual(len(addresses.read_removed(path)[0]), 2)
        self.assertIsInstance(addresses.read_removed(addresses.REMOVED)[0], list)


class RemovedSectionTests(SmallBook):
    """Sections with the same headings in them, as the schema has: what a removal hands on is not hidden."""

    OLD = (("graph", "Graph", "rules", "stance"), ("card", "Card", "rules"), ("last", "Last"))

    def sections(self, *sections):
        """Write the page as mdBook does, with a count at each name that the page had before."""
        seen, html = {}, '<h1 id="rule-b">B</h1>'
        for name, text, *below in sections:
            for level, one, said in ((2, name, text), *((3, name, name.title()) for name in below)):
                count = seen[one] = seen.get(one, -1) + 1
                html += f'<h{level} id="{one}{f"-{count}" if count else ""}">{said}</h{level}>'
        self.write("rules/b.html", FRAME + html)
        self.write("toc.html", '<a href="index.html">Start</a><a href="rules/b.html">B</a>')
        self.write("print.html", FRAME + '<h1 id="start">Start</h1>' + html)

    def setUp(self):
        super().setUp()
        self.sections(*self.OLD)
        self.record_again("v1.2.3")

    def gone(self):
        return addresses.to_record(addresses.missing(self.recorded, self.book))

    def test_a_new_section_before_the_others_is_found_by_the_command(self):
        self.sections(("ids", "Ids", "rules"), *self.OLD)
        self.assertEqual(self.lost(), [
            "heading link rules/b.html#rules led to 'Rules' below 'Graph', and leads to 'Rules' below 'Ids' now",
            "heading link rules/b.html#rules-1 led to 'Rules' below 'Card', and leads to 'Rules' below 'Graph' now"])

    def test_a_removed_section_names_the_heading_whose_name_goes_to_another_section(self):
        self.sections(*self.OLD[1:])
        self.assertIn("heading link rules/b.html#rules led to 'Rules' below 'Graph', and leads to 'Rules' below "
                      "'Card' now", self.lost())
        every = [f"rules/b.html#{name}" for name in ("graph", "rules", "rules-1", "stance")]
        self.assertEqual(self.gone(), every)
        for to in ("rules/b.html", "rules/b.html#card", "rules/b.html#last"):
            with self.subTest(to=to):
                self.assertEqual(self.lost(self.printed(to)), [])
                # An entry that leaves it out does not hide it, wherever it sends its readers.
                self.assertEqual(self.lost(self.entry(*(one for one in every if one != "rules/b.html#rules"), to=to)), [
                    "heading link rules/b.html#rules led to 'Rules' below 'Graph', and leads to 'Rules' "
                    "below 'Card' now"])

    def test_a_heading_that_no_longer_stands_below_any_other_is_found_too(self):
        self.write("rules/b.html", FRAME + '<h2 id="rules">Rules</h2><h1 id="rule-b">B</h1>'
                   '<h2 id="card">Card</h2><h3 id="rules-1">Rules</h3><h2 id="last">Last</h2>')
        self.assertIn("rules/b.html#rules", self.gone())

    def test_a_section_with_the_text_of_the_removed_one_does_not_hide_it(self):
        twins = (("part", "Part", "rules"), ("part", "Part", "rules"), ("last", "Last"))
        self.sections(*twins)
        self.record_again("v1.2.3")
        self.sections(*twins[1:])
        self.assertEqual(self.gone(), [f"rules/b.html#{name}" for name in ("part", "part-1", "rules", "rules-1")])

    def test_a_new_text_of_the_heading_above_is_no_other_section(self):
        self.sections(self.OLD[0], ("cards", "Cards", "rules"), self.OLD[2])
        self.assertEqual(self.gone(), ["rules/b.html#card", "rules/b.html#rules-1"])
        # Both entries are true: the printed one, and the one with only the heading that has a new text.
        self.assertEqual(self.lost(self.printed("rules/b.html#cards")), [])
        self.assertEqual(self.lost(self.entry("rules/b.html#card", to="rules/b.html#cards")), [])
        self.assertEqual(len(self.lost(self.entry("rules/b.html#card", to="rules/b.html#last"))), 1)

    def test_a_new_name_with_the_same_text_above_is_only_that(self):
        self.edit("rules/b.html", 'id="card"', 'id="the-card"')
        self.assertEqual(self.gone(), ["rules/b.html#card"])

    def test_a_removed_heading_stays_recorded_after_the_next_release(self):
        self.sections(("graph", "Graph", "stance"), *self.OLD[1:])
        entry = self.printed("rules/b.html#graph")
        self.assertEqual(entry["gone"], ["rules/b.html#rules", "rules/b.html#rules-1"])
        self.assertEqual(self.lost(entry), [])
        self.record_again("v1.3.0")
        self.assertIn("rules", self.recorded["pages"]["rules/b.html"]["headings"])
        self.assertEqual(self.lost(entry), [])
        # The name goes again, and gets an entry of the release that had it.
        self.sections(("graph", "Graph", "stance"), ("card", "Card"), self.OLD[2])
        again = self.printed("rules/b.html#card")
        self.assertEqual((again["last_in"], again["gone"]), ("v1.3.0", ["rules/b.html#rules"]))
        self.assertEqual(self.lost(entry, again), [])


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

    UNIQUE = ('<h1 id="t">T</h1><h2 id="graph">Graph</h2><h3 id="stance">Stance</h3><h4 id="why">Why</h4>'
              '<h2 id="card">Card</h2><h2 id="last">Last</h2>')

    def test_a_name_that_stands_once_has_to_stay_below_its_heading(self):
        new = self.UNIQUE.replace('<h3 id="stance">Stance</h3><h4 id="why">Why</h4>', "")
        new = new.replace('<h2 id="last">', '<h3 id="stance">Stance</h3><h4 id="why">Why</h4><h2 id="last">')
        both = ["heading link p.html#stance led to 'Stance' below 'Graph', and leads to 'Stance' below 'Card' now",
                "heading link p.html#why led to 'Why' below 'Stance', and leads to 'Why' below 'Stance' now, "
                "which may be another one"]
        self.assertEqual(self.moved(new, self.UNIQUE), both)
        # The section did move: its entry sends its readers to its own name, and what stands in it went along.
        self.assertEqual(self.moved(new, self.UNIQUE, stance="stance"), both[:1])
        self.assertEqual(self.moved(new, self.UNIQUE, stance="graph"), both)
        # The section above is gone too.
        self.assertEqual(self.moved(new.replace('<h2 id="graph">Graph</h2>', ""), self.UNIQUE), both)
        self.assertEqual(self.moved(new.replace('<h2 id="graph">Graph</h2>', ""), self.UNIQUE, graph="last"), both)

    def test_a_section_that_passes_to_another_one_of_the_same_words_is_found(self):
        old = '<h1 id="t">T</h1><h2 id="part">Part</h2><h2 id="part-1">Part</h2><h3 id="why">Why</h3>'
        new = '<h1 id="t">T</h1><h2 id="part">Part</h2><h3 id="why">Why</h3>'
        self.assertEqual([message.split()[2] for message in self.moved(new, old)], ["p.html#part", "p.html#why"])

    def test_the_title_of_a_page_can_change_without_a_word_about_its_sections(self):
        self.assertEqual(self.moved(self.UNIQUE.replace('<h1 id="t">T</h1>', '<h1 id="u">U</h1>'), self.UNIQUE), [])
        # Two headings of the first level are two sections, and the first of them is no title.
        old = self.UNIQUE + '<h1 id="more">More</h1>'
        self.assertEqual(len(self.moved(old.replace('<h1 id="t">T</h1>', '<h1 id="u">U</h1>'), old)), 5)

    def test_a_new_page_without_one_title_is_not_the_old_one_with_a_new_title(self):
        new = self.UNIQUE.replace('<h1 id="t">T</h1>', '<h1 id="u">U</h1>').replace(
            '<h2 id="last">', '<h1 id="v">V</h1><h2 id="last">')
        self.assertIn("heading link p.html#graph led to 'Graph' below 'T', and leads to 'Graph' below 'U' now",
                      self.moved(new, self.UNIQUE))

    def test_a_heading_that_an_entry_sends_elsewhere_is_not_looked_for_by_its_text(self):
        """Another section has the words of the one that went, and a name that a person gave it."""
        new = ('<h1 id="t">T</h1><h2 id="graph">Graph</h2><h2 id="last">Last</h2><h2 id="other">Card</h2>'
               '<h3 id="rules">Rules</h3>')
        old = '<h1 id="t">T</h1><h2 id="graph">Graph</h2><h2 id="card">Card</h2><h3 id="rules">Rules</h3><h2 id="last">Last</h2>'
        self.assertEqual(self.moved(new, old), [])
        self.assertEqual(len(self.moved(new, old, card="last")), 1)

    def test_a_number_in_a_text_is_not_the_number_of_mdbook(self):
        old = '<h1 id="t">T</h1><h2 id="step">Step</h2><h2 id="step-1">Step 1</h2>'
        new = ('<h1 id="t">T</h1><h2 id="step">Step</h2><h2 id="other">Other</h2><h3 id="step-1">Step</h3>'
               '<h2 id="step-1-1">Step 1</h2>')
        self.assertEqual(self.moved(new, old), [
            "heading link p.html#step-1 led to 'Step 1' below 'T', and leads to 'Step' below 'Other' now"])
        self.assertEqual(self.moved(old, old), [])

    def test_a_name_that_a_person_gave_to_a_heading_can_go_to_another_text(self):
        old = self.UNIQUE.replace('<h2 id="card">Card</h2>', '<h2 id="c-1">Card</h2>')
        self.assertEqual(self.moved(old.replace(">Card<", ">Cards<"), old), [])

    def test_many_headings_of_one_text_are_compared_in_one_pass(self):
        page = '<h1 id="t">T</h1><h2 id="n">N</h2>' + "".join(f'<h2 id="n-{i}">N</h2>' for i in range(1, 20_000))
        start = time.process_time()
        self.assertEqual(self.moved(page, page), [])
        self.assertLess(time.process_time() - start, 20)

    def test_two_below_one_heading_keep_their_number(self):
        old = '<h1 id="t">T</h1><h2 id="n">N</h2><h2 id="n-1">N</h2>'
        for new in ('<h1 id="t">T</h1><h2 id="n">N</h2>',
                    '<h1 id="t">T</h1><h2 id="n">N</h2><h2 id="n-1">N</h2><h2 id="n-2">N</h2>'):
            self.assertTrue(self.moved(new, old))
        # The name of the one that went is kept by hand, and leads to the other.
        self.assertEqual(self.moved('<h1 id="t">T</h1><a id="n-1"></a><h2 id="n">N</h2>', old), [
            "heading link p.html#n led to 'N' below 'T', and leads to 'N' below 'T' now, which may be another one"])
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

    def test_a_list_that_a_person_broke_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "list.json"
            for text in UNREADABLE:
                path.write_text(text)
                with self.subTest(text=text[:20]), self.assertRaisesRegex(
                        addresses.AddressError, "cannot read list.json"):
                    addresses.read_list(path)
            good = self.recorded
            page = {"frame": True, "headings": {"a": [1, "A"]}, "other": []}
            for name, value in {
                "a list": [], "a number": 1, "nothing": {}, "a field more": {**good, "x": 1},
                "a release": {**good, "release": "1"}, "the frame": {**good, "frame": [1]},
                "the files": {**good, "files": []}, "a file": {**good, "files": {"linked": [[]], "not_linked": []}},
                "the texts": {**good, "given": {"a/b": {"commit": "x", "texts": []}}},
                "a text": {**good, "given": {"a/b": {"commit": "x", "texts": {"README.md": "x"}}}},
                "the pages": {**good, "pages": []},
                **{f"a page: {broken}": {**good, "pages": {"a.html": {**page, **broken}}} for broken in (
                    {"frame": 1}, {"other": [None]}, {"to": "x"}, {"headings": []}, {"headings": {"a": "A"}},
                    {"headings": {"a": ["1", "A"]}}, {"more": 1})},
                "a printed heading": {**good, "pages": {"print.html": page}},
            }.items():
                path.write_text(json.dumps(value))
                with self.subTest(name=name), self.assertRaisesRegex(
                        addresses.AddressError, "list.json does not have the form"):
                    addresses.read_list(path)
            with mock.patch.object(addresses, "LIST", path), redirect_stderr(StringIO()) as said:
                self.assertEqual(addresses.main(["check"]), 1)
            self.assertTrue(said.getvalue().startswith("FAIL: list.json does not have"))
        self.assertEqual(addresses.read_list(addresses.LIST), self.recorded)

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

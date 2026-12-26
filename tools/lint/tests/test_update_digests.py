"""tools/update_digests.py on a small library: five bundles, their evidence and a stand-in `oce`."""

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from tools import update_digests as digests
from tools.lint import package
from tools.lint.tests import binding_locks, fake_oce

PRODUCT = digests.ROOT
OCE = Path("oce")
CONTRACT = ("0.14.0", {"type": "object"})
# The four bundles that the site controls of the binding fixture copy, and one routine.
BUNDLES = {
    "AHU-0031": "faults/ahu/AHU-0031",
    "AHU-0040": "faults/ahu/AHU-0040",
    "HW-0003": "faults/hw/HW-0003",
    "VAV-0005": "faults/vav/VAV-0005",
    "G36-05-03-ZONE-STATE": "routines/g36/zones/thermal/zone-state",
}
COPIED = (
    "ENGINE_PIN",
    "registry.json",
    "src/bundles.rs",
    "docs/design/binding-exchange.md",
    "routines/ontology",
    "points",
    "tools/lint/tests/fixtures/binding",
)
CARD = "faults/hw/HW-0003/card.md"
GRAPH = "faults/hw/HW-0003/graph.oce"
ANSWERS = digests.FIXTURE + "private/answers.txt"
REQUESTS = digests.FIXTURE + "requests.txt"


def git(root, *arguments):
    identity = ("-c", "user.name=test", "-c", "user.email=test@example.invalid")
    subprocess.run(
        ["git", *identity, *arguments], cwd=root, check=True, capture_output=True
    )


def commit(root):
    git(root, "add", "--all")
    git(root, "commit", "--quiet", "--no-verify", "--message", "test")


def edit(root, name, old, new):
    path = root / name
    text = path.read_text("utf-8")
    if text.count(old) != 1:
        raise AssertionError(f"{name}: {text.count(old)} times {old!r}")
    path.write_text(text.replace(old, new), "utf-8")


def freeze(root):
    """What a person does after the independent check: enter the digests of the answers."""
    measured = binding_locks.run(str(root))
    for lock, (place, _) in digests.FROZEN.items():
        digests.put(root, place, measured[lock])


def small_library(root):
    ignore = shutil.ignore_patterns("__pycache__")
    for name in (*COPIED, *BUNDLES.values()):
        source, target = PRODUCT / name, root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, target, ignore=ignore)
        else:
            shutil.copy(source, target)
    tests = root / digests.TESTS
    for source in (PRODUCT / digests.TESTS).glob("*.py"):
        shutil.copy(source, tests / source.name)
    subjects = tests / "binding_subjects"
    subjects.mkdir()
    for source in (PRODUCT / digests.TESTS / "binding_subjects").glob(
        "provided-*.jsonld"
    ):
        shutil.copy(source, subjects / source.name)
    for name in (REQUESTS, ANSWERS):
        lines = (root / name).read_text("utf-8").splitlines(keepends=True)
        kept = [line for line in lines if line.split()[0] in BUNDLES]
        (root / name).write_text("".join(kept), "utf-8")
    index = json.loads((root / "registry.json").read_bytes())
    index["bundles"] = [row for row in index["bundles"] if row["id"] in BUNDLES]
    (root / "registry.json").write_text(json.dumps(index))
    (root / ".gitignore").write_text("/target/\n__pycache__/\n")
    git(root, "init", "--quiet", "--template=")
    # The stand-in names other content ids than the engine, so the first run moves all five.
    freeze(root)
    commit(root)
    digests.update(root, OCE, CONTRACT, write=True, allowed=BUNDLES)
    commit(root)
    # Every test copies this folder, and most of its files are loose objects.
    git(root, "repack", "-a", "-d", "--quiet")


class UpdateDigests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(mock.patch.object(digests, "invoke", fake_oce.invoke))
        temporary = TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.elsewhere = Path(temporary.name)
        cls.template = cls.elsewhere / "template"
        cls.template.mkdir()
        small_library(cls.template)

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "library"
        shutil.copytree(self.template, self.root)
        # No step may depend on the folder that the command is started from.
        self.enterContext(contextlib.chdir(self.elsewhere))

    def run_command(self, *allowed, write=True):
        status, output = digests.update(
            self.root, OCE, CONTRACT, write=write, allowed=allowed
        )
        self.assertEqual(list((self.root / "target").iterdir()), [])
        return status, output

    def tree(self):
        return digests.snapshot(self.root)

    def moved_files(self, before):
        after = self.tree()
        return {
            n for n in before.keys() | after.keys() if before.get(n) != after.get(n)
        }

    @contextlib.contextmanager
    def nothing_written(self):
        before = self.tree()
        yield
        self.assertEqual(self.moved_files(before), set())

    def assert_second_run_changes_nothing(self, *allowed):
        with self.nothing_written():
            status, output = self.run_command(*allowed)
        self.assertEqual(status, 0)
        self.assertIn("Nothing to do", output)

    def content_id(self, bundle):
        rows = json.loads((self.root / "registry.json").read_bytes())["bundles"]
        return {row["id"]: row["content_id"] for row in rows}[bundle]

    def edit_graph(self, name=GRAPH):
        path = self.root / name
        path.write_text(path.read_text() + "block extra = CDL.Logical.Not\n")

    def test_a_clean_tree_has_nothing_to_do(self):
        self.assert_second_run_changes_nothing()
        status, output = self.run_command(write=False)
        self.assertEqual(status, 0)
        self.assertIn("No content id moved: 5 bundles", output)

    def test_a_text_edit_of_a_card_moves_no_id_and_no_stamp(self):
        edit(self.root, CARD, "\n---\n", "\n---\nOne more sentence.\n")
        edited = self.tree()
        with self.nothing_written():
            status, planned = self.run_command(write=False)
        self.assertEqual(status, 1)
        self.assertIn("Nothing was written (--check)", planned)

        status, output = self.run_command()
        self.assertEqual(status, 0)
        tests = digests.TESTS
        self.assertEqual(
            self.moved_files(edited),
            {
                "registry.json",
                "docs/design/binding-exchange.md",
                digests.README,
                digests.EVIDENCE,
                tests + "binding_sites.py",
                tests + "binding_private_sites.py",
                tests + "binding_qualification.py",
            },
        )
        # Both reports list the same digests, and each one is old and new in full.
        self.assertEqual(planned.partition("\n")[2], output.partition("\n")[2])
        row = re.search(
            r"\| `registry.json` \| (\S+card\.md\S+) \| `(\w+)` \| `(\w+)` \|", output
        )
        self.assertEqual(row[1], "bundles.HW-0003.files.card.md.sha256")
        self.assertIn(row[2].encode(), edited["registry.json"])
        self.assertIn(row[3].encode(), self.tree()["registry.json"])
        self.assertIn("No content id moved", output)
        self.assertIn("- source `c`: HW-0003 (5)", output)
        self.assertIn("have the bytes of the last commit", output)
        self.assertIn("not the independent check", output)
        self.assertIn('no new entry under "Re-pins"', output)
        self.assert_second_run_changes_nothing()

    def test_the_entry_in_the_fixture_readme_moves_only_the_listing(self):
        edit(self.root, CARD, "\n---\n", "\n---\nOne more sentence.\n")
        self.run_command()
        edit(
            self.root,
            digests.README,
            "\n## Re-freezes\n",
            "\nAn entry.\n\n## Re-freezes\n",
        )
        before = self.tree()
        status, output = self.run_command()
        self.assertEqual(status, 0)
        self.assertEqual(
            self.moved_files(before), {place.path for place in digests.LISTING}
        )
        self.assertNotIn("no new entry", output)

    def test_a_dictionary_edit_moves_the_requests_that_cite_it(self):
        path = self.root / "points/hw.points.json"
        document = json.loads(path.read_bytes())
        document["notes"] += " One more sentence."
        path.write_text(json.dumps(document))
        before = self.tree()
        status, output = self.run_command()
        self.assertEqual(status, 0)
        self.assertNotIn("registry.json", self.moved_files(before))
        self.assertIn("DICTIONARY_LISTING_SHA256", output)
        self.assertIn("- source `d`: HW-0003 (5)", output)

    def test_a_graph_edit_needs_the_option(self):
        old = self.content_id("HW-0003")
        self.edit_graph()
        edit(
            self.root, "faults/ahu/AHU-0040/card.md", "\n---\n", "\n---\nA sentence.\n"
        )
        for write in (False, True):
            with self.nothing_written(), self.assertRaises(digests.Refused) as refused:
                self.run_command(write=write)
            text = str(refused.exception)
            self.assertRegex(
                text, rf"\| `HW-0003` \| `{old}` \| `oce:canon1:\w{{64}}` \|"
            )
            self.assertNotIn("AHU-0040", text)
            self.assertIn("--allow-content-id-change HW-0003", text)

    def test_a_graph_edit_with_the_option_moves_the_whole_bundle(self):
        old = self.content_id("HW-0003")
        self.edit_graph()
        before = self.tree()
        status, output = self.run_command("HW-0003")
        self.assertEqual(status, 0)
        new = self.content_id("HW-0003")
        self.assertNotEqual(old, new)
        self.assertIn(f"| `HW-0003` | `{old}` | `{new}` |", output)
        folder = BUNDLES["HW-0003"]
        for name in ("graph.cxf.jsonld", "receipt.json", "card.md"):
            self.assertIn(f"{folder}/{name}", self.moved_files(before))
        receipt = json.loads((self.root / folder / "receipt.json").read_bytes())
        self.assertEqual(receipt["content_id"], new)
        self.assert_second_run_changes_nothing("HW-0003")

    def test_an_uncommitted_earlier_edit_of_a_graph_is_still_noticed(self):
        # The first run wrote a consistent new stamp, so only the last commit shows the move.
        old = self.content_id("HW-0003")
        self.edit_graph()
        self.run_command("HW-0003")
        edit(self.root, CARD, "\n---\n", "\n---\nOne more sentence.\n")
        with self.nothing_written(), self.assertRaisesRegex(digests.Refused, old):
            self.run_command()
        commit(self.root)
        self.assertEqual(self.run_command()[0], 0)

    def test_a_committed_graph_under_an_old_stamp_is_noticed(self):
        self.edit_graph()
        commit(self.root)
        with self.assertRaisesRegex(digests.Refused, "HW-0003"):
            self.run_command()

    def test_a_record_of_a_graph_moves_its_bytes_and_not_its_id(self):
        path = self.root / GRAPH
        path.write_text(path.read_text().replace('@record("', '@record("X', 1))
        before = self.tree()
        status, output = self.run_command()
        self.assertEqual(status, 0)
        self.assertIn(
            f"{BUNDLES['HW-0003']}/graph.cxf.jsonld", self.moved_files(before)
        )
        self.assertIn("No content id moved", output)
        self.assertIn("- `cxf_sha256`, source `g`: HW-0003 (5)", output)

    def test_a_routine_is_held_like_a_fault(self):
        routine = "G36-05-03-ZONE-STATE"
        self.edit_graph(BUNDLES[routine] + "/graph.oce")
        with self.nothing_written(), self.assertRaisesRegex(digests.Refused, routine):
            self.run_command()
        self.assertEqual(self.run_command(routine)[0], 0)

    def test_the_option_names_exactly_the_bundles_that_move(self):
        self.edit_graph()
        for allowed in (["AHU-0031", "HW-0003"], ["HW-0030", "HW-0003"]):
            with (
                self.nothing_written(),
                self.assertRaisesRegex(ValueError, "names (AHU-0031|HW-0030), whose"),
            ):
                self.run_command(*allowed)
        with self.assertRaisesRegex(digests.Refused, "HW-0003"):
            self.edit_graph("faults/ahu/AHU-0040/graph.oce")
            self.run_command("AHU-0040")

    def test_a_new_bundle_is_reported_and_stamped(self):
        source, target = (
            self.root / f"faults/hw/{name}" for name in ("HW-0003", "HW-0030")
        )
        shutil.copytree(source, target)
        (target / "receipt.json").unlink()
        card = (target / "card.md").read_text("utf-8").replace("HW-0003", "HW-0030")
        (target / "card.md").write_text(
            re.sub(r"verified:\n(  .*\n)+", "", card), "utf-8"
        )
        status, output = self.run_command()
        self.assertEqual(status, 0)
        self.assertIn(
            f"| `HW-0030` | none (new) | `{self.content_id('HW-0030')}` |", output
        )
        self.assertIn("requests.txt` has no line for HW-0030", output)

    def test_a_removed_bundle_needs_the_option(self):
        shutil.rmtree(self.root / BUNDLES["G36-05-03-ZONE-STATE"])
        with self.nothing_written():
            with self.assertRaisesRegex(digests.Refused, r"none \(removed\)"):
                self.run_command()
            # Its evidence is written by hand, so a person removes it.
            with self.assertRaisesRegex(ValueError, "a line for G36-05-03-ZONE-STATE"):
                self.run_command("G36-05-03-ZONE-STATE")

    def test_a_stamp_that_was_taken_away_needs_the_option(self):
        folder = self.root / BUNDLES["HW-0003"]
        card = (folder / "card.md").read_text("utf-8")
        card = re.sub(r"verified:\n(  .*\n)+", "", card)
        card = card.replace("\nstatus: verified\n", "\nstatus: draft\n")
        (folder / "card.md").write_text(card, "utf-8")
        (folder / "receipt.json").unlink()
        with self.assertRaisesRegex(digests.Refused, r"none \(now a draft\)"):
            self.run_command()

    def test_a_failing_step_leaves_the_tree_as_it_was(self):
        edit(self.root, CARD, "\n---\n", "\n---\nOne more sentence.\n")
        graph = self.root / "faults/vav/VAV-0005/graph.oce"
        text = graph.read_text()
        for comment, message in (
            ("# refused\n", r"VAV-0005/graph.oce: oce emit exited 2: syntax \(refused"),
            ("# breaks\n", "VAV-0005: oce verify exited 1; not as expected: "),
        ):
            graph.write_text(text + comment)
            with self.nothing_written(), self.assertRaisesRegex(ValueError, message):
                self.run_command()

    def test_a_write_that_fails_halfway_is_taken_back(self):
        edit(self.root, CARD, "\n---\n", "\n---\nOne more sentence.\n")
        new = self.root / "evidence/HW-0003/witnesses/mutants/extra.oce"
        new.parent.mkdir(parents=True)
        new.write_text("sequence hw_0003\n")
        replace, calls = os.replace, []

        def fail_on_the_fifth(source, target):
            calls.append(target)
            if len(calls) == 5:
                raise OSError("disk")
            replace(source, target)

        with (
            self.nothing_written(),
            mock.patch.object(digests.os, "replace", fail_on_the_fifth),
            self.assertRaisesRegex(OSError, "disk"),
        ):
            self.run_command()
        self.assertGreater(len(calls), 5)
        self.assertFalse(new.with_suffix(".cxf.jsonld").exists())

    def test_an_edit_during_the_run_is_not_overwritten(self):
        edit(self.root, CARD, "\n---\n", "\n---\nOne more sentence.\n")
        write = package.write

        def edit_meanwhile(tree):
            write(tree)
            (self.root / "registry.json").write_text("{}")

        with (
            mock.patch.object(package, "write", edit_meanwhile),
            self.assertRaisesRegex(ValueError, "registry.json was edited while"),
        ):
            self.run_command()
        self.assertEqual((self.root / "registry.json").read_text(), "{}")

    def test_a_moved_answer_is_refused(self):
        edit(self.root, ANSWERS, "HW-0003 yes 84C+a", "HW-0003 yes 84C-a")
        edit(self.root, CARD, "\n---\n", "\n---\nOne more sentence.\n")
        with self.nothing_written(), self.assertRaises(digests.Refused) as refused:
            self.run_command()
        text = str(refused.exception)
        self.assertIn("- HW-0003, scenario base\n", text)
        self.assertNotIn("AHU-0031", text)
        self.assertIn("NOT checked", text)
        self.assertIn(f'{digests.README} describes under "Re-freezes"', text)
        self.assertNotRegex(text, r"[0-9a-f]{64}")
        # A commit does not hide it.
        commit(self.root)
        with self.assertRaisesRegex(digests.Refused, "already holds the moved answer"):
            self.run_command()

    def test_answers_that_a_person_froze_are_reported_as_not_checked(self):
        edit(self.root, ANSWERS, "HW-0003 yes 84C+a", "HW-0003 yes 84C-a")
        freeze(self.root)
        status, output = self.run_command()
        self.assertEqual(status, 0)
        self.assertIn(
            "this command did NOT check them:**\n\n- HW-0003, scenario base", output
        )
        self.assertIn(f"- `{ANSWERS}`", output)
        self.assertNotIn("have the bytes of the last commit", output)

    def test_other_frozen_evidence_is_refused_too(self):
        fixture = digests.FIXTURE
        for name, old, new, message in (
            (
                "private/provided.txt",
                "continuity yes",
                "continuity no",
                "control continuity",
            ),
            (
                "private/synthetic.txt",
                "\nfan-proof fan yes",
                "\nfan-proof fan no",
                "control fan-proof",
            ),
            ("commissioning.txt", "", "more text\n", "commissioning.txt"),
            ("damper-commissioning.txt", "", "more text\n", "damper-commissioning.txt"),
        ):
            with self.subTest(name=name):
                path = self.root / fixture / name
                original = path.read_text("utf-8")
                self.assertIn(old, original)
                path.write_text(
                    original.replace(old, new, 1) if old else original + new, "utf-8"
                )
                with (
                    self.nothing_written(),
                    self.assertRaisesRegex(digests.Refused, f"(?m)^- .*{message}$"),
                ):
                    self.run_command()
                path.write_text(original, "utf-8")

    def test_a_text_that_quotes_a_replaced_value_is_named(self):
        old = self.content_id("HW-0003")
        for name in (
            "evidence/HW-0003/README.md",
            "docs/releases/v0.0.1.md",
            "CHANGELOG.md",
        ):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"The id is\n`{old}`.\n")
        self.edit_graph()
        _, output = self.run_command("HW-0003")
        quoted = output.partition("Texts that still quote")[2]
        self.assertIn(f"`evidence/HW-0003/README.md`, line 2: `{old[-64:]}`", quoted)
        self.assertEqual(quoted.count(old[-64:]), 1)


class Command(unittest.TestCase):
    def run_main(self, outcome, output=None):
        output, errors = output or io.StringIO(), io.StringIO()
        with (
            mock.patch.object(digests, "pinned_oce"),
            mock.patch.object(digests, "pinned_contract"),
            mock.patch.object(digests, "update", side_effect=[outcome]) as update,
            contextlib.redirect_stdout(output),
            contextlib.redirect_stderr(errors),
        ):
            option = digests.OPTION
            status = digests.main(["--check", option, "A-1", "B-2", option, "C-3"])
        self.assertEqual(
            update.call_args.kwargs, {"write": False, "allowed": ["A-1", "B-2", "C-3"]}
        )
        return status, output.getvalue(), errors.getvalue()

    def test_a_script_can_tell_the_outcomes_apart(self):
        nothing = "Nothing was written.\n"
        for outcome, expected in (
            ((0, "Done.\n"), (0, "Done.\n", "")),
            ((1, "Stale.\n"), (1, "Stale.\n", "")),
            (ValueError("a reason"), (2, "", f"update_digests: a reason\n{nothing}")),
            (KeyError("id"), (2, "", f"update_digests: KeyError: 'id'\n{nothing}")),
            (digests.Refused("Decide.\n"), (3, "", f"REFUSED. {nothing}\nDecide.\n")),
        ):
            with self.subTest(outcome=outcome):
                self.assertEqual(self.run_main(outcome), expected)

    def test_a_closed_output_does_not_claim_that_nothing_was_written(self):
        closed = mock.Mock(write=mock.Mock(side_effect=BrokenPipeError))
        with self.assertRaises(BrokenPipeError):
            self.run_main((0, "Written.\n"), closed)


class Places(unittest.TestCase):
    """The table of places against the tracked tree."""

    def test_every_place_is_found_once_and_repeats_one_value(self):
        for places in (*digests.WRITTEN.values(), digests.LISTING):
            values = {digests.find(PRODUCT, place)[1] for place in places}
            self.assertEqual(len(values), 1, places)
        for place, _ in digests.FROZEN.values():
            digests.find(PRODUCT, place)

    def test_a_constant_that_a_formatter_wrapped_is_found_and_named(self):
        value = "a" * 64
        with TemporaryDirectory() as root:
            for text in (f'NAME = "{value}"\n', f'NAME = (\n    "{value}"\n)\n'):
                (Path(root) / "a.py").write_text(text)
                place = digests.constant("a.py", "NAME")
                self.assertEqual(digests.find(Path(root), place)[1], value)
                self.assertEqual(
                    digests.digests_in("a.py", text.encode()), {"NAME": value}
                )

    def test_the_measured_locks_are_the_places(self):
        self.assertEqual(
            {*digests.WRITTEN, *digests.FROZEN, "fixture_listing"},
            set(binding_locks.LOCKS),
        )

    def test_every_digest_of_the_binding_tests_has_an_owner(self):
        """A digest there is one of the table, or a pin of an outside source."""
        known = {
            (place.path, digests.find(PRODUCT, place)[1])
            for places in (
                *digests.WRITTEN.values(),
                digests.LISTING,
                [place for place, _ in digests.FROZEN.values()],
            )
            for place in places
        }
        tests = PRODUCT / digests.TESTS
        pins = [
            PRODUCT / "routines/ontology/ontology-pins.json",
            tests / "binding_index.py",
        ]
        outside = "".join(path.read_text("utf-8") for path in pins)
        for path in (
            PRODUCT / digests.README,
            *tests.glob("binding_*.py"),
            *tests.glob("test_binding_*.py"),
        ):
            name = path.relative_to(PRODUCT).as_posix()
            for value in re.findall(r"\b[0-9a-f]{64}\b", path.read_text("utf-8")):
                self.assertTrue(
                    (name, value) in known or value in outside,
                    f"{name}: {value} is in no table of tools/update_digests.py",
                )


if __name__ == "__main__":
    unittest.main()

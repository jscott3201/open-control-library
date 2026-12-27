"""tools/lint/content_id_moves.py on a small library in git: six bundles, a changelog and a tag."""

import contextlib
import io
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from scripts import changelog
from tools.lint import content_id_moves as moves

UPSTREAM = f"refs/remotes/{moves.digests.UPSTREAM}"
PINS = ["a1" * 20, "b2" * 20, "c3" * 20]
# The id of the first routine is the start of the id of the second.
BUNDLES = {
    "AHU-0001": "faults/ahu/AHU-0001",
    "AHU-0002": "faults/ahu/AHU-0002",
    "AHU-0003": "faults/ahu/AHU-0003",
    "HW-0001": "faults/hw/HW-0001",
    "G36-05-03-ZONE": "routines/g36/zones/zone",
    "G36-05-03-ZONE-STATE": "routines/g36/zones/zone-state",
}
GRAPH = """\
sequence {name}
derived_from none
in Zone_Air_Temperature_Sensor : Real @record("OCE-Point","1","application/json","{{}}")
out yFault : Boolean @record("OCL-Output","1","text/plain","An alarm")
block limit = CDL.Reals.GreaterThreshold(t = 1.0)
Zone_Air_Temperature_Sensor -> limit.u
limit.y -> yFault
"""
CHANGELOG = """\
# Changelog

## [Unreleased]

Entries are fragments in `changelog.d/`.

## [0.1.0] - 2026-01-01

### Changed

- **Breaking (identity):** AHU-0001 waits
  longer (#10). ([1234567](https://github.com/jscott3201/open-control-library/commit/1234567))
"""


class Library:
    """One clone. Every test gets its own, on a branch that starts at `origin/development`."""

    def __init__(self, root):
        self.root = root

    def git(self, *arguments):
        identity = ("-c", "user.name=test", "-c", "user.email=test@example.invalid")
        result = subprocess.run(
            ["git", *identity, *arguments],
            cwd=self.root,
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout.strip()

    def commit(self):
        self.git("add", "--all")
        self.git("commit", "--quiet", "--no-verify", "--allow-empty", "--message", "x")
        return self.git("rev-parse", "HEAD")

    def land(self):
        """Merge the branch into development, and start the next one there."""
        self.git("update-ref", UPSTREAM, self.commit())

    def merge(self, onto, side):
        """Check out the merge commit that GitHub makes for a pull request."""
        self.git("checkout", "--quiet", "--detach", onto)
        self.git("merge", "--quiet", "--no-ff", "--no-edit", side)

    def write(self, bundle, content_id):
        """The card, the receipt and the registry row of a bundle; None makes it a draft."""
        folder = self.root / BUNDLES[bundle]
        stamp = f'verified:\n  content_id: "{content_id}"\n' if content_id else ""
        status = "verified" if content_id else "draft"
        card = f"---\nid: {bundle}\nstatus: {status}\n{stamp}---\nText.\n"
        (folder / "card.md").write_text(card)
        (folder / "receipt.json").unlink(missing_ok=True)
        if content_id:
            (folder / "receipt.json").write_text(json.dumps({"content_id": content_id}))
        rows = {row["id"]: row for row in self.rows()}
        rows[bundle] = {
            "id": bundle,
            "path": BUNDLES[bundle],
            "content_id": content_id,
        }
        self.write_rows(rows.values())

    def rows(self):
        return json.loads((self.root / "registry.json").read_bytes())["bundles"]

    def write_rows(self, rows):
        document = {"bundles": sorted(rows, key=lambda row: row["id"])}
        (self.root / "registry.json").write_text(json.dumps(document, indent=1))

    def add(self, bundle):
        folder = self.root / BUNDLES[bundle]
        folder.mkdir(parents=True)
        (folder / "graph.oce").write_text(GRAPH.format(name=bundle.lower()))
        self.write(bundle, f"oce:canon1:{bundle}")

    def move(self, *bundles, to="2.0"):
        """Another threshold, and so another content id."""
        for bundle in bundles:
            self.edit(f"{BUNDLES[bundle]}/graph.oce", r"t = [\d.]+", f"t = {to}")
            self.write(bundle, f"oce:canon1:{bundle}-{to}")

    def remove(self, bundle):
        shutil.rmtree(self.root / BUNDLES[bundle])
        self.write_rows(row for row in self.rows() if row["id"] != bundle)

    def edit(self, name, pattern, new):
        path = self.root / name
        text, count = re.subn(pattern, new, path.read_text())
        if count != 1:
            raise AssertionError(f"{name}: {count} times {pattern!r}")
        path.write_text(text)

    def advance(self, pin=1, bundles=tuple(BUNDLES)):
        """Another engine, which gives other ids to the same graphs."""
        (self.root / "ENGINE_PIN").write_text(PINS[pin] + "\n")
        for row in self.rows():
            if row["id"] in bundles:
                self.write(row["id"], f"{row['content_id']}-engine-{pin}")

    def entry(self, text, name="20-change", marker=moves.MARKER):
        """A fragment as `changelog.py` accepts it."""
        issue = name.partition("-")[0]
        path = self.root / f"changelog.d/{name}.md"
        path.write_text(f"---\nsection: Changed\n---\n{marker} {text}\n  (#{issue}).\n")
        changelog.parse_fragment(path)

    def pin_entry(self, count, old=PINS[0][:8], new=PINS[1][:8], name="30-pin"):
        text = f"Engine pin `{old}` to `{new}` moves {count} content ids."
        self.entry(f"{text} No rule changes", name)

    def release(self, version="0.2.0"):
        changelog.Changelog(self.root).assemble(version, "2026-02-01")


def small_library(root):
    library = Library(root)
    (root / "changelog.d").mkdir()
    (root / "changelog.d/README.md").write_text(f"{moves.MARKER} AHU-0002 (#N).\n")
    (root / "CHANGELOG.md").write_text(CHANGELOG)
    (root / "ENGINE_PIN").write_text(PINS[0] + "\n")
    library.write_rows([])
    for bundle in BUNDLES:
        library.add(bundle)
    library.git("init", "--quiet", "--template=", "--initial-branch=work")
    library.commit()
    library.git("tag", "v0.1.0")
    library.land()


class ContentIdMoves(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.elsewhere = Path(temporary.name)
        cls.template = cls.elsewhere / "template"
        cls.template.mkdir()
        small_library(cls.template)

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name) / "library"
        shutil.copytree(self.template, root)
        self.library = Library(root)
        # No step may depend on the folder that the command is started from.
        self.enterContext(contextlib.chdir(self.elsewhere))

    def run_step(self):
        """The exit code, the part on this change, the part on the release and the verdict."""
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(moves, "ROOT", self.library.root),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            status = moves.main()
        if status == 2:
            self.assertEqual(out.getvalue(), "")
            return status, err.getvalue()
        change, release = out.getvalue().split("## The next release, ")
        release, mark, verdict = release.partition("FAILED.")
        self.assertEqual(bool(mark), status == 1)
        return status, change, release, verdict

    def assert_passes(self):
        status, change, release, verdict = self.run_step()
        self.assertEqual((status, verdict), (0, ""))
        return change, release

    def assert_unnamed(self, *bundles, why=""):
        """The step fails for exactly these bundles."""
        status, _, _, verdict = self.run_step()
        self.assertEqual(status, 1)
        listed = re.findall(r"^- (`.+`): (.+)$", verdict, re.MULTILINE)
        names = [n for line, _ in listed for n in line.replace("`", "").split(", ")]
        self.assertEqual(sorted(names), sorted(bundles))
        self.assertIn(why, verdict)
        return verdict

    def assert_cannot_compare(self, *texts):
        status, error = self.run_step()
        self.assertEqual(status, 2)
        for text in (*texts, "Nothing was compared, so this step fails."):
            self.assertIn(text, error)


class ThisChange(ContentIdMoves):
    def test_a_tree_without_a_move_passes(self):
        change, release = self.assert_passes()
        for part in (change, release):
            self.assertIn(
                "No content id moved, was removed or was added: 6 bundles", part
            )

    def test_a_move_with_an_entry_passes_and_is_listed(self):
        self.library.move("AHU-0002")
        self.library.entry("AHU-0002 has another limit")
        row = (
            "| `AHU-0002` | `oce:canon1:AHU-0002` | `oce:canon1:AHU-0002-2.0` | graph |"
            " changelog.d/20-change.md, line 4 |"
        )
        for _ in ("not committed", "committed"):
            change, release = self.assert_passes()
            self.assertIn(row, change)
            self.assertIn(row, release)
            self.library.commit()

    def test_a_move_without_an_entry_fails(self):
        self.library.move("AHU-0002")
        verdict = self.assert_unnamed("AHU-0002", why="no new entry names it")
        self.assertIn("AHU-0017, AHU-0022 and HW-0003 <what changes", verdict)
        self.assertIn("not that it was right", verdict)

    def test_an_entry_covers_only_the_bundles_that_it_names(self):
        self.library.move("AHU-0002", "AHU-0003", "HW-0001")
        self.library.entry("AHU-0002 and HW-0001 have another limit")
        self.assert_unnamed("AHU-0003")

    def test_another_marker_does_not_count(self):
        self.library.move("AHU-0002")
        for marker in ("- **Rule behaviour:**", "- **Breaking (format):**", "-"):
            with self.subTest(marker):
                self.library.entry("AHU-0002 has another limit", marker=marker)
                self.assert_unnamed("AHU-0002")

    def test_an_example_in_a_code_block_does_not_count(self):
        self.library.move("AHU-0002")
        example = f"\n```\n{moves.MARKER} AHU-0002 waits (#20).\n```\n\n## [Unre"
        self.library.edit("CHANGELOG.md", r"\n## \[Unre", example)
        self.assert_unnamed("AHU-0002")

    def test_a_removed_bundle_needs_an_entry(self):
        self.library.remove("AHU-0003")
        self.assert_unnamed("AHU-0003")
        self.library.entry("AHU-0003 retires")
        change, _ = self.assert_passes()
        self.assertIn("| `AHU-0003` | `oce:canon1:AHU-0003` | none | removed |", change)

    def test_a_bundle_that_becomes_a_draft_loses_its_id(self):
        self.library.write("AHU-0003", None)
        self.assert_unnamed("AHU-0003")

    def test_an_added_bundle_is_only_listed(self):
        self.library.remove("AHU-0003")
        self.library.entry("AHU-0003 retires")
        self.library.land()
        self.library.git("tag", "v0.2.0")
        self.library.commit()
        self.library.add("AHU-0003")
        change, _ = self.assert_passes()
        self.assertIn(
            "| `AHU-0003` | none | `oce:canon1:AHU-0003` | new | needs none |", change
        )
        self.library.entry("AHU-0003 is new", "21-new")
        for part in self.assert_passes():
            self.assertIn("- `AHU-0003` (changelog.d/21-new.md, line 4)", part)

    def test_a_routine_is_held_like_a_rule(self):
        self.library.move("G36-05-03-ZONE-STATE")
        self.assert_unnamed("G36-05-03-ZONE-STATE")
        self.library.entry("G36-05-03-ZONE-STATE has another limit")
        self.assert_passes()

    def test_an_id_that_moved_and_moved_back_needs_no_entry(self):
        for value in ("2.0", "1.0"):
            self.library.move("AHU-0002", to=value)
            self.library.commit()
        self.library.write("AHU-0002", "oce:canon1:AHU-0002")
        self.library.commit()
        self.assert_passes()

    def test_an_entry_whose_id_did_not_move_is_listed(self):
        self.library.move("AHU-0002")
        self.library.entry("AHU-0002 and AHU-0003 have another limit")
        for part in self.assert_passes():
            self.assertIn("- `AHU-0003` (changelog.d/20-change.md, line 4)", part)


class AnOldEntry(ContentIdMoves):
    """The entry of a first move, still unreleased, when the same id moves again."""

    def setUp(self):
        super().setUp()
        self.library.move("AHU-0002")
        self.library.entry("AHU-0002 has another limit")
        self.library.land()
        self.library.move("AHU-0002", to="3.0")

    def test_does_not_count(self):
        self.assert_unnamed("AHU-0002", why="its only entry was there in the merge")
        self.library.entry("AHU-0002 has a third limit", "21-change")
        self.assert_passes()

    def test_does_not_count_after_an_edit(self):
        self.library.entry("AHU-0002 has another, better limit")
        self.assert_unnamed("AHU-0002")
        # Nor in another file, or with other line breaks.
        (self.library.root / "changelog.d/20-change.md").unlink()
        self.library.entry("AHU-0002 has another,\n  better limit", "20-limit")
        self.assert_unnamed("AHU-0002")

    def test_counts_for_a_bundle_that_an_edit_adds(self):
        self.library.move("HW-0001")
        self.library.entry("AHU-0002 and HW-0001 have another limit")
        self.assert_unnamed("AHU-0002")
        self.library.entry("AHU-0002 has a third limit", "21-change")
        self.assert_passes()

    def test_does_not_count_when_it_moves_into_the_changelog(self):
        self.library.release()
        self.assertIn("AHU-0002", (self.library.root / "CHANGELOG.md").read_text())
        self.assert_unnamed("AHU-0002")

    def test_can_go_when_a_new_one_reverts_the_change(self):
        (self.library.root / "changelog.d/20-change.md").unlink()
        self.library.move("AHU-0002", to="1.0")
        self.library.write("AHU-0002", "oce:canon1:AHU-0002")
        self.assert_unnamed("AHU-0002")
        self.library.entry("AHU-0002 has its old limit again (as before #20)", "21-old")
        _, release = self.assert_passes()
        self.assertIn("- `AHU-0002` (changelog.d/21-old.md, line 4)", release)

    def test_stays_old_in_a_released_section(self):
        # An edit of a released section is not an entry of this change, whatever its form.
        self.library.move("AHU-0002")
        self.library.move("AHU-0001")
        self.library.edit("CHANGELOG.md", "AHU-0001 waits", "AHU-0001 now waits")
        self.assert_unnamed("AHU-0001")
        self.library.entry("AHU-0001 has another limit", "22-limit")
        self.library.edit("CHANGELOG.md", "AHU-0001 now waits", "Let AHU-0001 wait")
        self.assert_passes()


class EnginePin(ContentIdMoves):
    def setUp(self):
        super().setUp()
        self.library.advance()

    def test_one_entry_covers_every_id_and_each_is_listed(self):
        self.library.pin_entry(6)
        change, _ = self.assert_passes()
        for bundle in BUNDLES:
            self.assertRegex(
                change, rf"\| `{bundle}` \| .+ \| engine pin \| .+30-pin.md, line 4 \|"
            )

    def test_an_entry_with_a_wrong_number_or_pin_covers_nothing(self):
        right = "Engine pin `a1a1a1a1` to `b2b2b2b2` moves 6 content ids"
        for entry in (
            {"count": 5},
            {"count": 6, "old": PINS[2][:8]},
            {"count": 6, "new": PINS[2][:8]},
            {"count": 6, "old": PINS[1][:8], "new": PINS[0][:8]},
        ):
            with self.subTest(entry):
                self.library.pin_entry(**entry)
                status, _, _, verdict = self.run_step()
                self.assertEqual(status, 1)
                self.assertIn(f"30-pin.md, line 4: what moved is: {right}", verdict)
                self.assertIn("`HW-0001`: no new entry names it", verdict)

    def test_a_bundle_whose_graph_changed_too_needs_its_own_entry(self):
        self.library.move("AHU-0002")
        self.library.pin_entry(6)
        self.assert_unnamed("AHU-0002", why="its own graph changed too")
        self.library.entry("AHU-0002 has another limit")
        change, _ = self.assert_passes()
        self.assertRegex(change, r"`AHU-0002` .+ graph and engine pin \| .+20-change")

    def test_a_wiring_change_counts_as_a_change_of_the_graph(self):
        for name, new in (
            ("AHU-0002", "limit.y -> yOther"),
            ("AHU-0003", "limit.y -> yFault\nblock not = CDL.Logical.Not"),
        ):
            self.library.edit(f"{BUNDLES[name]}/graph.oce", "limit.y -> yFault", new)
        self.library.pin_entry(6)
        self.assert_unnamed("AHU-0002", "AHU-0003", why="its own graph changed too")

    def test_what_the_content_id_does_not_cover_is_no_change_of_the_graph(self):
        for name, pattern, new in (
            ("AHU-0001", "An alarm", "Another text"),
            ("AHU-0002", "block limit", "# A comment.\n\nblock limit"),
            ("AHU-0003", "derived_from none", "derived_from AHU-0001"),
        ):
            self.library.edit(f"{BUNDLES[name]}/graph.oce", pattern, new)
        self.library.pin_entry(6)
        self.assert_passes()

    def test_a_removed_bundle_needs_its_own_entry(self):
        self.library.remove("AHU-0003")
        self.library.pin_entry(5)
        self.assert_unnamed("AHU-0003")

    def test_an_entry_does_not_hold_when_the_pin_stays(self):
        self.library.git("checkout", "--quiet", "--", "ENGINE_PIN")
        self.library.pin_entry(6)
        status, change, _, verdict = self.run_step()
        self.assertEqual(status, 1)
        self.assertIn("ENGINE_PIN is the same in the merge base", verdict)
        self.assertIn("unknown: neither the graph nor the pin", change)

    def test_a_later_change_can_correct_the_text_of_the_entry(self):
        self.library.pin_entry(6)
        self.library.land()
        self.library.edit(
            "changelog.d/30-pin.md", "No rule changes", "No rule changes its logic"
        )
        self.assert_passes()


class TheNextRelease(ContentIdMoves):
    def test_entries_count_in_fragments_and_in_the_assembled_section(self):
        self.library.move("AHU-0002")
        self.library.entry("AHU-0002 has another limit")
        self.library.land()
        self.library.release()
        _, release = self.assert_passes()
        self.assertRegex(release, r"\| `AHU-0002` .+ \| CHANGELOG.md, line \d+ \|")
        self.library.land()
        self.library.move("HW-0001")
        self.library.entry("HW-0001 has another limit", "21-change")
        self.library.land()
        _, release = self.assert_passes()
        self.assertRegex(release, r"\| `AHU-0002` .+ \| CHANGELOG.md, line \d+ \|")
        self.assertRegex(release, r"\| `HW-0001` .+ \| changelog.d/21-change.md, line")

    def test_an_entry_for_an_id_that_did_not_move_is_listed_and_does_not_fail(self):
        for value, name in (("2.0", "20-change"), ("1.0", "21-old")):
            self.library.move("AHU-0002", to=value)
            if value == "1.0":
                self.library.write("AHU-0002", "oce:canon1:AHU-0002")
            self.library.entry(f"AHU-0002 has the limit {value}", name)
            self.library.land()
        self.library.release()
        self.library.land()
        _, release = self.assert_passes()
        self.assertIn("For the author to correct before the release.", release)
        self.assertRegex(release, r"- `AHU-0002` \(CHANGELOG.md, line \d+\)")
        self.assertIn("This list does not fail the step", release)

    def test_an_entry_that_is_lost_after_the_merge_fails(self):
        self.library.move("AHU-0002")
        self.library.entry("AHU-0002 has another limit")
        self.library.land()
        for change in (
            lambda: self.library.entry("Another limit for AHU-0002"),
            (self.library.root / "changelog.d/20-change.md").unlink,
        ):
            change()
            verdict = self.assert_unnamed("AHU-0002")
            self.assertIn("since v0.1.0, and no entry since then covers", verdict)

    def test_an_entry_for_the_pin_does_not_replace_an_older_one(self):
        self.library.move("AHU-0002")
        self.library.entry("AHU-0002 has another limit")
        self.library.land()
        self.library.advance()
        self.library.pin_entry(6)
        self.assert_passes()
        # This change moves the id with the engine alone, but the release moves the graph too.
        (self.library.root / "changelog.d/20-change.md").unlink()
        self.assert_unnamed("AHU-0002", why="its own graph changed too")

    def test_an_entry_of_the_last_release_does_not_count(self):
        self.library.move("AHU-0001")
        self.library.land()
        self.assert_unnamed("AHU-0001", why="its only entry was there in v0.1.0")

    def test_an_entry_for_the_pin_counts_after_later_moves(self):
        self.library.advance()
        self.library.pin_entry(6)
        self.library.land()
        self.library.move("AHU-0002")
        self.library.remove("AHU-0003")
        self.library.entry("AHU-0002 and AHU-0003: one has another limit, one retires")
        self.library.land()
        _, release = self.assert_passes()
        self.assertRegex(release, r"`HW-0001` .+ engine pin \| .+30-pin.md, line 4")
        # A change that no entry named, merged past the gate.
        self.library.move("HW-0001")
        self.library.land()
        self.assert_unnamed("HW-0001", why="its own graph changed too")

    def test_an_entry_for_a_pin_that_never_was_does_not_count(self):
        for pin, bundles in ((1, ()), (2, tuple(BUNDLES))):
            self.library.advance(pin, bundles)
            self.library.commit()
        self.library.land()
        self.library.pin_entry(6, old="d4d4d4d4", new=PINS[2][:8])
        self.library.commit()
        self.library.land()
        status, _, release, _ = self.run_step()
        self.assertEqual(status, 1)
        self.assertIn("ENGINE_PIN never was `d4d4d4d4` since then", release)
        self.library.pin_entry(6, old=PINS[1][:8], new=PINS[2][:8])
        self.library.land()
        self.assert_passes()


class WhereItRuns(ContentIdMoves):
    """The commits that the gate meets, in CI and in a clone."""

    def setUp(self):
        super().setUp()
        self.base = self.library.git("rev-parse", "HEAD")

    def development_goes_on(self):
        """Another pull request, merged after the branch began."""
        self.library.move("HW-0001")
        self.library.entry("HW-0001 has another limit", "40-other")
        tip = self.library.commit()
        self.library.git("update-ref", UPSTREAM, tip)
        self.library.git("checkout", "--quiet", "--detach", self.base)
        return tip

    def test_a_pull_request_from_a_branch_or_a_fork(self):
        # GitHub checks out the merge of the head into development. The head of a fork is on no
        # branch of `origin`, and neither is this one.
        tip = self.development_goes_on()
        self.library.move("AHU-0002")
        head = self.library.commit()
        self.library.merge(tip, head)
        self.assert_unnamed("AHU-0002")
        self.library.git("checkout", "--quiet", "--detach", head)
        self.library.entry("AHU-0002 has another limit")
        self.library.merge(tip, self.library.commit())
        change, release = self.assert_passes()
        self.assertIn(f"`{tip[:8]}`", change)
        self.assertNotIn("HW-0001", change)
        self.assertIn("HW-0001", release)

    def test_a_branch_behind_development(self):
        self.development_goes_on()
        self.library.move("AHU-0002")
        self.library.entry("AHU-0002 has another limit")
        self.library.commit()
        change, _ = self.assert_passes()
        self.assertNotIn("HW-0001", change)

    def test_development_itself_is_held_to_the_last_tag(self):
        self.library.move("AHU-0002")
        self.library.land()
        status, change, _, verdict = self.run_step()
        self.assertEqual(status, 1)
        self.assertIn("HEAD is that merge base", change)
        self.assertIn("No content id moved", change)
        self.assertIn("since v0.1.0, and no entry since then covers", verdict)
        self.library.entry("AHU-0002 has another limit")
        self.library.land()
        self.assert_passes()

    def test_a_promotion_and_main_are_held_to_the_last_tag(self):
        self.library.move("AHU-0002")
        self.library.land()
        self.library.merge(self.base, "refs/remotes/origin/development")
        self.assert_unnamed("AHU-0002")
        self.library.git("checkout", "--quiet", "--detach", UPSTREAM)
        self.library.entry("AHU-0002 has another limit")
        self.library.release()
        self.library.land()
        self.library.merge(self.base, "refs/remotes/origin/development")
        before = self.assert_passes()
        # The tag comes last, and the same commit is then still held to the one before it.
        self.library.git("tag", "v0.2.0")
        self.assertEqual(self.assert_passes(), before)
        self.library.commit()
        _, release = self.assert_passes()
        self.assertIn("since the last tag, v0.2.0", release)
        self.assertIn("No content id moved", release)

    def test_a_pre_release_is_not_the_last_release(self):
        self.library.move("AHU-0002")
        self.library.entry("AHU-0002 has another limit")
        self.library.commit()
        self.library.git("tag", "v0.2.0-rc.1")
        self.library.commit()
        _, release = self.assert_passes()
        self.assertIn("since the last tag, v0.1.0", release)


class NoComparison(ContentIdMoves):
    def test_no_merge_base(self):
        self.library.git("update-ref", "-d", UPSTREAM)
        fetch = (
            "git fetch origin +refs/heads/development:refs/remotes/origin/development"
        )
        self.assert_cannot_compare("no merge base with `origin/development`", fetch)

    def test_a_history_that_is_not_related(self):
        self.library.git("checkout", "--quiet", "--orphan", "other")
        # Without an edit this can be the first commit of the library again, byte for byte.
        self.library.move("AHU-0002")
        self.library.commit()
        self.assert_cannot_compare("no merge base with `origin/development`")

    def test_a_shallow_clone(self):
        self.library.commit()
        head = self.library.git("rev-parse", "HEAD")
        (self.library.root / ".git/shallow").write_text(head + "\n")
        self.assert_cannot_compare("shallow", "git fetch --unshallow --tags origin")

    def test_no_tag(self):
        self.library.git("tag", "--delete", "v0.1.0")
        self.assert_cannot_compare("no release tag", "git fetch --tags origin")

    def test_an_unreadable_registry(self):
        path = self.library.root / "registry.json"
        good = path.read_text()
        for bad in ("{", "[]", '{"bundles": [{"id": "AHU-0001"}]}'):
            with self.subTest(bad):
                path.write_text(bad)
                self.assert_cannot_compare("registry.json in this tree cannot be read")
        path.unlink()
        self.assert_cannot_compare("registry.json in this tree cannot be read")
        self.library.land()
        path.write_text(good)
        self.assert_cannot_compare(
            "registry.json in the merge base `", "cannot be read"
        )

    def test_a_base_without_a_content_id(self):
        for bundle in BUNDLES:
            self.library.remove(bundle)
        self.library.land()
        for bundle in BUNDLES:
            self.library.add(bundle)
        self.assert_cannot_compare("in the merge base `", "states no content id")

    def test_an_unreadable_changelog_pin_or_graph(self):
        for name, text in (
            ("CHANGELOG.md", "the changelog in this tree cannot be read"),
            ("ENGINE_PIN", "ENGINE_PIN in this tree cannot be read"),
            (BUNDLES["AHU-0002"] + "/graph.oce", "graph.oce of AHU-0002 in this tree"),
        ):
            with self.subTest(name):
                self.library.write("AHU-0002", "oce:canon1:another")
                path = self.library.root / name
                good = path.read_text()
                path.unlink()
                self.assert_cannot_compare(text)
                path.write_text(good)


class Names(unittest.TestCase):
    """Which bundles the text of an entry names."""

    def assert_names(self, text, *bundles, fault=""):
        entry = moves.read_entry("here", text)
        self.assertEqual(sorted(entry.bundles), sorted(bundles), text)
        self.assertEqual(bool(entry.fault), bool(fault), text)
        self.assertIn(fault, entry.fault)

    def test_the_list_that_the_entry_starts_with(self):
        for text in (
            "AHU-0001 and HW-0001 wait longer (#1).",
            "AHU-0001, HW-0001: both wait longer (#1).",
            "`AHU-0001`, and `HW-0001` wait longer than AHU-0002 (#1).",
            "AHU-0001 and HW-0001's limits change. AHU-0002 does not move (#1).",
            "AHU-0001 and HW-0001 wait longer, but not AHU-0002 (#1).",
            "AHU-0001 and HW-0001, not AHU-0002 (#1).",
            "AHU-0001 and HW-0001. RTU-0001 to RTU-0009 stay (#1).",
        ):
            self.assert_names(text, "AHU-0001", "HW-0001")

    def test_a_name_inside_a_longer_one(self):
        zone = "G36-05-03-ZONE"
        self.assert_names(f"{zone}-STATE waits", f"{zone}-STATE")
        self.assert_names("AHU-0001 and AHU-0002b wait", "AHU-0001")
        self.assert_names("AHU-0001-X waits", "AHU-0001-X")
        for text in ("AHU-0001x waits", "AHU-0001-x waits", "XAHU_AHU-0001 waits"):
            self.assert_names(text, fault="it starts neither with bundle ids")

    def test_a_form_that_gives_no_exact_ids(self):
        for text in (
            "Move AHU-0001 to another counter",
            "All AHU rules but AHU-0001 wait longer",
            "Every bundle's `verified.content_id` moves",
            "The AHU family waits longer",
            "137 rules move: see the table",
            "AHU-* wait longer",
            "",
        ):
            self.assert_names(text, fault="it starts neither with bundle ids")
        for text in (
            "RTU-0003 to RTU-0006 wait longer",
            "AHU-0001, RTU-0003 through `RTU-0006` wait longer",
            "RTU-0003–RTU-0006 wait longer",
            "RTU-0003..RTU-0006 wait longer",
        ):
            self.assert_names(text, fault="a range of ids does not count")

    def test_a_sentence_that_says_that_the_ids_did_not_move(self):
        for text in (
            "AHU-0001 does not move",
            "AHU-0001 and HW-0001 do not move",
            "AHU-0001's content id is unchanged",
            "AHU-0001 and HW-0001 keep their content ids",
            "AHU-0001 stays the same",
        ):
            self.assert_names(text, fault="it says that these ids did not move")

    def test_the_form_for_an_engine_pin(self):
        text = "Engine pin `a1a1a1a` to `b2b2b2b2` moves 143 content ids. More (#1)."
        self.assertEqual(
            moves.read_entry("here", text).pin, ("a1a1a1a", "b2b2b2b2", 143)
        )
        for text in (
            "Engine pin `a1a1a1` to `b2b2b2b2` moves 143 content ids",
            "Engine pin a1a1a1a to b2b2b2b2 moves 143 content ids",
            "Engine pin `a1a1a1a` to `b2b2b2b2` moves all content ids",
            "The new engine moves 143 content ids",
        ):
            self.assert_names(text, fault="nor with the form for an engine pin")

    def test_a_bundle_that_neither_side_has(self):
        side = moves.Side("there", Path(), {"AHU-0001": {"a"}}, [], PINS[0])
        entry = moves.read_entry("changelog.d/1-x.md", "AHU-0001 and AHU-9999 wait")
        found = moves.compare(side, side._replace(entries=[entry]))
        self.assertEqual(len(found.refused), 1)
        self.assertIn("AHU-9999, which is no bundle on either side", found.refused[0])


if __name__ == "__main__":
    unittest.main()

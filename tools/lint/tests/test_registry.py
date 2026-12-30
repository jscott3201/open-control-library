"""The fault registry, its folders, cards and point corpus form one contract."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.lint import registry
from tools.lint.fault_bundle import read_card


class RegistryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        self.bundle = self.repo / "faults/ahu/AHU-0001"
        shutil.copytree(registry.REPO / "faults/ahu/AHU-0001", self.bundle)
        for directory in ("points", "clusters", "playbooks"):
            shutil.copytree(registry.REPO / directory, self.repo / directory)
        self.path = self.repo / "registry.json"
        rows = json.loads((registry.REPO / "registry.json").read_bytes())[
            "bundles"
        ]
        self.row = next(row for row in rows if row["id"] == self.bundle.name)
        self.write_row()
        self.write_retired()

    def write_row(self, **changes):
        self.path.write_text(json.dumps({"bundles": [dict(self.row, **changes)]}))

    def write_published(self, *ids, release="v0.3.1"):
        table = self.repo / f"docs/releases/{release}-content-ids.md"
        table.parent.mkdir(parents=True, exist_ok=True)
        rows = [f"| `{fid}` | `oce:canon1:0` |\n" for fid in ids]
        table.write_text("".join(["| Bundle | Content id |\n", "| --- | --- |\n", *rows]))

    def write_retired(self, *entries, **document):
        """Write the list, and a table that publishes the live rule and each entry."""
        self.write_published("AHU-0001", *(entry[0] for entry in entries))
        entries = [
            dict(zip(("id", "retired_in", "successors"), entry)) for entry in entries
        ]
        document = {"schema": registry.RETIRED_SCHEMA, "retired": entries, **document}
        (self.repo / registry.RETIRED_PATH).write_text(json.dumps(document))

    def test_matching_row_and_bundle_pass(self):
        self.assertEqual(registry.validate(self.repo), [])

    def test_a_wrong_method_field_of_a_card_is_reported(self):
        card = self.bundle / "card.md"
        text = card.read_text()
        self.assertEqual(text.count("\nconfidence: LOW\n"), 1)
        card.write_text(text.replace("\nconfidence: LOW\n", "\nconfidence: low\n"))
        self.assertEqual(
            registry.validate(self.repo),
            [
                "faults/ahu/AHU-0001: card.md: confidence is 'low', "
                "not one of HIGH, MEDIUM, LOW (C-3)"
            ],
        )

    def test_every_card_of_the_repository_is_linted(self):
        linted = []

        def read(directory, status, corpus):
            linted.append(directory.name)
            return read_card(directory)[0]

        with mock.patch.object(registry, "lint_fault", read):
            self.assertEqual(registry.validate(registry.REPO), [])
        folders = [path.name for path in registry.REPO.glob("faults/*/*") if path.is_dir()]
        self.assertEqual(sorted(linted), sorted(folders))
        self.assertEqual(len(linted), 141)

    def test_missing_folder(self):
        shutil.rmtree(self.bundle)
        self.assertEqual(
            registry.validate(self.repo), ["registry: row AHU-0001 has no fault dir"]
        )

    def test_extra_folder(self):
        self.bundle.with_name("AHU-0002").mkdir()
        self.assertEqual(
            registry.validate(self.repo),
            ["faults/ahu/AHU-0002: fault dir has no registry row"],
        )

    def test_wrong_family_folder(self):
        other = self.repo / "faults/vav/AHU-0001"
        other.parent.mkdir()
        self.bundle.rename(other)
        self.assertEqual(
            registry.validate(self.repo),
            ["faults/vav/AHU-0001: folder differs from family ahu"],
        )

    def test_a_retired_id_with_a_live_successor_passes(self):
        self.write_retired(
            ("AHU-0002", "0.4.0", ["AHU-0001"]), ("AHU-0003", "1.0.0", ["AHU-0001"])
        )
        self.assertEqual(registry.validate(self.repo), [])

    def test_a_published_id_that_left_without_an_entry_is_refused(self):
        # AHU-0002 was the family's highest number, so the numbers have no gap.
        self.write_published("AHU-0001", "AHU-0002")
        error = (
            "registry: AHU-0002 was published and is neither live nor in"
            " retired-ids.json"
        )
        self.assertEqual(registry.validate(self.repo), [error])
        # A later release's table counts as well.
        self.write_published("AHU-0001")
        self.write_published("AHU-0001", "AHU-0002", release="v0.4.0")
        self.assertEqual(registry.validate(self.repo), [error])

    def test_a_retired_id_that_was_never_published_is_refused(self):
        self.write_retired(("AHU-0002", "0.4.0", ["AHU-0001"]))
        self.write_published("AHU-0001")
        self.assertEqual(
            registry.validate(self.repo),
            ["retired-ids.json: AHU-0002 is in no table of published ids"],
        )

    def test_a_successor_from_another_family_is_refused(self):
        self.write_retired(("VAV-0001", "0.4.0", ["AHU-0001"]))
        self.assertEqual(
            registry.validate(self.repo),
            ["retired-ids.json: VAV-0001 names successor AHU-0001 of another family"],
        )

    def test_published_ids_that_cannot_be_read_are_refused(self):
        self.write_published("G36-05-03-ZONE-STATE")
        errors = registry.validate(self.repo)
        self.assertEqual(
            errors,
            ["docs/releases/v0.3.1-content-ids.md: no row with a fault id"],
        )
        (self.repo / "docs/releases/v0.3.1-content-ids.md").unlink()
        errors = registry.validate(self.repo)
        self.assertEqual(len(errors), 1)
        self.assertIn("no table of published ids", errors[0])

    def test_only_the_digits_0_to_9_are_accepted(self):
        digits = "\N{ARABIC-INDIC DIGIT ZERO}" * 3 + "\N{ARABIC-INDIC DIGIT TWO}"
        for entry, message in (
            ((f"AHU-{digits}", "0.4.0", ["AHU-0001"]), "does not match"),
            (("AHU-0002", "0.1\N{FULLWIDTH DIGIT FOUR}.0", ["AHU-0001"]), "not a release"),
        ):
            with self.subTest(message=message):
                self.write_retired(entry)
                errors = registry.validate(self.repo)
                self.assertEqual(len(errors), 1)
                self.assertIn(message, errors[0])
        self.write_retired()
        self.write_row(id=f"AHU-{digits}")
        self.assertIn(
            f"registry: AHU-{digits} does not match {{EQUIP}}-{{NNNN}}",
            registry.validate(self.repo),
        )

    def test_a_gap_across_live_and_retired_is_refused(self):
        self.write_retired(("AHU-0003", "0.4.0", ["AHU-0001"]))
        self.assertEqual(
            registry.validate(self.repo),
            [
                "registry: AHU numbers [1, 3], live and retired together,"
                " not contiguous from 0001"
            ],
        )

    def test_a_retired_id_that_is_live_is_refused(self):
        self.write_retired(("AHU-0001", "0.4.0", ["AHU-0001"]))
        self.assertEqual(
            registry.validate(self.repo),
            ["retired-ids.json: AHU-0001 is retired and also a live rule"],
        )

    def test_a_successor_that_is_not_a_live_rule_is_refused(self):
        never = "AHU-0099"
        self.write_retired(
            ("AHU-0002", "0.4.0", ["AHU-0001", never]),
            ("AHU-0003", "0.4.0", ["AHU-0002"]),
        )
        self.assertEqual(
            registry.validate(self.repo),
            [
                f"retired-ids.json: AHU-0002 names successor {never}, which is not a live rule",
                "retired-ids.json: AHU-0003 names successor AHU-0002, which is not a live rule",
            ],
        )

    def test_an_entry_without_successors_is_refused(self):
        self.write_retired(("AHU-0002", "0.4.0", []))
        self.assertEqual(
            registry.validate(self.repo), ["retired-ids.json: AHU-0002 names no successor"]
        )

    def test_a_successor_named_twice_is_refused(self):
        self.write_retired(("AHU-0002", "0.4.0", ["AHU-0001", "AHU-0001"]))
        self.assertEqual(
            registry.validate(self.repo),
            ["retired-ids.json: AHU-0002 names a successor twice"],
        )

    def test_a_malformed_retired_list_is_refused(self):
        good = ("AHU-0002", "0.4.0", ["AHU-0001"])
        for entries, document, message in (
            ((good, good), {}, "ascending order"),
            ((("AHU-0003", *good[1:]), good), {}, "ascending order"),
            ((("AHU-2", *good[1:]),), {}, "does not match"),
            ((("AHU-0002", "v0.4.0", good[2]),), {}, "not a release"),
            ((("AHU-0002", "0.4", good[2]),), {}, "not a release"),
            ((("AHU-0002", "0.4.0", "AHU-0001"),), {}, "array of ids"),
            ((good[:2],), {}, "exactly id, retired_in and successors"),
            ((), {"retired": {}}, "must be an array"),
            ((), {"schema": "ocl/retired-ids/v2"}, "not a closed"),
            ((), {"note": ""}, "not a closed"),
        ):
            with self.subTest(message=message, entries=entries):
                self.write_retired(*entries, **document)
                errors = registry.validate(self.repo)
                self.assertEqual(len(errors), 1)
                self.assertIn(message, errors[0])

    def test_a_missing_retired_list_is_refused(self):
        (self.repo / registry.RETIRED_PATH).unlink()
        errors = registry.validate(self.repo)
        self.assertEqual(len(errors), 1)
        self.assertIn(registry.RETIRED_PATH, errors[0])

    def test_a_card_relation_to_a_retired_id_is_refused(self):
        related = registry.lint_fault(
            self.bundle, self.row["status"], registry.load_point_corpus(self.repo)
        )["related"]
        self.assertTrue(related)
        old = min(related)
        numbers = range(2, int(old[-4:]) + 1)
        self.assertTrue(old.startswith("AHU-"))
        self.write_retired(*((f"AHU-{n:04d}", "0.4.0", ["AHU-0001"]) for n in numbers))
        self.assertIn(
            f"AHU-0001: related names retired id {old}", registry.validate(self.repo)
        )

    def test_registry_fields_must_match_card(self):
        for field, value in (("name", "Other"), ("method", "ml"), ("status", "draft")):
            with self.subTest(field=field):
                self.write_row(**{field: value})
                errors = registry.validate(self.repo)
                self.assertEqual(len(errors), 1)
                self.assertIn(field, errors[0])
                self.assertIn("registry", errors[0])

    def test_invalid_dictionary_is_reported(self):
        (self.repo / "points/ahu.points.json").write_text("[]")
        self.assertIn(
            "points/ahu.points.json: must contain a JSON object",
            registry.validate(self.repo),
        )

    def test_duplicate_row_key_is_not_overwritten(self):
        self.path.write_text(
            self.path.read_text().replace('"status":', '"status": "draft", "status":')
        )
        self.assertEqual(
            registry.validate(self.repo),
            ["registry.json: duplicate object key 'status'"],
        )

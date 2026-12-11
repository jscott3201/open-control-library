"""The fault registry, its folders, cards and point corpus form one contract."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.lint import registry


class RegistryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        self.bundle = self.repo / "faults/ahu/AHU-0001"
        shutil.copytree(registry.REPO / "faults/ahu/AHU-0001", self.bundle)
        for directory in ("points", "clusters", "playbooks"):
            shutil.copytree(registry.REPO / directory, self.repo / directory)
        self.path = self.repo / "faults/registry.json"
        rows = json.loads((registry.REPO / "faults/registry.json").read_bytes())[
            "rules"
        ]
        self.row = next(row for row in rows if row["id"] == self.bundle.name)
        self.write_row()

    def write_row(self, **changes):
        self.path.write_text(json.dumps({"rules": [dict(self.row, **changes)]}))

    def test_matching_row_and_bundle_pass(self):
        self.assertEqual(registry.validate(self.repo), [])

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
            ["faults/registry.json: duplicate object key 'status'"],
        )

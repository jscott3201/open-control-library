"""Build a small index without an engine checkout or the old inventories."""

import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from tools import generate_registry as registry


class GenerateRegistryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.fault = self.root / "faults/ahu/AHU-0001"
        self.routine = self.root / "routines/g36/zones/thermal/zone-state"
        for directory in (self.routine, self.fault):
            shutil.copytree(registry.ROOT / directory.relative_to(self.root), directory)

    def generate(self):
        return registry.generate(self.root, "0.14.0")

    def test_canonical_rows_and_complete_manifests(self):
        index = self.generate()
        fault, routine = index["bundles"]
        self.assertEqual(fault["method"], "rule")
        self.assertNotIn("method", routine)
        for row, directory in zip(
            index["bundles"], (self.fault, self.routine), strict=True
        ):
            self.assertEqual(self.root / row["path"], directory)
            self.assertEqual(row["content_id"], row["verified"]["content_id"])
            paths = sorted(p for p in directory.rglob("*") if p.is_file())
            for entry, path in zip(row["files"], paths, strict=True):
                self.assertEqual(directory / entry["path"], path)
                self.assertEqual(entry["bytes"], path.stat().st_size)
                self.assertEqual(
                    entry["sha256"], hashlib.sha256(path.read_bytes()).hexdigest()
                )
        data = registry.render(index)
        self.assertEqual(
            data,
            (
                json.dumps(index, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
            ).encode(),
        )

    def test_edit_without_regeneration_is_refused(self):
        registry.update(self.root, registry.render(self.generate()), True)
        with (self.routine / "source.md").open("a") as file:
            file.write("\n")
        with self.assertRaisesRegex(ValueError, "registry.json differs"):
            registry.update(self.root, registry.render(self.generate()), False)

    def test_a_refused_bundle_is_named_by_its_path_once(self):
        for directory in (self.fault, self.routine):
            path = directory / "receipt.json"
            committed = path.read_bytes()
            receipt = json.loads(committed)
            del receipt["body"]["scenarios"][0]["checked"]
            path.write_text(json.dumps(receipt))
            name = directory.relative_to(self.root).as_posix()
            with self.subTest(name):
                with self.assertRaisesRegex(ValueError, f"^{name}: receipt.json: no checked run"):
                    self.generate()
            path.write_bytes(committed)
        with self.assertRaisesRegex(ValueError, "^faults/ahu/AHU-0001: stamp disagrees with pinned"):
            registry.generate(self.root, "1.0.0")

    def test_missing_card_cannot_drop_a_bundle(self):
        (self.fault / "card.md").unlink()
        with self.assertRaisesRegex(ValueError, "unpaired"):
            self.generate()

    def test_wrong_pin_version(self):
        with self.assertRaisesRegex(ValueError, "pinned engine"):
            registry.generate(self.root, "1.0.0")

    def test_draft_fault_has_null_identity_and_stamp(self):
        card, body = registry.read_card(self.fault)
        card["status"] = "draft"
        del card["verified"]
        (self.fault / "card.md").write_text(f"---\n{yaml.safe_dump(card)}---\n{body}")
        (self.fault / "receipt.json").unlink()
        fault = self.generate()["bundles"][0]
        self.assertEqual(fault["status"], "draft")
        self.assertIsNone(fault["content_id"])
        self.assertIsNone(fault["verified"])

    def test_unstamped_base_is_refused(self):
        rows = {row["id"]: row for row in self.generate()["bundles"]}
        fault, routine = rows.values()
        routine["derived_from"] = "ocl:" + fault["id"]
        fault["verified"] = None
        with self.assertRaisesRegex(ValueError, "unstamped base"):
            registry.check_chains(rows)

    def test_provenance_requires_stamped_acyclic_local_bases(self):
        rows = {row["id"]: row for row in self.generate()["bundles"]}
        fault, routine = rows.values()
        fault["derived_from"] = "ocl:" + routine["id"]
        registry.check_chains(rows)
        routine["derived_from"] = "ocl:" + fault["id"]
        with self.assertRaisesRegex(ValueError, "cyclic"):
            registry.check_chains(rows)
        for ref in ("ocl:missing", routine["id"]):
            fault["derived_from"] = ref
            with self.assertRaisesRegex(ValueError, "invalid"):
                registry.check_chains(rows)

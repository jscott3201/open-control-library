"""The data package check refuses a tree its generated table does not match."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

PRODUCT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PRODUCT_ROOT / "tools" / "lint"))

import package  # noqa: E402

COPIED = ("Cargo.toml", "ENGINE_PIN", "faults/registry.json", package.GENERATED)


class DataPackageCheckTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        for relative_path in COPIED:
            destination = self.root / relative_path
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PRODUCT_ROOT / relative_path, destination)
        # The check reads file names only, so an empty file stands for each bundle file.
        for card in (PRODUCT_ROOT / "faults").glob("*/*/card.md"):
            bundle = self.root / card.parent.relative_to(PRODUCT_ROOT)
            bundle.mkdir(parents=True)
            for name in (*package.EMBEDDED, "diagram.svg"):
                (bundle / name).touch()

    def tearDown(self):
        self.temporary_directory.cleanup()

    def findings(self):
        return package.check(self.root)

    def assert_refused(self, fragment):
        findings = self.findings()
        self.assertTrue(
            any(fragment in finding for finding in findings),
            f"no finding holds {fragment!r}: {findings}",
        )

    def edit(self, relative_path, old, new):
        path = self.root / relative_path
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    def test_the_tracked_tree_is_clean(self):
        self.assertEqual(package.check(PRODUCT_ROOT), [])

    def test_the_copied_tree_is_clean(self):
        self.assertEqual(self.findings(), [])

    def test_a_table_edited_by_hand_is_refused(self):
        self.edit(package.GENERATED, 'fault!("ahu", "AHU-0002"),\n', "")
        self.assert_refused("differs from what the generator writes")

    def test_a_registry_row_the_table_lacks_is_refused(self):
        path = self.root / "faults/registry.json"
        registry = json.loads(path.read_text(encoding="utf-8"))
        registry["rules"].append({"id": "AHU-9999", "family": "ahu"})
        path.write_text(json.dumps(registry), encoding="utf-8")
        self.assert_refused("differs from what the generator writes")
        self.assert_refused("faults/ahu/AHU-9999/card.md: missing")

    def test_a_bundle_directory_the_registry_does_not_list_is_refused(self):
        stray = self.root / "faults/ahu/AHU-9998"
        stray.mkdir()
        (stray / "card.md").touch()
        self.assert_refused("faults/ahu/AHU-9998: a bundle directory the registry does not list")

    def test_a_missing_embedded_file_is_refused(self):
        (self.root / "faults/ahu/AHU-0001/vectors.json").unlink()
        self.assert_refused("faults/ahu/AHU-0001/vectors.json: missing")

    def test_an_engine_pin_the_table_does_not_repeat_is_refused(self):
        (self.root / "ENGINE_PIN").write_text("0" * 40 + "\n", encoding="utf-8")
        self.assert_refused("differs from what the generator writes")

    def test_an_engine_pin_that_is_not_a_commit_is_refused(self):
        (self.root / "ENGINE_PIN").write_text("v0.4.0\n", encoding="utf-8")
        self.assert_refused("ENGINE_PIN: not one 40-hex commit")

    def test_an_include_list_that_ships_diagrams_is_refused(self):
        self.edit("Cargo.toml", '    "/faults/*/*/card.md",\n',
                  '    "/faults/*/*/card.md",\n    "/faults/*/*/*.svg",\n')
        self.assert_refused("`include` ships faults/ahu/AHU-0001/diagram.svg")

    def test_an_include_list_that_drops_an_embedded_file_is_refused(self):
        self.edit("Cargo.toml", '    "/faults/*/*/vectors.json",\n', "")
        self.assert_refused("`include` does not cover faults/ahu/AHU-0001/vectors.json")

    def test_an_include_pattern_the_check_cannot_read_is_refused(self):
        self.edit("Cargo.toml", '    "/faults/*/*/card.md",\n',
                  '    "/faults/*/*/card.md",\n    "faults/**",\n')
        self.assert_refused("is not anchored and plain")

    def test_a_package_marked_unpublished_is_refused(self):
        self.edit("Cargo.toml", 'license = "MIT OR Apache-2.0"\n',
                  'license = "MIT OR Apache-2.0"\npublish = false\n')
        self.assert_refused("marked unpublished")

    def test_a_package_without_a_licence_is_refused(self):
        self.edit("Cargo.toml", 'license = "MIT OR Apache-2.0"\n', "")
        self.assert_refused("has no `license`")

    def test_a_dependency_is_refused(self):
        with (self.root / "Cargo.toml").open("a", encoding="utf-8") as manifest:
            manifest.write('\n[dependencies]\nserde_json = "1"\n')
        self.assert_refused("`dependencies` is not empty")


if __name__ == "__main__":
    unittest.main()

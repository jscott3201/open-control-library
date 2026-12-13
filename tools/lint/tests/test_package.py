"""The data package check refuses a tree its generated table does not match."""

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

PRODUCT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PRODUCT_ROOT / "tools" / "lint"))

import package

COPIED = (*package.SHIPPED, "Cargo.lock", *package.ONTOLOGY_FILES.values())


class DataPackageCheckTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        (self.root / "points").mkdir()
        for path in (PRODUCT_ROOT / "points").glob("*.points.json"):
            (self.root / "points" / path.name).touch()
        for relative_path in COPIED:
            destination = self.root / relative_path
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PRODUCT_ROOT / relative_path, destination)
        # The check reads file names only, so an empty file stands for each bundle file.
        for card in (PRODUCT_ROOT / "faults").glob("*/*/card.md"):
            bundle = self.root / card.parent.relative_to(PRODUCT_ROOT)
            bundle.mkdir(parents=True)
            for name in ("graph.oce", "rule.cxf.jsonld", "graph.cxf.jsonld", "vectors.json",
                         "card.md", "diagram.svg"):
                if not (card.parent / name).is_file():
                    continue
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

    def assert_dictionary_drift(self):
        self.assert_refused("differs from what the generator writes")
        result, output = self.run_main_with_cargo()
        self.assertEqual(result, 1)
        self.assertIn("differs from what the generator writes", output)
        self.assertNotIn("FAIL: cargo", output)

    def test_added_dictionary_requires_regeneration(self):
        (self.root / "points/new.points.json").touch()
        self.assert_dictionary_drift()

    def test_removed_dictionary_requires_regeneration(self):
        (self.root / "points/ahu.points.json").unlink()
        self.assert_dictionary_drift()
        self.assert_refused("missing dictionary for fault family")

    def test_dictionary_omitted_from_table_is_refused(self):
        self.edit(
            package.GENERATED,
            '    ("zone", include_bytes!("../points/zone.points.json")),\n',
            "",
        )
        self.assert_dictionary_drift()

    def test_a_table_edited_by_hand_is_refused(self):
        self.edit(
            package.GENERATED, 'fault!("ahu", "AHU-0002", "graph.cxf.jsonld"),\n', ""
        )
        self.assert_refused("differs from what the generator writes")

    def test_rust_files_beyond_the_five_data_package_files_are_refused(self):
        for name in (
            "Cargo.toml",
            "cargo.toml",
            "CARGO.TOML",
            "Cargo.lock",
            "CaRgO.LoCk",
            "lib.rs",
            "lib.RS",
            "lib.Rs",
        ):
            with self.subTest(name=name):
                path = self.root / "faults" / name
                path.touch()
                self.assert_refused(
                    f"faults/{name}: Rust file outside the data package (X-3)"
                )
                path.unlink()

    def test_rust_symlinks_outside_the_data_package_are_refused_without_git(self):
        for name, target in (("linked.rs", "ENGINE_PIN"), ("Cargo.toml", "missing")):
            with self.subTest(name=name):
                path = self.root / "faults" / name
                path.symlink_to(self.root / target)
                self.assert_refused(
                    f"faults/{name}: Rust file outside the data package (X-3)"
                )

    def test_a_registry_row_the_table_lacks_is_refused(self):
        path = self.root / "registry.json"
        registry = json.loads(path.read_text(encoding="utf-8"))
        registry["bundles"].append({"id": "AHU-9999", "kind": "fault", "equipment": "ahu", "path": "faults/ahu/AHU-9999"})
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

    def add_include(self, pattern):
        self.edit("Cargo.toml", '    "/faults/*/*/card.md",\n',
                  f'    "/faults/*/*/card.md",\n    "{pattern}",\n')

    def test_a_pattern_that_takes_each_bundle_directory_whole_is_refused(self):
        # gitignore semantics: a pattern that matches a directory ships everything under it.
        self.add_include("/faults/*/*")
        self.assert_refused("`include` ships faults/ahu/AHU-0001/diagram.svg")

    def test_a_pattern_that_takes_a_family_directory_whole_is_refused(self):
        self.add_include("/faults/*")
        self.assert_refused("`include` ships faults/vav/VAV-0001/diagram.svg")

    def test_a_directory_only_pattern_is_refused(self):
        self.add_include("/faults/")
        self.assert_refused("`include` ships faults/ahu/AHU-0001/diagram.svg")

    def test_a_pattern_that_ships_a_diagram_outside_faults_is_refused(self):
        (self.root / "assets").mkdir()
        (self.root / "assets/architecture.svg").touch()
        self.assertEqual(self.findings(), [])
        self.add_include("/assets")
        self.assert_refused("`include` ships assets/architecture.svg")

    def test_a_pattern_that_is_only_the_root_is_refused(self):
        self.add_include("/")
        self.assert_refused("is not anchored and plain")

    def assert_pattern_refused(self, pattern, toml_text=None):
        # Each of these ships assets/architecture.svg under cargo, which reads it as a gitignore
        # pattern, while `fnmatch` reads it as matching nothing; the check refuses to read it.
        (self.root / "assets").mkdir()
        (self.root / "assets/architecture.svg").touch()
        self.add_include(pattern if toml_text is None else toml_text)
        findings = self.findings()
        self.assertTrue(
            any(repr(pattern) in finding and "holds a character outside" in finding
                for finding in findings),
            f"no finding names {pattern!r}: {findings}",
        )

    def test_a_negated_bracket_pattern_is_refused(self):
        self.assert_pattern_refused("/assets/[^z]*")

    def test_a_brace_pattern_is_refused(self):
        self.assert_pattern_refused("/{assets,src}")

    def test_a_pattern_with_trailing_whitespace_is_refused(self):
        self.assert_pattern_refused("/assets ")

    def test_a_pattern_with_a_backslash_escape_is_refused(self):
        # The manifest holds `/ass\ets`; TOML needs the backslash written twice.
        self.assert_pattern_refused("/ass\\ets", toml_text="/ass\\\\ets")

    def test_every_pattern_of_the_real_manifest_is_plain(self):
        manifest = tomllib.loads((PRODUCT_ROOT / "Cargo.toml").read_text(encoding="utf-8"))
        for pattern in manifest["package"]["include"]:
            self.assertTrue(package.PLAIN_PATTERN.fullmatch(pattern), pattern)

    def test_include_matching_follows_gitignore(self):
        self.assertTrue(package.included("assets/a.svg", ["/assets"]))
        self.assertTrue(package.included("assets/a.svg", ["/assets/"]))
        self.assertTrue(package.included("faults/ahu/AHU-0001/x", ["/faults/*/*"]))
        self.assertTrue(package.included("ENGINE_PIN", ["/ENGINE_PIN"]))
        # A trailing slash matches directories only, never the file of that name.
        self.assertFalse(package.included("ENGINE_PIN", ["/ENGINE_PIN/"]))
        # `*` stays inside one segment, and a longer pattern matches no shorter path.
        self.assertFalse(package.included("src/sub/a.rs", ["/src/*.rs"]))
        self.assertFalse(package.included("registry.json", ["/faults/*/*/card.md"]))

    def embedded(self):
        rows = package.registry_rows(self.root, [])
        return package.embedded_paths(rows, package.dictionaries(self.root, []))

    def expected_listing(self):
        return [*package.SHIPPED, *self.embedded(), *package.CARGO_WRITES]

    def test_listing_must_ship_dictionaries_and_both_vocabularies_with_pins(self):
        for path in ("points/zone.points.json", *package.ONTOLOGY_FILES.values()):
            listing = self.expected_listing()
            listing.remove(path)
            self.assertEqual(
                package.compare_listing(listing, self.embedded()),
                [f"cargo package --list: does not ship {path}"],
            )

    def test_the_expected_cargo_listing_is_clean_with_or_without_the_record(self):
        rows = self.embedded()
        listing = self.expected_listing()
        self.assertEqual(package.compare_listing(listing, rows), [])
        self.assertEqual(
            package.compare_listing([*listing, package.CARGO_VCS_RECORD], rows), [])

    def test_a_cargo_listing_that_ships_a_diagram_is_refused(self):
        rows = self.embedded()
        findings = package.compare_listing(
            [*self.expected_listing(), "assets/architecture.svg"], rows)
        self.assertEqual(findings, [("cargo package --list: ships assets/architecture.svg,"
                                    " which the package must not")])

    def test_a_cargo_listing_that_lacks_an_embedded_file_is_refused(self):
        rows = self.embedded()
        listing = [
            path
            for path in self.expected_listing()
            if path != "faults/ahu/AHU-0001/vectors.json"
        ]
        self.assertEqual(
            package.compare_listing(listing, rows),
            [("cargo package --list: does not ship faults/ahu/AHU-0001/vectors.json")],
        )

    def fake_cargo(self, script):
        """A PATH holding only a `cargo` that runs the given shell script body."""
        bin_directory = self.root / "fake-bin"
        bin_directory.mkdir()
        if script is not None:
            cargo = bin_directory / "cargo"
            cargo.write_text(f"#!/bin/sh\n{script}\n", encoding="utf-8")
            cargo.chmod(0o755)
        return mock.patch.dict(os.environ, {"PATH": str(bin_directory)})

    def run_main_with_cargo(self):
        output = io.StringIO()
        arguments = ["package.py", "--cargo", "--root", str(self.root)]
        with mock.patch.object(sys, "argv", arguments), contextlib.redirect_stdout(output):
            result = package.main()
        return result, output.getvalue()

    def assert_cargo_failure(self, script, fragment):
        with self.fake_cargo(script):
            listing, error = package.cargo_listing(self.root)
            result, output = self.run_main_with_cargo()
        self.assertEqual(listing, [])
        if error is None:
            self.fail("expected cargo listing to report an error")
        self.assertIn(fragment, error)
        self.assertEqual(result, 1)
        self.assertIn(f"FAIL: {error}", output)
        self.assertNotIn("OK:", output)

    def test_a_cargo_that_exits_non_zero_is_a_finding(self):
        self.assert_cargo_failure("echo broken >&2; exit 3", "exit 3: broken")

    def test_a_cargo_that_lists_nothing_is_a_finding(self):
        self.assert_cargo_failure("exit 0", "listed no files")

    def test_a_missing_cargo_is_a_finding(self):
        self.assert_cargo_failure(None, "could not run")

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

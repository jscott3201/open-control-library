import json
import shutil
import socket
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from tools.point_resolution import PointResolutionError, load_point_corpus

PRODUCT_ROOT = Path(__file__).resolve().parents[3]
POINT_FILES = tuple(
    path.relative_to(PRODUCT_ROOT).as_posix()
    for path in sorted((PRODUCT_ROOT / "points").glob("*.points.json"))
)


class PointResolutionTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        for relative_path in POINT_FILES:
            self.restore(relative_path)

    def tearDown(self):
        self.temporary_directory.cleanup()

    def restore(self, relative_path):
        source = PRODUCT_ROOT / relative_path
        destination = self.root / relative_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)

    def read_json(self, relative_path):
        return json.loads((self.root / relative_path).read_text(encoding="utf-8"))

    def write_json(self, relative_path, value):
        path = self.root / relative_path
        path.write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    def mutate(self, relative_path, change):
        value = self.read_json(relative_path)
        change(value)
        self.write_json(relative_path, value)

    def assert_invalid(self, expected):
        corpus = load_point_corpus(self.root)
        self.assertTrue(
            any(expected in error for error in corpus.errors),
            f"{expected!r} not found in {corpus.errors!r}",
        )
        self.assertEqual(corpus.errors, tuple(sorted(corpus.errors)))
        with self.assertRaises(PointResolutionError):
            corpus.resolve_bare("points/vav.points.json", "Zone_Air_Temperature_Sensor")
        return corpus.errors

    def test_production_inventory_and_contextual_resolution(self):
        corpus = load_point_corpus(PRODUCT_ROOT).require_valid()
        concrete_count = sum(
            len(dictionary.points) for dictionary in corpus.dictionaries.values()
        )
        importing_paths = {
            path for path, document in corpus.documents.items() if document["imports"]
        }
        self.assertEqual(len(corpus.paths), 15)
        self.assertEqual(concrete_count, 185)
        self.assertEqual(
            importing_paths,
            {
                "points/sys.points.json",
                "points/vav.points.json",
            },
        )

        expected = {
            (
                "points/ahu.points.json",
                "SoftwareSignal__local_day",
            ): "points/ahu.points.json#SoftwareSignal__local_day",
            (
                "points/ahu.points.json",
                "SoftwareSignal__sample_ok",
            ): "points/ahu.points.json#SoftwareSignal__sample_ok",
            (
                "points/vav.points.json",
                "Zone_Air_Temperature_Sensor",
            ): "points/zone.points.json#Zone_Air_Temperature_Sensor",
            (
                "points/vav.points.json",
                "Heating_Zone_Air_Temperature_Setpoint",
            ): "points/zone.points.json#Heating_Zone_Air_Temperature_Setpoint",
            (
                "points/vav.points.json",
                "Cooling_Zone_Air_Temperature_Setpoint",
            ): "points/zone.points.json#Cooling_Zone_Air_Temperature_Setpoint",
            (
                "points/sys.points.json",
                "Occupancy_Sensor",
            ): "points/zone.points.json#Occupancy_Sensor",
            (
                "points/zone.points.json",
                "Zone_Air_Temperature_Sensor",
            ): "points/zone.points.json#Zone_Air_Temperature_Sensor",
            (
                "points/vav.points.json",
                "Supply_Air_Flow_Sensor",
            ): "points/vav.points.json#Supply_Air_Flow_Sensor",
        }
        for (path, name), target in expected.items():
            with self.subTest(path=path, name=name):
                self.assertEqual(corpus.resolve_bare(path, name).ref, target)

        self.assertEqual(
            corpus.resolve_ref(
                "points/vav.points.json#Zone_Air_Temperature_Sensor"
            ).ref,
            "points/zone.points.json#Zone_Air_Temperature_Sensor",
        )
        with self.assertRaisesRegex(PointResolutionError, "no local or imported point"):
            corpus.resolve_bare("points/ahu.points.json", "Zone_Air_Temperature_Sensor")
        with self.assertRaisesRegex(PointResolutionError, "malformed point reference"):
            corpus.resolve_ref(
                "https://example.com/points/zone.points.json#Zone_Air_Temperature_Sensor"
            )

    def test_two_imports_cannot_supply_the_same_point_in_either_order(self):
        paths = ["points/ahu.points.json", "points/erv.points.json"]
        for order in (paths, paths[::-1]):
            with self.subTest(order=order):
                self.mutate(
                    "points/chw.points.json",
                    lambda d, imports=order: d.update(imports=imports),
                )
                self.assert_invalid(
                    "points/chw.points.json: ambiguous name 'Outside_Air_Temperature_Sensor'"
                )
                self.assert_invalid("points/chw.points.json: ambiguous label 'oat'")

    def test_resolution_is_repeatable_and_offline(self):
        with (
            mock.patch.object(
                socket, "socket", side_effect=AssertionError("network socket opened")
            ),
            mock.patch.object(
                urllib.request,
                "urlopen",
                side_effect=AssertionError("network URL opened"),
            ),
        ):
            first = load_point_corpus(self.root).require_valid()
            second = load_point_corpus(self.root).require_valid()
            refs_one = [
                first.resolve_bare("points/vav.points.json", name).ref
                for name in (
                    "Zone_Air_Temperature_Sensor",
                    "Heating_Zone_Air_Temperature_Setpoint",
                    "Cooling_Zone_Air_Temperature_Setpoint",
                )
            ]
            refs_two = [
                second.resolve_bare("points/vav.points.json", name).ref
                for name in (
                    "Zone_Air_Temperature_Sensor",
                    "Heating_Zone_Air_Temperature_Setpoint",
                    "Cooling_Zone_Air_Temperature_Setpoint",
                )
            ]
        self.assertEqual(first.errors, second.errors)
        self.assertEqual(refs_one, refs_two)

    def test_schema_requires_a_supported_string_without_traceback(self):
        expected = "points/ahu.points.json: schema must be 'ocl/points/v1'"
        for schema in ([], {}, "cxf-library/points/v1", "cxf-library/points/v2"):
            with self.subTest(schema=schema):
                self.mutate(
                    "points/ahu.points.json",
                    lambda value, bad_schema=schema: value.update(schema=bad_schema),
                )
                errors = self.assert_invalid(expected)
                self.assertFalse(any("Traceback" in error for error in errors))
                self.restore("points/ahu.points.json")

    def test_requires_array_imports(self):
        for key in ("imports",):
            with self.subTest(key=key, case="missing"):
                self.mutate(
                    "points/zone.points.json", lambda value, k=key: value.pop(k)
                )
                self.assert_invalid(
                    f"points/zone.points.json: missing required key {key!r}"
                )
                self.restore("points/zone.points.json")
            with self.subTest(key=key, case="wrong type"):
                self.mutate(
                    "points/zone.points.json",
                    lambda value, k=key: value.update({k: {}}),
                )
                self.assert_invalid(f"points/zone.points.json: {key} must be an array")
                self.restore("points/zone.points.json")

    def test_import_paths_duplicates_targets_and_cycles_fail(self):
        self.mutate(
            "points/vav.points.json",
            lambda value: value.update(
                imports=["points/zone.points.json", "points/zone.points.json"]
            ),
        )
        self.assert_invalid("imports[1]: duplicate 'points/zone.points.json'")
        self.restore("points/vav.points.json")

        for target in (
            "/points/zone.points.json",
            "points/../zone.points.json",
            "https://example.com/zone.points.json",
        ):
            with self.subTest(target=target):
                self.mutate(
                    "points/zone.points.json",
                    lambda value, path=target: value.update(imports=[path]),
                )
                self.assert_invalid(
                    "must be a root-relative points/<family>.points.json path"
                )
                self.restore("points/zone.points.json")

        self.mutate(
            "points/zone.points.json",
            lambda value: value.update(imports=["points/zone.points.json"]),
        )
        self.assert_invalid("imports[0]: self-import is forbidden")
        self.restore("points/zone.points.json")

        self.mutate(
            "points/zone.points.json",
            lambda value: value.update(imports=["points/missing.points.json"]),
        )
        self.assert_invalid("target 'points/missing.points.json' is missing")
        self.restore("points/zone.points.json")

        self.mutate(
            "points/zone.points.json",
            lambda value: value.update(imports=["points/vav.points.json"]),
        )
        self.assert_invalid(
            "points: import cycle: points/vav.points.json -> points/zone.points.json -> points/vav.points.json"
        )

    def test_aliases_and_ambiguous_imports_are_refused(self):
        path = "points/vav.points.json"
        self.mutate(path, lambda d: d.update(aliases=[]))
        self.assert_invalid("unexpected key 'aliases'")
        for field, value in (("name", "Occupancy_Sensor"), ("label", "occ_sensor")):
            self.restore(path)
            self.mutate(
                path,
                lambda d, key=field, item=value: d["points"][0].update({key: item}),
            )
            self.assert_invalid(f"ambiguous {field}")

    def test_blank_or_missing_labels_are_refused(self):
        path = "points/zone.points.json"
        for label in (" ", None):
            self.restore(path)
            self.mutate(path, lambda d, value=label: d["points"][0].update(label=value))
            self.assert_invalid("missing or empty label")

    def test_display_labels_do_not_resolve(self):
        with self.assertRaisesRegex(PointResolutionError, "malformed bare"):
            load_point_corpus(self.root).resolve_bare(
                "points/vav.points.json", "zone_temp"
            )

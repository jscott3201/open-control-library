import contextlib
import copy
import io
import json
import shutil
import socket
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from tools.lint import ontology, point_semantics

PRODUCT_ROOT = Path(__file__).resolve().parents[3]
PIN_PATH = "routines/ontology/ontology-pins.json"
POINT_FILES = tuple(
    path.relative_to(PRODUCT_ROOT).as_posix()
    for path in sorted((PRODUCT_ROOT / "points").glob("*.points.json"))
)


class PointSemanticLintTests(unittest.TestCase):
    def setUp(self):
        probe = mock.patch("tools.lint.input_limit.probe_limit", return_value=128)
        self.probe = probe.start()
        self.addCleanup(probe.stop)
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        for relative_path in (PIN_PATH, ontology.EXTENSION, *ontology.SOURCES, *POINT_FILES):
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
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    def mutate(self, relative_path, change):
        value = self.read_json(relative_path)
        change(value)
        self.write_json(relative_path, value)

    def point(self, document, name):
        return next(point for point in document["points"] if point["name"] == name)

    def mutate_point(self, relative_path, name, change):
        def apply(document):
            change(self.point(document, name))

        self.mutate(relative_path, apply)

    def assert_error(self, expected):
        errors = point_semantics.validate(self.root)
        self.assertTrue(
            any(expected in error for error in errors),
            f"{expected!r} not found in {errors!r}",
        )
        self.assertEqual(errors, sorted(errors))
        self.assertFalse(any("Traceback" in error for error in errors))
        return errors

    def test_unknown_deprecated_and_aliased_terms_are_refused(self):
        path = "points/sys.points.json"
        for field, term, reason in (
            ("brick", "Air_Handling_Unit", "not a brick:Point class"),
            ("brick", "Air_System", "not a brick:Point class"),
            ("brick", "Unknown_Sensor", "unknown"),
            ("brick", "Chilled_Water_Supply_Flow_Sensor", "deprecated"),
            ("brick", "Hot_Water_Supply_Flow_Sensor", "deprecated"),
            ("brick", "Zone_Air_Heating_Temperature_Setpoint", "deprecated"),
            ("brick", "Zone_Air_Cooling_Temperature_Setpoint", "deprecated"),
            ("brick", "Discharge_Air_Temperature_Sensor", "aliased"),
            ("qudt_unit", "MissingUnit", "unknown"),
            ("qudt_unit", "2PiRAD", "deprecated"),
            ("s223.unit", "MissingUnit", "unknown"),
            ("s223.unit", "2PiRAD", "deprecated"),
            ("s223.quantitykind", "PressureDifference", "unknown"),
            ("s223.quantitykind", "ComplexPower", "deprecated"),
        ):
            with self.subTest(field=field, term=term):
                document = self.read_json(path)
                point = self.point(document, "Leaving_Chilled_Water_Flow_Sensor")
                target = point["s223"] if field.startswith("s223.") else point
                if field == "brick":
                    point["class"]["name"] = term
                else:
                    target[field.split(".")[-1]] = term
                self.write_json(path, document)
                self.assert_error(f".class: {reason} {term}" if field == "brick" else f".{field}: {reason} term {term!r}")
                self.restore(path)

    def test_tampered_graphs_are_refused_before_parsing(self):
        for path in (ontology.EXTENSION, *ontology.SOURCES):
            with self.subTest(path=path), mock.patch.object(ontology, "_parse") as parse:
                (self.root / path).write_bytes(b"tampered")
                self.assert_error(f"{path.name}: SHA-256 must be")
                parse.assert_not_called()
                self.restore(path)

    def test_tampered_brick_digest_is_refused_before_parsing(self):
        self.mutate(PIN_PATH, lambda pins: pins["brick"].update(sha256="0" * 64))
        with mock.patch.object(ontology, "_parse") as parse:
            self.assert_error("$.brick.sha256 must be")
            parse.assert_not_called()

    def test_production_corpus_is_clean_repeatable_and_reports_actual_counts(self):
        self.assertEqual(point_semantics.validate(PRODUCT_ROOT), [])
        first = point_semantics.validate(self.root)
        second = point_semantics.validate(self.root)
        self.assertEqual(first, [])
        self.assertEqual(second, first)

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = point_semantics.main(self.root)
        self.assertEqual(result, 0)
        self.assertEqual(
            output.getvalue(),
            f"point semantic lint: {len(POINT_FILES)} dictionaries, "
            f"{len(point_semantics.REVIEWED_MAPPING_EXPECTATIONS)} bounded reviewed "
            "mappings OK\n",
        )

    def test_missing_or_empty_family_is_refused(self):
        path = "points/hx.points.json"
        self.mutate(path, lambda d: d.update(points=[]))
        self.assert_error("empty point dictionary")
        (self.root / path).unlink()
        self.assert_error("missing required dictionary for hx")

    def test_unknown_family_has_no_reviewed_anchor(self):
        copied = self.read_json("points/ahu.points.json")
        copied["equipment"] = "copy"
        self.write_json("points/copy.points.json", copied)
        self.assert_error("missing family or equipment_class")

    def test_live_length_comes_from_probe(self):
        self.probe.return_value = 63
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(point_semantics.main(self.root), 1)
        self.assertIn("name exceeds 63 bytes", output.getvalue())

    def test_json_loader_rejects_malformed_duplicate_nonfinite_and_non_utf8_input(self):
        relative_path = "points/ahu.points.json"
        path = self.root / relative_path
        cases = (
            (b"{", "invalid JSON at line 1, column 2"),
            (b'{"schema":"one","schema":"two"}\n', "duplicate object key 'schema'"),
            (b'{"schema":NaN}\n', "non-finite number 'NaN' is forbidden"),
            (b'{"schema":Infinity}\n', "non-finite number 'Infinity' is forbidden"),
            (b'{"schema":-Infinity}\n', "non-finite number '-Infinity' is forbidden"),
            (b"\xff", "file is not UTF-8"),
            (b"[]\n", "must contain a JSON object"),
        )
        for content, expected in cases:
            with self.subTest(expected=expected):
                path.write_bytes(content)
                self.assert_error(f"{relative_path}: {expected}")
                self.restore(relative_path)

    def test_pin_authority_uses_the_same_strict_local_json_loader(self):
        path = self.root / PIN_PATH
        original = path.read_bytes()
        cases = (
            (b"{", "invalid JSON at line 1, column 2"),
            (b'{"schema":"one","schema":"two"}\n', "duplicate object key 'schema'"),
            (b'{"schema":NaN}\n', "non-finite number 'NaN' is forbidden"),
            (b"\xff", "file is not UTF-8"),
        )
        for content, expected in cases:
            with self.subTest(expected=expected):
                path.write_bytes(content)
                self.assert_error(f"{PIN_PATH}: {expected}")
                path.write_bytes(original)

        path.unlink()
        self.assert_error(f"{PIN_PATH}: file is missing")

    def test_top_level_contract_rejects_missing_unexpected_and_wrong_typed_values(self):
        relative_path = "points/ahu.points.json"

        self.mutate(relative_path, lambda value: value.pop("schema"))
        self.assert_error(f"{relative_path}: missing required key 'schema'")
        self.restore(relative_path)

        for schema in ([], {}):
            with self.subTest(schema=schema):
                self.mutate(
                    relative_path,
                    lambda value, bad_schema=schema: value.update(schema=bad_schema),
                )
                errors = self.assert_error(
                    f"{relative_path}: schema must be 'ocl/points/v1'"
                )
                self.assertFalse(any("Traceback" in error for error in errors))
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    result = point_semantics.main(self.root)
                self.assertEqual(result, 1)
                self.assertNotIn("Traceback", output.getvalue())
                self.restore(relative_path)

        self.mutate(relative_path, lambda value: value.update(extra=True))
        self.assert_error(f"{relative_path}: unexpected key 'extra'")
        self.restore(relative_path)

        self.mutate(relative_path, lambda value: value.update(points={}))
        self.assert_error(f"{relative_path}: points must be an array")
        self.restore(relative_path)

        self.mutate(relative_path, lambda value: value.update(namespaces=[]))
        self.assert_error(f"{relative_path}: namespaces must be an object")

    def test_filename_equipment_schema_and_point_names_are_enforced(self):
        relative_path = "points/ahu.points.json"

        self.mutate(relative_path, lambda value: value.update(schema="wrong"))
        self.assert_error(f"{relative_path}: schema must be 'ocl/points/v1'")
        self.restore(relative_path)

        self.mutate(relative_path, lambda value: value.update(equipment="rtu"))
        self.assert_error("equipment must match filename stem 'ahu'")
        self.restore(relative_path)

        def duplicate(document):
            document["points"][1]["name"] = document["points"][0]["name"]

        self.mutate(relative_path, duplicate)
        self.assert_error("points[1].name: duplicate 'Supply_Air_Temperature_Sensor'; first used at index 0")

    def test_point_records_require_existing_v1_fields_and_types(self):
        relative_path = "points/ahu.points.json"

        self.mutate_point(relative_path, "Supply_Air_Temperature_Sensor", lambda point: point.pop("description"))
        self.assert_error("points[0]: missing required key 'description'")
        self.restore(relative_path)

        self.mutate_point(relative_path, "Supply_Air_Temperature_Sensor", lambda point: point.update(extra=True))
        self.assert_error("points[0]: unexpected key 'extra'")
        self.restore(relative_path)

        for bad_kind in ("number", []):
            with self.subTest(bad_kind=bad_kind):
                self.mutate_point(
                    relative_path,
                    "Supply_Air_Temperature_Sensor",
                    lambda point, value=bad_kind: point.update(kind=value),
                )
                self.assert_error("points[0].kind: must be 'real', 'int', or 'bool'")
                self.restore(relative_path)

        self.mutate_point(relative_path, "Supply_Air_Temperature_Sensor", lambda point: point.update(derived="yes"))
        self.assert_error("points[0]: unexpected key 'derived'")
        self.restore(relative_path)

        self.mutate(relative_path, lambda value: value["points"].__setitem__(0, "Supply_Air_Temperature_Sensor"))
        self.assert_error("points[0]: must be an object")

    def test_a_row_without_the_provisional_flag_is_refused(self):
        path = "points/ahu.points.json"
        name = "Zone_Damper_Open_Fraction"
        self.mutate_point(path, name, lambda point: point.pop("provisional"))
        self.assert_error("points[22]: missing required key 'provisional'")
        self.restore(path)

        for flag in (None, 0, "true"):
            with self.subTest(flag=flag):
                self.mutate_point(
                    path, name, lambda point, value=flag: point.update(provisional=value)
                )
                self.assert_error("points[22].provisional: must be a boolean")
                self.restore(path)

    def test_the_unflagged_rows_are_exactly_the_rows_that_omit_the_flag(self):
        self.assertEqual(
            {
                (path, point["name"])
                for path in POINT_FILES
                for point in self.read_json(path)["points"]
                if "provisional" not in point
            },
            point_semantics.UNFLAGGED_POINTS,
        )

    def test_an_unflagged_row_that_gains_a_flag_must_leave_the_list(self):
        path = "points/zone.points.json"
        for flag in (True, False):
            with self.subTest(flag=flag):
                self.mutate_point(
                    path,
                    "Occupancy_Sensor",
                    lambda point, value=flag: point.update(provisional=value),
                )
                self.assert_error("'Occupancy_Sensor' has a flag; remove it from UNFLAGGED_POINTS")
                self.restore(path)

    def test_namespace_iris_and_version_echoes_follow_the_local_pin(self):
        relative_path = "points/ahu.points.json"
        cases = (
            ("brick", "iri", "wrong", "namespaces.brick.iri: must equal ontology pin"),
            ("oco", "iri", "wrong", "namespaces.oco.iri: must equal ontology pin"),
            (
                "oco",
                "verified_version",
                "stale",
                "namespaces.oco.verified_version: must equal ontology pin echo",
            ),
            (
                "s223",
                "verified_version",
                "stale",
                "namespaces.s223.verified_version: must equal ontology pin echo",
            ),
            (
                "s223_g36",
                "iri",
                "wrong",
                "namespaces.s223_g36.iri: must equal ontology pin",
            ),
            (
                "quantitykind",
                "verified_version",
                "stale",
                "namespaces.quantitykind.verified_version: must equal ontology pin echo",
            ),
            ("unit", "iri", "wrong", "namespaces.unit.iri: must equal ontology pin"),
        )
        for namespace, field, replacement, expected in cases:
            with self.subTest(namespace=namespace, field=field):
                def alter(document, ns=namespace, key=field, value=replacement):
                    document["namespaces"][ns][key] = value

                self.mutate(relative_path, alter)
                self.assert_error(expected)
                self.restore(relative_path)

    def test_g36_namespace_is_optional_and_sys_without_it_is_valid(self):
        sys_dictionary = self.read_json("points/sys.points.json")
        self.assertNotIn("s223_g36", sys_dictionary["namespaces"])
        self.assertEqual(point_semantics.validate(self.root), [])

        self.mutate(
            "points/vav.points.json",
            lambda value: value["namespaces"].pop("s223_g36"),
        )
        self.assertEqual(point_semantics.validate(self.root), [])

    def test_property_classes_accept_corpus_variants_but_reject_enumerated_property(self):
        relative_path = "points/sys.points.json"
        self.mutate_point(
            relative_path,
            "On_Off_Status__Lighting_Equipment",
            lambda point: point["s223"].update(property_class="EnumeratedProperty"),
        )
        self.assert_error("s223.property_class: EnumeratedProperty is forbidden")
        self.restore(relative_path)

        self.mutate_point(
            relative_path,
            "On_Off_Status__Lighting_Equipment",
            lambda point: point["s223"].update(property_class=[]),
        )
        self.assert_error("s223.property_class: must be one of")
        self.restore(relative_path)

        self.mutate_point(
            relative_path,
            "On_Off_Status__Lighting_Equipment",
            lambda point: point["s223"].update(property_class="EnumerableProperty"),
        )
        self.assertEqual(point_semantics.validate(self.root), [])

    def test_command_and_setpoint_ancestors_require_matching_actuatable_classes(self):
        relative_path = "points/ahu.points.json"
        self.mutate_point(
            relative_path,
            "Valve_Position_Command__Heating_Valve",
            lambda point: point["s223"].update(
                property_class="QuantifiableObservableProperty"
            ),
        )
        self.assert_error("'Valve_Position_Command__Heating_Valve' must use QuantifiableActuatableProperty")
        self.restore(relative_path)

        self.mutate_point(
            relative_path,
            "Supply_Air_Temperature_Setpoint",
            lambda point: point["s223"].update(
                property_class="QuantifiableObservableProperty"
            ),
        )
        self.assert_error("'Supply_Air_Temperature_Setpoint' must use QuantifiableActuatableProperty")
        self.restore(relative_path)

        self.assertEqual(point_semantics.validate(self.root), [])
        self.assertEqual(
            self.point(self.read_json(relative_path), "Speed_Sensor__Supply_Fan")["s223"]["property_class"],
            "QuantifiableObservableProperty",
        )

    def test_null_roles_and_derived_records_are_exempt_from_direction_inference(self):
        self.assertIsNone(
            self.point(self.read_json("points/ahu.points.json"), "Position_Command__subject")["s223"]
        )
        self.assertEqual(point_semantics.validate(self.root), [])

    def test_binding_and_derivation_refusals(self):
        aggregate = "Max_Zone_Damper_Position"
        day = "SoftwareSignal__local_day"
        sample = "SoftwareSignal__sample_ok"
        sensor = {"ontology": "brick", "name": "Sensor"}
        for name, change, message in (
            (day, lambda p: p["role"].update(binds=" "), "nonempty binds"),
            (day, lambda p: p.update(belonging="site"), "incorrect belonging"),
            ("Outside_Air_Temperature_Sensor", lambda p: p.update(belonging=None), "incorrect belonging"),
            ("Supply_Air_Temperature_Sensor", lambda p: p.update(derivation={}), "unexpected derivation"),
            ("Operating_Mode_Status", lambda p: p.update(derivation={}), "unexpected derivation"),
            (day, lambda p: p["class"].update(extra=True), "unexpected class reference"),
            (aggregate, lambda p: p.pop("derivation"), "derivation requires"),
            (aggregate, lambda p: p["derivation"].update(function=None), "verified extension"),
            (aggregate, lambda p: p["derivation"].update(inputs=[sensor]), "verified extension"),
            (aggregate, lambda p: p["derivation"].update(computation="guess"), "verified extension"),
            (day, lambda p: p["derivation"].update(inputs=[sensor]), "incorrect empty"),
            (day, lambda p: p["derivation"].update(function=sensor), "host derivation"),
            (day, lambda p: p["derivation"].update(computation=""), "host derivation"),
            (sample, lambda p: p["derivation"].update(inputs=[]), "incorrect empty"),
            (sample, lambda p: p["derivation"].update(inputs=None), "must be an array"),
            (sample, lambda p: p["derivation"].update(inputs=[sensor, sensor]), "duplicate derivation"),
            (sample, lambda p: p["derivation"].update(inputs=[dict(sensor, name="Fan")]), "not a brick:Point"),
        ):
            with self.subTest(name=name, message=message):
                path = "points/ahu.points.json"
                self.mutate_point(path, name, change)
                self.assert_error(message)
                self.restore(path)

    def test_unreviewed_limit_is_refused(self):
        path = "points/ahu.points.json"
        def change(point):
            point["name"] = point["class"]["name"] = "Min_Air_Flow_Setpoint_Limit"

        self.mutate_point(path, "Supply_Air_Temperature_Setpoint", change)
        self.assert_error("limit requires reviewed direction")

    def test_direction_exceptions_are_entry_specific(self):
        for family, name, error in (
            ("ahu", "Occupancy_Command", "must use EnumeratedObservable"),
            ("rtu", "Occupancy_Command", "must use EnumeratedObservable"),
            ("hp", "Mode_Command", "requires null s223"),
            ("vav", "Min_Air_Flow_Setpoint_Limit", "must use QuantifiableActuatable"),
        ):
            path = f"points/{family}.points.json"
            self.mutate_point(path, name, lambda p: p.update(s223={}))
            self.assert_error(error)
            self.restore(path)

    def test_quantifiable_actuatable_mappings_require_quantity_and_matching_units(self):
        relative_path = "points/ahu.points.json"

        self.mutate_point(
            relative_path,
            "Valve_Position_Command__Heating_Valve",
            lambda point: point["s223"].update(quantitykind=None),
        )
        self.assert_error(
            "QuantifiableActuatableProperty requires a nonempty quantitykind"
        )
        self.restore(relative_path)

        self.mutate_point(
            relative_path,
            "Valve_Position_Command__Heating_Valve",
            lambda point: point["s223"].update(unit=None),
        )
        self.assert_error("QuantifiableActuatableProperty requires a nonempty unit")
        self.restore(relative_path)

        self.mutate_point(
            relative_path,
            "Valve_Position_Command__Heating_Valve",
            lambda point: point["s223"].update(unit="DEG_C"),
        )
        self.assert_error("s223.unit: must equal the point qudt_unit")

    def test_every_bounded_reviewed_mapping_field_is_enforced(self):
        for (relative_path, name), expected in sorted(
            point_semantics.REVIEWED_MAPPING_EXPECTATIONS.items()
        ):
            fields = (
                "qudt_unit",
                "property_class",
                "quantitykind",
                "unit",
                "medium",
                "aspects",
            )
            if "enumerationkind" in expected:
                fields += ("enumerationkind",)
            for field in fields:
                with self.subTest(relative_path=relative_path, name=name, field=field):
                    if field == "qudt_unit":
                        self.mutate_point(
                            relative_path,
                            name,
                            lambda point: point.update(qudt_unit="WRONG"),
                        )
                    else:
                        replacement = {
                            "property_class": "QuantifiableProperty",
                            "quantitykind": "WrongQuantityKind",
                            "unit": "WRONG-UNIT",
                            "medium": (
                                "Fluid-Water"
                                if expected["medium"] is None
                                else None
                            ),
                            "aspects": (
                                ["Aspect-Delta"]
                                if expected["aspects"] != ["Aspect-Delta"]
                                else []
                            ),
                            "enumerationkind": "Binary-OnOff",
                        }[field]
                        self.mutate_point(
                            relative_path,
                            name,
                            lambda point, key=field, value=replacement: point[
                                "s223"
                            ].__setitem__(key, copy.deepcopy(value)),
                        )
                    expected_path = (
                        f"{relative_path}#{name}: qudt_unit must be"
                        if field == "qudt_unit"
                        else f"{relative_path}#{name}: s223.{field} must be"
                    )
                    self.assert_error(expected_path)
                    self.restore(relative_path)

    def test_cli_errors_are_sorted_without_traceback_and_usage_is_closed(self):
        self.mutate(
            "points/ahu.points.json",
            lambda value: value["namespaces"]["brick"].update(
                iri="wrong", verified_version="stale"
            ),
        )
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = point_semantics.main(self.root)
        self.assertEqual(result, 1)
        lines = output.getvalue().splitlines()
        self.assertEqual(lines, sorted(lines))
        self.assertNotIn("Traceback", output.getvalue())

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = point_semantics.main(self.root, ["--network"])
        self.assertEqual(result, 2)
        self.assertEqual(output.getvalue(), "usage: point_semantics.py\n")

    def test_validation_does_not_open_network_sockets_or_urls(self):
        with mock.patch.object(
            socket, "socket", side_effect=AssertionError("network socket opened")
        ), mock.patch.object(
            urllib.request,
            "urlopen",
            side_effect=AssertionError("network URL opened"),
        ):
            self.assertEqual(point_semantics.validate(PRODUCT_ROOT), [])


if __name__ == "__main__":
    unittest.main()

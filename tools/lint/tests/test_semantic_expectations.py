"""Freeze source meaning independently of annotation and exchange implementations."""

import json
import tempfile
import unittest
from collections import Counter
from dataclasses import replace
from pathlib import Path

from tools.lint.tests.semantic_expectations import (
    ROOT,
    Record,
    Subject,
    catalog,
    check_boundary,
    compare,
    front_matter,
    frozen,
    index,
    interface_type,
    read,
    resolve,
    source_rows,
)


class SemanticSourceTests(unittest.TestCase):
    def test_every_source_use_matches_the_frozen_bytes(self):
        compare(frozen(), catalog())

    def test_coverage_and_evidence_are_separate_counts(self):
        subjects = frozen()
        self.assertEqual(len(index(subjects)), 657)
        self.assertEqual(sum(len(s.records) for s in subjects), 930)
        points = [s for s in subjects if s.source.startswith("points/")]
        outputs = [s for s in subjects if s.source.startswith("faults/")]
        routines = [s for s in subjects if s.source.startswith("routines/")]
        self.assertEqual(len({s.bundle for s in outputs}), 137)
        self.assertEqual(len({s.bundle for s in routines}), 2)
        self.assertEqual(len(points), 367)
        self.assertEqual(len({s.source for s in points}), 179)
        self.assertEqual(
            Counter(
                s.bundle.split("-")[0]
                for s in points
                if s.source.startswith("points/zone.")
            ),
            {"VAV": 7, "SYS": 1},
        )
        self.assertEqual(len(outputs), 273)
        self.assertEqual(sum(s.iri.endswith(".yFault") for s in outputs), 137)
        self.assertEqual(Counter(s.direction for s in routines), {"in": 9, "out": 8})
        self.assertEqual(
            Counter(
                (s.primitive, json.loads(s.records[0][3]).get("sourceUnit"))
                for s in routines
            ),
            {
                ("Real", "1"): 3,
                ("Real", "m3/s"): 5,
                ("Real", "K"): 2,
                ("Boolean", None): 6,
                ("Integer", None): 1,
            },
        )
        for s in outputs + routines:
            self.assertNotIn("provisional", json.loads(s.records[0][3]), s.key)
        claims = [json.loads(s.records[0][3]) for s in points]
        self.assertEqual(
            Counter(p.get("provisional") for p in claims),
            {False: 212, True: 136, None: 19},
        )
        self.assertEqual(
            Counter(
                k
                for p in claims
                for k in ("equipment", "unit", "s223", "role")
                if k in p
            ),
            {"equipment": 338, "unit": 268, "s223": 327, "role": 19},
        )
        self.assertEqual(
            Counter(
                p.get("relation")
                or p.get("belonging")
                or ("role" if "role" in p else None)
                for p in claims
            ),
            {
                "part": 78,
                "own equipment": 5,
                "serving equipment": 7,
                "site": 22,
                "space": 8,
                "role": 19,
                None: 228,
            },
        )
        derived = [p["derivation"] for p in claims if "derivation" in p]
        self.assertEqual(
            Counter(("function" in d, bool(d["inputs"])) for d in derived),
            {(True, True): 33, (False, True): 13, (False, False): 3},
        )

    def test_transcribed_dictionary_cases(self):
        # Hand transcriptions from points/ahu.points.json and points/zone.points.json.
        rows = index(frozen())
        day = rows[
            "AHU-0023",
            "in",
            "urn:open-control-library:bundle:ahu_0023.SoftwareSignal__local_day",
        ]
        self.assertEqual(
            day.records[0][3],
            (
                '{"class":"https://w3id.org/open-control/brick#SoftwareSignal",'
                '"derivation":{"computation":"Host calendar input for daily AHU reset diagnostics. '
                "Use consecutive local dates in one configured time zone; a 23 or 25 hour day "
                'advances the ordinal once. Do not use elapsed UTC days, a day-of-month, or an hourly pulse.",'
                '"inputs":[]},"equipment":"https://brickschema.org/schema/Brick#Air_Handling_Unit",'
                '"label":"local_day","name":"SoftwareSignal__local_day","provisional":true,'
                '"role":{"binds":"AHU-0023, AHU-0024: Pair the site\'s civil day with the sample gate '
                "for this instance's supply temperature or static pressure setpoint respectively."
                '","name":"local_day"},"sourceUnit":"1","unit":"http://qudt.org/vocab/unit/UNITLESS"}'
            ),
        )
        sample = rows[
            "AHU-0024",
            "in",
            "urn:open-control-library:bundle:ahu_0024.SoftwareSignal__sample_ok",
        ]
        self.assertEqual(
            json.loads(sample.records[0][3])["derivation"]["inputs"],
            [
                "https://brickschema.org/schema/Brick#Supply_Air_Temperature_Setpoint",
                "https://brickschema.org/schema/Brick#Supply_Air_Static_Pressure_Setpoint",
                "https://brickschema.org/schema/Brick#Fan_On_Off_Status",
                "https://brickschema.org/schema/Brick#Speed_Sensor",
            ],
        )
        maximum = rows[
            "AHU-0031",
            "in",
            "urn:open-control-library:bundle:ahu_0031.Max_Zone_Damper_Position",
        ]
        self.assertEqual(
            maximum.records[0][3],
            (
                '{"class":"https://w3id.org/open-control/brick#Max_Zone_Damper_Position",'
                '"derivation":{"function":"https://w3id.org/open-control/brick#MaximumValue",'
                '"inputs":["https://brickschema.org/schema/Brick#Damper_Position_Sensor"]},'
                '"equipment":"https://brickschema.org/schema/Brick#Air_Handling_Unit",'
                '"label":"zone_dmpr_pos_max","name":"Max_Zone_Damper_Position",'
                '"provisional":true,"sourceUnit":"%","unit":"http://qudt.org/vocab/unit/PERCENT"}'
            ),
        )
        fan = rows[
            "AHU-0031",
            "in",
            "urn:open-control-library:bundle:ahu_0031.Fan_On_Off_Status__Supply_Fan",
        ]
        evidence = json.loads(fan.records[0][3])
        self.assertIs(evidence["provisional"], False)
        self.assertEqual(
            evidence["component"], "https://brickschema.org/schema/Brick#Supply_Fan"
        )
        self.assertEqual(evidence["relation"], "part")
        occupancy = rows[
            "SYS-0003",
            "in",
            "urn:open-control-library:bundle:sys_0003.Occupancy_Sensor",
        ]
        self.assertEqual(occupancy.source, "points/zone.points.json#Occupancy_Sensor")
        self.assertEqual(
            occupancy.records[0][3],
            (
                '{"belonging":"space","class":"https://brickschema.org/schema/Brick#Occupancy_Sensor",'
                '"label":"occ_sensor","name":"Occupancy_Sensor","s223":{"aspects":[],'
                '"enumerationkind":"Binary-OccupiedUnoccupied","medium":null,'
                '"pattern":"EnumeratedObservableProperty on the occupancy Sensor via hasProperty",'
                '"property_class":"EnumeratedObservableProperty","quantitykind":null,"unit":null},'
                '"sourceUnit":"bool"}'
            ),
        )

    def test_transcribed_gate_verdict_and_reference_connectors(self):
        rows = index(frozen())
        root = "urn:open-control-library:bundle:ahu_0023."
        for name, description in [
            (
                "yDayOk",
                "True for the close tick of a sufficiently sampled previous day; otherwise there is no daily verdict.",
            ),
            (
                "yFault",
                "True on an evaluable close when the previous day's accepted SAT setpoints spanned at most 10/9 K.",
            ),
        ]:
            self.assertEqual(
                rows["AHU-0023", "out", root + name].records,
                (
                    ("OCE-Point", "1", "application/json", '{"name":"' + name + '"}'),
                    ("OCL-Output", "1", "text/plain", description),
                ),
            )
        routine = "G36-05-05-COOLING-AIRFLOW-SETPOINT"
        root = "urn:open-control-library:bundle:g36_05_05_cooling_airflow_setpoint."
        mode = rows[routine, "in", root + "group_mode"]
        self.assertEqual(mode.primitive, "Integer")
        self.assertEqual(
            mode.records,
            (("OCE-Point", "1", "application/json", '{"name":"group_mode"}'),),
        )
        flow = rows[routine, "out", root + "airflow_setpoint"]
        self.assertEqual(
            flow.records[0][3], '{"name":"airflow_setpoint","sourceUnit":"m3/s"}'
        )

    def test_no_fallback_to_transitive_global_or_ambiguous_points(self):
        point = {"name": "Reading", "label": "display"}
        local = {"imports": ["points/direct.points.json"], "points": []}
        direct = {"imports": ["points/other.points.json"], "points": []}
        dictionaries = {
            "points/local.points.json": local,
            "points/direct.points.json": direct,
            "points/other.points.json": {"points": [point]},
        }
        with self.assertRaisesRegex(ValueError, "0 definitions"):
            resolve(dictionaries, "local", "Reading")
        direct["points"] = [point]
        with self.assertRaisesRegex(ValueError, "0 definitions"):
            resolve(dictionaries, "local", "display")
        local["points"] = [point]
        with self.assertRaisesRegex(ValueError, "2 definitions"):
            resolve(dictionaries, "local", "Reading")

    def test_duplicate_card_fields_cannot_shadow_a_description(self):
        with self.assertRaisesRegex(ValueError, "duplicate key: description"):
            front_matter(
                "---\noutputs:\n  - description: first\n    description: second\n---\n"
            )

    def test_imported_status_cannot_be_upgraded_or_inherit_consumer_equipment(self):
        path = Path("faults/sys/SYS-0003")
        card = front_matter((ROOT / path / "card.md").read_text())
        card.update(points=["Occupancy_Sensor"], outputs=[])
        expected = [
            s
            for s in frozen()
            if s.bundle == "SYS-0003" and s.iri.endswith(".Occupancy_Sensor")
        ]
        zone = read(ROOT / "points/zone.points.json")
        own = read(ROOT / "points/sys.points.json")
        own["equipment_class"] = {"ontology": "brick", "name": "Air_Handling_Unit"}
        dictionaries = {"points/sys.points.json": own, "points/zone.points.json": zone}
        pins = {"brick": ("https://brickschema.org/schema/Brick#", "1.5.0")}
        compare(expected, source_rows(path, card, dictionaries, pins))
        sensor = next(p for p in zone["points"] if p["name"] == "Occupancy_Sensor")
        sensor["provisional"] = False
        with self.assertRaisesRegex(ValueError, "record 0 payload mismatch"):
            compare(expected, source_rows(path, card, dictionaries, pins))
        del sensor["provisional"]
        zone["equipment_class"] = own["equipment_class"]
        with self.assertRaisesRegex(ValueError, "record 0 payload mismatch"):
            compare(expected, source_rows(path, card, dictionaries, pins))

    def test_mode_codes_do_not_follow_a_permuted_enum(self):
        path = ROOT / "routines/g36/terminal-units/cooling-only/airflow-setpoint"
        card = front_matter((path / "card.md").read_text())
        interface = read(path / "interface.json")
        mode = next(c for c in interface["connectors"] if c["id"] == "group_mode")
        types = {t["id"]: t for t in interface["types"]}
        types["group_mode"]["members"].reverse()
        with self.assertRaisesRegex(ValueError, "local mode codes disagree"):
            interface_type(mode, types, card)
        types["group_mode"]["members"].reverse()
        card["integer_codes"]["group_mode"]["occupied"] = True
        with self.assertRaisesRegex(ValueError, "local mode codes disagree"):
            interface_type(mode, types, card)

    def test_unknown_interface_version_cannot_reuse_the_current_shape(self):
        source = ROOT / "routines/g36/zones/thermal/zone-state"
        card = front_matter((source / "card.md").read_text())
        interface = read(source / "interface.json")
        interface["schema"] = "cxf-library/routine-interface/v4"
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp)
            (scratch / "interface.json").write_text(json.dumps(interface))
            with self.assertRaisesRegex(
                ValueError, "unsupported routine interface schema"
            ):
                list(source_rows(scratch, card, {}, {}))

    def test_routine_units_must_agree_across_alias_text_and_cxf(self):
        source = ROOT / "routines/g36/zones/thermal/zone-state"
        card = front_matter((source / "card.md").read_text())
        interface = read(source / "interface.json")
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp)
            authored = scratch / "graph.oce"
            text = (source / "graph.oce").read_text()
            authored.write_text(text)
            (scratch / "graph.cxf.jsonld").write_bytes(
                (source / "graph.cxf.jsonld").read_bytes()
            )
            path = scratch / "interface.json"
            path.write_text(json.dumps(interface))
            baseline = list(source_rows(scratch, card, {}, {}))
            check_boundary(scratch, baseline)

            fraction = next(t for t in interface["types"] if t["id"] == "fraction")
            fraction["unit"] = "K"
            path.write_text(json.dumps(interface))
            changed = list(source_rows(scratch, card, {}, {}))
            with self.assertRaisesRegex(
                ValueError, r"heating_loop.*source unit differs"
            ):
                check_boundary(scratch, changed)

            path.write_bytes((source / "interface.json").read_bytes())
            authored.write_text(
                text.replace(
                    "cooling_loop : Real @unit 1", "cooling_loop : Real @unit K"
                )
            )
            with self.assertRaisesRegex(
                ValueError, r"cooling_loop.*primitive or unit differs"
            ):
                check_boundary(scratch, baseline)

    def test_declaration_checks_do_not_accept_matching_totals_alone(self):
        source = ROOT / "faults/ahu/AHU-0023"
        rows = [s for s in frozen() if s.bundle == "AHU-0023"]
        text = (source / "graph.oce").read_text()
        cxf = read(source / "graph.cxf.jsonld")
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp)
            authored = scratch / "graph.oce"
            emitted = scratch / "graph.cxf.jsonld"
            emitted.write_text(json.dumps(cxf))
            authored.write_text(text.replace("yDayOk : Boolean", "yDayOk : Real"))
            with self.assertRaisesRegex(ValueError, "primitive or unit differs"):
                check_boundary(scratch, rows)
            authored.write_text(text)
            root = next(n for n in cxf["@graph"] if n["@type"] == "S231:Block")
            root["S231:hasOutput"][0] = root["S231:hasOutput"][1]
            emitted.write_text(json.dumps(cxf))
            with self.assertRaisesRegex(ValueError, "out references differ"):
                check_boundary(scratch, rows)


class SemanticComparisonTests(unittest.TestCase):
    # Independent decoded observations, not mutations of the catalog or its writer.
    a: Record = ("OCE-Point", "1", "application/json", '{"name":"x"}')
    b: Record = ("Vendor", "1", "text/plain", "é\r\n")
    x = Subject("A", "in", "urn:example:a.x", "Boolean", "card.md#x", (a, b, a))
    y = Subject("A", "out", "urn:example:a.y", "Boolean", "card.md#y", (b, a, b))

    def test_subject_identity_and_coverage(self):
        x, y = self.x, self.y
        compare([x, y], [y, x])
        cases = [
            ("missing", [y], "missing=.*a.x"),
            ("extra", [x, y, replace(x, iri="urn:example:a.z")], "surplus=.*a.z"),
            ("duplicate", [x, y, x], "duplicate key"),
            ("bundle", [replace(x, bundle="B"), y], "surplus=.*'B'"),
            ("direction", [replace(x, direction="out"), y], "surplus=.*'out'.*a.x"),
            ("namespace", [replace(x, iri="urn:other:a.x"), y], "surplus=.*urn:other:"),
            ("root", [replace(x, iri="urn:example:b.x"), y], "surplus=.*b.x"),
            ("subject", [replace(x, iri="urn:example:a.z"), y], "surplus=.*a.z"),
            ("type", [replace(x, primitive="Integer"), y], "primitive mismatch"),
            ("source", [replace(x, source="other.md#x"), y], "source mismatch"),
            ("reassigned", [replace(x, records=y.records), y], "record 0 language"),
            (
                "swapped",
                [replace(x, records=y.records), replace(y, records=x.records)],
                "record 0 language",
            ),
        ]
        for name, observed, error in cases:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, error):
                compare([x, y], observed)
        with self.assertRaisesRegex(ValueError, "duplicate key"):
            compare([x, x], [x])

    def test_ordinal_multiplicity_headers_and_literal_payload_bytes(self):
        a, b = self.a, self.b
        cases: list[tuple[str, tuple[Record, ...], str]] = [
            ("empty", (), "record count 0"),
            ("lost repeat", (a, b), "record count 2"),
            ("extra repeat", (a, b, a, a), "record count 4"),
            ("moved repeat", (a, a, b), "record 1 language"),
            (
                "language",
                (a, ("Other", "1", "text/plain", "é\r\n"), a),
                "record 1 language",
            ),
            (
                "version",
                (a, ("Vendor", "2", "text/plain", "é\r\n"), a),
                "record 1 version",
            ),
            (
                "format",
                (a, ("Vendor", "1", "text/html", "é\r\n"), a),
                "record 1 format",
            ),
            ("payload", (a, b, (*a[:3], '{"name":"y"}')), "record 2 payload"),
            ("whitespace", (a, b, (*a[:3], '{"name": "x"}')), "record 2 payload"),
            ("line endings", (a, (*b[:3], "é\n"), a), "record 1 payload"),
            ("composition", (a, (*b[:3], "e\u0301\r\n"), a), "record 1 payload"),
        ]
        for name, observed, error in cases:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, error):
                compare([self.x], [replace(self.x, records=observed)])

"""Design §§3–4: class and qualifier refusal fixtures."""

import json
import unittest
from pathlib import Path

from rdflib import BNode, Graph, Literal, URIRef
from rdflib.namespace import OWL, RDF, RDFS

from tools.lint import ontology
from tools.lint.brick_inputs import validate_binding, validate_input

ROOT = Path(__file__).resolve().parents[3]
ERV = {"ontology": "oco", "name": "Energy_Recovery_Ventilation_Unit"}
OUTSIDE = {"ontology": "brick", "name": "Outside_Air_Temperature_Sensor"}
INLET = {
    "name": "Outside_Air_Temperature_Sensor__Energy_Recovery_Ventilation_Unit",
    "class": OUTSIDE,
    "component": {**ERV, "relation": "own equipment"},
    "equipment_class": ERV,
}
ZONE = {
    "name": OUTSIDE["name"],
    "class": OUTSIDE,
    "component": None,
    "equipment_class": None,
}
ROLE = {
    **ZONE,
    "name": "Sensor__primary",
    "class": {"ontology": "brick", "name": "Sensor"},
    "role": {"name": "primary", "binds": "Name the pair."},
}


class BrickInputFixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        errors = []
        graphs = ontology.load(ROOT, ontology.EXPECTED_PINS, errors)
        if not graphs:
            raise ValueError(errors)
        cls.graph = graphs[0]

    def test_space_excludes_components_and_roles(self):
        for entry in (INLET, ROLE):
            with (
                self.subTest(name=entry["name"]),
                self.assertRaisesRegex(ValueError, "incompatible component/role"),
            ):
                validate_binding(self.graph, "zone", {**entry, "belonging": "space"})

    def test_zone_requires_space(self):
        with self.assertRaisesRegex(ValueError, "incorrect belonging"):
            validate_binding(self.graph, "zone", {**ZONE, "belonging": None})

    def test_outside_temperature_is_not_automatically_site_wide(self):
        for family in ("chw", "rtu", "hp"):
            with (
                self.subTest(family=family),
                self.assertRaisesRegex(ValueError, "incorrect belonging"),
            ):
                validate_binding(self.graph, family, {**ZONE, "belonging": "site"})

    def test_legacy_role_string_is_refused(self):
        with self.assertRaisesRegex(ValueError, "role requires name"):
            validate_input(self.graph, "sys", {**ROLE, "role": "primary"}, None)

    def test_role_is_closed(self):
        role = {**ROLE["role"], "extra": True}
        with self.assertRaisesRegex(ValueError, "role requires name"):
            validate_input(self.graph, "sys", {**ROLE, "role": role}, None)

    def test_function_must_match_and_be_typed(self):
        oco = ontology.OCO
        name = "Max_Zone_Damper_Position"
        entry = {
            "name": name,
            "class": {"ontology": "oco", "name": name},
            "component": None,
            "belonging": None,
            "derivation": {
                "function": {"ontology": "oco", "name": "TopHalfAverage"},
                "inputs": [{"ontology": "brick", "name": "Damper_Position_Sensor"}],
                "computation": None,
            },
        }
        self.assertIn(
            (oco.TopHalfAverage, RDF.type, oco.DerivationFunction), self.graph
        )
        with (
            self.subTest("wrong function"),
            self.assertRaisesRegex(ValueError, "verified extension"),
        ):
            validate_binding(self.graph, "ahu", entry)

        entry["derivation"]["function"]["name"] = "MaximumValue"
        validate_binding(self.graph, "ahu", entry)
        untyped = Graph()
        for triple in self.graph:
            if triple != (oco.MaximumValue, RDF.type, oco.DerivationFunction):
                untyped.add(triple)
        with (
            self.subTest("missing type"),
            self.assertRaisesRegex(ValueError, "verified extension"),
        ):
            validate_binding(untyped, "ahu", entry)

    def test_hours_of_use_name_no_input_point(self):
        """The sys row has no input; the vav row of the same name keeps its schedule."""
        schedule = [{"ontology": "brick", "name": "Occupancy_Command"}]
        for family, inputs, refused in (
            ("sys", [], schedule),
            ("vav", schedule, []),
        ):
            path = ROOT / f"points/{family}.points.json"
            entry = next(
                p
                for p in json.loads(path.read_text(encoding="utf-8"))["points"]
                if p["name"] == "Occupied_Mode_Status"
            )
            with self.subTest(family=family):
                self.assertEqual(entry["derivation"]["inputs"], inputs)
                validate_binding(self.graph, family, entry)
                changed = {**entry["derivation"], "inputs": refused}
                with self.assertRaisesRegex(ValueError, "derivation inputs"):
                    validate_binding(
                        self.graph, family, {**entry, "derivation": changed}
                    )

    def test_class_and_qualified_form(self):
        validate_input(self.graph, "erv", INLET, 64)
        validate_input(self.graph, "zone", ZONE, 64)
        for change, reason in (
            ({"name": ZONE["name"] + "__"}, "invalid qualified"),
            ({"name": ZONE["name"] + "__a__b"}, "invalid qualified"),
            ({"name": "__Fan"}, "invalid qualified"),
            ({"name": "Sensor"}, "class does not match"),
            ({"class": None}, "expected brick or oco"),
            ({"class": {**OUTSIDE, "ontology": "other"}}, "expected brick or oco"),
            ({"name": ZONE["name"] + "__Fan"}, "requires a component"),
        ):
            with (
                self.subTest(change=change),
                self.assertRaisesRegex(ValueError, reason),
            ):
                validate_input(self.graph, "zone", {**ZONE, **change}, 64)
        for name, reason in (
            ("Missing_Sensor", "unknown"),
            ("Hot_Water_Supply_Flow_Sensor", "deprecated"),
            ("Discharge_Air_Temperature_Sensor", "aliased"),
            ("Fan", "not a brick:Point"),
        ):
            entry = {**ZONE, "name": name, "class": {**OUTSIDE, "name": name}}
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, reason):
                validate_input(self.graph, "zone", entry, 64)

    def test_required_name_and_known_family(self):
        for family, entry, reason in (
            ("zone", {k: v for k, v in ZONE.items() if k != "name"}, "missing name"),
            ("zone", {**ZONE, "name": ""}, "missing name"),
            ("unknown", ZONE, "missing family"),
        ):
            with (
                self.subTest(family=family, entry=entry),
                self.assertRaisesRegex(ValueError, reason),
            ):
                validate_input(self.graph, family, entry, 64)

    def test_component_spelling_and_retirement(self):
        # A declared lower-case equipment class isolates the capitalization check.
        graph = Graph()
        for term, parent in (
            (ontology.BRICK.Sensor, ontology.BRICK.Point),
            (ontology.BRICK.fan, ontology.BRICK.Equipment),
        ):
            graph.add((term, RDF.type, OWL.Class))
            graph.add((term, RDFS.subClassOf, parent))
        for source, name, reason in (
            (graph, "fan", "component does not match qualifier"),
            (self.graph, "Fresh_Air_Fan", "component: deprecated"),
            (self.graph, "AHU", "component: aliased"),
        ):
            entry = {
                **ZONE,
                "name": "Sensor__" + name,
                "class": ROLE["class"],
                "component": {"ontology": "brick", "name": name, "relation": "part"},
            }
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, reason):
                validate_input(source, "sys", entry, 64)

    def test_roles_and_components(self):
        validate_input(self.graph, "sys", ROLE, 64)
        with self.assertRaisesRegex(ValueError, "requires a component or role"):
            validate_input(
                self.graph, "sys", {k: v for k, v in ROLE.items() if k != "role"}, 64
            )
        fan = {"ontology": "brick", "name": "Supply_Fan", "relation": "part"}
        part = {**ZONE, "component": fan, "name": ZONE["name"] + "__Supply_Fan"}
        validate_input(self.graph, "sys", part, 64)
        signal = {"ontology": "oco", "name": "SoftwareSignal"}
        validate_input(
            self.graph, "sys", {**ZONE, "class": signal, "name": signal["name"]}, 64
        )
        for entry, reason in (
            ({**ROLE, "role": {"name": "subject", "binds": "Name the pair."}}, "role does not match"),
            ({**ROLE, "name": "Sensor", "role": ""}, "lower-case"),
            ({**ROLE, "name": "Sensor__Primary", "role": "Primary"}, "lower-case"),
            ({**ROLE, "component": fan}, "null component"),
            ({**part, "name": ZONE["name"] + "__Fan"}, "component does not match"),
            ({**part, "component": {**fan, "relation": "site"}}, "component relation"),
            (
                {
                    **part,
                    "component": {**signal, "relation": "part"},
                    "name": ZONE["name"] + "__SoftwareSignal",
                },
                "component: not a brick:Equipment",
            ),
        ):
            with self.subTest(entry=entry), self.assertRaisesRegex(ValueError, reason):
                validate_input(self.graph, "sys", entry, 64)
        with self.assertRaisesRegex(ValueError, "component relation"):
            validate_input(
                self.graph,
                "erv",
                {**INLET, "component": {**ERV, "relation": "part"}},
                64,
            )
        for field in ("component", "equipment_class"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                validate_input(
                    self.graph,
                    "zone",
                    {k: v for k, v in ZONE.items() if k != field},
                    64,
                )

    def test_family_anchor(self):
        for family, entry, anchor in (
            ("erv", INLET, None),
            ("erv", INLET, {"ontology": "brick", "name": "Fan"}),
            ("sys", ROLE, ERV),
            ("zone", ZONE, ERV),
        ):
            with (
                self.subTest(family=family, anchor=anchor),
                self.assertRaisesRegex(ValueError, "does not match family"),
            ):
                validate_input(
                    self.graph, family, {**entry, "equipment_class": anchor}, 64
                )

        # Correct family identity, but only Point ancestry. No component to mask the error.
        graph = Graph()
        anchor = ontology.OCO[ERV["name"]]
        graph.add((anchor, RDF.type, OWL.Class))
        graph.add((anchor, RDFS.subClassOf, ontology.BRICK.Point))
        entry = {**ZONE, "class": ERV, "name": ERV["name"], "equipment_class": ERV}
        with self.assertRaisesRegex(
            ValueError, "equipment_class: not a brick:Equipment"
        ):
            validate_input(graph, "erv", entry, 64)

    def test_direct_extension_parent_independent_of_point_ancestry(self):
        graph = Graph()
        child = ontology.OCO.Child
        graph.add((child, RDF.type, OWL.Class))
        entry = {**ZONE, "name": "Child", "class": {"ontology": "oco", "name": "Child"}}
        for parent in (ontology.BRICK.Sensor, ontology.OCO.SoftwareSignal):
            graph.add((parent, RDFS.subClassOf, ontology.BRICK.Point))
            graph.set((child, RDFS.subClassOf, parent))
            validate_input(graph, "zone", entry, 64)
        foreign = URIRef("urn:foreign:Parent")
        graph.add((foreign, RDFS.subClassOf, ontology.BRICK.Point))
        graph.set((child, RDFS.subClassOf, foreign))
        with self.assertRaisesRegex(ValueError, "missing direct"):
            validate_input(graph, "zone", entry, 64)

    def test_byte_boundaries(self):
        for limit in (64, 128):
            role = "a" * (limit - len("Sensor__"))
            for suffix in ("", "a", "é"):
                qualifier = role + suffix if suffix != "é" else role[:-1] + suffix
                entry = {**ROLE, "name": "Sensor__" + qualifier, "role": {"name": qualifier, "binds": "Name the pair."}}
                with self.subTest(limit=limit, suffix=suffix):
                    if suffix:
                        with self.assertRaisesRegex(
                            ValueError, f"exceeds {limit} bytes"
                        ):
                            validate_input(self.graph, "sys", entry, limit)
                    else:
                        validate_input(self.graph, "sys", entry, limit)

    def test_deprecation_shapes(self):
        term = ontology.BRICK.Sensor
        for predicate, value in (
            (OWL.deprecated, Literal(True)),
            (OWL.deprecated, Literal("true")),
            (ontology.QUDT.deprecated, Literal(True)),
            (ontology.QUDT.deprecated, Literal("true")),
            (ontology.BRICK.deprecation, BNode()),
            (ontology.BRICK.deprecatedInVersion, Literal("1.5")),
            (ontology.QUDT.deprecatedInVersion, Literal("3.3")),
        ):
            graph = Graph()
            graph.add((term, RDF.type, OWL.Class))
            graph.add((term, predicate, value))
            with self.subTest(predicate=predicate, value=value):
                self.assertEqual(
                    ontology.term_error(graph, term, OWL.Class), "deprecated"
                )
        for predicate in (OWL.deprecated, ontology.QUDT.deprecated):
            graph = Graph()
            graph.add((term, RDF.type, OWL.Class))
            graph.add((term, predicate, Literal(False)))
            self.assertIsNone(ontology.term_error(graph, term, OWL.Class))

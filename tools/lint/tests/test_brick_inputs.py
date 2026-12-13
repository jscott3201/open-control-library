"""Design §§3–4: exercise proposed fields on fixtures only, before the rename."""

import unittest
from pathlib import Path

from rdflib.namespace import OWL, RDF, RDFS

from tools.lint import ontology

ROOT = Path(__file__).resolve().parents[3]
ERV = {"ontology": "oco", "name": "Energy_Recovery_Ventilation_Unit"}
OUTSIDE = {"ontology": "brick", "name": "Outside_Air_Temperature_Sensor"}
INLET = {
    "name": "Outside_Air_Temperature_Sensor__Energy_Recovery_Ventilation_Unit",
    "class": OUTSIDE,
    "component": {**ERV, "relation": "own equipment"},
    "equipment_class": ERV,
}


def require_class(graph, record, parent, field):
    namespaces = {"brick": ontology.BRICK, "oco": ontology.OCO}
    if not isinstance(record, dict) or record.get("ontology") not in namespaces:
        raise ValueError(field)
    name = record.get("name")
    if not isinstance(name, str) or "__" in name:
        raise ValueError(field)
    term = namespaces[record["ontology"]][name]
    if (
        term,
        RDF.type,
        OWL.Class,
    ) not in graph or parent not in graph.transitive_objects(term, RDFS.subClassOf):
        raise ValueError(field)
    return name


def check_erv(graph, entry, limit=64):
    """The ERV fixture has one allowed family anchor and no role qualifier."""
    if len(entry["name"].encode()) > limit:
        raise ValueError("length")
    name, _, qualifier = entry["name"].partition("__")
    if require_class(graph, entry["class"], ontology.BRICK.Point, "class") != name:
        raise ValueError("class")
    equipment = entry["equipment_class"]
    require_class(graph, equipment, ontology.BRICK.Equipment, "equipment_class")
    if equipment != ERV:
        raise ValueError("equipment_class")
    component = entry["component"]
    if component is None:
        if qualifier:
            raise ValueError("component")
        return
    if (
        require_class(graph, component, ontology.BRICK.Equipment, "component")
        != qualifier
    ):
        raise ValueError("component")
    if component.get("relation") not in ("part", "own equipment", "serving equipment"):
        raise ValueError("component relation")
    if qualifier == ERV["name"] and component["relation"] != "own equipment":
        raise ValueError("component relation")


class BrickInputFixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        errors = []
        graphs = ontology.load(ROOT, ontology.EXPECTED_PINS, errors)
        if not graphs:
            raise ValueError(errors)
        cls.graph = graphs[0]

    def test_class_and_component_must_match_the_qualified_name(self):
        check_erv(self.graph, INLET)
        for field, value in (
            ("class", None),
            ("class", {**OUTSIDE, "name": "Temperature_Sensor"}),
            ("class", {**OUTSIDE, "ontology": "oco"}),
            ("component", None),
            ("component", {"ontology": "brick", "name": "Fan", "relation": "part"}),
            ("component", {**ERV, "relation": "site"}),
            ("component", {**ERV, "relation": "part"}),
            ("equipment_class", None),
            ("equipment_class", {"ontology": "brick", "name": "Fan"}),
        ):
            with (
                self.subTest(field=field, value=value),
                self.assertRaisesRegex(ValueError, field),
            ):
                check_erv(self.graph, {**INLET, field: value})

    def test_extension_point_and_equipment_ancestry_are_not_interchangeable(self):
        signal = {"ontology": "oco", "name": "Max_Zone_Damper_Position"}
        entry = {**INLET, "class": signal, "name": signal["name"], "component": None}
        check_erv(self.graph, entry)
        with self.assertRaisesRegex(ValueError, "class"):
            check_erv(self.graph, {**entry, "class": ERV, "name": ERV["name"]})
        with self.assertRaisesRegex(ValueError, "component"):
            check_erv(
                self.graph,
                {
                    **INLET,
                    "component": {**signal, "relation": "part"},
                    "name": OUTSIDE["name"] + "__" + signal["name"],
                },
            )

    def test_qualified_byte_limit_now_and_after_engine_1008(self):
        self.assertEqual(len(INLET["name"].encode()), 64)
        check_erv(self.graph, INLET)
        for limit in (64, 128):
            with self.subTest(limit=limit):
                # A boundary-length invalid class passes length and fails class lookup.
                with self.assertRaisesRegex(ValueError, "class"):
                    check_erv(self.graph, {**INLET, "name": "A" * limit}, limit)
                with self.assertRaisesRegex(ValueError, "length"):
                    check_erv(
                        self.graph, {**INLET, "name": "A" * (limit - 1) + "é"}, limit
                    )

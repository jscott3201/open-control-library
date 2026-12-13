"""Slice 3 dictionary checks. Only fixtures call these until the input rename."""

import re

from rdflib import URIRef
from rdflib.namespace import OWL, RDFS

from tools.lint.ontology import BRICK, OCO, term_error

NAMESPACES = {"brick": BRICK, "oco": OCO}
ANCHORS = {
    "ahu": BRICK.Air_Handling_Unit,
    "chw": BRICK.Chiller,
    "erv": OCO.Energy_Recovery_Ventilation_Unit,
    "fcu": BRICK.Fan_Coil_Unit,
    "fpb": BRICK.Terminal_Unit,
    "hp": BRICK.HVAC_Equipment,
    "hw": BRICK.Boiler,
    "hx": BRICK.Heat_Exchanger,
    "pmp": BRICK.Pump,
    "rtu": BRICK.Rooftop_Unit,
    "sys": None,
    "tower": BRICK.Cooling_Tower,
    "vav": BRICK.Variable_Air_Volume_Box,
    "vfd": BRICK.Variable_Frequency_Drive,
    "zone": None,
}
RELATIONS = {
    ("erv", OCO.Energy_Recovery_Ventilation_Unit): "own equipment",
    ("hw", BRICK.Hot_Water_Pump): "serving equipment",
    ("vav", BRICK.Variable_Air_Volume_Box): "own equipment",
    ("vav", BRICK.Air_Handling_Unit): "serving equipment",
    ("sys", BRICK.Exhaust_Fan): "own equipment",
    ("sys", BRICK.Lighting_Equipment): "own equipment",
}


def require_class(graph, record, parent, field):
    if not isinstance(record, dict) or record.get("ontology") not in ("brick", "oco"):
        raise ValueError(f"{field}: expected brick or oco")
    namespace = NAMESPACES[record["ontology"]]
    name = record.get("name")
    if not isinstance(name, str) or not name or "__" in name:
        raise ValueError(f"{field}: invalid class name")
    term = namespace[name]
    reason = term_error(graph, term, OWL.Class, parent)
    if reason:
        raise ValueError(f"{field}: {reason} {name}")
    if namespace == OCO and not any(
        isinstance(base, URIRef) and str(base).startswith((str(BRICK), str(OCO)))
        for base in graph.objects(term, RDFS.subClassOf)
    ):
        raise ValueError(f"{field}: missing direct Brick or oco parent")
    return term


def check_length(name, limit):
    if len(name.encode("utf-8")) > limit:
        raise ValueError(f"name exceeds {limit} bytes")


def validate_input(graph, family, entry, limit):
    name = entry.get("name")
    if not isinstance(name, str) or not name:
        raise ValueError("missing name")
    check_length(name, limit)
    base, separator, qualifier = name.partition("__")
    if not base or (separator and not qualifier) or "__" in qualifier:
        raise ValueError("invalid qualified name")
    point = entry.get("class")
    require_class(graph, point, BRICK.Point, "class")
    if point["name"] != base:
        raise ValueError("class does not match name")

    if family not in ANCHORS or "equipment_class" not in entry:
        raise ValueError("missing family or equipment_class")
    anchor = entry["equipment_class"]
    if anchor is not None:
        anchor = require_class(graph, anchor, BRICK.Equipment, "equipment_class")
    if anchor != ANCHORS[family]:
        raise ValueError("equipment_class does not match family")

    if "component" not in entry:
        raise ValueError("missing component")
    component = entry["component"]
    if "role" in entry:
        if component is not None or not re.fullmatch(
            r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*", qualifier
        ):
            raise ValueError("role requires a lower-case qualifier and null component")
        if entry["role"] != qualifier:
            raise ValueError("role does not match qualifier")
    elif component is None:
        if qualifier:
            raise ValueError("qualifier requires a component or role")
    else:
        term = require_class(graph, component, BRICK.Equipment, "component")
        if component["name"] != qualifier or not qualifier[0].isupper():
            raise ValueError("component does not match qualifier")
        if component.get("relation") != RELATIONS.get((family, term), "part"):
            raise ValueError("incorrect component relation")

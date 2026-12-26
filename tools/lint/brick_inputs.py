"""Validate canonical inputs against the closed Brick and extension graphs."""

import re

from rdflib import URIRef
from rdflib.namespace import OWL, RDF, RDFS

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
    fields = {"ontology", "name"}
    if field == "component":
        fields.add("relation")
    if set(record) != fields:
        raise ValueError(f"{field}: unexpected class reference fields")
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
    if limit is not None:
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
        role = entry["role"]
        if (
            not isinstance(role, dict)
            or set(role) != {"name", "binds"}
            or not prose(role["binds"])
        ):
            raise ValueError("role requires name and nonempty binds")
        if role["name"] != qualifier:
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


def prose(value):
    return isinstance(value, str) and bool(value.strip())


SITE = {
    (f, "Outside_Air_Temperature_Sensor")
    for f in ["ahu", "erv", "hw", "sys", "tower", "vav"]
}
SITE.add(("tower", "Outside_Air_Wet_Bulb_Temperature_Sensor"))
NO_INPUTS = {
    ("ahu", "SoftwareSignal__local_day"),
    ("fcu", "Operating_Mode_Status"),
    # The site enters these hours. An input point here would name the schedule that
    # drives the equipment, and a wrong schedule would then hide itself (#364).
    ("sys", "Occupied_Mode_Status"),
}
HOST = NO_INPUTS | {
    ("ahu", "SoftwareSignal__sample_ok"),
    ("sys", "Sensor__virtual"),
    ("vav", "Occupied_Mode_Status"),
    ("tower", "Outside_Air_Wet_Bulb_Temperature_Sensor"),
    *((f, "Thermal_Power_Sensor") for f in ("hp", "hw", "hx")),
}


def validate_binding(graph, family, entry):
    key = family, entry["name"]
    expected = "space" if family == "zone" else "site" if key in SITE else None
    if entry.get("belonging") != expected or (
        expected and (entry["component"] is not None or "role" in entry)
    ):
        raise ValueError("incorrect belonging or incompatible component/role")
    ref = entry["class"]
    term = NAMESPACES[ref["ontology"]][ref["name"]]
    functions = set(graph.objects(term, OCO.derivationFunction))
    if not functions and key not in HOST:
        if "derivation" in entry:
            raise ValueError("unexpected derivation")
        return
    d = entry.get("derivation")
    if not isinstance(d, dict) or set(d) != {"function", "inputs", "computation"}:
        raise ValueError("derivation requires function, inputs and computation")
    if not isinstance(d["inputs"], list):
        raise ValueError("derivation inputs must be an array")  # noqa: TRY004 -- dictionary refusal
    inputs = {require_class(graph, v, BRICK.Point, "input") for v in d["inputs"]}
    if len(inputs) != len(d["inputs"]) or (not inputs) != (key in NO_INPUTS):
        raise ValueError("incorrect empty or duplicate derivation inputs")
    if functions:
        fn = d["function"]
        if (
            not isinstance(fn, dict)
            or set(fn) != {"ontology", "name"}
            or fn["ontology"] != "oco"
            or not prose(fn["name"])
            or functions != {OCO[fn["name"]]}
            or (OCO[fn["name"]], RDF.type, OCO.DerivationFunction) not in graph
            or inputs != set(graph.objects(term, OCO.inputClass))
            or d["computation"] is not None
        ):
            raise ValueError("derivation differs from verified extension")
    elif d["function"] is not None or not prose(d["computation"]):
        raise ValueError("host derivation requires null function and computation prose")

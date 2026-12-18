"""Expand only the synthetic requests. No dependency on private answers."""

import re

from tools.lint.tests.binding_index import INDEX_SHA256
from tools.lint.tests.binding_literals import (
    BASE,
    BRICK,
    FIELDS,
    MODE,
    REPINS,
    ROOT,
    SCALES,
    SITE,
    TERMS,
    TYPE,
    digest,
    iri,
    read_json,
    root,
    rows,
    unique,
)

REQUESTS = unique((b, tokens) for b, *tokens in rows("requests.txt"))
PATHS = unique((b["id"], b["path"]) for b in read_json("registry.json")["bundles"])
QUANTITIES = {
    "-": None,
    "P": "Pressure",
    "D": "dimensionless",
    "T": "ThermodynamicTemperature",
    "W": "Power",
    "K": "TemperatureDifference",
    "V": "VolumeFlowRate",
}
ARRAYS = "scope uses domains constraints pairings service populations feedback methods derivations"
SCOPES = {
    "A": "unit",
    "L": "loop",
    "O": "site",
    "Z": "space",
    "X": "device",
    "Q": "device",
    "Y": "device",
}
# Context, anchor, served, point owner. A dash is a literal null scope.
LOCATIONS = {
    "a": "AA-a",
    "o": "AO-o",
    "l": "AL-l",
    "x": "AX-x",
    "w": "ALLw",
    "j": "AAAj",
    "z": "-Z-z",
    "d": "-X-x",
    "t": "-O-o",
    "m": "-L-l",
    "n": "-Z-z",
    "q": "-QZq",
    "y": "-YZy",
    "u": "-AZu",
    "p": "-A-p",
    **{part: "AA-" + part for part in "fhcbkreiv"},
}
PARTS = {
    "h": "Heating_Valve",
    "c": "Cooling_Valve",
    "b": "Outside_Damper",
    "k": "Compressor",
    "r": "Reheat_Valve",
    "i": "Isolation_Valve",
    "v": "Damper",
    "p": "Reheat_Valve",
    "u": "Supply_Fan",
}
FANS = {
    "AHU": "Supply_Fan",
    "RTU": "Supply_Fan",
    "TOWER": "Cooling_Tower_Fan",
    "FPB": "Fan",
    "FCU": "Fan",
}
DEVICES = {
    "ERV": "o:Energy_Recovery_Device",
    "HP": "o:Auxiliary_Heater",
    "TOWER": "Collection_Basin_Water_Heater",
    "RTU": "o:Rooftop_Unit_Heater",
}


def source(bundle, code):
    directory = PATHS[bundle]
    path = {
        "g": directory + "/graph.cxf.jsonld",
        "c": directory + "/card.md",
        "i": directory + "/interface.json",
        "z": "points/zone.points.json",
        "d": f"points/{bundle.split('-')[0].lower()}.points.json",
    }[code]
    codes, repinned = REPINS.get(bundle, ("", BASE))
    commit = repinned if code in codes else BASE
    return [code, commit, path, digest((ROOT / path).read_bytes())]


def domain(scale):
    if scale == "bool":
        return {"kind": "Boolean"}
    if scale in ("int", "count"):
        return {"kind": "Integer", "min": "0", "max": "2147483647"}
    return {"kind": "Real", "min": None, "max": None}


def required(term):
    if term.family == "interface":
        return ["class", "sourceUnit"] if SCALES[term.scale][0] else ["class"]
    present = (
        True,
        term.equipment != "-",
        term.selector != "-",
        True,
        SCALES[term.scale][1] is not None,
        term.method != "-",
    )
    return [field for field, yes in zip(FIELDS, present, strict=True) if yes]


def unpack(token):
    if ":" in token:
        key, point, location, quantities = token.split(":")
        return key, point, location, *quantities.split("/")
    match = re.fullmatch(r"(\d+)([a-z])([A-Za-z]?)!?", token)
    if not match:
        raise ValueError(token)
    key, location, quantity = match.groups()
    return (
        key,
        key,
        location,
        quantity if quantity.isupper() else "-",
        quantity.upper() or "-",
    )


def site(bundle, term, location, point, host, triples):
    context, anchor, served, owner = LOCATIONS[location]
    family = bundle.split("-")[0]
    for scope in (context, anchor, served):
        if scope != "-":
            row = [scope, SCOPES[scope], SITE + scope.lower()]
            if row not in host["scope"]:
                host["scope"].append(row)

    def typed(node, name):
        triples["t" + node] = [SITE + node, TYPE, iri(name)]

    if context == "A":
        typed("a", term.equipment)
    if location in PARTS or location in ("f", "e"):
        parts = {**PARTS, "f": FANS.get(family), "e": DEVICES.get(family)}
        typed(owner, parts[location])
        triples["a" + owner] = [SITE + "a", BRICK + "hasPart", SITE + owner]
    if location in ("q", "y", "w", "j", "u"):
        server = "a" if location == "u" else owner
        typed(
            server,
            {
                "q": "Lighting_Equipment",
                "y": "Exhaust_Fan",
                "w": "Hot_Water_Pump",
                "j": "Air_Handling_Unit",
                "u": "Air_Handling_Unit",
            }[location],
        )
        host["service"].append(["serv" + server, SITE + server, served, True])
    typed(point, term.word)
    ownership = "supply" if owner == "u" else owner
    triples[ownership + point] = [SITE + owner, BRICK + "hasPoint", SITE + point]
    return [None if s == "-" else s for s in (context, anchor, served)]


def request(bundle) -> dict:
    host = {name: [] for name in ARRAYS.split()}
    triples, proposals, sources = {}, [], {"g", "c"}
    for token in REQUESTS[bundle]:
        if token.startswith(("role:", "pair:")):
            relation, scope, keys = token.split(":")
            inputs = [TERMS[k].subject(bundle) for k in keys.split(",")]
            host["constraints"].append(["r", relation, scope, inputs, ["c", "d"]])
            host["pairings"].append(
                ["yes1", "r", [SITE + k for k in keys.split(",")], True]
            )
            continue
        if token.isalpha():
            term = TERMS[token]
            q = {
                "fraction": "dimensionless",
                "flow": "VolumeFlowRate",
                "temperature": "ThermodynamicTemperature",
            }.get(term.scale)
            eng = [q, SCALES[term.scale][0], None, MODE if token == "mode" else None]
            refs = ["i"] if q else []
            host["uses"].append(
                [
                    "u" + token,
                    term.subject(bundle),
                    None,
                    None,
                    None,
                    required(term),
                    eng,
                    ["c", "g", "i"],
                    refs,
                    refs,
                ]
            )
            sources.add("i")
            continue
        key, point, location, q, delivery = unpack(token)
        term = TERMS[key]
        path = term.subject(bundle)
        if token.endswith("!"):
            proposals.append([path, [SITE + point]])
        scopes = site(bundle, term, location, point, host, triples)
        sources.add(term.source)
        refs = [term.source]
        scale, unit = SCALES[term.scale]
        host["uses"].append(
            [
                "u" + point,
                path,
                *scopes,
                required(term),
                [QUANTITIES[q], scale, unit, None],
                sorted(["c", "g", term.source]),
                refs if q != "-" else [],
                refs,
            ]
        )
        host["domains"].append(
            [
                "d" + point,
                SITE + point,
                domain(term.scale),
                [QUANTITIES[delivery], scale, unit, None],
            ]
        )
    return {
        "schema": "oce/bind/v1",
        "scenario": "base",
        "bundle": bundle,
        "root": root(bundle),
        "cxf_sha256": source(bundle, "g")[3],
        "index_sha256": INDEX_SHA256,
        "sources": [source(bundle, s) for s in sorted(sources)],
        "triples": [[key, *value] for key, value in triples.items()],
        "host": host,
        "proposals": proposals,
    }

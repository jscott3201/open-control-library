"""Private synthetic control answers. No site, declaration or annotation reader."""

import re

from tools.lint.tests.binding_literals import (
    FIELDS,
    SITE,
    UNIT,
    iri,
    root,
    rows,
    unique,
)
from tools.lint.tests.binding_private import claim, claims

PRIVATE = unique((case, values) for case, *values in rows("private/synthetic.txt"))
WITNESSES = {
    "fan": "A tn tf nf fs ts ds us",
    "emptyFan": "A tn us",
    "noSelector": "A tn tf fs ts ds us",
    "temp": "A tn nt tt dt ut",
    "direct": "A tn nx tx dx ux",
    "pair": "A tn nx ny tx ty dx dy ux uy r yes1",
    "blocked": "A tn nx ny tx ty dx dy ux uy r",
    "distinct": "A tn nx ny tx ty dx dy ux uy r",
    "reused": "A tn nx tx dx ux uy r",
    "empty": "A tn ny ty dy ux uy r",
    "actuator": "A X tn xDevicex xDevicey tx ty dx dy ux uy r yes1",
    "actuatorMissing": "A X tn xDevicex xDevicey tx ty dx dy ux uy r",
    "process": "A L tn lx ly tx ty dx dy ux uy r yes1",
    "processMissing": "A L tn lx ly tx ty dx dy ux uy r",
    "space": "A E Z tf nf te exx fy roomz tx ty tz dx dy dz ux uy uz r yes1 serva serve",
    "denied": "A E Z tf nf te exx fy roomz tx ty tz dx dy dz ux uy uz r serva serve",
    "unknown": "A E Z tf nf te exx fy roomz tx ty tz dx dy dz ux uy uz r yes1 serve",
    "joint": (
        "A tn ux uy uz nx ny nz nx2 ny2 nz2 tx ty tz tx2 ty2 tz2 dx dy dz dx2 dy2 dz2 "
        "xy yz zx xy0 xy1 xy2 xy3 yz0 yz1 yz2 yz3 zx0 zx1 zx2 zx3"
    ),
    "damper": "A tn ux tx dx method recipe pop tp tq ap bq",
    "commands": "L ux tx dx method recipe pop tp tq ap bq",
    "mixed": "A L tn ux tx dx method recipe pop tp tq ap bq fb",
    "detached": "A L tn ux tx dx method recipe tp tq ap bq",
    "noRecipe": "A L tn ux tx dx method",
    "noMethod": "A L tn ux tx dx",
    "lookup": "A tn ux tx dx method recipe tp np",
    "proxy": "A tn ux tx dx method recipe tq nq",
    "daily": "A tn ux tx dx uy ty dy mcalendar mgate calendar gate tp np tq nq r yes1",
}
AHU = iri("Air_Handling_Unit")
OWN = {"kind": "component", "component": AHU, "relation": "own equipment"}
CUSTOM = {
    "temp": [iri("Supply_Air_Temperature_Sensor"), AHU, None, "K", UNIT + "K", None],
    "difference": [
        iri("Water_Differential_Temperature_Sensor"),
        AHU,
        None,
        "K",
        UNIT + "K",
        None,
    ],
    "ratio": [iri("Position_Command"), AHU, None, "%", UNIT + "PERCENT", None],
    "native": [iri("Operating_Mode_Status"), AHU, None, None, None, None],
    "mode": [iri("Operating_Mode_Status"), AHU, None, None, None, None],
    "first": [iri("Supply_Air_Temperature_Sensor"), AHU, OWN, "K", UNIT + "K", None],
    "missing": [iri("Supply_Air_Temperature_Sensor"), AHU, None, "K", UNIT + "K", None],
    "second": [iri("Return_Air_Temperature_Sensor"), AHU, None, "K", UNIT + "K", None],
    "schedule": [iri("Occupied_Mode_Status"), None, None, "bool", None, None],
    "opaque": [None] * 6,
}


def control_claims(key):
    if key in CUSTOM:
        return [
            claim(field, "C", value)
            for field, value in zip(FIELDS, CUSTOM[key], strict=True)
        ]
    if key.isdecimal():
        return claims(key, "C")
    if key == "tentative":
        fan = claims("9", "T")
        for field in fan:
            if field[3]:
                field[3].append([1, 1, None, field[3][0][3]])
        return fan
    fan = claims("9", "C")
    if key == "selector":
        fan[2] = ["selector", None, None, []]
        return fan
    if key not in ("dissent", "conflict"):
        raise ValueError(key)
    for field in fan:
        if field[3]:
            field[2] = 1
            field[3][0][1] = 1
    fan[0][3].append(
        [1, 2, key == "dissent", {"kind": "text", "value": iri("Start_Stop_Command")}]
    )
    if key == "conflict":
        fan[0][1:3] = [None, None]
    return fan


def witnesses(token):
    name, *changes = re.split(r"(?=[+-])", token)
    values = WITNESSES[name].split()
    for change in changes:
        if change.startswith("+"):
            values.append(change[1:])
        else:
            values.remove(change[1:])
    return sorted(values)


def control_row(prefix, token, proof):
    x, key, outcome, reasons, *override = token.split(":")
    point = SITE + (override[0] if override else x)
    decision = {
        "P": "determinate",
        "D": "determinate",
        "R": "incompatible",
        "J": "incompatible",
        "I": "insufficient",
        "E": "insufficient",
        "L": "insufficient",
    }[outcome[0]]
    hits = [point, point + "2"] if outcome == "J" else [point]
    selected = None
    if outcome == "P":
        selected = {"point": point}
    if outcome.startswith("D"):
        selected = {"derivation": outcome[1:]}
    reason_pairs = []
    for code in reasons.split(","):
        if code.endswith("@") or code == "unique":
            reason_pairs.extend([[code.rstrip("@"), hit] for hit in hits])
        elif code != "-":
            reason_pairs.append([code, None])
    return {
        "input": prefix + "." + x,
        "claims": control_claims(key),
        "facts": witnesses(proof),
        "sources": ["fixture", "g"],
        "candidates": [] if outcome in ("E", "L") else hits,
        "leads": hits if outcome == "L" else [],
        "decision": decision,
        "selected": selected,
        "reasons": reason_pairs,
    }


def synthetic_result(case):
    model, eligible, proof, *tokens = PRIVATE[case]
    bundle = "SYN-" + model.upper()
    return {
        "scenario": case,
        "bundle": bundle,
        "direction": "in",
        "root": root(bundle),
        "eligible": {"yes": True, "no": False}[eligible],
        "rows": [control_row(root(bundle), token, proof) for token in tokens],
    }

"""Private answers for the `provided` controls. Reads no request, subject or annotation."""

from tools.lint.tests.binding_literals import (
    BRICK,
    DATA,
    FIELDS,
    OCO,
    SITE,
    UNIT,
    digest,
    encoded,
    root,
    rows,
    unique,
)
from tools.lint.tests.binding_private import claim, claims

PRIVATE = unique((case, values) for case, *values in rows("private/provided.txt"))
DECISIONS = [case for case, (kind, *_) in PRIVATE.items() if kind != "refused"]
REFUSALS = {
    case: detail for case, (kind, detail, *_) in PRIVATE.items() if kind == "refused"
}
PROSE = unique(
    line.split(" ", 1)
    for line in (DATA / "private/provided-prose.txt")
    .read_text(encoding="utf8")
    .splitlines()
)
# Each answer with the digest of its request, so it moves with the requests too.
ANSWERS_SHA256 = "5f4fb6aabb8aa541f5887559156fa1c8759e6845cf951d814fe4d571ee525ca0"
# The answers alone. Frozen: a person enters it under the fixture README's "Re-freezes". No command
# writes it.
RESULTS_SHA256 = "a363d90c4b4e9ddec0413b7ab5f8e93be4b0544c7393c0d4bfb5a2c03b619421"
SOFTWARE = OCO + "SoftwareSignal"
OCCUPIED = BRICK + "Occupied_Mode_Status"


def computation(handle, *inputs):
    return {
        "kind": "computation",
        "computation": PROSE[handle],
        "inputs": [BRICK + word for word in inputs],
    }


EXPECTED_MODE = {
    "kind": "function",
    "function": OCO + "ExpectedOperatingMode",
    "inputs": [BRICK + "Occupancy_Command", BRICK + "Outside_Air_Temperature_Sensor"],
}
# Class, scale, QUDT unit and derivation. `LOCATED` has the claims that also name equipment or a
# selector, with the two phrasebook entries: 9 is the fan proof and 19 is `local_day`.
CLAIMS = {
    "continuity": [SOFTWARE, "bool", None, computation("continuity")],
    "occupied": [OCCUPIED, "bool", None, computation("occupied")],
    "mode": [SOFTWARE, "1", UNIT + "UNITLESS", EXPECTED_MODE],
    "gate": [
        SOFTWARE,
        "bool",
        None,
        computation("gate", "Fan_On_Off_Status", "Speed_Sensor"),
    ],
    "underived": [SOFTWARE, "bool", None, None],
    "share": [SOFTWARE, "1", UNIT + "UNITLESS", computation("share")],
    "opaque": [None, None, None, None],
    "measured": [
        BRICK + "Damper_Position_Sensor",
        "1",
        UNIT + "UNITLESS",
        computation("share"),
    ],
    "point": [BRICK + "Point", "bool", None, computation("continuity")],
    "derived": [OCO + "DerivedSignal", "bool", None, computation("continuity")],
    "zone-fraction": [
        OCO + "Satisfied_Zone_Fraction",
        "1",
        UNIT + "UNITLESS",
        computation("share"),
    ],
}
LOCATED = {
    "equipment": [BRICK + "Air_Handling_Unit", {"kind": "scope", "value": "site"}],
    **dict.fromkeys(
        ("tentative-role", "unflagged-role"),
        [
            None,
            {
                "kind": "component",
                "component": BRICK + "Supply_Fan",
                "relation": "part",
            },
        ],
    ),
}
# Keys whose claims are those of the continuity flag, but for a flag, a place or a second record.
SAME_FLAG = (
    "provisional",
    "unflagged",
    "conflict",
    "dissent",
    "equipment",
    "tentative-role",
    "unflagged-role",
)


def provided_claims(key):
    if key.isdecimal():
        return claims(key, "C")
    flag = {"provisional": "T", "unflagged": "U"}.get(key, "C")
    cls, scale, unit, method = CLAIMS["continuity" if key in SAME_FLAG else key]
    equipment, selector = LOCATED.get(key, [None, None])
    values = [cls, equipment, selector, scale, unit, method]
    result = [claim(f, flag, v) for f, v in zip(FIELDS, values, strict=True)]
    if key in ("conflict", "dissent"):
        flag = key == "dissent"
        result[0][3].append([1, 1, flag, {"kind": "text", "value": OCCUPIED}])
        if key == "conflict":
            result[0][1:3] = [None, None]
    if key in ("tentative-role", "unflagged-role"):
        flag = True if key == "tentative-role" else None
        role = {"kind": "role", "name": "sample_gate", "binds": PROSE["pairing"]}
        result[2][3].append([1, 1, flag, role])
    return result


def provided_row(token):
    name, key, candidates, decision, selected, reasons, facts = token.split(":")
    choice = None
    if selected != "-":
        kind, _, value = selected.partition("=")
        choice = {kind: SITE + value if kind == "point" else value}
    pairs = [reason.partition("@") for reason in reasons.split(",")]
    return {
        "input": root("SYN-PROVIDED") + "." + name,
        "claims": provided_claims(key),
        "candidates": [] if candidates == "-" else [SITE + candidates],
        "leads": [],
        "decision": decision,
        "selected": choice,
        "reasons": [[code, SITE + hit if hit else None] for code, _, hit in pairs],
        "facts": facts.split(","),
        "sources": ["fixture", "g"],
    }


def provided_result(case):
    eligible, *tokens = PRIVATE[case]
    return {
        "scenario": case,
        "bundle": "SYN-PROVIDED",
        "root": root("SYN-PROVIDED"),
        "direction": "in",
        "rows": [provided_row(token) for token in tokens],
        "eligible": {"yes": True, "no": False}[eligible],
    }


def envelopes(requests):
    """Bind each answer to its exact request. A refusal has its detail, not a result."""
    return {
        case: {"request_sha256": digest(raw), "refused": REFUSALS[case]}
        if case in REFUSALS
        else {
            "schema": "ocl/binding-answers/v1",
            "request_sha256": digest(raw),
            "result": provided_result(case),
        }
        for case, raw in requests.items()
    }


def frozen_provided_answers(requests):
    """Return the envelopes of the frozen requests, under their own lock."""
    if requests.keys() != PRIVATE.keys():
        raise ValueError("provided answer keys differ")
    bodies = {case: provided_result(case) for case in DECISIONS} | REFUSALS
    if digest(encoded(bodies)) != RESULTS_SHA256:
        raise ValueError("provided result digest mismatch")
    answers = envelopes(requests)
    if digest(b"".join(encoded(answers[k]) for k in sorted(answers))) != ANSWERS_SHA256:
        raise ValueError(
            "provided answer digest mismatch; run python3 tools/update_digests.py --write"
        )
    return answers

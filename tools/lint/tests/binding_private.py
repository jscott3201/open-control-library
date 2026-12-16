"""Private literal answer book. Does not read requests, site facts or source files."""

import re

from tools.lint.tests.binding_literals import (
    DATA,
    FIELDS,
    OCO,
    SCALES,
    SITE,
    TERMS,
    iri,
    root,
    rows,
    unique,
)

ANSWERS = unique((b, tokens) for b, *tokens in rows("private/answers.txt"))
METHODS = unique((k, args) for k, *args in rows("private/methods.txt"))
PROSE = unique(
    (key, text)
    for line in (DATA / "private/prose.txt").read_text(encoding="utf8").splitlines()
    for names, text in [line.split(" ", 1)]
    for key in names.split(",")
)


def selector(key, token):
    if token == "-":
        return None
    if token in ("site", "space"):
        return {"kind": "scope", "value": token}
    if token.startswith(":"):
        return {"kind": "role", "name": token[1:], "binds": PROSE[key]}
    return {
        "kind": "component",
        "component": iri(token[1:]),
        "relation": {"+": "part", "=": "own equipment", ">": "serving equipment"}[
            token[0]
        ],
    }


def derivation(method):
    if method == "-":
        return None
    name, *words = METHODS[method]
    inputs = [iri(word) for word in words]
    if name == "-":
        return {"kind": "computation", "computation": PROSE[method], "inputs": inputs}
    return {"kind": "function", "function": OCO + name, "inputs": inputs}


def claim(field, origin, value):
    if value is None:
        return [field, None, None, []]
    if isinstance(value, str):
        value = {"kind": "text", "value": value}
    flag = {"C": False, "T": True, "U": None}[origin]
    effective = 0 if origin == "C" else None
    return [field, effective, effective, [[0, 0, flag, value]]]


def claims(key, origin):
    term = TERMS[key]
    scale, unit = SCALES[term.scale]
    values = [
        None if term.family == "interface" else iri(term.word),
        None if term.equipment == "-" else iri(term.equipment),
        selector(key, term.selector),
        scale,
        unit,
        derivation(term.method),
    ]
    return [
        claim(field, origin, value) for field, value in zip(FIELDS, values, strict=True)
    ]


# Explicit witness abbreviations. @ substitutes just the literal hit's local ID.
PROOFS = {
    "a": "A ta a@",
    "o": "A ta O o@",
    "l": "A ta L l@",
    "x": "A ta X x@",
    "w": "A ta L tw servw w@",
    "j": "A ta tj servj j@",
    "f": "A ta af tf f@",
    "h": "A ta ah th h@",
    "c": "A ta ac tc c@",
    "b": "A ta ab tb b@",
    "k": "A ta ak tk k@",
    "r": "A ta ar tr r@",
    "e": "A ta ae te e@",
    "i": "A ta ai ti i@",
    "v": "A ta av tv v@",
    "m": "L l@",
    "n": "Z z@",
    "z": "Z z@",
    "t": "O o@",
    "d": "X x@",
    "y": "Y Z ty servy y@",
    "q": "Q Z tq servq q@",
    "u": "A Z au tu serva supply@",
    "p": "A ap tp p@",
}
# Candidates, leads, decision, selection and reasons are one literal per macro.
OUTCOMES = {
    "C+": (True, False, "determinate", True, [("unique", True)]),
    "C-": (
        True,
        False,
        "insufficient",
        False,
        [("missing-quantity-requirement", False)],
    ),
    "T?": (False, True, "insufficient", False, [("provisional", False)]),
    "U?": (False, True, "insufficient", False, [("unspecified", False)]),
    "T*": (
        False,
        True,
        "insufficient",
        False,
        [("missing-derivation", True), ("provisional", False)],
    ),
    "U*": (
        False,
        True,
        "insufficient",
        False,
        [("missing-derivation", True), ("unspecified", False)],
    ),
    "U0": (False, False, "insufficient", False, [("no-confirmed-mapping", False)]),
}


def private_row(bundle, token):
    if ":" in token:
        key, outcome, hit, proof = token.split(":")
    else:
        match = re.fullmatch(r"(\d+|[a-z]+)([CTU][+?*0-])([a-z]?)", token)
        if not match:
            raise ValueError(token)
        key, outcome, proof = match.groups()
        hit = key
    term = TERMS[key]
    point = SITE + hit
    candidate, lead, decision, winner, reasons = OUTCOMES[outcome]
    facts = ["u" + hit]
    if proof:
        facts.extend(("d" + hit, "t" + hit, *PROOFS[proof].replace("@", hit).split()))
    return key, {
        "input": term.subject(bundle),
        "candidates": [point] if candidate else [],
        "leads": [point] if lead else [],
        "decision": decision,
        "selected": {"point": point} if winner else None,
        "reasons": [[code, point if targeted else None] for code, targeted in reasons],
        "claims": claims(key, outcome[0]),
        "facts": sorted(facts),
        "sources": sorted(["c", "g", term.source]),
    }


def result(bundle):
    eligibility, *tokens = ANSWERS[bundle]
    records = unique(private_row(bundle, t) for t in tokens if not t.startswith("&"))
    for witness in (t for t in tokens if t.startswith("&")):
        scope, members = witness[1:].split(":")
        group = [records[key] for key in members.split(",")]
        facts = {"r", scope[0]}
        if scope.endswith("+"):
            facts.add("yes1")
        sources = {"c", "d"}
        for record in group:
            facts.update(record["facts"])
            sources.update(record["sources"])
        for record in group:
            record.update(facts=sorted(facts), sources=sorted(sources))
    return {
        "scenario": "base",
        "bundle": bundle,
        "root": root(bundle),
        "direction": "in",
        "rows": sorted(records.values(), key=lambda r: r["input"]),
        "eligible": {"yes": True, "no": False}[eligibility],
    }


def answer(bundle, request_sha256):
    return {
        "schema": "ocl/binding-answers/v1",
        "request_sha256": request_sha256,
        "result": result(bundle),
    }

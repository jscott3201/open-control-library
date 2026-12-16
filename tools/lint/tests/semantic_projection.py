"""Check `oce doc --json` evidence against literal Library expectations, not bindings."""

import json
from collections import defaultdict
from pathlib import Path

from tools.lint.tests.semantic_exchange import HEADERS, decode, run
from tools.lint.tests.semantic_expectations import Subject, unique

FIELDS = {
    "class",
    "derivation",
    "equipment",
    "label",
    "name",
    "s223",
    "selector",
    "sourceUnit",
    "tags",
    "unit",
}


def claims(payload):
    """Translate the closed source vocabulary to report fields, retaining nulls."""
    for key, value in payload.items():
        if key in ("provisional", "relation"):
            continue
        if key == "component":
            yield (
                "selector",
                {
                    "kind": "component",
                    "component": value,
                    "relation": payload["relation"],
                },
            )
        elif key == "role":
            yield "selector", {"kind": "role", **value}
        elif key == "belonging":
            yield "selector", {"kind": "scope", "value": value}
        elif key == "derivation":
            yield (
                key,
                {"kind": "function" if "function" in value else "computation", **value},
            )
        elif key == "s223":
            yield key, {"kind": "pattern", **value}
        elif key == "tags":
            yield key, {"kind": "tags", "values": value}
        elif key in FIELDS:
            yield key, {"kind": "text", "value": value}
        else:
            raise ValueError(f"unsupported claim {key}")


def evidence(subject: Subject):
    records = []
    fields = {}
    sources = defaultdict(list)
    for ordinal, record in enumerate(subject.records):
        opaque = record[:3] != ("OCE-Point", "1", "application/json")
        records.append(
            dict(zip(HEADERS, record, strict=True), ordinal=ordinal, opaque=opaque)
        )
        if opaque:
            continue
        payload = decode(record[3])
        for field, claim in claims(payload):
            sources[field].append(
                {
                    "claim": claim,
                    "ordinal": ordinal,
                    "provisional": payload.get("provisional"),
                }
            )
    for field, entries in sources.items():
        confirmed = [e for e in entries if e["provisional"] is False]
        conflict = any(e["claim"] != confirmed[0]["claim"] for e in confirmed)
        tentative_disagreement = any(
            a["provisional"] is not False and a["claim"] != b["claim"]
            for a in entries
            for b in entries
        )
        fields[field] = {
            "conflict": conflict,
            "effective_ordinal": confirmed[0]["ordinal"]
            if confirmed and not conflict
            else None,
            "sources": entries,
            "status": "disputed"
            if conflict
            else "confirmed"
            if confirmed
            else "tentative",
            "tentative_disagreement": tentative_disagreement,
        }
    return {
        "fields": fields,
        "missing": sorted(FIELDS - fields.keys()),
        "records": records,
    }


def check_report(report: dict, expected: list[Subject]) -> None:
    if (
        report["schema"] != "oce-report/1"
        or report["command"] != "doc"
        or report["ok"] is not True
        or report["root"] != expected[0].root
    ):
        raise ValueError("wrong documentation report")
    actual = unique(((d["direction"], d["path"]), d) for d in report["declarations"])
    if actual.keys() != {(s.direction, s.iri) for s in expected}:
        raise ValueError("projection subject mismatch")
    for subject in expected:
        declaration = actual[subject.direction, subject.iri]
        if declaration["type"] != subject.primitive:
            raise ValueError(f"{subject.key}: projection primitive differs")
        # JSON equality must distinguish ordinal 0 from false, and 1 from true.
        want = evidence(subject)
        got = declaration["evidence"]
        if json.dumps(want, sort_keys=True) != json.dumps(got, sort_keys=True):
            raise ValueError(f"{subject.key}: projection mismatch: {want!r} != {got!r}")


def projection(oce: Path, data: bytes, expected: list[Subject]) -> str:
    report = decode(run(oce, data, "doc", "--json", "--from", "cxf", "-"))
    check_report(report, expected)
    return report["content_id"]

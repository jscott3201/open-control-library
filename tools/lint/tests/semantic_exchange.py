"""Scratch exchange proof against independent rows. Only the engine handles graphs."""

import json
import subprocess
from collections import defaultdict
from pathlib import Path

from tools.lint.registry import read_rows
from tools.lint.tests.semantic_expectations import (
    NS,
    ROOT,
    Subject,
    compare,
    frozen,
    index,
    unique,
)
from tools.semantic_records import annotated_source, checked_points

PROPERTY = "urn:oce:semantic-records"
HEADERS = ("language", "version", "format", "payload")


def decode(data):
    return json.loads(data, object_pairs_hook=unique)


def records(value):
    if not isinstance(value, str):
        raise TypeError("expected a string envelope")
    return record_list(decode(value))


def record_list(items):
    if not isinstance(items, list) or not items:
        raise ValueError("expected nonempty record array")
    result = []
    for item in items:
        if (
            not isinstance(item, dict)
            or set(item) != set(HEADERS)
            or not all(isinstance(v, str) for v in item.values())
        ):
            raise ValueError("invalid record shape")
        result.append(tuple(item[k] for k in HEADERS))
    return tuple(result)


def check_wire(data: bytes, expected: list[Subject]) -> None:
    wire = decode(data)
    if wire["originRoot"] != expected[0].root:
        raise ValueError("wrong wire origin root")
    subjects = index(expected)
    observed = []
    for side, field in (("in", "inputs"), ("out", "outputs")):
        for declaration in wire[field]:
            iri = wire["originRoot"] + "." + declaration["name"]
            if declaration["originSubject"] != {"direction": side, "iri": iri}:
                raise ValueError(f"{iri}: wrong wire origin")
            key = (expected[0].bundle, side, iri)
            if key not in subjects:
                raise ValueError(f"unexpected wire subject {key}")
            observed.append(
                Subject(
                    *key,
                    declaration["type"],
                    subjects[key].source,
                    record_list(declaration["records"]),
                )
            )
    compare(expected, observed)


def check_cxf(data: bytes, expected: list[Subject], *, loaded: bool) -> None:
    """Inspect literal evidence placement on flat engine products, without graph import."""
    document = decode(data)
    if document["@context"] != {"S231": "http://data.ashrae.org/S231#"}:
        raise ValueError("unexpected context")
    nodes = unique((node["@id"], node) for node in document["@graph"])
    roots = [n for n in nodes.values() if n.get("@type") == "S231:Block"]
    if len(roots) != 1 or roots[0]["@id"] != expected[0].root:
        raise ValueError("wrong expanded root")
    expected_by_key = index(expected)
    observed = []
    allowed = set()
    for side, suffix in (("in", "Input"), ("out", "Output")):
        refs = roots[0]["S231:has" + suffix]
        # The loaded writer's Refs uses an object for a single endpoint.
        if loaded and isinstance(refs, dict):
            refs = [refs]
        if not isinstance(refs, list):
            raise TypeError(f"invalid {side} references")
        for ref in refs:
            iri = ref["@id"]
            key = (expected[0].bundle, side, iri)
            if key not in expected_by_key or iri not in nodes:
                raise ValueError(f"unexpected or unresolved subject {key}")
            node = nodes[iri]
            want = expected_by_key[key]
            if node["S231:isOfDataType"] != {"@id": "S231:" + want.primitive}:
                raise ValueError(f"{key}: wrong primitive")
            if (not loaded or "@type" in node) and node.get(
                "@type"
            ) != "S231:" + want.primitive + suffix:
                raise ValueError(f"{key}: wrong declaration type")
            observed.append(
                Subject(
                    want.bundle,
                    side,
                    iri,
                    want.primitive,
                    want.source,
                    records(node.get(PROPERTY)),
                )
            )
            allowed.add(id(node))

    def placement(value):
        if isinstance(value, dict):
            if PROPERTY in value and id(value) not in allowed:
                raise ValueError("records outside root declarations")
            for child in value.values():
                placement(child)
        elif isinstance(value, list):
            for child in value:
                placement(child)

    placement(document)
    compare(expected, observed)


def run(tool: Path, data: bytes, *args: str) -> bytes:
    result = subprocess.run(
        [tool, *args], check=False, input=data, capture_output=True, timeout=30
    )
    if result.returncode or not result.stdout:
        raise ValueError(
            f"{tool.name} {args} exited {result.returncode}: "
            f"{result.stderr[:500]!r} {result.stdout[:500]!r}"
        )
    return result.stdout


def emit(oce: Path, text: bytes) -> bytes:
    if run(oce, text, "fmt", "--from", "text", "-") != text:
        raise ValueError("noncanonical annotated source")
    return run(oce, text, "emit", "--namespace", NS, "--from", "text", "-")


def exchange(oce: Path, runner: Path, text: bytes, expected: list[Subject]):
    fresh = emit(oce, text)
    check_cxf(fresh, expected, loaded=False)
    imported = run(oce, fresh, "import", "-")
    formatted = run(oce, imported, "fmt", "--from", "text", "-")
    via_text = run(oce, formatted, "emit", "--from", "text", "-")
    check_cxf(via_text, expected, loaded=False)
    if fresh != via_text:
        raise ValueError("fresh CXF differs from canonical text re-emission")
    # The CLI produces wire from CXF, not from text. Bridge with the actual text emit.
    wire = run(oce, via_text, "import", "--wire", "-")
    check_wire(wire, expected)
    if run(oce, wire, "fmt", "--from", "wire", "-") != formatted:
        raise ValueError("wire and formatted import disagree")
    via_wire = run(oce, wire, "emit", "--from", "wire", "-")
    check_cxf(via_wire, expected, loaded=False)
    if via_wire != via_text or run(oce, via_wire, "import", "--wire", "-") != wire:
        raise ValueError("unstable canonical author re-emission")
    # The repository-only runner itself checks completeness, reload, links, IDs
    # and second-export byte equality before returning any product.
    loaded = run(runner, fresh)
    check_cxf(loaded, expected, loaded=True)
    return fresh, via_wire, loaded


def bundles():
    points = checked_points(ROOT)
    groups = defaultdict(list)
    for subject in frozen():
        groups[subject.bundle].append(subject)
    rows = unique((r["id"], r) for r in read_rows(ROOT))
    unique((row["path"], row) for row in rows.values())
    if rows.keys() != groups.keys() or len(rows) != 139:
        raise ValueError("bundle inventory differs from frozen evidence")
    for bundle, row in rows.items():
        directory = ROOT / row["path"]
        yield (
            bundle,
            directory,
            annotated_source(directory, points, row=row),
            groups[bundle],
        )

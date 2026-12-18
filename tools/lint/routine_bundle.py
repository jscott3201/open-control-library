"""Check the emitted boundary, host admission contract and evidence of G36 references."""

import math
import re
from pathlib import Path

import yaml

from tools.lint.fault_bundle import (
    CARD_SCHEMA,
    check_bundle_files,
    check_provenance,
    check_stamp,
    check_unconditional,
    read_graph,
)

CLASS_FILES = {
    "source.md",
    "overview.svg",
    "class-manifest.json",
    "interface.json",
    "specialization.json",
    "specialization.schema.json",
}
DEPLOYMENT = "not qualified; not in generated deployment inventory"


class InvalidReference(ValueError):
    """An artifact or replay input is outside the declared reference profile."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise InvalidReference(message)


def exact(value, keys, label: str) -> None:
    expected = set(keys)
    require(isinstance(value, dict), f"{label}: must be an object")
    missing = sorted(expected - set(value))
    extra = sorted(set(value) - expected)
    details = "; ".join(
        (["missing " + ", ".join(missing)] if missing else [])
        + (["unexpected " + ", ".join(extra)] if extra else [])
    )
    require(
        not missing and not extra,
        f"{label}: keys must be exactly {', '.join(keys)} ({details})",
    )


def number(value) -> bool:
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def value_valid(value, spec: dict, label: str) -> None:
    if spec["type"] == "boolean":
        require(type(value) is bool, f"{label}: Boolean required, not numeric coercion")
    elif spec["type"] == "integer":
        require(
            type(value) is int
            and ("enum" not in spec or value in spec["enum"].values()),
            f"{label}: unknown or non-integer code (RB-8)",
        )
    else:
        require(number(value), f"{label}: finite Real required")
        require(
            "minimum" not in spec or value >= spec["minimum"], f"{label}: below minimum"
        )
        require(
            "maximum" not in spec or value <= spec["maximum"], f"{label}: above maximum"
        )


def validate_frame(frame: dict, ref: dict) -> None:
    exact(frame, ref["inputs"], "input frame")
    for name, spec in ref["inputs"].items():
        value_valid(frame[name], spec, name)
    for lower, upper in ref["ordered_inputs"]:
        require(frame[lower] <= frame[upper], f"{lower} exceeds {upper} (RB-8)")


def validate_vectors(vectors: dict, ref: dict) -> int:
    exact(vectors, ("schema", "clock", "scenarios", "mutants"), "vectors")
    require(vectors["schema"] == "oce/vectors/v1", "invalid vectors schema")
    exact(vectors["clock"], ("step_s", "horizon_s"), "clock")
    step, horizon = vectors["clock"]["step_s"], vectors["clock"]["horizon_s"]
    require(
        number(step) and step > 0 and number(horizon) and horizon >= 0,
        "invalid replay clock",
    )
    ratio = horizon / step
    require(
        math.isfinite(ratio) and ratio <= 10000 and ratio.is_integer(),
        "clock horizon must be an integral, bounded number of steps",
    )
    ticks = [i * step for i in range(int(ratio) + 1)]
    cases = vectors["scenarios"]
    require(
        isinstance(cases, list) and 0 < len(cases) <= 512,
        "1..512 nonempty scenarios required",
    )
    require(len(cases) * len(ticks) <= 1000000, "replay exceeds sample budget")
    names, assertions = set(), 0
    for case in cases:
        require(
            isinstance(case, dict)
            and {"name", "inputs", "expect"}
            <= set(case)
            <= {"name", "description", "inputs", "expect"},
            "invalid scenario shape",
        )
        name = case["name"]
        require(
            isinstance(name, str) and bool(name.strip()) and name not in names,
            "empty or duplicate scenario name",
        )
        names.add(name)
        exact(case["inputs"], ref["inputs"], f"{name} inputs")
        schedules = {}
        for port, value in case["inputs"].items():
            events = value if isinstance(value, list) else [{"t": 0, "value": value}]
            require(bool(events), f"{name}/{port}: empty input schedule")
            previous = -1
            for event in events:
                exact(event, ("t", "value"), f"{name}/{port} event")
                t = event["t"]
                require(
                    number(t) and t in ticks and t > previous,
                    f"{name}/{port}: event times must be ordered unique clock ticks",
                )
                value_valid(event["value"], ref["inputs"][port], f"{name}/{port}")
                previous = t
            require(
                events[0]["t"] == 0, f"{name}/{port}: initial value at t=0 required"
            )
            schedules[port] = events
        expected = case["expect"]
        require(
            isinstance(expected, list) and bool(expected),
            f"{name}: expectations required",
        )
        for exp in expected:
            exact(exp, ("output", "from_s", "to_s", "equals"), f"{name} expectation")
            output = exp["output"]
            require(
                isinstance(output, str) and output in ref["outputs"],
                f"{name}: unknown output",
            )
            value_valid(
                exp["equals"], ref["outputs"][output], f"{name}/{output} expected"
            )
            lo, hi = exp["from_s"], exp["to_s"]
            require(
                number(lo) and number(hi) and lo in ticks and hi in ticks and lo <= hi,
                f"{name}: empty or off-clock expectation window",
            )
        for t in ticks:
            frame = {
                p: next(e["value"] for e in reversed(events) if e["t"] <= t)
                for p, events in schedules.items()
            }
            validate_frame(frame, ref)
            for output in ref["outputs"]:
                matches = [
                    e
                    for e in expected
                    if e["output"] == output and e["from_s"] <= t <= e["to_s"]
                ]
                require(
                    len(matches) == 1,
                    f"{name}/{output}@{t}: exactly one assertion required; no gaps or overlaps",
                )
                assertions += 1
    return assertions


def boundary(directory: Path, card: dict, interface: dict) -> dict:
    """Read the contract from root connectors, without inferring ports from block names."""
    sequence = card["id"].lower().replace("-", "_")
    root, nodes = read_graph(directory / "graph.cxf.jsonld", sequence)
    by_id = {node["@id"]: node for node in nodes}
    require(len(by_id) == len(nodes), "duplicate CXF node id (RB-2)")
    prefix = root["@id"] + "."
    codes = card.get("integer_codes", {})
    require(isinstance(codes, dict), "integer_codes must be a map (C-11)")
    require(
        not interface["parameters"] and not interface["dimensions"],
        "reference interface must be scalar and runtime-configured",
    )
    types = {item["id"]: item for item in interface["types"]}
    contract = {}
    enum_inputs = set()
    for direction in ("input", "output"):
        specs = {}
        connectors = {
            c["id"]: c for c in interface["connectors"] if c["direction"] == direction
        }
        suffix = direction.title()
        for link in root["S231:has" + suffix]:
            path = link["@id"]
            name = path.removeprefix(prefix)
            require(
                path.startswith(prefix) and name in connectors,
                f"{name}: interface/graph {direction} mismatch (RB-2)",
            )
            conn = connectors[name]
            require(
                conn["shape"] == {"kind": "scalar"}
                and conn["presence"] == {"kind": "always"},
                f"{name}: reference ports must be always-present scalars",
            )
            use = conn["type"]
            typ = types[use["type"]] if use["kind"] == "named" else use
            enum = typ["kind"] == "enum"
            primitive = "integer" if enum else typ["primitive"]
            node = by_id[path]
            require(
                node["@type"] == "S231:" + primitive.title() + suffix,
                f"{name}: primitive mismatch (RB-2)",
            )
            spec = {"type": primitive}
            if primitive == "real":
                unit = node.get("S231:unit")
                require(
                    isinstance(unit, str) and bool(unit), f"{name}: missing unit (RB-1)"
                )
                require(
                    unit in ("1", "m3/s", "K"),
                    f"{name}: unsupported unit {unit} (RB-3)",
                )
                require(
                    typ.get("unit") == unit,
                    f"{name}: interface/graph unit mismatch (RB-2)",
                )
                spec["unit"] = unit
                for tag, key in [("S231:min", "minimum"), ("S231:max", "maximum")]:
                    if tag in node:
                        spec[key] = float(node[tag]["@value"])
                if typ.get("id") == "fraction":
                    require(
                        unit == "1"
                        and spec.get("minimum") == 0
                        and spec.get("maximum") == 1,
                        f"{name}: a fraction requires unit 1 and range [0, 1] (RB-3)",
                    )
            if enum:
                mapping = codes.get(name)
                require(
                    direction == "input"
                    and isinstance(mapping, dict)
                    and bool(mapping),
                    f"{name}: enum input needs integer_codes (C-11)",
                )
                require(
                    all(type(n) is int for n in mapping.values())
                    and list(mapping.values()) == list(range(1, len(mapping) + 1)),
                    f"{name}: codes must be consecutive integers from 1 (C-11)",
                )
                require(
                    list(mapping) == [m["id"] for m in typ["members"]],
                    f"{name}: enum member order differs (RB-2)",
                )
                enum_inputs.add(name)
                spec["enum"] = mapping
            specs[name] = spec
        require(
            set(specs) == set(connectors),
            f"interface/graph {direction} boundary mismatch (RB-2)",
        )
        contract[direction + "s"] = specs
    require(
        set(codes) == enum_inputs, "integer_codes must name Integer enum inputs (C-11)"
    )
    pairs = card.get("ordered_inputs", [])
    require(isinstance(pairs, list), "ordered_inputs must be a list (C-11)")
    inputs = contract["inputs"]
    for pair in pairs:
        require(
            isinstance(pair, list)
            and len(pair) == 2
            and all(
                isinstance(p, str) and p in inputs and inputs[p]["type"] == "real"
                for p in pair
            ),
            "ordered_inputs requires two Real inputs (C-11)",
        )
        low, high = pair
        require(
            low != high and inputs[low]["unit"] == inputs[high]["unit"],
            "ordered_inputs requires distinct inputs of the same unit (C-11)",
        )
    contract["ordered_inputs"] = pairs
    for block in root["S231:containsBlock"]:
        block_id = block["@id"]
        if by_id[block_id]["@type"].endswith(
            (
                ".Reals.Greater",
                ".Reals.GreaterThreshold",
                ".Reals.Less",
                ".Reals.LessThreshold",
            )
        ):
            h = by_id.get(block_id + ".h", {}).get("S231:value", {}).get("@value")
            require(
                h is not None and float(h) == 0,
                f"{block_id}: explicit zero hysteresis required (RB-4)",
            )
    return contract


def lint_routine(
    repo: Path, directory: Path, row: dict, interface: dict, vectors: dict
) -> dict:
    opening, front, body = (directory / "card.md").read_text().split("---\n", 2)
    require(not opening, "missing front matter")
    card = yaml.safe_load(front)
    require(
        card.get("schema") == CARD_SCHEMA and card.get("kind") == "routine",
        "invalid routine card schema or kind",
    )
    require(
        all(card.get(key) == row[key] for key in ("id", "name", "status"))
        and card["status"] == "reference",
        "catalog/card mismatch (RB-5)",
    )
    require(
        card.get("equipment")
        in {
            p.name.removesuffix(".points.json")
            for p in (repo / "points").glob("*.points.json")
        },
        "unknown equipment (C-2)",
    )
    require(
        card.get("standard") == "ASHRAE Guideline 36-2018"
        and card.get("deployment") == DEPLOYMENT
        and isinstance(card.get("g36"), str)
        and card["g36"].strip()
        and "clauses" not in card,
        "2018 baseline, g36 clauses and reference deployment required (C-10)",
    )
    require(
        bool(re.search(r"\[[^\]\n]*\]\((?:\./)?diagram\.svg\)", body)),
        "card must link diagram.svg (D-1)",
    )
    paths = check_bundle_files(directory, vectors, True, CLASS_FILES)
    check_provenance(directory, card)
    check_unconditional(directory, paths)
    for path in paths:
        read_graph(directory / path, card["id"].lower().replace("-", "_"))
    require("verified" in card, "reference card requires a verified stamp (V-8)")
    check_stamp(directory, card["verified"], paths)
    contract = boundary(directory, card, interface)
    validate_vectors(vectors, contract)
    return contract

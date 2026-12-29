"""The file, identity, vector, receipt and stamp rules for converted fault bundles."""

import json
import math
import re
import reprlib
from collections import Counter
from pathlib import Path

import yaml

from tools.lint.vector_receipt import (
    UnreadableReceipt,
    VectorReceipt,
    load_receipt,
    read_vector_receipt,
)
from tools.point_resolution import PointCorpus

NAMESPACE = "urn:open-control-library:bundle:"
CARD_SCHEMA = "ocl/card/v1"
UPDATE = "run python3 tools/update_digests.py --write"
# What a receipt's `execution_modes` holds when every scenario ran in both.
MODES = ["reference", "checked"]
CATEGORIES = (
    "CRITICAL_WASTE",
    "EFFICIENCY_LOSS",
    "EXCESS_CONSUMPTION",
    "COMFORT_ENERGY",
    "PROTECTIVE",
)
# Shows a wrong value of a card in a finding, cut to one short line.
SHORT = reprlib.Repr(maxlevel=1)
CONFIDENCES = ("HIGH", "MEDIUM", "LOW")
ESTIMATION_METHODS = (
    "DIRECT_MEASUREMENT",
    "BASELINE_COMPARISON",
    "PROXY_ESTIMATION",
    "QUALITATIVE_ONLY",
)
PARAMETER_KEYS = {
    "default",
    "unit",
    "description",
    "cxf",
    "min",
    "max",
    "range_basis",
}


def check_files(directory: Path, files: set[str], directories: set[str]) -> None:
    actual = {entry.name for entry in directory.iterdir()}
    expected = files | directories
    if actual != expected:
        raise ValueError(
            f"{directory.name}: unexpected {sorted(actual - expected)}; "
            f"missing {sorted(expected - actual)}"
        )
    for name in expected:
        path = directory / name
        regular = path.is_dir() if name in directories else path.is_file()
        if path.is_symlink() or not regular:
            raise ValueError(
                f"{path}: not a bundle {'directory' if name in directories else 'file'}"
            )


def read_graph(path: Path, sequence: str) -> tuple[dict, list[dict]]:
    nodes = json.loads(path.read_bytes())["@graph"]
    roots = [node for node in nodes if node.get("@type") == "S231:Block"]
    if len(roots) != 1 or roots[0]["@id"] != NAMESPACE + sequence:
        raise ValueError(f"{path}: expected root {NAMESPACE}{sequence}")
    return roots[0], nodes


def check_references(card: dict, repo: Path) -> None:
    clusters = json.loads((repo / "clusters/clusters.json").read_bytes())
    cluster_ids = {cluster["id"] for cluster in clusters["clusters"]}
    playbooks = {
        path.stem for path in (repo / "playbooks").glob("*.md") if path.is_file()
    }
    for field, entries, valid in (
        ("clusters", card.get("clusters", []), cluster_ids),
        ("playbooks", card.get("playbooks"), playbooks),
    ):
        if not isinstance(entries, list):
            raise TypeError(f"card.md: {field} must be a list (C-5)")
        for entry in entries:
            if not isinstance(entry, str) or entry not in valid:
                raise ValueError(f"card.md: unknown {field} entry {entry!r} (C-5)")

    if "adjudicates" in card:
        adj = card["adjudicates"]
        if not isinstance(adj, dict) or adj.get("verdict") not in (
            "invalid_while_active",
            "ambiguous",
        ):
            raise ValueError("card.md: invalid adjudicates.verdict (C-6)")
        points = adj.get("points")
        if (
            not isinstance(points, list)
            or not points
            or any(p not in card["points"] for p in points)
        ):
            raise ValueError(
                "card.md: adjudicates.points must be a nonempty subset of points (C-6)"
            )


def parameter_value(node: dict):
    value = node["S231:value"]
    if (
        isinstance(value, dict)
        and value.get("@type") == "http://www.w3.org/2001/XMLSchema#double"
    ):
        return float(value["@value"])
    return value


def same_value(left, right) -> bool:
    # Real 9.0 and YAML 9 name the same value; Boolean true and 1 do not.
    return isinstance(left, bool) == isinstance(right, bool) and left == right


def finite_number(value) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def check_limits(name: str, spec: dict) -> None:
    """The values a host may set: min <= default <= max, both ends included (C-13)."""
    if unknown := sorted(map(str, spec.keys() - PARAMETER_KEYS)):
        raise ValueError(f"card.md: params.{name} has unknown keys {unknown} (C-13)")
    limits = [key for key in ("min", "max") if key in spec]
    if not limits:
        if "range_basis" in spec:
            raise ValueError(
                f"card.md: params.{name}.range_basis needs a min or a max (C-13)"
            )
        return
    for key in (*limits, "default"):
        if not finite_number(spec.get(key)):
            raise ValueError(
                f"card.md: params.{name}.{key} must be a finite number beside a limit (C-13)"
            )
    basis = spec.get("range_basis")
    if not isinstance(basis, str) or not basis.strip():
        raise ValueError(
            f"card.md: params.{name}.range_basis must say where its limits come from (C-13)"
        )
    ordered = [spec[key] for key in ("min", "default", "max") if key in spec]
    if ordered != sorted(ordered):
        raise ValueError(
            f"card.md: params.{name} must have min <= default <= max (C-13)"
        )


def check_parameters(params: object, root_id: str, nodes: list[dict]) -> set[str]:
    if not isinstance(params, dict):
        raise TypeError("card.md: params must be a map (C-7)")
    assigned = {node["@id"]: node for node in nodes if "S231:value" in node}
    named = set()
    for name, spec in params.items():
        paths = spec.get("cxf") if isinstance(spec, dict) else None
        if isinstance(paths, str):
            paths = [paths]
        if not isinstance(paths, list) or not paths:
            raise ValueError(
                f"card.md: params.{name}.cxf requires at least one path (C-7)"
            )
        for path in paths:
            if not isinstance(path, str) or f"{root_id}.{path}" not in assigned:
                raise ValueError(
                    f"card.md: params.{name}.cxf path {path!r} has no S231:value node (C-7)"
                )
            node_id = f"{root_id}.{path}"
            if "default" not in spec or not same_value(
                spec["default"], parameter_value(assigned[node_id])
            ):
                raise ValueError(
                    f"card.md: params.{name}.default differs from {path} (C-8)"
                )
            named.add(node_id)
        check_limits(name, spec)
    return named


def as_json(value) -> str:
    """The value as JSON text. Two equal texts are the same JSON: 1, 1.0 and true differ."""
    return json.dumps(value, sort_keys=True)


def tick_count(clock) -> int:
    """The ticks of a vector set's clock, from 0 to `horizon_s`. The quotient is rounded, as the
    engine does it, because its floor is one short on some clocks, such as 4.3 s in steps of 0.1."""
    try:
        return round(clock["horizon_s"] / clock["step_s"]) + 1
    except (KeyError, TypeError, ValueError, ArithmeticError):
        raise ValueError(
            f"vectors.json: the clock {as_json(clock)} has no whole number of steps"
        ) from None


def check_runs(receipt: VectorReceipt, scenarios: list[str], clock) -> None:
    """V-5's two runs, against the scenario names and the clock of `vectors.json`: every scenario
    ran in Reference and in Checked execution, and each run executed every tick and passed."""
    rows = receipt.scenarios
    names = [row.name for row in rows]
    if names != scenarios:
        listed, held = Counter(scenarios), Counter(names)
        differs = [
            f"{word} {list(rest.elements())}"
            for word, rest in (("missing", listed - held), ("extra", held - listed))
            if rest
        ]
        raise ValueError(
            "receipt.json: its scenarios are not those of vectors.json:"
            f" {', '.join(differs) or 'another order'} (V-5); {UPDATE}"
        )
    if as_json(receipt.clock) != as_json(clock):
        raise ValueError(
            f"receipt.json: its clock {as_json(receipt.clock)} is not that of vectors.json,"
            f" {as_json(clock)} (V-5); {UPDATE}"
        )
    # Each mode with the part of a scenario that says its run took place. A receipt of engine 0.13.0
    # or earlier has neither part. Checked comes first, because that is the run it lacks.
    for mode, ran in (
        ("checked", lambda row: row.checked),
        ("reference", lambda row: row.reference_status),
    ):
        if without := [row.name for row in rows if not ran(row)]:
            raise ValueError(
                f"receipt.json: no {mode} run of the scenarios {without} (V-5); {UPDATE}"
            )
    if receipt.execution_modes != MODES:
        raise ValueError(
            f"receipt.json: execution_modes is {as_json(receipt.execution_modes)},"
            f" not {as_json(MODES)} (V-5); {UPDATE}"
        )
    complete = as_json({"executed": tick_count(clock), "refused": 0, "substituted": 0})
    for row in rows:
        # `status` is `reference_status`, or `fail` when Checked refused a frame.
        for mode, run, verdict in (
            ("reference", row.reference, row.reference_status),
            ("checked", row.checked, row.status),
        ):
            frames = as_json(run.frames)
            if run.refused:
                problem = "refused a frame"
            elif frames != complete:
                problem = f"has the frames {frames}, not {complete}"
            elif verdict != "pass":
                problem = f"did not pass: {verdict}"
            else:
                continue
            raise ValueError(
                f"receipt.json: the {mode} run of scenario {row.name!r} {problem} (V-5)"
            )


def check_score(receipt: VectorReceipt, paths: set[str]) -> None:
    """The rest of V-5, and M-6: an exact pass, with every mutant in `paths` caught."""
    score = receipt.score()
    if not (
        receipt.comparison == "exact"
        and receipt.passed is True
        and receipt.status == "pass"
        and receipt.load_warnings_total == 0
        and score.status == "scored"
        and score.total == score.caught == len(paths) > 0
        and score.survived == 0
    ):
        raise ValueError("receipt.json: does not meet the verified bar (V-5)")
    if {mutant.path for mutant in score.entries} != paths:
        raise ValueError("receipt.json: score does not cover the listed mutants")
    for mutant in score.entries:
        if mutant.status != "caught" or mutant.code not in (
            "value-mismatch",
            "diagnostic-missing",
        ):
            raise ValueError(
                f"{mutant.path}: mutant not caught by an expectation (M-6)"
            )


def check_stamp(directory: Path, stamp: dict, paths: set[str]) -> None:
    vectors = json.loads((directory / "vectors.json").read_bytes())
    scenarios = [scenario["name"] for scenario in vectors["scenarios"]]
    try:
        receipt = read_vector_receipt(load_receipt(directory / "receipt.json"))
        check_runs(receipt, scenarios, vectors.get("clock"))
        check_score(receipt, paths)
    except UnreadableReceipt as error:
        raise ValueError(f"receipt.json: {error} (V-5); {UPDATE}") from error
    check_stamp_fields(receipt, stamp)


def stamp_fields(receipt: VectorReceipt) -> dict:
    """The `verified` block that a receipt calls for."""
    score = receipt.score()
    return {
        "content_id": receipt.content_id,
        "engine_version": receipt.engine_version,
        "spec_id": receipt.spec_id,
        "mutants": {"caught": score.caught, "total": score.total},
    }


def check_stamp_fields(receipt: VectorReceipt, stamp: dict) -> None:
    # JSON equality here distinguishes true from 1 and refuses extra fields.
    if as_json(stamp) != as_json(stamp_fields(receipt)):
        raise ValueError(
            f"card.md: verified stamp differs from receipt.json (V-6); {UPDATE}"
        )


def write_stamp(directory: Path, receipt: VectorReceipt) -> None:
    """Copy the receipt's fields into the card's `verified` block, the last key of its front matter,
    and leave every other byte of the card as it is."""
    path = directory / "card.md"
    fields = stamp_fields(receipt)
    score = fields.pop("mutants")
    block = "".join(
        [
            "verified:\n",
            *(f'  {key}: "{value}"\n' for key, value in fields.items()),
            f"  mutants: {{ caught: {score['caught']}, total: {score['total']} }}\n",
        ]
    )
    opening, front, body = path.read_bytes().decode().split("---\n", 2)
    kept, stamps = re.subn(r"^verified:\n(?: .*\n)*", "", front, flags=re.MULTILINE)
    if stamps > 1 or (stamps and not front.startswith(kept)):
        raise ValueError(f"{path}: `verified` must be the last key of the front matter")
    path.write_bytes("---\n".join((opening, kept + block, body)).encode())
    check_stamp_fields(receipt, read_card(directory)[0]["verified"])


def check_bundle_files(
    directory: Path, vectors: dict, stamped: bool, extra_files: set[str]
) -> set[str]:
    names = set()
    paths = set()
    for entry in vectors.get("mutants", []):
        path = entry["path"]
        match = re.fullmatch(r"mutants/([a-z][a-z0-9_]*)\.cxf\.jsonld", path)
        if not match or path in paths:
            raise ValueError(f"vectors.json: invalid or repeated mutant path {path!r}")
        if (
            not isinstance(entry.get("description"), str)
            or not entry["description"].strip()
        ):
            raise ValueError(f"{path}: missing mutant description (M-4)")
        paths.add(path)
        names.add(match[1])
    if stamped and not paths:
        raise ValueError("verified bundle requires at least one mutant (B-2)")
    files = {"card.md", "graph.oce", "graph.cxf.jsonld", "vectors.json", "diagram.svg"}
    files.update(extra_files)
    if stamped:
        files.add("receipt.json")
    mutants = directory / "mutants"
    check_files(directory, files, {"mutants"} if names else set())
    if mutants.is_dir():
        check_files(
            mutants,
            {name + ext for name in names for ext in (".oce", ".cxf.jsonld")},
            set(),
        )

    return paths


def check_provenance(directory: Path, card: dict) -> None:
    if card["derived_from"] == "none":
        raise ValueError("card.md: use YAML null for absent derived_from (G-4)")
    provenance = "none" if card["derived_from"] is None else card["derived_from"]
    if (
        f"derived_from {provenance}"
        not in (directory / "graph.oce").read_text().splitlines()
    ):
        raise ValueError("graph.oce: derived_from differs from the card (G-4)")


def conditional_line(text: str) -> int | None:
    """The number of the first line of a text-form source that carries an `@if` guard, which
    makes its block or boundary a conditional component (G-12); None when no line does. A
    comment line is skipped. It reads text and interprets nothing: the printer writes a guard as
    ` @if ` and a string literal, and escapes each `"` inside a literal, so only a literal that
    ends with ` @if ` can read as a guard, and that is refused too."""
    for number, line in enumerate(text.split("\n"), start=1):
        if ' @if "' in line and not line.lstrip().startswith("#"):
            return number
    return None


def check_unconditional(directory: Path, paths: set[str]) -> None:
    """G-12's conditional components: neither `graph.oce` nor the source of a mutant in `paths`
    carries an `@if` guard."""
    sources = ["graph.oce", *sorted(path.removesuffix(".cxf.jsonld") + ".oce" for path in paths)]
    for source in sources:
        line = conditional_line((directory / source).read_text())
        if line is not None:
            raise ValueError(
                f"{source}: line {line} carries an @if guard, a conditional component (G-12)"
            )


def read_card(directory: Path) -> tuple[dict, str]:
    text = (directory / "card.md").read_text()
    opening, front, body = text.split("---\n", 2)
    if opening:
        raise ValueError("card.md: missing front matter")
    card = yaml.safe_load(front)
    if not isinstance(card, dict):
        raise TypeError("card.md: front matter must be a mapping")
    return card, body


def check_estimate(card: dict) -> None:
    """Hold the confidence and the two method fields to what `SCHEMA.md` lists."""
    for field, values in (
        ("confidence", CONFIDENCES),
        ("estimation_method", ESTIMATION_METHODS),
    ):
        if card.get(field) not in values:
            raise ValueError(
                f"card.md: {field} is {SHORT.repr(card.get(field))}, not one of {', '.join(values)} (C-3)"
            )
    emissions = card.get("emissions")
    method = emissions.get("method") if isinstance(emissions, dict) else None
    if not isinstance(method, str) or not re.fullmatch(r"[A-Z]+(_[A-Z]+)*", method):
        raise ValueError(
            f"card.md: emissions.method is {SHORT.repr(method)}, not one name in capitals (C-17)"
        )
    if method == "DIRECT_EMISSIONS" and card["estimation_method"] != "DIRECT_MEASUREMENT":
        raise ValueError(
            "card.md: emissions.method DIRECT_EMISSIONS needs estimation_method "
            f"DIRECT_MEASUREMENT, not {card['estimation_method']} (C-17)"
        )


def lint_fault(directory: Path, status: str, corpus: PointCorpus) -> dict:
    """Check one fault and return its card for comparison with the registry row."""
    card, body = read_card(directory)
    if card.get("schema") != CARD_SCHEMA:
        raise ValueError(f"card.md: expected schema {CARD_SCHEMA} (C-1)")
    if card["kind"] != "fault" or card["id"] != directory.name:
        raise ValueError("card.md: kind or id differs from the bundle location")
    if card.get("equipment") != directory.parent.name:
        raise ValueError(
            f"card.md: equipment differs from family folder {directory.parent.name} (C-2)"
        )
    if card.get("method") not in ("rule", "statistical", "ml", "meta"):
        raise ValueError("card.md: invalid method (C-3)")
    if card.get("category") not in CATEGORIES:
        raise ValueError("card.md: invalid category (C-3)")
    check_estimate(card)
    severity = card.get("severity")
    if type(severity) is not int or severity not in range(1, 5):
        raise ValueError("card.md: severity must be an integer from 1 to 4 (C-3)")
    for field in ("points", "outputs"):
        if not isinstance(card.get(field), list) or not card[field]:
            raise ValueError(f"card.md: {field} must be a nonempty list (C-4)")
    labels = []
    for point in card["points"]:
        resolved = corpus.resolve_bare(f"points/{directory.parent.name}.points.json", point)
        labels.append(resolved.record["label"])
    check_references(card, directory.parents[2])
    if not re.search(r"\[[^\]\n]*\]\((?:\./)?diagram\.svg\)", body):
        raise ValueError("card.md: body must link diagram.svg (D-1)")
    if status not in ("draft", "verified") or card["status"] != status:
        raise ValueError("card.md: invalid fault status or disagreement with registry")
    stamped = status == "verified"
    if ("verified" in card) != stamped:
        raise ValueError(f"card.md: wrong stamp presence for {status} status (V-8)")

    vectors = json.loads((directory / "vectors.json").read_bytes())
    paths = check_bundle_files(directory, vectors, stamped, set())
    visible = re.sub(r"<[^>]*>", " ", (directory / "diagram.svg").read_text())
    for label in labels:
        if not re.search(rf"(?<!\w){re.escape(label)}(?!\w)", visible):
            raise ValueError(f"diagram.svg: missing input label {label!r} (D-3)")
    sequence = directory.name.lower().replace("-", "_")
    root, nodes = read_graph(directory / "graph.cxf.jsonld", sequence)
    check_parameters(card.get("params"), root["@id"], nodes)
    for path in paths:
        read_graph(directory / path, sequence)
    check_provenance(directory, card)
    check_unconditional(directory, paths)
    outputs = {row["name"] for row in card["outputs"]}
    prefix = root["@id"] + "."
    for field, bare in (("S231:hasInput", card["points"]), ("S231:hasOutput", outputs)):
        if {port["@id"] for port in root[field]} != {prefix + name for name in bare}:
            raise ValueError(f"graph.cxf.jsonld: {field} differs from card.md (G-7)")
    scenarios = vectors["scenarios"]
    names = set()
    for scenario in scenarios:
        if scenario["name"] in names:
            raise ValueError(
                f"vectors.json: duplicate scenario name {scenario['name']!r}"
            )
        names.add(scenario["name"])
        for name in scenario["inputs"]:
            if name not in card["points"]:
                raise ValueError(
                    f"vectors.json: scenario {scenario['name']!r} input {name!r} "
                    "not in card points (T-2)"
                )
    if "params" in vectors or any("params" in scenario for scenario in scenarios):
        raise ValueError("vectors.json: parameters must come from the graph (T-3)")
    asserted = {
        window["output"]
        for scenario in scenarios
        for window in scenario["expect"]
        if "output" in window
    }
    if asserted != outputs:
        raise ValueError(
            "vectors.json: expectation outputs differ from boundary outputs (T-4)"
        )
    if stamped:
        check_stamp(directory, card["verified"], paths)
    return card

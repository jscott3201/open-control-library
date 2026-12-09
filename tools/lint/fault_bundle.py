"""The file, identity, vector, receipt and stamp rules for converted fault bundles."""

import json
import re
from pathlib import Path

import yaml

NAMESPACE = "urn:open-control-library:bundle:"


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


def graph_root(path: Path, sequence: str) -> dict:
    nodes = json.loads(path.read_bytes())["@graph"]
    roots = [node for node in nodes if node.get("@type") == "S231:Block"]
    if len(roots) != 1 or roots[0]["@id"] != NAMESPACE + sequence:
        raise ValueError(f"{path}: expected root {NAMESPACE}{sequence}")
    return roots[0]


def check_stamp(directory: Path, stamp: dict, paths: set[str]) -> None:
    receipt = json.loads((directory / "receipt.json").read_bytes())
    body = receipt["body"]
    score = body["mutants"]
    if not (
        receipt["schema"] == "oce/receipt/v1"
        and receipt["kind"] == "vectors"
        and receipt["comparison"]["mode"] == "exact"
        and receipt["passed"] is True
        and body["status"] == "pass"
        and body["load_warnings_total"] == 0
        and score["status"] == "scored"
        and score["total"] == score["caught"] == len(paths) > 0
        and score["survived"] == 0
    ):
        raise ValueError("receipt.json: does not meet the verified bar (V-5)")
    if {entry["path"] for entry in score["entries"]} != paths:
        raise ValueError("receipt.json: score does not cover the listed mutants")
    for entry in score["entries"]:
        if entry["status"] != "caught" or entry["failure"]["code"] not in (
            "value-mismatch",
            "diagnostic-missing",
        ):
            raise ValueError(
                f"{entry['path']}: mutant not caught by an expectation (M-6)"
            )
    expected = {
        key: receipt[key] for key in ("content_id", "engine_version", "spec_id")
    }
    expected["mutants"] = {key: score[key] for key in ("caught", "total")}
    # JSON equality here distinguishes true from 1 and refuses extra fields.
    if json.dumps(stamp, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError("card.md: verified stamp differs from receipt.json (V-6)")


def lint_fault(directory: Path, status: str) -> None:
    text = (directory / "card.md").read_text()
    opening, front, _ = text.split("---\n", 2)
    if opening:
        raise ValueError("card.md: missing front matter")
    card = yaml.safe_load(front)
    if card["kind"] != "fault" or card["id"] != directory.name:
        raise ValueError("card.md: kind or id differs from the bundle location")
    if status not in ("draft", "verified") or card["status"] != status:
        raise ValueError("card.md: invalid fault status or disagreement with registry")
    stamped = status == "verified"
    if ("verified" in card) != stamped:
        raise ValueError(f"card.md: wrong stamp presence for {status} status (V-8)")

    vectors = json.loads((directory / "vectors.json").read_bytes())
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
    if stamped:
        files.add("receipt.json")
    mutants = directory / "mutants"
    check_files(directory, files, {"mutants"} if names or mutants.exists() else set())
    if mutants.is_dir():
        check_files(
            mutants,
            {name + ext for name in names for ext in (".oce", ".cxf.jsonld")},
            set(),
        )

    sequence = directory.name.lower().replace("-", "_")
    root = graph_root(directory / "graph.cxf.jsonld", sequence)
    for path in paths:
        graph_root(directory / path, sequence)
    provenance = "none" if card["derived_from"] is None else card["derived_from"]
    if (
        f"derived_from {provenance}"
        not in (directory / "graph.oce").read_text().splitlines()
    ):
        raise ValueError("graph.oce: derived_from differs from the card (G-4)")
    outputs = {row["name"] for row in card["outputs"]}
    prefix = root["@id"] + "."
    for field, bare in (("S231:hasInput", card["points"]), ("S231:hasOutput", outputs)):
        if {port["@id"] for port in root[field]} != {prefix + name for name in bare}:
            raise ValueError(f"graph.cxf.jsonld: {field} differs from card.md (G-7)")
    scenarios = vectors["scenarios"]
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

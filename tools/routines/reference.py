"""Validate and replay the explicitly non-deployable G36 reference catalog.

Pinned oce replays the supplemental matrices; the bundle gate replays the stamped vectors.
The checks here are offline input admission and evidence hygiene, not a live host.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.lint.routine_bundle import (
    CLASS_FILES,
    InvalidReference,
    exact,
    lint_routine,
    require,
    validate_frame,
    value_valid,
)
from tools.lint.vector_receipt import UnreadableReceipt, decode_receipt, read_vector_receipt

REGISTRY_SCHEMA = "oce/registry/v1"
ARTIFACTS = CLASS_FILES | {"graph.oce", "graph.cxf.jsonld", "vectors.json", "receipt.json", "card.md", "diagram.svg"}
ID_PATTERN = re.compile(r"G36-05-(0[1-9]|1[0-9]|2[0-2])-[A-Z]+(?:-[A-Z]+)*\Z")
# The supplemental matrix retains its independent interpolation and original absolute band.
MATRIX_ATOLY = 1e-9


def read_json(path: Path) -> dict:
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, f"duplicate JSON key {key!r}")
            result[key] = value
        return result

    def finite_float(text):
        result = float(text)
        require(math.isfinite(result), "non-finite JSON number")
        return result

    def bad_constant(text):
        raise InvalidReference(f"non-finite JSON number {text}")

    value = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs,
                       parse_float=finite_float, parse_constant=bad_constant)
    require(isinstance(value, dict), f"{path.name}: must contain a JSON object")
    return value


def safe_path(root: Path, relative: str) -> Path:
    require(isinstance(relative, str) and relative != "", "path must be nonempty text")
    require(not relative.startswith("/") and "\\" not in relative and
            all(p not in ("", ".", "..") for p in relative.split("/")) and
            all(ord(c) >= 32 and ord(c) != 127 for c in relative), "unsafe relative path")
    path = root / relative
    require(path.resolve().is_relative_to(root.resolve()), "path escapes repository")
    return path


def catalog_rows(root: Path = REPO) -> list[dict]:
    value = read_json(root / "registry.json")
    exact(value, ("schema", "engine_version", "bundles"), "registry.json")
    require(value["schema"] == REGISTRY_SCHEMA, f"registry.json: schema must be {REGISTRY_SCHEMA!r}")
    require(isinstance(value["bundles"], list), "registry.json: bundles must be an array")
    ids, paths = set(), set()
    routines = []
    for row in value["bundles"]:
        require(isinstance(row, dict) and row.get("kind") in ("routine", "fault"), "invalid bundle kind")
        if row["kind"] == "fault":
            continue
        exact(row, ("id", "name", "status", "path", "kind", "equipment", "g36", "derived_from",
                    "content_id", "verified", "files"), "routine row")
        routines.append(row)
        require(isinstance(row["id"], str) and ID_PATTERN.fullmatch(row["id"]) is not None, "invalid canonical routine id")
        require(row["id"] not in ids, "duplicate canonical routine id")
        ids.add(row["id"])
        require(isinstance(row["name"], str) and row["name"].strip() == row["name"] and row["name"], "invalid routine name")
        require(row["status"] == "reference", "routine status must be reference; deployment is not qualified")
        directory = safe_path(root, row["path"])
        require(row["path"].startswith("routines/g36/"), "routine directory must be below g36/")
        require(directory.resolve() not in paths, "duplicate routine directory")
        paths.add(directory.resolve())
    return routines


def validate_bundle(root: Path, row: dict) -> dict:
    from tools.lint import routine_schemas as schemas
    directory = safe_path(root, row["path"])
    for name in ARTIFACTS:
        path = safe_path(directory, name)
        require(path.is_file(), f"{row['id']}: missing {name}")
    errors = []
    by_id, registry = schemas._load_schemas(root, errors)
    require(not errors, "; ".join(errors))
    values = {}
    for filename, schema_id in schemas.FIXTURE_SCHEMAS.items():
        value = read_json(directory / filename)
        schemas._check_schema_instance(value, schema_id, str(directory / filename), by_id, registry, errors)
        values[filename] = value
    require(not errors, "; ".join(errors))
    manifest, interface, specialization = (values[k] for k in ("class-manifest.json", "interface.json", "specialization.json"))
    schemas._check_manifest(manifest, errors)
    schemas._check_interface_and_specialization(interface, specialization, errors, str(directory / "interface.json"), str(directory / "specialization.json"))
    schemas._check_cross_document(manifest, interface, specialization, errors)
    require(not errors, "; ".join(errors))
    require(manifest["id"] == row["id"], "catalog/manifest id mismatch")
    require(manifest["source"]["kind"] == "independent", "reference profile currently supports independent authoring only")
    for source in manifest["source"]["paths"]:
        require(safe_path(root, source).is_file(), "missing independent source")
    for artifact in manifest["artifacts"].values():
        require(safe_path(root, artifact).parent == directory, "manifest artifacts must use registered class directory")
    spec_schema = read_json(directory / "specialization.schema.json")
    require(spec_schema == {"$schema": schemas.DIALECT, "$ref": schemas.SPECIALIZATION_ID}, "reference specialization schema must reuse existing specialization contract")
    return lint_routine(root, directory, row, interface, read_json(directory / "vectors.json"))


def validate_catalog(root: Path = REPO) -> list[str]:
    errors = []
    try:
        rows = catalog_rows(root)
    except (InvalidReference, OSError, ValueError, TypeError, OverflowError) as exc:
        return [str(exc)]
    for row in rows:
        try:
            validate_bundle(root, row)
        except (InvalidReference, OSError, ValueError, TypeError, KeyError, OverflowError) as exc:
            errors.append(f"{row['id']}: {exc}")
    registered = {(root / row["path"]).resolve() for row in rows}
    for filename in ARTIFACTS:
        for path in (root / "routines/g36").rglob(filename):
            # Only class-specific filenames participate; source inventory is separate.
            if path.parent.resolve() not in registered:
                errors.append(f"unregistered reference artifact: {path.relative_to(root)}")
    return sorted(errors)


def matrix_vectors(row: dict, contract: dict) -> dict:
    """Independent scalar oracle cases, not an implementation of CDL blocks."""
    scenarios = []
    def add(name, frame, expected):
        validate_frame(frame, contract)
        exact(expected, contract["outputs"], f"{name} outputs")
        windows = []
        for port, value in expected.items():
            spec = contract["outputs"][port]
            value_valid(value, spec, port)
            window = {"output": port, "from_s": 0, "to_s": 0}
            if spec["type"] == "real":
                window.update(of=value, within={"atoly": MATRIX_ATOLY})
            else:
                window["equals"] = value
            windows.append(window)
        scenarios.append({"name": name, "inputs": frame, "expect": windows})

    if row["id"] == "G36-05-03-ZONE-STATE":
        for i, (h, c) in enumerate(itertools.product((0., 1e-12, .4, 1.), repeat=2)):
            # Truth-table interpretation of 5.3.5 on the admitted domain.
            state = "heating" if h != 0 and c == 0 else "cooling" if c != 0 and h == 0 else "deadband"
            add(f"state-matrix-{i}", {"heating_loop": h, "cooling_loop": c},
                {"heating": state == "heating", "cooling": state == "cooling", "deadband": state == "deadband", "loop_conflict": h != 0 and c != 0})
    elif row["id"] == "G36-05-05-COOLING-AIRFLOW-SETPOINT":
        cases = itertools.product(range(1, 7), (False, True), (0., .5, 1.), ((0., 0.), (.2, 1.), (1., 1.)), (-.01, 0., .01))
        for i, (mode, cooling, loop, limits, delta) in enumerate(cases):
            low, high = limits
            minimum = low if mode == 1 else 0.
            maximum = high if mode in (1, 2, 3) else 0.
            value = (1 - loop) * minimum + loop * maximum if cooling and delta <= 0 else minimum
            add(f"airflow-matrix-{i}", {"group_mode": mode, "cooling": cooling, "cooling_loop": loop,
                "occupied_min_flow": low, "cooling_max_flow": high, "supply_temperature": 295. + delta, "zone_temperature": 295.},
                {"active_min_flow": minimum, "active_max_flow": maximum, "airflow_setpoint": value, "warm_supply_air": delta > 0})
    else:
        raise InvalidReference("new reference class needs an explicit matrix oracle")
    vectors = {"schema": "oce/vectors/v1", "clock": {"step_s": 1., "horizon_s": 0.}, "scenarios": scenarios}
    # Only this auxiliary single-tick oracle used a fixed Real tolerance. The shipped
    # vectors and their receipts are exact. Preserve both the formula and the band here.
    if row["id"] == "G36-05-05-COOLING-AIRFLOW-SETPOINT":
        vectors["envelope"] = "aligned-grid"
    return vectors


def replay_matrix(oce: Path, directory: Path, row: dict, contract: dict) -> dict:
    with tempfile.TemporaryDirectory() as temporary:
        vectors = Path(temporary) / "matrix.json"
        matrix = matrix_vectors(row, contract)
        vectors.write_text(json.dumps(matrix, allow_nan=False))
        result = subprocess.run([oce, "verify", vectors, "--subject", directory / "graph.cxf.jsonld"],
                                capture_output=True, timeout=120, check=False)
        output, errors = (text.decode(errors="replace") for text in (result.stdout, result.stderr))
        require(result.returncode == 0, f"{row['id']}: matrix replay failed: {output} {errors}")
        cases = len(matrix["scenarios"])
        try:
            receipt = read_vector_receipt(decode_receipt(result.stdout))
            covered = (receipt.scenarios_passed == receipt.executed_frames() == cases
                       and receipt.passed_instants() == cases * len(contract["outputs"]))
        except UnreadableReceipt as error:
            raise InvalidReference(f"{row['id']}: the matrix receipt {error}") from error
        require(covered, f"{row['id']}: matrix receipt did not cover every case and output")
        return receipt.totals


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oce", type=Path, help="pinned oce binary; enables supplemental matrix replay")
    parser.add_argument("--report", type=Path, help="write software evidence summary, never deployment eligibility")
    args = parser.parse_args()
    errors = validate_catalog(REPO)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    report = {"status": "reference-only", "production_deployment_qualified": False, "matrices": []}
    try:
        rows = catalog_rows(REPO)
        require(not args.oce or bool(rows), "reference catalog is empty: no engine replay was performed")
        for row in rows:
            item = {"id": row["id"], "engine_replay": "not-run"}
            if args.oce:
                item["totals"] = replay_matrix(args.oce.resolve(), REPO / row["path"], row, validate_bundle(REPO, row))
                item["engine_replay"] = "passed"
            report["matrices"].append(item)
        print(json.dumps(report, indent=2))
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    except (InvalidReference, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Verify every registered bundle with pinned oce, without updating its evidence.

Then replay each rule whose card states a smallest value for a divisor (parameter_limits.py).
"""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools.lint.fault_bundle import (
    NAMESPACE,
    UPDATE,
    check_parameters,
    check_stamp_fields,
    parameter_value,
    read_card,
    read_graph,
    same_value,
)
from tools.lint.parameter_limits import verify_limits
from tools.lint.registry import read_rows
from tools.lint.vector_receipt import (
    UnreadableReceipt,
    decode_receipt,
    read_vector_receipt,
    receipt_bytes,
)

OCE = Path("target/gate/oce-tools/bin/oce")
# oce emit qualifies both block classes and enum member values with this Modelica path.
OBC_PATH = "Buildings.Controls.OBC."


def catalog_defaults(oce: Path) -> dict:
    catalog = json.loads(subprocess.check_output([oce, "catalog", "--json"]))
    defaults = {}
    for row in catalog["classes"]:
        parameters = {}
        for param in row["parameters"] or []:
            default = param["default"]
            if default["kind"] == "member":
                member = f"{OBC_PATH}{param['enumeration']}.{default['value']}"
                default = {**default, "value": member}
            parameters[param["name"]] = default
        defaults[row["class_path"]] = parameters
    return defaults


def check_default_bindings(directory: Path, card: dict, defaults: dict) -> None:
    sequence = directory.name.lower().replace("-", "_")
    root, nodes = read_graph(directory / "graph.cxf.jsonld", sequence)
    named = check_parameters(card["params"], root["@id"], nodes)
    by_id = {node["@id"]: node for node in nodes}
    for block in nodes:
        bindings = block.get("S231:hasParameter", [])
        if block is root or not bindings:
            continue
        class_path = block["@type"].removeprefix(f"http://example.org#{OBC_PATH}")
        if class_path not in defaults:
            raise ValueError(
                f"{block['@id']}: class {class_path!r} missing from pinned oce catalog (G-10)"
            )
        for ref in bindings:
            node_id = ref["@id"]
            if node_id in named:
                continue
            param = node_id.removeprefix(block["@id"] + ".")
            if param not in defaults[class_path]:
                raise ValueError(
                    f"{node_id}: parameter {param!r} missing from pinned catalog class {class_path!r} (G-10)"
                )
            default = defaults[class_path][param]
            # Neither a required binding nor a derived expression has a literal default.
            if default["kind"] in ("required", "derived"):
                continue
            if same_value(default["value"], parameter_value(by_id[node_id])):
                raise ValueError(
                    f"{node_id}: class default assigned but absent from card params (G-10)"
                )


def emit_command(oce: Path, source: Path, target: Path) -> list:
    return [oce, "emit", source, "--namespace", NAMESPACE, "-o", target]


def verify_command(oce: Path, status: str, out: Path) -> list:
    """The verified bar (V-3), or a plain run for a draft."""
    bar = [] if status == "draft" else ["--require-mutants-caught"]
    subject = ["--subject", "graph.cxf.jsonld"]
    return [oce, "verify", "vectors.json", *subject, *bar, "--out", out]


def verify_bundle(
    oce: Path, directory: Path, status: str, defaults: dict | None
) -> tuple[int, int]:
    """Rebuild into scratch; never refresh the evidence being checked."""
    card, _ = read_card(directory)
    if card["status"] != status or ("verified" in card) != (status != "draft"):
        raise ValueError("card status or stamp presence disagrees with the registry")
    with TemporaryDirectory() as temporary:
        scratch = Path(temporary)
        sources = [Path("graph.oce")]
        sources.extend(
            path.relative_to(directory)
            for path in sorted(directory.glob("mutants/*.oce"))
        )
        for source in sources:
            subprocess.run([oce, "fmt", "--check", source], cwd=directory, check=True)
            subprocess.run([oce, "validate", source], cwd=directory, check=True)
            emitted = scratch / "emitted.cxf.jsonld"
            subprocess.run(
                emit_command(oce, source, emitted), cwd=directory, check=True
            )
            committed = source.with_suffix(".cxf.jsonld")
            if emitted.read_bytes() != (directory / committed).read_bytes():
                raise ValueError(f"{committed}: differs from oce emit; {UPDATE}")

        if defaults is not None:
            check_default_bindings(directory, card, defaults)
        command = verify_command(oce, status, scratch)
        if status != "draft":
            content_id = subprocess.check_output(
                [oce, "id", "graph.cxf.jsonld"], cwd=directory, text=True
            ).strip()
            if content_id != card["verified"]["content_id"]:
                raise ValueError(
                    f"card.md: verified.content_id differs from oce id; {UPDATE}"
                )
        print(f"{directory.name}: oce {' '.join(command[1:-2])}", flush=True)
        subprocess.run(command, cwd=directory, check=True)
        if status != "draft":
            try:
                committed = receipt_bytes(directory / "receipt.json")
            except UnreadableReceipt as error:
                raise ValueError(f"receipt.json: {error}; {UPDATE}") from error
        try:
            fresh = receipt_bytes(scratch / "receipt.json")
            if status != "draft" and fresh != committed:
                raise ValueError(f"receipt.json: differs from oce verify; {UPDATE}")
            receipt = read_vector_receipt(decode_receipt(fresh))
        except UnreadableReceipt as error:
            raise ValueError(f"the receipt of oce verify {error}") from error
        if status != "draft":
            check_stamp_fields(receipt, card["verified"])
        return receipt.scenarios_passed, receipt.mutants.caught if receipt.mutants else 0


def verify(root: Path) -> None:
    report = root / "target/gate/verification-coverage.txt"
    report.unlink(missing_ok=True)
    bundles = read_rows(root)
    faults = [row for row in bundles if row["kind"] == "fault"]
    routines = [row for row in bundles if row["kind"] == "routine"]
    rows = [(Path(row["path"]), row["status"]) for row in bundles]
    paths = {path for path, _ in rows}
    if len(paths) != len(rows) or len({r["id"].lower() for r in bundles}) != len(
        rows
    ):
        raise ValueError("duplicate bundle in a registry")
    authored = {
        marker.parent.relative_to(root)
        for pattern in ("faults/**/graph.oce", "routines/**/graph.oce")
        for marker in root.glob(pattern)
        if marker.is_file()
    }
    findings = [f"{p}: unregistered bundle" for p in sorted(authored - paths)]

    scenarios = mutants = 0
    defaults = catalog_defaults(root / OCE)
    for path, status in rows:
        if path not in authored:
            findings.append(f"{path}: missing graph.oce")
            continue
        try:
            passed, caught = verify_bundle(
                root / OCE,
                root / path,
                status,
                defaults if path.parts[0] == "faults" else None,
            )
            scenarios += passed
            mutants += caught
        except subprocess.CalledProcessError as error:
            findings.append(
                f"{path}: oce {error.cmd[1]} exited with status {error.returncode}"
            )
        except OSError as error:
            detail = error.strerror or str(error)
            if error.filename:
                file = Path(error.filename)
                label = (
                    file.relative_to(root) if file.is_relative_to(root) else file.name
                )
                detail = f"{label}: {detail}"
            findings.append(f"{path}: {detail}")
        except (KeyError, ValueError, TypeError, yaml.YAMLError) as error:
            findings.append(f"{path}: {error}")
    if not findings:
        # A card and a graph that agree, and a stamp that holds, are what this check stands on.
        limits, findings = verify_limits(
            root, root / OCE, [Path(row["path"]) for row in faults]
        )
    if findings:
        raise ValueError("\n".join(findings))
    result = (
        f"oce verify: {len(faults)} registered faults, {len(routines)} reference routines; "
        f"{scenarios} scenarios passed, {mutants} mutants caught"
    )
    print("\n".join([*limits, result]))
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join([result, *limits[-1:]]) + "\n")


if __name__ == "__main__":
    try:
        verify(ROOT)
    except (
        OSError,
        KeyError,
        ValueError,
        TypeError,
        yaml.YAMLError,
        subprocess.CalledProcessError,
    ) as error:
        sys.exit(f"verification coverage: {error}")

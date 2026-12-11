"""Verify every registered bundle with pinned oce, without updating its evidence."""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools.lint.fault_bundle import NAMESPACE, check_stamp_fields, read_card
from tools.lint.registry import read_rows

OCE = Path("target/gate/oce-tools/bin/oce")


def verify_bundle(oce: Path, directory: Path, status: str) -> tuple[int, int]:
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
                [oce, "emit", source, "--namespace", NAMESPACE, "-o", emitted],
                cwd=directory,
                check=True,
            )
            committed = source.with_suffix(".cxf.jsonld")
            if emitted.read_bytes() != (directory / committed).read_bytes():
                raise ValueError(f"{committed}: differs from oce emit")

        command = ["verify", "vectors.json", "--subject", "graph.cxf.jsonld"]
        if status != "draft":
            content_id = subprocess.check_output(
                [oce, "id", "graph.cxf.jsonld"], cwd=directory, text=True
            ).strip()
            if content_id != card["verified"]["content_id"]:
                raise ValueError("card.md: verified.content_id differs from oce id")
            command.append("--require-mutants-caught")
        print(f"{directory.name}: oce {' '.join(command)}", flush=True)
        subprocess.run([oce, *command, "--out", scratch], cwd=directory, check=True)
        fresh = (scratch / "receipt.json").read_bytes()
        receipt = json.loads(fresh)
        if status != "draft":
            committed = directory / "receipt.json"
            if fresh != committed.read_bytes():
                raise ValueError("receipt.json: differs from oce verify")
            check_stamp_fields(receipt, card["verified"])
        body = receipt["body"]
        caught = body["mutants"]["caught"] if "mutants" in body else 0
        return body["totals"]["scenarios"]["pass"], caught


def verify(root: Path) -> None:
    report = root / "target/gate/verification-coverage.txt"
    report.unlink(missing_ok=True)
    faults = read_rows(root, "faults/registry.json", "rules")
    routines = read_rows(root, "routines/registry.json", "routines")
    rows = [(Path("faults", row["family"], row["id"]), row["status"]) for row in faults]
    rows.extend((Path("routines", row["directory"]), row["status"]) for row in routines)
    paths = {path for path, _ in rows}
    if len(paths) != len(rows) or len({r["id"] for r in faults + routines}) != len(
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
    for path, status in rows:
        if path not in authored:
            findings.append(f"{path}: missing graph.oce")
            continue
        try:
            passed, caught = verify_bundle(root / OCE, root / path, status)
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
    if findings:
        raise ValueError("\n".join(findings))
    result = (
        f"oce verify: {len(faults)} registered faults, {len(routines)} reference routines; "
        f"{scenarios} scenarios passed, {mutants} mutants caught"
    )
    print(result)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(result + "\n")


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

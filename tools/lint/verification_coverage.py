"""Check both registries against inherited replay results and run oce on the other bundles."""

import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from fault_bundle import NAMESPACE, lint_fault

ROOT = Path(__file__).resolve().parents[2]
OCE = Path("target/gate/oce-tools/bin/oce")


def verify_converted(oce: Path, directory: Path, status: str) -> None:
    """Rebuild into scratch; never refresh the evidence being checked."""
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
            committed = directory / source.with_suffix(".cxf.jsonld")
            if emitted.read_bytes() != committed.read_bytes():
                raise ValueError(f"{committed}: differs from oce emit")

        command = ["verify", "vectors.json", "--subject", "graph.cxf.jsonld"]
        if status != "draft":
            command.append("--require-mutants-caught")
        print(f"{directory.name}: oce {' '.join(command)}", flush=True)
        subprocess.run([oce, *command, "--out", scratch], cwd=directory, check=True)
        if status != "draft":
            committed = directory / "receipt.json"
            if (scratch / "receipt.json").read_bytes() != committed.read_bytes():
                raise ValueError(f"{committed}: differs from oce verify")
            content_id = subprocess.check_output(
                [oce, "id", "graph.cxf.jsonld"], cwd=directory, text=True
            ).strip()
            if content_id != json.loads(committed.read_bytes())["content_id"]:
                raise ValueError(f"{committed}: content_id differs from oce id")


def verify(root: Path) -> None:
    faults = json.loads((root / "faults/registry.json").read_bytes())["rules"]
    routines = json.loads((root / "routines/registry.json").read_bytes())["routines"]
    routine_paths = {row["id"]: Path("routines", row["directory"]) for row in routines}
    rows = [(Path("faults", row["family"], row["id"]), row["status"]) for row in faults]
    rows.extend((routine_paths[row["id"]], row["status"]) for row in routines)
    statuses = dict(rows)
    if len(statuses) != len(rows) or len(routine_paths) != len(routines):
        raise ValueError("duplicate bundle in a registry")

    # Use the old tools' actual results, not a second implementation of their discovery rules.
    log = (root / "target/gate/verify-all.log").read_text().splitlines()
    if not log or log[-1] not in (
        "all scenarios passed",
        "no unconverted fault scenarios were tested",
    ):
        raise ValueError("inherited fault replay did not finish successfully")
    inherited = [Path(line) for line in log if line.startswith("faults/")]
    # Supplemental routine matrices are not registered bundles and never count here.

    converted = sorted(
        marker.parent.relative_to(root)
        for pattern in ("faults/*/*/graph.oce", "routines/g36/**/graph.oce")
        for marker in root.glob(pattern)
        if marker.is_file()
    )
    coverage = Counter(inherited + converted)
    findings = []
    for path in sorted(statuses.keys() | coverage.keys()):
        if path not in statuses:
            findings.append(f"{path}: verifier found an unregistered bundle")
        elif coverage[path] != 1:
            findings.append(
                f"{path}: covered {coverage[path]} times; expected exactly once"
            )
    if findings:
        raise ValueError("\n".join(findings))

    for path in converted:
        directory = root / path
        try:
            if path.parts[0] == "faults":
                lint_fault(directory, statuses[path])
            verify_converted(root / OCE, directory, statuses[path])
        except (
            OSError,
            KeyError,
            ValueError,
            TypeError,
            subprocess.CalledProcessError,
        ) as error:
            raise ValueError(f"{path}: {error}") from error
    for family in sorted({row["family"] for row in faults}):
        prefix = Path("faults", family)
        print(
            f"{family}: {sum(path.parent == prefix for path in converted)} converted, "
            f"{sum(path.parent == prefix for path in inherited)} inherited"
        )
    result = (
        f"verifier coverage: {len(rows)} registry rows; {len(inherited)} inherited; "
        f"oce verify: {len(converted)} converted bundles"
    )
    if not converted:
        result += "; no oce scenarios executed"
    print(result)
    (root / "target/gate/verification-coverage.txt").write_text(result + "\n")


if __name__ == "__main__":
    try:
        verify(ROOT)
    except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"verification coverage: {error}")

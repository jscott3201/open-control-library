"""Check both registries against inherited replay results and run oce on the other bundles."""

import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OCE = Path("target/gate/oce-tools/bin/oce")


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
    report = json.loads((root / "target/g36-reference-results.json").read_bytes())
    for item in report["routines"]:
        if item["engine_replay"] != "passed":
            raise ValueError(f"{item['id']}: inherited routine replay did not pass")
        inherited.append(routine_paths[item["id"]])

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
        command = [
            str(root / OCE),
            "verify",
            "vectors.json",
            "--subject",
            "graph.cxf.jsonld",
        ]
        if statuses[path] != "draft":
            command.append("--require-mutants-caught")
        print(f"{path}: oce {' '.join(command[1:])}", flush=True)
        subprocess.run(command, cwd=root / path, check=True)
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

"""Observe the identifier limit of the recorded pinned engine."""

import json
import subprocess

from tools.dataset_harness.harness import ENGINE_PIN, REPO, verifier_digest


def accepts(size):
    name = "A" * size
    document = (
        f"sequence probe\nderived_from none\nin {name} : Boolean\nout y : Boolean\n"
        f"block invert = CDL.Logical.Not\n{name} -> invert.u\ninvert.y -> y\n"
    )
    result = subprocess.run(
        [REPO / "target/gate/oce-tools/bin/oce", "validate", "--from", "text", "-"],
        input=document,
        text=True,
        capture_output=True,
        timeout=15,
        check=False,
    )
    report = json.loads(result.stdout)
    if report["command"] == "validate" and report["errors"] == []:
        if result.returncode == 0 and report["ok"] and not report["findings"]:
            return True
        if (
            result.returncode == 1
            and not report["ok"]
            and any(
                finding["code"] == "invalid-name" and finding["subject"] == name
                for finding in report["findings"]
            )
            and all(
                f" {size} bytes long" in finding["detail"]
                for finding in report["findings"]
            )
        ):
            return False
    raise ValueError(f"unexpected oce result for {size} bytes: {report}")


def probe_limit():
    # Verify the binary and ENGINE_PIN against record_build.py.
    verifier_digest(None)
    sizes = (64, 65, 128, 129)
    results = [accepts(size) for size in sizes]
    if results not in ([True, False, False, False], [True, True, True, False]):
        raise ValueError(f"unexpected probe results: {results}")
    limit = max(size for size, ok in zip(sizes, results, strict=True) if ok)
    observations = ", ".join(
        f"{size} {'accepted' if ok else 'refused'}"
        for size, ok in zip(sizes, results, strict=True)
    )
    print(f"oce {ENGINE_PIN[:8]}: {observations}; input limit {limit} bytes")
    return limit

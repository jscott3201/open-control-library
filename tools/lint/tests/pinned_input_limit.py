"""Engine-only gate step, outside normal discovery (the lint job has no oce)."""

import json
import subprocess
import unittest
from unittest import mock

from tools.dataset_harness.harness import ENGINE_PIN, REPO, verifier_digest
from tools.lint.brick_inputs import check_length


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


class PinnedInputLimit(unittest.TestCase):
    def test_unrelated_finding_invalidates_length_refusal(self):
        report = {
            "command": "validate",
            "ok": False,
            "errors": [],
            "findings": [
                {
                    "code": "invalid-name",
                    "subject": "A" * 65,
                    "detail": "name is 65 bytes long",
                },
                {
                    "code": "empty-sequence",
                    "subject": "sequence",
                    "detail": "no blocks",
                },
            ],
        }
        with mock.patch.object(subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 1, json.dumps(report))
            with self.assertRaisesRegex(ValueError, "unexpected oce result"):
                accepts(65)

    def test_identifier_limit(self):
        verifier_digest(
            None
        )  # Verify the binary and ENGINE_PIN against record_build.py.
        sizes = (64, 65, 128, 129)
        results = [accepts(size) for size in sizes]
        self.assertIn(results, ([True, False, False, False], [True, True, True, False]))
        limit = max(size for size, ok in zip(sizes, results, strict=True) if ok)
        observations = ", ".join(
            f"{size} {'accepted' if ok else 'refused'}"
            for size, ok in zip(sizes, results, strict=True)
        )
        print(f"oce {ENGINE_PIN[:8]}: {observations}; input limit {limit} bytes")
        check_length("A" * limit, limit)
        with self.assertRaises(ValueError):
            check_length("A" * (limit + 1), limit)

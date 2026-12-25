"""Engine-only gate step, outside normal discovery (the lint job has no oce).

Shows on the pinned `oce` that `tools/lint/checked_replay.py` catches a refused frame. The fixture
rule DIV-0001 divides by an input, and one of its two scenarios takes that input to zero. The
pinned `oce verify` passes the rule, and the Checked replay fails it and names the frame.

It goes away with that script (jscott3201/open-control-engine#1279).
"""

import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.lint import checked_replay
from tools.lint.fault_bundle import NAMESPACE

ROOT = Path(__file__).resolve().parents[3]
OCE = ROOT / checked_replay.OCE
FIXTURE = ROOT / "tools/lint/tests/fixtures/checked_replay/DIV-0001"
BUNDLE = Path("faults/div/DIV-0001")


class PinnedCheckedReplay(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.bundle = self.root / BUNDLE
        shutil.copytree(FIXTURE, self.bundle)
        row = {"id": "DIV-0001", "kind": "fault", "path": str(BUNDLE)}
        (self.root / "registry.json").write_text(json.dumps({"bundles": [row]}))
        self.oce("emit", "graph.oce", "--namespace", NAMESPACE, "-o", "graph.cxf.jsonld")

    def oce(self, *args: str) -> dict:
        result = subprocess.run([OCE, *args], cwd=self.bundle, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def step(self) -> tuple[int, list[str]]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            status = checked_replay.main(self.root, OCE)
        print(out.getvalue(), end="")
        return status, out.getvalue().splitlines()

    def test_a_division_by_zero_passes_verify_and_fails_the_step(self):
        receipt = self.oce("verify", "vectors.json", "--subject", "graph.cxf.jsonld")
        self.assertTrue(receipt["passed"])
        self.assertEqual(
            self.step(),
            (
                1,
                [
                    "faults/div/DIV-0001: scenario divisor_reaches_zero: frame 2 at 120.0 s refused "
                    "(Numeric, a result that is not finite); 2 of 6 frames refused",
                    "checked replay: FAILED, 1 finding(s) in 1 fault bundles, 2 scenarios, 12 frames",
                ],
            ),
        )

    def test_the_same_rule_passes_while_its_divisor_stays_above_zero(self):
        path = self.bundle / "vectors.json"
        vectors = json.loads(path.read_text())
        vectors["scenarios"].pop()
        path.write_text(json.dumps(vectors))
        self.assertEqual(
            self.step(),
            (
                0,
                [
                    "oce replay in Checked execution: 1 fault bundles, 1 scenarios, 6 frames, "
                    "none refused"
                ],
            ),
        )

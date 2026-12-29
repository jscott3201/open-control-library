"""Engine-only gate step, outside normal discovery (the lint job has no oce).

Shows that `oce verify` fails when only the Checked run fails (SCHEMA.md, X-5). The fixture
`fixtures/checked_refusal/` divides a load by a capacity and compares the quotient with 1. When the
capacity reaches 0 the quotient is an infinity: Reference execution carries it on and the output
stays right, and Checked execution, the default on a host, refuses the frame. The step emits and
verifies the fixture in a scratch folder, with the commands the gate runs on a draft. It also
fails when the fixture no longer passes in Reference, because the exit status would then prove
nothing about Checked. The run of a stamped bundle also has `--require-mutants-caught`. This one
leaves it out on purpose: the fixture lists no mutant, and with the option that alone would fail it.
"""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.lint.fault_bundle import check_runs
from tools.lint.vector_receipt import read_vector_receipt
from tools.lint.verification_coverage import OCE, ROOT, emit_command, verify_command

FIXTURE = Path(__file__).resolve().parent / "fixtures/checked_refusal"
CONTROL = "capacity_stays_positive"
REFUSED = "capacity_reaches_zero"


class CheckedRefusal(unittest.TestCase):
    def test_bundle_that_only_checked_execution_refuses_fails(self):
        with tempfile.TemporaryDirectory() as temporary:
            bundle = Path(temporary) / "bundle"
            shutil.copytree(FIXTURE, bundle)
            emit = emit_command(ROOT / OCE, Path("graph.oce"), Path("graph.cxf.jsonld"))
            subprocess.run(emit, cwd=bundle, check=True, stdout=subprocess.DEVNULL)
            verify = verify_command(ROOT / OCE, "draft", bundle)
            result = subprocess.run(verify, cwd=bundle, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            report = json.loads(result.stdout)
            receipt = json.loads((bundle / "receipt.json").read_bytes())
            clock = json.loads((bundle / "vectors.json").read_bytes())["clock"]

        body = receipt["body"]
        self.assertEqual(
            {row["name"]: (row["reference_status"], row["status"]) for row in body["scenarios"]},
            {CONTROL: ("pass", "pass"), REFUSED: ("pass", "fail")},
            "the fixture must pass in Reference and fail in Checked alone",
        )
        self.assertEqual(body["totals"]["failures"], 0)
        [refusal] = report["checked_refusals"]
        expected = {
            "scenario": REFUSED,
            "t": 180.0,
            "refusal": "numeric",
            "value": "positive-infinity",
            "block": "CDL.Reals.Divide",
        }
        self.assertEqual({key: refusal[key] for key in expected}, expected)
        # The bundle lint refuses that receipt too, and names the run that failed.
        with self.assertRaisesRegex(
            ValueError, f"the checked run of scenario '{REFUSED}' refused a frame .V-5"
        ):
            check_runs(read_vector_receipt(receipt), [CONTROL, REFUSED], clock)


if __name__ == "__main__":
    unittest.main()

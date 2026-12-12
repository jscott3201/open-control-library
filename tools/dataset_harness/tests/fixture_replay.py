"""Gate-only integration check: requires the freshly installed pinned engine."""

import json
import unittest

from tools.dataset_harness import harness


class FixtureReplay(unittest.TestCase):
    def test_synthetic_fpu(self):
        output = harness.REPO / "target/gate/dataset.json"
        self.assertEqual(
            harness.main(
                [
                    "replay",
                    "--adapter",
                    "lbl-fpu",
                    "--dataset",
                    "tools/dataset_harness/tests/fixtures/lbl_fpu_tiny",
                    "--rules",
                    "FPB-0001,FPB-0002,FPB-0003,FPB-0004,FPB-0005,FPB-0006",
                    "--output",
                    str(output),
                ]
            ),
            0,
        )
        document = json.loads(output.read_text())
        self.assertEqual(document["schema"], "cxf-library/dataset-validation/v1")
        execution = document["execution"]
        self.assertEqual(execution["engine_source_revisions"], [harness.ENGINE_PIN])
        self.assertEqual(execution["verifier"]["mode"], "pinned")
        summary = document["summary"]
        self.assertEqual(summary["results"], 12)
        self.assertEqual(summary["fault_free_alarm_samples"], 0)
        self.assertEqual(summary["target_declared_rule_case_pairs"], 1)
        self.assertEqual(summary["target_detected_rule_case_pairs"], 1)
        print("Synthetic FPU:", summary)

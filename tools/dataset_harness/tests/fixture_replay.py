"""Gate-only integration check: requires the freshly installed pinned engine."""

import json
import unittest

from jsonschema import Draft202012Validator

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
                    "FPB-0002,FPB-0003,FPB-0004,FPB-0005,FPB-0006,FPB-0007,FPB-0008",
                    "--output",
                    str(output),
                ]
            ),
            0,
        )
        document = json.loads(output.read_text())
        schema = harness.REPO / "tools/dataset_harness/result.schema.json"
        Draft202012Validator(json.loads(schema.read_text())).validate(document)
        self.assertEqual(document["schema"], "cxf-library/dataset-validation/v1")
        execution = document["execution"]
        self.assertEqual(execution["engine_source_revisions"], [harness.ENGINE_PIN])
        self.assertEqual(execution["verifier"]["mode"], "pinned")
        summary = document["summary"]
        self.assertEqual(summary["results"], 14)
        self.assertEqual(summary["evaluable_samples"], 154)
        self.assertEqual(summary["fault_free_evaluable_samples"], 28)
        self.assertEqual(summary["fault_free_alarm_samples"], 0)
        self.assertEqual(summary["target_declared_rule_case_pairs"], 1)
        self.assertEqual(summary["target_evaluable_rule_case_pairs"], 1)
        self.assertEqual(summary["target_detected_rule_case_pairs"], 1)
        self.assertEqual(summary["median_detection_latency_s"], 900.0)
        print("Synthetic FPU:", summary)

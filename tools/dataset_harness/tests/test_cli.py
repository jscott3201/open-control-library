from __future__ import annotations

import contextlib
import csv
import hashlib
import io
import json
import shutil
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from jsonschema import Draft202012Validator

from tools.dataset_harness import harness

TEST_ROOT = Path(__file__).parent
FIXTURE = TEST_ROOT / "fixtures" / "lbl_fpu_tiny"
FAKE_VERIFIER = TEST_ROOT / "fake_verifier.py"


def tree_fingerprint(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(item for item in root.rglob("*") if item.is_file()):
        digest.update(path.relative_to(root).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


class RuleIdentityTests(unittest.TestCase):
    def test_invalid_pinned_tool_output_is_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo = Path(temporary)
            binary = repo / "target/gate/oce-tools/bin/oce"
            binary.parent.mkdir(parents=True)
            binary.touch()
            build = {"revision": harness.ENGINE_PIN, "sha256": hashlib.sha256(b"").hexdigest()}
            binary.with_suffix(".build.json").write_text(json.dumps(build))
            with (
                mock.patch.object(harness, "REPO", repo),
                mock.patch.object(
                    harness.subprocess,
                    "run",
                    return_value=types.SimpleNamespace(stdout="invalid\n"),
                ),
                self.assertRaisesRegex(harness.DatasetError, "invalid content id"),
            ):
                harness.rule_content_id("FPB-0001")

    def test_stale_gate_binary_is_rejected_before_identification(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo = Path(temporary)
            binary = repo / "target/gate/oce-tools/bin/oce"
            binary.parent.mkdir(parents=True)
            binary.write_bytes(b"changed")
            build = {"revision": harness.ENGINE_PIN, "sha256": hashlib.sha256(b"original").hexdigest()}
            binary.with_suffix(".build.json").write_text(json.dumps(build))
            with (
                mock.patch.object(harness, "REPO", repo),
                mock.patch.object(harness.subprocess, "run") as run,
                self.assertRaisesRegex(harness.DatasetError, "does not match ENGINE_PIN"),
            ):
                harness.rule_content_id("FPB-0001")
            run.assert_not_called()

    def test_fallback_rejects_an_off_pin_checkout(self):
        with (
            tempfile.TemporaryDirectory() as temporary,
            mock.patch.object(harness, "REPO", Path(temporary)),
            mock.patch.object(harness.subprocess, "check_output", return_value="wrong\n"),
            self.assertRaisesRegex(harness.DatasetError, "differs from ENGINE_PIN"),
        ):
            harness.rule_content_id("FPB-0001")


class DatasetHarnessCliTests(unittest.TestCase):
    def setUp(self):
        identifier = mock.patch.object(
            harness, "rule_content_id", return_value="oce:canon1:" + "a" * 64
        )
        identifier.start()
        self.addCleanup(identifier.stop)

    def invoke(self, arguments: list[str]) -> tuple[int, str, str]:
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = harness.main(arguments)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_pinned_replay_rejects_wrong_build_or_changed_binary(self):
        with tempfile.TemporaryDirectory() as td, mock.patch.object(harness, "REPO", Path(td)):
            binary = Path(td) / "target/gate/oce-tools/bin/oce"
            binary.parent.mkdir(parents=True)
            binary.write_bytes(b"installed")
            for revision, digest in [
                ("wrong", hashlib.sha256(b"installed").hexdigest()),
                (harness.ENGINE_PIN, "wrong"),
            ]:
                binary.with_suffix(".build.json").write_text(json.dumps({"revision": revision, "sha256": digest}))
                with self.assertRaisesRegex(harness.DatasetError, "does not match ENGINE_PIN"):
                    harness.verifier_digest(None)

    def test_list_adapters_is_discoverable(self):
        code, stdout, stderr = self.invoke(["list-adapters"])
        self.assertEqual(code, 0, stderr)
        self.assertIn("lbl-fpu/v1", stdout)

    def test_inspect_supports_subtype_case_kind_and_date_filters(self):
        code, stdout, stderr = self.invoke(
            [
                "inspect",
                "--adapter",
                "lbl-fpu",
                "--dataset",
                str(FIXTURE),
                "--subtype",
                "parallel",
                "--case-kind",
                "fault-free",
                "--start",
                "2026-01-01",
                "--end",
                "2026-01-01",
            ]
        )
        self.assertEqual(code, 0, stderr)
        self.assertIn("pfpu_fault_free_tiny", stdout)
        self.assertNotIn("sfpu_restricted_fan_tiny", stdout)
        self.assertIn("mapping Supply_Air_Flow_Sensor: column='primary_cfm'", stdout)
        self.assertIn("inventory_evidence=", stdout)
        self.assertIn("gate point_valid:", stdout)

    def test_replay_invokes_trace_contract_and_writes_deterministic_schema(self):
        before = tree_fingerprint(FIXTURE)
        with tempfile.TemporaryDirectory() as temporary:
            output_root = Path(temporary)
            first = output_root / "first.json"
            second = output_root / "second.json"
            base = [
                "replay",
                "--adapter",
                "lbl-fpu",
                "--dataset",
                str(FIXTURE),
                "--rules",
                "FPB-0001,FPB-0004",
                "--verifier",
                str(FAKE_VERIFIER),
            ]
            code, stdout, stderr = self.invoke([*base, "--output", str(first)])
            self.assertEqual(code, 0, stderr)
            self.assertIn("wrote", stdout)
            code, _, stderr = self.invoke([*base, "--output", str(second)])
            self.assertEqual(code, 0, stderr)
            first_document = json.loads(first.read_text())
            second_document = json.loads(second.read_text())
            self.assertEqual(first_document, second_document)
            schema = json.loads((TEST_ROOT.parent / "result.schema.json").read_text())
            Draft202012Validator(schema).validate(first_document)
            self.assertEqual(first_document["schema"], "cxf-library/dataset-validation/v1")
            self.assertEqual(first_document["execution"]["verifier"]["mode"], "explicit-untrusted")
            self.assertEqual(first_document["execution"]["engine_source_revisions"], [])
            self.assertEqual(first_document["summary"]["results"], 4)
            self.assertEqual(first_document["summary"]["fault_free_alarm_samples"], 0)
            self.assertEqual(
                sorted(path.name for path in output_root.iterdir()),
                ["first.json", "second.json"],
                "all writes must stay in the selected output directory",
            )
        self.assertEqual(tree_fingerprint(FIXTURE), before, "replay must never modify source data")

    def test_missing_dataset_manifest_has_readable_exit_two(self):
        with tempfile.TemporaryDirectory() as temporary:
            code, _, stderr = self.invoke(["inspect", "--adapter", "lbl-fpu", "--dataset", temporary])
        self.assertEqual(code, 2)
        self.assertIn("missing", stderr)
        self.assertIn("lbl_fpu_manifest.json", stderr)

    def test_invalid_date_and_protected_output_fail_without_writing(self):
        code, _, stderr = self.invoke(
            [
                "inspect",
                "--adapter",
                "lbl-fpu",
                "--dataset",
                str(FIXTURE),
                "--start",
                "2026-99-99",
            ]
        )
        self.assertEqual(code, 2)
        self.assertIn("invalid date selector", stderr)

        protected_output = FIXTURE / "must-not-exist.json"
        code, _, stderr = self.invoke(
            [
                "replay",
                "--adapter",
                "lbl-fpu",
                "--dataset",
                str(FIXTURE),
                "--rules",
                "FPB-0001",
                "--verifier",
                str(FAKE_VERIFIER),
                "--output",
                str(protected_output),
            ]
        )
        self.assertEqual(code, 2)
        self.assertIn("must stay under the ignored target", stderr)
        self.assertFalse(protected_output.exists())

    def test_case_selectors_reject_unknown_and_duplicate_ids(self):
        for selector, message in [
            ("pfpu_fault_free_tiny,typo", "unknown case ids"),
            ("pfpu_fault_free_tiny,pfpu_fault_free_tiny", "contains duplicates"),
        ]:
            with self.subTest(selector=selector):
                code, _, stderr = self.invoke(
                    [
                        "inspect",
                        "--adapter",
                        "lbl-fpu",
                        "--dataset",
                        str(FIXTURE),
                        "--case",
                        selector,
                    ]
                )
                self.assertEqual(code, 2)
                self.assertIn(message, stderr)

    def test_target_detection_ignores_pre_fault_alarms(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "dataset"
            shutil.copytree(FIXTURE, root)
            manifest_path = root / "lbl_fpu_manifest.json"
            manifest = json.loads(manifest_path.read_text())
            manifest["cases"][1]["fault_start"] = "2026-01-02T00:05:00Z"
            manifest_path.write_text(json.dumps(manifest))
            adapter = harness.ADAPTERS["lbl-fpu"](root)
            loaded = adapter.load_case(adapter.cases[1])

            def pre_fault_trace(_verifier, _rule, _loaded, _inputs, indices, _expected_id):
                return [index <= 6 for index in range(len(indices))]

            with mock.patch.object(harness, "run_trace", side_effect=pre_fault_trace):
                result = harness.replay_case_rule(loaded, "FPB-0004", FAKE_VERIFIER)
            metrics = result["metrics"]
            self.assertGreater(metrics["alarm_samples"], 0)
            self.assertGreater(metrics["target_post_fault_evaluable_samples"], 0)
            self.assertGreater(metrics["target_post_fault_alarm_samples"], 0)
            self.assertEqual(metrics["target_post_fault_alarm_episodes"], 0)
            self.assertEqual(metrics["target_detected_rule_case_pairs"], 0)
            self.assertEqual(metrics["target_evaluable_rule_case_pairs"], 1)
            self.assertIsNone(metrics["median_detection_latency_s"])

    def test_malformed_or_unobserved_trace_is_refused(self):
        content_id = harness.rule_content_id("FPB-0001")
        output = {"path": "fpb_0001.yFault", "kind": "Boolean", "values": [True, False]}
        trace = {"times": [0.0, 60.0], "status": [0, 0], "outputs": [output]}
        valid = {"schema": "oce-report/1", "command": "replay", "ok": True, "content_id": content_id, "trace": trace}
        self.assertEqual(harness.observed_faults(valid, content_id, 2, 60), [True, False])
        variants = [[], {**valid, "content_id": "wrong"}, {**valid, "trace": None}, {**valid, "ok": False}]
        for field, bad_columns in [
            ("times", [None, [0], [0, 60, 120], [False, 60], [0, 30], [0, float("nan")]]),
            ("status", [None, [0], [0, False], [0, 1], [0, 2], [0, 3], [0, 4]]),
            (
                "outputs",
                [
                    None,
                    [],
                    [True],
                    [output, output],
                    [{**output, "path": "x.notyFault"}],
                    [{**output, "kind": "Real"}],
                    [{**output, "values": [True]}],
                    [{**output, "values": [1, 0]}],
                ],
            ),
        ]:
            variants.extend({**valid, "trace": {**trace, field: bad}} for bad in bad_columns)
        for payload in variants:
            with self.subTest(payload=payload), self.assertRaises(harness.DatasetError):
                harness.observed_faults(payload, content_id, 2, 60)

    def test_nonzero_exit_identifies_segment_and_rejects_report(self):
        adapter = harness.ADAPTERS["lbl-fpu"](FIXTURE)
        loaded = adapter.load_case(adapter.cases[0])
        with (
            mock.patch.object(harness.subprocess, "run", return_value=types.SimpleNamespace(returncode=1)),
            self.assertRaisesRegex(harness.DatasetError, "pfpu_fault_free_tiny__segment_0001.*exit 1"),
        ):
            harness.replay_case_rule(loaded, "FPB-0001", FAKE_VERIFIER)

    def test_gap_restarts_csv_clock_and_alarm_episode(self):
        adapter = harness.ADAPTERS["lbl-fpu"](FIXTURE)
        loaded = adapter.load_case(adapter.cases[0])
        windows = []

        def observed(_command, **kwargs):
            rows = list(csv.DictReader(kwargs["stdin"]))
            times = [int(row["time"]) for row in rows]
            windows.append(times)
            report = {
                "schema": "oce-report/1",
                "command": "replay",
                "ok": True,
                "content_id": harness.rule_content_id("FPB-0001"),
                "trace": {
                    "times": times,
                    "status": [0] * len(times),
                    "outputs": [{"path": "test.yFault", "kind": "Boolean", "values": [True] * len(times)}],
                },
            }
            kwargs["stdout"].write(json.dumps(report).encode())
            return types.SimpleNamespace(returncode=0)

        with (
            mock.patch.object(type(loaded), "evaluable_segments", return_value=[[0, 1], [3, 4, 5]]),
            mock.patch.object(harness.subprocess, "run", side_effect=observed),
        ):
            result = harness.replay_case_rule(loaded, "FPB-0001", FAKE_VERIFIER)
        self.assertEqual(windows, [[0, 60], [0, 60, 120]])
        self.assertEqual(result["metrics"]["alarm_episodes"], 2)

    def test_invalid_utf8_csv_has_clean_cli_error(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "dataset"
            shutil.copytree(FIXTURE, root)
            (root / "pfpu_fault_free.csv").write_bytes(b"\xff\xfe")
            code, _, stderr = self.invoke(
                [
                    "inspect",
                    "--adapter",
                    "lbl-fpu",
                    "--dataset",
                    str(root),
                    "--case",
                    "pfpu_fault_free_tiny",
                ]
            )
            self.assertEqual(code, 2)
            self.assertIn("codec can't decode", stderr)
            self.assertNotIn("Traceback", stderr)


if __name__ == "__main__":
    unittest.main()

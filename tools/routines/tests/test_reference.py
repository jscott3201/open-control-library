import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.lint import routine_bundle as bundle
from tools.routines import reference as r


class ReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = r.catalog_rows()
        cls.bundles = [(row, r.REPO / "routines" / row["directory"]) for row in cls.rows]
        cls.refs = [r.validate_bundle(r.REPO, row) for row in cls.rows]
        cls.vectors = [r.read_json(d / "vectors.json") for _, d in cls.bundles]

    def reject(self, function, *args):
        with self.assertRaises(r.InvalidReference):
            function(*args)

    def test_bundles_and_independent_matrices_validate(self):
        self.assertEqual(r.validate_catalog(), [])
        self.assertEqual(len(self.rows), 2)
        for row, contract, count in zip(self.rows, self.refs, (16, 324)):
            matrix = r.matrix_vectors(row, contract)
            self.assertEqual(len(matrix['scenarios']), count)
            self.assertEqual(len({s['name'] for s in matrix['scenarios']}), count)
            for case in matrix['scenarios']:
                self.assertEqual(len(case['expect']), 4)
                for exp in case['expect']:
                    if exp['output'] in ('active_min_flow', 'active_max_flow', 'airflow_setpoint'):
                        self.assertEqual(exp['within'], {'atoly': 1e-9})
                        self.assertIn('of', exp)
                    else:
                        self.assertIs(type(exp['equals']), bool)

    def test_deployments_remain_empty(self):
        value = r.read_json(r.REPO / "routines/generated-registry.json")
        self.assertEqual(value["deployments"], [])
        self.assertEqual({row["status"] for row in self.rows}, {"reference"})

    def test_missing_extra_and_invalid_input_values_are_rejected(self):
        frame = self.vectors[1]["scenarios"][0]["inputs"]
        for key, bad in (("cooling_loop", -1e-12), ("cooling_loop", 100),
                         ("cooling_loop", float("nan")), ("cooling_loop", float("inf")),
                         ("cooling_loop", 10**1000), ("cooling_loop", True),
                         ("cooling", 1), ("cooling", "false"), ("group_mode", 0),
                         ("group_mode", 7), ("group_mode", 1.0), ("group_mode", True),
                         ("occupied_min_flow", -1), ("occupied_min_flow", 1.1),
                         ("cooling_max_flow", 0.1), ("supply_temperature", -0.01),
                         ("zone_temperature", None)):
            with self.subTest(port=key, value=repr(bad)[:40]):
                self.reject(bundle.validate_frame, frame | {key: bad}, self.refs[1])
        for key in frame:
            bad = dict(frame); del bad[key]
            self.reject(bundle.validate_frame, bad, self.refs[1])
        self.reject(bundle.validate_frame, frame | {"undocumented": 1}, self.refs[1])

    def test_zero_tiny_positive_and_equal_limits_are_admissible(self):
        for h, c in ((0., -0.), (1e-12, 0.), (0., 1e-12), (1., 1.)):
            bundle.validate_frame(dict(heating_loop=h, cooling_loop=c), self.refs[0])
        frame = self.vectors[1]["scenarios"][0]["inputs"]
        bundle.validate_frame(frame | {"occupied_min_flow": 0., "cooling_max_flow": 0.}, self.refs[1])
        bundle.validate_frame(frame | {"occupied_min_flow": 1., "cooling_max_flow": 1.}, self.refs[1])

    def test_no_vacuous_or_partial_assertions(self):
        changes = (
            lambda v: v.update(scenarios=[]),
            lambda v: v["scenarios"][0].update(expect=[]),
            lambda v: v["scenarios"][0]["expect"].pop(),
            lambda v: v["scenarios"][0]["expect"].append(copy.deepcopy(v["scenarios"][0]["expect"][0])),
            lambda v: v["scenarios"][0]["expect"][0].update(from_s=0.1, to_s=0.2),
            lambda v: v["scenarios"][0]["expect"][0].update(from_s=1, to_s=2),
            lambda v: v["scenarios"][0]["expect"][0].update(output="unknown"),
            lambda v: v["scenarios"][0]["expect"][0].update(equals=1),
            lambda v: v["scenarios"][0]["expect"][0].update(tolerance=1),
            lambda v: v["scenarios"].append(copy.deepcopy(v["scenarios"][0])),
        )
        for i, change in enumerate(changes):
            with self.subTest(mutation=i):
                value = copy.deepcopy(self.vectors[0]); change(value)
                self.reject(bundle.validate_vectors, value, self.refs[0])

    def test_expectation_that_carries_a_tolerance_is_rejected_as_an_unexpected_key(self):
        expectation = self.vectors[1]["scenarios"][0]["expect"][0]
        self.assertEqual(self.refs[1]["outputs"][expectation["output"]]["type"], "real")
        bundle.validate_vectors(self.vectors[1], self.refs[1])
        for tolerance in (1e-9, 0, 1e-6, 1, 1e308):
            with self.subTest(tolerance=tolerance):
                value = copy.deepcopy(self.vectors[1])
                value["scenarios"][0]["expect"][0]["tolerance"] = tolerance
                with self.assertRaisesRegex(
                        r.InvalidReference,
                        r"expectation: keys must be exactly output, from_s, to_s, equals \(unexpected tolerance\)"):
                    bundle.validate_vectors(value, self.refs[1])

    def test_clock_and_schedule_boundaries(self):
        for clock in ({"step_s": 0, "horizon_s": 2}, {"step_s": 1, "horizon_s": -1},
                      {"step_s": 1, "horizon_s": 1.5}, {"step_s": 1, "horizon_s": 10001},
                      {"step_s": float("nan"), "horizon_s": 2}):
            value = copy.deepcopy(self.vectors[0]); value["clock"] = clock
            self.reject(bundle.validate_vectors, value, self.refs[0])
        schedules = ([], [{"t": 1, "value": 0.}], [{"t": 0, "value": 0.}, {"t": 0, "value": 1.}],
                     [{"t": 0, "value": 0.}, {"t": 0.5, "value": 1.}],
                     [{"t": 0, "value": 0.}, {"t": 3, "value": 1.}],
                     [{"t": 0, "value": 0.}, {"t": 2, "value": 1.}, {"t": 1, "value": 0.}])
        for schedule in schedules:
            value = copy.deepcopy(self.vectors[0]); value["scenarios"][0]["inputs"]["heating_loop"] = schedule
            self.reject(bundle.validate_vectors, value, self.refs[0])

    def test_later_software_limit_violation_is_rejected(self):
        value = copy.deepcopy(self.vectors[1])
        value["scenarios"][0]["inputs"]["occupied_min_flow"] = [{"t": 0, "value": .2}, {"t": 1, "value": 2.}]
        self.reject(bundle.validate_vectors, value, self.refs[1])

    def test_strict_json_and_path_handling(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); p = root / "input.json"
            for text in ('{"x":0,"x":1}', '{"x":NaN}', '{"x":Infinity}', '{"x":1e309}', '[]'):
                p.write_text(text)
                self.reject(r.read_json, p)
            for relative in ("", "/etc/passwd", "../outside", "g36//class", "g36/./class", "g36\\class", "g36/\nclass"):
                self.reject(r.safe_path, root, relative)
            (root / "escape").symlink_to(root.parent)
            self.reject(r.safe_path, root, "escape/other")

    def test_reference_row_cannot_claim_deployment_or_escape(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); (root / "routines").mkdir()
            registry = {"schema": r.REGISTRY_SCHEMA, "routines": [self.rows[0]]}
            for change in ({"status": "verified"}, {"directory": "../outside"}, {"id": "G36-SCOPE-05-03"}):
                value = copy.deepcopy(registry); value["routines"][0].update(change)
                (root / "routines/registry.json").write_text(json.dumps(value))
                self.reject(r.catalog_rows, root)
            value = copy.deepcopy(registry); value["routines"].append(value["routines"][0])
            (root / "routines/registry.json").write_text(json.dumps(value))
            self.reject(r.catalog_rows, root)

    def test_empty_catalog_does_not_claim_engine_replay(self):
        with patch.object(r, "validate_catalog", return_value=[]), \
             patch.object(r, "catalog_rows", return_value=[]), \
             patch.object(r.sys, "argv", ["reference.py", "--oce", "unused"]), \
             patch.object(r.sys, "stderr", new_callable=io.StringIO) as errors:
            self.assertEqual(r.main(), 1)
            self.assertIn("no engine replay was performed", errors.getvalue())


if __name__ == "__main__":
    unittest.main()

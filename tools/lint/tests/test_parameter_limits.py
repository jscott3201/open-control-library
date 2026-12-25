"""The second check must fail when a smallest value is unsafe or its scenario shows nothing.

A stand-in replaces `oce replay`, so these tests cover what the tool hands over and how it judges the
answer. The coverage check runs the same scenarios with the pinned oce.
"""

import copy
import csv
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from tools.lint import parameter_limits as limits

REPO = Path(__file__).resolve().parents[3]
FAULT = Path("faults/ahu/AHU-0006")
ORIGINAL = "oce:canon1:" + "a" * 64


class ParameterLimitTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        shutil.copytree(REPO / FAULT, self.root / FAULT)
        (self.root / "evidence").mkdir()
        shipped = json.loads((REPO / limits.SCENARIOS).read_bytes())
        self.entry = next(e for e in shipped["rules"] if e["id"] == "AHU-0006")
        self.write([self.entry])
        self.graph = json.loads((self.root / FAULT / "graph.cxf.jsonld").read_bytes())
        self.replayed = []
        self.floors = {"deltaOk.t": 2.7}
        self.refuse_at_zero = True
        self.raised_differs = True
        self.wrong_output = False
        self.altered = {}  # value of deltaOk.t -> parts of the answer to replace
        for owner, name, stand_in in (
            (limits, "replay", self.replay),
            (limits.subprocess, "check_output", self.oce_id),
        ):
            patcher = patch.object(owner, name, stand_in)
            patcher.start()
            self.addCleanup(patcher.stop)

    def write(self, rules, **extra):
        document = {"schema": limits.SCHEMA, "rules": rules, **extra}
        (self.root / limits.SCENARIOS).write_text(json.dumps(document))

    def write_params(self, change):
        card = self.root / FAULT / "card.md"
        _, front, body = card.read_text().split("---\n", 2)
        fields = yaml.safe_load(front)
        change(fields["params"])
        card.write_text("---\n" + yaml.safe_dump(fields) + "---\n" + body)

    def oce_id(self, command, *, cwd, text):
        self.assertEqual((command[1:], cwd), (["id", "graph.cxf.jsonld"], self.root / FAULT))
        return ORIGINAL + "\n"

    def replay(self, oce, graph, observations):
        """Answer as an engine would for the values in the copy, without computing anything."""
        self.assertFalse(graph.is_relative_to(self.root))
        nodes = json.loads(graph.read_bytes())["@graph"]
        changed = {
            new["@id"].removeprefix("urn:open-control-library:bundle:ahu_0006."): float(
                new["S231:value"]["@value"]
            )
            for old, new in zip(self.graph["@graph"], nodes, strict=True)
            if old != new
        }
        for old, new in zip(self.graph["@graph"], nodes, strict=True):
            self.assertEqual(
                {k: v for k, v in old.items() if k != "S231:value"},
                {k: v for k, v in new.items() if k != "S231:value"},
            )
        self.replayed.append(changed)
        with observations.open(newline="") as file:
            header, *rows = csv.reader(file)
        self.assertEqual(header, ["time", *self.entry["inputs"]])
        times = [float(row[0]) for row in rows]
        status, refusals = [0] * len(times), []
        if 0.0 in changed.values() and self.refuse_at_zero:
            status[-1] = 4
            refusals = [{"cause": "engine", "frame": len(times) - 1, "tag": 9}]
        values = copy.deepcopy(self.entry["expect"])
        # A value left as the graph ships it is not in `changed`, and each one is above its floor.
        raised = any(changed.get(path, float("inf")) > low for path, low in self.floors.items())
        if (raised and self.raised_differs) or self.wrong_output:
            values["yFault"][0] = not values["yFault"][0]
        answer = {
            "times": times,
            "status": status,
            "refusals": refusals,
            "outputs": [{"path": f"x.{name}", "values": row} for name, row in values.items()],
        }
        return answer | self.altered.get(changed.get("deltaOk.t"), {})

    def verify(self):
        return limits.verify_limits(self.root, Path("oce"), [FAULT])

    def refusal(self):
        _, findings = self.verify()
        self.assertEqual(len(findings), 1, findings)
        return findings[0]

    def test_the_value_and_both_controls_are_replayed_with_nothing_else_changed(self):
        lines, findings = self.verify()
        self.assertEqual(findings, [])
        self.assertEqual(self.replayed, [{"deltaOk.t": 2.7}, {"deltaOk.t": 0.0}, {}])
        for line, value in zip(lines[:3], ("2.7", "0.0", "6.0"), strict=True):
            self.assertIn(f"AHU-0006 ({ORIGINAL}) with delta_min = {value}: ", line)
        self.assertIn("1 divisors of 1 faults", lines[-1])

    def test_two_divisors_go_to_their_smallest_value_one_at_a_time_and_then_together(self):
        self.write_params(
            lambda params: params["oa_fraction_tolerance"].update(
                {"min": 0.1, "range_basis": "x"}
            )
        )
        self.floors["devBig.t"] = 0.1
        self.entry["refused_at_zero"]["oa_fraction_tolerance"] = 3780
        self.write([self.entry])
        self.assertEqual(self.verify()[1], [])
        self.assertEqual(
            self.replayed,
            [
                {"deltaOk.t": 2.7},
                {"devBig.t": 0.1},
                {"deltaOk.t": 2.7, "devBig.t": 0.1},
                {"deltaOk.t": 0.0, "devBig.t": 0.1},
                {"deltaOk.t": 2.7, "devBig.t": 0.0},
                {"devBig.t": 0.1},
                {"deltaOk.t": 2.7},
            ],
        )

    def test_a_frame_refused_at_the_smallest_value_is_a_finding(self):
        refused = [{"cause": "engine", "frame": 5, "tag": 9}]
        for part in ({"status": [0, 0, 0, 0, 0, 4], "refusals": refused}, {"times": [0.0]}):
            with self.subTest(part=part):
                self.altered = {2.7: part}
                self.assertRegex(self.refusal(), "delta_min = 2.7: the engine refused a frame")

    def test_only_a_result_that_is_not_finite_counts_as_reaching_the_division(self):
        for refusal in (
            {"cause": "engine", "frame": 5, "tag": 3},
            {"cause": "missing-input", "frame": 5, "slot": 0, "path": "x"},
        ):
            with self.subTest(refusal=refusal):
                self.altered = {0.0: {"refusals": [refusal]}}
                self.assertRegex(self.refusal(), "0.0: the scenario does not reach the division")

    def test_every_frame_before_the_refused_one_must_have_executed(self):
        for frame in (0, 4):
            with self.subTest(frame=frame):
                status = [0, 0, 0, 0, 0, 4]
                status[frame] = 1
                self.altered = {0.0: {"status": status}}
                self.assertRegex(self.refusal(), "0.0: the scenario does not reach the division")

    def test_a_scenario_that_never_reaches_the_division_is_refused(self):
        self.refuse_at_zero = False
        self.assertRegex(self.refusal(), r"delta_min = 0.0: the scenario does not reach the division")

    def test_a_refusal_at_another_frame_is_not_the_control(self):
        self.entry["refused_at_zero"]["delta_min"] = 3720
        self.write([self.entry])
        self.assertRegex(self.refusal(), "frame at 3720 s must be the first one refused")

    def test_frames_a_larger_value_judges_alike_are_refused(self):
        self.raised_differs = False
        self.assertRegex(self.refusal(), "delta_min = 6.0: .* do not need the smallest one")

    def test_a_default_at_the_smallest_value_is_doubled_for_the_control(self):
        self.write_params(lambda params: params["delta_min"].update({"default": 2.7}))
        lines, findings = self.verify()
        self.assertEqual(findings, [])
        self.assertEqual(self.replayed[-1], {"deltaOk.t": 5.4})
        self.assertIn("delta_min = 5.4: outputs differ", lines[-2])
        self.raised_differs = False
        self.assertRegex(self.refusal(), "delta_min = 5.4: .* do not need the smallest one")

    def test_an_output_that_differs_from_the_authored_one_is_refused(self):
        self.wrong_output = True
        self.assertRegex(self.refusal(), r"delta_min = 2.7: outputs .* differ from")

    def test_every_min_needs_a_scenario_and_every_scenario_a_min(self):
        self.write([])
        self.assertRegex(self.refusal(), "states a min, and .* has no entry")
        (self.root / limits.SCENARIOS).unlink()
        self.assertRegex(self.refusal(), "states a min, and .* has no entry")
        self.write([self.entry, {**self.entry, "id": "AHU-9999"}])
        self.assertRegex(self.refusal(), "AHU-9999 is not a registered fault")
        self.write([self.entry])

        def drop(params):
            for key in ("min", "range_basis"):
                del params["delta_min"][key]

        self.write_params(drop)
        self.assertRegex(self.refusal(), "its card states no min")

    def test_malformed_entries_are_refused_before_any_replay(self):
        frames = self.entry["frames"]
        for finding, change in (
            ("exactly the keys", {"note": "x"}),
            ("description must say", {"description": " "}),
            ("points of the card", {"inputs": self.entry["inputs"][:2] + ["Other"]}),
            ("one value per input", {"frames": [frames[0][:-1], *frames[1:]]}),
            ("finite numbers and Booleans", {"frames": [[0, "20", 20.0, 22.0], *frames[1:]]}),
            ("start at 0 and increase", {"frames": [frames[0], *frames[2:], frames[1]]}),
            ("every output", {"expect": {"yFault": self.entry["expect"]["yFault"]}}),
            ("one value per frame", {"expect": {k: v[1:] for k, v in self.entry["expect"].items()}}),
            ("parameters with a min", {"refused_at_zero": {}}),
            ("time of a frame", {"refused_at_zero": {"delta_min": 1}}),
        ):
            with self.subTest(finding=finding):
                self.write([{**self.entry, **change}])
                self.assertRegex(self.refusal(), finding)
        self.assertEqual(self.replayed, [])

    def test_the_file_holds_one_schema_and_each_rule_once_in_order(self):
        self.write([self.entry, self.entry])
        self.assertRegex(self.refusal(), "id order, each once")
        self.write([self.entry], extra=1)
        self.assertRegex(self.refusal(), "exactly schema")

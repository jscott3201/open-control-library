import csv
import io
import json
import math
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from tools.lint.tests.test_receipt_readers import failed
from tools.simharness import harness

RECEIPT = json.loads((harness.REPO / "faults/ahu/AHU-0001/receipt.json").read_bytes())


def replayed(name: str) -> dict:
    """The receipt of the case `name`: the engine's own for a bundle, cut to one scenario."""
    red = name in ("fail", "frame_refused", "false_refused", "float_failed")
    document = failed(RECEIPT) if red else json.loads(json.dumps(RECEIPT))
    scenario = document["body"]["scenarios"][1]
    document["body"]["scenarios"] = [scenario] * (2 if name == "two_scenarios" else 1)
    if name == "frame_refused":
        scenario["frames"]["refused"] = 1
    elif name == "false_refused":
        scenario["frames"]["refused"] = False
    elif name == "float_failed":
        scenario["instants"]["failed"] = 1.0
    elif name == "no_data":
        scenario["status"] = scenario["reference_status"] = name
    elif name == "other_kind":
        document["kind"] = "commissioning"
    return document


ERRORS = (
    "refused",
    "malformed",
    "deep",
    "not_utf8",
    "frame_refused",
    "false_refused",
    "float_failed",
    "two_scenarios",
    "other_kind",
)


class TimelineTests(unittest.TestCase):
    def setUp(self):
        self.old_step = harness.STEP_S
        harness.STEP_S = 3600

    def tearDown(self):
        harness.STEP_S = self.old_step

    @staticmethod
    def write_day(path: Path, month: int, day: int) -> None:
        with path.open("w", newline="") as f:
            rows = csv.writer(f)
            rows.writerow(["Date/Time", "value"])
            for hour in range(1, 25):
                rows.writerow([f" {month:02}/{day:02}  {hour:02}:00:00", hour])

    def test_exact_requested_period_is_accepted(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "eplusout.csv"
            self.write_day(path, 7, 6)
            result = harness.validate_csv_timeline(path, (7, 6), (7, 6))
            self.assertEqual(result["samples"], 24)
            self.assertEqual(result["observed_last"], "07/06  24:00:00")

    def test_reused_csv_cannot_be_relabelled(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "eplusout.csv"
            self.write_day(path, 7, 6)
            with self.assertRaisesRegex(ValueError, "observed period does not match"):
                harness.validate_csv_timeline(path, (1, 6), (1, 6))

    def test_a_blank_line_or_a_long_cell_in_place_of_the_time_is_refused_in_few_words(self):
        for line, reason in [("\n", "Date/Time ''$"), ("x" * 10**5 + ",1\n", r"'x{80}\.\.\.'$")]:
            with self.subTest(line=line[:5]), tempfile.TemporaryDirectory() as td:
                path = Path(td) / "eplusout.csv"
                self.write_day(path, 7, 6)
                with path.open("a") as f:
                    f.write(line)
                with self.assertRaisesRegex(ValueError, reason):
                    harness.validate_csv_timeline(path, (7, 6), (7, 6))

    def read(self, days, step=60, begin=(7, 6), end=(7, 6), edit=None):
        """The timeline of an output that holds these days, each as (month, day), one after another."""
        rows = [f" {month:02}/{day:02}  {minute // 60:02}:{minute % 60:02}:00,1"
                for month, day in days for minute in range(step, 24 * 60 + 1, step)]
        if edit:
            edit(rows)
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "eplusout.csv"
            path.write_text("\n".join(["Date/Time,value", *rows]) + "\n")
            return harness.validate_csv_timeline(path, begin, end)

    def test_an_output_with_more_than_one_period_is_refused_and_each_is_named(self):
        for case, days, named in [
            ("design days before the run period", [(7, 21), (12, 21), (7, 6)],
             "3 periods, .*: 07/21 01:00:00 to 07/21 24:00:00 .24 samples.; 12/21 01:00:00 to "
             "12/21 24:00:00 .24 samples.; 07/06 01:00:00 to 07/06 24:00:00 .24 samples.. EnergyPlus runs"),
            ("the same day twice", [(7, 6), (7, 6)], "2 periods, .*: 07/06 .*; 07/06 "),
            ("two run periods with days between them", [(7, 5), (7, 6), (7, 8)],
             "2 periods, .*: 07/05 01:00:00 to 07/06 24:00:00 .48 samples.; 07/08 "),
            ("the last day of the year before the first", [(12, 31), (1, 1)], "2 periods, .*: 12/31 .*; 01/01 "),
        ]:
            with self.subTest(case), self.assertRaisesRegex(ValueError, named):
                self.read(days)
        with self.assertRaisesRegex(ValueError, "2 periods, .*to 12/21 24:00:00 .1440 samples.; "):
            self.read([(12, 21), (7, 6)], step=1)

    def test_the_message_names_six_periods_and_counts_the_others(self):
        for days, end in [(6, "samples.. EnergyPlus"), (7, "samples.; and 1 more. EnergyPlus"), (300, "; and 294 more. ")]:
            with self.subTest(days), self.assertRaisesRegex(ValueError, f"holds {days} periods, .*{end}") as caught:
                self.read([(7, 6)] * days)
            self.assertLess(len(str(caught.exception)), 800)

    def test_one_period_is_read_over_the_end_of_a_month_and_of_a_year(self):
        self.assertEqual(self.read([(6, 30), (7, 1)], begin=(6, 30), end=(7, 1))["samples"], 48)
        self.assertEqual(self.read([(12, 31), (1, 1)], begin=(12, 31), end=(1, 1))["samples"], 48)

    def test_a_step_that_is_wrong_inside_a_period_is_no_second_period(self):
        for case, step, edit, reason in [
            ("a row is missing", 60, lambda rows: rows.pop(5), "cadence mismatch at data row 6: delta=7200s"),
            ("the first row of the second day is missing", 60, lambda rows: rows.pop(24),
             "cadence mismatch at data row 25: delta=7200s"),
            ("most of a day is missing", 60, lambda rows: rows.__delitem__(slice(5, 30)),
             "cadence mismatch at data row 6: delta=93600s"),
            ("a row is there twice", 60, lambda rows: rows.insert(5, rows[5]), "date reset at data row 7: delta=0s"),
            ("another step", 30, None, "cadence mismatch at data row 2: delta=1800s, expected 3600s"),
        ]:
            with self.subTest(case), self.assertRaisesRegex(ValueError, reason):
                self.read([(7, 6), (7, 7)], step, end=(7, 7), edit=edit)
        with self.assertRaisesRegex(ValueError, "does not match requested 7-6..7-7 .*: 07/06 01:00:00 to 07/06 24:00:00"):
            self.read([(7, 6)], end=(7, 7))

    def test_a_time_that_no_day_has_is_refused(self):
        for text in ("02/30  01:00:00", "13/01  01:00:00", "07/06  25:00:00", "07/06  24:01:00",
                     "07/06  01:60:00", "07/06  01:00:00 x", "07/06"):
            with self.subTest(text), self.assertRaisesRegex(ValueError, f"cannot parse EnergyPlus Date/Time '{text}'"):
                self.read([(7, 6)], edit=lambda rows: rows.__setitem__(3, f"{text},1"))

    def test_missing_runperiod_is_created(self):
        model = {}
        harness.configure_period_and_timestep(model, (1, 6), (1, 12))
        self.assertEqual(len(model["RunPeriod"]), 1)
        period = next(iter(model["RunPeriod"].values()))
        self.assertEqual(period["begin_month"], 1)
        self.assertEqual(period["end_day_of_month"], 12)


class ReplayResultTests(unittest.TestCase):
    def test_receipts_distinguish_mismatches_from_unevaluated_cases(self):
        def run(args, *, cwd, **kwargs):
            self.assertEqual(
                args[1:], ["verify", "vectors.json", "--subject", "graph.cxf.jsonld"]
            )
            self.assertNotIn("text", kwargs)
            if cwd.name == "refused":
                return subprocess.CompletedProcess(args, 2, b"{}", b"invalid input")
            hostile = {"malformed": b"bad JSON", "deep": b"[" * 100_000, "not_utf8": b"\xff"}
            data = hostile.get(cwd.name) or json.dumps(replayed(cwd.name)).encode()
            return subprocess.CompletedProcess(args, int(cwd.name != "pass"), data, b"")

        with (
            tempfile.TemporaryDirectory() as td,
            mock.patch.object(harness.subprocess, "run", run),
        ):
            log = Path(td) / "verify.log"
            for names, expected in [
                (["pass"], 0),
                (["fail"], 1),
                ([*ERRORS, "no_data", "pass"], 2),
                ([], 2),
            ]:
                results, code = harness.verify_cases(
                    [Path(td) / name for name in names], log
                )
                self.assertEqual(code, expected)
                self.assertEqual(results, {n: "error" if n in ERRORS else n for n in names})
                text = log.read_text()
                for reason in ("nested too deeply", "not UTF-8", "'refused' is not a count"):
                    self.assertEqual(reason in text, "deep" in names)

    def test_sampled_start_note_says_a_slower_step_reads_no_evaluation(self):
        old_step = harness.STEP_S
        try:
            harness.STEP_S = 300
            self.assertIn("reads NO_EVAL throughout", harness.sampled_start_note("PMP-0004"))
            harness.STEP_S = 60
            self.assertIn("remain unobservable", harness.sampled_start_note("PMP-0004"))
        finally:
            harness.STEP_S = old_step

    def test_sampled_start_counters_take_no_cadence_override_and_the_subject_is_unchanged(self):
        source = harness.REPO / "faults/chw/CHW-0009"
        with tempfile.TemporaryDirectory() as td:
            case = Path(td)
            harness.write_case(case, source, 600, {"name": "single_chiller"})
            vectors = json.loads((case / "vectors.json").read_bytes())
            self.assertEqual(vectors["schema"], "oce/vectors/v1")
            self.assertNotIn("params", vectors)
            self.assertEqual(
                (case / "graph.cxf.jsonld").read_bytes(),
                (source / "graph.cxf.jsonld").read_bytes(),
            )


class OutputTests(unittest.TestCase):
    """A column is read by its whole header, and a value only when a plant can have it."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "eplusout.csv"

    def output(self, *rows, end="\n"):
        self.path.write_text("\n".join(",".join(map(str, row)) for row in rows) + end)
        return harness.Output(self.path)

    @staticmethod
    def header(variable, frequency="TimeStep"):
        return f"Key:{variable} [{harness.VARIABLES[variable][0]}]({frequency})"

    def test_no_column_with_the_same_beginning_is_taken_for_the_one_of_each_time_step(self):
        for variable, (_, low, high) in harness.VARIABLES.items():
            right, wrong = (low + high) / 2, high
            others = [self.header(variable, frequency) for frequency in ("Hourly", "Each Call", "Daily")]
            others += [self.header(variable).replace("Key:", "Key 2:"), f"{self.header(variable)} more",
                       self.header(variable).replace("[", "[k")]
            for place in range(len(others) + 1):
                names = [*others[:place], self.header(variable), *others[place:]]
                row = [right if name == self.header(variable) else wrong for name in names]
                with self.subTest(variable, place=place):
                    output = self.output(["Date/Time", *names], ["t", *row], ["t", *row])
                    self.assertEqual(output.values("KEY", variable), [right] * 2)
            with self.subTest(variable, place=None):
                output = self.output(["Date/Time", *others], ["t"] + [wrong] * len(others))
                with self.assertRaisesRegex(ValueError, f"0 columns, not one, for the {variable} "):
                    output.values("Key", variable)

    def test_a_second_column_with_the_same_header_is_refused(self):
        for variable, (_, low, _) in harness.VARIABLES.items():
            for second in (self.header(variable), f"{self.header(variable)} ", self.header(variable).upper()):
                with self.subTest(variable, second=second):
                    output = self.output(["t", self.header(variable), second], ["t", low, low])
                    with self.assertRaisesRegex(ValueError, f"2 columns, not one, for the {variable} .* of 'Key'"):
                        output.values("Key", variable)

    def test_every_variable_is_refused_outside_its_range_and_where_it_is_no_number(self):
        for variable, (_, low, high) in harness.VARIABLES.items():
            header = ["t", self.header(variable)]
            for value in (low, high):
                self.assertEqual(self.output(header, ["t", value]).values("Key", variable), [value])
            for value in (math.nextafter(low, -math.inf), math.nextafter(high, math.inf), "1e9999", "-1e30",
                          "1e30", "nan", "inf", "-inf", "", "n/a", "x" * 1000):
                with self.subTest(variable, value=value):
                    output = self.output(header, ["t", low], ["t", value], ["t", "worse"])
                    with self.assertRaisesRegex(
                            ValueError, f"^the {variable} of 'Key' is '.*' in data row 2, not a number from ") as caught:
                        output.values("Key", variable)
                    self.assertLess(len(str(caught.exception)), 300)

    def test_only_a_plain_number_is_read_as_one(self):
        for text, value in [("5", 5.0), (" 5. ", 5.0), ("-.5", -0.5), ("+1.5E+003", 1500.0), ("2e-1\r\n", 0.2), ("0" * 99, 0.0)]:
            with self.subTest(text):
                self.assertEqual(harness.finite(text), value)
        for text in ("2_3.5", "\u0661\u0662", "\uff15", "\u20035", "0x10", "1e", "e5", ".", "+-5", "5 5", "1,5", "5\0", "", " ",
                     "nan", "Infinity", "1e999", "1" * 100_000 + "x"):
            with self.subTest(text[:20]):
                self.assertTrue(math.isnan(harness.finite(text)))
        variable = "Chiller Electricity Rate"
        for text in ("2_3.5", "\u0661\u0662"):
            with self.subTest(text), self.assertRaisesRegex(ValueError, "in data row 1, not a number from -1 to"):
                self.output(["t", self.header(variable)], ["t", text]).values("Key", variable)

    def test_a_setpoint_that_the_model_does_not_have_is_refused(self):
        variable = "System Node Setpoint Temperature"
        with self.assertRaisesRegex(ValueError, "is '-999.0' in data row 1, not a number from -60 to 150 C"):
            self.output(["t", self.header(variable)], ["t", -999.0]).values("Key", variable)

    def test_a_column_that_nobody_reads_does_no_harm(self):
        output = self.output(
            ["t", self.header("Pump Mass Flow Rate"), self.header("Boiler Part Load Ratio")], ["t", "nan", 0.25])
        self.assertEqual(output.series("Key", "Boiler Part Load Ratio", 100.0), [25.0])

    def test_a_file_cut_anywhere_in_its_last_row_is_refused(self):
        rows = [["t", self.header("Boiler Part Load Ratio")], ["t", 0.5], [" 07/12  24:00:00", 0.75]]
        self.assertEqual(self.output(*rows).values("Key", "Boiler Part Load Ratio"), [0.5, 0.75])
        whole = self.path.read_text()
        for cut in range(1, len(" 07/12  24:00:00,0.75\n")):
            with self.subTest(cut=cut):
                self.path.write_text(whole[:-cut])
                with self.assertRaisesRegex(ValueError, "the file ends inside its last row, so a value can be cut"):
                    harness.Output(self.path)
        with self.path.open("w", newline="") as f:
            csv.writer(f).writerows(rows)  # ends its lines as another system does
        self.assertEqual(harness.Output(self.path).values("Key", "Boiler Part Load Ratio"), [0.5, 0.75])

    def test_a_file_or_a_line_above_its_limit_is_refused_and_one_at_the_limit_is_read(self):
        rows = [["t", self.header("Boiler Part Load Ratio")], ["t", 0.5]]
        self.output(*rows)
        size, line = self.path.stat().st_size, len(",".join(rows[0])) + 1
        for name, limit, reason in [("MAX_OUTPUT_BYTES", size, f"{size} bytes, above the limit of {size - 1}"),
                                    ("MAX_LINE_CHARS", line, f"a line is longer than {line - 1} characters")]:
            with self.subTest(name):
                with mock.patch.object(harness, name, limit):
                    harness.Output(self.path)
                with mock.patch.object(harness, name, limit - 1), self.assertRaisesRegex(ValueError, reason):
                    harness.Output(self.path)


class ModelTests(unittest.TestCase):
    """A model that lacks a name, or holds something else in its place, is refused in few words."""

    PLANT = {
        "PlantLoop": {
            "CoolSys1": {
                "plant_side_outlet_node_name": "a", "plant_side_inlet_node_name": "b",
                "demand_side_inlet_node_name": "c", "demand_side_outlet_node_name": "d",
                "loop_temperature_setpoint_node_name": "a", "plant_side_branch_list_name": "l",
                "common_pipe_simulation": "CommonPipe"},
            "HeatSys1": {
                "plant_side_outlet_node_name": "e", "plant_side_inlet_node_name": "f",
                "loop_temperature_setpoint_node_name": "e", "plant_side_branch_list_name": "h"}},
        "CondenserLoop": {"Tower": {
            "condenser_side_outlet_node_name": "g", "condenser_side_inlet_node_name": "h",
            "condenser_loop_temperature_setpoint_node_name": "g"}},
        "BranchList": {"l": {"branches": [{"branch_name": "l"}]}, "h": {"branches": [{"branch_name": "h"}]}},
        "Branch": {
            "l": {"components": [{"component_object_type": "Chiller:Electric:EIR", "component_name": "c"}]},
            "h": {"components": [{"component_object_type": "Boiler:HotWater", "component_name": "b"},
                                 {"component_object_type": "Pump:VariableSpeed", "component_name": "p"}]}},
        "Chiller:Electric:EIR": {"c": {}},
        "CoolingTower:VariableSpeed": {"t": {}},
    }
    AIR = {
        "AirLoopHVAC": {"V": {"supply_side_outlet_node_names": "s", "supply_side_inlet_node_name": "r"}},
        "Controller:OutdoorAir": {"V oa": {"mixed_air_node_name": "m", "return_air_node_name": "r"}},
        "Fan:VariableVolume": {"V fan": {}},
        "Coil:Heating:Fuel": {"V coil": {}},
    }

    @staticmethod
    def changed(model, path, value):
        """The model with another value at the path, or without it where the value is None."""
        model = json.loads(json.dumps(model))
        *parents, last = path
        place = model
        for step in parents:
            place = place[step]
        if value is None:
            del place[last]
        else:
            place[last] = value
        return model

    def refusals(self, model):
        """The reasons that the loops of the model give, by loop and part."""
        if "AirLoopHVAC" in model:
            return {(name, "loop"): loop["refused"] for name, loop in harness.loop_nodes(model).items()
                    if "refused" in loop}
        return {(loop.name, part): reason for loop in harness.plant_nodes(model)
                for part, reason in loop.refused.items()}

    def test_each_name_that_the_harness_needs_is_named_when_it_is_missing(self):
        for model in (self.PLANT, self.AIR):
            self.assertEqual(self.refusals(model), {})
        for kind, field, part, what in [
            *(("PlantLoop", field, "loop", field) for field in (
                "plant_side_outlet_node_name", "plant_side_inlet_node_name", "loop_temperature_setpoint_node_name")),
            *(("PlantLoop", field, "coils", field) for field in (
                "demand_side_inlet_node_name", "demand_side_outlet_node_name")),
            *(("CondenserLoop", field, "loop", field) for field in self.PLANT["CondenserLoop"]["Tower"]),
            ("AirLoopHVAC", "supply_side_outlet_node_names", "loop", "supply air node"),
            ("Controller:OutdoorAir", "mixed_air_node_name", "loop", "outdoor air controller with a mixed air node"),
        ]:
            model = self.AIR if kind in self.AIR else self.PLANT
            for owner, fields in model[kind].items():
                if field not in fields:
                    continue
                for value in (None, "", " ", 5, ["a"], {}):
                    with self.subTest(kind, owner=owner, field=field, value=value):
                        found = self.refusals(self.changed(model, (kind, owner, field), value))
                        (loop, refused), = found
                        self.assertEqual((loop, refused), (owner.split()[0], part))
                        self.assertRegex(found[loop, refused], rf"loop '{loop}' has no {what} in the model$")

    def test_an_air_loop_without_a_part_that_the_harness_reads_is_refused(self):
        for kind, reason in [("Controller:OutdoorAir", "outdoor air controller with a mixed air node"),
                             ("Fan:VariableVolume", "Fan:VariableVolume")]:
            with self.subTest(kind):
                self.assertEqual(self.refusals(self.changed(self.AIR, (kind,), None)),
                                 {("V", "loop"): f"the air loop 'V' has no {reason} in the model"})
        # Without a return node of its own, the loop has the one of the controller.
        no_node = self.changed(self.AIR, ("AirLoopHVAC", "V", "supply_side_inlet_node_name"), None)
        self.assertEqual(harness.loop_nodes(no_node)["V"]["rat_node"], "r")
        self.assertEqual(
            self.refusals(self.changed(no_node, ("Controller:OutdoorAir", "V oa", "return_air_node_name"), None)),
            {("V", "loop"): "the air loop 'V' has no return air node in the model"})

    def test_a_model_of_another_shape_is_refused(self):
        for path, reason in [
            *(((kind,), f"the '{kind}' of the model is not a set of named objects") for kind in self.PLANT),
            (("PlantLoop", "HeatSys1"), "the 'PlantLoop' of the model is not a set"),
            (("BranchList", "l", "branches"), "the branches of 'l' is not a list of entries"),
            (("Branch", "h", "components"), "the components of the branch 'h' is not a list of entries"),
            (("Branch", "h", "components", 0, "component_name"), "a component of the branch 'h' has no component_name"),
            (("Branch", "l", "components", 0, "component_object_type"), "has no component_object_type"),
        ]:
            for value in ("text", 5, [5]):
                if path[-1].startswith("component_") and value == "text":
                    continue
                with self.subTest(path, value=value), self.assertRaisesRegex(ValueError, reason):
                    harness.plant_nodes(harness.check_model(self.changed(self.PLANT, path, value)))

    def test_a_file_that_is_no_model_is_refused(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "building.epjson"
            for data, reason in [(b"{", "not readable as JSON"), (b"\xff\xfe\xfa", "not readable as JSON"),
                                 (b"[" * 200_000, "nested too deeply"), (b"[]", "not an epJSON model"),
                                 (b'{"Branch": {"b": 5}}', "the 'Branch' of the model is not a set of named objects")]:
                with self.subTest(data[:3]):
                    path.write_bytes(data)
                    with self.assertRaisesRegex(ValueError, reason):
                        harness.read_model(path)
            path.write_text("{}")
            with mock.patch.object(harness, "MAX_MODEL_BYTES", 2):
                self.assertEqual(harness.read_model(path), {})
            with mock.patch.object(harness, "MAX_MODEL_BYTES", 1), self.assertRaisesRegex(
                    ValueError, "2 bytes, above the limit of 1$"):
                harness.read_model(path)


class PlantTopologyTests(unittest.TestCase):
    def test_hw_fleet_comes_only_from_target_supply_branches(self):
        model = {
            "PlantLoop": {
                "HeatSys1": {
                    "fluid_type": "Water",
                    "plant_side_outlet_node_name": "out",
                    "plant_side_inlet_node_name": "in",
                    "loop_temperature_setpoint_node_name": "sp",
                    "plant_side_branch_list_name": "heat branches",
                }
            },
            "BranchList": {
                "heat branches": {
                    "branches": [{"branch_name": "heat equipment"}]
                }
            },
            "Branch": {
                "heat equipment": {
                    "components": [
                        {"component_object_type": "Pump:VariableSpeed",
                         "component_name": "Heat Pump"},
                        {"component_object_type": "Boiler:HotWater",
                         "component_name": "Heat Boiler"},
                    ]
                },
                "other equipment": {
                    "components": [
                        {"component_object_type": "Boiler:HotWater",
                         "component_name": "Dummy Boiler"}
                    ]
                },
            },
            "Boiler:HotWater": {"Heat Boiler": {}, "Dummy Boiler": {}},
            "Pump:VariableSpeed": {"Heat Pump": {}},
        }
        loop, = harness.plant_nodes(model)
        self.assertEqual((loop.kind, loop.machines, loop.pumps), ("hw", ["Heat Boiler"], ["Heat Pump"]))
        self.assertEqual(loop.refused, {})

    def test_tracking_gate_requires_boiler_pump_and_stable_setpoint(self):
        old_step = harness.STEP_S
        old_lead = harness.OS_LEAD_S
        harness.STEP_S = 60
        harness.OS_LEAD_S = 120
        try:
            pts = {
                "Run_Status": [True] * 70,
                "Pump_On_Off_Status__Hot_Water_Pump": [True] * 70,
                "Leaving_Hot_Water_Temperature_Setpoint": [60.0] * 35 + [55.0] * 35,
            }
            self.assertEqual(
                harness.plant_gate_windows("hw_tracking", pts, 70),
                [(120, 2040), (2220, 4140)],
            )
            pts["Pump_On_Off_Status__Hot_Water_Pump"] = [False] * 70
            self.assertEqual(
                harness.plant_gate_windows("hw_tracking", pts, 70), [])
        finally:
            harness.STEP_S = old_step
            harness.OS_LEAD_S = old_lead


class PlantRun(unittest.TestCase):
    """A chilled water plant whose EnergyPlus output and sizing results are written here."""

    SAMPLES = 120
    CHILLERS = ("Chiller 1", "Chiller 2")

    def setUp(self):
        self.addCleanup(setattr, harness, "STEP_S", harness.STEP_S)
        harness.STEP_S = 60
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.csv = self.folder / "eplusout.csv"

    def loop(self, **fields):
        """The chilled water loop of the plant, before its output is read."""
        return harness.Loop("chw", "CoolSys1", ("loop", "coils"),
                            {"out_node": "Out", "in_node": "In", "sp_node": "Out"}, list(self.CHILLERS), **fields)

    def sizing(self, *values, loop="COOLSYS1", temperatures=(("COOLSYS1", 6.67, -1.66),)):
        """The design loads `values` of `loop`, and the design supply and return temperatures."""
        self.csv.with_name("eplusout.eio").write_text("".join(
            ["! <Component Sizing Information>, Component Type, Component Name, "
             "Input Field Description, Value\n",
             " Component Sizing Information, PlantLoop, COOLSYS1_OTHER, Design Capacity [W], 1.0\n",
             " Component Sizing Information, PlantLoop, COOLSYS1, Maximum Loop Flow Rate [m3/s], 2.0\n",
             *(f" Component Sizing Information, PlantLoop, {name}, Design {side} Temperature [C], {v}\n"
               for name, *both in temperatures for side, v in zip(("Supply", "Return"), both)),
             *(f" Component Sizing Information, PlantLoop, {loop}, Design Capacity [W], {v}\n"
               for v in values)]))

    def output(self, chillers, edit=None):
        """Write a run in which each chiller holds one (part-load ratio, cooling rate in W)."""
        header = ["Date/Time", "Environment:Site Outdoor Air Drybulb Temperature [C](TimeStep)"]
        row = ["", 25.0]
        for name, (ratio, rate) in zip(self.CHILLERS, chillers):
            header += [f"{name.upper()}:Chiller Part Load Ratio [](TimeStep)",
                       f"{name.upper()}:Chiller Electricity Rate [W](TimeStep)",
                       f"{name.upper()}:Chiller Evaporator Outlet Temperature [C](TimeStep)",
                       f"{name.upper()}:Chiller Evaporator Cooling Rate [W](TimeStep)"]
            row += [ratio, rate / 5.0, 6.7, rate]
        header += ["OUT:System Node Setpoint Temperature [C](TimeStep)",
                   "IN:System Node Temperature [C](TimeStep)",
                   "OUT:System Node Temperature [C](TimeStep) "]
        rows = [header, *([*row, 6.7, 12.0, 6.7] for _ in range(self.SAMPLES))]
        if edit:
            edit(rows)
        with self.csv.open("w", newline="") as f:
            csv.writer(f).writerows(rows)

    @staticmethod
    def accepted(loop):
        """The loop, or the reason why a part of it is refused."""
        if loop.refused:
            raise ValueError("; ".join(loop.refused.values()))
        return loop

    def extract(self):
        loop = self.loop()
        harness.extract_plant(self.csv, [loop])
        return self.accepted(loop).points

    def refused(self, reason):
        """The input is refused for this reason, in a message that a terminal can show."""
        with self.assertRaisesRegex(ValueError, reason) as caught:
            self.extract()
        self.assertLess(len(str(caught.exception)), 600)

    def run_command(self, edit=None, model=None, temperatures=(("COOLSYS1", 6.67, -1.66),)):
        """`cli` over one day at 300 s whose EnergyPlus output is there already; returns what it prints.

        `model` changes the plant model, and `temperatures` holds its design temperatures. The exit
        code is in `self.code`.
        """
        building = self.folder
        nodes = {"plant_side_outlet_node_name": "Out", "plant_side_inlet_node_name": "In",
                 "loop_temperature_setpoint_node_name": "Out", "plant_side_branch_list_name": "l"}
        kind = "Chiller:Electric:ReformulatedEIR"
        plant = {
            "PlantLoop": {"CoolSys1": nodes}, "BranchList": {"l": {"branches": [{"branch_name": "b"}]}},
            "Branch": {"b": {"components": [
                {"component_object_type": kind, "component_name": c} for c in self.CHILLERS]}},
            kind: {c: {} for c in self.CHILLERS}}
        if model:
            model(plant)
        (building / "building.epjson").write_text(json.dumps(plant))
        (building / "weather.epw").touch()
        self.csv = building / "out/ep/eplusout.csv"
        self.csv.parent.mkdir(parents=True, exist_ok=True)

        def day(rows):
            for i, row in enumerate(rows[1:], 1):
                row[0] = f" 07/06  {i // 12:02}:{i % 12 * 5:02}:00"
            if edit:
                edit(rows)

        self.sizing("2000000.0", temperatures=temperatures)
        with mock.patch.object(self, "SAMPLES", 288):
            self.output([(0.5, 0.5e6), (0.5, 0.5e6)], day)
        argv = ["harness", "run", "--building", str(building), "--out", str(building / "out"),
                "--mode", "plant", "--step-s", "300", "--begin", "7-6", "--end", "7-6", "--reuse"]
        printed = io.StringIO()
        # The verifier is not part of this test: the lint job has none.
        with (mock.patch("sys.argv", argv), mock.patch.object(harness, "OCE", Path(__file__)),
              mock.patch.object(harness, "verify_cases", return_value=({}, 0)) as self.verified,
              redirect_stdout(printed), redirect_stderr(printed)):
            try:
                harness.cli()
            except SystemExit as ended:
                self.code = ended.code
        return printed.getvalue()

    def refused_run(self, reason, *args, **kwargs):
        """The command ends as refused, and says why in one line that a terminal can show."""
        printed = self.run_command(*args, **kwargs)
        self.assertEqual(self.code, harness.EXIT_REFUSED, printed)
        self.assertNotIn("Traceback", printed)
        self.assertRegex(printed, reason)
        self.assertLess(max(map(len, printed.splitlines())), 1200)
        return printed


class LoopLoadGateTests(PlantRun):
    """CHW-0004 is gated on the output of the whole loop in percent of its design load."""

    # The case that the card quotes: two chillers of 999 kW on a loop designed for 2,102 kW.
    QUOTED_CAPACITY_W, QUOTED_DESIGN_W = 999070.745, 2102261.22207

    def gates(self, chillers, design_w):
        """(old proxy in %, load in %, whether each of the two leaves a window to judge)."""
        self.output(chillers)
        self.sizing(design_w)
        load = self.extract()["Chiller_Load_Sensor"]
        self.assertEqual(len(load), self.SAMPLES)
        self.assertEqual(len(set(load)), 1)
        old = max(ratio for ratio, _ in chillers) * 100.0
        judged = [
            bool(harness.plant_gate_windows(
                harness.PLANT_GATE["CHW-0004"], {"Chiller_Load_Sensor": signal}, self.SAMPLES))
            for signal in ([old] * self.SAMPLES, load)
        ]
        return old, load[0], *judged

    def test_built_cases_where_the_highest_part_load_ratio_and_the_loop_load_disagree(self):
        cap, design = self.QUOTED_CAPACITY_W, self.QUOTED_DESIGN_W
        for case, chillers, design_w, expected in [
            ("installed capacity far above the design load of the loop",
             [(0.45, 0.45e6), (0.0, 0.0)], 1.2e6, (45.0, 37.5, True, False)),
            ("one chiller loaded while another runs at its least load",
             [(0.65, 0.65e6), (0.1, 0.1e6)], 2.0e6, (65.0, 37.5, True, False)),
            ("the quoted plant, chillers 5% below the design load, one at 80%",
             [(0.8, 0.8 * cap), (0.0, 0.0)], design, (80.0, 38.019, True, False)),
            ("the quoted plant, chillers 5% below the design load, both at 41%",
             [(0.41, 0.41 * cap), (0.41, 0.41 * cap)], design, (41.0, 38.969, True, False)),
            ("warm condenser water: 80% of the design capacity is available",
             [(0.45, 0.45 * 0.8e6), (0.45, 0.45 * 0.8e6)], 2.0e6, (45.0, 36.0, True, False)),
            ("cold condenser water: 120% available, so the old proxy judged too little",
             [(0.38, 0.38 * 1.2e6), (0.38, 0.38 * 1.2e6)], 2.0e6, (38.0, 45.6, False, True)),
            ("both agree on a loaded loop",
             [(0.7, 0.7e6), (0.7, 0.7e6)], 2.0e6, (70.0, 70.0, True, True)),
            ("a loop at the floor is not judged",
             [(0.4, 0.4e6), (0.4, 0.4e6)], 2.0e6, (40.0, 40.0, False, False)),
        ]:
            with self.subTest(case):
                self.assertEqual(self.gates(chillers, design_w), expected)

    def test_sizing_results_without_a_usable_design_load_are_refused(self):
        self.output([(0.5, 0.5e6), (0.5, 0.5e6)])
        self.refused("no sizing results at .*design load of 'CoolSys1'")
        for values, reason in [
            ((), "no 'Design Capacity .*'CoolSys1'; the loop must be sized"),
            (("1000.0", "2000.0"), "two design loads for 'CoolSys1', '1000.0' and '2000.0'"),
            (("0.0",), "'0.0', not a number from 100 to 1000000000 W"),
            (("99.99",), "'99.99', not a number from 100"),
            (("1000000001.0",), "'1000000001.0', not a number from 100"),
            (("nan",), "'nan', not a number"),
            (("inf",), "'inf', not a number"),
            (("Autosize",), "'Autosize', not a number"),
            (("",), "'', not a number"),
            (("2000000.0, 1",), "'2000000.0, 1', not a number"),
            (("9" * 10**5,), r"'9{80}\.\.\.', not a number"),
        ]:
            with self.subTest(values=[v[:12] for v in values]):
                self.sizing(*values)
                self.refused(reason)
        self.sizing("2000000.0", loop="CoolSys1_Demand")
        self.refused("no 'Design Capacity")
        self.sizing("2000000.0", "2000000.0")
        self.assertEqual(self.extract()["Chiller_Load_Sensor"], [50.0] * self.SAMPLES)
        # Both limits are accepted.
        self.output([(0.5, 50.0), (0.0, 0.0)])
        self.sizing("100.0")
        self.assertEqual(self.extract()["Chiller_Load_Sensor"], [50.0] * self.SAMPLES)
        self.output([(0.5, 0.5e9), (0.0, 0.0)])
        self.sizing("1e9")
        self.assertEqual(self.extract()["Chiller_Load_Sensor"], [50.0] * self.SAMPLES)

    def test_a_design_load_in_another_unit_is_not_taken_for_watts(self):
        self.output([(0.5, 0.5e6), (0.5, 0.5e6)])
        self.sizing("2000000.0")
        eio = self.csv.with_name("eplusout.eio")
        eio.write_text(eio.read_text().replace(
            "COOLSYS1, Design Capacity [W], 2000000.0", "COOLSYS1, Design Capacity [kW], 2000.0"))
        self.refused("no 'Design Capacity")

    def test_a_design_load_at_the_cut_end_of_the_sizing_results_is_refused(self):
        self.output([(0.5, 0.5e6), (0.5, 0.5e6)])
        self.sizing("2102261.22207")
        eio = self.csv.with_name("eplusout.eio")
        whole = eio.read_text()
        for end in ("2102261.22207\n", "02261.22207\n", "\n"):
            with self.subTest(cut=end):
                eio.write_text(whole.removesuffix(end))
                self.refused("the file ends inside the line with the design load of 'CoolSys1'")
        # The end of the file in a line of its own is no reason to refuse.
        eio.write_text(whole + " Component Sizing Information, PlantLo")
        self.assertEqual(self.extract()["Chiller_Load_Sensor"][0], 47.568)

    def test_the_sizing_results_are_read_no_further_than_the_second_design_load(self):
        self.output([(0.5, 0.5e6), (0.5, 0.5e6)])
        self.sizing(*(f"{value}.0" for value in range(1000, 90000)))
        self.refused("two design loads for 'CoolSys1', '1000.0' and '1001.0'$")

    def test_an_output_without_a_usable_cooling_rate_is_refused(self):
        self.sizing("2000000.0")
        rate = 5  # the column of chiller 1

        def rename(text):
            return lambda rows: rows[0].__setitem__(rate, text)

        def value(text):
            return lambda rows: rows[7].__setitem__(rate, text)

        def twice(rows):
            for row, more in zip(rows, [f"{column}(TimeStep)"] + ["0.5e6"] * self.SAMPLES):
                row.append(more)

        column = "CHILLER 1:Chiller Evaporator Cooling Rate [W]"
        for case, edit, reason in [
            ("missing", rename("OTHER"), "0 columns, not one, for the Chiller Evaporator Cooling Rate .W. of 'Chiller 1' .*without --reuse"),
            ("hourly only", rename(f"{column}(Hourly)"), "0 columns, not one"),
            ("other unit", rename("CHILLER 1:Chiller Evaporator Cooling Rate [kW](TimeStep)"),
             "0 columns, not one"),
            ("twice", twice, "2 columns, not one, for the .* at each time step$"),
            ("blank", value(""), "the Chiller Evaporator Cooling Rate of 'Chiller 1' is '' in data row 7, not a number from -1 to 1000000000 W"),
            ("text", value("n/a"), "the Chiller Evaporator Cooling Rate of 'Chiller 1' is 'n/a' in data row 7"),
            ("nan", value("nan"), "'nan' in data row 7, not a number"),
            ("inf", value("inf"), "'inf' in data row 7, not a number"),
            ("negative", value("-1.001"), "'-1.001' in data row 7, not a number"),
            ("long", value("x" * 10**5), r"is 'x{80}\.\.\.' in data row 7, not a number"),
        ]:
            with self.subTest(case):
                self.output([(0.5, 0.5e6), (0.5, 0.5e6)], edit)
                self.refused(reason)
        # EnergyPlus ends the header with a blank.
        self.output([(0.5, 0.5e6), (0.5, 0.5e6)], rename(f" {column}(TimeStep) "))
        self.assertEqual(self.extract()["Chiller_Load_Sensor"], [50.0] * self.SAMPLES)
        # The rounding of a chiller that is off is no cooling, and no reason to refuse.
        self.sizing("1000.0")
        self.output([(0.5, 500.0), (0.0, 0.0)], lambda rows: [
            row.__setitem__(rate + 4, "-1.0") for row in rows[1:]])
        self.assertEqual(self.extract()["Chiller_Load_Sensor"], [50.0] * self.SAMPLES)

    @staticmethod
    def add_hourly_columns(rows):
        """Two hourly columns at the end; between the hours EnergyPlus writes neither of them."""
        rows[0] += ["A:Zone Air Temperature [C](Hourly)", "B:Zone Air Temperature [C](Hourly)"]
        for row in rows[60::60]:
            row += [21.0, 22.0]

    def test_hourly_columns_that_are_absent_between_the_hours_are_accepted(self):
        self.sizing("2000000.0")

        def edit(rows):
            rows[7][-1], rows[60][-1] = 5.5, 4.5
            self.add_hourly_columns(rows)

        self.output([(0.5, 0.5e6), (0.7, 0.7e6)], edit)
        with self.csv.open() as f:
            self.assertEqual({len(row) for row in csv.reader(f)}, {13, 15})
        points = self.extract()
        self.assertEqual(points["Chiller_Load_Sensor"], [60.0] * self.SAMPLES)
        self.assertEqual(points["Leaving_Chilled_Water_Temperature_Sensor"],
                         [6.7] * 6 + [5.5] + [6.7] * 52 + [4.5] + [6.7] * 60)

    def test_an_hourly_column_before_each_one_leaves_every_replay_as_it_is(self):
        def replays():
            return {path.relative_to(self.folder): path.read_bytes()
                    for path in (self.folder / "out/replay").rglob("*") if path.is_file()}

        def hourly(rows):
            for number, row in enumerate(rows):
                row[1:] = [cell for value in row[1:] for cell in (
                    value.replace("(TimeStep)", "(Hourly)") if not number else "" if number % 12 else 1e30, value)]

        self.run_command()
        before = replays()
        self.assertIn(Path("out/replay/CHW-0004/vectors.json"), before)
        self.run_command(hourly)
        self.assertEqual(replays(), before)

    def test_a_row_that_ends_before_a_column_the_harness_reads_is_refused(self):
        self.sizing("2000000.0")

        def cut(length, hourly):
            def edit(rows):
                if hourly:
                    self.add_hourly_columns(rows)
                del rows[7][length:]
            return edit

        # Column 13 is the outlet temperature, 10 the cooling rate of the second chiller and 2 the
        # outdoor temperature.
        # Of two columns that are missing, the one that is read first is named.
        for length, column in [(12, 13), (9, 10), (0, 2)]:
            for hourly in (False, True):
                with self.subTest(length=length, hourly=hourly):
                    self.output([(0.5, 0.5e6), (0.5, 0.5e6)], cut(length, hourly))
                    self.refused(f"has no value: data row 7 has {length} values and ends before "
                                 f"column {column}; the output is not complete$")

    def test_a_row_longer_than_the_header_is_refused(self):
        self.sizing("2000000.0")
        self.output([(0.5, 0.5e6), (0.5, 0.5e6)], lambda rows: rows[7].append(1))
        self.refused("data row 7 has 14 values for 13 columns$")

    def test_an_output_without_any_column_that_the_harness_reads_is_refused(self):
        self.sizing("2000000.0")
        self.output([(0.5, 0.5e6), (0.5, 0.5e6)], lambda rows: [
            row.__setitem__(slice(1, None), ["A:Zone Air Temperature [C](Hourly)"][:not i])
            for i, row in enumerate(rows)])
        self.refused("0 columns, not one, for the Site Outdoor Air Drybulb Temperature .C. of 'Environment'")

    def test_a_load_far_above_the_design_load_is_refused(self):
        limit = "above the limit of 300% for a plausible loop"
        for case, rates, design, reason in [
            ("a sizing result cut or in another unit", (1e6, 1e6), "2102.26", rf"make 95135\.\d+% .*{limit}"),
            ("just above", (3e6, 3.000002e6), "2000000.0", rf"make 300\.0001\d*% .*{limit}"),
        ]:
            with self.subTest(case):
                self.output([(0.5, rate) for rate in rates])
                self.sizing(design)
                self.refused(reason)
        # The limit itself is accepted.
        self.output([(1.0, 3e6), (1.0, 3e6)])
        self.sizing("2000000.0")
        self.assertEqual(self.extract()["Chiller_Load_Sensor"], [300.0] * self.SAMPLES)
        # A spare chiller and cold condenser water take a sound loop above 100%.
        self.output([(1.0, 2.4e6), (1.0, 2.4e6)])
        self.sizing("2000000.0")
        self.assertEqual(self.extract()["Chiller_Load_Sensor"], [240.0] * self.SAMPLES)

    def test_a_missing_column_of_another_variable_has_a_message_too(self):
        self.sizing("2000000.0")
        self.output([(0.5, 0.5e6), (0.5, 0.5e6)], lambda rows: rows[0].__setitem__(3, "OTHER"))
        with self.assertRaisesRegex(ValueError, "0 columns, not one, for the Chiller Electricity Rate .W. of 'Chiller 1'"):
            self.extract()

    def test_the_command_prints_the_design_load_and_the_judged_windows(self):
        def edit(rows):
            rows[2][-2] = 8.0  # 1.3 K, before the window starts
            rows[100][-2] = 10.0  # 3.3 K inside it

        lines = self.run_command(edit).splitlines()
        # The first and the last sample of the window count, and the one before it does not.
        for sample, lowest in [(5, 5.3), (6, 2.3), (287, 2.3)]:
            with self.subTest(sample=sample):
                printed = self.run_command(lambda rows: rows[sample + 1].__setitem__(-2, 9.0))
                self.assertIn(f"lowest delta-T {lowest:.2f} K; ", printed)
        self.assertIn("CoolSys1: design cooling load 2000000 W from the sizing results", lines)
        # From 1800 s to the last sample at 86,100 s.
        # The alarm needs 3,600 s with the gate open, so 6 samples more.
        self.assertIn(
            "  CHW-0004 at the loop of the chillers and the coils (CoolSys1): design delta-T 8.33 K, "
            "alarm below 4.165 K; 1 window(s), 282 evaluated tick(s), 282 with the gate of the rule "
            "open, 276 where it could alarm; lowest delta-T 3.30 K; longest time below the line "
            "with the gate open 5 min", lines)
        case = json.loads((self.folder / "out/replay/CHW-0004/vectors.json").read_bytes())
        self.assertEqual(case["scenarios"][0]["inputs"]["Chiller_Load_Sensor"], 50.0)

    def test_the_command_ends_a_refused_input_with_its_reason_and_no_traceback(self):
        for case, edit, reason in [
            ("short row", lambda rows: rows[7].pop(), "data row 7 has 12 values and ends before column 13"),
            ("a cell above the limit of the reader",
             lambda rows: rows[7].__setitem__(2, "x" * (csv.field_size_limit() + 1)),
             "eplusout.csv: not readable as CSV: field larger than field limit"),
            ("blank line", lambda rows: rows[7].clear(), "cannot parse EnergyPlus Date/Time ''"),
            ("no cooling rate", lambda rows: rows[7].__setitem__(5, ""), "is '' in data row 7, not a number"),
            ("a temperature that is no number", lambda rows: rows[7].__setitem__(-2, "nan"),
             "the System Node Temperature of 'In' is 'nan' in data row 7, not a number from -60 to 150 C"),
            ("a long cell of another variable", lambda rows: rows[7].__setitem__(2, "x" * 10**5),
             "the Chiller Part Load Ratio of 'Chiller 1' is 'xxx"),
        ]:
            with self.subTest(case):
                self.refused_run(re.escape(reason), edit)

    def test_the_cooling_rate_of_every_chiller_is_requested(self):
        model = harness.patch_plant({}, [self.loop()], (7, 6), (7, 12))
        requested = {
            (r["key_value"], r["reporting_frequency"]) for r in model["Output:Variable"].values()
            if r["variable_name"] == "Chiller Evaporator Cooling Rate"
        }
        self.assertEqual(requested, {(c, "Timestep") for c in self.CHILLERS})


class DesignDeltaTTests(PlantRun):
    """`design_delta_t` of CHW-0004 and HW-0004 is the one that the sizing results give the loop."""

    def design(self, supply, back, kind="chw"):
        self.sizing("2000000.0", temperatures=(("COOLSYS1", supply, back),))
        return harness.loop_design_delta_t_k(self.csv.with_name("eplusout.eio"), "CoolSys1", kind)

    def test_supply_minus_return_is_the_value_of_a_cooling_and_of_a_heating_loop(self):
        # As EnergyPlus 25.1.0 writes them for the model that both cards quote.
        self.assertEqual(self.design("6.67000", "-1.66000"), 8.33)
        self.assertEqual(self.design("82.00000", "71.00000", "hw"), 11.0)

    def test_a_value_that_is_no_plausible_delta_t_is_refused(self):
        for case, supply, back, reason in [
            ("zero", "6.67", "6.67", "supply temperature is '6.67' and its design return temperature '6.67'"),
            ("a thousandth of a kelvin", "6.67", "6.669", "'6.669'"),
            ("just below the least", "6.67", "5.67001", "'5.67001'"),
            ("just above the most", "6.67", "-43.33001", "'-43.33001'"),
            ("negative", "6.67", "15.0", "'15.0'"),
            ("blank", "6.67", "", "return temperature ''"),
            ("not finite", "6.67", "-inf", "'-inf'"),
            ("long", "6.67", "9" * 10**5, r"'9{80}\.\.\.'"),
        ]:
            with self.subTest(case), self.assertRaisesRegex(
                    ValueError, f"design delta-T of 'CoolSys1' is not a number from 1 to 50 K: .*{reason}") as caught:
                self.design(supply, back)
            self.assertLess(len(str(caught.exception)), 600)
        self.assertEqual(self.design("6.67", "5.67"), 1.0)
        self.assertEqual(self.design("6.67", "-43.33"), 50.0)

    def test_a_supply_temperature_outside_the_range_of_its_kind_of_loop_is_refused(self):
        for case, kind, supply, back in [
            ("the quoted chilled water loop in °F", "chw", "44.006", "29.012"),
            ("the quoted heating loop in °F", "hw", "179.6", "159.8"),
            ("chilled water of 0 °C in °F", "chw", "32.0", "17.0"),
            ("a heating loop of 38 °C in °F", "hw", "100.4", "80.6"),
            ("just too warm for chilled water", "chw", "25.00001", "15.0"),
            ("just too cold for chilled water", "chw", "-10.00001", "-20.0"),
            ("just too hot for hot water", "hw", "100.00001", "80.0"),
            ("just too cold for hot water", "hw", "19.99999", "10.0"),
            ("text", "chw", "Autosize", "-1.66"),
            ("nan", "chw", "nan", "-1.66"),
            ("infinite", "hw", "inf", "-1.66"),
            ("long", "chw", "9" * 10**5, "-1.66"),
        ]:
            with self.subTest(case), self.assertRaisesRegex(
                    ValueError, "design supply temperature of 'CoolSys1' is '.*', not a number from "
                    f"{'-10 to 25' if kind == 'chw' else '20 to 100'} °C$") as caught:
                self.design(supply, back, kind)
            self.assertLess(len(str(caught.exception)), 600)
        for kind, supply in [("chw", 25.0), ("chw", -10.0), ("hw", 100.0), ("hw", 20.0)]:
            self.assertEqual(self.design(supply, supply - 8.0, kind), 8.0)

    def test_a_value_that_is_missing_or_not_to_be_trusted_is_refused(self):
        self.design("6.67", "-1.66")
        eio = self.csv.with_name("eplusout.eio")
        whole = eio.read_text()
        rows = {side: f" Component Sizing Information, PlantLoop, COOLSYS1, Design {side} Temperature [C], {v}\n"
                for side, v in (("Supply", 6.67), ("Return", -1.66))}
        for case, text, reason in [
            ("no supply", whole.replace(rows["Supply"], ""), "no 'Design Supply Temperature .C.' for the plant loop"),
            ("no return", whole.replace(rows["Return"], ""), "no 'Design Return Temperature .C.' for the plant loop"),
            ("another unit", whole.replace("Temperature [C]", "Temperature [F]"), "no 'Design Supply Temperature .C.'"),
            ("only another loop", whole.replace("COOLSYS1,", "COOLSYS1_DEMAND,"), "no 'Design Supply Temperature .C.'"),
            ("two values", whole + rows["Supply"].replace("6.67", "7.0"),
             "two design supply temperatures for 'CoolSys1', '6.67' and '7.0'"),
            ("cut", whole[:whole.index(rows["Return"]) + len(rows["Return"]) - 2], "ends inside the line with the design return temperature"),
        ]:
            with self.subTest(case), self.assertRaisesRegex(ValueError, reason):
                eio.write_text(text)
                harness.loop_design_delta_t_k(eio, "CoolSys1", "chw")
        eio.unlink()
        with self.assertRaisesRegex(ValueError, "no sizing results at .*design supply temperature of 'CoolSys1'"):
            harness.loop_design_delta_t_k(eio, "CoolSys1", "chw")

    def test_a_refused_value_ends_the_command_with_its_reason(self):
        self.refused_run("at the loop 'CoolSys1': refused, .*design delta-T of 'CoolSys1' is not a number",
                         temperatures=(("COOLSYS1", 6.67, 6.67),))

    def test_the_cards_take_the_value_in_the_unit_of_the_sizing_results(self):
        for rule in harness.DELTA_T_RULES:
            card, _ = harness.read_card(next((harness.REPO / "faults").glob(f"*/{rule}")))
            self.assertEqual(card["params"]["design_delta_t"]["unit"], "°C")

    def test_the_replayed_graph_differs_from_the_shipped_one_in_the_value_alone(self):
        self.run_command(temperatures=(("COOLSYS1", 6.67, -1.66),))
        shipped = json.loads((harness.REPO / "faults/chw/CHW-0004/graph.cxf.jsonld").read_bytes())
        replayed_graph = json.loads((self.folder / "out/replay/CHW-0004/graph.cxf.jsonld").read_bytes())
        moved = [(a, b) for a, b in zip(shipped["@graph"], replayed_graph["@graph"], strict=True) if a != b]
        self.assertEqual([a["@id"].rsplit(":", 1)[1] for a, _ in moved], ["chw_0004.designDt.k"])
        self.assertEqual(moved[0][1]["S231:value"]["@value"], "8.33")
        moved[0][1]["S231:value"]["@value"] = moved[0][0]["S231:value"]["@value"]
        self.assertEqual(shipped, replayed_graph)

    def test_hw_0004_takes_the_value_of_its_own_loop(self):
        self.sizing(temperatures=(("COOLSYS1", 6.67, -1.66), ("HEATSYS1", 80.0, 65.0)))

        def extract(supply_c, ratio=0.5):
            columns = {
                "ENVIRONMENT:Site Outdoor Air Drybulb Temperature [C](TimeStep)": 1.0,
                "HOT OUT:System Node Temperature [C](TimeStep)": supply_c,
                "HOT IN:System Node Temperature [C](TimeStep)": 65.0,
                "HOT OUT:System Node Setpoint Temperature [C](TimeStep)": 80.0,
                "BOILER:Boiler Part Load Ratio [](TimeStep)": ratio,
                "PUMP:Pump Electricity Rate [W](TimeStep)": 5.0,
                "PUMP:Pump Mass Flow Rate [kg/s](TimeStep)": 9.0}
            with self.csv.open("w", newline="") as f:
                csv.writer(f).writerows([["Date/Time", *columns], *([["", *columns.values()]] * self.SAMPLES)])
            loop = harness.Loop("hw", "HeatSys1", ("loop", "pumps"),
                                {"out_node": "Hot out", "in_node": "Hot in", "sp_node": "Hot out"},
                                ["Boiler"], ["Pump"])
            harness.extract_plant(self.csv, [loop])
            return self.accepted(loop).places

        # The floor of the ratio, which is what a rounding to three decimals gave before.
        for ratio, firing in [(0.0005, True), (math.nextafter(0.0005, 0.0), False), (0.0, False), (1.2, True)]:
            with self.subTest(ratio=ratio):
                place, = extract(80.0, repr(ratio))
                self.assertEqual(place.points["Run_Status"], [firing] * self.SAMPLES)
                self.assertEqual(round(ratio, 3) > 0.0, firing)

        place, = extract(80.0)
        self.assertEqual((place.design_delta_t, place.counted, place.suffix), (15.0, True, ""))
        rule = harness.REPO / "faults/hw/HW-0004"
        with redirect_stdout(io.StringIO()) as printed:
            (case,), not_counted = harness.emit_delta_t_cases(
                "HW-0004", rule, [place], self.folder / "replay", "b", harness.NotReplayed())
        self.assertIn("design delta-T 15 K, alarm below 7.5 K; 1 window(s), 90 evaluated tick(s), "
                      "90 with the gate of the rule open, 60 where it could alarm; lowest delta-T 15.00 K",
                      printed.getvalue())
        self.assertEqual((case.name, not_counted), ("HW-0004", set()))
        # The windows of the harness ask for a firing boiler, not for the pump speed of the card.
        expect = json.loads((case / "vectors.json").read_bytes())["scenarios"][0]["expect"]
        self.assertEqual({e["output"] for e in expect}, {"yFault"})
        graph = json.loads((case / "graph.cxf.jsonld").read_bytes())
        self.assertEqual([node["S231:value"]["@value"] for node in graph["@graph"]
                          if node["@id"].endswith("designDt.k")], ["15.0"])
        with self.assertRaisesRegex(ValueError, "the System Node Temperature of 'Hot out' is 'nan' in data row 1"):
            extract("nan")


class DeltaTPlaceTests(PlantRun):
    """CHW-0004 is read at the headers that serve the coils, and the primary loop is kept apart."""

    BRIDGE = ("HeatExchanger:FluidToFluid", "Bridge")

    @staticmethod
    def branches(plant, loop, side, *equipment):
        """Put this equipment, beside a pump and a pipe, on one side of the loop."""
        key = f"{loop} {side}"
        plant["PlantLoop"][loop][f"{side}_side_branch_list_name"] = key
        plant["BranchList"][key] = {"branches": [{"branch_name": key}]}
        plant["Branch"][key] = {"components": [
            {"component_object_type": kind, "component_name": name}
            for kind, name in (("Pump:VariableSpeed", f"{key} pump"), ("Pipe:Adiabatic", f"{key} pipe"),
                               *equipment)]}

    def second_loop(self, plant):
        """A decoupled plant as two loops with a heat exchanger between them."""
        plant["PlantLoop"]["Sec"] = {"plant_side_outlet_node_name": "Sec out",
                                     "plant_side_inlet_node_name": "Sec in"}
        self.branches(plant, "CoolSys1", "demand", self.BRIDGE)
        # EnergyPlus does not tell upper from lower case.
        self.branches(plant, "Sec", "plant", ("HEATEXCHANGER:FLUIDTOFLUID", "BRIDGE"))
        self.branches(plant, "Sec", "demand", ("Coil:Cooling:Water", "Coil"))

    def common_pipe(self, plant):
        """A decoupled plant as one loop whose demand side is the secondary loop."""
        plant["PlantLoop"]["CoolSys1"] |= {
            "common_pipe_simulation": "TwoWayCommonPipe",
            "demand_side_inlet_node_name": "Sec out", "demand_side_outlet_node_name": "Sec in"}
        self.branches(plant, "CoolSys1", "demand", ("Coil:Cooling:Water", "Coil"))

    @staticmethod
    def secondary(supply, back):
        """The columns of the secondary headers, before those of the primary loop."""
        def edit(rows):
            for i, row in enumerate(rows):
                row[2:2] = ([f"SEC {side}:System Node Temperature [C](TimeStep)" for side in ("OUT", "IN")]
                            if i == 0 else [supply, back])
        return edit

    def case(self, name):
        directory = self.folder / "out/replay" / name
        graph = json.loads((directory / "graph.cxf.jsonld").read_bytes())
        value, = (n["S231:value"]["@value"] for n in graph["@graph"] if n["@id"].endswith("designDt.k"))
        return json.loads((directory / "vectors.json").read_bytes())["scenarios"][0], value

    def test_both_shapes_of_a_decoupled_plant_are_read_at_the_secondary_headers(self):
        for shape, loop, sizing, value in [
            (self.second_loop, "Sec", (("COOLSYS1", 6.67, -1.66), ("SEC", 7.0, 1.0)), "6.0"),
            (self.common_pipe, "CoolSys1", (("COOLSYS1", 6.67, -1.66),), "8.33"),
        ]:
            with self.subTest(shape.__name__):
                printed = self.run_command(self.secondary(8.0, 13.5), shape, sizing)
                counted, design = self.case("CHW-0004")
                self.assertEqual(design, value)
                self.assertEqual(
                    [counted["inputs"][f"{side}_Chilled_Water_Temperature_Sensor"]
                     for side in ("Leaving", "Entering")], [8.0, 13.5])
                primary, design = self.case("CHW-0004__primary_loop")
                self.assertEqual(design, "8.33")
                self.assertEqual(
                    [primary["inputs"][f"{side}_Chilled_Water_Temperature_Sensor"]
                     for side in ("Leaving", "Entering")], [6.7, 12.0])
                self.assertIn(f"CHW-0004 at the secondary headers ({loop}): design", printed)
                self.assertIn("lowest delta-T 5.50 K", printed)
                self.assertIn("CHW-0004 at the primary loop (CoolSys1), not counted: design", printed)
                self.assertIn("lowest delta-T 5.30 K", printed)
                self.assertEqual(self.verified.call_args.args[2], {"CHW-0004__primary_loop"})
                self.assertIn("An alarm is a false positive.", counted["description"])
                self.assertIn("an alarm here is no false positive of the rule", primary["description"])

    def test_a_loop_that_serves_its_coils_itself_is_read_there_and_nowhere_else(self):
        for none in ({}, {"common_pipe_simulation": "None"}, {"common_pipe_simulation": ""}):
            def model(plant):
                plant["PlantLoop"]["CoolSys1"] |= none
                self.branches(plant, "CoolSys1", "demand", ("Coil:Cooling:Water", "Coil"))

            with self.subTest(none):
                printed = self.run_command(None, model)
                self.assertIn("CHW-0004 at the loop of the chillers and the coils (CoolSys1): ", printed)
                self.assertNotIn("primary loop", printed)
                self.assertEqual(self.verified.call_args.args[2], set())
                self.assertFalse((self.folder / "out/replay/CHW-0004__primary_loop").exists())

    def test_a_plant_whose_secondary_headers_are_not_known_is_refused(self):
        def no_second_loop(plant):
            self.second_loop(plant)
            del plant["PlantLoop"]["Sec"]

        def two_second_loops(plant):
            self.second_loop(plant)
            plant["PlantLoop"]["Third"] = dict(plant["PlantLoop"]["Sec"])

        def coils_on_both(plant):
            self.second_loop(plant)
            self.branches(plant, "CoolSys1", "demand", self.BRIDGE, ("Coil:Cooling:Water", "Coil"))

        def cooling_behind(plant):
            self.second_loop(plant)
            self.branches(plant, "Sec", "plant", self.BRIDGE, ("DistrictCooling:Water", "purchased"))

        def one_of_two_bridges(plant):
            self.second_loop(plant)
            self.branches(plant, "CoolSys1", "demand", self.BRIDGE, (self.BRIDGE[0], "Other"))

        def both_shapes(plant):
            self.second_loop(plant)
            plant["PlantLoop"]["CoolSys1"]["common_pipe_simulation"] = "CommonPipe"

        for model, reason in [
            (no_second_loop, "0 loops, not one, have its heat exchangers"),
            (two_second_loops, "2 loops, not one"),
            (coils_on_both, "serves other equipment beside a heat exchanger"),
            (cooling_behind, "supply branches of 'Sec' hold .*PURCHASED"),
            (one_of_two_bridges, "supply branches of 'Sec' hold .*and not exactly its heat exchangers"),
            (both_shapes, "has a common pipe and also serves a heat exchanger"),
        ]:
            with self.subTest(model.__name__):
                printed = self.refused_run(
                    "not replayed: CHW-0004 at the loop 'CoolSys1': refused, the secondary headers of "
                    f".*'CoolSys1'.* are not known: .*{reason}", self.secondary(8.0, 13.5), model)
                # The other rules do not read the secondary loop.
                self.assertIn("1 refused", printed.splitlines()[-1])
                self.assertEqual({d.name[:8] for d in self.verified.call_args.args[0]}, {"CHW-0007", "CHW-0009"})

    def test_a_decoupled_heating_plant_is_refused(self):
        def heating(plant):
            plant["PlantLoop"]["HeatSys1"] = {
                "plant_side_outlet_node_name": "Hot out", "plant_side_inlet_node_name": "Hot in",
                "loop_temperature_setpoint_node_name": "Hot out",
                "demand_side_inlet_node_name": "Coil in", "demand_side_outlet_node_name": "Coil out"}
            self.branches(plant, "HeatSys1", "plant", ("Boiler:HotWater", "Boiler"))
            self.branches(plant, "HeatSys1", "demand", ("Coil:Heating:Water", "Coil"))

        def common_pipe(plant):
            plant["PlantLoop"]["HeatSys1"]["common_pipe_simulation"] = "TwoWayCommonPipe"

        def heat_exchanger(plant):
            self.branches(plant, "HeatSys1", "demand", self.BRIDGE)

        def heat_exchanger_beside_a_coil(plant):
            self.branches(plant, "HeatSys1", "demand", ("Coil:Heating:Water", "Coil"),
                          ("HEATEXCHANGER:FLUIDTOFLUID", "Bridge"))

        for shape, reason in [
            (common_pipe, "has a common pipe"),
            (heat_exchanger, r"serves a heat exchanger \('HEATEXCHANGER:FLUIDTOFLUID BRIDGE'\)"),
            (heat_exchanger_beside_a_coil, r"serves a heat exchanger \('HEATEXCHANGER:FLUIDTOFLUID BRIDGE'\)"),
        ]:
            def model(plant):
                heating(plant)
                shape(plant)

            with self.subTest(shape.__name__):
                plant = {"PlantLoop": {}, "BranchList": {}, "Branch": {}}
                model(plant)
                loop, = harness.plant_nodes(plant)
                self.assertRegex(
                    loop.refused["loop"],
                    f"^the loop of the boilers 'HeatSys1' {reason}, so coils can be on a secondary loop")
                self.assertLess(len(loop.refused["loop"]), 600)
                self.assertTrue(loop.accepts("pumps"))

        # The same plant with its coils on the loop of the boilers is read there.
        for none in ({}, {"common_pipe_simulation": "None"}, {"common_pipe_simulation": ""}):
            plant = {"PlantLoop": {}, "BranchList": {}, "Branch": {}}
            heating(plant)
            plant["PlantLoop"]["HeatSys1"] |= none
            with self.subTest(none):
                loop, = harness.plant_nodes(plant)
                self.assertEqual((loop.nodes["out_node"], loop.nodes["in_node"]), ("Hot out", "Hot in"))
                self.assertEqual(loop.refused, {})

    def test_an_output_without_a_usable_temperature_at_the_headers_is_refused(self):
        sizing = (("COOLSYS1", 6.67, -1.66), ("SEC", 6.67, -1.66))
        for edit, reason in [
            (None, "0 columns, not one, for the System Node Temperature .C. of 'Sec out'"),
            (self.secondary(8.0, "nan"), "the System Node Temperature of 'Sec in' is 'nan' in data row 1, not a number"),
            (self.secondary("", 13.5), "the System Node Temperature of 'Sec out' is '' in data row 1, not a number"),
            (self.secondary("x" * 10**5, 13.5), r"'Sec out' is 'x{80}\.\.\.' in data row 1, not a number"),
        ]:
            with self.subTest(reason):
                self.refused_run(f"not replayed: CHW-0004 at the loop 'CoolSys1': refused, .*{reason}",
                                 edit, self.second_loop, sizing)

    def test_the_temperatures_at_the_headers_are_requested(self):
        secondary = {"name": "Sec", "out_node": "Sec out", "in_node": "Sec in"}
        model = harness.patch_plant({}, [self.loop(secondary=secondary)], (7, 6), (7, 12))
        requested = {r["key_value"] for r in model["Output:Variable"].values()
                     if r["variable_name"] == "System Node Temperature"}
        self.assertEqual(requested, {"Out", "In", "Sec out", "Sec in"})

    def test_the_rule_must_judge_in_every_window_of_both_places(self):
        def edit(rows):
            self.secondary(8.0, 13.5)(rows)
            for row in rows[100:120]:
                row[7] = row[11] = 0.1e6  # the cooling rates: 10% load, so two windows
        self.run_command(edit, self.common_pipe)
        for name in ("CHW-0004", "CHW-0004__primary_loop"):
            with self.subTest(name):
                expect = self.case(name)[0]["expect"]
                windows = [(1800, 29400), (37500, 86100)]
                self.assertEqual(
                    [(e["output"], e["equals"], (e["from_s"], e["to_s"])) for e in expect],
                    [(output, value, window) for output, value in (("yFault", False), ("yLoadOk", True))
                     for window in windows])

    def test_an_alarm_that_is_not_counted_leaves_the_exit_code_and_nothing_else_does(self):
        def run(args, *, cwd, **kwargs):
            data = json.dumps(replayed(cwd.name)).encode()
            return subprocess.CompletedProcess(args, int(cwd.name != "pass"), data, b"")

        for name, counted, expected in [
            ("fail", True, 1), ("fail", False, 0), ("no_data", False, 2), ("frame_refused", False, 2)]:
            with (self.subTest(name, counted=counted), redirect_stdout(io.StringIO()) as printed,
                  mock.patch.object(harness.subprocess, "run", run)):
                outcomes, code = harness.verify_cases(
                    [self.folder / name], self.folder / "verify.log", set() if counted else {name})
                self.assertEqual(code, expected)
                self.assertEqual(outcomes[name], "error" if name == "frame_refused" else name)
                self.assertEqual("(not counted)" in printed.getvalue(), not counted)

    def test_the_summary_says_how_long_the_line_was_crossed_and_whether_the_rule_could_alarm(self):
        rule = harness.REPO / "faults/chw/CHW-0004"
        params = harness.read_card(rule)[0]["params"]

        def summary(delta_t, load, wins):
            place = harness.DeltaTPlace("here", {
                "Leaving_Chilled_Water_Temperature_Sensor": [6.0] * len(delta_t),
                "Entering_Chilled_Water_Temperature_Sensor": [6.0 + v for v in delta_t],
                "Chiller_Load_Sensor": load}, 8.0)
            return harness.delta_t_summary("CHW-0004", params, place, wins)

        # On the line is not below it, and a closed gate starts the time again.
        delta_t = [5.0] * 15 + [3.5] * 20 + [3.0] * 30 + [4.0] * 5 + [5.0] * 50
        load = [50.0] * 30 + [40.0] + [50.0] * 89
        wins = [(1800, 1860), (3600, 7140)]
        text = summary(delta_t, load, wins)
        self.assertIn("alarm below 4 K; 2 window(s), 62 evaluated tick(s), 61 with the gate of the "
                      "rule open, 29 where it could alarm; lowest delta-T 3.00 K; longest time below "
                      "the line with the gate open 34 min", text)
        # The gate opens at the sample 31, so the rule can alarm from the sample 91 on.
        self.assertIn(" 1 where it could alarm", summary(delta_t, load, [(3600, 91 * 60)]))
        self.assertIn(" 0 where it could alarm", summary(delta_t, load, [(3600, 90 * 60)]))


class RefusedByLoopTests(unittest.TestCase):
    """A rule is replayed when every loop that it reads is accepted, and listed with a reason when not."""

    PLANT = ModelTests.PLANT | {
        "PlantLoop": {
            "CoolSys1": {
                "plant_side_outlet_node_name": "cool out", "plant_side_inlet_node_name": "cool in",
                "loop_temperature_setpoint_node_name": "cool out", "plant_side_branch_list_name": "l"},
            "HeatSys1": ModelTests.PLANT["PlantLoop"]["HeatSys1"]}}
    AIR = {
        "AirLoopHVAC": {f"VAV {i}": {
            "supply_side_outlet_node_names": f"s{i}", "supply_side_inlet_node_name": f"r{i}"} for i in (1, 2)},
        "Controller:OutdoorAir": {f"VAV {i} oa": {"mixed_air_node_name": f"m{i}"} for i in (1, 2)},
        "Fan:VariableVolume": {"VAV 1 fan": {}, "VAV 2 fan": {}},
        "Coil:Cooling:DX:TwoSpeed": {"VAV 1 coil": {}, "VAV 2 coil": {}},
    }
    # What each variable holds all day, where a test gives a column no other value.
    VALUES = {
        "Site Outdoor Air Drybulb Temperature": 5.0, "Site Outdoor Air Wetbulb Temperature": 3.0,
        "System Node Temperature": 10.0, "System Node Setpoint Temperature": 10.0,
        "Chiller Electricity Rate": 1e5, "Chiller Evaporator Cooling Rate": 5e5,
        "Fan Electricity Rate": 1e4, "Cooling Tower Fan Electricity Rate": 1e4,
        "Cooling Tower Heat Transfer Rate": 1e5, "Cooling Tower Operating Cells Count": 1.0,
        "Cooling Tower Fan Part Load Ratio": 1.0, "Pump Mass Flow Rate": 9.0,
    }
    CHILLED = {"CHW-0004", "CHW-0007__c", "CHW-0009__c"}
    HEATING = {"HW-0003", "HW-0004", "HW-0005", "HW-0010"}
    PUMPS = {"PMP-0004__p", "PMP-0005__p"}
    TOWER = {"TOWER-0005__t"}

    def setUp(self):
        self.addCleanup(setattr, harness, "STEP_S", harness.STEP_S)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def run_day(self, model, mode="plant", columns={}, sizing="", results={}, arguments=()):
        """`cli` over one day; EnergyPlus and the verifier are stand-ins.

        `columns` gives (name, variable) another value than `VALUES`, `sizing` adds to the sizing
        results, `results` gives a replay another receipt than "pass", and `arguments` are more of the command.
        Returns the replays.
        """
        (self.folder / "building.epjson").write_text(json.dumps(model))
        (self.folder / "weather.epw").touch()
        self.ran = []

        def energyplus(epjson, _epw, folder):
            self.ran.append(epjson)
            wanted = json.loads(epjson.read_bytes())["Output:Variable"].values()
            names, row = ["Date/Time"], [""]
            for request in wanted:
                key, variable = request["key_value"], request["variable_name"]
                names.append(f"{key}:{variable} [{harness.VARIABLES[variable][0]}](TimeStep)")
                row.append(columns.get((key, variable), self.VALUES.get(variable, 0.5)))
            folder.mkdir(exist_ok=True)
            with (folder / "eplusout.csv").open("w", newline="") as f:
                csv.writer(f).writerows([names, *(
                    [f" 07/06  {i // 12:02}:{i % 12 * 5:02}:00", *row[1:]] for i in range(1, 289))])
            head = " Component Sizing Information, PlantLoop"
            (folder / "eplusout.eio").write_text("".join(
                f"{head}, {loop}, Design Capacity [W], 1e6\n{head}, {loop}, Design Supply Temperature [C], {supply}\n"
                f"{head}, {loop}, Design Return Temperature [C], {supply - 8.0}\n"
                for loop, supply in (("COOLSYS1", 7.0), ("PROCESS", 12.0), ("HEATSYS1", 80.0))
                if f"{loop}," not in sizing) + sizing)
            return folder / "eplusout.csv"

        def verifier(args, *, cwd, **_):
            name = results.get(cwd.name, "pass")
            return subprocess.CompletedProcess(args, int(name != "pass"), json.dumps(replayed(name)).encode(), b"")

        argv = ["harness", "run", "--building", str(self.folder), "--out", str(self.folder / "out"),
                "--mode", mode, "--begin", "7-6", "--end", "7-6", *arguments]
        printed = io.StringIO()
        states = {"AHU-0037": harness.ALL_OS}  # the harness cannot parse those of this card
        with (mock.patch("sys.argv", argv), mock.patch.object(harness, "OCE", Path(__file__)),
              mock.patch.object(harness, "run_energyplus", energyplus),
              mock.patch.object(harness.subprocess, "run", verifier),
              mock.patch.object(harness, "OS_OVERRIDE", states),
              redirect_stdout(printed), redirect_stderr(printed)):
            try:
                harness.cli()
            except SystemExit as ended:
                self.code = ended.code
        self.printed = printed.getvalue()
        self.assertNotIn("Traceback", self.printed)
        replay = self.folder / "out/replay"
        return {d.name for d in replay.iterdir()} if replay.is_dir() else set()

    def not_replayed(self, kind="refused, "):
        """The rules of the report by place, and the last line of it."""
        lines = self.printed.splitlines()
        found = {}
        for line in lines:
            m = re.match(rf"not replayed: ([A-Z0-9, -]+) at (.*?): {kind}", line)
            if m:
                found[m[2]] = set(m[1].split(", "))
        return found, lines[-1]

    @staticmethod
    def rules(cases):
        return {case.split("__")[0] for case in cases}

    def test_a_sound_plant_is_replayed_whole(self):
        self.assertEqual(self.run_day(self.PLANT), self.CHILLED | self.HEATING | self.PUMPS | self.TOWER)
        self.assertEqual(self.code, 0)
        found, last = self.not_replayed()
        self.assertEqual(found, {})
        self.assertRegex(last, r"^(\d+) rule\(s\) not replayed, or not at every loop and machine: \1 excluded$")

    def test_a_refused_loop_leaves_the_rules_of_the_others(self):
        change = ModelTests.changed
        cool, heat, tower = "the loop 'CoolSys1'", "the loop 'HeatSys1'", "the loop 'Tower'"
        head = " Component Sizing Information, PlantLoop, COOLSYS1, Design"
        for case, arguments, refused in [
            ("chilled water loop without a node", (change(
                self.PLANT, ("PlantLoop", "CoolSys1", "plant_side_inlet_node_name"), None),), {cool: self.CHILLED}),
            ("heating loop without a node", (change(
                self.PLANT, ("PlantLoop", "HeatSys1", "plant_side_inlet_node_name"), None),), {heat: self.HEATING}),
            ("condenser loop without a node", (change(
                self.PLANT, ("CondenserLoop", "Tower", "condenser_side_inlet_node_name"), None),), {tower: self.TOWER}),
            ("heating loop with a common pipe", (change(
                self.PLANT, ("PlantLoop", "HeatSys1", "common_pipe_simulation"), "CommonPipe"),), {heat: self.HEATING}),
            ("other equipment beside the chiller", (change(
                self.PLANT, ("Branch", "l", "components"), [
                    *self.PLANT["Branch"]["l"]["components"],
                    {"component_object_type": "DistrictCooling:Water", "component_name": "d"}]),), {cool: self.CHILLED}),
            ("a temperature of a chiller", (self.PLANT, "plant", {("c", "Chiller Evaporator Outlet Temperature"): "nan"}),
             {cool: self.CHILLED}),
            ("a temperature of the heating loop", (self.PLANT, "plant", {("e", "System Node Temperature"): 1e9}),
             {heat: self.HEATING}),
            ("the ratio of a boiler", (self.PLANT, "plant", {("b", "Boiler Part Load Ratio"): -5}), {heat: self.HEATING}),
            ("the power of a pump", (self.PLANT, "plant", {("p", "Pump Electricity Rate"): "inf"}), {heat: self.PUMPS}),
            ("the flow of a pump", (self.PLANT, "plant", {("p", "Pump Mass Flow Rate"): "nan"}),
             {heat: self.PUMPS | self.HEATING}),
            ("a ratio of a tower", (self.PLANT, "plant", {("t", "Cooling Tower Air Flow Rate Ratio"): 80.0}),
             {tower: self.TOWER}),
            ("the wet bulb", (self.PLANT, "plant", {("Environment", "Site Outdoor Air Wetbulb Temperature"): ""}),
             {tower: self.TOWER}),
            ("the outdoor temperature", (self.PLANT, "plant", {("Environment", "Site Outdoor Air Drybulb Temperature"): ""}),
             {cool: self.CHILLED, heat: self.HEATING, tower: self.TOWER}),
            ("a design temperature in °F", (self.PLANT, "plant", {}, (
                f"{head} Capacity [W], 1e6\n{head} Supply Temperature [C], 44.6\n{head} Return Temperature [C], 30.2\n")),
             {cool: self.CHILLED}),
        ]:
            with self.subTest(case):
                cases = self.run_day(*arguments)
                everything = self.CHILLED | self.HEATING | self.PUMPS | self.TOWER
                self.assertEqual(cases, everything - set().union(*refused.values()))
                self.assertEqual(self.code, harness.EXIT_REFUSED)
                found, last = self.not_replayed()
                self.assertEqual(found, {place: self.rules(cases) for place, cases in refused.items()})
                self.assertRegex(last, rf": {sum(map(len, found.values()))} refused, \d+ excluded$")

    def test_each_of_two_chilled_water_loops_is_replayed_with_its_own_chiller(self):
        model = json.loads(json.dumps(self.PLANT))
        model["PlantLoop"]["Process"] = {
            "plant_side_outlet_node_name": "process out", "plant_side_inlet_node_name": "process in",
            "loop_temperature_setpoint_node_name": "process out", "plant_side_branch_list_name": "second"}
        model["BranchList"]["second"] = {"branches": [{"branch_name": "second"}]}
        model["Branch"]["second"] = {"components": [
            {"component_object_type": "Chiller:Electric:EIR", "component_name": "Process chiller"}]}
        model["Chiller:Electric:EIR"]["Process chiller"] = {}
        second = {"CHW-0004__process", "CHW-0007__process_chiller", "CHW-0009__process_chiller"}
        rates = {("c", "Chiller Evaporator Cooling Rate"): 5e5, ("Process chiller", "Chiller Evaporator Cooling Rate"): 7e5}
        cases = self.run_day(model, columns=rates)
        self.assertEqual((cases, self.code), (
            {"CHW-0004__coolsys1", "CHW-0007__c", "CHW-0009__c"} | second | self.HEATING | self.PUMPS | self.TOWER, 0))
        for name, load, design in [("coolsys1", 50.0, "8.0"), ("process", 70.0, "8.0")]:
            case = json.loads((self.folder / f"out/replay/CHW-0004__{name}/vectors.json").read_bytes())
            self.assertEqual(case["scenarios"][0]["inputs"]["Chiller_Load_Sensor"], load)
        # One of the two refused leaves the other.
        cases = self.run_day(model, columns={("Process chiller", "Chiller Part Load Ratio"): "nan"})
        self.assertEqual((cases & second, self.code), (set(), harness.EXIT_REFUSED))
        self.assertLessEqual({"CHW-0004__coolsys1", "CHW-0007__c"}, cases)
        self.assertEqual(self.not_replayed()[0], {"the loop 'Process'": self.rules(second)})

    def test_a_refused_air_loop_leaves_the_others(self):
        sound = self.run_day(self.AIR, "airloop")
        self.assertEqual(self.code, 0, self.printed)
        self.assertEqual({case.split("__")[1] for case in sound}, {"VAV_1", "VAV_2"})
        first = {case for case in sound if case.endswith("VAV_1")}
        for case, model, columns in [
            ("no fan", ModelTests.changed(self.AIR, ("Fan:VariableVolume", "VAV 2 fan"), None), {}),
            ("a temperature", self.AIR, {("r2", "System Node Temperature"): 1e9}),
            ("no setpoint", self.AIR, {("s2", "System Node Setpoint Temperature"): -999.0}),
        ]:
            with self.subTest(case):
                self.assertEqual(self.run_day(model, "airloop", columns), first)
                self.assertEqual(self.code, harness.EXIT_REFUSED)
                self.assertEqual(list(self.not_replayed()[0]), ["the air loop 'VAV 2'"])
                self.assertLessEqual(self.rules(first), self.not_replayed()[0]["the air loop 'VAV 2'"])

    def test_energyplus_does_not_run_for_a_model_with_nothing_to_replay(self):
        plant = ModelTests.changed(self.PLANT, ("PlantLoop", "HeatSys1"), None)
        del plant["CondenserLoop"], plant["PlantLoop"]["CoolSys1"]["plant_side_inlet_node_name"]
        air = ModelTests.changed(self.AIR, ("Fan:VariableVolume",), None)
        for model, mode in [(plant, "plant"), (air, "airloop"), ({}, "plant"), ({}, "airloop")]:
            with self.subTest(mode, model=sorted(model)[:1]):
                self.assertEqual((self.run_day(model, mode), self.ran), (set(), []))
                self.assertEqual(self.code, harness.EXIT_REFUSED)

    def test_an_error_comes_before_a_find_and_a_find_before_a_refusal(self):
        heat = ("e", "System Node Temperature")
        cool = [("c", "Chiller Evaporator Outlet Temperature"), heat]
        air = ("r2", "System Node Temperature")
        for model, mode, bad, second, third in [
                (self.PLANT, "plant", heat, "CHW-0004", "CHW-0009__c"),
                (self.AIR, "airloop", air, "AHU-0002__VAV_1", "AHU-0003__VAV_1")]:
            for refused, results, code in [
                (False, {}, 0),
                (False, {second: "fail"}, 1),
                (False, {second: "malformed"}, 2),
                (False, {second: "malformed", third: "fail"}, 2),
                (False, {second: "fail", third: "malformed"}, 2),
                (True, {}, 3),
                (True, {second: "fail"}, 1),
                (True, {second: "no_data"}, 2),
                (True, {second: "malformed", third: "fail"}, 2),
            ]:
                with self.subTest(mode, refused=refused, results=results):
                    cases = self.run_day(model, mode, {bad: "nan"} if refused else {}, results=results)
                    self.assertLessEqual({second, third}, cases)
                    self.assertEqual(self.code, code, self.printed)
                    if mode == "plant":
                        self.assertEqual("verification failed" in self.printed, bool(results))
        # All that the run could replay is refused: no case is left, and that is no error.
        plant = ModelTests.changed(self.PLANT, ("CondenserLoop",), None)
        pumps = ("p", "Pump Electricity Rate")
        self.assertEqual(self.run_day(plant, columns=dict.fromkeys([*cool, pumps], "nan")), set())
        self.assertEqual(self.code, 3)

    @classmethod
    def beside(cls, name, *equipment, model=None):
        """The model with another loop that has this equipment on its supply branches."""
        model = json.loads(json.dumps(model or cls.PLANT))
        model["PlantLoop"][name] = {"plant_side_branch_list_name": name}
        model["BranchList"][name] = {"branches": [{"branch_name": name}]}
        model["Branch"][name] = {"components": [
            {"component_object_type": kind, "component_name": item} for kind, item in equipment]}
        return model

    @staticmethod
    def renamed(model, loop, name):
        model = json.loads(json.dumps(model))
        model["PlantLoop"][name] = model["PlantLoop"].pop(loop)
        return model

    # What a run ends with that leaves a loop with a chiller or a boiler unread, and has no alarm.
    UNREAD_CODE = 3

    def test_a_loop_with_a_chiller_or_a_boiler_that_is_not_read_is_named_with_its_rules(self):
        chilled, heating, pumps = (self.rules(cases) for cases in (self.CHILLED, self.HEATING, self.PUMPS))
        # The rules that are left out by design are listed once, with their own reason.
        everything = self.CHILLED | self.HEATING | self.PUMPS | self.TOWER
        types = r"no.* of the type Chiller:Electric:ReformulatedEIR or Chiller:Electric:EIR that"
        electric = json.loads(json.dumps(self.PLANT).replace("Chiller:Electric:EIR", "Chiller:Electric"))
        for case, model, cases, unread, reason in [
            ("a heating loop with another name", self.renamed(self.PLANT, "HeatSys1", "Boiler Loop"),
             self.CHILLED | self.TOWER, {"Boiler Loop": heating | pumps}, "holds 'BOILER:HOTWATER B', and a heating loop is read only"),
            ("a heating loop for service water", self.renamed(self.PLANT, "HeatSys1", "HeatSys1 SWH"),
             self.CHILLED | self.TOWER, {"HeatSys1 SWH": heating | pumps}, "without SWH"),
            ("a chiller of another type", self.renamed(electric, "CoolSys1", "Chilled Water Loop"),
             self.HEATING | self.PUMPS | self.TOWER, {"Chilled Water Loop": chilled}, f"holds 'CHILLER:ELECTRIC C', and {types}"),
            ("a second heating loop", self.beside("Single Water Plant Loop", ("Boiler:HotWater", "Dummy Boiler")),
             everything, {"Single Water Plant Loop": heating | pumps}, "holds 'BOILER:HOTWATER DUMMY BOILER'"),
            ("a second chiller loop", self.beside("Process", ("Chiller:Absorption", "x")),
             everything, {"Process": chilled}, types),
            ("both on one loop", self.beside("Hot and cold", ("Boiler:Steam", "s"), ("ChillerHeater:Absorption:DirectFired", "x")),
             everything, {"Hot and cold": chilled | heating | pumps}, "CHILLERHEATER:ABSORPTION:DIRECTFIRED X"),
            ("other sources", self.beside("Other", ("DistrictHeating:Water", "x"), ("WaterHeater:Mixed", "y")), everything, {}, "rule\\(s\\) not replayed"),
        ]:
            with self.subTest(case):
                self.assertEqual(self.run_day(model), cases)
                last = self.printed.splitlines()[-1]
                merged = {}
                for line in self.printed.splitlines():
                    m = re.match(r"not replayed: ([A-Z0-9, -]+) at the loop '(.*?)': not read, it ", line)
                    if m:
                        merged.setdefault(m[2], set()).update(m[1].split(", "))
                self.assertEqual(merged, unread)
                self.assertEqual(self.not_replayed()[0], {})
                self.assertRegex(self.printed, reason)
                self.assertEqual(self.code, self.UNREAD_CODE if unread else 0)
                number = len(set().union(*unread.values()))
                self.assertRegex(last, rf": {number} at a loop that is not read, \d+ excluded$" if unread else r": \d+ excluded$")
                if not unread:
                    continue
                # The caller names the loops: the same replays, and the loops are in the report in another way.
                self.assertEqual(self.run_day(model, arguments=self.leave_out(*unread)), cases)
                self.assertEqual(self.code, 0, self.printed)
                named = {}
                for line in self.printed.splitlines():
                    m = re.match(r"not replayed: ([A-Z0-9, -]+) at the loop '(.*?)': left out by the caller, it holds '[A-Z]", line)
                    if m:
                        named.setdefault(m[2], set()).update(m[1].split(", "))
                self.assertEqual(named, unread)
                self.assertNotIn("not read", self.printed)
                self.assertRegex(self.printed.splitlines()[-1], rf": {number} left out by the caller, \d+ excluded$")

    def test_a_boiler_on_a_loop_that_is_read_for_its_chiller_is_named(self):
        model = json.loads(json.dumps(self.PLANT))
        model["Branch"]["l"]["components"].append({"component_object_type": "Boiler:HotWater", "component_name": "second"})
        self.assertEqual(self.run_day(model), self.HEATING | self.PUMPS | self.TOWER)
        self.assertEqual(self.code, harness.EXIT_REFUSED)  # CoolSys1 has other equipment beside its chiller
        self.assertRegex(self.printed, "at the loop 'CoolSys1': not read, it holds 'BOILER:HOTWATER SECOND', and .* no chiller")

    def test_an_alarm_and_an_error_come_before_a_loop_that_is_not_read(self):
        model = self.renamed(self.PLANT, "HeatSys1", "Boiler Loop")
        for result, code in [("fail", 1), ("malformed", 2)]:
            with self.subTest(result):
                self.run_day(model, results={"CHW-0004": result})
                self.assertEqual(self.code, code)

    @staticmethod
    def leave_out(*names):
        return [f"--leave-out-loop={name}" for name in names]

    def test_a_name_that_leaves_nothing_out_is_an_error_before_energyplus_runs(self):
        dummy = "Single Water Plant Loop"
        model = self.beside("SHWSys1", ("WaterHeater:Mixed", "w"), model=self.beside(dummy, ("Boiler:HotWater", "Dummy Boiler")))
        refused = ModelTests.changed(model, ("PlantLoop", "CoolSys1", "plant_side_inlet_node_name"), None)
        missing, nothing = "the model has no PlantLoop with this name", "this loop has no chiller or boiler that is not read"
        for case, plant, names, reason in [
            ("a typing error", model, ["Single Water Plant Lop"], missing),
            ("upper case", model, [dummy.upper()], missing),
            ("a blank at the end", model, [f"{dummy} "], missing),
            ("the condenser loop", model, ["Tower"], missing),
            ("a right and a wrong name", model, [dummy, "x"], missing),
            ("a loop that is read", model, ["HeatSys1"], nothing),
            ("a right name and a loop that is read", model, [dummy, "CoolSys1"], nothing),
            ("a loop with neither", model, ["SHWSys1"], nothing),
            ("a refused loop", refused, ["CoolSys1"], f"{nothing}.*a loop that is refused cannot be left out"),
            ("a wrong name where no loop is read", {"PlantLoop": {"Boilers": {}}}, ["x"], missing),
        ]:
            with self.subTest(case):
                self.run_day(plant, arguments=self.leave_out(*names))
                self.assertEqual((self.code, self.ran), (harness.EXIT_ERROR, []), self.printed)
                self.assertRegex(self.printed, rf"^simharness: --leave-out-loop '{names[-1]}': {reason}.*\n$")

    def test_one_unread_loop_that_is_not_named_still_ends_with_a_refusal(self):
        model = self.beside("Second", ("Boiler:HotWater", "s"), model=self.beside("First", ("Boiler:HotWater", "f")))
        for names, code in [([], 3), (["First"], 3), (["Second"], 3), (["First", "Second"], 0)]:
            with self.subTest(names):
                self.run_day(model, arguments=self.leave_out(*names))
                self.assertEqual(self.code, code)

    def test_a_loop_that_is_read_for_one_kind_and_named_for_the_other_keeps_the_rest(self):
        # HeatSys1 is read for its boiler, and its absorption chiller is not read.
        model = json.loads(json.dumps(self.PLANT))
        model["Branch"]["h"]["components"].append({"component_object_type": "Chiller:Absorption", "component_name": "x"})
        everything = self.CHILLED | self.HEATING | self.PUMPS | self.TOWER
        named = self.leave_out("HeatSys1")
        for case, columns, results, arguments, cases, code in [
            ("not named", {}, {}, [], everything, 3),
            ("named", {}, {}, named, everything, 0),
            ("an alarm there", {}, {"HW-0003": "fail"}, named, everything, 1),
            ("an error there", {}, {"HW-0003": "malformed"}, named, everything, 2),
            ("a refusal there", {("e", "System Node Temperature"): "nan"}, {}, named, everything - self.HEATING, 3),
        ]:
            with self.subTest(case):
                self.assertEqual(self.run_day(model, columns=columns, results=results, arguments=arguments), cases)
                self.assertEqual(self.code, code)
                self.assertEqual("left out by the caller, it holds 'CHILLER:ABSORPTION X'" in self.printed, bool(arguments))
                self.assertEqual(set(self.not_replayed()[0]), {"the loop 'HeatSys1'"} if "refusal" in case else set())
        # CoolSys1 is refused because it holds a boiler too. The name takes the boiler away, not the refusal.
        model = json.loads(json.dumps(self.PLANT))
        model["Branch"]["l"]["components"].append({"component_object_type": "Boiler:HotWater", "component_name": "second"})
        self.assertEqual(self.run_day(model, arguments=self.leave_out("CoolSys1")), everything - self.CHILLED)
        self.assertEqual(self.code, harness.EXIT_REFUSED)
        self.assertEqual(self.not_replayed()[0], {"the loop 'CoolSys1'": self.rules(self.CHILLED)})

    def test_a_model_in_which_no_loop_is_read_is_refused_also_when_every_loop_is_named(self):
        model = self.renamed(self.PLANT, "HeatSys1", "Boiler Loop")
        del model["PlantLoop"]["CoolSys1"], model["CondenserLoop"]
        for names in ([], ["Boiler Loop"]):
            with self.subTest(names):
                self.run_day(model, arguments=self.leave_out(*names))
                self.assertEqual((self.code, self.ran), (harness.EXIT_REFUSED, []))
                self.assertIn("simharness: refused, the model has no loop that the harness reads", self.printed)

    def test_a_loop_that_is_not_read_beside_one_without_a_window(self):
        # Nothing is left to judge. That is an error only where nothing is refused or unread.
        model = self.renamed(self.PLANT, "HeatSys1", "Boiler Loop")
        del model["PlantLoop"]["CoolSys1"]
        still = {("t", "Cooling Tower Fan Electricity Rate"): 0.0}
        for names, code in [([], 3), (["Boiler Loop"], 2)]:
            with self.subTest(names):
                self.assertEqual(self.run_day(model, columns=still, arguments=self.leave_out(*names)), set())
                self.assertEqual(self.code, code)

    def test_a_refused_loop_beside_one_without_a_window_is_a_refusal(self):
        # The tower never runs and the chilled water loop is refused, so no case is left.
        model = ModelTests.changed(self.PLANT, ("PlantLoop", "HeatSys1"), None)
        columns = {("t", "Cooling Tower Fan Electricity Rate"): 0.0, ("c", "Chiller Part Load Ratio"): "nan"}
        self.assertEqual(self.run_day(model, columns=columns), set())
        self.assertEqual(self.code, harness.EXIT_REFUSED)
        self.assertIn("No evaluable windows", self.printed)

    def test_the_equipment_of_an_air_loop_goes_to_the_longest_name_that_it_begins_with(self):
        model = json.loads(json.dumps(self.AIR).replace("VAV 2", "VAV 10"))
        for names in (["VAV 1", "VAV 10"], ["VAV 10", "VAV 1"]):
            with self.subTest(names):
                model["AirLoopHVAC"] = {name: model["AirLoopHVAC"][name] for name in names}
                loops = harness.loop_nodes(model)
                self.assertEqual({name: (loop["fan"], loop["clg_coil"], loop["mat_node"]) for name, loop in loops.items()}, {
                    "VAV 1": ("VAV 1 fan", "VAV 1 coil", "m1"), "VAV 10": ("VAV 10 fan", "VAV 10 coil", "m2")})
        del model["Fan:VariableVolume"]["VAV 1 fan"]
        self.assertIn("no Fan:VariableVolume", harness.loop_nodes(model)["VAV 1"]["refused"])

    def test_a_run_without_a_window_to_judge_is_an_error(self):
        # The condenser loop alone, whose tower never runs: no loop is refused, and no case is left.
        model = ModelTests.changed(self.PLANT, ("PlantLoop",), {})
        self.assertEqual(self.run_day(model, columns={("t", "Cooling Tower Fan Electricity Rate"): 0.0}), set())
        self.assertEqual(self.code, 2)
        self.assertIn("No evaluable windows", self.printed)

    def test_two_names_that_give_one_folder_and_a_name_with_a_path_are_kept_apart(self):
        model = json.loads(json.dumps(self.AIR).replace("VAV 1", "../../a b").replace("VAV 2", "../../a_b"))
        cases = self.run_day(model, "airloop")
        self.assertEqual({case.split("__")[1] for case in cases}, {".._.._a_b", ".._.._a_b_2"})
        self.assertEqual({path.name for path in self.folder.iterdir()}, {"building.epjson", "weather.epw", "out"})


class ExitCodeTests(unittest.TestCase):
    """What ends a run before a replay: 3 for an input that is refused, 2 for all else."""

    ENERGYPLUS = """#!/bin/sh
while [ $# -gt 0 ]; do [ "$1" = -d ] && folder=$2; shift; done
mkdir -p "$folder"
{body}
"""

    def setUp(self):
        self.addCleanup(setattr, harness, "STEP_S", harness.STEP_S)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.building = self.folder / "building"
        self.building.mkdir()
        self.model = self.building / "building.epjson"
        self.model.write_text(json.dumps(ModelTests.PLANT))
        self.weather = self.building / "weather.epw"
        self.weather.touch()

    def end(self, *arguments, energyplus=None, mode="plant"):
        """The exit code of the command and what it prints; EnergyPlus is the shell script `energyplus`."""
        environment = {"PATH": "/usr/bin:/bin"}
        if energyplus is not None:
            program = self.folder / "energyplus"
            program.write_text(self.ENERGYPLUS.replace("{body}", energyplus))
            program.chmod(0o755)
            environment["ENERGYPLUS_PATH"] = str(self.folder)
        argv = ["harness", "run", "--building", str(self.building), "--out", str(self.folder / "out"),
                "--mode", mode, "--begin", "7-6", "--end", "7-6", *arguments]
        printed = io.StringIO()
        with (mock.patch("sys.argv", argv), mock.patch.object(harness, "OCE", Path(__file__)),
              mock.patch.dict(harness.os.environ, environment, clear=True),
              redirect_stdout(printed), redirect_stderr(printed), self.assertRaises(SystemExit) as ended):
            harness.cli()
        self.assertNotIn("Traceback", printed.getvalue())
        return ended.exception.code, printed.getvalue()

    def test_the_codes_are_those_of_the_readme(self):
        self.assertEqual((harness.EXIT_FAILED, harness.EXIT_ERROR, harness.EXIT_REFUSED), (1, 2, 3))
        text = (harness.REPO / "tools/simharness/README.md").read_text()
        section = text.split("### Exit codes\n")[1].split("\n### ")[0]
        self.assertEqual(re.findall(r"^\| (\d) \|", section, re.M), ["2", "1", "3", "0"])

    def test_no_energyplus_and_an_energyplus_without_a_csv_are_errors(self):
        code, printed = self.end()
        self.assertEqual(code, 2, printed)
        self.assertIn("simharness: set ENERGYPLUS_PATH", printed)
        old = self.folder / "out/ep/eplusout.csv"
        for body, reason in [
            ("echo no licence >&2", "produced no CSV; .*no licence"),
            ('echo Date/Time > "$folder/eplusout.csv"; exit 1', "ended with exit status 1"),
            ("printf '\\377' >&2", "produced no CSV"),
        ]:
            with self.subTest(reason):
                old.parent.mkdir(parents=True, exist_ok=True)
                old.write_text("the output of an earlier run\n")
                old.with_suffix(".eio").write_text("its sizing results\n")
                code, printed = self.end(energyplus=body)
                self.assertEqual(code, 2, printed)
                self.assertRegex(printed, f"simharness: EnergyPlus {reason}")
                self.assertFalse(old.with_suffix(".eio").exists())
        (self.folder / "energyplus").unlink()
        with mock.patch.object(self, "ENERGYPLUS", "not a program"):
            code, printed = self.end(energyplus="")
        self.assertEqual(code, 2, printed)

    def test_an_output_that_is_refused_whole_is_a_refusal(self):
        for mode, model in (("plant", ModelTests.PLANT), ("airloop", RefusedByLoopTests.AIR)):
            with self.subTest(mode):
                self.model.write_text(json.dumps(model))
                code, printed = self.end(energyplus='echo Date/Time > "$folder/eplusout.csv"', mode=mode)
                self.assertEqual(code, 3, printed)
                self.assertRegex(printed, r"simharness: refused, .*not enough rows")

    def test_a_model_that_is_refused_whole_is_a_refusal(self):
        for text in ("{", "[]", "{}", "\udcff", "[" * 100_000):
            with self.subTest(text[:3]):
                self.model.write_text(text, errors="surrogateescape")
                code, printed = self.end()
                self.assertEqual(code, 3, printed)
                self.assertIn("simharness: refused, ", printed)

    def test_a_missing_file_and_a_wrong_argument_are_errors(self):
        for arguments, reason in [
            (["--begin", "7"], "'7' is no day as M-D"),
            (["--begin", "13-1"], "'13-1' is no day as M-D"),
            (["--end", "2-30"], "'2-30' is no day as M-D"),
            (["--end", "a-b"], "'a-b' is no day as M-D"),
            (["--bias", "Point"], "'Point' is no name with a number"),
            (["--bias", "=1"], "'=1' is no name with a number"),
            (["--bias", "Point=nan"], "'Point=nan' is no name with a number"),
            (["--bias", "Point=inf"], "'Point=inf' is no name with a number"),
            (["--bias", "Point=2_3"], "'Point=2_3' is no name with a number"),
            (["--mode", "airloop", "--faultmodel", "fan=1"], "takes only the kind oa_temp_offset"),
            *(([*mode, *option], f"--bias and --faultmodel apply to --mode airloop only, not to {mode[-1]}")
              for mode in (["--mode", "plant"], ["--mode", "vavcal"])
              for option in (["--bias", "Point=1"], ["--faultmodel", "oa_temp_offset=4"])),
            *((["--mode", mode, "--leave-out-loop", "x"], f"--leave-out-loop applies to --mode plant only, not to {mode}")
              for mode in ("airloop", "vavcal")),
        ]:
            with self.subTest(arguments):
                code, printed = self.end(*arguments)
                self.assertEqual(code, 2, printed)
                self.assertIn(reason, printed)
        for path, name in ((self.weather, "*.epw"), (self.model, "*.epJSON")):
            path.unlink()
            code, printed = self.end()
            self.assertEqual(code, 2, printed)
            self.assertIn(f"holds no {name}", printed)

    def test_a_hostile_name_of_a_loop_to_leave_out_is_an_error_in_one_line(self):
        program = ("import sys; from pathlib import Path; from tools.simharness import harness; "
                   "harness.OCE = Path(harness.__file__); harness.cli()")
        for case, names, reason in [
            ("empty", [""], b"one is empty"),
            ("blanks", [" \t\n"], b"one is empty"),
            ("empty beside a name", ["x", ""], b"one is empty"),
            ("very long", ["x" * 130_000], b"no PlantLoop with this name"),
            ("control characters", ["a\nb\r\x1b[2J\x07\x7f\u202e"], b"no PlantLoop with this name"),
            ("not UTF-8", [b"\xff\xfe"], b"no PlantLoop with this name"),
            ("an option", ["--reuse"], b"no PlantLoop with this name"),
            ("the same name twice", ["HeatSys1", "x", "HeatSys1"], b"names 'HeatSys1' twice"),
            ("the same long name twice", ["x" * 100_000] * 2, b"twice"),
            ("many names", [f"{i}" for i in range(2_000)], b"no PlantLoop with this name"),
        ]:
            with self.subTest(case):
                options = [b"--leave-out-loop=" + (name if isinstance(name, bytes) else name.encode()) for name in names]
                # The time limit is that of Python: some `timeout` programs refuse a name that is not UTF-8.
                ended = subprocess.run(
                    ["bash", "-c", 'ulimit -v 4000000; exec "$@"', "bash", sys.executable, "-c", program,
                     "run", "--mode", "plant", "--building", str(self.building), "--out", str(self.folder / "out"), *options],
                    cwd=harness.REPO, capture_output=True, timeout=120)
                self.assertEqual((ended.returncode, ended.stdout), (2, b""), ended.stderr[-600:])
                self.assertRegex(ended.stderr, rb"^simharness: --leave-out-loop [ -~]{1,300}\n$")
                self.assertIn(reason, ended.stderr)

    def test_a_fault_of_the_harness_is_an_error_and_not_a_find(self):
        for error, reason in [
            (KeyError("a\nb"), r"^simharness: KeyError at test_harness\.py:\d+: '"),
            (ValueError("odd"), r"^simharness: ValueError at .*: odd$"),
            (PermissionError(13, "Permission denied", "x"), r"^simharness: .*Permission denied"),
        ]:
            def fault(*_):
                raise error

            with self.subTest(type(error).__name__), mock.patch.object(harness, "read_model", fault):
                code, printed = self.end()
                self.assertEqual(code, 2, printed)
                self.assertRegex(printed, re.compile(reason, re.M))
                self.assertEqual(len(printed.splitlines()), 1)

    def test_a_fault_of_an_import_is_an_error_too(self):
        for text, reason in [
            ("raise ModuleNotFoundError(\"No module named 'yaml'\")", r"ModuleNotFoundError at yaml\.py:1: No module named 'yaml'"),
            ("def", "SyntaxError at "),
        ]:
            (self.folder / "yaml.py").write_text(text)
            command = [sys.executable, "tools/simharness/harness.py", "run", "--building", str(self.building)]
            with self.subTest(reason):
                ended = subprocess.run(command, cwd=harness.REPO, capture_output=True, text=True,
                                       env={"PATH": "/usr/bin:/bin", "PYTHONPATH": str(self.folder)})
                self.assertEqual((ended.returncode, ended.stdout), (2, ""), ended.stderr)
                self.assertRegex(ended.stderr, f"^simharness: cannot start: {reason}.*\n$")
        # A program that imports the harness gets the error itself.
        ended = subprocess.run([sys.executable, "-c", "import tools.simharness.harness"], cwd=harness.REPO,
                               capture_output=True, text=True, env={"PATH": "/usr/bin:/bin", "PYTHONPATH": str(self.folder)})
        self.assertRegex(ended.stderr, r"^Traceback[\s\S]*\nSyntaxError: ")
        self.assertNotIn("simharness: cannot start", ended.stderr)

    def test_the_states_of_a_card_that_are_not_understood_are_an_error(self):
        card = self.folder / "card.md"
        card.write_text("---\noperating_states: some of them\n---\n")
        with self.assertRaisesRegex(harness.HarnessError, "X-1: operating_states unparseable"):
            harness.rule_os_set("X-1", card)

    def test_the_quoted_campaign_accepts_a_find_and_no_other_code(self):
        script = (harness.REPO / "tools/simharness/quoted_run.sh").read_text()
        simulate = re.search(r"^simulate\(\).*?^}$", script, re.M | re.S)[0]
        python = self.folder / "python3"
        python.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\nexit "$ENDS_WITH"\n')
        python.chmod(0o755)
        for code, accepted in ((0, True), (1, True), (2, False), (3, False), (127, False)):
            with self.subTest(code):
                ended = subprocess.run(
                    ["bash", "-euc", f"{simulate}\nsimulate july 7-6 7-12"], capture_output=True, text=True,
                    env={"PATH": f"{self.folder}:/usr/bin:/bin", "ENDS_WITH": str(code), "out": str(self.folder),
                         "energyplus": "x", "building": "y"})
                self.assertEqual(ended.returncode == 0, accepted)
                self.assertEqual(f"ended with exit code {code}" in ended.stderr, not accepted)
        # The one loop of the office that is left out, as one argument.
        self.assertIn("\n--leave-out-loop\nSingle Water Plant Loop\n", (self.folder / "july.log").read_text())
        self.assertEqual(script.count("--leave-out-loop"), 1)


class ChilledWaterLoopMembershipTests(unittest.TestCase):
    """The sum of the chillers is the load of the loop only if they are its whole supply side."""

    CHILLER = "Chiller:Electric:ReformulatedEIR"

    def model(self, loops, **others):
        """`loops` maps a loop to the (type, name) of the equipment on its supply branch."""
        model = {"PlantLoop": {}, "BranchList": {}, "Branch": {}}
        for loop, equipment in loops.items():
            model["PlantLoop"][loop] = {
                "plant_side_outlet_node_name": "out", "plant_side_inlet_node_name": "in",
                "loop_temperature_setpoint_node_name": "out",
                "plant_side_branch_list_name": f"{loop} list"}
            model["BranchList"][f"{loop} list"] = {"branches": [{"branch_name": f"{loop} branch"}]}
            passive = [("Pump:ConstantSpeed", f"{loop} pump"), ("Pipe:Adiabatic", f"{loop} pipe")]
            model["Branch"][f"{loop} branch"] = {"components": [
                {"component_object_type": kind, "component_name": name}
                for kind, name in passive + equipment]}
            for kind, name in equipment:
                model.setdefault(kind, {})[name] = {}
        return model | others

    def test_a_loop_that_holds_every_chiller_is_accepted(self):
        loop, = harness.plant_nodes(self.model({
            "CoolSys1_Supply": [(self.CHILLER, "a"), ("Chiller:Electric:EIR", "b")],
            "CoolSys1_Demand": [("HeatExchanger:FluidToFluid", "bridge")],
        }))
        self.assertEqual((loop.name, loop.machines, loop.refused, loop.suffix), ("CoolSys1_Supply", ["a", "b"], {}, ""))

    def test_headered_pumps_and_the_case_of_a_name_or_type_do_not_matter(self):
        model = self.model({"CoolSys1": [(self.CHILLER, "Chiller A"),
                                         ("HeaderedPumps:ConstantSpeed", "pumps"),
                                         ("PUMP:CONSTANTSPEED", "pump")]})
        component = model["Branch"]["CoolSys1 branch"]["components"][2]
        component["component_name"] = "CHILLER A"
        component["component_object_type"] = self.CHILLER.upper()
        loop, = harness.plant_nodes(model)
        self.assertEqual((loop.machines, loop.refused), (["Chiller A"], {}))

    def test_each_chiller_is_read_with_the_loop_that_holds_it(self):
        for case, loops, others, expected in [
            ("two chilled water loops",
             {"CoolSys1": [(self.CHILLER, "a"), (self.CHILLER, "b")], "CoolSys2": [(self.CHILLER, "c")]}, {},
             [("CoolSys1", ["a", "b"], "__coolsys1"), ("CoolSys2", ["c"], "__coolsys2")]),
            ("a chiller on a loop with another name",
             {"Process": [(self.CHILLER, "b")], "CoolSys1": [(self.CHILLER, "a")]}, {},
             [("Process", ["b"], "__process"), ("CoolSys1", ["a"], "__coolsys1")]),
            ("a chiller on no branch",
             {"CoolSys1": [(self.CHILLER, "a")]}, {"Chiller:Electric:EIR": {"spare": {}}},
             [("CoolSys1", ["a"], "")]),
            ("a loop with other equipment and another name",
             {"CoolSys1": [(self.CHILLER, "a")], "Process": [("DistrictCooling:Water", "p")]}, {},
             [("CoolSys1", ["a"], "")]),
        ]:
            with self.subTest(case):
                found = harness.plant_nodes(self.model(loops, **others))
                self.assertEqual([(loop.name, loop.machines, loop.suffix) for loop in found], expected)
                self.assertEqual([loop.refused for loop in found], [{}] * len(found))

    def test_the_secondary_loop_of_a_chiller_loop_is_no_loop_of_its_own(self):
        model = self.model({"CoolSys1": [(self.CHILLER, "a")],
                            "CoolSys1 Secondary": [("HeatExchanger:FluidToFluid", "bridge")]})
        # Without the heat exchanger on the demand side of the first loop, nothing says whose it is.
        self.assertEqual([loop.accepts("loop") for loop in harness.plant_nodes(model)], [True, False])
        model["PlantLoop"]["CoolSys1"]["demand_side_branch_list_name"] = "CoolSys1 Secondary list"
        model["Branch"]["CoolSys1 Secondary branch"]["components"] = [
            {"component_object_type": "HeatExchanger:FluidToFluid", "component_name": "bridge"}]
        loop, = harness.plant_nodes(model)
        self.assertEqual((loop.name, loop.secondary["name"], loop.refused), ("CoolSys1", "CoolSys1 Secondary", {}))

    def test_a_loop_whose_chillers_do_not_add_up_to_its_load_is_refused(self):
        other = "has other equipment beside its chillers on its supply branches .*is not the cooling output of the loop"
        none = "has no chiller that the harness reads on its supply branches, which hold"
        for case, loops, others, reason in [
            ("a cooling source that the harness does not read",
             {"CoolSys1": [(self.CHILLER, "a"), ("DistrictCooling:Water", "purchased")]}, {}, other),
            ("a cooling source with the name of a chiller, beside it",
             {"CoolSys1": [(self.CHILLER, "a"), ("DistrictCooling:Water", "a")]}, {}, other),
            ("a cooling source with the name of a chiller, in its place",
             {"CoolSys1": [("DistrictCooling:Water", "a")]}, {self.CHILLER: {"a": {}}}, f"{none} 'DISTRICT"),
            ("a heat exchanger beside the chiller",
             {"CoolSys1": [(self.CHILLER, "a"), ("HeatExchanger:FluidToFluid", "bridge")]}, {}, other),
            ("no cooling equipment at all", {"CoolSys1": []}, {}, f"{none} none$"),
            ("only chillers of a type that the harness does not read",
             {"CoolSys1": [("Chiller:Electric:ASHRAE205", "a")]}, {}, f"{none} 'CHILLER:ELECTRIC:ASHRAE205 A'$"),
            ("a chiller that is no object of the model",
             {"CoolSys1": [(self.CHILLER, "a"), ("Chiller:Electric:EIR", "b")]}, {"Chiller:Electric:EIR": {}}, other),
            ("one name for two chillers",
             {"CoolSys1": [(self.CHILLER, "a"), ("Chiller:Electric:EIR", "A")]}, {}, "has two chillers with one name"),
        ]:
            with self.subTest(case):
                loop, = harness.plant_nodes(self.model(loops, **others))
                self.assertRegex(loop.refused["loop"], f"^the loop 'CoolSys1' {reason}")

    def test_the_refusal_names_only_the_equipment_that_is_no_chiller(self):
        chillers = [(self.CHILLER, f"chiller {i}") for i in range(50)]
        loop, = harness.plant_nodes(self.model(
            {"CoolSys1": [*chillers, ("DistrictCooling:Water", "purchased"), ("ThermalStorage:Ice", "tank")]}))
        self.assertIn("('DISTRICTCOOLING:WATER PURCHASED', 'THERMALSTORAGE:ICE TANK')", loop.refused["loop"])
        self.assertNotIn("CHILLER 1", loop.refused["loop"])

    def test_the_refusal_stays_short_for_a_model_with_long_and_many_names(self):
        for number, more in [(4, None), (5, "1 more"), (50, "46 more")]:
            loop, = harness.plant_nodes(self.model({
                "CoolSys1" * 1000: [(self.CHILLER, "a"), *(
                    ("DistrictCooling:Water", f"{i}" * 1000) for i in range(number))]}))
            with self.subTest(number):
                self.assertEqual(loop.refused["loop"].count("'DISTRICTCOOLING:WATER "), 4)
                self.assertEqual("more" in loop.refused["loop"], more is not None)
                self.assertIn(more or "", loop.refused["loop"])
                self.assertLess(len(loop.refused["loop"]), 800)

    def test_every_type_of_chiller_and_boiler_of_energyplus_is_known(self):
        chillers = ["Chiller:Absorption", "Chiller:Absorption:Indirect", "Chiller:CombustionTurbine", "Chiller:ConstantCOP",
                    "Chiller:Electric", "Chiller:Electric:ASHRAE205", "Chiller:EngineDriven", "ChillerHeater:Absorption:DirectFired",
                    "ChillerHeater:Absorption:DoubleEffect", "CentralHeatPumpSystem"]
        others = ["DistrictCooling", "DistrictHeating:Steam", "WaterHeater:Mixed", "HeatExchanger:FluidToFluid", "CoolingTower:TwoSpeed"]
        for kinds, expected in ((chillers, "chw"), (["Boiler:HotWater", "Boiler:Steam"], "hw"), (others, None)):
            for kind in kinds:
                with self.subTest(kind):
                    loops = harness.PlantLoops(self.model({"L": [(kind, "x")], "CoolSys1": [(self.CHILLER, "a")]}))
                    plant = harness.plant_nodes({}, loops)
                    self.assertEqual([loop.name for loop in plant], ["CoolSys1"])
                    self.assertEqual(harness.unread_loops(loops, plant), {(expected, "L"): {(kind.upper(), "X")}} if expected else {})

    def test_a_model_with_only_unread_loops_is_refused_and_they_are_named(self):
        loops = {"Chilled Water Loop": [("Chiller:Electric", "Main")], "Hot Water Loop": [("Boiler:HotWater", "b")]}
        reason = ("no PlantLoop with a chiller of the type Chiller:Electric:ReformulatedEIR or Chiller:Electric:EIR, .*"
                  "; 'Chilled Water Loop' holds 'CHILLER:ELECTRIC MAIN'; 'Hot Water Loop' holds 'BOILER:HOTWATER B'$")
        with self.assertRaisesRegex(ValueError, reason):
            harness.plant_nodes(self.model(loops))
        with self.assertRaisesRegex(ValueError, "; and 46 more$") as caught:
            harness.plant_nodes(self.model({f"{i}" * 1000: [("Boiler:HotWater", "b" * 1000)] * 9 for i in range(50)}))
        self.assertLess(len(str(caught.exception)), 1000)

    def decoupled(self, number):
        """A model of `number` chiller loops, each with a heat exchanger that serves a loop of its own."""
        loops = {}
        for i in range(number):
            loops[f"L{i}"] = [(self.CHILLER, f"c{i}")]
            loops[f"L{i} Secondary"] = [("HeatExchanger:FluidToFluid", f"h{i}")]
        model = self.model(loops)
        for i in range(number):
            model["PlantLoop"][f"L{i}"]["demand_side_branch_list_name"] = f"L{i} demand"
            model["BranchList"][f"L{i} demand"] = {"branches": [{"branch_name": f"L{i} demand"}]}
            model["Branch"][f"L{i} demand"] = {"components": [
                {"component_object_type": "HeatExchanger:FluidToFluid", "component_name": f"h{i}"}]}
        return model

    def test_each_branch_is_read_once_however_many_loops_there_are(self):
        for number in (5, 50):
            model = harness.check_model(self.decoupled(number))
            whole = []

            class Counted(dict):
                """Counts each time that all entries are gone through."""
                def __iter__(self):
                    whole.append("iter")
                    return super().__iter__()

                def values(self):
                    whole.append("values")
                    return super().values()

                def items(self):
                    whole.append("items")
                    return super().items()

            model["Branch"], model["BranchList"] = Counted(model["Branch"]), Counted(model["BranchList"])
            with self.subTest(number), mock.patch.object(harness, "list_in", wraps=harness.list_in) as read:
                loops = harness.PlantLoops(model)
                plant = harness.plant_nodes(model, loops)
                harness.unread_loops(loops, plant)
                self.assertEqual([loop.secondary["name"] for loop in plant], [f"L{i} Secondary" for i in range(number)])
                self.assertEqual(read.call_count, 2 * 3 * number)  # the list and the branch of each of three sides
                self.assertEqual(loops.visited, number * ((1 + 3) + (1 + 3) + (1 + 1)))  # a pump and a pipe on two
                self.assertEqual(whole, [])

    def test_branches_and_components_above_the_limit_are_refused_and_at_the_limit_are_read(self):
        model = self.decoupled(4)
        loops = harness.PlantLoops(model)
        harness.plant_nodes(model, loops)
        with mock.patch.object(harness, "MAX_COMPONENTS", loops.visited):
            self.assertEqual([loop.refused for loop in harness.plant_nodes(model)], [{}] * 4)
        with mock.patch.object(harness, "MAX_COMPONENTS", loops.visited - 1), self.assertRaisesRegex(
                ValueError, "^the loops of the model have more than 39 branches and components$"):
            harness.plant_nodes(model)
        # One long branch list for every loop is not read for every loop.
        for fields in model["PlantLoop"].values():
            fields["plant_side_branch_list_name"] = "long"
        model["BranchList"]["long"] = {"branches": [{"branch_name": "none"}] * 30}
        with mock.patch.object(harness, "MAX_COMPONENTS", 70), mock.patch.object(
                harness, "list_in", wraps=harness.list_in) as read, self.assertRaisesRegex(ValueError, "more than 70"):
            harness.plant_nodes(model)
        self.assertLessEqual(read.call_count, 6)

    def test_a_model_without_a_loop_that_the_harness_reads_or_with_too_many_is_refused(self):
        with self.assertRaisesRegex(ValueError, "^the model has no loop that the harness reads: "):
            harness.plant_nodes(self.model({"Process": [("DistrictCooling:Water", "p")]}))
        with self.assertRaisesRegex(ValueError, "^the model has no AirLoopHVAC"):
            harness.loop_nodes({})
        for read, kind in [(harness.plant_nodes, "PlantLoop"), (harness.loop_nodes, "AirLoopHVAC")]:
            with mock.patch.object(harness, "MAX_LOOPS", 2):
                model = {kind: {f"HeatSys{i}": {} for i in range(2)}}
                self.assertEqual(len(read(model)), 2)
                model[kind]["one more"] = {}
                with self.subTest(kind), self.assertRaisesRegex(
                        ValueError, f"^the model has 3 objects {kind}, above the limit of 2$"):
                    read(model)


class NotReplayedTests(unittest.TestCase):
    def test_the_report_has_a_line_for_each_reason_and_counts_each_rule_once(self):
        report = harness.NotReplayed()
        self.assertEqual(report.report(), "0 rule(s) not replayed, or not at every loop and machine")
        report.add(harness.EXCLUDED, "B-1", "why")
        report.add(harness.NO_WINDOW, "A-1", "no window", "the loop 'x'")
        report.add(harness.REFUSED, "A-1", "a bad value", "the loop 'y'")
        report.add(harness.REFUSED, "A-2", "a bad value", "the loop 'y'")
        report.add(harness.REFUSED, "A-2", "a bad value", "the loop 'y'")
        report.add(harness.REFUSED, "A-2", "another", "the loop 'z'")
        self.assertEqual(report.report().splitlines(), [
            "not replayed: A-1, A-2 at the loop 'y': refused, a bad value",
            "not replayed: A-2 at the loop 'z': refused, another",
            "not replayed: A-1 at the loop 'x': no window",
            "not replayed: B-1: why",
            "3 rule(s) not replayed, or not at every loop and machine: 2 refused, 1 without a window to judge, 1 excluded"])


class UngatedWindowTests(unittest.TestCase):
    def setUp(self):
        self.old_step = harness.STEP_S
        harness.STEP_S = 300

    def tearDown(self):
        harness.STEP_S = self.old_step

    def test_ungated_rule_is_asserted_from_the_lead_margin_to_the_last_sample(self):
        self.assertEqual(harness.GATE_LEAD_S, 3600)
        # A week at 300 s: 2,017 samples, the last at 604,800 s.
        self.assertEqual(
            harness.plant_gate_windows(None, {}, 2017), [(3600, 604800)])
        # The shortest run that covers the window: its last sample is the one tick inside it.
        self.assertEqual(
            harness.plant_gate_windows(None, {}, 13), [(3600, 3600)])

    def test_run_that_ends_inside_the_lead_margin_is_refused_and_says_why(self):
        # One sample short of the margin, and a single sample: both used to
        # get the inverted window (3600, last sample).
        for n, last in ((12, 3300), (2, 300), (1, 0)):
            with self.subTest(samples=n):
                with self.assertRaisesRegex(
                        ValueError,
                        rf"run too short for an ungated rule: {n} sample\(s\) at 300s "
                        rf"end at {last}s, before the 3600s lead margin is over, so the "
                        rf"window 3600\.\.{last}s would hold no tick and compare nothing"):
                    harness.plant_gate_windows(None, {}, n)

    def test_gated_rule_on_a_short_run_still_has_no_window_and_no_refusal(self):
        pts = {"Chiller_Load_Sensor": [50.0] * 12}
        self.assertEqual(harness.plant_gate_windows("chw_load40", pts, 12), [])


if __name__ == "__main__":
    unittest.main()

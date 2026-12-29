import csv
import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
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
        nodes = harness.plant_nodes(model)
        self.assertEqual(nodes["hw"]["boilers"], ["Heat Boiler"])
        self.assertEqual(nodes["hw"]["pumps"], ["Heat Pump"])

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


class LoopLoadGateTests(unittest.TestCase):
    """CHW-0004 is gated on the output of the whole loop in percent of its design load."""

    SAMPLES = 120
    CHILLERS = ("Chiller 1", "Chiller 2")
    # The case that the card quotes: two chillers of 999 kW on a loop designed for 2,102 kW.
    QUOTED_CAPACITY_W, QUOTED_DESIGN_W = 999070.745, 2102261.22207

    def setUp(self):
        self.addCleanup(setattr, harness, "STEP_S", harness.STEP_S)
        harness.STEP_S = 60
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.csv = self.folder / "eplusout.csv"
        self.nodes = {"chw": {"name": "CoolSys1", "out_node": "Out", "in_node": "In",
                              "sp_node": "Out", "chillers": list(self.CHILLERS)}}

    def sizing(self, *values, loop="COOLSYS1"):
        self.csv.with_name("eplusout.eio").write_text("".join(
            ["! <Component Sizing Information>, Component Type, Component Name, "
             "Input Field Description, Value\n",
             " Component Sizing Information, PlantLoop, COOLSYS1_OTHER, Design Capacity [W], 1.0\n",
             " Component Sizing Information, PlantLoop, COOLSYS1, Maximum Loop Flow Rate [m3/s], 2.0\n",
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

    def extract(self):
        return harness.extract_plant(self.csv, self.nodes, {})["chw"]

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

    def refused(self, reason):
        """The input is refused for this reason, in a message that a terminal can show."""
        with self.assertRaisesRegex(ValueError, reason) as caught:
            self.extract()
        self.assertLess(len(str(caught.exception)), 600)

    def test_sizing_results_without_a_usable_design_load_are_refused(self):
        self.output([(0.5, 0.5e6), (0.5, 0.5e6)])
        self.refused("no sizing results at .*design load of 'CoolSys1'")
        for values, reason in [
            ((), "no 'Design Capacity .*'CoolSys1'; the loop must be sized"),
            (("1000.0", "2000.0"), "two design loads for 'CoolSys1', '1000.0' and '2000.0'"),
            (("0.0",), "'0.0', not a normal number of watts above 0"),
            (("-5.0",), "'-5.0', not a normal number"),
            (("1e-320",), "'1e-320', not a normal number"),
            (("nan",), "'nan', not a normal number"),
            (("inf",), "'inf', not a normal number"),
            (("Autosize",), "'Autosize', not a normal number"),
            (("",), "'', not a normal number"),
            (("2000000.0, 1",), "'2000000.0,1', not a normal number"),
            (("9" * 10**5,), r"'9{80}\.\.\.', not a normal number"),
        ]:
            with self.subTest(values=[v[:12] for v in values]):
                self.sizing(*values)
                self.refused(reason)
        self.sizing("2000000.0", loop="CoolSys1_Demand")
        self.refused("no 'Design Capacity")
        self.sizing("2000000.0", "2000000.0")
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
            ("missing", rename("OTHER"), "0 columns 'CHILLER 1:.*without --reuse"),
            ("hourly only", rename(f"{column}(Hourly)"), "0 columns 'CHILLER 1:"),
            ("other unit", rename("CHILLER 1:Chiller Evaporator Cooling Rate [kW](TimeStep)"),
             "0 columns 'CHILLER 1:"),
            ("twice", twice, "2 columns 'CHILLER 1:"),
            ("blank", value(""), "data row 7: the cooling rate of 'Chiller 1' is ''"),
            ("text", value("n/a"), "data row 7: the cooling rate of 'Chiller 1' is 'n/a'"),
            ("nan", value("nan"), "'nan', not a number"),
            ("inf", value("inf"), "'inf', not a number"),
            ("negative", value("-1.0"), "'-1.0', not a number of watts from 0 up"),
            ("long", value("x" * 10**5), r"is 'x{80}\.\.\.', not a number"),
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
            row.__setitem__(rate + 4, "-0.9") for row in rows[1:]])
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
        for length, column in [(12, 13), (9, 10), (0, 2)]:
            for hourly in (False, True):
                with self.subTest(length=length, hourly=hourly):
                    self.output([(0.5, 0.5e6), (0.5, 0.5e6)], cut(length, hourly))
                    self.refused(f"^data row 7 has {length} values and ends before column {column}, "
                                 "which the harness reads; the output is not complete$")
        header = ["t", "C:Chiller Evaporator Cooling Rate [W](TimeStep)"]
        with self.assertRaisesRegex(ValueError, "data row 2 has 1 values and ends before column 2"):
            harness.cooling_rates(header, [["t", "1.0"], ["t"]], "c")

    def test_a_row_longer_than_the_header_is_refused(self):
        self.sizing("2000000.0")
        self.output([(0.5, 0.5e6), (0.5, 0.5e6)], lambda rows: rows[7].append(1))
        self.refused("data row 7 has 14 values for 13 columns$")

    def test_an_output_without_any_column_that_the_harness_reads_is_refused(self):
        self.sizing("2000000.0")
        self.output([(0.5, 0.5e6), (0.5, 0.5e6)], lambda rows: [
            row.__setitem__(slice(1, None), ["A:Zone Air Temperature [C](Hourly)"][:not i])
            for i, row in enumerate(rows)])
        self.refused("no column 'ENVIRONMENT:Site Outdoor Air Drybulb Temperature'")

    def test_a_load_far_above_the_design_load_is_refused(self):
        limit = "above the limit of 300% for a plausible loop"
        for case, rates, design, reason in [
            ("a sizing result cut or in another unit", (1e6, 1e6), "2102.26", rf"make 95135\.\d+% .*{limit}"),
            ("just above", (3e6, 3.000002e6), "2000000.0", rf"make 300\.0001\d*% .*{limit}"),
            ("a ratio that is not finite", (1e6, 1e6), "3e-308", f"make inf% .*{limit}"),
            ("a sum that is not finite", (1e308, 1e308), "2000000.0", f"make inf% .*{limit}"),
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
        with self.assertRaisesRegex(ValueError, "no column 'CHILLER 1:Chiller Electricity Rate'"):
            self.extract()

    def run_command(self, edit=None):
        """`cli` over one day at 300 s whose EnergyPlus output is there already; returns stdout."""
        building = self.folder
        nodes = {"plant_side_outlet_node_name": "Out", "plant_side_inlet_node_name": "In",
                 "loop_temperature_setpoint_node_name": "Out", "plant_side_branch_list_name": "l"}
        kind = "Chiller:Electric:ReformulatedEIR"
        (building / "building.epjson").write_text(json.dumps({
            "PlantLoop": {"CoolSys1": nodes}, "BranchList": {"l": {"branches": [{"branch_name": "b"}]}},
            "Branch": {"b": {"components": [
                {"component_object_type": kind, "component_name": c} for c in self.CHILLERS]}},
            kind: {c: {} for c in self.CHILLERS}}))
        (building / "weather.epw").touch()
        self.csv = building / "out/ep/eplusout.csv"
        self.csv.parent.mkdir(parents=True, exist_ok=True)

        def day(rows):
            for i, row in enumerate(rows[1:], 1):
                row[0] = f" 07/06  {i // 12:02}:{i % 12 * 5:02}:00"
            if edit:
                edit(rows)

        self.sizing("2000000.0")
        with mock.patch.object(self, "SAMPLES", 288):
            self.output([(0.5, 0.5e6), (0.5, 0.5e6)], day)
        argv = ["harness", "run", "--building", str(building), "--out", str(building / "out"),
                "--mode", "plant", "--step-s", "300", "--begin", "7-6", "--end", "7-6", "--reuse"]
        printed = io.StringIO()
        # The verifier is not part of this test: the lint job has none.
        with (mock.patch("sys.argv", argv), mock.patch.object(harness, "OCE", Path(__file__)),
              mock.patch.object(harness, "verify_cases", return_value=({}, 0)),
              redirect_stdout(printed)):
            harness.cli()
        return printed.getvalue()

    def test_the_command_prints_the_design_load_and_the_judged_windows(self):
        def edit(rows):
            rows[2][-2] = 8.0  # 1.3 K, before the window starts
            rows[100][-2] = 10.0  # 3.3 K inside it

        lines = self.run_command(edit).splitlines()
        # The first and the last sample of the window count, and the one before it does not.
        for sample, lowest in [(5, 5.3), (6, 2.3), (287, 2.3)]:
            with self.subTest(sample=sample):
                printed = self.run_command(lambda rows: rows[sample + 1].__setitem__(-2, 9.0))
                self.assertIn(f"lowest delta-T {lowest:.2f} K\n", printed)
        self.assertIn("CoolSys1: design cooling load 2000000 W from the sizing results", lines)
        # From 1800 s to the last sample at 86,100 s.
        self.assertIn(
            "  CHW-0004: 1 loaded window(s), 282 evaluated tick(s), lowest delta-T 3.30 K", lines)
        case = json.loads((self.folder / "out/replay/CHW-0004/vectors.json").read_bytes())
        self.assertEqual(case["scenarios"][0]["inputs"]["Chiller_Load_Sensor"], 50.0)

    def test_the_command_ends_a_refused_input_with_its_reason_and_no_traceback(self):
        for case, edit, reason in [
            ("short row", lambda rows: rows[7].pop(), "data row 7 has 12 values and ends before"),
            ("a cell above the limit of the reader",
             lambda rows: rows[7].__setitem__(2, "x" * (csv.field_size_limit() + 1)),
             "eplusout.csv: not readable as CSV: field larger than field limit"),
            ("blank line", lambda rows: rows[7].clear(), "cannot parse EnergyPlus Date/Time ''"),
            ("no cooling rate", lambda rows: rows[7].__setitem__(5, ""), "is '', not a number"),
            ("a long cell of another variable", lambda rows: rows[7].__setitem__(2, "x" * 10**5),
             "could not convert string to float: 'xxx"),
        ]:
            with self.subTest(case):
                with self.assertRaises(SystemExit) as ended:
                    self.run_command(edit)
                message = ended.exception.code
                self.assertRegex(message, "^simharness: ")
                self.assertIn(reason, message)
                self.assertLess(len(message), 1100)

    def test_the_cooling_rate_of_every_chiller_is_requested(self):
        model = harness.patch_plant({}, self.nodes, (7, 6), (7, 12))
        requested = {
            (r["key_value"], r["reporting_frequency"]) for r in model["Output:Variable"].values()
            if r["variable_name"] == "Chiller Evaporator Cooling Rate"
        }
        self.assertEqual(requested, {(c, "Timestep") for c in self.CHILLERS})


class ChilledWaterLoopMembershipTests(unittest.TestCase):
    """The sum of the chillers is the load of the loop only if they are its whole supply side."""

    CHILLER = "Chiller:Electric:ReformulatedEIR"

    def model(self, loops, **others):
        """`loops` maps a loop to the (type, name) of the equipment on its supply branch."""
        model = {"PlantLoop": {}, "BranchList": {}, "Branch": {}}
        for loop, equipment in loops.items():
            model["PlantLoop"][loop] = {
                "plant_side_outlet_node_name": "out", "plant_side_inlet_node_name": "in",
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
        nodes = harness.plant_nodes(self.model({
            "CoolSys1_Supply": [(self.CHILLER, "a"), ("Chiller:Electric:EIR", "b")],
            "CoolSys1_Demand": [("HeatExchanger:FluidToFluid", "bridge")],
        }))
        self.assertEqual(nodes["chw"]["name"], "CoolSys1_Supply")
        self.assertEqual(nodes["chw"]["chillers"], ["a", "b"])

    def test_headered_pumps_and_the_case_of_a_name_or_type_do_not_matter(self):
        model = self.model({"CoolSys1": [(self.CHILLER, "Chiller A"),
                                         ("HeaderedPumps:ConstantSpeed", "pumps"),
                                         ("PUMP:CONSTANTSPEED", "pump")]})
        component = model["Branch"]["CoolSys1 branch"]["components"][2]
        component["component_name"] = "CHILLER A"
        component["component_object_type"] = self.CHILLER.upper()
        self.assertEqual(harness.plant_nodes(model)["chw"]["chillers"], ["Chiller A"])

    def test_a_model_whose_chillers_do_not_add_up_to_the_loop_is_refused(self):
        for case, loops, others in [
            ("two chilled water loops",
             {"CoolSys1": [(self.CHILLER, "a")], "CoolSys2": [(self.CHILLER, "b")]}, {}),
            ("a secondary loop that is taken for the chilled water loop",
             {"CoolSys1": [(self.CHILLER, "a")],
              "CoolSys1 Secondary": [("HeatExchanger:FluidToFluid", "bridge")]}, {}),
            ("a chiller on a loop with another name",
             {"CoolSys1": [(self.CHILLER, "a")], "Process": [(self.CHILLER, "b")]}, {}),
            ("a cooling source that the harness does not read",
             {"CoolSys1": [(self.CHILLER, "a"), ("DistrictCooling:Water", "purchased")]}, {}),
            ("a cooling source with the name of a chiller, beside it",
             {"CoolSys1": [(self.CHILLER, "a"), ("DistrictCooling:Water", "a")]}, {}),
            ("a cooling source with the name of a chiller, in its place",
             {"CoolSys1": [("DistrictCooling:Water", "a")]}, {self.CHILLER: {"a": {}}}),
            ("a heat exchanger beside the chiller",
             {"CoolSys1": [(self.CHILLER, "a"), ("HeatExchanger:FluidToFluid", "bridge")]}, {}),
            ("no cooling equipment at all", {"CoolSys1": []}, {}),
            ("only chillers of a type that the harness does not read",
             {"CoolSys1": [("Chiller:Electric:ASHRAE205", "a")]}, {}),
            ("a chiller on no branch",
             {"CoolSys1": [(self.CHILLER, "a")]}, {"Chiller:Electric:EIR": {"spare": {}}}),
        ]:
            with self.subTest(case), self.assertRaisesRegex(
                    ValueError, "the sum of their outputs is not the cooling output of the loop"):
                harness.plant_nodes(self.model(loops, **others))

    def test_the_refusal_stays_short_for_a_model_with_long_and_many_names(self):
        chillers = [(self.CHILLER, f"{i}" * 1000) for i in range(50)]
        with self.assertRaisesRegex(ValueError, "is not the cooling output") as caught:
            harness.plant_nodes(self.model(
                {"CoolSys1" * 1000: [*chillers, ("DistrictCooling:Water", "purchased")]}))
        self.assertLess(len(str(caught.exception)), 700)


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

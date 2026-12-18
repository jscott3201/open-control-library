"""The sampled-counter writer, without an engine: stage counts, guard wiring, parameter edges,
refusals and PMP-0004's written text. `sampled_counter_replay.py` runs the output on pinned oce."""

import contextlib
import io
import json
import re
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from tools.sampled_counter import (
    GUARD_SHIFT,
    MAX_LIMIT,
    MAX_STAGES,
    WINDOW_VALID,
    Counter,
    CounterError,
    Lane,
    block,
    main,
    real,
    write,
)

FIXTURE = Path(__file__).resolve().parent / "fixtures/sampled_counter/pmp_0004"
PMP_BASE = (FIXTURE / "base.oce").read_text()
START = Lane("start", "Pump_On_Off_Status", 4, "cntHigh", ("yFault",))
PMP = Counter(60.0, 3600.0, 0.0, (START,))

# A two-lane rule in the shape of the hunting rules: each lane counts the changes of a kept
# `Change` block and drives one input of a kept `Or`, which feeds a kept persistence block.
TWO_LANE_BASE = """sequence two_lane
derived_from none
in Process : Real
in Setpoint : Real
out yFault : Boolean

block above = CDL.Reals.Greater
block crossing = CDL.Logical.Change
block other = CDL.Logical.Change
block anyHigh = CDL.Logical.Or
block persist = CDL.Logical.TrueDelay(delayTime = 300.0, delayOnInit = true)

Process -> above.u1
Setpoint -> above.u2
above.y -> crossing.u
above.y -> other.u
anyHigh.y -> persist.u
persist.y -> yFault
"""
TWO_LANE = Counter(
    60.0,
    900.0,
    300.0,
    (
        Lane("crossing", "crossing.y", 6, "crossHigh", ("anyHigh.u1",)),
        Lane("otherCrossing", "other.y", 6, "otherHigh", ("anyHigh.u2",)),
    ),
)

# The 11 rules of the design note at their commissioned tick: (Ts, W, P, lanes).
NOTE_RULES = {
    "AHU-0004": (300, 3600, 3600, 1),
    "CHW-0009": (60, 3600, 0, 1),
    "FCU-0001": (180, 3600, 3600, 1),
    "HP-0002": (300, 3600, 1800, 1),
    "HW-0001": (300, 3600, 900, 1),
    "HW-0011": (60, 1800, 300, 2),
    "PMP-0004": (60, 3600, 0, 1),
    "RTU-0001": (60, 3600, 900, 1),
    "TOWER-0003": (60, 3600, 900, 1),
    "VAV-0005": (60, 1800, 900, 1),
    "VFD-0004": (60, 900, 300, 2),
}


def statements(text: str) -> tuple[dict[str, str], set[str]]:
    """The block lines by name and the connection lines of a written text."""
    blocks = {
        match[1]: line for line in text.splitlines() if (match := re.match(r"block (\S+) = ", line))
    }
    connections = {line for line in text.splitlines() if " -> " in line}
    return blocks, connections


def lane_stages(text: str, prefix: str) -> list[int]:
    blocks, _ = statements(text)
    return sorted(
        int(match[1]) for name in blocks if (match := re.fullmatch(rf"{prefix}Delay(\d+)", name))
    )


def guard_blocks(text: str) -> dict[str, str]:
    blocks, _ = statements(text)
    return {name: line for name, line in blocks.items() if name.startswith("guard")}


def synthetic_base(lanes: int) -> str:
    outputs = "".join(f"out y{i} : Boolean\n" for i in range(lanes))
    return f"sequence rule\nderived_from none\nin Status : Boolean\n{outputs}"


def synthetic(ts: float, window: float, persistence: float, lanes: int) -> Counter:
    return Counter(
        ts,
        window,
        persistence,
        tuple(Lane(f"lane{i}", "Status", 4, f"lane{i}High", (f"y{i}",)) for i in range(lanes)),
    )


class WrittenText(unittest.TestCase):
    def test_pmp_0004_text_matches_the_fixture_byte_for_byte(self):
        written = write(PMP_BASE, PMP)
        self.assertEqual(written.stages, 60)
        self.assertEqual(written.graph, (FIXTURE / "written/graph.oce").read_text())
        names = [mutant.name for mutant in written.mutants]
        self.assertEqual(
            names, ["start_one_stage_short", "start_one_stage_extra", "start_sampler_bypassed"]
        )
        self.assertEqual(
            sorted(p.stem for p in (FIXTURE / "written/mutants").glob("*.oce")), sorted(names)
        )
        for mutant in written.mutants:
            path = FIXTURE / f"written/mutants/{mutant.name}.oce"
            self.assertEqual(mutant.text, path.read_text(), mutant.name)

    def test_cli_writes_the_fixture_and_prints_the_mutant_list(self):
        with tempfile.TemporaryDirectory() as temporary:
            out = Path(temporary) / "out"
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                status = main(
                    [
                        "--base",
                        str(FIXTURE / "base.oce"),
                        "--out",
                        str(out),
                        "--sample-period",
                        "60",
                        "--window",
                        "3600",
                        "--lane",
                        "start",
                        "Pump_On_Off_Status",
                        "4",
                        "cntHigh",
                        "yFault",
                    ]
                )
            self.assertEqual(status, 0)
            written = sorted(p.relative_to(out).as_posix() for p in out.rglob("*.oce"))
            expected = sorted(
                p.relative_to(FIXTURE / "written").as_posix()
                for p in (FIXTURE / "written").rglob("*.oce")
            )
            self.assertEqual(written, expected)
            for path in written:
                self.assertEqual(
                    (out / path).read_bytes(), (FIXTURE / "written" / path).read_bytes(), path
                )
            summary = json.loads(stdout.getvalue())
            self.assertEqual(summary["stages"], 60)
            self.assertEqual(
                [entry["path"] for entry in summary["mutants"]],
                [
                    f"mutants/start_{kind}.cxf.jsonld"
                    for kind in ("one_stage_short", "one_stage_extra", "sampler_bypassed")
                ],
            )
            self.assertTrue(all(entry["description"].endswith(".") for entry in summary["mutants"]))

    def test_base_lines_are_kept_and_new_lines_go_to_their_sections(self):
        written = write(TWO_LANE_BASE, TWO_LANE)
        lines = written.graph.splitlines()
        base = TWO_LANE_BASE.splitlines()
        self.assertEqual([line for line in lines if line in base], base)
        self.assertEqual(
            lines[lines.index("out yFault : Boolean") + 1], f"out {WINDOW_VALID} : Boolean"
        )
        persist = lines.index(
            "block persist = CDL.Logical.TrueDelay(delayTime = 300.0, delayOnInit = true)"
        )
        self.assertEqual(
            lines[persist + 1], "block noReset = CDL.Logical.Sources.Constant(k = false)"
        )
        blank = lines.index("", persist)
        self.assertEqual(
            lines[blank - 1], "block guardNoSkipHeld = CDL.Logical.TrueDelay(delayTime = 1200.0)"
        )
        self.assertEqual(lines[blank + 1], "Process -> above.u1")
        self.assertEqual(lines.count(""), TWO_LANE_BASE.splitlines().count(""))
        self.assertEqual(
            lines[lines.index("persist.y -> yFault") + 1], "crossing.y -> crossingCount.trigger"
        )
        self.assertTrue(written.graph.endswith("guardValid.y -> yWindowValid\n"))
        sections = [line.split()[0] if " -> " not in line else "->" for line in lines if line]
        order = ["sequence", "derived_from", "in", "out", "block", "->"]
        self.assertEqual(sorted(sections, key=order.index), sections)


class Registers(unittest.TestCase):
    def test_stage_count_is_window_over_sample_period_in_graph_and_mutants(self):
        for ts, window, n in (
            (60, 3600, 60),
            (300, 3600, 12),
            (180, 3600, 20),
            (60, 900, 15),
            (0.5, 1, 2),
        ):
            with self.subTest(ts=ts, window=window):
                written = write(synthetic_base(1), synthetic(ts, window, 0, 1))
                self.assertEqual(written.stages, n)
                self.assertEqual(lane_stages(written.graph, "lane0"), list(range(1, n + 1)))
                texts = {m.name: m.text for m in written.mutants}
                self.assertEqual(
                    lane_stages(texts["lane0_one_stage_short"], "lane0"), list(range(1, n))
                )
                self.assertEqual(
                    lane_stages(texts["lane0_one_stage_extra"], "lane0"), list(range(1, n + 2))
                )
                self.assertEqual(
                    lane_stages(texts["lane0_sampler_bypassed"], "lane0"), list(range(1, n + 1))
                )
                blocks, _ = statements(written.graph)
                spelled = f"CDL.Discrete.UnitDelay(samplePeriod = {real(ts)})"
                self.assertTrue(
                    all(blocks[f"lane0Delay{i}"].endswith(spelled) for i in range(1, n + 1))
                )

    def test_register_reads_the_sampled_count_less_the_last_stage_as_an_integer(self):
        blocks, connections = statements(write(PMP_BASE, PMP).graph)
        self.assertEqual(blocks["startCount"], "block startCount = CDL.Integers.OnCounter")
        self.assertEqual(
            blocks["startNow"], "block startNow = CDL.Discrete.Sampler(samplePeriod = 60.0)"
        )
        self.assertEqual(blocks["cntHigh"], "block cntHigh = CDL.Integers.GreaterThreshold(t = 4)")
        for line in (
            "Pump_On_Off_Status -> startCount.trigger",
            "noReset.y -> startCount.reset",
            "startCount.y -> startCountReal.u",
            "startCountReal.y -> startNow.u",
            "startCountReal.y -> startDelay1.u",
            "startDelay59.y -> startDelay60.u",
            "startNow.y -> startInWindow.u1",
            "startDelay60.y -> startInWindow.u2",
            "startInWindow.y -> startInWindowInt.u",
            "startInWindowInt.y -> cntHigh.u",
        ):
            self.assertIn(line, connections)

    def test_each_mutant_is_the_graph_with_one_register_mistake(self):
        written = write(PMP_BASE, PMP)
        graph_blocks, graph_connections = statements(written.graph)
        changes = {
            "start_one_stage_short": (
                {"startDelay60"},
                {"startDelay59.y -> startDelay60.u", "startDelay60.y -> startInWindow.u2"},
                {"startDelay59.y -> startInWindow.u2"},
            ),
            "start_one_stage_extra": (
                set(),
                {"startDelay60.y -> startInWindow.u2"},
                {"startDelay60.y -> startDelay61.u", "startDelay61.y -> startInWindow.u2"},
            ),
            "start_sampler_bypassed": (
                {"startNow"},
                {"startCountReal.y -> startNow.u", "startNow.y -> startInWindow.u1"},
                {"startCountReal.y -> startInWindow.u1"},
            ),
        }
        for mutant in written.mutants:
            removed_blocks, removed, added = changes[mutant.name]
            blocks, connections = statements(mutant.text)
            self.assertEqual(set(graph_blocks) - set(blocks), removed_blocks, mutant.name)
            self.assertEqual(graph_connections - connections, removed, mutant.name)
            self.assertEqual(connections - graph_connections, added, mutant.name)
            self.assertTrue(mutant.text.startswith("sequence pmp_0004\nderived_from none\n"))

    def test_two_lane_mutants_change_one_lane_each(self):
        written = write(TWO_LANE_BASE, TWO_LANE)
        self.assertEqual(
            [m.name for m in written.mutants],
            [
                f"{lane}_{kind}"
                for lane in ("crossing", "other_crossing")
                for kind in ("one_stage_short", "one_stage_extra", "sampler_bypassed")
            ],
        )
        for mutant in written.mutants:
            mutated, other = (
                ("crossing", "otherCrossing")
                if mutant.name.startswith("crossing_")
                else ("otherCrossing", "crossing")
            )
            self.assertEqual(lane_stages(mutant.text, other), list(range(1, 16)), mutant.name)
            self.assertIn(f"{other}Now", statements(mutant.text)[0])
            self.assertIn(mutated, mutant.description)

    def test_mutants_carry_no_boundary_records_and_the_graph_keeps_them(self):
        record = '@record("OCE-Point","1","application/json","{\\"name\\":\\"yFault\\"}")'
        base = PMP_BASE.replace("out yFault : Boolean", f"out yFault : Boolean {record}")
        written = write(base, PMP)
        self.assertIn(f"out yFault : Boolean {record}\n", written.graph)
        for mutant in written.mutants:
            self.assertNotIn("@record", mutant.text)
            self.assertIn("out yFault : Boolean\n", mutant.text)


class Guard(unittest.TestCase):
    def test_detector_without_persistence(self):
        text = write(PMP_BASE, PMP).graph
        guard = guard_blocks(text)
        self.assertEqual(
            guard,
            {
                "guardTime": "block guardTime = CDL.Reals.Sources.CivilTime",
                "guardPeriod": "block guardPeriod = CDL.Reals.Sources.Constant(k = 60.0)",
                "guardRatio": "block guardRatio = CDL.Reals.Divide",
                "guardShift": "block guardShift = CDL.Reals.AddParameter(p = 1000000.500001)",
                "guardIndex": "block guardIndex = CDL.Reals.Round(n = 0)",
                "guardIndexNow": "block guardIndexNow = CDL.Discrete.Sampler(samplePeriod = 60.0)",
                "guardIndexPrev": (
                    "block guardIndexPrev = CDL.Discrete.UnitDelay(samplePeriod = 60.0,"
                    " y_start = 1000000.0)"
                ),
                "guardStep": "block guardStep = CDL.Reals.Subtract",
                "guardStepOk": "block guardStepOk = CDL.Reals.LessThreshold(t = 1.5)",
                "guardNoSkip": "block guardNoSkip = CDL.Logical.TrueDelay(delayTime = 3600.0)",
                "guardOn": "block guardOn = CDL.Logical.Sources.Constant(k = true)",
                "guardFull": (
                    "block guardFull = CDL.Logical.TrueDelay(delayTime = 3600.0,"
                    " delayOnInit = true)"
                ),
                "guardValid": "block guardValid = CDL.Logical.And",
            },
        )
        _, connections = statements(text)
        for line in (
            "guardTime.y -> guardRatio.u1",
            "guardPeriod.y -> guardRatio.u2",
            "guardRatio.y -> guardShift.u",
            "guardShift.y -> guardIndex.u",
            "guardIndex.y -> guardIndexNow.u",
            "guardIndex.y -> guardIndexPrev.u",
            "guardIndexNow.y -> guardStep.u1",
            "guardIndexPrev.y -> guardStep.u2",
            "guardStep.y -> guardStepOk.u",
            "guardStepOk.y -> guardNoSkip.u",
            "guardOn.y -> guardFull.u",
            "guardFull.y -> guardValid.u1",
            "guardNoSkip.y -> guardValid.u2",
            "guardValid.y -> yWindowValid",
            "cntHigh.y -> cntHighGuarded.u1",
            "guardNoSkip.y -> cntHighGuarded.u2",
            "cntHighGuarded.y -> yFault",
        ):
            self.assertIn(line, connections)
        self.assertEqual(GUARD_SHIFT, 1_000_000 + 0.5 + 1e-6)

    def test_persistence_term_holds_validity_for_window_plus_persistence(self):
        text = write(TWO_LANE_BASE, TWO_LANE).graph
        guard = guard_blocks(text)
        self.assertEqual(
            guard["guardNoSkipHeld"],
            "block guardNoSkipHeld = CDL.Logical.TrueDelay(delayTime = 1200.0)",
        )
        self.assertEqual(
            guard["guardNoSkip"], "block guardNoSkip = CDL.Logical.TrueDelay(delayTime = 900.0)"
        )
        _, connections = statements(text)
        self.assertIn("guardStepOk.y -> guardNoSkipHeld.u", connections)
        self.assertIn("guardNoSkipHeld.y -> guardValid.u2", connections)
        self.assertNotIn("guardNoSkip.y -> guardValid.u2", connections)
        # Each lane's high is gated by the window's "no skip", not by the held term.
        for high, feed in (("crossHigh", "anyHigh.u1"), ("otherHigh", "anyHigh.u2")):
            self.assertIn(f"guardNoSkip.y -> {high}Guarded.u2", connections)
            self.assertIn(f"{high}Guarded.y -> {feed}", connections)
            self.assertNotIn(f"{high}.y -> {feed}", connections)

    def test_open_delay_on_init_form_changes_only_the_no_skip_delays(self):
        measured = guard_blocks(write(TWO_LANE_BASE, TWO_LANE).graph)
        other = guard_blocks(
            write(TWO_LANE_BASE, replace(TWO_LANE, no_skip_delay_on_init=True)).graph
        )
        changed = {name for name in measured if measured[name] != other[name]}
        self.assertEqual(changed, {"guardNoSkip", "guardNoSkipHeld"})
        self.assertEqual(
            other["guardNoSkipHeld"],
            "block guardNoSkipHeld = CDL.Logical.TrueDelay(delayTime = 1200.0, delayOnInit = true)",
        )
        self.assertNotIn("delayOnInit", measured["guardNoSkip"])

    def test_block_totals_match_the_design_note(self):
        # The note: 416 register stages and 165 guard blocks over the 11 rules, 39 register mutants.
        stages = guard = mutants = 0
        for ts, window, persistence, lanes in NOTE_RULES.values():
            written = write(synthetic_base(lanes), synthetic(ts, window, persistence, lanes))
            stages += sum(len(lane_stages(written.graph, f"lane{i}")) for i in range(lanes))
            blocks, _ = statements(written.graph)
            guard += len(guard_blocks(written.graph)) + sum(
                name.endswith("Guarded") for name in blocks
            )
            mutants += len(written.mutants)
        self.assertEqual((stages, guard, mutants), (416, 165, 39))


class Spelling(unittest.TestCase):
    def test_reals_are_spelled_as_the_canonical_printer_spells_them(self):
        for value, text in (
            (60, "60.0"),
            (1.5, "1.5"),
            (0.0001, "0.0001"),
            (1e-5, "1e-5"),
            (1.5e-7, "1.5e-7"),
            (1e15, "1000000000000000.0"),
            (1e16, "1e16"),
            (2.5e20, "2.5e20"),
            (GUARD_SHIFT, "1000000.500001"),
        ):
            self.assertEqual(real(value), text)

    def test_block_layout_follows_the_printer(self):
        self.assertEqual(block("a", "CDL.Logical.And"), ["block a = CDL.Logical.And"])
        two = block("a", "C", (("x", "1"), ("y", "2")))
        self.assertEqual(two, ["block a = C(x = 1, y = 2)"])
        three = block("a", "C", (("x", "1"), ("y", "2"), ("z", "3")))
        self.assertEqual(three, ["block a = C(", "  x = 1,", "  y = 2,", "  z = 3", ")"])
        fits = "block " + "n" * 76 + " = C(x = 1, y = 2)"
        self.assertEqual(len(fits), 100)
        self.assertEqual(block("n" * 76, "C", (("x", "1"), ("y", "2"))), [fits])
        self.assertEqual(
            block("n" * 77, "C", (("x", "1"), ("y", "2"))),
            [f"block {'n' * 77} = C(", "  x = 1,", "  y = 2", ")"],
        )

    def test_long_lane_names_print_long_blocks_on_several_lines(self):
        lane = Lane("l" * 90, "Status", 4, "h" * 80, ("y0",))
        written = write(synthetic_base(1), Counter(60, 120, 0, (lane,)))
        self.assertIn(
            f"block {'h' * 80} = CDL.Integers.GreaterThreshold(\n  t = 4\n)\n", written.graph
        )


class Refusals(unittest.TestCase):
    def refused(self, counter: Counter, base: str = PMP_BASE, message: str = "") -> None:
        with self.assertRaises(CounterError) as caught:
            write(base, counter)
        self.assertIn(message, str(caught.exception))

    def test_window_must_be_a_whole_number_of_at_least_two_sample_periods(self):
        for window in (3630.0, 3600.5, 3599.0):
            with self.subTest(window=window):
                self.refused(replace(PMP, window=window), message="not a whole number")
        for window in (60.0, 0.0, -3600.0):
            with self.subTest(window=window):
                self.refused(replace(PMP, window=window), message="at least 2 stages")
        self.refused(replace(PMP, sample_period=0.1, window=0.3), message="not a whole number")

    def test_register_that_could_never_load_is_refused_before_it_is_written(self):
        self.refused(replace(PMP, sample_period=0.001, window=1e6), message="never load")
        self.refused(
            replace(PMP, sample_period=1.0, window=float(MAX_STAGES)), message="never load"
        )
        longest = write(PMP_BASE, replace(PMP, sample_period=1.0, window=float(MAX_STAGES - 1)))
        self.assertEqual(longest.stages, MAX_STAGES - 1)
        self.assertEqual(len(lane_stages(longest.mutants[1].text, "start")), MAX_STAGES)

    def test_times_must_be_finite_numbers_in_range(self):
        for field, value, message in (
            ("sample_period", 0.0009, "catalog minimum"),
            ("sample_period", 0.0, "catalog minimum"),
            ("sample_period", -60.0, "catalog minimum"),
            ("sample_period", float("nan"), "finite"),
            ("sample_period", float("inf"), "finite"),
            ("window", float("nan"), "finite"),
            ("window", float("inf"), "finite"),
            ("persistence", -1.0, "negative"),
            ("persistence", float("inf"), "finite"),
            ("persistence", True, "number of seconds"),
            ("window", "3600", "number of seconds"),
        ):
            with self.subTest(field=field, value=value):
                self.refused(replace(PMP, **{field: value}), message=message)
        self.assertEqual(write(PMP_BASE, replace(PMP, sample_period=0.001, window=0.002)).stages, 2)

    def test_limit_is_a_32_bit_integer_not_below_zero(self):
        for limit in (-1, MAX_LIMIT + 1, 4.0, True, "4"):
            with self.subTest(limit=limit):
                self.refused(replace(PMP, lanes=(replace(START, limit=limit),)))
        for limit in (0, MAX_LIMIT):
            blocks, _ = statements(
                write(PMP_BASE, replace(PMP, lanes=(replace(START, limit=limit),))).graph
            )
            self.assertEqual(
                blocks["cntHigh"], f"block cntHigh = CDL.Integers.GreaterThreshold(t = {limit})"
            )

    def test_lanes_are_named_and_wired_once(self):
        other = Lane("other", "Pump_On_Off_Status", 4, "otherHigh", ("yFault",))
        for lanes, message in (
            ((), "at least one counting lane"),
            ([START], "at least one counting lane"),
            ((START, replace(START, high="h2", feeds=("y2",))), "already written"),
            ((replace(START, name="Start"),), "lane name"),
            ((replace(START, name="start_lane"),), "lane name"),
            ((replace(START, name="2start"),), "lane name"),
            ((replace(START, high="cnt.High"),), "the high"),
            ((replace(START, feeds=()),), "at least one endpoint"),
            ((replace(START, feeds=["yFault"]),), "at least one endpoint"),
            ((START, other), "already driven"),
            ((replace(START, feeds=(WINDOW_VALID,)),), "guard's output"),
            ((replace(START, trigger="a.b.c"),), "not an endpoint"),
            ((replace(START, feeds=("yFault ",)),), "not an endpoint"),
        ):
            with self.subTest(lanes=lanes):
                self.refused(replace(PMP, lanes=lanes), message=message)
        self.refused(replace(PMP, no_skip_delay_on_init=1), message="Boolean")

    def test_generated_names_stay_within_128_bytes(self):
        # The longest suffix is `InWindowInt`, 11 bytes: a 117-byte lane name just fits.
        self.assertEqual(
            write(PMP_BASE, replace(PMP, lanes=(replace(START, name="l" * 117),))).stages, 60
        )
        self.refused(
            replace(PMP, lanes=(replace(START, name="l" * 118),)), message="longer than 128"
        )
        self.refused(
            replace(PMP, lanes=(replace(START, high="h" * 122),)), message="longer than 128"
        )

    def test_base_must_be_the_flat_fault_form(self):
        lines = PMP_BASE.splitlines()
        for base, message in (
            (PMP_BASE[:-1], "exactly one line feed"),
            (PMP_BASE + "\n", "exactly one line feed"),
            ("\n".join(lines[1:]) + "\n", "open with `sequence"),
            ("\n".join(lines[:1] + lines[2:]) + "\n", "second line"),
            (PMP_BASE + "# a comment\n", "comments"),
            (PMP_BASE + "block a = C(\n  x = 1\n)\n", "unsupported statement"),
            (PMP_BASE + "param limit : Integer = 4\n", "unsupported statement"),
            (PMP_BASE + "block a = CDL.Logical.Not\nport a.u @min 0\n", "unsupported statement"),
            (PMP_BASE + 'block a = CDL.Logical.Not @if "x"\n', "unsupported statement"),
            (PMP_BASE + "block a = CDL.Logical.Not\nout late : Boolean\n", "after a block"),
            (PMP_BASE + "out yFault : Boolean\n", "declared twice"),
            ("\n".join(lines[:3]) + "\n", "no output"),
            (PMP_BASE + "a.y -> b.u.v\n", "not an endpoint"),
        ):
            with self.subTest(base=base):
                self.refused(PMP, base, message)

    def test_written_names_never_reuse_a_base_name(self):
        for extra, message in (
            (f"out {WINDOW_VALID} : Boolean\n", f"{WINDOW_VALID}: the name is already used"),
            ("block cntHigh = CDL.Reals.GreaterThreshold(t = 4.0)\n", "cntHigh: the name"),
            ("block startCount = CDL.Integers.OnCounter\n", "startCount: the name"),
            ("block startDelay61 = CDL.Logical.Not\n", "startDelay61: the name"),
            ("block guardNoSkip = CDL.Logical.Not\n", "guardNoSkip: the name"),
            ("block noReset = CDL.Logical.Not\n", "noReset: the name"),
        ):
            with self.subTest(extra=extra):
                base = (
                    PMP_BASE.replace("out yFault : Boolean\n", "out yFault : Boolean\n" + extra)
                    if extra.startswith("out")
                    else PMP_BASE + extra
                )
                self.refused(PMP, base, message)
        with_y2 = PMP_BASE.replace(
            "out yFault : Boolean\n", "out yFault : Boolean\nout y2 : Boolean\n"
        )
        for high in ("startNow", "cntHigh", "guardValid"):
            with self.subTest(high=high):
                self.refused(
                    replace(
                        PMP, lanes=(START, Lane("other", "Pump_On_Off_Status", 4, high, ("y2",)))
                    ),
                    with_y2,
                    f"{high}: the name is already used",
                )

    def test_trigger_and_feeds_name_the_base(self):
        for lane, message in (
            (replace(START, trigger="Missing"), "not a base input"),
            (replace(START, trigger="missing.y"), "not a base input or base block"),
            (replace(START, trigger="yFault"), "not a base input"),
            (replace(START, feeds=("yMissing",)), "not a base output"),
            (replace(START, feeds=("missing.u",)), "not a base output or base block"),
            (replace(START, feeds=("Pump_On_Off_Status",)), "not a base output"),
        ):
            with self.subTest(lane=lane):
                self.refused(replace(PMP, lanes=(lane,)), message=message)
        driven = (
            PMP_BASE + "block old = CDL.Logical.Not\nPump_On_Off_Status -> old.u\nold.y -> yFault\n"
        )
        self.refused(PMP, driven, "already driven in the base")


class CommandLine(unittest.TestCase):
    def run_main(self, *arguments: str) -> tuple[int, str, str, Path]:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        out = Path(temporary.name) / "out"
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            status = main(["--out", str(out), *arguments])
        return status, stdout.getvalue(), stderr.getvalue(), out

    def test_refusal_exits_1_and_writes_nothing(self):
        base = str(FIXTURE / "base.oce")
        lane = ["--lane", "start", "Pump_On_Off_Status", "4", "cntHigh", "yFault"]
        for arguments, message in (
            (
                ["--base", base, "--sample-period", "60", "--window", "3630", *lane],
                "not a whole number",
            ),
            (
                [
                    "--base",
                    base,
                    "--sample-period",
                    "60",
                    "--window",
                    "3600",
                    "--lane",
                    "start",
                    "Pump_On_Off_Status",
                    "4.5",
                    "cntHigh",
                    "yFault",
                ],
                "not an Integer",
            ),
            (["--base", base, "--sample-period", "nan", "--window", "3600", *lane], "finite"),
            (
                [
                    "--base",
                    str(FIXTURE / "missing.oce"),
                    "--sample-period",
                    "60",
                    "--window",
                    "3600",
                    *lane,
                ],
                "missing.oce",
            ),
        ):
            with self.subTest(arguments=arguments):
                status, stdout, stderr, out = self.run_main(*arguments)
                self.assertEqual(status, 1)
                self.assertEqual(stdout, "")
                self.assertIn(message, stderr)
                self.assertFalse(out.exists())

    def test_feeds_split_on_commas_and_options_reach_the_writer(self):
        status, stdout, stderr, out = self.run_main(
            "--base",
            str(FIXTURE / "base.oce"),
            "--sample-period",
            "60",
            "--window",
            "120",
            "--persistence",
            "60",
            "--no-skip-delay-on-init",
            "--lane",
            "start",
            "Pump_On_Off_Status",
            "4",
            "cntHigh",
            "yFault",
        )
        self.assertEqual(status, 0, stderr)
        graph = (out / "graph.oce").read_text()
        self.assertIn(
            "block guardNoSkipHeld = CDL.Logical.TrueDelay(delayTime = 180.0, delayOnInit = true)",
            graph,
        )
        self.assertEqual(json.loads(stdout)["stages"], 2)
        two = Path(out.parent) / "two.oce"
        two.write_text(
            PMP_BASE.replace("out yFault : Boolean\n", "out yFault : Boolean\nout y2 : Boolean\n")
        )
        status, stdout, stderr, out2 = self.run_main(
            "--base",
            str(two),
            "--sample-period",
            "60",
            "--window",
            "120",
            "--lane",
            "start",
            "Pump_On_Off_Status",
            "4",
            "cntHigh",
            "yFault,y2",
        )
        self.assertEqual(status, 0, stderr)
        graph = (out2 / "graph.oce").read_text()
        self.assertIn("cntHighGuarded.y -> yFault\ncntHighGuarded.y -> y2\n", graph)


if __name__ == "__main__":
    unittest.main()

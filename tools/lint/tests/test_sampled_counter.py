"""The sampled-counter writer, without an engine: stage counts, guard wiring, parameter edges,
refusals and PMP-0004's written text. `sampled_counter_replay.py` runs the output on pinned oce."""

import contextlib
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from tools import sampled_counter
from tools.sampled_counter import (
    GUARD_SHIFT,
    NO_SKIP,
    NO_SKIP_HELD,
    PERSISTENCE_DROPPED,
    WINDOW_VALID,
    Counter,
    CounterError,
    Lane,
    block,
    check_size,
    main,
    real,
    write,
)

ROOT = Path(__file__).resolve().parents[3]
TOOL = ROOT / "tools/sampled_counter.py"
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
        # The bypass is equivalent at the bundle's clock: only a faster-clock witness kills it.
        self.assertEqual(
            [mutant.caught_by for mutant in written.mutants],
            ["vectors", "vectors", "clock-witness"],
        )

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
                [(entry["path"], entry["caught_by"]) for entry in summary["mutants"]],
                [
                    ("mutants/start_one_stage_short.cxf.jsonld", "vectors"),
                    ("mutants/start_one_stage_extra.cxf.jsonld", "vectors"),
                    ("mutants/start_sampler_bypassed.cxf.jsonld", "clock-witness"),
                ],
            )
            self.assertTrue(all(entry["description"].endswith(".") for entry in summary["mutants"]))

    def test_tool_runs_on_the_standard_library_alone(self):
        # -I ignores the environment and the user's site, -S the installed packages; the working
        # folder is not the repository, so nothing of it is importable but the tool itself.
        with tempfile.TemporaryDirectory() as temporary:
            out = Path(temporary) / "out"
            result = subprocess.run(
                [
                    sys.executable, "-I", "-S", str(TOOL),
                    "--base", str(FIXTURE / "base.oce"), "--out", str(out),
                    "--sample-period", "60", "--window", "3600",
                    "--lane", "start", "Pump_On_Off_Status", "4", "cntHigh", "yFault",
                ],
                cwd=temporary, capture_output=True, text=True, check=False,
            )  # fmt: skip
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                (out / "graph.oce").read_bytes(), (FIXTURE / "written/graph.oce").read_bytes()
            )
            probe = (
                "import json, runpy, sys\n"
                f"runpy.run_path({str(TOOL)!r})\n"
                "print(json.dumps(sorted({name.partition('.')[0] for name in sys.modules})))\n"
            )
            result = subprocess.run(
                [sys.executable, "-I", "-S", "-c", probe],
                cwd=temporary, capture_output=True, text=True, check=False,
            )  # fmt: skip
            self.assertEqual(result.returncode, 0, result.stderr)
            imported = set(json.loads(result.stdout)) - {"__main__"}
            self.assertEqual(imported - sys.stdlib_module_names, set())

    def test_boundary_records_are_stripped_as_the_annotator_strips_them(self):
        from tools.semantic_records import plain_source

        record = '@record("OCE-Point","1","application/json","{\\"name\\":\\"yFault\\"}")'
        text = (
            f"sequence s\nderived_from none\nin Status : Boolean {record}\n"
            f"out yFault : Boolean {record}\nblock a = CDL.Logical.Not\n"
            f"Status -> a.u\na.y -> yFault\n"
        )
        self.assertEqual(sampled_counter.plain_source(text), plain_source(text.encode()).decode())
        self.assertNotIn("@record", sampled_counter.plain_source(text))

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
        # The rule has a persistence, so the guard's persistence term dropped comes last.
        self.assertEqual(
            [m.name for m in written.mutants],
            [
                *(
                    f"{lane}_{kind}"
                    for lane in ("crossing", "other_crossing")
                    for kind in ("one_stage_short", "one_stage_extra", "sampler_bypassed")
                ),
                PERSISTENCE_DROPPED,
            ],
        )
        for mutant in written.mutants[:-1]:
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
        written = write(base, replace(PMP, persistence=900.0))
        self.assertEqual(written.mutants[-1].name, PERSISTENCE_DROPPED)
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
        # The 9 rules with a persistence also get the persistence term dropped (#265).
        stages = guard = mutants = dropped = 0
        for ts, window, persistence, lanes in NOTE_RULES.values():
            written = write(synthetic_base(lanes), synthetic(ts, window, persistence, lanes))
            stages += sum(len(lane_stages(written.graph, f"lane{i}")) for i in range(lanes))
            blocks, _ = statements(written.graph)
            guard += len(guard_blocks(written.graph)) + sum(
                name.endswith("Guarded") for name in blocks
            )
            mutants += sum(m.name != PERSISTENCE_DROPPED for m in written.mutants)
            dropped += sum(m.name == PERSISTENCE_DROPPED for m in written.mutants)
        self.assertEqual((stages, guard, mutants, dropped), (416, 165, 39, 9))

    def test_persistence_dropped_changes_only_the_held_delay(self):
        # W + P = 1200 s on the held delay becomes W = 900 s; every other line is the graph's,
        # without its boundary records, as the register mutants are written.
        for counter in (TWO_LANE, replace(TWO_LANE, no_skip_delay_on_init=True)):
            with self.subTest(delay_on_init=counter.no_skip_delay_on_init):
                written = write(TWO_LANE_BASE, counter)
                *registers, last = written.mutants
                self.assertEqual(last.name, PERSISTENCE_DROPPED)
                self.assertEqual(last.caught_by, "replay-witness")
                self.assertEqual(
                    last.description,
                    "The guard's held no-skip delay runs 900.0 s instead of 1200.0 s, so"
                    " yWindowValid returns the persistence of 300.0 s early after a skip.",
                )
                self.assertNotIn(PERSISTENCE_DROPPED, [m.name for m in registers])
                graph, mutant = guard_blocks(written.graph), guard_blocks(last.text)
                changed = {name for name in graph if graph[name] != mutant[name]}
                self.assertEqual(changed, {NO_SKIP_HELD})
                self.assertEqual(
                    mutant[NO_SKIP_HELD],
                    graph[NO_SKIP].replace(f"block {NO_SKIP} =", f"block {NO_SKIP_HELD} ="),
                )
                self.assertEqual(
                    written.graph.splitlines(),
                    [
                        graph[NO_SKIP_HELD] if line == mutant[NO_SKIP_HELD] else line
                        for line in last.text.splitlines()
                    ],
                )

    def test_no_persistence_writes_no_held_delay_and_no_persistence_mutant(self):
        written = write(PMP_BASE, PMP)
        self.assertNotIn(f"block {NO_SKIP_HELD} =", written.graph)
        self.assertNotIn(PERSISTENCE_DROPPED, [m.name for m in written.mutants])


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
        # 3 × 0.1 is 0.30000000000000004 in binary64, not 0.3.
        self.refused(replace(PMP, sample_period=0.1, window=0.3), message="exactly in binary64")
        self.assertEqual(write(PMP_BASE, replace(PMP, sample_period=0.25, window=0.75)).stages, 3)

    def test_bounds_are_the_engine_limits_at_the_pin(self):
        # 65,536 CXF nodes over four per stage; a 32-bit Integer; the text form's 4 MiB and
        # 100,000 lines. Literal here, so a changed constant fails this test.
        self.assertEqual(
            (
                sampled_counter.MAX_STAGES,
                sampled_counter.MAX_LIMIT,
                sampled_counter.MAX_TEXT_BYTES,
                sampled_counter.MAX_TEXT_LINES,
            ),
            (16_384, 2_147_483_647, 4_194_304, 100_000),
        )

    def test_register_that_could_never_load_is_refused_before_it_is_written(self):
        # A necessary bound: 16,384 stages are 65,536 CXF nodes before any other block, so the
        # writer refuses that register outright. One it writes may still be too large to emit:
        # that is `oce validate`'s judgement, not this tool's.
        self.refused(replace(PMP, sample_period=0.001, window=1e6), message="never load")
        self.refused(replace(PMP, sample_period=1.0, window=16_384.0), message="never load")
        longest = write(PMP_BASE, replace(PMP, sample_period=1.0, window=16_383.0))
        self.assertEqual(longest.stages, 16_383)
        self.assertEqual(len(lane_stages(longest.mutants[1].text, "start")), 16_384)

    def test_text_the_text_form_could_never_read_is_refused(self):
        self.assertEqual(check_size("x" * 99 + "\n", "t"), "x" * 99 + "\n")
        at_bytes = "x" * (4_194_304 - 1) + "\n"
        self.assertEqual(check_size(at_bytes, "t"), at_bytes)
        at_lines = "\n" * 100_000
        self.assertEqual(check_size(at_lines, "t"), at_lines)
        for text in ("x" * 4_194_304 + "\n", "\n" * 100_001):
            with self.subTest(size=len(text)), self.assertRaises(CounterError) as caught:
                check_size(text, "the graph")
            self.assertIn(
                "the text form reads at most 4194304 bytes and 100000 lines", str(caught.exception)
            )
        # 117-byte lane names put about 430 bytes on the text per stage: past 4 MiB long before
        # the stage bound.
        self.refused(
            replace(
                PMP, sample_period=1.0, window=16_383.0, lanes=(replace(START, name="l" * 117),)
            ),
            message="the text form reads at most",
        )
        # The graph keeps the base's boundary records and the mutants do not (G-11), so a large
        # record makes the graph alone too large.
        record = '@record("OCE-Point","1","application/json","' + "x" * 4_194_304 + '")'
        recorded = PMP_BASE.replace("out yFault : Boolean", f"out yFault : Boolean {record}")
        self.refused(PMP, recorded, message="the graph is")

    def test_every_written_text_is_held_to_the_text_bounds(self):
        with mock.patch.object(
            sampled_counter, "check_size", wraps=sampled_counter.check_size
        ) as spy:
            written = write(TWO_LANE_BASE, TWO_LANE)
        checked = {call.args[1]: call.args[0] for call in spy.call_args_list}
        self.assertEqual(
            checked,
            {
                "the graph": written.graph,
                **{f"mutant {mutant.name}": mutant.text for mutant in written.mutants},
            },
        )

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
            ("sample_period", 10**400, "finite in binary64"),
            ("window", 10**400, "finite in binary64"),
            ("persistence", 10**400, "finite in binary64"),
        ):
            with self.subTest(field=field, value=value):
                self.refused(replace(PMP, **{field: value}), message=message)
        self.assertEqual(write(PMP_BASE, replace(PMP, sample_period=0.001, window=0.002)).stages, 2)
        self.assertEqual(write(PMP_BASE, replace(PMP, sample_period=60, window=3600)).stages, 60)

    def test_held_delay_must_be_finite(self):
        # W = 2 × 5e307 is exact; W + P overflows to infinity, which the text cannot spell.
        huge = replace(PMP, sample_period=5e307, window=1e308)
        self.assertEqual(write(PMP_BASE, huge).stages, 2)
        self.refused(replace(huge, persistence=1e308), message="the held delay, is not finite")
        held = write(PMP_BASE, replace(huge, persistence=7e307)).graph
        self.assertIn("guardNoSkipHeld = CDL.Logical.TrueDelay(delayTime = 1.7e308)", held)

    def test_limit_is_a_32_bit_integer_not_below_zero(self):
        for limit in (-1, 2_147_483_648, 10**400, 4.0, True, "4"):
            with self.subTest(limit=limit):
                self.refused(replace(PMP, lanes=(replace(START, limit=limit),)))
        for limit in (0, 2_147_483_647):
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

    def test_lanes_whose_mutant_files_would_share_a_name_are_refused(self):
        # `aBC` and `aBc` are two lanes, but both mutant prefixes are `a_bc`.
        with_y2 = PMP_BASE.replace(
            "out yFault : Boolean\n", "out yFault : Boolean\nout y2 : Boolean\n"
        )
        first = Lane("aBC", "Pump_On_Off_Status", 4, "highOne", ("yFault",))
        second = Lane("aBc", "Pump_On_Off_Status", 4, "highTwo", ("y2",))
        self.refused(replace(PMP, lanes=(first, second)), with_y2, "already written")
        written = write(with_y2, replace(PMP, lanes=(first, replace(second, name="aBd"))))
        self.assertEqual(len({m.name for m in written.mutants}), 6)
        # A digit before a capital is a word break too: `pump2Start` is `pump2_start`.
        digits = write(PMP_BASE, replace(PMP, lanes=(replace(START, name="pump2Start"),)))
        self.assertEqual(digits.mutants[0].name, "pump2_start_one_stage_short")

    def test_declared_names_are_no_reserved_word_or_keyword(self):
        # The lists of oce-author `identifier.rs` at ENGINE_PIN (`check_declared_name`).
        for high, message in (
            ("in", "Modelica reserved word"),
            ("block", "Modelica reserved word"),
            ("end", "Modelica reserved word"),
            ("model", "Modelica reserved word"),
            ("sequence", "text-form keyword"),
            ("derived_from", "text-form keyword"),
            ("none", "text-form keyword"),
            ("out", "text-form keyword"),
            ("Real", "text-form keyword"),
            ("NaN", "text-form keyword"),
            ("INF", "text-form keyword"),
            ("Infinity", "text-form keyword"),
        ):
            with self.subTest(high=high):
                self.refused(
                    replace(PMP, lanes=(replace(START, high=high),)),
                    message=f"lane start: the high {high!r} is a {message}",
                )
        self.assertEqual(len(sampled_counter.MODELICA_RESERVED_WORDS), 59)
        self.assertEqual(len(sampled_counter.TEXT_FORM_KEYWORDS), 14)
        for high in ("End", "real", "nanny", "inflow"):
            with self.subTest(high=high):
                self.assertEqual(
                    write(PMP_BASE, replace(PMP, lanes=(replace(START, high=high),))).stages, 60
                )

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

    def pmp_arguments(self, limit: str = "4") -> list[str]:
        return [
            "--base", str(FIXTURE / "base.oce"), "--sample-period", "60", "--window", "3600",
            "--lane", "start", "Pump_On_Off_Status", limit, "cntHigh", "yFault",
        ]  # fmt: skip

    def test_limit_is_plain_decimal_digits(self):
        for limit in ("4_0", " 4", "4 ", "+4", "-1", "0x4", "\u0664", "", "4.0"):
            with self.subTest(limit=limit):
                status, stdout, stderr, out = self.run_main(*self.pmp_arguments(limit))
                self.assertEqual((status, stdout), (1, ""))
                self.assertIn("is not an Integer of digits", stderr)
                self.assertFalse(out.exists())
        for limit in ("0", "04", "2147483647"):
            with self.subTest(limit=limit):
                status, _, stderr, out = self.run_main(*self.pmp_arguments(limit))
                self.assertEqual(status, 0, stderr)
                self.assertIn(
                    f"GreaterThreshold(t = {int(limit)})", (out / "graph.oce").read_text()
                )
        status, _, stderr, _ = self.run_main(*self.pmp_arguments("2147483648"))
        self.assertEqual(status, 1)
        self.assertIn("outside 0 to 2147483647", stderr)

    def test_output_must_be_new_or_empty_and_keeps_no_earlier_file(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        arguments = self.pmp_arguments()

        def run(out: Path) -> tuple[int, str]:
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                status = main(["--out", str(out), *arguments])
            if status:
                self.assertEqual(stdout.getvalue(), "")
            return status, stderr.getvalue()

        stale = root / "stale"
        (stale / "mutants").mkdir(parents=True)
        (stale / "mutants/start_old_name.oce").write_text("old\n")
        a_file = root / "a_file"
        a_file.write_text("keep\n")
        link = root / "link"
        link.symlink_to(root / "empty_target", target_is_directory=True)
        for out in (stale, a_file, link):
            with self.subTest(out=out.name):
                status, stderr = run(out)
                self.assertEqual(status, 1)
                self.assertIn("must not exist or be an empty folder", stderr)
        self.assertEqual((stale / "mutants/start_old_name.oce").read_text(), "old\n")
        self.assertEqual(a_file.read_text(), "keep\n")

        status, stderr = run(a_file / "out")
        self.assertEqual(status, 1)
        self.assertIn("cannot write the output", stderr)

        empty = root / "empty"
        empty.mkdir()
        self.assertEqual(run(empty), (0, ""))
        self.assertEqual(
            sorted(p.name for p in (empty / "mutants").iterdir()),
            sorted(p.name for p in (FIXTURE / "written/mutants").iterdir()),
        )
        self.assertEqual(run(root / "new/nested"), (0, ""))
        self.assertEqual(run(root / "new/nested")[0], 1)

        # A failure after the files are written leaves neither the output nor the staging folder.
        failing = root / "failing"
        with mock.patch.object(sampled_counter.os, "rename", side_effect=OSError("disk full")):
            status, stderr = run(failing)
        self.assertEqual(status, 1)
        self.assertIn("disk full", stderr)
        self.assertFalse(failing.exists())
        self.assertEqual(sorted(p.name for p in root.iterdir() if p.name.startswith(".")), [])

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

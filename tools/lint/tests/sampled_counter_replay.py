"""Engine-only gate step, outside normal discovery (the lint job has no oce).

Writes PMP-0004's sampled counter with `tools/sampled_counter.py` into a temporary folder, never
into the bundle, and runs it on the pinned `oce`: G-1 and G-2 on the graph and every register
mutant, G-10 on the emitted graph, and the verdicts that
`docs/design/event-counters-under-cdl-event-semantics.md` measured for PMP-0004 (60 s × 60, more
than 4 starts): the committed vectors, the register mutants, the burst case under three sample
periods, and the strict guard on dropped frames, a slow and a fast host, a restart, float noise
and jittered clocks. A second rule shape, PMP-0004's lane behind a 900 s persistence, pins the
persistence term (a skip reads NO_EVAL for W + Ts + P) and the alarm the persistence delays.
"""

import json
import subprocess
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from tools.lint.fault_bundle import NAMESPACE
from tools.lint.tests.test_sampled_counter import TWO_LANE, TWO_LANE_BASE
from tools.lint.verification_coverage import catalog_defaults, check_default_bindings
from tools.sampled_counter import Counter, Lane, Written, write

ROOT = Path(__file__).resolve().parents[3]
OCE = ROOT / "target/gate/oce-tools/bin/oce"
BUNDLE = ROOT / "faults/pmp/PMP-0004"
BASE = (ROOT / "tools/lint/tests/fixtures/sampled_counter/pmp_0004/base.oce").read_text()
STATUS = "Pump_On_Off_Status"
W, TS = 3600, 60


def pmp(sample_period: float = TS, window: float = W) -> Counter:
    return Counter(sample_period, window, 0.0, (Lane("start", STATUS, 4, "cntHigh", ("yFault",)),))


PERSISTENT_BASE = (
    "sequence pmp_0004\n"
    "derived_from none\n"
    f"in {STATUS} : Boolean\n"
    "out yFault : Boolean\n"
    "block persist = CDL.Logical.TrueDelay(delayTime = 900.0, delayOnInit = true)\n"
    "persist.y -> yFault\n"
)
PERSISTENT = Counter(TS, W, 900.0, (Lane("start", STATUS, 4, "cntHigh", ("persist.u",)),))


def oce(*args, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run([OCE, *map(str, args)], cwd=cwd, capture_output=True, text=True)


def starts_at(starts: list[float], on: float = 120) -> list[dict]:
    """A step list for the status: on for `on` seconds from each start, off otherwise."""
    steps = [{"t": 0, "value": False}]
    for start in starts:
        steps += [{"t": start, "value": True}, {"t": start + on, "value": False}]
    return steps


def rows(frames, starts: list[float], on: float = 120) -> list[tuple[float, bool]]:
    return [(t, any(s <= t < s + on for s in starts)) for t in frames]


def spans(times: list[float], values: list[bool]) -> list[tuple[float, float]]:
    """The frame times over which a Boolean output was true, as closed (first, last) pairs."""
    result, start, previous = [], None, None
    for t, value in zip(times, values):
        if value and start is None:
            start = t
        if not value and start is not None:
            result.append((start, previous))
            start = None
        previous = t
    if start is not None:
        result.append((start, previous))
    return result


class SampledCounterReplay(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.scratch = Path(temporary.name)

    def emit(self, counter: Counter, base: str = BASE, name: str = "PMP-0004") -> Path:
        """Write the graph and its mutants into the scratch folder and emit each to CXF."""
        directory = self.scratch / name
        (directory / "mutants").mkdir(parents=True)
        written: Written = write(base, counter)
        sources = {"graph.oce": written.graph}
        sources.update({f"mutants/{m.name}.oce": m.text for m in written.mutants})
        for path, text in sources.items():
            (directory / path).write_text(text)
            result = oce(
                "emit",
                path,
                "--namespace",
                NAMESPACE,
                "-o",
                path.replace(".oce", ".cxf.jsonld"),
                cwd=directory,
            )
            self.assertEqual(result.returncode, 0, f"{path}: {result.stdout}{result.stderr}")
        return directory

    def verify(
        self, directory: Path, document: dict, mutants: tuple[str, ...] = ()
    ) -> tuple[int, dict]:
        document = {"schema": "oce/vectors/v1", **document}
        if mutants:
            document["mutants"] = [
                {"path": f"mutants/start_{kind}.cxf.jsonld", "description": kind}
                for kind in mutants
            ]
        (directory / "vectors.json").write_text(json.dumps(document))
        result = oce("verify", "vectors.json", "--subject", "graph.cxf.jsonld", cwd=directory)
        self.assertIn(result.returncode, (0, 1), result.stdout + result.stderr)
        return result.returncode, json.loads(result.stdout)

    def replay(self, directory: Path, frames: list[tuple[float, bool]]) -> tuple[list, dict]:
        csv = directory / "frames.csv"
        csv.write_text(f"time,{STATUS}\n" + "".join(f"{t!r},{str(v).lower()}\n" for t, v in frames))
        result = oce("replay", "graph.cxf.jsonld", csv, "--render", "never", cwd=directory)
        self.assertEqual(result.returncode, 0, result.stdout[:2000] + result.stderr)
        trace = json.loads(result.stdout)["trace"]
        self.assertEqual(set(trace["status"]), {0}, "every frame executed")
        self.assertEqual(len(trace["times"]), len(frames))
        outputs = {o["path"].rsplit(".", 1)[1]: o["values"] for o in trace["outputs"]}
        return trace["times"], outputs

    def caught(self, receipt: dict) -> dict[str, str]:
        return {
            entry["path"].removeprefix("mutants/start_").removesuffix(".cxf.jsonld"): entry[
                "status"
            ]
            for entry in receipt["body"]["mutants"]["entries"]
        }

    # G-1, G-2 and M-2: canonical, valid text; G-10: no class default assigned.

    def test_graph_and_register_mutants_are_canonical_and_valid(self):
        directory = self.emit(pmp())
        sources = [
            "graph.oce",
            *sorted(p.relative_to(directory).as_posix() for p in directory.glob("mutants/*.oce")),
        ]
        self.assertEqual(len(sources), 4)
        for source in sources:
            for command in (("fmt", "--check", source), ("validate", source)):
                result = oce(*command, cwd=directory)
                self.assertEqual(result.returncode, 0, f"oce {' '.join(command)}: {result.stdout}")
                if command[0] == "validate":
                    self.assertEqual(json.loads(result.stdout)["findings"], [])

    def test_other_shapes_are_canonical_and_valid(self):
        long_lane = Lane("l" * 90, STATUS, 4, "h" * 80, ("yFault",))
        shapes = {
            "two_lane": (TWO_LANE_BASE, TWO_LANE),
            "two_lane_delay_on_init": (
                TWO_LANE_BASE,
                replace(TWO_LANE, no_skip_delay_on_init=True),
            ),
            "persistent": (PERSISTENT_BASE, PERSISTENT),
            "multi_line_blocks": (BASE, Counter(TS, 2 * TS, 0.0, (long_lane,))),
        }
        for name, (base, counter) in shapes.items():
            with self.subTest(name):
                written = write(base, counter)
                directory = self.scratch / name
                directory.mkdir()
                texts = {"graph.oce": written.graph}
                texts.update({f"{m.name}.oce": m.text for m in written.mutants})
                if name == "multi_line_blocks":
                    self.assertIn("\n  t = 4\n)\n", written.graph)
                for path, text in texts.items():
                    (directory / path).write_text(text)
                    for command in (("fmt", "--check", path), ("validate", path)):
                        result = oce(*command, cwd=directory)
                        self.assertEqual(result.returncode, 0, f"{name} {path}: {result.stdout}")

    def test_only_the_card_limit_binds_a_class_default(self):
        directory = self.emit(pmp())
        card = {"params": {"max_starts": {"default": 4, "cxf": "cntHigh.t"}}}
        check_default_bindings(directory, card, catalog_defaults(OCE))

    # The committed vectors, at the committed 60 s clock (the note's migration table).

    def committed(self, keep=lambda name: True) -> dict:
        document = json.loads((BUNDLE / "vectors.json").read_text())
        return {
            "clock": document["clock"],
            "scenarios": [s for s in document["scenarios"] if keep(s["name"])],
        }

    def test_committed_vectors_change_only_the_extrapolated_warmup_start(self):
        status, receipt = self.verify(self.emit(pmp()), self.committed())
        self.assertEqual(status, 1)
        failed = {s["name"] for s in receipt["body"]["scenarios"] if s["status"] != "pass"}
        self.assertEqual(failed, {"warmup_single_start_asserts_raw"})
        self.assertEqual(receipt["body"]["totals"]["scenarios"]["pass"], 12)

    def test_committed_vectors_kill_the_short_and_long_registers_not_the_bypass(self):
        document = self.committed(lambda name: name != "warmup_single_start_asserts_raw")
        status, receipt = self.verify(
            self.emit(pmp()), document, ("one_stage_short", "one_stage_extra", "sampler_bypassed")
        )
        self.assertEqual(status, 0)
        self.assertEqual(
            self.caught(receipt),
            {
                "one_stage_short": "caught",
                "one_stage_extra": "caught",
                "sampler_bypassed": "survived",
            },
        )

    # A scenario that kills each register mutant (the note's "Register mutants").

    def test_bursts_spanning_window_less_one_tick_and_exactly_window_kill_the_stage_mutants(self):
        short = [4200, 5100, 6000, 6900, 7740]
        exact = [4200, 5100, 6000, 6900, 7800]
        document = {
            "clock": {"step_s": TS, "horizon_s": 14400},
            "scenarios": [
                {
                    "name": "burst_spanning_window_less_one_tick",
                    "inputs": {STATUS: starts_at(short)},
                    "expect": [
                        {"output": "yFault", "from_s": 0, "to_s": 7680, "equals": False},
                        {"output": "yFault", "from_s": 7740, "to_s": 7740, "equals": True},
                        {"output": "yFault", "from_s": 7800, "to_s": 14400, "equals": False},
                    ],
                },
                {
                    "name": "burst_spanning_exactly_window",
                    "inputs": {STATUS: starts_at(exact)},
                    "expect": [{"output": "yFault", "from_s": 0, "to_s": 14400, "equals": False}],
                },
            ],
        }
        status, receipt = self.verify(
            self.emit(pmp()), document, ("one_stage_short", "one_stage_extra", "sampler_bypassed")
        )
        self.assertEqual(status, 0)
        self.assertEqual(
            self.caught(receipt),
            {
                "one_stage_short": "caught",
                "one_stage_extra": "caught",
                "sampler_bypassed": "survived",
            },
        )

    def test_events_off_the_sample_grid_at_a_faster_clock_kill_the_bypass(self):
        document = {
            "clock": {"step_s": 30, "horizon_s": 14400},
            "scenarios": [
                {
                    "name": "burst_spanning_exactly_window_off_grid",
                    "inputs": {STATUS: starts_at([4230, 5130, 6030, 6930, 7830])},
                    "expect": [{"output": "yFault", "from_s": 0, "to_s": 14400, "equals": False}],
                }
            ],
        }
        status, receipt = self.verify(self.emit(pmp()), document, ("sampler_bypassed",))
        self.assertEqual(status, 0)
        self.assertEqual(self.caught(receipt), {"sampler_bypassed": "caught"})

    # The burst case at 60 s frames: five starts at 7440, 8340, 9240, 10080 and 10920 s, which a
    # window at frame resolution holds. (i) 300 s × 12 never alarms, (ii) 300 s × 13 alarms at
    # 11100 s, (iii) 60 s × 60 alarms at 10920 s.

    def test_burst_case_under_each_sample_period(self):
        burst = starts_at([7440, 8340, 9240, 10080, 10920])
        cases = {
            "i_300s_x12": (pmp(300.0, 3600.0), None),
            "ii_300s_x13": (pmp(300.0, 3900.0), (11100, 11340)),
            "iii_60s_x60": (pmp(), (10920, 10980)),
        }
        for name, (counter, alarm) in cases.items():
            with self.subTest(name):
                if alarm is None:
                    expect = [{"output": "yFault", "from_s": 0, "to_s": 14400, "equals": False}]
                else:
                    expect = [
                        {"output": "yFault", "from_s": 0, "to_s": alarm[0] - TS, "equals": False},
                        {"output": "yFault", "from_s": alarm[0], "to_s": alarm[1], "equals": True},
                        {
                            "output": "yFault",
                            "from_s": alarm[1] + TS,
                            "to_s": 14400,
                            "equals": False,
                        },
                    ]
                document = {
                    "clock": {"step_s": TS, "horizon_s": 14400},
                    "scenarios": [{"name": name, "inputs": {STATUS: burst}, "expect": expect}],
                }
                status, _ = self.verify(self.emit(counter, name=name), document)
                self.assertEqual(status, 0)

    # The strict guard (the note's "Other guard probes" and "The host clock").

    def test_no_skip_reads_valid_from_the_end_of_the_first_window(self):
        times, out = self.replay(self.emit(pmp()), rows(range(0, 10801, 60), []))
        self.assertEqual(spans(times, out["yWindowValid"]), [(3600, 10800)])
        self.assertEqual(spans(times, out["yFault"]), [])

    def test_dropped_frames_read_no_evaluation_for_window_and_period_and_suppress_the_false_alarm(
        self,
    ):
        starts = [4020, 5040, 6060, 7080, 7920]
        dropped = [t for t in range(0, 12001, 60) if not 6300 < t < 6900]
        directory = self.emit(pmp())
        times, out = self.replay(directory, rows(dropped, starts))
        self.assertEqual(spans(times, out["yWindowValid"]), [(3600, 6300), (10560, 12000)])
        self.assertEqual(spans(times, out["yFault"]), [])
        times, out = self.replay(directory, rows(range(0, 12001, 60), starts))
        self.assertEqual(spans(times, out["yWindowValid"]), [(3600, 12000)])
        self.assertEqual(spans(times, out["yFault"]), [])

        # The same register without the guard on the verdict raises the alarm the note measured.
        unguarded = self.scratch / "unguarded"
        unguarded.mkdir()
        text = write(BASE, pmp()).graph.replace(
            "cntHighGuarded.y -> yFault\n", "cntHigh.y -> yFault\n"
        )
        (unguarded / "graph.oce").write_text(text)
        result = oce("emit", "graph.oce", "-o", "graph.cxf.jsonld", cwd=unguarded)
        self.assertEqual(result.returncode, 0, result.stdout)
        times, out = self.replay(unguarded, rows(dropped, starts))
        self.assertEqual(spans(times, out["yFault"]), [(7920, 8100)])

    def test_slow_host_is_never_valid_and_its_false_alarm_is_suppressed(self):
        starts = [1500, 3000, 4500, 6000, 7500]
        times, out = self.replay(self.emit(pmp()), rows(range(0, 10801, 300), starts, on=300))
        self.assertEqual(spans(times, out["yWindowValid"]), [])
        self.assertEqual(spans(times, out["yFault"]), [])

    def test_restart_without_snapshot_at_another_time_is_valid_after_window_and_two_periods(self):
        times, out = self.replay(self.emit(pmp()), rows(range(50000, 60801, 60), []))
        self.assertEqual(spans(times, out["yWindowValid"]), [(53720, 60800)])

    def test_faster_host_off_the_grid_stays_valid(self):
        times, out = self.replay(self.emit(pmp()), rows(range(0, 10801, 45), []))
        self.assertEqual(spans(times, out["yWindowValid"]), [(3600, 10800)])

    def test_float_noise_around_the_grid_stays_valid(self):
        frames = [(k * 60 + (1e-8 if k % 2 else -1e-8) if k else 0.0, False) for k in range(181)]
        times, out = self.replay(self.emit(pmp()), frames)
        valid = spans(times, out["yWindowValid"])
        self.assertEqual(len(valid), 1)
        self.assertAlmostEqual(valid[0][0], 3600, delta=1e-6)
        self.assertEqual(valid[0][1], times[-1])

    def test_start_below_zero_flags_no_skip_at_zero(self):
        times, out = self.replay(self.emit(pmp()), rows(range(-7200, 3601, 60), []))
        self.assertEqual(spans(times, out["yWindowValid"]), [(-3600, 3600)])

    def test_jitter_across_the_grid_is_never_valid_and_around_the_half_tick_always(self):
        directory = self.emit(pmp())
        across = [(k * 60 + (1.0 if k % 2 else -1.0) if k else 0.0, False) for k in range(181)]
        times, out = self.replay(directory, across)
        self.assertEqual(spans(times, out["yWindowValid"]), [])
        # The run starts at 59 s, off the grid, so start-up NO_EVAL lasts W + 2·Ts (the note's
        # "NO_EVAL at start-up"), to 3779 s; from then on every frame is valid.
        half = [(k * 60 + 30 + (-29.0 if k % 2 else 29.0), False) for k in range(181)]
        times, out = self.replay(directory, half)
        self.assertEqual(spans(times, out["yWindowValid"]), [(59 + W + 2 * TS, times[-1])])

    # The persistence term: yWindowValid stays false for W + Ts + P after a skip.

    def test_persistence_term_holds_no_evaluation_for_window_period_and_persistence(self):
        directory = self.emit(PERSISTENT, PERSISTENT_BASE, "persistent")
        dropped = [t for t in range(0, 14401, 60) if not 6300 < t < 6900]
        times, out = self.replay(directory, rows(dropped, []))
        self.assertEqual(spans(times, out["yWindowValid"]), [(3600, 6300), (11460, 14400)])
        self.assertEqual(11460 - 6900, W + TS + 900)

    def test_persistent_rule_alarms_once_the_high_outlasts_the_persistence(self):
        # Five starts 120 s apart: the window count passes 4 at the fifth (4500 s) and drops back
        # to 4 when the first leaves the window (4020 + W = 7620 s). The high holds 3120 s, so the
        # 900 s persistence raises yFault from 4500 + 900 = 5400 s until the high falls.
        starts = [4020, 4140, 4260, 4380, 4500]
        frames = rows(range(0, 10801, 60), starts, on=60)
        times, out = self.replay(self.emit(PERSISTENT, PERSISTENT_BASE, "persistent"), frames)
        self.assertEqual(spans(times, out["yWindowValid"]), [(3600, 10800)])
        self.assertEqual(spans(times, out["yFault"]), [(4500 + 900, 7620 - TS)])
        # Without the persistence the same register alarms at the fifth start.
        times, out = self.replay(self.emit(pmp(), name="unpersisted"), frames)
        self.assertEqual(spans(times, out["yFault"]), [(4500, 7620 - TS)])
        # A burst whose high lasts less than the persistence never raises it.
        short = rows(range(0, 10801, 60), [4200, 5100, 6000, 6900, 7740], on=60)
        times, out = self.replay(self.emit(PERSISTENT, PERSISTENT_BASE, "short"), short)
        self.assertEqual(spans(times, out["yFault"]), [])


if __name__ == "__main__":
    unittest.main()

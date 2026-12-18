"""Engine-only gate step, outside normal discovery (the lint job has no oce).

Runs the replay-witness fixtures (`witness_tree.py`) through `tools/lint/witnesses.py` with the
pinned `oce`, in scratch folders, never in the repository's bundles. It shows what SCHEMA.md,
"Witnesses", claims of a replay witness:

- the replay tree, PMP-0004 (60 s × 60, P = 0) with its three clock witnesses and six replay
  witnesses, passes: every frame list matches the graph at every frame through
  `oce verify --commission`, which replays the frames at their recorded times, and each named
  mutant dies where REPLAY_KILLS says: the dropped frame kills the guard's delay one Ts short at
  9660 s, and only float noise kills the guard index without its tolerance lead;
- the persistence tree, the same lane behind a 900 s persistence (P > 0), passes, and its two
  replays kill the three mutants that change only the persistence term and the gate's delay
  removed, none of which its clock witnesses kill (W-17); the writer's
  `guard_persistence_dropped`, which W-18 requires, dies on the dropped frame alone and survives
  the 61 s clock;
- the persistence term at each clock (PERSISTENCE_TABLE): among eight clocks only 60.5 s, where
  the frames between two skips span more than W + P, kills a mutant that drops only P; and the
  guard index without its tolerance lead survives all eight (TOLERANCE_TABLE);
- a Real and an Integer input replay as the gate writes them;
- a planted mutant that survives, a wrong expectation, a replay the engine refuses, a mutant whose
  run is refused, a replay-named mutant the bundle's vectors kill, and a replay-only mutant a
  clock witness kills each fail the gate.
"""

import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from tools.lint import witnesses
from tools.lint.fault_bundle import NAMESPACE
from tools.lint.tests.pinned_clock_witnesses import VALID_SPANS as CLOCK_VALID_SPANS
from tools.lint.tests.witness_tree import (
    BUNDLE,
    FOLDER,
    PERSISTENCE,
    REPLAYS,
    build,
    build_persistent,
    planted,
)
from tools.lint.witnesses import (
    Replay,
    Totals,
    check_replay_receipt,
    commission,
    run,
    run_replay,
    survey,
    write_trends,
)

ROOT = Path(__file__).resolve().parents[3]
OCE = ROOT / "target/gate/oce-tools/bin/oce"
DROPPED = "replay-dropped_frame.json"
RESTART = "replay-restart.json"
SLOWER = "clock-slower.json"
JUST_SLOWER = "clock-just_slower.json"
# Each replay witness's named mutants, with the output and the first frame that kills each. Where
# both outputs fail on one frame, the receipt's first stated output, yFault, is given.
REPLAY_KILLS = {
    DROPPED: {
        "guard_removed_from_start_high": ("yFault", 6060.0),
        "guard_removed_from_valid": ("yWindowValid", 6060.0),
        "guard_delay_removed": ("yFault", 6120.0),
        "guard_delay_one_tick_short": ("yWindowValid", 9660.0),
        "guard_delay_one_tick_long": ("yWindowValid", 9720.0),
    },
    "replay-long_gap.json": {
        "guard_removed_from_start_high": ("yFault", 9600.0),
        "guard_removed_from_valid": ("yWindowValid", 9600.0),
        "guard_delay_one_tick_short": ("yWindowValid", 13200.0),
        "guard_delay_one_tick_long": ("yWindowValid", 13260.0),
    },
    RESTART: {
        "guard_removed_from_valid": ("yWindowValid", 53600.0),
        "guard_delay_removed": ("yWindowValid", 53600.0),
        "guard_delay_one_tick_short": ("yWindowValid", 53660.0),
        "guard_delay_one_tick_long": ("yWindowValid", 53720.0),
    },
    "replay-jitter_half_tick.json": {
        "guard_removed_from_valid": ("yWindowValid", 3659.0),
        "guard_delay_removed": ("yWindowValid", 3659.0),
    },
    "replay-jitter_across_grid.json": {"guard_removed_from_valid": ("yWindowValid", 3661.0)},
    "replay-float_noise.json": {"guard_tolerance_removed": ("yWindowValid", 3599.99999999)},
}
PERSISTENT_KILLS = {
    DROPPED: {
        # With its gate's delay at 0 s the high returns on the frame after the skip, and the
        # persistence raises yFault 900 s later, where the graph's guard still withholds it.
        "guard_gate_delay_removed": ("yFault", 7020.0),
        "guard_persistence_dropped": ("yWindowValid", 9720.0),
        "guard_persistence_one_tick_short": ("yWindowValid", 10560.0),
        "guard_persistence_one_tick_long": ("yWindowValid", 10620.0),
    },
    RESTART: {
        "guard_persistence_dropped": ("yWindowValid", 53720.0),
        "guard_persistence_one_tick_short": ("yWindowValid", 54560.0),
        "guard_persistence_one_tick_long": ("yWindowValid", 54620.0),
    },
}
CLOCKS = (30, 60, 60.5, 61, 90, 100, 120, 300)
SURVIVES = ("survived",)
# The persistence tree's mutants that change only its held delay, or its gate's delay, at each
# clock, on the slower witnesses' starts to the first tick at or after 14400 s: the status, and
# the output and first tick of the failure that catches it.
PERSISTENCE_TABLE = {
    "guard_gate_delay_removed": {},
    "guard_persistence_dropped": {60.5: ("caught", "yWindowValid", 10950.5)},
    "guard_persistence_one_tick_short": {60.5: ("caught", "yWindowValid", 11797.5)},
    "guard_persistence_one_tick_long": {60.5: ("caught", "yWindowValid", 11858.0)},
}
# Where the persistence tree's graph reads yWindowValid true on those starts: from the first full
# window at 60 s and faster; at 60.5 s, where one frame in 120 skips, from the first full window to
# the first skip, and again W + Ts + P after the frame that reads it; never at a slower clock.
VALID_SPANS = {60.5: ((3630.0, 7199.5), (11858.0, 14459.5))}
# The replay tree's guard index without its lead over the lattice tolerance, at each clock on the
# same starts: it survives every one; only float noise around the grid kills it.
TOLERANCE_TABLE = {"guard_tolerance_removed": {}}


def oce(*args, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run([OCE, *map(str, args)], cwd=cwd, capture_output=True, text=True)


class Gate(unittest.TestCase):
    """A scratch tree, emitted with the pinned oce, and the gate run on it."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def emit(self, directory: Path, source: str, target: str) -> None:
        result = oce("emit", source, "--namespace", NAMESPACE, "-o", target, cwd=directory)
        self.assertEqual(result.returncode, 0, f"{source}: {result.stdout}{result.stderr}")

    def gate(self) -> tuple[Totals, list[str]]:
        found = survey(self.root)
        self.assertEqual(found.problems, [])
        out = io.StringIO()
        with redirect_stdout(out):
            return run(self.root, OCE, found.folders)

    def document(self, name: str) -> dict:
        return json.loads((self.folder / name).read_text())

    def rewrite(self, document: dict, name: str) -> None:
        (self.folder / name).write_text(json.dumps(document))

    def name(self, document: dict, *mutants: str) -> dict:
        """The witness naming `mutants` besides its own."""
        listed = [{"path": f"mutants/{m}.cxf.jsonld", "description": m} for m in mutants]
        return {**document, "mutants": [*document["mutants"], *listed]}

    def plant(self, name: str, source: str) -> None:
        """A mutant written into the witness folder and emitted there."""
        (self.folder / f"mutants/{name}.oce").write_text(source)
        self.emit(self.folder, f"mutants/{name}.oce", f"mutants/{name}.cxf.jsonld")

    # Where the graph reads yWindowValid true at a clock (at_clock); each tree sets its own.
    valid_spans: dict = {}

    def verify(self, document: dict, mutants: tuple[str, ...]) -> dict:
        """The receipt of `oce verify` of a clock document naming `mutants` instead of its own."""
        listed = [{"path": f"mutants/{m}.cxf.jsonld", "description": m} for m in mutants]
        path = self.folder / "clock-probe.json"
        path.write_text(json.dumps({**document, "mutants": listed}))
        out = self.root / "probe"
        out.mkdir(exist_ok=True)
        graph = self.root / BUNDLE / "graph.cxf.jsonld"
        result = oce("verify", path, "--subject", graph, "--out", out, cwd=self.folder)
        path.unlink()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads((out / "receipt.json").read_text())

    def at_clock(self, step: float) -> dict:
        """The slower witness's starts at another clock, to its first tick at or after 14400 s,
        with what the graph reads there: yFault false throughout, and yWindowValid true in the
        spans `valid_spans` gives and false between them."""
        document = self.document(SLOWER)
        horizon = -(-14400 // step) * step
        document["clock"] = {"step_s": step, "horizon_s": horizon}
        spans = self.valid_spans.get(step, ((3600.0, horizon),) if step <= 60 else ())
        expect, reach = [], 0.0
        for start, end in spans:
            expect.append({"from_s": reach, "to_s": start - step / 2, "equals": False})
            expect.append({"from_s": start, "to_s": end, "equals": True})
            reach = end + step / 2
        if reach <= horizon:
            expect.append({"from_s": reach, "to_s": horizon, "equals": False})
        document["scenarios"][0]["expect"] = [
            *({"output": "yWindowValid", **window} for window in expect),
            {"output": "yFault", "from_s": 0, "to_s": horizon, "equals": False},
        ]
        return document

    def at_each_clock(self, table: dict) -> None:
        """Each clock of CLOCKS, its scenario passing on the graph, scores the mutants of
        `table` as it says: the status, and the output and first tick of the failure."""
        for step in CLOCKS:
            with self.subTest(step=step):
                receipt = self.verify(self.at_clock(step), tuple(table))
                self.assertEqual(receipt["body"]["totals"]["scenarios"]["pass"], 1)
                caught = {}
                for entry in receipt["body"]["mutants"]["entries"]:
                    failure = entry.get("failure", {})
                    name = entry["path"].removeprefix("mutants/").removesuffix(".cxf.jsonld")
                    where = (failure.get("output", "").rsplit(".", 1)[-1], failure.get("t"))
                    caught[name] = (entry["status"], *where) if failure else (entry["status"],)
                self.assertEqual(
                    caught, {name: row.get(step, SURVIVES) for name, row in table.items()}
                )

    def kills(self) -> dict[str, dict]:
        """What each replay witness kills: each mutant's output and first failing frame."""
        found = survey(self.root)
        (folder,) = found.folders
        result = {}
        with tempfile.TemporaryDirectory() as scratch:
            for replay in folder.replays:
                kills = run_replay(OCE.absolute(), self.root, folder, replay, Path(scratch))
                result[replay.path.name] = {name: (out, t) for name, out, t in kills}
        return result


class ReplayWitnesses(Gate):
    valid_spans = CLOCK_VALID_SPANS

    def setUp(self):
        super().setUp()
        self.folder = build(self.root, self.emit, replays=True)

    # The fixture passes the gate.

    def test_replay_tree_passes_and_kills_every_named_mutant(self):
        totals, problems = self.gate()
        self.assertEqual(problems, [])
        self.assertEqual(
            totals,
            Totals(
                witnesses=3,
                rules=1,
                scenarios=4,
                mutants=21,
                equivalent=7,
                replays=6,
                frames=1446,
                replay_only=3,
            ),
        )

    def test_command_line_counts_both_kinds_and_writes_the_report(self):
        out = io.StringIO()
        with redirect_stdout(out):
            status = witnesses.main(["--root", str(self.root), "--oce", str(OCE)])
        self.assertEqual(status, 0, out.getvalue())
        summary = (
            "evidence witnesses: 3 clock witnesses and 6 replay witnesses of 1 rule run with"
            " pinned oce; 4 scenarios and 1446 frames passed, 21 mutants killed, 7 equivalent at"
            " the bundle's clock, 3 replay-only surviving every clock witness; 1 rule declares"
            " yWindowValid, 0 deferred\n"
        )
        self.assertTrue(out.getvalue().endswith(summary), out.getvalue())
        self.assertIn(
            f"{FOLDER}/{DROPPED}: 240 frames passed, 5 mutants killed\n"
            "  mutants/guard_removed_from_start_high.cxf.jsonld: yFault differs from t = 6060.0\n",
            out.getvalue(),
        )
        self.assertEqual((self.root / "target/gate/evidence-witnesses.txt").read_text(), summary)

    # Where each replay kills.

    def test_each_replay_kills_its_mutants_where_the_table_says(self):
        # The dropped frame kills the delay one Ts short at 9660 s: the frame at 6060 s reads the
        # skip, the flag's input is true again from 6120 s, and the short delay runs out a frame
        # before the window's. No clock in SCHEMA.md's guard-mutant table but 60.5 s kills it.
        self.assertEqual(self.kills(), REPLAY_KILLS)

    def test_tolerance_lead_at_each_clock(self):
        # Every frame of a uniform clock lies on or far from the sample grid, never within the
        # lattice tolerance of it, so the index without its lead reads what the graph reads.
        self.at_each_clock(TOLERANCE_TABLE)

    # What fails the gate.

    def test_planted_surviving_mutant_fails_the_gate(self):
        # Nominal frames with one dropped read no float noise: the guard index without its lead
        # reads what the graph reads.
        self.rewrite(self.name(self.document(DROPPED), "guard_tolerance_removed"), DROPPED)
        totals, problems = self.gate()
        self.assertEqual(
            problems,
            [
                f"{FOLDER}/{DROPPED}: mutants/guard_tolerance_removed.cxf.jsonld survived: it"
                " matches every frame (W-16)"
            ],
        )
        self.assertEqual((totals.replays, totals.frames), (5, 1206))

    def test_wrong_expectation_fails_the_gate(self):
        document = self.document(DROPPED)
        (row,) = [row for row in document["frames"] if row[0] == 9720]
        self.assertTrue(row[3])
        row[3] = False
        self.rewrite(document, DROPPED)
        _, problems = self.gate()
        self.assertEqual(
            problems,
            [
                f"{FOLDER}/{DROPPED}: yWindowValid differs at t = 9720.0 on the graph, where the"
                " witness states False (W-15)"
            ],
        )

    def test_replay_the_engine_refuses_fails_the_gate(self):
        # The status input given as a Real, its values 0 and 1: the shape rules accept it, and
        # the engine refuses to map a Real onto the graph's Boolean input.
        document = self.document(RESTART)
        document["inputs"][0]["type"] = "Real"
        for row in document["frames"]:
            row[1] = float(row[1])
        self.rewrite(document, RESTART)
        _, problems = self.gate()
        self.assertEqual(
            problems,
            [
                f"{FOLDER}/{RESTART}: oce verify --commission refused it (exit 2):"
                " value-type-mismatch (W-15)"
            ],
        )

    def test_mutant_whose_run_is_refused_is_not_a_kill(self):
        # A mutant that reads an input the witness does not list: the engine refuses the replay,
        # and a refusal kills nothing.
        source = (
            planted("guard_removed_from_valid")
            .replace(
                "in Pump_On_Off_Status : Boolean\n",
                "in Pump_On_Off_Status : Boolean\nin Pump_Alarm : Boolean\n",
            )
            .replace("guardOn.y -> guardValid.u2\n", "Pump_Alarm -> guardValid.u2\n")
        )
        self.plant("guard_valid_with_another_input", source)
        self.rewrite(self.name(self.document(RESTART), "guard_valid_with_another_input"), RESTART)
        _, problems = self.gate()
        mutant = "mutants/guard_valid_with_another_input"
        self.assertEqual(
            problems,
            [
                f"{FOLDER}/{mutant}.oce: oce verify of {BUNDLE}/vectors.json with it as the"
                " subject was refused (exit 2): input-not-supplied (W-12)",
                f"{FOLDER}/{RESTART}: {mutant}.cxf.jsonld: oce verify --commission refused it"
                " (exit 2): input-not-supplied; a refusal is not a kill (W-16)",
                *(
                    f"{FOLDER}/{name}: oce verify with the replay-only mutants was refused"
                    " (exit 2): mutant-boundary-differs (W-17)"
                    for name in ("clock-faster.json", JUST_SLOWER, SLOWER)
                ),
            ],
        )

    def test_replay_named_mutant_the_bundles_vectors_kill_fails_the_gate(self):
        # A graph whose yFault is always true, named by a replay alone: the replay kills it, and
        # so do the bundle's own vectors at its clock, so it belongs in vectors.json. Its name is
        # neither a bypass's nor a guard mutant's: W-12 runs it because a replay names it.
        trivial = planted("guard_removed_from_valid").replace(
            "cntHighGuarded.y -> yFault\n", "guardOn.y -> yFault\n"
        )
        self.plant("fault_stuck_true", trivial)
        self.rewrite(self.name(self.document(DROPPED), "fault_stuck_true"), DROPPED)
        _, problems = self.gate()
        self.assertIn(
            f"{FOLDER}/mutants/fault_stuck_true.oce: {BUNDLE}/vectors.json kills it at the"
            " bundle's own clock (scenario 'burst_spanning_exactly_window_off_grid': yFault at"
            " t = 0.0: expected False, got True); a mutant the bundle's vectors catch belongs in"
            " vectors.json (W-12)",
            problems,
        )

    def test_replay_only_mutant_a_clock_witness_kills_fails_the_gate_until_it_names_it(self):
        # The guard removed from yWindowValid under another name, named by the restart alone:
        # both slower clocks kill it, so they must name it.
        self.plant("guard_valid_constant", planted("guard_removed_from_valid"))
        self.rewrite(self.name(self.document(RESTART), "guard_valid_constant"), RESTART)
        totals, problems = self.gate()
        self.assertEqual(
            problems,
            [
                f"{FOLDER}/{name}: kills mutants/guard_valid_constant.cxf.jsonld, which only"
                f" replay witnesses name (yWindowValid at t = {t}: expected False, got True); a"
                " mutant a clock witness kills is named by it (W-17)"
                for name, t in ((JUST_SLOWER, 3660.0), (SLOWER, 3600.0))
            ],
        )
        self.assertEqual(totals.replay_only, 0)
        for name in (JUST_SLOWER, SLOWER):
            self.rewrite(self.name(self.document(name), "guard_valid_constant"), name)
        totals, problems = self.gate()
        self.assertEqual(problems, [])
        self.assertEqual((totals.mutants, totals.replay_only), (24, 3))


class PersistenceWitnesses(Gate):
    valid_spans = VALID_SPANS

    def setUp(self):
        super().setUp()
        self.folder = build_persistent(self.root, self.emit)

    def test_persistence_tree_passes_and_its_clocks_leave_the_replay_only_mutants(self):
        totals, problems = self.gate()
        self.assertEqual(problems, [])
        self.assertEqual(
            totals,
            Totals(
                witnesses=3,
                rules=1,
                scenarios=4,
                mutants=11,
                equivalent=8,
                replays=2,
                frames=481,
                replay_only=4,
            ),
        )

    def test_each_replay_kills_its_mutants_where_the_table_says(self):
        # After a skip the flag is false for W + Ts + P: the frame at 6060 s reads it, and the
        # flag returns at 10620 s; without P it returns at 9720 s, a window and a period after.
        self.assertEqual(self.kills(), PERSISTENT_KILLS)

    def test_persistence_term_at_each_clock(self):
        # Only where the frames between two skips span more than W + P, at 60.5 s here, does a
        # clock kill a mutant that changes only the persistence term; at 61 s, just above Ts,
        # neither delay runs out.
        self.at_each_clock(PERSISTENCE_TABLE)

    def test_dropped_frame_alone_kills_the_writers_persistence_mutant(self):
        # W-18's mutant named by the dropped-frame replay alone: the gate passes.
        document = self.document(RESTART)
        document["mutants"] = [
            entry for entry in document["mutants"] if "persistence_dropped" not in entry["path"]
        ]
        self.rewrite(document, RESTART)
        totals, problems = self.gate()
        self.assertEqual(problems, [])
        self.assertEqual(totals.mutants, 10)

    def test_clock_just_above_the_tick_cannot_kill_the_persistence_dropped(self):
        # Named by the 61 s witness, the mutant that drops only P survives it, and the gate fails.
        document = self.name(self.document(JUST_SLOWER), "guard_persistence_dropped")
        self.rewrite(document, JUST_SLOWER)
        _, problems = self.gate()
        self.assertEqual(
            problems,
            [
                f"{FOLDER}/{JUST_SLOWER}: mutants/guard_persistence_dropped.cxf.jsonld survived:"
                " no scenario rejects it (W-9)"
            ],
        )

    def test_committed_frame_lists_are_the_replay_trees(self):
        for name in (DROPPED, RESTART):
            persistent = json.loads((PERSISTENCE / name).read_text())["frames"]
            plain = json.loads((REPLAYS / name).read_text())["frames"]
            self.assertEqual([row[:2] for row in persistent], [row[:2] for row in plain])


class Inputs(Gate):
    """A Real and an Integer input, as the gate writes them, replay through the commissioning
    verifier: every time and value reads back as the witness holds it."""

    GRAPH = (
        "sequence probe\n"
        "derived_from none\n"
        "in x : Real\n"
        "in n : Integer\n"
        "out yFault : Boolean\n"
        "out yWindowValid : Boolean\n"
        "block hot = CDL.Reals.GreaterThreshold(t = 1.5)\n"
        "block many = CDL.Integers.GreaterThreshold(t = 2)\n"
        "block both = CDL.Logical.And\n"
        "x -> hot.u\n"
        "n -> many.u\n"
        "hot.y -> both.u1\n"
        "many.y -> both.u2\n"
        "both.y -> yFault\n"
        "many.y -> yWindowValid\n"
    )

    def test_real_and_integer_inputs_replay_as_written(self):
        (self.root / "graph.oce").write_text(self.GRAPH)
        self.emit(self.root, "graph.oce", "graph.cxf.jsonld")
        # The expected outputs are written here: yFault is x > 1.5 and n > 2, yWindowValid n > 2.
        frames = (
            (0.0, 1e-08, -(2**31), False, False),
            (1e-08, 2.5, 3, True, True),
            (0.5, -1e300, 2**31 - 1, False, True),
            (1e16, 1.5000000000000002, 7, True, True),
            (1.25e16, 1.5, 2, False, False),
        )
        replay = Replay(
            self.root / "replay-inputs.json", (("x", "Real"), ("n", "Integer")), frames, ()
        )
        scratch = self.root / "run"
        scratch.mkdir()
        write_trends(scratch, replay)
        status, receipt, report = commission(
            OCE, self.root, scratch, replay, "probe", self.root / "graph.cxf.jsonld", "graph"
        )
        self.assertEqual(status, 0, report)
        self.assertEqual(check_replay_receipt(receipt, replay), [])
        self.assertIn("1e+16,1.5000000000000002,7", (scratch / "inputs.csv").read_text())


if __name__ == "__main__":
    unittest.main()

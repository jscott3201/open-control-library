"""Engine-only gate step, outside normal discovery (the lint job has no oce).

Runs the clock-witness fixture (`witness_tree.py`: the sampled-counter writer's PMP-0004 graph,
60 s × 60, its bundle scenarios, and the three committed witnesses) through
`tools/lint/witnesses.py` with the pinned `oce`, in a scratch folder, never in the repository's
bundles. It shows what SCHEMA.md, "Witnesses", claims of a clock witness:

- the bundle's own vectors pass on the bypass and on every guard mutant, which are equivalent at
  its 60 s clock (W-12);
- the faster witness (30 s) kills the bypassed `Sampler` and alarms at the tick's resolution;
- the slower witness (300 s) reads NO_EVAL at every frame and kills two guard mutants, one through
  `yFault` and one through `yWindowValid`;
- the slower witness just above the tick (61 s) reads NO_EVAL too, and kills the mutant whose
  guard delay is removed;
- every cell of SCHEMA.md's guard-mutant table, five guard mutants at seven clocks;
- a planted mutant that survives, a mutant the bundle's vectors kill, a wrong expectation, a stale,
  non-canonical or invalid mutant, a failed emit, a mutant of another sequence or with another
  boundary, and a rule whose bypass mutant is swapped for another each fail the gate.

The replay witnesses beside them are `pinned_replay_witnesses.py`.
"""

import io
import json
import os
import stat
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from tools.lint import witnesses
from tools.lint.fault_bundle import NAMESPACE
from tools.lint.tests.witness_tree import BUNDLE, FOLDER, MUTANT_NAMES, PLANTED, WRITTEN, build
from tools.lint.witnesses import Totals, run, survey

ROOT = Path(__file__).resolve().parents[3]
OCE = ROOT / "target/gate/oce-tools/bin/oce"
FASTER = "clock-faster.json"
SLOWER = "clock-slower.json"
JUST_SLOWER = "clock-just_slower.json"
DELAY_MUTANT = ("mutants/guard_delay_removed.oce", "mutants/guard_delay_removed.cxf.jsonld")
# Two guard mutants that are measured here and shipped nowhere: the guard's delay halved, and one
# sample period short.
MEASURED = {"guard_delay_halved": "1800.0", "guard_delay_one_tick_short": "3540.0"}
SURVIVES = ("survived",)
# SCHEMA.md's guard-mutant table: each guard mutant at each clock, on the slower witnesses' starts,
# as the status, output and first tick of the failure that catches it.
GUARD_TABLE = {
    "guard_removed_from_start_high": {
        120: ("caught", "yFault", 7560.0),
        300: ("caught", "yFault", 7500.0),
    },
    "guard_removed_from_valid": {
        60.5: ("caught", "yWindowValid", 7260.0),
        61: ("caught", "yWindowValid", 3660.0),
        90: ("caught", "yWindowValid", 3600.0),
        100: ("caught", "yWindowValid", 3600.0),
        120: ("caught", "yWindowValid", 3600.0),
        300: ("caught", "yWindowValid", 3600.0),
    },
    "guard_delay_removed": {
        60.5: ("caught", "yWindowValid", 7320.5),
        61: ("caught", "yWindowValid", 3721.0),
        90: ("caught", "yWindowValid", 3690.0),
        100: ("caught", "yWindowValid", 3700.0),
    },
    "guard_delay_halved": {
        60.5: ("caught", "yWindowValid", 9135.5),
        61: ("caught", "yWindowValid", 5551.0),
    },
    "guard_delay_one_tick_short": {60.5: ("caught", "yWindowValid", 10890.0)},
}
CLOCKS = (30, 60, 60.5, 61, 90, 100, 120, 300)
# Where the graph reads yWindowValid true on those starts: from the first full window at 60 s and
# faster; at 60.5 s, where one frame in 120 skips, between the skips; never at a slower clock.
VALID_SPANS = {60.5: ((3630.0, 7199.5), (10950.5, 14459.5))}


def oce(*args, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run([OCE, *map(str, args)], cwd=cwd, capture_output=True, text=True)


class ClockWitnesses(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.folder = build(self.root, self.emit)

    def emit(self, directory: Path, source: str, target: str) -> None:
        result = oce("emit", source, "--namespace", NAMESPACE, "-o", target, cwd=directory)
        self.assertEqual(result.returncode, 0, f"{source}: {result.stdout}{result.stderr}")

    def gate(self, engine: Path = OCE) -> tuple[Totals, list[str]]:
        found = survey(self.root)
        self.assertEqual(found.problems, [])
        out = io.StringIO()
        with redirect_stdout(out):
            return run(self.root, engine, found.folders)

    def verify(self, document: dict, mutants: tuple[str, ...] = ()) -> tuple[int, dict]:
        """`oce verify` of a changed copy of a witness, for what the gate's summary hides. With
        `mutants`, the copy names those mutants instead of its own."""
        if mutants:
            document = {
                **document,
                "mutants": [
                    {"path": f"mutants/{name}.cxf.jsonld", "description": name}
                    for name in mutants
                ],
            }
        path = self.folder / "clock-probe.json"
        path.write_text(json.dumps(document))
        out = self.root / "probe"
        out.mkdir(exist_ok=True)
        result = oce(
            "verify",
            path,
            "--subject",
            self.root / BUNDLE / "graph.cxf.jsonld",
            "--out",
            out,
            cwd=self.folder,
        )
        path.unlink()
        self.assertIn(result.returncode, (0, 1), result.stdout + result.stderr)
        return result.returncode, json.loads((out / "receipt.json").read_text())

    def witness(self, name: str) -> dict:
        return json.loads((self.folder / name).read_text())

    def at_clock(self, step: float) -> dict:
        """The slower witness's starts at another clock, to its first tick at or after 14400 s,
        with what the graph reads there: yFault false throughout, and yWindowValid true in the
        spans VALID_SPANS gives and false between them."""
        document = self.witness(SLOWER)
        horizon = -(-14400 // step) * step
        document["clock"] = {"step_s": step, "horizon_s": horizon}
        spans = VALID_SPANS.get(step, ((3600.0, horizon),) if step <= 60 else ())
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

    def plant(self, name: str, source: str) -> None:
        """A mutant written into the witness folder and emitted there, named by no witness."""
        (self.folder / f"mutants/{name}.oce").write_text(source)
        self.emit(self.folder, f"mutants/{name}.oce", f"mutants/{name}.cxf.jsonld")

    def caught(self, receipt: dict) -> dict[str, tuple]:
        """Each mutant's status, and the output and tick of the failure that caught it."""
        result = {}
        for entry in receipt["body"]["mutants"]["entries"]:
            failure = entry.get("failure", {})
            where = (failure.get("output", "").rsplit(".", 1)[-1], failure.get("t"))
            name = entry["path"].removeprefix("mutants/").removesuffix(".cxf.jsonld")
            result[name] = (entry["status"], *where) if failure else (entry["status"],)
        return result

    # The fixture passes the gate.

    def test_fixture_witnesses_pass_and_kill_every_named_mutant(self):
        totals, problems = self.gate()
        self.assertEqual(problems, [])
        self.assertEqual(
            totals, Totals(witnesses=3, rules=1, scenarios=4, mutants=4, equivalent=4)
        )

    def test_command_line_runs_the_fixture_and_writes_the_report(self):
        out = io.StringIO()
        with redirect_stdout(out):
            status = witnesses.main(["--root", str(self.root), "--oce", str(OCE)])
        self.assertEqual(status, 0, out.getvalue())
        summary = (
            "evidence witnesses: 3 clock witnesses and 0 replay witnesses of 1 rule run with"
            " pinned oce; 4 scenarios and 0 frames passed, 4 mutants killed, 4 equivalent at the"
            " bundle's clock, 0 replay-only surviving every clock witness; 1 rule declares"
            " yWindowValid, 0 deferred\n"
        )
        self.assertTrue(out.getvalue().endswith(summary), out.getvalue())
        self.assertEqual((self.root / "target/gate/evidence-witnesses.txt").read_text(), summary)

    # What each witness kills, and where.

    def test_faster_clock_kills_the_bypass_where_events_fall_off_the_sample_grid(self):
        status, receipt = self.verify(self.witness(FASTER))
        self.assertEqual(status, 0)
        # The live count holds the fifth start of the exact-W burst at 7830 s, a frame before
        # the register shifts the first start out.
        self.assertEqual(
            self.caught(receipt), {"start_sampler_bypassed": ("caught", "yFault", 7830.0)}
        )
        document = self.witness(FASTER)
        document["scenarios"] = document["scenarios"][1:]
        _, receipt = self.verify(document)
        # On the fast burst it alarms at the fifth start itself, 30 s before the sample instant.
        self.assertEqual(
            self.caught(receipt), {"start_sampler_bypassed": ("caught", "yFault", 5430.0)}
        )

    def test_slower_clock_reads_no_evaluation_and_kills_both_guard_mutants(self):
        status, receipt = self.verify(self.witness(SLOWER))
        self.assertEqual(status, 0)
        scenario = receipt["body"]["scenarios"][0]
        self.assertEqual((scenario["status"], scenario["instants"]["checked"]), ("pass", 98))
        self.assertEqual(
            self.caught(receipt),
            {
                # The merged register over-counts from the fifth start; the guard withholds it.
                "guard_removed_from_start_high": ("caught", "yFault", 7500.0),
                # Without the no-skip term the flag reads valid once the first window fills.
                "guard_removed_from_valid": ("caught", "yWindowValid", 3600.0),
            },
        )

    def test_clock_just_above_the_tick_kills_the_removed_guard_delay(self):
        status, receipt = self.verify(self.witness(JUST_SLOWER))
        self.assertEqual(status, 0)
        scenario = receipt["body"]["scenarios"][0]
        self.assertEqual((scenario["status"], scenario["instants"]["checked"]), ("pass", 476))
        # One frame in 60 skips a sample instant, so the delay-less guard reads valid on the
        # first frame after a skip once the first window is full.
        self.assertEqual(
            self.caught(receipt), {"guard_delay_removed": ("caught", "yWindowValid", 3721.0)}
        )

    def test_guard_mutants_at_each_clock(self):
        old, _ = PLANTED["guard_delay_removed"]
        graph = (WRITTEN / "graph.oce").read_text()
        for name, delay in MEASURED.items():
            self.plant(name, graph.replace(old, old.replace("3600.0", delay)))
        for step in CLOCKS:
            with self.subTest(step=step):
                status, receipt = self.verify(self.at_clock(step), tuple(GUARD_TABLE))
                self.assertEqual(receipt["body"]["totals"]["scenarios"]["pass"], 1)
                self.assertEqual(
                    self.caught(receipt),
                    {name: row.get(step, SURVIVES) for name, row in GUARD_TABLE.items()},
                )

    # What fails the gate.

    def test_planted_surviving_mutant_fails_the_gate(self):
        # At 30 s frames no frame interval holds two sample instants, so a flag that ignores
        # skips reads what the strict guard reads: the faster witness cannot kill it.
        document = self.witness(FASTER)
        document["mutants"].append(self.witness(SLOWER)["mutants"][1])
        (self.folder / FASTER).write_text(json.dumps(document))
        totals, problems = self.gate()
        self.assertEqual(
            problems,
            [
                f"{FOLDER}/{FASTER}: mutants/guard_removed_from_valid.cxf.jsonld survived: no"
                " scenario rejects it (W-9)"
            ],
        )
        self.assertEqual(totals.witnesses, 2)

    def test_mutants_the_bundles_vectors_kill_fail_the_gate(self):
        # Each bypass and guard mutant replaced by a graph whose yFault is always true, its name
        # kept: every witness still kills what it names, and the bundle's own vectors kill them
        # all at its clock.
        trivial = (WRITTEN / "graph.oce").read_text()
        trivial = trivial.replace("cntHighGuarded.y -> yFault\n", "guardOn.y -> yFault\n")
        for name in MUTANT_NAMES:
            self.plant(name, trivial)
        totals, problems = self.gate()
        self.assertEqual(
            problems,
            [
                f"{FOLDER}/mutants/{name}.oce: {BUNDLE}/vectors.json kills it at the bundle's own"
                " clock (scenario 'burst_spanning_exactly_window_off_grid': yFault at t = 0.0:"
                " expected False, got True); a mutant the bundle's vectors catch belongs in"
                " vectors.json (W-12)"
                for name in sorted(MUTANT_NAMES)
            ],
        )
        self.assertEqual((totals.witnesses, totals.equivalent), (3, 0))

    def test_swapped_bypass_mutant_fails_the_gate(self):
        # The bypass mutant deleted and an easily killed mutant named instead: the witnesses
        # all pass and kill what they name, and W-10 still refuses the rule.
        for suffix in (".oce", ".cxf.jsonld"):
            (self.folder / f"mutants/start_sampler_bypassed{suffix}").unlink()
        document = self.witness(FASTER)
        document["mutants"] = self.witness(SLOWER)["mutants"][:1]
        (self.folder / FASTER).write_text(json.dumps(document))
        out = io.StringIO()
        with redirect_stdout(out):
            status = witnesses.main(["--root", str(self.root), "--oce", str(OCE)])
        self.assertEqual(status, 1)
        self.assertEqual(
            out.getvalue(),
            "evidence/PMP-0004/witnesses: no witness faster than the bundle's 60.0 s clock names"
            " every lane's bypassed Sampler (mutants/start_sampler_bypassed.cxf.jsonld)"
            " (W-10)\n",
        )

    def test_wrong_expectation_fails_the_gate(self):
        document = self.witness(FASTER)
        document["scenarios"][1]["expect"][3]["equals"] = False
        (self.folder / FASTER).write_text(json.dumps(document))
        _, problems = self.gate()
        self.assertEqual(
            problems,
            [
                f"{FOLDER}/{FASTER}: scenario 'burst_alarms_at_the_next_sample_instant' fails on"
                " the graph: yFault at t = 5460.0: expected False, got True (W-9)"
            ],
        )

    def test_stale_mutant_cxf_fails_the_gate(self):
        committed = self.folder / "mutants/guard_delay_removed.cxf.jsonld"
        committed.write_bytes(committed.read_bytes() + b" ")
        _, problems = self.gate()
        self.assertEqual(
            problems,
            [f"{FOLDER}/mutants/guard_delay_removed.cxf.jsonld: differs from oce emit (W-8)"],
        )

    def test_non_canonical_mutant_fails_the_gate(self):
        source = self.folder / "mutants/guard_delay_removed.oce"
        source.write_text(source.read_text().replace("block ", "block  ", 1))
        _, problems = self.gate()
        self.assertEqual(len(problems), 1)
        self.assertTrue(
            problems[0].startswith(f"{FOLDER}/mutants/guard_delay_removed.oce: oce fmt exited 1"),
            problems,
        )

    def test_invalid_mutant_fails_at_validate(self):
        # An undriven input: canonical text that `oce validate` refuses. `oce emit` refuses it
        # too, so the gate would still fail without the validate step, at emit instead.
        source = self.folder / "mutants/guard_delay_removed.oce"
        source.write_text(source.read_text().replace("guardNoSkip.y -> guardValid.u2\n", ""))
        self.assertEqual(oce("fmt", "--check", source.name, cwd=source.parent).returncode, 0)
        _, problems = self.gate()
        self.assertEqual(
            problems,
            [
                f"{FOLDER}/mutants/guard_delay_removed.oce: oce validate exited 1:"
                " single-assignment (W-8)"
            ],
        )

    def test_failed_emit_fails_the_gate_by_its_exit(self):
        # The pinned engine's emit refuses only what validate refused first, so an emit failure
        # is reached here through a wrapper that fails `emit` alone and passes every other call.
        wrapper = self.root / "oce-emit-fails"
        wrapper.write_text(
            "#!/bin/sh\n"
            'if [ "$1" = emit ]; then\n'
            '  printf \'{"errors": [{"code": "output-not-written"}], "findings": []}\'\n'
            "  exit 2\n"
            "fi\n"
            f'exec "{OCE.resolve()}" "$@"\n'
        )
        wrapper.chmod(wrapper.stat().st_mode | stat.S_IXUSR)
        self.assertTrue(os.access(wrapper, os.X_OK))
        _, problems = self.gate(wrapper)
        self.assertEqual(len(problems), 4)
        self.assertEqual(
            problems[0],
            f"{FOLDER}/mutants/guard_delay_removed.oce: oce emit exited 2: output-not-written"
            " (W-8)",
        )

    def test_mutant_of_another_sequence_fails_the_gate(self):
        source = self.folder / "mutants/guard_delay_removed.oce"
        source.write_text(source.read_text().replace("sequence pmp_0004\n", "sequence pmp_0005\n"))
        self.emit(self.folder, *DELAY_MUTANT)
        _, problems = self.gate()
        self.assertEqual(len(problems), 1)
        self.assertTrue(
            problems[0].startswith(
                f"{FOLDER}/mutants/guard_delay_removed.oce: not a graph of sequence pmp_0004"
            ),
            problems,
        )

    def test_mutant_with_another_boundary_is_refused_by_oce(self):
        source = self.folder / "mutants/guard_delay_removed.oce"
        text = source.read_text().replace(
            "out yWindowValid : Boolean\n", "out yWindowValid : Boolean\nout yExtra : Boolean\n"
        )
        source.write_text(text + "guardOn.y -> yExtra\n")
        result = oce("fmt", "--write", "mutants/guard_delay_removed.oce", cwd=self.folder)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.emit(self.folder, *DELAY_MUTANT)
        _, problems = self.gate()
        self.assertEqual(
            problems,
            [
                f"{FOLDER}/mutants/guard_delay_removed.oce: oce verify of {BUNDLE}/vectors.json"
                " with it as the subject was refused (exit 2): mutant-boundary-differs (W-12)",
                f"{FOLDER}/{JUST_SLOWER}: oce verify refused it (exit 2): mutant-boundary-differs"
                " (W-9)",
            ],
        )


if __name__ == "__main__":
    unittest.main()

"""Engine-only gate step, outside normal discovery (the lint job has no oce).

Runs the clock-witness fixture (`witness_tree.py`: the sampled-counter writer's PMP-0004 graph,
60 s × 60, and the two committed witnesses) through `tools/lint/witnesses.py` with the pinned
`oce`, in a scratch folder, never in the repository's bundles. It shows what SCHEMA.md,
"Witnesses", claims of a clock witness:

- the faster witness (30 s) kills the bypassed `Sampler`, which survives at the bundle's 60 s
  clock, and alarms at the tick's resolution;
- the slower witness (300 s) reads NO_EVAL at every frame and kills the two planted guard
  mutants, one through `yFault` and one through `yWindowValid`;
- a planted mutant that survives, a wrong expectation, a stale or non-canonical mutant, a mutant
  of another sequence and a mutant with another boundary each fail the gate.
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
from tools.lint.tests.witness_tree import BUNDLE, FOLDER, build
from tools.lint.witnesses import Totals, run, survey

ROOT = Path(__file__).resolve().parents[3]
OCE = ROOT / "target/gate/oce-tools/bin/oce"
FASTER = "clock-faster.json"
SLOWER = "clock-slower.json"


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

    def gate(self) -> tuple[Totals, list[str]]:
        folders, problems = survey(self.root)
        self.assertEqual(problems, [])
        out = io.StringIO()
        with redirect_stdout(out):
            return run(self.root, OCE, folders)

    def verify(self, document: dict) -> tuple[int, dict]:
        """`oce verify` of a changed copy of a witness, for what the gate's summary hides."""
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
        self.assertEqual(totals, Totals(witnesses=2, rules=1, scenarios=3, mutants=3))

    def test_command_line_runs_the_fixture_and_writes_the_report(self):
        out = io.StringIO()
        with redirect_stdout(out):
            status = witnesses.main(["--root", str(self.root), "--oce", str(OCE)])
        self.assertEqual(status, 0, out.getvalue())
        summary = (
            "evidence witnesses: 2 clock witnesses of 1 rule run with pinned oce;"
            " 3 scenarios passed, 3 mutants killed\n"
        )
        self.assertTrue(out.getvalue().endswith(summary))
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

    def test_bypass_survives_at_the_bundles_clock_which_is_why_a_witness_runs_at_another(self):
        document = self.witness(FASTER)
        document["clock"]["step_s"] = 60
        # At 60 s frames each start takes effect at the next sample instant, so the bypassed
        # register reads what the sampled one does; both bursts keep their verdicts.
        for scenario in document["scenarios"]:
            for window in scenario["expect"]:
                window["from_s"] = -(-window["from_s"] // 60) * 60
                window["to_s"] = window["to_s"] // 60 * 60
        status, receipt = self.verify(document)
        self.assertEqual(status, 0)
        self.assertEqual(receipt["body"]["totals"]["scenarios"]["pass"], 2)
        self.assertEqual(self.caught(receipt), {"start_sampler_bypassed": ("survived",)})

    def test_slower_clock_reads_no_evaluation_and_kills_both_guard_mutants(self):
        status, receipt = self.verify(self.witness(SLOWER))
        self.assertEqual(status, 0)
        scenario = receipt["body"]["scenarios"][0]
        self.assertEqual((scenario["status"], scenario["instants"]["checked"]), ("pass", 74))
        self.assertEqual(
            self.caught(receipt),
            {
                # The merged register over-counts from the fifth start; the guard withholds it.
                "high_ungated": ("caught", "yFault", 7500.0),
                # Without the no-skip term the flag reads valid once the first window fills.
                "valid_ignores_skips": ("caught", "yWindowValid", 3600.0),
            },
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
                f"{FOLDER}/{FASTER}: mutants/valid_ignores_skips.cxf.jsonld survived: no scenario"
                " rejects it (W-9)"
            ],
        )
        self.assertEqual(totals.witnesses, 1)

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
        committed = self.folder / "mutants/high_ungated.cxf.jsonld"
        committed.write_bytes(committed.read_bytes() + b" ")
        _, problems = self.gate()
        self.assertEqual(
            problems, [f"{FOLDER}/mutants/high_ungated.cxf.jsonld: differs from oce emit (W-8)"]
        )

    def test_non_canonical_mutant_fails_the_gate(self):
        source = self.folder / "mutants/high_ungated.oce"
        source.write_text(source.read_text().replace("block ", "block  ", 1))
        _, problems = self.gate()
        self.assertEqual(len(problems), 1)
        self.assertTrue(
            problems[0].startswith(f"{FOLDER}/mutants/high_ungated.oce: oce fmt exited 1"),
            problems,
        )

    def test_mutant_of_another_sequence_fails_the_gate(self):
        source = self.folder / "mutants/high_ungated.oce"
        source.write_text(source.read_text().replace("sequence pmp_0004\n", "sequence pmp_0005\n"))
        self.emit(self.folder, "mutants/high_ungated.oce", "mutants/high_ungated.cxf.jsonld")
        _, problems = self.gate()
        self.assertEqual(len(problems), 1)
        self.assertTrue(
            problems[0].startswith(
                f"{FOLDER}/mutants/high_ungated.oce: not a graph of sequence pmp_0004"
            ),
            problems,
        )

    def test_mutant_with_another_boundary_is_refused_by_oce(self):
        source = self.folder / "mutants/high_ungated.oce"
        text = source.read_text().replace(
            "out yWindowValid : Boolean\n", "out yWindowValid : Boolean\nout yExtra : Boolean\n"
        )
        source.write_text(text + "guardOn.y -> yExtra\n")
        result = oce("fmt", "--write", "mutants/high_ungated.oce", cwd=self.folder)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.emit(self.folder, "mutants/high_ungated.oce", "mutants/high_ungated.cxf.jsonld")
        _, problems = self.gate()
        self.assertEqual(
            problems,
            [
                f"{FOLDER}/{SLOWER}: oce verify refused it (exit 2): mutant-boundary-differs"
                " (W-9)"
            ],
        )


if __name__ == "__main__":
    unittest.main()

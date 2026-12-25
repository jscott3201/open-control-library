"""The Checked replay step against a stand-in for oce. `pinned_checked_replay.py` runs the real one."""

import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.lint import checked_replay

BUNDLES = ("faults/ahu/AHU-0001", "faults/vav/VAV-0001")
VECTORS = {
    "clock": {"step_s": 60, "horizon_s": 120},
    "scenarios": [{"name": name, "inputs": {"u": 1.0}} for name in ("first", "second")],
}


def trace(times: list[float], **changes) -> dict:
    """The report of a run that executed a frame at each time, with `changes` to its trace."""
    clean = {
        "execution_mode": "checked",
        "ignored_columns": [],
        "times": times,
        "status": [0] * len(times),
        "refusals": [],
    }
    return {"trace": clean | changes}


class Inputs(unittest.TestCase):
    def test_ticks_are_the_products_of_the_step(self):
        self.assertEqual(checked_replay.tick_times({"step_s": 60, "horizon_s": 120}), [0, 60, 120])
        ticks = checked_replay.tick_times({"step_s": 0.1, "horizon_s": 4.3})
        self.assertEqual((len(ticks), ticks[3], ticks[-1]), (44, 3 * 0.1, 4.3))

    def test_a_clock_without_whole_steps_is_refused(self):
        for step, horizon in ((60, 90), (0, 60), (-60, 60)):
            with self.subTest(step=step), self.assertRaises(ValueError):
                checked_replay.tick_times({"step_s": step, "horizon_s": horizon})

    def test_a_step_holds_from_the_first_tick_at_or_after_it(self):
        inputs = {
            "steady": 3,
            "on_tick": [{"t": 0, "value": False}, {"t": 60, "value": True}],
            "between": [{"t": 0, "value": 1.5}, {"t": 61, "value": 0.0}, {"t": 119, "value": -2.0}],
        }
        self.assertEqual(
            checked_replay.observations(inputs, [0.0, 60.0, 120.0]),
            "time,steady,on_tick,between\n"
            "0.0,3,false,1.5\n"
            "60.0,3,true,1.5\n"
            "120.0,3,true,-2.0\n",
        )


class Step(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for path in BUNDLES:
            self.write(path, VECTORS)
        self.register(BUNDLES)
        self.report = self.root / checked_replay.REPORT
        self.report.parent.mkdir(parents=True)
        self.report.write_text("an earlier run\n")

    def write(self, path: str, vectors: dict) -> None:
        directory = self.root / path
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "vectors.json").write_text(json.dumps(vectors))

    def register(self, paths: tuple[str, ...]) -> None:
        rows = [{"id": path[-8:], "kind": "fault", "path": path} for path in paths]
        rows.append({"id": "zone-state", "kind": "routine", "path": "routines/g36/zone-state"})
        (self.root / "registry.json").write_text(json.dumps({"bundles": rows}))

    def step(self, answer=None) -> tuple[int, list[str]]:
        """Run the step on a stand-in. `answer(report)` changes what it prints for one scenario,
        the second one of AHU-0001, and returns the exit status and the text."""

        def oce(command, **options):
            self.assertEqual(command[1], "replay")
            self.assertEqual(command[4:6], ["--mode", "checked"])
            rows = options["input"].splitlines()[1:]
            report = trace([float(row.split(",")[0]) for row in rows])
            status, text = 0, json.dumps(report)
            if answer and "AHU-0001" in str(command[2]) and rows[0] == "0.0,9.0":
                status, text = answer(report["trace"])
            return subprocess.CompletedProcess(command, status, text, "")

        marked = json.loads(json.dumps(VECTORS))
        marked["scenarios"][1]["inputs"]["u"] = 9.0
        if answer:
            self.write(BUNDLES[0], marked)
        out = io.StringIO()
        with patch.object(subprocess, "run", oce), contextlib.redirect_stdout(out):
            status = checked_replay.main(self.root)
        return status, out.getvalue().splitlines()

    def refuse(self, *lines: str, answer=None) -> None:
        status, printed = self.step(answer)
        self.assertEqual((status, printed[:-1]), (1, list(lines)))
        self.assertIn(f"FAILED, {len(lines)} finding(s) in ", printed[-1])
        self.assertFalse(self.report.exists(), "a failed run left the totals of an earlier one")

    def test_a_clean_corpus_passes_with_its_totals_on_the_last_line(self):
        totals = (
            "oce replay in Checked execution: 2 fault bundles, 4 scenarios, 12 frames, none refused"
        )
        self.assertEqual(self.step(), (0, [totals]))
        self.assertEqual(self.report.read_text(), totals + "\n")

    def test_a_refused_frame_is_named_with_its_reason(self):
        refusals = {
            "Numeric, a result that is not finite": {"cause": "engine", "tag": 9},
            "InputDomain": {"cause": "engine", "tag": 2},
            "refusal tag 11": {"cause": "engine", "tag": 11},
            "no value for r.u": {"cause": "missing-input", "path": "r.u", "slot": 0},
        }
        for reason, refusal in refusals.items():
            with self.subTest(reason=reason):
                self.refuse(
                    f"{BUNDLES[0]}: scenario second: frame 1 at 60.0 s refused ({reason}); "
                    "2 of 3 frames refused",
                    answer=lambda clean, refusal=refusal: (
                        1,
                        json.dumps(
                            trace(
                                clean["times"],
                                status=[0, 4, 4],
                                refusals=[{"frame": 1, **refusal}, {"frame": 2, **refusal}],
                            )
                        ),
                    ),
                )

    def test_a_trace_that_does_not_cover_the_vectors_fails(self):
        prefix = f"{BUNDLES[0]}: scenario second: "
        self.refuse(
            prefix + "2 frames replayed, and the vectors hold 3",
            answer=lambda clean: (0, json.dumps(trace(clean["times"][:2]))),
        )
        self.refuse(
            prefix + "0 frames replayed, and the vectors hold 3",
            answer=lambda clean: (1, json.dumps(trace([]))),
        )
        self.refuse(
            prefix + "the frames ran at other times than the ticks of the vectors",
            answer=lambda clean: (0, json.dumps(trace([0.0, 60.0, 121.0]))),
        )
        self.refuse(
            prefix
            + "frame 1 at 60.0 s refused (Run); 1 of 3 frames refused; "
            + "2 frames replayed, and the vectors hold 3",
            answer=lambda clean: (
                1,
                json.dumps(
                    trace(
                        clean["times"][:2],
                        status=[0, 4],
                        refusals=[{"frame": 1, "cause": "engine", "tag": 8}],
                    )
                ),
            ),
        )

    def test_a_crash_or_an_unexpected_report_fails(self):
        def changed(exit_status=0, **changes):
            return lambda clean: (exit_status, json.dumps(trace(clean["times"], **changes)))

        answers = {
            "exit status -11": lambda clean: (-11, ""),
            "exit status 2: refused twice": lambda clean: (2, "refused\n  twice"),
            "not a replay report: JSONDecodeError": lambda clean: (0, "trace"),
            "not a replay report: KeyError": lambda clean: (0, "{}"),
            "not a replay report: TypeError": lambda clean: (0, "[]"),
            "ran in 'reference' execution": changed(execution_mode="reference"),
            "the graph has no input": changed(ignored_columns=["u"]),
            "times, status and refusals disagree": changed(1, status=[0, 4, 0]),
            "status and refusals disagree": changed(status=[0, 0]),
            "exit status 1 with every frame executed": changed(1),
        }
        for expected, answer in answers.items():
            with self.subTest(expected):
                status, printed = self.step(answer)
                self.assertEqual((status, len(printed)), (1, 2), printed)
                self.assertIn(f"{BUNDLES[0]}: scenario second: oce replay: ", printed[0])
                self.assertIn(expected, printed[0])
                self.assertFalse(self.report.exists())

    def test_a_replay_that_does_not_end_fails(self):
        def hang(clean):
            raise subprocess.TimeoutExpired("oce", 60)

        self.refuse(
            f"{BUNDLES[0]}: scenario second: oce replay: Command 'oce' timed out after 60 seconds",
            answer=hang,
        )

    def test_a_missing_oce_fails(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(checked_replay.main(self.root), 1)
        self.assertIn("No such file or directory", out.getvalue())
        self.assertFalse(self.report.exists())

    def test_every_bundle_has_a_scenario(self):
        self.write(BUNDLES[1], {**VECTORS, "scenarios": []})
        self.refuse(f"{BUNDLES[1]}: no scenario")

    def test_vectors_that_cannot_be_read_fail(self):
        (self.root / BUNDLES[0] / "vectors.json").unlink()
        self.write(BUNDLES[1], {"scenarios": VECTORS["scenarios"]})
        self.refuse(
            f"{BUNDLES[0]}: vectors.json: FileNotFoundError(2, 'No such file or directory')",
            f"{BUNDLES[1]}: vectors.json: KeyError('clock')",
        )

    def test_a_registry_without_a_fault_fails(self):
        self.register(())
        self.refuse("registry.json: no fault bundle")


if __name__ == "__main__":
    unittest.main()

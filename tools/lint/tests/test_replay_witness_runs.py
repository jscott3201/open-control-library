"""The run side of the replay rules without an engine: W-17's judgement of a receipt, how the
calls of `oce verify` read exit statuses, on synthetic receipts, and which mutants W-12 runs. A
stub stands in for `oce`: it writes the receipt a test plans for the file it is given and exits
with the planned status, so the branches a consistent engine never takes are run too.
`pinned_replay_witnesses.py` runs the same functions with the pinned `oce`."""

import dataclasses
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from tools.lint.tests.test_replay_witnesses import commissioning, output
from tools.lint.tests.test_witnesses import REFUSAL
from tools.lint.tests.test_witnesses import receipt as passing_receipt
from tools.lint.tests.witness_tree import FOLDER, build
from tools.lint.witnesses import (
    WitnessError,
    check_replay_only,
    replay_only_findings,
    run,
    run_replay,
    survey,
)

LISTED = ("mutants/a.cxf.jsonld", "mutants/b.cxf.jsonld")
CAUGHT = {
    "code": "value-mismatch",
    "output": "urn:open-control-library:bundle:pmp_0004.yWindowValid",
    "t": 3600.0,
    "expected": False,
    "actual": True,
}
# The stub `oce`: the planned step for the file it is given (a spec's or a vector file's name),
# or the default step.
STUB = """
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
plan = json.loads(Path(os.environ["WITNESS_STUB_PLAN"]).read_text())
key = args[2] if args[:2] == ["verify", "--commission"] else args[1]
step = plan.get(key, plan["default"])
out = Path(args[args.index("--out") + 1])
if step.get("receipt") is not None:
    (out / "receipt.json").write_text(json.dumps(step["receipt"]))
sys.stdout.write(step.get("stdout", ""))
sys.exit(step["exit"])
"""


def vectors(*statuses: str, passed: bool = True, paths: tuple[str, ...] = LISTED) -> dict:
    """A vector receipt of a clock witness run with `paths` as its mutants, each scored with
    its status in turn."""
    entries = [
        {"path": path, "status": status, **({"failure": CAUGHT} if status == "caught" else {})}
        for path, status in zip(paths, statuses)
    ]
    score = {
        "status": "scored" if passed else "not_run",
        "total": len(entries),
        "caught": statuses.count("caught"),
        "survived": statuses.count("survived"),
        "entries": entries,
    }
    return passing_receipt(
        passed=passed, **{"body.status": "pass" if passed else "fail", "body.mutants": score}
    )


def float_noise(outputs: list | None = None, **body) -> dict:
    """A passing commissioning receipt of the 241 frames of `replay-float_noise.json`."""
    if outputs is None:
        outputs = [output("yFault", compared=241), output("yWindowValid", compared=241)]
    frames = {"executed": 241, "refused": 0, "substituted": 0}
    return commissioning(outputs, **{"frames": frames, **body})


class ReplayOnlyReceipt(unittest.TestCase):
    """W-17 reads each mutant's entry itself: only `survived` passes."""

    def test_every_mutant_surviving_has_no_finding(self):
        self.assertEqual(replay_only_findings(vectors("survived", "survived"), LISTED), [])

    def test_a_kill_names_the_mutant_and_where(self):
        self.assertEqual(
            replay_only_findings(vectors("survived", "caught"), LISTED),
            [
                "kills mutants/b.cxf.jsonld, which only replay witnesses name (yWindowValid at"
                " t = 3600.0: expected False, got True); a mutant a clock witness kills is named"
                " by it (W-17)"
            ],
        )

    def test_a_mutant_not_run_is_a_finding_that_says_so(self):
        for status in ("not_run", "refused", "error"):
            with self.subTest(status=status):
                findings = replay_only_findings(vectors(status, "survived"), LISTED)
                self.assertEqual(
                    findings,
                    [f"mutants/a.cxf.jsonld was {status!r}, not shown to survive it (W-17)"],
                )
                self.assertNotIn("kills", findings[0])

    def test_a_score_of_other_mutants_is_a_finding(self):
        message = "the receipt's mutants are not the 2 replay-only mutants it ran with, in their"
        for receipt in (
            vectors("survived"),
            vectors("survived", "survived", "survived", paths=(*LISTED, "mutants/c.cxf.jsonld")),
            vectors("survived", "survived", paths=tuple(reversed(LISTED))),
            vectors(),
        ):
            with self.subTest(receipt=receipt["body"]["mutants"]):
                findings = replay_only_findings(receipt, LISTED)
                self.assertEqual(findings, [f"{message} order (W-17)"])

    def test_scenarios_that_did_not_pass_show_nothing(self):
        self.assertEqual(
            replay_only_findings(vectors("survived", "survived", passed=False), LISTED),
            [
                "its scenarios did not pass on the graph (status 'fail'), so it shows nothing of"
                " the replay-only mutants (W-17)"
            ],
        )

    def test_a_receipt_passed_only_with_its_flag_and_its_status(self):
        for passed, status in ((True, "fail"), (False, "pass"), (None, "pass"), (1, "pass")):
            with self.subTest(passed=passed, status=status):
                receipt = vectors("survived", "survived")
                receipt["passed"], receipt["body"]["status"] = passed, status
                self.assertEqual(
                    replay_only_findings(receipt, LISTED),
                    [
                        f"its scenarios did not pass on the graph (status {status!r}), so it"
                        " shows nothing of the replay-only mutants (W-17)"
                    ],
                )

    def test_another_receipt_or_shape_is_one_finding(self):
        self.assertEqual(
            replay_only_findings(commissioning(), LISTED),
            ["the receipt is not an oce/receipt/v1 vector receipt (W-17)"],
        )
        broken = vectors("survived", "survived")
        del broken["body"]["mutants"]
        for receipt, missing in (
            ({}, ": no member 'schema'"),
            (broken, ": no member 'mutants'"),
            ({**vectors(), "body": []}, ""),
        ):
            self.assertEqual(
                replay_only_findings(receipt, LISTED),
                [f"the receipt does not have the oce/receipt/v1 vector shape{missing} (W-17)"],
            )


class StubRuns(unittest.TestCase):
    """The calls of `oce verify` on the replay tree, with the stub as `oce`."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "tree"
        build(self.root, replays=True)
        found = survey(self.root)
        self.assertEqual(found.problems, [])
        (self.folder,) = found.folders
        self.scratch = Path(temporary.name) / "scratch"
        self.scratch.mkdir()
        self.stub = Path(temporary.name) / "oce"
        self.stub.write_text(f"#!{sys.executable}\n{STUB}")
        self.stub.chmod(0o755)
        self.plan_file = Path(temporary.name) / "plan.json"

    def plan(self, **steps: dict) -> None:
        self.plan_file.write_text(json.dumps(steps))
        patch = mock.patch.dict(os.environ, {"WITNESS_STUB_PLAN": str(self.plan_file)})
        patch.start()
        self.addCleanup(patch.stop)

    def replay(self, name: str):
        return next(replay for replay in self.folder.replays if replay.path.name == name)

    def witness(self, name: str):
        return next(witness for witness in self.folder.witnesses if witness.path.name == name)

    def refusal(self, call) -> list[str]:
        with self.assertRaises(WitnessError) as caught:
            call()
        lines = str(caught.exception).split("\n")
        for line in lines:
            self.assertRegex(line, REFUSAL)
        return lines

    # W-17

    def replay_only(self):
        names = ["guard_tolerance_removed", "guard_delay_one_tick_short"]
        witness = self.witness("clock-slower.json")
        return check_replay_only(self.stub, self.root, self.folder, names, witness, self.scratch)

    def test_replay_only_mutants_that_survive_pass(self):
        paths = ("mutants/guard_tolerance_removed.cxf.jsonld",)
        paths += ("mutants/guard_delay_one_tick_short.cxf.jsonld",)
        self.plan(default={"exit": 0, "receipt": vectors("survived", "survived", paths=paths)})
        self.assertIsNone(self.replay_only())

    def test_replay_only_run_the_engine_refuses_is_a_finding(self):
        report = {"errors": [{"code": "mutant-boundary-differs"}]}
        self.plan(default={"exit": 2, "receipt": None, "stdout": json.dumps(report)})
        self.assertEqual(
            self.refusal(self.replay_only),
            [
                f"{FOLDER}/clock-slower.json: oce verify with the replay-only mutants was refused"
                " (exit 2): mutant-boundary-differs (W-17)"
            ],
        )

    def test_replay_only_run_whose_scenarios_fail_is_judged_by_its_receipt(self):
        # Exit 1, a scenario failed: the receipt says so, and W-17 reports it once.
        paths = ("mutants/guard_tolerance_removed.cxf.jsonld",)
        paths += ("mutants/guard_delay_one_tick_short.cxf.jsonld",)
        receipt = vectors("survived", "not_run", passed=False, paths=paths)
        self.plan(default={"exit": 1, "receipt": receipt})
        self.assertEqual(
            self.refusal(self.replay_only),
            [
                f"{FOLDER}/clock-slower.json: its scenarios did not pass on the graph (status"
                " 'fail'), so it shows nothing of the replay-only mutants (W-17)"
            ],
        )

    # W-15 and W-16

    def test_graph_run_that_exits_one_with_a_passing_receipt_is_a_finding(self):
        # An engine that exits 1 on a receipt that passed is not believed.
        replay = self.replay("replay-float_noise.json")
        receipt = float_noise()
        self.plan(default={"exit": 1, "receipt": receipt})
        self.assertEqual(
            self.refusal(
                lambda: run_replay(self.stub, self.root, self.folder, replay, self.scratch)
            ),
            [f"{FOLDER}/replay-float_noise.json: oce verify --commission exited 1 (W-15)"],
        )

    def test_mutant_run_errors_name_w16(self):
        # The graph passes; the mutant's CXF is gone by the time it runs, and that is W-16's.
        replay = self.replay("replay-float_noise.json")
        receipt = float_noise()
        self.plan(default={"exit": 0, "receipt": receipt})
        (self.folder.directory / "mutants/guard_tolerance_removed.cxf.jsonld").unlink()
        self.assertEqual(
            self.refusal(
                lambda: run_replay(self.stub, self.root, self.folder, replay, self.scratch)
            ),
            [f"{FOLDER}/mutants/guard_tolerance_removed.cxf.jsonld: not a regular file (W-16)"],
        )

    def test_mutant_run_with_no_receipt_names_w16(self):
        replay = self.replay("replay-float_noise.json")
        receipt = float_noise()
        mutant = "mutants.guard_tolerance_removed.spec.json"
        self.plan(default={"exit": 0, "receipt": receipt}, **{mutant: {"exit": 1}})
        self.assertEqual(
            self.refusal(
                lambda: run_replay(self.stub, self.root, self.folder, replay, self.scratch)
            ),
            [f"{FOLDER}/replay-float_noise.json: the receipt: not a regular file (W-16)"],
        )

    def test_failed_stated_output_is_a_kill(self):
        replay = self.replay("replay-float_noise.json")
        failed = output("yWindowValid", status="fail", first_exceedance_t=3.5, compared=241)
        failing = float_noise([output("yFault", compared=241), failed], status="fail")
        mutant = "mutants.guard_tolerance_removed.spec.json"
        self.plan(
            default={"exit": 0, "receipt": float_noise()},
            **{mutant: {"exit": 1, "receipt": failing}},
        )
        kills = run_replay(self.stub, self.root, self.folder, replay, self.scratch)
        self.assertEqual(kills, [("guard_tolerance_removed", "yWindowValid", 3.5)])


class EquivalenceSelection(unittest.TestCase):
    """W-12 runs the bundle's vectors on each bypass and guard mutant and on each mutant a replay
    witness names, whatever its name, and on no other. The calls of `oce` are stood in for, so
    only `run`'s choice is under test."""

    def test_replay_named_mutants_are_shown_equivalent_and_clock_only_ones_are_not(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            build(root, replays=True)
            (folder,) = survey(root).folders
            # A replay names `fault_stuck_true`, neither a bypass nor a guard mutant; the folder
            # also holds `clock_only`, which only a clock witness names.
            first = folder.replays[0]
            named = (*first.mutants, "mutants/fault_stuck_true.cxf.jsonld")
            folder = dataclasses.replace(
                folder,
                mutants=(*folder.mutants, "clock_only", "fault_stuck_true"),
                replays=(dataclasses.replace(first, mutants=named), *folder.replays[1:]),
            )
            shown: list[str] = []
            stand_ins = {
                "check_mutant": mock.Mock(return_value=None),
                "check_equivalent": mock.Mock(side_effect=lambda *call: shown.append(call[3])),
                "run_witness": mock.Mock(return_value=(0, 0)),
                "run_replay": mock.Mock(return_value=[]),
                "check_replay_only": mock.Mock(return_value=None),
            }
            with mock.patch.multiple("tools.lint.witnesses", **stand_ins):
                with redirect_stdout(io.StringIO()):
                    totals, problems = run(root, Path(sys.executable), [folder])
        self.assertEqual(problems, [])
        expected = [name for name in folder.mutants if name != "clock_only"]
        self.assertIn("fault_stuck_true", expected)
        self.assertEqual(shown, expected)
        self.assertEqual(totals.equivalent, len(expected))


if __name__ == "__main__":
    unittest.main()

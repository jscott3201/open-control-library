"""The witness rules W-1 to W-7 and the receipt check of W-9, without an engine (SCHEMA.md,
"Witnesses"). The engine half is `pinned_clock_witnesses.py`, a gate step."""

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from tools.lint import witnesses
from tools.lint.tests.witness_tree import BUNDLE, COMMITTED, FOLDER, build
from tools.lint.witnesses import (
    MAX_VECTOR_BYTES,
    cadence,
    check_receipt,
    first_tick_from,
    first_unstated_tick,
    last_tick_to,
    survey,
)

ROOT = Path(__file__).resolve().parents[3]
FASTER = "clock-faster.json"
SLOWER = "clock-slower.json"
BYPASS_PATH = "mutants/start_sampler_bypassed.cxf.jsonld"


class Tree(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.folder = build(self.root)

    def problems(self) -> list[str]:
        return survey(self.root)[1]

    def refused(self, *fragments: str) -> str:
        problems = self.problems()
        self.assertTrue(problems, "the tree was accepted")
        text = "\n".join(problems)
        for fragment in fragments:
            self.assertIn(fragment, text)
        return text

    def witness(self, name: str = FASTER) -> dict:
        """A fresh copy of the committed fixture witness, to change and write back."""
        return json.loads((COMMITTED / name).read_text())

    def rewrite(self, document: dict, name: str = FASTER) -> None:
        (self.folder / name).write_text(json.dumps(document))


class FixtureTree(Tree):
    def test_fixture_tree_passes_the_shape_rules(self):
        folders, problems = survey(self.root)
        self.assertEqual(problems, [])
        (folder,) = folders
        self.assertEqual(folder.bundle, "PMP-0004")
        self.assertEqual(folder.sequence, "pmp_0004")
        self.assertEqual(folder.graph, self.root / BUNDLE / "graph.cxf.jsonld")
        self.assertEqual(
            folder.mutants, ("high_ungated", "start_sampler_bypassed", "valid_ignores_skips")
        )
        steps = {witness.path.name: witness.step_s for witness in folder.witnesses}
        self.assertEqual(steps, {FASTER: 30.0, SLOWER: 300.0})
        self.assertEqual(folder.witnesses[0].mutants, (BYPASS_PATH,))

    def test_committed_fixture_witnesses_are_the_two_clocks_around_the_tick(self):
        faster, slower = self.witness(FASTER), self.witness(SLOWER)
        self.assertLess(faster["clock"]["step_s"], 60)
        self.assertGreater(slower["clock"]["step_s"], 60)
        windows = [w for s in slower["scenarios"] for w in s["expect"]]
        self.assertIn(
            {"output": "yWindowValid", "from_s": 0, "to_s": 10800, "equals": False}, windows
        )

    def test_command_line_reports_the_shape_and_exits_zero(self):
        out = io.StringIO()
        with redirect_stdout(out):
            status = witnesses.main(["--root", str(self.root)])
        self.assertEqual(status, 0)
        self.assertEqual(
            out.getvalue(),
            "evidence witnesses: 2 clock witnesses of 1 rule, shape only (W-1 to W-7)\n",
        )

    def test_repository_tree_passes(self):
        folders, problems = survey(ROOT)
        self.assertEqual(problems, [])
        self.assertEqual(
            [folder.bundle for folder in folders],
            sorted(path.parent.name for path in ROOT.glob("evidence/*/witnesses")),
        )

    def test_tree_without_evidence_has_no_witness(self):
        with tempfile.TemporaryDirectory() as empty:
            self.assertEqual(survey(Path(empty)), ([], []))


class Placement(Tree):
    """W-1: a witness folder belongs to a registered fault, at evidence/<ID>/witnesses."""

    def test_folder_for_an_unregistered_id_is_refused(self):
        (self.root / "evidence/PMP-0004").rename(self.root / "evidence/PMP-0099")
        self.refused("evidence/PMP-0099/witnesses: PMP-0099 is not a fault in registry.json (W-1)")

    def test_folder_for_a_routine_is_refused(self):
        registry = json.loads((self.root / "registry.json").read_text())
        registry["bundles"][0]["kind"] = "routine"
        (self.root / "registry.json").write_text(json.dumps(registry))
        self.refused("PMP-0004 is not a fault in registry.json (W-1)")

    def test_registry_path_must_be_the_rules_fault_folder(self):
        for path in ("../faults/pmp/PMP-0004", "faults/pmp/PMP-0003", "faults/pmp/PMP-0004/", 7):
            with self.subTest(path=path):
                registry = json.loads((self.root / "registry.json").read_text())
                registry["bundles"][0]["path"] = path
                (self.root / "registry.json").write_text(json.dumps(registry))
                self.refused(f"registry.json gives PMP-0004 the path {path!r} (W-1)")

    def test_unreadable_registry_is_a_finding(self):
        (self.root / "registry.json").write_text("{")
        self.refused("registry.json")

    def test_bundle_clock_must_be_readable(self):
        vectors = self.root / BUNDLE / "vectors.json"
        vectors.write_text(json.dumps({"schema": "oce/vectors/v1", "clock": {"step_s": "60"}}))
        self.refused("faults/pmp/PMP-0004/vectors.json: clock.step_s is not a number")
        vectors.unlink()
        self.refused("faults/pmp/PMP-0004/vectors.json: not a regular file")

    def test_bundle_graph_must_exist(self):
        (self.root / BUNDLE / "graph.cxf.jsonld").unlink()
        self.refused("faults/pmp/PMP-0004/graph.cxf.jsonld is missing (W-1)")

    def test_witness_folder_at_another_depth_is_refused(self):
        for path in ("evidence/witnesses", "evidence/PMP-0004/old/witnesses"):
            with self.subTest(path=path):
                (self.root / path).mkdir(parents=True)
                self.refused(f"{path}: a witness folder is evidence/<ID>/witnesses (W-1)")
                (self.root / path).rmdir()

    def test_clock_witness_outside_a_witness_folder_is_refused(self):
        stray = self.root / "evidence/PMP-0004/clock-30s.json"
        stray.write_text("{}")
        self.refused(
            "evidence/PMP-0004/clock-30s.json: a clock witness lies only in"
            " evidence/<ID>/witnesses/ (W-1)"
        )

    def test_supplemental_evidence_beside_the_folder_is_left_alone(self):
        (self.root / "evidence/PMP-0004/README.md").write_text("Replayed by hand.\n")
        (self.root / "evidence/PMP-0004/history-30s.json").write_text("not checked")
        (self.root / "evidence/RTU-0002").mkdir()
        (self.root / "evidence/RTU-0002/negative-row.json").write_text("{}")
        self.assertEqual(self.problems(), [])


class FolderContents(Tree):
    """W-2: the folder holds clock witnesses and a mutants folder, and nothing else."""

    def test_unknown_entries_are_refused(self):
        # No name here differs from a fixture file only in case, which a case-insensitive file
        # system would write over.
        for name in ("README.md", "receipt.json", "clock-A.json", "clock-.json", "replay-a.json"):
            with self.subTest(name=name):
                (self.folder / name).write_text("{}")
                self.refused(f"{FOLDER}/{name}: not a witness or the mutants folder (W-2)")
                (self.folder / name).unlink()

    def test_symbolic_links_are_refused(self):
        (self.folder / "clock-linked.json").symlink_to(self.folder / FASTER)
        self.refused(f"{FOLDER}/clock-linked.json: not a witness or the mutants folder (W-2)")
        (self.folder / "clock-linked.json").unlink()
        os.symlink(self.folder / "mutants/high_ungated.oce", self.folder / "mutants/linked.oce")
        self.refused(f"{FOLDER}/mutants/linked.oce: not a mutant file (W-2)")

    def test_linked_witness_folder_is_refused(self):
        real = self.root / "elsewhere"
        self.folder.rename(real)
        self.folder.symlink_to(real, target_is_directory=True)
        self.refused(f"{FOLDER}: not a folder (W-2)")

    def test_folder_without_a_witness_is_refused(self):
        for name in (FASTER, SLOWER):
            (self.folder / name).unlink()
        self.refused(f"{FOLDER}: holds no witness (W-2)")

    def test_mutant_files_are_named_as_bundle_mutants(self):
        for name in ("Bad.oce", "x.json", "1st.oce", "a-b.cxf.jsonld"):
            with self.subTest(name=name):
                (self.folder / "mutants" / name).write_text("")
                self.refused(f"{FOLDER}/mutants/{name}: not a mutant file (W-2)")
                (self.folder / "mutants" / name).unlink()


class Document(Tree):
    """W-3: one strict UTF-8 JSON object of at most 4 MiB, in oce/vectors/v1."""

    def test_witness_must_be_strict_json(self):
        cases = {
            b"\xff\xfe{}": "not UTF-8 (W-3)",
            b"{": "not JSON",
            b'{"schema": 1, "schema": 2}': "repeated key 'schema' (W-3)",
            b'{"clock": {"step_s": NaN}}': "non-finite number NaN (W-3)",
            b'{"clock": {"step_s": -Infinity}}': "non-finite number -Infinity (W-3)",
            b"[]": "not a JSON object (W-3)",
            b"[" * 100_000 + b"]" * 100_000: "(W-3)",
            b'{"n": ' + b"9" * 5000 + b"}": "not JSON",
        }
        for data, message in cases.items():
            with self.subTest(message=message, start=data[:12]):
                (self.folder / FASTER).write_bytes(data)
                self.refused(f"{FOLDER}/{FASTER}: ", message)

    def test_witness_larger_than_the_vector_bound_is_refused(self):
        self.assertEqual(MAX_VECTOR_BYTES, 4 * 1024 * 1024)
        (self.folder / FASTER).write_bytes(b" " * (MAX_VECTOR_BYTES + 1))
        self.refused(f"{FOLDER}/{FASTER}: larger than 4194304 bytes")
        (self.folder / FASTER).write_bytes(b" " * (MAX_VECTOR_BYTES - 2) + b"{}")
        self.refused(f"{FOLDER}/{FASTER}: schema is not oce/vectors/v1 (W-3)")

    def test_schema_must_be_the_vector_format(self):
        document = self.witness()
        document["schema"] = "oce/vectors/v2"
        self.rewrite(document)
        self.refused(f"{FOLDER}/{FASTER}: schema is not oce/vectors/v1 (W-3)")


class Clock(Tree):
    """W-4: another clock than the bundle's, on the format's cadence."""

    def test_witness_at_the_bundles_clock_is_refused(self):
        for step in (60, 60.0):
            with self.subTest(step=step):
                document = self.witness()
                document["clock"]["step_s"] = step
                self.rewrite(document)
                self.refused(
                    f"{FOLDER}/{FASTER}: runs at the bundle's own clock, step_s 60.0; a witness"
                    " runs at another (W-4)"
                )

    def test_clock_must_be_numbers_on_the_cadence(self):
        cases = (
            ({"step_s": True, "horizon_s": 14400}, "clock.step_s is not a number"),
            ({"step_s": 0, "horizon_s": 14400}, "clock.step_s must be positive"),
            ({"step_s": 30, "horizon_s": -30}, "clock.horizon_s not negative"),
            ({"step_s": 30, "horizon_s": 14415}, "is not a tick of clock.step_s"),
            ({"step_s": 1e-300, "horizon_s": 1e300}, "more than 16777216 ticks"),
            ({"step_s": 30, "horizon_s": 10**400}, "clock.horizon_s is not finite"),
            ({"step_s": 30}, "clock.horizon_s is not a number"),
        )
        for clock, message in cases:
            with self.subTest(clock=clock):
                document = self.witness()
                document["clock"] = clock
                self.rewrite(document)
                self.refused(message)

    def test_ticks_are_the_binary64_products_the_engine_uses(self):
        # The engine's own example: floor(4.3 / 0.1) is 42, but 43 * 0.1 == 4.3 exactly.
        self.assertEqual(cadence(0.1, 4.3), 43)
        self.assertEqual(cadence(30.0, 14400.0), 480)
        self.assertEqual(first_tick_from(0.1, 43, 4.3), 43)
        self.assertEqual(last_tick_to(0.1, 43, 4.3), 43)
        self.assertEqual(first_tick_from(30.0, 480, 15.0), 1)
        self.assertEqual(last_tick_to(30.0, 480, 15.0), 0)
        self.assertEqual(first_tick_from(30.0, 480, 1e9), 481)
        self.assertEqual(last_tick_to(30.0, 480, -1.0), -1)
        self.assertIsNone(first_unstated_tick(0.1, 43, [(0.0, 4.3)]))
        self.assertEqual(first_unstated_tick(0.1, 43, [(0.0, 4.2)]), 43)
        self.assertEqual(first_unstated_tick(30.0, 480, [(31.0, 14400.0)]), 0)
        self.assertEqual(first_unstated_tick(30.0, 480, [(0.0, 59.0), (61.0, 14400.0)]), 2)
        self.assertIsNone(first_unstated_tick(30.0, 480, [(0.0, 60.0), (60.0, 14400.0)]))
        self.assertIsNone(first_unstated_tick(30.0, 480, [(3000.0, 14400.0), (0.0, 3000.0)]))
        self.assertEqual(first_unstated_tick(30.0, 480, [(10.0, 20.0)]), 0)


class Exactness(Tree):
    """W-5: no params, no envelope, and every window exact."""

    def test_params_are_refused(self):
        document = self.witness()
        document["params"] = {"cntHigh.t": 5}
        self.rewrite(document)
        self.refused(f"{FOLDER}/{FASTER}: sets params; a witness runs the stamped graph (W-5)")
        document = self.witness()
        document["scenarios"][0]["params"] = {"cntHigh.t": 5}
        self.rewrite(document)
        self.refused(
            "scenario 'burst_spanning_exactly_window_off_grid': sets params; a witness runs the"
            " stamped graph (W-5)"
        )

    def test_envelope_is_refused(self):
        document = self.witness()
        document["envelope"] = "funnel"
        self.rewrite(document)
        self.refused("sets envelope; every window of a witness is exact (W-5)")

    def test_windows_are_exact(self):
        for change, word in (
            ({"within": {"atoly": 0.5}, "of": 0.0}, "within"),
            ({"when": ["yWindowValid"]}, "when"),
            ({"equals": None}, "no equals"),
        ):
            with self.subTest(word=word):
                document = self.witness()
                window = document["scenarios"][1]["expect"][0]
                window.update(change)
                if window["equals"] is None:
                    del window["equals"]
                self.rewrite(document)
                self.refused(
                    f"expect[0]: compares with {word}; every window of a witness is exact (W-5)"
                )

    def test_stated_outputs_are_boolean(self):
        document = self.witness()
        document["scenarios"][0]["expect"][2]["equals"] = 0
        self.rewrite(document)
        self.refused("expect[2]: yFault is Boolean (G-8)")


class EveryTick(Tree):
    """W-6: every scenario states yFault and yWindowValid at every tick."""

    def test_missing_output_is_refused(self):
        for output in ("yFault", "yWindowValid"):
            with self.subTest(output=output):
                document = self.witness()
                scenario = document["scenarios"][0]
                scenario["expect"] = [w for w in scenario["expect"] if w["output"] != output]
                self.rewrite(document)
                self.refused(
                    f"scenario 'burst_spanning_exactly_window_off_grid': does not state {output}"
                    " at t = 0.0; a witness states yFault and yWindowValid at every tick (W-6)"
                )

    def test_one_unstated_tick_is_refused(self):
        document = self.witness()
        document["scenarios"][1]["expect"][2]["to_s"] = 5400
        self.rewrite(document)
        self.refused(
            "scenario 'burst_alarms_at_the_next_sample_instant': does not state yFault at"
            " t = 5430.0"
        )

    def test_unstated_horizon_is_refused(self):
        document = self.witness(SLOWER)
        document["scenarios"][0]["expect"][0]["to_s"] = 10500
        self.rewrite(document, SLOWER)
        self.refused("does not state yWindowValid at t = 10800.0")

    def test_window_bounds_are_numbers(self):
        document = self.witness()
        document["scenarios"][0]["expect"][0]["from_s"] = "0"
        self.rewrite(document)
        self.refused("expect[0]: from_s is not a number")

    def test_other_outputs_and_diagnostics_may_be_added(self):
        document = self.witness()
        document["scenarios"][0]["expect"].append(
            {"diagnostic": {"block": "CDL.Utilities.Assert", "code": "x"}, "at_s": 0}
        )
        document["scenarios"][0]["expect"].append(
            {"output": "other", "from_s": 0, "to_s": 30, "equals": 1.5}
        )
        self.rewrite(document)
        self.assertEqual(self.problems(), [])

    def test_witness_needs_a_scenario(self):
        for scenarios in ([], None, [7]):
            with self.subTest(scenarios=scenarios):
                document = self.witness()
                document["scenarios"] = scenarios
                self.rewrite(document)
                self.refused(f"{FOLDER}/{FASTER}: ")


class Mutants(Tree):
    """W-7: each witness names mutants; listed and held mutants are the same set."""

    def test_witness_must_list_a_mutant(self):
        for mutants in ([], None):
            with self.subTest(mutants=mutants):
                document = self.witness()
                document["mutants"] = mutants
                if mutants is None:
                    del document["mutants"]
                self.rewrite(document)
                self.refused(
                    f"{FOLDER}/{FASTER}: lists no mutant; a witness names the mutants it"
                    " kills (W-7)"
                )

    def test_mutant_paths_are_the_witness_folders_mutants(self):
        for path in (
            "../mutants/start_sampler_bypassed.cxf.jsonld",
            "mutants/start_sampler_bypassed.oce",
            "mutants/Bypass.cxf.jsonld",
            "/mutants/start_sampler_bypassed.cxf.jsonld",
            BYPASS_PATH + " ",
        ):
            with self.subTest(path=path):
                document = self.witness()
                document["mutants"][0]["path"] = path
                self.rewrite(document)
                self.refused(f"invalid or repeated mutant path {path!r} (W-7)")
        document = self.witness()
        document["mutants"].append(dict(document["mutants"][0]))
        self.rewrite(document)
        self.refused(f"invalid or repeated mutant path {BYPASS_PATH!r} (W-7)")
        document["mutants"] = [{"description": "no path"}]
        self.rewrite(document)
        self.refused("mutants[0] has no path (W-7)")

    def test_each_mutant_is_described(self):
        for description in (None, "", "   ", 7):
            with self.subTest(description=description):
                document = self.witness()
                document["mutants"][0]["description"] = description
                self.rewrite(document)
                self.refused(f"{BYPASS_PATH} has no description (M-4)")

    def test_listed_mutant_must_be_held(self):
        document = self.witness()
        document["mutants"].append({"path": "mutants/absent.cxf.jsonld", "description": "x"})
        self.rewrite(document)
        self.refused(f"{FOLDER}/mutants/absent.cxf.jsonld: listed by a witness and not in mutants/")

    def test_held_mutant_must_be_listed(self):
        document = self.witness(SLOWER)
        document["mutants"] = document["mutants"][:1]
        self.rewrite(document, SLOWER)
        self.refused(f"{FOLDER}/mutants/valid_ignores_skips.cxf.jsonld: listed by no witness (W-7)")

    def test_half_a_mutant_is_refused(self):
        (self.folder / "mutants/high_ungated.cxf.jsonld").unlink()
        self.refused(f"{FOLDER}/mutants/high_ungated.cxf.jsonld: is missing (W-7)")
        (self.folder / "mutants/high_ungated.oce").unlink()
        (self.folder / "mutants/high_ungated.cxf.jsonld").write_text("{}")
        self.refused(f"{FOLDER}/mutants/high_ungated.oce: is missing (W-7)")

    def test_one_mutant_may_be_named_by_two_witnesses(self):
        document = self.witness(SLOWER)
        document["mutants"].append(self.witness()["mutants"][0])
        self.rewrite(document, SLOWER)
        self.assertEqual(self.problems(), [])


class CommandLine(Tree):
    def test_hostile_witness_is_refused_without_a_traceback(self):
        (self.folder / FASTER).write_bytes(b"[" * 200_000)
        result = subprocess.run(
            [sys.executable, "tools/lint/witnesses.py", "--root", str(self.root)],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "")
        self.assertIn(f"{FOLDER}/{FASTER}: ", result.stdout)
        self.assertNotIn("Traceback", result.stdout)

    def test_missing_oce_is_refused(self):
        out = io.StringIO()
        with redirect_stdout(out):
            status = witnesses.main(["--root", str(self.root), "--oce", str(self.root / "no-oce")])
        self.assertEqual(status, 1)
        self.assertIn("no-oce: not an executable oce", out.getvalue())


def receipt(**changes) -> dict:
    """A passing vector receipt with one scenario and two caught mutants."""
    caught = {"code": "value-mismatch", "output": "x.yFault", "t": 30.0}
    document = {
        "schema": "oce/receipt/v1",
        "kind": "vectors",
        "comparison": {"mode": "exact"},
        "passed": True,
        "body": {
            "status": "pass",
            "load_warnings_total": 0,
            "totals": {"scenarios": {"pass": 1}},
            "scenarios": [{"name": "a", "status": "pass", "failures": []}],
            "mutants": {
                "status": "scored",
                "total": 2,
                "caught": 2,
                "survived": 0,
                "entries": [
                    {"path": "mutants/a.cxf.jsonld", "status": "caught", "failure": caught},
                    {"path": "mutants/b.cxf.jsonld", "status": "caught", "failure": caught},
                ],
            },
        },
    }
    for path, value in changes.items():
        *parents, key = path.split(".")
        target = document
        for parent in parents:
            target = target[int(parent)] if isinstance(target, list) else target[parent]
        if isinstance(target, list):
            target[int(key)] = value
        else:
            target[key] = value
    return document


LISTED = ("mutants/a.cxf.jsonld", "mutants/b.cxf.jsonld")


class Receipt(unittest.TestCase):
    """W-9 and M-6 on the receipt `oce verify` writes."""

    def test_exact_pass_with_every_mutant_caught_has_no_finding(self):
        self.assertEqual(check_receipt(receipt(), LISTED), [])

    def test_failing_scenario_names_the_output_tick_and_values(self):
        failure = {
            "code": "value-mismatch",
            "output": "urn:open-control-library:bundle:pmp_0004.yFault",
            "t": 5460.0,
            "expected": False,
            "actual": True,
        }
        document = receipt(
            passed=False,
            **{
                "body.status": "fail",
                "body.scenarios.0": {"name": "a", "status": "fail", "failures": [failure]},
                "body.mutants": {"status": "not_run", "total": 2, "caught": 0, "survived": 0},
            },
        )
        self.assertEqual(
            check_receipt(document, LISTED),
            [
                "scenario 'a' fails on the graph: yFault at t = 5460.0: expected False, got True"
                " (W-9)"
            ],
        )

    def test_surviving_mutant_is_a_finding(self):
        document = receipt(
            **{
                "body.mutants.caught": 1,
                "body.mutants.survived": 1,
                "body.mutants.entries.1": {"path": "mutants/b.cxf.jsonld", "status": "survived"},
            }
        )
        self.assertEqual(
            check_receipt(document, LISTED),
            ["mutants/b.cxf.jsonld survived: no scenario rejects it (W-9)"],
        )

    def test_mutant_caught_only_by_a_refused_frame_does_not_count(self):
        refused = {"code": "frame-refused", "t": 0.0, "refusal": "input-out-of-range"}
        document = receipt(
            **{
                "body.mutants.entries.0": {
                    "path": "mutants/a.cxf.jsonld",
                    "status": "caught",
                    "failure": refused,
                }
            }
        )
        self.assertEqual(
            check_receipt(document, LISTED),
            ["mutants/a.cxf.jsonld was caught by frame-refused, not by an expectation (M-6)"],
        )

    def test_other_departures_are_findings(self):
        cases = {
            "comparison": ({"mode": "tolerance"}, "the receipt's comparison is not exact (W-5)"),
            "body.load_warnings_total": (1, "the graph loaded with 1 warning(s) (V-5)"),
            "body.mutants.status": ("not_run", "the mutants were not scored (W-9)"),
            "body.mutants.entries.1.path": (
                "mutants/c.cxf.jsonld",
                "the receipt's mutants differ from the witness's list (W-9)",
            ),
            "body.mutants.total": (3, "the mutant score does not cover every listed mutant (W-9)"),
            "kind": ("commissioning", "the receipt is not an oce/receipt/v1 vector receipt"),
            "body.status": ("no_data", "the run did not pass: status 'no_data' (W-9)"),
        }
        for path, (value, finding) in cases.items():
            with self.subTest(path=path):
                self.assertEqual(check_receipt(receipt(**{path: value}), LISTED), [finding])

    def test_malformed_receipt_is_a_finding_not_an_error(self):
        for document in ({}, {"body": []}, receipt(**{"body.mutants.entries": [None]})):
            with self.subTest(document=str(document)[:40]):
                findings = check_receipt(document, LISTED)
                self.assertTrue(findings)
                self.assertIn("receipt", findings[-1])


if __name__ == "__main__":
    unittest.main()

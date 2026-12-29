"""The clock-witness rules W-1 to W-7 and W-10, and the receipt check of W-9, without an engine
(SCHEMA.md, "Witnesses"). The engine half, W-8, W-9 and W-12, is `pinned_clock_witnesses.py`, a
gate step. The replay-witness rules are `test_replay_witnesses.py`."""

import copy
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from tools.lint import witnesses
from tools.lint.tests.witness_tree import BUNDLE, COMMITTED, FOLDER, WITNESS_FILES, build
from tools.lint.witnesses import (
    DEFERRALS,
    MAX_DEFERRAL_BYTES,
    MAX_MUTANTS,
    MAX_VECTOR_BYTES,
    WitnessError,
    cadence,
    check_document,
    check_receipt,
    first_tick_from,
    first_unstated_tick,
    last_tick_to,
    read_deferrals,
    survey,
)

ROOT = Path(__file__).resolve().parents[3]
FASTER = "clock-faster.json"
SLOWER = "clock-slower.json"
UNEVEN = "clock-just_slower.json"
BYPASS_PATH = "mutants/start_sampler_bypassed.cxf.jsonld"
CARD = BUNDLE / "card.md"
# Every refusal is one line: a file, a colon, the reason, and the rule in parentheses.
REFUSAL = re.compile(r"\A[^\s:]+: [^\n]+ \([WG]-\d+(, [WG]-\d+)*\)\Z")


class Tree(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.folder = build(self.root)

    def problems(self) -> list[str]:
        return survey(self.root).problems

    def refused(self, *fragments: str) -> str:
        problems = self.problems()
        self.assertTrue(problems, "the tree was accepted")
        for problem in problems:
            self.assertRegex(problem, REFUSAL)
        text = "\n".join(problems)
        for fragment in fragments:
            self.assertIn(fragment, text)
        return text

    def witness(self, name: str = FASTER) -> dict:
        """A fresh copy of the committed fixture witness, to change and write back."""
        return json.loads((COMMITTED / name).read_text())

    def rewrite(self, document: dict, name: str = FASTER) -> None:
        (self.folder / name).write_text(json.dumps(document))

    def drop_mutant(self, name: str) -> None:
        for suffix in (".oce", ".cxf.jsonld"):
            (self.folder / "mutants" / f"{name}{suffix}").unlink()

    def card(self, text: str) -> None:
        (self.root / CARD).write_text(text)

    def drop_window_flag(self) -> None:
        text = (self.root / CARD).read_text()
        self.card(text.replace("  - name: yWindowValid\n", "  - name: yOther\n"))

    def defer(self, *entries: dict) -> None:
        document = {"schema": "ocl/witness-deferrals/v1", "deferrals": list(entries)}
        (self.root / DEFERRALS).write_text(json.dumps(document))


class FixtureTree(Tree):
    def test_fixture_tree_passes_the_shape_rules_and_meets_the_obligation(self):
        found = survey(self.root)
        self.assertEqual(found.problems, [])
        self.assertEqual((found.owing, found.deferrals), (1, []))
        (folder,) = found.folders
        self.assertEqual(folder.bundle.id, "PMP-0004")
        self.assertEqual(
            folder.bundle.stages, ("start_one_stage_extra", "start_one_stage_short")
        )
        self.assertEqual((folder.bundle.step_s, folder.bundle.horizon_s), (60.0, 14400.0))
        self.assertEqual(folder.sequence, "pmp_0004")
        self.assertEqual(folder.graph, self.root / BUNDLE / "graph.cxf.jsonld")
        self.assertEqual(
            folder.mutants,
            (
                "guard_delay_removed",
                "guard_removed_from_start_high",
                "guard_removed_from_valid",
                "start_sampler_bypassed",
            ),
        )
        clocks = {w.path.name: (w.step_s, w.horizon_s) for w in folder.witnesses}
        self.assertEqual(
            clocks, {FASTER: (30.0, 14400.0), SLOWER: (300.0, 14400.0), UNEVEN: (61.0, 14457.0)}
        )
        no_eval = {witness.path.name: witness.no_eval for witness in folder.witnesses}
        self.assertEqual(no_eval, {FASTER: False, SLOWER: True, UNEVEN: True})

    def test_committed_fixture_witnesses_are_the_clocks_around_the_tick(self):
        faster, slower, uneven = (self.witness(name) for name in WITNESS_FILES)
        self.assertLess(faster["clock"]["step_s"], 60)
        # An integer multiple of the sample period, and a clock just above it (W-11).
        self.assertEqual(slower["clock"]["step_s"], 5 * 60)
        self.assertEqual(uneven["clock"]["step_s"], 60 + 1)
        for document in (slower, uneven):
            horizon = document["clock"]["horizon_s"]
            self.assertGreaterEqual(horizon, 14400)
            windows = [w for s in document["scenarios"] for w in s["expect"]]
            self.assertIn(
                {"output": "yWindowValid", "from_s": 0, "to_s": horizon, "equals": False}, windows
            )

    def test_command_line_reports_the_shape_and_exits_zero(self):
        out = io.StringIO()
        with redirect_stdout(out):
            status = witnesses.main(["--root", str(self.root)])
        self.assertEqual(status, 0)
        self.assertEqual(
            out.getvalue(),
            "evidence witnesses: 3 clock witnesses and 0 replay witnesses of 1 rule, shape only"
            " (W-1 to W-7, W-10, W-13, W-14, W-18, G-12); 1 rule declares yWindowValid,"
            " 0 deferred\n",
        )

    def test_repository_tree_passes(self):
        found = survey(ROOT)
        self.assertEqual(found.problems, [])
        self.assertEqual(
            [folder.bundle.id for folder in found.folders],
            sorted(path.parent.name for path in ROOT.glob("evidence/*/witnesses")),
        )

    def test_committed_deferral_list_names_only_registered_rules(self):
        document = json.loads((ROOT / DEFERRALS).read_text())
        self.assertEqual(set(document), {"schema", "deferrals"})
        registry = json.loads((ROOT / "registry.json").read_text())
        rows = {row["id"]: row for row in registry["bundles"]}
        deferrals = read_deferrals(ROOT, rows)
        self.assertEqual(len(deferrals), len(document["deferrals"]))
        for deferral in deferrals:
            self.assertEqual(rows[deferral.id]["kind"], "fault")
        # survey() refuses an entry whose rule does not declare yWindowValid, or whose
        # witnesses already meet W-10; test_repository_tree_passes runs it on this tree.

    def test_tree_without_evidence_has_no_witness(self):
        with tempfile.TemporaryDirectory() as empty:
            Path(empty, "registry.json").write_text('{"schema": "oce/registry/v1", "bundles": []}')
            found = survey(Path(empty))
            self.assertEqual((found.folders, found.problems, found.owing), ([], [], 0))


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
                self.refused(f"registry.json: PMP-0004 has the path {str(path)!r} (W-1)")

    def test_unreadable_registry_is_a_finding(self):
        (self.root / "registry.json").write_text("{")
        self.refused("registry.json: ")

    def test_bundle_clock_must_be_readable(self):
        vectors = self.root / BUNDLE / "vectors.json"
        vectors.write_text(json.dumps({"schema": "oce/vectors/v1", "clock": {"step_s": "60"}}))
        self.refused("faults/pmp/PMP-0004/vectors.json: clock.step_s is not a number (W-1)")
        vectors.unlink()
        self.refused("faults/pmp/PMP-0004/vectors.json: not a regular file (W-1)")

    def test_bundle_graph_must_exist(self):
        (self.root / BUNDLE / "graph.cxf.jsonld").unlink()
        self.refused("faults/pmp/PMP-0004/graph.cxf.jsonld: is missing (W-1)")

    def test_witness_folder_at_another_depth_is_refused(self):
        for path in ("evidence/witnesses", "evidence/PMP-0004/old/witnesses"):
            with self.subTest(path=path):
                (self.root / path).mkdir(parents=True)
                self.refused(f"{path}: a witness folder is evidence/<ID>/witnesses (W-1)")
                (self.root / path).rmdir()

    def test_witnesses_entry_that_is_not_a_folder_is_refused(self):
        for path in ("evidence/PMP-0004/witnesses", "evidence/witnesses"):
            with self.subTest(path=path):
                build_root = self.root / path
                if build_root.is_dir():
                    build_root.rename(self.root / "elsewhere")
                build_root.write_text("")
                self.refused(
                    f"{path}: not a folder; a witness folder is evidence/<ID>/witnesses (W-1)"
                )
                build_root.unlink()

    def test_linked_folders_under_evidence_are_refused(self):
        for path in ("evidence/PMP-0004", "evidence/PMP-0004/witnesses"):
            with self.subTest(path=path):
                link = self.root / path
                real = self.root / "elsewhere"
                link.rename(real)
                link.symlink_to(real, target_is_directory=True)
                self.refused(
                    f"{path}: a symbolic link to a folder under evidence/ hides what it holds"
                    " (W-1)"
                )
                link.unlink()
                real.rename(link)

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
    """W-2: the folder holds clock and replay witnesses and a mutants folder, and nothing
    else."""

    def test_unknown_entries_are_refused(self):
        # No name here differs from a fixture file only in case, which a case-insensitive file
        # system would write over.
        names = ("README.md", "receipt.json", "clock-A.json", "clock-.json", "replay-.json")
        for name in (*names, "replay-B.json", "replays-a.json", "replay-a.jsonl"):
            with self.subTest(name=name):
                (self.folder / name).write_text("{}")
                self.refused(f"{FOLDER}/{name}: not a witness or the mutants folder (W-2)")
                (self.folder / name).unlink()

    def test_symbolic_links_are_refused(self):
        (self.folder / "clock-linked.json").symlink_to(self.folder / FASTER)
        self.refused(f"{FOLDER}/clock-linked.json: not a witness or the mutants folder (W-2)")
        (self.folder / "clock-linked.json").unlink()
        os.symlink(self.folder / "mutants/guard_delay_removed.oce", self.folder / "mutants/l.oce")
        self.refused(f"{FOLDER}/mutants/l.oce: not a mutant file (W-2)")

    def test_folder_without_a_witness_is_refused(self):
        for name in WITNESS_FILES:
            (self.folder / name).unlink()
        self.refused(f"{FOLDER}: holds no clock or replay witness (W-2)")

    def test_mutant_files_are_named_as_bundle_mutants(self):
        for name in ("Bad.oce", "x.json", "1st.oce", "a-b.cxf.jsonld"):
            with self.subTest(name=name):
                (self.folder / "mutants" / name).write_text("")
                self.refused(f"{FOLDER}/mutants/{name}: not a mutant file (W-2)")
                (self.folder / "mutants" / name).unlink()

    def test_witness_names_are_at_most_64_characters(self):
        longest = f"clock-{'a' * 64}.json"
        (self.folder / longest).write_text(json.dumps(self.witness()))
        self.assertEqual(self.problems(), [])
        (self.folder / longest).unlink()
        too_long = f"clock-{'a' * 65}.json"
        (self.folder / too_long).write_text(json.dumps(self.witness()))
        self.refused(f"{FOLDER}/{too_long}: not a witness or the mutants folder (W-2)")

    def test_mutant_names_are_at_most_128_characters(self):
        for length, accepted in ((128, True), (129, False)):
            with self.subTest(length=length):
                name = "m" * length
                for suffix in (".oce", ".cxf.jsonld"):
                    (self.folder / "mutants" / f"{name}{suffix}").write_text("")
                document = self.witness(SLOWER)
                path = f"mutants/{name}.cxf.jsonld"
                document["mutants"].append({"path": path, "description": "A long name."})
                self.rewrite(document, SLOWER)
                if accepted:
                    self.assertEqual(self.problems(), [])
                else:
                    self.refused(f"{FOLDER}/mutants/{name}.cxf.jsonld: not a mutant file (W-2)")
                for suffix in (".oce", ".cxf.jsonld"):
                    (self.folder / "mutants" / f"{name}{suffix}").unlink()


class Document(Tree):
    """W-3: one strict UTF-8 JSON object of at most 4 MiB, in oce/vectors/v1."""

    def test_witness_must_be_strict_json(self):
        cases = {
            b"\xff\xfe{}": "not UTF-8 (W-3)",
            b"{": "not JSON",
            b'{"schema": 1, "schema": 2}': "repeated key 'schema' (W-3)",
            b'{"clock": {"step_s": NaN}}': "non-finite number NaN (W-3)",
            b'{"clock": {"step_s": -Infinity}}': "non-finite number -Infinity (W-3)",
            b'{"clock": {"step_s": 1e999}}': "the number 1e999 is beyond binary64's finite range",
            b'{"clock": {"step_s": -1.5e400}}': "the number -1.5e400 is beyond binary64's",
            b'{"clock": {"step_s": ' + b"9" * 400 + b"}}": "is beyond binary64's finite range",
            b"[]": "not a JSON object (W-3)",
            b"[" * 100_000 + b"]" * 100_000: "(W-3)",
            b'{"n": -' + b"9" * 5000 + b"}": "the number -9999",
        }
        for data, message in cases.items():
            with self.subTest(message=message, start=data[:12]):
                (self.folder / FASTER).write_bytes(data)
                text = self.refused(f"{FOLDER}/{FASTER}: ", message)
                # The refusal is the lint's own sentence, not the interpreter's advice.
                self.assertNotIn("int_max_str_digits", text)

    def test_repeated_key_in_a_large_object_is_found_in_one_pass(self):
        keys = ", ".join(f'"k{index}": 0' for index in range(300_000))
        data = ("{" + keys + ', "k0": 1}').encode()
        self.assertLess(len(data), MAX_VECTOR_BYTES)
        (self.folder / FASTER).write_bytes(data)
        started = time.monotonic()
        self.refused(f"{FOLDER}/{FASTER}: repeated key 'k0' (W-3)")
        # One pass takes well under a second; the earlier count per key took minutes here.
        self.assertLess(time.monotonic() - started, 20)

    def test_witness_larger_than_the_vector_bound_is_refused(self):
        self.assertEqual(MAX_VECTOR_BYTES, 4 * 1024 * 1024)
        (self.folder / FASTER).write_bytes(b" " * (MAX_VECTOR_BYTES + 1))
        self.refused(f"{FOLDER}/{FASTER}: larger than 4194304 bytes (W-3)")
        (self.folder / FASTER).write_bytes(b" " * (MAX_VECTOR_BYTES - 2) + b"{}")
        self.refused(f"{FOLDER}/{FASTER}: schema is not oce/vectors/v1 (W-3)")

    def test_schema_must_be_the_vector_format(self):
        document = self.witness()
        document["schema"] = "oce/vectors/v2"
        self.rewrite(document)
        self.refused(f"{FOLDER}/{FASTER}: schema is not oce/vectors/v1 (W-3)")


def json_paths(value: object, prefix: tuple = ()):
    """Every path into a JSON value, the root included."""
    yield prefix
    if isinstance(value, dict):
        for key, item in value.items():
            yield from json_paths(item, (*prefix, key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from json_paths(item, (*prefix, index))


# Seventeen values of every JSON type, each wrong somewhere in a witness.
ODD_VALUES = (
    None,
    True,
    False,
    0,
    -1,
    1.5,
    1e308,
    "",
    "x",
    "yFault",
    "mutants/../a.cxf.jsonld",
    [],
    [None],
    [[]],
    {},
    {"output": []},
    {"output": {"a": 1}, "equals": True, "from_s": 0, "to_s": 1},
)


class Hostility(unittest.TestCase):
    """Any value at any path of the fixture witnesses, or any key removed, is accepted or refused
    with one line naming the file and the rule; nothing else escapes."""

    def test_odd_values_at_every_path_are_refused_by_rule(self):
        cases = 0
        for name in WITNESS_FILES:
            original = json.loads((COMMITTED / name).read_text())
            what = f"{FOLDER}/{name}"
            for path in json_paths(original):
                variants = [copy.deepcopy(odd) for odd in ODD_VALUES]
                if path:
                    variants.append(KeyError)  # the key or item removed
                for odd in variants:
                    document = copy.deepcopy(original)
                    if not path:
                        document = odd
                    else:
                        target = document
                        for step in path[:-1]:
                            target = target[step]
                        if odd is KeyError:
                            del target[path[-1]]
                        else:
                            target[path[-1]] = odd
                    cases += 1
                    try:
                        check_document(document, 60.0, COMMITTED / name, what)
                    except WitnessError as error:
                        self.assertRegex(str(error), REFUSAL, f"{name} {path} {odd!r}")
                        self.assertTrue(str(error).startswith(f"{what}: "), str(error))
        self.assertGreater(cases, 2500)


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
            ({"step_s": True, "horizon_s": 14400}, "clock.step_s is not a number (W-4)"),
            ({"step_s": 0, "horizon_s": 14400}, "clock.step_s must be positive"),
            ({"step_s": 30, "horizon_s": -30}, "clock.horizon_s not negative (W-4)"),
            ({"step_s": 30, "horizon_s": 14415}, "is not a tick of clock.step_s 30.0 (W-4)"),
            ({"step_s": 1e-300, "horizon_s": 1e300}, "more than 16777216 ticks (W-4)"),
            ({"step_s": 30, "horizon_s": 10**400}, "beyond binary64's finite range (W-3)"),
            ({"step_s": 30}, "clock.horizon_s is not a number (W-4)"),
            (None, "has no clock (W-4)"),
        )
        for clock, message in cases:
            with self.subTest(clock=clock):
                document = self.witness()
                document["clock"] = clock
                self.rewrite(document)
                self.refused(f"{FOLDER}/{FASTER}: ", message)

    def test_ticks_are_the_binary64_products_the_engine_uses(self):
        # The engine's own example: floor(4.3 / 0.1) is 42, but 43 * 0.1 == 4.3 exactly.
        self.assertEqual(cadence(0.1, 4.3, "w"), 43)
        self.assertEqual(cadence(30.0, 14400.0, "w"), 480)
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
        with self.assertRaisesRegex(WitnessError, r"^w: clock.horizon_s 4.25 is not a tick"):
            cadence(0.1, 4.25, "w")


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


class EveryTick(Tree):
    """W-6: every scenario states yFault and yWindowValid, as Booleans, at every tick."""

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
        document["scenarios"][0]["expect"][0]["to_s"] = 14100
        self.rewrite(document, SLOWER)
        self.refused("does not state yWindowValid at t = 14400.0")

    def test_window_bounds_are_numbers(self):
        document = self.witness()
        document["scenarios"][0]["expect"][0]["from_s"] = "0"
        self.rewrite(document)
        self.refused("expect[0]: from_s is not a number (W-6)")

    def test_stated_outputs_are_boolean(self):
        document = self.witness()
        document["scenarios"][0]["expect"][2]["equals"] = 0
        self.rewrite(document)
        self.refused("expect[2]: yFault is Boolean (W-6)")

    def test_output_that_is_not_a_name_is_refused(self):
        for output in ([], {"a": 1}, 7, None):
            with self.subTest(output=output):
                document = self.witness()
                document["scenarios"][0]["expect"][0]["output"] = output
                self.rewrite(document)
                self.refused("expect[0]: output is not a name (W-6)")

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
                self.refused(f"{FOLDER}/{FASTER}: ", "(W-6)")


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

    def test_mutant_list_is_bounded_as_the_engine_bounds_it(self):
        document = self.witness()
        document["mutants"] = [
            {"path": f"mutants/m{index}.cxf.jsonld", "description": "One of many."}
            for index in range(MAX_MUTANTS + 1)
        ]
        with self.assertRaisesRegex(WitnessError, r"lists more than 256 mutants \(W-7\)$"):
            check_document(document, 60.0, self.folder / FASTER, "w")
        document["mutants"] = document["mutants"][:MAX_MUTANTS]
        check_document(document, 60.0, self.folder / FASTER, "w")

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
                self.refused(f"{BYPASS_PATH} has no description (W-7)")

    def test_listed_mutant_must_be_held(self):
        document = self.witness()
        document["mutants"].append({"path": "mutants/absent.cxf.jsonld", "description": "x"})
        self.rewrite(document)
        self.refused(
            f"{FOLDER}/mutants/absent.cxf.jsonld: listed by a witness and not in mutants/ (W-7)"
        )

    def test_held_mutant_must_be_listed(self):
        document = self.witness(SLOWER)
        document["mutants"] = document["mutants"][:1]
        self.rewrite(document, SLOWER)
        self.refused(f"{FOLDER}/mutants/guard_removed_from_valid.cxf.jsonld: listed by no witness")

    def test_half_a_mutant_is_refused(self):
        (self.folder / "mutants/guard_delay_removed.cxf.jsonld").unlink()
        self.refused(f"{FOLDER}/mutants/guard_delay_removed.cxf.jsonld: is missing (W-7)")
        (self.folder / "mutants/guard_delay_removed.oce").unlink()
        (self.folder / "mutants/guard_delay_removed.cxf.jsonld").write_text("{}")
        self.refused(f"{FOLDER}/mutants/guard_delay_removed.oce: is missing (W-7)")

    def test_conditional_component_in_a_witness_mutant_is_refused(self):
        # G-12, read as text in the shape pass: an `@if` guard on any line of a mutant's source;
        # a comment line is no guard.
        path = self.folder / "mutants/guard_delay_removed.oce"
        text = path.read_text()
        block = "block guardValid = CDL.Logical.And\n"
        line = text.split("\n").index(block.strip()) + 1
        path.write_text(text.replace(block, block.strip() + ' @if "enabled"\n'))
        self.assertEqual(
            self.problems(),
            [
                f"{FOLDER}/mutants/guard_delay_removed.oce: line {line} carries an @if guard, a"
                " conditional component (G-12)"
            ],
        )
        path.write_text(text.replace(block, f'# {block.strip()} @if "enabled"\n{block}'))
        self.assertEqual(self.problems(), [])

    def test_one_mutant_may_be_named_by_two_witnesses(self):
        document = self.witness(SLOWER)
        document["mutants"].append(self.witness(UNEVEN)["mutants"][0])
        self.rewrite(document, SLOWER)
        self.assertEqual(self.problems(), [])


class Obligation(Tree):
    """W-10: a rule whose card declares yWindowValid owes a faster witness that names every
    lane's bypassed Sampler and a slower one that states the NO_EVAL and names a guard mutant."""

    OWES = (
        "faults/pmp/PMP-0004/card.md: declares yWindowValid, so evidence/PMP-0004/witnesses/"
        " owes clock witnesses; it has none (W-10)"
    )
    NO_BYPASS = (
        "evidence/PMP-0004/witnesses: no witness faster than the bundle's 60.0 s clock names"
        " every lane's bypassed Sampler (mutants/start_sampler_bypassed.cxf.jsonld) (W-10)"
    )
    NO_SLOWER = (
        "evidence/PMP-0004/witnesses: no witness slower than the bundle's 60.0 s clock states"
        " yWindowValid false at every tick of a scenario and names a guard_ mutant (W-10)"
    )

    def remove_slower_witnesses(self) -> None:
        for name in (SLOWER, UNEVEN):
            for entry in self.witness(name)["mutants"]:
                self.drop_mutant(entry["path"][len("mutants/") : -len(".cxf.jsonld")])
            (self.folder / name).unlink()

    def test_rule_that_owes_witnesses_and_has_none_is_refused(self):
        (self.root / "evidence/PMP-0004/witnesses").rename(self.root / "elsewhere")
        self.assertEqual(self.problems(), [self.OWES])

    def test_rule_that_declares_no_window_flag_owes_nothing(self):
        self.drop_window_flag()
        found = survey(self.root)
        self.assertEqual((found.problems, found.owing), ([], 0))
        (self.root / "evidence/PMP-0004/witnesses").rename(self.root / "elsewhere")
        self.assertEqual(self.problems(), [])

    def test_faster_witness_must_name_the_bypassed_sampler(self):
        # The bypass mutant deleted, and the faster witness naming another mutant instead.
        self.drop_mutant("start_sampler_bypassed")
        document = self.witness()
        document["mutants"] = self.witness(SLOWER)["mutants"][1:]
        self.rewrite(document)
        self.assertEqual(self.problems(), [self.NO_BYPASS])

    def test_bypass_named_only_at_a_slower_clock_does_not_count(self):
        self.drop_mutant("guard_delay_removed")
        (self.folder / UNEVEN).unlink()
        document = self.witness(SLOWER)
        document["mutants"].append(self.witness()["mutants"][0])
        self.rewrite(document, SLOWER)
        (self.folder / FASTER).unlink()
        self.assertEqual(self.problems(), [self.NO_BYPASS])

    def list_stage_mutants(self, *names: str) -> None:
        vectors = json.loads((self.root / BUNDLE / "vectors.json").read_text())
        vectors["mutants"] = [
            {"path": f"mutants/{name}.cxf.jsonld", "description": "A register stage mutant."}
            for name in names
        ]
        (self.root / BUNDLE / "vectors.json").write_text(json.dumps(vectors))

    def test_every_lane_needs_its_bypassed_sampler(self):
        self.list_stage_mutants(
            "start_one_stage_short", "start_one_stage_extra", "stop_one_stage_extra"
        )
        self.assertEqual(
            self.problems(),
            [
                "faults/pmp/PMP-0004/vectors.json: lists no"
                " mutants/stop_one_stage_short.cxf.jsonld, a register mutant of the lane 'stop'"
                " (W-10)",
                "evidence/PMP-0004/witnesses: no witness faster than the bundle's 60.0 s clock"
                " names every lane's bypassed Sampler (mutants/start_sampler_bypassed.cxf.jsonld,"
                " mutants/stop_sampler_bypassed.cxf.jsonld) (W-10)",
            ],
        )

    def test_every_lane_needs_both_stage_mutants_in_the_vectors(self):
        # A lane is named by any of its three register mutants; each must be there.
        for listed, missing in (
            (("start_one_stage_short",), "start_one_stage_extra"),
            (("start_one_stage_extra",), "start_one_stage_short"),
        ):
            with self.subTest(missing=missing):
                self.list_stage_mutants(*listed)
                self.assertEqual(
                    self.problems(),
                    [
                        f"faults/pmp/PMP-0004/vectors.json: lists no mutants/{missing}.cxf.jsonld,"
                        " a register mutant of the lane 'start' (W-10)"
                    ],
                )
        self.list_stage_mutants()
        self.refused(
            "lists no mutants/start_one_stage_short.cxf.jsonld, a register mutant of the lane"
            " 'start' (W-10)",
            "lists no mutants/start_one_stage_extra.cxf.jsonld, a register mutant of the lane"
            " 'start' (W-10)",
        )

    def test_lane_named_only_by_its_bypass_needs_its_stage_mutants(self):
        for suffix in (".oce", ".cxf.jsonld"):
            (self.folder / f"mutants/stop_sampler_bypassed{suffix}").write_text("{}")
        document = self.witness()
        document["mutants"].append(
            {"path": "mutants/stop_sampler_bypassed.cxf.jsonld", "description": "A second lane."}
        )
        self.rewrite(document)
        self.assertEqual(
            self.problems(),
            [
                f"faults/pmp/PMP-0004/vectors.json: lists no mutants/stop_one_stage_{kind}"
                ".cxf.jsonld, a register mutant of the lane 'stop' (W-10)"
                for kind in ("short", "extra")
            ],
        )

    def test_rule_must_name_its_lanes(self):
        self.list_stage_mutants()
        self.drop_mutant("start_sampler_bypassed")
        document = self.witness()
        document["mutants"] = self.witness(SLOWER)["mutants"][1:]
        self.rewrite(document)
        self.assertEqual(
            self.problems(),
            [
                "faults/pmp/PMP-0004/vectors.json: lists no <lane>_one_stage_short or"
                " <lane>_one_stage_extra mutant, and evidence/PMP-0004/witnesses/mutants/ holds"
                " no <lane>_sampler_bypassed, so the rule names no counting lane (W-10)"
            ],
        )

    def test_slower_witness_is_required(self):
        self.remove_slower_witnesses()
        self.assertEqual(self.problems(), [self.NO_SLOWER])

    def test_slower_witness_must_state_no_evaluation_at_every_tick(self):
        for name in (SLOWER, UNEVEN):
            document = self.witness(name)
            window = document["scenarios"][0]["expect"][0]
            self.assertEqual(window["output"], "yWindowValid")
            document["scenarios"][0]["expect"][1:1] = [
                {"output": "yWindowValid", "from_s": 0, "to_s": 3600, "equals": False},
                {
                    "output": "yWindowValid",
                    "from_s": 3600,
                    "to_s": document["clock"]["horizon_s"],
                    "equals": True,
                },
            ]
            del document["scenarios"][0]["expect"][0]
            self.rewrite(document, name)
        self.assertEqual(self.problems(), [self.NO_SLOWER])

    def test_slower_witness_must_name_a_guard_mutant(self):
        # A name that only contains guard_ is not a guard mutant: the prefix is the whole match.
        for prefix in ("lane_", "not_guard_"):
            with self.subTest(prefix=prefix):
                for name in (SLOWER, UNEVEN):
                    document = self.witness(name)
                    for entry in document["mutants"]:
                        old = entry["path"][len("mutants/") : -len(".cxf.jsonld")]
                        new = old.replace("guard_", prefix)
                        for suffix in (".oce", ".cxf.jsonld"):
                            (self.folder / "mutants" / f"{old}{suffix}").rename(
                                self.folder / "mutants" / f"{new}{suffix}"
                            )
                        entry["path"] = f"mutants/{new}.cxf.jsonld"
                    self.rewrite(document, name)
                self.assertEqual(self.problems(), [self.NO_SLOWER])
                self.rebuild()

    def rebuild(self) -> None:
        for path in sorted(self.root.iterdir()):
            shutil.rmtree(path) if path.is_dir() else path.unlink()
        self.folder = build(self.root)

    def test_witness_naming_a_relied_mutant_runs_to_the_bundles_horizon(self):
        for name, horizon in ((FASTER, 3600), (SLOWER, 0), (UNEVEN, 14396)):
            with self.subTest(name=name):
                document = self.witness(name)
                document["clock"]["horizon_s"] = horizon
                for scenario in document["scenarios"]:
                    scenario["expect"] = [
                        {"output": output, "from_s": 0, "to_s": horizon, "equals": False}
                        for output in ("yFault", "yWindowValid")
                    ]
                self.rewrite(document, name)
                self.assertEqual(
                    self.problems(),
                    [
                        f"{FOLDER}/{name}: runs to {float(horizon)!r} s, short of the bundle's"
                        " horizon of 14400.0 s; a witness that names a bypass or guard_ mutant runs"
                        " at least as long as the bundle's vectors (W-10)"
                    ],
                )
                self.rewrite(self.witness(name), name)

    def test_witness_naming_no_relied_mutant_may_be_short(self):
        for suffix in (".oce", ".cxf.jsonld"):
            (self.folder / f"mutants/other_change{suffix}").write_text("{}")
        document = self.witness()
        document["clock"]["horizon_s"] = 600
        document["mutants"] = [{"path": "mutants/other_change.cxf.jsonld", "description": "x"}]
        for scenario in document["scenarios"]:
            scenario["expect"] = [
                {"output": output, "from_s": 0, "to_s": 600, "equals": False}
                for output in ("yFault", "yWindowValid")
            ]
        self.rewrite(document, "clock-short.json")
        self.assertEqual(self.problems(), [])

    def test_one_slower_witness_meets_the_slower_half(self):
        for name in (SLOWER,):
            for entry in self.witness(name)["mutants"]:
                self.drop_mutant(entry["path"][len("mutants/") : -len(".cxf.jsonld")])
            (self.folder / name).unlink()
        self.assertEqual(self.problems(), [])

    def test_card_must_be_readable(self):
        cases = (
            (None, "faults/pmp/PMP-0004/card.md: not a regular file (W-10)"),
            ("no front matter\n", "faults/pmp/PMP-0004/card.md: has no front matter (W-10)"),
            ("---\nid: [\n---\n", "faults/pmp/PMP-0004/card.md: the front matter is not YAML"),
            ("---\nid: PMP-0004\n---\n", "faults/pmp/PMP-0004/card.md: has no outputs list"),
            ("---\n- a\n---\n", "faults/pmp/PMP-0004/card.md: has no outputs list (W-10)"),
        )
        for text, message in cases:
            with self.subTest(message=message):
                if text is None:
                    (self.root / CARD).unlink()
                else:
                    self.card(text)
                self.refused(message)


class Deferrals(Tree):
    """W-10: evidence/witness-deferrals.json defers a rule's witnesses to an issue, naming the
    rules it defers."""

    def without_witnesses(self) -> None:
        (self.root / "evidence/PMP-0004/witnesses").rename(self.root / "elsewhere")

    def test_deferred_rule_passes_and_the_deferral_is_printed(self):
        self.without_witnesses()
        self.defer({"id": "PMP-0004", "issue": 268, "rules": ["W-10"]})
        out = io.StringIO()
        with redirect_stdout(out):
            status = witnesses.main(["--root", str(self.root)])
        self.assertEqual(status, 0, out.getvalue())
        self.assertEqual(
            out.getvalue(),
            "evidence witnesses: PMP-0004 deferred to #268 (W-10)\n"
            "evidence witnesses: 0 clock witnesses and 0 replay witnesses of 0 rules, shape only"
            " (W-1 to W-7, W-10, W-13, W-14, W-18, G-12); 1 rule declares yWindowValid,"
            " 1 deferred\n",
        )

    def test_deferral_is_printed_even_when_the_tree_is_refused(self):
        self.without_witnesses()
        self.defer({"id": "PMP-0004", "issue": 268, "rules": ["W-10"]})
        (self.root / "evidence/clock-x.json").write_text("{}")
        out = io.StringIO()
        with redirect_stdout(out):
            status = witnesses.main(["--root", str(self.root)])
        self.assertEqual(status, 1)
        self.assertTrue(out.getvalue().startswith("evidence witnesses: PMP-0004 deferred to #268"))

    def test_deferred_rule_with_partial_witnesses_passes(self):
        Obligation.remove_slower_witnesses(self)
        self.defer({"id": "PMP-0004", "issue": 268, "rules": ["W-10"]})
        self.assertEqual(self.problems(), [])

    def test_stale_deferral_is_refused(self):
        self.defer({"id": "PMP-0004", "issue": 268, "rules": ["W-10"]})
        self.assertEqual(
            self.problems(),
            [
                f"{DEFERRALS}: PMP-0004 is deferred for W-10, but its witnesses meet W-10;"
                " remove W-10 from the entry (W-10)"
            ],
        )

    def test_deferral_of_a_rule_that_owes_nothing_is_refused(self):
        self.drop_window_flag()
        self.defer({"id": "PMP-0004", "issue": 268, "rules": ["W-10"]})
        self.assertEqual(
            self.problems(),
            [
                f"{DEFERRALS}: PMP-0004 is deferred, but its card does not declare yWindowValid;"
                " remove the entry (W-10)"
            ],
        )

    def test_malformed_deferrals_are_refused(self):
        entry = {"id": "PMP-0004", "issue": 268, "rules": ["W-10"]}
        fields = "deferrals[0] is not an object of id, issue and rules (W-10)"
        rules = (
            'deferrals[0]: rules is not "W-10", "W-18" or both, each once and in that order, the'
            " rules a deferral can defer (W-10)"
        )
        cases = (
            ({**entry, "id": "PMP-0099"}, "PMP-0099 is not a fault in registry.json (W-10)"),
            ({**entry, "id": "pmp-0004"}, "deferrals[0]: id is not a rule id (W-10)"),
            ({**entry, "issue": 0}, "issue is not an issue number (W-10)"),
            ({**entry, "issue": True}, "issue is not an issue number (W-10)"),
            ({**entry, "issue": "#268"}, "issue is not an issue number (W-10)"),
            ({**entry, "reason": "x"}, fields),
            ({"id": "PMP-0004", "issue": 268}, fields),
            ([entry], fields),
            ({**entry, "rules": []}, rules),
            ({**entry, "rules": "W-10"}, rules),
            ({**entry, "rules": ["W-18", "W-10"]}, rules),
            ({**entry, "rules": ["W-10", "W-10"]}, rules),
            ({**entry, "rules": ["W-10", "W-11"]}, rules),
            ({**entry, "rules": ["W-9"]}, rules),
            ({**entry, "rules": [10]}, rules),
        )
        self.without_witnesses()
        for listed, message in cases:
            with self.subTest(message=message):
                self.defer(listed)
                self.refused(f"{DEFERRALS}: ", message)
        self.defer(entry, entry)
        self.refused(f"{DEFERRALS}: deferrals[1]: PMP-0004 is deferred twice (W-10)")
        registry = json.loads((self.root / "registry.json").read_text())
        registry["bundles"].append({"id": "GDL-0001", "kind": "routine", "path": "routines/g"})
        (self.root / "registry.json").write_text(json.dumps(registry))
        self.defer({"id": "GDL-0001", "issue": 268, "rules": ["W-10"]})
        self.refused(f"{DEFERRALS}: deferrals[0]: GDL-0001 is not a fault in registry.json (W-10)")
        for text in ('{"schema": "x", "deferrals": []}', '{"deferrals": []}', "[", "{}"):
            with self.subTest(text=text):
                (self.root / DEFERRALS).write_text(text)
                self.refused(f"{DEFERRALS}: ")


    def test_deferral_list_is_at_most_64_kib(self):
        self.assertEqual(MAX_DEFERRAL_BYTES, 64 * 1024)
        text = '{"schema": "ocl/witness-deferrals/v1", "deferrals": []}'
        (self.root / DEFERRALS).write_text(text + " " * (MAX_DEFERRAL_BYTES - len(text)))
        self.assertEqual(self.problems(), [])
        (self.root / DEFERRALS).write_text(text + " " * (MAX_DEFERRAL_BYTES + 1 - len(text)))
        self.assertEqual(self.problems(), [f"{DEFERRALS}: larger than 65536 bytes (W-10)"])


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
        self.assertIn("no-oce: not an executable oce (W-8, W-9, W-12, W-15)", out.getvalue())


def receipt(**changes) -> dict:
    """A passing vector receipt with one scenario and two caught mutants."""
    caught = {"code": "value-mismatch", "output": "x.yFault", "t": 30.0}
    document = {
        "schema": "oce/receipt/v1",
        "kind": "vectors",
        "content_id": "oce:canon1:0",
        "engine_version": "0.14.0",
        "spec_id": "spec:fnv1a128:0",
        "comparison": {"mode": "exact"},
        "passed": True,
        "body": {
            "status": "pass",
            "clock": {"step_s": 30, "horizon_s": 60},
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
    """W-9 on the receipt `oce verify` writes."""

    def test_exact_pass_with_every_mutant_caught_has_no_finding(self):
        self.assertEqual(check_receipt(receipt(), LISTED), [])

    def test_mutant_caught_by_a_missing_diagnostic_counts(self):
        missing = {"code": "diagnostic-missing", "t": 60.0, "block": "assert"}
        document = receipt(
            **{
                "body.mutants.entries.1": {
                    "path": "mutants/b.cxf.jsonld",
                    "status": "caught",
                    "failure": missing,
                }
            }
        )
        self.assertEqual(check_receipt(document, LISTED), [])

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
                "body.mutants": {
                    "status": "not_run",
                    "total": 2,
                    "caught": 0,
                    "survived": 0,
                    "entries": [{"path": path, "status": "not_run"} for path in LISTED],
                },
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
            ["mutants/a.cxf.jsonld was caught by frame-refused, not by an expectation (W-9)"],
        )

    def test_other_departures_are_findings(self):
        cases = {
            "comparison": ({"mode": "tolerance"}, "the receipt's comparison is not exact (W-9)"),
            "body.load_warnings_total": (1, "the graph loaded with 1 warning(s) (W-9)"),
            "body.mutants.status": ("not_run", "the mutants were not scored (W-9)"),
            "body.mutants.entries.1.path": (
                "mutants/c.cxf.jsonld",
                "the receipt's mutants differ from the witness's list (W-9)",
            ),
            "body.mutants.total": (3, "the mutant score does not cover every listed mutant (W-9)"),
            "kind": ("commissioning", "the receipt is not an oce/receipt/v1 vector receipt (W-9)"),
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
                self.assertTrue(findings[-1].endswith("(W-9)"))


if __name__ == "__main__":
    unittest.main()

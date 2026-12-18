"""The replay-witness rules W-13 and W-14, their place in W-1, W-2 and W-7, and the receipt checks
of W-15 and W-16, without an engine (SCHEMA.md, "Witnesses"). The engine half, W-15 to W-17 run
with the pinned `oce`, is `pinned_replay_witnesses.py`, a gate step."""

import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from tools.lint import witnesses
from tools.lint.tests.test_witnesses import ODD_VALUES, REFUSAL, json_paths
from tools.lint.tests.witness_tree import (
    FOLDER,
    PERSISTENCE,
    PERSISTENT_FILES,
    REPLAY_FILES,
    REPLAYS,
    WITNESS_FILES,
    build,
    build_persistent,
)
from tools.lint.witnesses import (
    MAX_FRAMES,
    MAX_INPUTS,
    Replay,
    WitnessError,
    check_replay_document,
    check_replay_receipt,
    commissioning_spec,
    kill_of,
    survey,
    write_trends,
)

DROPPED = "replay-dropped_frame.json"
RESTART = "replay-restart.json"
STATUS = "Pump_On_Off_Status"
WHAT = f"{FOLDER}/{DROPPED}"


class ReplayTree(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.folder = build(self.root, replays=True)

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

    def replay(self, name: str = DROPPED) -> dict:
        """A fresh copy of the committed replay witness, to change and write back."""
        return json.loads((REPLAYS / name).read_text())

    def rewrite(self, document: object, name: str = DROPPED) -> None:
        (self.folder / name).write_text(json.dumps(document))

    def shape(self, document: object) -> str:
        """The refusal of a changed copy of the dropped-frame witness, checked alone."""
        with self.assertRaises(WitnessError) as caught:
            check_replay_document(document, self.folder / DROPPED, WHAT)
        message = str(caught.exception)
        self.assertRegex(message, REFUSAL)
        self.assertTrue(message.startswith(f"{WHAT}: "), message)
        return message


class FixtureTrees(ReplayTree):
    def test_replay_tree_passes_the_shape_rules_with_both_kinds(self):
        found = survey(self.root)
        self.assertEqual(found.problems, [])
        (folder,) = found.folders
        self.assertEqual(len(folder.witnesses), 3)
        frames = {replay.path.name: len(replay.frames) for replay in folder.replays}
        self.assertEqual(
            frames,
            {
                "replay-dropped_frame.json": 240,
                "replay-float_noise.json": 241,
                "replay-jitter_across_grid.json": 241,
                "replay-jitter_half_tick.json": 241,
                "replay-long_gap.json": 242,
                "replay-restart.json": 241,
            },
        )
        self.assertEqual(
            folder.mutants,
            (
                "guard_delay_one_tick_long",
                "guard_delay_one_tick_short",
                "guard_delay_removed",
                "guard_removed_from_start_high",
                "guard_removed_from_valid",
                "guard_tolerance_removed",
                "start_sampler_bypassed",
            ),
        )
        restart = next(r for r in folder.replays if r.path.name == RESTART)
        self.assertEqual(restart.inputs, ((STATUS, "Boolean"),))
        self.assertEqual(restart.frames[0], (50000.0, False, False, False))
        self.assertEqual(restart.frames[-1], (64400.0, False, False, True))

    def test_command_line_counts_both_kinds(self):
        out = io.StringIO()
        with redirect_stdout(out):
            status = witnesses.main(["--root", str(self.root)])
        self.assertEqual(status, 0, out.getvalue())
        self.assertEqual(
            out.getvalue(),
            "evidence witnesses: 3 clock witnesses and 6 replay witnesses of 1 rule, shape only"
            " (W-1 to W-7, W-10, W-13, W-14, W-18, G-12); 1 rule declares yWindowValid,"
            " 0 deferred\n",
        )

    def test_persistence_tree_passes_the_shape_rules(self):
        with tempfile.TemporaryDirectory() as other:
            build_persistent(Path(other))
            found = survey(Path(other))
            self.assertEqual(found.problems, [])
            (folder,) = found.folders
            self.assertEqual(
                [replay.path.name for replay in folder.replays],
                [name for name in PERSISTENT_FILES if name.startswith("replay-")],
            )
            self.assertEqual(len(folder.mutants), 8)

    def test_committed_frame_lists_are_the_shapes_the_design_names(self):
        # Each committed list: its frame times, as the witness's description gives them.
        times = {}
        for name in REPLAY_FILES:
            times[name] = [row[0] for row in self.replay(name)["frames"]]
        grid = list(range(0, 14401, 60))
        self.assertEqual(times[DROPPED], [t for t in grid if t != 6000])
        self.assertEqual(
            times["replay-long_gap.json"], [t for t in range(0, 18001, 60) if not 6000 < t < 9600]
        )
        self.assertEqual(times[RESTART], list(range(50000, 64401, 60)))
        half = times["replay-jitter_half_tick.json"]
        self.assertEqual(half[:4], [59, 61, 179, 181])
        across = times["replay-jitter_across_grid.json"]
        self.assertEqual(across[:4], [0.0, 61.0, 119.0, 181.0])
        noise = times["replay-float_noise.json"]
        self.assertEqual(noise[:3], [0.0, 60.00000001, 119.99999999])
        for name in PERSISTENT_FILES:
            if name.startswith("replay-"):
                persistent = json.loads((PERSISTENCE / name).read_text())
                self.assertEqual([row[0] for row in persistent["frames"]], times[name])


class Placement(ReplayTree):
    """W-1 and W-2 for replay witnesses."""

    def test_replay_witness_outside_a_witness_folder_is_refused(self):
        (self.root / "evidence/PMP-0004/replay-x.json").write_text("{}")
        self.refused(
            "evidence/PMP-0004/replay-x.json: a replay witness lies only in"
            " evidence/<ID>/witnesses/ (W-1)"
        )

    def test_other_files_beside_the_folder_are_left_alone(self):
        for name in ("replay.json", "replayed.json", "replay-notes.md", "commissioned-a.json"):
            (self.root / "evidence/PMP-0004" / name).write_text("{}")
        self.assertEqual(self.problems(), [])

    def test_names_are_at_most_64_characters(self):
        longest = f"replay-{'a' * 64}.json"
        (self.folder / longest).write_text(json.dumps(self.replay()))
        self.assertEqual(self.problems(), [])
        (self.folder / longest).unlink()
        too_long = f"replay-{'a' * 65}.json"
        (self.folder / too_long).write_text(json.dumps(self.replay()))
        self.refused(f"{FOLDER}/{too_long}: not a witness or the mutants folder (W-2)")

    def test_linked_replay_witness_is_refused(self):
        (self.folder / "replay-linked.json").symlink_to(self.folder / DROPPED)
        self.refused(f"{FOLDER}/replay-linked.json: not a witness or the mutants folder (W-2)")

    def test_folder_of_replay_witnesses_alone_passes_for_a_rule_without_the_flag(self):
        # W-10 owes clock witnesses only for a rule whose card lists yWindowValid.
        for name in WITNESS_FILES:
            (self.folder / name).unlink()
        for suffix in (".oce", ".cxf.jsonld"):
            (self.folder / f"mutants/start_sampler_bypassed{suffix}").unlink()
        card = self.root / "faults/pmp/PMP-0004/card.md"
        card.write_text(card.read_text().replace("  - name: yWindowValid\n", "  - name: yX\n"))
        self.assertEqual(self.problems(), [])

    def test_mutants_listed_by_replay_witnesses_count_for_both_directions_of_w7(self):
        document = self.replay(RESTART)
        document["mutants"].append({"path": "mutants/absent.cxf.jsonld", "description": "Gone."})
        self.rewrite(document, RESTART)
        self.refused(
            f"{FOLDER}/mutants/absent.cxf.jsonld: listed by a witness and not in mutants/ (W-7)"
        )
        self.rewrite(self.replay(RESTART), RESTART)
        # The float-noise witness alone names the tolerance mutant.
        (self.folder / "replay-float_noise.json").unlink()
        self.refused(f"{FOLDER}/mutants/guard_tolerance_removed.cxf.jsonld: listed by no witness")


class Document(ReplayTree):
    """W-13: the document's shape."""

    def test_replay_witness_must_be_strict_json(self):
        cases = {
            b"\xff\xfe{}": "not UTF-8 (W-13)",
            b'{"schema": 1, "schema": 2}': "repeated key 'schema' (W-13)",
            b'{"frames": [[NaN, false, false, false]]}': "non-finite number NaN (W-13)",
            b'{"frames": [[1e999, false, false, false]]}': "beyond binary64's finite range",
            b"[" * 100_000 + b"]" * 100_000: "(W-13)",
            b"[]": "not a JSON object (W-13)",
        }
        for data, message in cases.items():
            with self.subTest(message=message):
                (self.folder / DROPPED).write_bytes(data)
                self.refused(f"{FOLDER}/{DROPPED}: ", message)

    def test_replay_witness_larger_than_the_bound_is_refused(self):
        (self.folder / DROPPED).write_bytes(b" " * (witnesses.MAX_VECTOR_BYTES + 1))
        self.refused(f"{FOLDER}/{DROPPED}: larger than 4194304 bytes (W-13)")

    def test_keys_are_exactly_those_of_the_format(self):
        document = self.replay()
        document["schema"] = "ocl/replay-witness/v2"
        self.assertIn("schema is not ocl/replay-witness/v1 (W-13)", self.shape(document))
        for key in ("description", "inputs", "columns", "mutants", "frames"):
            document = self.replay()
            del document[key]
            self.assertIn(f"has no {key} (W-13)", self.shape(document))
        for key in ("params", "clock", "envelope", "scenarios"):
            document = self.replay()
            document[key] = {}
            self.assertIn(f"holds '{key}'; a replay witness holds only", self.shape(document))

    def test_description_is_a_sentence(self):
        for value in ("", "  ", None, ["a"]):
            document = self.replay()
            document["description"] = value
            self.assertIn("has no description (W-13)", self.shape(document))

    def test_inputs_are_distinct_connector_names_with_a_type(self):
        cases = (
            ([], "lists no input (W-13)"),
            ({}, "lists no input (W-13)"),
            ([{"name": STATUS}], "inputs[0] is not an object of name and type (W-13)"),
            ([{"name": STATUS, "type": "Boolean", "unit": "1"}], "is not an object of name"),
            ([{"name": "1st", "type": "Boolean"}], "invalid or repeated input name '1st'"),
            ([{"name": "a b", "type": "Boolean"}], "invalid or repeated input name 'a b'"),
            ([{"name": "t", "type": "Real"}], "invalid or repeated input name 't'"),
            ([{"name": "yFault", "type": "Boolean"}], "invalid or repeated input name 'yFault'"),
            ([{"name": "a" * 129, "type": "Real"}], "invalid or repeated input name"),
            ([{"name": STATUS, "type": "boolean"}], "is not Boolean, Integer or Real (W-13)"),
            ([{"name": STATUS, "type": ["Boolean"]}], "is not Boolean, Integer or Real (W-13)"),
            ([{"name": 7, "type": "Real"}], "invalid or repeated input name '7'"),
        )
        for inputs, message in cases:
            with self.subTest(inputs=str(inputs)[:40]):
                document = self.replay()
                document["inputs"] = inputs
                self.assertIn(message, self.shape(document))
        document = self.replay()
        document["inputs"] = [{"name": STATUS, "type": "Boolean"}] * 2
        message = self.shape(document)
        self.assertIn(f"inputs[1]: invalid or repeated input name '{STATUS}'", message)
        document["inputs"] = [{"name": f"u{i}", "type": "Real"} for i in range(MAX_INPUTS + 1)]
        self.assertIn("lists more than 256 inputs (W-13)", self.shape(document))

    def test_columns_name_t_the_inputs_and_both_outputs_in_order(self):
        for columns in (
            ["t", STATUS, "yWindowValid", "yFault"],
            ["time", STATUS, "yFault", "yWindowValid"],
            ["t", STATUS, "yFault"],
            ["t", STATUS, "yFault", "yWindowValid", "yOther"],
            "t",
        ):
            with self.subTest(columns=columns):
                document = self.replay()
                document["columns"] = columns
                self.assertIn(
                    "columns is not t, the inputs in their order, yFault and yWindowValid (W-13)",
                    self.shape(document),
                )

    def test_mutant_list_follows_w7(self):
        document = self.replay()
        document["mutants"] = []
        message = self.shape(document)
        self.assertIn("lists no mutant; a witness names the mutants it kills (W-7)", message)
        document["mutants"] = [{"path": "mutants/../graph.cxf.jsonld", "description": "x"}]
        self.assertIn("invalid or repeated mutant path", self.shape(document))


class Frames(ReplayTree):
    """W-14: a row per frame, its time strictly after the last, its values of their types."""

    def with_frames(self, rows: list, inputs: list | None = None) -> dict:
        document = self.replay()
        if inputs is not None:
            document["inputs"] = inputs
            document["columns"] = ["t", *(i["name"] for i in inputs), "yFault", "yWindowValid"]
        document["frames"] = rows
        return document

    def test_frame_lists_hold_two_frames_at_least_and_a_bound_at_most(self):
        for rows in ([], [[0, False, False, False]], {}, None):
            with self.subTest(rows=rows):
                message = self.shape(self.with_frames(rows))
                self.assertIn("lists fewer than two frames (W-14)", message)
        rows = [[t, False, False, False] for t in range(MAX_FRAMES + 1)]
        self.assertIn("lists more than 65536 frames (W-14)", self.shape(self.with_frames(rows)))
        rows = [[t, False, False, False] for t in range(MAX_FRAMES)]
        replay = check_replay_document(self.with_frames(rows), Path(DROPPED), WHAT)
        self.assertEqual(len(replay.frames), MAX_FRAMES)

    def test_each_row_holds_one_value_per_column(self):
        for row in ([0, False, False], [0, False, False, False, False], {"t": 0}, "0"):
            with self.subTest(row=row):
                message = self.shape(self.with_frames([[0, False, False, False], row]))
                self.assertIn(
                    "frames[1] is not a row of 4 values: t, each input, yFault and yWindowValid"
                    " (W-14)",
                    message,
                )

    def test_times_are_finite_numbers_strictly_increasing_as_binary64(self):
        cases = (
            ([[0, False, False, False], [0, False, False, False]], "t = 0.0 does not follow 0.0"),
            ([[60, False, False, False], [0, False, False, False]], "t = 0.0 does not follow"),
            ([[-0.0, False, False, False], [0.0, False, False, False]], "does not follow -0.0"),
            # Two spellings of one binary64.
            ([[0.1, False, False, False], [0.10000000000000001, False, False, False]], "follow"),
            ([[0, False, False, False], [True, False, False, False]], "frames[1]: t is not a"),
            ([["0", False, False, False], [1, False, False, False]], "frames[0]: t is not a"),
            ([[None, False, False, False], [1, False, False, False]], "t is not a number (W-14)"),
            ([[0, False, False, False], [10**400, False, False, False]], "t is not finite"),
        )
        for rows, message in cases:
            with self.subTest(message=message):
                self.assertIn(message, self.shape(self.with_frames(rows)))
        rows = [[t, False, False, False] for t in (-7200, -0.5, 1e300)]
        replay = check_replay_document(self.with_frames(rows), Path(DROPPED), WHAT)
        self.assertEqual([frame[0] for frame in replay.frames], [-7200.0, -0.5, 1e300])

    def test_frames_on_the_bundles_own_clock_are_refused(self):
        # Every tick k · 60 s from 0, none dropped, is a run the bundle's vectors can state as a
        # scenario, as a clock witness at the bundle's step is (W-4). Any other list is a
        # replay's to show.
        def rows(times):
            return [[t, False, False, False] for t in times]

        for times in ([0, 60], [0.0, 60.0, 120.0], range(0, 14401, 60)):
            with self.subTest(times=times):
                self.rewrite(self.with_frames(rows(times)))
                text = self.refused()
                self.assertEqual(
                    text,
                    f"{WHAT}: its frames are the ticks of the bundle's 60.0 s clock from 0, none"
                    " dropped, a run the bundle's vectors.json can state as a scenario (W-14)",
                )
        for times in ([60, 120], [0, 120], [0, 60, 121], [0, 30, 60], [50000, 50060], [-60, 0]):
            with self.subTest(times=times):
                self.rewrite(self.with_frames(rows(times)))
                self.assertEqual(self.problems(), [])
        # Checked alone, with no bundle, the shape rules do not know the bundle's clock.
        replay = check_replay_document(self.with_frames(rows([0, 60])), Path(DROPPED), WHAT)
        self.assertEqual(len(replay.frames), 2)

    def test_both_outputs_are_booleans_at_every_frame(self):
        for value in (0, 1, None, "false", [False]):
            for column in (2, 3):
                with self.subTest(value=value, column=column):
                    rows = [[0, False, False, False], [60, False, False, False]]
                    rows[1][column] = value
                    output = ("yFault", "yWindowValid")[column - 2]
                    self.assertIn(
                        f"frames[1]: {output} is not a Boolean; a replay witness states yFault and"
                        " yWindowValid at every frame (W-14)",
                        self.shape(self.with_frames(rows)),
                    )

    def test_input_values_are_of_their_types(self):
        inputs = [
            {"name": "on", "type": "Boolean"},
            {"name": "count", "type": "Integer"},
            {"name": "temp", "type": "Real"},
        ]
        good = [[0, True, -(2**31), -1e300, False, False], [1, False, 2**31 - 1, 7, True, True]]
        replay = check_replay_document(self.with_frames(good, inputs), Path(DROPPED), WHAT)
        self.assertEqual(
            replay.frames,
            (
                (0.0, True, -(2**31), -1e300, False, False),
                (1.0, False, 2**31 - 1, 7.0, True, True),
            ),
        )
        cases = (
            (1, 0, "frames[1]: on is not a Boolean (W-14)"),
            (1, None, "frames[1]: on is not a Boolean (W-14)"),
            (2, 2**31, "count is not an Integer within 32 bits (W-14)"),
            (2, -(2**31) - 1, "count is not an Integer within 32 bits (W-14)"),
            (2, 1.0, "count is not an Integer within 32 bits (W-14)"),
            (2, True, "count is not an Integer within 32 bits (W-14)"),
            (3, "20", "frames[1]: temp is not a number (W-14)"),
            (3, False, "frames[1]: temp is not a number (W-14)"),
            (3, 10**400, "frames[1]: temp is not finite (W-14)"),
        )
        for column, value, message in cases:
            with self.subTest(column=column, value=value):
                rows = copy.deepcopy(good)
                rows[1][column] = value
                self.assertIn(message, self.shape(self.with_frames(rows, inputs)))


class Hostility(unittest.TestCase):
    """Any value at any path of a replay witness, or any key or item removed, is accepted or
    refused with one line naming the file and the rule; nothing else escapes."""

    def test_odd_values_at_every_path_are_refused_by_rule(self):
        cases = 0
        for folder, name in ((REPLAYS, DROPPED), (PERSISTENCE, RESTART)):
            original = json.loads((folder / name).read_text())
            # Three frames carry every shape a frame can take; the other rows repeat them.
            original["frames"] = original["frames"][:3]
            what = f"{FOLDER}/{name}"
            for path in json_paths(original):
                variants = [copy.deepcopy(odd) for odd in ODD_VALUES]
                if path:
                    variants.append(KeyError)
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
                        check_replay_document(document, folder / name, what)
                    except WitnessError as error:
                        self.assertRegex(str(error), REFUSAL, f"{name} {path} {odd!r}")
                        self.assertTrue(str(error).startswith(f"{what}: "), str(error))
        self.assertGreater(cases, 1000)


def small_replay(*frames: tuple, inputs: tuple = (("u", "Boolean"),)) -> Replay:
    return Replay(Path("replay-small.json"), inputs, frames, ("mutants/a.cxf.jsonld",))


SMALL = small_replay(
    (0.0, False, False, False), (60.0, True, True, False), (120.0, False, False, True)
)


def output(name: str, **changes) -> dict:
    record = {
        "output": f"urn:open-control-library:bundle:pmp_0004.{name}",
        "type": "boolean",
        "status": "pass",
        "compared": 3,
        "masked": 0,
        "uncovered": 0,
    }
    return {**record, **changes}


def commissioning(outputs: list | None = None, **body) -> dict:
    """A passing commissioning receipt of the three-frame replay SMALL."""
    document = {
        "schema": "oce/receipt/v1",
        "kind": "commissioning",
        "passed": True,
        "body": {
            "status": "pass",
            "time": {"base": "recorded", "window": {"start": 0.0, "stop": 120.0}},
            "load_warnings_total": 0,
            "warnings_total": 0,
            "frames": {"executed": 3, "refused": 0, "substituted": 0},
            "outputs": [output("yFault"), output("yWindowValid")] if outputs is None else outputs,
        },
    }
    document["body"].update(body)
    return document


class GraphReceipt(unittest.TestCase):
    """W-15 on the receipt `oce verify --commission` writes for the graph's run."""

    def test_passing_receipt_has_no_finding(self):
        self.assertEqual(check_replay_receipt(commissioning(), SMALL), [])
        # An output the witness does not state is the engine's to report, not compared here.
        extra = [output("yFault"), output("yWindowValid"), output("yOther", status="no_data")]
        self.assertEqual(check_replay_receipt(commissioning(extra), SMALL), [])

    def test_each_shortfall_is_a_finding(self):
        cases = (
            (dict(time={"base": "grid"}), "on the time base 'grid', not at their recorded times"),
            (dict(load_warnings_total=1), "the replay has 1 load warning(s) (W-15)"),
            (dict(warnings_total=2), "the replay has 2 run warning(s) (W-15)"),
            (
                dict(frames={"executed": 2, "refused": 1, "substituted": 0}),
                "the replay executed 2 of 3 frames, refused 1 and substituted 0 (W-15)",
            ),
            (
                dict(frames={"executed": 3, "refused": 0, "substituted": 1}),
                "refused 0 and substituted 1 (W-15)",
            ),
        )
        for change, message in cases:
            with self.subTest(message=message):
                findings = check_replay_receipt(commissioning(**change), SMALL)
                self.assertIn(message, "\n".join(findings))

    def test_each_stated_output_passes_as_a_boolean_at_every_frame(self):
        cases = (
            ([output("yFault")], "yWindowValid was not compared (W-15)"),
            (
                [output("yFault", status="fail", first_exceedance_t=60.0), output("yWindowValid")],
                "yFault differs at t = 60.0 on the graph, where the witness states True (W-15)",
            ),
            (
                [output("yFault"), output("yWindowValid", status="fail", first_exceedance_t=7.0)],
                "yWindowValid differs at t = 7.0 on the graph, where the witness has no frame",
            ),
            (
                [output("yFault", type="real"), output("yWindowValid")],
                "yFault is 'real' with status 'pass', not a Boolean that passed (W-15)",
            ),
            (
                [output("yFault"), output("yWindowValid", status="no_data")],
                "yWindowValid is 'boolean' with status 'no_data'",
            ),
            (
                [output("yFault", compared=2), output("yWindowValid")],
                "yFault was compared at 2 of 3 frames, with 0 masked and 0 uncovered (W-15)",
            ),
            (
                [output("yFault"), output("yWindowValid", masked=1)],
                "with 1 masked and 0 uncovered",
            ),
            (
                [output("yFault", uncovered=1), output("yWindowValid")],
                "with 0 masked and 1 uncovered",
            ),
        )
        for outputs, message in cases:
            with self.subTest(message=message):
                findings = check_replay_receipt(commissioning(outputs), SMALL)
                self.assertIn(message, "\n".join(findings))

    def test_a_run_that_did_not_pass_is_a_finding(self):
        document = commissioning()
        document["passed"] = False
        self.assertEqual(
            check_replay_receipt(document, SMALL), ["the run did not pass: status 'pass' (W-15)"]
        )

    def test_another_receipt_or_shape_is_one_finding(self):
        vectors = commissioning()
        vectors["kind"] = "vectors"
        self.assertEqual(
            check_replay_receipt(vectors, SMALL),
            ["the receipt is not an oce/receipt/v1 commissioning receipt (W-15)"],
        )
        for broken in ({}, {"schema": "oce/receipt/v1", "kind": "commissioning", "body": []}):
            self.assertEqual(
                check_replay_receipt(broken, SMALL),
                ["the receipt does not have the oce/receipt/v1 commissioning shape (W-15)"],
            )


class MutantReceipt(unittest.TestCase):
    """W-16 on the receipt of a mutant's run: a kill is a stated output that fails a frame."""

    def test_the_first_failing_stated_output_is_the_kill(self):
        failed = [
            output("yFault", status="fail", first_exceedance_t=120.0),
            output("yWindowValid", status="fail", first_exceedance_t=60.0),
        ]
        kill = kill_of(commissioning(failed, status="fail"), SMALL)
        self.assertEqual(kill, ("yWindowValid", 60.0))
        one = [output("yFault", status="fail", first_exceedance_t=0.0), output("yWindowValid")]
        self.assertEqual(kill_of(commissioning(one, status="fail"), SMALL), ("yFault", 0.0))

    def test_no_failure_a_refused_frame_or_another_shape_is_no_kill(self):
        failed = [output("yFault", status="fail", first_exceedance_t=0.0), output("yWindowValid")]
        cases = (
            (commissioning(), "no stated output failed; a kill is a mismatch at a frame"),
            (
                commissioning([output("yFault", status="no_data"), output("yWindowValid")]),
                "no stated output failed",
            ),
            (
                commissioning(failed, frames={"executed": 3, "refused": 1, "substituted": 0}),
                "refused 1 and substituted 0; a kill is a mismatch at a frame the engine ran",
            ),
            (
                commissioning([output("yOther", status="fail", first_exceedance_t=0.0)]),
                "no stated output failed",
            ),
            ({"schema": "oce/receipt/v1"}, "does not have the oce/receipt/v1 commissioning shape"),
            ({**commissioning(failed), "kind": "vectors"}, "is not an oce/receipt/v1 commission"),
        )
        for receipt, message in cases:
            with self.subTest(message=message):
                with self.assertRaises(WitnessError) as caught:
                    kill_of(receipt, SMALL)
                self.assertIn(message, str(caught.exception))


class Trends(unittest.TestCase):
    """What the gate writes for `oce verify --commission`: the frames and stated outputs as they
    are committed, and nothing it computed."""

    def test_trend_files_hold_the_frames_as_written(self):
        replay = small_replay(
            (0.0, True, -(2**31), 1e-08, False, False),
            (59.99999999, False, 7, -0.5, True, True),
            (1e300, False, 2**31 - 1, 20.0, False, True),
            inputs=(("on", "Boolean"), ("count", "Integer"), ("temp", "Real")),
        )
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            write_trends(directory, replay)
            self.assertEqual(
                (directory / "inputs.csv").read_text(),
                "t,on,count,temp\n"
                "0.0,true,-2147483648,1e-08\n"
                "59.99999999,false,7,-0.5\n"
                "1e+300,false,2147483647,20.0\n",
            )
            self.assertEqual(
                (directory / "expected.csv").read_text(),
                "t,yFault,yWindowValid\n"
                "0.0,false,false\n"
                "59.99999999,true,true\n"
                "1e+300,false,true\n",
            )
            # Each time and Real reads back as the binary64 the witness holds.
            rows = (directory / "inputs.csv").read_text().splitlines()[1:]
            for row, frame in zip(rows, replay.frames):
                cells = row.split(",")
                self.assertEqual((float(cells[0]), float(cells[3])), (frame[0], frame[3]))

    def test_spec_maps_each_point_to_itself_and_compares_without_a_grid(self):
        spec = commissioning_spec(SMALL, "pmp_0004", "mutants/a.cxf.jsonld")
        self.assertEqual(spec["schema"], "oce/commissioning-spec/v1")
        (reference,) = spec["references"]
        self.assertEqual(reference["cxf"], "mutants/a.cxf.jsonld")
        self.assertEqual(reference["sequence"], "pmp_0004")
        self.assertEqual(reference["window"], {"start": 0.0, "stop": 120.0})
        self.assertNotIn("sampling", reference)
        self.assertNotIn("envelope", reference)
        self.assertEqual(
            reference["pointNameMapping"],
            [
                {"cdl": {"name": name, "type": "bool"}, "device": {"name": name, "type": "bool"}}
                for name in ("u", "yFault", "yWindowValid")
            ],
        )
        self.assertEqual(reference["inputs"][0]["columns"], {"u": "u"})
        stated = {"yFault": "yFault", "yWindowValid": "yWindowValid"}
        self.assertEqual(reference["expected"][0]["columns"], stated)
        for source in (*reference["inputs"], *reference["expected"]):
            self.assertEqual((source["format"], source["timeColumn"]), ("csv", "t"))


if __name__ == "__main__":
    unittest.main()

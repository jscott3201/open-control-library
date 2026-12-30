"""What V-5, W-9 and W-17 say of a malformed vector receipt and of a changed format, each at the
call the gate makes: the fault registry lint, and the two runs of a clock witness with a stand-in
for `oce verify`."""

import copy
import json
import shutil
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path
from subprocess import CompletedProcess
from unittest import mock

from tools.lint import registry, vector_receipt, witnesses
from tools.lint.tests.witness_tree import FOLDER, build
from tools.lint.witnesses import WitnessError, check_replay_only, run_witness, survey

BUNDLE = "faults/ahu/AHU-0001"
WITNESS = f"{FOLDER}/clock-slower.json"
RENEW = "run python3 tools/update_digests.py --write"
SCENARIO = "at_full_speed_holding_setpoint"
REPLAY_ONLY = ["guard_tolerance_removed", "guard_delay_one_tick_short"]


def at(document, path: str):
    """The parent of the member at a dotted path, and its key or index there."""
    *parents, last = (int(part) if part.isdigit() else part for part in path.split("."))
    for part in parents:
        document = document[part]
    return document, last


def without(path: str) -> Callable:
    def change(document: dict) -> None:
        parent, key = at(document, path)
        del parent[key]

    return change


def holds(path: str, value: object) -> Callable:
    def change(document: dict) -> None:
        parent, key = at(document, path)
        parent[key] = value

    return change


def caught_without_a_failure(document: dict) -> None:
    entry = document["body"]["mutants"]["entries"][0]
    entry["status"] = "caught"
    entry.pop("failure", None)


def caught_with_a_list(document: dict) -> None:
    document["body"]["mutants"]["entries"][0].update(status="caught", failure=["code"])


def caught_without_a_code(document: dict) -> None:
    document["body"]["mutants"]["entries"][0].update(status="caught", failure={"t": 0.0})


class Checks:
    """The three checks on a receipt's bytes. Each returns the lines it refuses it with, [] when
    it accepts it. The good receipt of each is the engine's own for a bundle, with the mutants
    that check expects."""

    def __init__(self, directory: Path):
        self.repo = directory / "library"
        self.bundle = self.repo / BUNDLE
        shutil.copytree(registry.REPO / BUNDLE, self.bundle)
        for name in ("points", "clusters", "playbooks"):
            shutil.copytree(registry.REPO / name, self.repo / name)
        rows = json.loads((registry.REPO / "registry.json").read_bytes())["bundles"]
        row = next(row for row in rows if row["path"] == BUNDLE)
        (self.repo / "registry.json").write_text(json.dumps({"bundles": [row]}))
        table = self.repo / "docs/releases/v0.3.1-content-ids.md"
        table.parent.mkdir(parents=True)
        table.write_text(
            "| Bundle | Content id |\n| --- | --- |\n| `AHU-0001` | `oce:canon1:0` |\n"
        )
        retired = {"schema": registry.RETIRED_SCHEMA, "retired": []}
        (self.repo / registry.RETIRED_PATH).write_text(json.dumps(retired))

        self.tree = directory / "witnesses"
        build(self.tree, replays=True)
        [self.folder] = survey(self.tree).folders
        [self.witness] = [w for w in self.folder.witnesses if w.path.name == Path(WITNESS).name]
        self.good = json.loads((self.bundle / "receipt.json").read_bytes())

    def receipts(self) -> dict[str, dict]:
        """A receipt that each check accepts, by rule."""
        failure = self.good["body"]["mutants"]["entries"][0]["failure"]
        caught = [
            {"path": path, "status": "caught", "failure": failure} for path in self.witness.mutants
        ]
        survived = [
            {"path": f"mutants/{name}.cxf.jsonld", "status": "survived"} for name in REPLAY_ONLY
        ]
        clock_run, replay_only_run = copy.deepcopy(self.good), copy.deepcopy(self.good)
        clock_run["body"]["mutants"].update(total=len(caught), caught=len(caught), entries=caught)
        replay_only_run["body"]["mutants"].update(
            total=len(survived), caught=0, survived=len(survived), entries=survived
        )
        return {"V-5": copy.deepcopy(self.good), "W-9": clock_run, "W-17": replay_only_run}

    def bundle_lint(self, data: bytes) -> list[str]:
        (self.bundle / "receipt.json").write_bytes(data)
        return registry.validate(self.repo)

    def witness_run(self, data: bytes, run: Callable) -> list[str]:
        def verify(_oce, arguments, _cwd, _what, _rule):
            Path(arguments[arguments.index("--out") + 1], "receipt.json").write_bytes(data)
            return CompletedProcess(arguments, 0, b"", b"")

        with (
            tempfile.TemporaryDirectory() as scratch,
            mock.patch.object(witnesses, "call", verify),
        ):
            try:
                run(Path(scratch))
            except WitnessError as error:
                return str(error).split("\n")
        return []

    def answers(self, change: Callable | bytes) -> dict[str, list[str]]:
        """What each check says of its good receipt after `change`, or of these bytes."""
        found = {}
        for rule, receipt in self.receipts().items():
            if isinstance(change, bytes):
                data = change
            else:
                change(receipt)
                data = json.dumps(receipt).encode()
            if rule == "V-5":
                found[rule] = self.bundle_lint(data)
            elif rule == "W-9":
                found[rule] = self.witness_run(
                    data,
                    lambda scratch: run_witness(
                        Path("oce"), self.tree, self.folder, self.witness, scratch
                    ),
                )
            else:
                found[rule] = self.witness_run(
                    data,
                    lambda scratch: check_replay_only(
                        Path("oce"), self.tree, self.folder, REPLAY_ONLY, self.witness, scratch
                    ),
                )
        return found


def another_bundles(document: dict) -> None:
    other = json.loads((registry.REPO / "faults/ahu/AHU-0016/receipt.json").read_bytes())
    document.clear()
    document.update(other)


def refused_for_shape(missing: str = "", no_count: str = "") -> dict[str, list[str]]:
    """What the checks say when the reader refuses the shape: the same of each check."""
    named = f": no member {missing!r}" if missing else ""
    named += f": {no_count!r} is not a count" if no_count else ""
    shape = "does not have the shape of an oce/receipt/v1 vector receipt"
    sentence = f"the receipt does not have the oce/receipt/v1 vector shape{named}"
    return {
        "V-5": [f"{BUNDLE}: receipt.json: {shape}{named} (V-5); {RENEW}"],
        "W-9": [f"{WITNESS}: {sentence} (W-9)"],
        "W-17": [f"{WITNESS}: {sentence} (W-17)"],
    }


OTHER_RECEIPT = {
    "V-5": [f"{BUNDLE}: receipt.json: is not an oce/receipt/v1 vector receipt (V-5); {RENEW}"],
    "W-9": [f"{WITNESS}: the receipt is not an oce/receipt/v1 vector receipt (W-9)"],
    "W-17": [f"{WITNESS}: the receipt is not an oce/receipt/v1 vector receipt (W-17)"],
}
ACCEPTED = {"V-5": [], "W-9": [], "W-17": []}

# Every member that the reader requires, by its path in a receipt.
REQUIRED = (
    "schema",
    "kind",
    "content_id",
    "engine_version",
    "spec_id",
    "comparison",
    "comparison.mode",
    "passed",
    "body",
    "body.status",
    "body.clock",
    "body.load_warnings_total",
    "body.totals",
    "body.totals.scenarios",
    "body.totals.scenarios.pass",
    "body.scenarios",
    "body.scenarios.1.name",
    "body.scenarios.1.status",
    "body.scenarios.1.failures",
    "body.mutants.status",
    "body.mutants.total",
    "body.mutants.caught",
    "body.mutants.survived",
    "body.mutants.entries",
    "body.mutants.entries.0.path",
    "body.mutants.entries.0.status",
)
# Each object, list, name and path that the reader requires to be one.
TYPED = (
    "comparison",
    "body",
    "body.totals",
    "body.totals.scenarios",
    "body.scenarios",
    "body.scenarios.1",
    "body.scenarios.1.name",
    "body.scenarios.1.failures",
    "body.mutants",
    "body.mutants.entries",
    "body.mutants.entries.0",
    "body.mutants.entries.0.path",
)

COUNTS = (
    "body.load_warnings_total",
    "body.totals.scenarios.pass",
    "body.mutants.total",
    "body.mutants.caught",
    "body.mutants.survived",
)


def says(v5: str = "", w9: str = "", w17: str = "") -> dict[str, list[str]]:
    """The lines of a rule's own finding, each check's after the name of its file."""
    return {
        "V-5": [f"{BUNDLE}: {v5}"] if v5 else [],
        "W-9": [f"{WITNESS}: {w9} (W-9)"] if w9 else [],
        "W-17": [f"{WITNESS}: {w17} (W-17)"] if w17 else [],
    }


BAR = "receipt.json: does not meet the verified bar (V-5)"
STAMP = f"card.md: verified stamp differs from receipt.json (V-6); {RENEW}"
NOTHING_SHOWN = (
    "its scenarios did not pass on the graph (status {}), so it shows nothing of the"
    " replay-only mutants"
)
# A value that a rule judges, and members that only V-5 judges. The reader hands them over.
JUDGED = {
    "passed is 1": (
        holds("passed", 1),
        says(BAR, "the run did not pass: status 'pass'", NOTHING_SHOWN.format("'pass'")),
    ),
    "passed is text": (
        holds("passed", "true"),
        says(BAR, "the run did not pass: status 'pass'", NOTHING_SHOWN.format("'pass'")),
    ),
    "status is a list": (
        holds("body.status", ["pass"]),
        says(BAR, "the run did not pass: status ['pass']", NOTHING_SHOWN.format("['pass']")),
    ),
    "mode is a list": (
        holds("comparison.mode", ["exact"]),
        says(BAR, "the receipt's comparison is not exact"),
    ),
    "a load warning": (
        holds("body.load_warnings_total", 1),
        says(BAR, "the graph loaded with 1 warning(s)"),
    ),
    "score is a list": (
        holds("body.mutants.status", ["scored"]),
        says(BAR, "the mutants were not scored"),
    ),
    "a survivor": (
        holds("body.mutants.survived", 1),
        says(BAR, "the mutant score does not cover every listed mutant"),
    ),
    "content id is a list": (holds("content_id", ["oce:canon1:0"]), says(STAMP)),
    "another content id": (holds("content_id", "oce:canon1:0"), says(STAMP)),
    "no execution modes": (
        without("execution_modes"),
        says(
            'receipt.json: execution_modes is null, not ["reference", "checked"] (V-5);'
            f" {RENEW}"
        ),
    ),
    "no checked run": (
        without("body.scenarios.1.checked"),
        says(f"receipt.json: no checked run of the scenarios [{SCENARIO!r}] (V-5); {RENEW}"),
    ),
    "no reference run": (
        without("body.scenarios.1.reference_status"),
        says(f"receipt.json: no reference run of the scenarios [{SCENARIO!r}] (V-5); {RENEW}"),
    ),
    "a refusal that is null": (
        holds("body.scenarios.1.checked.refusal", None),
        says(f"receipt.json: the checked run of scenario {SCENARIO!r} refused a frame (V-5)"),
    ),
    "an extra refusal": (
        holds("body.scenarios.1.checked.refusal", {"t": 0.0}),
        says(f"receipt.json: the checked run of scenario {SCENARIO!r} refused a frame (V-5)"),
    ),
}


class MalformedReceipts(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.checks = Checks(Path(temporary.name))

    def test_each_check_accepts_its_good_receipt(self):
        self.assertEqual(self.checks.answers(lambda _: None), ACCEPTED)

    def test_a_missing_member_is_refused_by_every_check(self):
        for path in REQUIRED:
            with self.subTest(path):
                self.assertEqual(
                    self.checks.answers(without(path)),
                    refused_for_shape(path.rsplit(".", 1)[-1]),
                )

    def test_a_member_of_another_type_is_refused_by_every_check(self):
        for path in TYPED:
            for value in (None, True, 7.5):
                with self.subTest(path, value=value):
                    self.assertEqual(
                        self.checks.answers(holds(path, value)), refused_for_shape()
                    )

    def test_a_count_that_is_no_count_is_refused_by_every_check(self):
        for path in COUNTS:
            for value in (False, 0.0, True, 1.0, 7.5, -1, 2**64, None, "0", [0]):
                with self.subTest(path, value=value):
                    self.assertEqual(
                        self.checks.answers(holds(path, value)),
                        refused_for_shape(no_count=path.rsplit(".", 1)[-1]),
                    )

    def test_the_counts_nearest_to_a_refused_one_are_read(self):
        # The count 0 of the good receipts passes every check; no rule judges this total.
        for value in (0, 1, 2**64 - 1):
            with self.subTest(value):
                self.assertEqual(
                    self.checks.answers(holds("body.totals.scenarios.pass", value)), ACCEPTED
                )

    def test_a_receipt_without_a_mutant_score_is_refused(self):
        expected = refused_for_shape("mutants")
        expected["W-9"] = [f"{WITNESS}: the mutants were not scored (W-9)"]
        self.assertEqual(self.checks.answers(without("body.mutants")), expected)

    def test_a_caught_mutant_without_its_failure_is_refused_by_every_check(self):
        for missing, change in (
            ("failure", caught_without_a_failure),
            ("code", caught_without_a_code),
        ):
            with self.subTest(missing):
                self.assertEqual(self.checks.answers(change), refused_for_shape(missing))

    def test_a_failure_that_is_no_object_is_refused_by_every_check(self):
        self.assertEqual(self.checks.answers(caught_with_a_list), refused_for_shape())

    def test_another_kind_of_receipt_is_refused_by_every_check(self):
        for path, value in (
            ("schema", "oce/receipt/v2"),
            ("schema", ["oce/receipt/v1"]),
            ("kind", "commissioning"),
            ("kind", None),
        ):
            with self.subTest(path, value=value):
                self.assertEqual(self.checks.answers(holds(path, value)), OTHER_RECEIPT)

    def test_a_value_is_judged_by_the_rule_that_needs_it(self):
        for name, (change, expected) in JUDGED.items():
            with self.subTest(name):
                self.assertEqual(self.checks.answers(change), expected)

    def test_a_member_that_no_check_judges_is_no_finding(self):
        for path in (
            "other",
            "body.other",
            "body.scenarios.1.other",
            "body.mutants.other",
            "body.mutants.entries.0.other",
        ):
            with self.subTest(path):
                self.assertEqual(self.checks.answers(holds(path, 1)), ACCEPTED)

    def test_a_file_that_is_no_json_is_refused_by_every_check(self):
        for data, position in (
            (b"", "line 1 column 1 (char 0)"),
            (b"passed\n", "line 1 column 1 (char 0)"),
            (b'{"body": ', "line 1 column 10 (char 9)"),
        ):
            with self.subTest(data):
                reason = f"not JSON: Expecting value: {position}"
                self.assertEqual(
                    self.checks.answers(data),
                    says(
                        f"receipt.json: cannot be read: {reason} (V-5); {RENEW}",
                        f"the receipt: {reason}",
                        f"the receipt: {reason}",
                    ),
                )

    def test_a_file_that_holds_no_object_is_refused_by_every_check(self):
        reason = "not a JSON object"
        lint = f"receipt.json: cannot be read: {reason} (V-5); {RENEW}"
        expected = says(lint, f"the receipt: {reason}", f"the receipt: {reason}")
        for data in (b"[]", b"null", b'"pass"'):
            with self.subTest(data):
                self.assertEqual(self.checks.answers(data), expected)

    def test_the_receipt_of_another_bundle_is_refused_by_every_check(self):
        found = self.checks.answers(another_bundles)
        self.assertRegex(
            found["V-5"][0], f"^{BUNDLE}: receipt.json: its scenarios are not those of vectors.json"
        )
        self.assertEqual(
            found["W-9"],
            [f"{WITNESS}: the receipt's mutants differ from the witness's list (W-9)"],
        )
        self.assertEqual(
            found["W-17"][0],
            f"{WITNESS}: the receipt's mutants are not the 2 replay-only mutants it ran with, in"
            " their order (W-17)",
        )


def renamed(value: object, name: str):
    """`value` with every member `name`, at any depth, written as `new_<name>`."""
    if isinstance(value, list):
        return [renamed(item, name) for item in value]
    if isinstance(value, dict):
        return {
            f"new_{key}" if key == name else key: renamed(item, name) for key, item in value.items()
        }
    return value


def reader_knows(name: str):
    """The reader, and nothing else, changed to read `new_<name>` where the format had `name`."""
    read = vector_receipt.member

    def member(parent, wanted, kind=object):
        return read(parent, f"new_{name}" if wanted == name else wanted, kind)

    return mock.patch.object(vector_receipt, "member", member)


REQUIRED_NAMES = sorted({path.rsplit(".", 1)[-1] for path in REQUIRED})


class ChangeOfTheFormat(unittest.TestCase):
    """The engine writes a member under another name. Each check refuses the receipt through the
    reader, and once the reader alone knows the new name, each accepts it again. The gate's run of
    every bundle has the same test in `test_verification_coverage.py`."""

    def test_a_renamed_member_is_changed_in_the_reader_alone(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        checks = Checks(Path(temporary.name))
        for name in REQUIRED_NAMES:

            def write_new_name(document):
                changed = renamed(document, name)
                document.clear()
                document.update(changed)

            with self.subTest(name):
                self.assertEqual(checks.answers(write_new_name), refused_for_shape(name))
                with reader_knows(name):
                    self.assertEqual(checks.answers(write_new_name), ACCEPTED)


if __name__ == "__main__":
    unittest.main()

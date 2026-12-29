"""Every place that reads a receipt, each at the call its tool makes, on the same bytes: what is
hostile is refused in words, and a failed receipt is read by the callers that explain one."""

import contextlib
import copy
import io
import json
import shutil
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path
from subprocess import CompletedProcess
from unittest import mock

from tools import trees, update_digests
from tools.lint import vector_receipt, verification_coverage, witnesses
from tools.lint.bounded_json import MAX_DEPTH
from tools.lint.tests.test_replay_witnesses import commissioning
from tools.lint.tests.test_vector_receipt import BUNDLE, SCENARIO, Checks
from tools.lint.vector_receipt import (
    MAX_RECEIPT_BYTES,
    ReceiptShape,
    UnreadableReceipt,
    load_receipt,
    read_vector_receipt,
)
from tools.routines import reference

MISMATCH = {
    "actual": True,
    "code": "value-mismatch",
    "expectation": 0,
    "expected": False,
    "output": "urn:open-control-library:bundle:ahu_0001.yFault",
    "t": 1800.0,
}


def failed(good: dict) -> dict:
    """The receipt of a run whose second scenario failed at one instant, from one that passed. The
    members are those the engine writes: the mutants of a failed subject are not run."""
    document = copy.deepcopy(good)
    body = document["body"]
    document["passed"], body["status"] = False, "fail"
    scenario = body["scenarios"][1]
    scenario.update(status="fail", reference_status="fail", failures=[MISMATCH], failures_total=1)
    scenario["instants"]["failed"] += 1
    scenario["instants"]["passed"] -= 1
    body["totals"]["scenarios"]["pass"] -= 1
    body["totals"]["scenarios"]["fail"] += 1
    body["mutants"].update(status="not_run", caught=0, survived=0)
    for entry in body["mutants"]["entries"]:
        entry["status"] = "not_run"
        del entry["failure"], entry["scenario"]
    return document


def deep(receipt: dict, levels: int) -> bytes:
    """The receipt with a member that no check judges, which makes it nest `levels` deep."""
    value: list = []
    for _ in range(levels - 2):
        value = [value]
    return json.dumps({**receipt, "other": value}).encode()


def twice(receipt: dict) -> bytes:
    return json.dumps(receipt).encode()[:-1] + b', "schema": "oce/receipt/v1"}'


# What is wrong with the bytes of a good receipt, and the reason that every reader gives.
HOSTILE: dict[str, tuple[Callable[[dict], bytes], str]] = {
    "empty": (lambda _: b"", "not JSON: Expecting value"),
    "cut short": (lambda good: json.dumps(good).encode()[:-1], "not JSON: "),
    "too deep": (lambda good: deep(good, MAX_DEPTH + 1), "nested too deeply, past 128 levels"),
    "very deep": (lambda _: b"[" * 1_000_000, "nested too deeply, past 128 levels"),
    "a repeated key": (twice, "repeated key 'schema'"),
    "not UTF-8": (lambda good: json.dumps(good).encode("utf-16"), "not UTF-8"),
    "a byte order mark": (lambda good: b"\xef\xbb\xbf" + json.dumps(good).encode(), "BOM"),
    "not a number": (lambda good: json.dumps({**good, "other": float("nan")}).encode(), "NaN"),
    "many digits": (
        lambda good: json.dumps(good).encode()[:-1] + b', "other": ' + b"9" * 5000 + b"}",
        "beyond binary64's finite range",
    ),
    "half a pair": (
        lambda good: json.dumps({**good, "other": "\ud800"}).encode(),
        "half of a surrogate pair",
    ),
    "a list": (lambda good: json.dumps([good]).encode(), "not a JSON object"),
}


class Readers:
    """Each reader of a receipt as a function of the bytes. It returns the refusal, or what the
    reader answers, as text."""

    def __init__(self, directory: Path):
        self.directory = directory
        self.checks = Checks(directory)
        self.passed = self.checks.good
        self.red = failed(self.passed)
        self.scratches = 0

    def good(self) -> dict[str, dict]:
        """A receipt that each reader is made for."""
        matrix = copy.deepcopy(self.passed)
        cases = matrix["body"]["totals"]["scenarios"]["pass"]
        matrix["body"]["totals"]["frames"]["executed"] = cases
        matrix["body"]["totals"]["instants"]["passed"] = cases
        return {
            **self.checks.receipts(),
            "W-12": self.red,
            "W-15": commissioning(),
            "the gate's run": self.passed,
            "the stamp": self.passed,
            "failures": self.red,
            "claimed_ids": self.passed,
            "the matrix": matrix,
        }

    def scratch(self) -> Path:
        self.scratches += 1
        path = self.directory / f"scratch-{self.scratches}"
        path.mkdir()
        return path

    def ask(self, reader: str, data: bytes) -> str:
        checks = self.checks
        ran = {
            "W-9": lambda out: witnesses.run_witness(
                Path("oce"), checks.tree, checks.folder, checks.witness, out
            ),
            "W-17": lambda out: witnesses.check_replay_only(
                Path("oce"), checks.tree, checks.folder, ["guard_tolerance_removed"],
                checks.witness, out,
            ),
            "W-12": lambda out: witnesses.check_equivalent(
                Path("oce"), checks.tree, checks.folder, "guard_tolerance_removed", out
            ),
            "W-15": lambda out: witnesses.commission(
                Path("oce"), checks.tree, out, checks.folder.replays[0], "x",
                checks.folder.graph, "graph",
            ),
        }
        if reader == "V-5":
            return "\n".join(checks.bundle_lint(data))
        if reader in ran:
            return "\n".join(self.witness_run(data, ran[reader], int(reader == "W-12")))
        try:
            return str(getattr(self, reader.replace(" ", "_").replace("'", ""))(data))
        except ValueError as error:
            return str(error)

    def witness_run(self, data: bytes, run: Callable, code: int) -> list[str]:
        def verify(_oce, arguments, _cwd, _what, _rule):
            Path(arguments[arguments.index("--out") + 1], "receipt.json").write_bytes(data)
            return CompletedProcess(arguments, code, b"", b"")

        with mock.patch.object(witnesses, "call", verify):
            try:
                return [str(run(self.scratch()))]
            except witnesses.WitnessError as error:
                return str(error).split("\n")

    def the_gates_run(self, data: bytes) -> tuple[int, int]:
        bundle = self.checks.bundle

        def run(command, *, cwd, check):
            if command[1] == "emit":
                shutil.copyfile(cwd / Path(command[2]).with_suffix(".cxf.jsonld"), command[-1])
            elif command[1] == "verify":
                Path(command[-1], "receipt.json").write_bytes(data)

        (bundle / "receipt.json").write_bytes(data)
        with (
            mock.patch.object(verification_coverage.subprocess, "run", run),
            mock.patch.object(
                verification_coverage.subprocess,
                "check_output",
                return_value=self.passed["content_id"],
            ),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            return verification_coverage.verify_bundle(Path("oce"), bundle, "verified", None)

    def the_stamp(self, data: bytes) -> None:
        def run(command, _cwd, _what):
            Path(command[-1], "receipt.json").write_bytes(data)

        ids = {self.checks.bundle.name: self.passed["content_id"]}
        with mock.patch.object(update_digests, "run_oce", run):
            update_digests.stamp_bundles(self.checks.repo, Path("oce"), ids)

    def failures(self, data: bytes) -> str:
        path = self.scratch() / "receipt.json"
        path.write_bytes(data)
        return update_digests.failures(path)

    def claimed_ids(self, data: bytes) -> list[str]:
        (self.checks.bundle / "receipt.json").write_bytes(data)
        return sorted(trees.claimed_ids(self.checks.repo, "of the test")[self.checks.bundle.name])

    def the_matrix(self, data: bytes) -> dict:
        cases = self.passed["body"]["totals"]["scenarios"]["pass"]
        with (
            mock.patch.object(reference, "matrix_vectors", return_value={"scenarios": [0] * cases}),
            mock.patch.object(
                reference.subprocess, "run", return_value=CompletedProcess([], 0, data, b"")
            ),
        ):
            return reference.replay_matrix(Path("oce"), Path(), {"id": "A-1"}, {"outputs": ["y"]})


class EveryReader(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.readers = Readers(Path(temporary.name))
        cls.answers = {
            reader: cls.readers.ask(reader, json.dumps(good).encode())
            for reader, good in cls.readers.good().items()
        }

    def test_hostile_bytes_are_refused_with_the_reason(self):
        for reader, good in self.readers.good().items():
            for name, (change, reason) in HOSTILE.items():
                with self.subTest(reader, bytes=name):
                    refusal = self.readers.ask(reader, change(good))
                    self.assertIn(reason, refusal)
                    self.assertIn("receipt", refusal)
                    self.assertEqual(refusal.count("\n"), 0)

    def test_nesting_at_the_limit_is_read(self):
        for reader, good in self.readers.good().items():
            with self.subTest(reader):
                self.assert_read(reader, deep(good, MAX_DEPTH))

    def test_a_receipt_of_the_largest_size_is_read_and_one_byte_more_is_refused(self):
        for reader, good in self.readers.good().items():
            data = json.dumps(good).encode()
            limit = len(data) + 5
            with (
                self.subTest(reader),
                mock.patch.object(vector_receipt, "MAX_RECEIPT_BYTES", limit),
                mock.patch.object(witnesses, "MAX_RECEIPT_BYTES", limit),
            ):
                self.assert_read(reader, data.ljust(limit))
                refusal = self.readers.ask(reader, data.ljust(limit + 1))
                self.assertIn(f"larger than {limit} bytes", refusal)

    def test_no_reader_opens_a_receipt_file_that_is_too_large(self):
        """The refusal alone does not show it: the decoder refuses the bytes too, once read."""
        opened = []
        path_open = Path.open

        def watched(path, mode="r", *arguments, **options):
            if path.name == "receipt.json" and "r" in mode:
                opened.append(path)
            return path_open(path, mode, *arguments, **options)

        for reader, good in self.readers.good().items():
            if reader == "the matrix":  # It reads the output of oce, not a file.
                continue
            data = json.dumps(good).encode()
            with (
                self.subTest(reader),
                mock.patch.object(Path, "open", watched),
                mock.patch.object(vector_receipt, "MAX_RECEIPT_BYTES", len(data)),
                mock.patch.object(witnesses, "MAX_RECEIPT_BYTES", len(data)),
            ):
                self.readers.ask(reader, data)
                self.assertTrue(opened)
                opened.clear()
                self.readers.ask(reader, data + b" ")
                self.assertEqual(opened, [])

    def assert_read(self, reader: str, data: bytes) -> None:
        """The reader answers as it does for the good receipt; W-15's answer is the receipt."""
        answer = self.readers.ask(reader, data)
        if reader == "W-15":
            self.assertRegex(answer, r"^\(0, \{'schema'")
        else:
            self.assertEqual(answer, self.answers[reader])

    def test_the_limit_is_64_mib_and_a_larger_file_is_refused(self):
        self.assertEqual(MAX_RECEIPT_BYTES, 67_108_864)
        self.assertIs(witnesses.MAX_RECEIPT_BYTES, MAX_RECEIPT_BYTES)
        path = self.readers.scratch() / "receipt.json"
        with path.open("wb") as file:
            file.truncate(MAX_RECEIPT_BYTES + 1)
        with self.assertRaisesRegex(UnreadableReceipt, "larger than 67108864 bytes"):
            load_receipt(path)

    def test_only_the_content_id_of_an_older_receipt_is_read(self):
        for older in ({"content_id": "oce:canon1:0"}, {"content_id": "oce:canon1:0", "body": 7}):
            answer = self.readers.ask("claimed_ids", json.dumps(older).encode())
            self.assertIn("'oce:canon1:0'", answer)
        self.assertRegex(
            self.readers.ask("claimed_ids", b"{}"),
            f"^{BUNDLE}/receipt.json of the test cannot be read .KeyError",
        )


class FailedReceipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.readers = Readers(Path(temporary.name))
        cls.red = json.dumps(cls.readers.red).encode()

    def test_the_callers_that_explain_a_failure_read_it(self):
        self.assertEqual(
            self.readers.ask("failures", self.red), f"; not as expected: {SCENARIO}"
        )
        self.assertIn(
            f"(scenario {SCENARIO!r}: yFault at t = 1800.0: expected False, got True)",
            self.readers.ask("W-12", self.red),
        )
        scenario = read_vector_receipt(self.readers.red).failed_scenarios()[0]
        self.assertEqual((scenario.refused_frames(), scenario.failed_instants()), (0, 1))

    def test_a_scenario_that_only_checked_execution_refused_is_named(self):
        document = copy.deepcopy(self.readers.passed)
        document["passed"], document["body"]["status"] = False, "fail"
        scenario = document["body"]["scenarios"][1]
        scenario["status"] = "fail"
        scenario["checked"]["refusal"] = {"t": 0.0, "tick": 0, "refusal": "numeric"}
        self.assertEqual((scenario["reference_status"], scenario["failures"]), ("pass", []))
        self.assertEqual(
            self.readers.ask("failures", json.dumps(document).encode()),
            f"; not as expected: {SCENARIO}",
        )

    def test_the_checks_that_want_a_pass_refuse_it(self):
        self.assertEqual(
            self.readers.ask("V-5", self.red),
            f"{BUNDLE}: receipt.json: the reference run of scenario {SCENARIO!r} did not pass:"
            " fail (V-5)",
        )
        self.assertIn(f"scenario {SCENARIO!r} fails on the graph", self.readers.ask("W-9", self.red))
        self.assertIn("its scenarios did not pass on the graph", self.readers.ask("W-17", self.red))

    def test_a_survivor_is_named_beside_the_failed_scenarios(self):
        for good, before in ((self.readers.passed, ""), (self.readers.red, f"{SCENARIO}, ")):
            document = copy.deepcopy(good)
            entry = document["body"]["mutants"]["entries"][0]
            entry["status"] = "survived"
            self.assertEqual(
                self.readers.ask("failures", json.dumps(document).encode()),
                f"; not as expected: {before}{entry['path']}",
            )

    def test_a_red_receipt_that_cannot_be_judged_says_why(self):
        self.assertEqual(
            self.readers.ask("failures", b"{}"),
            "; its receipt does not have the shape of an oce/receipt/v1 vector receipt: no member"
            " 'schema'",
        )
        document = copy.deepcopy(self.readers.red)
        del document["body"]["clock"]
        self.assertRegex(
            self.readers.ask("W-12", json.dumps(document).encode()),
            r"the receipt does not have the oce/receipt/v1 vector shape: no member 'clock' \(W-12\)$",
        )

    def test_a_subject_that_compared_nothing_is_not_called_a_kill(self):
        document = copy.deepcopy(self.readers.red)
        document["body"]["scenarios"][1].update(status="no_data", failures=[])
        for data in (document, self.readers.passed):
            self.assertIn(
                "checked nothing with it as the subject",
                self.readers.ask("W-12", json.dumps(data).encode()),
            )

    def test_a_failed_scenario_without_its_counts_is_no_answer(self):
        for part, name, ask in (
            ("frames", "refused", "refused_frames"),
            ("instants", "failed", "failed_instants"),
        ):
            for value in (None, {}, {name: False}, {name: 0.0}, {name: True}):
                with self.subTest(part, value=value):
                    document = copy.deepcopy(self.readers.red)
                    document["body"]["scenarios"][1][part] = value
                    [scenario] = read_vector_receipt(document).failed_scenarios()
                    with self.assertRaises(ReceiptShape):
                        getattr(scenario, ask)()

    def test_a_matrix_that_counts_no_integers_is_refused(self):
        for part, name in (("frames", "executed"), ("instants", "passed")):
            document = copy.deepcopy(self.readers.good()["the matrix"])
            document["body"]["totals"][part][name] += 0.0
            self.assertIn(
                f"A-1: the matrix receipt does not have the shape of an oce/receipt/v1 vector"
                f" receipt: {name!r} is not a count",
                self.readers.ask("the matrix", json.dumps(document).encode()),
            )


if __name__ == "__main__":
    unittest.main()

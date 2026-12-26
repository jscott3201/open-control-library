"""Negative controls for the consumer, without running a producer."""

import json
import unittest
from copy import deepcopy
from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.lint.tests import binding_inputs
from tools.lint.tests.binding_inputs import (
    SUBJECTS_DIR,
    VerifiedSubject,
    check_declarations,
    detached,
)
from tools.lint.tests.binding_literals import encoded, read_json
from tools.lint.tests.binding_private_provided import (
    DECISIONS,
    REFUSALS,
    provided_result,
)
from tools.lint.tests.binding_private_synthetic import synthetic_result
from tools.lint.tests.binding_qualification import (
    check_cli,
    enum_reports,
)
from tools.lint.tests.binding_synthetic import BOUNDS, synthetic
from tools.lint.tests.binding_traversal import CONTROLS, check_traversal


def stdout(report):
    return (
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode()


def error(detail):
    return {
        "tool": "oce",
        "schema": "oce-report/1",
        "command": "bind",
        "input": "request.json",
        "ok": False,
        "errors": [{"code": "invalid-request", "detail": detail, "span": None}],
        "findings": [],
    }


def completed(result):
    """The report of an Engine that qualifies `result`: a provided row is not a finding."""
    return {
        **error(None),
        "ok": result["eligible"],
        "errors": [],
        "findings": [
            {
                "code": "binding-refused",
                "detail": row["decision"],
                "origin": "engine",
                "severity": "error",
                "span": None,
                "subject": row["input"],
            }
            for row in result["rows"]
            if row["selected"] is None
        ],
        "result": result,
    }


class ProvidedTable(unittest.TestCase):
    def test_a_provided_row_is_resolved_and_any_other_open_row_is_a_finding(self):
        for case in DECISIONS:
            with self.subTest(case=case):
                result = provided_result(case)
                status = 0 if result["eligible"] else 1
                report = completed(result)
                check_cli(CompletedProcess([], status, stdout(report)), result)
                report["findings"].append({"subject": result["rows"][0]["input"]})
                with self.assertRaisesRegex(ValueError, "unexpected bind exit"):
                    check_cli(CompletedProcess([], status, stdout(report)), result)

    def test_a_refused_table_needs_its_own_detail(self):
        for case, detail in REFUSALS.items():
            process = CompletedProcess([], 2, stdout(error(detail)))
            check_cli(process, error=("invalid-request", detail))
            for other in {*REFUSALS.values(), "mismatch"} - {detail}:
                with self.assertRaisesRegex(ValueError, "unexpected bind exit"):
                    check_cli(process, error=("invalid-request", other))


class BindingQualification(unittest.TestCase):
    def test_traversal_requires_each_named_pass_even_on_successful_exit(self):
        passes = [f"test {name} ... ok" for name in CONTROLS]
        check_traversal("\n".join(reversed(passes)))
        with self.assertRaises(ValueError):
            check_traversal("running 0 tests\ntest result: ok. 0 passed; 0 failed")
        for line in passes:
            for replacement in (
                "",
                line.replace("... ok", "... ignored"),
                line + "\n" + line,
            ):
                with self.assertRaises(ValueError):
                    check_traversal("\n".join(passes).replace(line, replacement))

    def test_commissioning_is_pinned_independently_of_the_listing(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "commissioning.txt"
            path.write_bytes(binding_inputs.COMMISSION.read_bytes() + b"\n")
            with (
                patch.object(binding_inputs, "COMMISSION", path),
                self.assertRaisesRegex(ValueError, "source digest mismatch"),
            ):
                detached("temperature", "HEAD", Path(tmp), {})

    def test_cached_subject_cannot_cover_a_different_root_or_input_key(self):
        req = synthetic("temperature")
        identity = ("HEAD", req["root"], (("t", "temp"),), (req["root"] + ".t",))
        cache = {"temp": VerifiedSubject(identity, "unused", "unused")}
        subject, _ = detached("temperature", "HEAD", Path("."), cache)
        self.assertEqual(subject.name, "temp.cxf.jsonld")
        for change in ({"root": "urn:other"}, {"declarations": {"other": "temp"}}):
            with (
                patch.object(
                    binding_inputs, "synthetic", return_value={**req, **change}
                ),
                self.assertRaisesRegex(ValueError, "identity collision"),
            ):
                detached("temperature", "HEAD", Path("."), cache)

    def test_emitted_literals_and_effective_bounds_must_both_match(self):
        request = synthetic("temperature")
        root = request["root"]
        path = root + ".t"
        emission = read_json(SUBJECTS_DIR / "temp.cxf.jsonld")
        domain = {"kind": "Real", "min": BOUNDS["0"], "max": BOUNDS["400"]}

        def check(data, effective):
            check_declarations(
                encoded(data),
                root,
                request["declarations"],
                {path: {"domain": effective}},
            )

        check(emission, domain)
        with self.assertRaises(ValueError):
            check(emission, dict(domain, min=None))
        for field in (
            "S231:min",
            "S231:quantity",
            "S231:unit",
            "urn:oce:semantic-records",
        ):
            changed = deepcopy(emission)
            node = next(n for n in changed["@graph"] if n["@id"] == path)
            node[field] = "[]" if field.startswith("urn:") else None
            with self.assertRaises(ValueError):
                check(changed, domain)

    def test_complete_result_and_envelope_are_both_required(self):
        answer = synthetic_result("dissent")
        report = {
            "tool": "oce",
            "schema": "oce-report/1",
            "command": "bind",
            "input": "request.json",
            "ok": True,
            "errors": [],
            "findings": [],
            "result": answer,
        }
        raw = stdout(report)

        def check(data, status=0):
            check_cli(CompletedProcess([], status, data), answer)

        check(raw)
        with self.assertRaises(ValueError):
            check(raw, 1)
        with self.assertRaisesRegex(ValueError, "duplicate ok"):
            check(raw.replace(b'  "ok": true,', b'  "ok": false,\n  "ok": true,'))
        for edit in (
            lambda r: r.update(ok=1),
            lambda r: r.update(findings=[{}]),
            lambda r: r.update(input="another.json"),
            lambda r: r["result"].pop("eligible"),
            lambda r: r["result"].update(eligible=False),
            lambda r: r["result"]["rows"].clear(),
            lambda r: r["result"]["rows"].append(r["result"]["rows"][0]),
            lambda r: r["result"]["rows"].append(
                dict(r["result"]["rows"][0], input="urn:extra")
            ),
            lambda r: r["result"]["rows"][0]["claims"][0][3].reverse(),
            lambda r: r["result"]["rows"][0]["facts"].append("tn"),
            lambda r: r["result"]["rows"][0]["sources"].clear(),
            lambda r: r["result"]["rows"][0]["selected"].update(point="urn:another"),
        ):
            changed = deepcopy(report)
            edit(changed)
            with self.assertRaises(ValueError):
                check(stdout(changed))

    def test_error_stdout_requires_sorted_two_space_json_and_one_lf(self):
        raw = b"""{
  "command": "bind",
  "errors": [
    {
      "code": "invalid-request",
      "detail": "duplicate",
      "span": null
    }
  ],
  "findings": [],
  "input": "request.json",
  "ok": false,
  "schema": "oce-report/1",
  "tool": "oce"
}
"""

        def check(data):
            check_cli(
                CompletedProcess([], 2, data), error=("invalid-request", "duplicate")
            )

        check(raw)
        for defect, changed in (
            (
                "key order",
                raw.replace(
                    b'  "schema": "oce-report/1",\n  "tool": "oce"',
                    b'  "tool": "oce",\n  "schema": "oce-report/1"',
                ),
            ),
            ("indent", raw.replace(b'      "span"', b'    "span"')),
            ("missing LF", raw[:-1]),
            ("extra LF", raw + b"\n"),
        ):
            with self.subTest(defect=defect):
                self.assertEqual(json.loads(changed), json.loads(raw))
                with self.assertRaises(ValueError):
                    check(changed)

    def test_atomic_error_cannot_carry_decisions(self):
        report = {
            "tool": "oce",
            "schema": "oce-report/1",
            "command": "bind",
            "input": "request.json",
            "ok": False,
            "errors": [
                {"code": "invalid-request", "detail": "duplicate", "span": None}
            ],
            "findings": [],
        }
        error = ("invalid-request", "duplicate")
        check_cli(CompletedProcess([], 2, stdout(report)), error=error)
        report["result"] = synthetic_result("fan-proof")
        with self.assertRaises(ValueError):
            check_cli(CompletedProcess([], 2, stdout(report)), error=error)

    def test_refusal_must_identify_the_right_input_and_decision(self):
        answer = synthetic_result("conflicting-classes")
        finding = {
            "code": "binding-refused",
            "origin": "engine",
            "severity": "error",
            "span": None,
            "subject": answer["rows"][0]["input"],
            "detail": "insufficient",
        }
        report = {
            "tool": "oce",
            "schema": "oce-report/1",
            "command": "bind",
            "input": "request.json",
            "ok": False,
            "errors": [],
            "findings": [finding],
            "result": answer,
        }
        check_cli(CompletedProcess([], 1, stdout(report)), answer)
        for findings in (
            [],
            [finding, finding],
            [dict(finding, subject="urn:other")],
            [dict(finding, detail="ambiguous")],
        ):
            report["findings"] = findings
            with self.assertRaises(ValueError):
                check_cli(CompletedProcess([], 1, stdout(report)), answer)

    def test_private_seam_reports_exactly_once(self):
        cases = ["enum-class", "enum-range", "enum-equal"]
        lines = [
            b"BEGIN_BIND_RESULT "
            + encoded(synthetic_result(case)).strip()
            + b" END_BIND_RESULT\n"
            for case in cases
        ]
        raw = b"".join(lines)
        self.assertEqual(set(enum_reports(raw)), set(cases))
        for bad in (
            raw + lines[0],
            b"".join(lines[1:]),
            raw[:-3],
            raw.replace(b"enum-range", b"other"),
            raw + b"END_BIND_RESULT",
        ):
            with self.assertRaises(ValueError):
                enum_reports(bad)

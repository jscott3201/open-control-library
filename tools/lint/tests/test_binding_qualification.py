"""Negative controls for the consumer, without running a producer."""

import unittest
from copy import deepcopy
from subprocess import CompletedProcess

from tools.lint.tests.binding_inputs import SUBJECTS_DIR, check_declarations
from tools.lint.tests.binding_literals import encoded, read_json
from tools.lint.tests.binding_private_synthetic import synthetic_result
from tools.lint.tests.binding_qualification import check_cli, enum_reports
from tools.lint.tests.binding_synthetic import BOUNDS, synthetic


class BindingQualification(unittest.TestCase):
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
        raw = encoded(report)

        def check(data, status=0):
            check_cli(CompletedProcess([], status, data), answer)

        check(raw)
        with self.assertRaises(ValueError):
            check(raw, 1)
        with self.assertRaises(ValueError):
            check(b'{"ok":false,' + raw[1:])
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
                check(encoded(changed))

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
        check_cli(CompletedProcess([], 2, encoded(report)), error=error)
        report["result"] = synthetic_result("fan-proof")
        with self.assertRaises(ValueError):
            check_cli(CompletedProcess([], 2, encoded(report)), error=error)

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
        check_cli(CompletedProcess([], 1, encoded(report)), answer)
        for findings in (
            [],
            [finding, finding],
            [dict(finding, subject="urn:other")],
            [dict(finding, detail="ambiguous")],
        ):
            report["findings"] = findings
            with self.assertRaises(ValueError):
                check_cli(CompletedProcess([], 1, encoded(report)), answer)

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

"""Negative controls for the consumer, without running a producer."""

import json
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.lint.tests import binding_inputs, binding_qualification
from tools.lint.tests.binding_index import pinned_equipment
from tools.lint.tests.binding_inputs import (
    SUBJECTS_DIR,
    VerifiedSubject,
    check_declarations,
    detached,
)
from tools.lint.tests.binding_literals import encoded, read_json
from tools.lint.tests.binding_private_provided import REFUSALS, provided_result
from tools.lint.tests.binding_private_synthetic import synthetic_result
from tools.lint.tests.binding_provided import frozen_provided
from tools.lint.tests.binding_qualification import (
    check_cli,
    check_table_unread,
    enum_reports,
    invoke,
)
from tools.lint.tests.binding_sites import frozen_requests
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


# Stands in for `oce bind`. A reader that knows the table refuses a request without it and
# prints the canned report of the scenario. The pinned reader refuses a request with it.
STAND_IN = """#!{python}
import json, sys
from pathlib import Path
request = json.loads(Path(sys.argv[2]).read_bytes())
reports = json.loads(Path({reports!r}).read_bytes())
known = {known}
if known == ("provided" in request["host"]):
    report = reports[request["scenario"]]
else:
    report = reports["malformed" if known else "unknown"]
print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
sys.exit(2 if report["errors"] else 0 if report["ok"] else 1)
"""


class ProvidedTable(unittest.TestCase):
    """The projection and the unqualified list end when the pinned Engine reads the table."""

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.scratch = Path(temporary.name)

    def stand_in(self, reports, *, known):
        path = self.scratch / "oce"
        canned = self.scratch / "reports.json"
        canned.write_text(json.dumps(reports))
        path.write_text(
            STAND_IN.format(python=sys.executable, reports=str(canned), known=known)
        )
        path.chmod(0o755)
        replaced = patch.object(binding_qualification, "OCE", path)
        replaced.start()
        self.addCleanup(replaced.stop)

    def bind(self, raw):
        return invoke(self.scratch, raw, "subject", "index")

    def test_a_reader_that_does_not_know_the_table_passes(self):
        self.stand_in({"unknown": error("unknown")}, known=False)
        base = frozen_requests(pinned_equipment())["AHU-0031", "base"]
        check_table_unread(self.bind(base), "base")
        for case, raw in frozen_provided().items():
            check_table_unread(self.bind(raw), case)

    def test_a_reader_that_knows_the_table_ends_the_projection(self):
        base = synthetic_result("fan-proof")
        self.stand_in({"base": completed(base)}, known=True)
        raw = frozen_requests(pinned_equipment())["AHU-0031", "base"]
        self.assertEqual(self.bind(raw).returncode, 0)
        with self.assertRaisesRegex(ValueError, "base: the pinned Engine no longer"):
            check_table_unread(self.bind(raw), "base")

    def test_a_reader_that_knows_the_table_ends_the_unqualified_list(self):
        requests = frozen_provided()
        reports = {
            case: error(REFUSALS[case])
            if case in REFUSALS
            else completed(provided_result(case))
            for case in requests
        }
        self.stand_in(reports, known=True)
        for case, raw in requests.items():
            with self.subTest(case=case):
                process = self.bind(raw)
                # What the qualification will compare once an Engine reads the table.
                if case in REFUSALS:
                    check_cli(process, error=("invalid-request", REFUSALS[case]))
                else:
                    check_cli(process, provided_result(case))
                if REFUSALS.get(case) == "unknown":
                    continue  # The same refusal for another cause. The other cases tell.
                with self.assertRaisesRegex(
                    ValueError, "no longer refuses the provided"
                ):
                    check_table_unread(process, case)

    def test_any_other_refusal_ends_them_too(self):
        # A new index moves `index_sha256` in every request, so such an Engine may refuse the
        # frozen bytes before anyone re-freezes them.
        raw = frozen_provided()["continuity"]
        for detail in ("mismatch", "malformed", "duplicate", "dangling"):
            self.stand_in({"continuity": error(detail)}, known=True)
            with self.assertRaisesRegex(ValueError, "no longer refuses the provided"):
                check_table_unread(self.bind(raw), "continuity")


class BindingQualification(unittest.TestCase):
    def test_traversal_requires_each_named_pass_even_on_successful_exit(self):
        passes = [f"test equipment::tests::{name} ... ok" for name in CONTROLS]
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

"""Compare pinned offline binding with the independently frozen Library answers.

The Engine gets the frozen bytes of every request as they are.
"""

import json
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.lint.tests.binding_index import pinned_equipment
from tools.lint.tests.binding_inputs import (
    OCE,
    committed_subject,
    detached,
    inventory,
)
from tools.lint.tests.binding_literals import (
    ROOT,
    digest,
    encoded,
    read_json,
    unique,
)
from tools.lint.tests.binding_locks import fixture_files, listing
from tools.lint.tests.binding_private_provided import (
    REFUSALS,
    frozen_provided_answers,
)
from tools.lint.tests.binding_private_sites import frozen_answers
from tools.lint.tests.binding_private_synthetic import synthetic_result
from tools.lint.tests.binding_provided import frozen_provided, subject_file
from tools.lint.tests.binding_sites import REQUESTS_SHA256, frozen_requests
from tools.lint.tests.binding_synthetic import CASES
from tools.lint.tests.binding_traversal import engine_tests
from tools.lint.tests.test_binding_evidence import compare

TOTALS = {
    # scenarios, decisions, determinate, provided, insufficient, incompatible, ambiguous, plans
    "fault": (141, 375, 201, 0, 174, 0, 0, 45),
    "routine": (2, 9, 0, 0, 9, 0, 0, 0),
    "site controls": (22, 74, 39, 0, 26, 7, 2, 2),
    "detached controls": (88, 115, 27, 0, 41, 47, 0, 20),
    "provided controls": (28, 29, 1, 5, 11, 12, 0, 5),
}
REFUSED = {"malformed": 6, "duplicate": 6, "unknown": 1, "dangling": 1}

RESOLVED = ("determinate", "provided")
# Every file of the fixture. It moves with each entry of the README too.
FIXTURE_LISTING_SHA256 = (
    "c449e0348476726a7e35c4b80e9f86be076b6075a6f8df2be173c35205d71077"
)


def invoke(scratch, raw, subject, index):
    # Only public bytes cross this boundary; the CLI runs in an empty scratch tree.
    (scratch / "request.json").write_bytes(raw)
    return subprocess.run(
        [OCE, "bind", "request.json", "--subject", subject, "--index", index, "--json"],
        cwd=scratch,
        stdout=subprocess.PIPE,
        check=False,
    )


def check_cli(process, expected=None, *, error=None):
    """Require one complete result or an atomic error, including exit and findings."""
    report = json.loads(process.stdout, object_pairs_hook=unique)
    envelope: dict = {
        "tool": "oce",
        "schema": "oce-report/1",
        "input": "request.json",
        "command": "bind",
        "ok": False,
        "findings": [],
        "errors": [],
    }
    if error is not None:
        code, detail = error
        envelope["errors"] = [{"code": code, "detail": detail, "span": None}]
        status = 2
    elif expected is None:
        raise ValueError("missing reviewed result")
    else:
        compare(expected, report["result"])
        envelope.update(
            result=expected,
            ok=expected["eligible"],
            findings=[
                {
                    "code": "binding-refused",
                    "detail": r["decision"],
                    "origin": "engine",
                    "severity": "error",
                    "span": None,
                    "subject": r["input"],
                }
                for r in expected["rows"]
                if r["decision"] not in RESOLVED
            ],
        )
        status = 0 if expected["eligible"] else 1
    expected_stdout = (
        json.dumps(envelope, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode("utf-8")
    if process.returncode != status or process.stdout != expected_stdout:
        raise ValueError(
            f"unexpected bind exit {process.returncode} or envelope: {report}"
        )
    return report.get("result")


def permute(raw):
    request = json.loads(raw)
    for rows in [request["triples"], *request["host"].values(), request["proposals"]]:
        rows.reverse()
    return encoded(request)


def invalid_controls(scratch, raw, subject, index):
    request = json.loads(raw)
    alternate = scratch / "untrusted.json"
    hierarchy = json.loads(index.read_bytes())
    hierarchy["edges"].pop()
    alternate.write_bytes(encoded(hierarchy))
    changed = encoded(dict(request, index_sha256=digest(alternate.read_bytes())))
    for data, supplied, detail in (
        (changed, alternate, "mismatch"),
        (b'{"schema":"oce/bind/v1",' + raw[1:], index, "duplicate"),
    ):
        check_cli(
            invoke(scratch, data, subject, supplied), error=("invalid-request", detail)
        )
    untabled = {k: v for k, v in request["host"].items() if k != "provided"}
    methodless = dict(request["host"], methods=[])
    for host, detail in ((untabled, "malformed"), (methodless, "dangling")):
        check_cli(
            invoke(scratch, encoded(dict(request, host=host)), subject, index),
            error=("invalid-request", detail),
        )


def enum_reports(output):
    """The closed enum catalog has no public Mode. Accept only the private seam."""
    reports = []
    for line in output.splitlines():
        if b"BEGIN_BIND_RESULT" in line or b"END_BIND_RESULT" in line:
            if not line.startswith(b"BEGIN_BIND_RESULT ") or not line.endswith(
                b" END_BIND_RESULT"
            ):
                raise ValueError("partial native report")
            result = json.loads(
                line.split(b" ", 1)[1].rsplit(b" ", 1)[0], object_pairs_hook=unique
            )
            reports.append((result["scenario"], result))
    actual = unique(reports)
    if (
        actual.keys()
        != {case for case, (model, *_) in CASES.items() if model == "native"}
        or len(actual) != 3
    ):
        raise ValueError("unexpected native report set")
    return actual


def native():
    # Run only after the standalone Engine build/test steps release their Cargo locks.
    return enum_reports(engine_tests("detached_native_enum_reports", "--nocapture"))


def summary(groups):
    lines = []
    for label, totals in TOTALS.items():
        reports = groups[label]
        counts = Counter(row["decision"] for r in reports for row in r["rows"])
        observed = (
            len(reports),
            counts.total(),
            counts["determinate"],
            counts["provided"],
            counts["insufficient"],
            counts["incompatible"],
            counts["ambiguous"],
            sum(r["eligible"] for r in reports),
        )
        if observed != totals:
            raise ValueError(f"{label}: {observed} != {totals}")
        lines.append(
            (
                "bind "
                + label
                + ": {} cases, {} inputs: {} determinate, {} provided, {} insufficient, "
                "{} incompatible, {} ambiguous; {} eligible plans"
            ).format(*observed)
        )
    return "\n".join(lines) + "\n"


def provided_controls(scratch, commit, index):
    """Return the Engine's results for the `provided` controls, and the refusals by detail."""
    requests = frozen_provided()
    answers = frozen_provided_answers(requests)
    reports, refused, checked = [], Counter(), set()
    for case, raw in requests.items():
        try:
            subject = subject_file(case)
            if subject not in checked:
                stem = subject.name.removesuffix(".cxf.jsonld")
                committed_subject(stem, commit, scratch)
                inventory(subject, json.loads(raw))
                checked.add(subject)
            for data in (raw, permute(raw)):
                process = invoke(scratch, data, subject, index)
                if case in REFUSALS:
                    check_cli(process, error=("invalid-request", REFUSALS[case]))
                else:
                    result = check_cli(process, answers[case]["result"])
            if case in REFUSALS:
                refused[REFUSALS[case]] += 1
            else:
                reports.append(result)
        except Exception as exc:
            raise ValueError(f"{case}: {exc}") from exc
    if refused != REFUSED:
        raise ValueError(f"provided controls refused: {refused} != {REFUSED}")
    return reports, refused


def prove(scratch):
    # Raw files at the independent freeze, including commissioning text and
    # private transcriptions. The verify job need only check out its own HEAD.
    if digest(listing(ROOT, fixture_files(ROOT))) != FIXTURE_LISTING_SHA256:
        raise ValueError(
            "binding fixture bytes differ from the independent freeze; when only its README"
            " changed, run python3 tools/update_digests.py --write"
        )
    index = scratch / "equipment.json"
    index.write_bytes(pinned_equipment())
    requests = frozen_requests(index.read_bytes())
    answers = frozen_answers(requests)
    registry = unique((r["id"], r) for r in read_json("registry.json")["bundles"])
    if {b for b, s in requests if s == "base"} != registry.keys():
        raise ValueError("baseline coverage differs")
    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    groups = {label: [] for label in TOTALS}
    verified = {}
    enums = native()

    def wire(subject, raw, expected):
        if digest(subject.read_bytes()) != json.loads(raw)["cxf_sha256"]:
            raise ValueError(f"{subject}: wrong raw digest")
        actual = check_cli(invoke(scratch, raw, subject, index), expected)
        check_cli(invoke(scratch, permute(raw), subject, index), expected)
        return actual

    for key, raw in requests.items():
        bundle, scenario = key
        entry = registry[bundle]
        subject = ROOT / entry["path"] / "graph.cxf.jsonld"
        label = entry["kind"] if scenario == "base" else "site controls"
        try:
            if scenario == "base":
                inventory(subject, json.loads(raw))
            expected = json.loads(answers[key])["result"]
            groups[label].append(wire(subject, raw, expected))
        except Exception as exc:
            raise ValueError(f"{key}: {exc}") from exc
    for case in CASES:
        try:
            expected = synthetic_result(case)
            if case in enums:
                actual = enums[case]
                compare(expected, actual)
            else:
                subject, raw = detached(case, commit, scratch, verified)
                actual = wire(subject, raw, expected)
                if case == "mixed-maximum":
                    invalid_controls(scratch, raw, subject, index)
                if case == "dissent":
                    # Real, committed bytes at the same root and computation ID.
                    # The request still cites the subject with the dissenting record.
                    check_cli(
                        invoke(
                            scratch, raw, subject.with_name("fan.cxf.jsonld"), index
                        ),
                        error=("invalid-request", "mismatch"),
                    )
            groups["detached controls"].append(actual)
        except Exception as exc:
            raise ValueError(f"{case}: {exc}") from exc
    if len(verified) != 23:
        raise ValueError("unexpected detached subject count")
    fan = [
        verified[k]
        for k in ("fan", "opaque", "dissent", "conflict", "tentative", "selector")
    ]
    if len({v.sha for v in fan}) != len(fan) or len({v.content for v in fan}) != 1:
        raise ValueError(
            "record mutations must change bytes at equal computation identity"
        )
    groups["provided controls"], refused = provided_controls(scratch, commit, index)
    return (
        summary(groups)
        + f"bind provided controls refused whole: {refused.total()} requests: "
        + ", ".join(f"{n} {detail}" for detail, n in refused.items())
        + f"\nbind requests, as frozen: sha256 {REQUESTS_SHA256}\n"
    )


if __name__ == "__main__":
    report = ROOT / "target/gate/binding-qualification.txt"
    report.unlink(missing_ok=True)
    with TemporaryDirectory() as temp:
        text = prove(Path(temp))
    report.write_text(text)
    print(text, end="")

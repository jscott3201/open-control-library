"""Complete replacement rows for site controls. Other rows are literal baseline copies."""

import json

from tools.lint.tests.binding_literals import SITE, TERMS, digest, encoded, rows, unique
from tools.lint.tests.binding_private import ANSWERS, result
from tools.lint.tests.binding_sites import check_requests

ENVELOPES_SHA256 = "7e926270424c7d20a95b2869e14e5988c706f23116bba77fd6919a69ca7da2b8"


def replacement(report, key, candidates, decision, winner, reasons, facts):
    path = TERMS[key].subject(report["bundle"])
    [row] = [r for r in report["rows"] if r["input"] == path]
    row.update(
        candidates=[]
        if candidates == "-"
        else [SITE + c for c in candidates.split(",")],
        decision=decision,
        selected=None if winner == "-" else {"point": SITE + winner},
        reasons=[
            [code, SITE + x if x else None]
            for code, _, x in (reason.partition(":") for reason in reasons.split(","))
        ],
        facts=facts.split(","),
    )


def site_results():
    for case, *fields in rows("private/fan.txt"):
        report = result("AHU-0031")
        report["scenario"] = case
        replacement(report, "9", *fields)
        yield case, report
    for case, decision, winner, reasons, witnesses in (
        (
            "zone-damper",
            "determinate",
            "166",
            "unique:166",
            "A,av,d166,index:414,t166,ta,tv,u166,v166",
        ),
        (
            "fan-damper",
            "incompatible",
            "-",
            "wrong-equipment:166",
            "A,av,d166,index:168,index:193,index:360,t166,ta,tv,u166,v166",
        ),
    ):
        report = result("VAV-0005")
        report.update(scenario=case, eligible=case == "zone-damper")
        replacement(report, "166", "166", decision, winner, reasons, witnesses)
        report["rows"][0]["sources"] = ["c", "d", "g", "stroke"]
        yield case, report
    report = result("HW-0003")
    report.update(scenario="feeds-loop", eligible=True)
    replacement(
        report,
        "88",
        "88",
        "determinate",
        "88",
        "unique:88",
        "A,L,d88,t88,ta,tw,u88,w88,wl",
    )
    yield "feeds-loop", report
    report = result("HW-0003")
    report.update(scenario="opposed-feeds", eligible=False)
    replacement(
        report,
        "88",
        "88",
        "insufficient",
        "-",
        "fact-conflict:88",
        "A,L,d88,servw,t88,ta,tw,u88,w88,wl",
    )
    yield "opposed-feeds", report
    for case, decision, reasons, witnesses in (
        (
            "unserved",
            "incompatible",
            "wrong-service:88",
            "A,L,d88,servw,t88,ta,tw,u88,w88",
        ),
        (
            "unknown-service",
            "insufficient",
            "missing-service:88",
            "A,L,d88,t88,ta,tw,u88,w88",
        ),
    ):
        report = result("HW-0003")
        report.update(scenario=case, eligible=False)
        replacement(report, "88", "88", decision, "-", reasons, witnesses)
        yield case, report
    report = result("AHU-0040")
    report.update(scenario="denied", eligible=False)
    paired = "A,af,d27,d9,f27,f9,r,t27,t9,ta,tf,u27,u9,yes1"
    replacement(
        report,
        "27",
        "27",
        "incompatible",
        "-",
        "no-assignment:27,wrong-pair:27",
        paired,
    )
    replacement(
        report, "9", "9", "incompatible", "-", "no-assignment:9,wrong-pair:9", paired
    )
    yield "denied", report
    report = result("AHU-0040")
    report.update(scenario="uncommissioned", eligible=False)
    unpaired = "A,af,d27,d9,f27,f9,r,t27,t9,ta,tf,u27,u9"
    replacement(report, "27", "27", "insufficient", "-", "missing-pair:27", unpaired)
    replacement(report, "9", "9", "insufficient", "-", "missing-pair:9", unpaired)
    yield "uncommissioned", report


SITE_RESULTS = unique(site_results())


def check_answers(requests, envelopes):
    check_requests(requests)
    if requests.keys() != envelopes.keys():
        raise ValueError("answer keys differ")
    for key, raw in envelopes.items():
        envelope = json.loads(raw, object_pairs_hook=unique)
        body = envelope["result"]
        if key != (body["bundle"], body["scenario"]):
            raise ValueError("reassigned answer")
        if envelope["request_sha256"] != digest(requests[key]):
            raise ValueError("answer request digest mismatch")
    if digest(b"".join(envelopes[k] for k in sorted(envelopes))) != ENVELOPES_SHA256:
        raise ValueError(
            "frozen envelope digest mismatch; run python3 tools/update_digests.py --write"
        )


def frozen_answers(requests):
    """Wrap reviewed literals only after verifying the original request bytes."""
    check_requests(requests)
    bodies = [result(bundle) for bundle in ANSWERS]
    bodies.extend(SITE_RESULTS.values())
    indexed = unique(((r["bundle"], r["scenario"]), r) for r in bodies)
    envelopes = {
        key: encoded(
            {
                "schema": "ocl/binding-answers/v1",
                "request_sha256": digest(requests[key]),
                "result": body,
            }
        )
        for key, body in indexed.items()
    }
    check_answers(requests, envelopes)
    return envelopes

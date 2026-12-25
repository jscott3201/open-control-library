"""Requests with a row in the `provided` table. No dependency on private answers.

Each case is complete and frozen: subject, sources, host facts and index. The pinned Engine does
not read the table, so none of them is qualified on an Engine yet (fixture README, "Provided
controls"). They are never projected.
"""

from tools.lint.tests.binding_index import INDEX_SHA256
from tools.lint.tests.binding_literals import (
    BRICK,
    DATA,
    FIELDS,
    OCO,
    ROOT,
    SITE,
    TYPE,
    digest,
    encoded,
    iri,
    root,
    rows,
    unique,
)
from tools.lint.tests.binding_requests import ARRAYS
from tools.lint.tests.binding_synthetic import delivery, engineering

SUBJECTS_DIR = ROOT / "tools/lint/tests/binding_subjects"
TEXTS_FILE = DATA / "provided-commissioning.txt"
TEXTS = unique(
    line.split(" ", 1) for line in TEXTS_FILE.read_text(encoding="utf8").splitlines()
)
NOTATION = list(rows("provided.txt"))
SUBJECTS = unique((k, parts) for tag, k, *parts in NOTATION if tag == "subject")
CASES = unique((k, parts) for tag, k, *parts in NOTATION if tag == "case")
BUNDLE = "SYN-PROVIDED"
REQUESTS_SHA256 = "186ab9e5e05cdc2fdad52dbb30134dbd967b7adb2efb18e6f347491312c0bf71"


def subject_file(case):
    return SUBJECTS_DIR / f"provided-{CASES[case][0]}.cxf.jsonld"


def provided_request(case):
    """Expand one literal case. The row `px` is about the input `x` in every one."""
    subject, *edits = CASES[case]
    text, *uses = SUBJECTS[subject]
    prefix = root(BUNDLE)
    host = {name: [] for name in ARRAYS.split()}
    triples = []
    for token in uses:
        name, fields, quantity, scale, unit, scopes = token.split(":")
        host["uses"].append(
            [
                "u" + name,
                prefix + "." + name,
                *[None if s == "-" else s for s in scopes],
                [FIELDS["cesuqd".index(f)] for f in fields],
                engineering(quantity, scale, unit, "-"),
                ["fixture", "g"],
                [] if quantity == "-" else ["fixture"],
                ["fixture"],
            ]
        )
        if "A" in scopes and not host["scope"]:
            unit_scope(host)
            triples.append(["tn", SITE + "n", TYPE, iri("Air_Handling_Unit")])
        if name == "s":
            triples.extend(
                [
                    ["tf", SITE + "f", TYPE, iri("Supply_Fan")],
                    ["nf", SITE + "n", BRICK + "hasPart", SITE + "f"],
                    ["ts", SITE + "s", TYPE, iri("Fan_On_Off_Status")],
                    ["fs", SITE + "f", BRICK + "hasPoint", SITE + "s"],
                ]
            )
            host["domains"].append(delivery("s", "proof"))
    host["provided"].append(
        ["px", prefix + ".x", ["computation", TEXTS[text]], ["fixture", "g"]]
    )
    request = {
        "schema": "oce/bind/v1",
        "scenario": case,
        "bundle": BUNDLE,
        "root": prefix,
        "cxf_sha256": digest(subject_file(case).read_bytes()),
        "index_sha256": INDEX_SHA256,
        "sources": [
            [name, path.relative_to(ROOT).as_posix(), digest(path.read_bytes())]
            for name, path in (("fixture", TEXTS_FILE), ("g", subject_file(case)))
        ],
        "triples": triples,
        "host": host,
        "proposals": [],
    }
    for edit in edits:
        change(edit, request)
    return request


def unit_scope(host):
    host["scope"].append(["A", "unit", SITE + "n"])


def change(edit, request):
    """Add or replace only what the case is about: the row `px`, or the use of its input."""
    op, _, arg = edit.partition(":")
    host = request["host"]
    [row] = host["provided"]
    path = row[1]
    if op == "-":
        return
    if op == "hits":
        # Everything that discovery would find and accept for the input.
        request["triples"].extend(
            [
                ["tx", SITE + "x", TYPE, OCO + "SoftwareSignal"],
                ["nx", SITE + "n", BRICK + "hasPoint", SITE + "x"],
            ]
        )
        host["domains"].append(delivery("x", "proof"))
    elif op in ("quantity", "scale"):
        # A requirement of the use and its citation, or neither.
        slot = ("quantity", "scale").index(op)
        [use] = [use for use in host["uses"] if use[1] == path]
        use[6][slot] = None if arg == "-" else arg
        use[8 + slot] = [] if arg == "-" else ["fixture"]
    elif op == "id":
        row[0] = arg
    elif op == "cited-twice":
        row[3].append("g")
    elif op == "text":
        row[2][1] = "" if arg == "-" else TEXTS[arg]
    elif op == "function":
        row[2] = ["function", OCO + "ExpectedOperatingMode"]
    elif op == "uncited":
        row[3].clear()
    elif op == "undeclared":
        row[1] = request["root"] + ".y"
    elif op == "again":
        host["provided"].append(["py", *row[1:]])
    elif op == "proposal":
        request["proposals"].append([path, []])
    elif op in ("method", "recipe"):
        host["methods"].append(
            ["method", path, row[2], False, [["host", "none", []]], ["fixture"]]
        )
        if op == "recipe":
            unit_scope(host)
            host["derivations"].append(
                [
                    "recipe",
                    SITE + "x",
                    "A",
                    "method",
                    None,
                    [[None, "host", "none", []]],
                    ["fixture"],
                ]
            )
    elif op == "constraint":
        inputs = [use[1] for use in host["uses"]]
        host["constraints"].append(["r", arg, "A", inputs, ["fixture"]])
    else:
        raise ValueError(edit)


def frozen_provided():
    """Return the exact public bytes of every case, under their own lock."""
    requests = {case: encoded(provided_request(case)) for case in CASES}
    if digest(b"".join(requests[k] for k in sorted(requests))) != REQUESTS_SHA256:
        raise ValueError("provided request digest mismatch")
    return requests

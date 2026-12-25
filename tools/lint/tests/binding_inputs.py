"""Qualify public subject bytes and inventory before binding. No answer imports."""

import json
import subprocess
from pathlib import Path
from typing import NamedTuple

from tools.lint.tests.binding_index import INDEX_SHA256, checked
from tools.lint.tests.binding_literals import (
    DATA,
    OCO,
    ROOT,
    SCALES,
    digest,
    encoded,
    iri,
    unique,
)
from tools.lint.tests.binding_synthetic import (
    BOUNDS,
    DECLARATIONS,
    POLICY,
    SUBJECTS,
    synthetic,
)
from tools.lint.tests.semantic_exchange import PROPERTY, records

OCE = ROOT / "target/gate/oce-tools/bin/oce"
SUBJECTS_DIR = Path(__file__).parent / "binding_subjects"
COMMISSION = DATA / "commissioning.txt"
COMMISSION_SHA256 = "f0ae3d40d6ee2a3ead49449b59a37aa294f1a91f5cc427aa71c302557d033aef"


class VerifiedSubject(NamedTuple):
    identity: tuple
    sha: str
    content: str


def inventory(subject, request):
    """Count exact required paths, not listed points or individual block sinks."""
    doc = json.loads(
        subprocess.check_output([OCE, "doc", "--json", "--from", "cxf", subject]),
        object_pairs_hook=unique,
    )
    uses = unique((u[1], u) for u in request["host"]["uses"])
    keys = unique((k["path"], k) for k in doc["keys"] if k["required"])
    declarations = unique(
        (d["path"], d) for d in doc["declarations"] if d["direction"] == "in"
    )
    if (
        doc["ok"] is not True
        or doc["root"] != request["root"]
        or doc["counts"]["required_inputs"] != len(uses)
        or keys.keys() != uses.keys()
        or declarations.keys() != uses.keys()
        or any(
            k["direction"] != "in" or k["declaration"] is not True
            for k in keys.values()
        )
        or any(d["listed"] is not False for d in declarations.values())
    ):
        raise ValueError(f"{subject}: required unlisted input mismatch")
    return doc["content_id"], declarations


def check_record(token, name, record):
    """Check every literal in order against public declarations and commissioning."""
    if token == "opaque":
        if record != ("OCL-Output", "1", "text/plain", "synthetic"):
            raise ValueError("wrong opaque record")
        return
    cls, equipment, selector, scale, method = DECLARATIONS[token[1:]]
    expected = {"name": name, "class": iri(cls)}
    if token[0] != "U":
        expected["provisional"] = {"C": False, "T": True}[token[0]]
    if equipment != "-":
        expected["equipment"] = iri(equipment)
    if selector.startswith(":"):
        role = selector[1:]
        expected["role"] = {
            "name": role,
            "binds": POLICY["process-role" if role == "process" else role],
        }
    elif selector != "-":
        expected["component"] = iri(selector[1:])
        expected["relation"] = {"+": "part", "=": "own equipment"}[selector[0]]
    if scale != "-":
        source, unit = SCALES[scale]
        expected["sourceUnit"] = source
        if unit is not None:
            expected["unit"] = unit
    if method != "-":
        fn, *inputs = method.split(",")
        technique = (
            {"computation": POLICY[fn[1:]]}
            if fn.startswith(":")
            else {"function": OCO + fn}
        )
        expected["derivation"] = {**technique, "inputs": [iri(i) for i in inputs]}
    if record[:3] != ("OCE-Point", "1", "application/json") or encoded(
        json.loads(record[3], object_pairs_hook=unique)
    ) != encoded(expected):
        raise ValueError(f"{name}: wrong record {token}")


def check_declarations(data, root, declarations, inventory_rows):
    """Inspect flat emission literals and effective native bounds, never graph logic."""
    nodes = unique(
        (n["@id"], n) for n in json.loads(data, object_pairs_hook=unique)["@graph"]
    )
    paths = [root + "." + name for name in declarations]
    if nodes[root]["S231:hasInput"] != [{"@id": p} for p in paths]:
        raise ValueError(f"{root}: unexpected inputs")
    for name, path in zip(declarations, paths, strict=True):
        kind, lo, hi, quantity, unit, *tokens = SUBJECTS[declarations[name]]
        node = nodes[path]
        domain = {"kind": kind}
        if kind == "Real":
            domain.update(min=BOUNDS.get(lo), max=BOUNDS.get(hi))
        elif kind == "Integer":
            domain.update(min=lo, max=hi)
        for field, value in (("S231:min", lo), ("S231:max", hi)):
            if value == "-":
                if field in node:
                    raise ValueError(f"{path}: unexpected {field}")
                continue
            bound = (
                int(value)
                if kind == "Integer"
                else {
                    "@type": "http://www.w3.org/2001/XMLSchema#double",
                    "@value": str(float(value)),
                }
            )
            if encoded(node[field]) != encoded(bound):
                raise ValueError(f"{path}: wrong {field}")
        if (
            node["S231:isOfDataType"] != {"@id": "S231:" + kind}
            or node["@type"] != "S231:" + kind + "Input"
            or node.get("S231:quantity", "-") != quantity
            or node.get("S231:unit", "-") != unit
            or encoded(inventory_rows[path]["domain"]) != encoded(domain)
        ):
            raise ValueError(f"{path}: declaration or native bounds differ")
        for token, record in zip(tokens, records(node[PROPERTY]), strict=True):
            check_record(token, name, record)


def committed_subject(stem, commit, scratch):
    """Require one graph from a fresh emission, the checkout and the checked-out commit."""
    subject = SUBJECTS_DIR / (stem + ".cxf.jsonld")
    emitted = scratch / subject.name
    subprocess.run(
        [
            OCE,
            "emit",
            SUBJECTS_DIR / (stem + ".oce"),
            "--namespace",
            "urn:open-control-library:bundle:",
            "-o",
            emitted,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    path = subject.relative_to(ROOT).as_posix()
    raw = subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=ROOT)
    if raw != emitted.read_bytes() or raw != subject.read_bytes():
        raise ValueError(f"{path}: commit, checkout and fresh emission disagree")
    return raw


def detached(case, commit, scratch, verified):
    checked(COMMISSION, COMMISSION_SHA256)
    request = synthetic(case)
    declarations = request.pop("declarations")
    stem = "-".join(declarations.values())
    identity = (
        commit,
        request["root"],
        tuple(declarations.items()),
        tuple(use[1] for use in request["host"]["uses"]),
    )
    subject = SUBJECTS_DIR / (stem + ".cxf.jsonld")
    path = subject.relative_to(ROOT).as_posix()
    if stem in verified:
        if verified[stem].identity != identity:
            raise ValueError(f"{stem}: detached subject identity collision")
    else:
        raw = committed_subject(stem, commit, scratch)
        content, inputs = inventory(subject, request)
        check_declarations(raw, request["root"], declarations, inputs)
        verified[stem] = VerifiedSubject(identity, digest(raw), content)
    sha = verified[stem].sha
    request.update(
        schema="oce/bind/v1",
        cxf_sha256=sha,
        index_sha256=INDEX_SHA256,
        sources=[
            ["fixture", COMMISSION.relative_to(ROOT).as_posix(), COMMISSION_SHA256],
            ["g", path, sha],
        ],
    )
    return subject, encoded(request)

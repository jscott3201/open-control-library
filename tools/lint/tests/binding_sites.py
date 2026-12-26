"""Independent request edits for real, unchanged subjects. Reset for every case."""

import json

from tools.lint.tests.binding_index import INDEX_SHA256, verify_index
from tools.lint.tests.binding_literals import (
    BRICK,
    SITE,
    TERMS,
    TYPE,
    digest,
    encoded,
    iri,
    unique,
)
from tools.lint.tests.binding_requests import REQUESTS, domain, request

# The frozen bytes, with their empty `provided` table. The pinned Engine reads a projection,
# whose digest is `binding_projection.ENGINE_READS_SHA256`.
REQUESTS_SHA256 = "7168decd249489bf04be3af5f1944a0b07f64d2656242167c21bc3480919d895"


def check_requests(requests):
    """Bind exact original bytes to each key, independent of the answer book."""
    for key, raw in requests.items():
        req = json.loads(raw, object_pairs_hook=unique)
        if key != (req["bundle"], req["scenario"]):
            raise ValueError("reassigned request")
        if req["index_sha256"] != INDEX_SHA256:
            raise ValueError("request index mismatch")
        if raw != encoded(req):
            raise ValueError("noncanonical request bytes")
    if digest(b"".join(requests[k] for k in sorted(requests))) != REQUESTS_SHA256:
        raise ValueError("frozen request digest mismatch")


def frozen_requests(index_bytes):
    """Return the complete, verified public byte set. No private imports."""
    verify_index(index_bytes)
    requests = [request(bundle) for bundle in REQUESTS]
    requests.extend(fan_site(case) for case in FAN_CASES)
    requests.extend(other_sites())
    raw = unique(((r["bundle"], r["scenario"]), encoded(r)) for r in requests)
    check_requests(raw)
    return raw


FAN = "AHU-0031"
FAN_CASES = (
    "tie",
    "real",
    "part",
    "omit",
    "wrong-propose",
    "wrong-discover",
    "sub-propose",
    "sub-discover",
    "foreign",
    "missing-domain",
    "conflict",
    "unknown-rival",
    "tie-unknown",
    "empty-proposal",
)


def fan_site(case):
    req = request(FAN)
    req["scenario"] = case
    triples = req["triples"]
    domains = req["host"]["domains"]
    ds = next(row for row in domains if row[0] == "ds")
    if case in ("tie", "foreign", "unknown-rival", "tie-unknown"):
        owner = "f2" if case == "foreign" else "f"
        triples.extend(
            [
                ["fs2", SITE + owner, BRICK + "hasPoint", SITE + "s2"],
                ["ts2", SITE + "s2", TYPE, iri("Fan_On_Off_Status")],
            ]
        )
        if case == "foreign":
            triples.extend(
                [
                    ["tf2", SITE + "f2", TYPE, iri("Supply_Fan")],
                    ["bf2", SITE + "b", BRICK + "hasPart", SITE + "f2"],
                    ["tb", SITE + "b", TYPE, iri("Air_Handling_Unit")],
                ]
            )
        if case != "unknown-rival":
            domains.append(["ds2", SITE + "s2", *ds[2:]])
        if case == "tie-unknown":
            triples.extend(
                [
                    ["fs3", SITE + "f", BRICK + "hasPoint", SITE + "s3"],
                    ["ts3", SITE + "s3", TYPE, iri("Fan_On_Off_Status")],
                ]
            )
    elif case == "real":
        ds[2] = domain("Pa")
    elif case == "part":
        triples[:] = [r for r in triples if r[0] != "af"]
    elif case in ("omit", "missing-domain"):
        domains.remove(ds)
        if case == "omit":
            triples[:] = [r for r in triples if r[0] not in ("fs", "ts")]
    elif case == "conflict":
        domains.append(["dsBad", SITE + "s", domain("Pa"), ds[3]])
    elif case == "empty-proposal":
        req["proposals"] = [[TERMS["9"].subject(FAN), []]]
    elif case in FAN_CASES:
        ts = next(row for row in triples if row[0] == "ts")
        ts[3] = (
            SITE + "StrictFanProof"
            if case.startswith("sub")
            else iri("Start_Stop_Command")
        )
        if case.endswith("propose"):
            req["proposals"] = [[TERMS["9"].subject(FAN), [SITE + "s"]]]
    else:
        raise KeyError(case)
    return req


def other_sites():
    for case, class_name in (
        ("zone-damper", "Zone_Damper"),
        ("fan-damper", "Supply_Fan"),
    ):
        # Additional synthetic commissioning requirement, not a card claim.
        req = request("VAV-0005")
        req["scenario"] = case
        req["sources"].append(
            [
                "stroke",
                "third_party/Brick.ttl",
                "f665c93e5426a66257a8f34173ceb87a4674b9b15286e0390a5a61cfb905f8a9",
            ]
        )
        use = req["host"]["uses"][0]
        use[6][0] = "dimensionless"
        use[7].append("stroke")
        use[8] = ["stroke"]
        next(t for t in req["triples"] if t[0] == "tv")[3] = iri(class_name)
        yield req
    for case in ("feeds-loop", "opposed-feeds"):
        req = request("HW-0003")
        req["scenario"] = case
        req["triples"].append(["wl", SITE + "w", BRICK + "feeds", SITE + "l"])
        if case == "feeds-loop":
            req["host"]["service"].clear()
        else:
            req["host"]["service"][0][3] = False
        yield req
    for case, service in (("unserved", False), ("unknown-service", None)):
        req = request("HW-0003")
        req["scenario"] = case
        if service is None:
            req["host"]["service"].clear()
        else:
            req["host"]["service"][0][3] = service
        yield req
    for case, proof in (("denied", False), ("uncommissioned", None)):
        req = request("AHU-0040")
        req["scenario"] = case
        if proof is None:
            req["host"]["pairings"].clear()
        else:
            req["host"]["pairings"][0][3] = proof
        yield req

"""Independent request edits for real, unchanged subjects. Reset for every case."""

from tools.lint.tests.binding_literals import BRICK, SITE, TERMS, TYPE, iri
from tools.lint.tests.binding_requests import domain, request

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


def fan_site(case, index):
    req = request(FAN, index)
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


def other_sites(index):
    for case, class_name in (
        ("zone-damper", "Zone_Damper"),
        ("fan-damper", "Supply_Fan"),
    ):
        # VAV-0005 card, min_oscillation_amplitude and Detection Logic:
        # relative stroke (a 10% peak-to-peak swing about mean position
        # corresponds to +/-5 points). Explicit additional card citation.
        req = request("VAV-0005", index)
        req["scenario"] = case
        req["host"]["uses"][0][6][0] = "dimensionless"
        req["host"]["uses"][0][8] = ["c"]
        next(t for t in req["triples"] if t[0] == "tv")[3] = iri(class_name)
        yield req
    for case, service in (("unserved", False), ("unknown-service", None)):
        req = request("HW-0003", index)
        req["scenario"] = case
        if service is None:
            req["host"]["service"].clear()
        else:
            req["host"]["service"][0][3] = service
        yield req
    for case, proof in (("denied", False), ("uncommissioned", None)):
        req = request("AHU-0039", index)
        req["scenario"] = case
        if proof is None:
            req["host"]["pairings"].clear()
        else:
            req["host"]["pairings"][0][3] = proof
        yield req

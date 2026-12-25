"""Check the hand-written `provided` answers against the exchange, without an Engine.

No Engine reads the table yet, so nothing else would catch a wrong expected answer. `review`
reads the frozen request and the raw records of its committed subject, and applies the section
"Inputs that the host provides" of `docs/design/binding-exchange.md` to them, with the edges of
the reviewed index. It imports no answer. It judges only an input that has a row in the table:
every other input is the pinned Engine's to decide. It goes when an Engine qualifies these cases.
"""

import json

from tools.lint.tests.binding_literals import FIELDS, OCO, unique
from tools.lint.tests.semantic_exchange import PROPERTY, records

SOFTWARE = OCO + "SoftwareSignal"
DERIVED = OCO + "DerivedSignal"
PRIORITY = ("malformed", "duplicate", "unknown", "dangling")


def refusal(request):
    """Return the detail of the read-time refusal that the table causes, or None."""
    host = request["host"]
    inputs = {use[1] for use in host["uses"]}
    sources = {source[0] for source in request["sources"]}
    constrained = {path for row in host["constraints"] for path in row[3]}
    taken = [row[0] for row in request["proposals"]] + [r[1] for r in host["methods"]]
    named = [row[1] for row in host["provided"]]
    tables = [request["sources"], request["triples"], *host.values()]
    ids = [row[0] for table in tables for row in table]
    found = set()
    for key, path, (tag, text), citations in host["provided"]:
        if not text or not citations or path in constrained:
            found.add("malformed")
        if named.count(path) > 1 or path in taken:
            found.add("duplicate")
        if ids.count(key) > 1 or len(citations) > len(set(citations)):
            found.add("duplicate")
        if tag != "computation":
            found.add("unknown")
        if path not in inputs or not sources.issuperset(citations):
            found.add("dangling")
    return next((detail for detail in PRIORITY if detail in found), None)


def declared(field, record):
    """Read one claim of one `OCE-Point/1` record in the form of the report."""
    if field == "selector":
        if role := record.get("role"):
            return {"kind": "role", **role}
        if component := record.get("component"):
            return {
                "kind": "component",
                "component": component,
                "relation": record["relation"],
            }
        if place := record.get("belonging"):
            return {"kind": "scope", "value": place}
        return None
    if field == "derivation":
        if method := record.get("derivation"):
            kind = "function" if "function" in method else "computation"
            return {"kind": kind, **method}
        return None
    value = record.get(field)
    return None if value is None else {"kind": "text", "value": value}


def point_records(node):
    return [
        (ordinal, json.loads(payload))
        for ordinal, (*kind, payload) in enumerate(records(node[PROPERTY]))
        if kind == ["OCE-Point", "1", "application/json"]
    ]


def evidence(points):
    """Return the six claims tuples, each confirmed value, and the reasons the claims give."""
    tuples, effective, gaps, dissent = [], {}, set(), set()
    for field in FIELDS:
        origins = []
        for ordinal, record in points:
            if (value := declared(field, record)) is not None:
                flag = record.get("provisional")
                origins.append([len(origins), ordinal, flag, value])
        confirmed = [origin for origin in origins if origin[2] is False]
        if any(origin[3] != confirmed[0][3] for origin in confirmed):
            gaps.add("claim-conflict")
            confirmed = []
        elif confirmed and any(origin[3] != confirmed[0][3] for origin in origins):
            dissent.add("tentative-dissent")
        elif not confirmed:
            gaps.update("provisional" if o[2] else "unspecified" for o in origins)
        index, ordinal, _, value = confirmed[0] if confirmed else [None] * 4
        tuples.append([field, index, ordinal, origins])
        effective[field] = value
    return tuples, effective, gaps, dissent


def software_chain(cls, edges):
    """Say whether a class passes, and name the index pairs that its row cites.

    The chain is the shortest, then the one with the smallest IRIs. A class that does not pass
    cites every pair reached. No chain starts at or passes DerivedSignal.
    """
    chains, reached = {cls: []}, []
    queue = [cls]
    for child in queue:
        if child in (SOFTWARE, DERIVED):
            continue
        for number, (start, parent) in enumerate(edges):
            if start == child:
                reached.append(f"index:{number}")
                if parent not in chains:
                    chains[parent] = [*chains[child], f"index:{number}"]
                    queue.append(parent)
    return SOFTWARE in chains, chains.get(SOFTWARE, reached)


def contradictory(node, use, effective):
    """Say whether the use, the graph and the confirmed claims require different values."""
    quantity, scale, unit = use[6][:3]
    claimed = {
        field: (effective[field] or {}).get("value") for field in ("sourceUnit", "unit")
    }
    return any(
        len({value for value in slot if value is not None}) > 1
        for slot in (
            (quantity, node.get("S231:quantity")),
            (scale, node.get("S231:unit"), claimed["sourceUnit"]),
            (unit, claimed["unit"]),
        )
    )


def provided_row(request, node, use, row, edges):
    """Apply the order of the exchange: claims, requirements, class, then derivation and role."""
    points = point_records(node)
    claims, effective, reasons, dissent = evidence(points)
    present = {field for field, *_, origins in claims if origins}
    if "class" not in present:
        reasons, dissent = {"no-confirmed-mapping"}, set()
    elif not present.issuperset([*use[5], "derivation"]):
        reasons.add("missing-claim")
    if not reasons:
        quantity, scale = use[6][:2]
        real = node["S231:isOfDataType"] == {"@id": "S231:Real"}
        if real and (quantity is None or not use[8]):
            reasons.add("missing-quantity-requirement")
        if real and (scale is None or not use[9]):
            reasons.add("missing-scale-requirement")
        if contradictory(node, use, effective):
            reasons.add("fact-conflict")
    decision, selected, pairs = "insufficient", None, []
    if not reasons:
        decision = "incompatible"
        passes, pairs = software_chain(effective["class"]["value"], edges)
        if not passes:
            reasons.add("wrong-class")
        else:
            if effective["derivation"] != {
                "kind": "computation",
                "computation": row[2][1],
                "inputs": [],
            }:
                reasons.add("wrong-derivation")
            if any("role" in record for _, record in points):
                reasons.add("has-role")
    if not reasons:
        reasons, decision, selected = (
            {"host-declared"},
            "provided",
            {"provided": row[0]},
        )
    host = request["host"]
    scopes = {scope[0]: scope[2] for scope in host["scope"]}
    facts = {
        use[0],
        row[0],
        *pairs,
        *(scope for scope in use[2:5] if scope is not None),
    }
    facts.update(
        triple[0]
        for triple in request["triples"]
        if use[2] is not None
        and triple[1] == scopes[use[2]]
        and triple[2].endswith("#type")
    )
    return {
        "input": use[1],
        "candidates": [],
        "leads": [],
        "decision": decision,
        "selected": selected,
        "reasons": [[code, None] for code in sorted(reasons | dissent)],
        "claims": claims,
        "facts": sorted(facts),
        "sources": sorted({*use[7], *row[3]}),
    }


def review(raw, subject, edges):
    """Return a refusal detail, or the reviewed row of each input the table names."""
    request = json.loads(raw)
    if detail := refusal(request):
        return detail
    nodes = unique((n["@id"], n) for n in json.loads(subject)["@graph"])
    uses = {use[1]: use for use in request["host"]["uses"]}
    return {
        row[1]: provided_row(request, nodes[row[1]], uses[row[1]], row, edges)
        for row in request["host"]["provided"]
    }

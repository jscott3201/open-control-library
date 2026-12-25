"""Check closed reference sets, without checking the semantics of any match."""

from tools.lint.tests.binding_literals import TYPE, unique


def check_references(req):
    host = req["host"]
    sources = (
        {"fixture", "g"}
        if "declarations" in req
        else set(unique((s[0], s) for s in req["sources"]))
    )
    unique(
        (r[0], r)
        for group in [req["triples"], *host.values(), [[s] for s in sources]]
        for r in group
    )
    scopes = {r[0] for r in host["scope"]}
    nodes = {r[2] for r in host["scope"]} | {r[1] for r in host["derivations"]}
    for _, subject, predicate, obj in req["triples"]:
        nodes.add(subject)
        if predicate != TYPE:
            nodes.add(obj)

    def refs(kind, allowed, values):
        for value in values:
            if value not in allowed:
                raise ValueError(f"dangling {kind}: {value}")

    inputs = unique((u[1], u) for u in host["uses"])
    if "declarations" in req:
        declared = {req["root"] + "." + key for key in req["declarations"]}
        refs("input", declared, inputs)
        refs("use", inputs, declared)
    for use in inputs.values():
        refs("scope", scopes, [s for s in use[2:5] if s is not None])
        refs("source", sources, use[7])
        refs("citation", use[7], use[8] + use[9])
    for path, points in req["proposals"]:
        refs("proposal", inputs, [path])
        refs("node", nodes, points)
    for _, point, _, _ in host["domains"]:
        refs("node", nodes, [point])
    constraints = {row[0]: row for row in host["constraints"]}
    for _, _, scope, paths, citations in constraints.values():
        refs("scope", scopes, [scope])
        refs("input", inputs, paths)
        refs("source", sources, citations)
    for _, constraint, points, _ in host["pairings"]:
        refs("constraint", constraints, [constraint])
        refs("node", nodes, points)
        if len(points) != len(constraints[constraint][3]):
            raise ValueError("pairing arity")
    for _, server, scope, _ in host["service"]:
        refs("node", nodes, [server])
        refs("scope", scopes, [scope])
    populations = {row[0] for row in host["populations"]}
    for _, scope, members in host["populations"]:
        refs("scope", scopes, [scope])
        refs("node", nodes, members)
    for _, population, member, _ in host["feedback"]:
        refs("population", populations, [population])
        refs("node", nodes, [member])
    methods = {row[0] for row in host["methods"]}
    for _, path, _, _, _, citations in host["methods"]:
        refs("input", inputs, [path])
        refs("source", sources, citations)
    for _, path, _, citations in host["provided"]:
        refs("provided input", inputs, [path])
        refs("source", sources, citations)
    for _, _, scope, method, population, groups, citations in host["derivations"]:
        refs("scope", scopes, [scope])
        refs("method", methods, [method])
        if population is not None:
            refs("population", populations, [population])
        refs("source", sources, citations)
        for member, _, _, points in groups:
            if member is not None:
                refs("node", nodes, [member])
            refs("node", nodes, points)

"""Check the reciprocal card, cluster and playbook indexes documented in SCHEMA.md."""

import json
import re
import sys
from pathlib import Path

import yaml


ROW = "| **Applies to** |"
ENTRY = re.compile(r"(CLU-[0-9]{2}|[A-Z]+-[0-9]{4})( \([^(),|]+\))?")
Edges = dict[tuple[str, str], str]


def applies_to(path: Path, lines: list[str]) -> tuple[int, dict[str, str]]:
    """Read direct IDs and their optional display labels; prose is not a binding."""
    rows = [n for n, line in enumerate(lines, 1) if line.startswith(ROW)]
    if len(rows) != 1:
        raise ValueError(f"{path}: expected one Applies to row, found {len(rows)}")
    number = rows[0]
    row = lines[number - 1].rstrip()
    if not row.endswith("|"):
        raise ValueError(f"{path}:{number}: incomplete Applies to row")
    entries = {}
    for item in row[len(ROW) : -1].split(","):
        match = ENTRY.fullmatch(item.strip())
        if not match:
            raise ValueError(f"{path}:{number}: invalid Applies to entry {item!r}")
        identifier, label = match.groups()
        if identifier in entries:
            raise ValueError(
                f"{path}:{number}: duplicate Applies to entry {identifier}"
            )
        entries[identifier] = label or ""
    return number, entries


def add_edge(edges: Edges, source: str, target: str, location: str) -> None:
    if (source, target) in edges:
        raise ValueError(f"{location}: duplicate binding {source} → {target}")
    edges[source, target] = location


def compare(forward: Edges, reverse: Edges, missing_from: str) -> list[str]:
    return [
        f"{forward[source, target]}: {source} → {target} missing from {missing_from}"
        for source, target in sorted(forward.keys() - reverse.keys())
    ]


def findings(repo: Path) -> list[str]:
    card_clusters: Edges = {}
    bound_guides: Edges = {}
    cluster_members: Edges = {}
    listed_in_guides: Edges = {}
    for path in sorted(repo.glob("faults/*/*/card.md")):
        _, front, _ = path.read_text(encoding="utf-8").split("---\n", 2)
        card = yaml.safe_load(front)
        for field, edges in (("clusters", card_clusters), ("playbooks", bound_guides)):
            entries = card.get(field, [])
            if not isinstance(entries, list) or not all(
                isinstance(e, str) for e in entries
            ):
                raise ValueError(f"{path}: {field} must be a list of IDs")
            if entries:
                # Line 1 is the opening YAML fence.
                number = next(
                    (
                        n
                        for n, line in enumerate(front.splitlines(), 2)
                        if line.startswith(field + ":")
                    ),
                    2,
                )
                for entry in entries:
                    add_edge(
                        edges,
                        path.parent.name,
                        entry,
                        f"{path.relative_to(repo)}:{number}",
                    )

    path = Path("clusters/clusters.json")
    text = (repo / path).read_text(encoding="utf-8")
    ids = set()
    for cluster in json.loads(text)["clusters"]:
        cid = cluster["id"]
        start = re.search(r'"id"\s*:\s*' + re.escape(json.dumps(cid)), text)
        number = text.count("\n", 0, start.start()) + 1 if start else 1
        location = f"{path}:{number}"
        if cid in ids:
            raise ValueError(f"{location}: duplicate cluster {cid}")
        ids.add(cid)
        for fault in [cluster["trigger"], *cluster["members"]]:
            add_edge(cluster_members, fault, cid, location)
        add_edge(bound_guides, cid, cluster["playbook"], location)

    for guide in sorted(repo.glob("playbooks/*.md")):
        path = guide.relative_to(repo)
        number, entries = applies_to(
            path, guide.read_text(encoding="utf-8").splitlines()
        )
        for identifier in entries:
            add_edge(listed_in_guides, identifier, guide.stem, f"{path}:{number}")

    return (
        compare(card_clusters, cluster_members, "cluster trigger/members")
        + compare(cluster_members, card_clusters, "card clusters")
        + compare(bound_guides, listed_in_guides, "playbook Applies to")
        + compare(listed_in_guides, bound_guides, "card or cluster playbook bindings")
    )


if __name__ == "__main__":
    try:
        errors = findings(Path(__file__).resolve().parents[2])
    except (KeyError, OSError, TypeError, ValueError, yaml.YAMLError) as exc:
        sys.exit(f"catalog lint: {exc}")
    if errors:
        sys.exit("\n".join(errors))
    print(
        "catalog lint: cluster membership and playbook bindings agree in both directions"
    )

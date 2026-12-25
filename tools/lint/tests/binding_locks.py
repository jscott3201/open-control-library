"""Measure the binding evidence locks of two Library trees for a re-pin (fixture README, "Re-pins").

    python3 tools/lint/tests/binding_locks.py BASE_ROOT BRANCH_ROOT

BASE_ROOT is an export of the base commit (`git archive <base> | tar -x -C DIR`, with the pinned
`target/ontology` copied in) and BRANCH_ROOT the branch checkout. Each tree is measured in its own
process, with its own code, and only the aggregate digest checks this script reports are
bypassed. The output gives each lock in each tree and every request, envelope and answer body
whose bytes differ, with the request fields and source tuples that moved. `requests` is the
digest of the frozen requests and `engine_reads` that of what the pinned Engine reads of them.
A lock that a tree does not have reads `absent`. It changes no file: it measures a difference,
and the re-pin entry is what records the reason for it.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

LOCKS = (
    "requests",
    "engine_reads",
    "envelopes",
    "baseline_requests",
    "baseline_answers",
    "provided_requests",
    "provided_answers",
    "registry",
    "fixture_listing",
)


def provided_locks(root: Path, requests: dict) -> dict:
    """Measure the locks of the `provided` table, each in a tree that has its module.

    The projection goes when the pinned Engine reads the table. The controls stay.
    """
    from tools.lint.tests.binding_literals import digest, encoded

    def joined(values):
        return digest(b"".join(values[k] for k in sorted(values)))

    locks = {}
    if (root / "tools/lint/tests/binding_projection.py").exists():
        from tools.lint.tests.binding_projection import engine_request

        locks["engine_reads"] = joined(
            {key: engine_request(raw) for key, raw in requests.items()}
        )
    if (root / "tools/lint/tests/binding_provided.py").exists():
        from tools.lint.tests.binding_private_provided import envelopes
        from tools.lint.tests.binding_provided import CASES, provided_request

        frozen = {case: encoded(provided_request(case)) for case in CASES}
        locks["provided_requests"] = joined(frozen)
        locks["provided_answers"] = joined(
            {case: encoded(body) for case, body in envelopes(frozen).items()}
        )
    return locks


def measure(root: Path) -> dict:
    sys.path.insert(0, str(root))
    os.chdir(root)
    from tools.lint.tests import binding_private_sites as answer_sites
    from tools.lint.tests import binding_sites as sites
    from tools.lint.tests.binding_index import pinned_equipment
    from tools.lint.tests.binding_literals import DATA, digest, encoded
    from tools.lint.tests.binding_private import ANSWERS, result
    from tools.lint.tests.binding_requests import REQUESTS, request

    built = [request(bundle) for bundle in REQUESTS]
    built += [sites.fan_site(case) for case in sites.FAN_CASES]
    built += list(sites.other_sites())
    raw = {(r["bundle"], r["scenario"]): encoded(r) for r in built}
    sites.REQUESTS_SHA256 = digest(b"".join(raw[k] for k in sorted(raw)))
    requests = sites.frozen_requests(pinned_equipment())
    bodies = [result(bundle) for bundle in ANSWERS]
    bodies += list(answer_sites.SITE_RESULTS.values())
    wrapped = {
        (b["bundle"], b["scenario"]): encoded(
            {
                "schema": "ocl/binding-answers/v1",
                "request_sha256": digest(requests[b["bundle"], b["scenario"]]),
                "result": b,
            }
        )
        for b in bodies
    }
    answer_sites.ENVELOPES_SHA256 = digest(b"".join(wrapped[k] for k in sorted(wrapped)))
    envelopes = answer_sites.frozen_answers(requests)
    listing = "".join(
        f"{digest(p.read_bytes())}  {p.relative_to(root).as_posix()}\n"
        for p in sorted(DATA.rglob("*"))
        if p.is_file()
    )

    def keyed(values):
        return {f"{bundle}|{scenario}": v for (bundle, scenario), v in values.items()}

    return {
        **provided_locks(root, requests),
        "requests": sites.REQUESTS_SHA256,
        "envelopes": answer_sites.ENVELOPES_SHA256,
        "baseline_requests": digest(
            b"".join(encoded(request(b)) for b in sorted(REQUESTS))
        ),
        "baseline_answers": digest(b"".join(encoded(result(b)) for b in sorted(ANSWERS))),
        "registry": digest((root / "registry.json").read_bytes()),
        "fixture_listing": digest(listing.encode()),
        "request": keyed({k: json.loads(v) for k, v in requests.items()}),
        "envelope": keyed({k: digest(v) for k, v in envelopes.items()}),
        "answer": keyed(
            {k: digest(encoded(json.loads(v)["result"])) for k, v in envelopes.items()}
        ),
    }


def run(root: str) -> dict:
    output = subprocess.run(
        [sys.executable, __file__, "--measure", str(Path(root).resolve())],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return json.loads(output)


def compare(base: dict, branch: dict) -> list[str]:
    lines = []
    for lock in LOCKS:
        before, after = base.get(lock, "absent"), branch.get(lock, "absent")
        same = " (unchanged)" if before == after else ""
        lines.append(f"{lock}: {before} -> {after}{same}")
    for part in ("request", "envelope", "answer"):
        if base[part].keys() != branch[part].keys():
            lines.append(f"{part} keys differ: {sorted(base[part].keys() ^ branch[part].keys())}")
        moved = sorted(k for k in base[part].keys() & branch[part].keys() if base[part][k] != branch[part][k])
        lines.append(f"{part}s: {len(branch[part])} keys, {len(moved)} moved {moved}")
    for key in sorted(base["request"].keys() & branch["request"].keys()):
        old, new = base["request"][key], branch["request"][key]
        fields = sorted(f for f in old.keys() | new.keys() if old.get(f) != new.get(f))
        if not fields:
            continue
        lines.append(f"{key}: fields {fields}")
        if "sources" in fields:
            before = {s[0]: s for s in old["sources"]}
            for source in new["sources"]:
                prior = before.get(source[0])
                if prior != source:
                    lines.append(f"  source {source[0]} {source[1]}: {prior} -> {source}")
    return lines


if __name__ == "__main__":
    if sys.argv[1:2] == ["--measure"]:
        print(json.dumps(measure(Path(sys.argv[2])), sort_keys=True))
    elif len(sys.argv) == 3:
        print("\n".join(compare(run(sys.argv[1]), run(sys.argv[2]))))
    else:
        sys.exit(__doc__)

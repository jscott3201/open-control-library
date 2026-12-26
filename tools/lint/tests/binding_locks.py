"""Measure the binding evidence locks of two Library trees for a re-pin (fixture README, "Re-pins").

    python3 tools/lint/tests/binding_locks.py BASE_ROOT BRANCH_ROOT

BASE_ROOT is an export of the base commit (`git archive <base> | tar -x -C DIR`) and BRANCH_ROOT
the branch checkout. Each tree is measured in its own process, with its own code, and only the
aggregate digest checks this script reports are bypassed. The output gives each lock in each tree
and every request, envelope and answer body whose bytes differ, with the request fields and source
tuples that moved. A lock that a tree does not have reads `absent`. It changes no file: it measures
a difference, and the re-pin entry is what records the reason for it. It never calls the binder.

`tools/update_digests.py` writes the locks that this script measures, except the frozen ones.
"""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

LOCKS = (
    "requests",
    "envelopes",
    "ahu_0031_request",
    "baseline_requests",
    "baseline_answers",
    "site_requests",
    "site_answers",
    "provided_requests",
    "provided_answers",
    "provided_results",
    "detached_requests",
    "detached_answers",
    "commissioning",
    "damper_commissioning",
    "provided_commissioning",
    "registry",
    "dictionary_listing",
    "fixture_listing",
)
# The parts whose single members `compare` names.
PARTS = ("request", "envelope", "answer", "provided_answer", "detached_answer")


def listing(root: Path, paths) -> bytes:
    """The sorted `sha256␠␠repo-path LF` lines of some files, whose digest is one lock."""
    return "".join(
        f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(root).as_posix()}\n"
        for path in sorted(paths)
    ).encode()


def fixture_files(root: Path) -> list[Path]:
    """Every file of the binding fixture, its README included."""
    data = root / "tools/lint/tests/fixtures/binding"
    return [path for path in data.rglob("*") if path.is_file()]


def dictionary_files(root: Path) -> list[Path]:
    """The point dictionaries and the routine interfaces that the requests cite."""
    return [
        *root.glob("points/*.points.json"),
        *root.glob("routines/g36/**/interface.json"),
    ]


def provided_locks(root: Path) -> dict:
    """Measure the locks of the `provided` controls, in a tree that has their module."""
    from tools.lint.tests.binding_literals import DATA, digest, encoded

    def joined(values):
        return digest(b"".join(values[k] for k in sorted(values)))

    locks = {}
    if (root / "tools/lint/tests/binding_provided.py").exists():
        from tools.lint.tests.binding_private_provided import (
            DECISIONS,
            REFUSALS,
            envelopes,
            provided_result,
        )
        from tools.lint.tests.binding_provided import CASES, provided_request

        frozen = {case: encoded(provided_request(case)) for case in CASES}
        locks["provided_requests"] = joined(frozen)
        locks["provided_answers"] = joined(
            {case: encoded(body) for case, body in envelopes(frozen).items()}
        )
        # The answers without the digests of their requests: these move only when an answer does.
        answers = {case: provided_result(case) for case in DECISIONS} | REFUSALS
        locks["provided_results"] = digest(encoded(answers))
        locks["provided_answer"] = {
            case: digest(encoded(answer)) for case, answer in answers.items()
        }
        locks["provided_commissioning"] = digest(
            (DATA / "provided-commissioning.txt").read_bytes()
        )
    return locks


def detached_locks() -> dict:
    """Measure what the detached controls freeze. None of it reads a bundle or a dictionary."""
    from tools.lint.tests.binding_literals import DATA, digest, encoded
    from tools.lint.tests.binding_private_synthetic import PRIVATE, synthetic_result
    from tools.lint.tests.binding_synthetic import (
        CASES,
        DECLARATIONS,
        POLICY,
        SUBJECTS,
        synthetic,
    )

    requests = [synthetic(case) for case in CASES]
    answers = [synthetic_result(case) for case in PRIVATE]
    return {
        "detached_requests": digest(
            encoded([DECLARATIONS, SUBJECTS, POLICY, requests])
        ),
        "detached_answers": digest(encoded(answers)),
        "commissioning": digest((DATA / "commissioning.txt").read_bytes()),
        "damper_commissioning": digest(
            (DATA / "damper-commissioning.txt").read_bytes()
        ),
        "detached_answer": {
            case: digest(encoded(answer))
            for case, answer in zip(PRIVATE, answers, strict=True)
        },
    }


def measure(root: Path) -> dict:
    sys.path.insert(0, str(root))
    os.chdir(root)
    from tools.lint.tests import binding_private_sites as answer_sites
    from tools.lint.tests import binding_sites as sites
    from tools.lint.tests.binding_literals import digest, encoded
    from tools.lint.tests.binding_private import ANSWERS, result
    from tools.lint.tests.binding_requests import REQUESTS, request

    site_requests = [sites.fan_site(case) for case in sites.FAN_CASES]
    site_requests += list(sites.other_sites())
    built = [request(bundle) for bundle in REQUESTS] + site_requests
    requests = {(r["bundle"], r["scenario"]): encoded(r) for r in built}
    sites.REQUESTS_SHA256 = digest(b"".join(requests[k] for k in sorted(requests)))
    sites.check_requests(requests)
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

    def keyed(values):
        return {f"{bundle}|{scenario}": v for (bundle, scenario), v in values.items()}

    return {
        **provided_locks(root),
        **detached_locks(),
        "requests": sites.REQUESTS_SHA256,
        "envelopes": answer_sites.ENVELOPES_SHA256,
        "ahu_0031_request": digest(requests["AHU-0031", "base"]),
        "site_requests": digest(encoded(site_requests)),
        "site_answers": digest(encoded(answer_sites.SITE_RESULTS)),
        "baseline_requests": digest(
            b"".join(encoded(request(b)) for b in sorted(REQUESTS))
        ),
        "baseline_answers": digest(b"".join(encoded(result(b)) for b in sorted(ANSWERS))),
        "registry": digest((root / "registry.json").read_bytes()),
        "dictionary_listing": digest(listing(root, dictionary_files(root))),
        "fixture_listing": digest(listing(root, fixture_files(root))),
        "request": keyed({k: json.loads(v) for k, v in requests.items()}),
        "envelope": keyed({k: digest(v) for k, v in envelopes.items()}),
        "answer": keyed(
            {k: digest(encoded(json.loads(v)["result"])) for k, v in envelopes.items()}
        ),
    }


def run(root: str) -> dict:
    output = subprocess.run(
        [sys.executable, "-B", __file__, "--measure", str(Path(root).resolve())],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return json.loads(output)


def moved_keys(base: dict, branch: dict, part: str) -> list[str]:
    """The members of one part that both trees have and whose bytes differ."""
    before, after = base[part], branch[part]
    return sorted(k for k in before.keys() & after.keys() if before[k] != after[k])


def compare(base: dict, branch: dict) -> list[str]:
    lines = []
    for lock in LOCKS:
        before, after = base.get(lock, "absent"), branch.get(lock, "absent")
        same = " (unchanged)" if before == after else ""
        lines.append(f"{lock}: {before} -> {after}{same}")
    for part in PARTS:
        if part not in base or part not in branch:
            continue
        if base[part].keys() != branch[part].keys():
            lines.append(f"{part} keys differ: {sorted(base[part].keys() ^ branch[part].keys())}")
        moved = moved_keys(base, branch, part)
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

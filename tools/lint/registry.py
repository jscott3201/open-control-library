#!/usr/bin/env python3
"""Lint registry.json and retired-ids.json against the fault dirs (SCHEMA.md "Layout").

Checks, per the general-namespace contract:
  - every fault dir has exactly one registry row and vice versa (bijection)
  - ids match `{EQUIP}-{NNNN}` and their directory / frontmatter id
  - per family, live and retired numbers together are contiguous from 0001
    (IDs are never reused, so a gap means a rule that left without an entry
    in retired-ids.json)
  - every id in a release's table of content ids is live or retired, so that
    the highest number of a family cannot leave and become free again
  - each retired id was published, has left the registry and names live rules
    of its own family as successors, and no card relation names a retired id
  - name/method/status in the registry match the card frontmatter
  - each registered card agrees with the CXF, vectors and point dictionary
  - a text that several cards share is the text of its source (shared_text.py)
  - a reference to a step of a playbook has the number and the title of that step, in a card, a
    playbook and vectors.json (playbook_steps.py); the number of references is printed
"""

import re
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.lint import playbook_steps
from tools.lint.fault_bundle import lint_fault
from tools.lint.shared_text import findings as shared_text_findings
from tools.point_resolution import load_point_corpus, read_json_object

ID_RE = re.compile(r"^([A-Z]+)-([0-9]{4})$")
RELEASE_RE = re.compile(r"(0|[1-9][0-9]*)(\.(0|[1-9][0-9]*)){2}")
PUBLISHED_TABLES = "docs/releases/v*-content-ids.md"
PUBLISHED_ROW_RE = re.compile(r"^\| `([A-Z]+-[0-9]{4})` \|", re.MULTILINE)
RETIRED_PATH = "retired-ids.json"
RETIRED_SCHEMA = "ocl/retired-ids/v1"


def read_rows(repo: Path) -> list[dict]:
    path, field = "registry.json", "bundles"
    errors = []
    registry = read_json_object(repo, path, errors)
    if registry is None:
        raise ValueError("\n".join(errors))
    rows = registry.get(field)
    if not isinstance(rows, list):
        raise TypeError(f"{path}: {field} must be an array")
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or not isinstance(row.get("id"), str):
            raise TypeError(
                f"{path}: {field}[{index}] must be an object with a string id"
            )
        if row.get("kind") not in ("fault", "routine"):
            raise ValueError(f"{path}: invalid kind for {row['id']}")
    return rows


def read_retired(repo: Path) -> list[dict]:
    """The entries of the list of retired ids, in ascending order of id."""
    errors = []
    document = read_json_object(repo, RETIRED_PATH, errors)
    if document is None:
        raise ValueError("\n".join(errors))
    if document.keys() != {"schema", "retired"} or document["schema"] != RETIRED_SCHEMA:
        raise ValueError(f"{RETIRED_PATH}: not a closed {RETIRED_SCHEMA} document")
    entries = document["retired"]
    if not isinstance(entries, list):
        raise TypeError(f"{RETIRED_PATH}: retired must be an array")
    for index, entry in enumerate(entries):
        where = f"{RETIRED_PATH}: retired[{index}]"
        if not isinstance(entry, dict) or entry.keys() != {"id", "retired_in", "successors"}:
            raise ValueError(f"{where} must hold exactly id, retired_in and successors")
        if not isinstance(entry["id"], str) or not ID_RE.fullmatch(entry["id"]):
            raise ValueError(f"{where}: id does not match {{EQUIP}}-{{NNNN}}")
        if not isinstance(entry["retired_in"], str) or not RELEASE_RE.fullmatch(entry["retired_in"]):
            raise ValueError(f"{where}: retired_in is not a release X.Y.Z")
        if not isinstance(entry["successors"], list) or not all(
            isinstance(successor, str) for successor in entry["successors"]
        ):
            raise TypeError(f"{where}: successors must be an array of ids")
    ids = [entry["id"] for entry in entries]
    if any(first >= second for first, second in zip(ids, ids[1:])):
        raise ValueError(f"{RETIRED_PATH}: ids are not unique and in ascending order")
    return entries


def read_published(repo: Path) -> set[str]:
    """The fault ids in the tables of content ids that past releases published."""
    tables = sorted(repo.glob(PUBLISHED_TABLES))
    if not tables:
        raise ValueError(f"{PUBLISHED_TABLES}: no table of published ids")
    published = set()
    for table in tables:
        ids = PUBLISHED_ROW_RE.findall(table.read_text(encoding="utf-8"))
        if not ids:
            raise ValueError(f"{table.relative_to(repo)}: no row with a fault id")
        published.update(ids)
    return published


def validate_retired(
    entries: list[dict], live: set[str], published: set[str]
) -> list[str]:
    failures = [
        f"registry: {fid} was published and is neither live nor in {RETIRED_PATH}"
        for fid in sorted(published - live - {entry["id"] for entry in entries})
    ]
    for entry in entries:
        old, successors = entry["id"], entry["successors"]
        family = old.partition("-")[0]
        if old not in published:
            failures.append(
                f"{RETIRED_PATH}: {old} is in no table of published ids"
            )
        if old in live:
            failures.append(f"{RETIRED_PATH}: {old} is retired and also a live rule")
        if not successors:
            failures.append(f"{RETIRED_PATH}: {old} names no successor")
        if len(set(successors)) != len(successors):
            failures.append(f"{RETIRED_PATH}: {old} names a successor twice")
        failures.extend(
            f"{RETIRED_PATH}: {old} names successor {successor}, which is not a live rule"
            for successor in sorted(set(successors) - live)
        )
        failures.extend(
            f"{RETIRED_PATH}: {old} names successor {successor} of another family"
            for successor in sorted(set(successors))
            if successor.partition("-")[0] != family
        )
    return failures


def validate(repo: Path, steps: playbook_steps.Result | None = None) -> list[str]:
    try:
        rules = [row for row in read_rows(repo) if row["kind"] == "fault"]
        retired = read_retired(repo)
        published = read_published(repo)
    except (TypeError, ValueError) as error:
        return [str(error)]
    failures = []
    rows = {row["id"]: row for row in rules}
    if len(rows) != len(rules):
        failures.append("registry: duplicate ids")
    failures.extend(validate_retired(retired, set(rows), published))
    retired_ids = {entry["id"] for entry in retired}

    dirs = {}
    for directory in sorted(repo.glob("faults/*/*")):
        if not directory.is_dir():
            continue
        if directory.name in dirs:
            failures.append(f"{directory.relative_to(repo)}: duplicate fault folder id")
        dirs[directory.name] = directory
    for missing in sorted(dirs.keys() - rows.keys()):
        failures.append(
            f"{dirs[missing].relative_to(repo)}: fault dir has no registry row"
        )
    for stale in sorted(rows.keys() - dirs.keys()):
        failures.append(f"registry: row {stale} has no fault dir")

    by_family = {}
    corpus = load_point_corpus(repo)
    failures.extend(corpus.errors)
    for fid, row in sorted(rows.items()):
        m = ID_RE.fullmatch(fid)
        if not m:
            failures.append(f"registry: {fid} does not match {{EQUIP}}-{{NNNN}}")
            continue
        fam, num = m.group(1), int(m.group(2))
        by_family.setdefault(fam, []).append(num)
        if row.get("equipment") != fam.lower():
            failures.append(
                f"registry: {fid} equipment field {row.get('equipment')} != {fam.lower()}"
            )
        directory = dirs.get(fid)
        if directory is None:
            continue
        if directory.parent.name != fam.lower():
            failures.append(
                f"{directory.relative_to(repo)}: folder differs from family {fam.lower()}"
            )
            continue
        if row.get("path") != directory.relative_to(repo).as_posix():
            failures.append(f"registry: {fid} path differs from folder")
        if corpus.errors:
            continue
        try:
            card = lint_fault(directory, row["status"], corpus)
            for field in ("name", "method"):
                if card[field] != row.get(field):
                    failures.append(
                        f"{fid}: card {field} {card[field]!r} != registry {row.get(field)!r}"
                    )
            for field in ("related", "suppresses", "suppressed_by"):
                failures.extend(
                    f"{fid}: {field} names retired id {other}"
                    for other in sorted(retired_ids.intersection(card.get(field) or []))
                )
        except (OSError, KeyError, TypeError, ValueError, yaml.YAMLError) as error:
            message = str(error).replace(f"{repo}/", "")
            failures.append(f"{directory.relative_to(repo)}: {message}")

    for old in retired_ids - rows.keys():
        fam, num = ID_RE.fullmatch(old).groups()
        by_family.setdefault(fam, []).append(int(num))
    for fam, nums in sorted(by_family.items()):
        if sorted(nums) != list(range(1, len(nums) + 1)):
            failures.append(
                f"registry: {fam} numbers {sorted(nums)}, live and retired together,"
                " not contiguous from 0001"
            )
    failures.extend(shared_text_findings(repo))
    failures.extend((steps or playbook_steps.check(repo)).failures)
    return failures


if __name__ == "__main__":
    steps = playbook_steps.check(REPO)
    failures = validate(REPO, steps)
    print(steps.summary())
    if failures:
        print("\n".join(failures))
        sys.exit(1)
    print(f"registry lint: {sum(d.is_dir() for d in REPO.glob('faults/*/*'))} rules OK")

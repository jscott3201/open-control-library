#!/usr/bin/env python3
"""Lint faults/registry.json against the fault dirs (SCHEMA.md "Layout").

Checks, per the general-namespace contract:
  - every fault dir has exactly one registry row and vice versa (bijection)
  - ids match `{EQUIP}-{NNNN}` and their directory / frontmatter id
  - per family, numbers are contiguous from 0001 (IDs are never reused,
    so a gap means a deleted rule — which the library does not do)
  - name/method/status in the registry match the card frontmatter
  - each registered card agrees with the CXF, vectors and point dictionary
  - legacy_id values are unique and either the old `{EQUIP}-FC-{NNN}` form
    or null (rules authored after the 2026-08-18 renumbering)
"""

import re
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.lint.fault_bundle import lint_fault
from tools.point_resolution import load_point_corpus, read_json_object

ID_RE = re.compile(r"^([A-Z]+)-(\d{4})$")
LEGACY_RE = re.compile(r"^[A-Z]+-FC-\d{3}$")


def read_rows(repo: Path, path: str, field: str) -> list[dict]:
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
    return rows


def validate(repo: Path) -> list[str]:
    try:
        rules = read_rows(repo, "faults/registry.json", "rules")
    except (TypeError, ValueError) as error:
        return [str(error)]
    failures = []
    rows = {row["id"]: row for row in rules}
    if len(rows) != len(rules):
        failures.append("registry: duplicate ids")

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

    legacy_seen = {}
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
        if row.get("family") != fam.lower():
            failures.append(
                f"registry: {fid} family field {row.get('family')} != {fam.lower()}"
            )
        legacy = row.get("legacy_id")
        if legacy is not None:
            if not isinstance(legacy, str) or not LEGACY_RE.fullmatch(legacy):
                failures.append(
                    f"registry: {fid} legacy_id {legacy} is not an old-form code"
                )
            elif legacy in legacy_seen:
                failures.append(
                    f"registry: legacy_id {legacy} duplicated on {legacy_seen[legacy]} and {fid}"
                )
            else:
                legacy_seen[legacy] = fid
        directory = dirs.get(fid)
        if directory is None:
            continue
        if directory.parent.name != fam.lower():
            failures.append(
                f"{directory.relative_to(repo)}: folder differs from family {fam.lower()}"
            )
            continue
        if corpus.errors:
            continue
        try:
            card = lint_fault(directory, row["status"], corpus)
            for field in ("name", "method"):
                if card[field] != row.get(field):
                    failures.append(
                        f"{fid}: card {field} {card[field]!r} != registry {row.get(field)!r}"
                    )
        except (OSError, KeyError, TypeError, ValueError, yaml.YAMLError) as error:
            message = str(error).replace(f"{repo}/", "")
            failures.append(f"{directory.relative_to(repo)}: {message}")

    for fam, nums in sorted(by_family.items()):
        if sorted(nums) != list(range(1, len(nums) + 1)):
            failures.append(
                f"registry: {fam} numbers {sorted(nums)} not contiguous from 0001"
            )
    return failures


if __name__ == "__main__":
    failures = validate(REPO)
    if failures:
        print("\n".join(failures))
        sys.exit(1)
    print(f"registry lint: {sum(d.is_dir() for d in REPO.glob('faults/*/*'))} rules OK")

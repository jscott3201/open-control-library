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

import json
import re
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.lint.fault_bundle import lint_fault
from tools.point_resolution import load_point_corpus

ID_RE = re.compile(r"^([A-Z]+)-(\d{4})$")
LEGACY_RE = re.compile(r"^[A-Z]+-FC-\d{3}$")

failures = []

registry = json.loads((REPO / "faults" / "registry.json").read_text(encoding="utf-8"))
rows = {r["id"]: r for r in registry.get("rules", [])}
if len(rows) != len(registry.get("rules", [])):
    failures.append("registry: duplicate ids")

dirs = {d.name: d for d in REPO.glob("faults/*/*") if (d / "card.md").is_file()}

for missing in sorted(set(dirs) - set(rows)):
    failures.append(f"{dirs[missing]}: fault dir has no registry row")
for stale in sorted(set(rows) - set(dirs)):
    failures.append(f"registry: row {stale} has no fault dir")

legacy_seen = {}
by_family = {}
corpus = load_point_corpus(REPO)
failures.extend(corpus.errors)
for fid, row in sorted(rows.items()):
    m = ID_RE.match(fid)
    if not m:
        failures.append(f"registry: {fid} does not match {{EQUIP}}-{{NNNN}}")
        continue
    fam, num = m.group(1), int(m.group(2))
    by_family.setdefault(fam, []).append(num)
    if row.get("family") != fam.lower():
        failures.append(f"registry: {fid} family field {row.get('family')} != {fam.lower()}")
    legacy = row.get("legacy_id")
    if legacy is not None:
        if not LEGACY_RE.match(legacy):
            failures.append(f"registry: {fid} legacy_id {legacy} is not an old-form code")
        if legacy in legacy_seen:
            failures.append(f"registry: legacy_id {legacy} duplicated on {legacy_seen[legacy]} and {fid}")
        legacy_seen[legacy] = fid
    d = dirs.get(fid)
    if not d:
        continue
    if d.parent.name != fam.lower():
        failures.append(f"registry: {fid} folder differs from family {fam.lower()}")
    if corpus.errors:
        continue
    try:
        card = lint_fault(d, row["status"], corpus)
        for field in ("name", "method"):
            if card[field] != row.get(field):
                failures.append(
                    f"{fid}: card {field} {card[field]!r} != registry {row.get(field)!r}"
                )
    except (OSError, KeyError, TypeError, ValueError, yaml.YAMLError) as error:
        failures.append(f"{d.relative_to(REPO)}: {error}")

for fam, nums in sorted(by_family.items()):
    expect = list(range(1, len(nums) + 1))
    if sorted(nums) != expect:
        failures.append(f"registry: {fam} numbers {sorted(nums)} not contiguous from 0001")

if failures:
    print("\n".join(failures))
    sys.exit(1)
print(f"registry lint: {len(rows)} rules OK")

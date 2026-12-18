"""The PMP-0004 clock-witness fixture, built in a scratch folder (SCHEMA.md, "Witnesses").

The rule is the sampled-counter writer's committed PMP-0004 output,
`fixtures/sampled_counter/pmp_0004/written/`: its graph (60 s × 60 stages, more than 4 starts,
the strict guard and `yWindowValid`) and its `start_sampler_bypassed` mutant, which no scenario at
the bundle's 60 s clock kills. Three guard mutants are planted here, each one connection or one
parameter of that graph changed, for the slower witnesses to kill; at the bundle's own clock every
frame is present, no skip occurs, and each is equivalent. The three witnesses themselves are
committed in `fixtures/clock_witnesses/PMP-0004/`.

The tree has the shape `tools/lint/witnesses.py` reads: a `registry.json` with one fault row; the
bundle folder with its graph, a card whose outputs include `yWindowValid` (so the rule owes
witnesses, W-10), the lane's two stage mutants, and a `vectors.json` at the bundle's 60 s clock
that lists them; and `evidence/PMP-0004/witnesses/`. The bundle's scenarios are the faster
witness's two bursts on the 60 s grid, each input step on the tick where the engine applies it and
each window narrowed to the ticks it holds, so they show the bypass and guard mutants equivalent at
the bundle's clock (W-12). Nothing is written into the repository's own bundles.
"""

import json
import shutil
from collections.abc import Callable
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures"
WRITTEN = FIXTURES / "sampled_counter/pmp_0004/written"
COMMITTED = FIXTURES / "clock_witnesses/PMP-0004"
BUNDLE_ID = "PMP-0004"
BUNDLE = Path("faults/pmp/PMP-0004")
FOLDER = Path("evidence/PMP-0004/witnesses")
BUNDLE_STEP_S = 60
LANE = "start"
BYPASS = f"{LANE}_sampler_bypassed"
STAGE_MUTANTS = (f"{LANE}_one_stage_short", f"{LANE}_one_stage_extra")
# Each planted mutant makes one change to the written graph: a constant true stands in for the
# guard's no-skip term on the lane's high or in yWindowValid, or the guard's TrueDelay holds for
# 0 s instead of the window.
PLANTED = {
    "guard_removed_from_start_high": (
        "guardNoSkip.y -> cntHighGuarded.u2\n",
        "guardOn.y -> cntHighGuarded.u2\n",
    ),
    "guard_removed_from_valid": (
        "guardNoSkip.y -> guardValid.u2\n",
        "guardOn.y -> guardValid.u2\n",
    ),
    "guard_delay_removed": (
        "block guardNoSkip = CDL.Logical.TrueDelay(delayTime = 3600.0)\n",
        "block guardNoSkip = CDL.Logical.TrueDelay(delayTime = 0.0)\n",
    ),
}
WITNESS_FILES = ("clock-faster.json", "clock-slower.json", "clock-just_slower.json")
MUTANT_NAMES = (BYPASS, *PLANTED)
CARD = """---
schema: ocl/card/v1
kind: fault
id: PMP-0004
outputs:
  - name: yFault
    description: True when the sampled start count exceeds the limit.
  - name: yWindowValid
    description: True when the window is full and no sample instant was skipped.
---

# PMP-0004
"""


def planted(name: str) -> str:
    """The text of a planted mutant: the written graph with its one change."""
    graph = (WRITTEN / "graph.oce").read_text()
    old, new = PLANTED[name]
    if graph.count(old) != 1:
        raise AssertionError(f"the written graph no longer has exactly one {old.strip()!r}")
    return graph.replace(old, new)


def on_grid(scenario: dict, step: int) -> dict:
    """A scenario moved onto a coarser grid: each input step to the first tick at or after it,
    where the engine applies it, and each window to the ticks it contains."""
    inputs = {
        name: [{**item, "t": -(-item["t"] // step) * step} for item in steps]
        for name, steps in scenario["inputs"].items()
    }
    expect = [
        {
            **window,
            "from_s": -(-window["from_s"] // step) * step,
            "to_s": window["to_s"] // step * step,
        }
        for window in scenario["expect"]
    ]
    return {**scenario, "inputs": inputs, "expect": expect}


def bundle_vectors() -> dict:
    """The bundle's `vectors.json`: the faster witness's scenarios at the bundle's clock."""
    faster = json.loads((COMMITTED / WITNESS_FILES[0]).read_text())
    return {
        "schema": "oce/vectors/v1",
        "clock": {"step_s": BUNDLE_STEP_S, "horizon_s": faster["clock"]["horizon_s"]},
        "mutants": [
            {"path": f"mutants/{name}.cxf.jsonld", "description": "A register stage mutant."}
            for name in STAGE_MUTANTS
        ],
        "scenarios": [on_grid(scenario, BUNDLE_STEP_S) for scenario in faster["scenarios"]],
    }


def placeholder(directory: Path, source: str, target: str) -> None:
    """Stands in for `oce emit` where no engine runs: the lint reads no CXF content."""
    (directory / target).write_text("{}\n")


def build(root: Path, emit: Callable[[Path, str, str], None] = placeholder) -> Path:
    """Write the fixture tree under `root`, emitting each `.oce` with `emit(dir, source,
    target)`, and return the witness folder."""
    bundle = root / BUNDLE
    bundle.mkdir(parents=True)
    registry = {
        "schema": "oce/registry/v1",
        "bundles": [{"id": BUNDLE_ID, "kind": "fault", "path": BUNDLE.as_posix()}],
    }
    (root / "registry.json").write_text(json.dumps(registry, indent=2) + "\n")
    (bundle / "vectors.json").write_text(json.dumps(bundle_vectors(), indent=2) + "\n")
    (bundle / "card.md").write_text(CARD)
    shutil.copyfile(WRITTEN / "graph.oce", bundle / "graph.oce")
    emit(bundle, "graph.oce", "graph.cxf.jsonld")
    (bundle / "mutants").mkdir()
    for name in STAGE_MUTANTS:
        shutil.copyfile(WRITTEN / f"mutants/{name}.oce", bundle / f"mutants/{name}.oce")
        emit(bundle, f"mutants/{name}.oce", f"mutants/{name}.cxf.jsonld")

    folder = root / FOLDER
    (folder / "mutants").mkdir(parents=True)
    for name in WITNESS_FILES:
        shutil.copyfile(COMMITTED / name, folder / name)
    shutil.copyfile(WRITTEN / f"mutants/{BYPASS}.oce", folder / f"mutants/{BYPASS}.oce")
    for name in PLANTED:
        (folder / f"mutants/{name}.oce").write_text(planted(name))
    for name in MUTANT_NAMES:
        emit(folder, f"mutants/{name}.oce", f"mutants/{name}.cxf.jsonld")
    return folder

"""The PMP-0004 witness fixtures, built in a scratch folder (SCHEMA.md, "Witnesses").

Three trees share one shape, the one `tools/lint/witnesses.py` reads: a `registry.json` with one
fault row; the bundle folder with its graph, a card whose outputs include `yWindowValid` (so the
rule owes witnesses, W-10), the lane's two stage mutants, and a `vectors.json` at the bundle's
60 s clock that lists them; and `evidence/PMP-0004/witnesses/`. The bundle's scenarios are the
faster witness's two bursts on the 60 s grid, each input step on the tick where the engine applies
it and each window narrowed to the ticks it holds, so they show every witness mutant equivalent at
the bundle's clock (W-12). Nothing is written into the repository's own bundles.

- **The clock tree** (`build`): the sampled-counter writer's committed PMP-0004 output,
  `fixtures/sampled_counter/pmp_0004/written/` (60 s × 60, more than 4 starts, the strict guard
  and `yWindowValid`), its `start_sampler_bypassed` mutant, three planted guard mutants, and the
  three clock witnesses committed in `fixtures/clock_witnesses/PMP-0004/`.
- **The replay tree** (`build(..., replays=True)`): the clock tree, the six replay witnesses
  committed in `fixtures/replay_witnesses/PMP-0004/`, and three more planted guard mutants that
  only a replay kills: the guard's delay one sample period short or long, and the guard's index
  without its lead over the engine's lattice tolerance.
- **The persistence tree** (`build_persistent`): the same lane behind a 900 s persistence, P > 0,
  written by `tools/sampled_counter.py` at build time, with the writer's
  `guard_persistence_dropped` (the guard's held delay at W, which W-18 requires), six planted
  guard mutants, among them the held delay one sample period either side of W + P, and the three
  clock and two replay witnesses committed in `fixtures/persistence_witnesses/PMP-0004/`.

Each planted mutant makes one change to the written graph: one connection or one parameter.
"""

import json
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from tools.sampled_counter import PERSISTENCE_DROPPED, Counter, Lane, write

FIXTURES = Path(__file__).resolve().parent / "fixtures"
WRITTEN = FIXTURES / "sampled_counter/pmp_0004/written"
COMMITTED = FIXTURES / "clock_witnesses/PMP-0004"
REPLAYS = FIXTURES / "replay_witnesses/PMP-0004"
PERSISTENCE = FIXTURES / "persistence_witnesses/PMP-0004"
BUNDLE_ID = "PMP-0004"
BUNDLE = Path("faults/pmp/PMP-0004")
FOLDER = Path("evidence/PMP-0004/witnesses")
BUNDLE_STEP_S = 60
STATUS = "Pump_On_Off_Status"
LANE = "start"
BYPASS = f"{LANE}_sampler_bypassed"
STAGE_MUTANTS = (f"{LANE}_one_stage_short", f"{LANE}_one_stage_extra")
NO_SKIP = "block guardNoSkip = CDL.Logical.TrueDelay(delayTime = 3600.0)\n"
HELD = "block guardNoSkipHeld = CDL.Logical.TrueDelay(delayTime = 4500.0)\n"
SHIFT = "block guardShift = CDL.Reals.AddParameter(p = 1000000.500001)\n"
# The clock tree's planted mutants: a constant true stands in for the guard's no-skip term on the
# lane's high or in yWindowValid, or the guard's TrueDelay holds for 0 s instead of the window.
PLANTED = {
    "guard_removed_from_start_high": (
        "guardNoSkip.y -> cntHighGuarded.u2\n",
        "guardOn.y -> cntHighGuarded.u2\n",
    ),
    "guard_removed_from_valid": (
        "guardNoSkip.y -> guardValid.u2\n",
        "guardOn.y -> guardValid.u2\n",
    ),
    "guard_delay_removed": (NO_SKIP, NO_SKIP.replace("3600.0", "0.0")),
}
# The replay tree's further mutants: the guard's delay one sample period short or long, and its
# index shifted by exactly a half cell, without the 1e-6 cell lead over the lattice tolerance.
REPLAY_PLANTED = {
    "guard_delay_one_tick_short": (NO_SKIP, NO_SKIP.replace("3600.0", "3540.0")),
    "guard_delay_one_tick_long": (NO_SKIP, NO_SKIP.replace("3600.0", "3660.0")),
    "guard_tolerance_removed": (SHIFT, SHIFT.replace("1000000.500001", "1000000.5")),
}
WITNESS_FILES = ("clock-faster.json", "clock-slower.json", "clock-just_slower.json")
REPLAY_FILES = (
    "replay-dropped_frame.json",
    "replay-long_gap.json",
    "replay-restart.json",
    "replay-jitter_half_tick.json",
    "replay-jitter_across_grid.json",
    "replay-float_noise.json",
)
MUTANT_NAMES = (BYPASS, *PLANTED)
# The persistence tree: PMP-0004's lane behind a 900 s persistence, so the guard's flag holds a
# second TrueDelay of W + P = 4500 s, and the TrueDelay of W stays on the lane's high.
PERSISTENCE_S = 900.0
PERSISTENT_BASE = (
    "sequence pmp_0004\n"
    "derived_from none\n"
    f"in {STATUS} : Boolean\n"
    "out yFault : Boolean\n"
    "block persist = CDL.Logical.TrueDelay(delayTime = 900.0, delayOnInit = true)\n"
    "persist.y -> yFault\n"
)
PERSISTENT = Counter(
    60.0, 3600.0, PERSISTENCE_S, (Lane(LANE, STATUS, 4, "cntHigh", ("persist.u",)),)
)
PERSISTENT_PLANTED = {
    "guard_removed_from_start_high": PLANTED["guard_removed_from_start_high"],
    "guard_removed_from_valid": (
        "guardNoSkipHeld.y -> guardValid.u2\n",
        "guardOn.y -> guardValid.u2\n",
    ),
    "guard_delay_removed": (HELD, HELD.replace("4500.0", "0.0")),
    "guard_gate_delay_removed": PLANTED["guard_delay_removed"],
    "guard_persistence_one_tick_short": (HELD, HELD.replace("4500.0", "4440.0")),
    "guard_persistence_one_tick_long": (HELD, HELD.replace("4500.0", "4560.0")),
}
PERSISTENT_FILES = (*WITNESS_FILES, "replay-dropped_frame.json", "replay-restart.json")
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


@dataclass(frozen=True)
class Rule:
    """One fixture rule: its written graph, the writer's mutants by name, the planted mutants as
    one-line changes to the graph, and the committed witness files, the faster clock first. The
    writer's bypass, and its persistence term dropped when it writes one, go in the witness
    folder; its stage mutants go in the bundle."""

    graph: str
    written: dict[str, str]
    planted: dict[str, tuple[str, str]]
    witnesses: tuple[Path, ...]


def change(graph: str, old: str, new: str) -> str:
    """The graph with its one line `old` replaced by `new`."""
    if graph.count(old) != 1:
        raise AssertionError(f"the written graph no longer has exactly one {old.strip()!r}")
    return graph.replace(old, new)


def planted(name: str) -> str:
    """The text of one of the clock tree's planted mutants."""
    return change((WRITTEN / "graph.oce").read_text(), *PLANTED[name])


def clock_rule(replays: bool = False) -> Rule:
    """The committed PMP-0004 output with the clock witnesses and, with `replays`, the replay
    witnesses and the mutants only they kill."""
    graph = (WRITTEN / "graph.oce").read_text()
    names = (*STAGE_MUTANTS, BYPASS)
    written = {name: (WRITTEN / f"mutants/{name}.oce").read_text() for name in names}
    files = tuple(COMMITTED / name for name in WITNESS_FILES)
    if not replays:
        return Rule(graph, written, PLANTED, files)
    replayed = tuple(REPLAYS / name for name in REPLAY_FILES)
    return Rule(graph, written, {**PLANTED, **REPLAY_PLANTED}, (*files, *replayed))


def persistent_rule() -> Rule:
    """PMP-0004's lane behind a 900 s persistence, written now by `tools/sampled_counter.py`."""
    output = write(PERSISTENT_BASE, PERSISTENT)
    written = {mutant.name: mutant.text for mutant in output.mutants}
    files = tuple(PERSISTENCE / name for name in PERSISTENT_FILES)
    return Rule(output.graph, written, PERSISTENT_PLANTED, files)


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


def bundle_vectors(faster: Path = COMMITTED / WITNESS_FILES[0]) -> dict:
    """The bundle's `vectors.json`: the faster witness's scenarios at the bundle's clock."""
    document = json.loads(faster.read_text())
    return {
        "schema": "oce/vectors/v1",
        "clock": {"step_s": BUNDLE_STEP_S, "horizon_s": document["clock"]["horizon_s"]},
        "mutants": [
            {"path": f"mutants/{name}.cxf.jsonld", "description": "A register stage mutant."}
            for name in STAGE_MUTANTS
        ],
        "scenarios": [on_grid(scenario, BUNDLE_STEP_S) for scenario in document["scenarios"]],
    }


def placeholder(directory: Path, source: str, target: str) -> None:
    """Stands in for `oce emit` where no engine runs: the lint reads no CXF content."""
    (directory / target).write_text("{}\n")


def build_rule(root: Path, rule: Rule, emit: Callable[[Path, str, str], None]) -> Path:
    """Write `rule`'s tree under `root`, emitting each `.oce` with `emit(dir, source, target)`,
    and return the witness folder."""
    bundle = root / BUNDLE
    bundle.mkdir(parents=True)
    registry = {
        "schema": "oce/registry/v1",
        "bundles": [{"id": BUNDLE_ID, "kind": "fault", "path": BUNDLE.as_posix()}],
    }
    (root / "registry.json").write_text(json.dumps(registry, indent=2) + "\n")
    vectors = bundle_vectors(rule.witnesses[0])
    (bundle / "vectors.json").write_text(json.dumps(vectors, indent=2) + "\n")
    (bundle / "card.md").write_text(CARD)
    (bundle / "graph.oce").write_text(rule.graph)
    emit(bundle, "graph.oce", "graph.cxf.jsonld")
    (bundle / "mutants").mkdir()
    for name in STAGE_MUTANTS:
        (bundle / f"mutants/{name}.oce").write_text(rule.written[name])
        emit(bundle, f"mutants/{name}.oce", f"mutants/{name}.cxf.jsonld")

    folder = root / FOLDER
    (folder / "mutants").mkdir(parents=True)
    for path in rule.witnesses:
        shutil.copyfile(path, folder / path.name)
    shipped = [name for name in (BYPASS, PERSISTENCE_DROPPED) if name in rule.written]
    for name in shipped:
        (folder / f"mutants/{name}.oce").write_text(rule.written[name])
    for name, (old, new) in rule.planted.items():
        (folder / f"mutants/{name}.oce").write_text(change(rule.graph, old, new))
    for name in (*shipped, *rule.planted):
        emit(folder, f"mutants/{name}.oce", f"mutants/{name}.cxf.jsonld")
    return folder


def build(
    root: Path, emit: Callable[[Path, str, str], None] = placeholder, replays: bool = False
) -> Path:
    """The clock tree under `root`, or with `replays` the replay tree; returns the witness
    folder."""
    return build_rule(root, clock_rule(replays), emit)


def build_persistent(root: Path, emit: Callable[[Path, str, str], None] = placeholder) -> Path:
    """The persistence tree under `root`; returns the witness folder."""
    return build_rule(root, persistent_rule(), emit)

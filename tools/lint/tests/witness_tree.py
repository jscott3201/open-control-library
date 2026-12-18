"""The PMP-0004 clock-witness fixture, built in a scratch folder (SCHEMA.md, "Witnesses").

The rule is the sampled-counter writer's committed PMP-0004 output,
`fixtures/sampled_counter/pmp_0004/written/`: its graph (60 s × 60 stages, more than 4 starts,
the strict guard and `yWindowValid`) and its `start_sampler_bypassed` mutant, which no scenario at
the bundle's 60 s clock kills. Two guard mutants are planted here, each one connection of that
graph changed, for the slower witness to kill. The two witnesses themselves are committed in
`fixtures/clock_witnesses/PMP-0004/`.

The tree has the shape `tools/lint/witnesses.py` reads: a `registry.json` with one fault row, the
bundle folder with its graph and a `vectors.json` that gives the bundle's 60 s clock, and
`evidence/PMP-0004/witnesses/`. Nothing is written into the repository's own bundles.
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
BYPASS = "start_sampler_bypassed"
# Each planted mutant changes one connection of the written graph: a constant true stands in for
# the guard's no-skip term, on the lane's high or in yWindowValid.
PLANTED = {
    "high_ungated": ("guardNoSkip.y -> cntHighGuarded.u2\n", "guardOn.y -> cntHighGuarded.u2\n"),
    "valid_ignores_skips": ("guardNoSkip.y -> guardValid.u2\n", "guardOn.y -> guardValid.u2\n"),
}
WITNESS_FILES = ("clock-faster.json", "clock-slower.json")
MUTANT_NAMES = (BYPASS, *PLANTED)


def planted(name: str) -> str:
    """The text of a planted mutant: the written graph with its one connection changed."""
    graph = (WRITTEN / "graph.oce").read_text()
    old, new = PLANTED[name]
    if graph.count(old) != 1:
        raise AssertionError(f"the written graph no longer has exactly one {old.strip()!r}")
    return graph.replace(old, new)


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
    vectors = {
        "schema": "oce/vectors/v1",
        "clock": {"step_s": BUNDLE_STEP_S, "horizon_s": 14400},
        "scenarios": [],
    }
    (bundle / "vectors.json").write_text(json.dumps(vectors, indent=2) + "\n")
    shutil.copyfile(WRITTEN / "graph.oce", bundle / "graph.oce")
    emit(bundle, "graph.oce", "graph.cxf.jsonld")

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

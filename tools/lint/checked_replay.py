"""Replay every scenario of every fault bundle in Checked execution with the pinned oce.

A host runs these rules in Checked execution, the engine's default. There the engine refuses a frame
in which a result is not finite, and the rule judges nothing at that frame. `oce verify` replays in
Reference execution, which carries such a result on, so a rule that divides by zero can pass every
vector, catch every mutant and still have its frames refused on a host. This step fails on any
refused frame, and names the bundle, the scenario and the frame.

The pinned `oce` loads and replays every graph and decides what it refuses (AGENTS.md, standing
rule 5). This script writes a scenario's inputs as one row per tick of the vectors' clock, and reads
the report. It compares no output: `oce verify` does that.

Temporary. The pull request that advances ENGINE_PIN to an engine whose `oce verify` replays in
Checked execution itself (jscott3201/open-control-engine#1279) removes this script, its tests, its
fixture and its two gate steps.
"""

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools.lint.registry import read_rows

OCE = Path("target/gate/oce-tools/bin/oce")
REPORT = Path("target/gate/checked-replay.txt")
# Fixed, not the number of cores: the gate also runs on machines that other work shares.
WORKERS = 2
TIMEOUT_S = 60
EXECUTED = 0
# The engine's refusal classes, by the `tag` of a refusal in the report (oce-cli's README).
REFUSALS = (
    "InputType",
    "InputNonFinite",
    "InputDomain",
    "NonFiniteTime",
    "TimeOutOfRange",
    "TimeRegression",
    "NonFiniteTimeStep",
    "ModelTimeUnrepresentable",
    "Run",
    "Numeric, a result that is not finite",
    "WarningStorage",
)


def tick_times(clock: dict) -> list[float]:
    """The time of each tick, `k * step_s` from 0 to the horizon, as `oce verify` places them."""
    step, horizon = float(clock["step_s"]), float(clock["horizon_s"])
    if not step > 0 or round(horizon / step) * step != horizon:
        raise ValueError("no whole number of steps reaches the horizon")
    return [tick * step for tick in range(round(horizon / step) + 1)]


def observations(inputs: dict, times: list[float]) -> str:
    """The inputs as CSV, one row per tick. A step takes effect at the first tick at or after it."""
    columns = [[repr(time) for time in times]]
    for signal in inputs.values():
        steps = signal if isinstance(signal, list) else [{"t": 0, "value": signal}]
        cells, current = [], 0
        for time in times:
            while current + 1 < len(steps) and steps[current + 1]["t"] <= time:
                current += 1
            cells.append(json.dumps(steps[current]["value"]))
        columns.append(cells)
    rows = [("time", *inputs), *zip(*columns)]
    return "".join(",".join(row) + "\n" for row in rows)


def reason(refusal: dict) -> str:
    if refusal["cause"] == "missing-input":
        return f"no value for {refusal['path']}"
    tag = refusal["tag"]
    return REFUSALS[tag] if tag in range(len(REFUSALS)) else f"refusal tag {tag}"


def read_trace(trace: dict, exit_status: int, times: list[float]) -> tuple[int, str | None]:
    """The number of frames in the trace, and what is wrong with it."""
    ran, status = trace["times"], trace["status"]
    if trace["execution_mode"] != "checked":
        raise ValueError(f"ran in {trace['execution_mode']!r} execution, not in Checked")
    if trace["ignored_columns"]:
        raise ValueError(f"the graph has no input {trace['ignored_columns']}")
    refused = [frame for frame, value in enumerate(status) if value != EXECUTED]
    refusals = {row["frame"]: row for row in trace["refusals"]}
    if len(status) != len(ran) or sorted(refusals) != refused:
        raise ValueError("the trace's times, status and refusals disagree")
    problems = []
    if refused:
        first = refused[0]
        problems.append(
            f"frame {first} at {ran[first]} s refused ({reason(refusals[first])}); "
            f"{len(refused)} of {len(times)} frames refused"
        )
    if len(ran) != len(times):
        problems.append(f"{len(ran)} frames replayed, and the vectors hold {len(times)}")
    elif ran != times:
        problems.append("the frames ran at other times than the ticks of the vectors")
    if exit_status and not problems:
        raise ValueError(f"exit status {exit_status} with every frame executed")
    return len(ran), "; ".join(problems) or None


def replay(oce: Path, graph: Path, inputs: dict, times: list[float]) -> tuple[int, str | None]:
    result = subprocess.run(
        [oce, "replay", graph, "-", "--mode", "checked", "--on-refusal", "continue"],
        input=observations(inputs, times),
        capture_output=True,
        text=True,
        timeout=TIMEOUT_S,
        check=False,
    )
    # Exit 1 is a trace with a frame that did not execute. Any other status comes without a trace.
    if result.returncode not in (0, 1):
        detail = " ".join((result.stderr.strip() or result.stdout).split())
        raise ValueError(f"exit status {result.returncode}: {detail[-500:]}")
    try:
        return read_trace(json.loads(result.stdout)["trace"], result.returncode, times)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as error:
        raise ValueError(f"not a replay report: {error!r}") from None


def replay_faults(root: Path, oce: Path) -> tuple[str, list[str]]:
    """Replay every scenario of every registered fault. Returns the totals and the findings."""
    findings, runs = [], []
    faults = [Path(row["path"]) for row in read_rows(root) if row["kind"] == "fault"]
    if not faults:
        findings.append("registry.json: no fault bundle")
    for path in faults:
        try:
            vectors = json.loads((root / path / "vectors.json").read_bytes())
            times = tick_times(vectors["clock"])
            scenarios = [(path, times, s["name"], s["inputs"]) for s in vectors["scenarios"]]
        except (OSError, KeyError, TypeError, ValueError) as error:
            findings.append(f"{path}: vectors.json: {error!r}")
            continue
        if not scenarios:
            findings.append(f"{path}: no scenario")
        runs += scenarios

    def run(job: tuple) -> tuple[int, str | None]:
        path, times, name, inputs = job
        try:
            frames, problem = replay(oce, root / path / "graph.cxf.jsonld", inputs, times)
        except (KeyError, IndexError, TypeError, ValueError, subprocess.TimeoutExpired) as error:
            frames, problem = 0, f"oce replay: {error}"
        return frames, problem and f"{path}: scenario {name}: {problem}"

    with ThreadPoolExecutor(WORKERS) as workers:
        results = list(workers.map(run, runs))
    findings += [problem for _, problem in results if problem]
    totals = (
        f"{len(faults)} fault bundles, {len(runs)} scenarios, "
        f"{sum(frames for frames, _ in results)} frames"
    )
    return totals, findings


def main(root: Path = ROOT, oce: Path | None = None) -> int:
    report = root / REPORT
    report.unlink(missing_ok=True)
    try:
        totals, findings = replay_faults(root, oce or root / OCE)
    except (OSError, TypeError, ValueError) as error:
        print(f"checked replay: {error}")
        return 1
    if findings:
        print("\n".join(findings))
        print(f"checked replay: FAILED, {len(findings)} finding(s) in {totals}")
        return 1
    result = f"oce replay in Checked execution: {totals}, none refused"
    print(result)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(result + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

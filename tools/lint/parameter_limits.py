"""Replay each rule with its divisors at the smallest value its card allows (SCHEMA.md, X-4).

One scenario shows that the value does not break the arithmetic, not that the rule still judges well
there. The scenario must reach the division, or the check shows nothing. Two controls on the same
frames enforce that: with the parameter at 0 the engine must refuse a named frame because a result is
not finite, and with the parameter raised to its default the outputs must differ from the expected
ones. A default that equals the smallest value would raise nothing, so that one is doubled instead.

The pinned oce does every load and every replay, in Checked execution. This tool only writes a
scratch copy of the rule's graph, outside the tree, with the values of those parameters replaced and
nothing else (AGENTS.md, standing rule 5). Whatever it prints about a copy carries the content id of
the original graph and the values that were replaced, never the content id of the copy.
"""

import csv
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.lint.fault_bundle import NAMESPACE, finite_number, read_card, read_graph

SCENARIOS = Path("evidence/parameter-limits.json")
SCHEMA = "ocl/parameter-limits/v1"
ENTRY_KEYS = {
    "id",
    "description",
    "inputs",
    "frames",
    "expect",
    "refused_at_zero",
}
EXECUTED = 0
NUMERIC_REFUSAL = 9  # the engine's step tag for a result that is not finite


def read_scenarios(path: Path) -> dict[str, dict]:
    """The entries of evidence/parameter-limits.json by rule id; none if there is no file."""
    if not path.is_file():
        return {}
    data = json.loads(path.read_bytes())
    if data.keys() != {"schema", "rules"} or data["schema"] != SCHEMA:
        raise ValueError(f"must hold exactly schema {SCHEMA!r} and rules")
    ids = [entry["id"] for entry in data["rules"]]
    if ids != sorted(set(ids)):
        raise ValueError("rules must be in id order, each once")
    return {entry["id"]: entry for entry in data["rules"]}


def check_entry(entry: dict, card: dict, floors: dict) -> None:
    if entry.keys() != ENTRY_KEYS:
        raise ValueError(f"an entry has exactly the keys {sorted(ENTRY_KEYS)}")
    if not isinstance(entry["description"], str) or not entry["description"].strip():
        raise ValueError("description must say what the frames show")
    if sorted(entry["inputs"]) != sorted(card["points"]):
        raise ValueError("inputs must be the points of the card")
    frames = entry["frames"]
    if not frames or any(len(row) != 1 + len(entry["inputs"]) for row in frames):
        raise ValueError("each frame needs the time and one value per input")
    if not all(
        finite_number(row[0])
        and all(isinstance(value, bool) or finite_number(value) for value in row[1:])
        for row in frames
    ):
        raise ValueError("a frame holds finite numbers and Booleans only")
    times = [row[0] for row in frames]
    if times[0] != 0 or any(b <= a for a, b in zip(times, times[1:])):
        raise ValueError("frame times must start at 0 and increase")
    expect = entry["expect"]
    if expect.keys() != {output["name"] for output in card["outputs"]}:
        raise ValueError("expect must name every output of the card")
    if any(len(values) != len(frames) for values in expect.values()):
        raise ValueError("expect needs one value per frame for each output")
    if entry["refused_at_zero"].keys() != floors.keys():
        raise ValueError(
            f"refused_at_zero must name the parameters with a min: {sorted(floors)}"
        )
    if any(time not in times for time in entry["refused_at_zero"].values()):
        raise ValueError("refused_at_zero must give the time of a frame")


def parameter_paths(params: dict, values: dict) -> dict:
    """The value for each block parameter that a set of card parameter values sets."""
    paths = {}
    for name, value in values.items():
        named = params[name]["cxf"]
        for path in [named] if isinstance(named, str) else named:
            paths[path] = float(value)
    return paths


def write_copy(graph: Path, sequence: str, paths: dict, target: Path) -> None:
    """Write the graph with the given Real parameter values replaced and nothing else."""
    document = json.loads(graph.read_bytes())
    root = NAMESPACE + sequence
    nodes = {node["@id"]: node for node in document["@graph"]}
    for path, value in paths.items():
        literal = nodes[f"{root}.{path}"]["S231:value"]
        if literal.keys() != {"@value", "@type"} or not literal["@type"].endswith("#double"):
            raise ValueError(f"{path} is not a Real parameter")
        literal["@value"] = repr(value)
    target.write_text(json.dumps(document))


def replay(oce: Path, graph: Path, observations: Path) -> dict:
    result = subprocess.run(
        [oce, "replay", graph, observations, "--mode", "checked"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode not in (0, 1):
        codes = [error["code"] for error in json.loads(result.stdout)["errors"]]
        raise ValueError(f"oce replay refused the copy: {codes}")
    trace = json.loads(result.stdout)["trace"]
    if trace["execution_mode"] != "checked":
        raise ValueError("oce replay did not run in Checked execution")
    return trace


def outputs(trace: dict) -> dict:
    return {row["path"].rsplit(".", 1)[1]: row["values"] for row in trace["outputs"]}


def check_rule(oce: Path, directory: Path, card: dict, floors: dict, entry: dict) -> list[str]:
    """Run the scenario at each min, and both controls. Returns one line per replay."""
    check_entry(entry, card, floors)
    params = card["params"]
    sequence = directory.name.lower().replace("-", "_")
    read_graph(directory / "graph.cxf.jsonld", sequence)
    original = subprocess.check_output(
        [oce, "id", "graph.cxf.jsonld"], cwd=directory, text=True
    ).strip()
    times = [row[0] for row in entry["frames"]]
    lines = []

    with TemporaryDirectory() as temporary:
        scratch = Path(temporary)
        observations = scratch / "observations.csv"
        with observations.open("w", newline="") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(["time", *entry["inputs"]])
            writer.writerows(
                [str(v).lower() if isinstance(v, bool) else repr(v) for v in row]
                for row in entry["frames"]
            )

        def run(values: dict) -> tuple[str, dict]:
            copy = scratch / "graph.cxf.jsonld"
            write_copy(
                directory / "graph.cxf.jsonld",
                sequence,
                parameter_paths(params, values),
                copy,
            )
            replaced = ", ".join(f"{name} = {value}" for name, value in values.items())
            label = f"{directory.name} ({original}) with {replaced}"
            try:
                return label, replay(oce, copy, observations)
            except ValueError as error:
                raise ValueError(f"{label}: {error}") from None

        def executed(values: dict) -> tuple[str, dict]:
            label, trace = run(values)
            if trace["times"] != times or set(trace["status"]) != {EXECUTED}:
                raise ValueError(f"{label}: the engine refused a frame: {trace['refusals']}")
            return label, trace

        if len(floors) > 1:
            for name, value in floors.items():
                label, _ = executed({name: value})
                lines.append(f"{label}: {len(times)} frames executed")
        label, trace = executed(floors)
        if outputs(trace) != entry["expect"]:
            raise ValueError(
                f"{label}: outputs {outputs(trace)} differ from {entry['expect']}"
            )
        lines.append(f"{label}: {len(times)} frames executed, outputs as expected")

        for name, time in entry["refused_at_zero"].items():
            label, trace = run({**floors, name: 0.0})
            refused = [
                (times[row["frame"]], row["cause"], row.get("tag"))
                for row in trace["refusals"]
            ]
            before = trace["status"][: times.index(time)]
            if refused != [(time, "engine", NUMERIC_REFUSAL)] or any(
                status != EXECUTED for status in before
            ):
                raise ValueError(
                    f"{label}: the scenario does not reach the division: the frame at {time} s must be "
                    f"the first one refused, for a result that is not finite; refusals {refused}"
                )
            lines.append(f"{label}: refused at {time} s, as it must be")

        for name, value in floors.items():
            default = params[name]["default"]
            label, trace = executed({**floors, name: default if default > value else 2 * value})
            if outputs(trace) == entry["expect"]:
                raise ValueError(
                    f"{label}: the larger value gives the same outputs, so the frames do not need "
                    "the smallest one"
                )
            lines.append(f"{label}: outputs differ, as they must")
    return lines


def verify_limits(root: Path, oce: Path, faults: list[Path]) -> tuple[list[str], list[str]]:
    """Check every fault whose card states a min. Returns report lines and findings."""
    lines, findings = [], []
    try:
        entries = read_scenarios(root / SCENARIOS)
    except (KeyError, TypeError, AttributeError, ValueError) as error:
        return [], [f"{SCENARIOS}: {error} (X-4)"]
    rules = parameters = 0
    for path in faults:
        card, _ = read_card(root / path)
        floors = {name: spec["min"] for name, spec in card["params"].items() if "min" in spec}
        entry = entries.pop(path.name, None)
        if not floors and entry is None:
            continue
        try:
            if entry is None:
                raise ValueError(f"its card states a min, and {SCENARIOS} has no entry for it")
            if not floors:
                raise ValueError(f"{SCENARIOS} has an entry, and its card states no min")
            lines += check_rule(oce, root / path, card, floors, entry)
            rules += 1
            parameters += len(floors)
        except subprocess.CalledProcessError as error:
            findings.append(f"{path}: oce {error.cmd[1]} exited with status {error.returncode} (X-4)")
        except (KeyError, TypeError, AttributeError, ValueError) as error:
            findings.append(f"{path}: {error} (X-4)")
    findings += [f"{SCENARIOS}: {name} is not a registered fault (X-4)" for name in entries]
    if lines:
        lines.append(
            f"oce replay, Checked: {parameters} divisors of {rules} faults keep every frame finite at "
            "their smallest value, one scenario per fault, and at 0 each refuses it (the arithmetic "
            "holds; not evidence that the rule judges well there)"
        )
    return lines, findings

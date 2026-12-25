"""Offline external-dataset inspection and CXF replay CLI."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import statistics
import subprocess
import sys
import tempfile
from datetime import UTC, datetime, time
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.dataset_harness.adapters import ADAPTERS
from tools.dataset_harness.adapters.lbl_fpu import (
    KNOWN_RULES,
    DatasetError,
    LoadedCase,
    conversion_description,
)

RESULT_SCHEMA = "cxf-library/dataset-validation/v1"
TRACE_SCHEMA = "oce-report/1"
ENGINE_PIN = (REPO / "ENGINE_PIN").read_text().strip()
MAX_TRACE_STDOUT_BYTES = 256 * 1024 * 1024
MAX_TRACE_STDERR_BYTES = 2 * 1024 * 1024
TRACE_TIMEOUT_S = 300
CONTENT_ID_PATTERN = re.compile(r"oce:canon1:[0-9a-f]{64}")


def parse_datetime_bound(value: str | None, *, end: bool = False) -> datetime | None:
    if value is None:
        return None
    if len(value) == 10:
        try:
            parsed_date = datetime.fromisoformat(value).date()
        except ValueError as exc:
            raise DatasetError(f"invalid date selector {value!r}; use YYYY-MM-DD") from exc
        return datetime.combine(parsed_date, time.max if end else time.min, tzinfo=UTC)
    candidate = value.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(candidate)
    except ValueError as exc:
        raise DatasetError(f"invalid date/time selector {value!r}; use YYYY-MM-DD or ISO-8601 with offset") from exc
    if parsed.tzinfo is None:
        raise DatasetError(f"date/time selector {value!r} must include an offset")
    return parsed


def parse_rules(value: str | None) -> list[str]:
    rules = list(KNOWN_RULES) if not value else [item.strip().upper() for item in value.split(",") if item.strip()]
    unknown = sorted(set(rules) - set(KNOWN_RULES))
    if unknown:
        raise DatasetError(f"unknown or unsupported rule ids: {unknown}")
    if len(rules) != len(set(rules)):
        raise DatasetError("rule selection contains duplicates")
    return rules


def rule_graph(rule: str) -> Path:
    return REPO / "faults" / "fpb" / rule / "graph.cxf.jsonld"


def rule_inputs(rule: str) -> list[str]:
    path = rule_graph(rule)
    if not path.is_file():
        raise DatasetError(f"missing committed rule graph {path}")
    document = json.loads(path.read_text())
    roots = [node for node in document.get("@graph", []) if node.get("@type") == "S231:Block"]
    if len(roots) != 1:
        raise DatasetError(f"{rule}: graph must contain exactly one root S231:Block")
    declared = roots[0].get("S231:hasInput", [])
    if isinstance(declared, dict):
        declared = [declared]
    inputs: list[str] = []
    for reference in declared:
        path_value = reference.get("@id")
        if not isinstance(path_value, str) or "." not in path_value:
            raise DatasetError(f"{rule}: malformed boundary input reference {reference!r}")
        inputs.append(path_value.rsplit(".", 1)[1])
    return inputs


def rule_content_id(rule: str) -> str:
    oce = REPO / "target/gate/oce-tools/bin/oce"
    engine = REPO.parent / "open-control"
    try:
        if oce.is_file():
            verifier_digest(None)
            command = [str(oce)]
            cwd = REPO
        else:
            cwd = engine
            revision = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=engine, text=True
            )
            if revision.strip() != ENGINE_PIN:
                raise DatasetError(
                    f"{rule}: sibling engine checkout differs from ENGINE_PIN"
                )
            subprocess.run(
                ["git", "diff", "--quiet", "HEAD", "--"], cwd=engine, check=True
            )
            command = [
                "cargo",
                "run",
                "--offline",
                "--locked",
                "--quiet",
                "-p",
                "oce-cli",
                "--",
            ]
        result = subprocess.run(
            [*command, "id", rule_graph(rule)],
            cwd=cwd,
            text=True,
            capture_output=True,
            check=True,
            timeout=TRACE_TIMEOUT_S,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise DatasetError(
            f"{rule}: cannot identify committed graph with pinned oce: {exc}. "
            "Run the repository gate to build oce, or use a clean sibling engine at ENGINE_PIN."
        ) from exc
    content_id = result.stdout.strip()
    if not CONTENT_ID_PATTERN.fullmatch(content_id):
        raise DatasetError(f"{rule}: pinned oce returned an invalid content id")
    return content_id


def verifier_digest(verifier: Path | None) -> str:
    binary = verifier or REPO / "target/gate/oce-tools/bin/oce"
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    if verifier is None:
        build = json.loads(binary.with_suffix(".build.json").read_text())
        if build != {"revision": ENGINE_PIN, "sha256": digest}:
            raise DatasetError("oce build does not match ENGINE_PIN or binary; rerun the gate")
    return "sha256:" + digest


def run_trace(
    verifier: Path | None,
    rule: str,
    loaded: LoadedCase,
    inputs: list[str],
    indices: list[int],
    expected_content_id: str,
) -> list[bool]:
    binary = (verifier or REPO / "target/gate/oce-tools/bin/oce").resolve()
    prefix = [sys.executable, str(binary)] if binary.suffix == ".py" else [str(binary)]
    command = [*prefix, "replay", str(rule_graph(rule)), "-", "--format", "json", "--render", "never"]
    with tempfile.TemporaryFile(mode="w+", newline="", encoding="utf-8") as source:
        writer = csv.writer(source)
        writer.writerow(["time", *inputs])
        for tick, index in enumerate(indices):
            row = loaded.rows[index]
            writer.writerow(
                [
                    tick * loaded.spec.step_s,
                    *(int(row[key]) if isinstance(row[key], bool) else row[key] for key in inputs),
                ]
            )
        source.seek(0)
        with tempfile.TemporaryFile() as stdout_file, tempfile.TemporaryFile() as stderr_file:
            try:
                completed = subprocess.run(
                    command,
                    cwd=REPO,
                    stdin=source,
                    stdout=stdout_file,
                    stderr=stderr_file,
                    timeout=TRACE_TIMEOUT_S,
                    check=False,
                )
            except subprocess.TimeoutExpired as exc:
                raise DatasetError(f"{rule}: verifier trace exceeded {TRACE_TIMEOUT_S}s timeout") from exc
            stdout_size = stdout_file.seek(0, 2)
            stderr_size = stderr_file.seek(0, 2)
            if stdout_size > MAX_TRACE_STDOUT_BYTES:
                raise DatasetError(f"{rule}: verifier trace exceeded the {MAX_TRACE_STDOUT_BYTES}-byte stdout limit")
            if stderr_size > MAX_TRACE_STDERR_BYTES:
                raise DatasetError(f"{rule}: verifier trace exceeded the {MAX_TRACE_STDERR_BYTES}-byte stderr limit")
            stdout_file.seek(0)
            stderr_file.seek(0)
            try:
                stdout = stdout_file.read().decode("utf-8")
                stderr = stderr_file.read().decode("utf-8")
            except UnicodeDecodeError as exc:
                raise DatasetError(f"{rule}: verifier trace output is not UTF-8") from exc
    if completed.returncode != 0:
        detail = stderr.strip() or stdout.strip()
        raise DatasetError(f"{rule}: verifier trace failed with exit {completed.returncode}: {detail[-2000:]}")
    try:
        report = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise DatasetError(f"{rule}: verifier returned non-JSON trace output") from exc
    return observed_faults(report, expected_content_id, len(indices), loaded.spec.step_s)


def observed_faults(report: Any, expected_content_id: str, count: int, step_s: int) -> list[bool]:
    if (
        not isinstance(report, dict)
        or report.get("schema") != TRACE_SCHEMA
        or report.get("command") != "replay"
        or report.get("ok") is not True
    ):
        raise DatasetError("expected a successful oce replay report")
    if report.get("content_id") != expected_content_id:
        raise DatasetError("replay content id does not match graph")
    trace = report.get("trace")
    if not isinstance(trace, dict):
        raise DatasetError("missing replay trace")
    times = trace.get("times")
    if (
        not isinstance(times, list)
        or len(times) != count
        or any(type(t) not in (int, float) or t != i * step_s for i, t in enumerate(times))
    ):
        raise DatasetError("trace times do not cover the requested cadence")
    statuses = trace.get("status")
    if (
        not isinstance(statuses, list)
        or len(statuses) != count
        or any(type(status) is not int or status != 0 for status in statuses)
    ):
        raise DatasetError("expected an observed status for every frame")
    outputs = trace.get("outputs")
    if not isinstance(outputs, list) or not all(
        isinstance(column, dict) and isinstance(column.get("path"), str) for column in outputs
    ):
        raise DatasetError("malformed trace outputs")
    faults = [column for column in outputs if column["path"].endswith(".yFault")]
    if len(faults) != 1 or faults[0].get("kind") != "Boolean":
        raise DatasetError("expected exactly one Boolean .yFault output")
    values = faults[0].get("values")
    if not isinstance(values, list) or len(values) != count or not all(isinstance(v, bool) for v in values):
        raise DatasetError("expected a Boolean yFault value for every frame")
    return values


def _episode_count(values: list[bool], segment_starts: set[int]) -> int:
    episodes = 0
    previous = False
    for index, value in enumerate(values):
        if index in segment_starts:
            previous = False
        if value and not previous:
            episodes += 1
        previous = value
    return episodes


def replay_case_rule(
    loaded: LoadedCase,
    rule: str,
    verifier: Path | None,
) -> dict[str, Any]:
    inputs = rule_inputs(rule)
    missing_inputs = sorted(set(inputs) - set(loaded.spec.mappings))
    segments = [] if missing_inputs else loaded.evaluable_segments(rule, inputs)
    mapping = loaded.mapping_report(inputs)
    definitions = [
        {
            "name": gate.name,
            "source_column": gate.column,
            "description": gate.description,
            "applies_to": list(gate.applies_to),
            "inventory_evidence": gate.inventory_evidence,
            "proxy": gate.proxy,
            "derived_from": list(gate.derived_from),
        }
        for gate in loaded.spec.gates.values()
        if "*" in gate.applies_to or rule in gate.applies_to
    ]
    notes: list[str] = []
    if missing_inputs:
        notes.append(f"NO_EVAL: missing canonical inputs {missing_inputs}")
    if loaded.timeline["missing_intervals"]:
        notes.append("Source gaps split evaluator state; no interpolation was performed")
    if loaded.spec.label == "faulted" and rule not in loaded.spec.expected_rules:
        notes.append("Fault inventory does not label this rule as a target; alarm behavior is not counted as TPR")
    if loaded.spec.label == "faulted" and rule in loaded.spec.expected_rules:
        notes.append("TPR and latency use only evaluable samples at or after the manifest fault_start")

    fault_values: list[bool] = []
    sample_timestamps: list[datetime] = []
    segment_starts: set[int] = set()
    digest = verifier_digest(verifier) if segments else None
    expected_content_id = rule_content_id(rule) if segments else None
    for segment_number, indices in enumerate(segments, start=1):
        name = f"{loaded.spec.case_id}__segment_{segment_number:04d}"
        assert expected_content_id is not None
        try:
            values = run_trace(verifier, rule, loaded, inputs, indices, expected_content_id)
        except DatasetError as exc:
            raise DatasetError(f"{rule} {name}: {exc}") from exc
        segment_starts.add(len(fault_values))
        sample_timestamps.extend(loaded.timestamps[index] for index in indices)
        fault_values.extend(values)

    alarm_samples = sum(fault_values)
    episodes = _episode_count(fault_values, segment_starts)
    is_target_fault = loaded.spec.label == "faulted" and rule in loaded.spec.expected_rules
    post_fault = [
        (timestamp, value)
        for timestamp, value in zip(sample_timestamps, fault_values)
        if loaded.spec.fault_start is not None and timestamp >= loaded.spec.fault_start
    ] if is_target_fault else []
    target_alarm_samples = sum(value for _, value in post_fault)
    target_alarm_onsets: list[datetime] = []
    previous = False
    for index, (timestamp, value) in enumerate(zip(sample_timestamps, fault_values)):
        if index in segment_starts:
            previous = False
        if (
            is_target_fault
            and loaded.spec.fault_start is not None
            and timestamp >= loaded.spec.fault_start
            and value
            and not previous
        ):
            target_alarm_onsets.append(timestamp)
        previous = value
    detected = bool(target_alarm_onsets)
    latency: float | None = None
    if detected and loaded.spec.fault_start is not None:
        first_alarm = min(target_alarm_onsets)
        latency = (first_alarm - loaded.spec.fault_start).total_seconds()
    target_pair_evaluable = int(is_target_fault and bool(post_fault))
    metrics = {
        "evaluable_samples": len(fault_values),
        "alarm_samples": alarm_samples,
        "alarm_episodes": episodes,
        "fault_free_alarm_samples": alarm_samples if loaded.spec.label == "fault_free" else 0,
        "fault_free_alarm_episodes": episodes if loaded.spec.label == "fault_free" else 0,
        "fault_free_evaluable_samples": len(fault_values) if loaded.spec.label == "fault_free" else 0,
        "fault_free_alarm_sample_rate": (
            alarm_samples / len(fault_values) if loaded.spec.label == "fault_free" and fault_values else None
        ),
        "target_post_fault_evaluable_samples": len(post_fault),
        "target_post_fault_alarm_samples": target_alarm_samples,
        "target_post_fault_alarm_episodes": len(target_alarm_onsets),
        "target_declared_rule_case_pairs": int(is_target_fault),
        "target_detected_rule_case_pairs": int(detected),
        "target_evaluable_rule_case_pairs": target_pair_evaluable,
        "median_detection_latency_s": latency,
    }
    return {
        "case": loaded.spec.case_id,
        "rule": rule,
        "subtype": loaded.spec.subtype,
        "label": loaded.spec.label,
        "inventory_evidence": loaded.spec.inventory_evidence,
        "fault_class": loaded.spec.fault_class,
        "severity": loaded.spec.severity,
        "mapping": mapping,
        "gating": {
            "description": "Logical AND of the listed rule-applicable host gates plus point validity; evaluator state resets across invalid windows",
            "definitions": definitions,
            "startup_lead_s": loaded.spec.startup_lead_s,
            "evaluable_samples": len(fault_values),
            "segments": len(segments),
            "source_timeline": loaded.timeline,
        },
        "metrics": metrics,
        "notes": notes,
        "_execution": {
            "engine_source_revision": ENGINE_PIN if segments and verifier is None else None,
            "rule_content_id": expected_content_id,
            "verifier_sha256": digest,
            "graph_sha256": "sha256:"
            + hashlib.sha256(rule_graph(rule).read_bytes()).hexdigest(),
            "card_sha256": "sha256:"
            + hashlib.sha256(
                (REPO / "faults" / "fpb" / rule / "card.md").read_bytes()
            ).hexdigest(),
        },
    }


def selected_cases(adapter: Any, args: argparse.Namespace) -> list[Any]:
    case_ids = None
    if getattr(args, "case", None):
        tokens = [item.strip() for item in args.case.split(",")]
        if any(not token for token in tokens):
            raise DatasetError("case selection contains an empty id")
        if len(tokens) != len(set(tokens)):
            raise DatasetError("case selection contains duplicates")
        case_ids = set(tokens)
    label = getattr(args, "case_kind", None)
    label = label.replace("-", "_") if label else None
    return adapter.select_cases(
        subtype=getattr(args, "subtype", None),
        label=label,
        severity=getattr(args, "severity", None),
        case_ids=case_ids,
    )


def print_inspection_header(adapter: Any) -> None:
    print(f"adapter: {adapter.slug}/{adapter.version}")
    print(f"dataset: {adapter.name} (DOI {adapter.doi})")


def print_case_inspection(loaded: LoadedCase, rules: list[str]) -> None:
    timeline = loaded.timeline
    print(
        f"case {loaded.spec.case_id}: subtype={loaded.spec.subtype} label={loaded.spec.label} "
        f"severity={loaded.spec.severity or '-'} rows={timeline['rows']} "
        f"duplicates={timeline['duplicates']} out_of_order={timeline['out_of_order']} "
        f"missing_intervals={len(timeline['missing_intervals'])} "
        f"irregular_intervals={timeline['irregular_intervals']} dropped_rows={timeline['dropped_rows']}"
    )
    print(f"  case inventory evidence: {loaded.spec.inventory_evidence}")
    for point, binding in sorted(loaded.spec.mappings.items()):
        conversion = conversion_description(binding.source_unit, binding.target_unit)
        print(
            f"  mapping {point}: column={binding.column!r}; kind={binding.kind}; "
            f"units={binding.source_unit}->{binding.target_unit}; conversion={conversion}; "
            f"inventory_evidence={binding.inventory_evidence!r}"
        )
        if binding.proxy:
            print(f"    proxy: {binding.proxy}")
        if binding.readiness:
            print(f"    readiness: {json.dumps(binding.readiness, sort_keys=True)}")
        if binding.independent is not None or binding.derived_from:
            print(
                f"    independent={binding.independent}; evidence={binding.independence_evidence!r}; "
                f"derived_from={list(binding.derived_from)}"
            )
    for gate in sorted(loaded.spec.gates.values(), key=lambda item: item.name):
        print(
            f"  gate {gate.name}: column={gate.column!r}; applies_to={list(gate.applies_to)}; "
            f"description={gate.description!r}; inventory_evidence={gate.inventory_evidence!r}; "
            f"proxy={gate.proxy!r}; derived_from={list(gate.derived_from)}"
        )
    for rule in rules:
        inputs = rule_inputs(rule)
        missing = sorted(set(inputs) - set(loaded.spec.mappings))
        segments = [] if missing else loaded.evaluable_segments(rule, inputs)
        samples = sum(len(segment) for segment in segments)
        proxy_points = [
            point for point in inputs if point in loaded.spec.mappings and loaded.spec.mappings[point].proxy
        ]
        state = "NO_EVAL" if missing or not samples else "evaluable"
        print(
            f"  {rule}: {state}; samples={samples}; segments={len(segments)}; "
            f"missing={missing or '-'}; proxies={proxy_points or '-'}"
        )


def command_inspect(args: argparse.Namespace) -> int:
    adapter = ADAPTERS[args.adapter](args.dataset)
    rules = parse_rules(args.rules)
    cases = selected_cases(adapter, args)
    start = parse_datetime_bound(getattr(args, "start", None))
    end = parse_datetime_bound(getattr(args, "end", None), end=True)
    print_inspection_header(adapter)
    bad = False
    for case in cases:
        loaded = adapter.load_case(case, start=start, end=end, strict_timeline=False)
        print_case_inspection(loaded, rules)
        bad = bad or bool(
            loaded.timeline["duplicates"]
            or loaded.timeline["out_of_order"]
            or loaded.timeline["irregular_intervals"]
        )
    if bad:
        print("replay status: blocked by duplicate/out-of-order/irregular timestamps")
    return 0


def command_replay(args: argparse.Namespace) -> int:
    adapter = ADAPTERS[args.adapter](args.dataset)
    rules = parse_rules(args.rules)
    cases = selected_cases(adapter, args)
    start = parse_datetime_bound(getattr(args, "start", None))
    end = parse_datetime_bound(getattr(args, "end", None), end=True)
    output = args.output.resolve()
    protected_roots = [
        adapter.root,
        REPO / "faults",
        REPO / "points",
        REPO / "playbooks",
        REPO / "clusters",
        REPO / "tools" / "dataset_harness" / "tests" / "fixtures",
    ]
    repository_target = (REPO / "target").resolve()
    repository_root = REPO.resolve()
    if (output == repository_root or repository_root in output.parents) and (
        output != repository_target and repository_target not in output.parents
    ):
        raise DatasetError("replay output inside the repository must stay under the ignored target/ directory")
    for protected in (path.resolve() for path in protected_roots):
        if output == protected or protected in output.parents:
            raise DatasetError(f"refusing to write replay output inside protected source/artifact tree {protected}")
    if output.exists() and not output.is_file():
        raise DatasetError(f"replay output must be a file path, not a directory: {output}")
    dataset_fingerprint = adapter.fingerprint(cases)
    output.parent.mkdir(parents=True, exist_ok=True)
    print_inspection_header(adapter)
    results: list[dict[str, Any]] = []
    for case in cases:
        loaded = adapter.load_case(case, start=start, end=end, strict_timeline=True)
        print_case_inspection(loaded, rules)
        results.extend(replay_case_rule(loaded, rule, args.verifier) for rule in rules)

    verifier_sha256 = None
    rule_identities: dict[str, dict[str, Any]] = {}
    engine_source_revisions: set[str] = set()
    for result in results:
        identity = result.pop("_execution")
        digest = identity.pop("verifier_sha256")
        if digest is not None:
            if verifier_sha256 is not None and digest != verifier_sha256:
                raise DatasetError("verifier changed during replay")
            verifier_sha256 = digest
        rule = result["rule"]
        if identity["engine_source_revision"] is not None:
            engine_source_revisions.add(identity["engine_source_revision"])
        existing = rule_identities.get(rule)
        if existing is None:
            rule_identities[rule] = identity
            continue
        if existing["graph_sha256"] != identity["graph_sha256"] or existing["card_sha256"] != identity["card_sha256"]:
            raise DatasetError(f"{rule}: graph/card identity changed between selected cases")
        for field in ("engine_source_revision", "rule_content_id"):
            if existing[field] is not None and identity[field] is not None and existing[field] != identity[field]:
                raise DatasetError(f"{rule}: {field} changed between selected cases")
            if existing[field] is None:
                existing[field] = identity[field]
    if len(engine_source_revisions) > 1:
        raise DatasetError("verifier engine revision changed during replay")
    if adapter.fingerprint(cases) != dataset_fingerprint:
        raise DatasetError("dataset or manifest changed during replay; discard mixed-source results and rerun")

    latencies = [
        result["metrics"]["median_detection_latency_s"]
        for result in results
        if result["metrics"]["median_detection_latency_s"] is not None
    ]
    fault_free_evaluable = sum(result["metrics"]["fault_free_evaluable_samples"] for result in results)
    fault_free_alarms = sum(result["metrics"]["fault_free_alarm_samples"] for result in results)
    target_evaluable_pairs = sum(result["metrics"]["target_evaluable_rule_case_pairs"] for result in results)
    target_detected_pairs = sum(result["metrics"]["target_detected_rule_case_pairs"] for result in results)
    target_declared_pairs = sum(result["metrics"]["target_declared_rule_case_pairs"] for result in results)
    git_revision = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True, check=False
    )
    if git_revision.returncode != 0:
        raise DatasetError(f"cannot identify library revision: {git_revision.stderr.strip()}")
    git_status = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=no"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )
    if git_status.returncode != 0:
        raise DatasetError(f"cannot identify library worktree state: {git_status.stderr.strip()}")
    verifier_path = None
    mode = "not-run"
    if verifier_sha256 is not None:
        if verifier_digest(args.verifier) != verifier_sha256:
            raise DatasetError("verifier changed during replay")
        verifier_path = (args.verifier or REPO / "target/gate/oce-tools/bin/oce").resolve()
        mode = "explicit-untrusted" if args.verifier else "pinned"
    document = {
        "schema": RESULT_SCHEMA,
        "adapter": f"{adapter.slug}/{adapter.version}",
        "execution": {
            "library_git_revision": git_revision.stdout.strip(),
            "library_git_dirty": bool(git_status.stdout.strip()),
            "engine_pin": ENGINE_PIN,
            "engine_source_revisions": sorted(engine_source_revisions),
            "verifier": {
                "mode": mode,
                "path": str(verifier_path) if verifier_path else None,
                "sha256": verifier_sha256,
            },
            "tool_sha256": {
                path.relative_to(REPO).as_posix(): "sha256:"
                + hashlib.sha256(path.read_bytes()).hexdigest()
                for path in [
                    REPO / "tools" / "dataset_harness" / "harness.py",
                    REPO / "tools" / "dataset_harness" / "adapters" / "lbl_fpu.py",
                    REPO / "tools" / "dataset_harness" / "result.schema.json",
                ]
            },
            "point_dictionary_sha256": "sha256:"
            + hashlib.sha256(
                (REPO / "points" / "fpb.points.json").read_bytes()
            ).hexdigest(),
            "rules": rule_identities,
        },
        "dataset": {
            "name": adapter.name,
            "doi": adapter.doi,
            "inventory": adapter.manifest["dataset"]["inventory"],
            "version": adapter.manifest["dataset"]["version"],
            "local_fingerprint": dataset_fingerprint,
            "cases": len(cases),
        },
        "selection": {
            "rules": rules,
            "cases": [case.case_id for case in cases],
            "subtype": args.subtype,
            "case_kind": args.case_kind,
            "severity": args.severity,
            "start": args.start,
            "end": args.end,
        },
        "summary": {
            "results": len(results),
            "evaluable_samples": sum(
                result["metrics"]["evaluable_samples"] for result in results
            ),
            "fault_free_evaluable_samples": fault_free_evaluable,
            "fault_free_alarm_samples": fault_free_alarms,
            "fault_free_alarm_episodes": sum(
                result["metrics"]["fault_free_alarm_episodes"] for result in results
            ),
            "fault_free_alarm_sample_rate": (
                fault_free_alarms / fault_free_evaluable
                if fault_free_evaluable
                else None
            ),
            "target_detected_rule_case_pairs": target_detected_pairs,
            "target_evaluable_rule_case_pairs": target_evaluable_pairs,
            "target_declared_rule_case_pairs": target_declared_pairs,
            "target_detection_rate": (
                target_detected_pairs / target_evaluable_pairs
                if target_evaluable_pairs
                else None
            ),
            "median_detection_latency_s": statistics.median(latencies)
            if latencies
            else None,
        },
        "results": results,
        "notes": [
            "Rates use fault-free evaluable samples, never all source rows, as the denominator.",
            "Target detection rates count inventory-labeled rule-case pairs with post-fault evaluable samples.",
            "This result is dataset- and mapping-specific evidence, not a field-performance guarantee.",
        ],
    }
    output.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n")
    print(f"wrote {output}")
    return 0


def add_selectors(parser: argparse.ArgumentParser, *, rules: bool) -> None:
    parser.add_argument("--adapter", choices=sorted(ADAPTERS), required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    if rules:
        parser.add_argument("--rules", help="comma-separated rule ids; defaults to every FPB rule, FPB-0002..FPB-0008")
    else:
        parser.add_argument("--rules", help="optional comma-separated rules for the inspection report")
    parser.add_argument("--case", help="comma-separated case ids")
    parser.add_argument("--subtype", choices=["parallel", "series"])
    parser.add_argument("--case-kind", choices=["fault-free", "faulted"])
    parser.add_argument("--severity")
    parser.add_argument("--start", help="inclusive YYYY-MM-DD or ISO-8601 timestamp")
    parser.add_argument("--end", help="inclusive YYYY-MM-DD or ISO-8601 timestamp")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("list-adapters", help="list offline adapters")
    inspect_parser = subparsers.add_parser("inspect", help="validate inventory mappings and evaluability")
    add_selectors(inspect_parser, rules=False)
    replay_parser = subparsers.add_parser(
        "replay", help="compute metrics with pinned oce replay"
    )
    add_selectors(replay_parser, rules=True)
    replay_parser.add_argument(
        "--output",
        type=Path,
        default=REPO / "target" / "dataset-harness" / "lbl-fpu-results.json",
    )
    replay_parser.add_argument(
        "--verifier",
        type=Path,
        help="untrusted oce replay test double for contract tests",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "list-adapters":
            for slug, adapter in sorted(ADAPTERS.items()):
                print(f"{slug}/{adapter.version}\t{adapter.description}")
            return 0
        if args.command == "inspect":
            return command_inspect(args)
        return command_replay(args)
    except (DatasetError, OSError, UnicodeError, csv.Error, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

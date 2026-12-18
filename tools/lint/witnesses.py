"""Check, and run with the pinned `oce`, the witnesses under `evidence/<ID>/witnesses/`.

A **witness** is gated evidence about a fault rule that the bundle's own `vectors.json` cannot
carry (SCHEMA.md, "Witnesses"; decision 6 of
`docs/design/event-counters-under-cdl-event-semantics.md`). The bundle's vectors run at one clock,
the tick the card is commissioned at. A **clock witness** runs the rule's stamped graph at another
clock, states `yFault` and `yWindowValid` at every frame, and names the mutants it must kill: a
faster clock with events off the sample grid kills each lane's bypassed `Sampler`, which is an
equivalent mutant at the bundle's clock, and a slower clock pins the NO_EVAL of a host that fails
the card's clock condition. Replay witnesses, a frame list with expected outputs (#265), will join
the same folder and the same `mutants/`.

    python3 tools/lint/witnesses.py                # W-1 to W-7: the files' shape; no engine
    python3 tools/lint/witnesses.py --oce OCE      # also W-8 and W-9, with the pinned oce

The first form runs in the lint job. The second runs in the verify job: every witness mutant is
checked with `oce fmt --check`, `oce validate` and `oce emit` (its committed CXF must equal a fresh
emit), and every witness with `oce verify --require-mutants-caught` against the bundle's committed
`graph.cxf.jsonld`. The gate keeps no receipt of a witness: it reads the one `oce verify` writes
into a scratch folder and fails unless every scenario passed and every listed mutant was caught by
an expectation.

What it is not. It loads, replays and compares no graph: it reads JSON and file names, calls the
pinned `oce`, and reads the reports and receipts `oce` writes. Every file is bounded before it is
read, and every refusal is a line naming the file and the rule, with exit 1 and no traceback.
"""

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.lint.fault_bundle import NAMESPACE, read_graph  # noqa: E402
from tools.lint.registry import read_rows  # noqa: E402

VECTORS_SCHEMA = "oce/vectors/v1"
RECEIPT_SCHEMA = "oce/receipt/v1"
WITNESSES = "witnesses"
MUTANTS = "mutants"
# The two outputs a clock witness states at every frame.
STATED_OUTPUTS = ("yFault", "yWindowValid")
# The engine's bounds at ENGINE_PIN (docs/design/vectors.md, "CLI" and "Clock"): a vector file
# is read up to 4 MiB, a CXF document up to 8 MiB, the text form up to 4 MiB, and a clock has at
# most 2^24 ticks. The receipt of a set inside those bounds is far below the receipt bound here.
MAX_VECTOR_BYTES = 4 * 1024 * 1024
MAX_TEXT_BYTES = 4 * 1024 * 1024
MAX_CXF_BYTES = 8 * 1024 * 1024
MAX_RECEIPT_BYTES = 64 * 1024 * 1024
MAX_TICKS = 16_777_216
# The walk of `evidence/` and of each witness folder stops, refused, past this many entries.
MAX_ENTRIES = 65_536
# A witness file is `clock-<name>.json`; a mutant is `mutants/<name>.oce` and its CXF (M-1).
WITNESS_FILE = re.compile(r"clock-([a-z0-9][a-z0-9_]{0,63})\.json")
MUTANT_FILE = re.compile(r"([a-z][a-z0-9_]{0,127})\.(oce|cxf\.jsonld)")
MUTANT_PATH = re.compile(r"mutants/([a-z][a-z0-9_]{0,127})\.cxf\.jsonld")
BUNDLE_PATH = re.compile(r"faults/[a-z]+/([A-Z]+-[0-9]{4})")
# M-6: a mutant counts as caught only when an expectation rejected it.
CAUGHT_BY_EXPECTATION = ("value-mismatch", "diagnostic-missing")
# A window that is compared within a band, or only where `when` holds, does not state an output
# exactly at every tick (W-5).
INEXACT_WINDOW_KEYS = ("within", "of", "when")
OCE_TIMEOUT_S = 900


class WitnessError(ValueError):
    """A file is refused; the message names it and the rule."""


@dataclass(frozen=True)
class Witness:
    """One clock witness that passed W-3 to W-7: its file, clock and listed mutant paths."""

    path: Path
    step_s: float
    mutants: tuple[str, ...]


@dataclass(frozen=True)
class Folder:
    """One `evidence/<ID>/witnesses/` folder: its bundle, its witnesses and its mutant names."""

    bundle: str
    sequence: str
    graph: Path
    directory: Path
    witnesses: tuple[Witness, ...]
    mutants: tuple[str, ...]


@dataclass(frozen=True)
class Totals:
    """What a run with the pinned `oce` observed."""

    witnesses: int
    rules: int
    scenarios: int
    mutants: int


def count(number: int, noun: str) -> str:
    plural = noun + ("es" if noun.endswith("s") else "s")
    return f"{number} {noun if number == 1 else plural}"


def label(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix() if path.is_relative_to(root) else path.name


def read_bounded(path: Path, limit: int, what: str) -> bytes:
    """The bytes of a regular file of at most `limit` bytes; never follows a symbolic link."""
    if path.is_symlink() or not path.is_file():
        raise WitnessError(f"{what}: not a regular file")
    try:
        if path.stat().st_size > limit:
            raise WitnessError(f"{what}: larger than {limit} bytes")
        with path.open("rb") as handle:
            data = handle.read(limit + 1)
    except OSError as error:
        raise WitnessError(f"{what}: cannot be read: {error.strerror or error}") from None
    if len(data) > limit:
        raise WitnessError(f"{what}: larger than {limit} bytes")
    return data


def object_without_duplicates(pairs: list) -> dict:
    keys = [key for key, _ in pairs]
    if len(set(keys)) != len(keys):
        repeated = sorted({key for key in keys if keys.count(key) > 1})
        raise WitnessError(f"repeated key {repeated[0]!r}")
    return dict(pairs)


def non_finite(token: str):
    raise WitnessError(f"non-finite number {token}")


def read_document(path: Path, limit: int, what: str) -> dict:
    """One strict UTF-8 JSON object: no repeated key and no NaN or infinity (W-3)."""
    data = read_bounded(path, limit, what)
    try:
        value = json.loads(
            data.decode("utf-8"),
            object_pairs_hook=object_without_duplicates,
            parse_constant=non_finite,
        )
    except UnicodeDecodeError:
        raise WitnessError(f"{what}: not UTF-8 (W-3)") from None
    except WitnessError as error:
        raise WitnessError(f"{what}: {error} (W-3)") from None
    except RecursionError:
        raise WitnessError(f"{what}: nested too deeply (W-3)") from None
    except ValueError as error:
        raise WitnessError(f"{what}: not JSON: {error} (W-3)") from None
    if not isinstance(value, dict):
        raise WitnessError(f"{what}: not a JSON object (W-3)")
    return value


def number(value: object, what: str) -> float:
    """A finite JSON number as a binary64, as the engine reads a time."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise WitnessError(f"{what} is not a number")
    try:
        result = float(value)
    except OverflowError:
        result = math.inf
    if not math.isfinite(result):
        raise WitnessError(f"{what} is not finite")
    return result


def cadence(step: float, horizon: float) -> int:
    """N with N * step == horizon in binary64, as the engine finds it; refused when none."""
    quotient = horizon / step
    if not quotient < MAX_TICKS:
        raise WitnessError(f"the clock has more than {MAX_TICKS} ticks")
    q = round(quotient)
    for k in (q - 1, q, q + 1):
        if 0 <= k < MAX_TICKS and float(k) * step == horizon:
            return k
    raise WitnessError(f"clock.horizon_s {horizon!r} is not a tick of clock.step_s {step!r}")


def first_tick_from(step: float, last: int, time: float) -> int:
    """The first tick k in 0..=last with k * step >= time, or last + 1. Tick k is the binary64
    product k * step, which never decreases as k grows."""
    low, high = 0, last + 1
    while low < high:
        middle = (low + high) // 2
        if float(middle) * step >= time:
            high = middle
        else:
            low = middle + 1
    return low


def last_tick_to(step: float, last: int, time: float) -> int:
    """The last tick k in 0..=last with k * step <= time, or -1."""
    low, high = -1, last
    while low < high:
        middle = (low + high + 1) // 2
        if float(middle) * step <= time:
            low = middle
        else:
            high = middle - 1
    return low


def first_unstated_tick(step: float, last: int, windows: list[tuple[float, float]]) -> int | None:
    """The first tick of 0..=last that no window [from_s, to_s] contains, or None (W-6)."""
    reach = 0
    for low, high in sorted(
        (first_tick_from(step, last, start), last_tick_to(step, last, end))
        for start, end in windows
    ):
        if low > high:
            continue
        if low > reach:
            return reach
        reach = max(reach, high + 1)
    return reach if reach <= last else None


def check_mutant_list(document: dict, what: str) -> tuple[str, ...]:
    """W-7 and M-4 for one witness's `mutants` list."""
    entries = document.get("mutants")
    if not isinstance(entries, list) or not entries:
        raise WitnessError(f"{what}: lists no mutant; a witness names the mutants it kills (W-7)")
    paths: list[str] = []
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            raise WitnessError(f"{what}: mutants[{index}] has no path (W-7)")
        path = entry["path"]
        if not MUTANT_PATH.fullmatch(path) or path in paths:
            raise WitnessError(f"{what}: invalid or repeated mutant path {path!r} (W-7)")
        description = entry.get("description")
        if not isinstance(description, str) or not description.strip():
            raise WitnessError(f"{what}: {path} has no description (M-4)")
        paths.append(path)
    return tuple(paths)


def check_scenarios(document: dict, step: float, last: int, what: str) -> None:
    """W-5 and W-6 for one witness's scenarios."""
    scenarios = document.get("scenarios")
    if not isinstance(scenarios, list) or not scenarios:
        raise WitnessError(f"{what}: has no scenario")
    for index, scenario in enumerate(scenarios):
        if not isinstance(scenario, dict):
            raise WitnessError(f"{what}: scenarios[{index}] is not an object")
        name = scenario.get("name")
        here = f"{what}: scenario {name!r}" if isinstance(name, str) else f"{what}: [{index}]"
        if "params" in scenario:
            raise WitnessError(f"{here}: sets params; a witness runs the stamped graph (W-5)")
        expect = scenario.get("expect")
        if not isinstance(expect, list):
            raise WitnessError(f"{here}: has no expect list")
        windows: dict[str, list[tuple[float, float]]] = {output: [] for output in STATED_OUTPUTS}
        for position, item in enumerate(expect):
            if not isinstance(item, dict) or "output" not in item:
                continue
            at = f"{here}: expect[{position}]"
            inexact = [key for key in INEXACT_WINDOW_KEYS if key in item]
            if inexact or "equals" not in item:
                raise WitnessError(
                    f"{at}: compares with {inexact[0] if inexact else 'no equals'}; every window"
                    " of a witness is exact (W-5)"
                )
            output = item["output"]
            if output in windows:
                if not isinstance(item["equals"], bool):
                    raise WitnessError(f"{at}: {output} is Boolean (G-8)")
                start = number(item.get("from_s"), f"{at}: from_s")
                windows[output].append((start, number(item.get("to_s"), f"{at}: to_s")))
        for output, stated in windows.items():
            tick = first_unstated_tick(step, last, stated)
            if tick is not None:
                raise WitnessError(
                    f"{here}: does not state {output} at t = {float(tick) * step!r}; a witness"
                    " states yFault and yWindowValid at every tick (W-6)"
                )


def check_witness(path: Path, bundle_step: float, what: str) -> Witness:
    """W-3 to W-7 for one `clock-<name>.json`."""
    document = read_document(path, MAX_VECTOR_BYTES, what)
    if document.get("schema") != VECTORS_SCHEMA:
        raise WitnessError(f"{what}: schema is not {VECTORS_SCHEMA} (W-3)")
    if "params" in document:
        raise WitnessError(f"{what}: sets params; a witness runs the stamped graph (W-5)")
    if "envelope" in document:
        raise WitnessError(f"{what}: sets envelope; every window of a witness is exact (W-5)")
    clock = document.get("clock")
    if not isinstance(clock, dict):
        raise WitnessError(f"{what}: has no clock")
    step = number(clock.get("step_s"), f"{what}: clock.step_s")
    horizon = number(clock.get("horizon_s"), f"{what}: clock.horizon_s")
    if step <= 0 or horizon < 0:
        raise WitnessError(
            f"{what}: clock.step_s must be positive and clock.horizon_s not negative"
        )
    if step == bundle_step:
        raise WitnessError(
            f"{what}: runs at the bundle's own clock, step_s {step!r}; a witness runs at"
            " another (W-4)"
        )
    last = cadence(step, horizon)
    mutants = check_mutant_list(document, what)
    check_scenarios(document, step, last, what)
    return Witness(path, step, mutants)


def entries(directory: Path, what: str) -> list[os.DirEntry]:
    """A folder's entries, sorted by name, refused past MAX_ENTRIES."""
    try:
        with os.scandir(directory) as scan:
            found = []
            for entry in scan:
                found.append(entry)
                if len(found) > MAX_ENTRIES:
                    raise WitnessError(f"{what}: more than {MAX_ENTRIES} entries")
    except OSError as error:
        raise WitnessError(f"{what}: cannot be listed: {error.strerror or error}") from None
    return sorted(found, key=lambda entry: entry.name)


def bundle_of(root: Path, rows: dict[str, dict], bundle: str, what: str) -> tuple[Path, float]:
    """The registered fault bundle a witness folder belongs to (W-1), and its vector clock (W-4)."""
    row = rows.get(bundle)
    if row is None or row.get("kind") != "fault":
        raise WitnessError(f"{what}: {bundle} is not a fault in registry.json (W-1)")
    path = row.get("path")
    match = BUNDLE_PATH.fullmatch(path) if isinstance(path, str) else None
    if not match or match[1] != bundle:
        raise WitnessError(f"{what}: registry.json gives {bundle} the path {path!r} (W-1)")
    directory = root / path
    if directory.is_symlink() or not directory.is_dir():
        raise WitnessError(f"{what}: {path} is not a bundle folder (W-1)")
    vectors = read_document(directory / "vectors.json", MAX_VECTOR_BYTES, f"{path}/vectors.json")
    clock = vectors.get("clock")
    if not isinstance(clock, dict):
        raise WitnessError(f"{path}/vectors.json: has no clock")
    step = number(clock.get("step_s"), f"{path}/vectors.json: clock.step_s")
    graph = directory / "graph.cxf.jsonld"
    if graph.is_symlink() or not graph.is_file():
        raise WitnessError(f"{what}: {path}/graph.cxf.jsonld is missing (W-1)")
    return graph, step


def check_folder(
    root: Path, directory: Path, rows: dict[str, dict], problems: list[str]
) -> Folder | None:
    """W-1, W-2 and W-7 for one witness folder, and W-3 to W-7 for each witness in it."""
    what = label(root, directory)
    try:
        if directory.is_symlink() or not directory.is_dir():
            raise WitnessError(f"{what}: not a folder (W-2)")
        bundle = directory.parent.name
        graph, bundle_step = bundle_of(root, rows, bundle, what)
        files, pairs = [], {}
        for entry in entries(directory, what):
            if entry.name == MUTANTS and entry.is_dir(follow_symlinks=False):
                for item in entries(directory / MUTANTS, f"{what}/{MUTANTS}"):
                    match = MUTANT_FILE.fullmatch(item.name)
                    if not match or not item.is_file(follow_symlinks=False):
                        raise WitnessError(
                            f"{what}/{MUTANTS}/{item.name}: not a mutant file (W-2)"
                        )
                    pairs.setdefault(match[1], set()).add(match[2])
            elif WITNESS_FILE.fullmatch(entry.name) and entry.is_file(follow_symlinks=False):
                files.append(directory / entry.name)
            else:
                raise WitnessError(
                    f"{what}/{entry.name}: not a witness or the mutants folder (W-2)"
                )
        if not files:
            raise WitnessError(f"{what}: holds no witness (W-2)")
        for name, suffixes in sorted(pairs.items()):
            if suffixes != {"oce", "cxf.jsonld"}:
                missing = ({"oce", "cxf.jsonld"} - suffixes).pop()
                raise WitnessError(f"{what}/{MUTANTS}/{name}.{missing}: is missing (W-7)")
    except WitnessError as error:
        problems.append(str(error))
        return None

    witnesses = []
    for path in files:
        try:
            witnesses.append(check_witness(path, bundle_step, label(root, path)))
        except WitnessError as error:
            problems.append(str(error))
    if len(witnesses) != len(files):
        return None
    listed = {path for witness in witnesses for path in witness.mutants}
    held = {f"{MUTANTS}/{name}.cxf.jsonld" for name in pairs}
    for path in sorted(listed - held):
        problems.append(f"{what}/{path}: listed by a witness and not in {MUTANTS}/ (W-7)")
    for path in sorted(held - listed):
        problems.append(f"{what}/{path}: listed by no witness (W-7)")
    if listed != held:
        return None
    return Folder(
        bundle,
        bundle.lower().replace("-", "_"),
        graph,
        directory,
        tuple(witnesses),
        tuple(sorted(pairs)),
    )


def survey(root: Path) -> tuple[list[Folder], list[str]]:
    """Every witness folder under `evidence/`, checked for W-1 to W-7."""
    problems: list[str] = []
    evidence = root / "evidence"
    if not evidence.exists() and not evidence.is_symlink():
        return [], problems
    if evidence.is_symlink() or not evidence.is_dir():
        return [], ["evidence: not a folder"]
    candidates = []
    seen = 0
    for current, folders, files in os.walk(evidence, followlinks=False):
        here = Path(current)
        depth = len(here.relative_to(root).parts)
        seen += len(folders) + len(files)
        if seen > MAX_ENTRIES:
            problems.append(f"evidence: more than {MAX_ENTRIES} entries")
            return [], problems
        folders.sort()
        for name in folders:
            if name == WITNESSES and depth == 2:
                candidates.append(here / name)
            elif name == WITNESSES:
                problems.append(
                    f"{label(root, here / name)}: a witness folder is evidence/<ID>/witnesses (W-1)"
                )
        in_witnesses = depth == 3 and here.name == WITNESSES
        for name in sorted(files):
            if name.startswith("clock-") and name.endswith(".json") and not in_witnesses:
                problems.append(
                    f"{label(root, here / name)}: a clock witness lies only in"
                    " evidence/<ID>/witnesses/ (W-1)"
                )
    if not candidates:
        return [], problems
    try:
        rows = {row["id"]: row for row in read_rows(root)}
    except (OSError, KeyError, TypeError, ValueError) as error:
        return [], [*problems, f"registry.json: {error}"]
    found = []
    for directory in candidates:
        folder = check_folder(root, directory, rows, problems)
        if folder is not None:
            found.append(folder)
    return found, problems


def call(oce: Path, arguments: list[str], cwd: Path) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            [str(oce), *arguments],
            cwd=cwd,
            capture_output=True,
            timeout=OCE_TIMEOUT_S,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise WitnessError(f"oce {arguments[0]} ran past {OCE_TIMEOUT_S} s") from None
    except OSError as error:
        raise WitnessError(f"oce {arguments[0]} could not run: {error.strerror or error}") from None


def refusal_codes(stdout: bytes) -> str:
    """The error codes of an `oce-report/1` report, for a refusal message."""
    try:
        report = json.loads(stdout.decode("utf-8", errors="replace"))
        codes = [error["code"] for error in report["errors"]]
    except (ValueError, KeyError, TypeError, RecursionError):
        return "no readable report"
    return ", ".join(codes) or "no error code"


def describe(failure: object) -> str:
    if not isinstance(failure, dict):
        return "no failure record"
    code = failure.get("code")
    if code == "value-mismatch":
        output = str(failure.get("output", "")).rsplit(".", 1)[-1]
        return (
            f"{output} at t = {failure.get('t')!r}: expected {failure.get('expected')!r},"
            f" got {failure.get('actual')!r}"
        )
    return f"{code} at t = {failure.get('t')!r}"


def check_receipt(receipt: dict, listed: tuple[str, ...]) -> list[str]:
    """W-9 on the receipt `oce verify` wrote: an exact pass with every listed mutant caught by
    an expectation (M-6). Each finding is one sentence."""
    findings = []
    try:
        body = receipt["body"]
        if receipt["schema"] != RECEIPT_SCHEMA or receipt["kind"] != "vectors":
            return [f"the receipt is not an {RECEIPT_SCHEMA} vector receipt"]
        if receipt["comparison"]["mode"] != "exact":
            findings.append("the receipt's comparison is not exact (W-5)")
        if body["load_warnings_total"] != 0:
            findings.append(f"the graph loaded with {body['load_warnings_total']} warning(s) (V-5)")
        for scenario in body["scenarios"]:
            if scenario["status"] != "pass":
                failures = scenario["failures"]
                detail = describe(failures[0]) if failures else "nothing checked"
                findings.append(
                    f"scenario {scenario['name']!r} {scenario['status']}s on the graph: {detail}"
                    " (W-9)"
                )
        if receipt["passed"] is not True or body["status"] != "pass":
            if not findings:
                findings.append(f"the run did not pass: status {body['status']!r} (W-9)")
            return findings
        score = body.get("mutants")
        if not isinstance(score, dict) or score["status"] != "scored":
            return [*findings, "the mutants were not scored (W-9)"]
        if tuple(entry["path"] for entry in score["entries"]) != listed:
            findings.append("the receipt's mutants differ from the witness's list (W-9)")
        for entry in score["entries"]:
            if entry["status"] == "survived":
                findings.append(f"{entry['path']} survived: no scenario rejects it (W-9)")
            elif entry["status"] != "caught":
                findings.append(f"{entry['path']} was {entry['status']} (W-9)")
            elif entry["failure"]["code"] not in CAUGHT_BY_EXPECTATION:
                findings.append(
                    f"{entry['path']} was caught by {entry['failure']['code']}, not by an"
                    " expectation (M-6)"
                )
        if not (score["total"] == score["caught"] == len(listed) and score["survived"] == 0):
            if not findings:
                findings.append("the mutant score does not cover every listed mutant (W-9)")
    except (KeyError, TypeError, IndexError, AttributeError):
        return [*findings, "the receipt does not have the oce/receipt/v1 vector shape"]
    return findings


def check_mutant(oce: Path, root: Path, folder: Folder, name: str, scratch: Path) -> None:
    """W-8: the mutant is canonical and valid, its CXF is a fresh emit, and it has the bundle's
    sequence name."""
    source = f"{MUTANTS}/{name}.oce"
    what = label(root, folder.directory / source)
    read_bounded(folder.directory / source, MAX_TEXT_BYTES, what)
    for command in (["fmt", "--check", source], ["validate", source]):
        result = call(oce, command, folder.directory)
        if result.returncode != 0:
            codes = refusal_codes(result.stdout)
            raise WitnessError(
                f"{what}: oce {command[0]} exited {result.returncode}: {codes} (W-8)"
            )
    emitted = scratch / f"{folder.bundle}.{name}.cxf.jsonld"
    result = call(
        oce, ["emit", source, "--namespace", NAMESPACE, "-o", str(emitted)], folder.directory
    )
    if result.returncode != 0:
        raise WitnessError(
            f"{what}: oce emit exited {result.returncode}: {refusal_codes(result.stdout)} (W-8)"
        )
    committed = folder.directory / MUTANTS / f"{name}.cxf.jsonld"
    fresh = read_bounded(emitted, MAX_CXF_BYTES, "the fresh emit")
    if fresh != read_bounded(committed, MAX_CXF_BYTES, label(root, committed)):
        raise WitnessError(f"{label(root, committed)}: differs from oce emit (W-8)")
    try:
        read_graph(emitted, folder.sequence)
    except (ValueError, KeyError, TypeError) as error:
        raise WitnessError(
            f"{what}: not a graph of sequence {folder.sequence}: {error} (W-8)"
        ) from None


def run_witness(
    oce: Path, root: Path, folder: Folder, witness: Witness, scratch: Path
) -> tuple[int, int]:
    """W-9 for one witness; returns the scenarios passed and the mutants caught."""
    what = label(root, witness.path)
    out = scratch / f"{folder.bundle}.{witness.path.stem}"
    out.mkdir()
    result = call(
        oce,
        [
            "verify",
            str(witness.path),
            "--subject",
            str(folder.graph),
            "--require-mutants-caught",
            "--out",
            str(out),
        ],
        folder.directory,
    )
    if result.returncode not in (0, 1):
        raise WitnessError(
            f"{what}: oce verify refused it (exit {result.returncode}):"
            f" {refusal_codes(result.stdout)} (W-9)"
        )
    receipt = read_document(out / "receipt.json", MAX_RECEIPT_BYTES, f"{what}: the receipt")
    findings = check_receipt(receipt, witness.mutants)
    if result.returncode != 0 and not findings:
        findings.append(f"oce verify exited {result.returncode} (W-9)")
    if findings:
        raise WitnessError("\n".join(f"{what}: {finding}" for finding in findings))
    body = receipt["body"]
    return body["totals"]["scenarios"]["pass"], body["mutants"]["caught"]


def run(root: Path, oce: Path, folders: list[Folder]) -> tuple[Totals, list[str]]:
    """W-8 and W-9 for every witness folder, with the pinned `oce`."""
    problems: list[str] = []
    scenarios = killed = witnesses = 0
    # Each oce call runs in a witness folder, so a relative path is made absolute first.
    oce = oce.absolute()
    if oce.is_dir() or not os.access(oce, os.X_OK):
        return Totals(0, 0, 0, 0), [f"{oce}: not an executable oce"]
    with tempfile.TemporaryDirectory() as temporary:
        scratch = Path(temporary)
        for folder in folders:
            before = len(problems)
            for name in folder.mutants:
                try:
                    check_mutant(oce, root, folder, name, scratch)
                except WitnessError as error:
                    problems.append(str(error))
            if len(problems) != before:
                continue
            for witness in folder.witnesses:
                try:
                    passed, caught = run_witness(oce, root, folder, witness, scratch)
                except WitnessError as error:
                    problems.append(str(error))
                    continue
                print(
                    f"{label(root, witness.path)}: {count(passed, 'scenario')} passed,"
                    f" {count(caught, 'mutant')} killed"
                )
                scenarios += passed
                killed += caught
                witnesses += 1
    return Totals(witnesses, len(folders), scenarios, killed), problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="witnesses.py",
        description="Check the witnesses under evidence/<ID>/witnesses/ and, with --oce, run them.",
    )
    parser.add_argument(
        "--oce", type=Path, help="the pinned oce: also run every witness (W-8, W-9)"
    )
    parser.add_argument("--root", type=Path, default=ROOT, help="the repository root")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    folders, problems = survey(root)
    listed = sum(len(folder.witnesses) for folder in folders)
    if problems:
        print("\n".join(problems))
        return 1
    if args.oce is None:
        print(
            f"evidence witnesses: {count(listed, 'clock witness')} of"
            f" {count(len(folders), 'rule')}, shape only (W-1 to W-7)"
        )
        return 0
    totals, problems = run(root, args.oce, folders)
    if problems:
        print("\n".join(problems))
        return 1
    result = (
        f"evidence witnesses: {count(totals.witnesses, 'clock witness')} of"
        f" {count(totals.rules, 'rule')} run with pinned oce;"
        f" {count(totals.scenarios, 'scenario')} passed, {count(totals.mutants, 'mutant')} killed"
    )
    print(result)
    report = root / "target/gate/evidence-witnesses.txt"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(result + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

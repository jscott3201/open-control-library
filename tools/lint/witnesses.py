"""Check, and run with the pinned `oce`, the witnesses under `evidence/<ID>/witnesses/`.

A **witness** is gated evidence about a fault rule that the bundle's own `vectors.json` cannot
carry (SCHEMA.md, "Witnesses"; decision 6 of
`docs/design/event-counters-under-cdl-event-semantics.md`). The bundle's vectors run at one clock,
the tick the card is commissioned at, with every frame present, so a bypassed `Sampler` and every
guard mutant are equivalent there. A **clock witness** runs the rule's stamped graph at another
clock, states `yFault` and `yWindowValid` at every frame, and names the mutants it must kill.
Replay witnesses, a frame list with expected outputs (#265), will join the same folder and the
same `mutants/`.

    python3 tools/lint/witnesses.py                # W-1 to W-7 and W-10; no engine
    python3 tools/lint/witnesses.py --oce OCE      # also W-8, W-9 and W-12, with the pinned oce

The first form runs in the lint job. It checks the files' shape, and W-10: a rule whose card
declares the output `yWindowValid` owes a faster witness that names every lane's
`<lane>_sampler_bypassed` mutant and a slower witness that states the NO_EVAL and names a
`guard_` mutant, unless `evidence/witness-deferrals.json` defers it to an issue. The second form
runs in the verify job: every witness mutant is checked with `oce fmt --check`, `oce validate` and
`oce emit` (its committed CXF must equal a fresh emit); every bypass and guard mutant must pass
the bundle's own `vectors.json` as its subject, which shows it equivalent at the bundle's clock
(W-12); and every witness runs with `oce verify --require-mutants-caught` against the bundle's
committed `graph.cxf.jsonld`. The gate keeps no receipt: it reads the ones `oce verify` writes
into a scratch folder and fails unless every scenario passed and every listed mutant was caught by
an expectation.

What it is not. It loads, replays and compares no graph: it reads JSON, card front matter and file
names, calls the pinned `oce`, and reads the reports and receipts `oce` writes. Every file is
bounded before it is read, and every refusal is one line naming the file and the rule, with exit 1
and no traceback.
"""

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.lint.fault_bundle import NAMESPACE, read_graph  # noqa: E402
from tools.lint.registry import read_rows  # noqa: E402

VECTORS_SCHEMA = "oce/vectors/v1"
RECEIPT_SCHEMA = "oce/receipt/v1"
DEFERRALS_SCHEMA = "ocl/witness-deferrals/v1"
EVIDENCE = "evidence"
WITNESSES = "witnesses"
MUTANTS = "mutants"
CXF = ".cxf.jsonld"
DEFERRALS = "evidence/witness-deferrals.json"
WINDOW_VALID = "yWindowValid"
# The two outputs a clock witness states at every frame.
STATED_OUTPUTS = ("yFault", WINDOW_VALID)
# The engine's bounds at ENGINE_PIN (docs/design/vectors.md, "CLI", "Clock" and "Bounds"): a
# vector file is read up to 4 MiB, a CXF document up to 8 MiB, the text form up to 4 MiB, a clock
# has at most 2^24 ticks, and a set lists at most 256 mutants. The receipt of a set inside those
# bounds is far below the receipt bound here. The card and deferral bounds are the library's.
MAX_VECTOR_BYTES = 4 * 1024 * 1024
MAX_TEXT_BYTES = 4 * 1024 * 1024
MAX_CXF_BYTES = 8 * 1024 * 1024
MAX_RECEIPT_BYTES = 64 * 1024 * 1024
MAX_CARD_BYTES = 1024 * 1024
MAX_DEFERRAL_BYTES = 64 * 1024
MAX_TICKS = 16_777_216
MAX_MUTANTS = 256
# An integer of more digits than this is past binary64's finite range (about 1.8e308); it is
# refused before Python converts it.
MAX_INTEGER_DIGITS = 309
# The walk of `evidence/` and of each witness folder stops, refused, past this many entries.
MAX_ENTRIES = 65_536
# A witness file is `clock-<name>.json`, its name at most 64 characters; a mutant is
# `mutants/<name>.oce` and its CXF, its name at most 128 characters (W-2).
WITNESS_FILE = re.compile(r"clock-([a-z0-9][a-z0-9_]{0,63})\.json")
MUTANT_FILE = re.compile(r"([a-z][a-z0-9_]{0,127})\.(oce|cxf\.jsonld)")
MUTANT_PATH = re.compile(r"mutants/([a-z][a-z0-9_]{0,127})\.cxf\.jsonld")
BUNDLE_ID = re.compile(r"[A-Z]+-[0-9]{4}")
BUNDLE_PATH = re.compile(r"faults/[a-z]+/([A-Z]+-[0-9]{4})")
# W-10: the sampled-counter writer names a lane's register mutants `<lane>_one_stage_short`,
# `<lane>_one_stage_extra` and `<lane>_sampler_bypassed`; a guard mutant's name begins `guard_`.
STAGE_MUTANT = re.compile(r"([a-z][a-z0-9_]*)_one_stage_(short|extra)")
BYPASS_MUTANT = re.compile(r"([a-z][a-z0-9_]*)_sampler_bypassed")
GUARD_MUTANT = re.compile(r"guard_[a-z0-9_]+")
# M-6: a mutant counts as caught only when an expectation rejected it.
CAUGHT_BY_EXPECTATION = ("value-mismatch", "diagnostic-missing")
# A window that is compared within a band, or only where `when` holds, does not state an output
# exactly at every tick (W-5).
INEXACT_WINDOW_KEYS = ("within", "of", "when")
OCE_TIMEOUT_S = 900


class WitnessError(ValueError):
    """A file is refused; the message names it and the rule."""


class Refused(Exception):
    """A strict-JSON refusal raised inside the decoder's hooks. It is not a ValueError, so it
    reaches `read_document` as itself."""


@dataclass(frozen=True)
class Witness:
    """One clock witness that passed W-3 to W-7: its file, clock and listed mutant paths, and
    whether one of its scenarios states `yWindowValid` false at every tick."""

    path: Path
    step_s: float
    horizon_s: float
    mutants: tuple[str, ...]
    no_eval: bool


@dataclass(frozen=True)
class Bundle:
    """What the witness rules read of a registered fault bundle: its id and folder, the clock of
    its `vectors.json`, and the register stage mutants it lists, `<lane>_one_stage_short` and
    `<lane>_one_stage_extra`."""

    id: str
    directory: Path
    step_s: float
    horizon_s: float
    stages: tuple[str, ...]


@dataclass(frozen=True)
class Folder:
    """One `evidence/<ID>/witnesses/` folder: its bundle, its witnesses and its mutant names."""

    bundle: Bundle
    sequence: str
    graph: Path
    directory: Path
    witnesses: tuple[Witness, ...]
    mutants: tuple[str, ...]


@dataclass(frozen=True)
class Deferral:
    """One entry of `evidence/witness-deferrals.json`: a rule, and the issue that owes its
    witnesses."""

    id: str
    issue: int


@dataclass
class Survey:
    """What the shape rules found: the witness folders that passed, the deferrals, how many rules
    declare `yWindowValid`, and every refusal."""

    folders: list[Folder] = field(default_factory=list)
    deferrals: list[Deferral] = field(default_factory=list)
    owing: int = 0
    problems: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Totals:
    """What a run with the pinned `oce` observed."""

    witnesses: int
    rules: int
    scenarios: int
    mutants: int
    equivalent: int


def count(number: int, noun: str) -> str:
    plural = noun + ("es" if noun.endswith("s") else "s")
    return f"{number} {noun if number == 1 else plural}"


def label(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix() if path.is_relative_to(root) else path.name


def mutant_name(path: str) -> str:
    """`<name>` of a listed `mutants/<name>.cxf.jsonld`."""
    return path.removeprefix(f"{MUTANTS}/").removesuffix(CXF)


def read_bounded(path: Path, limit: int, what: str, rule: str) -> bytes:
    """The bytes of a regular file of at most `limit` bytes; never follows a symbolic link."""
    if path.is_symlink() or not path.is_file():
        raise WitnessError(f"{what}: not a regular file ({rule})")
    try:
        if path.stat().st_size > limit:
            raise WitnessError(f"{what}: larger than {limit} bytes ({rule})")
        with path.open("rb") as handle:
            data = handle.read(limit + 1)
    except OSError as error:
        raise WitnessError(f"{what}: cannot be read: {error.strerror or error} ({rule})") from None
    if len(data) > limit:
        raise WitnessError(f"{what}: larger than {limit} bytes ({rule})")
    return data


def object_without_duplicates(pairs: list) -> dict:
    seen = set()
    for key, _ in pairs:
        if key in seen:
            raise Refused(f"repeated key {key[:64]!r}")
        seen.add(key)
    return dict(pairs)


def non_finite(token: str):
    raise Refused(f"non-finite number {token}")


def finite_float(token: str) -> float:
    value = float(token)
    if not math.isfinite(value):
        raise Refused(f"the number {token[:32]} is beyond binary64's finite range")
    return value


def finite_int(token: str) -> int:
    if len(token.lstrip("-")) > MAX_INTEGER_DIGITS:
        raise Refused(f"the number {token[:32]}... is beyond binary64's finite range")
    value = int(token)
    try:
        float(value)
    except OverflowError:
        raise Refused(f"the number {token[:32]}... is beyond binary64's finite range") from None
    return value


def read_document(path: Path, limit: int, what: str, rule: str) -> dict:
    """One strict UTF-8 JSON object: no repeated key, and every number a finite binary64 (W-3).
    Every refusal names `what` and `rule`."""
    data = read_bounded(path, limit, what, rule)
    try:
        value = json.loads(
            data.decode("utf-8"),
            object_pairs_hook=object_without_duplicates,
            parse_constant=non_finite,
            parse_float=finite_float,
            parse_int=finite_int,
        )
    except UnicodeDecodeError:
        raise WitnessError(f"{what}: not UTF-8 ({rule})") from None
    except Refused as error:
        raise WitnessError(f"{what}: {error} ({rule})") from None
    except RecursionError:
        raise WitnessError(f"{what}: nested too deeply ({rule})") from None
    except ValueError as error:
        raise WitnessError(f"{what}: not JSON: {error} ({rule})") from None
    if not isinstance(value, dict):
        raise WitnessError(f"{what}: not a JSON object ({rule})")
    return value


def number(value: object, what: str, rule: str) -> float:
    """A finite JSON number as a binary64, as the engine reads a time."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise WitnessError(f"{what} is not a number ({rule})")
    try:
        result = float(value)
    except OverflowError:
        result = math.inf
    if not math.isfinite(result):
        raise WitnessError(f"{what} is not finite ({rule})")
    return result


def cadence(step: float, horizon: float, what: str) -> int:
    """N with N * step == horizon in binary64, as the engine finds it; refused when none (W-4)."""
    quotient = horizon / step
    if not quotient < MAX_TICKS:
        raise WitnessError(f"{what}: the clock has more than {MAX_TICKS} ticks (W-4)")
    q = round(quotient)
    for k in (q - 1, q, q + 1):
        if 0 <= k < MAX_TICKS and float(k) * step == horizon:
            return k
    raise WitnessError(
        f"{what}: clock.horizon_s {horizon!r} is not a tick of clock.step_s {step!r} (W-4)"
    )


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
    """W-7 for one witness's `mutants` list."""
    entries = document.get("mutants")
    if not isinstance(entries, list) or not entries:
        raise WitnessError(f"{what}: lists no mutant; a witness names the mutants it kills (W-7)")
    if len(entries) > MAX_MUTANTS:
        raise WitnessError(f"{what}: lists more than {MAX_MUTANTS} mutants (W-7)")
    paths: list[str] = []
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            raise WitnessError(f"{what}: mutants[{index}] has no path (W-7)")
        path = entry["path"]
        if not MUTANT_PATH.fullmatch(path) or path in paths:
            raise WitnessError(f"{what}: invalid or repeated mutant path {path[:160]!r} (W-7)")
        description = entry.get("description")
        if not isinstance(description, str) or not description.strip():
            raise WitnessError(f"{what}: {path} has no description (W-7)")
        paths.append(path)
    return tuple(paths)


def check_scenarios(document: dict, step: float, last: int, what: str) -> bool:
    """W-5 and W-6 for one witness's scenarios. True when a scenario states `yWindowValid` false
    at every tick."""
    scenarios = document.get("scenarios")
    if not isinstance(scenarios, list) or not scenarios:
        raise WitnessError(f"{what}: has no scenario (W-6)")
    no_eval = False
    for index, scenario in enumerate(scenarios):
        if not isinstance(scenario, dict):
            raise WitnessError(f"{what}: scenarios[{index}] is not an object (W-6)")
        name = scenario.get("name")
        here = (
            f"{what}: scenario {name[:160]!r}"
            if isinstance(name, str)
            else f"{what}: scenarios[{index}]"
        )
        if "params" in scenario:
            raise WitnessError(f"{here}: sets params; a witness runs the stamped graph (W-5)")
        expect = scenario.get("expect")
        if not isinstance(expect, list):
            raise WitnessError(f"{here}: has no expect list (W-6)")
        windows: dict[str, list[tuple[float, float]]] = {output: [] for output in STATED_OUTPUTS}
        valid_values = set()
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
            if not isinstance(output, str):
                raise WitnessError(f"{at}: output is not a name (W-6)")
            if output in windows:
                if not isinstance(item["equals"], bool):
                    raise WitnessError(f"{at}: {output} is Boolean (W-6)")
                start = number(item.get("from_s"), f"{at}: from_s", "W-6")
                windows[output].append((start, number(item.get("to_s"), f"{at}: to_s", "W-6")))
                if output == WINDOW_VALID:
                    valid_values.add(item["equals"])
        for output, stated in windows.items():
            tick = first_unstated_tick(step, last, stated)
            if tick is not None:
                raise WitnessError(
                    f"{here}: does not state {output} at t = {float(tick) * step!r}; a witness"
                    " states yFault and yWindowValid at every tick (W-6)"
                )
        no_eval = no_eval or valid_values == {False}
    return no_eval


def check_document(document: object, bundle_step: float, path: Path, what: str) -> Witness:
    """W-3 to W-7 for one parsed `clock-<name>.json`."""
    if not isinstance(document, dict):
        raise WitnessError(f"{what}: not a JSON object (W-3)")
    if document.get("schema") != VECTORS_SCHEMA:
        raise WitnessError(f"{what}: schema is not {VECTORS_SCHEMA} (W-3)")
    if "params" in document:
        raise WitnessError(f"{what}: sets params; a witness runs the stamped graph (W-5)")
    if "envelope" in document:
        raise WitnessError(f"{what}: sets envelope; every window of a witness is exact (W-5)")
    clock = document.get("clock")
    if not isinstance(clock, dict):
        raise WitnessError(f"{what}: has no clock (W-4)")
    step = number(clock.get("step_s"), f"{what}: clock.step_s", "W-4")
    horizon = number(clock.get("horizon_s"), f"{what}: clock.horizon_s", "W-4")
    if step <= 0 or horizon < 0:
        raise WitnessError(
            f"{what}: clock.step_s must be positive and clock.horizon_s not negative (W-4)"
        )
    if step == bundle_step:
        raise WitnessError(
            f"{what}: runs at the bundle's own clock, step_s {step!r}; a witness runs at"
            " another (W-4)"
        )
    last = cadence(step, horizon, what)
    mutants = check_mutant_list(document, what)
    no_eval = check_scenarios(document, step, last, what)
    return Witness(path, step, horizon, mutants, no_eval)


def check_witness(path: Path, bundle_step: float, what: str) -> Witness:
    """W-3 to W-7 for one `clock-<name>.json`."""
    document = read_document(path, MAX_VECTOR_BYTES, what, "W-3")
    return check_document(document, bundle_step, path, what)


def entries(directory: Path, what: str, rule: str) -> list[os.DirEntry]:
    """A folder's entries, sorted by name, refused past MAX_ENTRIES."""
    try:
        with os.scandir(directory) as scan:
            found = []
            for entry in scan:
                found.append(entry)
                if len(found) > MAX_ENTRIES:
                    raise WitnessError(f"{what}: more than {MAX_ENTRIES} entries ({rule})")
    except OSError as error:
        raise WitnessError(
            f"{what}: cannot be listed: {error.strerror or error} ({rule})"
        ) from None
    return sorted(found, key=lambda entry: entry.name)


def declares_window_valid(card: Path, what: str) -> bool:
    """Whether a card's front matter lists the output `yWindowValid` (W-10)."""
    data = read_bounded(card, MAX_CARD_BYTES, what, "W-10")
    try:
        parts = data.decode("utf-8").split("---\n", 2)
    except UnicodeDecodeError:
        raise WitnessError(f"{what}: not UTF-8 (W-10)") from None
    if len(parts) < 3 or parts[0]:
        raise WitnessError(f"{what}: has no front matter (W-10)")
    try:
        front = yaml.safe_load(parts[1])
    except (yaml.YAMLError, RecursionError):
        raise WitnessError(f"{what}: the front matter is not YAML (W-10)") from None
    outputs = front.get("outputs") if isinstance(front, dict) else None
    if not isinstance(outputs, list):
        raise WitnessError(f"{what}: has no outputs list (W-10)")
    return any(isinstance(item, dict) and item.get("name") == WINDOW_VALID for item in outputs)


def stages_of(vectors: dict) -> tuple[str, ...]:
    """The register stage mutants a bundle's `vectors.json` lists, by name: each
    `<lane>_one_stage_short` and `<lane>_one_stage_extra` (W-10). No graph is read."""
    listed = vectors.get("mutants")
    found = set()
    for entry in listed if isinstance(listed, list) else []:
        path = entry.get("path") if isinstance(entry, dict) else None
        match = MUTANT_PATH.fullmatch(path) if isinstance(path, str) else None
        if match and STAGE_MUTANT.fullmatch(match[1]):
            found.add(match[1])
    return tuple(sorted(found))


def relied_on(name: str) -> bool:
    """Whether W-10 relies on a witness mutant: a `<lane>_sampler_bypassed` or `guard_` one."""
    return bool(BYPASS_MUTANT.fullmatch(name) or GUARD_MUTANT.fullmatch(name))


def bundle_of(root: Path, row: dict) -> Bundle:
    """The registered fault bundle a witness folder or an obligation belongs to: its clock (W-4),
    its graph (W-1), and the register stage mutants it lists (W-10)."""
    path = row["path"]
    directory = root / path
    if directory.is_symlink() or not directory.is_dir():
        raise WitnessError(f"{path}: not a bundle folder (W-1)")
    what = f"{path}/vectors.json"
    vectors = read_document(directory / "vectors.json", MAX_VECTOR_BYTES, what, "W-1")
    clock = vectors.get("clock")
    if not isinstance(clock, dict):
        raise WitnessError(f"{what}: has no clock (W-1)")
    step = number(clock.get("step_s"), f"{what}: clock.step_s", "W-1")
    horizon = number(clock.get("horizon_s"), f"{what}: clock.horizon_s", "W-1")
    graph = directory / "graph.cxf.jsonld"
    if graph.is_symlink() or not graph.is_file():
        raise WitnessError(f"{path}/graph.cxf.jsonld: is missing (W-1)")
    return Bundle(row["id"], directory, step, horizon, stages_of(vectors))


def walk_evidence(root: Path, problems: list[str]) -> list[Path]:
    """W-1 placement under `evidence/`: the witness folders at evidence/<ID>/witnesses, and a
    refusal for every `witnesses` entry at another depth or not a folder, every linked folder,
    and every clock witness outside a witness folder."""
    evidence = root / EVIDENCE
    if not evidence.exists() and not evidence.is_symlink():
        return []
    if evidence.is_symlink() or not evidence.is_dir():
        problems.append(f"{EVIDENCE}: not a folder (W-1)")
        return []
    candidates = []
    seen = 0
    for current, folders, files in os.walk(evidence, followlinks=False):
        here = Path(current)
        depth = len(here.relative_to(root).parts)
        seen += len(folders) + len(files)
        if seen > MAX_ENTRIES:
            problems.append(f"{EVIDENCE}: more than {MAX_ENTRIES} entries (W-1)")
            return []
        folders.sort()
        for name in folders:
            path = here / name
            if path.is_symlink():
                problems.append(
                    f"{label(root, path)}: a symbolic link to a folder under evidence/ hides what"
                    " it holds (W-1)"
                )
            elif name == WITNESSES and depth == 2:
                candidates.append(path)
            elif name == WITNESSES:
                problems.append(
                    f"{label(root, path)}: a witness folder is evidence/<ID>/witnesses (W-1)"
                )
        in_witnesses = depth == 3 and here.name == WITNESSES
        for name in sorted(files):
            path = here / name
            if name == WITNESSES:
                problems.append(
                    f"{label(root, path)}: not a folder; a witness folder is"
                    " evidence/<ID>/witnesses (W-1)"
                )
            elif name.startswith("clock-") and name.endswith(".json") and not in_witnesses:
                problems.append(
                    f"{label(root, path)}: a clock witness lies only in"
                    " evidence/<ID>/witnesses/ (W-1)"
                )
    return candidates


def check_folder(
    root: Path, directory: Path, bundle: Bundle, problems: list[str]
) -> Folder | None:
    """W-2 and W-7 for one witness folder, and W-3 to W-7 for each witness in it."""
    what = label(root, directory)
    try:
        files, pairs = [], {}
        for entry in entries(directory, what, "W-2"):
            if entry.name == MUTANTS and entry.is_dir(follow_symlinks=False):
                for item in entries(directory / MUTANTS, f"{what}/{MUTANTS}", "W-2"):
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
            raise WitnessError(f"{what}: holds no clock witness (W-2)")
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
            witnesses.append(check_witness(path, bundle.step_s, label(root, path)))
        except WitnessError as error:
            problems.append(str(error))
    if len(witnesses) != len(files):
        return None
    for witness in witnesses:
        relies = any(relied_on(mutant_name(path)) for path in witness.mutants)
        if relies and witness.horizon_s < bundle.horizon_s:
            problems.append(
                f"{label(root, witness.path)}: runs to {witness.horizon_s!r} s, short of the"
                f" bundle's horizon of {bundle.horizon_s!r} s; a witness that names a bypass or"
                " guard_ mutant runs at least as long as the bundle's vectors (W-10)"
            )
    listed = {path for witness in witnesses for path in witness.mutants}
    held = {f"{MUTANTS}/{name}{CXF}" for name in pairs}
    for path in sorted(listed - held):
        problems.append(f"{what}/{path}: listed by a witness and not in {MUTANTS}/ (W-7)")
    for path in sorted(held - listed):
        problems.append(f"{what}/{path}: listed by no witness (W-7)")
    if listed != held:
        return None
    return Folder(
        bundle,
        bundle.id.lower().replace("-", "_"),
        bundle.directory / "graph.cxf.jsonld",
        directory,
        tuple(witnesses),
        tuple(sorted(pairs)),
    )


def obligation(root: Path, bundle: Bundle, folder: Folder | None) -> list[str]:
    """W-10 for a rule whose card declares `yWindowValid`: what its witnesses lack, one sentence
    each; empty when they meet it."""
    where = f"{EVIDENCE}/{bundle.id}/{WITNESSES}"
    if folder is None:
        return [
            f"{label(root, bundle.directory)}/card.md: declares {WINDOW_VALID}, so {where}/ owes"
            " clock witnesses; it has none (W-10)"
        ]
    lacks = []
    vectors = f"{label(root, bundle.directory)}/vectors.json"
    stages = {STAGE_MUTANT.fullmatch(name).groups() for name in bundle.stages}
    lanes = {lane for lane, _ in stages} | {
        match[1] for match in map(BYPASS_MUTANT.fullmatch, folder.mutants) if match
    }
    if not lanes:
        lacks.append(
            f"{vectors}: lists no <lane>_one_stage_short or <lane>_one_stage_extra mutant, and"
            f" {where}/{MUTANTS}/ holds no <lane>_sampler_bypassed, so the rule names no counting"
            " lane (W-10)"
        )
    for lane in sorted(lanes):
        for kind in ("short", "extra"):
            if (lane, kind) not in stages:
                lacks.append(
                    f"{vectors}: lists no {MUTANTS}/{lane}_one_stage_{kind}{CXF}, a register"
                    f" mutant of the lane {lane!r} (W-10)"
                )
    bypass = {f"{MUTANTS}/{lane}_sampler_bypassed{CXF}" for lane in lanes}
    faster = [witness for witness in folder.witnesses if witness.step_s < bundle.step_s]
    if bypass and not any(bypass <= set(witness.mutants) for witness in faster):
        lacks.append(
            f"{where}: no witness faster than the bundle's {bundle.step_s!r} s clock names every"
            f" lane's bypassed Sampler ({', '.join(sorted(bypass))}) (W-10)"
        )
    slower = [
        witness
        for witness in folder.witnesses
        if witness.step_s > bundle.step_s
        and witness.no_eval
        and any(GUARD_MUTANT.fullmatch(mutant_name(path)) for path in witness.mutants)
    ]
    if not slower:
        lacks.append(
            f"{where}: no witness slower than the bundle's {bundle.step_s!r} s clock states"
            f" {WINDOW_VALID} false at every tick of a scenario and names a guard_ mutant (W-10)"
        )
    return lacks


def read_deferrals(root: Path, rows: dict[str, dict]) -> list[Deferral]:
    """The committed list of rules whose witnesses an issue owes (W-10); absent reads as empty."""
    path = root / DEFERRALS
    if not path.exists() and not path.is_symlink():
        return []
    document = read_document(path, MAX_DEFERRAL_BYTES, DEFERRALS, "W-10")
    if document.get("schema") != DEFERRALS_SCHEMA or set(document) != {"schema", "deferrals"}:
        raise WitnessError(
            f"{DEFERRALS}: not an {DEFERRALS_SCHEMA} object of schema and deferrals (W-10)"
        )
    listed = document["deferrals"]
    if not isinstance(listed, list):
        raise WitnessError(f"{DEFERRALS}: deferrals is not a list (W-10)")
    found: list[Deferral] = []
    for index, entry in enumerate(listed):
        at = f"{DEFERRALS}: deferrals[{index}]"
        if not isinstance(entry, dict) or set(entry) != {"id", "issue"}:
            raise WitnessError(f"{at} is not an object of id and issue (W-10)")
        bundle, issue = entry["id"], entry["issue"]
        if not isinstance(bundle, str) or not BUNDLE_ID.fullmatch(bundle):
            raise WitnessError(f"{at}: id is not a rule id (W-10)")
        if isinstance(issue, bool) or not isinstance(issue, int) or issue <= 0:
            raise WitnessError(f"{at}: issue is not an issue number (W-10)")
        row = rows.get(bundle)
        if row is None or row.get("kind") != "fault":
            raise WitnessError(f"{at}: {bundle} is not a fault in registry.json (W-10)")
        if any(deferral.id == bundle for deferral in found):
            raise WitnessError(f"{at}: {bundle} is deferred twice (W-10)")
        found.append(Deferral(bundle, issue))
    return found


def fault_rows(root: Path, rows: dict[str, dict], problems: list[str]) -> dict[str, tuple]:
    """Every registered fault with a readable card: its row, and whether the card declares
    `yWindowValid` (W-10)."""
    faults = {}
    for bundle, row in sorted(rows.items()):
        if row.get("kind") != "fault":
            continue
        path = row.get("path")
        match = BUNDLE_PATH.fullmatch(path) if isinstance(path, str) else None
        if not match or match[1] != bundle:
            problems.append(f"registry.json: {bundle} has the path {str(path)[:160]!r} (W-1)")
            continue
        try:
            owes = declares_window_valid(root / path / "card.md", f"{path}/card.md")
        except WitnessError as error:
            problems.append(str(error))
            continue
        faults[bundle] = (row, owes)
    return faults


def survey(root: Path) -> Survey:
    """W-1 to W-7 for every witness folder under `evidence/`, and W-10 for every fault rule."""
    result = Survey()
    problems = result.problems
    candidates = walk_evidence(root, problems)
    try:
        rows = {row["id"]: row for row in read_rows(root)}
    except (OSError, KeyError, TypeError, ValueError) as error:
        problems.append(f"registry.json: {error} (W-1)")
        return result
    faults = fault_rows(root, rows, problems)
    try:
        result.deferrals = read_deferrals(root, rows)
    except WitnessError as error:
        problems.append(str(error))
    deferred = {deferral.id for deferral in result.deferrals}

    folders: dict[str, Folder | None] = {}
    for directory in candidates:
        bundle = directory.parent.name
        if bundle not in faults:
            problems.append(
                f"{label(root, directory)}: {bundle} is not a fault in registry.json (W-1)"
            )
            continue
        try:
            info = bundle_of(root, faults[bundle][0])
        except WitnessError as error:
            problems.append(str(error))
            continue
        folders[bundle] = check_folder(root, directory, info, problems)
    result.folders = [folder for folder in folders.values() if folder is not None]

    for bundle, (row, owes) in sorted(faults.items()):
        if not owes:
            if bundle in deferred:
                problems.append(
                    f"{DEFERRALS}: {bundle} is deferred, but its card does not declare"
                    f" {WINDOW_VALID}; remove the entry (W-10)"
                )
            continue
        result.owing += 1
        if bundle in folders and folders[bundle] is None:
            continue  # its witness folder is refused already
        folder = folders.get(bundle)
        try:
            info = folder.bundle if folder is not None else bundle_of(root, row)
        except WitnessError as error:
            problems.append(str(error))
            continue
        lacks = obligation(root, info, folder)
        if bundle not in deferred:
            problems.extend(lacks)
        elif not lacks:
            problems.append(
                f"{DEFERRALS}: {bundle} is deferred, but its witnesses meet W-10; remove the"
                " entry (W-10)"
            )
    return result


def call(oce: Path, arguments: list[str], cwd: Path, what: str, rule: str):
    try:
        return subprocess.run(
            [str(oce), *arguments],
            cwd=cwd,
            capture_output=True,
            timeout=OCE_TIMEOUT_S,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise WitnessError(
            f"{what}: oce {arguments[0]} ran past {OCE_TIMEOUT_S} s ({rule})"
        ) from None
    except OSError as error:
        raise WitnessError(
            f"{what}: oce {arguments[0]} could not run: {error.strerror or error} ({rule})"
        ) from None


def refusal_codes(stdout: bytes) -> str:
    """The error and finding codes of an `oce-report/1` report, for a refusal message."""
    try:
        report = json.loads(stdout.decode("utf-8", errors="replace"))
        codes = [item["code"] for key in ("errors", "findings") for item in report.get(key, [])]
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return "no readable report"
    return ", ".join(str(code) for code in codes) or "no error code"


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
    an expectation. Each finding is one sentence."""
    findings = []
    try:
        body = receipt["body"]
        if receipt["schema"] != RECEIPT_SCHEMA or receipt["kind"] != "vectors":
            return [f"the receipt is not an {RECEIPT_SCHEMA} vector receipt (W-9)"]
        if receipt["comparison"]["mode"] != "exact":
            findings.append("the receipt's comparison is not exact (W-9)")
        if body["load_warnings_total"] != 0:
            findings.append(
                f"the graph loaded with {body['load_warnings_total']} warning(s) (W-9)"
            )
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
                    " expectation (W-9)"
                )
        if not (score["total"] == score["caught"] == len(listed) and score["survived"] == 0):
            if not findings:
                findings.append("the mutant score does not cover every listed mutant (W-9)")
    except (KeyError, TypeError, IndexError, AttributeError):
        return [*findings, "the receipt does not have the oce/receipt/v1 vector shape (W-9)"]
    return findings


def check_mutant(oce: Path, root: Path, folder: Folder, name: str, scratch: Path) -> None:
    """W-8: the mutant is canonical and valid, its CXF is a fresh emit, and it has the bundle's
    sequence name."""
    source = f"{MUTANTS}/{name}.oce"
    what = label(root, folder.directory / source)
    read_bounded(folder.directory / source, MAX_TEXT_BYTES, what, "W-8")
    for command in (["fmt", "--check", source], ["validate", source]):
        result = call(oce, command, folder.directory, what, "W-8")
        if result.returncode != 0:
            codes = refusal_codes(result.stdout)
            raise WitnessError(
                f"{what}: oce {command[0]} exited {result.returncode}: {codes} (W-8)"
            )
    emitted = scratch / f"{folder.bundle.id}.{name}{CXF}"
    arguments = ["emit", source, "--namespace", NAMESPACE, "-o", str(emitted)]
    result = call(oce, arguments, folder.directory, what, "W-8")
    if result.returncode != 0:
        raise WitnessError(
            f"{what}: oce emit exited {result.returncode}: {refusal_codes(result.stdout)} (W-8)"
        )
    committed = folder.directory / MUTANTS / f"{name}{CXF}"
    fresh = read_bounded(emitted, MAX_CXF_BYTES, f"{what}: the fresh emit", "W-8")
    if fresh != read_bounded(committed, MAX_CXF_BYTES, label(root, committed), "W-8"):
        raise WitnessError(f"{label(root, committed)}: differs from oce emit (W-8)")
    try:
        read_graph(emitted, folder.sequence)
    except (ValueError, KeyError, TypeError) as error:
        raise WitnessError(
            f"{what}: not a graph of sequence {folder.sequence}: {error} (W-8)"
        ) from None


def check_equivalent(oce: Path, root: Path, folder: Folder, name: str, scratch: Path) -> None:
    """W-12: the bundle's own `vectors.json` passes with the mutant as its subject, so the mutant
    is equivalent at the bundle's clock and belongs with the witnesses."""
    what = label(root, folder.directory / f"{MUTANTS}/{name}.oce")
    vectors = folder.bundle.directory / "vectors.json"
    out = scratch / f"{folder.bundle.id}.{name}.bundle"
    out.mkdir()
    arguments = [
        "verify",
        str(vectors),
        "--subject",
        str(folder.directory / MUTANTS / f"{name}{CXF}"),
        "--out",
        str(out),
    ]
    result = call(oce, arguments, folder.bundle.directory, what, "W-12")
    if result.returncode == 0:
        return
    if result.returncode != 1:
        raise WitnessError(
            f"{what}: oce verify of {label(root, vectors)} with it as the subject was refused"
            f" (exit {result.returncode}): {refusal_codes(result.stdout)} (W-12)"
        )
    receipt = read_document(
        out / "receipt.json", MAX_RECEIPT_BYTES, f"{what}: the bundle receipt", "W-12"
    )
    try:
        failed = [s for s in receipt["body"]["scenarios"] if s["status"] != "pass"]
        detail = f"scenario {failed[0]['name']!r}: {describe(failed[0]['failures'][0])}"
    except (KeyError, TypeError, IndexError, AttributeError):
        raise WitnessError(
            f"{what}: {label(root, vectors)} checked nothing with it as the subject, so it is"
            " not shown equivalent at the bundle's clock (W-12)"
        ) from None
    raise WitnessError(
        f"{what}: {label(root, vectors)} kills it at the bundle's own clock ({detail}); a"
        " mutant the bundle's vectors catch belongs in vectors.json (W-12)"
    )


def run_witness(
    oce: Path, root: Path, folder: Folder, witness: Witness, scratch: Path
) -> tuple[int, int]:
    """W-9 for one witness; returns the scenarios passed and the mutants caught."""
    what = label(root, witness.path)
    out = scratch / f"{folder.bundle.id}.{witness.path.stem}"
    out.mkdir()
    arguments = [
        "verify",
        str(witness.path),
        "--subject",
        str(folder.graph),
        "--require-mutants-caught",
        "--out",
        str(out),
    ]
    result = call(oce, arguments, folder.directory, what, "W-9")
    if result.returncode not in (0, 1):
        raise WitnessError(
            f"{what}: oce verify refused it (exit {result.returncode}):"
            f" {refusal_codes(result.stdout)} (W-9)"
        )
    receipt = read_document(
        out / "receipt.json", MAX_RECEIPT_BYTES, f"{what}: the receipt", "W-9"
    )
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
    scenarios = killed = witnesses = equivalent = 0
    # Each oce call runs in a witness or bundle folder, so a relative path is made absolute first.
    oce = oce.absolute()
    if oce.is_dir() or not os.access(oce, os.X_OK):
        return Totals(0, 0, 0, 0, 0), [f"{oce}: not an executable oce (W-8, W-9, W-12)"]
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
            relied = [name for name in folder.mutants if relied_on(name)]
            for name in relied:
                try:
                    check_equivalent(oce, root, folder, name, scratch)
                    equivalent += 1
                except WitnessError as error:
                    problems.append(str(error))
            if relied:
                relying = count(len(relied), "bypass or guard_ mutant")
                print(f"{label(root, folder.directory)}: {relying} run with the bundle's vectors")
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
    return Totals(witnesses, len(folders), scenarios, killed, equivalent), problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="witnesses.py",
        description="Check the witnesses under evidence/<ID>/witnesses/ and, with --oce, run them.",
    )
    parser.add_argument(
        "--oce", type=Path, help="the pinned oce: also run every witness (W-8, W-9, W-12)"
    )
    parser.add_argument("--root", type=Path, default=ROOT, help="the repository root")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    found = survey(root)
    for deferral in found.deferrals:
        print(f"evidence witnesses: {deferral.id} deferred to #{deferral.issue} (W-10)")
    if found.problems:
        print("\n".join(found.problems))
        return 1
    verb = "declares" if found.owing == 1 else "declare"
    owing = f"{count(found.owing, 'rule')} {verb} {WINDOW_VALID}, {len(found.deferrals)} deferred"
    if args.oce is None:
        listed = sum(len(folder.witnesses) for folder in found.folders)
        print(
            f"evidence witnesses: {count(listed, 'clock witness')} of"
            f" {count(len(found.folders), 'rule')}, shape only (W-1 to W-7, W-10); {owing}"
        )
        return 0
    totals, problems = run(root, args.oce, found.folders)
    if problems:
        print("\n".join(problems))
        return 1
    result = (
        f"evidence witnesses: {count(totals.witnesses, 'clock witness')} of"
        f" {count(totals.rules, 'rule')} run with pinned oce;"
        f" {count(totals.scenarios, 'scenario')} passed,"
        f" {count(totals.mutants, 'mutant')} killed,"
        f" {totals.equivalent} equivalent at the bundle's clock; {owing}"
    )
    print(result)
    report = root / "target/gate/evidence-witnesses.txt"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(result + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

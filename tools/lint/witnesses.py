"""Check, and run with the pinned `oce`, the witnesses under `evidence/<ID>/witnesses/`.

A **witness** is gated evidence about a fault rule that the bundle's own `vectors.json` cannot
carry (SCHEMA.md, "Witnesses"; decision 6 of
`docs/design/event-counters-under-cdl-event-semantics.md`). The bundle's vectors run at one clock,
the tick the card is commissioned at, with every frame present, so a bypassed `Sampler` and every
guard mutant are equivalent there. A **clock witness** runs the rule's stamped graph at another
clock, states `yFault` and `yWindowValid` at every frame, and names the mutants it must kill. A
**replay witness**, `replay-<name>.json` in the same folder, is a frame list: an explicit time and
input values at each frame, a dropped frame, a gap, a restart or jitter among them, with `yFault`
and `yWindowValid` stated at every frame, and the mutants it must kill, in the same `mutants/`.

    python3 tools/lint/witnesses.py                # W-1 to W-7, W-10, W-13, W-14, W-18, G-12
    python3 tools/lint/witnesses.py --oce OCE      # also W-8, W-9, W-12, W-15 to W-17

The first form runs in the lint job. It checks the files' shape, and W-10: a rule whose card
declares the output `yWindowValid` owes a faster witness that names every lane's
`<lane>_sampler_bypassed` mutant and a slower witness that states the NO_EVAL and names a `guard_`
mutant. And W-18: such a rule whose `graph.oce` declares `guardNoSkipHeld`, the held delay
`tools/sampled_counter.py` writes only for a persistence P > 0, holds the writer's
`guard_persistence_dropped` mutant, which W-7 then requires a witness to name and W-9 or W-16 to
kill. An entry of `evidence/witness-deferrals.json` defers W-10, W-18 or both to an issue. The
second form runs in the verify job: every witness mutant is checked with `oce fmt --check`,
`oce validate` and `oce emit` (its committed CXF must equal a fresh emit); every bypass and guard
mutant, and every mutant a replay witness names, must pass the bundle's own `vectors.json` as its
subject, which shows it equivalent at the bundle's clock (W-12); every clock witness runs with
`oce verify --require-mutants-caught` against the bundle's committed `graph.cxf.jsonld`; every
replay witness runs with `oce verify --commission`, which replays the frames at their recorded
times and compares both outputs exactly at every frame, on the graph and on each mutant it names;
and each mutant that only replay witnesses name runs under every clock witness, which must not
kill it. The gate keeps no receipt: it reads the ones `oce verify` writes into a scratch folder.

What it is not. It loads, replays and compares no graph: it reads JSON, card front matter, file
names, the statements of `graph.oce` and one mutant as lines of text (W-18), and each witness
mutant's source for an `@if` guard, a conditional component G-12 forbids. It writes the frames
and stated outputs a replay witness holds into the trend files and the commissioning spec `oce`
reads, calls the pinned `oce`, and reads the reports and receipts `oce` writes. It computes no
expected output. The trend files and the spec are an adapter: the engine's vector format runs
only on a uniform grid, and engine #1223 asks for frames at irregular recorded times, after which
a replay witness can be a vector file. Every file is bounded before it is read, and every refusal
is one line naming the file and the rule, with exit 1 and no traceback.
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

from tools.lint.fault_bundle import NAMESPACE, conditional_line, read_graph  # noqa: E402
from tools.lint.registry import read_rows  # noqa: E402
from tools.sampled_counter import (  # noqa: E402
    NO_SKIP,
    NO_SKIP_HELD,
    PERSISTENCE_DROPPED,
    plain_source,
)

VECTORS_SCHEMA = "oce/vectors/v1"
RECEIPT_SCHEMA = "oce/receipt/v1"
DEFERRALS_SCHEMA = "ocl/witness-deferrals/v1"
REPLAY_SCHEMA = "ocl/replay-witness/v1"
COMMISSIONING_SCHEMA = "oce/commissioning-spec/v1"
# The keys of a replay witness, in the order it is written (W-13).
REPLAY_KEYS = ("schema", "description", "inputs", "columns", "mutants", "frames")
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
# A replay witness lists at most this many inputs and frames (W-13, W-14): far below what
# `oce verify --commission` bounds (1 GiB of merged trends, 4,096 compared outputs), and enough
# for 45 days of frames at 60 s.
MAX_INPUTS = 256
MAX_FRAMES = 65_536
# A witness file is `clock-<name>.json` or `replay-<name>.json`, its name at most 64 characters;
# a mutant is `mutants/<name>.oce` and its CXF, its name at most 128 characters (W-2).
WITNESS_FILE = re.compile(r"(clock|replay)-([a-z0-9][a-z0-9_]{0,63})\.json")
# A replay witness's input is named as a CDL connector is, at most 128 characters; `t` and the
# two stated outputs name its other columns (W-13).
INPUT_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,127}")
# Each input type a replay witness may list, and the point type `oce verify --commission` maps it
# with on both sides, so a cell is read as the type itself (the engine's commissioning type rules).
INPUT_TYPES = {"Boolean": "bool", "Integer": "int", "Real": "float"}
# A CDL Integer, as the commissioning reader holds it: within 32 bits.
INT32 = range(-(2**31), 2**31)
MUTANT_FILE = re.compile(r"([a-z][a-z0-9_]{0,127})\.(oce|cxf\.jsonld)")
MUTANT_PATH = re.compile(r"mutants/([a-z][a-z0-9_]{0,127})\.cxf\.jsonld")
BUNDLE_ID = re.compile(r"[A-Z]+-[0-9]{4}")
BUNDLE_PATH = re.compile(r"faults/[a-z]+/([A-Z]+-[0-9]{4})")
# W-10: the sampled-counter writer names a lane's register mutants `<lane>_one_stage_short`,
# `<lane>_one_stage_extra` and `<lane>_sampler_bypassed`; a guard mutant's name begins `guard_`.
STAGE_MUTANT = re.compile(r"([a-z][a-z0-9_]*)_one_stage_(short|extra)")
BYPASS_MUTANT = re.compile(r"([a-z][a-z0-9_]*)_sampler_bypassed")
GUARD_MUTANT = re.compile(r"guard_[a-z0-9_]+")
# How the canonical printer at `ENGINE_PIN` writes what W-18 reads (`oce-author`'s
# `text/printer.rs` and `text/parser/mod.rs`): the words that open a statement, a connection, the
# closing line of a block spread over several lines, `)` alone or `)` and the block's `@if`
# guard, a string literal with `"`, `\` and line feed escaped, and the two delays' heads.
STATEMENT_WORDS = (
    "sequence ", "derived_from ", "origin_root ", "param ", "in ", "out ", "block ", "port "
)
CONNECTION = re.compile(r"[^\s#]+ -> [^\s#]+")
BLOCK_CLOSE = re.compile(r'\)(?: @if "(?:[^"\\\n]|\\.)*")?')
HELD_HEAD = f"block {NO_SKIP_HELD} = "
NO_SKIP_HEAD = f"block {NO_SKIP} = "
# The rules a deferral can defer, in the order an entry lists them.
DEFERRABLE = ("W-10", "W-18")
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
class Replay:
    """One replay witness that passed W-7, W-13 and W-14: its file, its inputs and their types in
    column order, its frames (each the time as a binary64, each input's value, then `yFault` and
    `yWindowValid`), and its listed mutant paths."""

    path: Path
    inputs: tuple[tuple[str, str], ...]
    frames: tuple[tuple, ...]
    mutants: tuple[str, ...]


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
    """One `evidence/<ID>/witnesses/` folder: its bundle, its clock witnesses, its mutant names
    and its replay witnesses."""

    bundle: Bundle
    sequence: str
    graph: Path
    directory: Path
    witnesses: tuple[Witness, ...]
    mutants: tuple[str, ...]
    replays: tuple[Replay, ...] = ()


@dataclass(frozen=True)
class Deferral:
    """One entry of `evidence/witness-deferrals.json`: a rule, the issue that owes its
    witnesses, and the rules it defers, W-10, W-18 or both, in that order."""

    id: str
    issue: int
    rules: tuple[str, ...]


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
    """What a run with the pinned `oce` observed: the clock witnesses run, the rules, the
    scenarios passed, the mutants killed by clock and replay witnesses, the mutants shown
    equivalent at the bundle's clock, the replay witnesses run, the frames they passed on the
    graph, and the mutants only replay witnesses name that survived every clock witness."""

    witnesses: int
    rules: int
    scenarios: int
    mutants: int
    equivalent: int
    replays: int = 0
    frames: int = 0
    replay_only: int = 0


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


def check_inputs(listed: object, what: str) -> tuple[tuple[str, str], ...]:
    """W-13 for a replay witness's `inputs`: each a distinct connector name and a type."""
    if not isinstance(listed, list) or not listed:
        raise WitnessError(f"{what}: lists no input (W-13)")
    if len(listed) > MAX_INPUTS:
        raise WitnessError(f"{what}: lists more than {MAX_INPUTS} inputs (W-13)")
    found: list[tuple[str, str]] = []
    for index, entry in enumerate(listed):
        at = f"{what}: inputs[{index}]"
        if not isinstance(entry, dict) or set(entry) != {"name", "type"}:
            raise WitnessError(f"{at} is not an object of name and type (W-13)")
        name, kind = entry["name"], entry["type"]
        if (
            not isinstance(name, str)
            or not INPUT_NAME.fullmatch(name)
            or name in ("t", *STATED_OUTPUTS)
            or any(name == seen for seen, _ in found)
        ):
            raise WitnessError(f"{at}: invalid or repeated input name {str(name)[:160]!r} (W-13)")
        if not isinstance(kind, str) or kind not in INPUT_TYPES:
            raise WitnessError(f"{at}: the type of {name} is not Boolean, Integer or Real (W-13)")
        found.append((name, kind))
    return tuple(found)


def cell(value: object, kind: str, what: str) -> object:
    """One input value of a frame, of its input's type (W-14)."""
    if kind == "Boolean":
        if not isinstance(value, bool):
            raise WitnessError(f"{what} is not a Boolean (W-14)")
        return value
    if kind == "Integer":
        if isinstance(value, bool) or not isinstance(value, int) or value not in INT32:
            raise WitnessError(f"{what} is not an Integer within 32 bits (W-14)")
        return value
    return number(value, what, "W-14")


def check_frames(rows: object, inputs: tuple[tuple[str, str], ...], what: str) -> tuple:
    """W-14 for a replay witness's `frames`: each a row of the time, each input's value, `yFault`
    and `yWindowValid`, the times finite and strictly increasing as binary64."""
    if not isinstance(rows, list) or len(rows) < 2:
        raise WitnessError(f"{what}: lists fewer than two frames (W-14)")
    if len(rows) > MAX_FRAMES:
        raise WitnessError(f"{what}: lists more than {MAX_FRAMES} frames (W-14)")
    width = len(inputs) + 3
    frames: list[tuple] = []
    for index, row in enumerate(rows):
        at = f"{what}: frames[{index}]"
        if not isinstance(row, list) or len(row) != width:
            raise WitnessError(
                f"{at} is not a row of {width} values: t, each input, yFault and yWindowValid"
                " (W-14)"
            )
        time = number(row[0], f"{at}: t", "W-14")
        if frames and not time > frames[-1][0]:
            raise WitnessError(
                f"{at}: t = {time!r} does not follow {frames[-1][0]!r}; frame times strictly"
                " increase (W-14)"
            )
        values = [time]
        for (name, kind), value in zip(inputs, row[1:-2]):
            values.append(cell(value, kind, f"{at}: {name}"))
        for output, value in zip(STATED_OUTPUTS, row[-2:]):
            if not isinstance(value, bool):
                raise WitnessError(
                    f"{at}: {output} is not a Boolean; a replay witness states yFault and"
                    " yWindowValid at every frame (W-14)"
                )
            values.append(value)
        frames.append(tuple(values))
    return tuple(frames)


def check_replay_document(
    document: object, path: Path, what: str, bundle_step: float | None = None
) -> Replay:
    """W-13 and W-14, and W-7 for its mutant list, for one parsed `replay-<name>.json`; with
    `bundle_step`, also that its frames are not the bundle's own clock (W-14)."""
    if not isinstance(document, dict):
        raise WitnessError(f"{what}: not a JSON object (W-13)")
    if document.get("schema") != REPLAY_SCHEMA:
        raise WitnessError(f"{what}: schema is not {REPLAY_SCHEMA} (W-13)")
    for key in REPLAY_KEYS:
        if key not in document:
            raise WitnessError(f"{what}: has no {key} (W-13)")
    for key in document:
        if key not in REPLAY_KEYS:
            raise WitnessError(
                f"{what}: holds {key[:64]!r}; a replay witness holds only {', '.join(REPLAY_KEYS)}"
                " (W-13)"
            )
    description = document["description"]
    if not isinstance(description, str) or not description.strip():
        raise WitnessError(f"{what}: has no description (W-13)")
    inputs = check_inputs(document["inputs"], what)
    if document["columns"] != ["t", *(name for name, _ in inputs), *STATED_OUTPUTS]:
        raise WitnessError(
            f"{what}: columns is not t, the inputs in their order, yFault and yWindowValid (W-13)"
        )
    mutants = check_mutant_list(document, what)
    frames = check_frames(document["frames"], inputs, what)
    # Tick k of a clock is k · step_s in binary64, as the engine counts it (W-6).
    ticks = bundle_step is not None and all(
        frame[0] == k * bundle_step for k, frame in enumerate(frames)
    )
    if ticks:
        raise WitnessError(
            f"{what}: its frames are the ticks of the bundle's {bundle_step!r} s clock from 0, none"
            " dropped, a run the bundle's vectors.json can state as a scenario (W-14)"
        )
    return Replay(path, inputs, frames, mutants)


def check_replay(path: Path, what: str, bundle_step: float | None = None) -> Replay:
    """W-13, W-14 and W-7 for one `replay-<name>.json`, read as strictly as a clock witness."""
    document = read_document(path, MAX_VECTOR_BYTES, what, "W-13")
    return check_replay_document(document, path, what, bundle_step)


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
    and every clock or replay witness outside a witness folder."""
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
            elif name.endswith(".json") and not in_witnesses:
                kind = name.split("-", 1)[0]
                if kind in ("clock", "replay") and "-" in name:
                    problems.append(
                        f"{label(root, path)}: a {kind} witness lies only in"
                        " evidence/<ID>/witnesses/ (W-1)"
                    )
    return candidates


def check_folder(
    root: Path, directory: Path, bundle: Bundle, problems: list[str]
) -> Folder | None:
    """W-2, W-7 and G-12 for one witness folder, W-3 to W-7 for each clock witness in it, and
    W-7, W-13 and W-14 for each replay witness."""
    what = label(root, directory)
    try:
        files, replay_files, pairs = [], [], {}
        for entry in entries(directory, what, "W-2"):
            if entry.name == MUTANTS and entry.is_dir(follow_symlinks=False):
                for item in entries(directory / MUTANTS, f"{what}/{MUTANTS}", "W-2"):
                    match = MUTANT_FILE.fullmatch(item.name)
                    if not match or not item.is_file(follow_symlinks=False):
                        raise WitnessError(
                            f"{what}/{MUTANTS}/{item.name}: not a mutant file (W-2)"
                        )
                    pairs.setdefault(match[1], set()).add(match[2])
            elif (match := WITNESS_FILE.fullmatch(entry.name)) and entry.is_file(
                follow_symlinks=False
            ):
                (files if match[1] == "clock" else replay_files).append(directory / entry.name)
            else:
                raise WitnessError(
                    f"{what}/{entry.name}: not a witness or the mutants folder (W-2)"
                )
        if not files and not replay_files:
            raise WitnessError(f"{what}: holds no clock or replay witness (W-2)")
        for name, suffixes in sorted(pairs.items()):
            if suffixes != {"oce", "cxf.jsonld"}:
                missing = ({"oce", "cxf.jsonld"} - suffixes).pop()
                raise WitnessError(f"{what}/{MUTANTS}/{name}.{missing}: is missing (W-7)")
            source = f"{what}/{MUTANTS}/{name}.oce"
            data = read_bounded(directory / MUTANTS / f"{name}.oce", MAX_TEXT_BYTES, source, "G-12")
            line = conditional_line(data.decode("utf-8", "replace"))
            if line is not None:
                raise WitnessError(
                    f"{source}: line {line} carries an @if guard, a conditional component (G-12)"
                )
    except WitnessError as error:
        problems.append(str(error))
        return None

    witnesses, replays = [], []
    for path in files:
        try:
            witnesses.append(check_witness(path, bundle.step_s, label(root, path)))
        except WitnessError as error:
            problems.append(str(error))
    for path in replay_files:
        try:
            replays.append(check_replay(path, label(root, path), bundle.step_s))
        except WitnessError as error:
            problems.append(str(error))
    if len(witnesses) != len(files) or len(replays) != len(replay_files):
        return None
    for witness in witnesses:
        relies = any(relied_on(mutant_name(path)) for path in witness.mutants)
        if relies and witness.horizon_s < bundle.horizon_s:
            problems.append(
                f"{label(root, witness.path)}: runs to {witness.horizon_s!r} s, short of the"
                f" bundle's horizon of {bundle.horizon_s!r} s; a witness that names a bypass or"
                " guard_ mutant runs at least as long as the bundle's vectors (W-10)"
            )
    listed = {path for witness in (*witnesses, *replays) for path in witness.mutants}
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
        tuple(replays),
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


@dataclass(frozen=True)
class Statement:
    """One statement of a text-form source as `source_statements` reads it: the number of its
    first line, and its lines as written. A blank line and a comment line are each one."""

    line: int
    lines: tuple[str, ...]

    def flat(self) -> str:
        """The statement on one line: a block spread over several lines is joined as the printer
        writes a short one, its head, its assignments separated by `, `, and its closing line."""
        if len(self.lines) == 1:
            return self.lines[0]
        items = [line.strip().removesuffix(",") for line in self.lines[1:-1] if line.strip()]
        return f"{self.lines[0]}{', '.join(items)}{self.lines[-1]}"


def source_statements(data: bytes, what: str) -> list[Statement]:
    """The statements of a text-form source, without its boundary records (G-11), in their order.
    Every line is classified or refused, so a layout the reader does not know is refused rather
    than read as something else: a blank line; a comment, `#` first; a statement that opens with
    a word of the text form at `ENGINE_PIN` (`sequence`, `derived_from`, `origin_root`, `param`,
    `in`, `out`, `block`, `port`); a connection `a.y -> b.u`; or a block the canonical printer
    spreads over several lines. That is its head, ending `(`; then lines indented two spaces or
    blank, its assignments, their comments and an array's rows; then its closing line, in one of
    the printer's two forms: `)` alone, or `)` and the block's `@if` guard. It interprets nothing
    (W-18)."""
    try:
        lines = plain_source(data.decode("utf-8")).split("\n")
    except UnicodeDecodeError:
        raise WitnessError(f"{what}: not UTF-8 (W-18)") from None
    found, index = [], 0
    while index < len(lines):
        start, line = index, lines[index]
        index += 1
        if line.startswith("block ") and line.endswith("("):
            while index < len(lines) and (not lines[index] or lines[index].startswith("  ")):
                index += 1
            if index == len(lines):
                raise WitnessError(
                    f"{what}: the block line {start + 1} opens has no closing line (W-18)"
                )
            if not BLOCK_CLOSE.fullmatch(lines[index]):
                raise WitnessError(
                    f"{what}: line {index + 1} ends the block line {start + 1} opens, and is not"
                    " `)` alone or `)` and the block's `@if` guard, the printer's closing lines:"
                    f" {lines[index][:80]!r} (W-18)"
                )
            index += 1
        elif line and not line.startswith(("#", *STATEMENT_WORDS)) and not CONNECTION.fullmatch(
            line
        ):
            raise WitnessError(
                f"{what}: line {start + 1} is not a blank line, a comment, a statement or a"
                f" connection the reader can classify: {line[:80]!r} (W-18)"
            )
        found.append(Statement(start + 1, tuple(lines[start:index])))
    return found


def persistence_obligation(root: Path, bundle: Bundle, folder: Folder | None) -> list[str]:
    """W-18 for a rule whose card declares `yWindowValid`: a graph that declares the held no-skip
    delay, which `tools/sampled_counter.py` writes only for a persistence P > 0, owes the
    mutant that drops only P. Its text is the graph's, line for line, with only the held delay's
    statement given the no-skip delay's parameters. W-7 then requires a witness to name it, and
    W-9 or W-16 to kill it. What the rule's witnesses lack, one sentence each; empty when they
    meet it or the graph does not name the held delay.

    It fails closed: a graph whose text names `guardNoSkipHeld` anywhere, a comment or a record
    included, owes the mutant unless the reader finds the held delay declared exactly once
    beside exactly one no-skip delay; a line the reader cannot classify, in the graph or the
    mutant, is refused. Those refusals raise, and no deferral excuses them."""
    what = f"{label(root, bundle.directory)}/graph.oce"
    source = read_bounded(bundle.directory / "graph.oce", MAX_TEXT_BYTES, what, "W-18")
    try:
        named = NO_SKIP_HELD in source.decode("utf-8")
    except UnicodeDecodeError:
        raise WitnessError(f"{what}: not UTF-8 (W-18)") from None
    if not named:
        return []
    graph = source_statements(source, what)
    held = [i for i, statement in enumerate(graph) if statement.lines[0].startswith(HELD_HEAD)]
    no_skip = [statement for statement in graph if statement.lines[0].startswith(NO_SKIP_HEAD)]
    if len(held) != 1 or len(no_skip) != 1:
        raise WitnessError(
            f"{what}: names {NO_SKIP_HELD}, and declares it {len(held)} times and {NO_SKIP}"
            f" {len(no_skip)} times, not once each as tools/sampled_counter.py writes them (W-18)"
        )
    where = f"{EVIDENCE}/{bundle.id}/{WITNESSES}/{MUTANTS}"
    owes = (
        f"{what}: declares {NO_SKIP_HELD}, the guard's delay held for a persistence, so {where}/"
        f" owes {PERSISTENCE_DROPPED}, which a witness names and kills"
    )
    if folder is None:
        return [f"{owes}; the rule has no witness folder (W-18)"]
    if PERSISTENCE_DROPPED not in folder.mutants:
        return [f"{owes}; it holds none (W-18)"]
    path = folder.directory / MUTANTS / f"{PERSISTENCE_DROPPED}.oce"
    data = read_bounded(path, MAX_TEXT_BYTES, label(root, path), "W-18")
    mutant = source_statements(data, label(root, path))
    at, expected = held[0], HELD_HEAD + no_skip[0].flat().removeprefix(NO_SKIP_HEAD)

    def same(index: int) -> bool:
        if index == at:
            return mutant[index].flat() == expected
        return mutant[index].lines == graph[index].lines

    common = min(len(graph), len(mutant))
    first = next((index for index in range(common) if not same(index)), common)
    if first == len(graph) == len(mutant):
        return []
    line = mutant[first].line if first < len(mutant) else mutant[-1].line + len(mutant[-1].lines)
    return [
        f"{label(root, path)}: is not {what} with only the {NO_SKIP_HELD} statement given the"
        f" parameters of {NO_SKIP}, every other line the graph's in its order, comments and blank"
        f" lines included, the mutant tools/sampled_counter.py writes; it first differs at its line"
        f" {line} (W-18)"
    ]


def read_deferrals(root: Path, rows: dict[str, dict]) -> list[Deferral]:
    """The committed list of rules whose witnesses an issue owes, each entry naming the rules it
    defers (W-10, W-18); absent reads as empty."""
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
        if not isinstance(entry, dict) or set(entry) != {"id", "issue", "rules"}:
            raise WitnessError(f"{at} is not an object of id, issue and rules (W-10)")
        bundle, issue, rules = entry["id"], entry["issue"], entry["rules"]
        if not isinstance(bundle, str) or not BUNDLE_ID.fullmatch(bundle):
            raise WitnessError(f"{at}: id is not a rule id (W-10)")
        if isinstance(issue, bool) or not isinstance(issue, int) or issue <= 0:
            raise WitnessError(f"{at}: issue is not an issue number (W-10)")
        known = [rule for rule in DEFERRABLE if isinstance(rules, list) and rule in rules]
        if not known or rules != known:
            raise WitnessError(
                f"{at}: rules is not \"W-10\", \"W-18\" or both, each once and in that order,"
                " the rules a deferral can defer (W-10)"
            )
        row = rows.get(bundle)
        if row is None or row.get("kind") != "fault":
            raise WitnessError(f"{at}: {bundle} is not a fault in registry.json (W-10)")
        if any(deferral.id == bundle for deferral in found):
            raise WitnessError(f"{at}: {bundle} is deferred twice (W-10)")
        found.append(Deferral(bundle, issue, tuple(rules)))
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
    """W-1 to W-7, W-13 and W-14 for every witness folder under `evidence/`, and W-10 and W-18
    for every fault rule."""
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
    deferred = {deferral.id: deferral.rules for deferral in result.deferrals}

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
            lacks = {
                "W-10": obligation(root, info, folder),
                "W-18": persistence_obligation(root, info, folder),
            }
        except WitnessError as error:
            problems.append(str(error))
            continue
        for rule, lacking in lacks.items():
            if rule not in deferred.get(bundle, ()):
                problems.extend(lacking)
            elif not lacking:
                problems.append(
                    f"{DEFERRALS}: {bundle} is deferred for {rule}, but its witnesses meet"
                    f" {rule}; remove {rule} from the entry ({rule})"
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


def cell_text(value: object, kind: str) -> str:
    """A frame's value as a trend cell: a Boolean as `true` or `false`, which the commissioning
    reader takes byte for byte; an Integer in decimal; a time or a Real as its shortest round
    trip, so the engine reads back the same binary64."""
    if kind == "Boolean":
        return "true" if value else "false"
    if kind == "Integer":
        return str(value)
    return repr(float(value))


def write_trends(directory: Path, replay: Replay) -> None:
    """The replay's frames as the two trend files a commissioning spec reads: its inputs, and the
    outputs it states at each frame. Every name was checked against INPUT_NAME (W-13), so no cell
    or header needs quoting."""
    names = [name for name, _ in replay.inputs]
    kinds = ["Real", *(kind for _, kind in replay.inputs)]
    width = len(kinds)
    with (directory / "inputs.csv").open("w", encoding="utf-8", newline="") as handle:
        handle.write(",".join(["t", *names]) + "\n")
        for frame in replay.frames:
            handle.write(",".join(map(cell_text, frame[:width], kinds)) + "\n")
    with (directory / "expected.csv").open("w", encoding="utf-8", newline="") as handle:
        handle.write(",".join(["t", *STATED_OUTPUTS]) + "\n")
        for frame in replay.frames:
            cells = [cell_text(frame[0], "Real"), *(cell_text(v, "Boolean") for v in frame[width:])]
            handle.write(",".join(cells) + "\n")


def commissioning_spec(replay: Replay, sequence: str, cxf: str) -> dict:
    """An `oce/commissioning-spec/v1` document that replays the frames on `cxf` at their recorded
    times and compares `yFault` and `yWindowValid` at every frame. Each point keeps its name and
    its type on both sides; there is no sampling grid, so Boolean outputs are compared exactly,
    by change of value, at every frame."""
    points = [(name, INPUT_TYPES[kind]) for name, kind in replay.inputs]
    points += [(output, "bool") for output in STATED_OUTPUTS]
    return {
        "schema": COMMISSIONING_SCHEMA,
        "references": [
            {
                "model": replay.path.stem,
                "sequence": sequence,
                "cxf": cxf,
                "pointNameMapping": [
                    {"cdl": {"name": name, "type": kind}, "device": {"name": name, "type": kind}}
                    for name, kind in points
                ],
                "window": {"start": replay.frames[0][0], "stop": replay.frames[-1][0]},
                "inputs": [
                    {
                        "path": "inputs.csv",
                        "format": "csv",
                        "timeColumn": "t",
                        "columns": {name: name for name, _ in replay.inputs},
                    }
                ],
                "expected": [
                    {
                        "path": "expected.csv",
                        "format": "csv",
                        "timeColumn": "t",
                        "columns": {output: output for output in STATED_OUTPUTS},
                    }
                ],
            }
        ],
    }


def commission(
    oce: Path,
    root: Path,
    directory: Path,
    replay: Replay,
    sequence: str,
    cxf: Path,
    stem: str,
    rule: str = "W-15",
) -> tuple[int, dict | None, bytes]:
    """`oce verify --commission` of the replay with `cxf` as the reference, in `directory`, which
    holds the trend files: the engine resolves every path of a spec inside the spec's folder, so
    the CXF is copied in beside them as `<stem>.cxf.jsonld`. Returns the exit status, the
    receipt (None on a refusal) and the report printed; a file it cannot read or a run that cannot
    start is refused under `rule`, W-15 for the graph's run and W-16 for a mutant's."""
    what = label(root, replay.path)
    copy = directory / f"{stem}{CXF}"
    copy.parent.mkdir(exist_ok=True)
    copy.write_bytes(read_bounded(cxf, MAX_CXF_BYTES, label(root, cxf), rule))
    tag = stem.replace("/", ".")
    spec = directory / f"{tag}.spec.json"
    spec.write_text(
        json.dumps(commissioning_spec(replay, sequence, copy.relative_to(directory).as_posix()))
    )
    out = directory / f"{tag}.out"
    out.mkdir()
    arguments = ["verify", "--commission", spec.name, "--data", "synthetic"]
    arguments += ["--out", str(out), "--render", "never"]
    result = call(oce, arguments, directory, what, rule)
    if result.returncode not in (0, 1):
        return result.returncode, None, result.stdout
    receipt = read_document(out / "receipt.json", MAX_RECEIPT_BYTES, f"{what}: the receipt", rule)
    return result.returncode, receipt, result.stdout


def stated_records(body: dict) -> dict[str, dict]:
    """The receipt's record of each output the witness states, by its last name segment."""
    records = {}
    for record in body["outputs"]:
        name = str(record["output"]).rsplit(".", 1)[-1]
        if name in STATED_OUTPUTS:
            records[name] = record
    return records


def check_frames_run(body: dict, frames: int, rule: str) -> list[str]:
    """Every frame executed, none refused and none substituted."""
    run = body["frames"]
    if (run["executed"], run["refused"], run["substituted"]) == (frames, 0, 0):
        return []
    return [
        f"the replay executed {run['executed']!r} of {frames} frames, refused"
        f" {run['refused']!r} and substituted {run['substituted']!r} ({rule})"
    ]


def stated_at(replay: Replay, output: str, time: object) -> str:
    """What the witness states for `output` at the frame at `time`, for a refusal message."""
    column = len(replay.inputs) + 1 + STATED_OUTPUTS.index(output)
    for frame in replay.frames:
        if frame[0] == time:
            return f"the witness states {frame[column]!r}"
    return "the witness has no frame"


def check_replay_receipt(receipt: dict, replay: Replay) -> list[str]:
    """W-15 on the receipt of the graph's run: a commissioning receipt that passed with no load
    or run warning, on the recorded time base, every frame executed, and `yFault` and
    `yWindowValid` each a Boolean, which the engine compares exactly, compared at every frame,
    none masked or uncovered. Each finding is one sentence."""
    frames = len(replay.frames)
    try:
        if receipt["schema"] != RECEIPT_SCHEMA or receipt["kind"] != "commissioning":
            return [f"the receipt is not an {RECEIPT_SCHEMA} commissioning receipt (W-15)"]
        body = receipt["body"]
        findings = []
        if body["time"]["base"] != "recorded":
            findings.append(
                f"the frames ran on the time base {body['time']['base']!r}, not at their"
                " recorded times (W-15)"
            )
        for key, what in (("load_warnings_total", "load"), ("warnings_total", "run")):
            if body[key] != 0:
                findings.append(f"the replay has {body[key]!r} {what} warning(s) (W-15)")
        findings += check_frames_run(body, frames, "W-15")
        records = stated_records(body)
        for output in STATED_OUTPUTS:
            record = records.get(output)
            if record is None:
                findings.append(f"{output} was not compared (W-15)")
            elif record["status"] == "fail":
                where = record["first_exceedance_t"]
                findings.append(
                    f"{output} differs at t = {where!r} on the graph, where"
                    f" {stated_at(replay, output, where)} (W-15)"
                )
            elif record["status"] != "pass" or record["type"] != "boolean":
                findings.append(
                    f"{output} is {record['type']!r} with status {record['status']!r}, not a"
                    " Boolean that passed (W-15)"
                )
            elif (record["compared"], record["masked"], record["uncovered"]) != (frames, 0, 0):
                findings.append(
                    f"{output} was compared at {record['compared']!r} of {frames} frames, with"
                    f" {record['masked']!r} masked and {record['uncovered']!r} uncovered (W-15)"
                )
        if not findings and (receipt["passed"] is not True or body["status"] != "pass"):
            findings.append(f"the run did not pass: status {body['status']!r} (W-15)")
    except (KeyError, TypeError):
        return ["the receipt does not have the oce/receipt/v1 commissioning shape (W-15)"]
    return findings


def kill_of(receipt: dict, replay: Replay) -> tuple[str, object]:
    """W-16 on the receipt of a mutant's run: the stated output that failed first and the time
    it failed at. A replay with a refused or substituted frame, or with no stated output that
    failed, kills nothing."""
    try:
        schema, kind, body = receipt["schema"], receipt["kind"], receipt["body"]
        refused = check_frames_run(body, len(replay.frames), "W-16")
        failed = [
            (record["first_exceedance_t"], output)
            for output, record in stated_records(body).items()
            if record["status"] == "fail"
        ]
    except (KeyError, TypeError):
        raise WitnessError(
            "the receipt does not have the oce/receipt/v1 commissioning shape"
        ) from None
    if schema != RECEIPT_SCHEMA or kind != "commissioning":
        raise WitnessError(f"the receipt is not an {RECEIPT_SCHEMA} commissioning receipt")
    if refused:
        raise WitnessError(
            refused[0].removesuffix(" (W-16)") + "; a kill is a mismatch at a frame the engine ran"
        )
    if not failed:
        raise WitnessError("no stated output failed; a kill is a mismatch at a frame")
    # The output that failed first; a time that is not a number sorts last.
    time, output = min(
        failed, key=lambda item: item[0] if type(item[0]) in (int, float) else math.inf
    )
    return output, time


def run_replay(
    oce: Path, root: Path, folder: Folder, replay: Replay, scratch: Path
) -> list[tuple[str, str, object]]:
    """W-15 and W-16 for one replay witness: the graph matches every frame, and each mutant it
    names fails a frame through `yFault` or `yWindowValid`. Returns each mutant's name with the
    output and time that killed it."""
    what = label(root, replay.path)
    directory = scratch / f"{folder.bundle.id}.{replay.path.stem}"
    directory.mkdir()
    write_trends(directory, replay)
    status, receipt, report = commission(
        oce, root, directory, replay, folder.sequence, folder.graph, "graph"
    )
    if receipt is None:
        raise WitnessError(
            f"{what}: oce verify --commission refused it (exit {status}):"
            f" {refusal_codes(report)} (W-15)"
        )
    findings = check_replay_receipt(receipt, replay)
    if status != 0 and not findings:
        findings.append(f"oce verify --commission exited {status} (W-15)")
    if findings:
        raise WitnessError("\n".join(f"{what}: {finding}" for finding in findings))
    kills, problems = [], []
    for path in replay.mutants:
        name = mutant_name(path)
        source, stem = folder.directory / path, path.removesuffix(CXF)
        try:
            status, receipt, report = commission(
                oce, root, directory, replay, folder.sequence, source, stem, "W-16"
            )
        except WitnessError as error:
            problems.append(str(error))
            continue
        if receipt is None:
            problems.append(
                f"{what}: {path}: oce verify --commission refused it (exit {status}):"
                f" {refusal_codes(report)}; a refusal is not a kill (W-16)"
            )
        elif status == 0:
            problems.append(f"{what}: {path} survived: it matches every frame (W-16)")
        else:
            try:
                kills.append((name, *kill_of(receipt, replay)))
            except WitnessError as error:
                problems.append(f"{what}: {path}: {error} (W-16)")
    if problems:
        raise WitnessError("\n".join(problems))
    return kills


def check_replay_only(
    oce: Path, root: Path, folder: Folder, names: list[str], witness: Witness, scratch: Path
) -> None:
    """W-17 for one clock witness: it kills none of `names`, the mutants that only replay
    witnesses name. A copy of it that names them instead of its own mutants runs in scratch, the
    mutants' CXFs beside it, as the engine resolves a mutant path inside the vector file's
    folder; a mutant it catches belongs in its own list."""
    what = label(root, witness.path)
    directory = scratch / f"{folder.bundle.id}.{witness.path.stem}.replay_only"
    (directory / MUTANTS).mkdir(parents=True)
    document = read_document(witness.path, MAX_VECTOR_BYTES, what, "W-17")
    document["mutants"] = [
        {"path": f"{MUTANTS}/{name}{CXF}", "description": "A mutant only replay witnesses name."}
        for name in names
    ]
    for name in names:
        source = folder.directory / MUTANTS / f"{name}{CXF}"
        (directory / MUTANTS / f"{name}{CXF}").write_bytes(
            read_bounded(source, MAX_CXF_BYTES, label(root, source), "W-17")
        )
    copy = directory / witness.path.name
    copy.write_text(json.dumps(document))
    out = directory / "out"
    out.mkdir()
    arguments = ["verify", copy.name, "--subject", str(folder.graph), "--out", str(out)]
    result = call(oce, arguments, directory, what, "W-17")
    if result.returncode not in (0, 1):
        raise WitnessError(
            f"{what}: oce verify with the replay-only mutants was refused (exit"
            f" {result.returncode}): {refusal_codes(result.stdout)} (W-17)"
        )
    receipt = read_document(out / "receipt.json", MAX_RECEIPT_BYTES, f"{what}: the receipt", "W-17")
    listed = tuple(f"{MUTANTS}/{name}{CXF}" for name in names)
    findings = replay_only_findings(receipt, listed)
    if findings:
        raise WitnessError("\n".join(f"{what}: {finding}" for finding in findings))


def replay_only_findings(receipt: dict, listed: tuple[str, ...]) -> list[str]:
    """W-17 on the receipt of a clock witness run with the replay-only mutants `listed` instead
    of its own: its scenarios passed on the graph, it scored exactly those mutants, and each
    survived. The receipt is the judge, whatever `oce verify` exited with: a scenario that fails
    leaves the receipt not passed. Each finding is one sentence."""
    try:
        if receipt["schema"] != RECEIPT_SCHEMA or receipt["kind"] != "vectors":
            return [f"the receipt is not an {RECEIPT_SCHEMA} vector receipt (W-17)"]
        body = receipt["body"]
        if receipt["passed"] is not True or body["status"] != "pass":
            return [
                f"its scenarios did not pass on the graph (status {body['status']!r}), so it shows"
                " nothing of the replay-only mutants (W-17)"
            ]
        entries = body["mutants"]["entries"]
        findings = []
        if tuple(entry["path"] for entry in entries) != listed:
            findings.append(
                f"the receipt's mutants are not the {len(listed)} replay-only mutants it ran with,"
                " in their order (W-17)"
            )
        for entry in entries:
            if entry["status"] == "survived":
                continue
            if entry["status"] == "caught":
                findings.append(
                    f"kills {entry['path']}, which only replay witnesses name"
                    f" ({describe(entry.get('failure'))}); a mutant a clock witness kills is named"
                    " by it (W-17)"
                )
            else:
                findings.append(
                    f"{entry['path']} was {entry['status']!r}, not shown to survive it (W-17)"
                )
    except (KeyError, TypeError):
        return ["the receipt does not have the oce/receipt/v1 vector shape (W-17)"]
    return findings


def run(root: Path, oce: Path, folders: list[Folder]) -> tuple[Totals, list[str]]:
    """W-8, W-9, W-12 and W-15 to W-17 for every witness folder, with the pinned `oce`."""
    problems: list[str] = []
    scenarios = killed = witnesses = equivalent = replays = frames = replay_only = 0
    # Each oce call runs in a witness, bundle or scratch folder, so a relative path is made
    # absolute first.
    oce = oce.absolute()
    if oce.is_dir() or not os.access(oce, os.X_OK):
        return Totals(0, 0, 0, 0, 0), [f"{oce}: not an executable oce (W-8, W-9, W-12, W-15)"]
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
            replayed = {mutant_name(path) for replay in folder.replays for path in replay.mutants}
            clocked = {mutant_name(path) for clock in folder.witnesses for path in clock.mutants}
            relied = [name for name in folder.mutants if relied_on(name) or name in replayed]
            for name in relied:
                try:
                    check_equivalent(oce, root, folder, name, scratch)
                    equivalent += 1
                except WitnessError as error:
                    problems.append(str(error))
            if relied:
                relying = count(len(relied), "bypass, guard_ or replay-named mutant")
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
            for replay in folder.replays:
                try:
                    kills = run_replay(oce, root, folder, replay, scratch)
                except WitnessError as error:
                    problems.append(str(error))
                    continue
                print(
                    f"{label(root, replay.path)}: {count(len(replay.frames), 'frame')} passed,"
                    f" {count(len(kills), 'mutant')} killed"
                )
                for name, output, time in kills:
                    print(f"  {MUTANTS}/{name}{CXF}: {output} differs from t = {time!r}")
                frames += len(replay.frames)
                killed += len(kills)
                replays += 1
            only = sorted(replayed - clocked)
            caught_by_clock = False
            for witness in folder.witnesses if only else ():
                try:
                    check_replay_only(oce, root, folder, only, witness, scratch)
                except WitnessError as error:
                    problems.append(str(error))
                    caught_by_clock = True
            if only and not caught_by_clock:
                surviving = count(len(only), "replay-only mutant")
                print(f"{label(root, folder.directory)}: {surviving} survive every clock witness")
                replay_only += len(only)
    totals = Totals(
        witnesses, len(folders), scenarios, killed, equivalent, replays, frames, replay_only
    )
    return totals, problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="witnesses.py",
        description="Check the witnesses under evidence/<ID>/witnesses/ and, with --oce, run them.",
    )
    parser.add_argument(
        "--oce",
        type=Path,
        help="the pinned oce: also run every witness (W-8, W-9, W-12, W-15 to W-17)",
    )
    parser.add_argument("--root", type=Path, default=ROOT, help="the repository root")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    found = survey(root)
    for deferral in found.deferrals:
        rules = ", ".join(deferral.rules)
        print(f"evidence witnesses: {deferral.id} deferred to #{deferral.issue} ({rules})")
    if found.problems:
        print("\n".join(found.problems))
        return 1
    verb = "declares" if found.owing == 1 else "declare"
    owing = f"{count(found.owing, 'rule')} {verb} {WINDOW_VALID}, {len(found.deferrals)} deferred"
    if args.oce is None:
        clock = sum(len(folder.witnesses) for folder in found.folders)
        replay = sum(len(folder.replays) for folder in found.folders)
        print(
            f"evidence witnesses: {count(clock, 'clock witness')} and"
            f" {count(replay, 'replay witness')} of {count(len(found.folders), 'rule')}, shape"
            f" only (W-1 to W-7, W-10, W-13, W-14, W-18, G-12); {owing}"
        )
        return 0
    totals, problems = run(root, args.oce, found.folders)
    if problems:
        print("\n".join(problems))
        return 1
    result = (
        f"evidence witnesses: {count(totals.witnesses, 'clock witness')} and"
        f" {count(totals.replays, 'replay witness')} of {count(totals.rules, 'rule')} run with"
        f" pinned oce; {count(totals.scenarios, 'scenario')} and"
        f" {count(totals.frames, 'frame')} passed, {count(totals.mutants, 'mutant')} killed,"
        f" {totals.equivalent} equivalent at the bundle's clock, {totals.replay_only} replay-only"
        f" surviving every clock witness; {owing}"
    )
    print(result)
    report = root / "target/gate/evidence-witnesses.txt"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(result + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

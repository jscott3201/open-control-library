"""Write a rule's sampled event counters, their strict guard and the register mutants.

The design is `docs/design/event-counters-under-cdl-event-semantics.md` (issue #260); this tool is
step 1 of its build plan (#263). For the counting lanes of one fault rule it writes, in the text
form the bundles use:

- **each lane's register.** A free-running `Integers.OnCounter` counts rises of the lane's trigger.
  `IntegerToReal` feeds the count to a `Discrete.Sampler(Ts)` and to a chain of n
  `Discrete.UnitDelay(Ts)` stages, with n·Ts = W. The window count, the sampled count less the
  last stage, goes through `RealToInteger` to `Integers.GreaterThreshold(t = limit)`.
- **the strict guard, with its persistence term.** One detector per rule numbers the sample
  instants from `CivilTime`. A frame interval that held more than one instant (a skip) makes the
  step from the previous sample 2 or more. "No skip" is a `TrueDelay(W)` of a step below 1.5; it
  gates each lane's high before the high reaches the rule's persistence. `yWindowValid` is "window
  full", a `TrueDelay(W, delayOnInit = true)` of `true`, and "no skip" held for W + P, so it is
  false for W + Ts + P after a skip, P being the persistence on the counting lanes' path.
- **the boundary output `yWindowValid`.**
- **three register mutants per lane:** one stage short, one stage extra, and the `Sampler`
  bypassed. Each mutates one lane and leaves the others as written; the note's kill counts for
  the two-lane rules were measured with both lanes mutated together, so a rule-group step
  measures its own. The bypass is an equivalent mutant at a clock equal to Ts, where every frame
  is a sample instant: no scenario at the bundle's clock kills it, and only a faster-clock witness
  (the clock witnesses step, #264) does. `Mutant.caught_by` and the summary's `caught_by` say
  which: `vectors` for the two stage mutants, `clock-witness` for the bypass, which does not
  belong in `vectors.json`.
- **with a persistence P > 0, the guard's persistence term dropped:** `guard_persistence_dropped`,
  the held no-skip delay at W instead of W + P, so `yWindowValid` returns P early after a skip.
  It is equivalent at the bundle's clock, and none of the clock witnesses a rule owes kills it;
  a replay witness with a dropped frame or a restart does (#265), so its `caught_by` is
  `replay-witness`. The witness lint keys on its name and on `guardNoSkipHeld`, which the writer
  declares only for P > 0 (SCHEMA.md, W-18).

The **base** is the rule's graph with the old counting lanes taken out: its `sequence`,
`derived_from`, inputs and outputs, every block that is not part of a lane, and their
connections. Each lane names its trigger (a boundary input, or `<block>.y` of a block the base
keeps, such as a `Change`) and the endpoints its guarded high drives (`yFault`, or a persistence
block's `u`). The writer keeps the base's lines as they are and inserts its own in their canonical
sections: `yWindowValid` after the last output, its blocks after the last block, its connections at
the end. Mutants are written without boundary records (G-11).

What it is not. It writes text, and reads only the base text it is given, line by line: it knows
no class, port or parameter beyond those it writes. It loads, validates, emits and replays
nothing; the pinned `oce` does (G-1, G-2, G-3, V-3), which is the carve-out of AGENTS.md rule 5.
Its own lines are canonical, and so is the whole when the base is, which `oce fmt --check`
confirms. It accepts only the flat form the fault bundles use: one statement per line, no
comment, no `param`, `port` or `origin_root` statement and no `@if` guard. Its bounds on what it
writes are necessary, not sufficient: a text it refuses could never load, but one it writes can
still be too large for the Engine, which only `oce validate` judges. It needs the Python standard
library alone.

**Settled** (#266, 2026-12-18): the two "no skip" delays keep the class default,
`delayOnInit = false`, so that a rule with no skip is valid from the end of the first window.
SCHEMA records this as the exception to its reader rule that sets `delayOnInit = true` on every
`TrueDelay`; `guardFull` keeps `true`. `no_skip_delay_on_init` (`--no-skip-delay-on-init`) writes
the `true` form, which the library does not ship: measured on AHU-0004 and FCU-0001, it makes the
guard mutants die at the bundle's own clock. The default is the shipped form.

Usage, from the repository root:

    python3 tools/sampled_counter.py --base BASE.oce --out DIR \\
        --sample-period 60 --window 3600 --persistence 0 \\
        --lane start Pump_On_Off_Status 4 cntHigh yFault

writes `DIR/graph.oce` and `DIR/mutants/<name>.oce`, and prints the mutant list as JSON on
stdout, each entry with its `caught_by`. `DIR` must not exist or be an empty folder: the files
are written to a new folder beside it, which is then renamed, so no file of an earlier run is
left among them. It exits 1, writing nothing, when it refuses its input or cannot write.
"""

import argparse
import json
import math
import os
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

WINDOW_VALID = "yWindowValid"
NO_RESET = "noReset"
GUARD = "guard"
# The guard's two no-skip delays: W on each lane's high, and W + P on `yWindowValid`, which is
# declared only when P > 0. The witness lint reads these names (SCHEMA.md, W-18).
NO_SKIP = f"{GUARD}NoSkip"
NO_SKIP_HELD = f"{GUARD}NoSkipHeld"
# The mutant that drops only the persistence term: the held delay at W instead of W + P.
PERSISTENCE_DROPPED = f"{GUARD}_persistence_dropped"
# The guard's instant index is round(t/Ts + K + 0.5 + delta) = floor(t/Ts + delta) + 1 + K.
# K keeps `Round` on its positive branch down to t = -K·Ts (with K = 0 a run that started below
# zero flagged a false skip at t = 0); delta, in cells, puts the index ahead of the Engine's
# lattice tolerance (without it, float noise of 1e-8 s around the grid read NO_EVAL at every
# frame). Both are the measured values of the design note, "Detecting a skip".
GUARD_INDEX_OFFSET = 1_000_000
GUARD_TOLERANCE_CELLS = 1e-6
GUARD_SHIFT = GUARD_INDEX_OFFSET + 0.5 + GUARD_TOLERANCE_CELLS
# A step from one sample to the next of 1 is no skip; 2 or more is one.
GUARD_STEP_LIMIT = 1.5
# `samplePeriod >= 0.001` is the catalog range of `Discrete.Sampler` and `Discrete.UnitDelay`.
MIN_SAMPLE_PERIOD = 0.001
# A Modelica Integer is guaranteed 32 bits.
MAX_LIMIT = 2**31 - 1
# Necessary bounds, not sufficient ones. A `UnitDelay` stage emits four `@graph` nodes (the
# block, `samplePeriod`, `u` and `y`), and a CXF document holds at most 65,536
# (`MAX_DOCUMENT_NODES`, oce-cxf `document_budget.rs` at ENGINE_PIN), so a register of
# `MAX_STAGES` stages or more, the one-stage-extra mutant's included, can never load. The text
# form reads at most 4 MiB and 100,000 lines (`MAX_TEXT_BYTES`, `MAX_TEXT_LINES`, oce-author
# `text/codes.rs`), so a longer written text can never be read. The emitted CXF must also fit
# 8 MiB (`MAX_CXF_BYTES`, oce-api `admission.rs`), which this tool cannot judge: that bound binds
# first (with PMP-0004's names, between 5,000 and 6,000 stages), and only `oce validate` reports
# it (`document-too-large`). The stage bound also keeps the writer's own work bounded.
MAX_STAGES = 65_536 // 4
MAX_TEXT_BYTES = 4 * 1024 * 1024
MAX_TEXT_LINES = 100_000
# The printer's widest one-line block (`MAX_ONE_LINE_COLUMNS` of the engine's canonical printer).
MAX_ONE_LINE_COLUMNS = 100
# An authored name is an identifier of at most 128 bytes (I-6).
MAX_NAME_BYTES = 128
# A declared name is none of these (oce-author `identifier.rs` at ENGINE_PIN,
# `check_declared_name`): the Modelica 3.6 reserved words (`MODELICA_RESERVED_WORDS`), the
# text-form keywords (`TEXT_FORM_KEYWORDS`), and the non-finite words in any case
# (`NON_FINITE_WORDS`).
MODELICA_RESERVED_WORDS = frozenset(
    "algorithm and annotation block break class connect connector constant constrainedby der"
    " discrete each else elseif elsewhen encapsulated end enumeration equation expandable extends"
    " external false final flow for function if import impure in initial inner input loop model"
    " not operator or outer output package parameter partial protected public pure record"
    " redeclare replaceable return stream then true type when while within".split()
)
TEXT_FORM_KEYWORDS = frozenset(
    "sequence derived_from origin_root none param in out block port true false Real Integer"
    " Boolean".split()
)
NON_FINITE_WORDS = frozenset(("nan", "inf", "infinity"))

NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
LANE_NAME = re.compile(r"[a-z][A-Za-z0-9]*")
ENDPOINT = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)(?:\.([A-Za-z_][A-Za-z0-9_]*))?")
BOUNDARY = re.compile(r"(in|out) ([A-Za-z_][A-Za-z0-9_]*) : ")
BLOCK = re.compile(r"block ([A-Za-z_][A-Za-z0-9_]*) = [A-Za-z_][A-Za-z0-9_.]*(?:\(.*\))?")
CONNECTION = re.compile(r"(\S+) -> (\S+)")
SECTIONS = ("in", "out", "block", "connection")


class CounterError(ValueError):
    """The writer refuses its input; the message says which value and why."""


@dataclass(frozen=True)
class Lane:
    """One counting lane of a rule.

    `name` prefixes the lane's instance names and, in snake case, its mutants' names. `trigger`
    is the endpoint whose rises the lane counts. `limit` is the largest window count that stays
    clear: the lane's high is `count > limit`. `high` names the `Integers.GreaterThreshold`, so a
    card's limit parameter keeps its path (`<high>.t`). `feeds` are the endpoints the guarded high
    drives.
    """

    name: str
    trigger: str
    limit: int
    high: str
    feeds: tuple[str, ...]


@dataclass(frozen=True)
class Counter:
    """The counters of one rule: every lane at one sample period and one window.

    `sample_period` is Ts, the tick the card is commissioned at, and `window` is W, in seconds;
    W must be a whole number n >= 2 of sample periods. `persistence` is P, the persistence on the
    counting lanes' path, 0 when there is none. `no_skip_delay_on_init` writes `delayOnInit =
    true` on the two no-skip delays, a form the library does not ship (settled on #266); False is
    the shipped design.
    """

    sample_period: float
    window: float
    persistence: float
    lanes: tuple[Lane, ...]
    no_skip_delay_on_init: bool = False


@dataclass(frozen=True)
class Mutant:
    """One written mutant: its name, its one-sentence description (M-4), its text, and what
    catches it: `vectors` at the bundle's clock, `clock-witness`, a faster clock only (#264), or
    `replay-witness`, a dropped frame or a restart (#265).
    """

    name: str
    description: str
    text: str
    caught_by: str


@dataclass(frozen=True)
class Written:
    """The graph text, the register mutants in lane order (then, when P > 0, the persistence
    term dropped) and the register length n."""

    graph: str
    mutants: tuple[Mutant, ...]
    stages: int


def real(value: float) -> str:
    """Spell a Real as the canonical printer does: Rust's shortest round trip (`{:?}`)."""
    text = repr(float(value))
    if "e" in text:
        mantissa, exponent = text.split("e")
        sign = "-" if exponent.startswith("-") else ""
        text = f"{mantissa}e{sign}{exponent.lstrip('+-').lstrip('0') or '0'}"
    return text


def block(name: str, class_path: str, assignments: tuple[tuple[str, str], ...] = ()) -> list[str]:
    """One block statement in the canonical printer's layout."""
    head = f"block {name} = {class_path}"
    if not assignments:
        return [head]
    items = [f"{parameter} = {value}" for parameter, value in assignments]
    line = f"{head}({', '.join(items)})"
    if len(items) <= 2 and len(line) <= MAX_ONE_LINE_COLUMNS:
        return [line]
    return [f"{head}(", *(f"  {item}," for item in items[:-1]), f"  {items[-1]}", ")"]


def snake(name: str) -> str:
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).lower()


def stages(counter: Counter) -> int:
    """n, the register length: W / Ts, refused unless whole, exact in binary64 and at least 2."""
    for label, value in (
        ("sample period", counter.sample_period),
        ("window", counter.window),
        ("persistence", counter.persistence),
    ):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise CounterError(f"the {label} must be a number of seconds, not {value!r}")
        try:
            finite = math.isfinite(value)
        except OverflowError:
            finite = False
        if not finite:
            raise CounterError(f"the {label} must be finite in binary64, not {value!r}")
    if counter.sample_period < MIN_SAMPLE_PERIOD:
        raise CounterError(
            f"the sample period {counter.sample_period!r} s is below the catalog minimum"
            f" of {MIN_SAMPLE_PERIOD} s"
        )
    if counter.persistence < 0:
        raise CounterError(f"the persistence {counter.persistence!r} s is negative")
    if not math.isfinite(float(counter.window) + float(counter.persistence)):
        raise CounterError(
            f"the window {counter.window!r} s plus the persistence {counter.persistence!r} s,"
            " the held delay, is not finite in binary64"
        )
    quotient = counter.window / counter.sample_period
    if quotient + 1 > MAX_STAGES:
        raise CounterError(
            f"the window {counter.window!r} s holds more than {MAX_STAGES - 1} sample periods"
            f" of {counter.sample_period!r} s; such a register can never load"
        )
    n = round(quotient)
    if n * float(counter.sample_period) != counter.window:
        raise CounterError(
            f"the window {counter.window!r} s is not a whole number of sample periods"
            f" of {counter.sample_period!r} s: no n has n * Ts == W exactly in binary64"
        )
    if n < 2:
        raise CounterError(
            f"the window {counter.window!r} s holds {n} sample period(s); a register needs at"
            " least 2 stages, so that its one-stage-short mutant is still a register"
        )
    return n


def check_name(name: object, what: str, pattern: re.Pattern = NAME) -> str:
    if not isinstance(name, str) or not pattern.fullmatch(name):
        raise CounterError(f"{what} {name!r} is not a valid name")
    if len(name.encode()) > MAX_NAME_BYTES:
        raise CounterError(f"{what} {name!r} is longer than {MAX_NAME_BYTES} bytes")
    return name


def check_declared(name: object, what: str) -> str:
    """A name the written text declares: an identifier, and no reserved word or keyword."""
    check_name(name, what)
    if name in MODELICA_RESERVED_WORDS:
        raise CounterError(f"{what} {name!r} is a Modelica reserved word")
    if name in TEXT_FORM_KEYWORDS or name.lower() in NON_FINITE_WORDS:
        raise CounterError(f"{what} {name!r} is a text-form keyword")
    return name


def check_endpoint(endpoint: object, what: str) -> tuple[str, str | None]:
    if not isinstance(endpoint, str):
        raise CounterError(f"{what} {endpoint!r} is not an endpoint")
    match = ENDPOINT.fullmatch(endpoint)
    if not match:
        raise CounterError(f"{what} {endpoint!r} is not an endpoint (`name` or `block.port`)")
    return match[1], match[2]


def check_lanes(counter: Counter) -> None:
    if not isinstance(counter.lanes, tuple) or not counter.lanes:
        raise CounterError("a rule needs at least one counting lane")
    if not isinstance(counter.no_skip_delay_on_init, bool):
        raise CounterError("no_skip_delay_on_init must be a Boolean")
    seen_names, seen_mutants, seen_feeds = set(), set(), set()
    for lane in counter.lanes:
        check_name(lane.name, "the lane name", LANE_NAME)
        check_declared(lane.high, f"lane {lane.name}: the high")
        if lane.name in seen_names or snake(lane.name) in seen_mutants:
            raise CounterError(f"lane {lane.name}: a lane of that name is already written")
        seen_names.add(lane.name)
        seen_mutants.add(snake(lane.name))
        if isinstance(lane.limit, bool) or not isinstance(lane.limit, int):
            raise CounterError(f"lane {lane.name}: the limit {lane.limit!r} is not an Integer")
        if not 0 <= lane.limit <= MAX_LIMIT:
            raise CounterError(
                f"lane {lane.name}: the limit {lane.limit} is outside 0 to {MAX_LIMIT}"
            )
        check_endpoint(lane.trigger, f"lane {lane.name}: the trigger")
        if not isinstance(lane.feeds, tuple) or not lane.feeds:
            raise CounterError(f"lane {lane.name}: the high must drive at least one endpoint")
        for feed in lane.feeds:
            check_endpoint(feed, f"lane {lane.name}: the feed")
            if feed == WINDOW_VALID:
                raise CounterError(f"lane {lane.name}: {WINDOW_VALID} is the guard's output")
            if feed in seen_feeds:
                raise CounterError(f"lane {lane.name}: the feed {feed} is already driven")
            seen_feeds.add(feed)


@dataclass
class Base:
    """The base text split into lines, with what the writer needs to know of it."""

    lines: list[str]
    inputs: set[str]
    outputs: set[str]
    blocks: set[str]
    targets: set[str]
    last: dict[str, int]


def read_base(text: str) -> Base:
    """Read the flat base form line by line; refuse anything else."""
    if not isinstance(text, str) or not text.endswith("\n") or text.endswith("\n\n"):
        raise CounterError("the base must end with exactly one line feed")
    lines = text[:-1].split("\n")
    if len(lines) < 2 or not re.fullmatch(r"sequence [a-z][a-z0-9_]*", lines[0]):
        raise CounterError("the base must open with `sequence <name>` alone on its line")
    if not lines[1].startswith("derived_from "):
        raise CounterError("the base's second line must be `derived_from`")
    base = Base(lines, set(), set(), set(), set(), {})
    names: set[str] = set()
    section = 0
    for index, line in enumerate(lines[2:], start=2):
        if not line:
            continue
        if line[0].isspace() or line.startswith("#"):
            raise CounterError(
                f"base line {index + 1}: comments and multi-line statements are not supported"
            )
        boundary = BOUNDARY.match(line)
        block_match = BLOCK.fullmatch(line)
        connection = CONNECTION.fullmatch(line)
        if boundary:
            kind, name = boundary[1], boundary[2]
            (base.inputs if kind == "in" else base.outputs).add(name)
        elif block_match:
            kind, name = "block", block_match[1]
            base.blocks.add(name)
        elif connection:
            kind, name = "connection", None
            for endpoint in connection.groups():
                check_endpoint(endpoint, f"base line {index + 1}: the endpoint")
            base.targets.add(connection[2])
        else:
            raise CounterError(f"base line {index + 1}: unsupported statement: {line[:80]}")
        position = SECTIONS.index(kind)
        if position < section:
            raise CounterError(
                f"base line {index + 1}: a {kind} statement after a {SECTIONS[section]} one"
            )
        section = position
        if name is not None:
            if name in names:
                raise CounterError(f"base line {index + 1}: {name} is declared twice")
            names.add(name)
        base.last[kind] = index
    if not base.outputs:
        raise CounterError("the base declares no output")
    return base


def lane_statements(
    lane: Lane, counter: Counter, n: int, *, sampled: bool = True
) -> tuple[list[str], list[str]]:
    """The lane's register, Integer comparison and guarded high: block and connection lines."""
    p, ts = lane.name, real(counter.sample_period)
    blocks = [
        *block(f"{p}Count", "CDL.Integers.OnCounter"),
        *block(f"{p}CountReal", "CDL.Conversions.IntegerToReal"),
    ]
    if sampled:
        blocks += block(f"{p}Now", "CDL.Discrete.Sampler", (("samplePeriod", ts),))
    for stage in range(1, n + 1):
        blocks += block(f"{p}Delay{stage}", "CDL.Discrete.UnitDelay", (("samplePeriod", ts),))
    blocks += [
        *block(f"{p}InWindow", "CDL.Reals.Subtract"),
        *block(f"{p}InWindowInt", "CDL.Conversions.RealToInteger"),
        *block(lane.high, "CDL.Integers.GreaterThreshold", (("t", str(lane.limit)),)),
        *block(f"{lane.high}Guarded", "CDL.Logical.And"),
    ]
    sampled_count = f"{p}Now.y" if sampled else f"{p}CountReal.y"
    connections = [
        f"{lane.trigger} -> {p}Count.trigger",
        f"{NO_RESET}.y -> {p}Count.reset",
        f"{p}Count.y -> {p}CountReal.u",
        *([f"{p}CountReal.y -> {p}Now.u"] if sampled else []),
        f"{p}CountReal.y -> {p}Delay1.u",
        *(f"{p}Delay{stage}.y -> {p}Delay{stage + 1}.u" for stage in range(1, n)),
        f"{sampled_count} -> {p}InWindow.u1",
        f"{p}Delay{n}.y -> {p}InWindow.u2",
        f"{p}InWindow.y -> {p}InWindowInt.u",
        f"{p}InWindowInt.y -> {lane.high}.u",
        f"{lane.high}.y -> {lane.high}Guarded.u1",
        f"{GUARD}NoSkip.y -> {lane.high}Guarded.u2",
        *(f"{lane.high}Guarded.y -> {feed}" for feed in lane.feeds),
    ]
    return blocks, connections


def guard_statements(
    counter: Counter, *, persistence_dropped: bool = False
) -> tuple[list[str], list[str]]:
    """The strict guard with its persistence term, and `yWindowValid`; with
    `persistence_dropped`, the held delay runs W instead of W + P."""
    g, ts = GUARD, real(counter.sample_period)
    window = real(counter.window)
    delay_on_init = (("delayOnInit", "true"),) if counter.no_skip_delay_on_init else ()
    blocks = [
        *block(f"{g}Time", "CDL.Reals.Sources.CivilTime"),
        *block(f"{g}Period", "CDL.Reals.Sources.Constant", (("k", ts),)),
        *block(f"{g}Ratio", "CDL.Reals.Divide"),
        *block(f"{g}Shift", "CDL.Reals.AddParameter", (("p", real(GUARD_SHIFT)),)),
        *block(f"{g}Index", "CDL.Reals.Round", (("n", "0"),)),
        *block(f"{g}IndexNow", "CDL.Discrete.Sampler", (("samplePeriod", ts),)),
        *block(
            f"{g}IndexPrev",
            "CDL.Discrete.UnitDelay",
            (("samplePeriod", ts), ("y_start", real(GUARD_INDEX_OFFSET))),
        ),
        *block(f"{g}Step", "CDL.Reals.Subtract"),
        *block(f"{g}StepOk", "CDL.Reals.LessThreshold", (("t", real(GUARD_STEP_LIMIT)),)),
        *block(NO_SKIP, "CDL.Logical.TrueDelay", (("delayTime", window), *delay_on_init)),
        *block(f"{g}On", "CDL.Logical.Sources.Constant", (("k", "true"),)),
        *block(
            f"{g}Full",
            "CDL.Logical.TrueDelay",
            (("delayTime", window), ("delayOnInit", "true")),
        ),
        *block(f"{g}Valid", "CDL.Logical.And"),
    ]
    held = NO_SKIP
    if counter.persistence > 0:
        held = NO_SKIP_HELD
        delay = counter.window if persistence_dropped else counter.window + counter.persistence
        blocks += block(
            held, "CDL.Logical.TrueDelay", (("delayTime", real(delay)), *delay_on_init)
        )
    connections = [
        f"{g}Time.y -> {g}Ratio.u1",
        f"{g}Period.y -> {g}Ratio.u2",
        f"{g}Ratio.y -> {g}Shift.u",
        f"{g}Shift.y -> {g}Index.u",
        f"{g}Index.y -> {g}IndexNow.u",
        f"{g}Index.y -> {g}IndexPrev.u",
        f"{g}IndexNow.y -> {g}Step.u1",
        f"{g}IndexPrev.y -> {g}Step.u2",
        f"{g}Step.y -> {g}StepOk.u",
        f"{g}StepOk.y -> {g}NoSkip.u",
        *([f"{g}StepOk.y -> {held}.u"] if held != NO_SKIP else []),
        f"{g}On.y -> {g}Full.u",
        f"{g}Full.y -> {g}Valid.u1",
        f"{held}.y -> {g}Valid.u2",
        f"{g}Valid.y -> {WINDOW_VALID}",
    ]
    return blocks, connections


def declared(lines: list[str]) -> list[str]:
    """The names a list of the writer's own block lines declares."""
    return [match[1] for line in lines if (match := re.match(r"block (\S+) = ", line))]


def assemble(base: Base, counter: Counter, n: int, mutation: tuple[str, str] | None = None) -> str:
    """The base with the writer's statements inserted in their canonical sections. `mutation`
    names a lane and a register mutant kind, or `(GUARD, "persistence_dropped")`."""
    blocks = [*block(NO_RESET, "CDL.Logical.Sources.Constant", (("k", "false"),))]
    connections = []
    for lane in counter.lanes:
        kind = mutation[1] if mutation and mutation[0] == lane.name else None
        length = {"one_stage_short": n - 1, "one_stage_extra": n + 1}.get(kind, n)
        lane_blocks, lane_connections = lane_statements(
            lane, counter, length, sampled=kind != "sampler_bypassed"
        )
        blocks += lane_blocks
        connections += lane_connections
    guard_blocks, guard_connections = guard_statements(
        counter, persistence_dropped=mutation == (GUARD, "persistence_dropped")
    )
    blocks += guard_blocks
    connections += guard_connections

    lines = list(base.lines)
    after_out = base.last["out"]
    lines.insert(after_out + 1, f"out {WINDOW_VALID} : Boolean")
    after_blocks = base.last.get("block", after_out) + 1
    lines[after_blocks + 1 : after_blocks + 1] = blocks
    lines += connections
    return "\n".join(lines) + "\n"


def check_names(base: Base, counter: Counter, n: int) -> None:
    """Refuse a written name the base or another written statement already uses."""
    written_blocks, _ = guard_statements(counter)
    for lane in counter.lanes:
        lane_blocks, _ = lane_statements(lane, counter, n + 1)
        written_blocks += lane_blocks
    names = [NO_RESET, WINDOW_VALID, *declared(written_blocks)]
    taken = base.inputs | base.outputs | base.blocks
    seen: set[str] = set()
    # Only a lane's `high` can be a reserved word or keyword, and `check_lanes` refuses that: every
    # other written name is fixed or ends in a fixed suffix (`Count`, `Delay1`, `Guarded`, ...).
    for name in names:
        check_name(name, "the written name")
        if name in taken or name in seen:
            raise CounterError(f"{name}: the name is already used; rename the lane or the base's")
        seen.add(name)
    for lane in counter.lanes:
        source, port = check_endpoint(lane.trigger, f"lane {lane.name}: the trigger")
        if (port is None and source not in base.inputs) or (
            port is not None and source not in base.blocks
        ):
            raise CounterError(
                f"lane {lane.name}: the trigger {lane.trigger} is not a base input or base block"
            )
        for feed in lane.feeds:
            target, port = check_endpoint(feed, f"lane {lane.name}: the feed")
            if (port is None and target not in base.outputs) or (
                port is not None and target not in base.blocks
            ):
                raise CounterError(
                    f"lane {lane.name}: the feed {feed} is not a base output or base block"
                )
            if feed in base.targets:
                raise CounterError(
                    f"lane {lane.name}: the feed {feed} is already driven in the base;"
                    " take the old lane out of the base"
                )


def plain_source(text: str) -> str:
    """The text without its boundary records (G-11), as `tools/semantic_records.py`'s
    `plain_source` strips them: everything from ` @record(` on an `in` or `out` line."""
    return "\n".join(
        line.partition(" @record(")[0] if line.startswith(("in ", "out ")) else line
        for line in text.split("\n")
    )


def check_size(text: str, what: str) -> str:
    """Refuse a written text the text form could never read."""
    size, lines = len(text.encode()), text.count("\n")
    if size > MAX_TEXT_BYTES or lines > MAX_TEXT_LINES:
        raise CounterError(
            f"{what} is {size} bytes and {lines} lines; the text form reads at most"
            f" {MAX_TEXT_BYTES} bytes and {MAX_TEXT_LINES} lines"
        )
    return text


def write(base_text: str, counter: Counter) -> Written:
    """Write the graph and its register mutants; refuse invalid input with `CounterError`."""
    n = stages(counter)
    check_lanes(counter)
    base = read_base(base_text)
    check_names(base, counter, n)
    plain = read_base(plain_source(base_text))
    mutants = []
    for lane in counter.lanes:
        prefix = snake(lane.name)
        for kind, caught_by, description in (
            (
                "one_stage_short",
                "vectors",
                f"The {lane.name} register holds {n - 1} stages instead of {n}, so its window"
                " is one sample period short.",
            ),
            (
                "one_stage_extra",
                "vectors",
                f"The {lane.name} register holds {n + 1} stages instead of {n}, so its window"
                " is one sample period long.",
            ),
            (
                "sampler_bypassed",
                "clock-witness",
                f"The {lane.name} window reads the live count instead of its sampled copy, so"
                " an event between sample instants enters the window early.",
            ),
        ):
            name = f"{prefix}_{kind}"
            text = check_size(assemble(plain, counter, n, (lane.name, kind)), f"mutant {name}")
            mutants.append(Mutant(name, description, text, caught_by))
    if counter.persistence > 0:
        text = assemble(plain, counter, n, (GUARD, "persistence_dropped"))
        description = (
            f"The guard's held no-skip delay runs {real(counter.window)} s instead of"
            f" {real(counter.window + counter.persistence)} s, so yWindowValid returns the"
            f" persistence of {real(counter.persistence)} s early after a skip."
        )
        mutants.append(
            Mutant(
                PERSISTENCE_DROPPED,
                description,
                check_size(text, f"mutant {PERSISTENCE_DROPPED}"),
                "replay-witness",
            )
        )
    graph = check_size(assemble(base, counter, n), "the graph")
    return Written(graph, tuple(mutants), n)


def lane_argument(values: list[str]) -> Lane:
    name, trigger, limit, high, feeds = values
    if not re.fullmatch(r"[0-9]+", limit):
        raise CounterError(f"lane {name}: the limit {limit!r} is not an Integer of digits")
    return Lane(name, trigger, int(limit), high, tuple(feeds.split(",")))


def seconds(text: str) -> float:
    try:
        return float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a number of seconds") from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="sampled_counter.py",
        description=(
            "Write a rule's sampled event counters, their strict guard and the register mutants"
            " (docs/design/event-counters-under-cdl-event-semantics.md)."
        ),
    )
    parser.add_argument(
        "--base", type=Path, required=True, help="the rule's graph without its counting lanes"
    )
    parser.add_argument(
        "--out", type=Path, required=True, help="directory for graph.oce and mutants/"
    )
    parser.add_argument(
        "--sample-period", type=seconds, required=True, help="Ts, the commissioned tick, s"
    )
    parser.add_argument("--window", type=seconds, required=True, help="W = n·Ts, s")
    parser.add_argument(
        "--persistence",
        type=seconds,
        default=0.0,
        help="P on the counting lanes' path, s (default 0)",
    )
    parser.add_argument(
        "--lane",
        nargs=5,
        action="append",
        required=True,
        metavar=("NAME", "TRIGGER", "LIMIT", "HIGH", "FEEDS"),
        help="one counting lane; FEEDS is a comma-separated list of endpoints",
    )
    parser.add_argument(
        "--no-skip-delay-on-init",
        action="store_true",
        help="write delayOnInit = true on the two no-skip delays (not shipped; settled on #266)",
    )
    args = parser.parse_args(argv)
    try:
        counter = Counter(
            args.sample_period,
            args.window,
            args.persistence,
            tuple(lane_argument(values) for values in args.lane),
            args.no_skip_delay_on_init,
        )
        try:
            base_text = args.base.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            raise CounterError(f"{args.base}: {error}") from None
        written = write(base_text, counter)
        save(written, args.out)
    except CounterError as error:
        print(f"sampled_counter: {error}", file=sys.stderr)
        return 1
    summary = {
        "stages": written.stages,
        "graph": "graph.oce",
        "mutants": [
            {
                "path": f"mutants/{mutant.name}.cxf.jsonld",
                "description": mutant.description,
                "caught_by": mutant.caught_by,
            }
            for mutant in written.mutants
        ],
    }
    print(json.dumps(summary, indent=2))
    return 0


def save(written: Written, out: Path) -> None:
    """Write `graph.oce` and `mutants/` as the folder `out`, which must not exist or be empty.

    The files go to a new folder beside `out`, which is then renamed, so `out` never holds a
    partial set or a file of an earlier run. A file system error is a `CounterError`.
    """
    staging = None
    try:
        if out.is_symlink() or out.exists() and (not out.is_dir() or any(out.iterdir())):
            raise CounterError(f"{out}: the output must not exist or be an empty folder")
        out.parent.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=f".{out.name}.", dir=out.parent))
        (staging / "mutants").mkdir()
        (staging / "graph.oce").write_text(written.graph, encoding="utf-8")
        for mutant in written.mutants:
            (staging / "mutants" / f"{mutant.name}.oce").write_text(mutant.text, encoding="utf-8")
        if out.exists():
            out.rmdir()
        os.rename(staging, out)
        staging = None
    except OSError as error:
        raise CounterError(f"{out}: cannot write the output: {error}") from None
    finally:
        if staging is not None:
            shutil.rmtree(staging, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())

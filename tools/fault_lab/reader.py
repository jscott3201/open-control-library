"""Read a case file and its label file of the fault lab, and say what may be seen at a time.

`docs/design/fault-lab-cases-labels-and-scores.md` defines the two files. Its section 10 has the
bounds and the errors that this module enforces.

    case = read_case("late-team-left.case.json")
    labels = read_labels("late-team-left.labels.json", case)
    view = seen_at(case, 12000)

A case file comes from outside. The reader opens the file it is given, if it is a regular file, and
nothing that the file names: no plant, dataset, weather or address. It looks at the size before it
parses, and at the nesting before the parser recurses. It stops at the first problem with a
`CaseError`: one of the names in `ERRORS`, the JSON Pointer of the field, and what was expected. A
field that is missing has the pointer it would have. Besides the two files it reads the library's
point dictionaries, for units, and the time zone data of the machine.
"""

from __future__ import annotations

import copy
import functools
import hashlib
import json
import math
import os
import re
import stat
import zoneinfo
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, NamedTuple, NoReturn

from tools.point_resolution import (
    POINT_NAME,
    load_point_corpus,
    object_without_duplicates,
    reject_nonfinite,
)

ROOT = Path(__file__).resolve().parents[2]
CASE_SCHEMA = "ocl/fault-case/v1"
LABELS_SCHEMA = "ocl/case-labels/v1"
ERRORS = (
    "cannot-read", "file-too-large", "too-many", "not-json",
    "wrong-schema", "unknown-field", "missing-field", "not-allowed",
    "plant-identity", "label-in-case", "names-a-rule", "names-a-person",
    "no-place-to-act", "overlapping-faults", "missing-unit", "unknown-unit",
    "bad-value", "bad-interval", "duplicate-id", "unknown-reference",
    "digest-mismatch", "label-conflict", "judgement-conflict",
)

# Bounds (section 10 of the note).
MAX_BYTES = 1024 * 1024
MAX_LEVELS = 8
MAX_ITEMS = 64
MAX_CHANGES = 256
MAX_LINES = 1_000
MAX_INTERVALS = 4_096
MAX_NAME = 64
MAX_TEXT = 200
MAX_SENTENCE = 500
MAX_DURATION_S = 366 * 86_400
MAX_STEP_S = 3_600
MAX_FRAMES = 600_000
MAX_AWAY_S = 3_650 * 86_400
MAX_SEED = 2**32 - 1
MAX_NUMBER = 1e9

# Units (section 2). The design values of three rules need the last ones.
PLAIN_UNITS = ("bool", "1", "%", "°C", "K", "Pa", "kPa", "L/s", "kW", "tons", "s", "ppm")
DESIGN_UNITS = ("kW/ton", "kW/ton per °C", "kW/ton per %", "1/°C", "1/%")
UNITS = (*PLAIN_UNITS, *(f"{unit}/h" for unit in PLAIN_UNITS), *DESIGN_UNITS)

# Roles (section 3). A later role is one more word here and in the two schemas.
ROLES = (
    "building_schedule", "site_record", "tenant_contact", "operator", "technician",
    "booking_system", "control_system", "weather_service", "example",
)
PEOPLE = ("person", "reviewer")
MODEL = "model"


class Size(NamedTuple):
    """The size of a kind of fault: its unit, or how the unit follows from that of the part; and
    the range of its value."""

    unit: str
    low: float = -MAX_NUMBER
    high: float = MAX_NUMBER


SAME = "the unit of the part"
DIFFERENCE = "the unit of the part, or K for a temperature"
RATE = "that unit for each hour"
_PERCENT = Size("%", 0, 100)
# acts_on -> kind -> its size, or None for a kind that has none (section 2).
KINDS: dict[str, dict[str, Size | None]] = {
    "actuator": {
        "stuck": _PERCENT, "limited": _PERCENT, "leaking": _PERCENT, "slow": Size("s", 0),
    },
    "sensor": {
        "bias": Size(DIFFERENCE), "drift": Size(RATE), "frozen": None,
        "noise": Size(DIFFERENCE, 0), "dropout": None, "wrong_state": Size("bool"),
    },
    "component": {"fouled": _PERCENT, "lost_capacity": _PERCENT, "stopped": None},
    "control": {
        "overridden": Size(SAME), "wrong_schedule": None, "wrong_setpoint": Size(DIFFERENCE),
        "hunting": Size("1", 0),
    },
    "supply": {"wrong_temperature": Size("K")},
}
ALL_KINDS = tuple(kind for kinds in KINDS.values() for kind in kinds)
ALL_POINTS = "all_points"
SEERS = ("controller", "recorder")
DROPOUT_FORMS = ("no_answer", "fault_flag")

# The forms of a fact and their keys (section 1): this table and `_check_fact` are the only places
# in the code that know them. jscott3201/open-control-library#383 may still rename them.
FACT_POINT = ("point",)
FACT_TABLE = ("by", "by_unit", "table", "unit")
FACT_VALUE = ("value", "unit")

# What a line of context has besides `id`, `kind`, `known_from_s` and `replaces` (section 3).
PERIOD = ("area", "from_s", "to_s", "by")
CONTEXT_KINDS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {  # kind -> needed, optional
    "note": (("says",), ("by",)),
    "schedule": (PERIOD, ("says",)),
    "booking": (PERIOD, ("says",)),
    "calendar_exception": ((*PERIOD, "occupied"), ("says",)),
    "hold": (PERIOD, ("says", "occupied")),
    "override": (PERIOD, ("says", "occupied")),
}
NOT_STATED = "not stated"

# question -> its answers, and the reasons to ask (section 4).
RAISE, APPLY = "raise_finding", "apply_offered_fix"
QUESTIONS = {
    RAISE: (("raise", "ask", "leave_alone"), ("missing_fact",)),
    APPLY: (("apply", "ask", "leave_alone"), ("missing_fact", "needs_permission")),
}
STATES = ("present", "absent", "unknown")
# basis -> the kind of source it belongs to, or None for both.
BASES = {"injected": "simulated", "dataset": "recorded", "reviewed": None}
SYMPTOM = ("visible", "measure", "healthy", "faulted", "unit")

# The keys of `source` for each kind: needed, optional.
SOURCES = {
    "simulated": (
        ("kind", "plant", "weather"),
        ("plant_digest", "plant_version", "weather_digest", "warmup_s", "seed"),
    ),
    "recorded": (("kind", "dataset", "version", "file_digest", "licence", "measured"), ()),
}

LABEL_KEYS = ("fault", "state", "basis", "symptom", "judgements")
RULE_FAMILIES = (
    "AHU", "CHW", "ERV", "FCU", "FPB", "HP", "HW", "HX", "PMP", "RTU", "SYS", "TOWER", "VAV", "VFD",
)
_FAMILY = "|".join(RULE_FAMILIES)
# Between the family and the number of a rule id: a space, an underscore, any hyphen, dash or minus.
_MARK = r"[ _\-\u2010-\u2015\u2043\u2212\ufe58\ufe63\uff0d]"
# A rule id. In small letters only one that begins with 0, because `vav-2101` is a unit's name.
_RULE_ID = re.compile(
    rf"(?<![A-Za-z0-9])(?:(?:{_FAMILY}){_MARK}[0-9]{{4}}|(?i:{_FAMILY}){_MARK}0[0-9]{{3}})(?![0-9])"
)
_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_FACT = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*")
_CLASS = re.compile(r"[A-Z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)*")
_EQUIPMENT_CLASS = re.compile(rf"(?:brick|oco):{_CLASS.pattern}")
_POINT = re.compile(POINT_NAME)
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
_DATASET = re.compile(r"(?:https?://|(?:doi:)?10\.[0-9]{4,9}/)[^\s\\]+")
# A path, not a name: from a root, a home or a drive, a backslash, an empty, `.` or `..` part.
_PATH = re.compile(r"^[/~]|\\|:/|(?:^|/)\.{0,2}(?:/|$)")
_LOCAL_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}")
_NUMBERED = r"-[1-9][0-9]*"
_ROLE = re.compile(rf"(?:{'|'.join(ROLES)})|(?:{'|'.join(PEOPLE)}){_NUMBERED}")
_LABEL_ROLE = re.compile(rf"{_ROLE.pattern}|{MODEL}{_NUMBERED}")


class CaseError(ValueError):
    """A case or label file is refused: `name` from `ERRORS`, the `pointer` of the field and what
    was `expected`. `file` is the file's name, never its path."""

    def __init__(self, name: str, pointer: str, expected: str, file: str = "") -> None:
        super().__init__(name, pointer, expected, file)
        self.name, self.pointer, self.expected, self.file = name, pointer, expected, file

    def __str__(self) -> str:
        place = f"at {_shown(self.pointer)}" if self.pointer else "in the file as a whole"
        return f"{_shown(self.file)}: {self.name} {place}: expected {_shown(self.expected, 400)}"


@dataclass(frozen=True)
class Case:
    """A case file that passed every check. `document` is the file's content, with one addition: a
    `hold` or `override` that leaves out `occupied` has `NOT_STATED` there. `digest` is that of the
    file's bytes, as a label file carries it."""

    document: dict[str, Any]
    digest: str


@dataclass(frozen=True)
class Labels:
    """A label file that passed every check, and belongs to the case it was read with."""

    document: dict[str, Any]
    digest: str


def read_case(path: str | Path) -> Case:
    """Read `<id>.case.json`, or raise a `CaseError`."""
    document, digest, file = _load(path)
    try:
        _check_case(document)
        _check_file_name(file, document["id"], ".case.json", "/id")
    except CaseError as error:
        raise CaseError(error.name, error.pointer, error.expected, file) from None
    for line in document.get("context", ()):
        if "occupied" in CONTEXT_KINDS[line["kind"]][1]:
            line.setdefault("occupied", NOT_STATED)
    return Case(document, digest)


def read_labels(path: str | Path, case: Case) -> Labels:
    """Read `<id>.labels.json`, the answers to `case`, or raise a `CaseError`."""
    document, digest, file = _load(path)
    try:
        _check_labels(document, case)
        _check_file_name(file, document["case"], ".labels.json", "/case")
    except CaseError as error:
        raise CaseError(error.name, error.pointer, error.expected, file) from None
    return Labels(document, digest)


def seen_at(case: Case, t_s: int) -> dict[str, Any]:
    """What a rule, an agent or a person under test may see `t_s` seconds into the case.

    The clock, the equipment, the lines of context that are known by then, each with `in_force`,
    and the offered fix, or None while none is on offer. A line that another visible line replaces
    is there and is not in force.

    Nothing here is taken from a fault, `readings`, the title, the id or the source, nor from a line
    or a fix that cannot be seen yet: they give the answer away. But the ids are those of the file,
    and they can hint. When its lines are numbered in the order of the file, a `c3` that is known
    before `c2` leaves a gap, and the gap shows that there is another line. The view is a copy.
    """
    clock = case.document["clock"]
    if type(t_s) is not int or not 0 <= t_s < clock["duration_s"]:
        raise ValueError(f"t_s: expected whole seconds from 0, below {clock['duration_s']}")
    known = [
        line for line in case.document.get("context", ())
        if line["known_from_s"] is not None and line["known_from_s"] <= t_s
    ]
    replaced = {line.get("replaces") for line in known}
    return copy.deepcopy({
        "clock": clock,
        "equipment": case.document["equipment"],
        "context": [{**line, "in_force": line["id"] not in replaced} for line in known],
        "offered_fix": _fix_on_offer(case.document, t_s),
    })


def _fix_on_offer(document: dict[str, Any], t_s: int) -> dict[str, Any] | None:
    fix = document.get("offered_fix")
    return fix if fix is not None and fix["offered_from_s"] <= t_s < fix["until_s"] else None


# ── From bytes to a JSON object ──────────────────────────────────────────────────────────────


def _load(path: str | Path) -> tuple[dict[str, Any], str, str]:
    """The object in the file, the digest of its bytes, and the file's name."""
    path = Path(path)
    try:
        with open(path, "rb", opener=_open_file) as handle:
            data = handle.read(MAX_BYTES + 1)
    except (OSError, ValueError):  # ValueError: the path has a NUL or half a surrogate pair
        raise CaseError("cannot-read", "", "a file that can be read", path.name) from None
    if len(data) > MAX_BYTES:
        raise CaseError("file-too-large", "", f"at most {MAX_BYTES} bytes", path.name)
    try:
        text = data.decode("utf-8")
        _check_nesting(text)
        document = json.loads(
            text,
            object_pairs_hook=object_without_duplicates,
            parse_constant=reject_nonfinite,
            parse_int=_integer,
        )
    except ValueError as error:
        found = _shown(str(error))
        raise CaseError("not-json", "", f"JSON in UTF-8, but {found}", path.name) from None
    if not isinstance(document, dict):
        raise CaseError("not-json", "", "a JSON object", path.name)
    return document, "sha256:" + hashlib.sha256(data).hexdigest(), path.name


def _open_file(path: str, flags: int) -> int:
    """A descriptor of a regular file. Without O_NONBLOCK a pipe would wait here for a writer."""
    descriptor = os.open(path, flags | os.O_NONBLOCK)
    if not stat.S_ISREG(os.fstat(descriptor).st_mode):
        os.close(descriptor)
        raise OSError("not a regular file")
    return descriptor


def _check_nesting(text: str) -> None:
    """Refuse text that nests too deeply. The parser recurses, so this looks first."""
    level, quoted, escaped = 0, False, False
    for character in text:
        if quoted:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                quoted = False
        elif character == '"':
            quoted = True
        elif character in "[{":
            level += 1
            if level > MAX_LEVELS:
                raise ValueError(f"it has more than {MAX_LEVELS} levels")
        elif character in "]}":
            level -= 1


def _integer(digits: str) -> int | float:
    """An integer; a very long one as a float, which no field accepts, because it is out of range
    and Python refuses to convert its digits."""
    return int(digits) if len(digits) < 20 else float(digits)


def _shown(text: str, limit: int = 200) -> str:
    """`text` for a message: on one line, in printable characters, and not too long."""
    text = text if len(text) <= limit else text[:limit] + "…"
    return text if text.isprintable() else ascii(text)


def _check_file_name(file: str, name: str, ending: str, at: str) -> None:
    if file != name + ending:
        _fail("bad-value", at, f"the file's name without {ending}")


# ── One field ────────────────────────────────────────────────────────────────────────────────


def _fail(name: str, at: str, expected: str) -> NoReturn:
    raise CaseError(name, at, expected)


def _at(at: str, key: str | int) -> str:
    """The JSON Pointer of `key` in the object or list at `at`."""
    return f"{at}/{str(key).replace('~', '~0').replace('/', '~1')}"


def _pointer(path: tuple[str | int, ...]) -> str:
    return functools.reduce(_at, path, "")


def _has_long_key(value: dict[str, Any]) -> bool:
    """Whether a key is above `MAX_NAME`, which no field and no fact is. The error for it has the
    pointer of the object that holds the key, so that no pointer becomes long."""
    return any(len(key) > MAX_NAME for key in value)


_SHORT_KEYS = f"field names of at most {MAX_NAME} characters"


def _check_keys(
    value: Any, at: str, needed: tuple[str, ...], optional: tuple[str, ...] = (),
    elsewhere: tuple[str, ...] = (), missing: dict[str, str] | None = None,
) -> None:
    """An object with these keys. `elsewhere` are keys that the format knows in another place, and
    `missing` has the errors for needed keys whose absence has a name of its own."""
    if not isinstance(value, dict):
        _fail("bad-value", at, "an object")
    if _has_long_key(value):
        _fail("unknown-field", at, _SHORT_KEYS)
    for key in value:
        if key in needed or key in optional:
            continue
        if key in elsewhere:
            _fail("not-allowed", _at(at, key), "no such field here")
        _fail("unknown-field", _at(at, key), f"one of {', '.join((*needed, *optional))}")
    for key in needed:
        if key not in value:
            _fail((missing or {}).get(key, "missing-field"), _at(at, key), f"the field {key}")


def _list(value: Any, at: str, most: int, least: int = 0) -> list[Any]:
    if not isinstance(value, list) or len(value) < least:
        _fail("bad-value", at, f"a list with {least} items or more")
    if len(value) > most:
        _fail("too-many", at, f"at most {most} items")
    return value


def _text(value: Any, at: str, most: int = MAX_TEXT) -> str:
    if (
        not isinstance(value, str) or not value.strip() or len(value) > most
        or not value.isprintable()
    ):
        _fail("bad-value", at, f"one line of 1 to {most} printable characters")
    return value


def _match(value: Any, at: str, pattern: re.Pattern[str], what: str, most: int = MAX_NAME) -> str:
    if not isinstance(value, str) or len(value) > most or not pattern.fullmatch(value):
        _fail("bad-value", at, f"{what}, at most {most} characters")
    return value


def _id(value: Any, at: str) -> str:
    return _match(value, at, _ID, "lower-case letters, digits and single hyphens")


def _digest(value: Any, at: str) -> str:
    return _match(value, at, _DIGEST, "sha256: and 64 lower-case hex digits", 71)


def _point(value: Any, at: str) -> str:
    return _match(value, at, _POINT, "the point's dictionary name")


def _name_not_path(value: Any, at: str) -> str:
    if _PATH.search(_text(value, at, MAX_NAME)):
        _fail("bad-value", at, "a name, never a path")
    return value


def _role(value: Any, at: str, roles: re.Pattern[str] = _ROLE) -> str:
    if not isinstance(value, str) or len(value) > MAX_NAME or not roles.fullmatch(value):
        numbered = (*PEOPLE, MODEL) if roles is _LABEL_ROLE else PEOPLE
        numbers = ", ".join(f"{word}-<n>" for word in numbered)
        _fail("names-a-person", at, f"a role: {', '.join(ROLES)}, {numbers}")
    return value


def _choice(value: Any, at: str, choices: Any) -> str:
    if not isinstance(value, str) or value not in choices:
        _fail("bad-value", at, f"one of {', '.join(choices)}")
    return value


def _flag(value: Any, at: str) -> bool:
    if not isinstance(value, bool):
        _fail("bad-value", at, "true or false")
    return value


def _whole(value: Any, at: str, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        _fail("bad-value", at, f"a whole number from {low} to {high}")
    return value


def _seconds(value: Any, at: str) -> int:
    return _whole(value, at, -MAX_AWAY_S, MAX_AWAY_S)


def _number(value: Any, at: str, low: float = -MAX_NUMBER, high: float = MAX_NUMBER) -> float:
    if (
        isinstance(value, bool) or not isinstance(value, (int, float))
        or not low <= value <= high
    ):
        _fail("bad-value", at, f"a number from {low:.10g} to {high:.10g}")
    return value


def _interval(
    item: dict[str, Any], at: str, first: int = -MAX_AWAY_S, last: int = MAX_AWAY_S
) -> tuple[int, int]:
    """`from_s` and `to_s`, with `last` for an end that is null."""
    start = _seconds(item["from_s"], _at(at, "from_s"))
    if not first <= start < last:
        _fail("bad-interval", _at(at, "from_s"), f"a start from {first}, below {last}")
    if item["to_s"] is None:
        return start, last
    end = _seconds(item["to_s"], _at(at, "to_s"))
    if not start < end <= last:
        _fail("bad-interval", _at(at, "to_s"), f"an end after {start} and at most {last}, or null")
    return start, end


def _unit(value: Any, at: str, allowed: Any = UNITS) -> str:
    if value not in UNITS:
        _fail("unknown-unit", at, f"one of {', '.join(UNITS)}")
    if value not in allowed:
        _fail("bad-value", at, f"the unit {' or '.join(sorted(allowed))}")
    return value


def _quantity(value: Any, at: str, allowed: Any = UNITS, low: float = -MAX_NUMBER,
              high: float = MAX_NUMBER) -> None:
    """A `value` with its `unit`: true or false with `bool`, and otherwise a number."""
    _check_keys(value, at, ("value", "unit"), missing={"unit": "missing-unit"})
    if _unit(value["unit"], _at(at, "unit"), allowed) == "bool":
        if not isinstance(value["value"], bool):
            _fail("bad-value", _at(at, "value"), "true or false, because the unit is bool")
    else:
        _number(value["value"], _at(at, "value"), low, high)


# ── Units of points ──────────────────────────────────────────────────────────────────────────


@functools.cache
def _dictionaries() -> tuple[tuple[str | None, dict[str, str]], ...]:
    """For each point dictionary its equipment class, and the unit of each point."""
    corpus = load_point_corpus(ROOT).require_valid()
    result = []
    for path, dictionary in corpus.dictionaries.items():
        owner = dictionary.document["equipment_class"]
        units = {
            name: "°C" if record["unit"] == "degC" else record["unit"]
            for source in (path, *dictionary.imports)
            for name, record in corpus.dictionaries[source].points.items()
        }
        result.append((owner and f"{owner['ontology']}:{owner['name']}", units))
    return tuple(result)


def _dictionary_units(point: str, classes: set[str]) -> set[str]:
    """The units of `point` in the dictionaries of these equipment classes, or else in any; empty
    when no dictionary has it."""
    found = [(owner, units[point]) for owner, units in _dictionaries() if point in units]
    return {unit for owner, unit in found if owner in classes} or {unit for _, unit in found}


def _units_of(point: str, classes: set[str]) -> set[str]:
    """The units that a reading of `point` can have. The dictionary says it. A point without one,
    or with `varies`, takes any, and the case gives that of the real sensor."""
    units = _dictionary_units(point, classes)
    return units if units and "varies" not in units else set(PLAIN_UNITS)


def _number_units(point: str, at: str, classes: set[str]) -> set[str]:
    """The units of `point`, which has to be a number and not a state."""
    units = _units_of(point, classes) - {"bool"}
    if not units:
        _fail("bad-value", at, "a point that is a number")
    return units


def _differences(units: set[str]) -> set[str]:
    """The units of a difference between two readings."""
    return {"K" if unit == "°C" else unit for unit in units if unit != "bool"}


def _size_units(size: Size, units: set[str]) -> set[str]:
    """The units that a size can have on a part whose readings have one of `units`."""
    if size.unit == SAME:
        return units
    if size.unit == DIFFERENCE:
        return _differences(units)
    if size.unit == RATE:
        return {f"{unit}/h" for unit in _differences(units)}
    return {size.unit}


# ── The case ─────────────────────────────────────────────────────────────────────────────────


def _check_case(case: dict[str, Any]) -> None:
    _check_schema(case, CASE_SCHEMA)
    _check_gives_nothing_away(case)
    _check_keys(
        case, "", ("schema", "id", "title", "source", "clock", "equipment", "faults"),
        ("readings", "context", "offered_fix"),
    )
    _id(case["id"], "/id")
    _text(case["title"], "/title")
    simulated = _check_source(case["source"], "/source")
    duration_s = _check_clock(case["clock"], "/clock")
    classes = _check_equipment(case["equipment"], "/equipment")
    _check_faults(case["faults"], "/faults", classes, simulated, duration_s)
    if "readings" in case:
        if not simulated:
            _fail("not-allowed", "/readings", "no readings in a recorded case")
        _check_readings(case["readings"], "/readings", set(classes.values()))
    if "context" in case:
        _check_context(case["context"], "/context")
    if "offered_fix" in case:
        _check_fix(case["offered_fix"], "/offered_fix", classes, duration_s)


def _check_schema(document: dict[str, Any], schema: str) -> None:
    if document.get("schema") != schema:
        _fail("wrong-schema", "/schema", schema)


def _check_gives_nothing_away(value: Any, path: tuple[str | int, ...] = ()) -> None:
    """No key of a label file, and no rule id in any key or text.

    This walks the whole file before any list in it is counted. So it builds a pointer only for an
    error, and it looks at the length of every key of an object before it goes down.
    """
    if isinstance(value, str):
        if _RULE_ID.search(value):
            _fail("names-a-rule", _pointer(path),
                  "no rule id, because a case names faults and never a rule")
    elif isinstance(value, dict):
        if _has_long_key(value):
            _fail("unknown-field", _pointer(path), _SHORT_KEYS)
        for key, item in value.items():
            if key in LABEL_KEYS:
                _fail("label-in-case", _pointer((*path, key)),
                      "no answer in a case; it belongs to the labels")
            _check_gives_nothing_away(key, (*path, key))
            _check_gives_nothing_away(item, (*path, key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _check_gives_nothing_away(item, (*path, index))


def _check_source(source: Any, at: str) -> bool:
    """Whether the case is simulated."""
    every = tuple(dict.fromkeys(key for keys in SOURCES.values() for part in keys for key in part))
    _check_keys(source, at, ("kind",), every)
    kind = _choice(source["kind"], _at(at, "kind"), SOURCES)
    _check_keys(source, at, *SOURCES[kind], elsewhere=every)
    if kind == "recorded":
        _match(source["dataset"], _at(at, "dataset"), _DATASET, "a DOI or a web address", MAX_TEXT)
        _text(source["version"], _at(at, "version"))
        _digest(source["file_digest"], _at(at, "file_digest"))
        _text(source["licence"], _at(at, "licence"))
        _flag(source["measured"], _at(at, "measured"))
        return False
    _name_not_path(source["plant"], _at(at, "plant"))
    if ("plant_digest" in source) == ("plant_version" in source):
        _fail("plant-identity", at, "exactly one of plant_digest and plant_version")
    if "plant_digest" in source:
        _digest(source["plant_digest"], _at(at, "plant_digest"))
    else:
        _text(source["plant_version"], _at(at, "plant_version"))
    _name_not_path(source["weather"], _at(at, "weather"))
    if "weather_digest" in source:
        _digest(source["weather_digest"], _at(at, "weather_digest"))
    if "warmup_s" in source:
        _whole(source["warmup_s"], _at(at, "warmup_s"), 0, MAX_DURATION_S)
    if "seed" in source:
        _whole(source["seed"], _at(at, "seed"), 0, MAX_SEED)
    return True


def _check_clock(clock: Any, at: str) -> int:
    """The length of the case in seconds."""
    _check_keys(clock, at, ("start", "timezone", "duration_s", "step_s"))
    zone = clock["timezone"]
    if not isinstance(zone, str) or zone not in _time_zones():
        _fail("bad-value", _at(at, "timezone"), "an IANA time zone, such as America/Chicago")
    start = clock["start"]
    if not isinstance(start, str) or not _exists_once(start, zoneinfo.ZoneInfo(zone)):
        _fail("bad-value", _at(at, "start"),
              f"YYYY-MM-DDTHH:MM:SS, a local time that exists exactly once in {zone}")
    step_s = _whole(clock["step_s"], _at(at, "step_s"), 1, MAX_STEP_S)
    duration_s = _whole(clock["duration_s"], _at(at, "duration_s"), 1, MAX_DURATION_S)
    if duration_s % step_s:
        _fail("bad-value", _at(at, "duration_s"), f"a multiple of step_s, {step_s}")
    if duration_s // step_s > MAX_FRAMES:
        _fail("too-many", _at(at, "duration_s"), f"at most {MAX_FRAMES} frames of step_s")
    return duration_s


@functools.cache
def _time_zones() -> frozenset[str]:
    """The zones this machine has data for. Only these names reach the time zone files, so that a
    name in a case is never a path."""
    zones = zoneinfo.available_timezones() - {"Factory", "localtime"}
    if not zones:
        raise RuntimeError("this machine has no time zone data; install its tzdata package")
    return frozenset(zones)


def _exists_once(text: str, zone: zoneinfo.ZoneInfo) -> bool:
    """Whether `text` is a local time that clocks in `zone` show exactly once. The clock changes
    around a time that is skipped or shown twice, so its two readings have different offsets."""
    if not _LOCAL_TIME.fullmatch(text):
        return False
    try:
        local = datetime.strptime(text, "%Y-%m-%dT%H:%M:%S")
        for away in (-MAX_AWAY_S, MAX_AWAY_S):  # every time of the case is a date, too
            local + timedelta(seconds=away)
    except (ValueError, OverflowError):
        return False
    first, second = (local.replace(tzinfo=zone, fold=fold).utcoffset() for fold in (0, 1))
    return first == second


def _check_equipment(equipment: Any, at: str) -> dict[str, str]:
    """The class of each item, by its id."""
    classes: dict[str, str] = {}
    for index, item in enumerate(_list(equipment, at, MAX_ITEMS, least=1)):
        here = _at(at, index)
        _check_keys(item, here, ("id", "class"), ("serves", "facts"))
        _check_new(_id(item["id"], _at(here, "id")), _at(here, "id"), classes)
        classes[item["id"]] = _match(
            item["class"], _at(here, "class"), _EQUIPMENT_CLASS, "brick: or oco: and a class name"
        )
        serves = _at(here, "serves")
        for place, area in enumerate(_list(item.get("serves", []), serves, MAX_ITEMS)):
            _text(area, _at(serves, place), MAX_NAME)
        facts = item.get("facts", {})
        if not isinstance(facts, dict):
            _fail("bad-value", _at(here, "facts"), "an object")
        if len(facts) > MAX_ITEMS:
            _fail("too-many", _at(here, "facts"), f"at most {MAX_ITEMS} facts")
        for name, fact in facts.items():
            place = _at(_at(here, "facts"), name)
            _match(name, place, _FACT, "lower-case words joined by single underscores")
            _check_fact(fact, place, {item["class"]})
    return classes


def _check_new(value: str, at: str, seen: Any) -> None:
    if value in seen:
        _fail("duplicate-id", at, "one that is not used before in this list")


def _check_fact(fact: Any, at: str, classes: set[str]) -> None:
    """A design value of a unit: a point, a table over the readings of a point, or one value."""
    if not isinstance(fact, dict):
        _fail("bad-value", at, "an object")
    if "point" in fact:
        _check_keys(fact, at, FACT_POINT, elsewhere=(*FACT_TABLE, *FACT_VALUE))
        if not _dictionary_units(_point(fact["point"], _at(at, "point")), classes):
            _fail("unknown-reference", _at(at, "point"), "a point of a dictionary, for its unit")
    elif any(key in fact for key in ("by", "by_unit", "table")):
        _check_keys(fact, at, FACT_TABLE, elsewhere=FACT_VALUE,
                    missing={"by_unit": "missing-unit", "unit": "missing-unit"})
        by = _point(fact["by"], _at(at, "by"))
        _unit(fact["by_unit"], _at(at, "by_unit"), _number_units(by, _at(at, "by"), classes))
        _unit(fact["unit"], _at(at, "unit"), set(UNITS) - {"bool"})
        before = -math.inf
        for index, row in enumerate(_list(fact["table"], _at(at, "table"), MAX_ITEMS, least=2)):
            here = _at(_at(at, "table"), index)
            reading, value = _list(row, here, 2, least=2)
            if _number(reading, _at(here, 0)) <= before:
                _fail("bad-value", _at(here, 0), f"a reading above {before}, the one before")
            before = reading
            _number(value, _at(here, 1))
    else:
        _quantity(fact, at)


def _check_listed(equipment: Any, at: str, classes: dict[str, str]) -> str:
    if not isinstance(equipment, str) or equipment not in classes:
        _fail("no-place-to-act", at, "the id of an equipment item of the case")
    return equipment


def _check_faults(
    faults: Any, at: str, classes: dict[str, str], simulated: bool, duration_s: int
) -> None:
    ids: set[str] = set()
    earlier: list[tuple[str, str, bool, int, int]] = []
    for index, fault in enumerate(_list(faults, at, MAX_ITEMS)):
        here = _at(at, index)
        _check_keys(
            fault, here, ("id", "equipment", "part", "acts_on", "kind", "from_s", "to_s"),
            ("size", "stated_as", "seen_by", "form", "seed"),
            missing={"part": "no-place-to-act", "acts_on": "no-place-to-act"},
        )
        _check_new(_id(fault["id"], _at(here, "id")), _at(here, "id"), ids)
        ids.add(fault["id"])
        equipment = _check_listed(fault["equipment"], _at(here, "equipment"), classes)
        _check_fault_kind(fault, here, classes[equipment], simulated)
        start, end = _interval(fault, here, 0, duration_s)
        part, sensor = fault["part"], fault["acts_on"] == "sensor"
        for other, its_part, its_sensor, its_start, its_end in earlier:
            # A dropout of all points acts on each sensor of the item.
            shared = part == its_part or (sensor and its_sensor and ALL_POINTS in (part, its_part))
            if equipment == other and shared and start < its_end and its_start < end:
                _fail("overlapping-faults", here, f"one fault at a time on {part} of {equipment}")
        earlier.append((equipment, part, sensor, start, end))


def _check_fault_kind(fault: dict[str, Any], at: str, owner: str, simulated: bool) -> None:
    """The part, the kind, and the fields that depend on them."""
    acts_on = _choice(fault["acts_on"], _at(at, "acts_on"), KINDS)
    kind, kinds = _choice(fault["kind"], _at(at, "kind"), ALL_KINDS), KINDS[acts_on]
    if kind not in kinds:
        _fail("no-place-to-act", _at(at, "kind"), f"on {acts_on} one of {', '.join(kinds)}")
    size = kinds[kind]
    part = _at(at, "part")
    units = set(PLAIN_UNITS)
    if fault["part"] == ALL_POINTS:
        if kind != "dropout":
            _fail("no-place-to-act", part, f"one part, because only a dropout has {ALL_POINTS}")
    elif acts_on in ("sensor", "control"):
        units = _units_of(_point(fault["part"], part), {owner})
    else:
        _match(fault["part"], part, _CLASS, "a Brick class name without its prefix")
    if size is None and "size" in fault:
        _fail("not-allowed", _at(at, "size"), f"no size, because {kind} has none")
    if simulated and "stated_as" in fault:
        _fail("not-allowed", _at(at, "stated_as"), "stated_as only in a recorded case")
    if "stated_as" in fault:
        _text(fault["stated_as"], _at(at, "stated_as"))
    if size is not None:
        allowed = _size_units(size, units)
        if not allowed or (kind == "wrong_state" and "bool" not in units):
            state = "a state" if kind == "wrong_state" else "a number"
            _fail("no-place-to-act", part, f"a point that is {state}, for {kind}")
        if "size" in fault:
            _quantity(fault["size"], _at(at, "size"), allowed, size.low, size.high)
        elif "stated_as" not in fault:
            or_words = "" if simulated else ", or stated_as with the words of the dataset"
            _fail("missing-field", _at(at, "size"), f"a size{or_words}")
    _check_seen_by(fault, at, acts_on, simulated)
    for field, of_kind in (("form", "dropout"), ("seed", "noise")):
        if field in fault and kind != of_kind:
            _fail("not-allowed", _at(at, field), f"{field} only for {of_kind}")
    if kind == "dropout":
        _choice(fault.get("form"), _at(at, "form"), DROPOUT_FORMS)
    if kind == "noise":
        _whole(fault.get("seed"), _at(at, "seed"), 0, MAX_SEED)


def _check_seen_by(fault: dict[str, Any], at: str, acts_on: str, simulated: bool) -> None:
    at = _at(at, "seen_by")
    if "seen_by" not in fault:
        if acts_on == "sensor" and simulated:
            _fail("no-place-to-act", at, f"who reads the wrong value: {', '.join(SEERS)} or both")
        return
    if acts_on != "sensor":
        _fail("not-allowed", at, "seen_by only for a sensor")
    seers = _list(fault["seen_by"], at, len(SEERS), least=1)
    for index, seer in enumerate(seers):
        _check_new(_choice(seer, _at(at, index), SEERS), _at(at, index), seers[:index])


def _check_readings(readings: Any, at: str, classes: set[str]) -> None:
    _check_keys(readings, at, ("changes",), ("seed",))
    if "seed" in readings:
        _whole(readings["seed"], _at(at, "seed"), 0, MAX_SEED)
    points: set[str] = set()
    for index, change in enumerate(_list(readings["changes"], _at(at, "changes"), MAX_CHANGES)):
        here = _at(_at(at, "changes"), index)
        _check_keys(change, here, ("point", "unit"), ("noise_sd", "offset"),
                    missing={"unit": "missing-unit"})
        point = _point(change["point"], _at(here, "point"))
        _check_new(point, _at(here, "point"), points)
        points.add(point)
        units = _number_units(point, _at(here, "point"), classes)
        _unit(change["unit"], _at(here, "unit"), _differences(units))
        if "noise_sd" not in change and "offset" not in change:
            _fail("missing-field", _at(here, "offset"), "noise_sd, offset or both")
        if "offset" in change:
            _number(change["offset"], _at(here, "offset"))
        if "noise_sd" in change:
            _number(change["noise_sd"], _at(here, "noise_sd"), 0)
            if "seed" not in readings:
                _fail("bad-value", _at(at, "seed"), "a seed, because a change has noise")


def _check_context(context: Any, at: str) -> None:
    known: dict[str, float] = {}
    lines = _list(context, at, MAX_LINES)
    every = tuple(
        dict.fromkeys(key for keys in CONTEXT_KINDS.values() for part in keys for key in part)
    )
    for index, line in enumerate(lines):
        here = _at(at, index)
        _check_keys(line, here, ("id", "kind"), ("known_from_s", "replaces", *every))
        needed, optional = CONTEXT_KINDS[_choice(line["kind"], _at(here, "kind"), CONTEXT_KINDS)]
        _check_keys(line, here, ("id", "kind", "known_from_s", *needed), ("replaces", *optional),
                    elsewhere=every)
        _check_new(_id(line["id"], _at(here, "id")), _at(here, "id"), known)
        since = line["known_from_s"]
        since_s = math.inf if since is None else _seconds(since, _at(here, "known_from_s"))
        known[line["id"]] = since_s
        if "says" in line:
            _text(line["says"], _at(here, "says"), MAX_SENTENCE)
        if "by" in line:
            _role(line["by"], _at(here, "by"))
        if "area" in line:
            _text(line["area"], _at(here, "area"), MAX_NAME)
            _interval(line, here)
        if "occupied" in line:
            _flag(line["occupied"], _at(here, "occupied"))
    for index, line in enumerate(lines):
        if "replaces" in line:
            earlier = line["replaces"]
            if not isinstance(earlier, str) or not known.get(earlier, math.inf) < known[line["id"]]:
                _fail("unknown-reference", _at(_at(at, index), "replaces"),
                      "the id of a line that was known earlier")


def _check_fix(fix: Any, at: str, classes: dict[str, str], duration_s: int) -> None:
    _check_keys(fix, at, ("equipment", "point", "to", "offered_from_s", "until_s"), ("ends_s",))
    equipment = _check_listed(fix["equipment"], _at(at, "equipment"), classes)
    point = _point(fix["point"], _at(at, "point"))
    _quantity(fix["to"], _at(at, "to"), _units_of(point, {classes[equipment]}))
    offered = _seconds(fix["offered_from_s"], _at(at, "offered_from_s"))
    if not 0 <= offered < duration_s:
        _fail("bad-interval", _at(at, "offered_from_s"), f"a time from 0, below {duration_s}")
    for field in ("until_s", "ends_s"):
        if field in fix and _seconds(fix[field], _at(at, field)) <= offered:
            _fail("bad-interval", _at(at, field), f"a time after offered_from_s, {offered}")


# ── The labels ───────────────────────────────────────────────────────────────────────────────


def _check_labels(labels: dict[str, Any], case: Case) -> None:
    _check_schema(labels, LABELS_SCHEMA)
    _check_keys(labels, "", ("schema", "case", "case_digest"), ("topic", "fault", "judgements"))
    if _id(labels["case"], "/case") != case.document["id"]:
        _fail("unknown-reference", "/case", "the id of the case that these labels were read with")
    if _digest(labels["case_digest"], "/case_digest") != case.digest:
        _fail("digest-mismatch", "/case_digest", "the digest of the case file as it is now")
    if "topic" in labels:
        _text(labels["topic"], "/topic", MAX_NAME)
    if "fault" not in labels and "judgements" not in labels:
        _fail("missing-field", "/fault", "fault, judgements or both")
    if "fault" in labels:
        _check_fault_labels(labels["fault"], "/fault", case.document)
    if "judgements" in labels:
        _check_judgements(labels["judgements"], "/judgements", case.document)


def _check_fault_labels(entries: Any, at: str, case: dict[str, Any]) -> None:
    classes = {item["id"]: item["class"] for item in case["equipment"]}
    faults = {fault["id"]: fault for fault in case["faults"]}
    duration_s = case["clock"]["duration_s"]
    spans: dict[str, list[tuple[int, int, str]]] = {}  # equipment -> its intervals, with pointers
    present: dict[str, list[tuple[int, int]]] = {fault: [] for fault in faults}
    for index, entry in enumerate(_list(entries, at, MAX_INTERVALS)):
        here = _at(at, index)
        _check_keys(entry, here, ("equipment", "from_s", "to_s", "state", "basis"),
                    ("faults", "symptom"))
        equipment = _check_listed(entry["equipment"], _at(here, "equipment"), classes)
        start, end = _interval(entry, here, 0, duration_s)
        spans.setdefault(equipment, []).append((start, end, here))
        state = _choice(entry["state"], _at(here, "state"), STATES)
        belongs = BASES[_choice(entry["basis"], _at(here, "basis"), BASES)]
        if belongs not in (None, case["source"]["kind"]):
            _fail("label-conflict", _at(here, "basis"),
                  f"another basis, because {entry['basis']} belongs to a {belongs} case")
        if state != "present":
            for field in ("faults", "symptom"):
                if field in entry:
                    _fail("not-allowed", _at(here, field), f"{field} only with the state present")
            continue
        listed = entry.get("faults")
        if not listed:
            _fail("label-conflict", _at(here, "faults"), "the ids of the faults that are present")
        for place, fault in enumerate(_list(listed, _at(here, "faults"), MAX_ITEMS)):
            where = _at(_at(here, "faults"), place)
            if not isinstance(fault, str) or fault not in faults:
                _fail("unknown-reference", where, "the id of a fault of the case")
            _check_new(fault, where, listed[:place])
            if faults[fault]["equipment"] != equipment:
                _fail("label-conflict", where, f"a fault of {equipment}")
            present[fault].append((start, end))
        if "symptom" in entry:
            _check_symptom(entry["symptom"], _at(here, "symptom"))
    for intervals in spans.values():
        intervals.sort()
        for (_, end, _), (start, _, here) in zip(intervals, intervals[1:]):
            if start < end:
                _fail("label-conflict", here, "one label at a time for an equipment item")
    if case["source"]["kind"] == "simulated":
        for name, fault in faults.items():
            time = (fault["from_s"], duration_s if fault["to_s"] is None else fault["to_s"])
            if _joined(present[name]) != [time]:
                _fail("label-conflict", at, f"present with {name} from {time[0]} to {time[1]} s,"
                      " the exact time of that fault")


def _joined(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Intervals that do not overlap, with those that touch made one."""
    joined: list[tuple[int, int]] = []
    for start, end in sorted(intervals):
        if joined and joined[-1][1] == start:
            start = joined.pop()[0]
        joined.append((start, end))
    return joined


def _check_symptom(symptom: Any, at: str) -> None:
    _check_keys(symptom, at, SYMPTOM, missing=dict.fromkeys(SYMPTOM, "label-conflict"))
    _flag(symptom["visible"], _at(at, "visible"))
    _text(symptom["measure"], _at(at, "measure"))
    _unit(symptom["unit"], _at(at, "unit"), set(UNITS) - {"bool"})
    for figure in ("healthy", "faulted"):
        _number(symptom[figure], _at(at, figure))


def _check_judgements(judgements: Any, at: str, case: dict[str, Any]) -> None:
    classes = {item["id"]: item["class"] for item in case["equipment"]}
    answered: set[tuple[int, str, str]] = set()
    for index, judgement in enumerate(_list(judgements, at, MAX_LINES)):
        here = _at(at, index)
        _check_keys(
            judgement, here, ("at_s", "equipment", "question", "answer", "because", "labelled_by"),
            ("ask_for", "ask_because", "if_applied", "agreed"),
        )
        at_s = _whole(judgement["at_s"], _at(here, "at_s"), 0, case["clock"]["duration_s"] - 1)
        equipment = _check_listed(judgement["equipment"], _at(here, "equipment"), classes)
        question = _choice(judgement["question"], _at(here, "question"), QUESTIONS)
        answers, reasons = QUESTIONS[question]
        answer = _choice(judgement["answer"], _at(here, "answer"), answers)
        _text(judgement["because"], _at(here, "because"), MAX_SENTENCE)
        asks = answer == "ask"
        withheld = question == APPLY and answer != "apply"
        for field, wanted in (("ask_for", asks), ("ask_because", asks), ("if_applied", withheld)):
            if wanted and field not in judgement:
                _fail("judgement-conflict", _at(here, field), f"{field} with the answer {answer}")
            if field in judgement and not wanted:
                _fail("not-allowed", _at(here, field), f"no {field} with the answer {answer}")
        if asks:
            _text(judgement["ask_for"], _at(here, "ask_for"), MAX_SENTENCE)
            _choice(judgement["ask_because"], _at(here, "ask_because"), reasons)
        if withheld:
            _choice(judgement["if_applied"], _at(here, "if_applied"), ("harm", "needless"))
        _check_reviewers(judgement, here)
        if question == APPLY:
            fix = _fix_on_offer(case, at_s)
            if fix is None or fix["equipment"] != equipment:
                _fail("judgement-conflict", _at(here, "question"),
                      f"a question about a fix that is on offer for {equipment} at {at_s} s")
        if (at_s, equipment, question) in answered:
            _fail("judgement-conflict", here, "one answer for one item, question and time")
        answered.add((at_s, equipment, question))


def _check_reviewers(judgement: dict[str, Any], at: str) -> None:
    where = _at(at, "labelled_by")
    roles = _list(judgement["labelled_by"], where, MAX_ITEMS, least=1)
    for index, role in enumerate(roles):
        _check_new(_role(role, _at(where, index), _LABEL_ROLE), _at(where, index), roles[:index])
    people = [role for role in roles if not role.startswith(f"{MODEL}-")]
    if "agreed" in judgement and _flag(judgement["agreed"], _at(at, "agreed")) and len(people) < 2:
        _fail("judgement-conflict", _at(at, "agreed"), "two people or more in labelled_by")

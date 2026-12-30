"""The one reader of a vector receipt, the `receipt.json` that `oce verify` writes for a vector set.

Everything that judges a vector receipt gets its parts from `read_vector_receipt`, so a change of
the format at an advance of `ENGINE_PIN` is made here. The format is `docs/design/vectors.md` of the
engine, "The receipt". `witnesses.describe`, which words a failure record, is the one place outside
that names members of the format.

**Bytes first.** `load_receipt` and `decode_receipt` bound a receipt of any kind or age with
`bounded_json`, and hand over the object without a look at its members. `trees.claimed_ids` stops
there, because it reads the receipts of older commits, and so do W-15 and W-16, whose commissioning
receipt has another body.

**What the reader checks.** That the document is a vector receipt, that every member the checks
judge is there, that each object, list, name and path is one, and that each count is one: an integer
from 0 to 2^64 - 1, so neither `false` nor `0.0` is the count 0. It checks the whole shape for every
caller: W-17 does not judge `comparison`, and refuses a receipt without it.

**What it leaves to the checks.** Whether the run passed. A failed receipt has the shape of one that
passed, so the reader hands it over, and V-5, W-9 and W-17 each refuse it by its values. Three
callers read a failed receipt on purpose, through the methods named for that: W-12 and
`update_digests.failures` (`failed_scenarios`) and the simulation harness (`refused_frames` and
`failed_instants`). A status or a flag is handed over as the JSON holds it, of whatever type. So are
the members that say in which execution modes a scenario ran, because V-5 names the run that is
missing: a receipt of engine 0.13.0 or earlier has none of them. A member that no check judges is
not read, so an extra one is no finding here; V-4 compares a bundle's receipt byte for byte.
"""

from dataclasses import dataclass
from pathlib import Path

from tools.lint.bounded_json import UnreadableJson, decode_object, read_bounded

RECEIPT_SCHEMA = "oce/receipt/v1"
VECTORS_KIND = "vectors"
# The receipt of a vector set inside the engine's bounds is far below this. The largest one of a
# bundle is about 29 KB.
MAX_RECEIPT_BYTES = 64 * 1024 * 1024
# The engine writes a count from an unsigned 64-bit integer.
MAX_COUNT = 2**64 - 1


class UnreadableReceipt(ValueError):
    """The reader refuses the document. The text says why, to follow the name of the receipt."""


class OtherReceipt(UnreadableReceipt):
    """The document is a receipt of another schema or kind."""


class ReceiptShape(UnreadableReceipt):
    """The document does not have the shape of a vector receipt. `detail` ends the finding with
    the member that is not there or is no count; it is empty when another member is there and is not
    what the format puts there."""

    def __init__(self, detail: str = ""):
        self.detail = f": {detail}" if detail else ""
        super().__init__(
            f"does not have the shape of an {RECEIPT_SCHEMA} vector receipt{self.detail}"
        )


@dataclass(frozen=True)
class Run:
    """One execution of a scenario: its frame counts, None when the receipt has none, and whether
    the engine refused a frame."""

    frames: object
    refused: bool


@dataclass(frozen=True)
class Scenario:
    """`status` is the scenario's verdict, and of its Checked run. `reference_status` is the verdict
    of its Reference run, and None or `checked` None when the receipt shows no such run. `instants`
    is None when the receipt has none."""

    name: str
    status: object
    failures: list
    reference_status: object
    reference: Run
    checked: Run | None
    instants: object

    def refused_frames(self) -> int:
        """The frames that Reference execution refused, for a reader of a failed scenario."""
        return count(typed(self.reference.frames, dict), "refused")

    def failed_instants(self) -> int:
        """The instants that failed, for a reader of a failed scenario."""
        return count(typed(self.instants, dict), "failed")


@dataclass(frozen=True)
class Mutant:
    """`code` says how the mutant was caught, None when it was not. `failure` is the whole record of
    that first failure, for a finding to describe."""

    path: str
    status: object
    code: object
    failure: dict | None


@dataclass(frozen=True)
class Score:
    """The mutants of the set and how many of them a scenario caught."""

    status: object
    total: int
    caught: int
    survived: int
    entries: tuple[Mutant, ...]


@dataclass(frozen=True)
class VectorReceipt:
    """The parts of a vector receipt that the checks judge. `comparison` is `comparison.mode`,
    `scenarios_passed` the count in `totals`, `totals` is `body.totals` as the receipt holds it, and
    `mutants` None when the set lists none."""

    content_id: object
    engine_version: object
    spec_id: object
    execution_modes: object
    comparison: object
    passed: object
    status: object
    clock: object
    load_warnings_total: int
    scenarios: tuple[Scenario, ...]
    scenarios_passed: int
    totals: dict
    mutants: Score | None

    def score(self) -> Score:
        """The mutant score, for a check of a set that lists a mutant."""
        if self.mutants is None:
            raise no_member("mutants")
        return self.mutants

    def executed_frames(self) -> int:
        """The frames of the Reference runs, for the caller that counts them."""
        return count(member(self.totals, "frames", dict), "executed")

    def passed_instants(self) -> int:
        """The instants that passed in every scenario, for the caller that counts them."""
        return count(member(self.totals, "instants", dict), "passed")

    def failed_scenarios(self) -> list[Scenario]:
        """The scenarios that did not pass, for a caller that explains a failed receipt."""
        return [scenario for scenario in self.scenarios if scenario.status != "pass"]


def no_member(name: str) -> ReceiptShape:
    return ReceiptShape(f"no member {name!r}")


def member(parent: dict, name: str, kind: type = object):
    if name not in parent:
        raise no_member(name)
    return typed(parent[name], kind)


def typed(value, kind: type):
    if not isinstance(value, kind):
        raise ReceiptShape
    return value


def count(parent: dict, name: str) -> int:
    value = member(parent, name)
    # `bool` is a subclass of `int`, and neither true nor false is a count.
    if type(value) is not int or not 0 <= value <= MAX_COUNT:
        raise ReceiptShape(f"{name!r} is not a count")
    return value


def read_run(row: dict) -> Run:
    return Run(frames=row.get("frames"), refused="refusal" in row)


def read_scenario(row: object) -> Scenario:
    row = typed(row, dict)
    checked = row.get("checked")
    return Scenario(
        name=member(row, "name", str),
        status=member(row, "status"),
        failures=member(row, "failures", list),
        reference_status=row.get("reference_status"),
        reference=read_run(row),
        checked=read_run(typed(checked, dict)) if checked else None,
        instants=row.get("instants"),
    )


def read_mutant(entry: object) -> Mutant:
    entry = typed(entry, dict)
    status = member(entry, "status")
    failure = member(entry, "failure", dict) if status == "caught" else None
    return Mutant(
        path=member(entry, "path", str),
        status=status,
        code=None if failure is None else member(failure, "code"),
        failure=failure,
    )


def read_score(score: dict) -> Score:
    return Score(
        status=member(score, "status"),
        total=count(score, "total"),
        caught=count(score, "caught"),
        survived=count(score, "survived"),
        entries=tuple(map(read_mutant, member(score, "entries", list))),
    )


def receipt_bytes(path: Path) -> bytes:
    """The bytes of a receipt file, for a caller that compares or keeps them too."""
    try:
        return read_bounded(path, MAX_RECEIPT_BYTES)
    except UnreadableJson as error:
        raise UnreadableReceipt(f"cannot be read: {error}") from None


def decode_receipt(data: bytes) -> dict:
    """The object of a receipt of any kind or age. No member of it is checked."""
    try:
        return decode_object(data, MAX_RECEIPT_BYTES)
    except UnreadableJson as error:
        raise UnreadableReceipt(f"cannot be read: {error}") from None


def load_receipt(path: Path) -> dict:
    """`decode_receipt` of a file."""
    return decode_receipt(receipt_bytes(path))


def read_vector_receipt(document: object) -> VectorReceipt:
    """The parts of a decoded receipt, passed or failed; `UnreadableReceipt` when it is not one."""
    document = typed(document, dict)
    if (member(document, "schema"), member(document, "kind")) != (RECEIPT_SCHEMA, VECTORS_KIND):
        raise OtherReceipt(f"is not an {RECEIPT_SCHEMA} vector receipt")
    body = member(document, "body", dict)
    totals = member(body, "totals", dict)
    return VectorReceipt(
        content_id=member(document, "content_id"),
        engine_version=member(document, "engine_version"),
        spec_id=member(document, "spec_id"),
        execution_modes=document.get("execution_modes"),
        comparison=member(member(document, "comparison", dict), "mode"),
        passed=member(document, "passed"),
        status=member(body, "status"),
        clock=member(body, "clock"),
        load_warnings_total=count(body, "load_warnings_total"),
        scenarios=tuple(map(read_scenario, member(body, "scenarios", list))),
        scenarios_passed=count(member(totals, "scenarios", dict), "pass"),
        totals=totals,
        mutants=read_score(member(body, "mutants", dict)) if "mutants" in body else None,
    )

"""The one reader of a vector receipt, the `receipt.json` that `oce verify` writes for a vector set.

Three checks judge a receipt: V-5 (`fault_bundle.check_stamp`), W-9 (`witnesses.check_receipt`) and
W-17 (`witnesses.replay_only_findings`). Each hands the parsed JSON to `read_vector_receipt` and
judges the parts it gets back. So do the stamp (`fault_bundle.stamp_fields`, `update_digests.py`)
and the totals of the gate's run (`verification_coverage.verify_bundle`). For these, a change of the
format at an advance of `ENGINE_PIN` is made here. The format is `docs/design/vectors.md` of the
engine, "The receipt".

**Who else reads a receipt.** These name members of the format themselves, and such a change has to
look at them too: W-12 (`witnesses.check_equivalent`), `witnesses.describe`, which words a failure
record, `update_digests.failures`, `trees.claimed_ids`, which also reads the receipts of older
commits, and `receipt_outcome` of `tools/simharness/harness.py`.

**What the reader checks.** That the document is a vector receipt, that every member those checks
judge is there, and that each object, list, name and path is one, and the count of passed scenarios
an integer. It checks the whole shape for every check: W-17 does not judge `comparison`, and refuses
a receipt without it.

**What it leaves to the checks.** Every value: a status, a count or a flag is handed over as the
JSON holds it, of whatever type, and each check compares it with the value that it wants. That is
Python's `==`, so where a check wants the count 0 it also takes `false` and `0.0`. The reader also
leaves them the members that say in which execution modes a scenario ran, because V-5 names the run
that is missing: a receipt of engine 0.13.0 or earlier has none of them. A member that no check
judges is not read, so an extra one is no finding here; V-4 compares a bundle's receipt byte for
byte. It opens no file: the checks bound and decode their files differently.
"""

from dataclasses import dataclass

RECEIPT_SCHEMA = "oce/receipt/v1"
VECTORS_KIND = "vectors"


class UnreadableReceipt(ValueError):
    """The reader refuses the document. The text says why, to follow the name of the receipt."""


class OtherReceipt(UnreadableReceipt):
    """The document is a receipt of another schema or kind."""


class ReceiptShape(UnreadableReceipt):
    """The document does not have the shape of a vector receipt. `missing` ends the finding with
    the member that is not there; it is empty when one is there and is not what the format puts
    there."""

    def __init__(self, missing: str | None = None):
        self.missing = f": no member {missing!r}" if missing else ""
        super().__init__(
            f"does not have the shape of an {RECEIPT_SCHEMA} vector receipt{self.missing}"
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
    of its Reference run, and None or `checked` None when the receipt shows no such run."""

    name: str
    status: object
    failures: list
    reference_status: object
    reference: Run
    checked: Run | None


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
    total: object
    caught: object
    survived: object
    entries: tuple[Mutant, ...]


@dataclass(frozen=True)
class VectorReceipt:
    """The parts of a vector receipt that the checks judge. `comparison` is `comparison.mode`,
    `scenarios_passed` the count in `body.totals`, and `mutants` None when the set lists none."""

    content_id: object
    engine_version: object
    spec_id: object
    execution_modes: object
    comparison: object
    passed: object
    status: object
    clock: object
    load_warnings_total: object
    scenarios: tuple[Scenario, ...]
    scenarios_passed: int
    mutants: Score | None

    def score(self) -> Score:
        """The mutant score, for a check of a set that lists a mutant."""
        if self.mutants is None:
            raise ReceiptShape("mutants")
        return self.mutants


def member(parent: dict, name: str, kind: type = object):
    if name not in parent:
        raise ReceiptShape(name)
    return typed(parent[name], kind)


def typed(value, kind: type):
    # `bool` is a subclass of `int`, and true is no count.
    if not isinstance(value, kind) or (kind is int and isinstance(value, bool)):
        raise ReceiptShape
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
        total=member(score, "total"),
        caught=member(score, "caught"),
        survived=member(score, "survived"),
        entries=tuple(map(read_mutant, member(score, "entries", list))),
    )


def read_vector_receipt(document: object) -> VectorReceipt:
    """The parts of a parsed receipt; `UnreadableReceipt` when it is not one."""
    document = typed(document, dict)
    if (member(document, "schema"), member(document, "kind")) != (RECEIPT_SCHEMA, VECTORS_KIND):
        raise OtherReceipt(f"is not an {RECEIPT_SCHEMA} vector receipt")
    body = member(document, "body", dict)
    totals = member(member(body, "totals", dict), "scenarios", dict)
    return VectorReceipt(
        content_id=member(document, "content_id"),
        engine_version=member(document, "engine_version"),
        spec_id=member(document, "spec_id"),
        execution_modes=document.get("execution_modes"),
        comparison=member(member(document, "comparison", dict), "mode"),
        passed=member(document, "passed"),
        status=member(body, "status"),
        clock=member(body, "clock"),
        load_warnings_total=member(body, "load_warnings_total"),
        scenarios=tuple(map(read_scenario, member(body, "scenarios", list))),
        scenarios_passed=member(totals, "pass", int),
        mutants=read_score(member(body, "mutants", dict)) if "mutants" in body else None,
    )

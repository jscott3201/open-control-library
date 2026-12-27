"""Every content id that moves or is removed is named in a new changelog entry.

    python3 tools/lint/content_id_moves.py

It has no options: the gate, CI and a person run the same command. It needs git and the history, but
no engine. It compares the working tree with two commits, and prints a table for each:

  1. **This change.** The merge base of HEAD with `origin/development`, as this clone last fetched it.
     Each id that moved or was removed needs an entry that is new since that commit. Only the two
     ends count: an id that moved and moved back needs none. An id that was added is only listed.
  2. **The next release.** The last release tag in the history of HEAD. Each id that moved or was
     removed needs an entry since that tag, in `changelog.d/` or in `CHANGELOG.md`. The table is the
     one for the release notes. An entry whose id did not move since the tag is listed for its author
     to correct, and does not fail the step.

In a pull request, from a fork as well, the first comparison judges the change, and the second fails
only when an entry that a release needs was removed or altered. On `development` (a push, the daily
run) and on `main` or a promotion to it, the merge base is what was merged already. The first
comparison then finds nothing, and the second is the one that counts.

**An entry** is a bullet that starts with `**Breaking (identity):**`. It names bundles in one of two
forms, and `changelog.d/README.md` shows both:

  * The list of bundle ids that it starts with: "AHU-0017, AHU-0022 and HW-0003 wait longer". An id
    further on, a range, a family and an id inside a longer name do not count. So a sentence that says
    that another rule did not move never covers that rule.
  * For an engine pin, one line for all: "Engine pin `<old>` to `<new>` moves <n> content ids". It holds
    if `ENGINE_PIN` moves like this in the same change and the number is right. It covers an id only if
    the statements of the bundle's `graph.oce` are the same on both sides. Parameters stand in
    these statements. Not compared is what the id does not cover: records, comments and `derived_from`.

**New** means that the older commit does not have the entry, wherever it stood there. An old entry that
moved to another file is not new. One that was edited, and so cites the same issue, is new only for the
bundles that it did not name before. An entry in a fragment that is new and names nothing, or gives a
pin that did not move, fails the step too.

**What this proves:** that a move was named, not that it was right. The review judges the change.

Exit codes: 0 every move is named; 1 one is not, or a new entry does not hold; 2 it could not compare.
"""

import json
import re
import sys
from collections import defaultdict
from collections.abc import Iterable
from itertools import takewhile
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import changelog

try:
    from tools import trees
    from tools.semantic_records import plain_source
except ModuleNotFoundError as missing:
    print(
        f"content_id_moves: {missing}. Use the gate's environment, target/gate-venv/bin/python3.",
        file=sys.stderr,
    )
    sys.exit(2)

MARKER = "- **Breaking (identity):**"
BUNDLE = r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+"
QUOTED = rf"`?{BUNDLE}`?"
NAMES = re.compile(rf"{QUOTED}(?:(?:,| and|, and) {QUOTED})*(?![\w`-])")
RANGE = re.compile(rf"(?: (?:to|through|until) |\s?(?:[–—]|\.\.+)\s?){QUOTED}")
UNMOVED = re.compile(
    r"(?:'s?)?(?: content ids?)? (?:(?:do|does|did) not move"
    r"|(?:stays?|is|are) (?:unchanged|the same)|keeps? (?:its|their) (?:content )?ids?)\b"
)
PIN = re.compile(
    r"Engine pin `([0-9a-f]{7,40})` to `([0-9a-f]{7,40})` moves (\d+) content ids?\b"
)
ISSUES = re.compile(r"\([^()]*#\d+[^()]*\)")
# Lines of a graph that its content id does not cover, beside the records.
COMMENTS = (b"#", b"derived_from ")
# The causes of a move, as the tables print them.
BY_PIN = "engine pin"
BY_GRAPH = "graph"


class Entry(NamedTuple):
    """One entry with the marker, in a fragment or in the changelog."""

    where: str
    # On one line, without the marker.
    text: str
    # What it cites: the numbers in the last parentheses that hold one.
    issues: frozenset[str]
    bundles: frozenset[str]
    pin: tuple[str, str, int] | None
    # Why the entry names nothing, if it does not.
    fault: str


class Side(NamedTuple):
    """One end of a comparison: a commit, or the working tree."""

    where: str
    tree: Path
    ids: dict[str, set[str]]
    entries: list[Entry]
    pin: str


class Move(NamedTuple):
    """One bundle whose content id is not the same on both sides."""

    bundle: str
    old: set[str]
    new: set[str]
    cause: str
    # The entry that names it, or None. An added id needs none.
    entry: str | None


# ── The entries ──────────────────────────────────────────────────────────────


def read_entry(where: str, text: str) -> Entry:
    text = " ".join(text.split())
    cited = ISSUES.findall(text) or [""]
    issues = frozenset(re.findall(r"#\d+", cited[-1]))
    if pin := PIN.match(text):
        return Entry(
            where, text, issues, frozenset(), (pin[1], pin[2], int(pin[3])), ""
        )
    names, fault = NAMES.match(text), ""
    if not names:
        fault = "it starts neither with bundle ids nor with the form for an engine pin"
    elif RANGE.match(text, names.end()):
        fault = "a range of ids does not count; write each id"
    elif UNMOVED.match(text, names.end()):
        fault = "it says that these ids did not move"
    bundles = [] if fault else re.findall(BUNDLE, names[0])
    return Entry(where, text, issues, frozenset(bundles), None, fault)


def read_entries(tree: Path) -> list[Entry]:
    """Every entry with the marker, in the fragments and in the changelog. The step
    `changelog.py check` holds the form of a fragment; a line in a code block is an example."""
    fragments = sorted((tree / changelog.FRAGMENT_DIR).glob("*.md"))
    entries = []
    for path in [tree / "CHANGELOG.md", *fragments]:
        if path.name == changelog.README:
            continue
        lines, fenced = path.read_text("utf-8").splitlines(), False
        for number, line in enumerate(lines, start=1):
            fenced ^= bool(changelog.FENCE.match(line))
            if line.startswith(MARKER) and not fenced:
                rest = takewhile(lambda text: text.startswith("  "), lines[number:])
                where = f"{path.relative_to(tree).as_posix()}, line {number}"
                text = " ".join([line.removeprefix(MARKER), *rest])
                entries.append(read_entry(where, text))
    return entries


def new_entries(old: list[Entry], now: list[Entry]) -> list[Entry]:
    """The entries that `old` does not have, each with the bundles that are new in it.

    What an entry of `old` that is gone said of a bundle, or of a pin, was only edited if an entry
    that cites the same issue says it now. A fragment that a release assembled is one of these.
    """
    known, kept = {entry.text for entry in old}, {entry.text for entry in now}
    gone = [
        (what, entry.issues)
        for entry in old
        if entry.text not in kept
        for what in entry.bundles or {entry.pin}
    ]

    def edited(what: str | tuple | None, issues: frozenset[str]) -> bool:
        for one in gone:
            if one[0] == what and (one[1] & issues or one[1] == issues):
                gone.remove(one)
                return True
        return False

    fresh = []
    for entry in now:
        if entry.text in known or entry.pin and edited(entry.pin, entry.issues):
            continue
        names = {name for name in entry.bundles if not edited(name, entry.issues)}
        fresh.append(entry._replace(bundles=frozenset(names)))
    return fresh


# ── The two sides ────────────────────────────────────────────────────────────


def read_side(tree: Path, where: str) -> Side:
    ids = trees.claimed_ids(tree, where)
    if not any(ids.values()):
        raise ValueError(f"registry.json {where} states no content id")
    with trees.reading(f"the changelog {where}"):
        entries = read_entries(tree)
    with trees.reading(f"ENGINE_PIN {where}"):
        pin = (tree / "ENGINE_PIN").read_text("utf-8").strip()
    return Side(where, tree, ids, entries, pin)


def statements(side: Side, bundle: str) -> list[bytes]:
    """What a graph says, without what its content id does not cover (`SCHEMA.md`, "The content id").

    The order counts here, although the id ignores it: a block may span lines.
    """
    with trees.reading(f"graph.oce of {bundle} {side.where}"):
        rows = json.loads((side.tree / "registry.json").read_bytes())["bundles"]
        folder = {row["id"]: row["path"] for row in rows}[bundle]
        text = plain_source((side.tree / folder / "graph.oce").read_bytes())
    lines = (line.strip() for line in text.splitlines())
    return [line for line in lines if line and not line.startswith(COMMENTS)]


def cause_of(bundle: str, old: Side, now: Side) -> str:
    if not now.ids.get(bundle):
        return "now a draft" if bundle in now.ids else "removed"
    if not old.ids.get(bundle):
        return "was a draft" if bundle in old.ids else "new"
    causes = []
    if statements(old, bundle) != statements(now, bundle):
        causes.append(BY_GRAPH)
    if old.pin != now.pin:
        causes.append(BY_PIN)
    return " and ".join(causes) or "unknown: neither the graph nor the pin"


# ── One comparison ───────────────────────────────────────────────────────────


class Comparison(NamedTuple):
    old: Side
    now: Side
    moves: list[Move]
    # Entries that name nothing, each with the reason.
    refused: list[str]
    # Bundles that a new entry names, and whose id did not move. One that was added is among them.
    idle: list[str]


def pin_fault(
    entry: Entry, old: Side, now: Side, moved: int, held: set[str]
) -> str | None:
    """Why an entry for an engine pin does not hold.

    `held` has the pins since a release tag. The number is not compared there: the pull request of
    the advance did that, and later ones can have moved, added or removed ids.
    """
    first, last, number = entry.pin
    if old.pin == now.pin:
        return f"ENGINE_PIN is the same {old.where} and {now.where}"
    if held:
        never = [p for p in (first, last) if not any(h.startswith(p) for h in held)]
        why = f"ENGINE_PIN never was `{'` or `'.join(never)}` since then"
        return why if never else None
    if old.pin.startswith(first) and now.pin.startswith(last) and number == moved:
        return None
    return f"what moved is: Engine pin `{old.pin[:8]}` to `{now.pin[:8]}` moves {moved} content ids"


def compare(old: Side, now: Side, held: set[str] = frozenset()) -> Comparison:
    changed = sorted(
        bundle
        for bundle in old.ids.keys() | now.ids.keys()
        if old.ids.get(bundle, set()) != now.ids.get(bundle, set())
    )
    moved = sum(1 for b in changed if old.ids.get(b) and now.ids.get(b))
    fresh = new_entries(old.entries, now.entries)
    names, refused, pin_entry = {}, [], None
    for entry in fresh:
        fault = entry.fault
        if unknown := sorted(entry.bundles - old.ids.keys() - now.ids.keys()):
            fault = f"it names {', '.join(unknown)}, which is no bundle on either side"
        if entry.pin and not (fault := pin_fault(entry, old, now, moved, held)):
            pin_entry = entry.where
        if fault:
            refused.append(f"{entry.where}: {fault}")
        names |= dict.fromkeys(entry.bundles - set(unknown), entry.where)
    moves = []
    for bundle in changed:
        cause = cause_of(bundle, old, now)
        before, after = old.ids.get(bundle, set()), now.ids.get(bundle, set())
        entry = pin_entry if cause == BY_PIN else None
        if before:
            entry = names.pop(bundle, entry)
        moves.append(Move(bundle, before, after, cause, entry))
    idle = [f"`{bundle}` ({where})" for bundle, where in sorted(names.items())]
    return Comparison(old, now, moves, refused, idle)


def why_unnamed(move: Move, comparison: Comparison) -> str:
    """What the author needs to know about a move that no entry names."""
    mention = re.compile(rf"(?<![\w-]){move.bundle}(?![\w-])")
    old = {entry.text for entry in comparison.old.entries}
    now = comparison.now.entries
    fresh = [entry for entry in now if entry.text not in old]
    for entry in fresh:
        if move.bundle not in entry.bundles and mention.search(entry.text):
            return f"{entry.where} mentions it, but not in the list that an entry starts with"
    if any(move.bundle in entry.bundles for entry in now):
        return f"its only entry was there {comparison.old.where} already"
    if BY_GRAPH in move.cause and any(entry.pin for entry in fresh):
        return "its own graph changed too, so an entry for the engine pin does not cover it"
    return "no new entry names it"


def unnamed(comparison: Comparison, but: Iterable[str] = ()) -> list[str]:
    """The moves that no entry names, by reason, without those of `but`."""
    reasons = defaultdict(list)
    for move in comparison.moves:
        if move.old and not move.entry and move.bundle not in but:
            reasons[why_unnamed(move, comparison)].append(f"`{move.bundle}`")
    return [f"{', '.join(names)}: {why}" for why, names in reasons.items()]


# ── The report ───────────────────────────────────────────────────────────────


def describe(comparison: Comparison) -> list[str]:
    old, now, moves = comparison.old, comparison.now, comparison.moves
    if not moves:
        count = sum(1 for ids in now.ids.values() if ids)
        return [
            f"No content id moved, was removed or was added: {count} bundles compared."
        ]
    rows = []
    for move in moves:
        ids = (
            trees.code(", ".join(sorted(side)) or "none")
            for side in (move.old, move.new)
        )
        entry = move.entry or ("**NONE**" if move.old else "needs none")
        rows.append((f"`{move.bundle}`", *ids, move.cause, entry))
    header = f"Bundle | Content id {old.where} | Content id now | Cause | Entry"
    return [trees.table(header, rows)]


PROVES = "This step proves that a move was named, not that it was right. The review judges the change."
FORMS = """\
Write an entry of its own for each change, in a new fragment (changelog.d/README.md). It starts with
the ids, each one in full, or, for ids that move with the engine pin alone, with the form for a pin:

    - **Breaking (identity):** AHU-0017, AHU-0022 and HW-0003 <what changes for a consumer> (#N).
    - **Breaking (identity):** Engine pin `<old>` to `<new>` moves <n> content ids. <...> (#N)."""


def check(root: Path) -> tuple[int, str]:
    """Both comparisons: the exit code, and the report."""
    if trees.git(root, "rev-parse", "--is-shallow-repository").strip() != b"false":
        raise ValueError(
            "this clone is shallow, so git can miss the merge base and the tags;"
            " run `git fetch --unshallow --tags origin`"
        )
    bases = trees.find_bases(root)
    if not bases.fork:
        raise ValueError(
            f"HEAD has no merge base with `{trees.UPSTREAM}`; run `git fetch origin"
            f" +refs/heads/development:refs/remotes/{trees.UPSTREAM}`, and cut the branch from"
            " development"
        )
    tag = last_tag(root)
    with TemporaryDirectory() as scratch:
        fork, release = Path(scratch) / "fork", Path(scratch) / "release"
        trees.export(root, bases.fork, fork)
        trees.export(root, tag, release)
        now = read_side(root, "in this tree")
        change = compare(read_side(fork, f"in the merge base `{bases.fork[:8]}`"), now)
        since = compare(read_side(release, f"in {tag}"), now, pins_since(root, tag))
    lines = comparisons(change, since, tag, bases.fork == bases.last)
    faults = verdict(change, since, tag)
    lines += faults or ["Every content id that moved or was removed is named.", PROVES]
    return (1 if faults else 0), "\n".join(lines) + "\n"


def bullets(title: str, items: list[str]) -> list[str]:
    return [title, "", *(f"- {item}" for item in items), ""] if items else []


def comparisons(
    change: Comparison, since: Comparison, tag: str, merged: bool
) -> list[str]:
    note = [
        "HEAD is that merge base, so everything it holds is merged already. Only an edit that is not",
        "committed can show here, and the comparison with the tag below is the one that counts.",
        "",
    ]
    return [
        f"## This change, since the merge base with `{trees.UPSTREAM}`",
        "",
        *(note if merged else []),
        *describe(change),
        "",
        *bullets(
            "A new entry names these ids, but they did not move here:", change.idle
        ),
        f"## The next release, since the last tag, {tag}",
        "",
        *describe(since),
        "",
        *bullets(
            f"For the author to correct before the release. An entry since {tag} names these ids, but"
            " they\ndid not move, or it names none. This list does not fail the step:",
            [*since.idle, *since.refused],
        ),
    ]


def verdict(change: Comparison, since: Comparison, tag: str) -> list[str]:
    """Why the step fails, and what to write. Empty if it passes."""
    # An edit of a released section of the changelog is not an entry of this change, so it cannot fail.
    refused = [r for r in change.refused if r.startswith(changelog.FRAGMENT_DIR)]
    lines = [
        *bullets("FAILED. These new entries do not hold:", refused),
        *bullets(
            "FAILED. This change moves or removes these content ids without a new entry:",
            unnamed(change),
        ),
        *bullets(
            f"FAILED. These content ids moved or were removed since {tag}, and no entry since"
            " then covers\nthem. One that did may be gone or altered:",
            unnamed(since, {m.bundle for m in change.moves if m.old and not m.entry}),
        ),
    ]
    return [*lines, FORMS, "", PROVES] if lines else []


# ── The last release ─────────────────────────────────────────────────────────


def last_tag(root: Path) -> str:
    """The last release in the history of HEAD, before HEAD itself if that is one."""
    here = trees.git(root, "tag", "--points-at", "HEAD").decode().split()
    left_out = [f"--exclude={name}" for name in ("*-*", *here)]
    options = ("--tags", "--abbrev=0", "--match=v[0-9]*", *left_out)
    try:
        return trees.git(root, "describe", *options, "HEAD").decode().strip()
    except ValueError as error:
        raise ValueError(
            "no release tag (vX.Y.Z) in the history of HEAD; run `git fetch --tags origin`"
        ) from error


def pins_since(root: Path, tag: str) -> set[str]:
    """Every engine commit that ENGINE_PIN named from the tag on, in the tree too."""
    commits = trees.git(root, "log", "--format=%H", f"{tag}..HEAD", "--", "ENGINE_PIN")
    pins = {(root / "ENGINE_PIN").read_text("utf-8").strip()}
    for commit in [tag, *commits.decode().split()]:
        pins.add(trees.git(root, "show", f"{commit}:ENGINE_PIN").decode().strip())
    return pins


def main() -> int:
    try:
        status, text = check(ROOT)
    except Exception as error:  # noqa: BLE001 - whatever stops it, it did not compare
        kind = "" if isinstance(error, ValueError) else f"{type(error).__name__}: "
        print(
            f"content_id_moves: {kind}{error}\nNothing was compared, so this step fails.",
            file=sys.stderr,
        )
        return 2
    print(text, end="")
    return status


if __name__ == "__main__":
    sys.exit(main())

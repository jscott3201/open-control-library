"""Every content id that moves or is removed is named in a new changelog entry.

    python3 tools/lint/content_id_moves.py

It has no options: the gate, CI and a person run the same command. It needs git and the history, but
no engine. It compares the working tree with two commits, and prints a table for each, or one table
if both would be the same:

  1. **This change.** The merge base of HEAD with `origin/development`, as this clone last fetched
     it. Each id that moved or was removed needs an entry that is new since that commit. Only the
     two ends count: an id that moved and moved back needs none. An id that was added is only listed.
  2. **The next release.** The last release tag in the history of HEAD. Each id that moved or was
     removed needs an entry since that tag, in `changelog.d/` or in `CHANGELOG.md`. The table is the
     one for the release notes. An entry whose id did not move since the tag is listed for its
     author to correct, and does not fail the step.

In a pull request, from a fork as well, the first comparison judges the change. The second fails
there in two cases:

  * An entry that a release needs was removed or altered.
  * Since the tag, the engine pin moved the id of a rule, and an edit of its graph moved no id (the
    order, another way to write a number). The one that comes later fails, whichever it is. An entry
    of its own for that rule settles it.

On `development` (a push, the daily run) and on `main` or a promotion to it, the merge base is what
was merged already. The first comparison then finds nothing, and the second is the one that counts.

**An entry** is a bullet that starts with `**Breaking (identity):**`. The marker says that ids move,
and the entry says which, in one of two forms (`changelog.d/README.md`):

  * The list of bundle ids that it starts with: "AHU-0017, AHU-0022 and HW-0003 wait longer". The
    list has each id in full, so a range or a family does not count, and neither does an id inside a
    longer name. Nothing after the list is read: an id further on does not count, and no wording
    takes back an id of the list.
  * For an engine pin, one line for all: "Engine pin `<old>` to `<new>` moves <n> content ids". It
    holds if `ENGINE_PIN` moves like this in the same change and the number is right. It covers an id
    only if the statements of the bundle's `graph.oce` are the same on both sides, as text. Records,
    comments and `derived_from` are left out, because the id does not cover them.

**New** means that the older commit does not have the entry, wherever it stood there. When an old
entry is gone, an entry in the same fragment, or else one that cites the same issue, is that entry
after an edit or a move to another file. It is new only for the bundles that it did not name before.
A new fragment that names nothing, or gives an advance of the pin that did not happen since the tag,
fails the step too.

**Only what the release notes will have counts.** An entry in a comment or a code block, in a file
that `scripts/changelog.py` leaves out or refuses, or in the section of a released version does not.

**Since the tag,** each pull request that moved the pin needs its own entry, if an id moved with the
pin alone. So the entries lead from the pin of the release to the one of today, and an advance that
moved no id needs none.

**What this proves:** that a move was named, not that it was right. The review judges the change.

Exit codes: 0 every move is named; 1 one is not, or a new entry does not hold; 2 it could not compare.
"""

import json
import re
import sys
from collections import defaultdict
from collections.abc import Iterable, Iterator
from itertools import pairwise, takewhile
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
PIN = re.compile(
    r"Engine pin `([0-9a-f]{7,40})` to `([0-9a-f]{7,40})` moves (\d+) content ids?\b"
)
ISSUES = re.compile(r"\([^()]*#\d+[^()]*\)")
SECTION = re.compile(r"## \[([^\]]+)\]")
HTML_COMMENT = re.compile(r" {0,3}<!--")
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
    # The fragment, or the section of the changelog. An entry that is only edited stays there.
    place: str = ""
    # The version of that section, and nothing for a fragment.
    version: str = ""
    # Why no release notes will have the entry, if so.
    unread: str = ""


class Side(NamedTuple):
    """One end of a comparison: a commit, or the working tree."""

    where: str
    tree: Path
    ids: dict[str, set[str]]
    # The folder of each bundle.
    folders: dict[str, str]
    entries: list[Entry]
    pin: str


class Move(NamedTuple):
    """One bundle whose content id is not the same on both sides."""

    bundle: str
    old: set[str]
    new: set[str]
    causes: tuple[str, ...]
    # The entry that names it, or None. An added id needs none.
    entry: str | None = None


class Advance(NamedTuple):
    """One change of ENGINE_PIN."""

    old: str
    new: str
    # The bundles whose id moved with it, for whatever cause.
    moved: frozenset[str]

    @property
    def line(self) -> str:
        """What an entry for it starts with."""
        pins = f"`{self.old[:8]}` to `{self.new[:8]}`"
        return f"Engine pin {pins} moves {len(self.moved)} content ids"

    def is_named_by(self, pin: tuple[str, str, int]) -> bool:
        first, last, number = pin
        pins = self.old.startswith(first) and self.new.startswith(last)
        return pins and number == len(self.moved)


# ── The entries ──────────────────────────────────────────────────────────────


def read_entry(where: str, text: str, **origin: str) -> Entry:
    text = " ".join(text.split())
    cited = ISSUES.findall(text) or [""]
    issues = frozenset(re.findall(r"#\d+", cited[-1]))
    if pin := PIN.match(text):
        named = (pin[1], pin[2], int(pin[3]))
        return Entry(where, text, issues, frozenset(), named, "", **origin)
    names, fault = NAMES.match(text), ""
    if not names:
        fault = "it starts neither with bundle ids nor with the form for an engine pin"
    elif RANGE.match(text, names.end()):
        fault = "a range of ids does not count; write each id"
    bundles = frozenset([] if fault else re.findall(BUNDLE, names[0]))
    return Entry(where, text, issues, bundles, None, fault, **origin)


def marked_lines(path: Path) -> Iterator[tuple[int, str, str, str]]:
    """Each entry with the marker: its line number and text, the section that it stands in, and what
    hides it from a reader, if anything does."""
    lines = path.read_text("utf-8").splitlines()
    section, fenced, comment = "", False, False
    for number, line in enumerate(lines, start=1):
        hidden = "it is an example in a code block" if fenced else ""
        if comment or not fenced and HTML_COMMENT.match(line):
            hidden, comment = "it stands in a comment", "-->" not in line
        elif changelog.FENCE.match(line):
            fenced = not fenced
        elif line.startswith("## ") and not fenced:
            heading = SECTION.match(line)
            section = heading[1] if heading else ""
        if line.startswith(MARKER):
            rest = takewhile(lambda text: text.startswith("  "), lines[number:])
            text = " ".join([line.removeprefix(MARKER), *rest])
            yield number, text, section, hidden


def refusal(fragment: Path) -> str:
    """Why `changelog.py` puts a fragment in no release, if so."""
    if fragment.name.startswith("."):
        return "`changelog.py` leaves out a hidden file"
    try:
        changelog.parse_fragment(fragment)
    except changelog.ChangelogError as error:
        return f"`changelog.py` refuses the fragment ({error})"
    return ""


def read_entries(tree: Path) -> list[Entry]:
    """Every entry with the marker, in the changelog and in the fragments.

    One that no release notes will have is read too, so that a move can say what is wrong with it.
    """
    entries = []
    for number, text, version, unread in marked_lines(tree / "CHANGELOG.md"):
        if not unread and not changelog.VERSION.match(version):
            unread = "it stands in no section of a release"
        origin = {"version": version, "unread": unread}
        origin["place"] = f"CHANGELOG.md, section [{version}]"
        entries.append(read_entry(f"CHANGELOG.md, line {number}", text, **origin))
    for path in sorted((tree / changelog.FRAGMENT_DIR).glob("*.md")):
        if path.name == changelog.README:
            continue
        place, refused = f"{changelog.FRAGMENT_DIR}/{path.name}", refusal(path)
        for number, text, _, unread in marked_lines(path):
            origin = {"place": place, "unread": unread or refused}
            entries.append(read_entry(f"{place}, line {number}", text, **origin))
    return entries


def new_entries(old: list[Entry], now: list[Entry]) -> list[Entry]:
    """The entries that `old` does not have, each with the bundles that are new in it.

    An entry of `old` that is gone was edited, or it moved to another file, as when a release takes
    the fragments. So for each bundle, and for each pin, that it named, one entry that names the
    same now is not new: one in the same place, whatever it cites, or else one that cites the same
    issue.
    """
    known, kept = {entry.text for entry in old}, {entry.text for entry in now}
    fresh = [
        (entry, set(entry.bundles) or {entry.pin})
        for entry in now
        if entry.text not in known
    ]
    for gone in (entry for entry in old if entry.text not in kept):
        for what in gone.bundles or {gone.pin}:
            edits = []
            for number, (entry, left) in enumerate(fresh):
                moved = entry.place != gone.place
                other = not entry.issues & gone.issues and entry.issues != gone.issues
                if what in left and not (moved and other):
                    edits.append((moved, other, number))
            if edits:
                fresh[min(edits)[-1]][1].discard(what)
    return [
        entry._replace(bundles=frozenset(left)) if entry.bundles else entry
        for entry, left in fresh
        if left
    ]


# ── The two sides ────────────────────────────────────────────────────────────


def read_side(tree: Path, where: str) -> Side:
    ids = trees.claimed_ids(tree, where)
    if not any(ids.values()):
        raise ValueError(f"registry.json {where} states no content id")
    with trees.reading(f"registry.json {where}"):
        rows = json.loads((tree / "registry.json").read_bytes())["bundles"]
        folders = {row["id"]: row["path"] for row in rows}
    with trees.reading(f"the changelog {where}"):
        entries = read_entries(tree)
    with trees.reading(f"ENGINE_PIN {where}"):
        pin = (tree / "ENGINE_PIN").read_text("utf-8").strip()
    return Side(where, tree, ids, folders, entries, pin)


def statements(side: Side, bundle: str) -> list[bytes]:
    """What a graph says, without what its content id does not cover (`SCHEMA.md`, "The content id").

    This compares text. The order counts, although the id ignores it, because a block may span
    lines. So does another way to write a number.
    """
    with trees.reading(f"graph.oce of {bundle} {side.where}"):
        path = side.tree / side.folders[bundle] / "graph.oce"
        text = plain_source(path.read_bytes())
    lines = (line.strip() for line in text.splitlines())
    return [line for line in lines if line and not line.startswith(COMMENTS)]


def causes_of(bundle: str, old: Side, now: Side) -> tuple[str, ...]:
    if not now.ids.get(bundle):
        return ("now a draft" if bundle in now.ids else "removed",)
    if not old.ids.get(bundle):
        return ("was a draft" if bundle in old.ids else "new",)
    causes = []
    if statements(old, bundle) != statements(now, bundle):
        causes.append(BY_GRAPH)
    if old.pin != now.pin:
        causes.append(BY_PIN)
    return tuple(causes) or ("unknown: neither the graph nor the pin",)


def moves_between(old: Side, now: Side) -> list[Move]:
    """Every id that moved, was removed or was added, without the entries."""
    moves = []
    for bundle in sorted(old.ids.keys() | now.ids.keys()):
        before, after = old.ids.get(bundle, set()), now.ids.get(bundle, set())
        if before != after:
            moves.append(Move(bundle, before, after, causes_of(bundle, old, now)))
    return moves


def advances_between(old: Side, now: Side) -> list[Advance]:
    """The change of ENGINE_PIN, if there is one."""
    if old.pin == now.pin:
        return []
    both = (bundle for bundle, ids in old.ids.items() if ids and now.ids.get(bundle))
    moved = frozenset(bundle for bundle in both if old.ids[bundle] != now.ids[bundle])
    return [Advance(old.pin, now.pin, moved)]


# ── One comparison ───────────────────────────────────────────────────────────


class Comparison(NamedTuple):
    old: Side
    now: Side
    moves: list[Move]
    # The entries that release notes can still get, new or not.
    read: list[Entry]
    # New entries that none will get, each with the reason.
    unread: list[tuple[Entry, str]]
    # New entries that name nothing: where each one stands, and the reason.
    refused: dict[str, str]
    # Bundles that a new entry names, and whose id did not move. One that was added is among them.
    idle: list[str]
    # The changes of ENGINE_PIN that need an entry and have none.
    missing: list[Advance]


def compare(
    old: Side, now: Side, released: set[str], advances: list[Advance]
) -> Comparison:
    """Compare two sides. `released` has the versions whose sections are closed for new entries, and
    `advances` every change of ENGINE_PIN from `old` to `now`."""

    def why_not(entry: Entry) -> str:
        closed = f"[{entry.version}] is released already"
        return entry.unread or (closed if entry.version in released else "")

    fresh = new_entries(old.entries, now.entries)
    names, pins, refused = {}, {}, {}
    for entry in (entry for entry in fresh if not why_not(entry)):
        fault = entry.fault
        unknown = entry.bundles - old.ids.keys() - now.ids.keys()
        if unknown:
            fault = f"it names {', '.join(sorted(unknown))}, which is no bundle on either side"
        if entry.pin:
            held = [one for one in advances if one.is_named_by(entry.pin)]
            pins |= dict.fromkeys(held, entry.where)
            if not advances:
                fault = f"ENGINE_PIN is the same {old.where} and {now.where}"
            elif not held:
                fault = f"what moved is: {'; '.join(one.line for one in advances)}"
        if fault:
            refused[entry.where] = fault
        names |= dict.fromkeys(entry.bundles - unknown, entry.where)

    def by_pin(move: Move) -> str | None:
        """The entry of each advance that moved the id, if all have one and the graph is the same."""
        needed = [one for one in advances if move.bundle in one.moved]
        if move.causes != (BY_PIN,) or not needed or not pins.keys() >= set(needed):
            return None
        return "; ".join(pins[one] for one in needed)

    moves = [
        move._replace(entry=names.pop(move.bundle, None) or by_pin(move))
        if move.old
        else move
        for move in moves_between(old, now)
    ]
    bare = {
        move.bundle for move in moves if move.causes == (BY_PIN,) and not move.entry
    }
    return Comparison(
        old,
        now,
        moves,
        [entry for entry in now.entries if not why_not(entry)],
        [(entry, why) for entry in fresh if (why := why_not(entry))],
        refused,
        [f"`{bundle}` ({where})" for bundle, where in sorted(names.items())],
        [one for one in advances if one not in pins and one.moved & bare],
    )


def why_unnamed(move: Move, comparison: Comparison) -> str:
    """What the author needs to know about a move that no entry names. A new entry comes first."""
    for entry, why in comparison.unread:
        if move.bundle in entry.bundles:
            return f"{entry.where} names it, but {why}"
    mention = re.compile(rf"(?<![\w-]){move.bundle}(?![\w-])")
    known = {entry.text for entry in comparison.old.entries}
    old = [entry for entry in comparison.read if move.bundle in entry.bundles]
    for entry in comparison.read:
        if entry.text in known or entry in old:
            continue
        if mention.search(entry.text):
            return (
                f"{entry.where} names it later in its text, but an id must stand at the start of the"
                " entry"
            )
    if old:
        return (
            f"{old[0].where} names it, but that entry was there {comparison.old.where} already, and"
            " an edit does not make it new"
        )
    if move.causes == (BY_PIN,):
        return "the engine pin alone moved the id, and no new entry covers that"
    if move.causes == (BY_GRAPH, BY_PIN):
        return (
            "the graph is not the same either, so an entry for the engine pin does not cover it. An"
            " entry of its own does, and it is needed even if the edit of the graph alone moved no id"
        )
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
        rows.append((f"`{move.bundle}`", *ids, " and ".join(move.causes), entry))
    header = f"Bundle | Content id {old.where} | Content id now | Cause | Entry"
    return [trees.table(header, rows)]


PROVES = "This step proves that a move was named, not that it was right. The review judges the change."
FORMS = """\
Write an entry of its own for each change, in a new fragment (changelog.d/README.md). It starts with
the ids, each one in full, or, for ids that move with the engine pin alone, with the form for a pin:

    - **Breaking (identity):** AHU-0017, AHU-0022 and HW-0003 <what changes for a consumer> (#N)."""
ANY_PIN = "Engine pin `<old>` to `<new>` moves <n> content ids"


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
    tag, tagged = last_tag(root)
    with TemporaryDirectory() as scratch:

        def side(commit: str, where: str = "") -> Side:
            tree = Path(scratch) / commit
            if not tree.exists():
                trees.export(root, commit, tree)
            return read_side(tree, where or f"in commit `{commit[:8]}`")

        now = read_side(root, "in this tree")
        fork = side(bases.fork, f"in the merge base `{bases.fork[:8]}`")
        release = side(tag, f"in {tag}")
        released = set(
            SECTION.findall((release.tree / "CHANGELOG.md").read_text("utf-8"))
        )
        change = compare(fork, now, released | tagged, advances_between(fork, now))
        advances = [
            advance
            for old, new in pin_steps(root, tag, bases.fork, now.pin)
            for advance in advances_between(side(old), side(new) if new else now)
        ]
        since = compare(release, now, released, advances)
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
    table = describe(change)
    if change.moves and change.moves == since.moves:
        table = [f"The table below has every move: there is no other one since {tag}."]
    return [
        f"## This change, since the merge base with `{trees.UPSTREAM}`",
        "",
        *(note if merged else []),
        *table,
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
            [*since.idle, *(f"{where}: {why}" for where, why in since.refused.items())],
        ),
    ]


def verdict(change: Comparison, since: Comparison, tag: str) -> list[str]:
    """Why the step fails, and what to write. Empty if it passes."""
    # An entry that holds since the tag brings back one that was lost, so it may stand here.
    refused = [
        f"{where}: {why}"
        for where, why in change.refused.items()
        if where in since.refused
    ]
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
    if not lines:
        return []
    missing = dict.fromkeys([*change.missing, *since.missing])
    pins = [one.line for one in missing] or [ANY_PIN]
    forms = [f"    {MARKER} {pin}. <...> (#N)." for pin in pins]
    return [*lines, FORMS, *forms, "", PROVES]


# ── The last release ─────────────────────────────────────────────────────────


def last_tag(root: Path) -> tuple[str, set[str]]:
    """The last release in the history of HEAD, and the versions of all tags of this clone.

    Both leave out a tag of HEAD itself: that release is the one to judge.
    """
    here = trees.git(root, "tag", "--points-at", "HEAD").decode().split()
    every = trees.git(root, "tag", "--list", "v[0-9]*").decode().split()
    left_out = [f"--exclude={name}" for name in ("*-*", *here)]
    options = ("--tags", "--abbrev=0", "--match=v[0-9]*", *left_out)
    try:
        last = trees.git(root, "describe", *options, "HEAD").decode().strip()
    except ValueError as error:
        raise ValueError(
            "no release tag (vX.Y.Z) in the history of HEAD; run `git fetch --tags origin`"
        ) from error
    return last, {name.removeprefix("v") for name in every if name not in here}


def pin_steps(root: Path, tag: str, fork: str, pin: str) -> list[tuple[str, str]]:
    """Each change of ENGINE_PIN since a release: the commit before and after it, or "" for the tree.

    A commit on the first-parent line of `development` is one pull request, and so is what comes
    after the merge base: the entry of each has the pins and the number of that step. The steps
    start where the pin was last the one of the release. What came before has no effect any more.
    """
    path = ("--", "ENGINE_PIN")
    line = ("rev-list", "--first-parent", "--reverse", f"{tag}..{fork}")
    merges = trees.git(root, *line, *path).decode().split()
    ends = [tag, *(end for one in merges for end in (f"{one}^1", one)), fork]
    pins = [
        trees.git(root, "show", f"{one}:ENGINE_PIN").decode().strip() for one in ends
    ]
    line = [*zip(ends, pins, strict=True), ("", pin)]
    start = max(number for number, end in enumerate(line) if end[1] == pins[0])
    return [
        (old, new)
        for (old, first), (new, last) in pairwise(line[start:])
        if first != last
    ]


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

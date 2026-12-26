"""Bring every digest of the library up to date after an edit, and say what changed.

    python3 tools/update_digests.py --check     # report only
    python3 tools/update_digests.py --write     # update, then report

Run it in the gate's Python environment, after a gate run has built `oce` at `ENGINE_PIN`. It needs
no network, and works from any folder. It does these steps, in this order:

  1. emit each CXF document that has an authoring text beside it (`oce emit`);
  2. compare the content id of every bundle with the last commit;
  3. verify every stamped bundle, keep the receipt and copy its fields into the card (`oce verify`);
  4. write `registry.json` (generate_registry.py) and `src/bundles.rs` (lint/package.py);
  5. write the digests of the binding fixture that lint/tests/binding_locks.py measures.

It works on a copy of the tree under `target/`. The files that differ then replace those of the
tree, all of them or none: a step that fails leaves the tree as it was.

**A content id that moves needs `--allow-content-id-change ID ...`** and is compared with the last
commit, not with the stamp in the working tree. The option names each bundle whose id moves. A
bundle that lost its id, because it was removed or became a draft, is named too. A new bundle is
only reported.

**An answer of the binding fixture that moved is never frozen again here.** The digests that hold
the answers alone, and the texts that a reviewer cleared, are compared and never written (`FROZEN`).
A person enters them after the independent check that the fixture README describes under
"Re-freezes". This command does not do that check, and it does not run the binder.

It writes no digest of an outside source (the ontology, Modelica and mdBook pins), no table of a
release and no digest that a person quotes in a text. It lists the texts that still quote a value it
replaced. The gate stays the judge of the result.

Exit codes: 0 every digest is up to date, or was written; 1 `--check` found stale digests; 2 the
command could not finish; 3 it needs a decision, because a content id or an answer moved. With 1, 2
and 3 it wrote nothing.
"""

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
from collections import defaultdict
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    from tools.dataset_harness.harness import verifier_digest
    from tools.generate_registry import index_bytes, pinned_contract
    from tools.lint import package
    from tools.lint.fault_bundle import read_card, write_stamp
    from tools.lint.tests import binding_locks
    from tools.lint.verification_coverage import OCE, emit_command, verify_command
except ModuleNotFoundError as missing:
    print(
        f"update_digests: {missing}. Use the gate's environment, target/gate-venv/bin/python3.",
        file=sys.stderr,
    )
    sys.exit(2)

OPTION = "--allow-content-id-change"
WORKERS = 4
TESTS = "tools/lint/tests/"
FIXTURE = TESTS + "fixtures/binding/"
README = FIXTURE + "README.md"
EVIDENCE = TESTS + "test_binding_evidence.py"
# Every CXF document in these has an authoring text beside it, a new one included.
AUTHORED = ("faults/", "routines/", "evidence/", TESTS + "binding_subjects/")
# Records of what was true then: an old value in them is right.
RECORDS = ("CHANGELOG.md", "docs/releases/")
TOKEN = re.compile(r"(?:[a-z0-9]+:)*\b[0-9a-f]{64}\b|(?:[a-z0-9]+:)+[0-9a-f]{32}\b")


class Refused(Exception):
    """The edit needs a decision that this command does not take."""


class Place(NamedTuple):
    """Where one digest stands: a file, and a pattern that matches there exactly once."""

    path: str
    pattern: str


def constant(path: str, name: str) -> Place:
    """A Python constant, on one line or wrapped in parentheses by a formatter."""
    return Place(path, rf'^{name} = (?:\(\n +)?"([0-9a-f]{{64}})"$')


def table_row(label: str) -> Place:
    return Place(README, rf"^\| {label} \| `([0-9a-f]{{64}})` \|$")


# The locks of binding_locks.py that move with a card, a graph or a dictionary.
WRITTEN = {
    "requests": (
        constant(TESTS + "binding_sites.py", "REQUESTS_SHA256"),
        table_row(r"\d+ complete requests, as frozen"),
    ),
    "envelopes": (
        constant(TESTS + "binding_private_sites.py", "ENVELOPES_SHA256"),
        table_row(r"\d+ private answer envelopes"),
    ),
    "provided_requests": (
        constant(TESTS + "binding_provided.py", "REQUESTS_SHA256"),
        table_row(r"\d+ provided controls"),
    ),
    "provided_answers": (
        constant(TESTS + "binding_private_provided.py", "ANSWERS_SHA256"),
        table_row(r"Their \d+ answers"),
    ),
    "ahu_0031_request": (constant(EVIDENCE, "AHU_0031_REQUEST_SHA256"),),
    "baseline_requests": (constant(EVIDENCE, "BASELINE_REQUESTS_SHA256"),),
    "site_requests": (constant(EVIDENCE, "SITE_REQUESTS_SHA256"),),
    "registry": (constant(EVIDENCE, "REGISTRY_SHA256"),),
    "dictionary_listing": (constant(EVIDENCE, "DICTIONARY_LISTING_SHA256"),),
}
# The digest of every fixture file. It covers the README, so it is written after the rows above.
LISTING = (
    constant(TESTS + "binding_qualification.py", "FIXTURE_LISTING_SHA256"),
    Place(
        "docs/design/binding-exchange.md", r"repo-path LF` lines:\n`([0-9a-f]{64})`\)"
    ),
)
# The locks that only a person enters, and what each one holds.
FROZEN = {
    "baseline_answers": (constant(EVIDENCE, "BASELINE_ANSWERS_SHA256"), "answer"),
    "site_answers": (constant(EVIDENCE, "SITE_ANSWERS_SHA256"), "answer"),
    "provided_results": (
        constant(TESTS + "binding_private_provided.py", "RESULTS_SHA256"),
        "provided_answer",
    ),
    "detached_answers": (
        constant(TESTS + "test_binding_synthetic.py", "DETACHED_ANSWERS_SHA256"),
        "detached_answer",
    ),
    "detached_requests": (
        constant(TESTS + "test_binding_synthetic.py", "DETACHED_REQUESTS_SHA256"),
        "the public tables of the detached controls",
    ),
    "commissioning": (
        constant(TESTS + "binding_inputs.py", "COMMISSION_SHA256"),
        FIXTURE + "commissioning.txt",
    ),
    "damper_commissioning": (
        constant(EVIDENCE, "DAMPER_COMMISSIONING_SHA256"),
        FIXTURE + "damper-commissioning.txt",
    ),
}
ANSWERS = ("answer", "provided_answer", "detached_answer")


# ── The two trees ────────────────────────────────────────────────────────────


def git(root: Path, *arguments: str) -> bytes:
    result = subprocess.run(
        ["git", *arguments], cwd=root, capture_output=True, check=False
    )
    if result.returncode:
        raise ValueError(
            f"git {arguments[0]}: {result.stderr.decode(errors='replace').strip()}"
        )
    return result.stdout


def snapshot(root: Path) -> dict[str, bytes]:
    """The tracked files as they are now, and the new ones that git does not ignore."""
    names = git(
        root, "ls-files", "-z", "--cached", "--others", "--exclude-standard"
    ).decode()
    paths = ((name, root / name) for name in sorted(set(names.split("\0"))) if name)
    return {
        name: path.read_bytes()
        for name, path in paths
        if path.is_file() and not path.is_symlink()
    }


def unpack(files: dict[str, bytes], target: Path) -> None:
    for name, data in files.items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def export(root: Path, commit: str, target: Path) -> None:
    archive = git(root, "archive", "--format=tar", commit)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(target, filter="data")


def bundles(tree: Path) -> list[Path]:
    """The folder of every bundle, fault or routine."""
    cards = [
        card
        for folder in ("faults", "routines")
        for card in (tree / folder).rglob("card.md")
    ]
    return sorted(card.parent for card in cards)


# ── The steps ────────────────────────────────────────────────────────────────


def each(function: Callable, items: Iterable) -> list:
    with ThreadPoolExecutor(WORKERS) as workers:
        return list(workers.map(function, items))


def invoke(command: list, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(command, cwd=cwd, capture_output=True, text=True, check=False)


def run_oce(command: list, cwd: Path, what: str) -> str:
    """The standard output of a run that passed. `oce` reports on it in JSON when it refuses."""
    result = invoke(command, cwd)
    if result.returncode == 0:
        return result.stdout
    try:
        report = json.loads(result.stdout)
        rows = [*report["errors"], *report["findings"]]
        codes = [f"{row['code']} ({row['detail']})" for row in rows]
    except (ValueError, KeyError, TypeError):
        codes = [result.stderr.strip()]
    detail = ": " + "; ".join(codes[:3]) if any(codes) else ""
    raise ValueError(f"{what}: oce {command[1]} exited {result.returncode}{detail}")


def emit_graphs(tree: Path, oce: Path) -> None:
    def emit(source: Path) -> None:
        target = source.with_suffix(".cxf.jsonld")
        name = source.relative_to(tree).as_posix()
        if name.startswith(AUTHORED) or target.exists():
            command = emit_command(oce, Path(source.name), Path(target.name))
            run_oce(command, source.parent, name)

    folders = ("faults", "routines", "evidence", "tools")
    each(emit, sorted(p for f in folders for p in (tree / f).rglob("*.oce")))


def content_ids(tree: Path, oce: Path) -> dict[str, str | None]:
    """The content id of every bundle's graph, or None for a draft, which claims none."""

    def identify(directory: Path) -> tuple[str, str | None]:
        card, _ = read_card(directory)
        name = directory.relative_to(tree).as_posix()
        if not (directory / "graph.oce").is_file():
            raise ValueError(f"{name}: a card without graph.oce")
        if card["status"] == "draft":
            return card["id"], None
        return card["id"], run_oce(
            [oce, "id", "graph.cxf.jsonld"], directory, name
        ).strip()

    return dict(each(identify, bundles(tree)))


def claimed_ids(tree: Path) -> dict[str, set[str]]:
    """Every content id that a tree states for a bundle: stamp, receipt and registry row."""
    claims = defaultdict(set)
    for row in json.loads((tree / "registry.json").read_bytes())["bundles"]:
        claims[row["id"]].add(row["content_id"])
    for directory in bundles(tree):
        card, _ = read_card(directory)
        claims[card["id"]].add((card.get("verified") or {}).get("content_id"))
        receipt = directory / "receipt.json"
        if receipt.is_file():
            claims[card["id"]].add(json.loads(receipt.read_bytes())["content_id"])
    return {bundle: ids - {None} for bundle, ids in claims.items()}


class Move(NamedTuple):
    """The content id of one bundle in the last commit and now."""

    bundle: str
    old: str
    new: str


def compare_ids(before: dict[str, set[str]], after: dict[str, str | None]):
    """The bundles whose id moved or left, and the bundles that have their first one."""
    moved, added = [], []
    for bundle in sorted(before.keys() | after.keys()):
        old, new = before.get(bundle, set()), after.get(bundle)
        if not old and new:
            added.append(Move(bundle, "none (new)", new))
        elif old and old != {new}:
            gone = "none (now a draft)" if bundle in after else "none (removed)"
            moved.append(Move(bundle, ", ".join(sorted(old)), new or gone))
    return moved, added


def check_ids(moved: list[Move], added: list[Move], allowed: set[str]) -> None:
    still = sorted(allowed - {move.bundle for move in [*moved, *added]})
    if still:
        raise ValueError(
            f"{OPTION} names {', '.join(still)}, whose content id does not move"
        )
    refused = [move for move in moved if move.bundle not in allowed]
    if refused:
        raise Refused(
            "The content id of these bundles is not the one of the last commit:\n\n"
            + id_table(refused)
            + "\n\nA content id that changes is a rule change (AGENTS.md, rule 2). When the issue"
            " calls for it,\nname every one of them:\n\n"
            f"    {OPTION} {' '.join(move.bundle for move in moved)}\n"
        )


def stamp_bundles(tree: Path, oce: Path, ids: dict[str, str | None]) -> None:
    def stamp(directory: Path) -> None:
        card, _ = read_card(directory)
        if card["status"] == "draft":
            return
        name = directory.relative_to(tree).as_posix()
        with TemporaryDirectory(dir=tree.parent) as out:
            command = verify_command(oce, card["status"], Path(out))
            receipt = Path(out) / "receipt.json"
            try:
                run_oce(command, directory, name)
            except ValueError as error:
                raise ValueError(f"{error}{failures(receipt)}") from None
            data = receipt.read_bytes()
        document = json.loads(data)
        if document["content_id"] != ids[card["id"]]:
            raise ValueError(f"{name}: oce id and oce verify name two content ids")
        (directory / "receipt.json").write_bytes(data)
        write_stamp(directory, document)

    each(stamp, bundles(tree))


def failures(receipt: Path) -> str:
    """The scenarios that failed and the mutants that were not caught, from a red receipt."""
    if not receipt.is_file():
        return ""
    body = json.loads(receipt.read_bytes())["body"]
    names = [s["name"] for s in body["scenarios"] if s["status"] != "pass"]
    entries = body.get("mutants", {}).get("entries", [])
    names += [e["path"] for e in entries if e["status"] == "survived"]
    return "; not as expected: " + ", ".join(names[:5]) if names else ""


def find(tree: Path, place: Place) -> re.Match:
    matches = list(
        re.finditer(place.pattern, (tree / place.path).read_text("utf-8"), re.MULTILINE)
    )
    if len(matches) != 1:
        raise ValueError(
            f"{place.path}: {len(matches)} matches for the digest {place.pattern!r}, expected 1"
        )
    return matches[0]


def put(tree: Path, place: Place, value: str) -> None:
    match = find(tree, place)
    text = match.string[: match.start(1)] + value + match.string[match.end(1) :]
    (tree / place.path).write_text(text, "utf-8")


def check_handwritten_rows(tree: Path) -> list[str]:
    """Notes on the bundles that have no line in the fixture yet. A line without its bundle
    is refused: no request can be built from it."""
    rows = json.loads((tree / "registry.json").read_bytes())["bundles"]
    listed = {row["id"] for row in rows}
    notes = []
    for name in ("requests.txt", "private/answers.txt"):
        lines = (tree / FIXTURE / name).read_text("utf-8").splitlines()
        keys = {line.split()[0] for line in lines if line and line[0] != "#"}
        if left := sorted(keys - listed):
            raise ValueError(
                f"{FIXTURE}{name}: a line for {', '.join(left)}, which the registry does not list."
                " A person removes it"
            )
        if missing := sorted(listed - keys):
            notes.append(
                f"`{FIXTURE}{name}` has no line for {', '.join(missing)}. A person writes it,"
                " as the fixture README describes, and the gate fails until then."
            )
    return notes


def measure(tree: Path) -> dict | str:
    """The locks of one tree, or why they cannot be measured."""
    try:
        return binding_locks.run(str(tree))
    except subprocess.CalledProcessError as error:
        return (error.stderr.strip().splitlines() or ["no output"])[-1]


def update_locks(tree: Path, base: Path) -> tuple[dict | None, dict, list[str]]:
    """Write every lock but the frozen ones, which must hold already."""
    notes = check_handwritten_rows(tree)
    before, after = each(measure, (base, tree))
    if isinstance(after, str):
        raise ValueError(f"the binding fixture cannot be measured: {after}")
    if isinstance(before, str):
        notes.append(
            f"The binding fixture of the last commit cannot be measured ({before}), so this report"
            " cannot name what moved in it."
        )
        before = None
    check_frozen(tree, before, after)
    for lock, places in WRITTEN.items():
        for place in places:
            put(tree, place, after[lock])
    files = binding_locks.fixture_files(tree)
    value = hashlib.sha256(binding_locks.listing(tree, files)).hexdigest()
    for place in LISTING:
        put(tree, place, value)
    return before, after, notes


def moved_answers(before: dict | None, after: dict) -> list[str]:
    """The answers that differ from the last commit, or that it does not have."""
    names = []
    for part in ANSWERS:
        old = (before or {}).get(part)
        if old is None:
            continue
        for key, value in sorted(after[part].items()):
            if old.get(key) != value:
                bundle, _, scenario = key.partition("|")
                where = (
                    f"{bundle}, scenario {scenario}" if scenario else f"control {key}"
                )
                names.append(where + ("" if key in old else " (new)"))
        names += [f"{key} (gone)" for key in sorted(old.keys() - after[part].keys())]
    return names


def check_frozen(tree: Path, before: dict | None, after: dict) -> None:
    stale = [
        (lock, place, held)
        for lock, (place, held) in FROZEN.items()
        if find(tree, place)[1] != after[lock]
    ]
    if not stale:
        return
    lines = []
    if any(held in ANSWERS for _, _, held in stale):
        lines += ["These answers of the binding fixture are not the frozen ones:", ""]
        lines += [f"- {name}" for name in moved_answers(before, after)] or [
            (
                "- none that differs from the last commit: it already holds the moved answer."
                " Compare with\n  the base of the branch (tools/lint/tests/binding_locks.py)."
            )
        ]
        lines.append("")
    texts = [held for _, _, held in stale if held not in ANSWERS]
    if texts:
        lines += ["These cleared texts of the binding fixture changed:", ""]
        lines += [*(f"- {text}" for text in texts), ""]
    lines += [
        "This command never freezes them again, and it has NOT checked them.",
        "That needs the independent check",
        f'that {README} describes under "Re-freezes".',
        "After that check, and only then, a person enters the digest by hand, here:",
        "",
        *(f"- {place.path} ({lock})" for lock, place, _ in stale),
    ]
    raise Refused("\n".join(lines) + "\n")


# ── What changed ─────────────────────────────────────────────────────────────


def flatten(value, label: str = "") -> Iterable[tuple[str, str]]:
    """Every text of a JSON document with its path. A list entry is named by its id or path."""
    if isinstance(value, str):
        yield label, value
        return
    if isinstance(value, dict):
        items = value.items()
    elif isinstance(value, list):
        items = [
            (row.get("id") or row.get("path") or n if isinstance(row, dict) else n, row)
            for n, row in enumerate(value)
        ]
    else:
        return
    for key, item in items:
        yield from flatten(item, f"{label}.{key}" if label else str(key))


def digests_in(name: str, data: bytes) -> dict[str, str]:
    """Every digest that a file states, by a label that a reader can find in it."""
    if name.endswith((".cxf.jsonld", ".rs")):
        return {}
    text = data.decode()
    if name.endswith(".json"):
        found = [(k, v) for k, v in flatten(json.loads(text)) if TOKEN.fullmatch(v)]
    else:
        found, above = [], ""
        for number, line in enumerate(text.splitlines(), start=1):
            for match in TOKEN.finditer(line):
                label = line[: match.start()].strip(" |`\"=:'")
                if not label and above.endswith(" = ("):
                    label = above.removesuffix(" = (")
                found.append((label or f"line {number}", match[0]))
            above = line
    labels: dict[str, str] = {}
    for label, value in found:
        same = sum(key.partition(" #")[0] == label for key in labels)
        labels[f"{label} #{same + 1}" if same else label] = value
    return labels


class Change(NamedTuple):
    """One digest of a file that changed."""

    path: str
    what: str
    old: str
    new: str


def changed_files(files: dict[str, bytes], tree: Path) -> dict[str, bytes]:
    """The new bytes of each file of the copy that differs from the tree it was taken from."""
    names = (p.relative_to(tree).as_posix() for p in tree.rglob("*") if p.is_file())
    now = {name: (tree / name).read_bytes() for name in sorted(names)}
    return {name: data for name, data in now.items() if files.get(name) != data}


def changes(files: dict[str, bytes], changed: dict[str, bytes]) -> list[Change]:
    rows = []
    for name, data in changed.items():
        old = digests_in(name, files[name]) if name in files else {}
        new = digests_in(name, data)
        inside = [
            Change(name, label, old.get(label, "none"), new.get(label, "none"))
            for label in dict.fromkeys([*old, *new])
            if old.get(label) != new.get(label)
        ]
        before = hashlib.sha256(files[name]).hexdigest() if name in files else "none"
        whole = Change(
            name, "the file itself", before, hashlib.sha256(data).hexdigest()
        )
        rows += inside or [whole]
    return rows


def still_quoted(tree: Path, files: Iterable[str], old: set[str]) -> list[str]:
    """The texts that name a value which is now replaced. Nobody but their author updates them."""
    values = {token.rpartition(":")[2] for token in old}
    found = []
    for name in sorted(files):
        path = tree / name
        if name.startswith(RECORDS) or not path.is_file():
            continue
        text = path.read_bytes().decode(errors="replace")
        for number, line in enumerate(text.splitlines(), start=1):
            hits = values.intersection(
                re.findall(r"\b(?:[0-9a-f]{64}|[0-9a-f]{32})\b", line)
            )
            found += [f"`{name}`, line {number}: `{value}`" for value in sorted(hits)]
    return found


def replace(
    root: Path, files: dict[str, bytes], changed: Iterable[str], tree: Path
) -> None:
    """Move the changed files of the copy into the tree: all of them, or none."""
    names = list(changed)
    kept = tree.parent / "kept"
    for name in names:
        path = root / name
        current = path.read_bytes() if path.is_file() else None
        if current != files.get(name):
            raise ValueError(f"{name} was edited while this command ran; run it again")
        if current is not None:
            (kept / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, kept / name)
            shutil.copymode(path, tree / name)
    done = []
    try:
        for name in names:
            done.append(name)
            os.replace(tree / name, root / name)
    except BaseException:
        for name in done:
            if name in files:
                os.replace(kept / name, root / name)
            else:
                (root / name).unlink(missing_ok=True)
        raise


# ── The report ───────────────────────────────────────────────────────────────


def table(header: str, rows: Iterable[tuple]) -> str:
    columns = header.count("|") + 1
    lines = [f"| {header} |", "|" + " --- |" * columns]
    return "\n".join([*lines, *(f"| {' | '.join(row)} |" for row in rows)])


def code(value: str) -> str:
    return value if value.startswith("none") else f"`{value}`"


def id_table(moves: Iterable[Move]) -> str:
    return table(
        "Bundle | Content id in the last commit | Content id now",
        [(f"`{m.bundle}`", code(m.old), code(m.new)) for m in moves],
    )


def requests_moved(before: dict, after: dict) -> list[str]:
    """The requests that moved, grouped by what moved in them."""
    groups: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for key in binding_locks.moved_keys(before, after, "request"):
        old, new = before["request"][key], after["request"][key]
        fields = sorted(f for f in old.keys() | new.keys() if old.get(f) != new.get(f))
        parts = [f"`{field}`" for field in fields if field != "sources"]
        if "sources" in fields:
            prior = {source[0]: source for source in old["sources"]}
            moved = [f"`{s[0]}`" for s in new["sources"] if prior.get(s[0]) != s]
            parts.append("source " + " ".join(moved) if moved else "`sources`")
        groups[", ".join(parts)][key.partition("|")[0]] += 1
    lines = []
    for what, names in sorted(groups.items()):
        listed = [n if count == 1 else f"{n} ({count})" for n, count in names.items()]
        lines.append(f"- {what}: {', '.join(listed)}")
    return lines


def section(text: str, heading: str) -> str:
    return text.partition(f"\n## {heading}\n")[2].partition("\n## ")[0]


def readme_note(base: Path, tree: Path) -> list[str]:
    """A reminder while the fixture README has no entry for the requests that moved."""
    old, new = (
        section((t / README).read_text("utf-8"), "Re-pins") for t in (base, tree)
    )
    if old != new:
        return []
    text = (
        f'`{README}` has no new entry under "Re-pins". Write it, then run this command again:'
        " the entry moves the digest of the fixture files."
    )
    return [text, ""]


def answers_note(before: dict, after: dict, moved: bool) -> list[str]:
    """What this command knows about the answers, which is never that they are right."""
    if names := moved_answers(before, after):
        head = (
            "**These answers differ from the last commit, and this command did NOT check"
            " them:**"
        )
        text = (
            "Their digest was entered by hand. The independent check that the fixture README"
            ' describes under "Re-freezes" must be recorded on the issue.'
        )
        return [head, "", *(f"- {name}" for name in names), "", text, ""]
    if not moved:
        return []
    total = sum(len(after[part]) for part in ANSWERS)
    text = (
        f"The {total} answers have the bytes of the last commit. That compares bytes. It is"
        " not the independent check of an answer, and the binder did not run."
    )
    return [text, ""]


def fixture_edits(base: Path, tree: Path) -> list[str]:
    """The frozen files of the binding fixture that differ from the last commit."""
    old, new = (
        {
            p.relative_to(t).as_posix(): p.read_bytes()
            for p in binding_locks.fixture_files(t)
        }
        for t in (base, tree)
    )
    return sorted(
        name
        for name in old.keys() | new.keys()
        if name != README and old.get(name) != new.get(name)
    )


def evidence_report(before: dict, after: dict, base: Path, tree: Path) -> list[str]:
    """What moved in the binding fixture since the last commit, for the entry in its README."""
    lines = []
    if moved := requests_moved(before, after):
        head = "Requests of the binding fixture that moved, by what moved in them:"
        lines += [head, "", *moved, "", *readme_note(base, tree)]
    lines += answers_note(before, after, bool(moved))
    if edited := fixture_edits(base, tree):
        head = (
            "Files of the binding fixture that a person changed since the last commit:"
        )
        lines += [head, "", *(f"- `{name}`" for name in edited), ""]
    return lines


def report(
    write: bool,
    commit: str,
    count: int,
    moves: list[Move],
    rows: list[Change],
    rest: list[str],
) -> str:
    files = len({row.path for row in rows})
    if not rows:
        head = "Nothing to do: every digest that this command writes is up to date. No file changed."
    elif write:
        head = f"Written: {len(rows)} digests in {files} files."
    else:
        head = f"Stale: {len(rows)} digests in {files} files. Nothing was written (--check)."
    lines = [head, ""]
    if moves:
        lines += [
            f"Content ids against the last commit, `{commit[:8]}`:",
            "",
            id_table(moves),
            "",
        ]
    else:
        lines += [
            f"No content id moved: {count} bundles compared with the last commit, `{commit[:8]}`.",
            "",
        ]
    if rows:
        cells = [(f"`{r.path}`", r.what, code(r.old), code(r.new)) for r in rows]
        lines += [table("File | Digest | Old | New", cells), ""]
    return "\n".join([*lines, *rest]).rstrip() + "\n"


# ── The command ──────────────────────────────────────────────────────────────


def update(
    root: Path,
    oce: Path,
    contract: tuple[str, dict],
    *,
    write: bool,
    allowed: Iterable[str] = (),
) -> tuple[int, str]:
    """Run every step on a copy of `root`, and with `write` replace the files that differ.

    Returns the exit code and the report. An exception means that `root` is as it was.
    """
    commit = git(root, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    (root / "target").mkdir(exist_ok=True)
    with TemporaryDirectory(
        dir=root / "target", prefix="digests-", ignore_cleanup_errors=True
    ) as scratch:
        tree, base = Path(scratch) / "tree", Path(scratch) / "base"
        files = snapshot(root)
        unpack(files, tree)
        export(root, commit, base)
        emit_graphs(tree, oce)
        ids = content_ids(tree, oce)
        moved, added = compare_ids(claimed_ids(base), ids)
        check_ids(moved, added, set(allowed))
        stamp_bundles(tree, oce, ids)
        _, index = index_bytes(tree, *contract)
        (tree / "registry.json").write_bytes(index)
        package.write(tree)
        before, after, notes = update_locks(tree, base)

        changed = changed_files(files, tree)
        rows = changes(files, changed)
        rest = evidence_report(before, after, base, tree) if before else []
        old = {row.old for row in rows} | {move.old for move in moved}
        if quoted := still_quoted(tree, files, old - {row.new for row in rows}):
            rest += [
                "Texts that still quote a replaced value. Their author updates them:",
                "",
            ]
            rest += [*(f"- {line}" for line in quoted), ""]
        rest += [line for note in notes for line in (note, "")]
        if write:
            replace(root, files, changed, tree)
    text = report(write, commit, len(ids), [*moved, *added], rows, rest)
    return (1 if rows and not write else 0), text


def pinned_oce(root: Path) -> Path:
    """The `oce` that the gate built and recorded at `ENGINE_PIN`."""
    try:
        verifier_digest(None)
    except (OSError, ValueError, RuntimeError) as error:
        why = getattr(error, "strerror", None) or error
        raise ValueError(
            f"{OCE} is not the oce of ENGINE_PIN ({why}); run bash .agents/gate.sh first"
        ) from error
    return root / OCE


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Bring every digest of the library up to date after an edit.",
        epilog="Exit codes: 0 up to date or written, 1 stale (--check), 2 could not finish,"
        " 3 needs a decision. The module's docstring has the details.",
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="report only; write nothing")
    mode.add_argument("--write", action="store_true", help="write every stale digest")
    parser.add_argument(
        OPTION,
        dest="allowed",
        nargs="+",
        action="extend",
        default=[],
        metavar="ID",
        help="the bundles whose content id moves on purpose",
    )
    options = parser.parse_args(arguments)
    try:
        status, text = update(
            ROOT,
            pinned_oce(ROOT),
            pinned_contract(ROOT),
            write=options.write,
            allowed=options.allowed,
        )
    except Refused as refusal:
        print(f"REFUSED. Nothing was written.\n\n{refusal}", end="", file=sys.stderr)
        return 3
    except Exception as error:  # noqa: BLE001 - a crash must not read as "stale", which is 1
        kind = "" if isinstance(error, ValueError) else f"{type(error).__name__}: "
        print(f"update_digests: {kind}{error}\nNothing was written.", file=sys.stderr)
        return 2
    print(text, end="")
    return status


if __name__ == "__main__":
    sys.exit(main())

"""The library as a commit or the working tree holds it: what the tools share that compare two."""

import contextlib
import io
import json
import subprocess
import tarfile
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import NamedTuple

from tools.lint.fault_bundle import read_card
from tools.lint.vector_receipt import load_receipt

UPSTREAM = "origin/development"


@contextlib.contextmanager
def reading(name: str):
    """Name the file that cannot be read, whatever is wrong with it."""
    try:
        yield
    except Exception as error:
        raise ValueError(
            f"{name} cannot be read ({type(error).__name__}: {error})"
        ) from error


def git(root: Path, *arguments: str) -> bytes:
    result = subprocess.run(
        ["git", *arguments], cwd=root, capture_output=True, check=False
    )
    if result.returncode:
        raise ValueError(
            f"git {arguments[0]}: {result.stderr.decode(errors='replace').strip()}"
        )
    return result.stdout


def head(root: Path) -> str:
    return git(root, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()


class Bases(NamedTuple):
    """The commits that a run compares the tree with."""

    last: str
    # The merge base with UPSTREAM, or None in a clone that has none.
    fork: str | None

    @property
    def report(self) -> str:
        """The commit that the report starts from."""
        return self.fork or self.last

    @property
    def since(self) -> str:
        if self.fork:
            return f"since the merge base, `{self.fork[:8]}`"
        return f"since the last commit only, `{self.last[:8]}`"

    @property
    def text(self) -> str:
        if self.fork:
            also = ", which is also the last commit" if self.fork == self.last else ""
            return f"Compared with the merge base with `{UPSTREAM}`, `{self.fork[:8]}`{also}."
        return (
            f"Compared since the last commit only, `{self.last[:8]}`: this clone has no merge base"
            f" with `{UPSTREAM}`. What earlier commits of the branch moved is NOT listed."
        )


def find_bases(root: Path) -> Bases:
    last = head(root)
    try:
        fork = git(root, "merge-base", last, f"refs/remotes/{UPSTREAM}")
    except ValueError:
        return Bases(last, None)
    return Bases(last, fork.decode().strip())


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


def claimed_ids(tree: Path, where: str) -> dict[str, set[str]]:
    """Every content id that a tree states for a bundle: stamp, receipt and registry row.

    `where` says in an error which tree that is.
    """
    claims = defaultdict(set)
    with reading(f"registry.json {where}"):
        for row in json.loads((tree / "registry.json").read_bytes())["bundles"]:
            claims[row["id"]].add(row["content_id"])
    for directory in bundles(tree):
        name = directory.relative_to(tree).as_posix()
        with reading(f"{name} {where}"):
            card, _ = read_card(directory)
            claims[card["id"]].add((card.get("verified") or {}).get("content_id"))
        receipt = directory / "receipt.json"
        if receipt.is_file():
            # An older commit's receipt can have another format, so only the decoding is shared.
            with reading(f"{name}/receipt.json {where}"):
                claims[card["id"]].add(load_receipt(receipt)["content_id"])
    return {bundle: ids - {None} for bundle, ids in claims.items()}


def table(header: str, rows: Iterable[tuple]) -> str:
    columns = header.count("|") + 1
    lines = [f"| {header} |", "|" + " --- |" * columns]
    return "\n".join([*lines, *(f"| {' | '.join(row)} |" for row in rows)])


def code(value: str) -> str:
    return value if value.startswith("none") else f"`{value}`"

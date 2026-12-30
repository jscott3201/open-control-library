#!/usr/bin/env python3
"""A release of the library is cut only with `ENGINE_PIN` on the commit of a released engine tag.

Between releases the pin may be any engine commit, so this check applies to a release only. It is
an unconditional step of release-gate.yml, and decides from the event that started the run:

  pull request into `main`      checked: the release pull request
  push to `main`                checked: the release commit, before it is tagged
  manual dispatch on `main`     checked
  push to `development`         not checked, and the output says so
  daily run                     not checked, and the output says so
  manual dispatch elsewhere     not checked, and the output says so
  anything else                 fails, as does an event name, a ref or a base branch that is
                                missing, empty or not in the form GitHub gives it

The local release steps (AGENTS.md, "Release") pass `--release`, which checks whatever the event.
pr-gate.yml and .agents/gate.sh never run this check, only its offline tests.

A released engine tag is `vMAJOR.MINOR.PATCH`, with no leading zero, in the engine's repository.
Such a tag may be annotated: it then has an object id of its own, and the check compares the pin
with the commit that the tag points to. The tags are read from the repository itself, never from a
checkout, whose tags can be old or local. That list does not give the type of an object, and git
can tag a tree, so the one object that the pin names is fetched, without history or files, to see
that it is a commit. When the pin is on no tag, the history is fetched, without files, to name the
nearest tags. Every error (no network, a refused request, an empty or unreadable tag
list, a malformed pin) fails the check. Standard library and git only.

Usage: python3 .github/scripts/release_engine_pin.py [--release]
"""

from __future__ import annotations

import contextlib
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

REPO = Path(__file__).resolve().parents[2]
ENGINE_URL = "https://github.com/jscott3201/open-control-engine.git"
GIT_TIMEOUT_SECONDS = 180
COMMIT = re.compile(r"[0-9a-f]{40}")
LISTED = re.compile(r"(?P<id>[0-9a-f]{40})\trefs/tags/(?P<name>\S+?)(?P<peeled>\^\{\})?")
RELEASE_TAG = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
WHAT_TO_DO = (
    "A library release pins a released engine. Release the engine first and move ENGINE_PIN to the"
    " commit of its new tag, or release the library with ENGINE_PIN on the commit of the last"
    " engine tag. A move of the pin is a pull request under its own issue (AGENTS.md, \"Release\")."
)


class CheckError(Exception):
    """The release must not go ahead."""


class Tag(NamedTuple):
    name: str
    object_id: str
    commit: str


def is_release(environment: Mapping[str, str]) -> tuple[bool, str]:
    """Whether the run is one of a release, and the event in words. Fail on anything unknown."""

    # The event and the base branch need no check of their own: a rule below names each value that
    # it takes, and any other one, a missing one included, reaches the failure at the end.
    event = environment.get("GITHUB_EVENT_NAME", "")
    ref = environment.get("GITHUB_REF", "")
    base = environment.get("GITHUB_BASE_REF", "")
    if not re.fullmatch(r"refs/(?:heads|tags|pull)/\S+", ref):
        raise CheckError(
            f"cannot tell whether this run is a release: GITHUB_REF is {ref!r}. Outside GitHub"
            " Actions, pass --release"
        )
    if event == "pull_request":
        if base == "main" and ref.startswith("refs/pull/"):
            return True, "pull request into main"
    elif event == "push" and ref == "refs/heads/main":
        return True, "push to main"
    elif event == "push" and ref == "refs/heads/development":
        return False, "push to development"
    elif event == "schedule" and ref.startswith("refs/heads/"):
        return False, "daily run"
    elif event == "workflow_dispatch" and not ref.startswith("refs/pull/"):
        return ref == "refs/heads/main", f"manual dispatch on {ref}"
    raise CheckError(
        f"cannot tell whether this run is a release: no rule for the event {event!r} on {ref!r}"
        f" with the base branch {base!r}"
    )


def read_pin(path: Path) -> str:
    try:
        # Bytes, because a text read turns CRLF and CR into the line feed that the file must have.
        text = path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise CheckError(f"cannot read ENGINE_PIN: {error}") from error
    pin = text.removesuffix("\n")
    if not COMMIT.fullmatch(pin):
        raise CheckError(f"ENGINE_PIN does not hold one lower-case 40-hex commit: {text[:80]!r}")
    return pin


def git(purpose: str, *arguments: str) -> str:
    environment = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"}
    try:
        result = subprocess.run(
            ["git", *arguments], env=environment, text=True, capture_output=True, check=False,
            timeout=GIT_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired, UnicodeDecodeError) as error:
        raise CheckError(f"cannot {purpose}: {error}") from error
    if result.returncode != 0:
        detail = result.stderr.strip() or f"git exited with {result.returncode}"
        raise CheckError(f"cannot {purpose}: {detail}")
    return result.stdout


def release_tags(engine: str) -> list[Tag]:
    """The release tags of the engine's repository, in version order, each with its commit."""
    objects: dict[str, str] = {}
    peeled: dict[str, str] = {}
    listing = git("list the engine's tags", "ls-remote", "--tags", engine)
    for line in listing.splitlines():
        entry = LISTED.fullmatch(line)
        if not entry:
            raise CheckError(f"cannot read the engine's tag list: {line[:200]!r}")
        # An annotated tag is listed twice: its own object, then with ^{} what it points to.
        (peeled if entry["peeled"] else objects)[entry["name"]] = entry["id"]
    tags = [
        Tag(name, object_id, peeled.get(name, object_id))
        for name, object_id in objects.items() if RELEASE_TAG.fullmatch(name)
    ]
    if not tags:
        raise CheckError("the engine's repository lists no release tag (vMAJOR.MINOR.PATCH)")
    return sorted(
        tags, key=lambda tag: [int(part) for part in RELEASE_TAG.fullmatch(tag.name).groups()]
    )


def commits(count: int) -> str:
    return f"{count} commit" + ("" if count == 1 else "s")


@contextlib.contextmanager
def scratch_repository() -> Iterator[str]:
    """An empty repository for the time of the block, as the option that makes git use it."""
    with tempfile.TemporaryDirectory(prefix="release-engine-pin-") as scratch:
        store = f"--git-dir={scratch}/engine.git"
        git("create a scratch repository", store, "init", "--bare", "--quiet")
        yield store


def object_type(object_id: str, engine: str) -> str:
    """The type of one object of the engine's repository, fetched without history or files."""
    with scratch_repository() as store:
        purpose = f"fetch {object_id} from the engine's repository"
        git(purpose, store, "fetch", "--quiet", "--no-tags", "--depth=1", "--filter=tree:0",
            engine, object_id)
        return git(f"read the type of {object_id}", store, "cat-file", "-t", object_id).strip()


def nearest_tags(pin: str, tags: Sequence[Tag], engine: str) -> list[str]:
    """One line each for the last release tag before the pin and the first one after it.

    A side with no tag says so. With no tag on either side, the nearest one on another line of
    history is named too.
    """
    before, after, beside = [], [], []
    with scratch_repository() as store:
        fetch = (store, "fetch", "--quiet", "--no-tags", "--filter=tree:0", engine)
        git("fetch the history of the engine's tags", *fetch, *sorted({tag.commit for tag in tags}))
        git(f"fetch {pin} from the engine's repository", *fetch, pin)
        for tag in tags:
            counts = git(f"compare the pin with {tag.name}", store, "rev-list", "--left-right",
                         "--count", f"{tag.commit}...{pin}")
            tag_only, pin_only = (int(count) for count in counts.split())
            if tag_only == 0:
                before.append((pin_only, tag))
            elif pin_only == 0:
                after.append((tag_only, tag))
            else:
                beside.append((tag_only + pin_only, tag))

    lines = []
    for side, where in ((before, "before"), (after, "after")):
        if side:
            distance, tag = min(side, key=lambda entry: entry[0])
            lines.append(f"nearest tag {where} the pin: {tag.name} ({tag.commit}),"
                         f" {commits(distance)} {where} it")
        else:
            lines.append(f"nearest tag {where} the pin: none")
    if beside and not before and not after:
        distance, tag = min(beside, key=lambda entry: entry[0])
        lines.append(f"nearest tag on another line of history: {tag.name} ({tag.commit}),"
                     f" {commits(distance)} apart")
    return lines


def check(pin: str, engine: str) -> str:
    """Return the line that names the pin's tag; raise CheckError when the pin has none."""
    tags = release_tags(engine)
    names = [tag.name for tag in tags if tag.commit == pin]
    if names:
        engines = " and ".join(names)
        kind = object_type(pin, engine)
        if kind != "commit":
            raise CheckError(f"ENGINE_PIN {pin}, to which engine {engines} points, is a {kind},"
                             " not a commit")
        return f"ok: ENGINE_PIN {pin} is the commit of engine {engines}"
    for tag in tags:
        if tag.object_id == pin:
            raise CheckError(
                f"ENGINE_PIN {pin} is the tag object of engine {tag.name}, not a commit. The"
                f" commit that the tag points to is {tag.commit}"
            )
    message = f"ENGINE_PIN {pin} is not the commit of a released engine tag"
    try:
        lines = nearest_tags(pin, tags, engine)
    except CheckError as error:
        lines = [f"the nearest tags are not known: {error}",
                 f"last engine tag: {tags[-1].name} ({tags[-1].commit})"]
    raise CheckError("\n  ".join([message, *lines, WHAT_TO_DO]))


def main(
    arguments: Sequence[str], environment: Mapping[str, str], pin_file: Path = REPO / "ENGINE_PIN",
    engine: str = ENGINE_URL,
) -> int:
    if list(arguments) not in ([], ["--release"]):
        print("usage: python3 .github/scripts/release_engine_pin.py [--release]", file=sys.stderr)
        return 2
    try:
        release, event = (True, "--release") if arguments else is_release(environment)
        if not release:
            print(f"release engine pin: NOT CHECKED: this run is no release ({event}). Between"
                  " releases ENGINE_PIN may be any engine commit.")
            return 0
        print(f"release engine pin: checking a release ({event})", flush=True)
        print(f"release engine pin: {check(read_pin(pin_file), engine)}")
    except CheckError as error:
        print(f"release engine pin: FAIL: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))

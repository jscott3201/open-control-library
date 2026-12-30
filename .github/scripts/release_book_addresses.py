#!/usr/bin/env python3
"""A release of the library goes ahead only when the list of the book's addresses is of the last one.

tools/book/published-addresses.json lists the addresses of the published book, and the gate holds
every build to it. Only the tag of a release can be recorded, so the list is recorded after each
release, by a pull request of its own (AGENTS.md, "Release"). When nobody does that, the new
addresses of that release can be removed with a green gate. This check stops the next release then.

release-pin.yml runs it, beside release_engine_pin.py and for the same two events. The newest tag
`vMAJOR.MINOR.PATCH` counts, read from the library's repository itself, but not a tag on the commit
that is checked out: that is the release itself, when its run on `main` is repeated after the tag.
The script passes there and says that the list of that tag is still to be recorded.
Every error fails the check. Standard library and git only.

Usage: python3 .github/scripts/release_book_addresses.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from release_engine_pin import CheckError, git, release_tags

REPO = Path(__file__).resolve().parents[2]
LIST = "tools/book/published-addresses.json"
RECORD = "python3 tools/book/addresses.py record"
LIBRARY_URL = "https://github.com/jscott3201/open-control-library.git"


def check(repository: Path, library: str) -> str:
    """Return the line that names the release of the list; raise CheckError when it is another."""
    try:
        listed = json.loads((repository / LIST).read_bytes())
        release, commit = listed["release"], listed["commit"]
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as error:
        raise CheckError(f"cannot read the release of {LIST}: {error!r}") from error
    head = git("read the commit that is checked out", "-C", str(repository), "rev-parse", "HEAD").strip()
    every = release_tags(library, "the library's")
    here = [tag for tag in every if tag.commit == head]
    tags = [tag for tag in every if tag.commit != head]
    if here and (release, commit) == (here[-1].name, head):
        return f"ok: {LIST} is of {release}, the release on this commit"
    if not tags:
        raise CheckError("the library has no release tag before this commit")
    last = tags[-1]
    if (release, commit) != (last.name, last.commit):
        raise CheckError(
            f"{LIST} is of {release} at {commit}, and the last release is {last.name} at"
            f" {last.commit}. Record it by a pull request into development, before this release"
            f" (book/README.md): {RECORD} {last.name} --texts ..."
        )
    if here:
        return (f"ok: {LIST} is of {last.name}, the last release before this commit. TO DO: this commit"
                f" is {here[-1].name}, and its list is not recorded yet. Record it by a pull request into"
                f" development (book/README.md): {RECORD} {here[-1].name} --texts ...")
    return f"ok: {LIST} is of {last.name}, the last release"


def main(repository: Path = REPO, library: str = LIBRARY_URL) -> int:
    try:
        print(f"release book addresses: {check(repository, library)}")
    except CheckError as error:
        print(f"release book addresses: FAIL: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

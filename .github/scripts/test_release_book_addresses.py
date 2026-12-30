"""Tests of release_book_addresses.py, on throwaway local repositories and without the network."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import release_book_addresses as release_addresses  # noqa: E402
from test_gate_scripts import git  # noqa: E402


class ListOfTheLastRelease(unittest.TestCase):
    """The library here: v0.9.0 annotated on the first of three commits, v0.10.0 on the second, and
    names on the third that are no release tags."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        git(self.root, "init", "--quiet", "--initial-branch=main")
        self.commits = []
        for number in range(3):
            git(self.root, "commit", "--quiet", "--allow-empty", f"--message=commit {number}")
            self.commits.append(git(self.root, "rev-parse", "HEAD").strip())
        git(self.root, "tag", "--annotate", "--message=release", "v0.9.0", self.commits[0])
        git(self.root, "tag", "v0.10.0", self.commits[1])
        for name in ("v0.11.0-rc.1", "v0.11", "0.12.0"):
            git(self.root, "tag", name, self.commits[2])

    def call(self, release, commit, library=None):
        path = self.root / release_addresses.LIST
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"release": release, "commit": commit}))
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            status = release_addresses.main(self.root, str(library or self.root))
        return status, output.getvalue() + errors.getvalue()

    def test_the_list_of_the_newest_tag_passes(self):
        status, said = self.call("v0.10.0", self.commits[1])
        self.assertEqual(status, 0, said)
        self.assertIn("is of v0.10.0, the last release", said)

    def test_the_list_of_an_older_release_or_of_another_commit_fails(self):
        for release, commit in (("v0.9.0", self.commits[0]), ("v0.10.0", self.commits[0]),
                                ("v0.9.0", self.commits[1]),
                                ("v0.11.0-rc.1", self.commits[2])):
            with self.subTest(release=release, commit=commit):
                status, said = self.call(release, commit)
                self.assertEqual(status, 1)
                self.assertIn(f"the last release is v0.10.0 at {self.commits[1]}", said)
                self.assertIn("addresses.py record v0.10.0", said)

    def test_a_repeated_run_on_the_release_commit_does_not_ask_for_its_own_list(self):
        git(self.root, "tag", "--annotate", "--message=release", "v0.11.0", self.commits[2])
        status, said = self.call("v0.10.0", self.commits[1])
        self.assertEqual(status, 0, said)
        self.assertIn("is of v0.10.0, the last release before this commit", said)
        self.assertIn("this commit is v0.11.0, and its list is not recorded yet", said)
        self.assertIn("addresses.py record v0.11.0", said)
        self.assertEqual(self.call("v0.9.0", self.commits[0])[0], 1)
        # The list was recorded here, and is not committed yet.
        status, said = self.call("v0.11.0", self.commits[2])
        self.assertEqual(status, 0, said)
        self.assertIn("is of v0.11.0, the release on this commit", said)
        self.assertEqual(self.call("v0.11.0", self.commits[1])[0], 1)
        git(self.root, "commit", "--quiet", "--allow-empty", "--message=after the release")
        status, said = self.call("v0.10.0", self.commits[1])
        self.assertEqual(status, 1)
        self.assertIn("the last release is v0.11.0", said)

    def test_a_first_release_has_no_list_to_compare_with_and_fails(self):
        git(self.root, "tag", "--delete", "v0.9.0", "v0.10.0")
        git(self.root, "tag", "v0.11.0", self.commits[2])
        status, said = self.call("v0.10.0", self.commits[1])
        self.assertEqual(status, 1)
        self.assertIn("the library has no release tag before this commit", said)

    def test_what_cannot_be_read_fails(self):
        for library, message in ((self.root / "none", "cannot list the library's tags"),):
            status, said = self.call("v0.10.0", self.commits[1], library)
            self.assertEqual(status, 1)
            self.assertIn(message, said)
        for text in ("[]", "{", "[" * 100_000):
            (self.root / release_addresses.LIST).write_text(text)
            with self.subTest(text=text[:5]), self.assertRaisesRegex(
                    release_addresses.CheckError, "cannot read the release"):
                release_addresses.check(self.root, str(self.root))


if __name__ == "__main__":
    unittest.main()

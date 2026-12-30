"""Tests of release_engine_pin.py: that every run checks, and what it accepts as a release's pin.

No case touches the network: the engine is a throwaway local repository, or a stub `git` that
fails in one chosen command. Each refusal is matched on its message, so that a case that fails for
another reason than the one it names does not pass.
"""

import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import release_engine_pin as release_pin  # noqa: E402
from test_gate_scripts import SCRIPTS, git, run  # noqa: E402

ABSENT = "0123456789abcdef0123456789abcdef01234567"
# A pre-release, a word, a tag of two parts, one with no `v`, one with a leading zero in each of its
# parts in turn, one with digits that are not ASCII, and one with such a digit after the first digit
# of each of its parts in turn.
NO_RELEASE_TAGS = ("v0.10.0-rc.1", "vendored", "v7.7", "0.9.1", "v00.9.1", "v0.014.0", "v0.9.01",
                   "v0.\u0661\u0660.1", "v1\u0660.9.1", "v0.1\u0660.1", "v0.9.1\u0660")


class Fixture(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.pin_file = self.folder / "ENGINE_PIN"

    def call(self, arguments=("--release",), pin=None, engine="no-engine"):
        """The check's exit status, output and errors, on this pin and this engine."""
        if pin is not None:
            self.pin_file.write_bytes(pin.encode("utf-8"))
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            status = release_pin.main(arguments, self.pin_file, str(engine))
        return status, output.getvalue(), errors.getvalue()

    def refused(self, *messages, **call):
        status, output, errors = self.call(**call)
        self.assertEqual(status, 1, output + errors)
        self.assertNotIn("ok:", output)
        for message in messages:
            self.assertIn(message, errors)
        return errors


class Command(Fixture):
    def test_every_run_checks_the_pin_whatever_started_it(self):
        """No event, and no missing flag, makes the check pass over a pin it did not look at."""
        for arguments in ((), ("--release",)):
            for event, ref in (("push", "refs/heads/development"), ("schedule", "refs/heads/main"),
                               ("pull_request", "refs/pull/7/merge"), ("", "")):
                with self.subTest(arguments=arguments, event=event), mock.patch.dict(
                    os.environ, GITHUB_EVENT_NAME=event, GITHUB_REF=ref
                ):
                    self.refused("ENGINE_PIN does not hold", arguments=arguments, pin="malformed\n")

    def test_another_argument_is_refused(self):
        for arguments in (["--relase"], ["--release", "--release"], ["main"]):
            with self.subTest(arguments=arguments):
                self.assertEqual(self.call(arguments)[0], 2)


class PinOfARelease(Fixture):
    """The engine here: four commits in a line, v0.9.0 annotated on the first, v0.10.0 lightweight
    on the fourth, and tags on the second that are no release tags."""

    def setUp(self):
        super().setUp()
        self.engine = self.folder / "engine"
        self.engine.mkdir()
        git(self.engine, "init", "--quiet", "--initial-branch=main")
        # As GitHub does: a commit is fetched by its id, and a filter is honoured.
        git(self.engine, "config", "uploadpack.allowAnySHA1InWant", "true")
        git(self.engine, "config", "uploadpack.allowFilter", "true")
        self.commits = [self.commit(f"commit {number}") for number in range(4)]
        git(self.engine, "tag", "--annotate", "--message=release", "v0.9.0", self.commits[0])
        git(self.engine, "tag", "v0.10.0", self.commits[3])
        for name in NO_RELEASE_TAGS:
            git(self.engine, "tag", name, self.commits[1])

    def commit(self, message):
        git(self.engine, "commit", "--quiet", "--allow-empty", f"--message={message}")
        return git(self.engine, "rev-parse", "HEAD")

    def failing_git(self, command):
        """Put a `git` first on the PATH that fails like a refused request when it runs `command`
        and is the real one otherwise."""
        stub = self.folder / "bin" / "git"
        stub.parent.mkdir()
        stub.write_text(
            "#!/usr/bin/env bash\n"
            f'for word in "$@"; do\n  if [ "$word" = {command} ]; then\n'
            "    echo 'fatal: the requested URL returned error: 429' >&2\n    exit 128\n"
            f'  fi\ndone\nexec {shutil.which("git")} "$@"\n', encoding="utf-8",
        )
        stub.chmod(0o755)
        path = mock.patch.dict(os.environ, PATH=f"{stub.parent}{os.pathsep}{os.environ['PATH']}")
        path.start()
        self.addCleanup(path.stop)

    def test_the_commit_of_an_annotated_tag_passes(self):
        status, output, errors = self.call(pin=self.commits[0] + "\n", engine=self.engine)
        self.assertEqual((status, errors), (0, ""))
        self.assertIn(f"ok: ENGINE_PIN {self.commits[0]} is the commit of engine v0.9.0\n", output)

    def test_the_commit_of_a_lightweight_tag_passes(self):
        status, output, errors = self.call(pin=self.commits[3] + "\n", engine=self.engine)
        self.assertEqual((status, errors), (0, ""))
        self.assertIn(f"ok: ENGINE_PIN {self.commits[3]} is the commit of engine v0.10.0\n", output)

    def test_a_commit_with_no_tag_fails_and_the_nearest_tags_are_named(self):
        self.refused(
            f"ENGINE_PIN {self.commits[2]} is not the commit of a released engine tag",
            f"nearest tag before the pin: v0.9.0 ({self.commits[0]}), 2 commits before it",
            f"nearest tag after the pin: v0.10.0 ({self.commits[3]}), 1 commit after it",
            "Release the engine first",
            pin=self.commits[2] + "\n", engine=self.engine,
        )

    def test_a_tag_that_is_no_release_tag_does_not_count(self):
        errors = self.refused("is not the commit of a released engine tag",
                              pin=self.commits[1] + "\n", engine=self.engine)
        for name in NO_RELEASE_TAGS:
            self.assertNotIn(name, errors)

    def test_the_object_of_an_annotated_tag_is_not_its_commit(self):
        tag_object = git(self.engine, "rev-parse", "refs/tags/v0.9.0")
        self.assertNotEqual(tag_object, self.commits[0])
        self.refused("is the tag object of engine v0.9.0, not a commit",
                     f"points to is {self.commits[0]}", pin=tag_object + "\n", engine=self.engine)

    def test_a_release_tag_on_a_tree_is_not_a_commit(self):
        tree = git(self.engine, "rev-parse", "HEAD^{tree}")
        for tag in (("v0.12.0",), ("--annotate", "--message=release", "v0.12.0")):
            with self.subTest(tag=tag):
                git(self.engine, "tag", "--force", *tag, tree)
                self.refused(f"ENGINE_PIN {tree}, to which engine v0.12.0 points, is a tree",
                             pin=tree + "\n", engine=self.engine)

    def test_a_release_commit_whose_tag_does_not_exist_fails(self):
        release = self.commit("release: 0.11.0, not tagged yet")
        pin = release + "\n"
        self.refused("is not the commit of a released engine tag",
                     f"nearest tag before the pin: v0.10.0 ({self.commits[3]}), 1 commit before it",
                     "nearest tag after the pin: none", pin=pin, engine=self.engine)
        git(self.engine, "tag", "v0.11.0")
        self.assertEqual(self.call(pin=pin, engine=self.engine)[0], 0)
        git(self.engine, "tag", "--delete", "v0.11.0")
        self.refused("nearest tag after the pin: none", pin=pin, engine=self.engine)

    def test_a_pin_on_another_line_of_history_names_a_tag_there(self):
        git(self.engine, "checkout", "--quiet", "--orphan", "other")
        other = self.commit("another root")
        self.refused("nearest tag before the pin: none", "nearest tag after the pin: none",
                     "nearest tag on another line of history: v0.9.0"
                     f" ({self.commits[0]}), 2 commits apart", pin=other + "\n", engine=self.engine)

    def test_a_commit_the_engine_does_not_have_fails(self):
        self.refused("is not the commit of a released engine tag", "the nearest tags are not known",
                     f"cannot fetch {ABSENT}", "last engine tag: v0.10.0",
                     pin=ABSENT + "\n", engine=self.engine)

    def test_a_malformed_pin_fails(self):
        commit = self.commits[0]
        for pin in ("", "\n", "v0.9.0\n", commit[:12] + "\n", commit + "0\n",
                    ABSENT.upper() + "\n", f" {commit}\n", f"{commit}\n\n",
                    f"{commit}\n{commit}\n", f"{commit}\r\n", f"{commit}\r", f"{commit}\n\r"):
            with self.subTest(pin=pin):
                self.refused("does not hold one lower-case 40-hex commit", pin=pin,
                             engine=self.engine)

    def test_a_missing_pin_file_fails(self):
        self.refused("cannot read ENGINE_PIN", engine=self.engine)

    def test_an_empty_tag_list_fails(self):
        for name in git(self.engine, "tag", "--list", "v0.*.0").split():
            git(self.engine, "tag", "--delete", name)
        self.refused("lists no release tag", pin=self.commits[0] + "\n", engine=self.engine)
        for name in git(self.engine, "tag", "--list").split():
            git(self.engine, "tag", "--delete", name)
        self.refused("lists no release tag", pin=self.commits[0] + "\n", engine=self.engine)

    def test_an_engine_that_cannot_be_reached_fails(self):
        self.refused("cannot list the engine's tags", pin=self.commits[0] + "\n",
                     engine=self.folder / "no-such-repository")

    def test_a_refused_tag_list_fails_a_pin_that_is_on_a_tag(self):
        self.failing_git("ls-remote")
        self.refused("cannot list the engine's tags", "error: 429", pin=self.commits[0] + "\n",
                     engine=self.engine)

    def test_the_command_reports_a_failed_check_in_its_exit_status(self):
        self.failing_git("ls-remote")
        for arguments in ((), ("--release",)):
            with self.subTest(arguments=arguments):
                script = [sys.executable, str(SCRIPTS / "release_engine_pin.py"), *arguments]
                result = run(script, self.folder)
                self.assertEqual((result.returncode, result.stdout), (1, ""))
                self.assertIn("cannot list the engine's tags", result.stderr)

    def test_a_tagged_pin_whose_type_cannot_be_read_fails(self):
        self.failing_git("fetch")
        self.refused(f"cannot fetch {self.commits[0]}", "error: 429", pin=self.commits[0] + "\n",
                     engine=self.engine)

    def test_a_refused_history_still_fails_and_names_the_last_tag(self):
        self.failing_git("fetch")
        self.refused("is not the commit of a released engine tag", "the nearest tags are not known",
                     "error: 429", f"last engine tag: v0.10.0 ({self.commits[3]})",
                     pin=self.commits[2] + "\n", engine=self.engine)

    def test_an_unreadable_tag_list_or_a_git_that_does_not_answer_fails(self):
        listing = f"{self.commits[0]}\trefs/tags/v0.9.0\n<html>\n"
        answers = {
            "cannot read the engine's tag list": mock.Mock(returncode=0, stdout=listing),
            "timed out": release_pin.subprocess.TimeoutExpired("git", 180),
            "No such file": FileNotFoundError(2, "No such file or directory", "git"),
        }
        for message, answer in answers.items():
            with self.subTest(message), mock.patch.object(
                release_pin.subprocess, "run", side_effect=[answer]
            ):
                self.refused(message, pin=self.commits[0] + "\n", engine=self.engine)


if __name__ == "__main__":
    unittest.main()

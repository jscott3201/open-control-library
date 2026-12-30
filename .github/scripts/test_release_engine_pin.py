"""Tests of release_engine_pin.py: which runs it checks, and what it accepts as a release's pin.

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

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

import release_engine_pin as release_pin  # noqa: E402
from test_gate_scripts import REPO, SCRIPTS, git, run  # noqa: E402

ABSENT = "0123456789abcdef0123456789abcdef01234567"
# A pre-release, a word, a tag of two parts, one with no `v`, one with a leading zero in each of its
# parts in turn, and one with digits that are not ASCII.
NO_RELEASE_TAGS = ("v0.10.0-rc.1", "vendored", "v7.7", "0.9.1", "v00.9.1", "v0.014.0", "v0.9.01",
                   "v0.\u0661\u0660.1")
NOT_CHECKED = "NOT CHECKED: this run is no release"
UNKNOWN = "cannot tell whether this run is a release"


def event(name, ref, base=""):
    """The variables GitHub sets for a run; GITHUB_BASE_REF is empty but for a pull request."""
    return {"GITHUB_EVENT_NAME": name, "GITHUB_REF": ref, "GITHUB_BASE_REF": base}


# The rows of the trigger table: what each run is, its event, and whether the pin is checked.
TRIGGERS = [
    ("a release pull request", event("pull_request", "refs/pull/7/merge", "main"), True),
    ("a push to main", event("push", "refs/heads/main"), True),
    ("a dispatch on main", event("workflow_dispatch", "refs/heads/main"), True),
    ("a push to development", event("push", "refs/heads/development"), False),
    ("the daily run", event("schedule", "refs/heads/development"), False),
    ("the daily run, with main as the default branch", event("schedule", "refs/heads/main"), False),
    ("a dispatch on development", event("workflow_dispatch", "refs/heads/development"), False),
    ("a dispatch on a branch", event("workflow_dispatch", "refs/heads/ci/main"), False),
    ("a dispatch on a tag", event("workflow_dispatch", "refs/tags/main"), False),
]
UNKNOWN_EVENTS = [
    ("an event with no rule", event("merge_group", "refs/heads/main")),
    ("a pull request into development", event("pull_request", "refs/pull/7/merge", "development")),
    ("a pull request with no base", event("pull_request", "refs/pull/7/merge")),
    ("a pull request on a branch ref", event("pull_request", "refs/heads/main", "main")),
    ("a pull_request_target run", event("pull_request_target", "refs/heads/main", "main")),
    ("a push to another branch", event("push", "refs/heads/main-copy")),
    ("a push of a tag", event("push", "refs/tags/v1.0.0")),
    ("an empty event name", event("", "refs/heads/development")),
    ("an empty ref", event("push", "")),
    ("an empty ref of a dispatch", event("workflow_dispatch", "")),
    ("an empty ref of the daily run", event("schedule", "")),
    ("a short ref", event("push", "development")),
    ("a daily run on a tag", event("schedule", "refs/tags/v1.0.0")),
    ("a daily run on a pull request", event("schedule", "refs/pull/7/merge")),
    ("a dispatch on a pull request", event("workflow_dispatch", "refs/pull/7/merge")),
    ("an event name in another case", event("Push", "refs/heads/development")),
    ("an event name with a blank after it", event("push ", "refs/heads/development")),
    ("an empty event name on main", event("", "refs/heads/main")),
    ("a branch ref with no name", event("workflow_dispatch", "refs/heads/")),
    ("no variables at all", {}),
    ("no ref", {"GITHUB_EVENT_NAME": "push"}),
    ("no event name", {"GITHUB_REF": "refs/heads/development"}),
    ("a pull request without the base variable",
     {"GITHUB_EVENT_NAME": "pull_request", "GITHUB_REF": "refs/pull/7/merge"}),
]


class Fixture(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.pin_file = self.folder / "ENGINE_PIN"

    def call(self, arguments=("--release",), environment=None, pin=None, engine="no-engine"):
        """The check's exit status, output and errors, on this pin and this engine."""
        if pin is not None:
            self.pin_file.write_bytes(pin.encode("utf-8"))
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            status = release_pin.main(arguments, environment or {}, self.pin_file, str(engine))
        return status, output.getvalue(), errors.getvalue()

    def refused(self, *messages, **call):
        status, output, errors = self.call(**call)
        self.assertEqual(status, 1, output + errors)
        self.assertNotIn("ok:", output)
        for message in messages:
            self.assertIn(message, errors)
        return errors


class EventDecision(Fixture):
    def test_each_row_of_the_trigger_table(self):
        for name, environment, checked in TRIGGERS:
            with self.subTest(name):
                # The pin is malformed, so a run that checks it fails, before it needs the engine.
                status, output, errors = self.call((), environment, pin="malformed\n")
                if checked:
                    self.assertEqual(status, 1)
                    self.assertIn("checking a release", output)
                    self.assertIn("ENGINE_PIN does not hold", errors)
                else:
                    self.assertEqual((status, errors), (0, ""))
                    self.assertIn(NOT_CHECKED, output)

    def test_an_unknown_or_incomplete_event_fails(self):
        for name, environment in UNKNOWN_EVENTS:
            with self.subTest(name):
                self.refused(UNKNOWN, arguments=(), environment=environment, pin=ABSENT + "\n")

    def test_the_release_flag_checks_whatever_the_event(self):
        for environment in ({}, event("push", "refs/heads/development")):
            with self.subTest(environment=environment):
                self.refused("ENGINE_PIN does not hold", environment=environment, pin="malformed\n")

    def test_another_argument_is_refused(self):
        for arguments in (["--relase"], ["--release", "--release"], ["main"]):
            with self.subTest(arguments=arguments):
                self.assertEqual(self.call(arguments)[0], 2)

    def test_every_trigger_of_the_release_gate_has_a_rule(self):
        """A trigger that is added to the workflow needs a row in the script and in TRIGGERS."""
        path = REPO / ".github" / "workflows" / "release-gate.yml"
        on = yaml.safe_load(path.read_text(encoding="utf-8"))[True]
        self.assertEqual({row["GITHUB_EVENT_NAME"] for _, row, _ in TRIGGERS}, set(on))
        pushed = {row["GITHUB_REF"].removeprefix("refs/heads/") for _, row, _ in TRIGGERS
                  if row["GITHUB_EVENT_NAME"] == "push"}
        self.assertEqual(pushed, set(on["push"]["branches"]))
        self.assertEqual(on["pull_request"]["branches"], ["main"])

    def test_the_command_reads_the_event_of_its_environment(self):
        script = [sys.executable, str(SCRIPTS / "release_engine_pin.py")]
        passed = run(script, self.folder, **event("push", "refs/heads/development"))
        unknown = run(script, self.folder, **event("merge_group", "refs/heads/main"))
        self.assertEqual(passed.returncode, 0, passed.stderr)
        self.assertIn(NOT_CHECKED, passed.stdout)
        self.assertEqual(unknown.returncode, 1)
        self.assertIn(UNKNOWN, unknown.stderr)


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

    def test_the_commit_of_a_lightweight_tag_passes_on_a_release_event(self):
        status, output, errors = self.call(
            (), event("pull_request", "refs/pull/7/merge", "main"), self.commits[3] + "\n",
            self.engine,
        )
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

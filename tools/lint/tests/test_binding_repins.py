"""The re-pins the binding fixture README records, `REPINS` and the built requests agree.

A re-pin cites a bundle's changed sources at a branch commit that holds their bytes (fixture
README, "Re-pins"). The README table is the record: a log in merge order, in which a later row
overrides an earlier one for the same bundle and source. `REPINS` is what the request builder
applies. The folded log and `REPINS` must name the same bundles, sources and commits, and the
requests must cite a commit other than the freeze commit for exactly those sources.
"""

import re
import unittest

from tools.lint.tests.binding_literals import BASE, DATA, REPINS
from tools.lint.tests.binding_requests import REQUESTS, request
from tools.lint.tests.binding_sites import FAN_CASES, fan_site, other_sites

COLUMNS = ["Issue", "Pull request", "Bundle", "Requests", "Sources", "Cited commit"]
# Library sources: card, CXF, family dictionary, zone dictionary, interface. The site controls
# add sources outside the Library (the Ontology's Brick), which a re-pin never touches.
LIBRARY_SOURCES = set("cgdzi")
COMMIT = re.compile(r"[0-9a-f]{40}")
REPIN_ROW = re.compile(r"\| \[#\d+\].*`[0-9a-f]{40}` \|$")


def words(cell):
    """Return the backticked words of a cell, in order."""
    return re.findall(r"`([^`]+)`", cell)


def recorded(text):
    """Fold the README's re-pin log to {bundle: {source: (commit, requests)}}, last row winning."""
    section = text.split("\n## Re-pins\n", 1)[1].split("\n## ", 1)[0]
    lines = [line for line in section.splitlines() if line.startswith("|")]
    header = [cell.strip() for cell in lines[0].strip("|").split("|")]
    if header != COLUMNS:
        raise ValueError(f"re-pin table columns {header}, expected {COLUMNS}")
    table = {}
    seen = set()
    for line in lines[2:]:
        cells = dict(zip(COLUMNS, (cell.strip() for cell in line.strip("|").split("|"))))
        (bundle,) = words(cells["Bundle"])
        (commit,) = words(cells["Cited commit"])
        if not COMMIT.fullmatch(commit):
            raise ValueError(f"{bundle}: cited commit {commit!r} is not 40 hex digits")
        sources = words(cells["Sources"])
        if not sources or not LIBRARY_SOURCES.issuperset(sources):
            raise ValueError(f"{bundle}: re-pinned sources {sources} are not Library source ids")
        for source in sources:
            if (bundle, source, commit) in seen:
                raise ValueError(f"{bundle}: source {source} is already recorded at {commit}")
            seen.add((bundle, source, commit))
            table.setdefault(bundle, {})[source] = (commit, frozenset(words(cells["Requests"])))
    return table


def cited():
    """Return {bundle: {(scenario, source, commit)}} for every Library source not at BASE."""
    requests = [request(bundle) for bundle in REQUESTS]
    requests.extend(fan_site(case) for case in FAN_CASES)
    requests.extend(other_sites())
    moved = {}
    for req in requests:
        for code, commit, _path, _digest in req["sources"]:
            if code in LIBRARY_SOURCES and commit != BASE:
                moved.setdefault(req["bundle"], set()).add((req["scenario"], code, commit))
    return moved


class BindingRepins(unittest.TestCase):
    def setUp(self):
        self.text = (DATA / "README.md").read_text(encoding="utf8")
        self.table = recorded(self.text)

    def extended(self, *rows):
        """Return the README with rows added at the end of the log."""
        last = [line for line in self.text.splitlines() if REPIN_ROW.match(line)][-1]
        added = "".join(
            f"\n| [#1](u) | [#2](u) | `{bundle}` | `base` | {sources} | `{commit}` |"
            for bundle, sources, commit in rows
        )
        return self.text.replace(last, last + added)

    def test_the_folded_log_and_repins_name_the_same_sources_and_commits(self):
        self.assertTrue(self.table, "the README records no re-pin")
        self.assertEqual(
            {
                bundle: {source: commit for source, (commit, _) in sources.items()}
                for bundle, sources in self.table.items()
            },
            REPINS,
        )

    def test_the_requests_cite_a_new_commit_for_exactly_the_recorded_sources(self):
        self.assertEqual(
            cited(),
            {
                bundle: {
                    (scenario, source, commit)
                    for source, (commit, requests) in sources.items()
                    for scenario in requests
                }
                for bundle, sources in self.table.items()
            },
        )

    def test_a_later_row_overrides_an_earlier_one_for_its_own_sources_only(self):
        row = next(line for line in self.text.splitlines() if "| `AHU-0004` |" in line)
        self.assertEqual((words(row)[2:4], words(row)[4]), (["c", "g"], REPINS["AHU-0004"]["c"]))
        head = self.text[: self.text.index(row)]
        tail = "\n## Reproduce the freeze\n"
        later = "d" * 40
        second = f"| [#1](u) | [#2](u) | `AHU-0004` | `base` | `d`, `g` | `{later}` |\n"
        base = frozenset(["base"])
        first = (REPINS["AHU-0004"]["c"], base)
        self.assertEqual(
            recorded(head + row + "\n" + tail), {"AHU-0004": {"c": first, "g": first}}
        )
        self.assertEqual(
            recorded(head + row + "\n" + second + tail),
            {"AHU-0004": {"c": first, "g": (later, base), "d": (later, base)}},
        )
        # The order is the record: reversed, the older commit wins `g` back.
        self.assertEqual(
            recorded(head + second + row + "\n" + tail),
            {"AHU-0004": {"d": (later, base), "c": first, "g": first}},
        )

    def test_a_row_that_repeats_a_recorded_source_and_commit_is_refused(self):
        commit = REPINS["FCU-0001"]["g"]
        with self.assertRaisesRegex(ValueError, "FCU-0001: source g is already recorded"):
            recorded(self.extended(("FCU-0001", "`g`", commit)))
        # Also when another commit was recorded in between, and within one row.
        with self.assertRaisesRegex(ValueError, "FCU-0001: source g is already recorded"):
            recorded(self.extended(("FCU-0001", "`g`", "d" * 40), ("FCU-0001", "`g`", commit)))
        with self.assertRaisesRegex(ValueError, "FCU-0001: source d is already recorded"):
            recorded(self.extended(("FCU-0001", "`d`, `d`", commit)))

    def test_a_source_outside_the_library_is_refused(self):
        for sources in ("`stroke`", "`g`, `x`", "`cg`", ""):
            with (
                self.subTest(sources=sources),
                self.assertRaisesRegex(ValueError, "not Library source ids"),
            ):
                recorded(self.extended(("FCU-0001", sources, "d" * 40)))

    def test_a_row_missing_from_the_readme_fails(self):
        row = next(line for line in self.text.splitlines() if "| `FCU-0001` |" in line)
        dropped = recorded(self.text.replace(row + "\n", ""))
        self.assertNotIn("FCU-0001", dropped)
        self.assertNotEqual(set(dropped), set(REPINS))

    def test_a_short_commit_in_the_readme_is_refused(self):
        commit = REPINS["AHU-0004"]["c"]
        with self.assertRaisesRegex(ValueError, "40 hex"):
            recorded(self.text.replace(f"`{commit}`", f"`{commit[:8]}`", 1))


if __name__ == "__main__":
    unittest.main()

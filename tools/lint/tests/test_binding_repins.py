"""The re-pins the binding fixture README records, `REPINS` and the built requests agree.

A re-pin cites a bundle's changed sources at the branch commit that introduced their bytes
(fixture README, "Re-pins"). The README table is the record, `REPINS` is what the request
builder applies; each must name the same bundles, sources and commits, and the requests must
cite a commit other than the freeze commit for exactly those sources.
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


def words(cell):
    """Return the backticked words of a cell, in order."""
    return re.findall(r"`([^`]+)`", cell)


def recorded(text):
    """Return {bundle: (sources, commit, requests)} from the README's re-pin table."""
    section = text.split("\n## Re-pins\n", 1)[1].split("\n## ", 1)[0]
    lines = [line for line in section.splitlines() if line.startswith("|")]
    header = [cell.strip() for cell in lines[0].strip("|").split("|")]
    if header != COLUMNS:
        raise ValueError(f"re-pin table columns {header}, expected {COLUMNS}")
    table = {}
    for line in lines[2:]:
        cells = dict(zip(COLUMNS, (cell.strip() for cell in line.strip("|").split("|"))))
        (bundle,) = words(cells["Bundle"])
        (commit,) = words(cells["Cited commit"])
        if not COMMIT.fullmatch(commit):
            raise ValueError(f"{bundle}: cited commit {commit!r} is not 40 hex digits")
        if bundle in table:
            raise ValueError(f"{bundle}: two re-pin rows")
        table[bundle] = (
            frozenset(words(cells["Sources"])),
            commit,
            frozenset(words(cells["Requests"])),
        )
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
        self.table = recorded((DATA / "README.md").read_text(encoding="utf8"))

    def test_the_readme_table_and_repins_name_the_same_sources_and_commits(self):
        self.assertTrue(self.table, "the README records no re-pin")
        self.assertEqual(
            {bundle: (sources, commit) for bundle, (sources, commit, _) in self.table.items()},
            {bundle: (frozenset(codes), commit) for bundle, (codes, commit) in REPINS.items()},
        )

    def test_the_requests_cite_a_new_commit_for_exactly_the_recorded_sources(self):
        self.assertEqual(
            cited(),
            {
                bundle: {
                    (scenario, code, commit)
                    for scenario in requests
                    for code in sources
                }
                for bundle, (sources, commit, requests) in self.table.items()
            },
        )

    def test_a_row_missing_from_the_readme_fails(self):
        text = (DATA / "README.md").read_text(encoding="utf8")
        row = next(line for line in text.splitlines() if "| `FCU-0001` |" in line)
        dropped = recorded(text.replace(row + "\n", ""))
        self.assertNotIn("FCU-0001", dropped)
        self.assertNotEqual(set(dropped), set(REPINS))

    def test_a_short_commit_in_the_readme_is_refused(self):
        text = (DATA / "README.md").read_text(encoding="utf8")
        commit = REPINS["AHU-0004"][1]
        with self.assertRaisesRegex(ValueError, "40 hex"):
            recorded(text.replace(f"`{commit}`", f"`{commit[:8]}`", 1))


if __name__ == "__main__":
    unittest.main()

"""One-sided edits must break the catalog even when the other references are valid."""

import json
import tempfile
import unittest
from pathlib import Path

from tools.lint.catalog import applies_to, findings


class CatalogTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        (self.repo / "clusters").mkdir()
        (self.repo / "playbooks").mkdir()
        self.cluster("AHU-0001", ["AHU-0002"])
        self.card("AHU-0001", ["CLU-01"], ["coil"])
        self.card("AHU-0002", ["CLU-01"], [])
        self.card("AHU-0003", [], [])
        self.guide("AHU-0001 (capacity), CLU-01")
        self.assertEqual(findings(self.repo), [])

    def cluster(self, trigger, members):
        row = {
            "id": "CLU-01",
            "trigger": trigger,
            "members": members,
            "playbook": "coil",
        }
        (self.repo / "clusters/clusters.json").write_text(
            json.dumps({"clusters": [row]})
        )

    def card(self, fid, clusters, playbooks):
        path = self.repo / "faults" / "ahu" / fid / "card.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f"---\nclusters: {json.dumps(clusters)}\nplaybooks: {json.dumps(playbooks)}\n---\n"
        )

    def guide(self, ids):
        (self.repo / "playbooks/coil.md").write_text(
            f"# Coil\n| **Applies to** | {ids} |\n"
        )

    def test_cluster_edits_on_either_side(self):
        for mutate, source, fid, missing in (
            (
                lambda: self.cluster("AHU-0001", []),
                "card.md:2",
                "AHU-0002",
                "trigger/members",
            ),
            (
                lambda: self.cluster("AHU-0001", ["AHU-0002", "AHU-0003"]),
                "clusters.json:1",
                "AHU-0003",
                "card clusters",
            ),
            (
                lambda: self.card("AHU-0001", [], ["coil"]),
                "clusters.json:1",
                "AHU-0001",
                "card clusters",
            ),
            (
                lambda: self.card("AHU-0003", ["CLU-01"], []),
                "card.md:2",
                "AHU-0003",
                "trigger/members",
            ),
        ):
            with self.subTest(fid=fid, missing=missing):
                mutate()
                errors = findings(self.repo)
                self.assertEqual(len(errors), 1)
                self.assertIn(source, errors[0])
                self.assertIn(f"{fid} → CLU-01", errors[0])
                self.assertIn(missing, errors[0])
                self.cluster("AHU-0001", ["AHU-0002"])
                self.card("AHU-0001", ["CLU-01"], ["coil"])
                self.card("AHU-0003", [], [])

    def test_guide_edits_on_either_side(self):
        for mutate, source, identifier, missing in (
            (lambda: self.guide("CLU-01"), "card.md:3", "AHU-0001", "Applies to"),
            (
                lambda: self.guide("AHU-0001, AHU-0002, CLU-01"),
                "coil.md:2",
                "AHU-0002",
                "bindings",
            ),
            (
                lambda: self.card("AHU-0001", ["CLU-01"], []),
                "coil.md:2",
                "AHU-0001",
                "bindings",
            ),
            (
                lambda: self.card("AHU-0002", ["CLU-01"], ["coil"]),
                "card.md:3",
                "AHU-0002",
                "Applies to",
            ),
            (lambda: self.guide("AHU-0001"), "clusters.json:1", "CLU-01", "Applies to"),
        ):
            with self.subTest(identifier=identifier, missing=missing):
                mutate()
                errors = findings(self.repo)
                self.assertEqual(len(errors), 1)
                self.assertIn(source, errors[0])
                self.assertIn(f"{identifier} → coil", errors[0])
                self.assertIn(missing, errors[0])
                self.guide("AHU-0001 (capacity), CLU-01")
                self.card("AHU-0001", ["CLU-01"], ["coil"])
                self.card("AHU-0002", ["CLU-01"], [])

    def test_only_explicit_unique_ids_are_bindings(self):
        path = Path("playbooks/example.md")
        row = "| **Applies to** | TOWER-0001 (approach), CLU-10 |"
        self.assertEqual(
            applies_to(path, [row]), (1, {"TOWER-0001": " (approach)", "CLU-10": ""})
        )
        for lines in (
            [],
            [row, row],
            [row.replace("CLU-10", "related to AHU-0001")],
            [row.replace("CLU-10", "TOWER-0001")],
        ):
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                applies_to(path, lines)

    def test_repeated_trigger_is_not_an_additional_member(self):
        self.cluster("AHU-0001", ["AHU-0001", "AHU-0002"])
        with self.assertRaisesRegex(ValueError, "duplicate binding AHU-0001 → CLU-01"):
            findings(self.repo)

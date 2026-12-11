"""Every registered fault and routine must reach pinned oce exactly once."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch

from tools.lint import verification_coverage as coverage


class CoverageTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.fault = Path("faults/ahu/AHU-0016")
        self.routine = Path("routines/g36/zone-state")
        for directory in (self.fault, self.routine, Path("target/gate")):
            (self.root / directory).mkdir(parents=True)
        (self.root / "faults/registry.json").write_text(
            json.dumps(
                {"rules": [{"family": "ahu", "id": "AHU-0016", "status": "verified"}]}
            )
        )
        (self.root / "routines/registry.json").write_text(
            json.dumps(
                {
                    "routines": [
                        {
                            "id": "zone-state",
                            "directory": "g36/zone-state",
                            "status": "reference",
                        }
                    ]
                }
            )
        )
        (self.root / self.fault / "graph.oce").touch()
        self.marker = self.root / self.routine / "graph.oce"
        self.marker.touch()

    def test_both_registries_replay_without_inherited_results(self):
        with patch.object(coverage, "verify_bundle", return_value=(2, 1)) as replay:
            coverage.verify(self.root)
        self.assertEqual(
            replay.call_args_list,
            [
                call(self.root / coverage.OCE, self.root / self.fault, "verified"),
                call(self.root / coverage.OCE, self.root / self.routine, "reference"),
            ],
        )
        self.assertIn(
            "4 scenarios passed, 2 mutants caught",
            (self.root / "target/gate/verification-coverage.txt").read_text(),
        )

    def test_inherited_log_cannot_cover_a_missing_registered_graph(self):
        self.marker.unlink()
        (self.root / "target/gate/verify-all.log").write_text(
            f"{self.routine}\nall scenarios passed\n"
        )
        with self.assertRaisesRegex(
            ValueError, "routines/g36/zone-state: missing graph.oce"
        ):
            coverage.verify(self.root)

    def test_unregistered_graph_is_refused(self):
        orphan = self.root / "routines/g36/orphan"
        orphan.mkdir()
        (orphan / "graph.oce").touch()
        with self.assertRaisesRegex(
            ValueError, "routines/g36/orphan: unregistered bundle"
        ):
            coverage.verify(self.root)

    def test_duplicate_row_cannot_share_a_replay(self):
        path = self.root / "faults/registry.json"
        registry = json.loads(path.read_bytes())
        registry["rules"] *= 2
        path.write_text(json.dumps(registry))
        with self.assertRaisesRegex(ValueError, "duplicate bundle"):
            coverage.verify(self.root)

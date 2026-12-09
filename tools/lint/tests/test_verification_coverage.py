"""Exercise the transition while the library itself has no converted bundles."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import verification_coverage as coverage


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
        (self.root / "target/gate/verify-all.log").write_text(
            f"{self.fault}\nall scenarios passed\n"
        )
        (self.root / "target/g36-reference-results.json").write_text('{"routines":[]}')
        self.marker = self.root / self.routine / "graph.oce"
        self.marker.touch()

    def test_only_converted_bundle_runs_with_oce(self):
        with patch.object(coverage.subprocess, "run") as run:
            coverage.verify(self.root)
        run.assert_called_once_with(
            [
                str(self.root / coverage.OCE),
                "verify",
                "vectors.json",
                "--subject",
                "graph.cxf.jsonld",
                "--require-mutants-caught",
            ],
            cwd=self.root / self.routine,
            check=True,
        )

    def test_hidden_from_both_tools(self):
        self.marker.unlink()
        with self.assertRaisesRegex(
            ValueError, "routines/g36/zone-state: covered 0 times"
        ):
            coverage.verify(self.root)

    def test_covered_by_both_tools(self):
        (self.root / self.fault / "graph.oce").touch()
        with self.assertRaisesRegex(ValueError, "faults/ahu/AHU-0016: covered 2 times"):
            coverage.verify(self.root)

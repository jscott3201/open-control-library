"""Engine-only gate step, outside normal discovery (the lint job has no oce)."""

import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.lint import ontology, point_semantics
from tools.lint.input_limit import accepts


class PinnedInputLimit(unittest.TestCase):
    def test_unrelated_finding_invalidates_length_refusal(self):
        report = {
            "command": "validate",
            "ok": False,
            "errors": [],
            "findings": [
                {
                    "code": "invalid-name",
                    "subject": "A" * 65,
                    "detail": "name is 65 bytes long",
                },
                {
                    "code": "empty-sequence",
                    "subject": "sequence",
                    "detail": "no blocks",
                },
            ],
        }
        with mock.patch.object(subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 1, json.dumps(report))
            with self.assertRaisesRegex(ValueError, "unexpected oce result"):
                accepts(65)

    def test_live_lint_accepts_128_bytes_and_refuses_129(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = point_semantics.REPO_ROOT
            shutil.copytree(repo / "points", root / "points")
            for path in (
                point_semantics.PINS_PATH,
                ontology.EXTENSION,
                *ontology.SOURCES,
            ):
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(repo / path, root / path)

            path = root / "points/ahu.points.json"
            document = json.loads(path.read_text())
            point = next(
                p
                for p in document["points"]
                if p["name"] == "Position_Command__subject"
            )
            prefix = "Position_Command__"
            for size, expected in ((128, 0), (129, 1)):
                with self.subTest(size=size):
                    role = "a" * (size - len(prefix))
                    point["name"] = prefix + role
                    point["role"]["name"] = role
                    path.write_text(json.dumps(document))
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        status = point_semantics.main(root)
                    print(output.getvalue(), end="")
                    self.assertEqual(status, expected, output.getvalue())
                    if expected:
                        self.assertIn("name exceeds 128 bytes", output.getvalue())

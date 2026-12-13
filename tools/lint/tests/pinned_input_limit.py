"""Engine-only gate step, outside normal discovery (the lint job has no oce)."""

import json
import subprocess
import unittest
from unittest import mock

from tools.lint.brick_inputs import check_length
from tools.lint.input_limit import accepts, probe_limit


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

    def test_identifier_limit(self):
        limit = probe_limit()
        check_length("A" * limit, limit)
        with self.assertRaises(ValueError):
            check_length("A" * (limit + 1), limit)

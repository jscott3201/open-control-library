"""Fault bundle findings that a successful subject replay alone cannot detect."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fault_bundle import lint_fault

BUNDLE = Path(__file__).resolve().parents[3] / "faults/ahu/AHU-0016"


class FaultBundleTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.bundle = Path(temporary.name) / BUNDLE.name
        shutil.copytree(BUNDLE, self.bundle)
        self.vectors = self.bundle / "vectors.json"
        self.card = self.bundle / "card.md"

    def test_unlisted_mutant_pair_is_refused(self):
        vectors = json.loads(self.vectors.read_bytes())
        vectors["mutants"].pop()
        self.vectors.write_text(json.dumps(vectors))
        with self.assertRaisesRegex(ValueError, "unexpected.*no_persistence"):
            lint_fault(self.bundle, "verified")

    def test_missing_mutant_source_is_refused(self):
        (self.bundle / "mutants/no_persistence.oce").unlink()
        with self.assertRaisesRegex(ValueError, "missing.*no_persistence.oce"):
            lint_fault(self.bundle, "verified")

    def test_empty_mutant_description_is_refused(self):
        vectors = json.loads(self.vectors.read_bytes())
        vectors["mutants"][0]["description"] = " "
        self.vectors.write_text(json.dumps(vectors))
        with self.assertRaisesRegex(ValueError, "M-4"):
            lint_fault(self.bundle, "verified")

    def test_wrong_root_is_refused(self):
        graph = self.bundle / "graph.cxf.jsonld"
        graph.write_text(graph.read_text().replace("ahu_0016", "ahu_fc_050"))
        with self.assertRaisesRegex(ValueError, "expected root"):
            lint_fault(self.bundle, "verified")

    def test_non_exact_receipt_is_refused(self):
        receipt = self.bundle / "receipt.json"
        data = json.loads(receipt.read_bytes())
        data["comparison"]["mode"] = "tolerance"
        receipt.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "V-5"):
            lint_fault(self.bundle, "verified")

    def test_stale_stamp_is_refused(self):
        self.card.write_text(self.card.read_text().replace("caught: 3", "caught: 0"))
        with self.assertRaisesRegex(ValueError, "V-6"):
            lint_fault(self.bundle, "verified")

    def test_frame_refused_does_not_kill_a_mutant(self):
        receipt = self.bundle / "receipt.json"
        data = json.loads(receipt.read_bytes())
        data["body"]["mutants"]["entries"][0]["failure"]["code"] = "frame-refused"
        receipt.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "M-6"):
            lint_fault(self.bundle, "verified")

    def test_draft_without_mutants_requires_neither_stamp_nor_receipt(self):
        _, front, body = self.card.read_text().split("---\n", 2)
        card = yaml.safe_load(front)
        card["status"] = "draft"
        self.card.write_text("---\n" + yaml.safe_dump(card) + "---\n" + body)
        with self.assertRaisesRegex(ValueError, "V-8"):
            lint_fault(self.bundle, "draft")
        del card["verified"]
        self.card.write_text("---\n" + yaml.safe_dump(card) + "---\n" + body)
        vectors = json.loads(self.vectors.read_bytes())
        del vectors["mutants"]
        self.vectors.write_text(json.dumps(vectors))
        shutil.rmtree(self.bundle / "mutants")
        with self.assertRaisesRegex(ValueError, "unexpected.*receipt.json"):
            lint_fault(self.bundle, "draft")
        (self.bundle / "receipt.json").unlink()
        lint_fault(self.bundle, "draft")

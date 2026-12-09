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

REPO = Path(__file__).resolve().parents[3]
BUNDLE = REPO / "faults/ahu/AHU-0016"


class FaultBundleTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        (self.repo / "clusters").mkdir()
        (self.repo / "clusters/clusters.json").write_text(
            '{"clusters":[{"id":"CLU-01"}]}'
        )
        (self.repo / "playbooks").mkdir()
        (self.repo / "playbooks/simultaneous-hc.md").touch()
        self.bundle = self.repo / "faults/ahu" / BUNDLE.name
        shutil.copytree(BUNDLE, self.bundle)
        self.vectors = self.bundle / "vectors.json"
        self.card = self.bundle / "card.md"

    def write_card_fields(self, **fields):
        _, front, body = BUNDLE.joinpath("card.md").read_text().split("---\n", 2)
        card = yaml.safe_load(front)
        card.update(fields)
        self.card.write_text("---\n" + yaml.safe_dump(card) + "---\n" + body)

    def test_converted_cards_match_emitted_parameters_and_library_references(self):
        for name in ("AHU-0004", "AHU-0016", "AHU-0022"):
            with self.subTest(name=name):
                lint_fault(BUNDLE.parent / name, "verified")

    def test_bad_card_fields_are_refused(self):
        for rule, field, value in (
            ("C-1", "schema", "ocl/card/v1"),
            ("C-2", "equipment", "vav"),
            ("C-3", "category", "OTHER"),
            ("C-3", "method", "manual"),
            ("C-3", "severity", 0),
            ("C-3", "severity", 5),
            ("C-3", "severity", True),
            ("C-3", "severity", 2.0),
            ("C-4", "points", []),
            ("C-4", "outputs", []),
            ("C-5", "clusters", ["CLU-01", "missing"]),
            ("C-5", "playbooks", ["missing"]),
        ):
            with self.subTest(field=field, value=value):
                self.write_card_fields(**{field: value})
                with self.assertRaisesRegex(ValueError, rule):
                    lint_fault(self.bundle, "verified")

    def test_adjudicates_only_its_own_points_with_a_known_verdict(self):
        for verdict in ("ambiguous", "invalid_while_active"):
            self.write_card_fields(
                adjudicates={"verdict": verdict, "points": ["clg_vlv_cmd"]}
            )
            lint_fault(self.bundle, "verified")
        for verdict, points in (
            ("other", ["htg_vlv_cmd"]),
            ("ambiguous", []),
            ("ambiguous", ["clg_vlv_cmd", "sat"]),
        ):
            with self.subTest(verdict=verdict, points=points):
                self.write_card_fields(
                    adjudicates={"verdict": verdict, "points": points}
                )
                with self.assertRaisesRegex(ValueError, "C-6"):
                    lint_fault(self.bundle, "verified")

    def test_every_parameter_path_must_resolve_to_a_value(self):
        for path in ("unknown.t", "htgThr", ["htgThr.t", "bad.t"], []):
            with self.subTest(path=path):
                self.write_card_fields(params={"threshold": {"cxf": path}})
                with self.assertRaisesRegex(ValueError, "params.threshold.cxf.*C-7"):
                    lint_fault(self.bundle, "verified")

    def test_initial_state_must_have_an_emitted_value(self):
        directory = self.bundle.parent / "AHU-0004"
        shutil.copytree(BUNDLE.parent / directory.name, directory)
        graph = directory / "graph.cxf.jsonld"
        data = json.loads(graph.read_bytes())
        node = next(n for n in data["@graph"] if n["@id"].endswith(".chg.pre_u_start"))
        del node["S231:value"]
        graph.write_text(json.dumps(data))
        with self.assertRaisesRegex(
            ValueError, "params.initial_state.cxf.*chg.pre_u_start.*C-7"
        ):
            lint_fault(directory, "verified")

    def test_diagram_mention_without_a_body_link_is_refused(self):
        self.card.write_text(
            self.card.read_text().replace("(diagram.svg)", "see diagram.svg")
        )
        with self.assertRaisesRegex(ValueError, "D-1"):
            lint_fault(self.bundle, "verified")

    def test_literal_none_is_not_null_provenance(self):
        self.write_card_fields(derived_from="none")
        with self.assertRaisesRegex(ValueError, "G-4"):
            lint_fault(self.bundle, "verified")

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
        (self.bundle / "mutants").mkdir()
        with self.assertRaisesRegex(ValueError, "unexpected.*mutants"):
            lint_fault(self.bundle, "draft")

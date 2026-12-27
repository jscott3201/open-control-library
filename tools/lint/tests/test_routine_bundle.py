"""Refuse contract drift even when the unchanged subject could still replay."""

import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.lint.routine_bundle import lint_routine
from tools.routines.reference import catalog_rows

ROOT = Path(__file__).resolve().parents[3]

ROWS = catalog_rows(ROOT)


class RoutineBundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.row = next(row for row in ROWS if row["path"].endswith("airflow-setpoint"))
        self.source = ROOT / self.row["path"]
        self.directory = Path(self.temp.name) / "bundle"
        shutil.copytree(self.source, self.directory)

    def lint(self, directory, row):
        lint_routine(
            ROOT,
            directory,
            row,
            json.loads((directory / "interface.json").read_bytes()),
            json.loads((directory / "vectors.json").read_bytes()),
        )

    def test_both_committed_reference_bundles(self):
        for row in ROWS:
            self.lint(ROOT / row["path"], row)

    def reject_card(self, field, value, rule):
        p = self.directory / "card.md"
        _, front, body = (self.source / "card.md").read_text().split("---\n", 2)
        card = yaml.safe_load(front)
        card[field] = value
        p.write_text("---\n" + yaml.safe_dump(card, sort_keys=False) + "---\n" + body)
        with self.assertRaisesRegex(ValueError, rule):
            self.lint(self.directory, self.row)

    def test_card_baseline_and_admission(self):
        for field, value, rule in [
            ("schema", "cxf-library/fault-card/v1", "invalid routine card schema"),
            ("standard", "", "C-10"),
            ("g36", None, "C-10"),
            ("deployment", "qualified", "C-10"),
            ("integer_codes", {"cooling_loop": {"occupied": 1}}, "C-11"),
            ("integer_codes", {"group_mode": {"occupied": True}}, "C-11"),
            ("integer_codes", {"group_mode": {"occupied": 2}}, "C-11"),
            ("integer_codes", {"group_mode": {"wrong": 1}}, "RB-2"),
            ("ordered_inputs", [["group_mode", "occupied_min_flow"]], "C-11"),
            ("ordered_inputs", [["occupied_min_flow", "zone_temperature"]], "C-11"),
        ]:
            with self.subTest(field=field, value=value):
                self.reject_card(field, value, rule)

    def test_boundary_must_match_interface_and_unit_profile(self):
        source = json.loads((self.source / "graph.cxf.jsonld").read_bytes())
        for port, field, value, rule in [
            ("cooling_loop", "S231:unit", None, "RB-1"),
            ("active_max_flow", "S231:unit", None, "RB-1"),
            ("cooling_loop", "S231:unit", "percent", "RB-3"),
            ("cooling_loop", "S231:min", None, "RB-3"),
            ("cooling_loop", "S231:max", {"@value": "100.0"}, "RB-3"),
            ("supply_temperature", "S231:unit", "1", "RB-2"),
            ("zone_temperature", "@type", "S231:IntegerInput", "RB-2"),
            ("warm_air.h", "S231:value", {"@value": "0.1"}, "RB-4"),
        ]:
            with self.subTest(port=port, field=field, value=value):
                graph = copy.deepcopy(source)
                node = next(n for n in graph["@graph"] if n["@id"].endswith("." + port))
                if value is None:
                    del node[field]
                else:
                    node[field] = value
                (self.directory / "graph.cxf.jsonld").write_text(json.dumps(graph))
                with self.assertRaisesRegex(ValueError, rule):
                    self.lint(self.directory, self.row)

    def test_conditional_component_is_refused(self):
        # G-12, as the fault lint reads it: an `@if` guard on any line of graph.oce.
        path = self.directory / "graph.oce"
        text = path.read_text()
        line = next(i for i, row in enumerate(text.split("\n"), 1) if row.startswith("block "))
        row = text.split("\n")[line - 1]
        path.write_text(text.replace(row, row + ' @if "fitted"', 1))
        with self.assertRaisesRegex(ValueError, f"^graph.oce: line {line} carries an @if guard"):
            self.lint(self.directory, self.row)

    def test_receipt_must_show_both_execution_modes(self):
        # V-5, as the fault lint reads it: one scenario without its Checked run.
        path = self.directory / "receipt.json"
        receipt = json.loads(path.read_bytes())
        scenario = receipt["body"]["scenarios"][0]
        del scenario["checked"]
        path.write_text(json.dumps(receipt))
        with self.assertRaisesRegex(ValueError, f"no checked run .*'{scenario['name']}'.*V-5"):
            self.lint(self.directory, self.row)

    def test_duplicate_cxf_node_cannot_shadow_boundary(self):
        path = self.directory / "graph.cxf.jsonld"
        graph = json.loads(path.read_bytes())
        port = next(n for n in graph["@graph"] if n["@id"].endswith(".cooling_loop"))
        graph["@graph"].insert(0, port | {"S231:unit": "K"})
        path.write_text(json.dumps(graph))
        with self.assertRaisesRegex(ValueError, "duplicate CXF node"):
            self.lint(self.directory, self.row)

    def test_later_vector_events_must_obey_card(self):
        for port, value in [("group_mode", 7), ("occupied_min_flow", 2.0)]:
            v = json.loads((self.source / "vectors.json").read_bytes())
            inputs = v["scenarios"][0]["inputs"]
            inputs[port] = [{"t": 0, "value": inputs[port]}, {"t": 1, "value": value}]
            (self.directory / "vectors.json").write_text(json.dumps(v))
            with self.subTest(port=port), self.assertRaisesRegex(ValueError, "RB-8"):
                self.lint(self.directory, self.row)

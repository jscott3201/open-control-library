"""Fault bundle findings that a successful subject replay alone cannot detect."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.lint.fault_bundle import lint_fault
from tools.point_resolution import load_point_corpus

REPO = Path(__file__).resolve().parents[3]
BUNDLE = REPO / "faults/ahu/AHU-0016"


class FaultBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus = load_point_corpus(REPO).require_valid()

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
                lint_fault(BUNDLE.parent / name, "verified", self.corpus)

    def test_bad_card_fields_are_refused(self):
        for rule, field, value in (
            ("C-1", "schema", "cxf-library/fault-card/v1"),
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
                    lint_fault(self.bundle, "verified", self.corpus)

    def test_card_point_must_resolve_in_its_family_dictionary(self):
        self.write_card_fields(points=["Unknown_Point"])
        with self.assertRaisesRegex(
            ValueError, "ahu.points.json has no local or imported point 'Unknown_Point'"
        ):
            lint_fault(self.bundle, "verified", self.corpus)

    def test_vector_input_must_use_the_bare_card_point(self):
        vectors = json.loads(self.vectors.read_bytes())
        inputs = vectors["scenarios"][0]["inputs"]
        inputs["ahu_0016.Valve_Position_Command__Heating_Valve"] = inputs.pop("Valve_Position_Command__Heating_Valve")
        self.vectors.write_text(json.dumps(vectors))
        with self.assertRaisesRegex(
            ValueError, "normal_heating.*ahu_0016.Valve_Position_Command__Heating_Valve.*T-2"
        ):
            lint_fault(self.bundle, "verified", self.corpus)

    def test_diagram_must_show_the_display_label(self):
        svg = self.bundle / "diagram.svg"
        svg.write_text(svg.read_text().replace("htg_vlv_cmd", "wrong_label"))
        with self.assertRaisesRegex(ValueError, "missing input label"):
            lint_fault(self.bundle, "verified", self.corpus)

    def test_duplicate_scenario_name_is_refused(self):
        vectors = json.loads(self.vectors.read_bytes())
        vectors["scenarios"][1]["name"] = vectors["scenarios"][0]["name"]
        self.vectors.write_text(json.dumps(vectors))
        with self.assertRaisesRegex(
            ValueError, "duplicate scenario name 'normal_heating'"
        ):
            lint_fault(self.bundle, "verified", self.corpus)

    def test_adjudicates_only_its_own_points_with_a_known_verdict(self):
        for verdict in ("ambiguous", "invalid_while_active"):
            self.write_card_fields(
                adjudicates={"verdict": verdict, "points": ["Valve_Position_Command__Cooling_Valve"]}
            )
            lint_fault(self.bundle, "verified", self.corpus)
        for verdict, points in (
            ("other", ["Valve_Position_Command__Heating_Valve"]),
            ("ambiguous", []),
            ("ambiguous", ["Valve_Position_Command__Cooling_Valve", "Supply_Air_Temperature_Sensor"]),
        ):
            with self.subTest(verdict=verdict, points=points):
                self.write_card_fields(
                    adjudicates={"verdict": verdict, "points": points}
                )
                with self.assertRaisesRegex(ValueError, "C-6"):
                    lint_fault(self.bundle, "verified", self.corpus)

    def test_every_parameter_path_must_resolve_to_a_value(self):
        for path in ("unknown.t", "htgThr", ["htgThr.t", "bad.t"], []):
            with self.subTest(path=path):
                self.write_card_fields(
                    params={"threshold": {"cxf": path, "default": 5}}
                )
                with self.assertRaisesRegex(ValueError, "params.threshold.cxf.*C-7"):
                    lint_fault(self.bundle, "verified", self.corpus)

    def test_a_parameter_bound_at_its_class_default_must_have_an_emitted_value(self):
        # HW-0012 binds negativeLoad.t = 0.0, the class default, and its card names it.
        directory = self.repo / "faults/hw/HW-0012"
        shutil.copytree(REPO / "faults/hw" / directory.name, directory)
        (self.repo / "playbooks/hot-water-plant-faults.md").touch()
        lint_fault(directory, "verified", self.corpus)
        graph = directory / "graph.cxf.jsonld"
        data = json.loads(graph.read_bytes())
        node = next(n for n in data["@graph"] if n["@id"].endswith(".negativeLoad.t"))
        del node["S231:value"]
        graph.write_text(json.dumps(data))
        with self.assertRaisesRegex(
            ValueError, "params.minimum_valid_load_fraction.cxf.*negativeLoad.t.*C-7"
        ):
            lint_fault(directory, "verified", self.corpus)

    def test_each_parameter_path_must_match_the_card_default(self):
        for default, paths in [
            (1, "persist.delayOnInit"),
            (5, ["htgThr.t", "persist.delayTime"]),
        ]:
            self.write_card_fields(
                params={"setting": {"cxf": paths, "default": default}}
            )
            with self.assertRaisesRegex(ValueError, "params.setting.default.*C-8"):
                lint_fault(self.bundle, "verified", self.corpus)

    def test_limits_hold_the_default_between_them_and_say_where_they_come_from(self):
        def lint(**limits):
            spec = {"cxf": "htgThr.t", "default": 5, **limits}
            self.write_card_fields(params={"threshold": spec})
            lint_fault(self.bundle, "verified", self.corpus)

        basis = {"range_basis": "a rule of thumb"}
        for limits in (
            {},
            {"min": 1.5, **basis},
            {"max": 9, **basis},
            {"min": 1, "max": 9.5, **basis},
            {"min": 5, **basis},
            {"max": 5.0, **basis},
            {"min": 5, "max": 5, **basis},
        ):
            with self.subTest(limits=limits):
                lint(**limits)
        for finding, limits in (
            ("min <= default <= max", {"min": 5.1, **basis}),
            ("min <= default <= max", {"max": 4.9, **basis}),
            ("min <= default <= max", {"min": 6, "max": 4, **basis}),
            ("min must be a finite number", {"min": float("nan"), **basis}),
            ("min must be a finite number", {"min": float("-inf"), **basis}),
            ("max must be a finite number", {"max": float("inf"), **basis}),
            ("min must be a finite number", {"min": True, **basis}),
            ("min must be a finite number", {"min": "1", **basis}),
            ("max must be a finite number", {"max": None, **basis}),
            ("range_basis must say", {"min": 1}),
            ("range_basis must say", {"max": 9, "range_basis": "  "}),
            ("range_basis must say", {"min": 1, "range_basis": ["a", "b"]}),
            ("range_basis needs a min or a max", basis),
            ("unknown keys .*'minimum'", {"minimum": 1, **basis}),
            ("unknown keys .*'basis'", {"min": 1, "basis": "x", **basis}),
        ):
            with (
                self.subTest(limits=limits),
                self.assertRaisesRegex(ValueError, f"params.threshold.*{finding}.*C-13"),
            ):
                lint(**limits)

    def test_limits_need_a_default_that_is_a_number(self):
        spec = {"cxf": "persist.delayOnInit", "default": True, "min": 0, "range_basis": "x"}
        self.write_card_fields(params={"setting": spec})
        with self.assertRaisesRegex(ValueError, "default must be a finite number.*C-13"):
            lint_fault(self.bundle, "verified", self.corpus)

    def test_diagram_mention_without_a_body_link_is_refused(self):
        self.card.write_text(
            self.card.read_text().replace("(diagram.svg)", "see diagram.svg")
        )
        with self.assertRaisesRegex(ValueError, "D-1"):
            lint_fault(self.bundle, "verified", self.corpus)

    def test_literal_none_is_not_null_provenance(self):
        self.write_card_fields(derived_from="none")
        with self.assertRaisesRegex(ValueError, "G-4"):
            lint_fault(self.bundle, "verified", self.corpus)

    def test_conditional_component_is_refused_in_the_graph_and_its_mutants(self):
        # G-12: an `@if` guard on a block or a boundary, read as text; a comment is no guard.
        block = "block bothOpen = CDL.Logical.And\n"
        guarded = 'block bothOpen = CDL.Logical.And @if "enabled"\n'
        for source, line in (("graph.oce", 10), ("mutants/no_persistence.oce", 10)):
            with self.subTest(source=source):
                path = self.bundle / source
                text = path.read_text()
                self.assertEqual(text.split("\n")[line - 1] + "\n", block)
                path.write_text(text.replace(block, guarded))
                message = f"^{source}: line {line} carries an @if guard, a conditional component"
                with self.assertRaisesRegex(ValueError, message + r" \(G-12\)$"):
                    lint_fault(self.bundle, "verified", self.corpus)
                path.write_text(text.replace(block, f"# {guarded.strip()}\n{block}"))
                lint_fault(self.bundle, "verified", self.corpus)
                path.write_text(text)
        path = self.bundle / "graph.oce"
        text = path.read_text()
        # The printer writes a boundary's guard before its records.
        boundary = text.split("\n")[3]
        self.assertTrue(boundary.startswith("in ") and " @record(" in boundary, boundary)
        guarded = boundary.replace(" @record(", ' @if "fitted" @record(', 1)
        path.write_text(text.replace(boundary, guarded, 1))
        with self.assertRaisesRegex(ValueError, "^graph.oce: line 4 carries an @if guard"):
            lint_fault(self.bundle, "verified", self.corpus)

    def test_unlisted_mutant_pair_is_refused(self):
        vectors = json.loads(self.vectors.read_bytes())
        vectors["mutants"].pop()
        self.vectors.write_text(json.dumps(vectors))
        with self.assertRaisesRegex(ValueError, "unexpected.*no_persistence"):
            lint_fault(self.bundle, "verified", self.corpus)

    def test_missing_mutant_source_is_refused(self):
        (self.bundle / "mutants/no_persistence.oce").unlink()
        with self.assertRaisesRegex(ValueError, "missing.*no_persistence.oce"):
            lint_fault(self.bundle, "verified", self.corpus)

    def test_empty_mutant_description_is_refused(self):
        vectors = json.loads(self.vectors.read_bytes())
        vectors["mutants"][0]["description"] = " "
        self.vectors.write_text(json.dumps(vectors))
        with self.assertRaisesRegex(ValueError, "M-4"):
            lint_fault(self.bundle, "verified", self.corpus)

    def test_wrong_root_is_refused(self):
        graph = self.bundle / "graph.cxf.jsonld"
        graph.write_text(graph.read_text().replace("ahu_0016", "ahu_fc_050"))
        with self.assertRaisesRegex(ValueError, "expected root"):
            lint_fault(self.bundle, "verified", self.corpus)

    def test_non_exact_receipt_is_refused(self):
        receipt = self.bundle / "receipt.json"
        data = json.loads(receipt.read_bytes())
        data["comparison"]["mode"] = "tolerance"
        receipt.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "V-5"):
            lint_fault(self.bundle, "verified", self.corpus)

    def refuse_receipts(self, cases):
        """The bundle's own receipt passes, and each case's change to a copy of it is refused."""
        lint_fault(self.bundle, "verified", self.corpus)
        path = self.bundle / "receipt.json"
        committed = path.read_bytes()
        for name, change, finding in cases:
            with self.subTest(name):
                receipt = json.loads(committed)
                change(receipt, receipt["body"]["scenarios"])
                path.write_text(json.dumps(receipt))
                with self.assertRaisesRegex(ValueError, rf"^receipt.json: {finding}.* \(V-5\)$"):
                    lint_fault(self.bundle, "verified", self.corpus)

    def test_receipt_without_a_complete_passed_checked_run_is_refused(self):
        def never_ran(receipt, scenarios):
            # What engine 0.13.0 wrote.
            del receipt["execution_modes"], receipt["body"]["totals"]["checked_frames"]
            for scenario in scenarios:
                del scenario["checked"], scenario["reference_status"]

        def failed(receipt, scenarios):
            # What `oce verify` writes for a frame that only Checked refuses.
            frame = {"t": 600.0, "tick": 10, "refusal": "numeric", "value": "nan"}
            frames = {"executed": 10, "refused": 1, "substituted": 0}
            scenarios[1].update(status="fail", checked={"frames": frames, "refusal": frame})
            receipt["passed"] = False
            receipt["body"]["status"] = "fail"

        def verdict(_, scenarios):
            scenarios[1]["status"] = "fail"

        def refused_frame(_, scenarios):
            scenarios[1]["checked"]["frames"]["refused"] = 1

        def refusal(_, scenarios):
            scenarios[1]["checked"]["refusal"] = {"t": 600.0, "tick": 10, "refusal": "numeric"}

        def fewer_frames(_, scenarios):
            scenarios[1]["checked"]["frames"]["executed"] -= 1

        def one_scenario_without(_, scenarios):
            del scenarios[1]["checked"]

        def mode_not_named(receipt, _):
            receipt["execution_modes"].remove("checked")

        run = "the checked run of scenario 'normal_cooling'"
        self.refuse_receipts(
            (
                ("no run", never_ran, r"no checked run of the scenarios \['normal_heating', 'nor"),
                ("failed run", failed, f"{run} refused a frame"),
                ("verdict alone", verdict, f"{run} did not pass: fail"),
                ("refused frame alone", refused_frame, f"{run} refused a frame"),
                ("refusal alone", refusal, f"{run} refused a frame"),
                ("fewer frames", fewer_frames, f"{run} executed 30 of 31 frames"),
                (
                    "one scenario without a run",
                    one_scenario_without,
                    r"no checked run of the scenarios \['normal_cooling'\]",
                ),
                ("mode not named", mode_not_named, "execution_modes does not name 'checked'"),
            )
        )

    def test_receipt_without_a_complete_passed_reference_run_is_refused(self):
        def never_ran(receipt, scenarios):
            receipt["execution_modes"].remove("reference")
            for scenario in scenarios:
                del scenario["frames"], scenario["reference_status"]

        def failed(_, scenarios):
            scenarios[1].update(status="fail", reference_status="fail")

        def refused_frame(_, scenarios):
            scenarios[1]["frames"]["refused"] = 1

        def mode_not_named(receipt, _):
            receipt["execution_modes"].remove("reference")

        def both_runs_short(_, scenarios):
            for frames in (scenarios[1]["frames"], scenarios[1]["checked"]["frames"]):
                frames["executed"] -= 1

        def scenario_left_out(_, scenarios):
            del scenarios[1]

        run = "the reference run of scenario 'normal_cooling'"
        self.refuse_receipts(
            (
                ("no run", never_ran, r"no reference run of the scenarios \['normal_heating', "),
                ("failed run", failed, f"{run} did not pass: fail"),
                ("refused frame", refused_frame, f"{run} refused a frame"),
                ("mode not named", mode_not_named, "execution_modes does not name 'reference'"),
                ("both runs short", both_runs_short, f"{run} executed 30 of 31 frames"),
                ("no run in either", scenario_left_out, r".*missing \['normal_cooling'\]"),
            )
        )

    def test_stale_stamp_is_refused(self):
        self.card.write_text(self.card.read_text().replace("caught: 3", "caught: 0"))
        with self.assertRaisesRegex(ValueError, "V-6"):
            lint_fault(self.bundle, "verified", self.corpus)

    def test_frame_refused_does_not_kill_a_mutant(self):
        receipt = self.bundle / "receipt.json"
        data = json.loads(receipt.read_bytes())
        data["body"]["mutants"]["entries"][0]["failure"]["code"] = "frame-refused"
        receipt.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "M-6"):
            lint_fault(self.bundle, "verified", self.corpus)

    def test_draft_without_mutants_requires_neither_stamp_nor_receipt(self):
        _, front, body = self.card.read_text().split("---\n", 2)
        card = yaml.safe_load(front)
        card["status"] = "draft"
        self.card.write_text("---\n" + yaml.safe_dump(card) + "---\n" + body)
        with self.assertRaisesRegex(ValueError, "V-8"):
            lint_fault(self.bundle, "draft", self.corpus)
        del card["verified"]
        self.card.write_text("---\n" + yaml.safe_dump(card) + "---\n" + body)
        vectors = json.loads(self.vectors.read_bytes())
        del vectors["mutants"]
        self.vectors.write_text(json.dumps(vectors))
        shutil.rmtree(self.bundle / "mutants")
        with self.assertRaisesRegex(ValueError, "unexpected.*receipt.json"):
            lint_fault(self.bundle, "draft", self.corpus)
        (self.bundle / "receipt.json").unlink()
        lint_fault(self.bundle, "draft", self.corpus)
        (self.bundle / "mutants").mkdir()
        with self.assertRaisesRegex(ValueError, "unexpected.*mutants"):
            lint_fault(self.bundle, "draft", self.corpus)

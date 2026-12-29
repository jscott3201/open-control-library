"""Fault bundle findings that a successful subject replay alone cannot detect."""

import json
import re
import shutil
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import yaml

from tools.lint.fault_bundle import (
    CONFIDENCES,
    ESTIMATION_METHODS,
    check_estimate,
    lint_fault,
    read_card,
)
from tools.point_resolution import load_point_corpus

REPO = Path(__file__).resolve().parents[3]
BUNDLE = REPO / "faults/ahu/AHU-0016"
SCENARIOS = [row["name"] for row in json.loads((BUNDLE / "vectors.json").read_bytes())["scenarios"]]
RENEW = "(V-5); run python3 tools/update_digests.py --write"

# What is not a value of a field that holds one name: a wrong type, or a text that is close to one.
NOT_A_NAME = (True, False, 0, 0.0, None, "", " ", [], {}, ["HIGH"], {"HIGH": "HIGH"})


def near(value: str) -> tuple[str, ...]:
    """Texts that are close to an allowed value and are not it."""
    return (value.lower(), value.title(), f" {value}", f"{value} ", f"{value}\n", value[:-1], value + "S")


def counts(executed, refused=0, substituted=0) -> str:
    return f'{{"executed": {executed}, "refused": {refused}, "substituted": {substituted}}}'


def has_frames(run: str, *found) -> str:
    """The finding on a run whose frame counts are not those of the bundle's 31 ticks."""
    return f"{run} has the frames {counts(*found)}, not {counts(31)} (V-5)"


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

    def refuse_card(self, message, **fields):
        """The card with these fields is refused with this message."""
        self.write_card_fields(**fields)
        with self.assertRaisesRegex(ValueError, message):
            lint_fault(self.bundle, "verified", self.corpus)

    def without_field(self, field):
        """Take a field out of the front matter of the card on disk."""
        _, front, body = self.card.read_text().split("---\n", 2)
        card = yaml.safe_load(front)
        del card[field]
        self.card.write_text("---\n" + yaml.safe_dump(card) + "---\n" + body)

    def test_confidence_and_estimation_method_hold_only_a_listed_value(self):
        for field, values in (
            ("confidence", ("HIGH", "MEDIUM", "LOW")),
            (
                "estimation_method",
                (
                    "DIRECT_MEASUREMENT",
                    "BASELINE_COMPARISON",
                    "PROXY_ESTIMATION",
                    "QUALITATIVE_ONLY",
                ),
            ),
        ):
            refusal = rf"^card\.md: {field} is .*, not one of {', '.join(values)} \(C-3\)$"
            for value in values:
                with self.subTest(field=field, value=value):
                    self.write_card_fields(**{field: value})
                    lint_fault(self.bundle, "verified", self.corpus)
            wrong = [text for value in values for text in near(value)]
            other = "PROXY_EMISSIONS" if field == "estimation_method" else "PROXY_ESTIMATION"
            for value in (*NOT_A_NAME, list(values), "OTHER", other, *wrong):
                with self.subTest(field=field, value=value):
                    self.refuse_card(refusal.replace(".*", re.escape(repr(value))), **{field: value})
            with self.subTest(field=field, value="missing"):
                self.write_card_fields()
                self.without_field(field)
                with self.assertRaisesRegex(ValueError, refusal.replace(".*", "None")):
                    lint_fault(self.bundle, "verified", self.corpus)

    def test_the_schema_lists_each_value_with_a_line_of_meaning(self):
        schema = (REPO / "SCHEMA.md").read_text()
        for field, values in (
            ("confidence", CONFIDENCES),
            ("estimation_method", ESTIMATION_METHODS),
        ):
            with self.subTest(field=field):
                [row] = re.findall(rf"^\| `{field}` \| enum \| ✓ \| (.*); see below \|$", schema, re.MULTILINE)
                self.assertEqual(row, r" \| ".join(f"`{value}`" for value in values))
                [text] = re.findall(rf"^- \*\*`{field}`\*\*(.*?)^- \*\*", schema, re.MULTILINE | re.DOTALL)
                self.assertEqual(tuple(re.findall(r"^  - `([A-Z_]+)`:? \w", text, re.MULTILINE)), values)
        flat = " ".join(schema.split())
        for sentence in (
            "**`confidence`** says how sure a sustained alarm is, with every gate met.",
            "`HIGH`: no healthy state and no other fault is known that gives it.",
            "A sensor that has failed outright, or two sensors in error at once, does not count here; "
            "an error of ordinary size does (below).",
            "`MEDIUM`: the card names a healthy state or another fault that can still give it.",
            "A cause of the card's own finding is not a reason, however the finding came about.",
            "An error of the rule's own sensors is a reason for `MEDIUM` where an error of ordinary size, "
            "the drift or tolerance that the card names, can give the alarm on a healthy unit.",
            "Where the card names no drift or tolerance, take the usual tolerance of that kind of sensor.",
            "It is no reason where the alarm needs a sensor that has failed outright, or two at once; "
            "the card then says so in its reason.",
            "A site value that was entered wrongly is no reason for `MEDIUM`; a healthy plant that departs "
            "from a rightly entered value is.",
            "`LOW`: a hint that needs a check on site.",
            "`LOW` goes before `MEDIUM`: a card is `LOW` where it says that the alarm is only a hint "
            "and that no repair should be ordered on it before a check on site, whatever else it names.",
            "It does not speak about the energy figure; `estimation_method` does",
            "`DIRECT_MEASUREMENT` only when one of the rule's own points measures the wasted power",
            "`BASELINE_COMPARISON`: the figure is the gap between what the equipment does and a baseline",
            "`PROXY_ESTIMATION`: another quantity stands in for the waste, and the figure is an estimate.",
            "`QUALITATIVE_ONLY`: the card takes no figure for the waste from what the rule reads",
        ):
            with self.subTest(sentence=sentence):
                self.assertIn(sentence, flat)

    def test_a_very_long_wrong_value_gives_a_short_message(self):
        text = "x" * 1_000_000
        for value in (text, [text] * 1000, {text: [text]}, [[[text] * 9] * 9] * 9):
            for fields in (
                {"confidence": value},
                {"estimation_method": value},
                {"emissions": {"method": value}},
            ):
                card = {"confidence": "LOW", "estimation_method": "PROXY_ESTIMATION", **fields}
                with self.subTest(field=list(fields)[0], value=type(value)):
                    with self.assertRaisesRegex(ValueError, r"\(C-(3|17)\)$") as caught:
                        check_estimate(card)
                    self.assertLess(len(str(caught.exception)), 400)

    def test_emissions_method_is_one_name_in_capitals(self):
        for method in ("PROXY_EMISSIONS", "QUALITATIVE_EMISSIONS", "MEASURED_KWH_X_GRID_FACTOR", "NONE"):
            with self.subTest(method=method):
                self.write_card_fields(emissions={"scope": "2", "method": method})
                lint_fault(self.bundle, "verified", self.corpus)
        for method in (
            *NOT_A_NAME,
            *near("PROXY_EMISSIONS")[:-2],
            "PROXY EMISSIONS",
            "PROXY-EMISSIONS",
            "_PROXY",
            "PROXY_",
            "PROXY__EMISSIONS",
        ):
            with self.subTest(method=method):
                self.refuse_card(
                    rf"emissions\.method is {re.escape(repr(method))}, not one name in capitals \(C-17\)$",
                    emissions={"scope": "2", "method": method},
                )
        for emissions in (True, 0, 0.0, None, "", "PROXY_EMISSIONS", [], ["method"], {}, {"scope": "2"}):
            with self.subTest(emissions=emissions):
                self.refuse_card(r"emissions\.method is None, .* \(C-17\)$", emissions=emissions)
        with self.subTest(emissions="missing"):
            self.write_card_fields()
            self.without_field("emissions")
            with self.assertRaisesRegex(ValueError, r"emissions\.method is None, .* \(C-17\)$"):
                lint_fault(self.bundle, "verified", self.corpus)

    def test_direct_emissions_need_a_direct_measurement(self):
        direct = {"scope": "2", "method": "DIRECT_EMISSIONS"}
        self.write_card_fields(estimation_method="DIRECT_MEASUREMENT", emissions=direct)
        lint_fault(self.bundle, "verified", self.corpus)
        for estimation in ("BASELINE_COMPARISON", "PROXY_ESTIMATION", "QUALITATIVE_ONLY"):
            with self.subTest(estimation=estimation):
                self.refuse_card(
                    rf"DIRECT_EMISSIONS needs estimation_method DIRECT_MEASUREMENT, not {estimation} \(C-17\)$",
                    estimation_method=estimation,
                    emissions=direct,
                )
        for estimation in ESTIMATION_METHODS:
            for method in ("PROXY_EMISSIONS", "QUALITATIVE_EMISSIONS", "DIRECT_EMISSION"):
                with self.subTest(estimation=estimation, method=method):
                    self.write_card_fields(
                        estimation_method=estimation, emissions={"scope": "2", "method": method}
                    )
                    lint_fault(self.bundle, "verified", self.corpus)

    def test_the_values_of_the_141_cards(self):
        cards = [read_card(path.parent)[0] for path in sorted(REPO.glob("faults/*/*/card.md"))]
        self.assertEqual(
            Counter(card["confidence"] for card in cards), {"HIGH": 22, "MEDIUM": 101, "LOW": 18}
        )
        self.assertEqual(
            Counter(card["estimation_method"] for card in cards),
            {
                "DIRECT_MEASUREMENT": 1,
                "BASELINE_COMPARISON": 8,
                "PROXY_ESTIMATION": 79,
                "QUALITATIVE_ONLY": 53,
            },
        )
        self.assertEqual(
            Counter(card["emissions"]["method"] for card in cards),
            {
                "PROXY_EMISSIONS": 84,
                "QUALITATIVE_EMISSIONS": 56,
                "MEASURED_KWH_X_GRID_FACTOR": 1,
            },
        )

    def test_no_card_is_exempt_from_the_check_of_its_method_fields(self):
        for path in sorted(REPO.glob("faults/*/*/card.md")):
            card, _ = read_card(path.parent)
            check_estimate(card)
            for change in (
                {"confidence": "high"},
                {"estimation_method": "PROXY"},
                {"emissions": {"scope": "2", "method": "proxy"}},
                {"estimation_method": "PROXY_ESTIMATION", "emissions": {"method": "DIRECT_EMISSIONS"}},
            ):
                with self.subTest(card=card["id"], change=change):
                    with self.assertRaisesRegex(ValueError, r"\(C-(3|17)\)$"):
                        check_estimate({**card, **change})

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
        """The bundle's own receipt passes, and each case's change to a copy of it is refused. A
        finding that ends in RENEW also says how to write the receipt again."""
        lint_fault(self.bundle, "verified", self.corpus)
        path = self.bundle / "receipt.json"
        committed = path.read_bytes()
        for name, change, finding in cases:
            with self.subTest(name):
                receipt = json.loads(committed)
                change(receipt, receipt["body"]["scenarios"])
                path.write_text(json.dumps(receipt))
                with self.assertRaises(ValueError) as refused:
                    lint_fault(self.bundle, "verified", self.corpus)
                self.assertEqual(str(refused.exception), "receipt.json: " + finding)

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

        def refusal(_, scenarios):
            scenarios[1]["checked"]["refusal"] = {"t": 600.0, "tick": 10, "refusal": "numeric"}

        def frames(**counts):
            return lambda _, scenarios: scenarios[1]["checked"]["frames"].update(counts)

        def last_scenario(_, scenarios):
            scenarios[-1]["checked"]["frames"]["executed"] = 30

        def without(value):
            return lambda _, scenarios: scenarios[1].update(checked=value)

        def one_scenario_without(_, scenarios):
            del scenarios[1]["checked"]

        run = "the checked run of scenario 'normal_cooling'"
        no_run = f"no checked run of the scenarios ['normal_cooling'] {RENEW}"
        self.refuse_receipts(
            (
                ("no run", never_ran, f"no checked run of the scenarios {SCENARIOS} {RENEW}"),
                ("failed run", failed, f"{run} refused a frame (V-5)"),
                ("verdict alone", verdict, f"{run} did not pass: fail (V-5)"),
                ("refusal alone", refusal, f"{run} refused a frame (V-5)"),
                ("refused frame alone", frames(refused=1), has_frames(run, 31, 1)),
                ("fewer frames", frames(executed=30), has_frames(run, 30)),
                ("more frames", frames(executed=32), has_frames(run, 32)),
                ("substituted frame", frames(substituted=1), has_frames(run, 31, 0, 1)),
                ("null count", frames(refused=None), has_frames(run, 31, "null")),
                ("Boolean count", frames(refused=False), has_frames(run, 31, "false")),
                ("text count", frames(refused=""), has_frames(run, 31, '""')),
                ("Real count", frames(executed=31.0), has_frames(run, "31.0")),
                (
                    "last scenario",
                    last_scenario,
                    has_frames("the checked run of scenario 'transient_overlap'", 30),
                ),
                ("one scenario without a run", one_scenario_without, no_run),
                ("null run", without(None), no_run),
                ("empty run", without({}), no_run),
            )
        )

    def test_receipt_without_a_complete_passed_reference_run_is_refused(self):
        def never_ran(receipt, scenarios):
            receipt["execution_modes"].remove("reference")
            for scenario in scenarios:
                del scenario["frames"], scenario["reference_status"]

        def verdict(status):
            return lambda _, rows: rows[1].update(status=status, reference_status=status)

        def refused_frame(_, scenarios):
            scenarios[1]["frames"]["refused"] = 1

        def no_frames(_, scenarios):
            del scenarios[1]["frames"]

        def every_run_short(_, scenarios):
            for scenario in scenarios:
                for run in (scenario, scenario["checked"]):
                    run["frames"]["executed"] -= 1

        run = "the reference run of scenario 'normal_cooling'"
        self.refuse_receipts(
            (
                ("no run", never_ran, f"no reference run of the scenarios {SCENARIOS} {RENEW}"),
                ("failed run", verdict("fail"), f"{run} did not pass: fail (V-5)"),
                ("nothing compared", verdict("no_data"), f"{run} did not pass: no_data (V-5)"),
                ("refused frame", refused_frame, has_frames(run, 31, 1)),
                ("no frames", no_frames, f"{run} has the frames null, not {counts(31)} (V-5)"),
                (
                    "every run short",
                    every_run_short,
                    has_frames("the reference run of scenario 'normal_heating'", 30),
                ),
            )
        )

    def test_receipt_must_name_exactly_the_two_execution_modes(self):
        def modes(value):
            return lambda receipt, _: receipt.update(execution_modes=value)

        self.refuse_receipts(
            (
                json.dumps(value),
                modes(value),
                f'execution_modes is {json.dumps(value)}, not ["reference", "checked"] {RENEW}',
            )
            for value in (
                ["reference"],
                ["checked"],
                [],
                ["checked", "reference"],
                ["reference", "checked", "checked"],
                ["reference", "checked", "other"],
                "reference, checked",
                {"checked": True, "reference": True},
                None,
            )
        )

    def test_receipt_must_hold_the_scenarios_of_the_vectors_in_order(self):
        def renamed(_, scenarios):
            scenarios[1]["name"] = "other"

        listed = "its scenarios are not those of vectors.json:"
        self.refuse_receipts(
            (
                (
                    "left out",
                    lambda _, rows: rows.pop(1),
                    f"{listed} missing ['normal_cooling'] {RENEW}",
                ),
                (
                    "added",
                    lambda _, rows: rows.append({**rows[0], "name": "other"}),
                    f"{listed} extra ['other'] {RENEW}",
                ),
                (
                    "repeated",
                    lambda _, rows: rows.append(rows[0]),
                    f"{listed} extra ['normal_heating'] {RENEW}",
                ),
                ("reordered", lambda _, rows: rows.reverse(), f"{listed} another order {RENEW}"),
                (
                    "renamed",
                    renamed,
                    f"{listed} missing ['normal_cooling'], extra ['other'] {RENEW}",
                ),
            )
        )

    def test_receipt_of_another_shape_is_one_readable_line(self):
        shape = "does not have the shape of an oce/receipt/v1 vector receipt"

        def clock(**fields):
            return lambda receipt, _: receipt["body"]["clock"].update(fields)

        def another_clock(text):
            committed = '{"horizon_s": 1800, "step_s": 60}'
            return f"its clock {text} is not that of vectors.json, {committed} {RENEW}"

        self.refuse_receipts(
            (
                (
                    "no body",
                    lambda receipt, _: receipt.pop("body"),
                    f"{shape}: no member 'body' {RENEW}",
                ),
                (
                    "no verdict",
                    lambda _, rows: rows[1].pop("status"),
                    f"{shape}: no member 'status' {RENEW}",
                ),
                (
                    "no content id",
                    lambda receipt, _: receipt.pop("content_id"),
                    f"{shape}: no member 'content_id' {RENEW}",
                ),
                (
                    "scenario as text",
                    lambda _, rows: rows.insert(1, "normal_cooling"),
                    f"{shape} {RENEW}",
                ),
                (
                    "run as text",
                    lambda _, rows: rows[1].update(checked="pass"),
                    f"{shape} {RENEW}",
                ),
                (
                    "zero step",
                    clock(step_s=0),
                    another_clock('{"horizon_s": 1800, "step_s": 0}'),
                ),
                (
                    "infinite horizon",
                    clock(horizon_s=float("inf")),
                    f"cannot be read: non-finite number Infinity {RENEW}",
                ),
            )
        )
        (self.bundle / "receipt.json").write_text('{"body": ')
        with self.assertRaisesRegex(ValueError, "^receipt.json: cannot be read: not JSON: Expecting .*V-5"):
            lint_fault(self.bundle, "verified", self.corpus)

    def set_clock(self, step, horizon, frames=None):
        """Another clock in `vectors.json` and, with `frames`, in the receipt with that count."""
        clock = {"step_s": step, "horizon_s": horizon}
        vectors = json.loads(BUNDLE.joinpath("vectors.json").read_bytes())
        self.vectors.write_text(json.dumps({**vectors, "clock": clock}))
        if frames is None:
            return
        receipt = json.loads(BUNDLE.joinpath("receipt.json").read_bytes())
        receipt["body"]["clock"] = clock
        for scenario in receipt["body"]["scenarios"]:
            for run in (scenario, scenario["checked"]):
                run["frames"]["executed"] = frames
        (self.bundle / "receipt.json").write_text(json.dumps(receipt))

    def test_receipt_is_stale_after_a_change_of_the_clock(self):
        self.set_clock(60, 3600)
        with self.assertRaisesRegex(ValueError, "^receipt.json: its clock .* is not that of vectors"):
            lint_fault(self.bundle, "verified", self.corpus)

    def test_frames_are_counted_by_the_rounded_number_of_steps(self):
        # 4.3 / 0.1 is just below 43 in binary64. The engine runs 44 frames, at 0 s to 43 x 0.1 s.
        self.assertEqual(int(4.3 / 0.1), 42)
        self.set_clock(0.1, 4.3, frames=44)
        lint_fault(self.bundle, "verified", self.corpus)
        self.set_clock(0.1, 4.3, frames=43)
        with self.assertRaisesRegex(ValueError, '"executed": 43.*, not {"executed": 44'):
            lint_fault(self.bundle, "verified", self.corpus)

    def test_clock_that_counts_no_ticks_is_one_readable_line(self):
        for step, horizon in ((0, 1800), (1e-10, 1e308), ("60", 1800)):
            with self.subTest(step=step, horizon=horizon):
                self.set_clock(step, horizon, frames=31)
                with self.assertRaisesRegex(
                    ValueError, "^vectors.json: the clock {.*} has no whole number of steps$"
                ):
                    lint_fault(self.bundle, "verified", self.corpus)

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

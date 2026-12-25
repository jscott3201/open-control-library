"""Integrity of the detached controls, not a simulation of a binder."""

import unittest
from collections import Counter

from tools.lint.tests.binding_literals import (
    FIELDS,
    OCO,
    SCALES,
    SITE,
    UNIT,
    digest,
    encoded,
    iri,
    unique,
)
from tools.lint.tests.binding_private_synthetic import PRIVATE, synthetic_result
from tools.lint.tests.binding_references import check_references
from tools.lint.tests.binding_synthetic import (
    CASES,
    DECLARATIONS,
    POLICY,
    SUBJECTS,
    synthetic,
)
from tools.lint.tests.test_binding_evidence import facts


class SyntheticBinding(unittest.TestCase):
    def test_controls_are_separate_and_complete(self):
        self.assertEqual(CASES.keys(), PRIVATE.keys())
        self.assertEqual(len(CASES), 88)
        counts, plans = Counter(), Counter()
        for case in CASES:
            with self.subTest(case=case):
                req, report = synthetic(case), synthetic_result(case)
                check_references(req)
                self.assertEqual(req["root"], report["root"])
                self.assertEqual(req["bundle"], report["bundle"])
                self.assertIn(CASES[case][0], POLICY)
                uses = unique((u[1], u) for u in req["host"]["uses"])
                self.assertEqual(sorted(uses), [r["input"] for r in report["rows"]])
                known = facts(req)
                plans[report["eligible"]] += 1
                self.assertEqual(
                    report["eligible"],
                    all(r["decision"] == "determinate" for r in report["rows"]),
                )
                for row in report["rows"]:
                    counts[row["decision"]] += 1
                    self.assertEqual(row["facts"], sorted(set(row["facts"])))
                    self.assertTrue(
                        set(row["facts"]) <= known.keys(),
                        set(row["facts"]) - known.keys(),
                    )
                    self.assertEqual(row["sources"], ["fixture", "g"])
                    self.assertEqual(row["reasons"], sorted(row["reasons"]))
                    self.assertEqual(
                        row["selected"] is not None, row["decision"] == "determinate"
                    )
                    if row["selected"] and "derivation" in row["selected"]:
                        self.assertIn(row["selected"]["derivation"], row["facts"])
                    point = row["input"].rsplit(".", 1)[-1]
                    self.assertIn("u" + point, row["facts"])
                    for hit in row["candidates"] + row["leads"]:
                        self.assertIn(hit, [d[1] for d in req["host"]["domains"]])
                    self.check_records(req["declarations"][point], row["claims"])
        self.assertEqual(
            counts, {"incompatible": 47, "insufficient": 41, "determinate": 27}
        )
        self.assertEqual(plans, {False: 68, True: 20})

    def test_population_scope_is_not_a_use_or_constraint_scope(self):
        req = synthetic("other-population")
        self.assertEqual(facts(req)["pop"][1], "B")
        self.assertEqual(facts(req)["recipe"][2], "L")
        self.assertEqual(facts(req)["ux"][2:5], ["A", "L", None])
        self.assertFalse(req["host"]["constraints"])
        row = synthetic_result("other-population")["rows"][0]
        self.assertIn("pop", row["facts"])
        self.assertNotIn("B", row["facts"])

    def test_distinct_and_tentative_transcriptions(self):
        repeated = synthetic("reused-proof")
        self.assertEqual(repeated["host"]["pairings"], [])
        self.assertEqual(
            [p[1] for p in repeated["proposals"]], [[SITE + "x"], [SITE + "x"]]
        )
        for row in synthetic_result("reused-proof")["rows"]:
            self.assertEqual(row["candidates"], [SITE + "x"])
            self.assertEqual(
                row["reasons"],
                [["no-assignment", SITE + "x"], ["wrong-distinct", SITE + "x"]],
            )
        mixed = synthetic_result("mixed-tentative")["rows"][0]
        self.assertEqual(
            mixed["reasons"], [["provisional", None], ["unspecified", None]]
        )
        self.assertEqual(mixed["leads"], [SITE + "s"])
        self.assertEqual(
            [o[:3] for o in mixed["claims"][0][3]], [[0, 0, True], [1, 1, None]]
        )

    def test_reference_closure_mutations(self):
        for case, kind, array, index, value in (
            ("missing-source-owner", "node", "populations", 2, [iri("Valve")]),
            ("mixed-maximum", "node", "feedback", 2, SITE + "unknown"),
            ("mixed-maximum", "population", "feedback", 1, "recipe"),
            (
                "lookup",
                "node",
                "derivations",
                5,
                [[None, "lookup", "none", [SITE + "lost"]]],
            ),
            ("lookup", "method", "derivations", 3, "pop"),
            ("lookup", "source", "methods", 5, ["method"]),
            ("lookup", "scope", "uses", 3, "missing"),
            ("lookup", "citation", "uses", 8, ["method"]),
            ("lookup", "node", "domains", 1, iri("Pressure_Sensor")),
            ("complete", "input", "constraints", 3, ["urn:wrong", "urn:other"]),
            ("complete", "constraint", "pairings", 1, "yes1"),
            ("complete", "node", "pairings", 2, [SITE + "gone", SITE + "y"]),
            ("exhaust-space", "node", "service", 1, SITE + "missing"),
        ):
            with self.subTest(case=case, array=array, index=index):
                req = synthetic(case)
                req["host"][array][0][index] = value
                with self.assertRaisesRegex(ValueError, "dangling " + kind):
                    check_references(req)
        for case in ("missing-source-owner", "crossed-source", "foreign-source"):
            req = synthetic(case)
            req["triples"] = [t for t in req["triples"] if t[0] != "ta"]
            with self.assertRaisesRegex(ValueError, "dangling node: urn:example:a"):
                check_references(req)
        req = synthetic("calendar")
        # A host output and a scope are declarations even without triples.
        req["triples"] = [t for t in req["triples"] if t[0] != "tx"]
        req["host"]["scope"].append(["B", "unit", SITE + "other"])
        req["proposals"][0][1].append(SITE + "other")
        check_references(req)
        req["proposals"][0][1].append(iri("Supply_Fan"))
        with self.assertRaisesRegex(ValueError, "dangling node"):
            check_references(req)

    def test_independent_real_requirements(self):
        # Transcribed from each cited commission or graph slot. No delivery
        # participates in these assertions, even in negative delivery cases.
        absolute = ("ThermodynamicTemperature", "K", UNIT + "K")
        relative = ("dimensionless", "%", UNIT + "PERCENT")
        requirements = {
            "temp": (*absolute, "g", "g"),
            "difference": ("TemperatureDifference", "K", UNIT + "K", "g", "g"),
            "pair": (*absolute, "fixture", "fixture"),
            "ratio": (*relative, "fixture", "fixture"),
            "actuator": (*relative, "fixture", "fixture"),
            "damper": (*relative, "fixture", "fixture"),
            "mixed": (*relative, "fixture", "fixture"),
            "commands": (*relative, "fixture", "fixture"),
            "process": ("dimensionless", "1", None, "fixture", "fixture"),
            "evaporator": (
                "ThermodynamicTemperature",
                "°C",
                UNIT + "DEG_C",
                "fixture",
                "fixture",
            ),
        }
        for case, (model, *_) in CASES.items():
            req = synthetic(case)
            for use in req["host"]["uses"]:
                subject = req["declarations"][use[0][1:]]
                if SUBJECTS[subject][0] != "Real":
                    continue
                with self.subTest(case=case, subject=subject):
                    quantity, scale, unit, q, s = requirements[model]
                    if case == "no-graph-slots":
                        q = s = "fixture"
                    if case == "contradict-quantity":
                        quantity = "TemperatureDifference"
                    if case == "contradict-scale":
                        scale = "degC"
                    if case == "omit-quantity":
                        quantity = None
                    if case == "omit-scale":
                        scale = None
                    if case == "uncited-scale":
                        s = None
                    if case in ("uncited-quantity", "both-gaps") or (
                        case == "uncited-first" and subject == "first"
                    ):
                        q = None
                    if case in (
                        "missing-quantity-mixed",
                        "missing-quantity-and-recipe",
                    ) or (case == "omitted-first" and subject == "first"):
                        quantity = q = None
                    self.assertEqual(use[6], [quantity, scale, unit, None])
                    self.assertEqual(use[7], ["fixture", "g"])
                    self.assertEqual(use[8], [q] if q else [])
                    self.assertEqual(use[9], [s] if s else [])
        self.assertEqual(
            facts(synthetic("fraction"))["dx"][3],
            ["dimensionless", "1", UNIT + "UNITLESS", None],
        )
        self.assertEqual(
            facts(synthetic("absolute-as-drop"))["dx"][3],
            ["ThermodynamicTemperature", "K", UNIT + "K", None],
        )
        self.assertEqual(
            facts(synthetic("omitted-first"))["dx"][3],
            ["ThermodynamicTemperature", "K", UNIT + "K", None],
        )

    def test_mixed_maximum_and_gap_witnesses(self):
        mixed = facts(synthetic("mixed-maximum"))
        self.assertEqual(mixed["fb"], ["fb", "pop", SITE + "b", False])
        self.assertEqual(
            mixed["recipe"][5],
            [
                [SITE + "a", "a", "none", [SITE + "p"]],
                [SITE + "b", "b", "feedback-absent", [SITE + "q"]],
            ],
        )
        self.assertEqual(mixed["tp"][3], iri("Valve_Position_Sensor"))
        self.assertEqual(mixed["tq"][3], iri("Valve_Position_Command"))
        row = synthetic_result("missing-quantity-and-recipe")["rows"][0]
        self.assertEqual(
            row["reasons"],
            [
                ["missing-derivation", SITE + "x"],
                ["missing-quantity-requirement", None],
            ],
        )
        self.assertNotIn("recipe", row["facts"])
        self.assertIn(
            "recipe", synthetic_result("missing-quantity-mixed")["rows"][0]["facts"]
        )
        for case in ("exhaust-space", "other-space", "unknown-space"):
            for row in synthetic_result(case)["rows"]:
                self.assertNotIn("tn", row["facts"])

    def check_records(self, subject, claims):
        records = SUBJECTS[subject][5:]
        self.assertEqual([c[0] for c in claims], FIELDS)
        for field, source, ordinal, origins in claims:
            if source is not None:
                self.assertEqual(origins[source][1], ordinal)
                self.assertIs(origins[source][2], False)
            for position, (index, record, flag, obj) in enumerate(origins):
                self.assertEqual(position, index)
                token = records[record]
                self.assertNotEqual(token, "opaque")
                self.assertIs(flag, {"T": True, "C": False, "U": None}[token[0]])
                cls, equipment, selector, scale, method = DECLARATIONS[token[1:]]
                if field == "class":
                    self.assertEqual(obj["value"], iri(cls))
                elif field == "equipment":
                    self.assertEqual(obj["value"], iri(equipment))
                elif field == "selector":
                    if selector.startswith(":"):
                        role = selector[1:]
                        self.assertEqual(obj["name"], role)
                        self.assertEqual(
                            obj["binds"],
                            POLICY["process-role" if role == "process" else role],
                        )
                    else:
                        self.assertEqual(obj["component"], iri(selector[1:]))
                        self.assertEqual(
                            obj["relation"],
                            {"+": "part", "=": "own equipment"}[selector[0]],
                        )
                elif field in ("unit", "sourceUnit"):
                    self.assertEqual(obj["value"], SCALES[scale][int(field == "unit")])
                else:
                    function, *inputs = method.split(",")
                    self.assertEqual(obj["inputs"], [iri(k) for k in inputs])
                    if function.startswith(":"):
                        self.assertEqual(obj["computation"], POLICY[function[1:]])
                    else:
                        self.assertEqual(obj["function"], OCO + function)

    def test_independent_locks(self):
        requests = [synthetic(c) for c in CASES]
        self.assertEqual(
            digest(encoded([DECLARATIONS, SUBJECTS, POLICY, requests])),
            "ce44ba7196e6ba0d776edf65de20a60e127673f620a4c147a73f993178c6dd4e",
        )
        # The same without the empty `provided` tables, which is what the pinned Engine reads.
        for request in requests:
            self.assertEqual(request["host"].pop("provided"), [])
        self.assertEqual(
            digest(encoded([DECLARATIONS, SUBJECTS, POLICY, requests])),
            "9b526ee5c7f079e57acbad7f646a136a8663c9cce9022c3910406c2af85edce5",
        )
        self.assertEqual(
            digest(encoded([synthetic_result(c) for c in PRIVATE])),
            "11ea113f985bf0d183ed2dfdadbf8eb067b51dae3ef6cc02717b8b4e6221204f",
        )

    def test_proposal_and_discovery_are_distinct(self):
        self.assertEqual(
            synthetic("exhaust-space")["proposals"],
            [
                ["urn:open-control-library:bundle:syn_space.x", [SITE + "x"]],
                ["urn:open-control-library:bundle:syn_space.y", [SITE + "y"]],
            ],
        )
        self.assertEqual(synthetic("complete")["proposals"], [])
        self.assertEqual(
            synthetic("empty-first")["proposals"],
            [["urn:open-control-library:bundle:syn_pair.x", []]],
        )
        self.assertEqual(
            synthetic("calendar")["proposals"],
            [
                ["urn:open-control-library:bundle:syn_daily.x", [SITE + "x"]],
                ["urn:open-control-library:bundle:syn_daily.y", [SITE + "y"]],
            ],
        )

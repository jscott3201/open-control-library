"""Integrity of the detached controls, not a simulation of a binder."""

import unittest
from collections import Counter

from tools.lint.tests.binding_literals import (
    FIELDS,
    OCO,
    SCALES,
    SITE,
    digest,
    encoded,
    iri,
    unique,
)
from tools.lint.tests.binding_private_synthetic import PRIVATE, synthetic_result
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
        self.assertEqual(len(CASES), 78)
        counts, plans = Counter(), Counter()
        for case in CASES:
            with self.subTest(case=case):
                req, report = synthetic(case), synthetic_result(case)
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
            counts, {"incompatible": 43, "insufficient": 36, "determinate": 23}
        )
        self.assertEqual(plans, {False: 61, True: 17})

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
                self.assertIs(flag, token.startswith("T"))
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
        data = [DECLARATIONS, SUBJECTS, POLICY, [synthetic(c) for c in CASES]]
        self.assertEqual(
            digest(encoded(data)),
            "03003d2045dbaa45de4a019e4f0cfb62d5b9985a02db444be67d0bd7050fe4c4",
        )
        self.assertEqual(
            digest(encoded([synthetic_result(c) for c in PRIVATE])),
            "d0d431056d0652b1ddcf949e0b6ca4e927e701eddb06a3d84a1d0933ffff4935",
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

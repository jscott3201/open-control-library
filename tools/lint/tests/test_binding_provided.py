"""The `provided` controls, checked without an Engine, and the projection of an empty table."""

import json
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.lint.tests import binding_provided, binding_sites
from tools.lint.tests.binding_index import (
    index_pairs,
    ontology_pairs,
    pinned_equipment,
)
from tools.lint.tests.binding_literals import BRICK, OCO, digest, encoded
from tools.lint.tests.binding_locks import provided_locks
from tools.lint.tests.binding_private_provided import (
    ANSWERS_SHA256,
    DECISIONS,
    PRIVATE,
    REFUSALS,
    frozen_provided_answers,
    provided_result,
)
from tools.lint.tests.binding_private_synthetic import synthetic_result
from tools.lint.tests.binding_projection import (
    ENGINE_READS_SHA256,
    engine_request,
    engine_requests,
)
from tools.lint.tests.binding_provided import (
    CASES,
    SUBJECTS,
    SUBJECTS_DIR,
    frozen_provided,
    provided_request,
    subject_file,
)
from tools.lint.tests.binding_provided_review import (
    PRIORITY,
    review,
    software_chain,
)
from tools.lint.tests.binding_references import check_references
from tools.lint.tests.binding_synthetic import synthetic
from tools.lint.tests.test_binding_evidence import compare, facts

PREFIX = "urn:open-control-library:bundle:syn_provided."


def check_result(case, raw, answer, edges):
    """Compare each row with its review. The fan proof is a copy of a qualified control."""
    rows = review(raw, subject_file(case).read_bytes(), edges)
    if case == "beside-point":
        [fan] = synthetic_result("fan-proof")["rows"]
        rows[PREFIX + "s"] = {**fan, "input": PREFIX + "s"}
    request = json.loads(raw)
    expected = {
        **{key: request[key] for key in ("scenario", "bundle", "root")},
        "direction": "in",
        "rows": [rows[path] for path in sorted(rows)],
        "eligible": all(
            row["decision"] in ("determinate", "provided") for row in rows.values()
        ),
    }
    compare(expected, answer)


class ProvidedControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.requests = frozen_provided()
        cls.answers = frozen_provided_answers(cls.requests)
        cls.edges = json.loads(pinned_equipment())["edges"]

    def test_every_answer_agrees_with_the_review(self):
        self.assertEqual(CASES.keys(), PRIVATE.keys())
        self.assertEqual((len(DECISIONS), len(REFUSALS)), (28, 14))
        for case in REFUSALS:
            with self.subTest(case=case):
                subject = subject_file(case).read_bytes()
                self.assertEqual(
                    review(self.requests[case], subject, self.edges), REFUSALS[case]
                )
        counts, eligible = Counter(), []
        for case in DECISIONS:
            with self.subTest(case=case):
                raw, result = self.requests[case], self.answers[case]["result"]
                self.assertEqual(self.answers[case]["request_sha256"], digest(raw))
                check_references(json.loads(raw))
                check_result(case, raw, result, self.edges)
                self.assertLessEqual(
                    {fact for row in result["rows"] for fact in row["facts"]},
                    facts(json.loads(raw)).keys(),
                )
                counts.update(row["decision"] for row in result["rows"])
                if result["eligible"]:
                    eligible.append(case)
        self.assertEqual(
            counts,
            {"provided": 5, "determinate": 1, "incompatible": 12, "insufficient": 11},
        )
        self.assertEqual(
            eligible,
            [
                "continuity",
                "beside-point",
                "site-hits",
                "class-dissent",
                "equipment-claim",
            ],
        )

    def test_a_wrong_expected_answer_fails(self):
        def edits(row):
            yield (
                "decision",
                "insufficient" if row["decision"] != "insufficient" else "provided",
            )
            yield "selected", None if row["selected"] else {"provided": "px"}
            yield "candidates", [*row["candidates"], "urn:example:x"]
            yield "leads", ["urn:example:x"]
            yield "reasons", row["reasons"][1:]
            yield "reasons", sorted([*row["reasons"], ["no-candidate", None]])
            yield "facts", row["facts"][1:]
            yield "facts", [*row["facts"], "zz"]
            yield "sources", row["sources"][1:]
            claims = deepcopy(row["claims"])
            claims[5] = ["derivation", 1, 1, []]
            yield "claims", claims

        for case in DECISIONS:
            raw = self.requests[case]
            for index, row in enumerate(provided_result(case)["rows"]):
                for field, value in edits(row):
                    with self.subTest(case=case, input=row["input"], field=field):
                        wrong = provided_result(case)
                        wrong["rows"][index][field] = value
                        with self.assertRaisesRegex(ValueError, "result differs"):
                            check_result(case, raw, wrong, self.edges)
            wrong = provided_result(case)
            wrong["eligible"] = not wrong["eligible"]
            with self.assertRaisesRegex(ValueError, "result differs"):
                check_result(case, raw, wrong, self.edges)

    def test_each_refusal_is_the_first_of_its_priority(self):
        self.assertEqual(set(REFUSALS.values()), set(PRIORITY))
        # Repair the one defect of each case. What is left is accepted or, in the case that has
        # two, the detail of the lower priority.
        repairs = {
            "undeclared-input": lambda r: r["host"]["provided"][0].__setitem__(
                1, PREFIX + "x"
            ),
            "also-proposed": lambda r: r["proposals"].clear(),
            "also-method": lambda r: r["host"]["methods"].clear(),
            "also-recipe": lambda r: r["host"].update(methods=[], derivations=[]),
            "second-row": lambda r: r["host"]["provided"].pop(),
            "shared-id": lambda r: r["host"]["provided"][0].__setitem__(0, "px"),
            "source-twice": lambda r: r["host"]["provided"][0][3].pop(),
            "empty-text": lambda r: r["host"]["provided"][0][2].__setitem__(1, "text"),
            "uncited-row": lambda r: r["host"]["provided"][0][3].append("g"),
            "in-pair": lambda r: r["host"]["constraints"].clear(),
            "in-role": lambda r: r["host"]["constraints"].clear(),
            "in-distinct": lambda r: r["host"]["constraints"].clear(),
            "function-row": lambda r: r["host"]["provided"][0][2].__setitem__(
                0, "computation"
            ),
            "uncited-and-proposed": lambda r: r["host"]["provided"][0][3].append("g"),
        }
        self.assertEqual(repairs.keys(), REFUSALS.keys())
        for case, repair in repairs.items():
            with self.subTest(case=case):
                request = json.loads(self.requests[case])
                repair(request)
                subject = subject_file(case).read_bytes()
                left = review(encoded(request), subject, self.edges)
                if case == "uncited-and-proposed":
                    self.assertEqual(left, "duplicate")
                else:
                    self.assertIsInstance(left, dict)

    def test_dangling_references_are_refused(self):
        for index, value, kind in (
            (1, PREFIX + "y", "provided input"),
            (3, ["fixture", "gone"], "source"),
        ):
            request = json.loads(self.requests["continuity"])
            request["host"]["provided"][0][index] = value
            with self.assertRaisesRegex(ValueError, "dangling " + kind):
                check_references(request)

    def test_the_fan_beside_the_flag_is_the_qualified_one(self):
        fan, beside = synthetic("fan-proof"), provided_request("beside-point")
        self.assertCountEqual(fan["triples"], beside["triples"])
        for table in ("scope", "domains"):
            self.assertEqual(fan["host"][table], beside["host"][table])
        [use] = fan["host"]["uses"]
        self.assertEqual([use[0], PREFIX + "s", *use[2:]], beside["host"]["uses"][0])

    def test_every_subject_is_used_and_shares_no_file_with_a_qualified_control(self):
        self.assertEqual({subject for subject, *_ in CASES.values()}, SUBJECTS.keys())
        self.assertEqual(
            {subject_file(case) for case in CASES},
            set(SUBJECTS_DIR.glob("provided-*.cxf.jsonld")),
        )
        self.assertEqual(
            {path.stem for path in SUBJECTS_DIR.glob("provided-*.oce")},
            {"provided-" + subject for subject in SUBJECTS},
        )

    def test_frozen_bytes_cannot_move(self):
        for table, key, value in (
            (binding_provided.TEXTS, "continuity", "Another text."),
            (binding_provided.CASES, "other-text", ["continuity", "-"]),
        ):
            with (
                patch.dict(table, {key: value}),
                self.assertRaisesRegex(ValueError, "provided request digest"),
            ):
                frozen_provided()
        with self.assertRaisesRegex(ValueError, "provided answer digest"):
            frozen_provided_answers(
                {**self.requests, "role": self.requests["continuity"]}
            )


class SoftwareClasses(unittest.TestCase):
    SOFTWARE, DERIVED = OCO + "SoftwareSignal", OCO + "DerivedSignal"

    def chain(self, cls, *pairs):
        return software_chain(cls, index_pairs(set(pairs)))

    def test_the_pinned_ontology_adds_no_named_subclass(self):
        # The first pair that this finds needs a frozen case whose class passes by it.
        pairs = ontology_pairs()
        below = {self.SOFTWARE}
        while new := {c for c, p in pairs if p in below} - below:
            below |= new
        self.assertEqual(len(below), 27)
        kept = [pair for pair in index_pairs(pairs) if below.intersection(pair)]
        self.assertEqual(kept, [])

    def test_a_chain_of_any_length_passes_and_cites_its_pairs(self):
        a, b, c = (OCO + name for name in "ABC")
        top = (self.SOFTWARE, BRICK + "Point")
        self.assertEqual(self.chain(self.SOFTWARE, top), (True, []))
        pairs = [top, (a, self.SOFTWARE), (b, a), (c, b)]
        self.assertEqual(self.chain(a, *pairs), (True, ["index:0"]))
        self.assertEqual(
            self.chain(c, *pairs), (True, ["index:2", "index:1", "index:0"])
        )
        # The shortest chain, then the one with the smallest IRIs.
        pairs = [(a, self.SOFTWARE), (b, self.SOFTWARE), (c, a), (c, b)]
        self.assertEqual(self.chain(c, *pairs), (True, ["index:2", "index:0"]))
        self.assertEqual(self.chain(c, *pairs, (c, self.SOFTWARE)), (True, ["index:4"]))

    def test_a_derived_signal_does_not_pass(self):
        a, b = OCO + "A", OCO + "B"
        pairs = [(self.DERIVED, self.SOFTWARE), (a, self.DERIVED), (b, a)]
        for cls in (self.DERIVED, a, b):
            self.assertEqual(self.chain(cls, *pairs), (False, []), cls)
            # The index has no such pair. The chain would not use one either.
            self.assertFalse(software_chain(cls, sorted(pairs))[0], cls)

    def test_a_second_chain_does_not_admit_a_derived_signal(self):
        a, b = OCO + "A", OCO + "B"
        pairs = [
            (self.DERIVED, self.SOFTWARE),
            (a, self.DERIVED),
            (a, b),
            (b, self.SOFTWARE),
        ]
        self.assertEqual(index_pairs(set(pairs)), [(b, self.SOFTWARE)])
        self.assertEqual(self.chain(a, *pairs), (False, []))
        self.assertEqual(self.chain(b, *pairs), (True, ["index:0"]))

    def test_a_class_that_is_equipment_and_a_software_signal_is_refused(self):
        a, both = OCO + "A", OCO + "Both"
        equipment = (both, BRICK + "Equipment")
        software = (both, self.SOFTWARE)
        for pairs in (
            [equipment, software],
            # The equipment pair of a derived class would open a chain by `both`.
            [equipment, software, (a, both), (a, self.DERIVED)],
            [equipment, (a, both), (a, self.DERIVED), (self.DERIVED, self.SOFTWARE)],
        ):
            with self.assertRaisesRegex(ValueError, "both equipment and a software"):
                index_pairs(set(pairs))
        for pair in (equipment, software):
            self.assertEqual(index_pairs({pair, (a, both)}), [(a, both), pair])

    def test_a_class_that_does_not_pass_cites_what_it_reached(self):
        fan, part = BRICK + "Supply_Fan", BRICK + "Fan"
        pairs = [(fan, part), (part, BRICK + "Equipment")]
        self.assertEqual(self.chain(fan, *pairs), (False, ["index:1", "index:0"]))
        # A cycle ends.
        self.assertEqual(software_chain("a", [("a", "b"), ("b", "a")])[0], False)

    def test_a_row_cites_the_chain_of_its_class(self):
        # `derived-subclass` with a synthetic index that gives its class another parent.
        raw = frozen_provided()["derived-subclass"]
        subject = subject_file("derived-subclass").read_bytes()
        cls = OCO + "Satisfied_Zone_Fraction"
        [row] = review(raw, subject, [[cls, self.SOFTWARE]]).values()
        self.assertEqual(row["decision"], "provided")
        self.assertEqual(row["facts"], ["index:0", "px", "ux"])


class Projection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.requests = binding_sites.frozen_requests(pinned_equipment())

    def test_every_frozen_request_carries_the_empty_table(self):
        for key, raw in self.requests.items():
            self.assertEqual(json.loads(raw)["host"]["provided"], [], key)
            self.assertEqual(raw.count(b'"provided":[],"scope":'), 1, key)

    def test_the_projection_removes_the_empty_table_and_nothing_else(self):
        reads = engine_requests(self.requests)
        for key, raw in self.requests.items():
            self.assertEqual(reads[key], raw.replace(b'"provided":[],', b"", 1), key)
        self.assertNotEqual(ENGINE_READS_SHA256, binding_sites.REQUESTS_SHA256)

    def test_a_table_with_rows_is_never_projected(self):
        for case, raw in frozen_provided().items():
            with (
                self.subTest(case=case),
                self.assertRaisesRegex(ValueError, "only an empty provided table"),
            ):
                engine_request(raw)

    def test_a_request_without_the_table_is_not_a_frozen_one(self):
        reads = engine_requests(self.requests)
        with self.assertRaisesRegex(ValueError, "only an empty provided table"):
            engine_request(reads["AHU-0031", "base"])

    def test_the_two_digests_cannot_be_exchanged(self):
        reads = engine_requests(self.requests)
        with self.assertRaisesRegex(ValueError, "frozen request digest"):
            binding_sites.check_requests(reads)
        changed = json.loads(self.requests["AHU-0031", "base"])
        changed["host"]["domains"].pop()
        with self.assertRaisesRegex(ValueError, "projected request digest"):
            engine_requests({**self.requests, ("AHU-0031", "base"): encoded(changed)})


class Locks(unittest.TestCase):
    def test_each_lock_is_measured_in_a_tree_that_has_its_module(self):
        requests = binding_sites.frozen_requests(pinned_equipment())
        controls = {
            "provided_requests": binding_provided.REQUESTS_SHA256,
            "provided_answers": ANSWERS_SHA256,
        }
        with TemporaryDirectory() as tmp:
            tests = Path(tmp) / "tools/lint/tests"
            tests.mkdir(parents=True)
            self.assertEqual(provided_locks(Path(tmp), requests), {})
            # The tree after the pin advance: the controls without the projection.
            (tests / "binding_provided.py").touch()
            self.assertEqual(provided_locks(Path(tmp), requests), controls)
            (tests / "binding_projection.py").touch()
            self.assertEqual(
                provided_locks(Path(tmp), requests),
                {"engine_reads": ENGINE_READS_SHA256, **controls},
            )


if __name__ == "__main__":
    unittest.main()

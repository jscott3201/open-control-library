"""The `provided` controls and the index they need, without running an Engine."""

import json
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.lint.tests import binding_provided, binding_sites
from tools.lint.tests.binding_index import (
    index_pairs,
    ontology_pairs,
    pinned_equipment,
)
from tools.lint.tests.binding_literals import BRICK, OCO, digest
from tools.lint.tests.binding_locks import provided_locks
from tools.lint.tests.binding_private_provided import (
    ANSWERS_SHA256,
    DECISIONS,
    PRIVATE,
    REFUSALS,
    RESULTS_SHA256,
    frozen_provided_answers,
)
from tools.lint.tests.binding_provided import (
    CASES,
    SUBJECTS,
    SUBJECTS_DIR,
    frozen_provided,
    provided_request,
    subject_file,
)
from tools.lint.tests.binding_references import check_references
from tools.lint.tests.binding_synthetic import synthetic
from tools.lint.tests.test_binding_evidence import facts

PREFIX = "urn:open-control-library:bundle:syn_provided."


class ProvidedControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.requests = frozen_provided()
        cls.answers = frozen_provided_answers(cls.requests)

    def test_each_answer_binds_its_request_and_cites_only_its_facts(self):
        self.assertEqual(CASES.keys(), PRIVATE.keys())
        self.assertEqual((len(DECISIONS), len(REFUSALS)), (28, 14))
        counts, eligible = Counter(), []
        for case in DECISIONS:
            with self.subTest(case=case):
                raw, result = self.requests[case], self.answers[case]["result"]
                self.assertEqual(self.answers[case]["request_sha256"], digest(raw))
                check_references(json.loads(raw))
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

    def test_each_refused_request_is_a_decided_one_with_one_defect(self):
        # The Engine decides the request without the defect, so nothing else in it is refused.
        clean = {subject: c for c, (subject, *edits) in CASES.items() if edits == ["-"]}
        single = {tuple(parts): c for c, parts in CASES.items() if len(parts) == 2}
        for case in REFUSALS:
            with self.subTest(case=case):
                subject, *edits = CASES[case]
                self.assertIn(clean[subject], DECISIONS)
                self.assertNotEqual(edits, ["-"])
                if len(edits) > 1:
                    alone = [REFUSALS[single[subject, edit]] for edit in edits]
                    self.assertEqual(alone, ["malformed", "duplicate"])
                    self.assertEqual(REFUSALS[case], "malformed")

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

    def test_a_moved_answer_is_not_the_frozen_one(self):
        eligible, *rows = PRIVATE["continuity"]
        self.assertEqual(eligible, "yes")
        with (
            patch.dict(PRIVATE, {"continuity": ["no", *rows]}),
            self.assertRaisesRegex(ValueError, "provided result digest"),
        ):
            frozen_provided_answers(self.requests)

    def test_the_commissioning_text_is_the_frozen_one(self):
        with TemporaryDirectory() as folder:
            text = Path(folder) / "text.txt"
            text.write_bytes(binding_provided.TEXTS_FILE.read_bytes() + b"more text\n")
            with (
                patch.object(binding_provided, "TEXTS_FILE", text),
                self.assertRaisesRegex(ValueError, "commissioning text digest"),
            ):
                frozen_provided()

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

    def test_the_pinned_ontology_adds_no_named_subclass(self):
        # The first pair that this finds needs a frozen case whose class passes by it.
        pairs = ontology_pairs()
        below = {self.SOFTWARE}
        while new := {c for c, p in pairs if p in below} - below:
            below |= new
        self.assertEqual(len(below), 27)
        kept = [pair for pair in index_pairs(pairs) if below.intersection(pair)]
        self.assertEqual(kept, [])

    def test_the_index_keeps_every_chain_of_a_software_signal(self):
        a, b, c = (OCO + name for name in "ABC")
        pairs = [(a, self.SOFTWARE), (b, a), (c, a), (c, b)]
        self.assertEqual(
            index_pairs({*pairs, (self.SOFTWARE, BRICK + "Point")}), pairs
        )

    def test_the_index_has_no_pair_of_a_derived_signal(self):
        a, b = OCO + "A", OCO + "B"
        pairs = {(self.DERIVED, self.SOFTWARE), (a, self.DERIVED), (b, a)}
        self.assertEqual(index_pairs(pairs), [])

    def test_a_second_chain_does_not_admit_a_derived_signal(self):
        a, b = OCO + "A", OCO + "B"
        pairs = [
            (self.DERIVED, self.SOFTWARE),
            (a, self.DERIVED),
            (a, b),
            (b, self.SOFTWARE),
        ]
        self.assertEqual(index_pairs(set(pairs)), [(b, self.SOFTWARE)])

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


class Requests(unittest.TestCase):
    def test_every_other_request_carries_the_empty_table(self):
        for key, raw in binding_sites.frozen_requests(pinned_equipment()).items():
            self.assertEqual(json.loads(raw)["host"]["provided"], [], key)


class Locks(unittest.TestCase):
    def test_each_lock_is_measured_in_a_tree_that_has_its_module(self):
        controls = {
            "provided_requests": binding_provided.REQUESTS_SHA256,
            "provided_answers": ANSWERS_SHA256,
            "provided_results": RESULTS_SHA256,
            "provided_commissioning": binding_provided.PROVIDED_COMMISSIONING_SHA256,
        }
        with TemporaryDirectory() as tmp:
            tests = Path(tmp) / "tools/lint/tests"
            tests.mkdir(parents=True)
            self.assertEqual(provided_locks(Path(tmp)), {})
            (tests / "binding_provided.py").touch()
            measured = provided_locks(Path(tmp))
            self.assertEqual(measured.pop("provided_answer").keys(), CASES.keys())
            self.assertEqual(measured, controls)


if __name__ == "__main__":
    unittest.main()

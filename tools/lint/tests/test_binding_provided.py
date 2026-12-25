"""The `provided` controls, checked without an Engine, and the projection of an empty table."""

import json
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.lint.tests import binding_provided, binding_sites
from tools.lint.tests.binding_index import pinned_equipment
from tools.lint.tests.binding_literals import OCO, digest, encoded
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
from tools.lint.tests.binding_provided_review import PRIORITY, review
from tools.lint.tests.binding_references import check_references
from tools.lint.tests.binding_synthetic import synthetic
from tools.lint.tests.test_binding_evidence import compare, facts

PREFIX = "urn:open-control-library:bundle:syn_provided."


def check_result(case, raw, answer):
    """Compare each row with its review. The fan proof is a copy of a qualified control."""
    rows = review(raw, subject_file(case).read_bytes())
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

    def test_every_answer_agrees_with_the_review(self):
        self.assertEqual(CASES.keys(), PRIVATE.keys())
        self.assertEqual((len(DECISIONS), len(REFUSALS)), (24, 14))
        for case in REFUSALS:
            with self.subTest(case=case):
                subject = subject_file(case).read_bytes()
                self.assertEqual(review(self.requests[case], subject), REFUSALS[case])
        counts, eligible = Counter(), []
        for case in DECISIONS:
            with self.subTest(case=case):
                raw, result = self.requests[case], self.answers[case]["result"]
                self.assertEqual(self.answers[case]["request_sha256"], digest(raw))
                check_references(json.loads(raw))
                check_result(case, raw, result)
                self.assertLessEqual(
                    {fact for row in result["rows"] for fact in row["facts"]},
                    facts(json.loads(raw)).keys(),
                )
                counts.update(row["decision"] for row in result["rows"])
                if result["eligible"]:
                    eligible.append(case)
        self.assertEqual(
            counts,
            {"provided": 5, "determinate": 1, "incompatible": 9, "insufficient": 10},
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
                            check_result(case, raw, wrong)
            wrong = provided_result(case)
            wrong["eligible"] = not wrong["eligible"]
            with self.assertRaisesRegex(ValueError, "result differs"):
                check_result(case, raw, wrong)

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
                left = review(encoded(request), subject_file(case).read_bytes())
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

    def test_no_named_subclass_of_software_signal_is_in_the_index(self):
        # `review` accepts the class itself alone. A subclass in the index needs a case here
        # and the hierarchy in `review`.
        edges = json.loads(pinned_equipment())["edges"]
        self.assertFalse([e for e in edges if OCO + "SoftwareSignal" in e])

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

"""W-18 without an engine (SCHEMA.md, "Witnesses"): a rule whose `graph.oce` declares the held
no-skip delay, which `tools/sampled_counter.py` writes only for a persistence P > 0, holds the
writer's `guard_persistence_dropped` in its witness folder, as the writer wrote it; W-7 then
requires a witness to name it. That a witness kills it is the engine's half,
`pinned_replay_witnesses.py`."""

import json
import tempfile
import unittest
from pathlib import Path

from tools.lint.tests.test_witnesses import REFUSAL
from tools.lint.tests.witness_tree import BUNDLE, FOLDER, build, build_persistent
from tools.lint.witnesses import DEFERRALS, WitnessError, source_statements, survey
from tools.sampled_counter import NO_SKIP_HELD, PERSISTENCE_DROPPED

MUTANT = f"mutants/{PERSISTENCE_DROPPED}"
GRAPH = f"{BUNDLE}/graph.oce"
REPLAYS = ("replay-dropped_frame.json", "replay-restart.json")
OWES = (
    f"{GRAPH}: declares {NO_SKIP_HELD}, the guard's delay held for a persistence, so"
    f" {FOLDER}/mutants/ owes {PERSISTENCE_DROPPED}, which a witness names and kills; it holds"
    " none (W-18)"
)
NOT_THE_WRITERS = (
    f"{FOLDER}/{MUTANT}.oce: is not {GRAPH} with only {NO_SKIP_HELD} given the delay of"
    " guardNoSkip, the mutant tools/sampled_counter.py writes (W-18)"
)


class PersistenceTree(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.folder = build_persistent(self.root)

    def problems(self) -> list[str]:
        problems = survey(self.root).problems
        for problem in problems:
            self.assertRegex(problem, REFUSAL)
        return problems

    def unname(self) -> None:
        """No witness names the mutant any more."""
        for name in REPLAYS:
            document = json.loads((self.folder / name).read_text())
            document["mutants"] = [
                entry for entry in document["mutants"] if entry["path"] != f"{MUTANT}.cxf.jsonld"
            ]
            (self.folder / name).write_text(json.dumps(document))

    def remove(self) -> None:
        """The mutant gone from the folder and from every witness's list."""
        self.unname()
        for suffix in (".oce", ".cxf.jsonld"):
            (self.folder / f"{MUTANT}{suffix}").unlink()

    def mutant(self) -> Path:
        return self.folder / f"{MUTANT}.oce"

    def graph(self) -> Path:
        return self.root / GRAPH

    def defer(self) -> None:
        deferral = {"id": "PMP-0004", "issue": 266}
        document = {"schema": "ocl/witness-deferrals/v1", "deferrals": [deferral]}
        (self.root / DEFERRALS).write_text(json.dumps(document))


class Obligation(PersistenceTree):
    def test_writers_mutant_named_by_a_replay_meets_the_rule(self):
        self.assertEqual(self.problems(), [])

    def test_rule_with_the_held_delay_and_no_mutant_is_refused(self):
        self.remove()
        self.assertEqual(self.problems(), [OWES])

    def test_mutant_no_witness_names_is_refused(self):
        self.unname()
        self.assertEqual(
            self.problems(), [f"{FOLDER}/{MUTANT}.cxf.jsonld: listed by no witness (W-7)"]
        )

    def test_another_mutation_under_the_name_is_refused(self):
        # The guard removed from yWindowValid, which a slower clock kills, cannot stand in for
        # the persistence term dropped.
        text = self.graph().read_text().replace(
            "guardNoSkipHeld.y -> guardValid.u2\n", "guardOn.y -> guardValid.u2\n"
        )
        self.mutant().write_text(text)
        self.assertEqual(self.problems(), [NOT_THE_WRITERS])

    def test_held_delay_at_any_other_value_or_a_second_change_is_refused(self):
        written = self.mutant().read_text()
        held = f"block {NO_SKIP_HELD} = CDL.Logical.TrueDelay(delayTime = 3600.0)\n"
        self.assertIn(held, written)
        for text in (
            written.replace(held, held.replace("3600.0", "4440.0")),
            written.replace(held, held.replace("3600.0", "0.0")),
            written.replace("(p = 1000000.500001)", "(p = 1000000.5)"),
            written.replace("guardNoSkip.y -> cntHighGuarded.u2\n", ""),
            written + "block extra = CDL.Logical.Not\n",
        ):
            with self.subTest(text=text[-60:]):
                self.mutant().write_text(text)
                self.assertEqual(self.problems(), [NOT_THE_WRITERS])

    def test_boundary_records_and_the_printers_layout_are_not_a_change(self):
        record = '@record("OCE-Point","1","application/json","{\\"name\\":\\"yFault\\"}")'
        graph = self.graph().read_text()
        recorded = graph.replace("out yFault : Boolean\n", f"out yFault : Boolean {record}\n")
        self.assertNotEqual(recorded, graph)
        self.graph().write_text(recorded)
        held = f"block {NO_SKIP_HELD} = CDL.Logical.TrueDelay(delayTime = 3600.0)\n"
        spread = f"block {NO_SKIP_HELD} = CDL.Logical.TrueDelay(\n  delayTime = 3600.0\n)\n"
        self.mutant().write_text(self.mutant().read_text().replace(held, spread))
        self.assertEqual(self.problems(), [])

    def test_graph_declaring_the_held_delay_twice_or_without_its_pair_is_refused(self):
        graph = self.graph().read_text()
        held = f"block {NO_SKIP_HELD} = CDL.Logical.TrueDelay(delayTime = 4500.0)\n"
        no_skip = "block guardNoSkip = CDL.Logical.TrueDelay(delayTime = 3600.0)\n"
        for text, counts in (
            (graph.replace(held, held + held), "2 times and guardNoSkip 1 times"),
            (graph.replace(no_skip, ""), "1 times and guardNoSkip 0 times"),
        ):
            with self.subTest(counts=counts):
                self.graph().write_text(text)
                self.assertEqual(
                    self.problems(),
                    [
                        f"{GRAPH}: declares {NO_SKIP_HELD} {counts}, not once each as"
                        " tools/sampled_counter.py writes them (W-18)"
                    ],
                )

    def test_unreadable_graph_or_mutant_is_refused(self):
        self.graph().write_bytes(b"\xff\n")
        self.assertEqual(self.problems(), [f"{GRAPH}: not UTF-8 (W-18)"])
        self.graph().unlink()
        self.assertEqual(self.problems(), [f"{GRAPH}: not a regular file (W-18)"])

    def test_rule_without_the_held_delay_owes_no_persistence_mutant(self):
        # The clock tree is written with P = 0: no held delay, and no persistence mutant.
        with tempfile.TemporaryDirectory() as other:
            build(Path(other))
            self.assertNotIn(NO_SKIP_HELD, (Path(other) / GRAPH).read_text())
            self.assertEqual(survey(Path(other)).problems, [])

    def test_a_deferral_covers_the_rule_until_its_witnesses_meet_it(self):
        self.remove()
        self.defer()
        self.assertEqual(self.problems(), [])
        # Its witnesses meet W-10 and W-18 once the mutant is back: the deferral is stale.
        build_persistent(Path(self.root / "fresh"))
        source = Path(self.root / "fresh" / FOLDER)
        for path in (*REPLAYS, f"{MUTANT}.oce", f"{MUTANT}.cxf.jsonld"):
            (self.folder / path).write_bytes((source / path).read_bytes())
        self.assertEqual(
            self.problems(),
            [
                f"{DEFERRALS}: PMP-0004 is deferred, but its witnesses meet W-10 and W-18;"
                " remove the entry (W-10)"
            ],
        )


class Statements(unittest.TestCase):
    """The lines W-18 compares: the source without its boundary records, one statement a line."""

    def test_a_spread_block_reads_as_one_line_and_records_are_dropped(self):
        text = (
            "sequence s\n"
            'in u : Boolean @record("OCE-Point","1","application/json","{}")\n'
            "block d = CDL.Logical.TrueDelay(\n"
            "  delayTime = 3600.0,\n"
            "  delayOnInit = true\n"
            ")\n"
            "\n"
            "u -> d.u\n"
        )
        self.assertEqual(
            source_statements(text.encode(), "s.oce"),
            [
                "sequence s",
                "in u : Boolean",
                "block d = CDL.Logical.TrueDelay(delayTime = 3600.0, delayOnInit = true)",
                "u -> d.u",
            ],
        )

    def test_an_unclosed_block_ends_with_the_text(self):
        self.assertEqual(
            source_statements(b"block d = C(\n  k = 1", "s.oce"), ["block d = C(k = 1)"]
        )
        with self.assertRaises(WitnessError):
            source_statements(b"\xc3", "s.oce")


if __name__ == "__main__":
    unittest.main()

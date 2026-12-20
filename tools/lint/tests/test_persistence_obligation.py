"""W-18 without an engine (SCHEMA.md, "Witnesses"): a rule whose `graph.oce` declares the held
no-skip delay, which `tools/sampled_counter.py` writes only for a persistence P > 0, holds the
writer's `guard_persistence_dropped` in its witness folder, as the writer wrote it; W-7 then
requires a witness to name it. The lint reads both texts as lines in the printer's forms and
fails closed. That a witness kills the mutant is the engine's half,
`pinned_replay_witnesses.py`."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.lint.tests.test_witnesses import REFUSAL
from tools.lint.tests.witness_tree import BUNDLE, FOLDER, build, build_persistent
from tools.lint.witnesses import (
    DEFERRALS,
    Statement,
    WitnessError,
    persistence_obligation,
    source_statements,
    survey,
)
from tools.sampled_counter import NO_SKIP_HELD, PERSISTENCE_DROPPED

MUTANT = f"mutants/{PERSISTENCE_DROPPED}"
GRAPH = f"{BUNDLE}/graph.oce"
REPLAYS = ("replay-dropped_frame.json", "replay-restart.json")
OWES = (
    f"{GRAPH}: declares {NO_SKIP_HELD}, the guard's delay held for a persistence, so"
    f" {FOLDER}/mutants/ owes {PERSISTENCE_DROPPED}, which a witness names and kills"
)
HELD = f"block {NO_SKIP_HELD} = CDL.Logical.TrueDelay(delayTime = 4500.0)\n"
HELD_IN_MUTANT = HELD.replace("4500.0", "3600.0")
NO_SKIP = "block guardNoSkip = CDL.Logical.TrueDelay(delayTime = 3600.0)\n"
# A block of three assignments, which the printer spreads over lines, under an `@if` guard whose
# string escapes a quote and a backslash: the closing line is `)` and the guard, a form the
# reader must take as the end of the block.
CONDITIONAL = (
    "block guardSpread = CDL.Reals.Hysteresis(\n"
    "  uLow = 1.0,\n"
    "  uHigh = 2.0,\n"
    "  pre_y_start = true\n"
    ') @if "spread \\"on\\" \\\\ off"\n'
)
# The graph's line of the held delay.
HELD_LINE = 88


def not_the_writers(line: int) -> str:
    return (
        f"{FOLDER}/{MUTANT}.oce: is not {GRAPH} with only the {NO_SKIP_HELD} statement given"
        " the parameters of guardNoSkip, every other line the graph's in its order, comments and"
        " blank lines included, the mutant tools/sampled_counter.py writes; it first differs at"
        f" its line {line} (W-18)"
    )


def declares(held: int, no_skip: int) -> str:
    return (
        f"{GRAPH}: names {NO_SKIP_HELD}, and declares it {held} times and guardNoSkip {no_skip}"
        " times, not once each as tools/sampled_counter.py writes them (W-18)"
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

    def edit(self, path: Path, old: str, new: str) -> None:
        text = path.read_text()
        self.assertEqual(text.count(old), 1, old)
        path.write_text(text.replace(old, new))

    def defer(self, *rules: str) -> None:
        deferral = {"id": "PMP-0004", "issue": 266, "rules": list(rules)}
        document = {"schema": "ocl/witness-deferrals/v1", "deferrals": [deferral]}
        (self.root / DEFERRALS).write_text(json.dumps(document))


class Obligation(PersistenceTree):
    def test_writers_mutant_named_by_a_replay_meets_the_rule(self):
        self.assertEqual(self.problems(), [])

    def test_rule_with_the_held_delay_and_no_mutant_is_refused(self):
        self.remove()
        self.assertEqual(self.problems(), [f"{OWES}; it holds none (W-18)"])

    def test_rule_with_the_held_delay_and_no_witness_folder_owes_both_rules(self):
        shutil.rmtree(self.root / "evidence")
        self.assertEqual(
            self.problems(),
            [
                f"{BUNDLE}/card.md: declares yWindowValid, so {FOLDER}/ owes clock witnesses; it"
                " has none (W-10)",
                f"{OWES}; the rule has no witness folder (W-18)",
            ],
        )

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
        self.assertEqual(self.problems(), [not_the_writers(HELD_LINE)])

    def test_held_delay_at_any_other_value_or_a_second_change_is_refused(self):
        written = self.mutant().read_text()
        self.assertIn(HELD_IN_MUTANT, written)
        for text, line in (
            (written.replace(HELD_IN_MUTANT, HELD_IN_MUTANT.replace("3600.0", "4440.0")), 88),
            (written.replace(HELD_IN_MUTANT, HELD_IN_MUTANT.replace("3600.0", "0.0")), 88),
            (written.replace(HELD_IN_MUTANT, HELD_IN_MUTANT.replace("Held", "Kept")), 88),
            (written.replace("(p = 1000000.500001)", "(p = 1000000.5)"), 78),
            (written.replace("guardNoSkip.y -> cntHighGuarded.u2\n", ""), 159),
            (written + "block extra = CDL.Logical.Not\n", 176),
            (written.removesuffix("\n"), 176),
        ):
            with self.subTest(text=text[-60:], line=line):
                self.mutant().write_text(text)
                self.assertEqual(self.problems(), [not_the_writers(line)])

    def test_statement_order_is_part_of_the_text(self):
        # The same statements in another order are another text: a swap of two connections, of
        # two blocks, and the held delay moved up one line.
        written = self.mutant().read_text()
        first, second = "guardTime.y -> guardRatio.u1\n", "guardPeriod.y -> guardRatio.u2\n"
        time = "block guardTime = CDL.Reals.Sources.CivilTime\n"
        period = "block guardPeriod = CDL.Reals.Sources.Constant(k = 60.0)\n"
        valid = "block guardValid = CDL.Logical.And\n"
        for text, line in (
            (written.replace(first + second, second + first), 161),
            (written.replace(time + period, period + time), 75),
            (written.replace(valid + HELD_IN_MUTANT, HELD_IN_MUTANT + valid), 87),
        ):
            with self.subTest(line=line):
                self.assertNotEqual(text, written)
                self.mutant().write_text(text)
                self.assertEqual(self.problems(), [not_the_writers(line)])

    def test_comments_and_blank_lines_are_part_of_the_text(self):
        # The mutant is the graph's text apart from the held statement, comments and blank lines
        # included: one in the graph alone, or in the mutant alone, refuses the mutant; the same
        # in both is accepted.
        graph, written = self.graph().read_text(), self.mutant().read_text()
        comment = "# The held delay: W + P.\n"
        for where, old in (("graph", HELD), ("mutant", HELD_IN_MUTANT)):
            for added in (comment, "\n"):
                with self.subTest(where=where, added=added):
                    path = self.graph() if where == "graph" else self.mutant()
                    self.edit(path, old, added + old)
                    self.assertEqual(self.problems(), [not_the_writers(HELD_LINE)])
                    self.graph().write_text(graph)
                    self.mutant().write_text(written)
        for path in (self.graph(), self.mutant()):
            self.edit(path, NO_SKIP, comment + "\n" + NO_SKIP)
        self.edit(self.graph(), HELD, comment + HELD)
        self.edit(self.mutant(), HELD_IN_MUTANT, comment + HELD_IN_MUTANT)
        self.assertEqual(self.problems(), [])
        # Another comment's words differ: the mutant is refused at that line.
        self.edit(self.mutant(), comment + HELD_IN_MUTANT, "# W.\n" + HELD_IN_MUTANT)
        self.assertEqual(self.problems(), [not_the_writers(HELD_LINE + 2)])

    def test_boundary_records_and_the_held_statements_layout_are_not_a_change(self):
        record = '@record("OCE-Point","1","application/json","{\\"name\\":\\"yFault\\"}")'
        self.edit(self.graph(), "out yFault : Boolean\n", f"out yFault : Boolean {record}\n")
        spread = f"block {NO_SKIP_HELD} = CDL.Logical.TrueDelay(\n  delayTime = 3600.0\n)\n"
        self.edit(self.mutant(), HELD_IN_MUTANT, spread)
        self.assertEqual(self.problems(), [])

    def test_another_statements_layout_is_a_change(self):
        # Only the held statement is compared on one line; any other is compared as written.
        period = "block guardPeriod = CDL.Reals.Sources.Constant(k = 60.0)\n"
        spread = "block guardPeriod = CDL.Reals.Sources.Constant(\n  k = 60.0\n)\n"
        self.edit(self.mutant(), period, spread)
        self.assertEqual(self.problems(), [not_the_writers(76)])

    def test_graph_declaring_the_held_delay_twice_or_without_its_pair_is_refused(self):
        graph = self.graph().read_text()
        for text, counts in (
            (graph.replace(HELD, HELD + HELD), (2, 1)),
            (graph.replace(NO_SKIP, ""), (1, 0)),
            (graph.replace(NO_SKIP, NO_SKIP + NO_SKIP), (1, 2)),
        ):
            with self.subTest(counts=counts):
                self.graph().write_text(text)
                self.assertEqual(self.problems(), [declares(*counts)])

    def test_graph_that_names_the_held_delay_without_declaring_it_is_refused(self):
        # The obligation follows the name anywhere in the text: a declaration the reader does
        # not find is a refusal, never a rule that owes nothing.
        graph = self.graph().read_text()
        for text in (
            graph.replace(HELD, HELD.replace(NO_SKIP_HELD, f"{NO_SKIP_HELD}2")),
            graph.replace(HELD, HELD.replace(" = CDL", "= CDL")),
            graph.replace(HELD, f"# {HELD}"),
        ):
            with self.subTest(text=text[text.index("guardValid = ") :][:80]):
                self.graph().write_text(text)
                self.assertEqual(self.problems(), [declares(0, 1)])

    def test_name_in_a_comment_of_a_graph_without_the_held_delay_is_refused(self):
        with tempfile.TemporaryDirectory() as other:
            build(Path(other))
            graph = Path(other) / GRAPH
            graph.write_text(f"# {NO_SKIP_HELD} is not declared here.\n" + graph.read_text())
            self.assertEqual(survey(Path(other)).problems, [declares(0, 1)])

    def test_conditional_spread_block_before_the_held_delay_still_owes_the_mutant(self):
        # The reviewer's input: a spread block whose closing line carries its `@if` guard, before
        # the held delay, with the persistence mutant gone. The reader closes the block there and
        # finds the held delay after it.
        self.edit(self.graph(), HELD, CONDITIONAL + HELD)
        self.remove()
        self.assertEqual(self.problems(), [f"{OWES}; it holds none (W-18)"])

    def test_conditional_spread_block_in_both_is_read_past(self):
        # In the graph alone, the block is a line the mutant lacks.
        self.edit(self.graph(), HELD, CONDITIONAL + HELD)
        self.assertEqual(self.problems(), [not_the_writers(HELD_LINE)])
        (folder,) = survey(self.root).folders
        # In both, W-18 reads past it to the held delay and finds the writer's mutant.
        self.edit(self.mutant(), HELD_IN_MUTANT, CONDITIONAL + HELD_IN_MUTANT)
        self.assertEqual(persistence_obligation(self.root, folder.bundle, folder), [])
        # Laid out on one line in the mutant alone, it is another text.
        one_line = CONDITIONAL.replace("(\n  ", "(").replace(",\n  ", ", ").replace("\n)", ")")
        self.edit(self.mutant(), CONDITIONAL, one_line)
        problems = persistence_obligation(self.root, folder.bundle, folder)
        self.assertEqual(problems, [not_the_writers(HELD_LINE)])
        # The survey refuses the mutant's guard first: G-12 forbids a conditional component.
        self.assertEqual(
            self.problems(),
            [
                f"{FOLDER}/{MUTANT}.oce: line {HELD_LINE} carries an @if guard, a conditional"
                " component (G-12)"
            ],
        )

    def test_line_the_reader_cannot_classify_near_the_held_delay_is_refused(self):
        graph = self.graph().read_text()
        unclassified = f"{GRAPH}: line {HELD_LINE} is not a blank line, a comment, a statement or"
        unclassified += " a connection the reader can classify: "
        unclosed = (
            f"{GRAPH}: line {HELD_LINE + 3} ends the block line {HELD_LINE} opens, and is not `)`"
            " alone or `)` and the block's `@if` guard, the printer's closing lines: "
        )
        spread = "block guardSpread = CDL.Reals.Hysteresis(\n  uLow = 1.0,\n  uHigh = 2.0\n"
        last = "guardValid.y -> yWindowValid\n"
        for old, new, problem in (
            (HELD, "  " + HELD, unclassified + repr("  " + HELD.strip()) + " (W-18)"),
            (HELD, "\t" + HELD, unclassified + repr("\t" + HELD.strip()) + " (W-18)"),
            (HELD, ")\n" + HELD, unclassified + "')' (W-18)"),
            (HELD, "guardNoSkipHeld\n" + HELD, unclassified + "'guardNoSkipHeld' (W-18)"),
            (HELD, spread + HELD, unclosed + repr(HELD.strip()) + " (W-18)"),
            (HELD, spread + ')  @if "x"\n' + HELD, unclosed + "')  @if \"x\"' (W-18)"),
            (HELD, spread + ') @if "x\n' + HELD, unclosed + "') @if \"x' (W-18)"),
            (HELD, spread + ") junk\n" + HELD, unclosed + "') junk' (W-18)"),
            (last, last + spread, f"{GRAPH}: the block line 176 opens has no closing line (W-18)"),
        ):
            with self.subTest(new=new[:40]):
                self.graph().write_text(graph.replace(old, new))
                self.assertEqual(self.problems(), [problem])
        # A line the reader cannot classify in the mutant is the mutant's refusal; a deferral of
        # W-18 excuses neither.
        self.graph().write_text(graph)
        self.edit(self.mutant(), HELD_IN_MUTANT, "  " + HELD_IN_MUTANT)
        self.defer("W-18")
        self.assertEqual(
            self.problems(),
            [
                f"{FOLDER}/{MUTANT}.oce: line {HELD_LINE} is not a blank line, a comment, a"
                " statement or a connection the reader can classify:"
                f" {('  ' + HELD_IN_MUTANT.strip())!r} (W-18)"
            ],
        )

    def test_unreadable_graph_or_mutant_is_refused(self):
        self.mutant().write_bytes(b"\xff\n")
        self.assertEqual(self.problems(), [f"{FOLDER}/{MUTANT}.oce: not UTF-8 (W-18)"])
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


class Deferral(PersistenceTree):
    """A deferral entry names the rules it defers; it excuses only those, and each must still be
    owed."""

    def restore(self) -> None:
        build_persistent(Path(self.root / "fresh"))
        source = Path(self.root / "fresh" / FOLDER)
        for path in (*REPLAYS, f"{MUTANT}.oce", f"{MUTANT}.cxf.jsonld"):
            (self.folder / path).write_bytes((source / path).read_bytes())

    def stale(self, rule: str) -> str:
        return (
            f"{DEFERRALS}: PMP-0004 is deferred for {rule}, but its witnesses meet {rule}; remove"
            f" {rule} from the entry ({rule})"
        )

    def test_w18_deferral_covers_a_missing_mutant_until_it_is_back(self):
        self.remove()
        self.defer("W-18")
        self.assertEqual(self.problems(), [])
        self.restore()
        self.assertEqual(self.problems(), [self.stale("W-18")])

    def test_w10_deferral_does_not_excuse_a_missing_persistence_mutant(self):
        self.remove()
        self.defer("W-10")
        # The witnesses meet W-10, so its deferral is stale, and W-18 is still owed.
        self.assertEqual(self.problems(), [self.stale("W-10"), f"{OWES}; it holds none (W-18)"])
        self.defer("W-10", "W-18")
        self.assertEqual(self.problems(), [self.stale("W-10")])

    def test_rule_with_no_witness_folder_is_deferred_rule_by_rule(self):
        shutil.rmtree(self.root / "evidence")
        (self.root / "evidence").mkdir()
        owes_w10 = (
            f"{BUNDLE}/card.md: declares yWindowValid, so {FOLDER}/ owes clock witnesses; it has"
            " none (W-10)"
        )
        owes_w18 = f"{OWES}; the rule has no witness folder (W-18)"
        for rules, problems in (
            (("W-10",), [owes_w18]),
            (("W-18",), [owes_w10]),
            (("W-10", "W-18"), []),
        ):
            with self.subTest(rules=rules):
                self.defer(*rules)
                self.assertEqual(self.problems(), problems)


class Statements(unittest.TestCase):
    """The statements W-18 compares: each line classified, a spread block one statement."""

    def test_statements_keep_their_lines_and_records_are_dropped(self):
        text = (
            "sequence s\n"
            'in u : Boolean @record("OCE-Point","1","application/json","{}")\n'
            "# A comment.\n"
            "block d = CDL.Logical.TrueDelay(\n"
            "  delayTime = 3600.0,\n"
            "\n"
            "  # Its comment.\n"
            "  delayOnInit = true\n"
            ")\n"
            'block e = CDL.Logical.Not @if "g"\n'
            "\n"
            "u -> d.u\n"
        )
        self.assertEqual(
            source_statements(text.encode(), "s.oce"),
            [
                Statement(1, ("sequence s",)),
                Statement(2, ("in u : Boolean",)),
                Statement(3, ("# A comment.",)),
                Statement(
                    4,
                    (
                        "block d = CDL.Logical.TrueDelay(",
                        "  delayTime = 3600.0,",
                        "",
                        "  # Its comment.",
                        "  delayOnInit = true",
                        ")",
                    ),
                ),
                Statement(10, ('block e = CDL.Logical.Not @if "g"',)),
                Statement(11, ("",)),
                Statement(12, ("u -> d.u",)),
                Statement(13, ("",)),
            ],
        )

    def test_a_spread_block_reads_on_one_line_as_the_printer_writes_a_short_one(self):
        (statement,) = source_statements(
            b'block d = C(\n  a = 1,\n  b = [\n    1,\n    2\n  ]\n) @if "g"', "s.oce"
        )
        self.assertEqual(statement.flat(), 'block d = C(a = 1, b = [, 1, 2, ]) @if "g"')
        (one,) = source_statements(b"block d = C(a = 1)", "s.oce")
        self.assertEqual(one.flat(), "block d = C(a = 1)")

    def test_every_statement_word_of_the_text_form_is_classified(self):
        lines = (
            "sequence s @rootPrefix p",
            "derived_from none",
            'origin_root "r"',
            "param k : Real = 1.0",
            "in u : Boolean",
            "out y : Boolean",
            "block d = C",
            "port d.u @min 0.0",
            "d.y -> y",
            "a.y[1] -> b.u",
        )
        found = source_statements("\n".join(lines).encode(), "s.oce")
        self.assertEqual([statement.lines[0] for statement in found], list(lines))

    def test_unclosed_block_and_text_that_is_not_utf8_are_refused(self):
        unclosed = "s.oce: the block line 1 opens has no closing line (W-18)"
        for data, message in (
            (b"block d = C(\n  k = 1", unclosed),
            (b"block d = C(\n  k = 1\n", unclosed),
            (b"\xc3", "s.oce: not UTF-8 (W-18)"),
        ):
            with self.subTest(data=data):
                with self.assertRaises(WitnessError) as caught:
                    source_statements(data, "s.oce")
                self.assertEqual(str(caught.exception), message)


if __name__ == "__main__":
    unittest.main()

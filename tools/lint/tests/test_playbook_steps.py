"""A reference to a step of a playbook fails when the step has gone, moved or changed its title."""

import contextlib
import io
import json
import re
import runpy
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.lint import playbook_steps, registry

VALVES = """# Playbook: Valves

## Step 1 — Verify the fault

1. Trend both valves for a day.
2. **Leaking valve (AHU-0014/0015):** command it shut and watch the coil.
3. Check the sensor against
   a [reference instrument](other.md) first.

## Too much water

1. This list belongs to no step.

## Step 2 — Select the branch

1. This item stands above the branches.

### A. Valve stuck open — AHU-0014, AHU-0015

1. **Actuator:**
   1. Check the linkage of the actuator.
   2. Check the signal at the terminal.
2. Check the linkage of the damper.

## Step 3 — Remote fix (temporary)

### Heating

1. Release the heating override first.

### Cooling

2. Release the cooling override first.
"""
PUMPS = "# Playbook: Pumps\n\n## Step 1 — Verify the fault\n\n1. Read the run proof first.\n"
CARD = "faults/ahu/AHU-0001/card.md"
VECTOR_WORDS = dict(playbook_steps.VECTOR_WORDS)


class PlaybookStepTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        words = mock.patch.dict(playbook_steps.VECTOR_WORDS, clear=True)  # of files that are not here
        words.start()
        self.addCleanup(words.stop)
        self.write("playbooks/stuck-valve.md", VALVES)
        self.write("playbooks/pump-faults.md", PUMPS)

    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def check(self, text):
        self.write(CARD, text)
        return playbook_steps.check(self.repo)

    def accept(self, text, steps=1, items=0, other_documents=0):
        result = self.check(text)
        self.assertEqual(result.failures, [])
        self.assertEqual(
            (result.cards.steps, result.cards.items, result.cards.other_documents),
            (steps, items, other_documents),
        )
        self.assertEqual(result.cards.files, bool(steps))

    def refuse(self, text, *messages):
        self.assertEqual(
            self.check(text).failures, [f"{CARD}:{message} (C-16)" for message in messages]
        )

    def edit(self, old, new):
        self.assertIn(old, VALVES)
        self.write("playbooks/stuck-valve.md", VALVES.replace(old, new))

    def test_the_forms_of_a_reference(self):
        for text, items in (
            ('See `stuck-valve`, Step 1 "Verify the fault".', 0),
            ('Step 1 "Verify the fault" of the [stuck-valve](../../../playbooks/stuck-valve.md).', 0),
            ('Step 1 "Verify the\nfault", item 1 "Trend both\n  valves", of `stuck-valve`.', 1),
            ('In playbooks/stuck-valve.md, Step 2A "Valve stuck open", item 2 "Check the linkage of the damper".', 1),
            ('The stuck-valve playbook, Step 2A "Valve stuck open", item 1.2 "Check the signal".', 1),
            ('`stuck-valve` Step 1 "Verify the fault", item 2 "Leaking valve" and item 1 "Trend both valves"', 2),
            ('`stuck-valve` Step 1 "Verify the fault", item 3 "Check the sensor against a reference"', 1),
            ('`stuck-valve` Step 3 "Remote fix (temporary)", item 2 "Release the cooling override"', 1),
            ('---\npreconditions: "The stuck-valve playbook (Step 1 \\"Verify the fault\\")."\n---\n', 0),
        ):
            with self.subTest(text=text):
                self.accept(text, items=items)

    def test_a_missing_step_is_refused_with_card_line_and_step(self):
        self.refuse(
            'First line.\n\nSee\n`stuck-valve`, Step 5 "Verify pressure".\n',
            '4: Step 5 "Verify pressure" of stuck-valve: the playbook has no such step',
        )

    def test_a_title_that_differs_is_refused(self):
        self.refuse(
            '`stuck-valve`, Step 2A "Valve stuck shut".',
            '1: Step 2A "Valve stuck shut" of stuck-valve:'
            ' its title is "Valve stuck open", not "Valve stuck shut"',
        )

    def test_a_renamed_step_is_refused(self):
        text = '`stuck-valve`, Step 1 "Verify the fault", item 1 "Trend both valves".'
        self.accept(text, items=1)
        self.edit("Verify the fault", "Verify the finding")
        self.refuse(
            text,
            '1: Step 1 "Verify the fault" of stuck-valve:'
            ' its title is "Verify the finding", not "Verify the fault"',
        )

    def test_a_moved_step_is_refused_with_its_new_number(self):
        self.edit("## Step 1 — Verify the fault", "## Step 4 — Verify the fault")
        self.refuse(
            '`stuck-valve`, Step 1 "Verify the fault".',
            '1: Step 1 "Verify the fault" of stuck-valve: the playbook has no such step;'
            ' "Verify the fault" is Step 4 now',
        )

    def test_rule_ids_at_the_end_of_a_title_are_not_part_of_it(self):
        text = '`stuck-valve`, Step 2A "Valve stuck open", item 1 "Actuator".'
        self.accept(text, items=1)
        self.edit(" — AHU-0014, AHU-0015", " (AHU-0014, AHU-0015, AHU-0020)")
        self.accept(text, items=1)

    def test_an_item_that_moved_changed_or_went_is_refused(self):
        step = '1: Step 1 "Verify the fault", item'
        for quoted, message in (
            ('item 2 "Trend both valves"', '2 of stuck-valve: "Trend both valves" is item 1 now'),
            (
                'item 1 "Plot both valves"',
                '1 of stuck-valve: no item begins with "Plot both valves";'
                ' item 1 is "Trend both valves for a day. …"',
            ),
            (
                'item 9 "Plot both valves"',
                '9 of stuck-valve: no item begins with "Plot both valves"; item 9 is missing',
            ),
            # The word goes on, and a list under another heading is not part of the step.
            (
                'item 1 "Trend both valve"',
                '1 of stuck-valve: no item begins with "Trend both valve";'
                ' item 1 is "Trend both valves for a day. …"',
            ),
            (
                'item 1 "This list belongs"',
                '1 of stuck-valve: no item begins with "This list belongs";'
                ' item 1 is "Trend both valves for a day. …"',
            ),
        ):
            with self.subTest(quoted=quoted):
                self.refuse(f'`stuck-valve`, Step 1 "Verify the fault", {quoted}.', f"{step} {message}")

    def test_the_words_of_an_item_must_tell_it_from_the_others(self):
        self.refuse(
            '`stuck-valve`, Step 1 "Verify the fault", item 1 "Trend both".',
            '1: Step 1 "Verify the fault", item 1 of stuck-valve: quotes only "Trend both":'
            " quote three words or more, or all of the words in bold",
        )
        self.refuse(
            '`stuck-valve`, Step 2A "Valve stuck open", item 2 "Check the linkage of the".',
            '1: Step 2A "Valve stuck open", item 2 of stuck-valve:'
            ' "Check the linkage of the" begins more than one item: quote more words',
        )

    def test_the_playbook_is_named_after_the_reference_or_last_before_it(self):
        step = 'Step 1 "Verify the fault"'
        run_proof = f'{step}, item 1 "Read the run proof"'
        self.accept(f"`stuck-valve` and `pump-faults`, {run_proof}.", items=1)
        self.accept(f"`stuck-valve` and {run_proof}, of the `pump-faults` playbook.", items=1)
        # Another paragraph or list entry does not name it.
        for text, line in ((f"`stuck-valve`.\n\n{step}.", 3), (f"- `stuck-valve`\n- {step}.", 2)):
            with self.subTest(text=text):
                self.refuse(text, f"{line}: {step}: the paragraph does not name its playbook")
        self.refuse(
            f"`stuck-valve`, [gone](../../../playbooks/gone.md) {step}.",
            f"1: {step}: there is no playbook gone",
        )
        # A bracket that is never closed does not hide the name after it.
        self.accept(f"In [0, 5) h, [stuck-valve](../../../playbooks/stuck-valve.md) {step}.")

    def test_a_playbook_named_after_the_reference_with_of_in_or_from_wins(self):
        step = 'Step 1 "Verify the fault", item 1 "Read the run proof"'
        for word in ("of", "in", "from"):
            with self.subTest(word=word):
                self.accept(f"`stuck-valve` is one. Do {step} {word} the pump-faults playbook.", items=1)

    def test_a_reference_that_two_playbooks_could_claim_is_refused(self):
        step = 'Step 1 "Verify the fault"'
        for text in (
            f"`stuck-valve` is one. Do {step}, as the pump-faults playbook says.",
            f"`stuck-valve` is one. Do {step} (`pump-faults`).",
        ):
            with self.subTest(text=text):
                self.refuse(
                    text,
                    f"1: {step}: it may belong to stuck-valve or pump-faults:"
                    ' name its playbook right after it, with "of"',
                )
        # The next sentence, the same playbook again, and the playbook of the next reference.
        self.accept(f"`stuck-valve`, {step}. The `pump-faults` playbook is another.")
        self.accept(f"`stuck-valve`, {step}, as the stuck-valve playbook says.")
        self.accept(f"`stuck-valve`, {step}, and `pump-faults`, {step}.", steps=2)
        self.accept(f"`stuck-valve`, {step}, and the pump-faults playbook ({step}).", steps=2)

    def test_a_number_at_the_start_of_a_line_is_no_list_entry(self):
        for number in ("2. After that", "2) after that", "2.1. After that"):
            with self.subTest(number=number):
                failures = self.check(f"`stuck-valve` has more, and then Step\n{number}, stop.").failures
                self.assertEqual(len(failures), 1)
                self.assertIn(f'{CARD}:1: "Step 2" is no reference', failures[0])
        # A blank line or a bullet does begin something else.
        self.accept("Take the last step\n\n2. Then stop.", steps=0)
        self.accept("- Take the last step\n- 3 K is too much.", steps=0)

    def test_only_a_key_of_the_front_matter_begins_a_block(self):
        self.write("playbooks/remote.md", "## Step 2 — Remote fix: separate tuning\n")
        reference = 'Step 2 "Remote\nfix: separate tuning"'
        self.accept(f"`remote`, {reference}.")
        self.accept(f"---\nid: X\n---\n`remote`, {reference}.")
        step = 'Step 1 "Verify the fault"'
        self.refuse(
            f"---\nsource: the stuck-valve playbook\npreconditions: {step}\n---\n",
            f"3: {step}: the paragraph does not name its playbook",
        )

    def test_a_pointer_in_words_after_a_reference_is_refused(self):
        reference = '`stuck-valve`, Step 1 "Verify the fault"'
        for pointer in (
            "its second entry",
            "entry 3",
            "entries 2 and 3",
            "entry two",
            "item two",
            "the first two entries",
            "the last 2 items",
            "its next step",
        ):
            with self.subTest(pointer=pointer):
                failures = self.check(f"{reference}, and {pointer}.").failures
                self.assertEqual(len(failures), 1)
                self.assertIn("is no reference that can be checked", failures[0])
        # Without a reference before it, and in the words that a reference quotes, it is none.
        self.accept(f"The first step comes later.\n\nSee entry 3. Then {reference}.")
        self.write("playbooks/order.md", "## Step 1 — Repeat the first step\n")
        self.accept(f'{reference}, and `order`, Step 1 "Repeat the first step".', steps=2)

    # Each of the tests below has inputs that a pattern was changed for, and near ones that keep
    # the result they had.

    def assert_form(self, text, form, line=1):
        self.refuse(
            text,
            f'{line}: "{form}" is no reference that can be checked: write Step <number> "<title>",'
            ' item <number> "<its first words>"',
        )

    def test_a_step_of_another_document_stands_in_the_same_sentence(self):
        self.assert_form("It comes from §2.6.3.\n\nStep 2 of the sequence.", "Step 2", 3)
        self.assert_form("The text is the original\n\nStep 2 of the sequence.", "Step 2", 3)
        self.assert_form("It comes from §2.6.3. Step 2 of the sequence.", "Step 2")
        # Near: a line break is no blank line, and a full stop may follow the number of the step.
        self.accept("See §2.6.3\nstep 3.", steps=0, other_documents=1)
        self.accept("See the original\nStep 2.1.2. Then stop.", steps=0, other_documents=1)

    def test_a_form_ends_with_its_paragraph(self):
        for text in ("## The playbook\n\nEach step is short.", "Take each step\n\ntwo by two."):
            with self.subTest(text=text):
                self.accept(text, steps=0)
        for text, form in (
            ("The playbook\nhas each step.", "playbook has each step"),
            ("Take step\ntwo first.", "step two"),
        ):
            with self.subTest(text=text):
                self.assert_form(text, form)

    def test_where_a_sentence_ends(self):
        step = 'Step 1 "Verify the fault"'
        claim = (
            f"1: {step}: it may belong to stuck-valve or pump-faults:"
            ' name its playbook right after it, with "of"'
        )
        for words in ("e.g. as", "i.e. as", "vs. what", "cf. what"):
            with self.subTest(words=words):
                self.refuse(f"`stuck-valve`: {step}, {words} the `pump-faults` playbook says.", claim)
        # What follows would begin a sentence after any other full stop.
        for abbreviation in ("e.g.", "E.g.", "i.e.", "I.e.", "vs.", "cf."):
            for words in ("`pump-faults`", "AHU-0001 and `pump-faults`"):
                with self.subTest(abbreviation=abbreviation, words=words):
                    self.refuse(f"`stuck-valve`: {step}, {abbreviation} {words}.", claim)
        for end in (".**", ".)", '."', ".”", ".", "?", "!"):
            with self.subTest(end=end):
                self.accept(f"`stuck-valve`: {step} is first{end} The `pump-faults` playbook is another.")
                self.accept(f"`stuck-valve`: {step} is first{end}\n`pump-faults` is another.")
        # Near: a full stop inside a number or before a small letter, and marks without a full stop.
        for words in ("within 2.5 h", "approx. as", "(as it is)", "**as**"):
            with self.subTest(words=words):
                self.refuse(f"`stuck-valve`: {step}, {words} the `pump-faults` playbook says.", claim)

    def test_a_playbook_right_before_its_own_reference_does_not_claim_the_first(self):
        step = 'Step 1 "Verify the fault"'
        for owner in ("`pump-faults` playbook's", "`pump-faults`'s", "pump-faults playbook’s"):
            with self.subTest(owner=owner):
                self.accept(f"`stuck-valve`, {step}, and then the {owner} {step}.", steps=2)
        # Near: a possessive before something else.
        self.refuse(
            f"`stuck-valve`, {step}, and then the `pump-faults` playbook's advice.",
            f"1: {step}: it may belong to stuck-valve or pump-faults:"
            ' name its playbook right after it, with "of"',
        )

    def test_words_between_of_and_the_playbook_are_named(self):
        step = 'Step 1 "Verify the fault"'
        for text, between in (
            (f"{step} of the shared `pump-faults` playbook.", "of the shared"),
            (f"`stuck-valve` is one. {step} of the shared `pump-faults` playbook.", "of the shared"),
            (f"`stuck-valve` is one. {step}, in line with the `pump-faults` playbook.", "in line with the"),
        ):
            with self.subTest(text=text):
                self.refuse(
                    text,
                    f'1: {step}: "{between}" stands between it and its playbook:'
                    ' write "of" or "of the" and then the playbook',
                )
        # Near: nothing but "the" between them, and words before the playbook that was meant anyway.
        self.accept(f"{step} of the `pump-faults` playbook.")
        self.accept(f"`stuck-valve`, {step}, in line with the `stuck-valve` playbook.")

    def test_an_item_is_quoted_with_or_without_its_marks(self):
        self.edit("Trend both valves for a day", "For `yFailToStart`, **follow** the [sequence](x.md)")
        for words in ("For `yFailToStart`, follow", "For yFailToStart, **follow** the sequence"):
            with self.subTest(words=words):
                self.accept(f'`stuck-valve`, Step 1 "Verify the fault", item 1 "{words}".', items=1)
        # Near: the words in the marks still count.
        self.refuse(
            '`stuck-valve`, Step 1 "Verify the fault", item 1 "For `yFailToStop`, follow".',
            '1: Step 1 "Verify the fault", item 1 of stuck-valve: no item begins with'
            ' "For yFailToStop, follow"; item 1 is "For yFailToStart, follow the sequence. …"',
        )

    def test_a_number_with_a_unit_is_no_step(self):
        for text in (
            "The `stuck-valve` playbook, 5.5–7.8 °C being typical.",
            "The `stuck-valve` playbook, 2.5 K above it.",
            "`stuck-valve` 0.5 % of the time.",
            "A respond step 15 Pa, each step 2 K, or a trim step -12 Pa.",
            "A step 12&nbsp;Pa, and steps 2–3 K.",
        ):
            with self.subTest(text=text):
                self.accept(text, steps=0)
        schema = (registry.REPO / "SCHEMA.md").read_text(encoding="utf-8")
        units = re.search(r"The units are ([^;]+);", schema)[1].replace(" and ", ", ")
        for unit in re.split(r",\s+", units):
            with self.subTest(unit=unit):
                self.accept(f"A step 12 {unit} at a time.", steps=0)
        # Near: no unit, a range of steps, and a word that begins like a unit.
        for text, form in (
            ("`stuck-valve` 2.1–2.2.", "`stuck-valve` 2.1"),
            ("The `stuck-valve` playbook, 5.5–7.8 being typical.", "`stuck-valve` playbook, 5.5"),
            ("Do step 2 Kelvin wrote.", "step 2"),
            ("Do step 2 hours later.", "step 2"),
            ("Do step 2 in the morning.", "step 2"),
            ("Do steps 2–3.", "steps 2"),
            ("Do step no. 2 K.", "step no. 2"),
        ):
            with self.subTest(text=text):
                self.assert_form(text, form)

    def test_a_number_after_number_or_no(self):
        reference = '`stuck-valve`, Step 1 "Verify the fault"'
        for form in ("step number two", "item no. two", "entry no. 3", "entry number 3", "entries no. two"):
            with self.subTest(form=form):
                self.assert_form(f"{reference}, and {form}.", form)
        # Near: "no" that is no abbreviation.
        self.accept("In this step no one opens the panel.", steps=0)
        self.accept(f"{reference}. On entry no one opens the panel.")

    def test_a_block_quote_reads_like_other_text(self):
        self.assert_form("> `stuck-valve` has more, and then Step\n> 2. After that, stop.", "Step 2")
        self.accept('> `stuck-valve`, Step 1 "Verify\n> the fault".')
        step = 'Step 1 "Verify the fault"'
        # Near: a quote, its paragraphs and its list entries are blocks of their own.
        for text, line in (
            (f"`stuck-valve` is one.\n> {step}.", 2),
            (f"> `stuck-valve` is one.\n>\n> {step}.", 3),
            (f"> 1. `stuck-valve` is one.\n> 2. {step}.", 2),
        ):
            with self.subTest(text=text):
                self.refuse(text, f"{line}: {step}: the paragraph does not name its playbook")

    def test_a_line_begins_a_block_only_where_markdown_says_so(self):
        step = 'Step 1 "Verify the fault"'
        for line in ("#49 says so.", "2) is so.", "2. is so.", "|a − b| is so."):
            with self.subTest(line=line):
                self.accept(f"`stuck-valve` is one, and\n{line} Do {step}.")
                self.accept(f"1. `stuck-valve` is one, and\n   {line} Do {step}.")
        # Near: these do begin one.
        for text, line in (
            (f"`stuck-valve` is one, and\n- so. Do {step}.", 2),
            (f"`stuck-valve` is one, and\n1. so. Do {step}.", 2),
            (f"`stuck-valve` is one, and\n# so. Do {step}.", 2),
            (f"| `stuck-valve` |\n| {step} |", 2),
            (f"1. `stuck-valve` is one.\n2. Do {step}.", 2),
            (f"3. `stuck-valve` is one.\n   4. text\n4. Do {step}.", 3),
            (f"1. One.\n   1. `stuck-valve` is one.\n   2. Do {step}.", 3),
            (f"- `stuck-valve` is one.\n2. Do {step}.", 2),
            (f"`stuck-valve` is one.\n\n2. Do {step}.", 3),
        ):
            with self.subTest(text=text):
                self.refuse(text, f"{line}: {step}: the paragraph does not name its playbook")
        # No paragraph goes on after these, so "2." begins a list, and entry 3 is another entry.
        for before in (
            "## Fix path",
            "| a |\n| b |",
            "---\nid: X\n---",
            "```\ncode\n```",
            "~~~\ncode\n~~~",
            "Fix path\n--------",
            "Fix path\n========",
            "> Fix path",
            "> Fix path\n> goes on",
        ):
            with self.subTest(before=before):
                self.refuse(
                    f"{before}\n2. Check the `stuck-valve` playbook.\n3. Do {step}.",
                    f"{before.count(chr(10)) + 3}: {step}: the paragraph does not name its playbook",
                )
        # Near: in a quote too, a wrapped line goes on with the paragraph.
        self.accept(f"> `stuck-valve` is one, and\n> 2. is so. Do {step}.")
        self.accept(f"## Fix path\n`stuck-valve` is one, and\n2. is so. Do {step}.")
        # A bare step stays refused, also where Markdown would begin a list.
        self.assert_form("Then do Step\n1. After that, stop.", "Step 1")
        self.assert_form("1. Take the last step\n2. Stop.", "step 2")

    def test_prose_that_is_refused(self):
        """SCHEMA.md lists these, with the way to write them instead."""
        reference = '`stuck-valve`, Step 1 "Verify the fault"'
        for text, form, instead in (
            ("The playbook raises each step.", "playbook raises each step", "Each step goes up."),
            ("Then step 15 times.", "step 1", "Then step (15 times)."),
            (f"{reference}. The next step is to call.", "next step", f"{reference}. After that, call."),
        ):
            with self.subTest(text=text):
                self.assert_form(text, form)
                self.accept(instead, steps=instead.count("Step 1"))

    def test_what_the_check_does_not_see(self):
        """SCHEMA.md lists these. A change here changes that list."""
        reference = '`stuck-valve`, Step 1 "Verify the fault"'
        for pointer in ("branch E", "section D", "step (2.3)", "the playbook's remote fix"):
            with self.subTest(pointer=pointer):
                self.accept(f"{reference}, and {pointer}.")
        self.accept("The second entry of `stuck-valve`.", steps=0)
        self.accept(f"Do its second entry, and then {reference}.")
        self.accept(f"{reference}, approx. 5 K as the pump-faults playbook says.")
        text = f'{reference}, item 1 "Trend both valves".'
        self.edit("for a day", "for a week")
        self.accept(text, items=1)
        self.edit("Check the sensor against", "Replace the sensor after")
        self.accept(f"{reference}.")
        # A section that stands anywhere but right after its playbook.
        self.accept('Read "Too little water" in `stuck-valve`.', steps=0)

    def test_a_form_that_is_not_recognised_is_refused(self):
        for form in (
            "Step 2",
            "step 2.1",
            "steps 2.1–2.2",
            "Step 1, item 2",
            "Step 2D",
            "Step\n2",
            "Step **2**",
            "step #2",
            "step no. 2",
            "step two",
            "Step&nbsp;2",
            "Step No 2",
            "step number 2",
            "2nd step",
            "3rd entry",
            "item two",
            "`stuck-valve` 2.1",
            "the stuck-valve playbook, 2.1",
            "items 2–3",
            'step 1 "Verify the fault"',
            "Step 1 “Verify the fault”",
            "Step 1 'Verify the fault'",
            "Step 1 (Verify the fault)",
            "the playbook's on-site steps",
            "the guide's verification step",
            "the `stuck-valve` valve steps",
            "the first step of the playbook",
            "the steps in that guide",
            "a step of `stuck-valve`",
        ):
            with self.subTest(form=form):
                failures = self.check(f"`stuck-valve` has more, {form}.").failures
                self.assertTrue(failures)
                self.assertIn("is no reference that can be checked", failures[0])
        # One item is checked and the other is not.
        self.refuse(
            '`stuck-valve`, Step 1 "Verify the fault", item 1 "Trend both valves", item 2.',
            '1: "item 2" is no reference that can be checked: write Step <number> "<title>",'
            ' item <number> "<its first words>"',
        )

    def test_other_steps_are_no_references(self):
        self.accept(
            "A step of 2 K, or one trim step (12 Pa), at a sample step. The guideline's steps are"
            " its own. See `stuck-valve`, which no step in the load upsets.",
            steps=0,
        )

    def test_a_step_of_another_document_is_counted_and_not_checked(self):
        self.accept("A whole step (2.5 Pa) of the reset.", steps=0)
        self.accept("PNNL §2.6.3 step 3, and original Step 2.1.2.", steps=0, other_documents=2)

    def test_a_playbook_with_two_steps_of_one_number_is_refused(self):
        self.edit("## Step 3 —", "## Step 1 —")
        self.write(CARD, "No reference.")
        self.assertEqual(
            playbook_steps.check(self.repo).failures,
            ["playbooks/stuck-valve.md: has two steps 1 (C-16)"],
        )

    def items(self, body):
        """The items of a step with this body, by number, with the first two words of each."""
        steps = playbook_steps.read_playbook(f"## Step 1 — One\n\n{body}").steps
        return [(item.number, " ".join(item.text.split()[:2])) for item in steps["1"].items]

    def test_an_item_has_the_numbers_of_the_items_around_it(self):
        for body, items in (
            ("1. A a\n   1. B b\n      1. C c\n      2. D d\n   2. E e\n2. F f\n",
             [("1", "A a"), ("1.1", "B b"), ("1.1.1", "C c"), ("1.1.2", "D d"), ("1.2", "E e"), ("2", "F f")]),
            ("1) A a\n   1) B b\n2) C c\n", [("1", "A a"), ("1.1", "B b"), ("2", "C c")]),
            # The indent of the text decides, not any indent: this is the list of item 1.
            ("1. A a\n 2. B b\n", [("1", "A a"), ("2", "B b")]),
            ("10. A a\n    1. B b\n", [("10", "A a"), ("10.1", "B b")]),
            ("1. A a\n\t1. B b\n", [("1", "A a"), ("1.1", "B b")]),
            # Text at the margin after a blank line ends the list, and text further in does not.
            ("1. A a\n\nText.\n\n   7. B b\n", [("1", "A a"), ("7", "B b")]),
            ("1. A a\n\n   Text.\n\n   1. B b\n", [("1", "A a"), ("1.1", "B b")]),
            # A bullet has no number, so what is below it has none either.
            ("1. A a\n   - Bullet\n     1. B b\n2. C c\n", [("1", "A a"), ("2", "C c")]),
            ("- Bullet\n  1. B b\n\n1. C c\n", [("1", "C c")]),
            # The number begins the next line of a sentence.
            ("1. A a and step\n   2. B b\n", [("1", "A a")]),
            # Code and quotes.
            ("1. A a\n\n   ```sh\n   1. B b\n   ```\n\n~~~\n2. C c\n```\n~~~\n\n3. D d\n", [("1", "A a"), ("3", "D d")]),
            ("1. A a\n\n````\n```\n2. C c\n````\n\n3. D d\n", [("1", "A a"), ("3", "D d")]),
            ("1. A a\n\n> 2. B b\n", [("1", "A a")]),
            ("1. A\n> B b\n", [("1", "A")]),
        ):
            with self.subTest(body=body):
                self.assertEqual(self.items(body), items)

    def test_an_item_number_does_not_go_on_from_the_step_before(self):
        text = "## Step 1 — One\n\n7. A a\n\n## Step 2 — Two\n\n   1. B b\n"
        steps = playbook_steps.read_playbook(text).steps
        self.assertEqual([item.number for item in steps["2"].items], ["1"])

    def test_a_heading_in_code_or_a_quote_is_no_step(self):
        for text in ("```\n## Step 2 — Two\n```\n", "> ## Step 2 — Two\n", "    ## Step 2 — Two\n"):
            with self.subTest(text=text):
                steps = playbook_steps.read_playbook(f"## Step 1 — One\n\n{text}\n1. A a\n").steps
                self.assertEqual((list(steps), len(steps["1"].items)), (["1"], 1))
        self.assertIn("2", playbook_steps.read_playbook("  ## Step 2 — Two\n").steps)
        # Far in, it goes on with a paragraph too.
        steps = playbook_steps.read_playbook("## Step 1 — One\n\nText\n    ## Step 2 — Two\n").steps
        self.assertEqual(list(steps), ["1"])

    def test_a_deep_item_is_cited_by_all_its_numbers(self):
        self.edit("   2. Check the signal", "      1. Look at the wire first.\n   2. Check the signal")
        step = '`stuck-valve`, Step 2A "Valve stuck open", item'
        self.accept(f'{step} 1.1.1 "Look at the wire".', items=1)
        self.refuse(
            f'{step} 1.1 "Look at the wire".',
            '1: Step 2A "Valve stuck open", item 1.1 of stuck-valve: "Look at the wire" is item 1.1.1 now',
        )

    def test_a_number_that_stands_twice_in_a_step_is_refused(self):
        def problems():
            self.write(CARD, "No reference.")
            return playbook_steps.check(self.repo).failures

        self.edit("2. Release the cooling", "1. Release the cooling")
        self.assertEqual(
            problems(),
            ["playbooks/stuck-valve.md: Step 3 has 2 items 1: a number stands once in a step (C-16)"],
        )
        # A second list under the same entry repeats its numbers too.
        self.edit("   2. Check the signal", "\n   Then:\n\n   1. Check the signal")
        self.assertEqual(
            problems(),
            ["playbooks/stuck-valve.md: Step 2A has 2 items 1.1: a number stands once in a step (C-16)"],
        )
        # Near: the same number in another branch, below another item, and outside the steps.
        self.edit("2. Check the linkage of the damper.", "2. The damper:\n   1. Check its linkage.")
        self.assertEqual(problems(), [])

    def test_an_item_ends_where_its_text_does(self):
        for body, texts in (
            ("1. A\n\n```\ncode\n```\nMore.\n", ["A"]),
            ("1. A\n```\ncode\n```\nMore.\n", ["A"]),
            ("1. A\n### Group\nMore.\n", ["A"]),
            ("1. A\n\n        code\n\n2. B\n", ["A", "B"]),
            ("1. A\n   goes on.\n", ["A goes on."]),
        ):
            with self.subTest(body=body):
                steps = playbook_steps.read_playbook(f"## Step 1 — One\n\n{body}").steps
                self.assertEqual([item.text for item in steps["1"].items], texts)

    def test_where_code_begins_and_ends(self):
        for body, items in (
            # A paragraph does not go on after code, so this number begins a list.
            ("Text.\n```\ncode\n```\n2. B b\n", [("2", "B b")]),
            # A fence with a word behind it does not close the code.
            ("```\n``` sh\n1. A a\n```\n2. B b\n", [("2", "B b")]),
            # Three backticks inside a sentence begin no code.
            ("```oce fmt``` is a command.\n\n1. A a\n", [("1", "A a")]),
            ("```oce``` and ```fmt```\n\n1. A a\n", [("1", "A a")]),
            # Four columns in is code, inside an entry too, and a fence there is part of it.
            ("Text.\n\n    9. A a\n\n1. B b\n", [("1", "B b")]),
            ("1. A a\n\n       9. B b\n\n2. C c\n", [("1", "A a"), ("2", "C c")]),
            ("Text.\n\n    ```\n\n1. A a\n", [("1", "A a")]),
            # Near: less than that is a list, and in a paragraph the text only goes on.
            ("1. A a\n\n      1. B b\n", [("1", "A a"), ("1.1", "B b")]),
            ("Text.\n\n   1. A a\n", [("1", "A a")]),
            ("Text\n    1. A a\n", []),
            # A line at the margin that goes on with a paragraph leaves the list open.
            ("1. A a\nlazy.\n   1. B b\n", [("1", "A a"), ("1.1", "B b")]),
        ):
            with self.subTest(body=body):
                self.assertEqual(self.items(body), items)

    def test_which_headings_are_steps_branches_and_sections(self):
        playbook = playbook_steps.read_playbook(VALVES)
        self.assertEqual(list(playbook.steps), ["1", "2", "2A", "3"])
        self.assertEqual(playbook.sections, {"Playbook: Valves", "Too much water"})
        self.assertEqual(list(playbook_steps.read_playbook("# Step 1 — One\n").steps), ["1"])
        # A letter below a section that is no step is no branch.
        self.assertEqual(playbook_steps.read_playbook("## Other\n\n### A. Valve\n").steps, {})

    def test_the_numbers_of_a_list_follow_each_other(self):
        def problems(old, new):
            self.edit(old, new)
            self.write(CARD, "No reference.")
            return playbook_steps.check(self.repo).failures

        file = "playbooks/stuck-valve.md: "
        for old, new, message in (
            ("2. **Leaking valve (AHU-0014/0015):** command it shut and watch the coil.\n", "",
             "Step 1 has item 3 where item 2 is due"),
            ("1. Trend both", "2. Trend both", "Step 1 has 2 items 2: a number stands once in a step"),
            ("1. This item stands", "0. This item stands", "Step 2 has item 0 where item 1 is due"),
            ("   2. Check the signal", "   3. Check the signal", "Step 2A has item 1.3 where item 1.2 is due"),
            ("2. Release the cooling", "3. Release the cooling", "Step 3 has item 3 where item 2 is due"),
        ):
            with self.subTest(new=new):
                self.assertEqual(problems(old, new), [f"{file}{message} (C-16)"])
        # Near: numbers below a bullet cannot be cited, so they may be those of another list.
        self.assertEqual(problems("## Step 2 —", "- In this order:\n  1. One.\n  2. Two.\n\n## Step 2 —"), [])

    def test_a_second_number_without_its_word_is_refused(self):
        item = 'Step 1 "Verify the fault", item 1 "Trend both valves"'
        for text, form in (
            (f'{item} and 9 "No such item"', "and 9"),
            (f"{item} to 9", "to 9"),
            (f"{item} or 9", "or 9"),
            (f"{item}, 2 and 3", ", 2"),
            (f"{item}–3", "–3"),
            ('Step 1 "Verify the fault" and 9 "No such step"', "and 9"),
            ('Step 1 "Verify the fault"\nand 2A', "and 2A"),
        ):
            with self.subTest(text=text):
                self.refuse(
                    f"`stuck-valve`, {text}.",
                    f'1: Step 1 "Verify the fault": "{form}" after it has no "Step" or "item" and no words'
                    " of its own",
                )
        # Near: a measurement, a number after other words, and one in the next sentence.
        for text in (f"{item}, 5 K above it", f"{item} and then 9 more", f"{item}. 9 of them"):
            with self.subTest(text=text):
                self.accept(f"`stuck-valve`, {text}.", items=1)

    def test_a_reference_in_the_text_of_a_link_is_refused(self):
        after = "is the text of a link: write the reference beside the link"
        for words, form in (
            ("Step 9", "Step 9"),
            ("see step\ntwo", "step two"),
            ('Step 1 "Verify the fault", item 9 "No such item"',
             'Step 1 "Verify the fault", item 9 "No such item"'),
        ):
            with self.subTest(words=words):
                self.refuse(f"Text.\n[{words}](../../../playbooks/stuck-valve.md).", f'2: "{form}" {after}')
                self.assert_inside(f"[{words}](stuck-valve.md).", f'"{form}" {after}')
                self.write("playbooks/pump-faults.md", PUMPS)
        # Near: the name of the playbook, and a link to something else, whose text is read.
        self.accept("The [valve steps](../../../playbooks/stuck-valve.md).", steps=0)
        self.assert_form("[Step 9](#below)", "Step 9")

    def test_a_section_is_cited_by_its_title(self):
        for text in (
            '`stuck-valve`, "Too much water".',
            '([stuck-valve](../../../playbooks/stuck-valve.md), "Too much\nwater").',
            'The stuck-valve playbook, "Too much water".',
        ):
            with self.subTest(text=text):
                self.accept(text, steps=0)
                self.assertEqual(self.check(text).cards.sections, 1)
        for text, message in (
            ('`stuck-valve`, "Too much waters".', 'stuck-valve: the playbook has no section "Too much waters"'),
            ('`stuck-valve`, "Too much".', 'stuck-valve: the playbook has no section "Too much"'),
            (
                '`stuck-valve`, "Verify the fault".',
                'stuck-valve: "Verify the fault" is Step 1: cite it as a step',
            ),
            (
                '`stuck-valve`,\n"Too much waters".',
                'stuck-valve: the playbook has no section "Too much waters"',
            ),
            (
                '[gone](../../../playbooks/gone.md), "Too much water".',
                '"Too much water": there is no playbook gone',
            ),
        ):
            with self.subTest(text=text):
                self.refuse(text, f"1: {message}")
        text = '`stuck-valve`, "Too much water".'
        self.edit("## Too much water", "## Too much water (AHU-0014)")
        self.accept(text, steps=0)
        self.edit("## Too much water", "## Excess water")
        self.refuse(text, '1: stuck-valve: the playbook has no section "Too much water"')

    def inside(self, text):
        """Check a text that stands at the end of the playbook pump-faults."""
        self.write("playbooks/pump-faults.md", f"{PUMPS}\n{text}\n")
        self.write(CARD, "No reference.")
        return playbook_steps.check(self.repo)

    def assert_inside(self, text, *messages):
        self.assertEqual(
            self.inside(text).failures, [f"playbooks/pump-faults.md:7: {message} (C-16)" for message in messages]
        )

    def test_a_reference_inside_a_playbook(self):
        own = 'Step 1 "Verify the fault", item 1 "Read the run proof"'
        other = 'Step 2A "Valve stuck open", item 1.2 "Check the signal"'
        for text in (
            f"Go back to {own}.",
            f"See [valves](stuck-valve.md), {other}.",
            f"See [valves](./stuck-valve.md#step-2) {other}.",
            f"See {other} of [valves](stuck-valve.md).",
            f"[valves](stuck-valve.md) \u2014 when {own} of this guide says so.",
            f"Use [valves](stuck-valve.md) after this playbook's {own}.",
            f"In the `pump-faults` playbook, {own}.",
        ):
            with self.subTest(text=text):
                result = self.inside(text)
                self.assertEqual(result.failures, [])
                self.assertEqual((result.inside.steps, result.inside.items, result.cards.steps), (1, 1, 0))
        # A card is no playbook: "this guide" and a link beside it name nothing there.
        step = 'Step 1 "Verify the fault"'
        for text in (f"{step} of this playbook.", f"[valves](stuck-valve.md) {step}."):
            with self.subTest(text=text):
                self.refuse(text, f"1: {step}: the paragraph does not name its playbook")

    def test_a_wrong_reference_inside_a_playbook_is_refused(self):
        self.assert_inside(
            'Go back to Step 2 "Verify the fault".',
            'Step 2 "Verify the fault" of pump-faults: the playbook has no such step;'
            ' "Verify the fault" is Step 1 now',
        )
        self.assert_inside(
            'See [valves](stuck-valve.md), Step 1 "Verify the fault", item 2 "Trend both valves".',
            'Step 1 "Verify the fault", item 2 of stuck-valve: "Trend both valves" is item 1 now',
        )
        self.assert_inside(
            '[gone](gone.md), Step 1 "Verify the fault".', 'Step 1 "Verify the fault": there is no playbook gone'
        )
        for form in ("Step 1", "step 1.1", "item 1"):
            with self.subTest(form=form):
                failures = self.inside(f"Go back to {form}.").failures
                self.assertEqual(len(failures), 1)
                self.assertIn("is no reference that can be checked", failures[0])
        # A heading that is not written as one of a step is no reference either.
        self.assertIn('"Step 2" is no reference', self.inside("## Step 2: Remote fix").failures[0])
        for heading in ("## Step 2 — Two", "  ## Step 2 — Two", "# Step 2 — Two"):
            with self.subTest(heading=heading):
                self.assertEqual(self.inside(heading).failures, [])

    def test_the_line_of_a_finding_after_a_name_that_wraps(self):
        (failure,) = self.inside("Read this\nplaybook.\nGo to Step 9.").failures
        self.assertIn('playbooks/pump-faults.md:9: "Step 9" is no reference', failure)

    def test_a_reference_inside_a_playbook_says_which_playbook_it_means(self):
        step = 'Step 1 "Verify the fault"'
        claim = (
            f"{step}: it may belong to pump-faults or stuck-valve:"
            ' name its playbook right after it, with "of"'
        )
        # Both playbooks have a step of this number and title, so nothing else would show it.
        self.assert_inside(f"Read [valves](stuck-valve.md). Then do {step}.", f'{claim} ("of this playbook")')
        self.assert_inside(
            f'See [valves](stuck-valve.md), Step 2A "Valve stuck open", and {step}.',
            f'{claim} ("of this playbook")',
        )
        self.assert_inside(f"Do {step}, as [valves](stuck-valve.md) says.", claim)
        for text in (
            f"In the Stuck Valve playbook, {step}.",
            f"Do {step}, as the valve guide says.",
            f"Once this guide is done, do {step} of the Stuck Valve guide.",
            f"Do {step} of the Stuck Valve Playbook.",
            f"Do {step}, as both guides say.",
            f"As [pumps](pump-faults.md), {step} of the Stuck Valve guide.",
        ):
            with self.subTest(text=text):
                self.assert_inside(
                    text,
                    f"{step}: its paragraph names a playbook in words:"
                    ' link that playbook, or write "of this playbook" after the reference',
                )
        # The link right before a reference is what it belongs to, but not when the sentence goes on so.
        self.assertIn(
            "its paragraph names a playbook in words",
            self.inside(f"[valves](stuck-valve.md) {step} of the Cooling Tower guide.").failures[0],
        )
        for text in (
            f"After the tower guide, see [valves](stuck-valve.md) {step}.",
            f"Read [valves](stuck-valve.md). Then do {step} of this playbook.",
            f"Do {step}. The valve guide is another.",
            f"Read [valves](stuck-valve.md).\n\nThen do {step}.",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.inside(text).failures, [])

    def vectors(self, text, words, card="playbooks: [stuck-valve]"):
        """Check a description in the vectors of a card, with the words that its references mean."""
        where = "faults/ahu/AHU-0001/vectors.json"
        self.write(CARD, f"---\n{card}\n---\n")
        self.write(where, json.dumps({"scenarios": [{"description": text}]}))
        with mock.patch.dict(playbook_steps.VECTOR_WORDS, {where: words}):
            result = playbook_steps.check(self.repo)
        prefix, suffix = f"{where}: ", " (C-16)"
        for failure in result.failures:
            self.assertTrue(failure.startswith(prefix) and failure.endswith(suffix), failure)
        return [failure[len(prefix) : -len(suffix)] for failure in result.failures], result.vectors

    def test_a_reference_in_the_vectors_leads_to_its_words(self):
        for cited, title, words in (
            ("playbook step 1.1", "Verify the fault", "Trend both valves"),
            ("playbook Step 2A.1.2", "Valve stuck open", "Check the signal"),
            ("playbook Step 2A, Actuator item 2", "Valve stuck open", "Check the signal"),
        ):
            with self.subTest(cited=cited):
                failures, counts = self.vectors(f"Repaired ({cited}). Then clear.", {cited: (title, words)})
                self.assertEqual(failures, [])
                self.assertEqual((counts.files, counts.steps, counts.items), (1, 1, 1))
        self.assertEqual(self.vectors("No step.", {})[1].files, 0)

    def test_the_words_before_a_number_in_the_vectors_name_one_list(self):
        cited = "playbook Step 2A, Actuator item 2"
        words = {cited: ("Valve stuck open", "Check the signal")}
        for old, new, count in (
            ("**Actuator:**", "**Actuators:**", 0),
            ("2. Check the linkage of the damper.", "2. **Actuator again:** look.", 2),
        ):
            with self.subTest(new=new):
                self.edit(old, new)
                self.assertEqual(
                    self.vectors(f"Repaired ({cited}).", words)[0],
                    [
                        f'"{cited}" of stuck-valve: {count} items have words in bold that begin with'
                        ' "Actuator"'
                    ],
                )

    def test_a_second_number_in_the_vectors_is_refused(self):
        for cited in ("playbook step 1.1", "playbook Step 2A, Actuator item 1"):
            for more in (" and 2.9", " to 2.9", ", 2.9", "-9", "(b)", " (b)", " or 9", "–9", " through 9", "/9"):
                with self.subTest(cited=cited, more=more):
                    failures = self.vectors(f"Repaired ({cited}{more}).", {})[0]
                    self.assertTrue(failures)
                    for failure in failures:
                        self.assertIn("is no reference that can be checked", failure)

    def test_words_for_vectors_that_are_gone_are_refused(self):
        self.write(CARD, "No reference.")
        where = "faults/ahu/AHU-0009/vectors.json"
        with mock.patch.dict(playbook_steps.VECTOR_WORDS, {where: {}}):
            # Near: the table is not about another tree.
            self.assertEqual(playbook_steps.check(self.repo).failures, [])
            with mock.patch.object(playbook_steps, "REPO", self.repo.resolve()):
                self.assertEqual(
                    playbook_steps.check(self.repo).failures,
                    [f"{where}: VECTOR_WORDS has the file, which is not there (C-16)"],
                )

    def test_a_wrong_reference_in_the_vectors_is_refused(self):
        trend = ("Verify the fault", "Trend both valves")
        signal = ("Valve stuck open", "Check the signal")
        for cited, words, message in (
            ("playbook step 7.1", trend, 'the playbook has no such step; "Verify the fault" is Step 1 now'),
            ("playbook step 1.3", trend, '"Trend both valves" is item 1 now'),
            ("playbook Step 2A, Actuator item 1", signal, '"Check the signal" is item 1.2 now'),
            ("playbook Step 2A, Sensor item 2", signal, '0 items have words in bold that begin with "Sensor"'),
        ):
            with self.subTest(cited=cited):
                failures, _ = self.vectors(f"Repaired ({cited}).", {cited: words})
                self.assertEqual(failures, [f'"{cited}" of stuck-valve: {message}'])

    def test_a_reference_in_the_vectors_needs_its_words_and_one_playbook(self):
        cited = "playbook step 1.1"
        words = {cited: ("Verify the fault", "Trend both valves")}
        self.assertEqual(
            self.vectors(cited, {})[0],
            [f'"{cited}": enter the title of the step and the words of the item in VECTOR_WORDS'],
        )
        self.assertEqual(
            self.vectors("No step.", words)[0], [f'VECTOR_WORDS has "{cited}", which the file does not say']
        )
        for card in ("playbooks: [stuck-valve, pump-faults]", "playbooks: []", "playbooks: [gone]", "id: X"):
            with self.subTest(card=card):
                self.assertEqual(
                    self.vectors(cited, words, card)[0],
                    [f'"{cited}": the card has to bind the one playbook that is meant'],
                )

    def test_another_form_in_the_vectors_is_refused(self):
        for text, form in (
            ("See playbook Step 3.", "playbook Step"),
            ("See step 2.1.", "step 2"),
            ("See Step\n2.", "Step 2"),
            ("See item 4.", "item 4"),
            ("See step no. 4.", "step no. 4"),
            ("See step number 4.", "step number 4"),
            ("See step nine.", "step nine"),
            ("See entry 9 of the playbook.", "entry 9"),
            ("See the second entry of the playbook.", "entry of the playbook"),
            ("See the steps in that valve guide.", "steps in that valve guide"),
            ("See items 2 and 3.", "items 2"),
            ("See the playbook's on-site steps.", "playbook's on-site steps"),
            ("See the guide, second entry.", "guide, second entry"),
            ("See playbook step 2.1a.", "playbook step"),
        ):
            with self.subTest(text=text):
                self.assertEqual(
                    self.vectors(text, {})[0],
                    [f'"{form}" is no reference that can be checked: write it as "playbook step 2.1"'],
                )
        # Near: the words that descriptions use for signals.
        for text in (
            "The command steps 20% to 80%.",
            "sat_sp steps 17.0\u219213.0 mid-day.",
            "A step 12 Pa up.",
            "Branch 2 holds.",
            "The playbook's multi-story warning. The sensor steps 2.5 above.",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.vectors(text, {})[0], [])

    def test_vectors_that_cannot_be_read_are_refused(self):
        self.write(CARD, "No reference.")
        self.write("faults/ahu/AHU-0001/vectors.json", "{")
        (failure,) = playbook_steps.check(self.repo).failures
        self.assertIn("faults/ahu/AHU-0001/vectors.json: its texts cannot be read", failure)

    def test_a_bullet_or_a_blank_line_ends_a_form_in_each_pattern(self):
        reference = '`stuck-valve`, Step 1 "Verify the fault"'
        for text in (
            "The last step\n- 2 of them.",  # number
            "Take each step\n- two by two.",  # number in words
            "It was the 2nd\n- step up.",  # ordinal
            "It is in `stuck-valve`\n- 2.1 is its number.",  # dotted number
            "They are the steps of\n- the playbook.",  # steps of
            "`stuck-valve`\n- playbook, 2.1 is its number.",  # name
        ):
            for between in ("\n- ", "\n\n"):
                with self.subTest(text=text, between=between):
                    self.accept(text.replace("\n- ", between), steps=0)
        for text, form in (
            ("It was the 2nd\nstep.", "2nd step"),
            ("It is in `stuck-valve`\n2.1.", "`stuck-valve` 2.1"),
            ("They are the steps of\nthe playbook.", "steps of the playbook"),
        ):
            with self.subTest(text=text):
                self.assert_form(text, form)
        self.accept(f"{reference}.")

    def test_the_case_of_a_unit_counts(self):
        for text, form in (("Do step 2 k.", "step 2"), ("Do step 2 S.", "step 2"), ("Do step 2 PA.", "step 2")):
            with self.subTest(text=text):
                self.assert_form(text, form)

    def test_text_at_the_margin_ends_a_list_after_a_blank_line(self):
        # So "2." goes on with the paragraph below the list, and names its playbook.
        step = 'Step 1 "Verify the fault"'
        self.accept(f"- Entry.\n\nThe `stuck-valve` playbook and\n2. is so. Do {step}.")

    def test_a_playbook_named_in_quoted_words_stays_there(self):
        self.edit("Check the sensor against", "See [pump-faults](pump-faults.md) and compare")
        reference = '`stuck-valve`, Step 1 "Verify the fault", item 3'
        self.accept(f'{reference} "See [pump-faults](../../../playbooks/pump-faults.md) and".', items=1)
        self.accept(f'{reference} "See `pump-faults` and".', items=1)

    def test_the_registry_lint_runs_the_check_once_and_prints_the_count(self):
        output = io.StringIO()
        with (
            contextlib.redirect_stdout(output),
            mock.patch.object(sys, "argv", ["registry.py"]),
            mock.patch.dict(playbook_steps.VECTOR_WORDS, VECTOR_WORDS),
            mock.patch.object(playbook_steps, "check", wraps=playbook_steps.check) as check,
        ):
            runpy.run_path(str(registry.REPO / "tools/lint/registry.py"), run_name="__main__")
        check.assert_called_once()
        self.assertRegex(output.getvalue(), r"(?m)^playbook steps: [1-9]\d* references checked in ")


class RepositoryTests(unittest.TestCase):
    """The cards and playbooks of the library, as they are and after a change of every playbook."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        shutil.copytree(registry.REPO / "playbooks", self.repo / "playbooks")
        vectors = (registry.REPO / name for name in playbook_steps.VECTOR_WORDS)
        for path in (*registry.REPO.glob("faults/**/*.md"), *vectors):
            copy = self.repo / path.relative_to(registry.REPO)
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(path, copy)

    def change_every_playbook(self, pattern, replacement):
        for path in (self.repo / "playbooks").glob("*.md"):
            text = re.sub(pattern, replacement, path.read_text(encoding="utf-8"), flags=re.MULTILINE)
            path.write_text(text, encoding="utf-8")
        return playbook_steps.check(self.repo)

    @staticmethod
    def references(result):
        return result.cards.steps + result.inside.steps + result.vectors.steps

    def test_every_reference_is_correct(self):
        result = playbook_steps.check(registry.REPO)
        self.assertEqual(result.failures, [])
        for counts in (result.cards, result.inside, result.vectors):
            self.assertGreater(counts.steps, 0)
            self.assertGreater(counts.items, 0)
        self.assertGreater(result.cards.sections, 0)
        self.assertEqual(result.vectors.steps, len(playbook_steps.VECTOR_WORDS))

    def test_renamed_steps_fail_every_reference(self):
        result = self.change_every_playbook(r"^(## Step \d+|### [A-Z]\.)( —)? ", r"\1\2 New ")
        self.assertEqual(len(result.failures), self.references(result))

    def test_moved_steps_fail_every_reference(self):
        result = self.change_every_playbook(
            r"^## Step (\d+)", lambda match: f"## Step {int(match[1]) + 1}"
        )
        self.assertEqual(len(result.failures), self.references(result))

    def test_moved_items_fail_every_reference_to_an_item(self):
        result = self.change_every_playbook(
            r"^(\d+)\. ", lambda match: f"{int(match[1]) + 1}. "
        )
        failures = [failure for failure in result.failures if " is due (C-16)" not in failure]
        self.assertLess(len(failures), len(result.failures))
        # Two of the three in the vectors name the list by its words, so they still lead to their item.
        self.assertEqual(len(failures), result.cards.items + result.inside.items + 1)

    def test_a_wrong_reference_planted_in_a_real_file_is_refused(self):
        playbook, card = "playbooks/", "faults/ahu/"
        for name, old, new, message in (
            (f"{card}AHU-0036/card.md", 'item 2 "Read AHU-0024', 'item 3 "Read AHU-0024', "is item 2 now"),
            (f"{card}AHU-0036/card.md", 'Step 1 "Verify the fault"', 'Step 4 "Verify the fault"', "is Step 1 now"),
            (f"{card}AHU-0037/card.md", '"Too much outdoor\nair"', '"Too much outside\nair"', "has no section"),
            ("faults/hp/HP-0001/vectors.json", "COP item 1", "COP item 2", "enter the title"),
            ("faults/hp/HP-0005/vectors.json", "Step 3, COP", "Step 9, COP", "enter the title"),
            ("faults/vav/VAV-0001/vectors.json", "step 2.1", "step 2.2", "enter the title"),
            (f"{playbook}low-delta-t.md", 'Step 4 "Confirm', 'Step 9 "Confirm', "is Step 4 now"),
            (f"{playbook}economizer-failure.md", 'item 5 "Inspect', 'item 4 "Inspect', "is item 5 now"),
            (f"{playbook}missing-reset.md", "## Step 2 — Remote fix", "## Step 2 — Remote fixes", "its title is"),
            (f"{playbook}economizer-failure.md", "## Too much outdoor", "## Excess outdoor", "has no section"),
        ):
            with self.subTest(name=name, new=new):
                path = self.repo / name
                before = path.read_text(encoding="utf-8")
                self.assertIn(old, before)
                path.write_text(before.replace(old, new, 1), encoding="utf-8")
                failures = playbook_steps.check(self.repo).failures
                path.write_text(before, encoding="utf-8")
                self.assertTrue(any(message in failure for failure in failures), failures)

    def test_an_item_left_out_of_a_real_list_is_refused(self):
        """The page would show the cited item 5 as item 4."""
        path = self.repo / "playbooks/economizer-failure.md"
        text = path.read_text(encoding="utf-8")
        without = re.sub(r"\n4\. RTUs: verify barometric.*?(?=\n5\. )", "", text, flags=re.DOTALL)
        self.assertNotEqual(text, without)
        path.write_text(without, encoding="utf-8")
        self.assertEqual(
            playbook_steps.check(self.repo).failures,
            ["playbooks/economizer-failure.md: Step 3 has item 5 where item 4 is due (C-16)"],
        )

    def test_two_lists_of_a_step_with_the_same_numbers_are_refused(self):
        """AHU-0031, AHU-0036 and VAV-0002 cite items below the first list of this step."""
        path = self.repo / "playbooks/missing-reset.md"
        text = path.read_text(encoding="utf-8")
        # The two lists as they were, with the cited item 2 and another item 2 above it.
        first, cited = "- Check in this order:\n", "\n2. Read AHU-0024's completed-day"
        for old in (first, cited):
            self.assertIn(old, text)
        before, _, after = text.partition(first)
        lists = re.sub(r"^  ([123]\. )", r"\1", after, flags=re.MULTILINE)
        path.write_text(before + lists, encoding="utf-8")
        self.assertEqual(
            playbook_steps.check(self.repo).failures,
            [
                f"playbooks/missing-reset.md: Step 1 has 2 items {n}: a number stands once in a step (C-16)"
                for n in (1, 2, 3)
            ],
        )


if __name__ == "__main__":
    unittest.main()

"""A reference to a step of a playbook fails when the step has gone, moved or changed its title."""

import contextlib
import io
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

1. Release the cooling override first.
"""
PUMPS = "# Playbook: Pumps\n\n## Step 1 — Verify the fault\n\n1. Read the run proof first.\n"
CARD = "faults/ahu/AHU-0001/card.md"


class PlaybookStepTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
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
            (result.steps, result.items, result.other_documents), (steps, items, other_documents)
        )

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
            # The number stands in two lists of the step, and the words tell them apart.
            ('`stuck-valve` Step 3 "Remote fix (temporary)", item 1 "Release the cooling override"', 1),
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
        # Item 1 under "Heating" goes to item 1 under "Cooling".
        heating = '`stuck-valve`, Step 3 "Remote fix (temporary)", item 1 "Release the heating override"'
        self.write(
            "playbooks/stuck-valve.md",
            VALVES.replace("heating override", "@").replace("cooling", "heating").replace("@", "fan"),
        )
        self.accept(f"{heating}.", items=1)
        # References in a playbook and in the vectors of a card.
        self.write("playbooks/other.md", "See `stuck-valve`, Step 9.\n")
        self.write("faults/ahu/AHU-0001/vectors.json", '{"description": "stuck-valve Step 9"}')
        self.accept(f"{reference}.")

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

    def test_the_registry_lint_runs_the_check_once_and_prints_the_count(self):
        output = io.StringIO()
        with (
            contextlib.redirect_stdout(output),
            mock.patch.object(sys, "argv", ["registry.py"]),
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
        for path in registry.REPO.glob("faults/**/*.md"):
            copy = self.repo / path.relative_to(registry.REPO)
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(path, copy)

    def change_every_playbook(self, pattern, replacement):
        for path in (self.repo / "playbooks").glob("*.md"):
            text = re.sub(pattern, replacement, path.read_text(encoding="utf-8"), flags=re.MULTILINE)
            path.write_text(text, encoding="utf-8")
        return playbook_steps.check(self.repo)

    def test_every_reference_is_correct(self):
        result = playbook_steps.check(registry.REPO)
        self.assertEqual(result.failures, [])
        self.assertGreater(result.steps, 0)

    def test_renamed_steps_fail_every_reference(self):
        result = self.change_every_playbook(r"^(## Step \d+|### [A-Z]\.)( —)? ", r"\1\2 New ")
        self.assertEqual(len(result.failures), result.steps)

    def test_moved_steps_fail_every_reference(self):
        result = self.change_every_playbook(
            r"^## Step (\d+)", lambda match: f"## Step {int(match[1]) + 1}"
        )
        self.assertEqual(len(result.failures), result.steps)

    def test_moved_items_fail_every_reference_to_an_item(self):
        result = self.change_every_playbook(
            r"^(\d+)\. ", lambda match: f"{int(match[1]) + 1}. "
        )
        self.assertEqual(len(result.failures), result.items)


if __name__ == "__main__":
    unittest.main()

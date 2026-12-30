"""The text that several cards share comes from one source, with the figures of each graph."""

import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.lint import registry, shared_text

SOURCE = "tools/shared-text/counting-rules.yaml"
CARDS = yaml.safe_load((registry.REPO / SOURCE).read_text(encoding="utf-8"))["cards"]
# The group that no graph shows: a host cleans the status before the rule reads it.
CLEANED = {"HP-0002", "TOWER-0003", "AHU-0004", "FCU-0001"}
# The set time of its cleaning starts at 0, because a trip that restarts the fan looks like a dropout.
UNSET = {"TOWER-0003"}
# Rules that count with Integers.OnCounter and whose card does not hold the text, with the reason.
EXCEPTIONS: dict[str, str] = {}
SAMPLED_SOURCE = "tools/shared-text/sampled-rules.yaml"
SAMPLED = yaml.safe_load((registry.REPO / SAMPLED_SOURCE).read_text(encoding="utf-8"))["cards"]
FIRST_SOURCE = "tools/shared-text/first-frame.yaml"
FIRST = yaml.safe_load((registry.REPO / FIRST_SOURCE).read_text(encoding="utf-8"))["cards"]
# Rules that sample their inputs and whose card does not say its frames yet (#534, step 4).
NOT_YET = {"AHU-0023", "AHU-0024"}


def card_path(repo: Path, fid: str) -> Path:
    return repo / "faults" / fid.split("-")[0].lower() / fid / "card.md"


class SharedTextTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        for name in [SOURCE, *(card_path(Path(), fid) for fid in CARDS)]:
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(registry.REPO / name, self.repo / name)

    def edit(self, path, old, new):
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    def test_every_card_holds_the_text_of_its_source(self):
        self.assertEqual(shared_text.findings(registry.REPO), [])

    def test_a_card_that_differs_is_refused_and_can_be_filled_again(self):
        card = card_path(self.repo, "RTU-0001")
        before = card.read_text(encoding="utf-8")
        self.edit(card, "after a pause of 970 s", "after a pause of 980 s")
        self.assertEqual(
            shared_text.findings(self.repo),
            ["RTU-0001: text 'body' differs from counting-rules.yaml"],
        )
        self.assertEqual(shared_text.findings(self.repo, write=True), [])
        self.assertEqual(card.read_text(encoding="utf-8"), before)

    def test_a_changed_source_is_refused_on_every_card_that_carries_the_text(self):
        self.edit(self.repo / SOURCE, "cannot invent them.", "never invent them.")
        self.assertEqual(
            shared_text.findings(self.repo),
            [f"{fid}: text 'preconditions' differs from counting-rules.yaml" for fid in CARDS],
        )

    def test_a_card_without_the_text_or_without_a_folder_is_refused(self):
        self.edit(card_path(self.repo, "CHW-0009"), "**Verdict.** FAULT only while", "FAULT while")
        card_path(self.repo, "PMP-0004").unlink()
        self.assertEqual(
            shared_text.findings(self.repo),
            [
                "CHW-0009: 0 texts 'verdict' of counting-rules.yaml, expected one",
                "counting-rules.yaml: PMP-0004 has no card",
            ],
        )

    def test_the_figures_are_those_of_the_graph(self):
        window = 3600
        for fid, values in CARDS.items():
            with self.subTest(fid):
                graph = card_path(registry.REPO, fid).with_name("graph.oce").read_text("utf-8")
                [step] = set(re.findall(r"samplePeriod = ([\d.]+)", graph))
                step = int(float(step))
                [limit] = re.findall(r"Integers\.GreaterThreshold\(t = (\d+)\)", graph)
                delay = re.findall(r"block persist = .*?delayTime = ([\d.]+)", graph)
                delay = int(float(delay[0])) if delay else 0
                self.assertEqual(len(re.findall(r"block \w+Delay\d+ = ", graph)) * step, window)
                self.assertEqual((values["step"], values["delay"]), (step, delay))
                terms = [int(term) for term in values["sum"].split(" + ")]
                self.assertEqual(terms, [term for term in (window, delay, step) if term])
                self.assertEqual((values["wait"], values["wait_min"] * 60), (sum(terms),) * 2)
                timed = re.findall(r"block tooLong = .*?delayTime = ([\d.]+)", graph)
                if timed:  # the rule also times how long the status stays on
                    group = "defrost"
                else:
                    group = "undelayed" if not delay else "covered" if delay >= window else "limited"
                groups = {group}
                groups |= {"gated"} if delay < window else set()
                groups |= {"cleaned"} if fid in CLEANED else {"raw"}
                groups |= {"mode"} if "Integers.Change" in graph else set()
                groups |= {"flag"} if fid in CLEANED and "Integers.Change" not in graph else set()
                groups |= {"unset" if fid in UNSET else "preset"} if fid in CLEANED else set()
                self.assertEqual(sorted(values["groups"]), sorted(groups))
                if group in ("limited", "undelayed"):
                    self.assertEqual(values["over"], int(limit) + 1)
                if group in ("limited", "defrost"):
                    self.assertEqual(values["most"], int(limit))
                if group == "defrost":  # one sound defrost, read as long as the limit allows, is quiet
                    longest = int(float(timed[0])) + 2 * values["alarm_gap"]
                    self.assertEqual(values["longest_read"], longest)
                    self.assertLess(longest, delay)
                if group == "limited":
                    self.assertGreater(values["false_alarm"], delay)
                    self.assertGreater(values["odd"] % step, 0)
                    self.assertEqual(values["odd_allows"], values["odd"] // step * step)
                if group == "covered":  # its text names a variant with a delay of 1800 s
                    self.assertGreater(values["false_alarm"], 1800)

    def test_the_status_is_the_input_that_the_graph_counts(self):
        for fid, values in CARDS.items():
            with self.subTest(fid):
                graph = card_path(registry.REPO, fid).with_name("graph.oce").read_text("utf-8")
                [counted] = re.findall(r"^(\w+) -> (?:startCount\.trigger|chg\.u)$", graph, re.M)
                family = fid.split("-")[0].lower()
                points = json.loads((registry.REPO / f"points/{family}.points.json").read_bytes())
                labels = {point["name"]: point["label"] for point in points["points"]}
                self.assertEqual(values["status"], labels[counted])

    def test_the_notice_names_the_limit_that_the_graph_compares_the_count_with(self):
        for fid in sorted(CLEANED):
            with self.subTest(fid):
                text = card_path(registry.REPO, fid).read_text(encoding="utf-8")
                if "flag" not in CARDS[fid]["groups"]:
                    self.assertNotIn("**The notice.**", text)
                    continue
                name = CARDS[fid]["limit_param"]
                self.assertIn(f"more than `{name}` off-to-on changes", " ".join(text.split()))
                front = yaml.safe_load(text.split("---\n")[1])
                self.assertIn(f"more than {name} off-to-on changes", front["preconditions"])
                graph = card_path(registry.REPO, fid).with_name("graph.oce").read_text("utf-8")
                [(block, limit)] = re.findall(
                    r"block (\w+) = CDL\.Integers\.GreaterThreshold\(t = (\d+)\)", graph
                )
                param = front["params"][name]
                self.assertEqual((param["cxf"], param["default"]), (f"{block}.t", int(limit)))

    def test_only_a_card_without_a_starting_set_time_says_that_nothing_is_cleaned(self):
        for fid in sorted(CLEANED):
            with self.subTest(fid):
                text = " ".join(card_path(registry.REPO, fid).read_text("utf-8").split())
                self.assertEqual("The set time starts at 0" in text, fid in UNSET)
                self.assertEqual("The starting value is 30 s" in text, fid not in UNSET)

    def test_every_rule_that_counts_is_listed(self):
        counting = {
            path.parent.name
            for path in registry.REPO.glob("faults/*/*/graph.oce")
            if "Integers.OnCounter" in path.read_text(encoding="utf-8")
        }
        self.assertEqual(counting, CARDS.keys() | EXCEPTIONS.keys())

    def test_a_card_holds_the_texts_that_it_names_from_any_file(self):
        shutil.copy(registry.REPO / SAMPLED_SOURCE, self.repo / SAMPLED_SOURCE)
        for fid in SAMPLED:
            path = card_path(self.repo, fid)
            path.parent.mkdir(parents=True)
            shutil.copy(card_path(registry.REPO, fid), path)
        self.assertEqual(shared_text.findings(self.repo), [])
        self.edit(self.repo / SOURCE, "for every rule\n          compared, are enough\n", "are enough\n")
        self.edit(self.repo / SOURCE, "to: for every rule compared, are enough\n", "to: are enough\n")
        self.assertEqual(
            shared_text.findings(self.repo),
            [f"{fid}: text 'zero' differs from counting-rules.yaml" for fid in CARDS]
            + [f"{fid}: text 'zero' differs from sampled-rules.yaml" for fid in SAMPLED],
        )

    def test_a_malformed_source_is_refused_by_name_and_writes_no_card(self):
        counting, sampled = "counting-rules.yaml", "sampled-rules.yaml"
        one = "a: {from: x, to: y, paragraphs: [[x y]]}"
        of_list = f"PMP-0004: 'texts' in {sampled} must be a list of one or more names"
        cases = {  # the second file, and what the lint says of it
            "unknown": (
                f"texts: {{{one}}}\ncards: {{PMP-0004: {{texts: [a, nowhere], groups: []}}}}",
                [f"PMP-0004: 'texts' in {sampled} names 'nowhere', which no file has"],
            ),
            "string": (f"texts: {{{one}}}\ncards: {{PMP-0004: {{texts: zero, groups: []}}}}", [of_list]),
            "none": (f"texts: {{{one}}}\ncards: {{PMP-0004: {{texts: [], groups: []}}}}", [of_list]),
            "no names": (f"texts: {{{one}}}\ncards: {{PMP-0004: {{texts: [1], groups: []}}}}", [of_list]),
            "twice": (
                f"texts: {{{one}}}\ncards: {{PMP-0004: {{texts: [zero, a, zero], groups: []}}}}",
                [f"PMP-0004: 'texts' in {sampled} names 'zero' more than once"],
            ),
            "the name of another file": (
                f"texts: {{{one.replace('a:', 'zero:', 1)}}}\ncards: {{}}",
                [f"{sampled}: 'texts' has 'zero', which {counting} has too"],
            ),
            "empty file": ("", [f"{sampled}: expected a mapping 'texts' and a mapping 'cards'"]),
            "no cards": (
                f"texts: {{{one}}}",
                [f"{sampled}: expected a mapping 'texts' and a mapping 'cards'"],
            ),
            "empty text": (
                "texts: {a: }\ncards: {}",
                [f"{sampled}: text 'a' needs 'from', 'to' and 'paragraphs'"],
            ),
            "empty card": (
                f"texts: {{{one}}}\ncards: {{PMP-0004: }}",
                [f"PMP-0004: no values in {sampled}"],
            ),
        }
        # A text that differs, so that a run with `write` has something to write.
        card = card_path(self.repo, "PMP-0004")
        self.edit(card, "A common zero of time is needed only for", "A common zero is needed only for")
        before = card.read_text(encoding="utf-8")
        for name, (text, expected) in cases.items():
            for write in (False, True):
                with self.subTest(name, write=write):
                    (self.repo / SAMPLED_SOURCE).write_text(text, encoding="utf-8")
                    self.assertEqual(shared_text.findings(self.repo, write=write), expected)
                    self.assertEqual(card.read_text(encoding="utf-8"), before)

    def test_a_card_without_a_value_of_its_text_is_refused(self):
        self.edit(self.repo / SOURCE, "    over: 5\n    step: 300\n", "    over: 5\n")
        found = shared_text.findings(self.repo)
        self.assertIn("HW-0001: text 'clock' needs 'step' in counting-rules.yaml", found)
        self.assertEqual([line for line in found if not line.startswith("HW-0001: text ")], [])

    def test_only_the_rules_that_count_name_the_start_at_0(self):
        """Their guard takes a start at any other time for a skip. The others judge both alike."""
        for fid in CARDS.keys() | SAMPLED.keys():
            text = " ".join(card_path(registry.REPO, fid).read_text("utf-8").split())
            with self.subTest(fid):
                self.assertEqual(text.count("compared, are enough"), 1)
                self.assertEqual("puts the first frame at exactly 0" in text, fid in CARDS)

    def test_every_rule_with_a_sampled_block_says_its_frames(self):
        sampled = {
            path.parent.name
            for path in registry.REPO.glob("faults/*/*/graph.oce")
            if "samplePeriod" in path.read_text(encoding="utf-8")
        }
        self.assertEqual(sampled, CARDS.keys() | SAMPLED.keys() | NOT_YET)

    def test_the_frames_of_a_sampled_rule_are_those_of_its_graph(self):
        for fid, values in SAMPLED.items():
            with self.subTest(fid):
                card = card_path(registry.REPO, fid)
                graph = card.with_name("graph.oce").read_text("utf-8")
                [(kind, step)] = set(
                    re.findall(r"CDL\.Discrete\.(\w+)\(samplePeriod = ([\d.]+)\)", graph)
                )
                self.assertEqual(values["step"], float(step))
                front = yaml.safe_load(card.read_text("utf-8").split("---\n")[1])
                param = front["params"][values["param"]]
                self.assertEqual(param["default"], values["step"])
                self.assertIn(".samplePeriod", str(param["cxf"]))
                # A held reference needs a frame for each reading. A unit delay does not bear one.
                frames = {"Sampler": "clock", "UnitDelay": "instants"}[kind]
                self.assertEqual(values["texts"][:2], [frames, "zero"])
                stops = "last settled values from before the stop" in front["preconditions"]
                self.assertEqual("stop" in values["texts"], stops)

    def test_every_sampled_rule_with_more_than_one_input_says_when_its_first_frame_comes(self):
        several = set()
        for fid in CARDS.keys() | SAMPLED.keys():
            card = card_path(registry.REPO, fid).read_text("utf-8")
            graph = card_path(registry.REPO, fid).with_name("graph.oce").read_text("utf-8")
            if len(re.findall(r"^in ", graph, re.M)) > 1:
                several.add(fid)
            text = " ".join(card.split())
            with self.subTest(fid):
                self.assertEqual(text.count("The first frame comes when every input"), fid in FIRST)
                stops = "stop" in SAMPLED.get(fid, {"texts": []})["texts"]
                self.assertEqual("has a reading from a plant that runs and has settled" in text, stops)
        self.assertEqual(several, FIRST.keys())


if __name__ == "__main__":
    unittest.main()

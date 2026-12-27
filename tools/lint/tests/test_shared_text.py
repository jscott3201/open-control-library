"""The text that several cards share comes from one source, with the figures of each graph."""

import re
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.lint import registry, shared_text

SOURCE = "tools/shared-text/counting-rules.yaml"
CARDS = yaml.safe_load((registry.REPO / SOURCE).read_text(encoding="utf-8"))["cards"]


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
                group = "undelayed" if not delay else "covered" if delay >= window else "limited"
                self.assertEqual(values["groups"][0], group)
                if "over" in values:
                    self.assertEqual(values["over"], int(limit) + 1)
                if group == "limited":
                    self.assertEqual(values["most"], int(limit))
                    self.assertEqual(values["odd_allows"], values["odd"] // step * step)


if __name__ == "__main__":
    unittest.main()

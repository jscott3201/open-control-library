"""Engine-only gate step, outside normal discovery (the lint job has no oce).

Two hosts that follow a counting card have to give the rule the same frames
(`tools/shared-text/counting-rules.yaml`, SCHEMA.md, "Shared text"). Each case turns readings into
frames with the model in `counting_rules_host.py` and runs the emitted graph of the rule on the
pinned `oce`. Host A makes one frame for each reading. Host B, the one of the cards, also makes one
on every sample instant. The cases show:

- how often the verdicts of A and B differ, in built cases and on random signals, for all eight
  rules, and that two hosts B, written in two ways, never differ while their clocks have the same
  zero, and can differ when they do not;
- the figures of the cards for a host that makes their frames and no others: how long a verdict stays
  NO_EVAL, how far apart the starts of an alarm can lie, and what a start at exactly 0 changes;
- the rules for readings that arrive late, together or only on a change, each in a built case, with
  wrong variants of the host that the cases catch;
- when the host renews its subscription, and what the times of device clocks show, in built cases and
  on the random lists of `counting_rules_device.py`.

An alarm is a frame with yFault and yWindowValid true. All equipment here is assumed. The seeds of
the random runs are the numbers 0 to RUNS - 1, and the run prints its figures.
"""

import itertools
import json
import random
import re
import subprocess
import unittest
from bisect import bisect_right
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import yaml

from tools.lint.tests.counting_rules_device import Site, true_signal
from tools.lint.tests.counting_rules_host import Host, change, longest_gap, read, rises, streamed

ROOT = Path(__file__).resolve().parents[3]
OCE = ROOT / "target/gate/oce-tools/bin/oce"
SOURCE = ROOT / "tools/shared-text/counting-rules.yaml"
HOUR = 3600
RUNS = 50


def replay(graph: Path, inputs: list[str], rows: list[tuple]) -> tuple[list, dict[str, list]]:
    """The times and the outputs of the graph. Each row is a time and the values of the inputs."""
    lines = [",".join(["time", *inputs])]
    lines += [",".join(str(value).lower() for value in row) for row in rows]
    done = subprocess.run(
        [OCE, "replay", graph, "-", "--render", "never"],
        input="\n".join(lines) + "\n",
        capture_output=True,
        text=True,
    )
    if done.returncode:
        raise AssertionError(f"{graph}: {done.stdout[:600]}{done.stderr[:600]}")
    trace = json.loads(done.stdout)["trace"]
    outputs = {o["path"].rsplit(".", 1)[1]: o["values"] for o in trace["outputs"]}
    return trace["times"], outputs


class Rule:
    def __init__(self, fid: str, values: dict):
        self.fid, self.step, self.delay = fid, values["step"], values["delay"]
        self.wait, self.groups = values["wait"], values["groups"]
        self.mode = "mode" in self.groups
        self.thing = values["thing"]
        self.set_time = 30 if "preset" in self.groups else 0
        self.graph = ROOT / "faults" / fid.split("-")[0].lower() / fid / "graph.cxf.jsonld"
        text = self.graph.with_name("graph.oce").read_text("utf-8")
        [self.status] = re.findall(r"^(\w+) -> (?:startCount\.trigger|chg\.u)$", text, re.M)
        [limit] = re.findall(r"Integers\.GreaterThreshold\(t = (\d+)\)", text)
        self.limit = int(limit)
        # HP-0002 also reads the outdoor air. At 0 °C its mild-weather branch is silent.
        self.others = {
            name: 0 for name in re.findall(r"^in (\w+)", text, re.M) if name != self.status
        }

    def host(self, **kwargs) -> Host:
        return Host(self.step, kwargs.pop("set_time", self.set_time), drops=not self.mode, **kwargs)

    def run(self, frames: list[tuple]) -> list[tuple]:
        """(time, verdict) of each frame."""
        rows = [(time, value, *self.others.values()) for time, value in frames]
        times, out = replay(self.graph, [self.status, *self.others], rows)
        verdicts = [
            ("alarm" if fault else "quiet") if valid else "NO_EVAL"
            for fault, valid in zip(out["yFault"], out["yWindowValid"], strict=True)
        ]
        return list(zip(times, verdicts, strict=True))


RULES = {
    fid: Rule(fid, values)
    for fid, values in yaml.safe_load(SOURCE.read_text(encoding="utf-8"))["cards"].items()
}


def alarm(verdicts):
    return next((time for time, verdict in verdicts if verdict == "alarm"), None)


def apart(a, b, end, least=20) -> float:
    """For how many seconds the two hosts show different verdicts. Host A shows each change of a
    verdict only with its next reading, so a stretch of `least` seconds or less does not count."""
    times_a, times_b = [t for t, _ in a], [t for t, _ in b]
    total = since = 0
    for time in sorted({*times_a, *times_b}):
        at_a, at_b = bisect_right(times_a, time), bisect_right(times_b, time)
        if at_a and at_b and a[at_a - 1][1] != b[at_b - 1][1]:
            since = since or time
        elif since:
            total += (time - since) * (time - since > least)
            since = 0
    return total + (end - since if since else 0)


def signal(rule: Rule, events: list[float], on: float = 100) -> list[tuple]:
    """The status over time: a mode that changes at each event, or a run of `on` seconds."""
    if rule.mode:
        return [(-1, 3)] + [(t, 4 - i % 2) for i, t in enumerate(events)]
    return [(-1, False)] + [edge for t in events for edge in ((t, True), (t + on, False))]


def polled(edges: list[tuple], times) -> list[tuple]:
    starts = [t for t, _ in edges]
    return [(t, edges[bisect_right(starts, t) - 1][1]) for t in times]


def ten_seconds(end: float, first: float = 5) -> list[float]:
    """Readings at 0 and then every 10 s, never on a sample instant while `first` is not."""
    return [0.0] + [first + 10 * i for i in range(int((end - first) // 10) + 1)]


class TwoHosts(unittest.TestCase):
    """Host A, a frame for each reading, against host B, which also frames on every instant."""

    def both(self, rule: Rule, values: list[tuple], end: float):
        frames = rule.host().frames(values, end)
        self.assertEqual(frames, streamed(values, rule.step, end))
        return rule.run(values), rule.run(frames)

    def test_the_case_of_the_issue(self):
        """The mode changes every 450 s, and every sixth change is 20 s late, or 20 s early."""
        end = 24 * HOUR
        found = {}
        for fid in ("AHU-0004", "FCU-0001"):
            for shift in (20, -20):
                events = [450 * k + (shift if k % 6 == 0 else 0) for k in range(end // 450)]
                edges = signal(RULES[fid], [t for t in events if t >= 0])
                a, b = self.both(RULES[fid], polled(edges, ten_seconds(end)), end)
                found[fid, shift] = alarm(a), alarm(b), round(apart(a, b, end) / end, 3)
        print("\nfirst alarm of host A and of host B, share of the time with another verdict:")
        for case, figures in found.items():
            print(" ", *case, *figures)
        self.assertEqual(
            {case: figures[:2] for case, figures in found.items()},
            {
                ("AHU-0004", 20): (None, 6900),
                ("AHU-0004", -20): (7205, None),
                ("FCU-0001", 20): (None, 7200),
                ("FCU-0001", -20): (7205, None),
            },
        )

    def test_every_rule_has_a_case_in_which_only_one_of_the_hosts_alarms(self):
        """One event more than the limit, together just long enough for one of the two hosts."""
        begin, end = 2 * HOUR, 6 * HOUR
        for fid, rule in RULES.items():
            for only_b in (True, False):
                with self.subTest(fid, only_b=only_b):
                    edges = signal(rule, [begin + t for t in self.just_enough(rule, only_b)])
                    a, b = self.both(rule, polled(edges, ten_seconds(end)), end)
                    self.assertEqual((alarm(a) is None, alarm(b) is None), (only_b, not only_b))

    @staticmethod
    def just_enough(rule: Rule, only_b: bool) -> list[float]:
        """An event on a sample instant is read 5 s after it. Host A counts it at that instant and
        host B at the next one. An event 35 s after an instant is read late enough for both. So the
        first event leaves the hour, or the last one enters it, one sample apart on the two hosts.
        """
        window, delay = HOUR // rule.step, rule.delay // rule.step
        first, last = (0, 35) if only_b else (35, 0)
        steps = window - delay - 1 + (not only_b)
        if delay >= window:  # the same events an hour later keep the count high for longer
            steps = window - 1 + (not only_b)
        between = [
            round(steps * i / rule.limit) * rule.step + 35 for i in range(1, rule.limit)
        ]
        events = [first, *between, steps * rule.step + last]
        return events + [t + HOUR for t in events] if delay >= window else events

    def test_two_hosts_of_the_cards_with_another_zero_of_time_differ(self):
        """The same readings, on a clock that reads half a sample step more. The events are too many
        for the limit for the alarm delay and half a step more, so whether an alarm comes depends on
        where the sample instants fall. A clock that reads a whole step more changes nothing."""
        begin, end = 3 * HOUR, 9 * HOUR
        for fid, rule in RULES.items():
            half, hours = rule.step // 2, 2 if rule.delay >= HOUR else 1
            span = hours * HOUR - rule.delay - half
            silent = []
            for first in (10, 10 + half):
                with self.subTest(fid, first=first):
                    events = [begin + first + span * i // rule.limit for i in range(rule.limit + 1)]
                    events = [t + HOUR * k for k in range(hours) for t in events]
                    values = polled(signal(rule, events), [float(t) for t in range(0, end, 10)])
                    found = []
                    for ahead in (0, half, rule.step):
                        shifted = [(t + ahead, value) for t, value in values]
                        frames = rule.host().frames(shifted, end)
                        self.assertEqual(frames, streamed(shifted, rule.step, end))
                        time = alarm(rule.run(frames))
                        found.append(time and time - ahead)
                    self.assertNotEqual(found[0] is None, found[1] is None)
                    self.assertEqual(found[0], found[2])
                    silent.append(found[0] is None)
            self.assertEqual(sorted(silent), [False, True], fid)

    def test_with_every_reading_on_a_sample_instant_the_hosts_are_one(self):
        for fid, rule in RULES.items():
            with self.subTest(fid):
                end = 6 * HOUR
                times = [float(t) for t in range(0, end + 1, 60)]
                events = [t + 30.0 for t in range(0, end, 420)]
                values = polled(signal(rule, events, 200), times)
                self.assertEqual(rule.host().frames(values, end), values)

    def test_a_reading_one_sample_late(self):
        """The reading of 7200 s comes one sample later. Host A skips an instant and reads NO_EVAL.
        Host B does not, so there only the test for gaps between readings can see the pause."""
        rule, end = RULES["RTU-0001"], 5 * HOUR
        values = [(float(t), False) for t in range(0, end + 1, 60) if t != 7200]
        a, b = self.both(rule, values, end)
        silent = [t for t, verdict in a if verdict == "NO_EVAL" and t > HOUR]
        self.assertEqual((silent[0], silent[-1] + 60), (7260, 7260 + rule.wait))
        self.assertEqual({v for t, v in b if t > HOUR}, {"quiet"})

    def test_readings_that_jitter_across_the_instants(self):
        """Readings every 60 s, 1 s early and 1 s late in turn: host A is never judged."""
        rule, end = RULES["RTU-0001"], 5 * HOUR
        times = [0] + [t + (1 if t // 60 % 2 else -1) for t in range(60, end, 60)]
        values = [(float(t), False) for t in times]
        a, b = self.both(rule, values, end)
        self.assertEqual({v for t, v in a if t > HOUR + 60}, {"NO_EVAL"})
        self.assertEqual({v for t, v in b if t > HOUR + 60}, {"quiet"})

    def test_random_signals_near_the_limit(self):
        """8 h of events near the limit, readings about every 10 s. Two hosts B always agree."""
        end = 8 * HOUR

        def one(task):
            rule, seed = task
            rng = random.Random(seed)
            mean = HOUR / (rule.limit + rng.uniform(0.5, 1))
            events, t = [], rng.uniform(0, mean)
            while t < end:
                events.append(round(t, 2))
                t += rng.uniform(0.8, 1.2) * mean
            times = [0.0] + [10 * i + round(rng.uniform(-3, 3), 2) for i in range(1, end // 10)]
            values = polled(signal(rule, events), times)
            a = rule.run(values)
            b = rule.run(rule.host().frames(values, end))
            again = rule.run(streamed(values, rule.step, end))
            shares = [apart(a, b, end, least) / end for least in (0, 20)]
            return alarm(a), alarm(b), *shares, b == again

        tasks = [(rule, seed) for rule in RULES.values() for seed in range(RUNS)]
        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(one, tasks))
        print(f"\nof {RUNS} runs: with another verdict at all, with one for more than 20 s,")
        print("with an alarm on one host only; share of the time with another verdict, of the")
        print("stretches over 20 s:")
        for i, fid in enumerate(RULES):
            runs = results[i * RUNS : (i + 1) * RUNS]
            figures = (
                sum(run[2] > 0 for run in runs),
                sum(run[3] > 0 for run in runs),
                sum((a is None) != (b is None) for a, b, *_ in runs),
            )
            print(f"  {fid}", *figures, f"{sum(run[3] for run in runs) / RUNS:.2%}")
            with self.subTest(fid):
                self.assertGreater(figures[1], 0)
                self.assertEqual([run[4] for run in runs], [True] * RUNS)



class FiguresOfTheCards(unittest.TestCase):
    """The waits and spans that the cards give, on a host with a frame on every sample instant, one
    for each reading and no other. Each delay then starts and ends on an instant, so the waits need no
    addition for a host that reads faster than the sample step."""

    @staticmethod
    def quiet_readings(rule: Rule, times) -> list[tuple]:
        return [(float(t), 3 if rule.mode else False) for t in times]

    @staticmethod
    def judged(verdicts: list[tuple], since: float = 0) -> float:
        """How long after `since` the first verdict comes."""
        return next(t for t, v in verdicts if t >= since and v != "NO_EVAL") - since

    def test_how_long_a_start_and_a_lost_time_are_not_judged(self):
        """Frames start, or go on after a stop of the host, on an instant and beside one. The longest
        wait on a host of the card is the figure of the card. A host that frames each reading and not
        the instants waits up to two frame intervals more."""
        for fid, rule in RULES.items():
            step, wait = rule.step, rule.wait
            longest = {}
            for every, of_card in itertools.product((7, 29, 59), (True, False)):
                for late in (0, 1, step // 2, step - 1):
                    begin = 5 * step + late
                    values = self.quiet_readings(rule, range(begin, begin + wait + 3 * step, every))
                    first = self.quiet_readings(rule, range(0, 9000, every))
                    goes_on = 9000 + 3 * step + late
                    again = self.quiet_readings(rule, range(goes_on, goes_on + wait + step + 120, every))
                    if of_card:
                        after = rule.host().frames(first + again, again[-1][0])
                        after = [frame for frame in after if frame[0] >= goes_on]
                        values = rule.host().frames(values, values[-1][0])
                        first = rule.host().frames(first, first[-1][0])
                    else:
                        after = again
                    found = {
                        ("start", late > 0): self.judged(rule.run(values), begin),
                        ("skip", late > 0): self.judged(rule.run(first + after), goes_on),
                    }
                    for case, seconds in found.items():
                        key = (*case, of_card)
                        longest[key] = max(longest.get(key, 0), seconds)
            with self.subTest(fid):
                self.assertEqual(longest["start", False, True], wait)
                self.assertEqual(longest["start", True, True], wait + step - 1)
                self.assertEqual(longest["skip", False, True], wait)
                self.assertEqual(longest["skip", True, True], wait - 1)
                timer = max(longest["start", False, False], longest["skip", False, False])
                self.assertTrue(wait < timer < wait + 2 * 59, timer)

    def test_a_hidden_alarm_is_back_within_the_wait(self):
        """The events of each hour come close together, one more than the limit, so the count is always
        too high. A gap in the readings hides those of one hour and ends just after them. The alarm is
        back at the end of the wait of the card, and not after it."""
        for fid, rule in RULES.items():
            with self.subTest(fid):
                ends = 3 * rule.wait // rule.step * rule.step + 20
                last = ends - (5 if rule.mode else 15)
                hour = [last - 40 * i for i in range(rule.limit + 1)]
                events = sorted(t + HOUR * h for h in range(-8, 6) for t in hour)
                edges = signal(rule, [t for t in events if t > 0], 10)
                gap = max(2 * rule.delay, HOUR // 2)
                times = [t for t in range(0, ends + rule.wait + HOUR, 5) if not ends - gap <= t < ends]
                values = polled(edges, [float(t) for t in times])
                verdicts = rule.run(rule.host(set_time=0).frames(values, times[-1]))
                self.assertIn("alarm", {v for t, v in verdicts if ends - gap - HOUR < t < ends - gap})
                quiet = [t for t, v in verdicts if t >= ends and v == "quiet"]
                self.assertEqual({v for t, v in verdicts if t >= ends + rule.wait}, {"alarm"})
                self.assertGreater(quiet[-1] - ends, rule.wait - 40)

    def test_a_start_at_exactly_0_is_judged_earlier(self):
        """The same readings on three zeros. The first frame at 0 begins no wait for a skip."""
        for fid, rule in RULES.items():
            with self.subTest(fid):
                values = self.quiet_readings(rule, range(0, rule.wait + 60, 10))
                found = []
                for ahead in (0, rule.step, 2 * rule.step):
                    shifted = [(t + ahead, value) for t, value in values]
                    frames = rule.host().frames(shifted, shifted[-1][0])
                    found.append(self.judged(rule.run(frames), ahead))
                self.assertEqual(found, [HOUR, rule.wait, rule.wait])

    def test_a_start_at_exactly_0_can_alarm_alone(self):
        """One start more than the limit in the first hour, the first of them in the first minute. It
        has left the hour when the other two zeros are judged for the first time."""
        for fid in ("CHW-0009", "PMP-0004"):
            rule, end = RULES[fid], 2 * HOUR
            events = [20 + 600 * i for i in range(rule.limit + 1)]
            values = polled(signal(rule, events), [float(t) for t in range(0, end, 10)])
            found = []
            for ahead in (0, rule.step, 2 * rule.step):
                shifted = [(t + ahead, value) for t, value in values]
                verdicts = rule.run(rule.host().frames(shifted, end + ahead - 10))
                found.append([t - ahead for t, v in verdicts if v == "alarm"])
            self.assertEqual(found, [[HOUR + 10.0 * i for i in range(6)], [], []], fid)

    def test_how_far_apart_the_starts_of_an_alarm_can_lie(self):
        """The figures of the cards: an hour and the longest gap between two readings, less the seconds
        that the case needs. The old starts are each read as late as the gap allows, and the new ones
        `soon` seconds after they happen."""
        cases = (("HW-0001", 64, 1, 3661), ("CHW-0009", 120, 0, 3718), ("PMP-0004", 120, 0, 3718))
        for fid, gap, soon, spans in cases:
            rule = RULES[fid]
            with self.subTest(fid):
                high = 4 * HOUR  # the first instant with too many starts, and the number of instants
                instants = [high + i * rule.step for i in range(rule.delay // rule.step + 1)]
                each = rule.limit if len(instants) > 1 else 1
                old = [t - HOUR + 1 for t in instants[:each]]  # read just inside the hour
                # The starts between the two groups, where the delay does not need one of each kind.
                middle = [high - HOUR + 900 * i for i in range(1, rule.limit + 1 - each)]
                new = instants
                events = [t - gap + 1 for t in old] + middle + [t - soon for t in new]
                times = {t for r in old for t in (r - gap, r)} | set(new) | {t - gap for t in new}
                points = sorted({0, *times})
                for before, after in zip(points, points[1:]):
                    times |= set(range(before, after, gap))
                values = polled(signal(rule, sorted(events), 130), [float(t) for t in sorted(times)])
                self.assertLessEqual(max(b - a for (a, _), (b, _) in zip(values, values[1:])), gap)
                verdicts = rule.run(rule.host().frames(values, instants[-1]))
                self.assertEqual(verdicts[-1], (instants[-1], "alarm"))
                self.assertEqual(alarm(verdicts), instants[-1])
                near = zip(sorted(events), sorted(events)[rule.limit :])
                self.assertEqual(min(b - a for a, b in near), spans)
                card = (ROOT / "faults" / fid.split("-")[0].lower() / fid / "card.md").read_text("utf-8")
                self.assertIn(f"starts within {spans:,} s", " ".join(card.split()))


class Replayed(unittest.TestCase):
    """What the cases below share."""

    ON_FAN = "TOWER-0003"
    ON_MODE = {"AHU-0004": 7800, "FCU-0001": 7560}

    def used(self, host: Host, *messages) -> list[tuple]:
        """The readings that the host uses. The frames of the host as it runs are the same."""
        readings = host.readings(list(messages))
        end = max(m.time for m in messages)
        frames = host.frames(host.clean(readings)[0], end)
        self.assertEqual(host.live_frames(list(messages), end), frames)
        return [(r.time, r.value) for r in readings]

    def verdicts(self, rule: Rule, messages: list, end: float, **kwargs) -> list[tuple]:
        host = rule.host(**kwargs)
        return rule.run(host.frames(host.values(messages), end))

    def alarm_on(self, fid: str, host: Host, events: list, quiet: int, stamped=True):
        """The first alarm of the rule where the same messages come every 600 s. Re-reads that show
        the held value come every 30 s, but not until `quiet` seconds after the events begin."""
        rule, end = RULES[fid], 3 * HOUR
        value, begin = 3 if rule.mode else True, 600
        asks = [t for t in range(0, end, 30) if t < begin - 1 or t % 600 >= quiet]
        messages = [read(t + 1, value, asked=t if stamped else None) for t in asks]
        for t in range(begin, end, 600):
            for m in events:
                asked = None if m.asked is None else m.asked + t
                messages.append(replace(m, time=m.time + t, arrived=m.arrived + t, asked=asked))
        self.used(host, *[m for m in messages if m.arrived < 2 * begin])
        return alarm(rule.run(host.frames(host.values(messages), end)))

    def on_the_cards(self, sentence: str, group: str = "", times: int = 2):
        """The case that calls this shows the sentence. It stands in the preconditions and in the
        Host requirements of each card of the group, or `times` times."""
        for fid, rule in RULES.items():
            if not group or group in rule.groups:
                words = sentence.replace("{thing}", rule.thing)
                card = " ".join(rule.graph.with_name("card.md").read_text("utf-8").split())
                self.assertEqual(card.count(words), times, (fid, words))

    @staticmethod
    def cleaning(fid: str, delay: float, **kwargs) -> Host:
        return RULES[fid].host(set_time=30, delay=delay, **kwargs)

    @staticmethod
    def counted(seed: int, apart=None, wrong="", waits="", parts=False, **site) -> str:
        """Whether the host counts the changes of a random signal right. With `parts` they come at
        parts of a second."""
        rng = random.Random(seed)
        mode = bool(seed % 2)
        edges, end, true = true_signal(rng, mode)
        if parts:
            part = random.Random(-1 - seed)
            edges = edges[:1] + [(t + round(part.random(), 3), value) for t, value in edges[1:]]
        host = Host(60, 30, rng.choice((5, 8, 20)), drops=not mode, wrong=waits)
        messages = Site(host, **site).messages(edges, end, rng)
        host.apart, host.wrong = apart, wrong
        found = changes(host.values(messages))
        return "right" if found == true else "high" if found > true else "low"

    def count(self, runs: int, **kwargs) -> dict:
        """How often a flag and a mode count high. Nothing is lost, and none counts low."""
        found = [self.counted(seed, **kwargs) for seed in range(runs)]
        self.assertNotIn("low", found)
        high = {"flag": found[::2].count("high"), "mode": found[1::2].count("high")}
        print(f"\n  high of {runs // 2} each: {high}, {kwargs}", end="", flush=True)
        return high


class LateAndTogether(Replayed):
    """What the host uses when readings come late, together or only on a change."""

    def test_a_rule_without_cleaning_uses_no_late_reading_and_the_later_of_two(self):
        rule = RULES["RTU-0001"]
        host = rule.host(delay=20)
        late = [read(0, False), read(30, True, 50), read(60, False), read(90, True, 111)]
        self.assertEqual(self.used(host, *late), [(0, False), (30, True), (60, False)])
        self.assertEqual(host.late, 1)
        twice = [read(0, False), read(30, True, 35), read(30, False, 40)]
        self.assertEqual(self.used(host, *twice), [(0, False), (30, False)])
        self.assertEqual(host.replaced, 1)

    def test_a_read_and_a_notification_with_one_time(self):
        """Decision 1. The read is taken first, whichever of the two arrived first."""
        for answered, told in ((12, 11), (11, 12)):
            both = read(10, True, answered), change(10, False, told)
            host = Host(60, delay=5)
            self.assertEqual(self.used(host, read(0, True), *both), [(0, True), (10, False)])
            self.assertEqual(host.replaced, 1)
        # A read that differs from the held value tells of a lost change, also at the same time,
        # but not when it shows what the notification reports.
        for shown, taken in ((3, [35]), (4, []), (5, [35])):
            host = Host(60, set_time=30, drops=False)
            messages = [read(0, 3), read(10, shown), change(10, 5), change(35, 3)]
            self.used(host, *messages)
            self.assertEqual(host.clean(host.readings(messages))[1], taken)
        # Two notifications with that time: the read may show either of them.
        host = Host(60, set_time=30, drops=False)
        messages = [read(0, 3), read(10, 4), change(10, 4), change(10, 5), change(35, 3)]
        self.used(host, *messages)
        self.assertEqual(host.clean(host.readings(messages))[1], [35])
        # A notification with another time that reports the same value explains nothing.
        messages = [read(0, 3), read(10, 4), change(10, 5), change(20, 4)]
        self.used(host, *messages)
        self.assertFalse(host.readings(messages)[1].held)

    def test_the_later_arrival_would_hide_a_fault(self):
        """Decision 1 on the rule. A pump starts 6 times an hour and is off for 45 s each time. Each
        stop falls on the time of a re-read that still says on, and whose answer arrives last."""
        rule, end = RULES["PMP-0004"], 4 * HOUR
        stops = range(600, end, 600)
        messages = [read(t, True, t + 1) for t in range(0, end, 60)]
        messages += [change(t, False) for t in stops] + [change(t + 45, True) for t in stops]
        self.assertIsNotNone(alarm(self.verdicts(rule, messages, end, delay=5)))
        wrong = self.verdicts(rule, messages, end, delay=5, wrong="the later arrival stands")
        self.assertIsNone(alarm(wrong))

    def test_the_first_read(self):
        """Decision 2. The first read is asked at 4 and is answered at 6 for the time 5."""
        for time, arrived, expected in (
            (3, 3, [(5, True)]),  # an earlier time, before the answer
            (4, 7, [(5, True)]),  # an earlier time, after the answer
            (5, 5, [(5, False)]),  # the same time: after the read
            (5.5, 5.75, [(5, True), (5.5, False)]),  # a later time, before the answer
        ):
            with self.subTest(time=time):
                messages = read(5, True, 6), change(time, False, arrived)
                self.assertEqual(self.used(Host(60, delay=5), *messages), expected)

    def test_a_slow_answer_without_a_time_of_its_own(self):
        """Decision 3. Asked at 10 and stamped at 14, when it came. The off of 12 came between."""
        messages = [read(0, True), change(12, False), read(14, True, asked=10), change(50, True)]
        host = Host(60, delay=5)
        self.assertEqual(self.used(host, *messages), [(0, True), (12, False), (50, True)])
        self.assertEqual(host.replaced, 1)

    def test_a_slow_answer_would_give_a_false_alarm(self):
        """Decision 3 on the rule. A sound pump starts 3 times an hour. Each start comes while the
        host waits for the answer of a re-read, and that answer still says off."""
        rule, end = RULES["PMP-0004"], 4 * HOUR
        messages = [read(0, False)]
        for t in range(60, end, 60):  # asked 1 s before the minute, answered 1 s after it
            messages.append(read(t + 1, (t - 1) % 1200 >= 600, asked=t - 1))
        for t in range(600, end, 1200):
            messages += [change(t, True), change(t + 600, False)]
        self.assertIsNone(alarm(self.verdicts(rule, messages, end, delay=2)))
        wrong = self.verdicts(rule, messages, end, delay=2, wrong="a slow answer keeps its stamp")
        self.assertIsNotNone(alarm(wrong))

    def test_an_answer_that_shows_the_new_value_is_no_lost_change(self):
        """Decisions 1 and 3 on two rules. A sound unit starts 3 times an hour, and its flag drops
        out for 20 s in each run. Each drop comes while the host waits for the answer of a re-read,
        and that answer shows the old value, the new one, or the new one with the time of the drop.
        A host that takes the new value for a lost change leaves the dropouts in and alarms."""
        end = 6 * HOUR
        for fid in ("TOWER-0003", "HP-0002"):
            answers = ("old", True, -1), ("new", False, -1), ("timed", False, None)
            for name, value, asked in answers:
                with self.subTest(fid, answer=name):
                    messages = self.dropouts(end, value, asked)
                    host = RULES[fid].host(set_time=30, delay=5)
                    self.used(host, *messages)
                    values, taken = host.clean(host.readings(messages))
                    self.assertEqual(taken, [t + 169 for t in range(300, end, 1200)])
                    self.assertIsNone(alarm(RULES[fid].run(host.frames(values, end))))
                    host.wrong = "the new value is a lost change"
                    values, left = host.clean(host.readings(messages))
                    self.assertEqual(left, taken if name == "old" else [])
                    found = alarm(RULES[fid].run(host.frames(values, end)))
                    self.assertEqual(found is None, name == "old")

    @staticmethod
    def dropouts(end: int, value: bool, asked: int | None) -> list:
        """Runs of 320 s with a drop at 149 s, and a re-read every 60 s and around each drop."""
        messages = [read(t, t % 1200 in (360, 420, 480, 540, 600)) for t in range(0, end, 60)]
        for t in range(300, end, 1200):
            messages += [change(t, True, t + 1), change(t + 320, False, t + 321)]
            messages += [change(t + 149, False, t + 152), change(t + 169, True, t + 170)]
            if asked is None:
                messages.append(read(t + 149, value, t + 153))
            else:
                messages.append(read(t + 153, value, asked=t + 149 + asked))
        return messages

    def test_an_answer_that_overtakes_its_notification(self):
        """#533, 1, on two rules. The same sound unit, on a host that stamps on receipt. The answer
        of a re-read shows each drop 1 s before the notification of it arrives. In a second run the
        device gives the answer its time and the host stamps the notification. The old value counts
        as read up to the answer, so each dropout goes. With the text before, each one stays."""
        end = 6 * HOUR
        false_alarms = {"TOWER-0003": 3780, "HP-0002": 4500}
        for fid, false_alarm in false_alarms.items():
            for timed in (False, True):
                with self.subTest(fid, timed=timed):
                    on = (360, 420, 480, 540, 600)
                    messages = [read(t, t % 1200 in on) for t in range(0, end, 60)]
                    for t in range(300, end, 1200):
                        messages += [change(t, True), change(t + 149, False)]
                        messages += [change(t + 169, True), change(t + 320, False)]
                        messages.append(
                            read(t + 148, False, t + 150)
                            if timed
                            else read(t + 148, False, asked=t + 147)
                        )
                    host = RULES[fid].host(set_time=30, delay=5)
                    self.used(host, *messages)
                    values, taken = host.clean(host.readings(messages))
                    self.assertEqual(taken, [t + 169 for t in range(300, end, 1200)])
                    self.assertIsNone(alarm(RULES[fid].run(host.frames(values, end))))
                    host.wrong = "as merged"
                    values, taken = host.clean(host.readings(messages))
                    self.assertEqual(taken, [])
                    self.assertEqual(alarm(RULES[fid].run(host.frames(values, end))), false_alarm)

    def test_the_delivery_delay_covers_how_late_the_notification_of_an_answer_comes(self):
        """#533, 1 and 3, on two rules. The same sound unit. The device gives the answer its time,
        4 s before the notification, which the host stamps on receipt. The answer itself takes only
        2 s. A delay that covers only that gives a false alarm."""
        end = 6 * HOUR
        for fid, false_alarm in {"TOWER-0003": 3780, "HP-0002": 4500}.items():
            on = (360, 420, 480, 540, 600)
            messages = [read(t, t % 1200 in on) for t in range(0, end, 60)]
            for t in range(300, end, 1200):
                messages += [change(t, True), read(t + 145, False, t + 147), change(t + 149, False)]
                messages += [change(t + 169, True), change(t + 320, False)]
            for delay, expected in ((2, false_alarm), (3, false_alarm), (4, None), (5, None)):
                with self.subTest(fid, delay=delay):
                    host = RULES[fid].host(set_time=30, delay=delay)
                    self.used(host, *messages)
                    frames = host.frames(host.values(messages), end)
                    self.assertEqual(alarm(RULES[fid].run(frames)), expected)

    def test_how_long_a_notification_can_explain_an_answer(self):
        """#533, 1. The answer comes at 40 and the delivery delay is 5 s."""

        def explained(*others, answer=read(40, False, asked=38), **kwargs):
            host = Host(60, set_time=30, delay=5, **kwargs)
            messages = [read(0, True), answer, *others]
            self.used(host, *messages)
            return next(r.held for r in host.readings(messages) if r.time >= 40)

        self.assertTrue(explained(change(45, False)))
        self.assertFalse(explained(change(46, False)))
        self.assertTrue(explained(change(46, False), wrong="no limit"))
        self.assertFalse(explained(change(45, True)))  # it reports another value
        # The delay runs from the time of the answer, also when the answer arrives later than that.
        for arrived, expected in ((45, True), (46, False)):
            slow = read(40, False, 44)
            self.assertEqual(explained(change(43, False, arrived), answer=slow), expected)

    def test_a_notification_that_comes_before_the_answer(self):
        """#533, 1. It explains an answer only when nothing else came between: here the mode went on
        to 5, and the answer of 13 says 4 again, so the change back to 4 was lost."""
        host = Host(60, set_time=30, delay=5, drops=False)
        messages = [read(0, 3), change(11, 4), change(12, 5), read(13, 4)]
        self.used(host, *messages)
        self.assertFalse(host.readings(messages)[-1].held)
        host.wrong = "an earlier notification explains"
        self.assertTrue(host.readings(messages)[-1].held)
        # One that arrived before the question explains nothing, whatever time it carries. Nor does
        # one that arrived in the second in which the host asked.
        host = Host(60, set_time=30, delay=8, drops=False)
        for arrived, explained in ((7, False), (10, False), (11, True)):
            told = change(6, 4, arrived), change(5, 5, 12)
            messages = [read(0, 3), *told, read(13, 4, asked=10)]
            self.used(host, *messages)
            self.assertEqual(host.readings(messages)[1].held, explained)

    def test_a_return_between_an_answer_and_a_notification(self):
        """#533, 1. The notification of the old value came back between the two, so the one after it
        tells of another change, and the change that the answer shows was lost."""

        def held(*messages, set_time=30, **kwargs):
            host = Host(60, set_time=set_time, delay=20, **kwargs)
            self.used(host, *messages)
            return host.readings(list(messages))[1].held

        on, off = read(0, True), read(40, False, asked=39)
        self.assertTrue(held(on, off, change(55, False)))
        self.assertFalse(held(on, off, change(45, True), change(55, False)))
        # Equal times count in the order in which the host takes them.
        self.assertFalse(held(on, off, change(40, True), change(55, False)))
        self.assertFalse(held(on, off, change(55, True, 55), change(55, False, 56)))
        self.assertTrue(held(on, off, change(55, False, 55), change(55, True, 56)))
        self.assertFalse(held(on, read(40, False), change(40, True, 41), change(40, False, 42)))
        # One that arrives after the delay of the answer counts while the frame has not gone out.
        late = on, off, change(45, True, 64), change(55, False)
        self.assertFalse(held(*late))
        self.assertTrue(held(*late, set_time=3))  # that frame went out at 63
        # Of two, the one that arrived first decides whether the host knew in time.
        self.assertFalse(held(*late, change(48, True, 50), set_time=3))
        # One that arrived too late to be used lies between the two as well, but explains nothing.
        self.assertFalse(held(on, off, change(45, True, 66), change(55, False)))
        self.assertTrue(held(on, off, change(45, True, 66), change(55, False), set_time=5))
        self.assertFalse(held(on, read(40, False), change(40, False, 61)))
        # A third mode between the two does not matter, the old mode does. The place of the answer
        # is before the 4, because no notification up to its stamp reports the 5.
        old, answer = read(0, 3), read(13, 5, asked=10)
        for between, expected in (([], True), ([change(12, 3)], False), ([change(12, 6)], True)):
            messages = [old, change(11, 4), *between, answer, change(14, 5)]
            self.assertEqual(held(*messages, drops=False), expected)
        # A notification of the 5 that arrived too late to be used does not explain the answer, also
        # when it arrives within the delay after the stamp.
        old, first, answer = read(0, 3), change(40, 4, 45), read(50, 5, asked=35)
        for arrived, expected in ((61, True), (62, False)):
            messages = [old, first, answer, change(41, 5, arrived)]
            self.assertEqual(held(*messages, drops=False), expected)

    def test_a_return_between_the_two_would_hide_a_fault(self):
        """#533, 1, on the rule. Three times an hour a fan stops for 45 s and again for 45 s, with a
        run of 10 s between. The notification of the first stop is lost, and an answer shows it
        after 40 s. The notification of the second stop comes in time for that answer."""
        rule, end = RULES["TOWER-0003"], 3 * HOUR
        stops = range(600, end, 1200)
        messages = [
            read(t + 1, True, asked=t)
            for t in range(0, end, 30)
            if not any(stop - 1 <= t <= stop + 101 for stop in stops)
        ]
        for t in stops:
            messages += [read(t + 40, False, asked=t + 39), change(t + 45, True)]
            messages += [change(t + 55, False), change(t + 100, True)]
        host = rule.host(set_time=30, delay=20)
        self.used(host, *messages)
        self.assertEqual(alarm(rule.run(host.frames(host.values(messages), end))), 4620)
        host.wrong = "a return between is no matter"
        self.assertIsNone(alarm(rule.run(host.frames(host.values(messages), end))))

    def test_a_late_return_between_the_two_would_hide_a_fault(self):
        """#533, 1, on the rule. Six times an hour a fan stops for 45 s, and the notification of the
        stop is lost. The one of the return arrives after 21 s, 1 s too late to be used. A dropout
        of 10 s follows, and its notification comes in time for the answer of 40."""
        rule, end = RULES["TOWER-0003"], 3 * HOUR
        stops = range(600, end, 600)
        messages = [
            read(t + 1, True, asked=t)
            for t in range(0, end, 30)
            if not any(stop - 1 <= t <= stop + 66 for stop in stops)
        ]
        for t in stops:
            messages += [read(t + 40, False, asked=t + 39), change(t + 45, True, t + 66)]
            messages += [change(t + 55, False), change(t + 65, True)]
        host = rule.host(set_time=30, delay=20)
        self.used(host, *messages)
        self.assertEqual(alarm(rule.run(host.frames(host.values(messages), end))), 4620)
        host.wrong = "a return between is no matter"
        self.assertIsNone(alarm(rule.run(host.frames(host.values(messages), end))))

    def test_a_newer_re_read_between_an_answer_and_a_notification(self):
        """#533, 1. A re-read shows the old value again before the notification comes. It shows that
        the change of the answer was lost, unless the re-read overtook the return as well."""
        on, off, told = read(0, True), read(40, False, asked=39), change(55, False)

        def held(*others, first=off, set_time=30, **kwargs):
            host = Host(60, set_time=set_time, delay=20, **kwargs)
            messages = [read(0, 3) if "drops" in kwargs else on, first, *others]
            self.used(host, *messages)
            return next(r.held for r in host.readings(messages) if r.time >= 40)

        again = read(45, True, asked=44)
        self.assertFalse(held(again, told))
        # The notification of the return follows, no later than 20 s after the re-read. It counts,
        # although the off lies between the re-read and it.
        self.assertTrue(held(again, told, change(65, True)))
        self.assertFalse(held(again, told, change(65, True), wrong="every newer re-read counts"))
        self.assertFalse(held(again, told, change(66, True)))
        self.assertFalse(held(again, told, change(60, True, 81)))  # too late to be used
        # It can have arrived before the host asked. Then the re-read shows the run after the stop.
        device = change(50, False, 60), change(55, True, 56)
        self.assertTrue(held(read(61, True, asked=58), *device))
        # Newer: asked after the answer arrived, or a later time of its own.
        for between, expected in (
            (read(45, True, asked=39), True),
            (read(45, True, asked=40), True),
            (read(45, True, asked=41), False),
            (read(41, True, 45), False),
            (read(45, True, 45), False),
        ):
            self.assertEqual(held(between, told), expected)
        self.assertTrue(held(read(39, True, 45), told, first=read(40, False, 41)))
        # It lies between the two also at the place of the notification, and not after it.
        self.assertFalse(held(read(56, True, asked=54), told))
        self.assertTrue(held(read(56, True, asked=55), told))
        # So does one that is asked after the time of the notification and before it arrives. A late
        # notification does not show that such a re-read overtook the return.
        early = change(46, False, 57)
        self.assertFalse(held(read(68, True, asked=51), early))
        self.assertFalse(held(read(60, True, asked=51), early, change(47, True, 68)))
        self.assertTrue(held(read(60, True, asked=51), early, change(47, True, 67)))
        # A re-read that is answered too late counts as one without an answer.
        self.assertTrue(held(read(45, True, 66), told))
        # The host knows it at 65, 20 s after the re-read. By then the frame can be out.
        self.assertFalse(held(again, told, set_time=5))
        self.assertTrue(held(again, told, set_time=4))
        self.assertTrue(held(read(65, True, asked=50), told, set_time=4))  # it arrives after that
        # Only the value held before the answer counts, in the re-read and in what follows.
        mode = {"first": read(40, 5, asked=39), "drops": False}
        self.assertTrue(held(read(45, 4, asked=44), change(55, 5), **mode))
        self.assertFalse(held(read(45, 3, asked=44), change(55, 5), change(60, 4), **mode))
        # The answer was put at 45, before the 4. A re-read of 47 is older than its stamp of 50.
        mode["first"] = read(50, 5, asked=44)
        self.assertTrue(held(change(45, 4), read(47, 3, 52), change(55, 5), **mode))
        # Asked before the answer arrived, although after its time.
        slow = read(40, False, 44)
        self.assertTrue(held(read(46, True, asked=42), told, first=slow))
        self.assertFalse(held(read(46, True, asked=45), told, first=slow))
        # It goes before the notification of 35, so it does not lie between the two.
        slow, before = read(40, False, 41), change(35, True, 45)
        self.assertTrue(held(before, read(50, True, asked=42), told, first=slow))

    def test_the_limits_of_a_newer_re_read(self):
        """#533, 1. Each list has one reading that counts as read up to the answer, or not."""

        def held(at, *messages, **kwargs):
            host = Host(60, **kwargs)
            self.used(host, *messages)
            return next(r.held for r in host.readings(list(messages)) if r.time == at)

        # A re-read with a time of its own is newer too if the host asked it after the answer came.
        on, off = read(0, True), read(1, False, asked=0)
        for question, expected in ((1, True), (2, False)):
            again = read(1, True, 2, question=question)
            self.assertEqual(held(1, on, off, change(1, False), again, delay=1), expected)
        # The delay after the re-read runs from the stamp of 50, not from the place at 41.
        off, told = read(41, False, asked=40), change(41, False, 46)
        again, returned = read(50, True, asked=45), change(51, True, 53)
        self.assertTrue(held(41, on, off, told, again, returned, set_time=30, delay=5))
        # The host decides no earlier than the delay after the answer, here at 39. The frame for 2
        # went out at 23.
        off, told = read(19, False, asked=2), change(2, False, 22)
        self.assertTrue(held(2, on, change(2, True, 6), off, told, set_time=1, delay=20))
        # The same time is not a later one.
        old, new, told = read(0, 3), read(41, 4, asked=40), change(41, 4, 42)
        again = read(41, 3, 43, question=41)
        self.assertTrue(held(41, old, new, told, again, set_time=3, delay=2, drops=False))

    def test_a_newer_re_read_would_show_a_fault(self):
        """#533, 1, on the rule. Three times an hour a fan stops for 45 s and again for 45 s, with a
        run of 10 s between. Both notifications of the first stop are lost, and only a re-read shows
        the run. Without it the two stops would count as one."""
        rule, end = RULES["TOWER-0003"], 3 * HOUR
        host = rule.host(set_time=30, delay=20)
        messages = self.shown_again(end, spacing=1200, answered=45, back=100)
        for wrong, expected in (("", 4620), ("a newer re-read is no matter", None)):
            host.wrong = wrong
            self.used(host, *messages)
            self.assertEqual(alarm(rule.run(host.frames(host.values(messages), end))), expected)

    def test_a_lost_stop_and_a_dropout_soon_after_it(self):
        """#533, a limit that the cards name. Six times an hour a fan stops for 45 s, and both
        notifications are lost. A stop of 5 s follows, and both of its notifications come. A
        sound fan sends the same messages: it drops out from 39 to 45, nothing is lost, and the
        notifications are 16 s and 15 s late. The host counts it as sound, so there is no alarm."""
        rule, end = RULES["TOWER-0003"], 3 * HOUR
        host = rule.host(set_time=30, delay=20)
        messages = self.shown_again(end, spacing=600, answered=46, back=60)
        counts = "every newer re-read counts"
        for wrong, expected in (("", None), ("as merged", 4620), (counts, 4620)):
            host.wrong = wrong
            self.used(host, *messages)
            self.assertEqual(alarm(rule.run(host.frames(host.values(messages), end))), expected)

    @staticmethod
    def shown_again(end: int, spacing: int, answered: int, back: int) -> list:
        """An answer says off at 40 and a re-read says on again. The notification of an off comes at
        55, and that of the return at `back`."""
        stops = range(600, end, spacing)
        messages = [
            read(t + 1, True, asked=t)
            for t in range(0, end, 30)
            if not any(stop - 1 <= t <= stop + back + 1 for stop in stops)
        ]
        for t in stops:
            messages.append(read(t + 40, False, asked=t + 39))
            messages.append(read(t + answered, True, asked=t + answered - 1))
            messages += [change(t + 55, False), change(t + back, True)]
        return messages

    def test_an_answer_with_a_device_time_before_the_question(self):
        """#533, 1. A gateway returns the value of its last sample. The answer keeps that time. As
        an answer without a time it would show a start that never happened."""
        for asked, expected in ((None, []), (35, [36])):
            answer = read(25, True, 36) if asked is None else read(36, True, asked=asked)
            host = Host(60, delay=20)
            messages = [read(0, True), change(30, False), answer]
            self.assertEqual(rises(self.used(host, *messages)), expected)
        # The notification arrived before the host asked, and it is later than the answer.
        host = Host(60, set_time=30, delay=20)
        messages = [read(0, True), change(34, False), read(33, False, 36)]
        self.assertEqual(self.used(host, *messages), [(0, True), (33, False), (34, False)])
        self.assertTrue(host.readings(messages)[1].held)
        # A notification with the very time of the answer follows it and explains it too.
        messages = [read(0, True), change(33, False, 34), read(33, False, 36)]
        self.assertEqual(self.used(host, *messages), [(0, True), (33, False)])
        self.assertTrue(host.readings(messages)[1].held)

    def test_an_answer_that_overtakes_two_changes(self):
        """#533, a limit that the cards name. A sound unit makes 6 changes an hour, and passes mode
        4 for 1 s each time. The answer shows the new mode before both notifications. With a set
        time of 0 the unit alarms. With one of 30 s the 4 goes as a dropout, and half the changes
        count."""
        self.on_the_cards(
            "With a set time of 0 a sound {thing} can then alarm. With a longer set time the 4 can "
            "go as a dropout, so the count of changes can be low.",
            "mode",
        )
        end = 6 * HOUR
        for fid, false_alarm in {"AHU-0004": 6600, "FCU-0001": 7200}.items():
            messages, plain, mode = [read(0, 3)], [read(0, 3)], 3
            for t in range(300, end, 1200):
                mode = 8 - mode
                told = [change(t + 2, 4), change(t + 3, mode)]
                messages += [read(t + 1, mode, asked=t - 1), *told]
                plain += told
            for set_time, expected, count, gone in ((0, false_alarm, 54, 0), (30, None, 18, 18)):
                with self.subTest(fid, set_time=set_time):
                    host = RULES[fid].host(set_time=set_time, delay=5)
                    self.used(host, *messages)
                    values, taken = host.clean(host.readings(messages))
                    self.assertEqual((changes(values), len(taken)), (count, gone))
                    self.assertEqual(alarm(RULES[fid].run(host.frames(values, end))), expected)
                    self.assertEqual(changes(host.values(plain)), 36)

    def test_a_notification_from_before_the_question(self):
        """#533, a limit that the cards name. The off of 9 arrives at 15, and the answer to the
        question of 10 says on. The answer goes before the off, which stands until the re-read."""
        host = Host(60, set_time=30, delay=8)
        messages = [read(0, True), change(9, False, 15), read(12, True, asked=10), read(70, True)]
        self.assertEqual(self.used(host, *messages), [(0, True), (9, False), (70, True)])
        self.assertFalse(host.readings(messages)[2].held)
        # A later notification that reports the value of the answer takes it instead.
        messages = [read(0, True), change(9, False, 15), change(18, True), read(20, True, asked=10)]
        host = Host(60, set_time=30, delay=10)
        self.assertEqual(self.used(host, *messages), [(0, True), (9, False), (18, True)])
        self.assertEqual(host.order, [(0, True), (9, False), (18, True), (18, True)])

    def test_with_no_lost_message_the_host_counts_the_true_changes(self):
        """States of 60 to 200 s with dropouts of 1 to 5 s, and re-reads around each change. A flag
        always counts right. A mode does when no answer overtakes a dropout and the next change."""
        for seed in range(1200):
            rng = random.Random(seed)
            mode, stamped, timed = seed % 2, seed // 2 % 2, seed // 4 % 2
            delay, others = rng.choice((4, 8, 20)), (3, 4, 5) if mode else (True, False)
            state = 3 if mode else False
            edges, t, true = [(-1, state)], 40, 0
            for _ in range(8):
                t += rng.randint(60, 200)
                state = rng.choice([x for x in others if x != state])
                edges.append((t, state))
                true += 1
                if rng.random() < 0.7 and (mode or state):
                    t += rng.randint(60, 200)
                    edges.append((t, rng.choice([x for x in others if x != state])))
                    t += rng.randint(1, 5)
                    edges.append((t, state))
            messages, last = [read(0, edges[0][1])], 0
            for time, value in edges[1:]:
                last = max(last + 1, time + rng.randint(0, delay // 2))
                messages.append(change(last if stamped else time, value, last))
            asks = [q + rng.randint(-3, 3) for q, _ in edges[1:]] + list(range(33, t + 60, 30))
            for q in asks:
                [(time, value)] = polled(edges, [q + rng.randint(0, delay // 4)])
                arrived = time + rng.randint(0, delay // 4)
                asked = None if timed else q
                messages.append(read(time if timed else arrived, value, arrived, asked))
            with self.subTest(seed=seed):
                host = Host(60, set_time=30, delay=delay, drops=not mode)
                self.assertEqual(changes(host.values(messages)), true)

    def test_a_notification_that_comes_too_long_after_would_hide_a_fault(self):
        """#533, 1, on the rule. A fan starts 8 times an hour and is off for 32 s each time, longer
        than the set time. No notification of it comes, and an answer shows it after 20 s. A dropout
        of 8 s follows. If its notification could explain the answer 20 s later, the off time would
        count from the answer, 28 s, and go."""
        rule, end = RULES["TOWER-0003"], 3 * HOUR
        stops = range(610, end, 450)
        messages = [read(0, True)]
        for t in range(30, end, 30):
            if not any(stop - 1 <= t <= stop + 48 for stop in stops):
                messages.append(read(t + 1, True, asked=t))
        for t in stops:
            messages += [read(t + 20, False, asked=t + 19)]
            messages += [change(t + 40, False), change(t + 48, True)]
        host = rule.host(set_time=30, delay=5)
        self.used(host, *messages)
        self.assertIsNotNone(alarm(rule.run(host.frames(host.values(messages), end))))
        host.wrong = "no limit"
        self.assertIsNone(alarm(rule.run(host.frames(host.values(messages), end))))

    def test_a_mode_that_changes_twice_while_the_host_waits(self):
        """#533, 2. The mode goes 3, 4, 5, and the answer without a time says 5."""
        messages = [read(0, 3), change(11, 4), change(12, 5), read(13, 5, asked=10), change(35, 3)]
        host = Host(60, set_time=30, delay=5, drops=False)
        self.used(host, *messages)
        self.assertEqual(host.clean(host.readings(messages))[1], [35])
        self.assertEqual([value for _, value in host.order], [3, 4, 5, 5, 3])
        host.wrong = "the first notification of all"
        host.readings(messages)
        self.assertEqual([value for _, value in host.order], [3, 5, 4, 5, 3])
        host.wrong = "as merged"
        self.assertEqual(host.clean(host.readings(messages))[1], [])

    def test_an_answer_goes_before_the_first_of_two_notifications_with_its_value(self):
        """#533, 2. The mode goes 3, 4, 5, 4, and the answer without a time says 4. At a start, the
        place before the last 4 would leave out two changes."""
        told = change(11, 4), change(12, 5), change(13, 4)
        host = Host(60, delay=5, drops=False)
        self.used(host, read(0, 3), *told, read(14, 4, asked=10))
        self.assertEqual(host.order, [(0, 3), (11, 4), (11, 4), (12, 5), (13, 4)])
        self.assertEqual(
            self.used(host, *told, read(14, 4, asked=10)), [(11, 4), (12, 5), (13, 4)]
        )

    def test_a_mode_that_changes_twice_would_give_a_false_alarm(self):
        """#533, 2, on two rules. A sound unit stays in mode 3. Three times an hour the signal shows
        4, then 5, and is back after 20 s. A re-read is asked just before and answered with 5."""
        end = 6 * HOUR
        for fid in ("AHU-0004", "FCU-0001"):
            with self.subTest(fid):
                messages = [read(t, 3) for t in range(0, end, 60)]
                for t in range(645, end, 1200):
                    messages += [change(t, 4), change(t + 1, 5), change(t + 20, 3)]
                    messages.append(read(t + 2, 5, asked=t - 1))
                host = RULES[fid].host(delay=5)
                self.used(host, *messages)
                self.assertIsNone(alarm(RULES[fid].run(host.frames(host.values(messages), end))))
                host.wrong = "as merged"
                verdicts = RULES[fid].run(host.frames(host.values(messages), end))
                self.assertIsNotNone(alarm(verdicts))

    def test_an_answer_whose_value_no_notification_reports(self):
        """#533, 2. The time stays that of the first notification after the question."""
        for shown, later, held in (
            (6, [], False),  # a value that nothing reports: a lost change
            (3, [], True),  # the older value
            (3, [change(40, 3)], True),  # the older value, and the mode returns later
            (5, [change(17, 5)], True),  # the answer overtook the second change
            (5, [change(19, 5)], False),  # too late to explain it
        ):
            with self.subTest(shown=shown, later=later):
                messages = [read(0, 3), change(11, 4), read(13, shown, asked=10), *later]
                host = Host(60, set_time=30, delay=5, drops=False)
                self.used(host, *messages)
                self.assertEqual(host.order[1:3], [(11, shown), (11, 4)])
                self.assertEqual(host.readings(messages)[1].held, held)

    def test_a_live_host_waits_before_it_calls_an_answer_a_lost_change(self):
        """#533, 1. The answer of 30 says 5 and goes to the time 11. The frame for 11 goes out at 41
        and the notification of 5 comes at 45, in time for the answer. A host that did not wait for
        it would leave in the frame a state that a replay takes out."""
        messages = [read(0, 3), change(11, 4), read(15, 3), read(30, 5, asked=10), change(45, 5)]
        host = Host(20, set_time=10, delay=20, drops=False)
        self.used(host, *messages)
        host.wrong = "a lost change at once"
        frames = host.frames(host.values(messages), 45)
        self.assertNotEqual(host.live_frames(messages, 45), frames)

    def test_the_first_read_without_a_time_of_its_own(self):
        """#533, 2, at a start. The answer goes before the notification that reports its value, so
        an earlier one is not used. If that one is out in a frame by then, the frame stays."""
        for arrived, expected in ((9, [(9, 5)]), (13, [(9, 5)]), (14, [(5, 4), (9, 5)])):
            with self.subTest(arrived=arrived):
                messages = [change(5, 4), change(9, 5, arrived), read(10, 5, asked=4)]
                self.assertEqual(self.used(Host(60, delay=8, drops=False), *messages), expected)
        # A stamp that is the time of the notification is not earlier, so the answer matches it.
        messages = [change(5, 4), change(10, 5), read(10, 5, asked=4)]
        self.assertEqual(self.used(Host(60, delay=8, drops=False), *messages), [(10, 5)])
        # No frame goes out before the first answer. The frame for 1 is due at 9, and the answer
        # comes at 12. By then the host knows the 5, so the 4 is not used.
        messages = [change(1, 4, 5), change(9, 5, 11), read(12, 5, asked=4)]
        self.assertEqual(self.used(Host(60, delay=8, drops=False), *messages), [(9, 5)])

    def test_an_answer_without_a_time_that_comes_too_late(self):
        """#533, 3. Asked at 4800 and answered with a delivery delay of 5 s. An answer after 6 s is
        no reading, so a quiet result does not count until the wait is over."""
        rule, end, limit = RULES["RTU-0001"], 9420, 45
        for wrong, answered, expected in (
            ("", 4805, True),
            ("", 4806, False),
            ("a slow answer is never late", 4806, True),
        ):
            with self.subTest(wrong, answered=answered):
                messages = [read(t + 1, False, asked=t) for t in range(0, end, 30) if t != 4800]
                messages.append(read(answered, False, asked=4800))
                host = rule.host(delay=5, wrong=wrong)
                self.used(host, *messages)
                self.assertEqual(host.late, 0 if expected else 1)
                verdicts = dict(rule.run(host.frames(host.values(messages), end)))
                self.assertEqual(verdicts[4860], "quiet")
                readings = host.readings(messages)
                self.assertEqual(judged(rule, readings, 4860, limit), expected)
                self.assertTrue(judged(rule, readings, 4831 + rule.wait, limit))

    def test_a_delivery_delay_of_0_leaves_out_every_answer_without_a_time(self):
        """#533, 3. There is no first reading then, so the verdict stays NO_EVAL."""
        messages = [read(t + 1, False, asked=t) for t in range(0, HOUR, 30)] + [change(900, True)]
        host = Host(60)
        self.assertEqual((self.used(host, *messages), host.late), ([], HOUR // 30))
        self.assertEqual(len(self.used(Host(60, delay=1), *messages)), HOUR // 30 + 1)

    def test_a_value_that_the_host_only_polls_is_timed_by_the_stamp(self):
        """#533, 3. The answers have no time, come 1 s after the question, and the delivery delay is
        0. Where the device also sends the value on a change, each one is late and there is no
        reading. Where the host only polls, each one is a reading and the rule is judged."""
        rule, end = RULES["RTU-0001"], 2 * HOUR
        answers = [read(t + 1, False, asked=t) for t in range(0, end, 30)]
        stamped = [read(t + 1, False) for t in range(0, end, 30)]
        self.assertEqual(self.used(rule.host(), *answers), [])
        host = rule.host(polled=True)
        readings = self.used(host, *answers)
        self.assertEqual((len(readings), host.late), (len(answers), 0))
        self.assertEqual(readings, self.used(rule.host(), *stamped))
        verdicts = rule.run(host.frames(host.values(answers), end))
        self.assertEqual({v for t, v in verdicts if t > rule.wait + rule.step}, {"quiet"})

    def test_a_read_that_is_answered_too_late(self):
        """Decision 4. The answer for 30 arrives at 50 with a delivery delay of 5 s."""
        in_time, too_late, none = read(30, True, 34), read(30, True, 50), read(30, None)
        untimed = read(100, True, asked=30)  # its gap runs from the question too
        for answer, taken in ((in_time, [55]), (too_late, []), (none, []), (untimed, [])):
            host = Host(60, set_time=30, delay=5)
            off = change(30 + (answer is untimed), False, 32)
            messages = [read(0, True), answer, off, change(55, True)]
            self.used(host, *messages)
            self.assertEqual(host.clean(host.readings(messages))[1], taken)
        gaps = [
            longest_gap(Host(60, delay=5).readings([read(0, True), answer, change(60, False)]))
            for answer in (in_time, too_late, none)
        ]
        self.assertEqual(gaps, [30, 60, 60])

    def test_a_late_notification_with_the_time_of_a_read(self):
        """The read of 100 says on, and the off of 100 arrives too late to be used. The read counts
        first, so the on is known to be old from there. The gap runs from 100 to the off of 121."""
        late, others = change(100, False, 114), (change(121, False), change(137, True))
        messages = [read(0, True), read(100, True), late, *others]
        host = Host(60, set_time=30, delay=5)
        self.used(host, *messages)
        self.assertEqual(host.clean(host.readings(messages))[1], [])
        self.assertEqual(longest_gap(host.readings(messages)[1:]), 21)
        host.wrong = "as merged"  # the dropout of 121 to 137 went
        self.assertEqual(host.clean(host.readings(messages))[1], [137])
        # The frame for 121 goes out at 156. What the host learns later does not change it.
        for arrived, taken in ((156, []), (157, [137])):
            messages = [read(0, True), read(100, True), change(100, False, arrived), *others]
            host = Host(60, set_time=30, delay=5)
            self.used(host, *messages)
            self.assertEqual(host.clean(host.readings(messages))[1], taken)

    def test_a_frame_that_has_gone_out_stays(self):
        """Decision 5. The re-read of two hours has no answer. The off of 7190 arrives 40 s after
        its time, with a delivery delay of 20 s, and the host reads again at once."""
        rule, end, limit = RULES["RTU-0001"], 5 * HOUR, 45
        before = [read(t, True, t + 1) for t in range(0, 7200, 30)] + [read(7200, None)]
        after = [read(t, False, t + 1) for t in range(7260, end, 30)]
        lost = [change(7190, False, 7230), read(7230, False)]
        host = rule.host(delay=20)
        known = before + lost + after
        readings = host.readings(known)
        frames = host.frames(host.values(known), end)
        self.assertEqual(host.live_frames(known, end), frames)
        # What had gone out when the off arrived is the same as if it had never been sent.
        never = host.frames(host.values(before + after), end)
        gone = [f for f in never if f[0] + 20 < 7230]
        self.assertEqual(frames[: len(gone)], gone)
        # The gap makes a later quiet result NO_EVAL, although the rule itself is valid and quiet.
        self.assertEqual(longest_gap(readings), 60)
        self.assertEqual({v for t, v in rule.run(frames) if t > HOUR}, {"quiet"})
        shown = [judged(rule, readings, t, limit) for t in (7170, 7230, 7230 + rule.wait)]
        self.assertEqual(shown, [True, False, True])

    def test_the_notice_shows_wherever_an_alarm_would_count(self):
        """Decision 6. HP-0002 with 3 defrosts an hour, each broken off for 10 s: 6 before the
        cleaning and 3 after it. The site has not entered its times, so no quiet result counts."""
        rule, end = RULES["HP-0002"], 8 * HOUR
        edges = [(-1, False)]
        for t in range(500, end, 1200):
            edges += [(t, True), (t + 200, False), (t + 210, True), (t + 500, False)]
        times = [t for t in ten_seconds(end) if not 14400 < t < 14720]  # a gap of 320 s
        readings = rule.host().readings([read(t, v) for t, v in polled(edges, times)])
        # 14395 is the last reading before the gap, so an alarm would be NO_EVAL from 14695 on.
        self.assertEqual(
            self.notices(rule, readings, end, 300),
            [t for t in range(3600, end + 1, 300) if t <= 14695 or t >= 14725 + rule.wait],
        )
        # A wrong host whose notice follows the quiet result: no limit is entered, so none shows.
        self.assertEqual(self.notices(rule, readings, end, 0), [])

    def test_the_hour_of_the_notice(self):
        """Decision 7. The flag goes on at 10, 800, 1600, 2400 and 3601 s, and 2400 s ends a dropout
        of 10 s. A sliding hour holds 5 changes, no hour that the rule counts more than 4."""
        rule, end = RULES["HP-0002"], 7200
        runs = (10, 300), (800, 1100), (1600, 2390), (2400, 2700), (3601, 3900)
        messages = [read(0, False)]
        for on, off in runs:
            messages += [change(on, True), change(off, False)]
        messages += [read(t, any(on <= t < off for on, off in runs)) for t in range(60, end, 60)]
        readings = rule.host().readings(messages)
        self.assertEqual(self.notices(rule, readings, end, 300), [])
        raw = rises([(r.time, r.value) for r in readings])
        self.assertEqual(raw, [10, 800, 1600, 2400, 3601])
        self.assertEqual(in_the_hour(raw, 3601), 5)  # a wrong host with a sliding hour

    def notices(self, rule: Rule, readings: list, end: float, limit: float) -> list[int]:
        """The sample instants at which the host shows the notice, where `limit` is the longest gap
        between readings that the verdict which the notice follows allows."""
        host = rule.host()
        values, taken = host.clean(readings)
        raw, cleaned = rises([(r.time, r.value) for r in readings]), rises(values)
        self.assertEqual(sorted(cleaned + taken), raw)
        verdicts = dict(rule.run(host.frames(values, end)))
        self.assertNotIn("alarm", verdicts.values())
        return [
            t
            for t in range(0, end + 1, rule.step)
            if in_the_hour(raw, t) > rule.limit >= in_the_hour(cleaned, t)
            and verdicts[t] != "NO_EVAL"
            and judged(rule, readings, t, limit)
        ]

    def test_the_host_as_it_runs_gives_the_same_frames(self):
        """Random messages: late, together, repeated, without an answer or without a time."""
        for seed in range(3000):
            rng = random.Random(seed)
            delay, drops = rng.choice((0, 5, 20)), rng.random() < 0.5
            host = Host(20, set_time=rng.choice((0, 10, 30)), delay=delay, drops=drops)
            messages, t = [], 0
            for _ in range(rng.randint(2, 12)):
                t += rng.choice((0, 1, 2, 5, 10, 30))
                value = rng.choice((True, False) if drops else (3, 4, 5))
                slow = rng.randint(0, delay) + (rng.random() < 0.15) * rng.randint(1, 40)
                kind = rng.randrange(20)
                if kind < 9:
                    messages.append(change(t, value, t + slow))
                elif kind < 16:
                    messages.append(read(t, value if kind > 10 else None, t + slow * (kind > 10)))
                else:
                    wait = rng.randint(0, max(6, delay + 3))
                    messages.append(read(t + wait, value, asked=t))
            clocks = random.Random(-1 - seed)
            host.apart = clocks.choice((None, 0, 3))
            messages = [replace(m, device=m.change and clocks.random() < 0.7) for m in messages]
            if any(not m.change and m.value is not None for m in messages):
                with self.subTest(seed=seed):
                    self.used(host, *messages)


class RenewalsAndDeviceTimes(Replayed):
    """#541. When a host renews its subscription, and what the times of device clocks show."""

    def test_a_renewal_at_once_would_hide_a_stop(self):
        """Six times an hour a unit leaves its state for 45 s, and the notification of that is lost.
        A re-read shows it after 20 s, and the host renews the subscription. A renewal at once
        brings a notification that explains the answer. So does one in the last second of the
        delay. After the delay it explains nothing, and the gap shows."""
        self.on_the_cards(
            "After an answer that differs from the held value, the host does not renew the "
            "subscription until the delivery delay after the arrival of that answer is over."
        )
        self.on_the_cards(
            "The device answers a renewal with a notification of its value, and one that comes "
            "before that can explain an answer for which the notification of the change was lost.",
            times=1,
        )
        cases = {self.ON_FAN: (4620, False, True), "AHU-0004": (7800, 5, 3), "FCU-0001": (7560, 5, 3)}
        early = "renews at once", "renews as the delay ends"
        for fid, (expected, other, back) in cases.items():
            for wrong in ("", *early):
                host = self.cleaning(fid, 5, wrong=wrong)
                answer = read(20, other, asked=19)
                events = [answer, change(host.renews_at(answer), other), change(45, back)]
                found = self.alarm_on(fid, host, events, 60)
                self.assertEqual(found, None if wrong else expected, (fid, wrong))
        # The four rules without a cleaning count the stop in both cases. The host sees the gap.
        for wrong, held in (("", False), *((wrong, True) for wrong in early)):
            host = Host(60, delay=5, wrong=wrong)
            answer = read(20, False, asked=19)
            messages = [read(0, True), answer, change(host.renews_at(answer), False)]
            self.used(host, *messages)
            self.assertEqual(host.readings(messages)[1].held, held)

    def test_when_the_host_may_renew(self):
        """The delay runs from the arrival of the answer, also where the answer has its own time."""
        host = Host(60, delay=5)
        self.assertEqual(host.renews_at(read(20, False, asked=19)), 26)
        self.assertEqual(host.renews_at(read(20, False, 23)), 29)
        host.wrong = "waits from the time of the answer"
        self.assertEqual(host.renews_at(read(20, False, 23)), 26)

    def test_a_host_that_waits_counts_a_sound_unit_right(self):
        """Random lists with nothing lost. The device sends one notification for a change and a
        renewal, or both. Where the site has confirmed what the device times are, a renewal at once
        counts sound units high, because the change then has the time of the renewal."""
        none = {"flag": 0, "mode": 0}
        for one in (True, False):
            for stamps in (True, False):
                found = self.count(400, stamps=stamps, renews=True, one_for_both=one)
                self.assertEqual(found, none)
        site = {"stamps": False, "renews": True, "one_for_both": True, "apart": 0}
        self.assertEqual(self.count(400, **site), none)
        early = self.count(400, waits="renews at once", **site)
        self.assertTrue(early["flag"] and early["mode"], early)

    def test_periodic_renewals(self):
        """The host waits after an answer, and also renews every 60 s. Whether a periodic renewal
        waits too changes little on random lists. In one built case it makes a sound unit count
        high: the answer overtakes the notifications of two changes, and the repeat of a periodic
        renewal comes just before them. The count is also high without any renewal."""
        site = {"renews": True, "one_for_both": True, "every": 60}
        for waits, expected in ((True, {"flag": 0, "mode": 1}), (False, {"flag": 0, "mode": 2})):
            self.assertEqual(self.count(400, periodic_waits=waits, **site), expected)
            found = self.count(400, periodic_waits=waits, stamps=False, **site)
            self.assertEqual(found, {"flag": 0, "mode": 0})
        host = Host(60, set_time=30, delay=20, drops=False)
        messages = [read(0, 3), change(28, 5), read(29, 4, asked=27)]
        overtaken = [change(33, 3), change(34, 4)]
        for repeat, expected in (([change(33, 4)], 1), ([], 3)):
            self.used(host, *messages, *repeat, *overtaken)
            self.assertEqual(changes(host.values([*messages, *repeat, *overtaken])), expected)

    def test_a_third_mode_between(self):
        """A mode of 45 s and more comes every 10 minutes, and the notification of the change to it
        is lost. The answer shows it at 40, and the device then sends 4, 5 and 3. The 5 of 55 would
        explain the answer. It does not where the site has confirmed the times and it is later by
        more than the clocks can differ. Without the confirmation the change stays hidden."""
        self.on_the_cards(
            "Where the site has confirmed that answers and notifications both carry the time of a "
            "device clock, that a notification of a change carries the time at which the value "
            "changed, and by how much these clocks can differ at most, a notification whose time is "
            "later than that of the answer by more than this difference explains nothing."
        )
        self.on_the_cards(
            "Without it such a notification can explain the answer. A change can then stay hidden "
            "where a third mode comes between: the notification of the change to 5 is lost, the "
            "answer shows 5, and the notifications of 4, of 5 and of 3 follow.",
            "mode",
        )
        events = [read(40, 5, 41)]
        events += [change(t, value, t + 3, device=True) for t, value in ((45, 4), (55, 5), (65, 3))]
        for fid, expected in self.ON_MODE.items():
            for apart, found in ((None, None), (0, expected), (14, expected), (15, None)):
                host = self.cleaning(fid, 20, apart=apart)
                self.assertEqual(self.alarm_on(fid, host, events, 85, stamped=False), found)
            stamped = [events[0], change(45, 4), change(55, 5), change(65, 3)]
            host = self.cleaning(fid, 20, apart=0)
            self.assertIsNone(self.alarm_on(fid, host, stamped, 85, stamped=False))

    def test_times_that_would_give_a_false_alarm(self):
        """A sound fan drops out for 3 s six times an hour, at 19 or 20. Each case has times that do
        not show the order of the answer and the change."""
        self.on_the_cards("The host's own stamp is never such a time.")
        device = {"device": True}
        off, on = read(20, False), read(20, False, asked=19)
        ahead = [change(22, False, 21, **device), change(25, True, 23, **device)]
        noticed = [change(21, False, **device), change(23, True, **device)]
        stamps = [change(21, False), change(24, True)]
        cases = (
            # The clock of the notifications is 3 s ahead, and the site has confirmed so much.
            ([off, *ahead], 3, "clocks never differ"),
            # The device puts the time on the notification at which it noticed the change.
            ([off, *noticed], None, "not confirmed"),
            # The answer has the host's stamp, or the notification, or both.
            ([on, *ahead], 0, "a stamp is a time"),
            ([off, *stamps], 0, "a stamp is a time"),
            ([on, *stamps], 0, "a stamp is a time"),
        )
        for events, apart, wrong in cases:
            stamped = events[0].asked is not None
            for name, expected in (("", None), (wrong, 4620)):
                host = self.cleaning(self.ON_FAN, 5, apart=apart, wrong=name)
                found = self.alarm_on(self.ON_FAN, host, events, 50, stamped)
                self.assertEqual(found, expected, (events, name))

    def test_what_the_confirmation_has_to_cover(self):
        """The same sound fan at a site that has confirmed what is not so: how far the clocks can
        differ, that a notification has the time of the change, and that one for a renewal has it
        too, where the device sends no other for the change."""
        self.on_the_cards(
            "The confirmation has to hold for every notification that can report a change, also for "
            "one that the device sends for a renewal, where no other one reports the change."
        )
        cases = {
            "3 s ahead": (2, change(23, False, 21, device=True), 3),
            "the time when it was noticed": (0, change(21, False, device=True), 0),
            "the time of a periodic renewal": (0, change(21, False, 22, device=True), 0),
        }
        for name, (apart, told, ahead) in cases.items():
            events = [read(20, False), told, change(23 + ahead, True, 23, device=True)]
            for confirmed, expected in ((None, None), (apart, 4620)):
                host = self.cleaning(self.ON_FAN, 5, apart=confirmed)
                found = self.alarm_on(self.ON_FAN, host, events, 50, stamped=False)
                self.assertEqual(found, expected, name)

    def test_the_time_of_an_answer(self):
        """The same sound fan. The device puts a time on the answer that is earlier than the
        reading, or cuts it, or rounds that of the notification up, and the change comes between.
        The site has to add all that to the difference of the clocks. Each case has differences
        that are too small, and one that is enough."""
        self.on_the_cards(
            "The time of an answer has to be the time at which the device read the value. If it can "
            "be earlier, or if a time is cut or rounded, that is added to the difference."
        )
        # The times of the answer, of "off" and of "on", then the differences.
        cases = {
            "0.5 s early": ((19.5, 20, 23), (0, 0.4), 0.5),
            "cut, read at 20.5 after the change at 20.4": ((20, 20.4, 23.4), (0, 0.3), 1),
            "exact, the change at 20.5 rounded up": ((20.6, 21, 24), (0, 0.3), 0.4),
            "5 s early, the other clock 3 s ahead": ((15, 23, 26), (3, 5, 7.9), 8),
            "2.5 s early, then cut, and 3 s ahead": ((17, 23.3, 26.3), (3, 3.5, 5.5), 6.5),
        }
        for name, ((answer, off, on), too_small, enough) in cases.items():
            events = [read(answer, False, 21), change(off, False, 22, device=True)]
            events.append(change(on, True, 24, device=True))
            for apart in (None, *too_small, enough):
                host = self.cleaning(self.ON_FAN, 8, apart=apart)
                found = self.alarm_on(self.ON_FAN, host, events, 50, stamped=False)
                self.assertEqual(found, 4620 if apart in too_small else None, (name, apart))
        # Random lists with nothing lost, and by how much the times can be wrong.
        for wrong, times in (
            (5, {"answered": "taken up"}),
            (1, {"cut": True, "parts": True}),
            (0.5, {"rounded": "nearest", "parts": True}),
        ):
            for ahead in (0, 3):
                site = {"stamps": False, "ahead": ahead, **times}
                before = self.count(400, **site)
                self.assertEqual(self.count(400, apart=ahead + wrong, **site), before)
                high = self.count(400, apart=ahead, **site)
                self.assertTrue(high["flag"] > before["flag"] and high["mode"] > before["mode"])

    def test_clocks_that_differ_on_random_lists(self):
        """Nothing is lost. A confirmation that holds changes no count."""
        for ahead in (0, 3):
            site = {"stamps": False, "ahead": ahead}
            confirmed = self.count(400, apart=ahead, **site)
            self.assertEqual(confirmed, {"flag": 0, "mode": 0})
        for wrong, site in (
            ("clocks never differ", {"stamps": False, "ahead": 3, "apart": 3}),
            ("a stamp is a time", {"stamps": True, "apart": 0}),
        ):
            high = self.count(400, wrong=wrong, **site)
            self.assertTrue(high["flag"] and high["mode"], high)
        noticed = {"stamps": False, "notices_late": 2}
        before, high = self.count(400, **noticed), self.count(400, wrong="not confirmed", **noticed)
        self.assertTrue(high["flag"] > before["flag"] and high["mode"] > before["mode"], high)

    def test_the_stops_that_stay_hidden(self):
        """Limits that the cards name. Six times an hour a unit leaves its state for 45 s and the
        notification of that is lost. A sound unit can send the same messages. The four rules
        without a cleaning count the stop, and the host does not see that a change was lost."""
        for group, hidden, shown in (
            ("flag", "A stop whose notification is lost", "stop"),
            ("mode", "A change whose notification is lost", "change"),
            ("raw", "The loss of the notification of a stop", "stop"),
        ):
            self.on_the_cards(
                f"{hidden} can stay hidden also where the host renewed the subscription shortly "
                "before the answer, where the device repeats the value by itself and the host "
                "stamps the notifications, even if the host never renews, and where only the "
                f"notification of a periodic renewal shows the {shown}.",
                group,
            )

        def cases(off, on):
            answer, back = read(20, off, asked=19), change(45, on)
            return {
                "a renewal shortly before the answer": [change(19, off), answer, back],
                "the device repeats the value by itself": [answer, change(21, off), back],
                "only a periodic renewal shows it": [change(21, off), back],
            }

        for fid in (self.ON_FAN, *self.ON_MODE):
            for name, events in cases(*((5, 3) if RULES[fid].mode else (False, True))).items():
                found = self.alarm_on(fid, self.cleaning(fid, 5), events, 60)
                self.assertIsNone(found, (fid, name))
        for name, events in cases(False, True).items():
            messages = [read(0, True), *events]
            self.used(Host(60, delay=5), *messages)
            self.assertTrue(Host(60, delay=5).readings(messages)[1].held, name)
        # With the times of a device clock that the site has confirmed, the repeat hides nothing.
        self.on_the_cards("Without it such a notification can explain the answer.")
        events = [read(20, False), change(21, False, device=True), change(45, True, device=True)]
        for apart, expected in ((None, None), (0, 4620)):
            host = self.cleaning(self.ON_FAN, 5, apart=apart)
            found = self.alarm_on(self.ON_FAN, host, events, 60, stamped=False)
            self.assertEqual(found, expected)

    def test_a_renewal_whose_notification_comes_between(self):
        """What the host does today, and did before #533. Nothing is lost, and the host stamps what
        arrives. A sound fan drops out from 20 to 23, and the answer shows it before the
        notifications. A renewal reports "on" between the two: the device answered it after the
        dropout and before the changes that wait to be sent, or it answered before the dropout and
        the answer of the read overtook that too. The messages are the same."""
        answer, told = read(21, False, asked=20), [change(28, False), change(29, True)]
        for wrong, without in (("", None), ("as merged", 4620)):
            for renewal, expected in (([change(25, True)], 4620), ([], without)):
                host = self.cleaning(self.ON_FAN, 20, wrong=wrong)
                events = [answer, *renewal, *told]
                self.assertEqual(self.alarm_on(self.ON_FAN, host, events, 60), expected)
        # Random lists with a periodic renewal every 60 s: one of each kind.
        site = {"renews": True, "every": 60, "periodic_waits": False}
        for seed, in_order in ((894, "right"), (532, "high")):
            self.assertEqual(self.counted(seed), "right")
            self.assertEqual(self.counted(seed, **site), "high")
            self.assertEqual(self.counted(seed, overtakes=False, **site), in_order)

    def test_a_stop_that_is_surely_counted(self):
        """A limit that the cards name, with nothing lost and stamps on receipt. The case of the
        cards: a stop of 45 s, a delay of 20 s and a set time of 30 s. The stop goes as a dropout."""
        cleaned = "the set time plus the delivery delay."
        for group, what, longer in (
            ("flag", "stop", cleaned),
            ("mode", "state", cleaned),
            ("raw", "stop", "the delivery delay."),
        ):
            self.on_the_cards(
                f"With nothing lost, and with stamps on receipt, a real {what} is surely counted "
                f"only if it is longer than {longer}",
                group,
            )
        events = [read(17, False, asked=8), change(18, False), read(47, True, asked=44)]
        host = self.cleaning(self.ON_FAN, 20)
        self.assertIsNone(self.alarm_on(self.ON_FAN, host, [*events, change(64, True)], 75))
        exact = [change(0, False), change(45, True)]
        host = self.cleaning(self.ON_FAN, 0)
        self.assertEqual(self.alarm_on(self.ON_FAN, host, exact, 75, stamped=False), 4620)
        # The notification of the stop comes as late as it can, and that of the return at once.
        for set_time, delay in ((30, 20), (30, 5), (10, 20), (0, 20), (0, 5)):
            host = Host(60, set_time, delay)
            for longer, expected in ((0, 0), (1, 2)):
                stop = [change(delay, False), change(set_time + delay + longer, True)]
                self.used(host, read(-60, True), *stop)
                self.assertEqual(changes(host.values([read(-60, True), *stop])), expected)

    def test_every_longer_stop_is_counted(self):
        """Random stops around that length, with each message as early or late as it can come."""
        found = {True: [], False: []}
        for seed in range(4000):
            rng = random.Random(seed)
            set_time, delay, mode = rng.choice((0, 10, 30)), rng.choice((5, 20)), rng.random() < 0.5
            base, other = (3, 5) if mode else (True, False)
            length = max(1, set_time + delay + rng.randint(-6, 6))
            edges = [(-100, base), (0, other), (length, rng.choice((3, 4)) if mode else base)]
            told = [t + rng.choice((0, delay, rng.randint(0, delay))) for t in (0, length)]
            told[1] = max(told)
            messages = [read(-60, base, asked=-61)]
            messages += [change(at, value) for at, (_, value) in zip(told, edges[1:])]
            near = [0, 0, length, length]
            asks = [t + rng.randint(-delay, 3) for t in near] + [length + 2 * delay + 5]
            for asked in sorted(asks):
                taken = rng.choice((asked, asked + rng.randint(0, delay)))
                [(_, value)] = polled(edges, [taken])
                messages.append(read(rng.randint(taken, asked + delay), value, asked=asked))
            host = Host(60, set_time, delay, drops=not mode)
            found[length > set_time + delay].append(changes(host.values(messages)) >= 2)
        self.assertNotIn(False, found[True])
        self.assertIn(False, found[False])


class SoundUnitsThatCountWrong(Replayed):
    """#572. Nothing is lost, and the unit is sound. The cards name each of these cases."""

    OFF, ON = {"value": False, "device": True}, {"value": True, "device": True}

    def alarm_of(
        self, rule: Rule, dropout: list, stop: list, delay=5, stamped=False, apart=None, quiet=60
    ):
        """The first alarm of a sound unit. `dropout` holds what arrives around a dropout that begins
        about 20 s after the cycle, and `stop` what arrives around a stop of 180 s. A rule without a
        cleaning gets the stop, so often that twice as many are too many for it. The others get the
        dropout, HP-0002 inside a defrost. A mode is 3 for on and 5 for off. The re-reads go on
        `quiet` seconds after the cycle begins."""
        begin, end, base, every = 600, 3 * HOUR, True, 600
        events = dropout
        if "raw" in rule.groups:
            events, every, quiet = stop, HOUR // (rule.limit // 2 + 1), 230
        elif rule.fid == "HP-0002":
            base, every, quiet = False, 1200, 330
            on, off = change(-60, True, device=True), change(300, False, device=True)
            events = [on, *dropout, read(90, True, asked=89 if stamped else None), off]
        elif rule.mode:
            base = 3
            events = [replace(m, value=3 if m.value else 5) for m in dropout]
        messages = []
        for t in range(0, end, 30):
            if t < begin - 65 or quiet <= (t - begin) % every < every - 65:
                messages.append(read(t + 1, base, asked=t if stamped else None))
        for t in range(begin, end, every):
            for m in events:
                asked = None if m.asked is None else m.asked + t
                messages.append(replace(m, time=m.time + t, arrived=m.arrived + t, asked=asked))
        host = rule.host(delay=delay, apart=apart)
        host.set_time = 0 if "raw" in rule.groups else 30
        self.used(host, *[m for m in messages if m.arrived < begin + every])
        return alarm(rule.run(host.frames(host.values(messages), end)))

    # The first alarm of each rule where a dropout or a stop counts twice in every cycle.
    ALARMS = {"HW-0001": 5100, "HP-0002": 6000, "RTU-0001": 4620, "TOWER-0003": 4620}
    ALARMS |= {"AHU-0004": 7800, "FCU-0001": 7560, "CHW-0009": 3720, "PMP-0004": 3720}

    def each_rule(self, dropout: list, stop: list, alarms=True, group="", **kwargs):
        """Whether every rule of the group alarms, and none does without the answers."""
        for fid, rule in RULES.items():
            if not group or group in rule.groups:
                found = self.alarm_of(rule, dropout, stop, **kwargs)
                self.assertEqual(found, self.ALARMS[fid] if alarms else None, (fid, kwargs))

    def test_the_notifications_run_behind(self):
        """The clock of the notifications is 3 s behind, or their times are cut to whole seconds. An
        answer from before a change then comes after it, whatever the site has confirmed. On random
        lists rounding up does nothing."""
        self.on_the_cards(
            "Where the clock of the notifications runs behind that of the answers, or the time of a "
            "notification is cut or rounded down, also by rounding to the nearest step, the "
            "readings can come into a wrong order, and a sound {thing} can alarm, whatever "
            "difference the site confirms."
        )
        off, on = self.OFF, self.ON
        behind = (
            [change(17, arrived=22, **off), read(21, False), change(20, arrived=24, **on)],
            [change(17, arrived=22, **off), read(198, False), change(197, arrived=202, **on)],
        )
        cut = (  # the returns are at 22.8 and 200.8
            [change(20, arrived=22, **off), read(22.5, False), change(22, arrived=24, **on)],
            [change(20, arrived=22, **off), read(200.5, False), change(200, arrived=202, **on)],
        )
        nearest = (  # the returns are at 22.4 and 200.4
            [change(20, arrived=22, **off), read(22.2, False), change(22, arrived=24, **on)],
            [change(20, arrived=22, **off), read(200.2, False), change(200, arrived=202, **on)],
        )
        for events in (behind, cut, nearest):
            for apart in (None, 100):
                self.each_rule(*events, apart=apart)
            self.each_rule(*[[m for m in part if m.change] for part in events], alarms=False)
        # A dropout from 1.5 s before a step to 1.5 s after it, read 0.3 s before its end. The last
        # "off" then stands until the next re-read, far longer than the dropout and one step.
        for step in (5, 20):
            told = [change(0, arrived=step, **off), change(step, arrived=step + 2, **on)]
            answer = read(step + 1.2, False, step + 1.5)
            for events, alarms in (([told[0], answer, told[1]], True), (told, False)):
                for apart in (None, 100):
                    site = {"delay": step + 5, "apart": apart, "alarms": alarms}
                    self.each_rule(events, [], group="cleaned", **site)
        for apart in (None, 3):
            high = self.count(400, stamps=False, ahead=-3, apart=apart)
            self.assertTrue(high["flag"] and high["mode"], high)
        for rounded, wrong in (("up", False), ("down", True), ("nearest", True)):
            for apart in (None, 1):
                site = {"stamps": False, "parts": True, "rounded": rounded, "apart": apart}
                self.assertEqual(self.count(400, **site)["mode"] > 0, wrong, site)

    def test_a_periodic_renewal_and_an_answer_in_the_wrong_order(self):
        """The host stamps what arrives, with a delay of 20 s. A renewal is answered before the unit
        goes off at 20. The answer of a read, "off", arrives at 21, and the notification of the
        renewal, "on", at 25. On random lists the host waits as the cards ask, and a tenth of the
        renewals makes far fewer sound flags count high."""
        self.on_the_cards(
            "The notification that answers a periodic renewal and the answer to a read can arrive "
            "in the wrong order, and a sound {thing} can then be counted high, also when the host "
            "waits and nothing is lost. The host renews no more often than the subscription needs."
        )
        answer, renewal, off = read(21, False, asked=20), change(25, True), change(28, False)
        for between, alarms in (([renewal], True), ([], False)):
            events = [answer, *between, off]
            site = {"delay": 20, "stamped": True, "alarms": alarms}
            self.each_rule([*events, change(29, True)], [*events, change(201, True)], **site)
        high = {
            every: sum(
                self.counted(seed, renews=every > 0, every=every) == "high"
                for seed in range(0, 4000, 2)
            )
            for every in (0, 60, 600)
        }
        print(f"\n  flags high of 2000, by the time between renewals: {high}", end="", flush=True)
        self.assertEqual(high[0], 0)
        self.assertGreater(high[60], 3 * high[600])

    def test_a_wait_that_starts_again(self):
        """A renewal is planned for 294, with a delay of 5 s. An answer shows "off" then, and in a
        sound short dropout another one shows "on" at 297. An answer that comes long before the
        planned time, or after the renewal has gone out, changes nothing."""
        self.on_the_cards(
            "Each answer that differs starts the wait again, so a renewal can go out later than one "
            "delivery delay after it was planned."
        )
        first = [read(270, True, asked=269), read(294, False, asked=293), change(295, False)]
        second = [read(297, True, asked=296), change(298, True)]
        host = Host(60, set_time=30, delay=5)
        for messages, out in (
            (first[:1], 294),
            ([*first, change(298, True)], 300),  # the first full second after one delay
            ([*first, *second], 303),
        ):
            self.used(host, *messages)
            self.assertEqual(host.renewal_goes_out(294, messages), out)
        self.assertEqual(host.renewal_goes_out(310, [*first, *second]), 310)
        self.assertEqual(host.renewal_goes_out(290, [*first, *second]), 290)

    def test_an_answer_whose_time_is_later_than_the_reading(self):
        """The answer shows "off" from before the return, and its time comes after it: 2 s late, or
        rounded up. No difference helps. The same makes a real stop of 45 s vanish whose own
        notification is lost: read at 40 and stamped 43, after a return from 41 to 42."""
        late = "An answer whose time is later than the moment at which the device read the value, "
        late += "also by rounding up, can make a sound {thing} alarm and can hide a real change. "
        self.on_the_cards(late + "No difference covers this.", "raw")
        self.on_the_cards(late, "cleaned")
        off, on = self.OFF, self.ON
        gone = change(20, arrived=21, **off)
        for read_at, back in ((2.5, 0), (0, -0.2)):  # 22.5 stamped 24.5, 22.9 stamped 23
            dropout = [gone, read(22 + read_at if read_at else 23, False, 25)]
            dropout.append(change(23 + back, arrived=24, **on))
            stop = [gone, read(200 + read_at, False, 203), change(200 + back, arrived=202, **on)]
            for apart in (None, 100):
                self.each_rule(dropout, stop, apart=apart)
        for stamp, alarms in ((40, True), (43, False)):
            events = [read(stamp, False, 43), change(41, arrived=43, **on)]
            events += [change(42, arrived=44, **off), change(65, arrived=66, **on)]
            for apart in (None, 100):
                self.each_rule(events, events, alarms=alarms, apart=apart)

    def test_times_of_answers_cut_to_steps(self):
        """The device cuts only the time of an answer, and the set time is 30 s. The "off" is read
        1 s before the next step, so a sound dropout seems longer by the step less 1 s. That is too
        long for one of 3 s at a step of 60 s, and for one of 12 s at 20 s. The "on" after a real
        stop of 45 s is read at 76 and stamped 60, and the stop goes as a dropout."""
        self.on_the_cards(
            "Where only the times of answers are cut to steps, a dropout can seem longer, and a "
            "real change shorter, by up to one step. A sound {thing} can then alarm, and a real "
            "change can stay hidden. No difference covers either.",
            "cleaned",
        )
        limits = "apart from the limits above."
        longer = "A state that lasts longer than the set time "
        self.on_the_cards(f"{longer}is never taken out, {limits}", "cleaned", times=1)
        self.on_the_cards(f"{longer}always stays, {limits}", "cleaned", times=1)
        for step, length, alarms in ((60, 3, True), (20, 12, True), (20, 11, False)):
            events = [read(0, False, step), change(step - 1, arrived=step, **self.OFF)]
            events.append(change(step - 1 + length, arrived=step + length, **self.ON))
            for apart in (None, 100):
                site = {"delay": 65, "apart": apart, "alarms": alarms, "group": "cleaned"}
                self.each_rule(events, [], **site)
        for stamp, alarms in ((76, True), (60, False)):
            events = [change(30, arrived=31, **self.OFF), read(stamp, True, 77)]
            events.append(change(75, arrived=76, **self.ON))
            for apart in (None, 20, 100):
                site = {"delay": 25, "apart": apart, "alarms": alarms, "group": "cleaned"}
                self.each_rule(events, [], quiet=90, **site)

    def test_by_how_much_a_cut_answer_moves_a_change(self):
        """One stop of 1 to 150 s, read three times around each end. With only the answers cut the
        span moves by less than one step either way, and by nearly one. That does not hold where the
        notifications are cut too: two dropouts from 19 to 21 and from 35 to 44 then have the times
        0, 20, 20 and 40, and are one of 40 s."""
        moved = []
        for seed in range(4000):
            rng = random.Random(seed)
            step, off = rng.choice((5, 10, 20, 30, 60)), 600 + 60 * rng.random()
            on = off + rng.uniform(1, 150)
            messages = [change(off, arrived=off + 1, **self.OFF)]
            messages.append(change(on, arrived=on + 1, **self.ON))
            asks = [t + rng.uniform(-2, 6) for t in (off, on) for _ in range(3)]
            last = 0
            for t in sorted([*range(500, 900, 30), *asks]):
                t = max(t, last)  # one read at a time
                last = t + rng.uniform(0.01, 3)
                messages.append(read(t // step * step, not off <= t < on, last))
            readings = Host(60, 30, step + 8, apart=rng.choice((None, step))).readings(messages)
            begin = next((i for i, r in enumerate(readings) if not r.value), None)
            if begin is None:  # the whole stop is gone
                self.assertLess(on - off, step)
                continue
            left = readings[begin if readings[begin].held else begin - 1].time
            back = next(r.time for r in readings[begin:] if r.value)
            moved.append((back - left - (on - off)) / step)
        print(f"\n  moved by {min(moved):.2f} to {max(moved):.2f} steps", end="", flush=True)
        self.assertTrue(-1 < min(moved) < -0.9 and 0.9 < max(moved) < 1)
        for cut, alarms in ((True, True), (False, False)):
            events = [read(20 if cut else 36, False, 37)]
            for t, told in ((19, self.OFF), (21, self.ON), (35, self.OFF), (44, self.ON)):
                events.append(change(t // 20 * 20 if cut else t, arrived=t + 1, **told))
            self.each_rule(events, [], delay=25, alarms=alarms, group="cleaned")

    def test_an_answer_that_overtakes_two_changes_and_more_follow(self):
        """Six times an hour the mode goes 3, 4, 3, 5, 3 within a few seconds. Without the answer
        all that goes as one dropout. The answer shows the 5 first. The 3 between keeps the
        notification of the 5 from explaining it, so the host takes a change for lost, and the span
        begins at the re-read before. That is longer than the set time, and each time counts as two
        changes."""
        self.on_the_cards(
            "Where more changes follow within the set time, it can also be high, and a sound "
            "{thing} can then alarm.",
            "mode",
        )
        told = [change(31, 4), change(34, 3), change(35, 5), change(36, 3)]
        answer = read(31, 5, asked=27)
        for fid, expected in self.ON_MODE.items():
            for events, found, count in (([answer, *told], expected, 2), (told, None, 0)):
                host = self.cleaning(fid, 8)
                self.assertEqual(self.alarm_on(fid, host, events, 60), found)
                self.assertEqual(changes(host.values([read(1, 3, asked=0), *events])), count)

    def test_dropouts_that_answers_overtake(self):
        """Random dropouts, together shorter than the set time by more than the delay, with up to
        four answers among their notifications. All of it goes on a flag, but not on a mode."""
        for mode, values in ((False, (True, False)), (True, (3, 4, 5))):
            high = runs = 0
            for seed in range(12000):
                rng = random.Random(seed)
                delay, base = rng.choice((5, 8, 20)), values[0]
                times = sorted(rng.sample(range(20, 51 - delay), rng.randint(2, 6)))
                edges, last, messages = [(-100, base)], 0, [read(0, base, asked=-1)]
                for time in times:
                    others = [v for v in values if v != edges[-1][1]]
                    edges.append((time, base if time == times[-1] else rng.choice(others)))
                    last = max(last, time + rng.randint(0, delay))
                    messages.append(change(last, edges[-1][1]))
                if edges[-2][1] == base:  # the last change is none
                    continue
                for _ in range(rng.randint(1, 4)):
                    asked = rng.randint(12, times[-1] + 3)
                    taken = asked + rng.randint(0, delay // 2)
                    [(_, value)] = polled(edges, [taken])
                    messages.append(read(rng.randint(taken, asked + delay), value, asked=asked))
                host = Host(60, 30, delay, drops=not mode)
                told = [m for m in messages if m.change]
                self.assertEqual(changes(host.values([messages[0], *told])), 0)
                high += changes(host.values(messages)) > 0
                runs += 1
            print(f"\n  a {'mode' if mode else 'flag'}: {high} of {runs} high", end="", flush=True)
            self.assertEqual(high > 0, mode)


def changes(values: list[tuple]) -> int:
    return sum(a[1] != b[1] for a, b in zip(values, values[1:]))


def in_the_hour(times: list[float], t: float) -> int:
    """How many of the times lie in the hour that the rule counts at the sample instant t."""
    return sum(t - HOUR < x <= t for x in times)


def judged(rule: Rule, readings: list, t: float, limit: float) -> bool:
    """Whether the readings allow a verdict at t: the last one is no older than the limit, and no
    longer gap ended during the wait of the card."""
    times = [r.time for r in readings if r.time <= t]
    if t - times[-1] > limit:
        return False
    return not any(b - a > limit and t < b + rule.wait for a, b in zip(times, times[1:]))


if __name__ == "__main__":
    unittest.main()

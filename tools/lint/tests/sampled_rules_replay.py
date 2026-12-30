"""Engine-only gate step, outside normal discovery (the lint job has no oce).

The frames of the nine rules of `tools/shared-text/sampled-rules.yaml`, on the emitted graphs and the
pinned `oce`. Each test turns readings into the frames of two hosts of the card, written in two ways,
and of a host that breaks the text, and compares what the rule says. The hosts are those of the
counting rules (`counting_rules_host.py`), with one row of values for all inputs of a rule in place of
one status.

- The five rules that hold a reference take a frame on every sample instant and one for each reading.
- The four others take frames on the sample instants only.
- `FramesThatNoCardAsksFor` replays a host of the card against one that also repeats its last reading,
  on these rules and on those that count.
- The last class replays five ways to set `sample_ok` on AHU-0023 and AHU-0024. Their cards do not
  say yet which one holds (#534).

An alarm is a frame with yFault and every evaluability output true. All equipment here is assumed.
"""

import json
import math
import re
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.lint.tests import counting_rules_replay
from tools.lint.tests.counting_rules_host import Host, streamed
from tools.lint.tests.counting_rules_replay import (
    HOUR,
    ROOT,
    alarm,
    apart,
    polled,
    replay,
    signal,
    ten_seconds,
)

SOURCE = ROOT / "tools/shared-text/sampled-rules.yaml"
COUNTING = counting_rules_replay.RULES
DAY = 86400
# A zero of time that is a whole number of sample periods away for every rule here, near 2024.
WHOLE_FOR_ALL = 940 * 21 * DAY


class Rule:
    def __init__(self, fid: str, step: int):
        self.fid, self.step = fid, step
        self.graph = ROOT / "faults" / fid.split("-")[0].lower() / fid / "graph.cxf.jsonld"
        text = self.graph.with_name("graph.oce").read_text("utf-8")
        self.inputs = re.findall(r"^in (\w+)", text, re.M)

    def outputs(self, frames: list[tuple]) -> list[tuple]:
        """(time, {output: value}) of each frame. A frame is a time and the row of the inputs."""
        times, out = replay(self.graph, self.inputs, [(time, *row) for time, row in frames])
        return [(t, dict(zip(out, row))) for t, *row in zip(times, *out.values(), strict=True)]

    def run(self, frames: list[tuple]) -> list[tuple]:
        """(time, verdict) of each frame."""
        verdicts = []
        for time, out in self.outputs(frames):
            valid = all(v for k, v in out.items() if k not in ("yFault", "yHigh", "yLow"))
            verdict = ("alarm" if out["yFault"] else "quiet") if valid else "NO_EVAL"
            verdicts.append((time, verdict))
        return verdicts

    def both_kinds(self, readings: list[tuple], end: float) -> list[tuple]:
        """The frames of `clock`, by two hosts."""
        frames = Host(self.step).frames(readings, end)
        assert frames == streamed(readings, self.step, end)
        return frames

    def instants(self, readings: list[tuple], end: float) -> list[tuple]:
        """The frames of `instants`, by two hosts: one asks for the last reading at each instant,
        the other makes the frames of `clock` and drops those between the instants."""
        first = math.ceil(readings[0][0] / self.step) * self.step
        frames = polled(readings, [float(t) for t in range(first, int(end) + 1, self.step)])
        assert frames == [f for f in self.both_kinds(readings, end) if f[0] % self.step == 0]
        return frames


CARDS = yaml.safe_load(SOURCE.read_text(encoding="utf-8"))["cards"]
RULES = {fid: Rule(fid, values["step"]) for fid, values in CARDS.items()}


def alarms(verdicts: list[tuple]) -> list[float]:
    """When each alarm begins."""
    before = [None, *(v for _, v in verdicts)]
    return [t for (t, v), b in zip(verdicts, before) if v == "alarm" != b]


def spans(verdicts: list[tuple]) -> list[tuple]:
    """The first and the last frame of each alarm."""
    found, before = [], None
    for time, verdict in verdicts:
        if verdict == "alarm":
            found.append((found.pop()[0] if before == "alarm" else time, time))
        before = verdict
    return found


def repeating(frames: list[tuple], every: int, end: float) -> list[tuple]:
    """The frames, and between them the last one again on a timer. No card asks for the second kind.
    The sample instants of a rule with the period `every` are such a timer for another rule."""
    return polled(frames, sorted({*(float(t) for t in range(0, int(end) + 1, every)), *dict(frames)}))


def moved(readings: list[tuple], seconds: float) -> list[tuple]:
    """The same readings on a clock that reads so many seconds more."""
    return [(time + seconds, row) for time, row in readings]


def awkward_times(step: int, end: int) -> list[float]:
    """Readings on an instant, one second and one float step before and after one, two in a period
    and none in a period."""
    times = [0.0]
    for i, k in enumerate(range(step, end, step)):
        t = float(k)
        times += [
            [t],
            [t - 1],
            [t + 1],
            [math.nextafter(t, 0)],
            [math.nextafter(t, math.inf)],
            [t + step / 3, t + step / 2],
            [],
        ][i % 7]
    return times


class ReferenceRules(unittest.TestCase):
    """The rules that hold a value for a window and compare each reading with it. `step` is the window
    and also how long the value has to stay flat."""

    # The value, a move that leaves the tolerance, the other input by turns, and the alarm delay.
    SIGNALS = {
        "CHW-0002": (7.0, 1.0, (40.0, 60.0), DAY),
        "CHW-0003": (100.0, 10.0, (50.0, 50.0), DAY),
        "HW-0006": (100.0, 10.0, (40.0, 60.0), DAY),
        "HW-0008": (60.0, 4.0, (0.0, 10.0), DAY),
        "SYS-0009": (14.0, 0.5, (True, True), 900),
    }

    def test_every_rule_with_both_kinds_of_frames_is_here(self):
        self.assertEqual(self.SIGNALS.keys(), {f for f, c in CARDS.items() if "clock" in c["texts"]})

    def rules(self):
        """Each rule with its window, the time between two readings and its alarm delay."""
        for fid, (*_, delay) in self.SIGNALS.items():
            window = RULES[fid].step
            yield RULES[fid], window, 60 if window < DAY else 600, delay

    def readings(self, rule: Rule, moves: list[tuple], times) -> list[tuple]:
        """The value is moved from the first to the second time of each entry of `moves`."""
        value, move, others, _ = self.SIGNALS[rule.fid]
        return [
            (
                float(t),
                (
                    value + move * any(a <= t < b for a, b in moves),
                    others[int(t // (rule.step / 8)) % 2],
                ),
            )
            for t in times
        ]

    @staticmethod
    def after_the_instants(end: int, every: int) -> list[float]:
        """Readings at 0 and then 5 s after each multiple of `every`."""
        return [0.0, *(float(t + 5) for t in range(every, end - 5, every))]

    def test_a_host_without_the_frame_on_the_instant_differs_both_ways(self):
        """A move in the first window ends the first flat time. Then the value moves 2 s after an
        instant, for good or for one reading. The reference is the reading before the move on a host
        of the card and the one after it on the other host."""
        for rule, window, every, delay in self.rules():
            with self.subTest(rule.fid):
                times = self.after_the_instants(3 * window, every)
                first = (window / 2, window / 2 + every)
                # For good: the reference of the card is the old value for the whole second window.
                stays = self.readings(rule, [first, (window + 2, math.inf)], times)
                frames = rule.both_kinds(stays, 3 * window - 1)
                self.assertIsNone(alarm(rule.run(frames)))
                self.assertEqual(alarm(rule.run(stays)), window / 2 + every + 5 + window + delay)
                # For one reading: the other host holds that one as its reference.
                blip = self.readings(rule, [first, (window + 2, window + 2 + every)], times)
                frames = rule.both_kinds(blip, 3 * window - 1)
                self.assertEqual(alarm(rule.run(frames)), 2 * window + every + 5 + delay)
                self.assertIsNone(alarm(rule.run(blip)))

    def test_a_host_without_the_frames_of_the_readings_misses_a_working_reset(self):
        """The value moves between the instants and is back on each of them."""
        for rule, window, every, _ in self.rules():
            with self.subTest(rule.fid):
                moves = [(window * (k + 0.5), window * (k + 0.75)) for k in range(4)]
                readings = self.readings(rule, moves, self.after_the_instants(4 * window, every))
                frames = rule.both_kinds(readings, 4 * window)
                self.assertIsNone(alarm(rule.run(frames)))
                only = [row for t, row in rule.instants(readings, 4 * window)]
                value, *_ = self.SIGNALS[rule.fid]
                self.assertEqual({row[0] for row in only}, {value})  # as if it never moved

    def test_a_common_zero_and_one_that_is_not(self):
        """The value moves for a while around the end of the first or of one and a half windows. The
        host whose instant falls in that time has a wrong reference for a window and is quiet."""
        for rule, window, every, _ in self.rules():
            with self.subTest(rule.fid):
                around = window * 3 // 40
                found = {}
                for middle in (window, window * 3 // 2):
                    moves = [(window * 3 // 4, window * 3 // 4 + every)]
                    moves.append((middle - around, middle + around))
                    readings = self.readings(rule, moves, range(0, 3 * window, every))
                    for ahead in (0, window // 2, window, WHOLE_FOR_ALL):
                        end = 3 * window - 1 + ahead
                        time = alarm(rule.run(rule.both_kinds(moved(readings, ahead), end)))
                        found[middle, ahead] = time and time - ahead
                    self.assertEqual(found[middle, 0], found[middle, window])
                    self.assertEqual(found[middle, 0], found[middle, WHOLE_FOR_ALL])
                quiet = {case for case, time in found.items() if time is None}
                whole = {(window, ahead) for ahead in (0, window, WHOLE_FOR_ALL)}
                self.assertEqual(quiet, whole | {(window * 3 // 2, window // 2)})

    def test_a_zero_has_to_fit_every_rule_that_is_compared(self):
        """A zero one week away is a whole number of periods for CHW-0002 and not for CHW-0003."""
        for fid, same in (("CHW-0002", True), ("CHW-0003", False)):
            rule, window = RULES[fid], RULES[fid].step
            moves = [(window * 3 // 4, window * 3 // 4 + 600), (window - 7200, window + 7200)]
            readings = self.readings(rule, moves, range(0, 3 * window, 600))
            found = [
                alarm(rule.run(rule.both_kinds(moved(readings, ahead), 3 * window - 1 + ahead)))
                for ahead in (0, 7 * DAY)
            ]
            self.assertIsNone(found[0])
            self.assertEqual(found[1] is None, same, fid)

    def test_readings_near_the_instants_and_a_restart(self):
        """Two hosts of the card make the same frames, also after a restart inside a window. A
        reading on the instant is the reference on every host, one after it only on the wrong one."""
        for rule, window, every, delay in self.rules():
            with self.subTest(rule.fid):
                near = [-1, 1, *(math.nextafter(window, to) - window for to in (0, math.inf))]
                for start in (0, window // 2 + 7):
                    for shift in (0, *near):
                        # The one reading near the instant, of a value that no other reading has.
                        times = {t + 5 for t in range(start, 3 * window, every)} | {window + shift}
                        moves = [(window * 3 // 4, window * 3 // 4 + every)]
                        moves.append((window + min(shift, 0), window + max(shift, 0) + 0.5))
                        readings = self.readings(rule, moves, sorted(times))
                        frames = rule.both_kinds(readings, 3 * window - 1)
                        # With that reading as its reference the rule is quiet to the end.
                        self.assertEqual(alarm(rule.run(frames)) is None, shift <= 0, (start, shift))
                        # A host without the frame on the instant takes the next reading. For the
                        # engine, one a float step before the instant is on it.
                        quiet = alarm(rule.run(readings)) is None
                        self.assertEqual(quiet, shift != -1, (start, shift))

    def test_a_frame_on_an_instant_in_a_stop_carries_the_settled_values(self):
        """A plant stops around an instant and the setpoint goes to another value. The host feeds the
        last settled value. One that puts the live reading on the instant hides the fault: for one
        window its reference is wrong, and then the value has to stay flat for the next window and
        the alarm delay."""
        for rule, window, every, delay in self.rules():
            with self.subTest(rule.fid):
                if "stop" not in CARDS[rule.fid]["texts"]:
                    continue
                first = (window / 2, window / 2 + every)
                times = self.after_the_instants(3 * window, every)
                settled = self.readings(rule, [first], times)
                frames = rule.both_kinds(settled, 3 * window - 1)
                self.assertEqual(alarm(rule.run(frames)), window / 2 + every + 5 + window + delay)
                [live] = self.readings(rule, [(window, window + 1)], [window])
                wrong = [live if t == window else (t, row) for t, row in frames]
                self.assertIsNone(alarm(rule.run(wrong)))
                # The stop falls on the second instant, where the alarm is already there.
                end = 5 * window - 1
                settled = self.readings(rule, [], self.after_the_instants(end, every))
                frames = rule.both_kinds(settled, end)
                self.assertEqual(spans(rule.run(frames)), [(window + delay + 5, frames[-1][0])])
                [live] = self.readings(rule, [(2 * window, 2 * window + 1)], [2 * window])
                wrong = [live if t == 2 * window else (t, row) for t, row in frames]
                [_, (again, _)] = spans(rule.run(wrong))
                self.assertEqual(again, 4 * window + delay + 5)
                self.assertEqual(again - 5 - 2 * window, {604800: 15 * DAY, 259200: 7 * DAY}[window])


class InstantsOnly(unittest.TestCase):
    """The rules whose unit delays hold the value of one sample back."""

    @staticmethod
    def row(fid: str, rise: float) -> tuple:
        """The inputs with which the sum of a VAV rule rises by `rise` of its limit in one sample.
        A rise of None is the reading on its set point, which lowers the sum."""
        limit, slack = {"VAV-0007": (20, 3), "VAV-0008": (5, 0.5), "VAV-0009": (100, 3)}[fid]
        z = 0 if rise is None else slack + rise * limit
        return {
            "VAV-0007": (200 + 2.36 * z, 200.0, True),
            "VAV-0008": (24 + 0.5 * z, 24.0, 20.0, True),
            "VAV-0009": (13 + 0.44 + 0.39 * z, 13.0, 0.0, True),
        }[fid]

    def sums(self):
        for fid, card in CARDS.items():
            if "sums" in card["groups"]:
                yield RULES[fid], RULES[fid].step

    def test_every_rule_with_frames_on_the_instants_only_is_here(self):
        only = {fid for fid, card in CARDS.items() if "instants" in card["texts"]}
        self.assertEqual({"SYS-0010", *(rule.fid for rule, _ in self.sums())}, only)

    @staticmethod
    def ramp(rate: float, times) -> list[tuple]:
        """From 20 °C at 600 s, for ten minutes, at `rate` K a minute."""
        return [(float(t), (20 + rate / 60 * min(max(t - 600, 0), 600),)) for t in times]

    def test_a_sound_ramp_alarms_only_with_frames_in_between(self):
        """6 K a minute, against the limit of 10 K for one sample."""
        rule, end = RULES["SYS-0010"], 1500
        for every, expected in ((10, 710), (5, 705), (60, None)):
            readings = self.ramp(6, range(0, end + 1, every))
            self.assertIsNone(alarm(rule.run(rule.instants(readings, end))))
            wrong = rule.run(rule.both_kinds(readings, end))
            self.assertEqual(alarm(wrong), expected)
        # How far back a frame 50 s after an instant compares: the ramp that reads as 10 K in 110 s.
        for rate, expected in ((599 / 110, False), (601 / 110, True)):
            readings = self.ramp(rate, sorted({*range(0, end, 60), *range(50, end, 60)}))
            found = alarm(rule.run(rule.both_kinds(readings, end)))
            self.assertEqual(found is not None, expected)

    def test_a_poll_that_comes_late_makes_a_step_of_two_periods(self):
        """Two hosts of the card agree, and still a sound ramp alarms on both: no reading in one
        period, or polls 1 s before and 1 s after the instants in turn. The card names a slipped poll
        as a step that the host has to sort out before this rule."""
        rule, end = RULES["SYS-0010"], 1500
        jitter = [0, *(60 * k + (1 if k % 2 else -1) for k in range(1, 25))]
        for times in ([t for t in range(0, end, 60) if t != 840], jitter):
            readings = self.ramp(6, times)
            self.assertIsNotNone(alarm(rule.run(rule.instants(readings, end))))
        readings = self.ramp(6, range(0, end, 30))
        self.assertIsNone(alarm(rule.run(rule.instants(readings, end))))

    def test_an_alarm_comes_or_goes_between_two_instants(self):
        """The sum rises by a tenth of its limit in each sample. A reading between two instants rises
        by more, and the alarm comes for a moment. Or it is back at the set point, and it goes."""
        for rule, step in self.sums():
            with self.subTest(rule.fid):
                begin, end = 2 * 3600, 2 * 3600 + 20 * step
                # The ninth sample is the last one that rises, or the fourteenth.
                for last, at, rise in ((9, 9.5, 0.25), (14, 11.5, None)):
                    rises = {i: 0.1 for i in range(2, 2 * last + 1)} | {2 * at: rise}
                    readings = [
                        (begin + i * step / 2, self.row(rule.fid, rises.get(i)))
                        for i in range(-begin * 2 // step, 41)
                    ]
                    right = rule.run(rule.instants(readings, end))
                    wrong = rule.run(rule.both_kinds(readings, end))
                    there = dict(wrong)[begin + at * step]
                    if rise:
                        self.assertIsNone(alarm(right))
                        self.assertEqual(there, "alarm")
                    else:
                        self.assertEqual(dict(right)[begin + 11 * step], "alarm")
                        self.assertEqual(dict(right)[begin + 12 * step], "alarm")
                        self.assertEqual(there, "quiet")
                    # On the instants the two hosts agree: the moment leaves nothing behind.
                    self.assertEqual(right, [v for v in wrong if v[0] % step == 0])

    def test_a_host_that_skips_an_instant_loses_a_sample(self):
        for rule, step in self.sums():
            with self.subTest(rule.fid):
                begin, end = 2 * 3600, 2 * 3600 + 10 * step
                readings = [
                    (float(t), self.row(rule.fid, 0.105 if t > begin else None))
                    for t in range(0, end + 1, step)
                ]
                frames = rule.instants(readings, end)
                self.assertEqual(alarm(rule.run(frames)), end)
                skipped = [f for f in frames if f[0] != begin + 5 * step]
                self.assertIsNone(alarm(rule.run(skipped)))

    def test_a_common_zero_and_one_that_is_not(self):
        """The readings are up near the instants of one zero of time and down near those of a zero half
        a period away."""
        for rule, step in ((RULES["SYS-0010"], 60), *self.sums()):
            end = 2 * 3600 + 20 * step
            low, high, near = (20.0,), (35.0,), [5 * step]
            if rule.fid != "SYS-0010":
                low, high = self.row(rule.fid, None), self.row(rule.fid, 0.1)
                near = range(0, end, step)
            for off in (0, step // 2):
                up = {t + off + d for t in near for d in range(-step // 6, step // 6 + 1, 10)}
                readings = [(float(t), high if t in up else low) for t in range(0, end + 1, 10)]
                found = []
                for ahead in (0, step // 2, step, WHOLE_FOR_ALL):
                    time = alarm(rule.run(rule.instants(moved(readings, ahead), end + ahead)))
                    found.append(time and time - ahead)
                with self.subTest(rule.fid, off=off):
                    self.assertEqual(found[0] is None, off != 0)
                    self.assertEqual(found[1] is None, off == 0)
                    self.assertEqual(found[2:], [found[0]] * 2)

    def test_readings_near_the_instants(self):
        """The two hosts of the card make the same frames from any readings. A host that also frames
        each reading does not agree with them. One that only repeats the frame of the last instant
        does: there the text is stricter than the rule needs."""
        for rule, step in ((RULES["SYS-0010"], 60), *self.sums()):
            end = 2 * 3600 + 42 * step
            times = awkward_times(step, end)
            for start in (0, 7):  # the first reading, or a restart after it
                readings = []
                for i, t in enumerate(times[start:]):
                    if rule.fid == "SYS-0010":
                        row = (20.0 + 6 * (i % 3),)
                    else:  # the sum climbs to its limit and then goes up and down there
                        climbs = t < readings[0][0] + 3600 + 11 * step if readings else True
                        row = self.row(rule.fid, 0.1 if climbs or i % 2 else -0.1)
                    readings.append((t, row))
                frames = rule.instants(readings, end)
                right = rule.run(frames)
                between = sorted(t + part * step for t, _ in frames for part in (0, 0.02, 0.98))
                repeated = rule.run(polled(frames, between))
                with self.subTest(rule.fid, start=start):
                    self.assertTrue(alarms(right))
                    self.assertNotEqual(alarms(rule.run(rule.both_kinds(readings, end))), alarms(right))
                    self.assertEqual(alarms(repeated), alarms(right))
                    self.assertEqual([v for v in repeated if v[0] % step == 0], right)


class FramesThatNoCardAsksFor(unittest.TestCase):
    """The card asks for two kinds of frames, one on every sample instant and one for each reading of
    any input, and for no other. Here one host makes these two kinds and another also repeats its last
    reading on a timer. The second breaks the text, so a difference here is not one between two hosts
    of the card."""

    readings = ReferenceRules.readings
    rules = ReferenceRules.rules
    SIGNALS = ReferenceRules.SIGNALS
    after_the_instants = staticmethod(ReferenceRules.after_the_instants)

    def both(self, rule: Rule, readings: list[tuple], every: int, end: float) -> tuple[list, list]:
        """When the host of the card alarms, and when the one that also repeats its readings does."""
        frames = rule.both_kinds(readings, end)
        return spans(rule.run(frames)), spans(rule.run(repeating(frames, every, end)))

    def test_an_alarm_up_to_the_next_reading(self):
        """One reading is lost where the alarm delay ends, and the next one is no longer flat."""
        for rule, window, every, delay in self.rules():
            with self.subTest(rule.fid):
                begin, end = 6 * every + 5, 2 * window - 1  # flat from `begin` on
                ends = begin + window + delay
                moves = [(3 * every, 6 * every), (ends + 1, math.inf)]
                times = [t for t in self.after_the_instants(end, every) if t != ends]
                card, more = self.both(rule, self.readings(rule, moves, times), every // 10, end)
                self.assertEqual(card, [])
                step = every // 10
                self.assertEqual(more, [(ends - 5 + step, ends - 5 + every)])

    def test_an_alarm_with_no_reading_lost(self):
        """Readings every 620 s. Two delays follow one another, and each begins and ends on a frame, so
        the host with more frames is ahead. It alarms through a reading that is still flat."""
        rule = RULES["CHW-0002"]
        times = [0.0, *(5.0 + 620 * k for k in range(1300))]
        flat = (times[4], 693785.0)
        readings = self.readings(rule, [(1, flat[0]), (flat[1], math.inf)], times)
        self.assertEqual(flat[0], 1865)
        self.assertIn((693165.0, 7.0), [(t, row[0]) for t, row in readings])
        self.assertEqual(self.both(rule, readings, 60, 800000), ([], [(693120, 693780)]))

    def test_an_alarm_that_is_gone_for_a_day(self):
        """The setpoint never moves. The other input, which has to vary, is flat for one window less one
        reading, and the reading at the end of it is lost. The host with more frames sees that
        window as over between two readings, takes the rule for not evaluable and starts the alarm
        delay again."""
        gone = {
            "CHW-0002": (950460, 1037405),
            "HW-0008": (950460, 1037405),
            "HW-0006": (432060, 519005),
        }
        for fid, (lost, back) in gone.items():
            with self.subTest(fid):
                rule = RULES[fid]
                window, end, delay = rule.step, 3 * rule.step, self.SIGNALS[fid][3]
                readings = self.other_input_flat(rule, lost - 55.0, end)
                card, more = self.both(rule, readings, 60, end)
                self.assertEqual(card, [(window + delay + 5, end)])
                self.assertEqual(more, [(window + delay, lost - 60), (back, end)])

    def other_input_flat(self, rule: Rule, last: float, end: int) -> list[tuple]:
        """Readings every 600 s with a setpoint that never moves. The other input varies, but for one
        window up to `last`, and the reading of that time is lost."""
        value, _, (low, high), _ = self.SIGNALS[rule.fid]
        readings = []
        for t in self.after_the_instants(end, 600):
            flat = last - rule.step <= t <= last
            hour = t % 7200 < 3600 and t not in (last - rule.step - 600, last + 600)
            if t != last:
                readings.append((t, (value, low if flat or hour else high)))
        return readings

    def test_the_instants_of_another_rule_hide_an_alarm(self):
        """One set of frames for all rules. CHW-0002 gets the sample instants of a rule that counts
        too, and loses its alarm for a day."""
        rule, end = RULES["CHW-0002"], 3 * RULES["CHW-0002"].step
        readings = self.other_input_flat(rule, 950405.0, end)
        frames = rule.both_kinds(readings, end)
        self.assertEqual(spans(rule.run(frames)), [(691205, end)])
        for step in sorted({counting.step for counting in COUNTING.values()}):
            with self.subTest(step):
                found = spans(rule.run(repeating(frames, step, end)))
                self.assertEqual(found, [(691200, 950400), (1037405, end)])

    def test_the_instants_of_another_rule_raise_an_alarm(self):
        """HP-0002 at 15 °C with the sample instants of a rule that counts every 60 s, or every
        180 s."""
        rule, end = COUNTING["HP-0002"], 4 * HOUR
        rows = self.long_defrost(rule, 15, end)
        runs = Rule("HP-0002", rule.step)
        self.assertEqual(spans(runs.run(rows)), [])
        for step in (60, 180):
            self.assertEqual(spans(runs.run(repeating(rows, step, end))), [(9360, 9540)])

    @staticmethod
    def long_defrost(rule, degrees: float, end: int) -> list[tuple]:
        """The frames of the card for one defrost of 2030 s, read every 290 s."""
        times = [0.0, *(5.0 + 290 * k for k in range(end // 290))]
        frames = rule.host(set_time=0).frames(polled(signal(rule, [7545], 2030), times), end)
        return [(t, (on, degrees)) for t, on in frames]

    def test_a_defrost_in_mild_weather(self):
        """HP-0002 also reads its status without a counter: a defrost at 15 °C starts the alarm delay.
        One of 2030 s, read every 290 s, alarms only on the host with more frames."""
        rule, end = COUNTING["HP-0002"], 4 * HOUR
        [air] = rule.others
        for degrees, expected in ((15, [(9350, 9570)]), (0, [])):
            rows = self.long_defrost(rule, degrees, end)
            runs = Rule("HP-0002", rule.step)
            self.assertEqual(runs.inputs, [rule.status, air])
            self.assertEqual(spans(runs.run(rows)), [])
            self.assertEqual(spans(runs.run(repeating(rows, 10, end))), expected)

    def test_the_other_counting_rules_do_not_differ_as_shipped(self):
        """Their counts change on the sample instants only and every delay is a whole number of sample
        periods, so nothing can end between two instants. With an alarm delay that is not, it can."""
        just_enough = counting_rules_replay.TwoHosts.just_enough
        for fid in COUNTING.keys() - {"HP-0002"}:
            with self.subTest(fid):
                rule, end = COUNTING[fid], 6 * HOUR
                text = rule.graph.with_name("graph.oce").read_text("utf-8")
                delays = [float(d) for d in re.findall(r"delayTime = ([\d.]+)", text)]
                self.assertTrue(delays)
                self.assertEqual([d for d in delays if d % rule.step], [])
                for only_b in (True, False):
                    events = [2 * HOUR + t for t in just_enough(rule, only_b)]
                    values = polled(signal(rule, events), ten_seconds(end))
                    frames = rule.host().frames(values, end)
                    card, more = rule.run(frames), rule.run(repeating(frames, 1, end))
                    self.assertEqual(alarm(card) is None, not only_b)
                    # Each verdict begins on an instant, on both hosts.
                    self.assertEqual(alarm(card), alarm(more))
                    self.assertEqual(apart(card, more, end, 0), 0)

    def test_a_counting_rule_with_another_alarm_delay(self):
        """RTU-0001 with 900 s as shipped and with 1000 s, seven starts and readings every 60 s."""
        shipped, end = COUNTING["RTU-0001"], 4 * HOUR
        events = [7170 + 2570 * i / 6 for i in range(7)]
        times = [0.0, *(float(t) for t in range(30, end, 60))]
        frames = shipped.host().frames(polled(signal(shipped, events), times), end)
        document = json.loads(shipped.graph.read_text("utf-8"))
        [delay] = [n for n in document["@graph"] if n["@id"].endswith(".persist.delayTime")]
        self.assertEqual(delay["S231:value"]["@value"], "900.0")
        for seconds, card in ((900, [(10680, 10770)]), (1000, [])):
            delay["S231:value"]["@value"] = f"{seconds}.0"
            with tempfile.TemporaryDirectory() as folder:
                rule = Rule("RTU-0001", shipped.step)
                rule.graph = Path(folder) / "graph.cxf.jsonld"
                rule.graph.write_text(json.dumps(document), encoding="utf-8")
                rows = [(t, (value,)) for t, value in frames]
                self.assertEqual(spans(rule.run(rows)), card)
                more = [(9780 + seconds, 10795)]
                self.assertEqual(spans(rule.run(repeating(rows, 5, end))), more)

    def test_frames_for_the_readings_of_one_input_only(self):
        """The card asks for a frame for each reading of any input. A host that frames only the
        readings of the setpoint has no alarm where the card has one. The setpoint is read 5 s and
        the load 35 s after each multiple of 600 s, and the setpoint reading at the end of the alarm
        delay is lost."""
        rule, end = RULES["CHW-0002"], 800000
        value, move, (low, high), _ = self.SIGNALS["CHW-0002"]
        setpoint, load = [(0.0, value)], [(0.0, high)]
        for t in range(600, end - 35, 600):
            if t != 694800:
                flat = 3600 <= t < 695400
                setpoint.append((t + 5.0, value + move * (not flat)))
            load.append((t + 35.0, low if t // 75600 % 2 else high))
        either = sorted({*dict(setpoint), *dict(load)})
        for times, expected in ((either, [(694835, 694835)]), ([*dict(setpoint)], [])):
            rows = zip(polled(setpoint, times), polled(load, times), strict=True)
            readings = [(t, (sp, percent)) for (t, sp), (_, percent) in rows]
            self.assertEqual(spans(rule.run(rule.both_kinds(readings, end))), expected)


class DaySampleForms(unittest.TestCase):
    """AHU-0023 and AHU-0024 take samples on 300 s slots, where `sample_ok` is true, and judge a day
    with ten or more. Five ways to set `sample_ok` on a host that frames on every slot instant:

    - (a) true only on the frame of a reading, as the cards ask;
    - (b) kept on the frames of the instants;
    - (c) true on an instant only if a new valid reading came since the last one and that reading
      belongs to the same day. The frame carries it;
    - (c) with waiting: as (c), and a second reading in a slot waits for the next slot of the day;
    - (d) the frame of an instant carries a reading from then up to one sample period later, so it
      goes out one period late, and a second reading in a slot waits as well.

    With (a) and (b) the host also makes a frame for each reading. A reading is valid where the fan is
    proven on. The days begin at a whole multiple of 86400 s."""

    RULES = {"AHU-0023": (13.0, 2.0), "AHU-0024": (250.0, 100.0)}
    FORMS = ("a", "b", "c", "c, waiting", "d")

    @staticmethod
    def frames(form: str, readings: list[tuple], end: int) -> list[tuple]:
        """Rows of (local_day, sample_ok, setpoint). A reading is a setpoint and if it is valid."""
        if form in "ab":
            own = dict(readings)
            return [
                (t, (int(t // DAY), ok and (form == "b" or t in own), value))
                for t, (value, ok) in Host(300).frames(readings, end)
            ]
        out, value, left = [], readings[0][1][0], [(t, v) for t, (v, ok) in readings if ok]
        for instant in range(0, end + 1, 300):
            # The readings that have come, in the order of their times, and of them those of this day.
            come = [r for r in left if (r[0] < instant + 300 if form == "d" else r[0] <= instant)]
            left = left[len(come) :]
            come = [r for r in come if r[0] // DAY == instant // DAY]
            if come:
                value = come[-1 if form == "c" else 0][1]
            out.append((float(instant), (instant // DAY, bool(come), value)))
            if form != "c":
                left = come[1:] + left
        return out

    def days(self, fid: str, form: str, readings: list[tuple]) -> tuple[list, dict]:
        """The samples that the rule counted in each of two days, and what it showed for each day that
        it judged: whether it was flat, and in how many frames."""
        frames = self.frames(form, readings, 2 * DAY + 600)
        counted = [
            sum(ok and day == d for t, (day, ok, _) in frames if t % 300 == 0) for d in range(2)
        ]
        shown = {}
        for (_, out), (_, (day, *_)) in zip(Rule(fid, 300).outputs(frames), frames, strict=True):
            if out["yDayOk"]:
                flat, times = shown.get(day - 1, (out["yFault"], 0))
                self.assertEqual(flat, out["yFault"])
                shown[day - 1] = flat, times + 1
        # The rule itself agrees with the count: it judges a day with ten samples or more.
        self.assertEqual(set(shown), {day for day, n in enumerate(counted) if n > 9})
        return counted, shown

    def test_the_forms(self):
        print("\nsamples counted in each of two days, then (flat, frames that show it) of each day judged:")
        for fid, (value, move) in self.RULES.items():
            for name, (readings, expected) in self.cases(value, move).items():
                for form in self.FORMS:
                    with self.subTest(fid, case=name, form=form):
                        found = self.days(fid, form, readings)
                        print(f"  {fid} {name:34} ({form})", *found)
                        self.assertEqual(found, expected[form])

    @staticmethod
    def cases(low: float, move: float) -> dict:
        """The setpoint is `low` on the first day and higher from then on, so each day is flat, but for
        the cases that say when it is up."""

        def readings(after: int, every: int = 300, good=lambda t: True, jitter=0) -> list[tuple]:
            """Readings `after` seconds after the instants. `good` says when the fan is proven on. With
            `jitter` each comes so many seconds later or, the next one, earlier."""
            times = range(after, 2 * DAY + 600, every)
            times = [t + (jitter if i % 2 else -jitter * (i > 0)) for i, t in enumerate(times)]
            return [(float(t), (low + move * min(t // DAY, 1), good(t))) for t in times]

        def fan(begin, end):
            return lambda t: begin <= t < end

        def alike(found: tuple) -> dict:
            return dict.fromkeys(DaySampleForms.FORMS, found)

        def forms(*found: tuple) -> dict:
            return dict(zip(DaySampleForms.FORMS, found, strict=True))

        flat, moved_day = True, False
        none = ([0, 0], {})
        midnight, noon = DAY, DAY // 2
        first_flat, both_flat = {0: (flat, 1)}, {0: (flat, 1), 1: (flat, 1)}
        one_reading = [
            (t, (value + move * (t == 30301), ok)) for t, (value, ok) in readings(0, jitter=1)
        ]
        return {
            "all day, on the instants": (readings(0), alike(([288, 288], both_flat))),
            "all day, 2 min after them": (
                readings(120),
                forms(
                    none,
                    ([287, 288], {0: (flat, 2), 1: (moved_day, 2)}),
                    ([287, 287], both_flat),
                    ([287, 287], both_flat),
                    ([288, 288], both_flat),
                ),
            ),
            # The fan runs from 23:00 to 00:45.
            "nine good ones after midnight": (
                readings(120, good=fan(midnight - 3600, midnight + 2700)),
                forms(
                    none,
                    ([11, 10], {0: (flat, 2), 1: (moved_day, 2)}),
                    ([11, 9], first_flat),
                    ([11, 9], first_flat),
                    ([12, 9], first_flat),
                ),
            ),
            "ten good ones up to midnight": (
                readings(120, good=fan(midnight - 3000, midnight)),
                forms(none, ([9, 1], {}), ([9, 0], {}), ([9, 0], {}), ([10, 0], first_flat)),
            ),
            "the same, on the instants": (
                readings(0, good=fan(midnight - 3000, midnight)),
                alike(([10, 0], first_flat)),
            ),
            "five good ones, 10 min apart": (
                readings(120, 600, good=fan(noon, noon + 3000)),
                forms(none, ([10, 0], {0: (flat, 2)}), *[([5, 0], {})] * 3),
            ),
            # Two readings fall in one slot and none in the next.
            "all day, 1 s before and after": (
                readings(0, jitter=1),
                forms(
                    ([1, 0], {}),
                    ([288, 288], {0: (flat, 1), 1: (moved_day, 1)}),
                    ([144, 143], both_flat),
                    ([287, 286], both_flat),
                    ([288, 287], both_flat),
                ),
            ),
            "ten good ones, the same way": (
                readings(0, good=fan(noon - 1, noon + 2999), jitter=1),
                forms(none, ([10, 0], first_flat), ([6, 0], {}), *[([10, 0], first_flat)] * 2),
            ),
            # Up for the first of two readings in a slot, so the first day moved. Flat is wrong there.
            "the reading of 30301 s is up": (
                one_reading,
                forms(
                    ([1, 0], {}),
                    ([288, 288], {0: (flat, 1), 1: (moved_day, 1)}),
                    ([144, 143], both_flat),
                    ([287, 286], {0: (moved_day, 1), 1: (flat, 1)}),
                    ([288, 287], {0: (moved_day, 1), 1: (flat, 1)}),
                ),
            ),
            # Faster than one reading in a slot, the readings that wait become more and more.
            "ten good ones in ten minutes": (
                readings(0, 60, good=fan(noon, noon + 600)),
                forms(([2, 0], {}), ([2, 0], {}), ([3, 0], {}), *[([10, 0], first_flat)] * 2),
            ),
            # Each day moves at noon. With waiting, its samples end with the reading of 04:48.
            "every minute, up from noon": (
                [(t, (low + move * (t % DAY >= noon), True)) for t, _ in readings(0, 60)],
                forms(
                    *[([288, 288], {0: (moved_day, 5), 1: (moved_day, 5)})] * 2,
                    ([288, 288], {0: (moved_day, 1), 1: (moved_day, 1)}),
                    *[([288, 288], both_flat)] * 2,
                ),
            ),
        }


if __name__ == "__main__":
    unittest.main()

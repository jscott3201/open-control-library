"""Engine-only gate step, outside normal discovery (the lint job has no oce).

The frames of the nine rules of `tools/shared-text/sampled-rules.yaml`, on the emitted graphs and the
pinned `oce`. Each test turns readings into the frames of two hosts of the card, written in two ways,
and of a host that breaks the text, and compares what the rule says. The hosts are those of the
counting rules (`counting_rules_host.py`), with one row of values for all inputs of a rule in place of
one status.

- The five rules that hold a reference take a frame on every sample instant and one for each reading.
- The four others take frames on the sample instants only.
- The last class replays three ways to set `sample_ok` on AHU-0023 and AHU-0024. Their cards do not
  say yet which one holds (#534).

An alarm is a frame with yFault and every evaluability output true. All equipment here is assumed.
"""

import math
import re
import unittest

import yaml

from tools.lint.tests.counting_rules_host import Host, streamed
from tools.lint.tests.counting_rules_replay import ROOT, alarm, polled, replay

SOURCE = ROOT / "tools/shared-text/sampled-rules.yaml"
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
                near = (-1, 1, math.nextafter(window, 0) - window, math.nextafter(window, 1e9) - window)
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
                        self.assertEqual(alarm(rule.run(readings)) is None, shift != -1, (start, shift))

    def test_a_frame_on_an_instant_in_a_stop_carries_the_settled_values(self):
        """A plant stops around an instant and the setpoint goes to another value. The host feeds the
        last settled value. One that puts the live reading on the instant hides the fault."""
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

    def test_more_frames_than_the_text_asks_for_can_show_an_alarm(self):
        """The text names two kinds of frames and does not rule out others. Here a host repeats the
        last reading every 60 s or less. The alarm delay ends between two readings, and the second
        one is no longer flat. Only the host with more frames alarms, up to that reading."""
        for rule, window, every, delay in self.rules():
            with self.subTest(rule.fid):
                begin = 6 * every + 5  # flat from here on
                ends = begin + window + delay
                moves = [(3 * every, 6 * every), (ends + 1, math.inf)]
                times = [t for t in self.after_the_instants(2 * window, every) if t != ends]
                readings = self.readings(rule, moves, times)
                frames = rule.both_kinds(readings, 2 * window - 1)
                self.assertIsNone(alarm(rule.run(frames)))
                more = sorted({*(float(t) for t in range(0, 2 * window, every // 10)), *dict(frames)})
                verdicts = rule.run(polled(frames, more))
                shown = [t for t, verdict in verdicts if verdict == "alarm"]
                self.assertLess(ends, shown[0])
                self.assertLess(shown[-1], ends + every)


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
                    readings = [
                        (
                            begin + i * step / 2,
                            self.row(rule.fid, rise if i == 2 * at else 0.1 if 2 <= i <= 2 * last else None),
                        )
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

    def signals(self):
        """For each rule, readings that are up near the instants of one zero of time and down near
        those of a zero half a period away."""
        for rule, step in ((RULES["SYS-0010"], 60), *self.sums()):
            with self.subTest(rule.fid):
                low, high = (
                    ((20.0,), (35.0,))
                    if rule.fid == "SYS-0010"
                    else (self.row(rule.fid, None), self.row(rule.fid, 0.1))
                )
                end = 2 * 3600 + 20 * step
                near = {5 * step} if rule.fid == "SYS-0010" else range(0, end, step)
                for off in (0, step // 2):
                    up = {t + off + d for t in near for d in range(-step // 6, step // 6 + 1, 10)}
                    yield (
                        rule,
                        step,
                        end,
                        off,
                        [(float(t), high if t in up else low) for t in range(0, end + 1, 10)],
                    )

    def test_a_common_zero_and_one_that_is_not(self):
        for rule, step, end, off, readings in self.signals():
            with self.subTest(rule.fid, off=off):
                found = []
                for ahead in (0, step // 2, step, WHOLE_FOR_ALL):
                    time = alarm(rule.run(rule.instants(moved(readings, ahead), end + ahead)))
                    found.append(time and time - ahead)
                self.assertEqual(found[0] is None, off != 0)
                self.assertEqual(found[1] is None, off == 0)
                self.assertEqual(found[2:], [found[0]] * 2)

    def test_readings_near_the_instants(self):
        """The two hosts of the card make the same frames from any readings. A host that also frames
        each reading does not agree with them. One that only repeats the frame of the last instant
        does: there the text is stricter than the rule needs."""
        for rule, step in ((RULES["SYS-0010"], 60), *self.sums()):
            with self.subTest(rule.fid):
                end = 2 * 3600 + 42 * step
                times = awkward_times(step, end)
                for start in (0, 7):  # the first reading, or a restart after it
                    readings = [
                        (t, (20.0 + 9 * (i % 2),) if rule.fid == "SYS-0010" else self.row(rule.fid, rise))
                        for i, t in enumerate(times[start:])
                        for rise in [0.1 if i % 3 else 0.25 if t > 2 * 3600 else None]
                    ]
                    frames = rule.instants(readings, end)
                    right = rule.run(frames)
                    self.assertIsNotNone(alarm(right) if rule.fid != "SYS-0010" else 0)
                    more = sorted({t + part * step for t, _ in frames for part in (0, 0.02, 0.5, 0.98)})
                    repeated = rule.run(polled(frames, more))
                    self.assertEqual(alarms(repeated), alarms(right))
                    self.assertEqual([v for v in repeated if v[0] % step == 0], right)


class DaySampleForms(unittest.TestCase):
    """AHU-0023 and AHU-0024 take samples on 300 s slots, where `sample_ok` is true, and judge a day
    with ten or more. Three ways to set `sample_ok` on a host that frames on every slot instant:

    - (a) true only on the frame of a reading, as the cards ask;
    - (b) kept on the frames of the instants;
    - (c) true on an instant only if a reading came since the last one and belongs to the same day.

    With (a) and (b) the host also makes a frame for each reading. The days begin at a whole multiple
    of 86400 s, and the fan is proven on whenever there is a reading."""

    RULES = {"AHU-0023": (13.0, 2.0), "AHU-0024": (250.0, 100.0)}

    @staticmethod
    def frames(form: str, readings: list[tuple], end: int) -> list[tuple]:
        """Rows of (local_day, sample_ok, setpoint). A reading is a setpoint and whether it is good."""
        own, out = dict(readings), []
        for t, (value, ok) in Host(300).frames(readings, end):
            if form == "c" and t % 300:
                continue
            if form == "a":
                ok = ok and t in own
            elif form == "c":
                since = [r for r in own if t - 300 < r <= t]
                ok = ok and bool(since) and since[-1] // DAY == t // DAY
            out.append((t, (int(t // DAY), ok, value)))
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

    def test_the_three_forms(self):
        print("\nsamples counted in each of two days; for each day judged, (flat, frames that show it):")
        for fid, (value, move) in self.RULES.items():
            for name, (readings, expected) in self.cases(value, move).items():
                for form in "abc":
                    with self.subTest(fid, case=name, form=form):
                        found = self.days(fid, form, readings)
                        print(f"  {fid} {name:34} ({form})", *found)
                        self.assertEqual(found, expected[form])

    @staticmethod
    def cases(low: float, move: float) -> dict:
        """The setpoint is `low` on the first day and higher on each later one, so every day is flat."""

        def readings(after: int, every: int = 300, good=lambda t: True, jitter=0) -> list[tuple]:
            """Readings `after` seconds after the instants. `good` says when the fan is proven on. With
            `jitter` each comes so many seconds later or, the next one, earlier."""
            times = range(after, 2 * DAY + 600, every)
            times = [t + (jitter if i % 2 else -jitter * (i > 0)) for i, t in enumerate(times)]
            return [(float(t), (low + move * min(t // DAY, 1), good(t))) for t in times]

        def fan(begin, end):
            return lambda t: begin <= t < end

        flat, moved_day = True, False
        none = ([0, 0], {})
        midnight = DAY
        return {
            "all day, on the instants": (
                readings(0),
                dict.fromkeys("abc", ([288, 288], {0: (flat, 1), 1: (flat, 1)})),
            ),
            "all day, 2 min after them": (
                readings(120),
                {
                    "a": none,
                    "b": ([287, 288], {0: (flat, 2), 1: (moved_day, 2)}),
                    "c": ([287, 287], {0: (flat, 1), 1: (flat, 1)}),
                },
            ),
            "nine good ones after midnight": (
                readings(120, good=fan(midnight - 3600, midnight + 2700)),
                {
                    "a": none,
                    "b": ([11, 10], {0: (flat, 2), 1: (moved_day, 2)}),
                    "c": ([11, 9], {0: (flat, 1)}),
                },
            ),
            "ten good ones up to midnight": (
                readings(120, good=fan(midnight - 3000, midnight)),
                {"a": none, "b": ([9, 1], {}), "c": ([9, 0], {})},
            ),
            "the same, on the instants": (
                readings(0, good=fan(midnight - 3000, midnight)),
                dict.fromkeys("abc", ([10, 0], {0: (flat, 1)})),
            ),
            "five good ones, 10 min apart": (
                readings(120, 600, good=fan(DAY // 2, DAY // 2 + 3000)),
                {"a": none, "b": ([10, 0], {0: (flat, 2)}), "c": ([5, 0], {})},
            ),
            # Two readings fall in one slot and none in the next, so (c) has half of the samples.
            "all day, 1 s before and after": (
                readings(0, jitter=1),
                {
                    "a": ([1, 0], {}),
                    "b": ([288, 288], {0: (flat, 1), 1: (moved_day, 1)}),
                    "c": ([144, 143], {0: (flat, 1), 1: (flat, 1)}),
                },
            ),
            "ten good ones, the same way": (
                readings(0, good=fan(DAY // 2 - 1, DAY // 2 + 2999), jitter=1),
                {"a": none, "b": ([10, 0], {0: (flat, 1)}), "c": ([5, 0], {})},
            ),
        }


if __name__ == "__main__":
    unittest.main()

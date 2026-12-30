"""Engine-only gate step, outside normal discovery (the lint job has no oce).

The frames of the nine rules of `tools/shared-text/sampled-rules.yaml`, on the emitted graphs and the
pinned `oce`. Each test turns readings into the frames of two hosts of the card, written in two ways,
and of a host that breaks the text, and compares what the rule says. The hosts are those of the
counting rules (`counting_rules_host.py`), with one row of values for all inputs of a rule in place of
one status.

- The five rules that hold a reference take a frame on every sample instant and one for each reading.
- The four others take frames on the sample instants only.
- `Stops` replays the four rules that go on through a stop of the plant, with the instants only in it
  and separate readings for each input. Its host does what the words of the shared text say.
- `FirstFrame` replays the start of the nine rules with more than one input
  (`tools/shared-text/first-frame.yaml`), while one input has no reading yet.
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
from bisect import bisect_left
from pathlib import Path
from random import Random

import yaml

from tools.lint import shared_text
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
FIRST_FRAME = ROOT / "tools/shared-text/first-frame.yaml"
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


def together(inputs: list[list[tuple]]) -> list[tuple]:
    """The rows of a rule from the readings (time, value) of each of its inputs: one row for each time
    with a reading, with the last value of every input, from the time on when each has one."""
    first = max(readings[0][0] for readings in inputs)
    times = sorted({t for readings in inputs for t, _ in readings if t >= first})
    return list(zip(times, zip(*([v for _, v in polled(r, times)] for r in inputs)), strict=True))


def said(source: Path, name: str, groups: list, choices: dict) -> dict:
    """What a host does by the words of a shared text. Each choice has the phrases that a host can
    follow. With another of them in the text the host does something else. With none of them it does
    what stands under None, and without that the choice is open and this fails."""
    text = yaml.safe_load(source.read_text(encoding="utf-8"))["texts"][name]
    words, does = shared_text.render(text, {"groups": groups}), {}
    for choice, phrases in choices.items():
        found = [meaning for phrase, meaning in phrases.items() if phrase and phrase in words]
        if not found and None in phrases:
            found = [phrases[None]]
        if len(found) != 1:
            raise AssertionError(f"{source.name}, {name!r}: {len(found)} phrases on {choice!r}")
        [does[choice]] = found
    return does


# The sides of the two ends of a stop. A changed decision is one line here and one in the shared text.
COMMAND_BELONGS, END_BELONGS = True, False
SAID = said(
    SOURCE,
    "stop",
    [],
    {
        "each_reading": {
            "makes a frame on the sample instants only, with the last settled values": False,
            "makes a frame on the sample instants and for each reading, with the last": True,
        },
        "used": {"makes no frame and is never used:": False, "makes no frame.": True},
        "stands_until": {
            "an input stands until its first reading after that time.": "its reading",
            "an input stands until that time ends.": "the end",
        },
        "reads_again": {
            "When that time ends, the host reads every input again, also one that it otherwise "
            "receives only on a change.": True,
            None: False,
        },
        "together": {"comes when every input has been read again,": True, None: False},
        "carries": {
            "with the last reading of every input and the time of the last of these readings.": "the last",
            "with the first reading of every input and the time of the last of these readings.": "the first",
        },
        "holds_all": {"still carries the last settled values of all inputs": True, None: False},
        "hides": {"the verdict stays NO_EVAL until that frame.": True, None: False},
        "goes_on": {
            "A stop that begins before that frame goes on with the one before: no reading between the "
            "two is used, and the values from before the first one stand.": True,
            None: False,  # a reading between the two is the last settled value in the second one
        },
        "short_runs": {
            "While a plant stops again and again within the time that the readings need, the verdict "
            "stays NO_EVAL.": "NO_EVAL",
            None: "a verdict",
        },
        "delay_starts": {
            "the alarm delay starts only at the next frame.": "at the next frame",
            "the alarm delay starts at the end of the window.": "at the end of the window",
        },
        "shows_at_a_reading": {
            "shows at the first frame for a reading after it.": True,
            "shows at the first frame after it.": False,
        },
        "clock_first": {
            "All of this goes before the clock condition.": False,
            "All of this goes after the clock condition.": True,
        },
        "command": {
            "stamped at the command belongs to it": True,
            "stamped at the command does not": False,
        },
        "end": {"stamped at its end does not": False, "stamped at its end belongs to it": True},
    },
)


# When the card says that an alarm goes out over a stop, or fails to show after it: the other input has
# been within its tolerance of the reference for a window, on one of the frames that are True here.
GOES_OUT = said(
    SOURCE,
    "stands",
    [],
    {
        "timed": {
            "has been within its tolerance of the reference for a window, the time in the stop "
            "included": "from the reference",
            "has stood for a window, the time in the stop included": "from the last move",
        },
        # The late alarms that can fail to show, by what ends in the stop or goes on over it.
        "late": {
            "one that has not shown yet can fail to show": ("falls due", "the window ends", "the delay"),
            "one that falls due in that time, or whose flat window ends in it, can fail to show": (
                "falls due",
                "the window ends",
            ),
        },
        "instant": {"on a sample instant before the first frame for a reading": True, None: False},
        "within": {"if the new reading still lies within that tolerance": True, None: False},
        "on_instant": {"the frame falls on a sample instant.": True, None: False},
        "back": {
            "has moved away from the reference by its tolerance or more.": "from the reference",
            "has moved by its tolerance or more.": "from the held value",
        },
        "delays": {"If the fault lasts, the alarm comes back, or shows, about one alarm delay after": 1},
        "whose": {
            "finding of an alarm that the host showed before the stop": "shown",
            "finding of an alarm that stood": "risen",
        },
        "finding": {"stays 'not judged since'.": "not judged since", "is cleared.": "cleared"},
    },
)


def stands(rule: Rule) -> bool:
    """Whether the card names that an alarm that stands can go out over a stop."""
    return "stands" in CARDS[rule.fid]["texts"]


class Frames(list):
    """The frames of a host, and the times (from, to) in which it shows NO_EVAL whatever the rule says."""

    hidden: list[tuple]


class StopHost:
    """The host of the text on a stop, for one rule. What it does with the frames, the readings and the
    verdict of a stop comes from that text, and a case names what a host does against it."""

    def __init__(self, rule: Rule, **wrong):
        self.rule = rule
        self.command = wrong.pop("command", COMMAND_BELONGS)
        self.end_belongs = wrong.pop("end_belongs", END_BELONGS)
        self.does = {k: v for k, v in SAID.items() if k not in ("command", "end")} | wrong
        assert self.does.keys() == SAID.keys() - {"command", "end"}, wrong

    def within(self, time: float, stops: list[tuple]) -> bool:
        return any(
            begin < time < until
            or (time == begin and self.command)
            or (time == until and self.end_belongs)
            for begin, until in stops
        )

    def waits(self, settled: list[list[tuple]], stops: list[tuple]) -> list[tuple]:
        """For each stop its begin, its end and the first frame for a reading after it: when the last
        input was read again. It never comes if one input is silent. A stop that begins before it goes on
        with the one before, or on a host against the text cuts that wait short."""
        found = []
        for begin, until in stops:
            later = [r[bisect_left(r, until, key=lambda reading: reading[0]) :] for r in settled]
            read = max(r[0][0] if r else math.inf for r in later)
            if found and begin < found[-1][2]:
                before = found.pop()
                if self.does["goes_on"]:
                    begin = before[0]
                else:
                    found.append((*before[:2], begin))
            found.append((begin, until, read))
        return found

    def frames(self, inputs: list[list[tuple]], stops: list[tuple], end: float) -> Frames:
        """The frames from the readings (time, value) of each input."""
        does = self.does
        if does["clock_first"]:  # each reading has its frame, also in a stop
            stops = []
        settled = [[r for r in readings if not self.within(r[0], stops)] for readings in inputs]
        waits = self.waits(settled, stops) if does["together"] else []
        if waits:  # two stops that are one have no settled reading between them
            stops = [(begin, until) for begin, until, _ in waits]
            settled = [[r for r in readings if not self.within(r[0], stops)] for readings in settled]

        def waiting(time):
            return any(until <= time < read for _, until, read in waits)

        def held(time):
            """The time whose last settled reading an input carries: before the first frame for a reading
            after a stop, that is a moment in the stop."""
            ends = [until for _, until, read in waits if until <= time < read]
            return math.nextafter(ends[0], 0) if ends else time

        times = {t for r in settled for t, _ in r if not waiting(t)}
        times |= {float(t) for t in range(0, int(end) + 1, self.rule.step)}
        if does["each_reading"]:
            times |= {t for r in inputs for t, _ in r if self.within(t, stops)}
        times = sorted(t for t in times if t >= max(r[0][0] for r in settled))
        if does["stands_until"] == "the end":  # then an instant has no value until the inputs are read
            times = [t for t in times if not waiting(t)]
        by_time = {}
        moments = [held(t) for t in times]
        for name, source, at in (
            ("held", settled, moments),
            ("settled", settled, times),
            ("all", inputs, times),
        ):
            by_time[name] = list(zip(*([v for _, v in polled(r, at)] for r in source)))
        rows = []
        for i, t in enumerate(times):
            source = "held" if waiting(t) and does["holds_all"] else "settled"
            # Outside a stop, the last reading of every input, also one from the stop.
            source = "all" if does["used"] and not self.within(t, stops) else source
            rows.append(by_time[source][i])
            if does["carries"] == "the first" and t in (read for *_, read in waits):
                [until] = [until for _, until, read in waits if read == t]
                since = [bisect_left(r, until, key=lambda reading: reading[0]) for r in settled]
                rows[-1] = tuple(r[k][1] for r, k in zip(settled, since, strict=True))
        frames = Frames(zip(times, rows, strict=True))
        frames.hidden = [(begin, read if does["hides"] else until) for begin, until, read in waits]
        frames.hidden = frames.hidden if does["together"] else stops
        right = does["together"] and does["holds_all"] and does["goes_on"]
        right = right and does["stands_until"] == "its reading" and does["carries"] == "the last"
        if right and not (does["used"] or does["each_reading"]):
            assert frames == self.again(settled, waits, end)
        return frames

    def again(self, settled: list[list[tuple]], waits: list[tuple], end: float) -> list[tuple]:
        """The frames written a second time: a host that never sees the readings of a stop, and for which
        those from the end of the stop on arrive all at once, with the time of the last of them."""
        inputs = []
        for readings in settled:
            arrives = {}
            for t, value in readings:
                [t] = [read for _, until, read in waits if until <= t < read] or [t]
                arrives[t] = value
            arrives.pop(math.inf, None)
            inputs.append(sorted(arrives.items()))
        return self.rule.both_kinds(together(inputs), end)


class Stops(unittest.TestCase):
    """The four rules that go on through a stop of the plant. That time runs from the stop command until
    the plant has settled. Each input has its own readings, every 600 s: the setpoint 5 s after each
    multiple and the other input 300 s later, unless a case says otherwise. When the stop ends the host
    reads both again, `again` seconds later, or never for None. `shown` are the alarms that the host
    shows: it hides the verdict from the stop command to the first frame for a reading after the stop."""

    WINDOW, OTHER_WINDOW = 604800, 259200
    HALF_DAY = 43200
    # What the other input reads when it is even, on the rules that judge whether it moves.
    HELD = {"CHW-0002": 50.0, "HW-0006": 50.0, "HW-0008": 5.0}

    def rules(self):
        """Each rule with its window, a value and one out of its tolerance, and the other input: one
        that varies, or on CHW-0003 a valve below its limit."""
        for fid, card in CARDS.items():
            if "stop" in card["texts"]:
                value, move, (low, high), delay = ReferenceRules.SIGNALS[fid]
                self.assertEqual(delay, DAY)

                def other(t, low=low, high=high):
                    return low if (t + 600) % 7200 < 3600 else high

                yield RULES[fid], RULES[fid].step, value, value + move, other

    @staticmethod
    def frames(rule, live, stops, end, at=(5, 305), every=600, again=(5, 5), **wrong) -> Frames:
        """The frames of the card from the values `live(t)`. Each input is read at 0 and then `at` seconds
        after each multiple of `every`, or for None it is sent only when it changes. `wrong` is what the
        host does against the text."""
        host, inputs = StopHost(rule, **wrong), []
        for i, seconds in enumerate(at):
            values = {t: live(t)[i] for t in map(float, range(0, end, 300))} if seconds is None else {}
            sent = {t: v for t, v in values.items() if t == 0 or v != values[t - 300]}
            if seconds is not None:
                times = [0.0, *(float(t + seconds) for t in range(every, end - seconds + 1, every))]
                sent = {t: live(t)[i] for t in times}
            if again[i] is None:  # silent from the first stop on
                sent = {t: v for t, v in sent.items() if t < stops[0][0]}
            elif host.does["reads_again"]:
                times = [float(until + again[i]) for _, until in stops if until + again[i] <= end]
                sent |= {t: live(t)[i] for t in times}
            inputs.append(sorted(sent.items()))
        return host.frames(inputs, stops, end)

    @staticmethod
    def verdicts(rule: Rule, frames: Frames) -> list[tuple]:
        """(time, verdict) of each frame whose verdict the host does not hide."""
        return [f for f in rule.run(frames) if not any(a <= f[0] < b for a, b in frames.hidden)]

    def shown(self, rule: Rule, frames: Frames) -> list[tuple]:
        """The first and the last frame of each alarm that the host shows."""
        return spans(self.verdicts(rule, frames))

    def stuck(self, value, away, other, since: float, until: float = math.inf):
        """A reset that moves its setpoint every two hours, but for the time in which it is stuck."""

        def live(t):
            moves = (t + 600) % 14400 >= 7200 or since - 600 <= t < since or until <= t < until + 1200
            return (value if since <= t < until or not moves else away, other(t))

        return live

    def test_the_text_names_the_ends_as_the_host_takes_them(self):
        self.assertEqual((SAID["command"], SAID["end"]), (COMMAND_BELONGS, END_BELONGS))

    def test_a_reading_of_the_stop_is_never_used(self):
        """After the stop the setpoint and the other input are read 300 s apart, and the reading of one
        could go out with the last value of the other. A host that takes the reading of the stop there
        raises an alarm on a sound plant and hides the fault of another, for good or for two
        windows and the alarm delay."""
        for rule, window, value, away, other in self.rules():
            end, high = 3 * window, 95.0 if rule.fid == "CHW-0003" else other(3600)
            first = window + DAY + self.HALF_DAY * 2 // 3 + 5  # 08:00:05 of the day it falls due
            nights = [(n * DAY + 72000, n * DAY + 115200) for n in range(end // DAY)]

            def at_night(t):
                return (t - 72000) % DAY < self.HALF_DAY and t >= 72000

            def even(t, value=value, high=high):  # sound: the load does not vary, and is 0 in a stop
                return (value, 0.0 if at_night(t) else high)

            def leaves(t, value=value, away=away, other=other):  # stuck, but for each stop
                return (away if at_night(t) else value, other(t))

            with self.subTest(rule.fid, case="sound"):
                right = self.shown(rule, self.frames(rule, even, nights, end))
                apart = {"again": (5, 305), "together": False, "used": True}
                wrong = self.shown(rule, self.frames(rule, even, nights, end, **apart))
                self.assertEqual(right, [])
                self.assertEqual([a for a, _ in wrong[:1]], [] if rule.fid == "CHW-0003" else [first])
            with self.subTest(rule.fid, case="stuck"):
                right = self.shown(rule, self.frames(rule, leaves, nights, end, at=(305, 5)))
                self.assertEqual([a for a, _ in right], [first])
                apart["again"] = (305, 5)
                wrong = self.frames(rule, leaves, nights, end, at=(305, 5), **apart)
                self.assertEqual(self.shown(rule, wrong), [])
            with self.subTest(rule.fid, case="settled just before an instant"):
                stop, end = (2 * window - 40000, 2 * window - 60), 5 * window - 1

                def once(t, stop=stop, value=value, away=away, other=other):
                    return (away if stop[0] <= t < stop[1] else value, other(t))

                minute = {"again": (65, 65)}
                right = self.shown(rule, self.frames(rule, once, [stop], end, **minute))
                self.assertEqual([a for a, _ in right], [window + DAY + 5])
                wrong = self.frames(rule, once, [stop], end, **minute, used=True)
                wrong = self.shown(rule, wrong)
                self.assertEqual([a for a, _ in wrong], [window + DAY + 5, 4 * window + DAY + 5])
                self.assertLess(wrong[0][1], stop[0])  # and out on the instant, before it is shown

    def test_a_reading_at_either_end_of_the_stop(self):
        """A reading exactly at the stop command, or exactly when the plant has settled, that is also on
        a sample instant. It is the reference for a window, so the side on which it falls counts."""
        for rule, window, value, away, other in self.rules():
            instant, end, late = 2 * window, 5 * window, 4 * window + DAY
            at = {"at": (0, 300), "again": (0, 0)}

            # The setpoint is stuck, and it leaves with the stop command.
            def falls(t, value=value, away=away, other=other):
                return (away if instant <= t < instant + 40000 else value, other(t))

            stop = [(instant, instant + 40000)]
            for belongs in (True, False):
                with self.subTest(rule.fid, command=belongs):
                    frames = self.frames(rule, falls, stop, end, **at, command=belongs)
                    self.assertEqual(dict(frames)[instant][0], value if belongs else away)
                    found = [a for a, _ in self.shown(rule, frames)]
                    self.assertEqual(found, [window + DAY] + [late] * (not belongs))
            self.assertEqual(
                self.frames(rule, falls, stop, end, **at),
                self.frames(rule, falls, stop, end, **at, command=COMMAND_BELONGS),
            )

            # The setpoint is stuck at another value from the moment on when the plant has settled.
            def new(t, value=value, away=away, other=other):
                return (value if t >= instant else away, other(t))

            stop = [(instant - 40000, instant)]
            for belongs in (True, False):
                with self.subTest(rule.fid, end=belongs):
                    frames = self.frames(rule, new, stop, end, **at, end_belongs=belongs)
                    self.assertEqual(dict(frames)[instant][0], away if belongs else value)
                    found = [a for a, _ in self.shown(rule, frames)]
                    self.assertEqual(found, [window + DAY] + [late] * belongs)
            self.assertEqual(
                self.frames(rule, new, stop, end, **at),
                self.frames(rule, new, stop, end, **at, end_belongs=END_BELONGS),
            )

    def test_a_value_sent_only_on_a_change(self):
        """The setpoint is sent only when it changes. On a sound plant it changes in a stop: once, or in the
        stop of every night. A host that never uses that message and does not read again after the stop
        keeps the old value, and the alarm comes and stays."""
        for rule, window, value, away, other in self.rules():
            due, half = window + DAY, window // 2 // 600 * 600
            nights = [(n * DAY + 72000, n * DAY + 115200) for n in range(3 * window // DAY)]

            def once(t, half=half, value=value, away=away, other=other):
                return (away if t >= half + 7200 else value, other(t))

            def nightly(t, value=value, away=away, other=other):  # at 02:00, from the second day on
                return (away if t >= DAY and (t - 7200) // DAY % 2 else value, other(t))

            old = {"reads_again": False, "together": False}
            # Seen once, the change is the reference from the next instant on. A setpoint that stands
            # from there on alarms a window and a day later, as it should.
            for live, stops, end in (
                (once, [(half, half + self.HALF_DAY)], 2 * window + DAY),
                (nightly, nights, 3 * window),
            ):
                with self.subTest(rule.fid, case=live.__name__):
                    frames = self.frames(rule, live, stops, end, at=(None, 305))
                    self.assertEqual(self.shown(rule, frames), [])
                    # And that is a verdict: quiet after each stop, not one that stays hidden.
                    quiet = [t for t, v in self.verdicts(rule, frames) if v == "quiet"]
                    for (_, until), (begin, _) in zip(stops, [*stops[1:], (end, end)], strict=True):
                        if until < end:
                            self.assertTrue([t for t in quiet if until <= t < begin], (until, begin))
                    frames = self.frames(rule, live, stops, end, at=(None, 305), **old)
                    [first, *_] = shown = self.shown(rule, frames)
                    late = 305 if live is once else 115505 - 86400  # the first reading that is shown
                    self.assertEqual(first[0], due + late)
                    self.assertGreaterEqual(shown[-1][1], end - 15 * HOUR)  # up to the last stop

    def flat(self, rule: Rule, last_move, stop: tuple, moves_after=None, new=None, levels=None):
        """A stuck setpoint, and another input that varies, that stands from the reading at `last_move` on
        and that moves again when the stop ends, or later. In the stop it reads something else. `new` is
        what it reads from the end of the stop until it moves, if not the value from before the stop.
        `levels` are the two values between which it varies. It stands at the first."""
        [(value, other)] = [(v, o) for r, _, v, _, o in self.rules() if r is rule]
        low, high = levels or (other(0), other(3600))
        moves_after = stop[1] if moves_after is None else moves_after

        def live(t):
            if stop[0] <= t < stop[1]:
                return (value, 0.0 if low else 99.0)
            if last_move <= t < moves_after:
                return (value, low if t < stop[1] or new is None else new)
            around = last_move - 7200 <= t < last_move or moves_after <= t < moves_after + 7200
            return (value, high if around else {other(0): low, other(3600): high}[other(t)])

        return live

    @staticmethod
    def tolerance(rule: Rule) -> float:
        """Below this distance from the reference the other input counts as flat."""
        graph = rule.graph.with_name("graph.oce").read_text("utf-8")
        flat = r"block (?!sp)\w+Flat = CDL\.Reals\.LessThreshold\(t = ([\d.]+)\)"
        [found] = re.findall(flat, graph)
        return float(found)

    def judged(self) -> list[Rule]:
        """The rules whose card says that an alarm that stands can go out: they time how long the other
        input is flat."""
        rules = [rule for rule, *_ in self.rules()]
        for rule in rules:
            graph = rule.graph.with_name("graph.oce").read_text("utf-8")
            self.assertEqual(stands(rule), bool(re.search(r"^out y\w+Varied ", graph, re.M)), rule.fid)
        return [rule for rule in rules if stands(rule)]

    @staticmethod
    def days_to_clear(rule: Rule) -> int:
        words = r"after (\d+) days that were judged for 5 h or more each without an alarm, and more than "
        text = rule.graph.with_name("card.md").read_text("utf-8")
        [days] = re.findall(words + r"\1 × 24 h after the last fresh start", text)
        return int(days)

    def finding(self, rule: Rule, verdicts: list[tuple]) -> str:
        """What the card makes of an alarm that was shown, from the verdicts that the host shows: one that
        stands no more is 'not judged since' until it is cleared."""
        state, hours = "none", {}
        for (time, verdict), (then, _) in zip(verdicts, [*verdicts[1:], verdicts[-1]], strict=True):
            if verdict == "alarm":
                state, hours = "active", {}
            elif state != "none":
                if verdict == "quiet":
                    hours[time // DAY] = hours.get(time // DAY, 0) + min(then - time, HOUR)
                judged = sum(seconds >= 5 * HOUR for seconds in hours.values())
                clears = verdict == "quiet" and judged >= self.days_to_clear(rule)
                state = "cleared" if clears or state == "cleared" else "not judged since"
        return state

    def follows(self, rule: Rule, points: list[tuple], since: float = -math.inf):
        """A setpoint that is stuck from `since` on, and another input that takes the value of each point
        (time, share) from that time on: so many tolerances from its value in `HELD`. Before the first
        point, and from a point without a share on, it varies between 0 and 2, and is at 0 on every
        sample instant."""
        [(value, away)] = [(v, a) for r, _, v, a, _ in self.rules() if r is rule]
        held, tolerance = self.HELD[rule.fid], self.tolerance(rule)

        def other(t):
            share = ([None] + [s for p, s in points if p <= t])[-1]
            share = 2 * ((t + 600) % 7200 >= 3600) if share is None else share
            return held + share * tolerance

        return self.stuck(value, away, other, since)

    def test_the_order_of_the_first_readings_after_a_stop(self):
        """The other input was flat for almost one window before the stop, and the window ends in it, with
        no sample instant after that in the stop. The host of the card waits until both inputs were read
        again, and the alarm stands in each order. A host with a frame for the first of the two loses it
        for a day where the setpoint comes first, be it by one second. A host with a frame for each
        reading in the stop loses it in each order. CHW-0003 loses it on no host."""
        cases = {
            self.WINDOW: ((1492000, 1532000), 1511405, 1618805),
            self.OTHER_WINDOW: ((578800, 618800), 598205, 705605),
        }
        for rule, window, *_ in self.rules():
            stop, ends, back = cases[window]
            live, end = self.flat(rule, ends - window, stop), 3 * window
            whole = [(window + DAY + 5, end)]
            gone = [(window + DAY + 5, stop[0] - 395), (back, end)] if stands(rule) else whole
            for again in ((5, 5), (305, 5), (5, 305), (5, 6)):
                hosts = {
                    "card": ({}, whole),
                    "a frame for the first": ({"together": False}, gone if again[0] < again[1] else whole),
                    "a frame for each in the stop": ({"each_reading": True}, gone),
                }
                for name, (wrong, expected) in hosts.items():
                    with self.subTest(rule.fid, again=again, host=name):
                        frames = self.frames(rule, live, [stop], end, at=(5, 5), again=again, **wrong)
                        self.assertEqual(self.shown(rule, frames), expected)

    def test_an_instant_in_a_stop_can_end_an_alarm(self):
        """The fault is there all the time. A sample instant in the stop carries the held value of the other
        input. If that value has stood for a window by then, the time in the stop included, the alarm
        goes out. It is back a day after the other input has moved, which can be long after it was read
        again. Until then the host shows NO_EVAL or, for a day at most, quiet: fewer days than the card
        asks for before it clears an alarm that is 'not judged since'. A plant that is sound from the
        stop on has its finding cleared."""
        for rule in self.judged():
            window, instant = rule.step, 2 * rule.step
            stop, end = (instant - 20000, instant + 20000), 4 * window
            until, over = stop[1], instant - window
            # The last move of the other input, when it moves again, and when the alarm is back.
            cases = {
                "the window is over": (over - 7195, until, until + 105),
                "over on the instant": (over, until, until + 105),
                "5 s short": (over + 5, until, None),
                "read again, and moves ten hours later": (over - 7195, until + 36000, until + 36405),
            }
            for name, (last, moves, back) in cases.items():
                live, at = self.flat(rule, last, stop, moves), (305, last % 600)
                for again in ((5, 5), (305, 5), (5, 305)):
                    with self.subTest(rule.fid, case=name, again=again):
                        frames = self.frames(rule, live, [stop], end, at=at, again=again)
                        found = self.shown(rule, frames)
                        if back is None:
                            self.assertEqual(found, [(window + DAY + 5, end)])
                            continue
                        # With the other input read last, the first frame for a reading waits for it.
                        wait = 300 if again == (5, 305) and moves == until else 0
                        [(_, last_shown), (first, _)] = found
                        self.assertLess(last_shown, stop[0])
                        self.assertAlmostEqual(first, back + wait + DAY, delta=5)
                        verdicts = [f for f in rule.run(frames) if until <= f[0] < first]
                        self.assertNotIn("alarm", dict(verdicts).values())
                        quiet = [t for t, verdict in verdicts if verdict == "quiet"]
                        self.assertLessEqual(quiet[-1] - quiet[0], DAY)
                        verdicts = [f for f in self.verdicts(rule, frames) if f[0] < first]
                        self.assertEqual(self.finding(rule, verdicts), GOES_OUT["finding"])
            with self.subTest(rule.fid, case="sound from the stop on"):
                live, until = self.flat(rule, over - 7195, stop), stop[1]
                [(value, away, other)] = [(v, a, o) for r, _, v, a, o in self.rules() if r is rule]

                def mended(t, live=live, until=until, value=value, away=away, other=other):
                    return live(t) if t < until else (away if t // 7200 % 2 else value, other(t))

                days = self.days_to_clear(rule)
                for after, expected in ((days - 2, "not judged since"), (days + 2, "cleared")):
                    frames = self.frames(rule, mended, [stop], until + after * DAY)
                    self.assertEqual(self.finding(rule, self.verdicts(rule, frames)), expected)

    def test_an_instant_before_the_inputs_are_read_again(self):
        """The plant settles one minute before a sample instant. The frame on it still carries the last
        settled values of both inputs, also of one that was read again before it, and its verdict is not
        shown. So the alarm goes out as with an instant in the stop, in each order of the readings. With
        both read before the instant it stands. A host that puts the new value on the instant has it as
        its reference, and the alarm is back only a day after the other input has moved from there."""
        for rule in self.judged():
            window, instant = rule.step, 2 * rule.step
            stop = (instant - 40000, instant - 60)
            live = self.flat(rule, instant - window - 7195, stop)
            for again, back in (((65, 65), 305), ((5, 65), 305), ((65, 5), 305), ((5, 6), None)):
                with self.subTest(rule.fid, again=again):
                    args = (rule, live, [stop], 4 * window, (305, 305), 600, again)
                    frames = self.frames(*args)
                    [(_, last), *later] = self.shown(rule, frames)
                    self.assertEqual([a for a, _ in later], [instant + back + DAY] if back else [])
                    if back:
                        self.assertLess(last, stop[0])
                        self.assertEqual(dict(frames)[instant], live(stop[0] - 1))
                    if again == (65, 5):
                        [_, (first, _)] = self.shown(rule, self.frames(*args, holds_all=False))
                        self.assertEqual(first, instant + 7505 + DAY)

    def test_an_input_that_is_never_read_again(self):
        """One input is silent from the stop on. No frame for a reading comes any more and the verdict stays
        NO_EVAL. A host that shows the verdict from the end of the stop on shows the one that stands on the
        values from before the stop, at each instant."""
        for rule, window, value, away, other in self.rules():
            stop, end = (window + DAY + 40000, window + DAY + 80000), 4 * window

            def live(t, value=value, away=away, other=other):  # stuck up to the stop, then sound
                return (value if t < stop[1] or t // 7200 % 2 else away, other(t))

            for again in ((None, 5), (5, None)):
                with self.subTest(rule.fid, again=again):
                    frames = self.frames(rule, live, [stop], end, again=again)
                    self.assertEqual(frames.hidden, [(stop[0], math.inf)])
                    after = [f for f in frames if f[0] >= stop[0]]
                    settled = [f for f in frames if f[0] < stop[0]][-1][1]
                    self.assertEqual(after, [(k * window, settled) for k in (2, 3, 4)])
                    [(first, last)] = self.shown(rule, frames)
                    self.assertEqual((first, last), (window + DAY + 5, stop[0] - 95))
                    wrong = self.frames(rule, live, [stop], end, again=again, hides=False)
                    on_instants = [v for t, v in rule.run(wrong) if t >= stop[1]]
                    self.assertEqual(wrong.hidden, [stop])
                    self.assertEqual(on_instants[0], "alarm")

    def test_a_new_reading_on_each_side_of_the_tolerance(self):
        """The fault is there all the time. The other input is even from half a window before a sample
        instant on, its window ends in the stop, and no instant follows in it. Both inputs are read when the
        plant has settled. If the new reading lies within the tolerance, the alarm goes out at that frame,
        and it is back a day after the input has moved, ten hours after it was read again. Else it stands,
        and so it does where the input is even from half a window before the stop only."""
        for rule in self.judged():
            window, tolerance, value = rule.step, self.tolerance(rule), self.HELD[rule.fid]
            last = window + window // 2
            stop = (last + window - 16400, last + window + 33600)
            moves, end = stop[1] + 36000, stop[1] + 36000 + 2 * DAY
            levels = (value, value + 2 * tolerance)
            early = [(stop[0] - window // 2, 0, False)]
            for since, share, goes in early + [
                (last, share, abs(share) < 1) for share in (0, 0.5, -0.5, 0.99, 1, 2, -2)
            ]:
                live = self.flat(rule, since, stop, moves, value + share * tolerance, levels)
                with self.subTest(rule.fid, since=since, share=share):
                    at = {"at": (300, 0), "again": (0, 0)}
                    frames = self.frames(rule, live, [stop], end, **at)
                    self.assertEqual(dict(rule.run(frames))[stop[1]], "NO_EVAL" if goes else "alarm")
                    whole = (window + DAY, end)
                    out = [(window + DAY, stop[0] - 100), (moves + DAY, end)]
                    self.assertEqual(self.shown(rule, frames), out if goes else [whole])

    def test_a_late_alarm_while_the_other_input_is_even(self):
        """The alarm falls due in the stop, or the flat window ends in it, or the window ends before it and
        the delay after it. The other input was even for a window when both are read again. With a new
        reading within the tolerance no alarm shows, however long the input stays there: only a day after
        it has moved, ten hours after the stop. A reading exactly at the tolerance has moved. With an
        input that varies the alarm shows as on CHW-0003. Until it shows there is no finding."""
        cases = {  # the fault begins, the stop, the other input is even from here on
            self.WINDOW: {
                "falls due": (800005, (1490000, 1545600), 915600),
                "the window ends": (920405, (1495600, 1545600), 920400),
                "the delay": (-math.inf, (640000, 680000), 60000),
            },
            self.OTHER_WINDOW: {
                "falls due": (255005, (600000, 680000), 390600),
                "the window ends": (402005, (631600, 681600), 402000),
                "the delay": (-math.inf, (300000, 330000), 60000),
            },
        }
        for rule in self.judged():
            for case, (since, stop, even) in cases[rule.step].items():
                read, moves = stop[1] + 5, stop[1] // 600 * 600 + 36000
                on_time = {"falls due": read, "the window ends": read + DAY}
                on_time = on_time.get(case, rule.step + DAY + 5)
                back = moves + 5 + GOES_OUT["delays"] * DAY
                for share in (None, 0, 0.5, -0.5, 0.99, -0.99, 1, -1, 2, -2):
                    fails = share is not None and abs(share) < 1 and case in GOES_OUT["late"]
                    points = [(even, 0), (stop[1], share), (moves, 2), (moves + 7200, None)]
                    live = self.follows(rule, points if share is not None else [], since)
                    with self.subTest(rule.fid, case=case, share=share):
                        end = moves + 2 * DAY
                        frames = self.frames(rule, live, [stop], end, at=(5, 5))
                        first = back if fails else on_time
                        self.assertEqual([a for a, _ in self.shown(rule, frames)], [first])
                        before = [f for f in self.verdicts(rule, frames) if f[0] < first]
                        self.assertEqual(self.finding(rule, before), "none")
                        self.assertEqual(dict(rule.run(frames))[read] == "NO_EVAL", fails)
                        if share == 0:  # and it never moves
                            live = self.follows(rule, [(even, 0)], since)
                            frames = self.frames(rule, live, [stop], end + 2 * DAY, at=(5, 5))
                            self.assertEqual(self.shown(rule, frames), [])

    def test_an_alarm_that_rises_while_the_verdict_is_hidden(self):
        """It is there on a sample instant in the stop and gone at the first frame for a reading, because the
        other input is even. The host never showed it, so there is no finding."""
        cases = {self.WINDOW: (680000, 1300000, 640000), self.OTHER_WINDOW: (340000, 600000, 300000)}
        for rule in self.judged():
            begin, until, even = cases[rule.step]
            with self.subTest(rule.fid):
                live = self.follows(rule, [(even, 0)])
                frames = self.frames(rule, live, [(begin, until)], until + DAY, at=(5, 5))
                verdicts = {"risen": rule.run(frames), "shown": self.verdicts(rule, frames)}
                self.assertEqual(alarms(verdicts["risen"]), [2 * rule.step])
                self.assertEqual(self.finding(rule, verdicts[GOES_OUT["whose"]]), "none")

    def test_the_first_frame_carries_the_last_reading_of_each_input(self):
        """The other input was even for a window. It is read when the plant has settled and once more ten
        minutes later, and the setpoint answers after half an hour. Only the last of the two readings
        counts. A host that takes the first one loses an alarm that stands, or keeps one that goes out."""
        cases = {
            self.WINDOW: ((1495600, 1710000), 1100000),
            self.OTHER_WINDOW: ((600000, 690000), 420000),
        }
        for rule in self.judged():
            stop, even = cases[rule.step]
            read, end, due = stop[1] + 1800, stop[1] + 3 * DAY, rule.step + DAY
            whole = [(due, end)]
            out = [(due, stop[0] - 400 if rule.step == self.WINDOW else stop[0] - 600)]
            back = [*out, (read + 600 + DAY, end)]
            for first, last, card, other in ((0.5, 2, whole, back), (2, 0.5, out, whole)):
                live = self.follows(rule, [(even, 0), (stop[1], first), (stop[1] + 600, last)])
                args = {"at": (None, 0), "again": (1800, 0)}
                for wrong, expected in (({}, card), ({"carries": "the first"}, other)):
                    with self.subTest(rule.fid, first=first, last=last, **wrong):
                        frames = self.frames(rule, live, [stop], end, **args, **wrong)
                        carried = live(stop[1] if wrong else read)
                        self.assertEqual((frames.hidden[0][1], dict(frames)[read]), (read, carried))
                        self.assertEqual(self.shown(rule, frames), expected)

    def test_a_first_frame_on_a_sample_instant(self):
        """The other input was even for a window. Both are read on the instant itself, or one second before
        it. On the instant the new reading is the new reference, so an alarm that stands goes out with
        every reading, and one second before only with a reading within the tolerance."""
        for rule in self.judged():
            window, instant = rule.step, {self.WINDOW: 2, self.OTHER_WINDOW: 3}[rule.step] * rule.step
            moves, end = instant + 36000, instant + 36000 + 2 * DAY
            within, on_instant = GOES_OUT["within"], GOES_OUT["on_instant"]
            for early, share, out in (
                (1, 2, False),
                (1, 0.5, within),
                (0, 2, on_instant),
                (0, 0.5, within or on_instant),
            ):
                stop = (instant - 40000, instant - early - 5)
                points = [(instant - window - 7200, 0), (stop[1], share), (moves, share - 2)]
                live = self.follows(rule, [*points, (moves + 7200, None)])
                with self.subTest(rule.fid, early=early, share=share):
                    frames = self.frames(rule, live, [stop], end, at=(5, 5))
                    self.assertEqual(frames.hidden[0][1], instant - early)
                    [(_, last), *later] = self.shown(rule, frames)
                    back = moves + 5 + GOES_OUT["delays"] * DAY
                    self.assertEqual([a for a, _ in later], [back] if out else [])
                    self.assertEqual(last < stop[0], out)

    def test_the_time_that_counts_is_the_one_within_the_tolerance(self):
        """Not the time for which the held value has stood. And the way back counts from the reference
        too, not from the held value. No sample instant falls in the stop."""
        for rule in self.judged():
            window, instant = rule.step, 2 * rule.step
            stop = (instant + window // 2 - 16400, instant + window // 2 + 33600)
            early, moves, end = instant - window // 2 - 7200, stop[1] + 36000, stop[1] + 36000 + 2 * DAY
            cases = {
                "stood for half a window, within for a whole one": (
                    [(early, -0.5), (instant - 16400, 0)],
                    0,
                    True,
                ),
                "stood for a whole window, within for half a one": (
                    [(window - 3600, 2.5), (window + 3600, 2), (stop[1] - window - 10000, 0)],
                    0,
                    False,
                ),
                "exactly at the tolerance, the reference on the next instant": ([(early, 1)], 1, False),
                "exactly at it on the other side": ([(early, -1)], -1, False),
                "just within it": ([(early, 0.99)], 0.99, True),
                "just within it on the other side": ([(early, -0.99)], -0.99, True),
            }
            for name, (points, share, out) in cases.items():
                with self.subTest(rule.fid, case=name):
                    after = [(stop[1], share), (moves, share - 2), (moves + 7200, None)]
                    frames = self.frames(rule, self.follows(rule, points + after), [stop], end, at=(5, 5))
                    found = [a for a, _ in self.shown(rule, frames)]
                    self.assertEqual(found, [window + DAY + 5] + [moves + 5 + DAY] * out)
            # The reference is half a tolerance below the held value.
            base = {"from the reference": -0.5, "from the held value": 0}[GOES_OUT["back"]]
            for share in (-1.4, -1.5, 0.4, 0.5):
                with self.subTest(rule.fid, moves_to=share):
                    points = [(early, -0.5), (instant + 3600, 0), (moves, share)]
                    frames = self.frames(rule, self.follows(rule, points), [stop], end, at=(5, 5))
                    found = [a for a, _ in self.shown(rule, frames)]
                    back = [moves + 5 + DAY] * (abs(share - base) >= 1)
                    self.assertEqual(found, [window + DAY + 5, *back])

    def by_the_card(self, rule: Rule, frames: Frames, since: float) -> tuple[list[float], set]:
        """The frames with an alarm that the host shows, by the sentences of the card, for a setpoint that
        is stuck from `since` on: and the ways of the card in which the other input stopped it."""
        window, tolerance = rule.step, self.tolerance(rule)
        [(begin, read)] = frames.hidden
        alarms, ways, starts = [], set(), None
        reference = before = within = stood = None
        for time, (_, value) in frames:
            near = reference is not None and abs(value - reference) < tolerance
            instant = time % window == 0
            if instant or reference is None:
                reference = value
            within = None if abs(value - reference) >= tolerance else time if within is None else within
            stood = time if value != before else stood
            before = value
            timed = within if GOES_OUT["timed"] == "from the reference" else stood
            even = within is not None and time - timed >= window
            if even and begin <= time <= read:
                names = {"instant": time < read, "within": near, "on_instant": instant}
                names = {n for n, holds in names.items() if holds and (time == read or n == "instant")}
                even = any(GOES_OUT[name] for name in names)
                ways |= names
            if even or time < since + window:
                starts = None
            elif starts is None:
                starts = time if SAID["delay_starts"] == "at the next frame" else since + window
            if starts is not None and time - starts >= DAY and not begin <= time < read:
                alarms.append(time)
        return alarms, ways

    def test_the_sentences_on_an_alarm_against_the_engine(self):
        """288 random stops with a fixed seed. The alarm stands, or it falls due in the stop, or the flat
        window ends in it, or the window ends before it and the delay after it. The other input varies, or it
        is even from about a window before the stop on, with another value before that. Its new reading is on
        either side of the tolerance or exactly at it, the readings come in each order, and the first frame
        for one can fall on an instant."""
        random, seen = Random(547), []
        kinds = ("stands", "falls due", "the window ends", "the delay")
        for rule in self.judged():
            window, instant = rule.step, 2 * rule.step
            for number in range(96):
                begin = random.randrange(instant - 60000, instant + 60000)
                until = begin + random.randrange(3600, window // 2)
                again = random.choice([(5, 5), (305, 5), (5, 305), (5, 6)])
                if number % 3 == 0:
                    begin = random.randrange(instant - 60000, instant - 3600)
                    until = instant - max(again)
                last = random.randrange(begin - window - 40000, begin - window + 60000) // 600 * 600
                if number % 3 == 1:  # even for a window on an instant in the stop
                    begin = random.randrange(instant - 60000, instant - 3600)
                    until = instant + random.randrange(600, DAY // 4)
                    last = random.randrange(begin - window - 40000, instant - window - 1200) // 600 * 600
                kind = kinds[number // 3 % 4]
                if kind == "the delay":  # shorter than a day, so that the delay can go on over it
                    begin = max(begin, until - DAY + 7200)
                late = random.randrange(begin, until) - window - DAY * (kind == "falls due")
                if kind == "the delay":
                    late = random.randrange(until + 600 - DAY, begin - 3000) - window
                stop = (begin, until)
                since = (late if kind != "stands" else window // 3) // 600 * 600 + 5
                if abs(since - window) < 1200:  # its last move would be the reference
                    since += 2400
                shares = (0, 0.6, -0.6, 1, -1, 1.4, -1.4)
                first, new = random.choice(shares), random.choice(shares)
                points = [(last - random.randrange(3600, window // 2), first), (last, 0), (until, new)]
                points += [(until + 7200, new + 2), (until + 10800, None)]
                live = self.follows(rule, points if number % 7 else [], since)
                case = {"kind": kind, "stop": stop, "since": since, "points": points, "again": again}
                with self.subTest(rule.fid, **case):
                    end = until + 7200 + DAY + 7200
                    frames = self.frames(rule, live, [stop], end, again=again, at=(5, 5))
                    alarms, ways = self.by_the_card(rule, frames, since)
                    found = [t for t, v in self.verdicts(rule, frames) if v == "alarm"]
                    self.assertEqual(found, alarms)
                    seen += [(kind, way) for way in ways or {"none"}]
        for kind in kinds:
            for way in ("instant", "within", "on_instant", "none"):
                self.assertGreater(seen.count((kind, way)), 2, (kind, way))

    def test_a_second_stop_before_the_inputs_are_read_again(self):
        """The plant settles, the other input is read, and the plant stops again before the setpoint is
        read. The second stop has a sample instant in it. Its frame carries the value from before the
        first stop, which is also the one after the second: the input stays even and the verdict NO_EVAL.
        The sentence guards against a host that keeps the reading between the two: it has that one as its
        reference, and its alarm is back."""
        cases = {
            self.WINDOW: [(1160000, 1190000), (1190100, 1230000)],
            self.OTHER_WINDOW: [(470000, 500000), (500100, 540000)],
        }
        for rule in self.judged():
            window, stops = rule.step, cases[rule.step]
            [(begin, settled), (second, until)] = stops
            points = [(window - 7200, 0), (settled, 2), (second, 0)]
            live, end = self.follows(rule, points), until + 2 * DAY
            args = {"at": (5, 5), "again": (305, 5)}
            for goes_on in (True, False):
                with self.subTest(rule.fid, goes_on=goes_on):
                    frames = self.frames(rule, live, stops, end, **args, goes_on=goes_on)
                    hidden = [(begin, until + 5)] if goes_on else [(begin, second), (second, until + 5)]
                    self.assertEqual(frames.hidden, hidden)
                    self.assertNotIn(settled + 5, dict(frames))
                    self.assertEqual(dict(frames)[2 * window], live(settled if not goes_on else 0))
                    [_, *later] = self.shown(rule, frames)
                    self.assertEqual(later, [] if goes_on else [(until + 5 + DAY, end - 595)])
                    same = self.frames(rule, live, stops, end, **args) == frames
                    self.assertEqual(same, goes_on)

    def test_a_reading_at_the_command_of_the_second_stop(self):
        """The setpoint is the last input to be read. Exactly at the second command it belongs to that stop
        and does not complete the first frame. One second earlier it does, and the stops are two."""
        for rule, window, value, away, other in self.rules():
            begin, settled = 2 * window - 40000, 2 * window - 10000
            for second, one in ((settled + 305, True), (settled + 306, False)):
                until = second + 29700
                stops, end = [(begin, settled), (second, until)], until + DAY

                def live(t, value=value, other=other):
                    return (value, other(t))

                with self.subTest(rule.fid, second=second):
                    args = {"at": (5, 5), "again": (305, 5)}
                    frames = self.frames(rule, live, stops, end, **args)
                    two = [(begin, settled + 305), (second, until + 305)]
                    self.assertEqual(frames.hidden, [(begin, until + 305)] if one else two)
                    self.assertEqual(settled + 305 in dict(frames), not one)
                    wrong = self.frames(rule, live, stops, end, **args, command=not COMMAND_BELONGS)
                    self.assertIn(settled + 305, dict(wrong))

    def test_an_instant_between_two_stops(self):
        """The other input is read, a sample instant passes, and the plant stops again before the setpoint
        is read. The frame on that instant carries the values from before the first stop, and with them
        an alarm that stands goes out. A host with the new reading on it is back a day after the stops."""
        for rule in self.judged():
            window, instant = rule.step, 2 * rule.step
            stops = [(instant - 40000, instant - 100), (instant + 50, instant + 40000)]
            points = [(window - 7200, 0), (instant - 100, 2), (instant + 50, 0)]
            live, end = self.follows(rule, points), instant + 40000 + 2 * DAY
            args = {"at": (300, 300), "again": (305, 5)}
            with self.subTest(rule.fid):
                frames = self.frames(rule, live, stops, end, **args)
                self.assertEqual(frames.hidden, [(stops[0][0], stops[1][1] + 305)])
                inside = [f for f in frames if stops[0][0] <= f[0] < stops[1][1] + 305]
                self.assertEqual(inside, [(instant, live(stops[0][0]))])
                self.assertEqual(len(self.shown(rule, frames)), 1)
                args |= {"goes_on": False, "holds_all": False}
                wrong = self.frames(rule, live, stops, end, **args)
                self.assertEqual(dict(wrong)[instant], live(instant))
                [_, (back, _)] = self.shown(rule, wrong)
                self.assertEqual(back, stops[1][1] + 500 + DAY)  # the first reading after the delay

    def test_a_plant_that_stops_again_and_again(self):
        """It runs for five minutes in each hour, over more than a window, and the setpoint needs 305 s.
        There is no verdict and no reading is used until it runs long enough once."""
        for rule, window, value, away, other in self.rules():
            begin = window + DAY + HOUR
            stops = [(t, t + 3300) for t in range(begin, begin + window + DAY, HOUR)]
            last = stops[-1][1] + 305

            def live(t, begin=begin, value=value, away=away, other=other):
                return (value if t < begin else away, other(t))

            with self.subTest(rule.fid):
                frames = self.frames(rule, live, stops, last + DAY, at=(5, 5), again=(305, 5))
                self.assertEqual(frames.hidden, [(begin, last)])
                inside = [row for t, row in frames if begin <= t < last]
                self.assertEqual(set(inside), {live(begin - 200)})
                shown = [t for t, _ in self.verdicts(rule, frames) if begin <= t < last]
                self.assertEqual("a verdict" if shown else "NO_EVAL", SAID["short_runs"])

    def test_two_stops_against_one(self):
        """200 random pairs of stops with a fixed seed. If the second begins before every input was read
        again, the frames and the verdict are those of one stop from the first command to the time when
        the plant has settled at last. If not, the two hosts are the same. A third of the pairs is made so
        that the hosts differ: one input is read between the stops, and an instant falls in the second."""
        random, joined, differ = Random(547), 0, 0
        for rule, window, value, away, other in self.rules():
            for number in range(50):
                begin = random.randrange(2 * window - 60000, 2 * window)
                settled = begin + random.randrange(600, 30000)
                second = settled + random.randrange(1, 900)
                until = second + random.randrange(600, 60000)
                again = random.choice([(5, 5), (305, 5), (5, 305), (5, 6)])
                at = random.choice([(5, 5), (5, 305), (305, 5)])
                if number % 3 == 0:  # no other reading falls between the two of `again`
                    settled = 2 * window - 600 * random.randrange(1, 20) + random.randrange(6, 290)
                    begin, second = settled - 30000, settled + random.randrange(6, 306)
                    until = max(second, 2 * window) + random.randrange(600, 60000)
                    at, again = (5, 5), random.choice([(305, 5), (5, 305)])

                def live(t, between=(settled, second), value=value, away=away, other=other):
                    return (away, 1.0) if between[0] <= t < between[1] else (value, other(t))

                stops, end = [(begin, settled), (second, until)], until + 2 * DAY
                with self.subTest(rule.fid, stops=stops, again=again, at=at):
                    args = (rule, live, stops, end, at, 600, again)
                    frames, whole = self.frames(*args), self.frames(*args, goes_on=True)
                    other_host = self.frames(*args, goes_on=False)
                    self.assertEqual(frames, whole)
                    if len(whole.hidden) == 2:
                        self.assertEqual((whole, whole.hidden), (other_host, other_host.hidden))
                        continue
                    joined += 1
                    differ += whole != other_host
                    one = self.frames(rule, live, [(begin, until)], end, at, 600, again)
                    self.assertEqual((whole, whole.hidden), (one, one.hidden))
        self.assertGreater(min(joined, 200 - joined), 10)
        self.assertGreaterEqual(differ, 4 * 17)  # the third that is made for it

    def test_the_settled_value_on_an_instant_in_a_stop(self):
        """The setpoint goes to another value in the stop, and the stop falls on an instant. With the
        live value on it the alarm is gone for two windows and the alarm delay."""
        for rule, window, value, away, other in self.rules():
            with self.subTest(rule.fid):
                stop, end = (2 * window - 7000, 2 * window + 7000), 5 * window - 1

                def live(t, stop=stop, value=value, away=away, other=other):
                    return (away if stop[0] <= t < stop[1] else value, other(t))

                frames = self.frames(rule, live, [stop], end)
                [inside] = [f for f in frames if stop[0] <= f[0] < stop[1]]
                self.assertEqual((inside[0], inside[1][0]), (2 * window, value))
                self.assertEqual(spans(rule.run(frames)), [(window + DAY + 5, frames[-1][0])])
                wrong = [(t, live(t)) if t == 2 * window else (t, row) for t, row in frames]
                [_, (again, _)] = spans(rule.run(wrong))
                self.assertEqual(again, 4 * window + DAY + 5)

    def test_the_time_until_the_plant_has_settled(self):
        """The plant starts again before an instant and settles two hours after it. Its setpoint and
        its load are still elsewhere. The first frame for a reading comes when it has settled. A host
        that makes one for each reading from the start on loses the alarm."""
        for rule, window, value, away, other in self.rules():
            with self.subTest(rule.fid):
                stopped, starts, settled = 2 * window - 40000, 2 * window - 3000, 2 * window + 7200
                end = 5 * window - 1

                def live(t, times=(stopped, settled), value=value, away=away, other=other):
                    return (away, 0.0) if times[0] <= t < times[1] else (value, other(t))

                frames = self.frames(rule, live, [(stopped, settled)], end)
                inside = [t for t, _ in frames if stopped <= t < settled]
                self.assertEqual(inside, [2 * window])
                self.assertIn(settled + 5, dict(frames))
                self.assertEqual(spans(rule.run(frames)), [(window + DAY + 5, frames[-1][0])])
                [_, (again, _)] = spans(rule.run(self.frames(rule, live, [(stopped, starts)], end)))
                self.assertEqual(again, 4 * window + DAY + 5)

    def test_a_fault_that_begins_in_a_stop(self):
        """The setpoint is stuck from the stop on, at its last settled value: a stop of half a day, one
        of a window, two days and an hour, and equal stops of half a day every night."""
        alarms_from = {
            "CHW-0002": (892205, 1069205, 849005),
            "HW-0008": (892205, 1069205, 849005),
            "HW-0006": (431405, 608405, 503405),
            "CHW-0003": (431405, 604805, 503405),
        }
        for rule, window, value, away, other in self.rules():
            begin, end = window // 3, 5 * window
            nights = [(n * DAY + 72000, n * DAY + 115200) for n in range(end // DAY)]
            cases = (
                [(begin, begin + self.HALF_DAY)],
                [(begin, begin + window + 2 * DAY + 3600)],
                nights,
            )
            for stops, expected in zip(cases, alarms_from[rule.fid], strict=True):
                with self.subTest(rule.fid, stops=len(stops), first=stops[0]):
                    since = (nights[1][0] if stops is nights else begin) + 600
                    live = self.stuck(value, away, other, since)
                    [(first, _)] = self.shown(rule, self.frames(rule, live, stops, end))
                    self.assertEqual(first, expected)

    def test_a_fault_that_ends_in_a_stop(self):
        """The setpoint is stuck from 5 s after a third of a window until the stop. The stop of half a day
        begins after the alarm, or the alarm would fall due in it, or the flat window ends in it."""
        for rule, window, value, away, other in self.rules():
            since, end = window // 3 // 600 * 600 + 5, 4 * window
            due = since + window + DAY
            for begin, expected in (
                (due + 40000, [(due, (due + 40000) // 600 * 600 - 295)]),
                (due - 20000, []),
                (due - DAY - 20000, []),
            ):
                begin = begin // 600 * 600
                stops = [(begin, begin + self.HALF_DAY)]
                with self.subTest(rule.fid, begin=begin):
                    live = self.stuck(value, away, other, since, stops[0][1])
                    found = self.shown(rule, self.frames(rule, live, stops, end))
                    self.assertEqual(found, expected)

    def limit(self, since: float, window: int, stop: tuple, readings: list[float]) -> float:
        """When the alarm shows, from the two sentences of the card on an alarm that falls due and on a
        flat window that ends in the stop, for a fault that begins at a reading before it. `readings` are
        the times of the readings that have a frame."""
        begin, until = stop
        read = next(t for t in readings if t >= until)
        frames = sorted({*readings, *range(0, int(readings[-1]) + 1, window)})
        starts = next(t for t in frames if t >= since + window)
        if SAID["delay_starts"] == "at the end of the window":
            starts = since + window
        if not begin <= since + window < read:
            self.assertEqual(starts, since + window)
        due = starts + DAY
        if begin <= due < until and not SAID["shows_at_a_reading"]:
            return next(t for t in frames if t >= until)
        return next(t for t in frames if t >= due and not begin <= t < read)

    def shows(self, rule, window, value, away, other, stop, since, every=600, again=(5, 5)) -> tuple:
        """When the alarm shows on the engine and by the two sentences. The fault begins at `since`."""
        begin, until = stop
        end = int(max(since + window + DAY, until) + 2 * DAY)
        live = self.stuck(value, away, other, since)
        frames = self.frames(rule, live, [stop], end, every=every, again=again)
        times = [
            {0.0, float(until + lag), *(float(t + s) for t in range(every, end - s + 1, every))}
            for lag, s in zip(again, (5, 305))
        ]
        both = max(min(t for t in own if t >= until) for own in times)  # both were read again
        readings = sorted(t for t in times[0] | times[1] if t < begin or t >= both)
        shown = self.shown(rule, frames)
        return shown[0][0] if shown else None, self.limit(since, window, stop, readings)

    def test_when_an_alarm_shows_after_a_stop(self):
        """The flat window, the alarm delay or both end in the stop, with a sample instant after the end
        of the window or without one. No stop is longer than the window, so the other input stays one
        that varies. The third case is a weekend."""
        for rule, window, value, away, other in self.rules():
            third = window // 3 // 600 * 600 + 5
            over = third + window  # the end of the flat window
            near = 2 * window - 7200 + 5 - window  # its window ends two hours before an instant
            cases = {
                "only the delay ends in it": (third, over + 3595, over + DAY + 3595),
                "only the window ends in it": (third, over - 3605, over + 39595),
                "both, no instant between": (third, over - 36005, over + 187195),
                "the window, an instant, the delay": (near, 2 * window - 36000, 2 * window + DAY + 7200),
                "the window, then an instant": (near, 2 * window - 36000, 2 * window + 3600),
                "the delay, and an instant before the first reading": (third, over + 3595, 2 * window - 3),
            }
            shown = {
                self.WINDOW: (896405, 932405, 1080005, 1303205, 1296005, 1209602),
                self.OTHER_WINDOW: (435605, 471605, 604805, 612005, 604805, 518402),
            }[window]
            for (name, (since, begin, until)), expected in zip(cases.items(), shown, strict=True):
                with self.subTest(rule.fid, case=name):
                    found = self.shows(rule, window, value, away, other, (begin, until), since)
                    self.assertEqual(found, (expected, expected))

    def test_the_two_sentences_on_a_late_alarm_against_the_engine(self):
        """300 stops that begin between the first flat reading and the time when the alarm is due."""
        random = Random(534)
        for rule, window, value, away, other in self.rules():
            since = window // 3 // 600 * 600 + 5
            for _ in range(75):
                begin = random.randrange(since + 600, since + window + DAY)
                stop = (begin, begin + random.randrange(600, window - 7200))
                again = random.choice([(5, 5), (305, 5), (5, 305)])
                with self.subTest(rule.fid, stop=stop):
                    found = self.shows(rule, window, value, away, other, stop, since, 3600, again)
                    self.assertEqual(*found)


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


# Whether the first frame may carry a value that the host had before the start.
[STORED] = said(
    FIRST_FRAME,
    "first_frame",
    [],
    {
        "stored": {
            "when every input of this rule has a reading made since the rule was started.": False,
            "when every input of this rule has a reading.": True,
        }
    },
).values()


class FirstFrame(unittest.TestCase):
    """The start of the nine rules with more than one input. One input has its first reading later than
    the others. On a host of the card the first frame waits for it. Another host gives the rule 0, or
    false, until then. The first readings come at 5 s."""

    # The time between two readings, the end, and the inputs of a faulty and of a sound unit. A pair
    # changes every hour.
    UNITS = {
        "HP-0002": (60, 8 * HOUR, ("defrosts often", 0.0), ("defrosts", 15.0)),
        "CHW-0002": (600, 16 * DAY, (7.0, (40.0, 60.0)), (7.0, 50.0)),
        "CHW-0003": (600, 9 * DAY, (100.0, 50.0), (100.0, 95.0)),
        "HW-0006": (600, 9 * DAY, (100.0, (40.0, 60.0)), (100.0, 50.0)),
        "HW-0008": (600, 16 * DAY, (60.0, (0.0, 10.0)), (60.0, 10.0)),
        "SYS-0009": (60, 8 * HOUR, (14.0, True), ("moves", True)),
        "VAV-0007": (60, 40 * HOUR, (215.0, 200.0, True), (200.0, 200.0, True)),
        "VAV-0008": (300, 40 * HOUR, (25.0, 24.0, 20.0, True), (22.0, 24.0, 20.0, True)),
        "VAV-0009": (60, 40 * HOUR, (16.0, 13.0, 0.0, True), (30.0, 13.0, 50.0, True)),
    }
    # With a stand-in for the input of this place until 7205 s: the alarm on the sound unit, or None.
    FALSE_ALARMS = {
        ("CHW-0002", 1): (691205, 1209005),
        ("HW-0006", 1): (345605, 517805),
        ("HW-0008", 1): (691205, 1209005),
        ("VAV-0007", 0): (3660, 104880),
        ("VAV-0007", 1): (3660, 104880),
        ("VAV-0008", 0): (3900, 40 * HOUR),
        ("VAV-0008", 1): (3900, 40 * HOUR),
        ("VAV-0009", 2): (3780, 7200),
    }
    # When the faulty unit alarms: all inputs read at once, then the one of a place read at 7205 s,
    # with a stand-in for it. Only the places where the stand-in hides the fault for longer than that.
    HIDDEN = {
        ("CHW-0002", 0): (691205, 1296005),
        ("CHW-0003", 0): (345605, 604805),
        ("HW-0006", 0): (345605, 604805),
        ("HW-0008", 0): (691205, 1296005),
        ("SYS-0009", 0): (8105, 22505),
    }

    # VAV-0009 judges only with the reheat valve closed, and the sound unit above has it open.
    JUDGED_UNIT = {"VAV-0009": (13.4, 13.0, 0.0, True)}
    # The inputs that say that the unit runs or is occupied. With false for one of them the rule is at
    # NO_EVAL, like the host of the card.
    ENABLES = {("SYS-0009", 1), ("VAV-0007", 2), ("VAV-0008", 3), ("VAV-0009", 3)}

    @staticmethod
    def value(signal, t: float):
        if isinstance(signal, tuple):
            return signal[0] if (t + 600) % 7200 < 3600 else signal[1]
        if signal == "defrosts often":  # six in an hour, of four minutes
            return t % 600 < 240
        if signal == "defrosts":
            return t % HOUR < 600
        return 14.0 + 0.5 * (t // 60 % 2) if signal == "moves" else signal

    def verdicts(self, fid, unit, late=None, read=0.0, before=None, start=5, stored=STORED) -> list:
        """The verdict of each frame. Every input is read from `start` on, the one of the place `late`
        from `read` on. `before` is what a host has for that one from before its first reading: a
        stand-in, or a reading from before the start. The card has neither in a frame."""
        every, end, *_ = self.UNITS[fid]
        rule = RULES.get(fid) or Rule(fid, COUNTING[fid].step)
        self.assertEqual(len(rule.inputs), len(unit))
        inputs = []
        for place, signal in enumerate(unit):
            times = (float(start + every * k) for k in range((end - start) // every + 1))
            readings = [(t, self.value(signal, t)) for t in times if place != late or t >= read]
            if place == late and before is not None and stored:
                readings.insert(0, (float(start), before))
            inputs.append(readings)
        only = "instants" in CARDS.get(fid, {"texts": []})["texts"]
        return rule.run((rule.instants if only else rule.both_kinds)(together(inputs), end))

    @staticmethod
    def judged(verdicts: list[tuple]) -> float:
        """The first frame with another verdict than NO_EVAL. Before its first frame a host shows that."""
        return next(t for t, verdict in verdicts if verdict != "NO_EVAL")

    def test_every_rule_with_more_than_one_input_is_here(self):
        with_sentence = yaml.safe_load(FIRST_FRAME.read_text(encoding="utf-8"))["cards"]
        self.assertEqual(self.UNITS.keys(), with_sentence.keys())
        several = {fid for fid, rule in RULES.items() if len(rule.inputs) > 1}
        several |= {fid for fid, rule in COUNTING.items() if rule.others}
        self.assertEqual(several, with_sentence.keys())

    def test_a_start_with_one_input_unread(self):
        for fid, (every, _, faulty, sound) in self.UNITS.items():
            step = COUNTING[fid].step if fid in COUNTING else every
            [(at_once, _)] = spans(self.verdicts(fid, faulty))
            self.assertEqual(spans(self.verdicts(fid, sound)), [])
            for late in range(len(sound)):
                for read in (5 + every, 7205):
                    with self.subTest(fid, late=late, read=read):
                        self.assertEqual(spans(self.verdicts(fid, sound, late, read)), [])
                        [(first, _)] = spans(self.verdicts(fid, faulty, late, read))
                        # Later by the time without the reading, and at most a step more.
                        self.assertTrue(at_once <= first <= at_once + read - 5 + step, first)
                with self.subTest(fid, late=late, stand_in=True):
                    nothing = type(self.value(sound[late], 5))(0)
                    found = spans(self.verdicts(fid, sound, late, 7205, nothing, stored=True))
                    expected = self.FALSE_ALARMS.get((fid, late))
                    self.assertEqual(found, [expected] if expected else [])
                    [(first, _)] = spans(self.verdicts(fid, faulty, late, 7205, nothing, stored=True))
                    if first > at_once + 7200:
                        self.assertEqual((at_once, first), self.HIDDEN[fid, late])
                    else:
                        self.assertNotIn((fid, late), self.HIDDEN)

    def test_the_verdict_while_one_input_is_unread(self):
        """No alarm, but not the same verdict. The host of the card stays at NO_EVAL as much longer as the
        input was unread. With a stand-in, or with a value from before the start, the rule reads quiet
        as if every input had been read at once. HP-0002 with false for the defrost status is one."""
        found = {}
        for fid, (*_, sound) in self.UNITS.items():
            unit = self.JUDGED_UNIT.get(fid, sound)
            at_once = self.judged(self.verdicts(fid, unit))
            for late, signal in enumerate(unit):
                now = self.value(signal, 5)
                right = self.judged(self.verdicts(fid, unit, late, 7205))
                for before in (type(now)(0), now):
                    with self.subTest(fid, late=late, before=before):
                        self.assertEqual(right, at_once + 7200)
                        self.assertEqual(self.judged(self.verdicts(fid, unit, late, 7205, before)), right)
                        wrong = self.judged(self.verdicts(fid, unit, late, 7205, before, stored=True))
                        held = (fid, late) in self.ENABLES and not before
                        self.assertEqual(wrong, right if held else at_once)
                        found[fid, late, before] = (wrong, right)
        self.assertEqual(found["HP-0002", 0, False], (6000, 13200))

    def test_a_reading_from_before_the_start(self):
        """The host still has the setpoint from before the start, when it stood elsewhere, and the input
        is read again one reading after the others. The rule starts at a third of a window. On a host
        that puts the stored setpoint in the first frame it is the reference up to the next instant,
        and the alarm comes that much later."""
        for fid, card in CARDS.items():
            if "stop" not in card["texts"]:
                continue
            with self.subTest(fid):
                every, _, faulty, _ = self.UNITS[fid]
                window, start = card["step"], card["step"] // 3 + 5
                away = faulty[0] + ReferenceRules.SIGNALS[fid][1]
                args = (fid, faulty, 0, start + every, away, start)
                [(first, _)] = spans(self.verdicts(*args))
                self.assertEqual(first, start + every + window + DAY)
                [(first, _)] = spans(self.verdicts(*args, stored=True))
                self.assertEqual(first, 2 * window + DAY + 5)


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

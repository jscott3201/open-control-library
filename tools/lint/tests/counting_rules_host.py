"""The host that the eight counting cards describe (`tools/shared-text/counting-rules.yaml`), as a
model for `counting_rules_replay.py`. It turns what arrives into the frames of one rule and runs no
graph.

`delay` is the longest delivery delay and `set_time` the set time of the cleaning, 0 for none.
`wrong` names a wrong variant, which the built cases have to catch.
"""

from dataclasses import dataclass, field, replace

NEVER = float("inf")


@dataclass(frozen=True)
class Message:
    """What reaches the host: the answer of a read, or a notification of a change."""

    time: float  # its own time, or the host's stamp; for a read without an answer, when it asked
    value: object  # None: a read without an answer
    arrived: float
    change: bool = False
    asked: float | None = None  # when the host asked, where the device gave the answer no time


def read(time, value, arrived=None, asked=None) -> Message:
    return Message(time, value, time if arrived is None else arrived, False, asked)


def change(time, value, arrived=None) -> Message:
    return Message(time, value, time if arrived is None else arrived, True)


@dataclass(frozen=True)
class Reading:
    time: float
    value: object
    held: bool  # the reading before it counts as read up to this one


@dataclass
class Host:
    step: int
    set_time: float = 0
    delay: float = 0
    drops: bool = True  # the cleaning takes out only on, off, on
    wrong: str = ""
    late: int = field(default=0, init=False)
    replaced: int = field(default=0, init=False)

    def readings(self, messages: list[Message]) -> list[Reading]:
        """The readings that the rule uses, in the order of their times."""
        messages = sorted(messages, key=lambda m: m.arrived)
        doubts = []  # (time, known): what the host held at that time was old
        used = []
        for m in messages:
            if m.value is not None and m.arrived <= m.time + self.delay:
                used.append(m)
            elif m.change:  # late: a lost change, known only when it arrives
                doubts.append((m.time, m.arrived))
            else:  # a read without an answer, or with one that came too late
                doubts.append((m.time, -NEVER))
        self.late = sum(m.value is not None for m in messages) - len(used)
        at: dict[float, list] = {}
        first = None  # the time of the first answered read
        for order, m in enumerate(used):
            time = m.time
            if m.asked is not None and self.wrong != "a slow answer keeps its stamp":
                later = (c.time for c in used if c.change and c.arrived > m.asked)
                time = min(time, min(later, default=time))
            # At one time the reads come first, then the notifications, each in arrival order.
            by_kind = m.change and self.wrong != "the later arrival stands"
            at.setdefault(time, []).append((by_kind, order, m))
            if first is None and not m.change:
                first = time
        times = sorted(time for time in at if first is not None and time >= first)
        self.replaced = sum(len(at[time]) - 1 for time in times)
        result: list[Reading] = []
        for time in times:
            *before, (_, _, last) = sorted(at[time], key=lambda entry: entry[:2])
            held = last.change and bool(result)
            if result:
                previous = result[-1]
                # A read that shows what a notification of its time reports tells of no lost change.
                told = {m.value for _, _, m in at[time] if m.change}
                if self.wrong == "the new value is a lost change":
                    told = set()
                for _, _, m in before:
                    if not m.change and m.value != previous.value and m.value not in told:
                        doubts.append((time, m.arrived))
                gone_out = time + self.set_time + self.delay
                held &= not any(previous.time < t <= time and k <= gone_out for t, k in doubts)
            result.append(Reading(time, last.value, held))
        return result

    def clean(self, readings: list[Reading]) -> tuple[list[tuple], list[float]]:
        """The cleaned readings, and when the accepted value returned in each dropout taken out."""
        out, taken, i = [], [], 0
        accepted = seen = None
        while i < len(readings):
            value = readings[i].value
            if i and value != accepted and not (self.drops and value):
                back = i + 1
                while back < len(readings) and readings[back].value != accepted:
                    back += 1
                if back < len(readings) and readings[back].time - seen <= self.set_time:
                    out += [(r.time, accepted) for r in readings[i:back]]
                    taken.append(readings[back].time)
                    i = back
                    value = accepted
            accepted = value
            out.append((readings[i].time, accepted))
            following = readings[i + 1] if i + 1 < len(readings) else None
            seen = following.time if following and following.held else readings[i].time
            i += 1
        return out, taken

    def values(self, messages: list[Message]) -> list[tuple]:
        return self.clean(self.readings(messages))[0]

    def frames(self, values: list[tuple], end: float) -> list[tuple]:
        """Host B: a frame for each reading and one on every sample instant, with the last value."""
        if not values:
            return []
        have = dict(values)
        instants = {float(t) for t in range(0, int(end) + 1, self.step) if t >= values[0][0]}
        out, held = [], None
        for time in sorted(have.keys() | instants):
            held = have.get(time, held)
            out.append((time, held))
        return out

    def live_frames(self, messages: list[Message], end: float) -> list[tuple]:
        """The same host as it runs: each frame is made when it goes out, the set time plus the
        delivery delay after the time that it carries, from what has arrived by then."""
        now_knows = replace(self)
        answers = [m for m in messages if not m.change and m.value is not None]
        begin = min((m.arrived for m in answers if m.arrived <= m.time + self.delay), default=NEVER)
        times = {float(t) for t in range(0, int(end) + 1, self.step)}
        times |= {float(m.time) for m in messages}
        out = []
        for time in sorted(times):
            now = max(time + self.set_time + self.delay, begin)
            known = [m for m in messages if m.arrived <= now]
            for m in messages:  # the host asked, and the delivery delay is over without an answer
                if not m.change and m.asked is None and m.time + self.delay <= now < m.arrived:
                    known.append(read(m.time, None))
            values = dict(now_knows.values(known))
            if time in values or (time % self.step == 0 and values and time >= min(values)):
                out.append((time, values[max(t for t in values if t <= time)]))
        return out


def streamed(values: list[tuple], step: int, end: float) -> list[tuple]:
    """Host B written a second time, as one pass over the readings with a timer."""
    out, held, due = [], None, None
    for time, value in values:
        if due is None:
            due = -(-time // step) * step
        while due < time:
            out.append((due, held))
            due += step
        if due == time:
            due += step
        out.append((time, value))
        held = value
    while due <= end:
        out.append((due, held))
        due += step
    return out


def longest_gap(readings: list[Reading]) -> float:
    return max((b.time - a.time for a, b in zip(readings, readings[1:])), default=0)


def rises(values: list[tuple]) -> list[float]:
    """The times of the off-to-on changes."""
    return [b[0] for a, b in zip(values, values[1:]) if b[1] and not a[1]]

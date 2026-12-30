"""The host that the eight counting cards describe (`tools/shared-text/counting-rules.yaml`), as a
model for `counting_rules_replay.py`. It turns what arrives into the frames of one rule and runs no
graph.

`delay` is the longest delivery delay and `set_time` the set time of the cleaning, 0 for none.
`wrong` names a wrong variant, which the built cases have to catch. "as merged" is the text before
#533.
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
    question: float | None = None  # when the host asked, for an answer with a time of its own
    device: bool = False  # for a notification: its time is that of a device clock, no host's stamp


def read(time, value, arrived=None, asked=None, question=None) -> Message:
    return Message(time, value, time if arrived is None else arrived, False, asked, question)


def change(time, value, arrived=None, device=False) -> Message:
    return Message(time, value, time if arrived is None else arrived, True, device=device)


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
    polled: bool = False  # the host only polls the value, and the device sends it no notification
    apart: float | None = None  # how far the device clocks can differ, where the site confirmed it
    late: int = field(default=0, init=False)
    replaced: int = field(default=0, init=False)
    order: list = field(default_factory=list, init=False)  # what it takes, one after the other

    def since(self, m: Message) -> float:
        """From when the delivery delay runs: from the question for an answer without a time. For a
        value that the host only polls, its stamp is the time of the reading."""
        return m.time if m.asked is None or self.polled else m.asked

    def renews_at(self, answer: Message) -> float:
        """The first full second in which the host may renew the subscription after `answer`, which
        differs from the value that it held."""
        if self.wrong == "renews at once":
            return answer.arrived
        if self.wrong == "renews as the delay ends":
            return answer.arrived + self.delay
        begin = answer.time if self.wrong == "waits from the time of the answer" else answer.arrived
        return begin + self.delay + 1

    @staticmethod
    def that_differ(messages: list[Message]) -> list[Message]:
        """The answers that differ from the value that the host held when they arrived."""
        held, found = None, []
        for m in sorted(messages, key=lambda m: (m.arrived, not m.change)):
            if not m.change and held is not None and m.value != held:
                found.append(m)
            held = m.value
        return found

    def renewal_goes_out(self, planned: float, messages: list[Message]) -> float:
        """When a renewal that is planned for `planned` goes out. Each answer that differs from the
        held value starts the wait again, until the renewal has gone out."""
        out = planned
        for answer in self.that_differ(messages):
            if answer.arrived > out:
                break
            out = max(planned, self.renews_at(answer))
        return out

    def in_time(self, m: Message) -> bool:
        kept = self.wrong in ("as merged", "a slow answer is never late")
        return m.arrived <= (m.time if kept else self.since(m)) + self.delay

    def taken_at(self, m: Message, used: list[Message], first: bool) -> float:
        """The time that a used message counts for. An answer without a time goes before the first
        notification after the question that reports its value, or else before the first of all, and
        never to a time later than its stamp."""
        if m.asked is None or self.wrong == "a slow answer keeps its stamp":
            return m.time
        since = [c for c in used if c.change and c.arrived > m.asked and c.time <= m.time]
        if not since:
            return m.time
        earliest = min(c.time for c in since)
        same = [c for c in since if c.value == m.value]
        if first:  # the first frame can go out before the host knows the notification that fits
            gone_out = max(earliest + self.set_time + self.delay, m.arrived)
            same = same if any(c.arrived <= gone_out for c in same) else []
        if self.wrong in ("as merged", "the first notification of all"):
            same = []
        return min((c.time for c in same), default=earliest)

    def lost(self, m: Message, time: float, before: object, seen: list[Message]) -> float | None:
        """None where a notification explains the read `m`, which counts for `time` and differs from
        `before`, the value held until then. Else when the host knows that a change was lost. `seen`
        holds all messages with a value in the order of their arrival, also those that came late."""
        limit = m.time + self.delay
        if self.wrong in ("as merged", "a lost change at once"):
            limit = m.arrived
        if self.wrong == "the new value is a lost change":
            return limit
        early = self.wrong == "an earlier notification explains"
        # The read comes before the notifications of its time.
        told = [c for c in seen if c.change and (c.time >= time or early)]
        told.sort(key=lambda c: c.time)
        at = self.explains(m, time, told)
        if at is None:
            return limit
        known = [c.arrived for c in told[:at] if c.value == before]
        known += self.shown_again(m, time, before, told, at, seen)
        if not known or self.wrong in ("as merged", "a return between is no matter"):
            return None
        return max(limit, min(known))

    def explains(self, m: Message, time: float, told: list[Message]) -> int | None:
        """The place in `told` of the first notification that can explain the read `m`: it reports
        the same value, at the same time or later. For an answer without a time, a later one must
        have arrived after the host asked. In both cases it arrives no later than the delivery delay
        after the answer. One that came too late to be used explains nothing, and neither does one
        that reports a later change."""
        for i, c in enumerate(told):
            if c.value != m.value or not self.in_time(c) or self.later_change(m, c):
                continue
            if c.time == time or self.in_reach(m, c):
                return i
        return None

    def later_change(self, m: Message, c: Message) -> bool:
        """Whether the times show that `c` reports a change after the read `m`. They can only where
        the site has confirmed what they are, and neither is the host's own stamp."""
        if self.apart is None and self.wrong != "not confirmed":
            return False
        stamped = m.asked is not None or not c.device
        if stamped and self.wrong != "a stamp is a time":
            return False
        apart = 0 if self.wrong in ("clocks never differ", "not confirmed") else self.apart
        return c.time > m.time + apart

    def shown_again(self, m, time, before, told, at, seen) -> list[float]:
        """When the host knows of each newer re-read that shows `before` and lies between the read
        `m` and the notification `told[at]`. Where a notification of `before` follows that one, no
        later than the delivery delay after the re-read, a sound unit can send the same messages:
        the re-read overtook both. Such a re-read does not count."""
        if self.wrong == "a newer re-read is no matter":
            return []
        # A re-read without a time that was asked later than this lies after `told[at]`: what
        # arrives after the question has a time no earlier than the delivery delay before it.
        last = told[at].time + self.delay
        known = []
        for r in seen:
            if r.change or r.value != before or not self.in_time(r):
                continue
            if r.asked is None:
                newer = r.time > m.time or (r.question is not None and r.question > m.arrived)
            else:
                newer = m.arrived < r.asked <= last
            if not newer:
                continue
            used = [c for c in seen if self.in_time(c)]
            if not time <= self.taken_at(r, used, False) <= told[at].time:
                continue
            limit = r.time + self.delay
            after = [c for c in told[at + 1 :] if c.value == before and self.in_time(c)]
            overtook = any(c.arrived <= limit for c in after)
            if not overtook or self.wrong == "every newer re-read counts":
                known.append(limit)
        return known

    def in_reach(self, m: Message, c: Message) -> bool:
        """Whether the notification `c` arrived in the time in which it can explain the read `m`."""
        if self.wrong == "as merged":
            return False
        limit = NEVER if self.wrong == "no limit" else m.time + self.delay
        return (m.asked is None or c.arrived > m.asked) and c.arrived <= limit

    def readings(self, messages: list[Message]) -> list[Reading]:
        """The readings that the rule uses, in the order of their times."""
        messages = sorted(messages, key=lambda m: m.arrived)
        doubts = []  # (time, known): what the host held at that time was old
        seen = [m for m in messages if m.value is not None]
        used = []
        for m in messages:
            if m.value is not None and self.in_time(m):
                used.append(m)
            elif m.change:  # late: a lost change, known only when it arrives
                doubts.append((m.time, m.arrived))
            else:  # a read without an answer, or with one that came too late
                doubts.append((self.since(m), -NEVER))
        self.late = sum(m.value is not None for m in messages) - len(used)
        at: dict[float, list] = {}
        first = None  # the time of the first answered read
        for order, m in enumerate(used):
            time = self.taken_at(m, used, first is None)
            # At one time the reads come first, then the notifications, each in arrival order.
            by_kind = m.change and self.wrong != "the later arrival stands"
            at.setdefault(time, []).append((by_kind, order, m))
            if first is None and not m.change:
                first = time
        times = sorted(time for time in at if first is not None and time >= first)
        self.replaced = sum(len(at[time]) - 1 for time in times)
        self.order = [(t, m.value) for t in times for *_, m in sorted(at[t], key=lambda e: e[:2])]
        result: list[Reading] = []
        for time in times:
            entries = [m for _, _, m in sorted(at[time], key=lambda entry: entry[:2])]
            last = entries[-1]
            held = False
            if result:
                previous = result[-1]
                held = last.change
                gone_out = time + self.set_time + self.delay
                for m in entries:
                    if m.change or m.value == previous.value:
                        continue
                    known = self.lost(m, time, previous.value, seen)
                    if known is not None:
                        doubts.append((time, known))
                    # Without a doubt the old value counts as read up to this answer.
                    held |= m is last and self.wrong != "as merged"
                held &= not any(previous.time < t <= time and k <= gone_out for t, k in doubts)
                # A late notification with the time of the reading before comes after that reading.
                late = [c for c in seen if c.change and not self.in_time(c)]
                late = [c for c in late if c.time == previous.time]
                if self.wrong != "as merged":
                    held &= not any(c.arrived <= gone_out for c in late)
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
        begin = min((m.arrived for m in answers if self.in_time(m)), default=NEVER)
        times = {float(t) for t in range(0, int(end) + 1, self.step)}
        times |= {float(m.time) for m in messages}
        out = []
        for time in sorted(times):
            now = max(time + self.set_time + self.delay, begin)
            known = [m for m in messages if m.arrived <= now]
            for m in messages:  # the host asked, and the delivery delay is over without an answer
                if not m.change and self.since(m) + self.delay <= now < m.arrived:
                    known.append(read(self.since(m), None))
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

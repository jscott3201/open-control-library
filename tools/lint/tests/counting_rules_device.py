"""A device and the host that asks it, for `counting_rules_replay.py`: from a true signal to the
messages that reach the host in `counting_rules_host.py`. The device sends a notification of each
change, in order. The host reads the value at a regular interval and near the changes, and renews
its subscription. The device answers a renewal with a notification of the value that it has then.
"""

import math
import random
from bisect import bisect_right
from dataclasses import dataclass, field

from tools.lint.tests.counting_rules_host import Host, Message, change, read


@dataclass
class Site:
    host: Host
    stamps: bool = True  # the host stamps what arrives; else answers and notifications have a time
    answered: str = "read"  # the time of an answer: when the device "read" the value, or when it
    # had "taken up" the question
    cut: bool = False  # the time of an answer is cut to whole seconds
    rounded: str = ""  # that of a notification is rounded to them, "up", "down" or to the "nearest";
    # reads come at parts of a second
    ahead: int = 0  # how far the clock of the notifications is ahead of that of the answers
    notices_late: int = 0  # up to so long after a change comes the time of its notification
    one_for_both: bool = False  # a renewal's notification stands for the one change not sent yet
    overtakes: bool = True  # a renewal's notification comes before changes that wait to be sent
    renews: bool = False  # after an answer that differs from the held value
    every: int = 0  # the interval of the periodic renewals, 0 for none
    periodic_waits: bool = True  # one that falls due while the host waits after an answer, too
    lost: int | None = None  # the place of the change whose notification is lost
    swallowed: int = field(default=0, init=False)  # changes that a renewal's notification reported

    def messages(self, edges: list[tuple], end: int, rng: random.Random) -> list[Message]:
        """What reaches the host. `edges` begins with the value at the start, before 0."""
        starts, delay = [t for t, _ in edges], self.host.delay

        def value(at):
            return edges[bisect_right(starts, at) - 1][1]

        sent, last = [], -1  # (the change, its value, when it is sent, the time that it carries)
        for time, new in edges[1:]:
            last = max(last + 1, time + rng.randint(0, delay // 2))
            noticed = time + rng.randint(0, int(min(last - time, self.notices_late)))
            sent.append((time, new, last, noticed))
        asks = {0, *range(rng.randint(5, 25), end, 30)}
        asks |= {t + rng.randint(-1, 4) for t in starts[1:] for _ in range(2) if rng.random() < 0.7}
        answers = []
        for asked in sorted(asks):
            taken = asked + rng.randint(0, delay // 4)
            if self.rounded:
                taken += round(random.Random(asked).random(), 3)
            arrived = taken + rng.randint(0, delay // 4)
            if self.stamps:
                answers.append(read(arrived, value(taken), asked=asked))
            else:
                time = asked if self.answered == "taken up" else taken
                time = math.floor(time) if self.cut else time
                answers.append(read(time, value(taken), arrived, question=asked))
        out = answers + self.renewals(value, sent, answers, end, rng.random())
        for place, (_, new, arrived, noticed) in enumerate(sent):
            if place != self.lost and arrived not in self.reported:
                out.append(self.notification(noticed, new, arrived))
        return out

    def notification(self, time, new, arrived) -> Message:
        if self.stamps:
            return change(arrived, new)
        time += self.ahead
        if self.rounded:
            time = {
                "up": math.ceil(time),
                "down": math.floor(time),
                "nearest": math.floor(time + 0.5),
            }[self.rounded]
        return change(time, new, arrived, device=True)

    def renewals(self, value, sent, answers, end, seed) -> list[Message]:
        """The notifications of the renewals, each after the wait of `Host.renewal_goes_out`."""
        self.reported = set()  # when the changes would have been sent that a renewal reported
        begin = random.Random(seed).randint(20, self.every) if self.every else end
        due = list(range(begin, end, self.every or 1))
        told = {e[2]: change(e[2], e[1]) for i, e in enumerate(sent) if i != self.lost}
        out, notices, renewed = [], [], -1  # each answer up to `renewed` has had its renewal
        while True:
            known = [*answers, *notices, *(m for t, m in told.items() if t not in self.reported)]
            plans = []  # (when it goes out, the kind, when it was planned)
            if self.renews:
                differ = [m.arrived for m in self.host.that_differ(known) if m.arrived > renewed]
                plans += [(self.host.renewal_goes_out(t, known), 2, t) for t in differ[:1]]
            for t in due[:1]:
                goes_out = self.host.renewal_goes_out(t, known) if self.periodic_waits else t
                plans.append((goes_out, 3, t))
            if not plans:
                break
            now, kind, planned = min(plans)
            if kind == 2:
                renewed = max(now, planned)
            else:
                due.pop(0)
            rng = random.Random(f"{seed} {kind} {planned}")  # the same for each way to renew
            at = now + rng.randint(0, self.host.delay // 4)
            unsent = {e[2] for e in sent if e[0] <= at < e[2]}
            if self.one_for_both and len(unsent) == 1:
                self.reported |= unsent
            # It overtakes nothing that the device sends later.
            later = [e[2] for e in sent if e[0] > at] + [end + self.host.delay]
            arrived = at + rng.randint(0, self.host.delay // 4)
            if not self.overtakes:
                arrived = max(arrived, *unsent, 0)
            arrived = min(arrived, *later)
            out.append((arrived, at, self.notification(at, value(at), arrived)))
            notices.append(change(arrived, value(at)))
        self.swallowed = len(self.reported)
        return [m for _, _, m in sorted(out, key=lambda e: e[:2])]


def true_signal(rng: random.Random, mode: bool) -> tuple[list[tuple], int, int]:
    """States of 60 s or more, and dropouts of 1 to 9 s, some right before a change. Returns the
    edges, the end and the number of true changes."""
    values = (3, 4, 5) if mode else (True, False)
    state, time, changes = values[0], 30, 6
    edges = [(-100, state)]
    for _ in range(changes):
        time += rng.randint(60, 200)
        if (mode or state) and rng.random() < 0.7:
            other = rng.choice([v for v in values if v != state])
            back = time + rng.randint(1, 9)
            edges += [(time, other), (back, state)]
            time = back + rng.choice((rng.randint(1, 9), rng.randint(40, 90)))
        state = rng.choice([v for v in values if v != state])
        edges.append((time, state))
    return edges, time + 90, changes

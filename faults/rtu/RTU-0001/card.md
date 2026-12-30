---
schema: ocl/card/v1
kind: fault
derived_from: null
id: RTU-0001
name: Compressor short-cycling
equipment: rtu
status: verified
phase: 2
method: rule
severity: 2
category: PROTECTIVE
confidence: MEDIUM
estimation_method: QUALITATIVE_ONLY
source:
  - "HVAC FDD Reference v1.0 §11, RTU-0001"
  - "Albayati et al. 2023"
  - "Ebrahimifakhar et al. 2020"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [RTU-0002, RTU-0010, RTU-0011, HP-0007]
playbooks: [rtu-compressor-refrigerant]
operating_states: "all active modes, for as long as the unit is enabled; the end of a call is no gate"
preconditions: "The host must make a frame on every 60 s sample instant, with the last reading of every input of this rule at or before that instant, and one frame for each reading of any input of this rule, with the time of that reading and the last reading of every other input. Where both fall together, that is one frame (the clock condition). It makes no other frame: one that only repeats the last reading can end a delay between two readings and change the verdict. A host that needs frames closer together reads the value again, and that is a reading. A host that makes one set of frames for all its rules gives this rule only those that belong to it: a frame for a sample instant of another rule, or for a reading that this rule does not take, only repeats the last reading here. The sample instants are the whole multiples of 60 s of the time that the frames carry. A host whose frame times count from a zero that is not a whole number of 60 s away has other sample instants and can reach another verdict. A frame made only for the instant is not a new reading, so it does not shorten a gap between readings. A common zero of time is needed only for hosts that are compared with each other or with a replay, and zeros that are a whole number of sample periods apart, for every rule compared, are enough, unless one of them puts the first frame at exactly 0: that start is judged earlier than any other. The host must report NO_EVAL while yWindowValid is false. A frame interval that holds two sample instants skips one, and the count can then miss or merge starts, so yWindowValid stays false from the frame that reads the skip until the window and the alarm delay have passed from the next sample: at most 4560 s. It is false for the first hour after a start at t = 0, and for up to 4620 s after a start at any other time, one inside the first sample period included (4560 s after a start on a sample instant). A host that frames exactly every 60 s with timestamps that jitter across the sample instants skips on every other frame and reads NO_EVAL permanently. The readings must also be close enough together to see every start: no two readings of comp_status that the rule really used, one after the other, further apart than the shortest time that this compressor runs, or stays off between two runs, which the site enters. That is not the interval that is set: a poll that is late or lost makes it longer. yWindowValid does not show this: 8 starts an hour of 45 s each can stay quiet at frames of 60 s while it is true. A value that the device sends only when it changes (change of value) counts as read until the next notification, also for every limit on the gap between two readings. That holds only while the host confirms that the subscription works. For this it reads the value again at a regular interval, no longer than the limit on that gap which the verdict needs. A confirmed reading is a notification, or a re-read that shows the held value. If a re-read differs from the held value and no notification explains it (below), a change was lost at an unknown time, and the time since the last confirmed reading is a gap between two readings. A re-read without an answer confirms nothing. The subscription must report every change, with no minimum interval that swallows one. Otherwise each notification and each re-read is one reading, like a polled one. A state that is shorter than the device's own scan stays invisible in every case. At a start, where the value arrives only on a change, the host subscribes first and reads the value afterwards, so that no change is lost between the two. That read is the first reading. Until it has an answer there is no reading, and the verdict is NO_EVAL. A notification with an earlier time than the first answered read is not used. One with the same or a later time counts after that read, also when it arrives before the answer. Where the device gives the answer of a read no time, and a notification arrived after the host asked, the notification stands, because the answer can be the older value. If the host's stamp for that answer is not earlier than such notifications, the answer takes the time of the first of them that reports the same value, and comes before it. If none of them reports its value, it takes the time of the first of them all. It is then a sign of a lost change, unless it shows the value held before them or a later notification explains it (below). Where a notification with a time before the question arrives after it, such an answer goes before that notification too, unless a later one reports its value. Where it goes before that notification, the value of the notification stands until the next re-read, also where the answer is the newer one. After a re-read without an answer the held value counts as read only up to the last confirmed reading. The gap runs from there, and not from that re-read, to the next reading. The time of such a re-read is the time at which the host asked. A re-read whose answer arrives longer than the delivery delay (below) after the time that the answer carries is treated like one without an answer. Where the device also sends the value to the host on a change, the delay of an answer without a time of its own runs from the time at which the host asked, for the first read too. For a value that the host only polls, the host's stamp is the time of the reading. A re-read without an answer that has the same time as a notification acts on the value before the notification, whichever of the two arrived first. A notification that arrives longer than the delivery delay after its own time is not used. It is a lost change, so the time since the last confirmed reading is a gap. The value that the host held at the time of that notification is known to be old. It does not count as read after the last confirmed reading, until the host has read the value again, which it does at once. A notification that repeats the held value counts as one more reading. It can mean a lost change, and it is also what a device sends when a subscription is renewed. The host counts such notifications and shows the number. After an answer that differs from the held value, the host does not renew the subscription until the delivery delay after the arrival of that answer is over. Each answer that differs starts the wait again, so a renewal can go out later than one delivery delay after it was planned. The notification that answers a periodic renewal and the answer to a read can arrive in the wrong order, and a sound compressor can then be counted high, also when the host waits and nothing is lost. The host renews no more often than the subscription needs. Of two readings with the same time, the one that arrived later stands. A read and a notification with the same time are the exception: the host takes the read first and then the notification, whichever of the two arrived first, because the notification reports a change. A read that shows what such a notification reports is no sign of a lost change: the notification explains the answer. A later notification that reports what the read shows explains the answer too. For an answer with a time of its own, the notification only has to be later than that time; for one without, it must have arrived after the host asked. In both cases it arrives no later than the delivery delay after the time of the answer (the host's stamp, where the answer has no time). A notification explains an answer only if no notification that reports the value held before the answer lies between the two, also one that arrived too late to be used. A newer re-read that shows the value held before the answer, and lies between the two, blocks the explanation too, unless a notification of that value that is used comes after the one that explains the answer, and no later than the delivery delay after that re-read (from the host's stamp, where it has no time). A re-read is newer if its own time is later than that of the answer, or if the host asked it after the answer arrived. Whether it blocks, the host knows when the delay after that re-read is over. An answer without a time lies where the host put it (above). Where a notification explains the answer, the old value counts as read up to where the answer lies, the answer is the reading that shows the change, and the notification is one more reading. Where none does, the answer is a sign of a lost change. A live host knows that only when the delivery delay after the answer is over, and does not call the answer a lost change before. The host counts the readings that it replaced in these ways. Two changes with one time stamp can hide a whole dropout or a whole state. The host then does not see it. Where the notification of a stop is lost and another one with the same value comes within the delivery delay after the answer, the host does not see that a change was lost, and an alarm can be missed. Keep the delivery delay as short as the site allows. Where the site has confirmed that answers and notifications both carry the time of a device clock, that a notification of a change carries the time at which the value changed, and by how much these clocks can differ at most, a notification whose time is later than that of the answer by more than this difference explains nothing. The host's own stamp is never such a time. The time of an answer has to be the time at which the device read the value. If it can be earlier, or if a time is cut or rounded, that is added to the difference. The confirmation has to hold for every notification that can report a change, also for one that the device sends for a renewal, where no other one reports the change. Without it such a notification can explain the answer. Where the clock of the notifications runs behind that of the answers, or the time of a notification is cut or rounded down, also by rounding to the nearest step, the readings can come into a wrong order, and a sound compressor can alarm, whatever difference the site confirms. An answer whose time is later than the moment at which the device read the value, also by rounding up, can make a sound compressor alarm and can hide a real change. No difference covers this. The loss of the notification of a stop can stay hidden also where the host renewed the subscription shortly before the answer, where the device repeats the value by itself and the host stamps the notifications, even if the host never renews, and where only the notification of a periodic renewal shows the stop. With nothing lost, and with stamps on receipt, a real stop is surely counted only if it is longer than the delivery delay. The site enters the longest delivery delay, from the time of a reading to its arrival at the host. It is 0 where the host stamps the readings when they arrive, but not on a device that sends the host the value on a change and gives the answer of a read no time. There it must cover the round trip of a read, because with a delay of 0 every re-read is late. For every value that is sent on a change, it must also cover how much later than the time of an answer the notification of the same change can arrive, whether the answer has a time of its own or the host's stamp. A reading that arrives longer than this delay after its own time is not used. It counts as missing in the test for gaps between readings, and the host counts such readings and shows the number. A live host gives the rule each reading in a frame that carries the time of that reading, not the time when it is delivered. The frame for a time always goes out the delivery delay after that time, for every reading, so the rule runs behind the clock by a constant time. A frame made only for a sample instant follows the same delayed time line. The whole rule runs on that time line, with its other inputs, its waits and every host gate: a gate that closes at 10:00 applies to the frame that carries 10:00, not to the one that is delivered then. What the host learns after a frame has gone out does not change that frame. It does count for the frames that go out after it. A lost change that the host learns of late still makes a gap in the test for gaps between readings, and can turn a later quiet result into NO_EVAL. The frames of a live run are then those of a replay of the readings that the host used, if the replay follows the clock condition too and leaves out what the host did not know yet when a frame went out. An alarm comes the delivery delay later on the clock. Slow readings can miss starts and cannot invent them. So an alarm stays valid while yWindowValid is true and no two readings that the rule used lie further apart than the alarm delay that is set (900 s as shipped). From the moment the last reading is older than that, the verdict is NO_EVAL, an alarm included, because a start during the pause is counted late. That ends when the host starts the rule fresh, or when the window, the alarm delay and one sample step have passed since the pause ended, 4560 s as shipped. A quiet result is NO_EVAL until the site has entered the two times, and it counts only when no two readings were further apart than the shorter of the two times during the last 4560 s (Host requirements). The unit must be enabled. That is the only state of the unit that the host gates on: the end of a call or of a compressor run belongs to what this rule counts, and a rule that starts fresh at each call never completes its hour. Between two calls the host keeps feeding the rule the live values and the counts and the alarm delay run on. Without a call a quiet result is NO_EVAL: a compressor idle because there is no load produces zero starts, and reporting that as healthy cycling is the opposite of information. An alarm that ends only because the unit went idle is 'not judged since', and cleared only after the rule has been judged without an alarm for 80 min in one call; the minutes of several calls do not add up. When the unit is switched off, the rule starts fresh once it is enabled again. comp_status must be bound per compressor — on a two-compressor unit the OR of both statuses hides every start that happens while the other circuit is already running, and undercounts the cycling of each. When any gate is unmet the verdict is NO_EVAL, not healthy."
points:
  - On_Off_Status__Compressor
outputs:
  - name: yFault
    description: True while more than max_starts_per_hour compressor starts in the trailing hour, counted at 60 s sample instants, have held for 900 s; read it only while yWindowValid is true
  - name: yWindowValid
    description: Evaluability output; true once the first hour's window has filled and no 60 s sample instant has been skipped for the window plus the alarm delay. False means NO_EVAL and yFault is uninterpretable
params:
  max_starts_per_hour:
    default: 6
    unit: "1/h"
    description: Starts per hour above which cycling counts as short-cycling rather than load-following; the reference's ceiling, equivalent to a 10-minute minimum interval between starts. The count is an integer and the comparison strict, so six starts in an hour read clear and seven alarm
    cxf: cntHigh.t
energy_impact:
  affected_subsystem: RTU compressor and refrigeration circuit
  savings_range: 3-5% efficiency loss while cycling; avoided compressor replacement of $2,000-$8,000
  climate_sensitivity: cooling-dominant
  runtime_estimation: "none in-rule — QUALITATIVE_ONLY; the rule sees a run status and cannot price a start. Size the opportunity host-side from cycling hours x rated compressor power x the 3-5% penalty, and treat the avoided replacement as the larger term"
emissions:
  scope: "2"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:0ba484e0e16cf19e25ee649b4ca964685671c73544643d0f3843add05304309b"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:8c27b76bf8310306e22ad10a09db7d3d"
  mutants: { caught: 5, total: 5 }
---

## Description

A compressor starting ten times an hour is not following load. Every start
draws locked-rotor current through windings that have not cooled, restarts
against a head pressure that has not equalized, and pumps oil out of the sump
faster than the return line brings it back. The efficiency loss is modest — the
reference puts it at 3–5%, the cost of running the first minutes of every cycle
before the coil reaches steady state — but the mechanical damage is what costs
money: a compressor worn out early is $2,000–$8,000 plus the days the space
spends uncooled, which is why this card is PROTECTIVE rather than an efficiency
rule. Short-cycling is a symptom, not a root cause; the rule reports that the
compressor is being asked to start too often and the service call decides why.

## Detection Logic

```
count        = starts of comp_status in ((k − 60)·60 s, k·60 s],
               held from the sample instant k·60 s to the next
high         = count > max_starts_per_hour, unless a skip was read
               in the last 3660 s
yFault       = high, sustained continuously for 900 s
yWindowValid = an hour since start, and no skip read in the last 4560 s
                                                    (false ⇒ host reports NO_EVAL)
```

Block graph (`graph.cxf.jsonld`):

![RTU-0001 block graph](diagram.svg)

`startCount`, an `Integers.OnCounter` whose reset is a constant false, counts
every OFF→ON transition of `comp_status` since start — stops and run durations
are not counted. `startNow` samples that count at each 60 s instant and the
sixty `UnitDelay` stages hold it one to sixty instants back, so
`startInWindow`, the count now less the count sixty instants ago, is the number
of starts in the trailing hour as of the latest sample instant. It is a
difference of two whole counts, exact, and `cntHigh` compares it as an Integer
and strictly, so exactly six starts an hour reads clear and seven alarms.
`persist` then requires the count to stay above the ceiling for 15 minutes —
two to three more starts on a unit already cycling hard — which rides out a
defrost sequence or a one-off pressure trip without leaving a compressor
tearing itself apart for an hour. `delayOnInit = true` starts a fresh
persistence interval after reinitialization.

The second chain is the guard. `guardIndex` turns the host's clock into the
index of the current 60 s sample period, and `guardStep` is how far that index
moved between two samples: 1 when every sample instant got its frame. A frame
interval that holds two sample instants shifts the register once for both, so
the oldest stage is older than an hour and the window can over-count until the
gap has left it. The guard reads that step of 2 or more as a skip.
`guardNoSkip` keeps the count's high off `persist` until a window has passed
from the next sample, 3660 s from the frame that reads the skip, and
`guardNoSkipHeld` holds `yWindowValid` false for the window, one sample period
and the alarm delay, 4560 s, so a persistence timer that the skip restarted
cannot report clear while the true verdict is an alarm. Those are the longest
times on a host with a frame on every sample instant.

The sample period (60 s), the sixty stages, the window (3600 s) and the alarm
delay (900 s) are literals in the graph, not card parameters. A sample period
on its own would silently give a window of sixty times the new period, and the
guard's held delay, `guardNoSkipHeld`, is the window plus the alarm delay,
4500 s: an alarm delay retuned on its own would leave `yWindowValid` true for
the difference while a restarted timer reads clear. A site that needs another
sample period, window or alarm delay asks for a variant of this rule.
[Engine #1228](https://github.com/jscott3201/open-control-engine/issues/1228)
asks for the derived parameter that would let one card parameter set both
delays.

## Possible Diagnoses

1. Thermostat or controller differential set too small — the call is satisfied
   within a minute or two and restarts as soon as the space drifts back
2. Equipment oversized for the load: at part load the unit can only meet the
   call by cycling, and no setting adjusts it
3. Low refrigerant charge — suction pressure falls to the cutout every cycle and
   the low-pressure switch does the cycling
4. Defective run capacitor: the compressor stalls on start and drops out on
   thermal overload
5. Iced or fouled evaporator coil starving the suction side. RTU-0002 does not
   detect a blocked coil: low airflow raises the temperature drop it watches
6. Control board or contactor fault chattering the compressor output

## Energy Impact

PROTECTIVE, QUALITATIVE_ONLY. The rule sees one boolean and cannot price a start, so
there is no waste term computable from its inputs. Size the opportunity host-side
from cycling hours × rated compressor power × the reference's 3–5% efficiency
penalty, and treat the $2,000–$8,000 avoided compressor replacement as the larger
term — that probabilistic term is why the fault is severity 2. The mechanism is not
in doubt and the sources (Albayati et al. 2023; Ebrahimifakhar et al. 2020) are
field studies of packaged-unit faults, but the efficiency figure depends on cycle
length and ambient conditions, which this rule does not measure. Confidence is
MEDIUM because a compressor right at the limit can alarm one start early (Host
requirements). Cooling-dominant.

## Emissions Impact

Scope 2, QUALITATIVE_EMISSIONS. AHU-0001's convention gives a PROTECTIVE fault with
no emitting stream scope "N/A"; this card does not qualify, because the 3–5%
efficiency loss is electricity a compressor actually draws. The larger emissions
term is indirect: a compressor replaced years early carries the embodied carbon of a
new compressor plus its refrigerant charge. Avoided-emissions basis: N/A.

## Deviations

- **This rule needs frames at least every 60 s, and the reason is Nyquist.** A
  start is visible only if the compressor is seen OFF on one frame and ON on a
  later one, so the fastest observable cycling is `1800/dt` starts per hour; at
  the library's usual 300 s tick that ceiling is exactly 6/h — the threshold
  itself — and the rule could never fire. The counter samples every 60 s, where
  the ceiling is 30/h, and the clock condition asks for a frame at every sample
  instant. That is necessary and not sufficient: the readings must also be no
  further apart than the shortest run or stop (Host requirements).
- **The clock condition replaces `count_scale`** (preconditions). A faster host
  keeps the 60 s resolution and needs no setting, so the silent failure of a
  `count_scale` left at 60 on a 120 s tick, which read double the true count, is
  gone, and `count_window` and `count_scale` are retired. A slower host or a
  dropped frame skips a sample instant, and the count can over-count until the
  gap has left the register, so a skip can raise a false alarm. A clear verdict
  is no proof either, because the gap can hide starts (Host requirements). The
  guard reads the skip, withholds the alarm and reports NO_EVAL for 4560 s. A
  host that frames exactly every 60 s with timestamps that jitter across the
  sample instants reads a skip on every other frame and NO_EVAL for good: it
  fails safe, and `replay-jitter_across_grid` shows it. The witnesses under
  `evidence/RTU-0001/witnesses/` run the rule at 30 s, 61 s and 300 s frames,
  and replay one and two dropped frames, a gap, a start lost in a dropped frame,
  a restart, jitter and float noise.
- **The start-up NO_EVAL is a bound.** A start at t = 0 reads valid from
  3600 s. A start at any other time reads as a skip, and when it falls between
  two sample instants so does the first frame after the next one, because
  `guardIndexPrev` holds its start value until then; a start inside the first
  sample period is no exception. `yWindowValid` then turns true the window and
  the alarm delay after the first frame at or after the second sample instant
  from the start: 4560 s after a start on a sample instant and up to 4620 s
  after one between two, on a host with a frame on every sample instant
  (`replay-restart`).
- **`min_run_time` is not in the graph.** The reference lists it as a 5-minute
  tunable but its printed equation is `comp_starts_per_hour >
  max_starts_per_hour` and nothing else, and the starts-per-hour ceiling
  subsumes the protective intent: ten 2-minute runs is both a min-run-time
  violation and 10 starts an hour. A site wanting the stricter per-cycle test
  can add a companion rule.
- **A trailing-hour count read at 60 s sample instants, because the block set
  has no windowed counter.** `Integers.OnCounter` counts from start, and the
  register differences it against its own samples, so the count is rolling, not
  the tumbling count a host-driven hourly reset would give, whose verdict would
  depend on where the hour boundary fell. A start enters the count at the first
  sample instant at or after it and leaves sixty instants later. On a host that
  frames faster than 60 s, an onset or a clear is therefore reported up to one
  sample period, less one frame, late.
- **Frame 0 is not counted.** `OnCounter` does not count a trigger that is
  already true at initialisation, the execution profile's frame-0 rule, so a
  unit already running at load is not a start (`startup_pulse_is_inert`). The
  card parameter `initial_running_status`, which named the old edge block's
  start value, is retired with that block.
- **The first hour is a lower bound, not an extrapolation.** Every stage starts
  at zero, so until an hour has passed the window counts the starts since start
  and never extrapolates a rate: two starts in the first three minutes read two
  (`warmup_two_starts_stay_clear`), and a single start one frame after the load
  reads one (`single_start_after_load_stays_clear`). The rule's earlier
  moving-average counter read the two starts as a pace near 40 an hour, and
  because the 900 s alarm delay expired long before its window filled, it raised
  `yFault` at 960 s on the strength of two starts; that scenario now stays
  clear. A count above the ceiling in the first hour is seven real starts, so
  the persistence timer may start on it, while `yWindowValid` is false and the
  host reports NO_EVAL.
- **Strict `>` on a discrete count.** Exactly six starts an hour is clear and
  seven alarms, the reference's `> max_starts_per_hour` read literally, and the
  comparison is on an Integer, exact at the boundary.
- **The counting window is half-open.** A start exactly an hour old has just
  left it, so a compressor starting every 10 minutes holds six starts in every
  trailing hour and reads clear (`six_starts_per_hour_stays_clear`). The
  reference is silent; it matters only on the threshold and it errs toward
  silence.
- **How long a crossing survives is the window minus the span of the starts
  that caused it.** Seven starts packed into ten minutes hold `cntHigh` for
  nearly an hour and always alarm; seven spread across 54 minutes hold it for
  360 s and never do (`spread_burst_clears_before_delay`) — same starts per
  hour, opposite verdicts, and the difference is not visible in the printed
  equation. Seven starts spanning 2640 s hold it for exactly the alarm delay
  and alarm for one sample instant (`seven_starts_alarm_for_one_tick`); the
  same starts one sample period wider never alarm
  (`seven_starts_one_sample_wider_stay_clear`). What the rule reports is
  cycling sustained above the ceiling, not every excursion through it.
- **The alarm delay is fixed at 900 s.** The card offered it as the parameter
  `alarm_delay`; here it is a literal, for the reason under Detection Logic,
  and a site that retunes it asks for a variant.
- **The reference tags this fault for both RTU and HP.** This card is the
  RTU-family instance (AHU-0025 precedent); the heat-pump sibling would
  restate the graph against a heat-pump compressor status and would have to say
  something about defrost cycles, which are starts that mean nothing is wrong.
- Severity 2 (high), phase 2, method `rule`, and the tunable defaults are the
  reference's chapter 11 card; its §5.8.3 index corroborates and carries no
  severity column. `g36: null` — PNNL/research-derived, not a G36 §5.16.14
  clause.
- Operating states are declared, not gated: the reference marks the fault
  applicable in every active mode, and the graph has nothing to exclude.
- `seven_starts_alarm_for_one_tick` asserts the exact expiry ticks of
  `guardFull` at 3600 s and of `persist` at 7740 s.
- `persist.delayOnInit = true` and `guardFull.delayOnInit = true` (the
  Modelica/CDL default is `false`), the library's standing choice: a count
  already above the ceiling at load waits out the full 15 minutes instead of
  alarming on the first frame after a restart, and at `false` `guardFull`'s
  constant-true input would pass on frame 0 and the window would read full when
  it was empty. `guardNoSkip` and `guardNoSkipHeld` keep the class default
  `false`, the exception SCHEMA.md states for the guard's no-skip delays: their
  input is the absence of a skip, which a start at t = 0 has from its first
  frame and a start at any other time reads as a skip. At `true` they would hold
  the count back for the first hour and keep `yWindowValid` false for the first
  4500 s.

## Notes

Bind `comp_status` per compressor and deploy one instance per circuit, as the
RTU point dictionary requires. An OR across two circuits undercounts: a lag
start while the lead is already running never moves the signal, so a unit whose
lead runs continuously can cycle its lag circuit all afternoon and read healthy.

Remediation follows the [rtu-compressor-refrigerant](../../../playbooks/rtu-compressor-refrigerant.md)
playbook — thermostat differential, then charge, then the run capacitor —
confirming resolution at fewer than 6 starts/hr with a 5-minute minimum on-time
over 48 hours. The one remote check worth doing before the truck roll is
diagnosis 1: if the cooling call is satisfied within a minute or two of every
start, widen the differential. RTU-0002 reports low cooling capacity only after
an unbroken hour of cooling, so its silence says nothing about a unit whose only
compressor cycles.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay only).

**Readings close enough to see every start.** The site enters the shortest time that this compressor
runs and the shortest time that it stays off between two runs. Take them from the minimum on and off
times that are set in the thermostat or in the unit's control. Or measure them, on a mild day and on
a hot one, with readings 10 s apart or closer, and take off one of those intervals for the error of
the measurement. What counts is the longest time between two readings of `comp_status` that the rule
really used, one after the other. It must be no longer than the shorter of the two times. It is not
the interval that is set: a poll that is late or lost makes it longer. A run that ends sooner than
the time that the site entered can still be missed. A stall at the start, a pressure switch, the
overload or a chattering contactor (Possible Diagnoses) can end one within a minute.

**A frame on every sample instant, and one for each reading** (the clock condition). The sample
instants are the whole multiples of 60 s of the time that the frames carry. On each of them the host
makes a frame with the last reading of every input of this rule at or before it. A host whose frame
times count from a zero that is not a whole number of 60 s away has other sample instants and can
reach another verdict. The host also makes a frame for each reading of any input of this rule, with
the time of that reading and the last reading of every other input. Where a reading falls on a
sample instant, that is one frame. It makes no other frame: one that only repeats the last reading
can end a delay between two readings and change the verdict. A host that needs frames closer
together reads the value again, and that is a reading. A host that makes one set of frames for all
its rules gives this rule only those that belong to it: a frame for a sample instant of another
rule, or for a reading that this rule does not take, only repeats the last reading here. The rule
counts at the sample instants. A host without a frame there gives it a later reading instead, and so
counts a start between the instant and that reading one sample too early. In replay with the same
readings, the rule alarmed on a host with these frames and not on one without them, and in another
case the other way round. A frame made only for the instant is not a new reading, so it does not
shorten a gap between readings. The duty to make a frame on every sample instant ends for this rule
with its next counter, planned for release 0.8.0, which has no sample period ([event counters
v2](../../../docs/design/event-counters-v2.md)).

**A value that arrives only on a change** (change of value) counts as read until the next
notification, also for the limits on the gap between two readings below. That holds only while the
host confirms that the subscription works. For this it reads the value again at a regular interval,
no longer than the limit on that gap which the verdict needs. With a longer interval the
notifications of two changes can both be lost, and the next re-read still agrees. If a re-read
differs from the held value and no notification explains it (below), a change was lost at an unknown
time. The time since the last confirmed reading (the last notification, or the last re-read that
agreed) is then a gap between two readings. A re-read without an answer confirms nothing. The
subscription must report every change, with no minimum interval that swallows one. Otherwise each
notification and each re-read is one reading, like a polled one. A state that is shorter than the
device's own scan stays invisible in every case.

**The first reading of such a value.** At a start the host subscribes first and reads the value
afterwards, so that no change is lost between the two. That read is the first reading. Until the
read has an answer there is no reading, and the verdict is NO_EVAL. A notification with an earlier
time than the first answered read is not used. One with the same or a later time counts after that
read, also when it arrives before the answer.

**An answer without a time.** Where the device gives the answer of a read no time, and a
notification arrived after the host asked, the notification stands, because the answer can be the
older value. If the host's stamp for that answer is not earlier than such notifications, the answer
takes the time of the first of them that reports the same value, and comes before it. If none of
them reports its value, it takes the time of the first of them all. It is then a sign of a lost
change, unless it shows the value held before them or a later notification explains it (below).
Where a notification with a time before the question arrives after it, such an answer goes before
that notification too, unless a later one reports its value. Where it goes before that notification,
the value of the notification stands until the next re-read, also where the answer is the newer one.

**A re-read without an answer, a late notification and a repeated one.** After a re-read without an
answer the held value counts as read only up to the last confirmed reading. The gap runs from there,
and not from that re-read, to the next reading. The time of such a re-read is the time at which the
host asked. A re-read whose answer arrives longer than the delivery delay (below) after the time
that the answer carries is treated like one without an answer. Where the device also sends the value
to the host on a change, the delay of an answer without a time of its own runs from the time at
which the host asked, for the first read too. For a value that the host only polls, the host's stamp
is the time of the reading. A re-read without an answer that has the same time as a notification
acts on the value before the notification, whichever of the two arrived first. A notification that
arrives longer than the delivery delay after its own time is not used. It is a lost change, so the
time since the last confirmed reading is a gap. The value that the host held at the time of that
notification is known to be old. It does not count as read after the last confirmed reading, until
the host has read the value again, which it does at once. A notification that repeats the held value
counts as one more reading. It can mean a lost change, and it is also what a device sends when a
subscription is renewed. The host counts such notifications and shows the number.

**Two readings with one time.** The one that arrived later stands. A read and a notification with
the same time are the exception: the host takes the read first and then the notification, whichever
of the two arrived first, because the notification reports a change. A read that shows what such a
notification reports is no sign of a lost change: the notification explains the answer. The host
counts the readings that it replaced in these ways. Two changes with one time stamp can hide a whole
dropout or a whole state. The host then does not see it.

**An answer that comes before its notification.** A later notification that reports what the read
shows explains the answer too. For an answer with a time of its own, the notification only has to be
later than that time; for one without, it must have arrived after the host asked. In both cases it
arrives no later than the delivery delay after the time of the answer (the host's stamp, where the
answer has no time). A notification explains an answer only if no notification that reports the
value held before the answer lies between the two, also one that arrived too late to be used. A
newer re-read that shows the value held before the answer, and lies between the two, blocks the
explanation too, unless a notification of that value that is used comes after the one that explains
the answer, and no later than the delivery delay after that re-read (from the host's stamp, where it
has no time). A re-read is newer if its own time is later than that of the answer, or if the host
asked it after the answer arrived. Whether it blocks, the host knows when the delay after that
re-read is over. An answer without a time lies where the host put it (above). Where a notification
explains the answer, the old value counts as read up to where the answer lies, the answer is the
reading that shows the change, and the notification is one more reading. Where none does, the answer
is a sign of a lost change. A live host knows that only when the delivery delay after the answer is
over, and does not call the answer a lost change before. The frame for the time of the answer goes
out no sooner than that. Where the answer went before an earlier notification, the frame for that
time can be out already, and it stays. Where the notification of a stop is lost and another one with
the same value comes within the delivery delay after the answer, the host does not see that a change
was lost, and an alarm can be missed. Keep the delivery delay as short as the site allows.

**When the host renews the subscription.** After an answer that differs from the held value, the
host does not renew the subscription until the delivery delay after the arrival of that answer is
over. The device answers a renewal with a notification of its value, and one that comes before that
can explain an answer for which the notification of the change was lost. Each answer that differs
starts the wait again, so a renewal can go out later than one delivery delay after it was planned.
The notification that answers a periodic renewal and the answer to a read can arrive in the wrong
order, and a sound compressor can then be counted high, also when the host waits and nothing is
lost. The host renews no more often than the subscription needs.

**Times of device clocks.** Where the site has confirmed that answers and notifications both carry
the time of a device clock, that a notification of a change carries the time at which the value
changed, and by how much these clocks can differ at most, a notification whose time is later than
that of the answer by more than this difference explains nothing. The host's own stamp is never such
a time. The time of an answer has to be the time at which the device read the value. If it can be
earlier, or if a time is cut or rounded, that is added to the difference. The confirmation has to
hold for every notification that can report a change, also for one that the device sends for a
renewal, where no other one reports the change. Without it such a notification can explain the
answer. Where the clock of the notifications runs behind that of the answers, or the time of a
notification is cut or rounded down, also by rounding to the nearest step, the readings can come
into a wrong order, and a sound compressor can alarm, whatever difference the site confirms. An
answer whose time is later than the moment at which the device read the value, also by rounding up,
can make a sound compressor alarm and can hide a real change. No difference covers this.

**What can stay hidden.** The loss of the notification of a stop can stay hidden also where the host
renewed the subscription shortly before the answer, where the device repeats the value by itself and
the host stamps the notifications, even if the host never renews, and where only the notification of
a periodic renewal shows the stop. With nothing lost, and with stamps on receipt, a real stop is
surely counted only if it is longer than the delivery delay.

**The site enters the longest delivery delay,** from the time of a reading to its arrival at the
host. It is 0 where the host stamps the readings when they arrive, but not on a device that sends
the host the value on a change and gives the answer of a read no time. There it must cover the round
trip of a read, because with a delay of 0 every re-read is late. For every value that is sent on a
change, it must also cover how much later than the time of an answer the notification of the same
change can arrive, whether the answer has a time of its own or the host's stamp. A reading that
arrives longer than this delay after its own time is not used, because the frame that needs it can
be gone. It counts as missing in the test for gaps between readings. The host counts such readings
and shows the number.

**A live host runs behind by the delivery delay.** It gives the rule each reading in a frame that
carries the time of that reading, not the time when it is delivered. The frame for a time always
goes out the delivery delay after that time, for every reading. By then every reading that decides
it has arrived or is not used. The frames made only for a sample instant follow that same delayed
time line. What the host learns after a frame has gone out, such as a late notification, does not
change that frame. It does count for the frames that go out after it. A lost change that the host
learns of late still makes a gap in the test for gaps between readings, and can turn a later quiet
result into NO_EVAL. The frames of a live run are then those of a replay of the readings that the
host used, if the replay follows the clock condition too and leaves out what the host did not know
yet when a frame went out. So both count the same, and an alarm comes the delivery delay later on
the clock. With the time of delivery in the frames, every change moves against the 60 s steps of the
count, and the verdict can differ.

**The whole rule runs on that delayed time line,** with its other inputs, its waits and every host
gate. A gate that closes at 10:00 applies to the frame that carries 10:00, not to the one that is
delivered then.

Slow readings can miss starts and cannot invent them:

- **An alarm stays valid** while `yWindowValid` is true and no two readings that the rule used lie
  further apart than the alarm delay that is set, 900 s as shipped.
- **The starts of an alarm are real,** but the hour can be up to one reading longer, so a compressor
  right at its limit can alarm one start early. With readings up to 60 s apart the hour is up to
  3,660 s, otherwise one hour plus the longest time between two readings that the rule used.
- **After a longer pause the verdict is NO_EVAL, an alarm included.** A start during the pause is
  counted when the pause ends. It is real, but it is counted so late that 6 starts an hour can look
  like 7. This happens because the host goes on framing with the last reading, and `yWindowValid`
  stays true. In replay a sound compressor alarmed after a pause of 970 s, and not after 900 s or
  less.
- **This NO_EVAL begins** when the last reading is older than the alarm delay. **It ends** when the
  host starts the rule fresh, or when the window, the alarm delay and one sample step have passed
  since the pause ended: 3600 + 900 + 60 = 4560 s as shipped.
- **A variant with another alarm delay** moves both values. A shorter delay shortens the allowed
  pause. For the pause, a delay that is not a whole number of 60 s steps counts as the next lower
  one: 1000 s allows 960 s. Put the delay itself into the sum above.
- **A quiet result is NO_EVAL** while the readings are further apart than the shorter of the two
  times, and while the site has not entered the two times.
- **A quiet result stays NO_EVAL after the last gap that was too long,** until the lost starts can
  no longer hide an alarm. That is the same sum, 4560 s as shipped, from the frame that ends the
  gap, as after a skipped sample. So one lost reading can cost 76 minutes of quiet results.

Replayed over 12 h with 12 different offsets between the runs and the frames, with a fresh reading in
each frame, on assumed compressors:

| Compressor | Frames of 60 s | 40 s | 30 s |
|---|---|---|---|
| 8 starts an hour, 45 s on, 405 s off | quiet in 6 of 12 | alarm | alarm |
| 8 starts an hour, 405 s on, 45 s off | quiet in 6 of 12 | alarm | alarm |

**Verdict.** FAULT only while the operating states and the preconditions of this card hold,
`yWindowValid` is true and the readings allow an alarm, as above. Healthy only if the readings were
also close enough for long enough, as above. Otherwise NO_EVAL, never healthy.

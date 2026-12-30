---
schema: ocl/card/v1
kind: fault
derived_from: null
id: PMP-0004
name: Pump short-cycling
equipment: pmp
status: verified
phase: 2
method: rule
severity: 3
category: PROTECTIVE
confidence: MEDIUM
estimation_method: QUALITATIVE_ONLY
source:
  - "DOE/Hydraulic Institute, Improving Pumping System Performance: A Sourcebook for Industry, 2nd ed., PDF p.50 / printed p.48 — repeated starts wear controllers, contacts, seals, and bearings"
  - "Library-authored executable adaptation; no cited source publishes a portable starts-per-hour limit for every hydronic pump"
  - "Library graph precedents CHW-0009, TOWER-0003 and RTU-0001 — a start count sampled at 60 s instants over a trailing hour"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [PMP-0003, VFD-0004]
playbooks: [vfd-pump-faults]
operating_states: "all plant states in which this individual pump may legitimately be started; seasonal lockout with no starts is a valid clear result"
preconditions: "Bind pump_status to independent per-pump proof of actual motor operation, not a command or an OR across a lead/lag fleet. Status transitions must represent real starts rather than communication loss, COV replay, or a changing software encoding. The host must make a frame on every 60 s sample instant, with the last reading of every input of this rule at or before that instant, and one frame for each reading of any input of this rule, with the time of that reading and the last reading of every other input. Where both fall together, that is one frame (the clock condition). It makes no other frame: one that only repeats the last reading can end a delay between two readings and change the verdict. A host that needs frames closer together reads the value again, and that is a reading. A host that makes one set of frames for all its rules gives this rule only those that belong to it: a frame for a sample instant of another rule, or for a reading that this rule does not take, only repeats the last reading here. The sample instants are the whole multiples of 60 s of the time that the frames carry. A host whose frame times count from a zero that is not a whole number of 60 s away has other sample instants and can reach another verdict. A frame made only for the instant is not a new reading, so it does not shorten a gap between readings. A common zero of time is needed only for hosts that are compared with each other or with a replay, and zeros that are a whole number of sample periods apart, for every rule compared, are enough, unless one of them puts the first frame at exactly 0: that start is judged earlier than any other. The host must report NO_EVAL while yWindowValid is false. A frame interval that holds two sample instants skips one, and the count can then miss or merge starts, so yWindowValid stays false from the frame that reads the skip until a window has passed from the next sample: at most 3660 s. It is false for the first hour after a start at t = 0, and for up to 3720 s after a start at any other time, one inside the first sample period included (3660 s after a start on a sample instant). A host that frames exactly every 60 s with timestamps that jitter across the sample instants skips on every other frame and reads NO_EVAL permanently. The readings must also be close enough together to see every start: no two readings of pump_status that the rule really used, one after the other, further apart than the shortest time that this pump runs, or stays off between two runs, which the site enters. That is not the interval that is set: a poll that is late or lost makes it longer. yWindowValid does not show this: 5 starts an hour of 45 s each can stay quiet at frames of 60 s while it is true. A value that the device sends only when it changes (change of value) counts as read until the next notification, also for every limit on the gap between two readings. That holds only while the host confirms that the subscription works. For this it reads the value again at a regular interval, no longer than the limit on that gap which the verdict needs. A confirmed reading is a notification, or a re-read that shows the held value. If a re-read differs from the held value and no notification explains it (below), a change was lost at an unknown time, and the time since the last confirmed reading is a gap between two readings. A re-read without an answer confirms nothing. The subscription must report every change, with no minimum interval that swallows one. Otherwise each notification and each re-read is one reading, like a polled one. A state that is shorter than the device's own scan stays invisible in every case. At a start, where the value arrives only on a change, the host subscribes first and reads the value afterwards, so that no change is lost between the two. That read is the first reading. Until it has an answer there is no reading, and the verdict is NO_EVAL. A notification with an earlier time than the first answered read is not used. One with the same or a later time counts after that read, also when it arrives before the answer. Where the device gives the answer of a read no time, and a notification arrived after the host asked, the notification stands, because the answer can be the older value. If the host's stamp for that answer is not earlier than such notifications, the answer takes the time of the first of them that reports the same value, and comes before it. If none of them reports its value, it takes the time of the first of them all. It is then a sign of a lost change, unless it shows the value held before them or a later notification explains it (below). Where a notification with a time before the question arrives after it, such an answer goes before that notification too, unless a later one reports its value. Where it goes before that notification, the value of the notification stands until the next re-read, also where the answer is the newer one. After a re-read without an answer the held value counts as read only up to the last confirmed reading. The gap runs from there, and not from that re-read, to the next reading. The time of such a re-read is the time at which the host asked. A re-read whose answer arrives longer than the delivery delay (below) after the time that the answer carries is treated like one without an answer. Where the device also sends the value to the host on a change, the delay of an answer without a time of its own runs from the time at which the host asked, for the first read too. For a value that the host only polls, the host's stamp is the time of the reading. A re-read without an answer that has the same time as a notification acts on the value before the notification, whichever of the two arrived first. A notification that arrives longer than the delivery delay after its own time is not used. It is a lost change, so the time since the last confirmed reading is a gap. The value that the host held at the time of that notification is known to be old. It does not count as read after the last confirmed reading, until the host has read the value again, which it does at once. A notification that repeats the held value counts as one more reading. It can mean a lost change, and it is also what a device sends when a subscription is renewed. The host counts such notifications and shows the number. After an answer that differs from the held value, the host does not renew the subscription until the delivery delay after the arrival of that answer is over. Each answer that differs starts the wait again, so a renewal can go out later than one delivery delay after it was planned. The notification that answers a periodic renewal and the answer to a read can arrive in the wrong order, and a sound pump can then be counted high, also when the host waits and nothing is lost. The host renews no more often than the subscription needs. Of two readings with the same time, the one that arrived later stands. A read and a notification with the same time are the exception: the host takes the read first and then the notification, whichever of the two arrived first, because the notification reports a change. A read that shows what such a notification reports is no sign of a lost change: the notification explains the answer. A later notification that reports what the read shows explains the answer too. For an answer with a time of its own, the notification only has to be later than that time; for one without, it must have arrived after the host asked. In both cases it arrives no later than the delivery delay after the time of the answer (the host's stamp, where the answer has no time). A notification explains an answer only if no notification that reports the value held before the answer lies between the two, also one that arrived too late to be used. A newer re-read that shows the value held before the answer, and lies between the two, blocks the explanation too, unless a notification of that value that is used comes after the one that explains the answer, and no later than the delivery delay after that re-read (from the host's stamp, where it has no time). A re-read is newer if its own time is later than that of the answer, or if the host asked it after the answer arrived. Whether it blocks, the host knows when the delay after that re-read is over. An answer without a time lies where the host put it (above). Where a notification explains the answer, the old value counts as read up to where the answer lies, the answer is the reading that shows the change, and the notification is one more reading. Where none does, the answer is a sign of a lost change. A live host knows that only when the delivery delay after the answer is over, and does not call the answer a lost change before. The host counts the readings that it replaced in these ways. Two changes with one time stamp can hide a whole dropout or a whole state. The host then does not see it. Where the notification of a stop is lost and another one with the same value comes within the delivery delay after the answer, the host does not see that a change was lost, and an alarm can be missed. Keep the delivery delay as short as the site allows. Where the site has confirmed that answers and notifications both carry the time of a device clock, that a notification of a change carries the time at which the value changed, and by how much these clocks can differ at most, a notification whose time is later than that of the answer by more than this difference explains nothing. The host's own stamp is never such a time. The time of an answer has to be the time at which the device read the value. If it can be earlier, or if a time is cut or rounded, that is added to the difference. The confirmation has to hold for every notification that can report a change, also for one that the device sends for a renewal, where no other one reports the change. Without it such a notification can explain the answer. Where the clock of the notifications runs behind that of the answers, or the time of a notification is cut or rounded down, also by rounding to the nearest step, the readings can come into a wrong order, and a sound pump can alarm, whatever difference the site confirms. An answer whose time is later than the moment at which the device read the value, also by rounding up, can make a sound pump alarm and can hide a real change. No difference covers this. The loss of the notification of a stop can stay hidden also where the host renewed the subscription shortly before the answer, where the device repeats the value by itself and the host stamps the notifications, even if the host never renews, and where only the notification of a periodic renewal shows the stop. With nothing lost, and with stamps on receipt, a real stop is surely counted only if it is longer than the delivery delay. The site enters the longest delivery delay, from the time of a reading to its arrival at the host. It is 0 where the host stamps the readings when they arrive, but not on a device that sends the host the value on a change and gives the answer of a read no time. There it must cover the round trip of a read, because with a delay of 0 every re-read is late. For every value that is sent on a change, it must also cover how much later than the time of an answer the notification of the same change can arrive, whether the answer has a time of its own or the host's stamp. A reading that arrives longer than this delay after its own time is not used. It counts as missing in the test for gaps between readings, and the host counts such readings and shows the number. A live host gives the rule each reading in a frame that carries the time of that reading, not the time when it is delivered. The frame for a time always goes out the delivery delay after that time, for every reading, so the rule runs behind the clock by a constant time. A frame made only for a sample instant follows the same delayed time line. The whole rule runs on that time line, with its other inputs, its waits and every host gate: a gate that closes at 10:00 applies to the frame that carries 10:00, not to the one that is delivered then. What the host learns after a frame has gone out does not change that frame. It does count for the frames that go out after it. A lost change that the host learns of late still makes a gap in the test for gaps between readings, and can turn a later quiet result into NO_EVAL. The frames of a live run are then those of a replay of the readings that the host used, if the replay follows the clock condition too and leaves out what the host did not know yet when a frame went out. An alarm comes the delivery delay later on the clock. Slow readings can miss starts and cannot invent them. This rule has no alarm delay, so with readings further apart than 60 s the verdict is NO_EVAL altogether, an alarm included. That begins when the last reading is older than 60 s. It ends when the host starts the rule fresh, or when the window and one sample step have passed since the gap ended, 3660 s. A quiet result also needs readings no further apart than the site's shortest times, so for it the smaller of the two holds. A quiet result is NO_EVAL until the site has entered the two times, and it counts only when no two readings were further apart than the smaller of 60 s and the shorter of the two times during the last 3660 s (Host requirements). Exclude approved exercise, commissioning, and functional-test sequences. When any obligation is unmet the verdict is NO_EVAL, not healthy."
points:
  - Pump_On_Off_Status
outputs:
  - name: yFault
    description: True while more than max_starts pump starts fall in the trailing hour, counted at 60 s sample instants; read it only while yWindowValid is true
  - name: yWindowValid
    description: Evaluability output; true once the first hour's window has filled and no 60 s sample instant has been skipped for the window. False means NO_EVAL and yFault is uninterpretable
params:
  max_starts:
    default: 4
    unit: "1/h"
    description: "Allowed starts per hour. ADOPTED_TUNABLE commissioning placeholder; the pump/motor manufacturer and plant sequence are authoritative. The count is an integer and the comparison strict, so exactly four starts in an hour read clear and five fault."
    cxf: cntHigh.t
energy_impact:
  affected_subsystem: Pump motor, VFD/starter, coupling, seals, and hydronic staging
  savings_range: "No portable kWh or avoided-maintenance value; the dominant benefit is reduced starts and component wear"
  climate_sensitivity: loop-dependent
  runtime_estimation: "none in-rule — QUALITATIVE_ONLY. The graph sees only run proof and cannot distinguish acceleration energy, pump size, or the cause of cycling"
emissions:
  scope: "2"
  method: QUALITATIVE_EMISSIONS
validation:
  - kind: simulation_fpr
    harness: simharness/v1
    date: 2026-08-20
    fleet: "EnergyPlus 25.1 OfficeLarge STD2019 Denver, one July + one January week, one individual HW pump, plant mode at 60 s"
    scenarios: 2
    failures: 0
    notes: "single RunPeriod with timeline/cadence validation; strictly positive pump active power is the disclosed status proxy and the graph copy uses count_scale=60. Cycles completed inside 120 s remain unobservable. This run measured the rule's earlier moving-average graph; the sampled graph has not been re-swept"
verified:
  content_id: "oce:canon1:aacb0d907f88134641e2c715d90d00756eae3d6f26176e1c66db7772b72fd927"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:c908df87512d90df29f06e7fedfc1848"
  mutants: { caught: 4, total: 4 }
---

## Description

This rule reports an individual hydronic pump starting too often. Repeated
starts stress the motor, starter or drive, coupling, bearings, and seals, and
usually point to unstable staging, a narrow control deadband, insufficient
system storage, or unreliable proof. The signature is direct—observed starts
per rolling hour—but the cause and acceptable count remain pump- and
sequence-specific.

## Detection Logic

```
count        = starts of pump_status in ((k − 60)·60 s, k·60 s],
               held from the sample instant k·60 s to the next
yFault       = count > max_starts, unless a skip was read in the last 3660 s
yWindowValid = an hour since start, and no skip read in the last 3660 s
                                                    (false ⇒ host reports NO_EVAL)
```

![PMP-0004 block graph](diagram.svg)

`startCount`, an `Integers.OnCounter` whose reset is a constant false, counts
every OFF-to-ON proof transition since start; the status drives its trigger
directly, so stops and run durations are not counted. `startNow` samples that
count at each 60 s instant and the sixty `UnitDelay` stages hold it one to sixty
instants back, so `startInWindow`, the count now less the count sixty instants
ago, is the number of starts in the trailing hour as of the latest sample
instant. It is a difference of two whole counts, exact, and `cntHigh` compares
it as an Integer and strictly: exactly four starts in an hour read clear and
five fault. There is no added persistence: the fifth start inside the trailing
hour raises `yFault` at the first sample instant at or after it.

The second chain is the guard. `guardIndex` turns the host's clock into the
index of the current 60 s sample period, and `guardStep` is how far that index
moved between two samples: 1 when every sample instant got its frame. A frame
interval that holds two sample instants shifts the register once for both, so
the oldest stage is older than an hour and the window can over-count until the
gap has left it. The guard reads that step of 2 or more as a skip.
`guardNoSkip` turns true a full window after the next sample, so it keeps the
count off `yFault` and holds `yWindowValid` false for at most 3660 s from the
frame that reads the skip, on a host with a frame on every sample instant.

The sample period (60 s), the sixty stages and the window (3600 s) are literals
in the graph, not card parameters: a sample period changed on its own would
silently give a window of sixty times the new period. A site that needs another
sample period or window asks for a variant of this rule.

## Possible Diagnoses

1. Differential-pressure or temperature deadband set too narrowly
2. Lead/lag staging with inadequate minimum on/off times
3. Oversized pump or insufficient hydronic buffer at low load
4. VFD/control-loop hunting that repeatedly crosses the run threshold
5. Overload, safety, or drive fault repeatedly tripping and auto-resetting
6. Chattering contactor, current switch, auxiliary contact, or communication
7. Approved exercise/test sequence not excluded by the host

## Energy Impact

PROTECTIVE and QUALITATIVE_ONLY. Short cycles spend proportionally more time
accelerating and less time delivering stable flow, but this Boolean rule cannot
price that loss. The stronger value is avoided motor, starter/drive, seal, and
bearing wear. Size the opportunity host-side from motor power, observed starts,
and manufacturer start limits.

## Emissions Impact

Scope 2, qualitative. Avoiding unnecessary acceleration and premature
component replacement reduces electrical and embodied emissions, but neither
term is computable from run proof alone.

## Deviations

- **The four-start limit is adopted, not source-transcribed.** Pump and motor
  manufacturers publish application-specific limits; four an hour is an
  executable commissioning placeholder and must be reviewed per asset.
- **A trailing-hour count read at 60 s sample instants, because the block set
  has no windowed counter.** `Integers.OnCounter` counts from start, and the
  register differences it against its own samples, so the count is rolling, not
  the tumbling count a host-driven hourly reset would give. A start enters the
  count at the first sample instant at or after it and leaves sixty instants
  later. On a host that frames faster than 60 s, an onset or a clear is
  therefore reported up to one sample period, less one frame, late.
- **The counting window is half-open.** A start exactly an hour old has just
  left it, so a fifth start exactly one window after the first leaves the count
  at four (`half_open_window_boundary_clear`), while five that span one sample
  less share a window for that one sample instant
  (`five_starts_spanning_window_less_one_sample`). It matters only on the
  threshold, and it errs toward silence.
- **The clock condition replaces `count_scale` and its evaluator band**
  (preconditions). A faster host keeps the 60 s resolution and needs no setting,
  so the silent failure of a `count_scale` left at 60 on another tick is gone,
  and `evaluation_window` and `count_scale` are retired. A slower host or a
  dropped frame skips a sample instant, and the count can over-count until the
  gap has left the register, so a skip can raise a false alarm. A clear verdict
  is no proof either, because the gap can hide starts (Host requirements). The
  guard reads the skip, withholds the alarm and reports NO_EVAL for 3660 s. A
  host that frames exactly every 60 s with timestamps that jitter across the
  sample instants reads a skip on every other frame and NO_EVAL for good: it
  fails safe, and `replay-jitter_across_grid` shows it. The witnesses under
  `evidence/PMP-0004/witnesses/` run the rule at 30 s, 61 s and 300 s frames,
  and replay one and two dropped frames, a gap, a start lost in a dropped frame,
  a restart, jitter and float noise.
- **The start-up NO_EVAL is a bound.** A start at t = 0 reads valid from
  3600 s. A start at any other time reads as a skip, and when it falls between
  two sample instants so does the first frame after the next one, because
  `guardIndexPrev` holds its start value until then; a start inside the first
  sample period is no exception. `yWindowValid` then turns true a window after
  the first frame at or after the second sample instant from the start: 3660 s
  after a start on a sample instant and up to 3720 s after one between two, on
  a host with a frame on every sample instant (`replay-restart`).
- **The first hour is a lower bound, not an extrapolation.** Every stage starts
  at zero, so until an hour has passed the window counts the starts since start
  and never extrapolates a rate: one start at 300 s reads one
  (`warmup_single_start_stays_clear`). The rule's earlier moving-average counter
  read that start as a pace above four an hour and raised `yFault` from 420 s to
  840 s, on a count its preconditions told the host to discard. Five real starts
  in the first 25 minutes still raise `yFault` at 1500 s
  (`warmup_rate_raw_asserts`), while `yWindowValid` is false and the host
  reports NO_EVAL. Model reload still loses all prior start history.
- **Frame 0 is not counted.** `OnCounter` does not count a trigger that is
  already true at initialisation, the execution profile's frame-0 rule, so a
  pump already running when the rule loads is not a start
  (`first_sample_true_is_inert`). The card parameter `initial_running_status`,
  which named the old edge block's start value, is retired with that block.
- **No alarm delay is copied from the sibling cards.** The PR brief defines
  `yFault = count > max_starts`; adding TOWER-0003's persistence would change the
  event-window semantics and introduce an unrequested parameter.
- `five_starts_spanning_window_less_one_sample` asserts the exact 3600 s expiry
  tick of `guardFull`.
- `guardFull.delayOnInit = true` (the CDL default is `false`), the library's
  standing choice: at `false` its constant-true input would pass on frame 0 and
  the window would read full when it was empty. `guardNoSkip` keeps the class
  default `false`, the exception SCHEMA.md states for the guard's no-skip
  delays: its input is the absence of a skip, which a start at t = 0 has from
  its first frame and a start at any other time reads as a skip. At `true` it
  would hold the count back for the first hour.
- **Confidence is MEDIUM rather than the brief's proposed HIGH.** Start
  detection is direct, but the shipped start limit has no portable source and a
  status point can be a proof/communications artifact until commissioned.
- **No Pump Delivery Failure cluster is added.** Cycling has no single trigger
  whose repair should clear the mutually different delivery/proof signatures.

## Notes

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay only).

**Readings close enough to see every start.** The site enters the shortest time that this pump runs
and the shortest time that it stays off between two runs. Take them from the minimum on and off
times of the pump staging. ASHRAE Guideline 36-2018 addendum x, §5.20.6.7, starts or stops a lag
pump only after its condition has held for 10 min, so there readings up to 60 s apart are close
enough. What counts is the longest time between two readings of `pump_status` that the rule really
used, one after the other. It must be no longer than the smaller of 60 s and the shorter of the two
times. It is not the interval that is set: a poll that is late or lost makes it longer. A run that
ends sooner than the time that the site entered can still be missed. An overload or a drive fault
that resets by itself, or a chattering contactor (Possible Diagnoses), keeps no minimum time.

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
order, and a sound pump can then be counted high, also when the host waits and nothing is lost. The
host renews no more often than the subscription needs.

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
into a wrong order, and a sound pump can alarm, whatever difference the site confirms. An answer
whose time is later than the moment at which the device read the value, also by rounding up, can
make a sound pump alarm and can hide a real change. No difference covers this.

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

- **With readings further apart than 60 s the verdict is NO_EVAL altogether,** an alarm included.
  The hour of an alarm grows by the longer gap, and this rule has no alarm delay that would hide it.
  This happens because the host goes on framing with the last reading, and `yWindowValid` stays
  true. In replay with readings 120 s apart a sound pump alarmed on 5 starts within 3,718 s. With
  polls every 60 s the first late one makes such a gap, so poll more often, for example every 30 s.
- **The starts of an alarm are real,** but the hour can be up to one reading longer, so a pump right
  at its limit can alarm one start early. With readings up to 60 s apart the hour is up to 3,660 s.
- **This NO_EVAL begins** when the last reading is older than 60 s. **It ends** when the host starts
  the rule fresh, or when the window and one sample step have passed since the pause ended:
  3600 + 60 = 3660 s as shipped.
- **A variant with an alarm delay** adds that delay to the sum above. The 60 s stay, because it is
  not shown that a delay allows more.
- **A quiet result also needs readings no further apart than the site's shortest times,** so for it
  the smaller of the two holds. It is NO_EVAL until the site has entered them.
- **A quiet result stays NO_EVAL after the last gap that was too long,** until the lost starts can
  no longer hide an alarm. That is the same sum, 3660 s as shipped, from the frame that ends the
  gap, as after a skipped sample. So one lost reading can cost 61 minutes of quiet results.

Replayed over 12 h with 12 different offsets between the runs and the frames, with a fresh reading in
each frame, on assumed pumps:

| Pump | Frames of 60 s | 40 s | 30 s |
|---|---|---|---|
| 5 starts an hour, 45 s on, 655 s off | quiet in 8 of 12 | alarm | alarm |
| 5 starts an hour, 655 s on, 45 s off | quiet in 6 of 12 | alarm | alarm |

**Verdict.** FAULT only while the operating states and the preconditions of this card hold,
`yWindowValid` is true and the readings allow an alarm, as above. Healthy only if the readings were
also close enough for long enough, as above. Otherwise NO_EVAL, never healthy.

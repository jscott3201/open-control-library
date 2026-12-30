---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0004
name: Excessive operating state changes per hour
equipment: ahu
status: verified
phase: 1
method: rule
severity: 3
category: COMFORT_ENERGY
confidence: LOW
estimation_method: QUALITATIVE_ONLY
source:
  - "HVAC FDD Reference v1.0 §9, AHU-0004"
  - "G36 §5.16.14 FC#4"
g36: "§5.16.14 FC#4"
clusters: [CLU-01]
suppresses: []
suppressed_by: []
related: [AHU-0016, AHU-0022]
playbooks: [simultaneous-hc]
operating_states: "OS 1–5 (all)"
preconditions: "The host must make a frame on every 300 s sample instant, with the last reading of every input of this rule at or before that instant, and one frame for each reading of any input of this rule, with the time of that reading and the last reading of every other input. Where both fall together, that is one frame (the clock condition). It makes no other frame: one that only repeats the last reading can end a delay between two readings and change the verdict. A host that needs frames closer together reads the value again, and that is a reading. A host that makes one set of frames for all its rules gives this rule only those that belong to it: a frame for a sample instant of another rule, or for a reading that this rule does not take, only repeats the last reading here. The sample instants are the whole multiples of 300 s of the time that the frames carry. A host whose frame times count from a zero that is not a whole number of 300 s away has other sample instants and can reach another verdict. A frame made only for the instant is not a new reading, so it does not shorten a gap between readings. A common zero of time is needed only for hosts that are compared with each other or with a replay, and zeros that are a whole number of sample periods apart, for every rule compared, are enough, unless one of them puts the first frame at exactly 0: that start is judged earlier than any other. The host must report NO_EVAL while yWindowValid is false. Clean operating_state before the rule reads it: every change that a frame shows counts, so a mode that drops back for a moment adds two changes. A slower frame only samples fewer dropouts, and one that lands on a frame still counts. A frame interval that holds two sample instants skips one, and the count can then miss or merge changes, so yWindowValid stays false from the frame that reads the skip for the window, one sample period and the alarm delay (7500 s); it is false for the first hour after a start at t = 0, and for 7800 s after a start at any other time. The readings must also be close enough together to see every change: no two readings of operating_state that the rule really used, one after the other, further apart than the shortest time that this unit stays in one state, which the site enters. That is not the interval that is set: a poll that is late or lost makes it longer. yWindowValid does not show this: 9 changes an hour, with every second state lasting 180 s, stay quiet at frames of 300 s while it is true. A value that the device sends only when it changes (change of value) counts as read until the next notification, also for every limit on the gap between two readings. That holds only while the host confirms that the subscription works. For this it reads the value again at a regular interval, no longer than the limit on that gap which the verdict needs. A confirmed reading is a notification, or a re-read that shows the held value. If a re-read differs from the held value and no notification explains it (below), a change was lost at an unknown time, and the time since the last confirmed reading is a gap between two readings. A re-read without an answer confirms nothing. The subscription must report every change, with no minimum interval that swallows one. Otherwise each notification and each re-read is one reading, like a polled one. A state that is shorter than the device's own scan stays invisible in every case. At a start, where the value arrives only on a change, the host subscribes first and reads the value afterwards, so that no change is lost between the two. That read is the first reading. Until it has an answer there is no reading, and the verdict is NO_EVAL. A notification with an earlier time than the first answered read is not used. One with the same or a later time counts after that read, also when it arrives before the answer. Where the device gives the answer of a read no time, and a notification arrived after the host asked, the notification stands, because the answer can be the older value. If the host's stamp for that answer is not earlier than such notifications, the answer takes the time of the first of them that reports the same value, and comes before it. If none of them reports its value, it takes the time of the first of them all. It is then a sign of a lost change, unless it shows the value held before them or a later notification explains it (below). Where a notification with a time before the question arrives after it, such an answer goes before that notification too, unless a later one reports its value. Where it goes before that notification, the value of the notification stands until the next re-read, also where the answer is the newer one. After a re-read without an answer the held value counts as read only up to the last confirmed reading. The gap runs from there, and not from that re-read, to the next reading. The time of such a re-read is the time at which the host asked. A re-read whose answer arrives longer than the delivery delay (below) after the time that the answer carries is treated like one without an answer. Where the device also sends the value to the host on a change, the delay of an answer without a time of its own runs from the time at which the host asked, for the first read too. For a value that the host only polls, the host's stamp is the time of the reading. A re-read without an answer that has the same time as a notification acts on the value before the notification, whichever of the two arrived first. A notification that arrives longer than the delivery delay after its own time is not used. It is a lost change, so the time since the last confirmed reading is a gap. The value that the host held at the time of that notification is known to be old. It does not count as read after the last confirmed reading, until the host has read the value again, which it does at once. A notification that repeats the held value counts as one more reading. It can mean a lost change, and it is also what a device sends when a subscription is renewed. The host counts such notifications and shows the number. After an answer that differs from the held value, the host does not renew the subscription until the delivery delay after the arrival of that answer is over. Each answer that differs starts the wait again, so a renewal can go out later than one delivery delay after it was planned. The notification that answers a periodic renewal and the answer to a read can arrive in the wrong order, and a sound unit can then be counted high, also when the host waits and nothing is lost. The host renews no more often than the subscription needs. Of two readings with the same time, the one that arrived later stands. A read and a notification with the same time are the exception: the host takes the read first and then the notification, whichever of the two arrived first, because the notification reports a change. A read that shows what such a notification reports is no sign of a lost change: the notification explains the answer. A later notification that reports what the read shows explains the answer too. For an answer with a time of its own, the notification only has to be later than that time; for one without, it must have arrived after the host asked. In both cases it arrives no later than the delivery delay after the time of the answer (the host's stamp, where the answer has no time). A notification explains an answer only if no notification that reports the value held before the answer lies between the two, also one that arrived too late to be used. A newer re-read that shows the value held before the answer, and lies between the two, blocks the explanation too, unless a notification of that value that is used comes after the one that explains the answer, and no later than the delivery delay after that re-read (from the host's stamp, where it has no time). A re-read is newer if its own time is later than that of the answer, or if the host asked it after the answer arrived. Whether it blocks, the host knows when the delay after that re-read is over. An answer without a time lies where the host put it (above). Where a notification explains the answer, the old value counts as read up to where the answer lies, the answer is the reading that shows the change, and the notification is one more reading. Where none does, the answer is a sign of a lost change. A live host knows that only when the delivery delay after the answer is over, and does not call the answer a lost change before. The host counts the readings that it replaced in these ways. Two changes with one time stamp can hide a whole dropout or a whole state. The host then does not see it, and the count of dropouts does not hold it. Where the notification of a change is lost and another one with the same value comes within the delivery delay after the answer, a real state can go as a dropout, and an alarm can be missed. Keep the delivery delay as short as the site allows. An answer can overtake two changes of the mode: it shows 5, and the notifications of 4 and 5 come after it, so the order is 5, 4, 5. With a set time of 0 a sound unit can then alarm. With a longer set time the 4 can go as a dropout, so the count of changes can be low. Where more changes follow within the set time, it can also be high, and a sound unit can then alarm. Where the site has confirmed that answers and notifications both carry the time of a device clock, that a notification of a change carries the time at which the value changed, and by how much these clocks can differ at most, a notification whose time is later than that of the answer by more than this difference explains nothing. The host's own stamp is never such a time. The time of an answer has to be the time at which the device read the value. If it can be earlier, or if a time is cut or rounded, that is added to the difference. The confirmation has to hold for every notification that can report a change, also for one that the device sends for a renewal, where no other one reports the change. Without it such a notification can explain the answer. A change can then stay hidden where a third mode comes between: the notification of the change to 5 is lost, the answer shows 5, and the notifications of 4, of 5 and of 3 follow. Where the clock of the notifications runs behind that of the answers, or the time of a notification is cut or rounded down, also by rounding to the nearest step, the readings can come into a wrong order, and a sound unit can alarm, whatever difference the site confirms. An answer whose time is later than the moment at which the device read the value, also by rounding up, can make a sound unit alarm and can hide a real change. Where only the times of answers are cut to steps, a dropout can seem longer, and a real change shorter, by up to one step. A sound unit can then alarm, and a real change can stay hidden. No difference covers either. A change whose notification is lost can stay hidden also where the host renewed the subscription shortly before the answer, where the device repeats the value by itself and the host stamps the notifications, even if the host never renews, and where only the notification of a periodic renewal shows the change. With nothing lost, and with stamps on receipt, a real state is surely counted only if it is longer than the set time plus the delivery delay. The site enters the longest delivery delay, from the time of a reading to its arrival at the host. It is 0 where the host stamps the readings when they arrive, but not on a device that sends the host the value on a change and gives the answer of a read no time. There it must cover the round trip of a read, because with a delay of 0 every re-read is late. For every value that is sent on a change, it must also cover how much later than the time of an answer the notification of the same change can arrive, whether the answer has a time of its own or the host's stamp. A reading that arrives longer than this delay after its own time is not used. It counts as missing in the test for gaps between readings, and the host counts such readings and shows the number. The host cleans the mode by one cleaning rule. It keeps an accepted mode. The first reading after a fresh start is taken as the accepted mode, with no wait. When a reading differs, the host waits up to a set time from the last reading that showed the accepted mode. If that mode returns within the set time, everything between goes, whatever modes it held. If not, the first differing reading stands, its mode becomes the accepted one, and the cleaning rule goes on from that reading. A wait that is still open when the readings stop ends in the same way: the first differing reading stands. The set time runs from the last reading that showed the accepted mode to the first reading that shows it again, and a dropout is taken out only when that span is at most the set time: a return after exactly the set time is in time. The times are those of the readings, not of the frames. A state that lasts longer than the set time is never taken out, apart from the limits above. Two dropouts with no reading of the accepted mode between them count as one span. With polled readings, removal is certain only when the length of the dropout plus twice the longest gap between readings is at most the set time. Where every gap between polled readings is longer than half the set time, nothing is taken out, and an alarm there can come from a flickering signal. Between the two, it depends on where the readings fall: some dropouts go, some stay, and at one site it can be all or none. Where a value counts as read until the next notification, the span runs from the notification that left the accepted mode to the one that returned to it. With exact change times a dropout of at most the set time then always goes. After a lost change the span still runs from the last moment at which the accepted mode counts as read. Where the notification that left the accepted mode was lost, that is the last confirmed reading that showed it. Where only the notification of the return was lost, that is the notification that left the accepted mode. A plain debounce is not this cleaning rule: it can take out a real state. A live host gives the rule each cleaned reading in a frame that carries the time of that reading, not the time when it is delivered. The frame for a time always goes out the set time plus the delivery delay after that time, for every reading and not only for the doubtful ones, so the rule runs behind the clock by a constant time. A frame made only for a sample instant follows the same delayed time line and carries the cleaned mode at that instant. The whole rule runs on that time line, with its other inputs, its waits and every host gate: a gate that closes at 10:00 applies to the frame that carries 10:00, not to the one that is delivered then. What the host learns after a frame has gone out does not change that frame. It does count for the frames that go out after it. A lost change that the host learns of late still makes a gap in the test for gaps between readings, and can turn a later quiet result into NO_EVAL. The frames of a live run are then those of a replay of the readings that the host used, if the replay follows the clock condition too and leaves out what the host did not know yet when a frame went out. An alarm comes the set time plus the delivery delay later on the clock. The test for gaps between readings uses the raw readings, not the cleaned mode. The site enters the set time. The starting value of 30 s is ours and not from a source. The set time must be shorter than the shortest time that this unit stays in one state, and it may be raised only where the control of the unit enforces that shortest time. The host counts the dropouts that it took out, one for each span and not one for each reading, and shows the number. What the host cleans away is not something that the readings have to show. Slow readings can miss changes and cannot invent them. So an alarm stays valid while yWindowValid is true, also after a pause in the readings, because a change that is counted late leaves the window before the alarm delay is over. That holds only while the delay is at least as long as the window, both 3600 s as shipped. A shorter delay brings a limit. A quiet result is NO_EVAL until the site has entered this time, and it counts only when no two readings were further apart than this time during the last 7500 s (Host requirements). The operating_state encoding must be stable for the life of the deployment — re-mapping the enum mid-stream registers as a transition on every point that moved. Operator activity is not a fault: periods of commissioning, manual mode forcing, or scheduled occupancy testing must be excluded host-side, since every deliberate mode change counts the same as an oscillation. When any gate is unmet the verdict is NO_EVAL, not healthy."
points:
  - Operating_Mode_Status
outputs:
  - name: yFault
    description: True while the number of operating-state changes in the trailing hour, counted at 300 s sample instants, has stayed above os_max for one hour; read it only while yWindowValid is true
  - name: yWindowValid
    description: Evaluability output; true once the first hour's window has filled and no 300 s sample instant has been skipped for the window plus the alarm delay. False means NO_EVAL and yFault is uninterpretable
params:
  os_max:
    default: 7
    unit: "1/h"
    description: Changes per hour above which the sequence counts as unstable rather than load-following; the count is an integer and the comparison strict, so 7 alarms on eight changes in an hour
    cxf: cntHigh.t
energy_impact:
  affected_subsystem: AHU sequencing / actuator wear
  savings_range: 1-3% of AHU energy from valve and damper wear plus the losses of transitions that undo each other
  climate_sensitivity: neutral
  runtime_estimation: "none in-rule — QUALITATIVE_ONLY; size the opportunity per Energy Impact Reference §4.4 from unstable hours × AHU coil and fan power, as for AHU-0022"
emissions:
  scope: "1+2"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:8f3f1559531bbf45211ac02f2f77b5bb32aadebd0b96efa81f1b94407c699bde"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:b8e875eac80c4d847fa2090d9c28e176"
  mutants: { caught: 4, total: 4 }
---

## Description

The sequence cannot decide what it is doing. An AHU walking between heating,
cooling, economizer, and off more than a few times an hour is not following
load — load does not move that fast — it is chasing a changeover threshold with
nothing to hold it on one side. Valves and dampers stroke, control loops
restart from a new setpoint and overshoot, and air conditioned one way is
conditioned the other way minutes later. The cause is nearly always a missing
or undersized deadband, in the changeover logic or in the zone demand
aggregation feeding it; a close second is upstream sensor noise crossing a
threshold every few minutes with the sequencing logic working as written. A
member fault of CLU-01 (Simultaneous Heating & Cooling).

## Detection Logic

```
count        = changes of operating_state in ((k − 12)·300 s, k·300 s],
               held from the sample instant k·300 s to the next
high         = count > os_max, while no 300 s sample instant has been skipped for an hour
yFault       = high, sustained continuously for 3600 s
yWindowValid = an hour since start, and no sample instant skipped for 7200 s
                                                    (false ⇒ host reports NO_EVAL)
```

Block graph (`graph.cxf.jsonld`):

![AHU-0004 block graph](diagram.svg)

Only whether the state moved is consumed; `chg.up` and `chg.down` are declared
and left unconnected, since the destination state says nothing about
oscillation. `changeCount`, an `Integers.OnCounter` whose reset is a constant
false, counts every change since start. `changeNow` samples that count at each
300 s instant and the twelve `UnitDelay` stages hold it one to twelve instants
back, so `changeInWindow`, the count now less the count twelve instants ago, is
the number of changes in the trailing hour as of the latest sample instant. It
is a difference of two whole counts, exact, and `cntHigh` compares it as an
Integer and strictly: exactly seven changes in an hour reads clear and eight
alarms. `persist` then requires the count to stay above `os_max` for a full
hour, and any interruption restarts the timer. A unit changing state on every
300 s frame from start alarms at 6000 s: eight changes by 2400 s, then the
hour.

The second chain is the guard. `guardIndex` turns the host's clock into the
index of the current 300 s sample period, and `guardStep` is how far that
index moved between two samples: 1 when every sample instant got its frame. A
frame interval that holds two sample instants shifts the register once for
both, so the oldest stage is older than an hour and the window over-counts
until the gap has left it. The guard reads that step of 2 or more as a skip.
`guardNoSkip` keeps the count's high off `persist` for an hour after a skip,
and `yWindowValid` stays false for the window, one sample period and the alarm
delay, 7500 s, so a persistence timer that the skip restarted cannot report
clear while the true verdict is an alarm.

The sample period (300 s), the twelve stages, the window (3600 s) and the
alarm delay (3600 s) are literals in the graph, not card parameters. A sample
period on its own would silently give a window of twelve times the new period,
and the guard's held delay, `guardNoSkipHeld`, is the window plus the alarm
delay, 7200 s: an alarm delay retuned on its own would leave `yWindowValid`
true for the difference while a restarted timer reads clear. A site that needs
another sample period, window or alarm delay asks for a variant of this rule.
[Engine #1228](https://github.com/jscott3201/open-control-engine/issues/1228)
asks for the derived parameter that would let one card parameter set both
delays.

## Possible Diagnoses

1. Deadband between modes too narrow — the sequence flips back as soon as it
   has finished acting, because the condition that ended the last mode is the
   condition that starts the next one
2. Fluctuating zone demands near a changeover threshold — the aggregated demand
   signal sits on the boundary and the unit follows every wobble in it
3. Sensor noise causing mode oscillation — one intermittent or poorly located
   sensor crosses the threshold repeatedly and the sequencing logic faithfully
   obeys

## Energy Impact

COMFORT_ENERGY, QUALITATIVE_ONLY. The rule sees a state index and nothing else, so
it cannot say what any transition cost. The reference puts the loss at 1–3% of AHU
energy, split between actuator wear and the transitions themselves, where a coil is
charged and then abandoned before the air stream has settled. No controlled study
isolates cycling losses from the deadband change that fixes them, and no PNNL
measure covers sequencing stability. Confidence is LOW because the alarm is a hint:
the rule counts state changes and reads nothing that shows why, so confirm the cause
on site. Climate-neutral. Size the opportunity per Energy Impact Reference §4.4
(unstable hours × AHU coil and fan power); this rule contributes the hours.

## Emissions Impact

Scope 1 + 2, QUALITATIVE_EMISSIONS; on the order of 5–15 kg CO₂e/yr from cycling
losses. Both scopes appear because the transitions being counted cross between them
— gas at the boiler and electricity at the chiller for the same hour of indecision.
The magnitude is small enough that the number is an order of magnitude, not an
estimate. Avoided-emissions basis: N/A.

## Deviations

- **The reference card names no points; `operating_state` is our choice.** Its
  chapter 9 card has no Required Points table, only the logic and tunables.
  Only transitions are consumed and no value is ever interpreted, so any stable
  enumeration binds; the dictionary recommends the G36 §5.16.14 OS#1–OS#5 index
  and requires only that the encoding not change under the rule's feet.
- **A trailing-hour count read at 300 s sample instants, because the block set
  has no windowed counter.** `Integers.OnCounter` counts from start, and the
  register differences it against its own samples, so no host reset turns the
  count into a tumbling one. A change enters the count at the first sample
  instant at or after it and leaves twelve instants later. On a host that
  frames faster than 300 s, an onset or a clear is therefore reported up to
  one sample period, less one frame, late.
- **The counting window is half-open.** A change exactly an hour old has just
  left it, and a burst spanning exactly the window is always split: eight
  changes that span exactly an hour never share a window
  (`eight_changes_spanning_exactly_window`), and eight that span one sample
  less do, and alarm (`eight_changes_spanning_window_less_one_sample`). The
  reference is silent; it matters only on the threshold, and it errs toward
  silence.
- **The clock condition** is in the preconditions. A slower host or a dropped
  frame skips a sample instant, and the count over-counts until the gap has
  left the register, so a skip can raise a false alarm. A clear verdict is no
  proof either, because the gap can hide changes (Host requirements). The guard
  reads the skip, withholds the alarm and reports NO_EVAL for 7500 s. The
  witnesses under `evidence/AHU-0004/witnesses/` run the rule at 60 s, 306 s
  and 600 s frames, and replay dropped frames, a gap, a restart, jitter and
  float noise.
- **The first hour is a lower bound, not an extrapolation.** Every stage
  starts at zero, so until an hour has passed the window counts the changes
  since start. It never extrapolates a rate: two changes in the first ten
  minutes read as two (`warmup_rate_never_asserts`). A count above `os_max` in
  the first hour is eight real changes, so the persistence timer may start on
  it, and `sustained_thrash` alarms at 6000 s. The rule's earlier
  moving-average counter read an extrapolated first-hour rate and alarmed in
  that scenario at 3900 s, 35 min earlier, on a count its preconditions then
  told the host to discard.
- **Frame 0 is not counted.** `OnCounter` does not count a trigger that is
  already true at initialisation, the execution profile's frame-0 rule, so the
  state a unit loads in never reaches the count, whatever `chg`'s start value
  (`startup_pulse_is_inert`). `chg` keeps the class default start value, and
  the card parameter `initial_state`, which named it, is retired.
- **The alarm delay equals the window, and both are fixed.** Both come from
  the reference (60 min AlarmDelay, per-hour count), and the interaction is
  worth stating: the count must hold above `os_max` for a full hour after first
  crossing it, so a burst that ends inside that hour never reports. The
  reference lists AlarmDelay as a tunable; here it is a literal, for the reason
  under Detection Logic, and a site that retuned it asks for a variant.
- **`related` adds AHU-0022.** The reference lists AHU-0016 only;
  AHU-0022 (SAT hunting) already names this fault from its side, so the link
  is made reciprocal.
- Severity 3 (warning) and method `rule`, per the reference's chapter 9 card;
  its §5.8.1 index carries no severity column. Operating states OS 1–5 are
  declared, not gated — the reference marks the fault applicable in every state.
- `persist.delayOnInit = true` and `guardFull.delayOnInit = true` (the CDL
  default is `false`), the library's standing choice. `persist`'s input is
  false at initialisation, since the count starts at zero, so there the choice
  changes no output. `guardFull` depends on it for its meaning: at `false` its
  constant-true input would pass on frame 0 and the window would read full when
  it was empty. `guardNoSkip` and `guardNoSkipHeld` keep the class default
  `false`, the exception SCHEMA.md states for the guard's no-skip delays: their
  input is the absence of a skip, which a start at t = 0 has from its first
  frame and a start at any other time reads as a skip. At `true` they would
  hold the count back for the first hour and keep `yWindowValid` false for the
  first two hours.

## Notes

The fix is a deadband, and it is remote and free. Step 2 "Remote fix (BAS
changes, no site visit)", item 2 "Check the ordinary control sequence", of the
[simultaneous-hc](../../../playbooks/simultaneous-hc.md) playbook gives the
numbers for the heating/cooling case — G36 §5.16's 2.8 °C (5 °F) minimum — and
the same reasoning applies to whatever pair of states this unit oscillates
between: the condition that leaves a mode must not be the condition that
re-enters it. Confirm first that the demand signal is not itself the problem
(diagnosis 3). This rule and AHU-0022 are the same pathology at two altitudes,
and both tripping together is the strongest evidence for that diagnosis.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay only).

**Readings close enough to see every change.** The site enters the shortest time that this unit
stays in one state. Take it from the shortest time in a mode that the sequence allows, if it has
one. Or measure it, over days on which the unit changes its mode often, with readings 10 s apart or
closer, and take off one of those intervals for the error of the measurement. What counts is the
longest time between two readings of `operating_state` that the rule really used, one after the
other. It must be no longer than this time. It is not the interval that is set: a poll that is late
or lost makes it longer. A state that ends sooner than the time that the site entered can still be
missed. So read as often as the site can: with readings 60 s apart only a state of less than a
minute is lost.

**A frame on every sample instant, and one for each reading** (the clock condition). The sample
instants are the whole multiples of 300 s of the time that the frames carry. On each of them the
host makes a frame with the last reading of every input of this rule at or before it. A host whose
frame times count from a zero that is not a whole number of 300 s away has other sample instants and
can reach another verdict. The host also makes a frame for each reading of any input of this rule,
with the time of that reading and the last reading of every other input. Where a reading falls on a
sample instant, that is one frame. It makes no other frame: one that only repeats the last reading
can end a delay between two readings and change the verdict. A host that needs frames closer
together reads the value again, and that is a reading. A host that makes one set of frames for all
its rules gives this rule only those that belong to it: a frame for a sample instant of another
rule, or for a reading that this rule does not take, only repeats the last reading here. The rule
counts at the sample instants. A host without a frame there gives it a later reading instead, and so
counts a change between the instant and that reading one sample too early. In replay with the same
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
afterwards, so that no change is lost between the two. That read is the first reading. It is the
accepted mode with no wait, like the first polled value. Until the read has an answer there is no
reading, and the verdict is NO_EVAL. A notification with an earlier time than the first answered
read is not used. One with the same or a later time counts after that read, also when it arrives
before the answer.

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
dropout or a whole state. The host then does not see it, and the count of dropouts does not hold it.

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
time can be out already, and it stays. Where the notification of a change is lost and another one
with the same value comes within the delivery delay after the answer, a real state can go as a
dropout, and an alarm can be missed. Keep the delivery delay as short as the site allows. An answer
can overtake two changes of the mode: it shows 5, and the notifications of 4 and 5 come after it, so
the order is 5, 4, 5. With a set time of 0 a sound unit can then alarm. With a longer set time the 4
can go as a dropout, so the count of changes can be low. Where more changes follow within the set
time, it can also be high, and a sound unit can then alarm.

**When the host renews the subscription.** After an answer that differs from the held value, the
host does not renew the subscription until the delivery delay after the arrival of that answer is
over. The device answers a renewal with a notification of its value, and one that comes before that
can explain an answer for which the notification of the change was lost. Each answer that differs
starts the wait again, so a renewal can go out later than one delivery delay after it was planned.
The notification that answers a periodic renewal and the answer to a read can arrive in the wrong
order, and a sound unit can then be counted high, also when the host waits and nothing is lost. The
host renews no more often than the subscription needs.

**Times of device clocks.** Where the site has confirmed that answers and notifications both carry
the time of a device clock, that a notification of a change carries the time at which the value
changed, and by how much these clocks can differ at most, a notification whose time is later than
that of the answer by more than this difference explains nothing. The host's own stamp is never such
a time. The time of an answer has to be the time at which the device read the value. If it can be
earlier, or if a time is cut or rounded, that is added to the difference. The confirmation has to
hold for every notification that can report a change, also for one that the device sends for a
renewal, where no other one reports the change. Without it such a notification can explain the
answer. A change can then stay hidden where a third mode comes between: the notification of the
change to 5 is lost, the answer shows 5, and the notifications of 4, of 5 and of 3 follow. Where the
clock of the notifications runs behind that of the answers, or the time of a notification is cut or
rounded down, also by rounding to the nearest step, the readings can come into a wrong order, and a
sound unit can alarm, whatever difference the site confirms. An answer whose time is later than the
moment at which the device read the value, also by rounding up, can make a sound unit alarm and can
hide a real change. Where only the times of answers are cut to steps, a dropout can seem longer, and
a real change shorter, by up to one step. A sound unit can then alarm, and a real change can stay
hidden. No difference covers either.

**What can stay hidden.** A change whose notification is lost can stay hidden also where the host
renewed the subscription shortly before the answer, where the device repeats the value by itself and
the host stamps the notifications, even if the host never renews, and where only the notification of
a periodic renewal shows the change. With nothing lost, and with stamps on receipt, a real state is
surely counted only if it is longer than the set time plus the delivery delay.

**The site enters the longest delivery delay,** from the time of a reading to its arrival at the
host. It is 0 where the host stamps the readings when they arrive, but not on a device that sends
the host the value on a change and gives the answer of a read no time. There it must cover the round
trip of a read, because with a delay of 0 every re-read is late. For every value that is sent on a
change, it must also cover how much later than the time of an answer the notification of the same
change can arrive, whether the answer has a time of its own or the host's stamp. A reading that
arrives longer than this delay after its own time is not used, because the frame that needs it can
be gone. It counts as missing in the test for gaps between readings. The host counts such readings
and shows the number.

**Cleaning comes first.** The host takes out a mode that drops back for a moment before the rule
reads `operating_state` (preconditions). What it takes out is not something that the readings have
to show, and it does not count for this time. A real state that is taken out by mistake is lost like
one that was never read.

The host follows one cleaning rule, because a mode that really flips back and forth is the fault
that this card looks for. A plain debounce is not this cleaning rule: it can take out a real state.
In replay one of 30 s, counted from the first reading of the other mode, took out real states of
45 s with readings 29 s apart and hid the fault in all 40 runs. The cleaning rule below hid it in
none.

- **What goes.** The host keeps an accepted mode. When a reading differs, it waits up to the set
  time from the last reading that showed the accepted mode. If that mode returns in this span,
  everything between goes, whatever modes it held. The span runs to the first reading that shows the
  accepted mode again and is at most the set time, so a return after exactly the set time is in
  time. The times are those of the readings, not of the frames.
- **What stays.** If the mode does not return in time, the first differing reading stands, its mode
  becomes the accepted one, and the cleaning rule goes on from that reading. In the sequence 3, 4,
  5, 4, 4 the step to 4 stays, and the short 5 can still go. A state that lasts longer than the set
  time always stays, apart from the limits above. In replay with a set time of 30 s, no state of 31,
  35, 45 or 60 s was taken out, with readings from 5 s to 60 s apart.
- **When a dropout is sure to go.** With polled readings its length plus twice the longest gap
  between readings must be at most the set time. With a set time of 30 s, a dropout of 10 s needs
  readings never more than 10 s apart, and one of 20 s needs readings never more than 5 s apart.
  Longer dropouts need closer readings. Two dropouts close together, with no reading of the accepted
  mode between them, count as one longer span.
- **When nothing goes.** Where every gap between polled readings is longer than half the set time,
  15 s with a set time of 30 s, nothing is taken out, however short the dropout is. An alarm there
  can come from a flickering signal. Between the two, it depends on where the readings fall: some
  dropouts go, some stay, and at one site it can be all or none. One long gap does not switch the
  cleaning off: with readings at 0, 13 and 30 s the longest gap is 17 s, and a dropout that only the
  second one shows still goes.
- **With notifications.** Where a value counts as read until the next notification (above), the span
  runs from the notification that left the accepted mode to the one that returned to it. With exact
  change times a dropout of at most the set time always goes, and a longer state never does. After a
  lost change the span still runs from the last moment at which the accepted mode counts as read.
  Where the notification that left the accepted mode was lost, that is the last confirmed reading
  that showed it. Where only the notification of the return was lost, that is the notification that
  left the accepted mode.
- **In replay** with four changes an hour, a dropout of 10 s after every second one and a set time
  of 30 s, this fault rule never alarmed with readings exactly 5, 10 and 14 s apart. With 15 s, give
  or take 1 s, it alarmed in 9 of 40 runs. With 16, 20, 29, 30, 31 and 60 s nothing was taken out,
  and it alarmed in 10, 20, 38, 13, 37 and 7 of 40. Dropouts of 20 s with readings 15 s apart still
  alarmed in 13 of 40.
- **The site enters the set time.** The starting value is 30 s. It is ours and not from a source.
  The set time must be shorter than the shortest time that this unit stays in one state. A site with
  slower readings may raise it up to less than that, but only where the control of the unit enforces
  that shortest time. In replay 90 s hid a unit with states of 60 s. A site that reads every 60 s
  needs more than 120 s to be sure, so for most units the honest answer there is no cleaning, and an
  alarm can be flicker.
- **The host counts the dropouts that it took out,** one for each span and not one for each reading,
  and shows the number. Many dropouts are worth a look at the signal itself. A low number does not
  rule flicker out where the readings are too far apart.

**A live host runs behind by the set time plus the delivery delay.** It gives the rule each cleaned
reading in a frame that carries the time of that reading, not the time when it is delivered. The
frame for a time always goes out the set time plus the delivery delay after that time, for every
reading and not only for the doubtful ones. By then every reading that decides it has arrived or is
not used. The frames made only for a sample instant follow that same delayed time line and carry the
cleaned mode at that instant. What the host learns after a frame has gone out, such as a late
notification, does not change that frame. It does count for the frames that go out after it. A lost
change that the host learns of late still makes a gap in the test for gaps between readings, and can
turn a later quiet result into NO_EVAL. The frames of a live run are then those of a replay of the
readings that the host used, if the replay follows the clock condition too and leaves out what the
host did not know yet when a frame went out. So both count the same, and an alarm comes the set time
plus the delivery delay later on the clock. With the time of delivery in the frames, every change
moves against the 300 s steps of the count, and the verdict can differ. In replay a mode that
changed 8 times an hour alarmed after 2 hours, and with times 30 s later it did not alarm in 24
hours. The test for gaps between readings uses the raw readings, not the cleaned mode.

**The whole rule runs on that delayed time line,** with its other inputs, its waits and every host
gate. A gate that closes at 10:00 applies to the frame that carries 10:00, not to the one that is
delivered then.

**The limit for a quiet result** is the shortest time that this unit stays in one state. No two
readings may lie further apart than that, because a state between them can be missed.

**The limit for the cleaning** comes from the set time. With polled readings a dropout is sure to go
only when its length plus twice the longest gap between readings is at most the set time, and
nothing goes where every gap is longer than half of it, 15 s with a set time of 30 s. Readings that
are close enough for a quiet result can be too far apart for the cleaning, and an alarm can then be
flicker.

Slow readings can miss changes and cannot invent them:

- **An alarm stays valid** while `yWindowValid` is true, also after a pause in the readings. A
  change during the pause is counted when the pause ends, which is late, but it leaves the window
  before the alarm delay is over: the delay that is shipped, 3600 s, is as long as the window. In
  replay no pause of up to 6 hours brought a false alarm.
- **The changes of an alarm are real, apart from dropouts that were not taken out (above),** but the
  hour can be up to one reading longer, so a unit right at its limit can alarm one change early.
  With readings up to 60 s apart the hour is up to 3,660 s, otherwise one hour plus the longest time
  between two readings that the rule used.
- **A variant with another alarm delay** puts that delay into the sum below. A delay shorter than
  the window of 3600 s also brings a limit for the alarm: after two readings further apart than that
  delay, the verdict is NO_EVAL, an alarm included, for the same sum. A delay that is not a whole
  number of 300 s steps counts as the next lower one here. In replay with a delay of 1800 s a sound
  unit alarmed after a pause of 1850 s, and not after 1800 s or less.
- **A quiet result is NO_EVAL** while the readings are further apart than this time, and while the
  site has not entered this time.
- **A quiet result stays NO_EVAL after the last gap that was too long,** until the lost changes can
  no longer hide an alarm. That is the window, the alarm delay and one sample step, counted from the
  frame that ends the gap, as after a skipped sample: 3600 + 3600 + 300 = 7500 s as shipped. So one
  lost reading can cost 125 minutes of quiet results.

The graph counts at 300 s sample instants with faster frames too, so they need no other setting.
Replayed over 12 h with 12 different offsets between the changes and the frames, with a fresh
reading in each frame, on assumed units:

| Unit | Frames of 300 s | 180 s | 60 s |
|---|---|---|---|
| 9 changes an hour, states of 180 s and 620 s in turn | quiet in all 12 | alarm | alarm |
| 9 changes an hour, states of 240 s and 560 s in turn | quiet in 6 of 12 | alarm | alarm |

**Verdict.** FAULT only while the operating states and the preconditions of this card hold,
`yWindowValid` is true and the readings allow an alarm, as above. Healthy only if the readings were
also close enough for long enough, as above. Otherwise NO_EVAL, never healthy.

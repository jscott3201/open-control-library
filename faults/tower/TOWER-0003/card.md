---
schema: ocl/card/v1
kind: fault
derived_from: null
id: TOWER-0003
name: Tower fan short-cycling
equipment: tower
status: verified
phase: 2
method: rule
severity: 3
category: PROTECTIVE
confidence: MEDIUM
estimation_method: QUALITATIVE_ONLY
source:
  - "DOE/PNNL O&M Best Practices Guide Release 3.0 §9.5.6 and PNNL-13890 §7.5.6 — the tower fan motor must start and stop no more frequently than four to five times per hour to prevent motor overheating. Identical wording in both editions"
  - "Library extension: the HVAC FDD Reference v1.0 has no cooling-tower chapter — the TOWER family is library-authored"
  - "cxf-library simulation study, tools/simharness/README.md 'Tower groundwork' — the 4-climate healthy envelope that grounds this family's approach and range bands. It has no bearing on this card's threshold, which is literature-backed"
  - "Sibling precedent: RTU-0001 (sampled start counter, clock condition, start-up NO_EVAL contract)"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [TOWER-0001, TOWER-0002, TOWER-0007, TOWER-0008]
playbooks: [cooling-tower-performance]
operating_states: "all states in which the tower is enabled. A tower locked out for the season produces no starts and reads clear, which is the right answer rather than a gap"
preconditions: "The host must make a frame on every 60 s sample instant, with the last reading of every input of this rule at or before that instant, and one frame for each reading of any input of this rule, with the time of that reading and the last reading of every other input. Where both fall together, that is one frame (the clock condition). It makes no other frame: one that only repeats the last reading can end a delay between two readings and change the verdict. A host that needs frames closer together reads the value again, and that is a reading. A host that makes one set of frames for all its rules gives this rule only those that belong to it: a frame for a sample instant of another rule, or for a reading that this rule does not take, only repeats the last reading here. The sample instants are the whole multiples of 60 s of the time that the frames carry. A host whose frame times count from a zero that is not a whole number of 60 s away has other sample instants and can reach another verdict. A frame made only for the instant is not a new reading, so it does not shorten a gap between readings. A common zero of time is needed only for hosts that are compared with each other or with a replay, and zeros that are a whole number of sample periods apart, for every rule compared, are enough, unless one of them puts the first frame at exactly 0: that start is judged earlier than any other. The host must report NO_EVAL while yWindowValid is false. Every off-to-on that a frame shows is a start, so a proof that drops out for a moment counts twice. The host cleans tower_fan_status before the rule reads it only where the site has entered a set time (below). A slower frame only samples fewer dropouts, and one that lands on a frame still counts. A frame interval that holds two sample instants skips one, and the count can then miss or merge starts, so yWindowValid stays false from the frame that reads the skip until the window and the alarm delay have passed from the next sample: at most 4560 s. It is false for the first hour after a start at t = 0, and for up to 4620 s after a start at any other time, one inside the first sample period included (4560 s after a start on a sample instant). A host that frames exactly every 60 s with timestamps that jitter across the sample instants skips on every other frame and reads NO_EVAL permanently. The readings must also be close enough together to see every start: no two readings of tower_fan_status that the rule really used, one after the other, further apart than the shortest time that this fan runs, or stays off between two runs, which the site enters. That is not the interval that is set: a poll that is late or lost makes it longer. yWindowValid does not show this: 7 starts an hour with 45 s off before each can stay quiet at frames of 60 s while it is true. A value that the device sends only when it changes (change of value) counts as read until the next notification, also for every limit on the gap between two readings. That holds only while the host confirms that the subscription works. For this it reads the value again at a regular interval, no longer than the limit on that gap which the verdict needs. A confirmed reading is a notification, or a re-read that shows the held value. If a re-read differs from the held value and no notification explains it (below), a change was lost at an unknown time, and the time since the last confirmed reading is a gap between two readings. A re-read without an answer confirms nothing. The subscription must report every change, with no minimum interval that swallows one. Otherwise each notification and each re-read is one reading, like a polled one. A state that is shorter than the device's own scan stays invisible in every case. At a start, where the value arrives only on a change, the host subscribes first and reads the value afterwards, so that no change is lost between the two. That read is the first reading. Until it has an answer there is no reading, and the verdict is NO_EVAL. A notification with an earlier time than the first answered read is not used. One with the same or a later time counts after that read, also when it arrives before the answer. Where the device gives the answer of a read no time, and a notification arrived after the host asked, the notification stands, because the answer can be the older value. If the host's stamp for that answer is not earlier than such notifications, the answer takes the time of the first of them that reports the same value, and comes before it. If none of them reports its value, it takes the time of the first of them all. It is then a sign of a lost change, unless it shows the value held before them or a later notification explains it (below). Where a notification with a time before the question arrives after it, such an answer goes before that notification too, unless a later one reports its value. Where it goes before that notification, the value of the notification stands until the next re-read, also where the answer is the newer one. After a re-read without an answer the held value counts as read only up to the last confirmed reading. The gap runs from there, and not from that re-read, to the next reading. The time of such a re-read is the time at which the host asked. A re-read whose answer arrives longer than the delivery delay (below) after the time that the answer carries is treated like one without an answer. Where the device also sends the value to the host on a change, the delay of an answer without a time of its own runs from the time at which the host asked, for the first read too. For a value that the host only polls, the host's stamp is the time of the reading. A re-read without an answer that has the same time as a notification acts on the value before the notification, whichever of the two arrived first. A notification that arrives longer than the delivery delay after its own time is not used. It is a lost change, so the time since the last confirmed reading is a gap. The value that the host held at the time of that notification is known to be old. It does not count as read after the last confirmed reading, until the host has read the value again, which it does at once. A notification that repeats the held value counts as one more reading. It can mean a lost change, and it is also what a device sends when a subscription is renewed. The host counts such notifications and shows the number. After an answer that differs from the held value, the host does not renew the subscription until the delivery delay after the arrival of that answer is over. Each answer that differs starts the wait again, so a renewal can go out later than one delivery delay after it was planned. The notification that answers a periodic renewal and the answer to a read can arrive in the wrong order, and a sound fan can then be counted high, also when the host waits and nothing is lost. The host renews no more often than the subscription needs. Of two readings with the same time, the one that arrived later stands. A read and a notification with the same time are the exception: the host takes the read first and then the notification, whichever of the two arrived first, because the notification reports a change. A read that shows what such a notification reports is no sign of a lost change: the notification explains the answer. A later notification that reports what the read shows explains the answer too. For an answer with a time of its own, the notification only has to be later than that time; for one without, it must have arrived after the host asked. In both cases it arrives no later than the delivery delay after the time of the answer (the host's stamp, where the answer has no time). A notification explains an answer only if no notification that reports the value held before the answer lies between the two, also one that arrived too late to be used. A newer re-read that shows the value held before the answer, and lies between the two, blocks the explanation too, unless a notification of that value that is used comes after the one that explains the answer, and no later than the delivery delay after that re-read (from the host's stamp, where it has no time). A re-read is newer if its own time is later than that of the answer, or if the host asked it after the answer arrived. Whether it blocks, the host knows when the delay after that re-read is over. An answer without a time lies where the host put it (above). Where a notification explains the answer, the old value counts as read up to where the answer lies, the answer is the reading that shows the change, and the notification is one more reading. Where none does, the answer is a sign of a lost change. A live host knows that only when the delivery delay after the answer is over, and does not call the answer a lost change before. The host counts the readings that it replaced in these ways. Two changes with one time stamp can hide a whole dropout or a whole state. The host then does not see it, and the count of dropouts does not hold it. Where the notification of a stop is lost and another one with the same value comes within the delivery delay after the answer, a real stop can go as a dropout, and an alarm can be missed. Keep the delivery delay as short as the site allows. Where the site has confirmed that answers and notifications both carry the time of a device clock, that a notification of a change carries the time at which the value changed, and by how much these clocks can differ at most, a notification whose time is later than that of the answer by more than this difference explains nothing. The host's own stamp is never such a time. The time of an answer has to be the time at which the device read the value. If it can be earlier, or if a time is cut or rounded, that is added to the difference. The confirmation has to hold for every notification that can report a change, also for one that the device sends for a renewal, where no other one reports the change. Without it such a notification can explain the answer. Where the clock of the notifications runs behind that of the answers, or the time of a notification is cut or rounded down, also by rounding to the nearest step, the readings can come into a wrong order, and a sound fan can alarm, whatever difference the site confirms. An answer whose time is later than the moment at which the device read the value, also by rounding up, can make a sound fan alarm and can hide a real change. Where only the times of answers are cut to steps, a dropout can seem longer, and a real change shorter, by up to one step. A sound fan can then alarm, and a real change can stay hidden. No difference covers either. A stop whose notification is lost can stay hidden also where the host renewed the subscription shortly before the answer, where the device repeats the value by itself and the host stamps the notifications, even if the host never renews, and where only the notification of a periodic renewal shows the stop. With nothing lost, and with stamps on receipt, a real stop is surely counted only if it is longer than the set time plus the delivery delay. The site enters the longest delivery delay, from the time of a reading to its arrival at the host. It is 0 where the host stamps the readings when they arrive, but not on a device that sends the host the value on a change and gives the answer of a read no time. There it must cover the round trip of a read, because with a delay of 0 every re-read is late. For every value that is sent on a change, it must also cover how much later than the time of an answer the notification of the same change can arrive, whether the answer has a time of its own or the host's stamp. A reading that arrives longer than this delay after its own time is not used. It counts as missing in the test for gaps between readings, and the host counts such readings and shows the number. The set time of the cleaning starts at 0: nothing is cleaned, and the frame for a time goes out the delivery delay after that time. An alarm can then come from a flickering contact, so first check the contact and the trip log. The cleaning is for a site that enters a set time. The host cleans the proof by one cleaning rule. It takes out only a drop: on, off, on. A short on (off, on, off) always stays, because a fan that trips right after its start has really started, and that is a fault that this rule looks for. The host keeps an accepted state, on or off. The first reading after a fresh start is taken as the accepted state, with no wait. While off is accepted, the first reading that shows on stands at once, and on becomes the accepted state. While on is accepted and a reading shows off, the host waits up to a set time from the last reading that showed on. If on returns within the set time, every off reading between goes and becomes on. If not, the first off reading stands, off becomes the accepted state, and the cleaning rule goes on from that reading. A wait that is still open when the readings stop ends in the same way: the first differing reading stands. The set time runs from the last reading that showed the accepted state to the first reading that shows it again, and a dropout is taken out only when that span is at most the set time: a return after exactly the set time is in time. The times are those of the readings, not of the frames. A state that lasts longer than the set time is never taken out, apart from the limits above. Two dropouts with no reading of the accepted state between them count as one span. With polled readings, removal is certain only when the length of the dropout plus twice the longest gap between readings is at most the set time. Where every gap between polled readings is longer than half the set time, nothing is taken out, and an alarm there can come from a flickering signal. Between the two, it depends on where the readings fall: some dropouts go, some stay, and at one site it can be all or none. Where a value counts as read until the next notification, the span runs from the notification that left the accepted state to the one that returned to it. With exact change times a dropout of at most the set time then always goes. After a lost change the span still runs from the last moment at which the accepted state counts as read. Where the notification that left the accepted state was lost, that is the last confirmed reading that showed it. Where only the notification of the return was lost, that is the notification that left the accepted state. A plain debounce is not this cleaning rule: it can take out a real state. A live host gives the rule each cleaned reading in a frame that carries the time of that reading, not the time when it is delivered. The frame for a time always goes out the set time plus the delivery delay after that time, for every reading and not only for the doubtful ones, so the rule runs behind the clock by a constant time. A frame made only for a sample instant follows the same delayed time line and carries the cleaned state at that instant. The whole rule runs on that time line, with its other inputs, its waits and every host gate: a gate that closes at 10:00 applies to the frame that carries 10:00, not to the one that is delivered then. What the host learns after a frame has gone out does not change that frame. It does count for the frames that go out after it. A lost change that the host learns of late still makes a gap in the test for gaps between readings, and can turn a later quiet result into NO_EVAL. The frames of a live run are then those of a replay of the readings that the host used, if the replay follows the clock condition too and leaves out what the host did not know yet when a frame went out. An alarm comes the set time plus the delivery delay later on the clock. The test for gaps between readings uses the raw readings, not the cleaned state. The set time starts at 0. The site may enter one only where it states that the fan cannot start again within that time after any stop, a trip included (drive, overload, vibration switch, return of power). The restart time that is enforced must be longer than the set time, not equal to it. A minimum off time in the normal control is not enough, because a trip does not keep it. Where that statement is wrong, a trip after which the fan starts again within the set time looks like a dropout. It is taken out, and this rule does not count it. The signs of it are the number of dropouts, and the notice (below) once the starts before the cleaning are above the limit. The host counts the dropouts that it took out, one for each span and not one for each reading, and shows the number. The host shows a notice while, in the hour that the rule counts (the 3600 s up to the latest 60 s sample instant), the readings that it used hold more than max_starts_per_hour off-to-on changes before the cleaning, and not after it: without the cleaning this count would be above the limit. The notice has no alarm delay and does not change the verdict. It shows wherever an alarm of the rule would count, also while a quiet result is NO_EVAL. It is hidden where an alarm would be NO_EVAL too: while yWindowValid is false, while a host gate is closed, and after a gap between readings that is too long for an alarm, for as long as the alarm is NO_EVAL. The changes before the cleaning are always the changes after it plus the dropouts taken out, each at the time at which on returned. So the host can also get the count before the cleaning by adding, for the same hour, the off-to-on changes after the cleaning and the dropouts taken out. What the host cleans away is not something that the readings have to show. Slow readings can miss starts and cannot invent them. So an alarm stays valid while yWindowValid is true and no two readings that the rule used lie further apart than the alarm delay that is set (900 s as shipped). From the moment the last reading is older than that, the verdict is NO_EVAL, an alarm included, because a start during the pause is counted late. That ends when the host starts the rule fresh, or when the window, the alarm delay and one sample step have passed since the pause ended, 4560 s as shipped. A quiet result is NO_EVAL until the site has entered the two times, and it counts only when no two readings were further apart than the shorter of the two times during the last 4560 s (Host requirements). tower_fan_status must be bound per fan motor: one instance per cell, and one per winding on a two-speed motor, because the low-to-high transition is itself a motor start and motor starts are what the source counts. An OR across cells hides every start that happens while another cell is already running and undercounts each of them. The point must be a run PROOF — a current switch or auxiliary contact — not the enable command: a command chattering against a locked-out motor counts starts that never happened, and a motor cycling on its own thermal overload while the command stays true counts none of them. A VFD-driven fan that modulates instead of cycling produces zero starts and reads clear — correctly; this rule counts starts, it does not detect speed hunting. When any gate is unmet the verdict is NO_EVAL, not healthy."
points:
  - Fan_On_Off_Status__Cooling_Tower_Fan
outputs:
  - name: yFault
    description: True while more than max_starts_per_hour tower fan starts in the trailing hour, counted at 60 s sample instants, have held for 900 s; read it only while yWindowValid is true
  - name: yWindowValid
    description: Evaluability output; true once the first hour's window has filled and no 60 s sample instant has been skipped for the window plus the alarm delay. False means NO_EVAL and yFault is uninterpretable
params:
  max_starts_per_hour:
    default: 5
    unit: "1/h"
    description: "Starts per hour above which cycling counts as short-cycling rather than load-following. 5 is the permissive end of the DOE/PNNL O&M guides' four-to-five-starts-per-hour motor-protection ceiling; the count is an integer and the comparison strict, so a tower starting six times an hour alarms and five reads clear. Retune to 4 for the strict reading of the source, and lower still for a large fan motor whose nameplate permits fewer starts."
    cxf: cntHigh.t
energy_impact:
  affected_subsystem: Tower fan motor, drive and gear reducer
  savings_range: "no published efficiency or cost figure exists for tower fan cycling — the source states only that exceeding four to five starts per hour overheats the motor. The loss is asset life rather than kWh; size it host-side from the cell's motor, drive and gear-reducer replacement cost plus the cell's time out of service"
  climate_sensitivity: cooling-dominant
  runtime_estimation: "none in-rule — QUALITATIVE_ONLY; the rule sees one boolean and cannot price a start. A short-cycling cell also spends every restart at low airflow with the pump still circulating, so a small heat-rejection penalty rides on top, but nothing in this rule's inputs measures it"
emissions:
  scope: "2"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:5709268221e4133ad7ae08205a1437223fde5664ea30072efea9ab797d3d0ddb"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:6f1f34ef68b08df46581560f2ffcc6f8"
  mutants: { caught: 5, total: 5 }
---

## Description

A tower fan motor is a large, high-inertia, across-the-line load turning a gear
reducer and a fan whose blades are still windmilling when the contactor closes
again. Each start pulls locked-rotor current through windings that have not
cooled, and the DOE/PNNL O&M guides put a hard number on how often that is
survivable: no more than four to five starts an hour. This is the only fault-side
number the cooling-tower literature supplies — the family's approach and range
bands are commissioning placeholders, and this one is not. Short-cycling is a
symptom, not a root cause; the rule reports that the fan is being asked to start
too often and the service call decides why. Most of the time the answer is a
control deadband and the fix is remote.

## Detection Logic

```
count        = starts of tower_fan_status in ((k − 60)·60 s, k·60 s],
               held from the sample instant k·60 s to the next
high         = count > max_starts_per_hour, unless a skip was read
               in the last 3660 s
yFault       = high, sustained continuously for 900 s
yWindowValid = an hour since start, and no skip read in the last 4560 s
                                                    (false ⇒ host reports NO_EVAL)
```

Block graph (`graph.cxf.jsonld`):

![TOWER-0003 block graph](diagram.svg)

`startCount`, an `Integers.OnCounter` whose reset is a constant false, counts
every OFF→ON transition of `tower_fan_status` since start — stops and run
durations are not counted. `startNow` samples that count at each 60 s instant
and the sixty `UnitDelay` stages hold it one to sixty instants back, so
`startInWindow`, the count now less the count sixty instants ago, is the number
of starts in the trailing hour as of the latest sample instant. It is a
difference of two whole counts, exact, and `cntHigh` compares it as an Integer
and strictly, so exactly five starts an hour reads clear and six alarm.
`persist` then requires the count to stay above the ceiling for 15 minutes,
which rides out the burst around a chiller stage change without leaving a motor
restarting all afternoon. `delayOnInit = true` holds that window across a
controller restart.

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

1. Condenser-water or basin temperature deadband set too narrow — the fan
   satisfies the setpoint in a minute and restarts as the water drifts back. The
   commonest cause, and the one remote fix worth trying before a truck roll
2. Cell staging with no minimum on/off timers, or several cells sharing one
   setpoint and hunting against each other
3. A single-speed fan on a tower whose load needs modulation — cycling is the
   only capacity control it has, and no setting fixes it
4. Cell oversized for the load: at low load one cell's minimum output already
   exceeds what the loop needs
5. Vibration switch or motor overload tripping and auto-resetting — the
   protection is doing the cycling and the underlying fault is mechanical
6. A VFD faulting and restarting on undervoltage or start overcurrent, which
   reads identically from the status point

A flickering contact of the proof can also raise the alarm, because nothing is
cleaned until the site enters a set time. So first check the contact and the
trip log.

Where the site has entered a set time and a trip of cause 5 or 6 still starts
the fan again within it, the trip looks like a dropout. It is taken out and this
rule does not count it. The signs of it are the number of dropouts, and the
notice once the starts before the cleaning are above the limit (Host
requirements).

A setpoint that the tower cannot reach is not a cause. The fan never satisfies
it, so it stays on.

## Energy Impact

PROTECTIVE, MEDIUM confidence, QUALITATIVE_ONLY. The rule sees one boolean and
cannot price a start, so no waste term is computable from its inputs and the cost
is asset life: a tower fan motor and gear reducer worn out early, plus the cell's
time out of service on a plant that may have no spare capacity in July. MEDIUM
confidence rather than HIGH because the threshold, while stated plainly in two
editions of the same DOE/PNNL guide, is a maintenance rule of thumb with no study
behind it and no dependence on motor size — a large tower fan is often rated for
fewer starts than four an hour, and a small one tolerates more.

## Emissions Impact

Scope 2, QUALITATIVE_EMISSIONS, MEDIUM confidence. AHU-0001's convention gives a
PROTECTIVE fault with no emitting stream scope "N/A"; this card does not qualify,
because a cycling fan spends every restart accelerating a high-inertia load while
delivering little airflow, and the condenser water it fails to cool costs the
chiller lift. Both terms are electricity the plant actually draws, neither is
computable from a run status, and the larger emissions term is indirect: a motor
and gear reducer replaced years early carry their embodied carbon.
Avoided-emissions basis: N/A.

## Deviations

- **The threshold ships at the permissive end of the source band.** The DOE/PNNL
  guides state four to five starts per hour; `max_starts_per_hour = 5` with a
  strict `>` alarms at six and clears at five, so nothing fires while the tower is
  anywhere inside the range the source calls acceptable. A site reading the
  requirement strictly sets 4; a site with a large fan motor should read its
  nameplate instead, since permissible starts fall with motor size and the source
  makes no such distinction.
- **This card's number is literature-backed, and the family's others are not.**
  TOWER-0001 and TOWER-0002 ship commissioning-set placeholder bands whose only
  quantitative grounding is this library's 4-climate simulation envelope
  (`tools/simharness/README.md`, "Tower groundwork"), with CTI/ASHRAE fault-side
  corroboration still pending. A starts-per-hour count is orthogonal to approach
  and range: it needs no fan-speed gate, no wet-bulb, and no thermal band, which is
  why it survives the gap that parks the other two at LOW confidence.
- **The rule needs frames at least every 60 s, and the reason is Nyquist.** A
  start is visible only if the fan is seen OFF on one frame and ON on a later
  one, so the most this rule can observe is `1800/dt` starts per hour; at a 300
  s tick that is exactly 6/h, the only count above the threshold the rule could
  represent. The counter samples every 60 s, where the ceiling is 30/h, and the
  clock condition asks for a frame at every sample instant. That is necessary
  and not sufficient: the readings must also be no further apart than the
  shortest run or stop (Host requirements).
- **The clock condition replaces `count_scale` and its tick band**
  (preconditions). A faster host keeps the 60 s resolution and needs no setting,
  so the silent failure of a `count_scale` left at 60 on a 120 s tick, which
  alarmed on three starts an hour, is gone, and `count_window` and `count_scale`
  are retired. The counter reads every frame, though, so a host that frames
  every few seconds also counts contact bounce as starts. Replayed with three
  starts an hour and a proof that drops out for 10 s after each: at 5 s frames
  it always alarms. At 30 s and 60 s frames it alarms when the dropout lands on
  a frame, as 120 s after each start, and not when it falls between two. So a
  site that may enter a set time can clean such a proof before the rule reads it
  (Host requirements). A slower host or a dropped frame skips a sample instant,
  and the count can over-count until the gap has left the register, so a skip
  can raise a false alarm. A clear verdict is no proof either, because the gap
  can hide starts (Host requirements). The guard reads the skip, withholds the
  alarm and reports NO_EVAL for 4560 s. A host that frames exactly every 60 s
  with timestamps that jitter across the sample instants reads a skip on every
  other frame and NO_EVAL for good: it fails safe, and
  `replay-jitter_across_grid` shows it. The witnesses under
  `evidence/TOWER-0003/witnesses/` run the rule at 30 s, 61 s and 300 s frames,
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
  fan already running when the rule loads is not a start
  (`startup_pulse_is_inert`). The card parameter `initial_running_status`,
  which named the old edge block's start value, is retired with that block.
- **The first hour is a lower bound, not an extrapolation.** Every stage starts
  at zero, so until an hour has passed the window counts the starts since start
  and never extrapolates a rate: two starts in the first three minutes read two
  (`warmup_two_starts_stay_clear`), and a single start one frame after the load
  reads one (`single_start_after_load_stays_clear`). The rule's earlier
  moving-average counter read the two starts as a 40/h pace, and because the
  900 s alarm delay expired long before its window filled, it raised `yFault`
  at 960 s on the strength of two starts; that scenario now stays clear. A
  count above the ceiling in the first hour is six real starts, so the
  persistence timer may start on it, while `yWindowValid` is false and the host
  reports NO_EVAL.
- **Strict `>` on a discrete count.** Exactly five starts an hour is clear and six
  alarms, the source's ceiling read literally, and the comparison is on an
  Integer, exact at the boundary.
- **The counting window is half-open.** A start exactly an hour old has just
  left it, so a fan starting every 12 minutes holds five starts in every
  trailing hour and reads clear (`five_starts_per_hour_stays_clear`). The source
  is silent; it matters only on the threshold and it errs toward silence.
- **How long a crossing survives is the window minus the span of the starts
  that caused it.** Six starts inside ten minutes hold `cntHigh` for nearly an hour
  and always alarm; six spread across fifty minutes hold it for 600 s and cannot alarm
  if the burst stops. In
  `six_starts_per_hour_trips` the starts continue every 600 s, so each new
  start replaces the one leaving the window and the count stays at six.
  In `spread_burst_clears_before_delay` the seventh start never comes. Six starts
  spanning 2640 s hold the count above the ceiling for exactly the alarm delay
  and alarm for one sample instant (`six_starts_alarm_for_one_tick`); the same
  starts one sample period wider never alarm
  (`six_starts_one_sample_wider_stay_clear`). What the rule reports is cycling
  sustained above the ceiling, not every excursion through it.
- **Severity 3, where RTU-0001's compressor sibling is severity 2.** Same
  detection shape, cheaper asset: a tower fan motor and gear reducer cost a
  fraction of a compressor, a multi-cell tower has redundancy a packaged rooftop
  does not, and no space goes uncooled while the repair is scheduled. No reference
  index exists for the TOWER family to carry a severity, so this is a library
  judgement recorded rather than inherited.
- **The 900 s alarm delay is adopted from RTU-0001, and fixed.** The source
  specifies a starts-per-hour ceiling and no persistence. Fifteen minutes is one
  to two more starts on a tower already cycling hard — enough to ride out the
  burst around a chiller stage change or a one-off drive trip. The card offered
  it as the parameter `alarm_delay`; here it is a literal, for the reason under
  Detection Logic, and a site that retunes it asks for a variant.
- `six_starts_alarm_for_one_tick` asserts the exact expiry ticks of `guardFull`
  at 3600 s and of `persist` at 7740 s.
- `persist.delayOnInit = true` and `guardFull.delayOnInit = true` (CDL default
  `false`), the library's standing choice: a fan already above the ceiling at
  controller start waits out the full 15 minutes instead of alarming on the
  first frame after a restart, and at `false` `guardFull`'s constant-true input
  would pass on frame 0 and the window would read full when it was empty.
  `guardNoSkip` and `guardNoSkipHeld` keep the class default `false`, the
  exception SCHEMA.md states for the guard's no-skip delays: their input is the
  absence of a skip, which a start at t = 0 has from its first frame and a start
  at any other time reads as a skip. At `true` they would hold the count back
  for the first hour and keep `yWindowValid` false for the first 4500 s.
- **`clusters: []`.** CLU-10 (Condenser-Side Degradation) was created at batch-18 closeout;
  this fault would not belong to one anyway: fan cycling is a control or mechanical
  defect on one cell, not a symptom of the plant-wide heat-rejection syndrome
  TOWER-0001 and TOWER-0002 describe. Any future tower cluster is the cluster
  owner's edit.
- **No published test vectors exist.** The source states a threshold, not cases, so
  every scenario in `vectors.json` is authored from the equation and replayed
  against the pinned engine rev.
- Operating states and preconditions are declared in frontmatter for host
  enforcement rather than encoded in the block graph, per the library's design
  stance.

## Notes

Bind `tower_fan_status` per cell and deploy one instance per fan, as the tower
point dictionary requires. An OR across a two-cell tower undercounts: a lag start
while the lead is already running never moves the signal, so a plant whose lead
cell runs continuously can cycle its lag cell all afternoon and read healthy.

Remediation follows the
[cooling-tower-performance](../../../playbooks/cooling-tower-performance.md)
playbook, Step 2E "Fan short-cycling": confirm the starts, the contact of the proof and
the trip log first, then the deadband, the staging and the minimum on/off times, then
the drive and the mechanical inspection. The starts, the deadband, the staging and the
times can be checked before the truck roll.

If TOWER-0001 alarms on the same fan at the same time, check the run proof first.
TOWER-0001 needs the fan above 95% for 30 min without a break, and a fan that
starts six times an hour at even intervals never gives that. Only a burst of
starts before a long run explains both.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay only).

**Readings close enough to see every start.** The site enters the shortest time that this fan runs
and the shortest time that it stays off between two runs. Take them from the minimum on and off
times of the fan and cell control. ASHRAE Guideline 36-2018 addendum x, §5.20.12.2, keeps a fan off
for at least 1 min and stops it after 5 min at minimum speed, so there readings up to 60 s apart are
close enough. What counts is the longest time between two readings of `tower_fan_status` that the
rule really used, one after the other. It must be no longer than the shorter of the two times. It is
not the interval that is set: a poll that is late or lost makes it longer. A run that ends sooner
than the time that the site entered can still be missed. A drive, a vibration switch or an overload
that trips and resets by itself (Possible Diagnoses) keeps no minimum time.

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
afterwards, so that no change is lost between the two. That read is the first reading. It is the
accepted state with no wait, like the first polled value. Until the read has an answer there is no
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
time can be out already, and it stays. Where the notification of a stop is lost and another one with
the same value comes within the delivery delay after the answer, a real stop can go as a dropout,
and an alarm can be missed. Keep the delivery delay as short as the site allows.

**When the host renews the subscription.** After an answer that differs from the held value, the
host does not renew the subscription until the delivery delay after the arrival of that answer is
over. The device answers a renewal with a notification of its value, and one that comes before that
can explain an answer for which the notification of the change was lost. Each answer that differs
starts the wait again, so a renewal can go out later than one delivery delay after it was planned.
The notification that answers a periodic renewal and the answer to a read can arrive in the wrong
order, and a sound fan can then be counted high, also when the host waits and nothing is lost. The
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
into a wrong order, and a sound fan can alarm, whatever difference the site confirms. An answer
whose time is later than the moment at which the device read the value, also by rounding up, can
make a sound fan alarm and can hide a real change. Where only the times of answers are cut to steps,
a dropout can seem longer, and a real change shorter, by up to one step. A sound fan can then alarm,
and a real change can stay hidden. No difference covers either.

**What can stay hidden.** A stop whose notification is lost can stay hidden also where the host
renewed the subscription shortly before the answer, where the device repeats the value by itself and
the host stamps the notifications, even if the host never renews, and where only the notification of
a periodic renewal shows the stop. With nothing lost, and with stamps on receipt, a real stop is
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

**Nothing is cleaned until the site enters a set time.** The set time starts at 0, and the frame for
a time goes out the delivery delay after that time. An alarm can then come from a flickering
contact. The first step is to check the contact and the trip log. A flickering contact and a trip
that restarts the fan both need a visit, so a false alarm is the better error here than a trip that
nobody sees. Where the site has entered a set time (below), the cleaning comes first: the host takes
out a proof that drops out for a moment before the rule reads `tower_fan_status` (preconditions).
What it takes out is not something that the readings have to show, and it does not count for the
shorter of the two times. A real state that is taken out by mistake is lost like one that was never
read.

The host follows one cleaning rule, and takes out only a drop: on, off, on. A short on (off, on,
off) always stays, because a fan that trips right after its start has really started, and that is a
fault that this rule looks for. In replay with 8 starts an hour, every second one ending after 10 s,
a cleaning that also took out the short on hid the fault in all 40 runs with readings 5 s apart. The
cleaning rule below hid it in none. A plain debounce is not this cleaning rule either: it can take
out a real state.

- **What goes.** The host keeps an accepted state, on or off. While on is accepted and a reading
  shows off, the host waits up to the set time from the last reading that showed on. If on returns
  in this span, every off reading between goes and becomes on. The span runs to the first reading
  that shows the accepted state again and is at most the set time, so a return after exactly the set
  time is in time. The times are those of the readings, not of the frames.
- **What stays.** If on does not return in time, the first off reading stands, off becomes the
  accepted state, and the cleaning rule goes on from that reading. While off is accepted, the first
  reading that shows on stands at once. A state that lasts longer than the set time always stays,
  apart from the limits above. In replay with a set time of 30 s, no off time of 31, 35, 45 or 60 s
  was taken out, with readings from 5 s to 60 s apart.
- **When a dropout is sure to go.** With polled readings its length plus twice the longest gap
  between readings must be at most the set time. With a set time of 30 s, a dropout of 10 s needs
  readings never more than 10 s apart, and one of 20 s needs readings never more than 5 s apart.
  Longer dropouts need closer readings. Two dropouts close together, with no reading of the accepted
  state between them, count as one longer span.
- **When nothing goes.** Where every gap between polled readings is longer than half the set time,
  15 s with a set time of 30 s, nothing is taken out, however short the dropout is. An alarm there
  can come from a flickering signal. Between the two, it depends on where the readings fall: some
  dropouts go, some stay, and at one site it can be all or none. One long gap does not switch the
  cleaning off: with readings at 0, 13 and 30 s the longest gap is 17 s, and a dropout that only the
  second one shows still goes.
- **With notifications.** Where a value counts as read until the next notification (above), the span
  runs from the notification that left the accepted state to the one that returned to it. With exact
  change times a dropout of at most the set time always goes, and a longer state never does. After a
  lost change the span still runs from the last moment at which the accepted state counts as read.
  Where the notification that left the accepted state was lost, that is the last confirmed reading
  that showed it. Where only the notification of the return was lost, that is the notification that
  left the accepted state.
- **In replay** with 4 starts an hour, a dropout of 10 s after every second one and a set time of
  30 s, this fault rule alarmed in all 40 runs with readings 5 s apart before the cleaning. After
  it, it never alarmed with readings exactly 5, 10 and 14 s apart. With 15 s, give or take 1 s, it
  alarmed in 21 of 40. With 16, 20, 29, 30, 31 and 60 s nothing was taken out, and it alarmed in 10,
  20, 33, 13, 31 and 7 of 40.
- **The set time starts at 0,** and the site may enter one only where it states that the fan cannot
  start again within that time after any stop, a trip included: drive, overload, vibration switch,
  return of power. The restart time that is enforced must be longer than the set time, not equal to
  it, because a return after exactly the set time is still taken out. A minimum off time in the
  normal control is not enough, because a trip does not keep it. Where that statement is wrong, a
  trip after which the fan starts again within the set time looks like a dropout. It is taken out,
  and this rule does not count it. The signs of it are the number of dropouts, and the notice
  (below) once the starts before the cleaning are above the limit. A site that reads every 60 s
  needs more than 120 s to be sure, so for most units the honest answer there is no cleaning, and an
  alarm can be flicker.
- **The host counts the dropouts that it took out,** one for each span and not one for each reading,
  and shows the number. Many dropouts are worth a look at the signal itself. A low number does not
  rule flicker out where the readings are too far apart.
- **The notice.** The host shows a notice while, in the hour that the rule counts (the 3600 s up to
  the latest 60 s sample instant), the readings that it used hold more than `max_starts_per_hour`
  off-to-on changes before the cleaning, and not after it: without the cleaning this count would be
  above the limit. The notice has no alarm delay and does not change the verdict. It shows wherever
  an alarm of the rule would count, also while a quiet result is NO_EVAL. It is hidden where an
  alarm would be NO_EVAL too: while `yWindowValid` is false, while a host gate is closed, and after
  a gap between readings that is too long for an alarm, for as long as the alarm is NO_EVAL. The
  changes before the cleaning are always the changes after it plus the dropouts taken out, each at
  the time at which on returned. So the host can also get the count before the cleaning by adding,
  for the same hour, the off-to-on changes after the cleaning and the dropouts taken out.

**A live host runs behind by the set time plus the delivery delay.** It gives the rule each cleaned
reading in a frame that carries the time of that reading, not the time when it is delivered. The
frame for a time always goes out the set time plus the delivery delay after that time, for every
reading and not only for the doubtful ones. By then every reading that decides it has arrived or is
not used. The frames made only for a sample instant follow that same delayed time line and carry the
cleaned state at that instant. What the host learns after a frame has gone out, such as a late
notification, does not change that frame. It does count for the frames that go out after it. A lost
change that the host learns of late still makes a gap in the test for gaps between readings, and can
turn a later quiet result into NO_EVAL. The frames of a live run are then those of a replay of the
readings that the host used, if the replay follows the clock condition too and leaves out what the
host did not know yet when a frame went out. So both count the same, and an alarm comes the set time
plus the delivery delay later on the clock. With the time of delivery in the frames, every change
moves against the 60 s steps of the count, and the verdict can differ. In replay 6 starts within
2650 s gave no alarm, and with times 30 s later they gave one. The test for gaps between readings
uses the raw readings, not the cleaned state.

**The whole rule runs on that delayed time line,** with its other inputs, its waits and every host
gate. A gate that closes at 10:00 applies to the frame that carries 10:00, not to the one that is
delivered then.

**The limit for the cleaning** comes from the set time. With polled readings a dropout is sure to go
only when its length plus twice the longest gap between readings is at most the set time, and
nothing goes where every gap is longer than half of it, 15 s with a set time of 30 s. Readings that
are close enough for a quiet result can be too far apart for the cleaning, and an alarm can then be
flicker.

Slow readings can miss starts and cannot invent them:

- **An alarm stays valid** while `yWindowValid` is true and no two readings that the rule used lie
  further apart than the alarm delay that is set, 900 s as shipped.
- **The starts of an alarm are real, apart from dropouts that were not taken out (above),** but the
  hour can be up to one reading longer, so a fan right at its limit can alarm one start early. With
  readings up to 60 s apart the hour is up to 3,660 s, otherwise one hour plus the longest time
  between two readings that the rule used.
- **After a longer pause the verdict is NO_EVAL, an alarm included.** A start during the pause is
  counted when the pause ends. It is real, but it is counted so late that 5 starts an hour can look
  like 6. This happens because the host goes on framing with the last reading, and `yWindowValid`
  stays true. In replay a sound fan alarmed after a pause of 960 s, and not after 900 s or less.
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
each frame, on assumed fans:

| Fan | Frames of 60 s | 40 s | 30 s |
|---|---|---|---|
| 7 starts an hour, 45 s on, 465 s off | quiet in 4 of 12 | alarm | alarm |
| 7 starts an hour, 465 s on, 45 s off | quiet in 8 of 12 | alarm | alarm |

**Verdict.** FAULT only while the operating states and the preconditions of this card hold,
`yWindowValid` is true and the readings allow an alarm, as above. Healthy only if the readings were
also close enough for long enough, as above. Otherwise NO_EVAL, never healthy.

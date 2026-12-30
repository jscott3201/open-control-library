---
schema: ocl/card/v1
kind: fault
derived_from: null
id: HW-0001
name: Boiler short-cycling
equipment: hw
status: verified
phase: 2
method: rule
severity: 2
category: PROTECTIVE
confidence: MEDIUM
estimation_method: QUALITATIVE_ONLY
source:
  - "HVAC FDD Reference v1.0 §14 (ch. 'Hot Water Plants', pdf pp. 124-125), HW-0001"
  - "Shohet et al. 2020"
  - "Meng et al. 2021"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [HW-0002, HW-0003, HW-0011, HW-0012, RTU-0001, AHU-0004]
playbooks: [hot-water-plant-faults]
operating_states: "heating season / HW plant enabled"
preconditions: "The host must make a frame on every 300 s sample instant, with the last reading of every input of this rule at or before that instant, and one frame for each reading of any input of this rule, with the time of that reading and the last reading of every other input. Where both fall together, that is one frame (the clock condition). It makes no other frame: one that only repeats the last reading can end a delay between two readings and change the verdict. A host that needs frames closer together reads the value again, and that is a reading. A host that makes one set of frames for all its rules gives this rule only those that belong to it: a frame for a sample instant of another rule, or for a reading that this rule does not take, only repeats the last reading here. The sample instants are the whole multiples of 300 s of the time that the frames carry. A host whose frame times count from a zero that is not a whole number of 300 s away has other sample instants and can reach another verdict. A frame made only for the instant is not a new reading, so it does not shorten a gap between readings. A common zero of time is needed only for hosts that are compared with each other or with a replay, and zeros that are a whole number of sample periods apart, for every rule compared, are enough, unless one of them puts the first frame at exactly 0: that start is judged earlier than any other. The host must report NO_EVAL while yWindowValid is false. A frame interval that holds two sample instants skips one, and the count can then miss or merge starts, so yWindowValid stays false from the frame that reads the skip until the window and the alarm delay have passed from the next sample: at most 4800 s. It is false for the first hour after a start at t = 0, and for up to 5100 s after a start at any other time, one inside the first sample period included (4800 s after a start on a sample instant). A host that frames exactly every 300 s with timestamps that jitter across the sample instants skips on every other frame and reads NO_EVAL permanently. The readings must also be close enough together to see every start: no two readings of boiler_status that the rule really used, one after the other, further apart than the shortest time that this burner stays on, or stays off between two firings, which the site enters. That is not the interval that is set: a poll that is late or lost makes it longer. yWindowValid does not show this: 12 starts an hour, 120 s on and 180 s off, stay unseen at frames of 300 s while it is true. A value that the device sends only when it changes (change of value) counts as read until the next notification, also for every limit on the gap between two readings. That holds only while the host confirms that the subscription works. For this it reads the value again at a regular interval, no longer than the limit on that gap which the verdict needs. A confirmed reading is a notification, or a re-read that shows the held value. If a re-read differs from the held value and no notification explains it (below), a change was lost at an unknown time, and the time since the last confirmed reading is a gap between two readings. A re-read without an answer confirms nothing. The subscription must report every change, with no minimum interval that swallows one. Otherwise each notification and each re-read is one reading, like a polled one. A state that is shorter than the device's own scan stays invisible in every case. At a start, where the value arrives only on a change, the host subscribes first and reads the value afterwards, so that no change is lost between the two. That read is the first reading. Until it has an answer there is no reading, and the verdict is NO_EVAL. A notification with an earlier time than the first answered read is not used. One with the same or a later time counts after that read, also when it arrives before the answer. Where the device gives the answer of a read no time, and a notification arrived after the host asked, the notification stands, because the answer can be the older value. If the host's stamp for that answer is not earlier than such notifications, the answer takes the time of the first of them that reports the same value, and comes before it. If none of them reports its value, it takes the time of the first of them all. It is then a sign of a lost change, unless it shows the value held before them or a later notification explains it (below). Where a notification with a time before the question arrives after it, such an answer goes before that notification too, unless a later one reports its value. Where it goes before that notification, the value of the notification stands until the next re-read, also where the answer is the newer one. After a re-read without an answer the held value counts as read only up to the last confirmed reading. The gap runs from there, and not from that re-read, to the next reading. The time of such a re-read is the time at which the host asked. A re-read whose answer arrives longer than the delivery delay (below) after the time that the answer carries is treated like one without an answer. Where the device also sends the value to the host on a change, the delay of an answer without a time of its own runs from the time at which the host asked, for the first read too. For a value that the host only polls, the host's stamp is the time of the reading. A re-read without an answer that has the same time as a notification acts on the value before the notification, whichever of the two arrived first. A notification that arrives longer than the delivery delay after its own time is not used. It is a lost change, so the time since the last confirmed reading is a gap. The value that the host held at the time of that notification is known to be old. It does not count as read after the last confirmed reading, until the host has read the value again, which it does at once. A notification that repeats the held value counts as one more reading. It can mean a lost change, and it is also what a device sends when a subscription is renewed. The host counts such notifications and shows the number. After an answer that differs from the held value, the host does not renew the subscription until the delivery delay after the arrival of that answer is over. Each answer that differs starts the wait again, so a renewal can go out later than one delivery delay after it was planned. The notification that answers a periodic renewal and the answer to a read can arrive in the wrong order, and a sound burner can then be counted high, also when the host waits and nothing is lost. The host renews no more often than the subscription needs. Of two readings with the same time, the one that arrived later stands. A read and a notification with the same time are the exception: the host takes the read first and then the notification, whichever of the two arrived first, because the notification reports a change. A read that shows what such a notification reports is no sign of a lost change: the notification explains the answer. A later notification that reports what the read shows explains the answer too. For an answer with a time of its own, the notification only has to be later than that time; for one without, it must have arrived after the host asked. In both cases it arrives no later than the delivery delay after the time of the answer (the host's stamp, where the answer has no time). A notification explains an answer only if no notification that reports the value held before the answer lies between the two, also one that arrived too late to be used. A newer re-read that shows the value held before the answer, and lies between the two, blocks the explanation too, unless a notification of that value that is used comes after the one that explains the answer, and no later than the delivery delay after that re-read (from the host's stamp, where it has no time). A re-read is newer if its own time is later than that of the answer, or if the host asked it after the answer arrived. Whether it blocks, the host knows when the delay after that re-read is over. An answer without a time lies where the host put it (above). Where a notification explains the answer, the old value counts as read up to where the answer lies, the answer is the reading that shows the change, and the notification is one more reading. Where none does, the answer is a sign of a lost change. A live host knows that only when the delivery delay after the answer is over, and does not call the answer a lost change before. The host counts the readings that it replaced in these ways. Two changes with one time stamp can hide a whole dropout or a whole state. The host then does not see it. Where the notification of a stop is lost and another one with the same value comes within the delivery delay after the answer, the host does not see that a change was lost, and an alarm can be missed. Keep the delivery delay as short as the site allows. Where the site has confirmed that answers and notifications both carry the time of a device clock, that a notification of a change carries the time at which the value changed, and by how much these clocks can differ at most, a notification whose time is later than that of the answer by more than this difference explains nothing. The host's own stamp is never such a time. The time of an answer has to be the time at which the device read the value. If it can be earlier, or if a time is cut or rounded, that is added to the difference. The confirmation has to hold for every notification that can report a change, also for one that the device sends for a renewal, where no other one reports the change. Without it such a notification can explain the answer. Where the clock of the notifications runs behind that of the answers, or the time of a notification is cut or rounded down, also by rounding to the nearest step, the readings can come into a wrong order, and a sound burner can alarm, whatever difference the site confirms. An answer whose time is later than the moment at which the device read the value, also by rounding up, can make a sound burner alarm and can hide a real change. No difference covers this. The loss of the notification of a stop can stay hidden also where the host renewed the subscription shortly before the answer, where the device repeats the value by itself and the host stamps the notifications, even if the host never renews, and where only the notification of a periodic renewal shows the stop. With nothing lost, and with stamps on receipt, a real stop is surely counted only if it is longer than the delivery delay. The site enters the longest delivery delay, from the time of a reading to its arrival at the host. It is 0 where the host stamps the readings when they arrive, but not on a device that sends the host the value on a change and gives the answer of a read no time. There it must cover the round trip of a read, because with a delay of 0 every re-read is late. For every value that is sent on a change, it must also cover how much later than the time of an answer the notification of the same change can arrive, whether the answer has a time of its own or the host's stamp. A reading that arrives longer than this delay after its own time is not used. It counts as missing in the test for gaps between readings, and the host counts such readings and shows the number. A live host gives the rule each reading in a frame that carries the time of that reading, not the time when it is delivered. The frame for a time always goes out the delivery delay after that time, for every reading, so the rule runs behind the clock by a constant time. A frame made only for a sample instant follows the same delayed time line. The whole rule runs on that time line, with its other inputs, its waits and every host gate: a gate that closes at 10:00 applies to the frame that carries 10:00, not to the one that is delivered then. What the host learns after a frame has gone out does not change that frame. It does count for the frames that go out after it. A lost change that the host learns of late still makes a gap in the test for gaps between readings, and can turn a later quiet result into NO_EVAL. The frames of a live run are then those of a replay of the readings that the host used, if the replay follows the clock condition too and leaves out what the host did not know yet when a frame went out. An alarm comes the delivery delay later on the clock. Slow readings can miss starts and cannot invent them. So an alarm stays valid while yWindowValid is true and no two readings that the rule used lie further apart than the alarm delay that is set (900 s as shipped). From the moment the last reading is older than that, the verdict is NO_EVAL, an alarm included, because a start during the pause is counted late. That ends when the host starts the rule fresh, or when the window, the alarm delay and one sample step have passed since the pause ended, 4800 s as shipped. A quiet result is NO_EVAL until the site has entered the two times, and it counts only when no two readings were further apart than the shorter of the two times during the last 4800 s (Host requirements). The plant must be enabled and in heating season: a boiler idle because nothing is calling for heat produces zero starts, and reporting that as healthy cycling is the opposite of information. boiler_status must be the burner's FIRING (flame) status, not the boiler's enable status — an enable that stays true across an entire morning hides every burner cycle inside it, which is the point dictionary's warning on this point. Bind it per boiler: on a multi-boiler plant the OR of the statuses never falls while any boiler is firing, so every lag-boiler start is invisible and each boiler's own cycling is undercounted. When any gate is unmet the verdict is NO_EVAL, not healthy."
points:
  - Run_Status
outputs:
  - name: yFault
    description: True while more than max_starts_per_hour boiler starts in the trailing hour, counted at 300 s sample instants, have held for 900 s; read it only while yWindowValid is true
  - name: yWindowValid
    description: Evaluability output; true once the first hour's window has filled and no 300 s sample instant has been skipped for the window plus the alarm delay. False means NO_EVAL and yFault is uninterpretable
params:
  max_starts_per_hour:
    default: 4
    unit: "1/h"
    description: Starts per hour above which the cycling counts as short-cycling rather than load-following. The reference's ceiling, equivalent to a 15-minute minimum interval between firings. The count is an integer and the comparison strict, so four starts in an hour read clear and five alarm
    cxf: cntHigh.t
energy_impact:
  affected_subsystem: Boiler mechanical life + efficiency
  savings_range: 3-5% efficiency loss while cycling, plus avoided boiler damage of $10K-$100K
  climate_sensitivity: heating-dominant
  runtime_estimation: "none in-rule — QUALITATIVE_ONLY; the rule sees one boolean and cannot price a start. Size the opportunity host-side from cycling hours × rated fuel input × the 3-5% penalty per Energy Impact Reference §4.4, and treat the avoided replacement as the larger term"
emissions:
  scope: "1"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:6fe725d612e3f958faed0d94ac4a40c69d59e20f263c589ab7a4d5302a7d7d85"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:5c411b666e2935f3af18ad79a5fa3303"
  mutants: { caught: 5, total: 5 }
---

## Description

Every boiler start pays twice: a pre-purge that pushes the previous cycle's heat
up the stack, a burner run through the part of its range where the fuel/air
ratio is worst, and a post-purge that does it again. The vessel takes a thermal
step with each one — fire side at flame temperature in seconds, water side
lagging — and the differential works the tube sheet, refractory and welds. The
reference puts the efficiency penalty at 3–5% and the avoided damage at
$10K–$100K, which is the argument for severity 2 on a fault whose energy number
is modest. None of the causes is visible from the water temperature, which is
why this shows up as a start count rather than a comfort complaint; the rule
reports that the burner starts more often than the plant should need, and the
service call decides why.

## Detection Logic

```
count        = starts of boiler_status in ((k − 12)·300 s, k·300 s],
               held from the sample instant k·300 s to the next
high         = count > max_starts_per_hour, unless a skip was read
               in the last 3900 s
yFault       = high, sustained continuously for 900 s
yWindowValid = an hour since start, and no skip read in the last 4800 s
                                                    (false ⇒ host reports NO_EVAL)
```

Block graph (`graph.cxf.jsonld`):

![HW-0001 block graph](diagram.svg)

`startCount`, an `Integers.OnCounter` whose reset is a constant false, counts
every OFF→ON transition of `boiler_status` since start — stops and run
durations are not counted. `startNow` samples that count at each 300 s instant
and the twelve `UnitDelay` stages hold it one to twelve instants back, so
`startInWindow`, the count now less the count twelve instants ago, is the
number of starts in the trailing hour as of the latest sample instant. It is a
difference of two whole counts, exact, and `cntHigh` compares it as an Integer
and strictly, so exactly four starts an hour reads clear and five alarm.
`persist` then requires the count to stay above the ceiling for 15 minutes.
The count is rolling, not tumbling: a crossing survives the window minus the
span of the starts that caused it, so the same five starts in one hour alarm or
not depending on how tightly they are packed, and the alarm outlives the
cycling by up to a full hour.

The second chain is the guard. `guardIndex` turns the host's clock into the
index of the current 300 s sample period, and `guardStep` is how far that index
moved between two samples: 1 when every sample instant got its frame. A frame
interval that holds two sample instants shifts the register once for both, so
the oldest stage is older than an hour and the window can over-count until the
gap has left it. The guard reads that step of 2 or more as a skip.
`guardNoSkip` keeps the count's high off `persist` until a window has passed
from the next sample, 3900 s from the frame that reads the skip, and
`guardNoSkipHeld` holds `yWindowValid` false for the window, one sample period
and the alarm delay, 4800 s, so a persistence timer that the skip restarted
cannot report clear while the true verdict is an alarm. Those are the longest
times on a host with a frame on every sample instant.

The sample period (300 s), the twelve stages, the window (3600 s) and the alarm
delay (900 s) are literals in the graph, not card parameters. A sample period
on its own would silently give a window of twelve times the new period, and the
guard's held delay, `guardNoSkipHeld`, is the window plus the alarm delay,
4500 s: an alarm delay retuned on its own would leave `yWindowValid` true for
the difference while a restarted timer reads clear. A site that needs another
sample period, window or alarm delay asks for a variant of this rule.
[Engine #1228](https://github.com/jscott3201/open-control-engine/issues/1228)
asks for the derived parameter that would let one card parameter set both
delays.

## Possible Diagnoses

Transcribed from the reference's HW-0001 card:

1. Boiler oversized for the current load — the fix is staging, a lead boiler
   with more turndown, or a buffer tank
2. Aquastat differential too small, so the burner satisfies and relights a
   minute later. Check this first: it is free and remote
3. Staging logic cycling between boilers, which no single boiler's own controls
   would cause — the reason this rule is bound per boiler
4. Short-circuiting in the piping — primary/secondary imbalance returning supply
   water to the boiler inlet, which reads as load satisfaction
5. Control valve hunting downstream, modulating plant load faster than the
   boiler can follow (AHU-0004 is the AHU-side view of the same instability)

## Energy Impact

PROTECTIVE, QUALITATIVE_ONLY. The rule sees one boolean and cannot price a start, so
there is no waste term computable from its inputs. Size the opportunity host-side:
cycling hours × rated fuel input × the 3–5% efficiency penalty (Energy Impact
Reference §4.4), with the $10K–$100K of avoided boiler damage as the larger and more
probabilistic term. The efficiency figure depends on cycle length, return water
temperature and how far the vessel gets from steady state, none of which this rule
measures. Confidence is MEDIUM because a burner right at the limit can alarm one
start early (Host requirements). Heating-dominant: the plant only runs in the
heating season.

## Emissions Impact

Scope 1, QUALITATIVE_EMISSIONS. This is combustion at the building, so the 3–5% loss
is fuel burned on site rather than purchased electricity whatever the grid is doing.
The reference records the range as "protective; indirect via boiler degradation" and
sets the avoided-emissions basis to N/A, which this card keeps — the larger term is
the embodied carbon of a pressure vessel replaced years early.

## Deviations

- **`min_run_time` is a tunable, not a graph parameter.** The reference lists it
  at 10 min beside `max_starts_per_hour` and then prints one line of logic,
  never saying how a per-cycle duration enters the verdict. Recorded as a
  transcription gap rather than filled in with invented logic; the starts-per-hour
  ceiling subsumes the protective intent, and RTU-0001 documents the identical
  gap.
- **A trailing-hour count read at 300 s sample instants, because the block set
  has no windowed counter.** `Integers.OnCounter` counts from start, and the
  register differences it against its own samples, so the count is rolling, not
  the tumbling count a host-driven hourly reset would give, whose verdict would
  depend on where the hour boundary fell. A start enters the count at the first
  sample instant at or after it and leaves twelve instants later. On a host
  that frames faster than 300 s, an onset or a clear is therefore reported up to
  one sample period, less one frame, late. RTU-0001, AHU-0004 and FCU-0001 count
  with the same register and guard, written by `tools/sampled_counter.py`.
- **This rule needs a frame at every 300 s sample instant, and the reason is
  Nyquist.** A start is visible only if the boiler is seen off on one frame and
  firing on a later one, so the fastest observable cycling is `1800/dt` starts
  per hour; at a 300 s frame that ceiling is 6/h, which resolves the first
  faulted cadence of 5/h (`six_starts_per_hour_is_the_fastest_resolvable_cadence`).
- **The clock condition replaces `count_scale`** (preconditions). A faster host
  keeps the 300 s resolution and needs no setting, so the silent failure of a
  `count_scale` left at 12.0 on a 60 s tick, which read a fifth of the true
  count, is gone, and `count_window` and `count_scale` are retired. A slower
  host or a dropped frame skips a sample instant, and the count can over-count
  until the gap has left the register, so a skip can raise a false alarm. A
  clear verdict is no proof either, because the gap can hide starts (Host
  requirements). The guard reads the skip, withholds the alarm and reports
  NO_EVAL for 4800 s. The rule formerly accepted any tick under 360 s with
  `count_scale` retuned; a host on a regular tick between 300 and 360 s now
  skips often enough to read NO_EVAL most of the time, and in a 100-hour run one
  at 325 s or slower never reads valid. A host that frames exactly every 300 s
  with timestamps that jitter across the sample instants reads a skip on every
  other frame and NO_EVAL for good: it fails safe, and
  `replay-jitter_across_grid` shows it. The witnesses under
  `evidence/HW-0001/witnesses/` run the rule at 60 s, 306 s and 600 s frames,
  and replay one and two dropped frames, a gap, a start lost in a dropped frame,
  a restart, jitter and float noise.
- **Nyquist is necessary, not sufficient: the constraint is the shorter of the
  two intervals.** To see every start, a host needs
  `dt ≤ min(shortest firing, shortest off period)`, which for a boiler with a
  10-minute minimum run and a tight aquastat is the off period. At a 300 s
  frame a boiler that restarts within 300 s of shutting down has starts swallowed
  and the count reads low. The graph cannot see this, and `yWindowValid` stays
  true. Starts are lost and never invented, so the host reports a quiet result as
  NO_EVAL while its readings are slower than that and for 4800 s after. An alarm
  stays valid, except after a pause in the readings that was longer than the alarm
  delay (preconditions, Host requirements).
- **The start-up NO_EVAL is a bound.** A start at t = 0 reads valid from
  3600 s. A start at any other time reads a skip: on a sample instant at its
  first frame; between two instants at its first frame and again at the first
  frame after the next instant, because `guardIndexPrev` holds its start value
  until then; inside the first sample period at that later frame only, so it is
  a start at another time, not at 0. `yWindowValid` then turns true the window
  and the alarm delay, 4500 s, after the first sample that reads no skip: 4800 s
  after a start on a sample instant and 5100 s after one between two or inside
  the first sample period, on a host with a frame on every sample instant
  (`replay-restart`, `replay-jitter_half_tick`).
- **Frame 0 is not counted.** `OnCounter` does not count a trigger that is
  already true at initialisation, the execution profile's frame-0 rule, so a
  boiler already firing at load is not a start (`steady_firing_never_counts`).
  The rule's earlier `Logical.Edge` and its `pre_u_start` are gone with the
  moving average.
- **The first hour is a lower bound, not an extrapolation.** Every stage starts
  at zero, so until an hour has passed the window counts the starts since start
  and never extrapolates a rate: starts at 300 s and 900 s read two
  (`warmup_two_starts_stay_clear`). The rule's earlier moving-average counter
  divided them by elapsed time plus 0.001 s and read a pace well above four an
  hour, and because its 900 s alarm delay expired long before its window
  filled, it raised `yFault` from 1200 s to 1500 s on the strength of two
  starts; that scenario now stays clear. A count above the ceiling in the first
  hour is five real starts, so the persistence timer may start on it, while
  `yWindowValid` is false and the host reports NO_EVAL.
- **Strict `>` on a discrete count**, as the reference writes it: four starts an
  hour is clear and five alarm, and the comparison is on an Integer, exact at
  the boundary (`four_starts_per_hour_is_exactly_the_threshold`).
- **The counting window is half-open.** A start exactly an hour old has just
  left it, so a boiler firing every 15 minutes holds four starts in every
  trailing hour and reads clear. It errs toward silence, and it is what makes
  the alarm outlive the cycling: the lag is the window minus the span of the
  last five starts, up to the whole hour when the boiler stops after a single
  burst.
- **`TrueDelay` asserts at exactly `T + delayTime`,** so a count that falls
  back on the same sample instant the timer matures reports nothing. The
  realized test is "above the ceiling for at least 900 s, including the maturity
  instant"; five starts spread over 45 minutes rather than 40 is the whole
  difference between an alarm and silence
  (`five_starts_in_forty_five_minutes_release_on_the_maturity_tick`).
- **The alarm delay is fixed at 900 s.** The card offered it as the parameter
  `alarm_delay`; here it is a literal, for the reason under Detection Logic, and
  a site that retunes it asks for a variant.
- `persist.delayOnInit = true` (CDL default `false`), the library's standing
  choice, changes nothing here: the count is zero on the first frame, so
  `persist`'s input is false at load whatever the setting, and a graph with
  `false` passes every scenario and clock witness. `guardFull.delayOnInit = true`
  does matter: at `false` its constant-true input would pass on frame 0 and the
  window would read full when it was empty. `guardNoSkip` and `guardNoSkipHeld`
  keep the class default `false`, the exception SCHEMA.md states for the guard's
  no-skip delays: their input is the absence of a skip, which a start at t = 0
  has from its first frame and a start at any other time reads as a skip. At
  `true` they would hold the count back for the first hour and keep
  `yWindowValid` false for the first 4500 s.
- **Operating state is declared, not gated.** "Heating season / HW plant
  enabled" is the reference's own operating-state line; there is no plant-enable
  point in the equation to gate on, and inventing one would move the rule's
  boundary.
- **`clusters: []`.** `clusters/clusters.json` defines no cluster containing a
  hot water plant rule, and this card does not edit the cluster set. CLU-07
  (Unnecessary Plant Operation) is where HW-0003 would belong; this fault is
  not part of that syndrome.
- **No test vectors are transcribed, because the reference publishes none.**
  Every scenario in `vectors.json` is authored from the equation. Each window
  agrees with a model of the rule as this card states it, written apart from
  the engine, and with a replay of the graph at the pinned engine.
- `five_starts_in_forty_minutes_alarms_for_one_tick` asserts the exact expiry
  ticks of `guardFull` at 3600 s and of `persist` at 6900 s.
- Severity 2, phase 2, `method: rule` and the tunable defaults are the
  reference's chapter 14 card. `g36: null` — this is a research-derived rule
  (Shohet et al. 2020; Meng et al. 2021), not a G36 clause.

## Notes

Bind `boiler_status` to the burner's flame status, and bind it per boiler: an
enable that stays true all morning reports zero starts, and an OR across a
multi-boiler plant never falls while any boiler fires, so every lag-boiler start
is invisible.

Check diagnosis 2 remotely before anyone drives out — pull supply water
temperature alongside `boiler_status`, and a burner shutting down within a
degree or two of setpoint and relighting immediately is the aquastat
differential, free to widen. HW-0002 reads the same boiler from the efficiency
side: a plant tripping both may have one problem, while HW-0002 alone with a
steady fire is a combustion or heat-transfer finding.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
a fresh start after every stop; invalid gap re-prime; enable-vs-firing; the clock
condition, which replaces the tick/scale pairing.

**Evidence.** boiler_status is this boiler's FIRING status per boiler (enable
hides cycles; a plant OR hides lag starts). The frames follow the clock condition (below); a
delivery that skips a sample instant reads NO_EVAL.

**Readings close enough to see every start.** The site enters the shortest time that this burner
stays on and the shortest time that it stays off between two firings. Take them from the minimum on
and off times that are set in the burner control. Or measure them, on a mild day and on a cold one,
with readings 10 s apart or closer, and take off one of those intervals for the error of the
measurement. What counts is the longest time between two readings of `boiler_status` that the rule
really used, one after the other. It must be no longer than the shorter of the two times. It is not
the interval that is set: a poll that is late or lost makes it longer. A firing that ends sooner
than the time that the site entered, such as a flame failure, can still be missed.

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
order, and a sound burner can then be counted high, also when the host waits and nothing is lost.
The host renews no more often than the subscription needs.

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
into a wrong order, and a sound burner can alarm, whatever difference the site confirms. An answer
whose time is later than the moment at which the device read the value, also by rounding up, can
make a sound burner alarm and can hide a real change. No difference covers this.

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
the clock. With the time of delivery in the frames, every change moves against the 300 s steps of
the count, and the verdict can differ.

**The whole rule runs on that delayed time line,** with its other inputs, its waits and every host
gate. A gate that closes at 10:00 applies to the frame that carries 10:00, not to the one that is
delivered then.

Slow readings can miss starts and cannot invent them:

- **An alarm stays valid** while `yWindowValid` is true and no two readings that the rule used lie
  further apart than the alarm delay that is set, 900 s as shipped.
- **The starts of an alarm are real,** but the hour can be up to one reading longer, so a burner
  right at its limit can alarm one start early. With readings up to 60 s apart the hour is up to
  3,660 s, otherwise one hour plus the longest time between two readings that the rule used. In
  replay the graph alarmed on five starts within 3,661 s, with readings at most 64 s apart.
- **After a longer pause the verdict is NO_EVAL, an alarm included.** A start during the pause is
  counted when the pause ends. It is real, but it is counted so late that 4 starts an hour can look
  like 5. This happens because the host goes on framing with the last reading, and `yWindowValid`
  stays true. In replay a sound burner alarmed after a pause of 950 s, and not after 900 s or less.
- **This NO_EVAL begins** when the last reading is older than the alarm delay. **It ends** when the
  host starts the rule fresh, or when the window, the alarm delay and one sample step have passed
  since the pause ended: 3600 + 900 + 300 = 4800 s as shipped.
- **A variant with another alarm delay** moves both values. A shorter delay shortens the allowed
  pause. For the pause, a delay that is not a whole number of 300 s steps counts as the next lower
  one: 1000 s allows 900 s. Put the delay itself into the sum above.
- **A quiet result is NO_EVAL** while the readings are further apart than the shorter of the two
  times, and while the site has not entered the two times.
- **A quiet result stays NO_EVAL after the last gap that was too long,** until the lost starts can
  no longer hide an alarm. That is the same sum, 4800 s as shipped, from the frame that ends the
  gap, as after a skipped sample. In replay a burner with 12 starts an hour stayed quiet for 40
  minutes after its frames were close again. So one lost reading can cost 80 minutes of quiet
  results.

The graph counts at 300 s sample instants with faster frames too, so they need no other setting.
Replayed over 24 h, with a fresh reading in each frame:

| Burner | Frames of 300 s | 180 s | 120 s | 60 s |
|---|---|---|---|---|
| 12 starts an hour, 120 s on, 180 s off | quiet | alarm | alarm | alarm |
| 10 starts an hour, 120 s on, 240 s off | quiet | quiet | alarm | alarm |
| 3 or 4 starts an hour | quiet | quiet | quiet | quiet |

**State.** Priming: NO_EVAL while yWindowValid is false, for the first hour
after a fresh start at t = 0 and up to 5100 s after one at any other time
(preconditions); after a stop the rule starts fresh and is not restored from a
saved state (`SCHEMA.md`); a skipped sample instant reads NO_EVAL for 4800 s, and any rebinding discards history and
re-primes. Plant-enabled/heating-season from plant state.

**Verdict.** FAULT only while the operating states and the preconditions of this card hold,
`yWindowValid` is true and the readings allow an alarm, as above. Healthy only if the readings were
also close enough for long enough, as above. Otherwise NO_EVAL, never healthy.

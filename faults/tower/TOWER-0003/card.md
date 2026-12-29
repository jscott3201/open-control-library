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
preconditions: "The host must deliver a frame at every 60 s sample instant or more often (the clock condition), and must report NO_EVAL while yWindowValid is false. Clean tower_fan_status before the rule reads it: every off-to-on that a frame shows is a start, so a proof that drops out for a moment counts twice. A slower frame only samples fewer dropouts, and one that lands on a frame still counts. A frame interval that holds two sample instants skips one, and the count can then miss or merge starts, so yWindowValid stays false from the frame that reads the skip until the window and the alarm delay have passed from the next sample: 4560 s on a host that frames every 60 s, and less than two of its frame intervals longer on a faster host. It is false for the first hour after a start at t = 0, and for up to 4620 s after a start at any other time, one inside the first sample period included (4560 s after a start on a sample instant; less than two frame intervals longer on a faster host). A host that frames exactly every 60 s with timestamps that jitter across the sample instants skips on every other frame and reads NO_EVAL permanently. The readings must also be close enough together to see every start: no two readings of tower_fan_status that the rule really used, one after the other, further apart than the shortest time that this fan runs, or stays off between two runs, which the site enters. That is not the interval that is set: where the host polls and frames on separate timers, the two can add up. yWindowValid does not show this: 7 starts an hour with 45 s off before each can stay quiet at frames of 60 s while it is true. What the host cleans away is not something that the readings have to show. Slow readings can miss starts and cannot invent them. So an alarm stays valid while yWindowValid is true and no two readings that the rule used lie further apart than the alarm delay that is set (900 s as shipped). From the moment the last reading is older than that, the verdict is NO_EVAL, an alarm included, because a start during the pause is counted late. That ends when the host starts the rule fresh, or when the window, the alarm delay and one sample step have passed since the pause ended, 4560 s as shipped. A quiet result is NO_EVAL until the site has entered the two times, and it counts only when no two readings were further apart than the shorter of the two times during the last 4560 s. Add two frame intervals to each wait on a host that frames faster than every 60 s (Host requirements). tower_fan_status must be bound per fan motor: one instance per cell, and one per winding on a two-speed motor, because the low-to-high transition is itself a motor start and motor starts are what the source counts. An OR across cells hides every start that happens while another cell is already running and undercounts each of them. The point must be a run PROOF — a current switch or auxiliary contact — not the enable command: a command chattering against a locked-out motor counts starts that never happened, and a motor cycling on its own thermal overload while the command stays true counts none of them. A VFD-driven fan that modulates instead of cycling produces zero starts and reads clear — correctly; this rule counts starts, it does not detect speed hunting. When any gate is unmet the verdict is NO_EVAL, not healthy."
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
cannot report clear while the true verdict is an alarm. Those are the figures
on a host that frames every 60 s; the preconditions give the bound on a faster
host.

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
- **The clock condition replaces `count_scale` and its tick band.** The host
  must deliver a frame at every 60 s sample instant or more often
  (preconditions). A faster host keeps the 60 s resolution and needs no setting,
  so the silent failure of a `count_scale` left at 60 on a 120 s tick, which
  alarmed on three starts an hour, is gone, and `count_window` and `count_scale`
  are retired. The counter reads every frame, though, so a host that frames
  every few seconds also counts contact bounce as starts. Replayed with three
  starts an hour and a proof that drops out for 10 s after each: at 5 s frames
  it always alarms. At 30 s and 60 s frames it alarms when the dropout lands on
  a frame, as 120 s after each start, and not when it falls between two. So
  clean such a proof before the rule reads it. A slower host or a dropped frame
  skips a sample instant, and the count can over-count until the gap has left
  the register, so a skip can raise a false alarm. A clear verdict is no proof
  either, because the gap can hide starts (Host requirements). The guard reads
  the skip, withholds the alarm and reports NO_EVAL for 4560 s. A host that
  frames exactly every 60 s with timestamps that jitter across the sample
  instants reads a skip on every other frame and NO_EVAL for good: it fails
  safe, and `replay-jitter_across_grid` shows it. The witnesses under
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
  after one between two, on a host that frames every 60 s (`replay-restart`).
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
playbook, Step 2E "Fan short-cycling": confirm the starts first, then the deadband, the staging and
the minimum on/off times, then the drive and the mechanical inspection. The first
two can be done before the truck roll.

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
not the interval that is set: where the host polls and frames on separate timers, the two can add
up. With polls of 60 s and frames of 60 s, up to 120 s can lie between two readings that follow each
other in the rule. A run that ends sooner than the time that the site entered can still be missed. A
drive, a vibration switch or an overload that trips and resets by itself (Possible Diagnoses) keeps
no minimum time.

**Cleaning comes first.** The host takes out a proof that drops out for a moment before the rule
reads `tower_fan_status` (preconditions). What it takes out is not something that the readings have
to show, and it does not count for the shorter of the two times. A real state that is taken out by
mistake is lost like one that was never read.

Slow readings can miss starts and cannot invent them:

- **An alarm stays valid** while `yWindowValid` is true and no two readings that the rule used lie
  further apart than the alarm delay that is set, 900 s as shipped.
- **The starts of an alarm are real,** but the hour can be up to one reading longer, so a fan right
  at its limit can alarm one start early. With readings up to 60 s apart the hour is up to 3,660 s,
  otherwise one hour plus the longest time between two readings that the rule used. That holds where
  each frame carries a fresh reading. Where polls and frames run on separate timers, the age of the
  reading comes on top, up to one frame period.
- **After a longer pause the verdict is NO_EVAL, an alarm included.** A start during the pause is
  counted when the pause ends. It is real, but it is counted so late that 5 starts an hour can look
  like 6. This happens on a host that goes on framing with the last reading, because `yWindowValid`
  stays true there. In replay a sound fan alarmed after a pause of 960 s, and not after 900 s or
  less.
- **This NO_EVAL begins** when the last reading is older than the alarm delay. **It ends** when the
  host starts the rule fresh, or when the window, the alarm delay and one sample step have passed
  since the pause ended: 3600 + 900 + 60 = 4560 s as shipped, plus two frame intervals on a host
  that frames faster than every 60 s.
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

---
schema: ocl/card/v1
kind: fault
derived_from: null
id: VAV-0005
name: VAV damper hunting or oscillation
equipment: vav
status: verified
phase: 2
method: rule
severity: 3
category: COMFORT_ENERGY
confidence: LOW
estimation_method: QUALITATIVE_ONLY
source:
  - "HVAC FDD Reference v1.0 §10, VAV-0005"
  - "Torabi et al. 2022"
  - "Gunay et al. 2020"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [AHU-0022, VAV-0004]
playbooks: []
operating_states: "all (fan running)"
preconditions: "Supply fan running — a damper in a dead air stream does not oscillate, and a box parked at a fixed position during unoccupied hours produces no crossings either way. Damper position feedback (or, failing that, the position command) available as a live analog signal; a point that only updates on change-of-value with a wide deadband will hide the oscillation entirely. The host must report NO_EVAL for the first two evaluation windows (60 min) after engine start and after every return to a valid state: the deviation is averaged around an average, so it rests on real readings only when both windows are full. The graph keeps yFault false for startup_wait after engine start only. It cannot see the fan come back or a signal return, so that wait is the host's, and it is needed: alarm_delay (15 min) is too short to cover averages that are still filling, and a short burst after a return can reach a verdict. Host tick interval must be short enough to observe more than ten crossings in 1800 s (dt < 180 s) with count_scale set to match; 60 s is recommended (see Deviations). When any gate is unmet the verdict is NO_EVAL, not healthy."
points:
  - Damper_Position_Sensor__Damper
outputs:
  - name: yFault
    description: True while the damper has crossed its own rolling mean more than max_reversals_per_window times per eval_window, with a mean absolute deviation above min_oscillation_amplitude, for at least alarm_delay
params:
  initial_above_mean:
    default: false
    unit: "1"
    description: Previous value of above.y used for the first sample.
    cxf: flip.pre_u_start
  eval_window:
    default: 1800.0
    unit: s
    description: Rolling window the crossings are counted over and the amplitude averaged over (30 min). It drives three moving-average stages — the mean, the crossing rate, and the deviation average — and a host must move all three paths together; count_scale and startup_wait must be retuned with it
    cxf: [muS.delta, xRate.delta, mad.delta]
  startup_wait:
    default: 3600.0
    unit: s
    description: "DERIVED as 2 × eval_window. Keeps yFault false after engine start, until the averages rest on full windows. Re-set it whenever eval_window changes; it is not a tunable of its own."
    cxf: windowsSettled.delayTime
  max_reversals_per_window:
    default: 10.0
    unit: "1"
    description: Mean crossings per eval_window above which damper motion counts as hunting rather than load following. Each oscillation cycle produces two crossings, so the default is five cycles per half hour
    cxf: xHigh.t
  min_oscillation_amplitude:
    default: 5.0
    unit: "%"
    description: "Rolling mean absolute deviation of damper position above which the swing is large enough to matter. MAD units, not peak-to-peak: the reference's 10% swing is ±5% about the mean, which is a MAD of 5.0 for a square oscillation and 3.2 for a sinusoidal one (see Deviations)"
    cxf: madHigh.t
  count_scale:
    default: 30.0
    unit: "1"
    description: "Rescales the moving average of the one-tick crossing pulse train back into a crossing count: k = eval_window / host tick interval in seconds. The default 30.0 is 1800/60, correct only at a 60 s tick; a host on a different tick MUST retune this or every count is wrong by the ratio of the two intervals"
    cxf: xCount.k
  alarm_delay:
    default: 900.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (15 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: VAV damper actuator wear
  savings_range: 1-3% of zone energy from inefficient control
  climate_sensitivity: neutral
  runtime_estimation: "none in-rule — QUALITATIVE_ONLY; size the opportunity per Energy Impact Reference §4.4 from hunting hours × zone fan and reheat energy, as for AHU-0022. The larger cost is actuator life, which this rule cannot price either"
emissions:
  scope: "2"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:97aa83c254990e8eb0e3950679b75cccd88e2019b85edd2fe20926601db89581"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:4a0c613e42b8fca7cc87f480388ea918"
  mutants: { caught: 7, total: 7 }
---

## Description

The damper never stops moving. A VAV box's flow loop is supposed to find a blade
position that delivers the setpoint and stay there until the setpoint moves; a
hunting box overshoots, corrects, overshoots the other way, and repeats every few
minutes all day. The zone usually feels fine — the swings average out — so nobody
reports it, and the box quietly strokes its actuator tens of thousands of extra
times a year. That wear is the real cost; the energy penalty is small and diffuse
(the reference puts it at 1–3% of zone energy), but a floating actuator driven to
death takes the zone with it when it fails. The usual cause is a proportional
gain too high for the box's damper authority, though a noisy airflow signal or a
duct-static loop fighting a zone-demand loop produce the same picture with
nothing mistuned. Prevalence roughly 5%.

## Detection Logic

```
muS    = MovingAverage(zone_dmpr_pos, eval_window)            rolling mean position
above  = zone_dmpr_pos > muS                                  which side of the mean
pulse  = (above ≠ previous tick's above)                      one tick wide, one per crossing
count  = MovingAverage(pulse, eval_window) × count_scale       crossings in the trailing 30 min
mad    = MovingAverage(|zone_dmpr_pos − muS|, eval_window)     amplitude, in MAD units

yFault = (count > max_reversals_per_window)
     AND (mad   > min_oscillation_amplitude)
     AND engine started at least startup_wait ago
         sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![VAV-0005 block graph](diagram.svg)

`muS` is the spine: one rolling mean feeds both tests — the crossing count on one
branch, the mean absolute deviation on the other — so the rule asks how often the
position ends up on the other side of its own half-hour average and how far from
that average it typically sits. Frequent crossings with a large deviation is
hunting; frequent crossings with a small deviation is dither on a feedback
signal; a large deviation with few crossings is a box following a load.
`Reals.MovingAverage` is a continuous-time integral mean, so a one-tick pulse of
height 1.0 encloses one tick interval of area and `count_scale = eval_window/dt`
converts the pulse average back into a crossing count. That couples this rule to
the host's tick harder than any other in the library: read the Nyquist band and
`count_scale` deviations before deploying, and honour the NO_EVAL
precondition. Both comparisons are strict — exactly ten crossings reads clear,
eleven qualifies the count — and `persist` requires 15 continuous minutes of both conditions,
three or four more cycles at the reference's severe rate. `delayOnInit = true`
requires a fresh dwell when starting from initial state.

`windowsSettled` is a delay on a constant that is always true. It holds the two
tests back for two evaluation windows after engine start, because averages over
windows that are not yet full can look like hunting. The earliest alarm is therefore
75 minutes after engine start; `severe_hunting` asserts that expiry tick, 4500 s. If a
site makes `eval_window` longer and leaves `startup_wait` as it is, the alarm can come
on while the averages are still part full, and a short burst can be reported as hunting;
nothing in this repository ties the two values together.

In replays of swings of ±10 to ±14 %, hunting with a period of 2.5 to 5.4 minutes that
was there from the start was reported at minute 75. Slower swings do not hold eleven
crossings in every window, and from 5.5 minutes on none was reported. Hunting that
began within the first hour was reported at most 75 minutes after it began, and hunting
that began later at most 45 minutes after, both for periods of 2.5 to 5 minutes.

**An alarm can end while the hunt goes on.** After a load step the rolling mean
needs up to a window to reach the damper's new level. Until then the positions stay
on one side of it, few crossings are counted, and the alarm can end. In replays of
single steps during alarms on swings of ±10 to ±15 % with periods of 150 s to 5
minutes, a step of up to 8 points ended fewer than 1 % of the alarms, a step of 10
points 5 %, 12 points 16 %, 15 points 43 %, 20 points 78 % and 30 points every one,
for up to 68 minutes. These are the worst of several step speeds and of two engine
versions. The alarm came back by itself in every replay.

An alarm can also end with no step at all. At one reading per minute, a swing with a
period near 4 minutes is read at almost the same four points for a long time, and `mad`
can read low. In replay, steady sine swings below about ±10 %, with a period within 5
seconds of 4 minutes, lost the alarm for more than 2 hours at a time, and at exactly 4
minutes some were never reported. Swings within 10 % of the limit can do so at other
periods too.

So an alarm that ends does not mean that the loop is repaired.

## Possible Diagnoses

1. PID loop tuning too aggressive — proportional gain too high for the damper's
   authority, or integral time too short for the box's response
2. Airflow sensor noise causing erratic setpoint tracking: the loop is chasing
   measurement noise, and no tuning change fixes a bad velocity pickup
3. Conflicting control signals — the AHU's duct static pressure loop and the zone
   demand loop acting on the same damper with overlapping response times
4. Damper actuator mechanical backlash: the blade lags the command, the loop
   over-drives to compensate, and the limit cycle is mechanical, not computational
5. Zone load disturbance near the thermostat — a copier, a projector, direct sun
   through a blind that opens and closes — a real load the box is following

## Energy Impact

COMFORT_ENERGY, QUALITATIVE_ONLY. There is no waste term to compute from this rule's
inputs: it sees a damper position and cannot price a stroke. The reference puts the
loss at 1–3% of zone energy from inefficient control and names actuator wear as the
affected subsystem, which is the honest ordering. Size the opportunity host-side per
Energy Impact Reference §4.4 (hunting hours × zone fan and reheat energy); this rule
contributes the hours. No controlled study isolates the losses of a hunting loop
from the tuning change that fixes it, and no PNNL measure covers loop stability.
Confidence is LOW because the alarm is a hint that needs a check on site: a noisy
airflow pickup can give it, and so can a real load near the thermostat with nothing
broken (diagnoses 2 and 5). Climate-neutral. Per zone the number is small enough to
ignore, which is why it goes unfixed; several hundred boxes with 5% hunting is a
dozen actuators being consumed years early against a fix that costs a gain setting.

## Emissions Impact

Scope 2, QUALITATIVE_EMISSIONS. Minimal in absolute terms: the direct emissions are
the marginal fan and reheat energy above, and the reference records the concern as
actuator wear rather than emissions. The larger indirect term is embodied carbon in
actuators replaced early. Avoided-emissions basis: N/A.

## Deviations

- **Direction reversals → mean crossings, the substitution this rule is built
  on.** The reference counts direction changes, which need the previous sample
  (`CDL.Discrete.UnitDelay`, whose `samplePeriod` is one more silent coupling to
  the host tick) and have no noise floor — a position quantized to 1% reverses on
  essentially every tick it is not moving. A simple oscillation about its mean has two mean crossings per cycle.
  A ripple that reverses without crossing the mean can add reversals the
  crossing test does not count.
- **`min_oscillation_amplitude` is restated in MAD units.** The reference's
  default 10% swing reads as peak-to-peak; the engine has no peak detector and no
  rolling standard deviation, so the available statistic is AHU-0022's rolling
  mean absolute deviation. For a square oscillation of ±A about the mean MAD = A,
  so 10% peak-to-peak becomes **5.0 MAD**; for a sinusoid MAD = 2A/π = 0.637 A,
  so a 10% sine has a MAD of 3.2 and needs 15.7% to trip. The default matches the
  reference for the square-ish limit cycles a floating actuator produces and is
  conservative for smooth ones; a site wanting sine-equivalence sets 3.2.
- **Nyquist: this rule cannot run at the library's usual 300 s tick.** `above`
  changes at most once per tick, so the observable ceiling on the count is
  `eval_window/dt` — 6 at a 300 s tick, below the threshold of 10, and the rule
  could never fire (RTU-0001's failure mode). With `count_scale` matched to the tick, the rule needs
  `dt < eval_window/max_reversals_per_window` =
  **180 s** for the threshold to be reachable. Detection before the ceiling wants
  headroom, so 60 s is recommended and is the only tick these vectors exercise.
- **`count_scale` is coupled to the host's tick interval, and the failure is
  silent.** `k = eval_window / dt`, so a host ticking every 120 s must set
  `count_scale` to 15.0; left at 30.0 it reports double the true count and alarms
  on six crossings. Worse here than in AHU-0004 or RTU-0001 because tick,
  `count_scale` and `eval_window` must move together with the Nyquist band above.
- **`eval_window` binds three CXF parameter paths** — `muS.delta`, `xRate.delta`,
  `mad.delta` — and a host must set all three together and recompute
  `count_scale` and `startup_wait` with them. Splitting them changes what
  the statistic means: a mean over one window compared against deviations averaged
  over another is not a MAD of anything. AHU-0022's `window` binds three paths for the same reason.
- **Rolling count built from a moving average, because the block set has no
  windowed counter.** `Integers.OnCounter` counts monotonically from a reset, so
  a trailing-window count would need a host-driven reset — a tumbling count whose
  verdict depends on where the boundary fell. AHU-0004's trade, including its
  half-open window: a crossing exactly `eval_window` old has just left the count.
- **`Reals.MovingAverage` is a continuous-time integral mean, not a sample
  mean.** The engine accumulates `u·dt` forward-Euler and divides by the window,
  so unequal time intervals contribute unequal weights. On the uniform
  60 s grid a mature 1800 s window weights thirty samples equally. The
  expected settled MAD in `the_amplitude_window_includes_all_thirty_minutes`
  follows directly from those weights.
- **The graph waits after its own start, the host after every other return.** While
  the averages fill they divide by elapsed time, so eight crossings in the first ten
  minutes read as a count of 24, and `alarm_delay` is too short to cover that. The
  graph stays quiet for two windows after engine start (`warmup_burst_stays_quiet`).
  It sees only engine start, so after every return to a valid state the host still
  reports NO_EVAL for 60 minutes.
- **A settled average can still be off.** The averages rest on one reading per frame, so
  `mad` can differ from that of the continuous signal: at 60 s frames by up to 6 % of
  the swing's amplitude for periods of 4¼ to 6 minutes, and by up to 16 % for periods of
  2.5 to 4¼ minutes. The figures were measured on sine and square swings; faster swings
  can be further off. Within that distance of the limit the verdict depends on the
  period, the phase and the engine version.
- **Startup artifact: a spurious first-tick pulse, which the start-up wait covers.**
  On the first tick `muS` outputs 0.0, so any positive damper position makes `above`
  true, `Logical.Change` emits a pulse at t = 0, and the deviation is the position
  itself. Both stand for the whole first frame. So a quiet box at 50 % reads a count
  of 30 and a `mad` of 50 at 60 s, and both are back under their thresholds from
  660 s on. That frame leaves the windows at 1860 s, long before `startup_wait` ends.
  `flip.pre_u_start` is written explicitly as `false` and exposed as `initial_above_mean`.
- **A steady positive damper position contributes one counted crossing as the window fills.** While the window
  fills, `muS` runs a hair below a constant input (its divisor is elapsed time
  plus a 1 ms guard) so `above` is true; when the window fills the mean equals the
  input exactly and `flip` emits one pulse. Harmless, but it is why a quiet box
  reads a count of 1 from 1800 s until the pulse has left the window at 3660 s.
- **Neither statistic drops when the hunting stops; both decay across the
  trailing window.** The count falls only as old crossings age out and `mad` only
  as the flat stretch dilutes the average, so the alarm outlives the fix by
  design, the release time is a property of the window rather than the repair,
  and whichever statistic crosses back first releases it. What the rule reports
  is oscillation sustained above both thresholds, not every excursion through
  them.
- The reference's three test vectors are statistical summaries (reversal counts
  and swing percentages), not tick traces, so each is re-expressed as a damper
  trajectory producing the stated statistics, following AHU-0022's treatment of
  the same problem; the remaining scenarios are authored here.
- **`playbooks: []`.** No playbook covers the flow loop of a VAV box. Step 2
  "Remote fix: separate tuning, authority, and sequence fights" of
  [sat-tracking-tuning](../../../playbooks/sat-tracking-tuning.md), written for
  AHU-0033, covers a supply air loop that hunts around its setpoint, not this one.
- **`related` adds VAV-0004.** The reference lists AHU-0022 only, which this
  card keeps as the same instability one level up. VAV-0004 is the box-mechanics
  pair: VAV-0004 asks whether the flow loop reaches its setpoint, this one whether
  it can stay there.
- **Method stays `rule` per the reference**, even though sibling AHU-0022 is
  `statistical` and this rule computes two rolling statistics: the crossing count
  is a deterministic count of events, and nothing here estimates a parameter or
  compares against a learned baseline. Severity 3 and phase 2 are the chapter 10
  card's; its §5.8.2 index carries no severity column.
- Operating states are declared, not gated: the reference marks the fault
  applicable in every state with the fan running, and the graph has nothing to
  exclude.
- `persist.delayOnInit = true` (Modelica/CDL default is `false`), the library's
  standing choice: a restart always waits out the full 15 minutes, here on top of
  `startup_wait`, instead of alarming as soon as the windows are full.

## Notes

Bind position feedback where the box has it. A rule bound to the damper *command*
still catches diagnoses 1, 2, 3 and 5, since the loop is what oscillates; what it
cannot see is diagnosis 4, where backlash makes the blade lag and overshoot while
the command looks calmer than the motion. A command-bound instance is a
legitimate deployment with one diagnosis out of reach.

Check the airflow signal before touching the gains: diagnosis 2 produces textbook
hunting statistics behind a perfectly tuned loop, and retuning to compensate for
a bad measurement leaves the noise where it was. Trend measured flow next to
position — control hunting is smooth and roughly periodic, a noisy velocity
pickup is neither. Diagnosis 5 is the case where nothing is broken, and the
30-minute window helps: a genuine load disturbance gives a handful of large
excursions, not ten crossings of the running mean, so a marginal count with a
large amplitude means look at the zone. For diagnosis 3 the cross-check is the
number of zones — a dozen boxes on one trunk hunting together is the duct static
loop, and no zone-level retuning will settle it.

---
schema: ocl/card/v1
kind: fault
derived_from: null
id: VFD-0004
name: VFD process-loop hunting
equipment: vfd
status: verified
phase: 2
method: rule
severity: 3
category: EFFICIENCY_LOSS
confidence: MEDIUM
estimation_method: QUALITATIVE_ONLY
source:
  - "NIST, Automatically Detecting Faulty Regulation in HVAC Controls (2013), pp. 412 and 416-419 — setpoint allowance bands, oscillatory regulation, regulating-variable hunting, reset exclusions, and field-tuned alarm parameters"
  - "Library precedent VAV-0005 — verified rolling-mean crossing count plus rolling MAD hunting topology and its sampling/count-scale contract"
  - "Library precedent AHU-0022 — moving-average/MAD implementation and warm-up treatment"
  - "PNNL Variable Speed Drives O&M Best Practice — trend drive output speed/frequency with the controlled process variable"
g36: null
clusters: []
suppresses: []
suppressed_by: [VFD-0001, VFD-0005]
related: [VFD-0002, VFD-0003]
playbooks: [vfd-pump-faults]
operating_states: "drive and one identified process loop in settled remote automatic operation"
preconditions: "The drive must be enabled and accepting remote automatic control. VFD-0005 suppresses this rule only while it is active itself. In an approved bypass VFD-0005 is NO_EVAL and suppresses nothing, so this precondition is what keeps the rule quiet. After a suppression and after every other gate the rule starts fresh. VFD-0001 suppresses it while speed feedback cannot establish actual drive motion. Exclude startup, shutdown, smoke/purge, lead/lag changeover, commissioning, manual tuning tests, safety/current/torque/demand limits, and real load or setpoint-reset transitions until the loop is settled. vfd_process_value and vfd_process_sp must be the same loop in the same units, and pv_allowance_band must be configured in those units. The host must report NO_EVAL for the first two evaluation windows (30 min) after engine start and after every return to valid operation: a deviation is averaged around an average, so it rests on real readings only when both windows are full. The graph keeps its outputs false for startup_wait after engine start only. It cannot see a return to valid operation, so that wait is the host's. Give the rule one frame every 60 s; the default count_scale of 15.0 belongs to that tick. If the site reads faster, take one reading a minute, not the average of the minute, which makes a fast swing smaller. At a slower tick the rule misses fast hunting, so its silence does not mean a settled loop. At a tick of a few seconds sensor noise counts as crossings, and a swing far too slow for this rule can alarm. If the site cannot give 60 s, keep the tick fixed and set count_scale = evaluation_window / tick on both count lanes. The arithmetic allows 0.5 s to below 150 s at the defaults; that is not a recommendation (see Deviations). Irregular timing and change-of-value deadbands invalidate the counts. When any gate is unmet the verdict is NO_EVAL, not healthy."
points:
  - Motor_Speed_Sensor
  - Sensor__process
  - Setpoint__process
outputs:
  - name: yFault
    description: True after both the material speed-hunting and unstable-process subconditions remain active continuously for alarm_persistence
  - name: ySpeedHunting
    description: Immediate diagnostic; true when rolling speed mean-crossing count and rolling speed MAD both exceed their strict limits
  - name: yProcessUnstable
    description: Immediate diagnostic; true when process-error mean crossings exceed the count limit and rolling mean absolute error from setpoint exceeds pv_allowance_band
params:
  initial_above_mean:
    default: false
    unit: "1"
    description: Previous value of above.y used for the first sample.
    cxf: flip.pre_u_start
  initial_process_above_mean:
    default: false
    unit: "1"
    description: Previous value of processAbove.y used for the first sample.
    cxf: processFlip.pre_u_start
  evaluation_window:
    default: 900.0
    unit: s
    description: "ADOPTED_TUNABLE informed by AHU-0022's 15-minute scatter window. Drives all six rolling means and must be changed on every listed path together, and startup_wait with them."
    cxf: [muSpeed.delta, crossRate.delta, speedMad.delta, muProcess.delta, processCrossRate.delta, pvMae.delta]
  startup_wait:
    default: 1800.0
    unit: s
    description: "DERIVED as 2 × evaluation_window. Keeps yFault and both diagnostics false after engine start, until the averages rest on full windows. Re-set it whenever evaluation_window changes; it is not a tunable of its own."
    cxf: windowsSettled.delayTime
  max_crossings_per_window:
    default: 6.0
    unit: "1"
    description: "ADOPTED_TUNABLE: maximum allowed rolling mean crossings for each lane. The strict comparisons mean six clears and seven faults; one physical cycle normally yields two crossings."
    cxf: [crossHigh.t, processCrossHigh.t]
  min_speed_mad:
    default: 5.0
    unit: "%"
    description: "ADOPTED_TUNABLE: rolling mean absolute speed deviation above which motion is material. Five MAD points equal a 10-point peak-to-peak square wave; waveform conversion differs for a sine."
    cxf: amplitudeHigh.t
  pv_allowance_band:
    default: 10.0
    unit: "1"
    description: "NO_PORTABLE_DEFAULT: rolling mean absolute process error in the bound loop's own units. The executable 10.0 is an adoption-blocking placeholder."
    cxf: pvBandHigh.t
  count_scale:
    default: 15.0
    unit: "1"
    description: "DERIVED: evaluation_window / fixed host tick = 900/60. Both event-count lanes must be retuned together whenever the window or tick changes."
    cxf: [crossCount.k, processCrossCount.k]
  alarm_persistence:
    default: 300.0
    unit: s
    description: "ADOPTED_TUNABLE: continuous overlap of both instability diagnostics required before alarm (5 min)."
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: VFD process-loop efficiency and driven-equipment/control wear
  savings_range: Context-dependent; oscillation can add fan/pump work, process overshoot, and actuator/mechanical cycling
  climate_sensitivity: neutral
  runtime_estimation: "Qualitative only. yFault supplies instability hours; measured drive power and application-side consequences are required to size savings."
emissions:
  scope: "2"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:5f04f3ca5360d32fa8afb4bb231eaec0a41d4264e2423bba0425c63e02fc2b22"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:4985303507dbc8947ba4785064c14e03"
  mutants: { caught: 5, total: 5 }
---

## Description

The drive and its process are moving together, but not settling. A poorly tuned
loop, noisy process signal, conflicting reset sequence, mechanical backlash, or
an application limit can make speed repeatedly overshoot its own center while
the controlled quantity repeatedly moves and remains materially away from
setpoint. The rule requires evidence in both places. Speed oscillation with a
stable process is useful tuning evidence but not this combined fault; process
oscillation behind a steady drive points somewhere else.

## Detection Logic

```text
settled      = false for startup_wait after engine start, then true

speed_mean   = MovingAverage(vfd_speed, evaluation_window)
speed_count  = MovingAverage(Change(vfd_speed > speed_mean), window)
               * count_scale
speed_mad    = MovingAverage(abs(vfd_speed - speed_mean), window)
ySpeedHunting = speed_count > max_crossings_per_window
             AND speed_mad > min_speed_mad
             AND settled

process_err   = vfd_process_value - vfd_process_sp
process_mean  = MovingAverage(process_err, evaluation_window)
process_count = MovingAverage(Change(process_err > process_mean), window)
                * count_scale
process_mae   = MovingAverage(abs(process_err), evaluation_window)
yProcessUnstable = process_count > max_crossings_per_window
                AND process_mae > pv_allowance_band
                AND settled

yFault = TrueDelay(ySpeedHunting AND yProcessUnstable, alarm_persistence)
```

Each Boolean `Change` pulse is converted to integer and then real before its
rolling average, as shown in the CXF graph.

Block graph (`graph.cxf.jsonld`):

![VFD-0004 block graph](diagram.svg)

Both diagnostics are immediate rolling subconditions; only their overlap is
delayed. Stable operation clears them by aging old pulses and deviations out of
the trailing windows. A fresh engine instance resets the rings, edge histories,
and persistence timer, and starts the wait again.

`windowsSettled` is a delay on a constant that is always true. It keeps both
diagnostics, and with them the alarm, false for two evaluation windows after engine
start, because averages over windows that are not yet full can look like hunting.
The earliest alarm is therefore 35 minutes after engine start.
`persistent_both_error_directions` asserts both expiry ticks: the wait ends at 1800 s
and the alarm follows at 2100 s. If a site makes `evaluation_window` longer and leaves
`startup_wait` as it is, the outputs come on while the averages are still part full,
and a short burst can be reported as hunting; nothing in this repository ties the two
values together.

In replays of swings of ±14 to ±15 % speed and 2.5 to 2.6 times the process band,
hunting with a period of 130 s to 4 minutes that was there from the start was reported
at minute 35. Slower swings barely reach seven crossings in a window: up to 268 s the
report came as much as 28 minutes later, and from 270 s on there was none. Hunting that
began within the first half hour was reported at most 35 minutes after it began, and
hunting that began later at most 20 minutes after, both for periods of 130 s to 4
minutes.

**An alarm can end while the hunt goes on.** After a load or setpoint step the
rolling mean needs up to a window to reach the new level. Until then the readings
stay on one side of it, few crossings are counted, and the alarm can end. These
figures come from replays of single steps during alarms on swings of ±10 to ±15 %
speed and 1.2 to 2.5 times `pv_allowance_band`, with periods of 130 s to 4 minutes.
They state the worst of several step speeds and of two engine versions:

- A speed that moves to a new level ended fewer than 1 % of the alarms up to
  8 points, 6 % at 10 points, 20 % at 12, 51 % at 15 and 87 % at 20, for up to
  28 minutes.
- A setpoint step that the process followed over 5 to 60 minutes ended 1 % at 0.6
  times the band, 8 % at 1.2 times, 21 % at twice, 63 % at 3 times and 86 % at 4
  times, for up to 45 minutes, and 71 minutes at 6 times.

The alarm came back by itself in every one of these replays. It can stay off when
the step leaves a lasting offset of 0.6 to 1.3 times the band: the average error of a
swing just above the band (1.2 times) can then fall to the band, although the hunt
goes on.

An alarm can also end with no step at all. At one reading per minute, a swing with a
period near 4 minutes is read at almost the same four points for a long time, and its
averages can read low. In replay, steady sine swings below about ±11 % speed or 2.1
times the band, with a period within 5 seconds of 4 minutes, lost the alarm for more
than 2 hours at a time, and at exactly 4 minutes some were never reported. Swings
within 10 % of a limit can do so at other periods too.

So an alarm that ends does not mean that the loop is repaired.

## Possible Diagnoses

1. PID gain too high or integral time too short for the driven system.
2. Noisy, quantized, or intermittently connected process sensor.
3. Conflicting control loops or reset sequences acting on the same drive.
4. Mechanical backlash, sticking damper/valve, unstable pump system, or rapidly
   changing system resistance.
5. A real load disturbance, staging event, or setpoint reset that the host did
   not exclude.
6. Drive current/torque/application limits interacting with the BAS loop.

## Energy Impact

EFFICIENCY_LOSS, MEDIUM confidence, QUALITATIVE_ONLY. The loss is application
dependent: extra fan or pump work, process energy that overshoots and is corrected,
and wear from continuous speed changes. Along a fixed system curve power goes with
the cube of speed, so a swing costs more on its way up than it saves on its way
down. The rule has no power point or application model, so it reports hunting duration rather
than an invented savings percentage.

## Emissions Impact

Scope 2, qualitative. Any avoidable motor and process energy is purchased
electricity. Convert measured incremental energy after diagnosis; the rolling
statistics themselves have no emissions factor.

## Deviations

- **Mean crossings substitute for literal direction reversals.** This is the
  verified VAV-0005 implementation: a periodic cycle produces two of either,
  while drift with ripple can differ. The parameter is therefore named
  `max_crossings_per_window`, not `minimum_reversals`.
- **The roadmap's 10% speed excursion becomes 5% MAD.** For a square wave,
  10 points peak-to-peak is +/-5 and has MAD 5. A 10-point peak-to-peak sine has
  MAD about 3.2, so waveform shape matters. Computed-statistic boundaries are
  bracketed in vectors rather than asserted on exact equality ticks.
- **The process lane is an adaptation, not NIST's two-sided CUSUM.** It counts
  crossings of process error around its rolling mean and independently requires
  mean absolute error from the true setpoint. This rejects stable offset but
  intentionally admits a one-sided oscillatory offset; the dedicated vector
  pins that broader behavior.
- **The same crossing limit is applied to both lanes.** NIST publishes no
  VFD-specific value of six. It is one adopted, jointly tuned concept and both
  strict comparisons use `> 6`.
- **`pv_allowance_band` has no portable default.** The executable 10.0 must be
  replaced in the loop's own units before deployment.
- **Event counts are tick-coupled.** A one-tick pulse has area equal to the
  tick interval that follows it; `count_scale = evaluation_window / dt` converts its
  moving average back to a count. Irregular ticks bias individual events.
- **The rule is made for one frame every 60 s.** With `count_scale = 900/dt` the
  arithmetic allows any fixed tick from 0.5 s to below 150 s. At most one crossing
  per tick is visible, so a count above six needs `dt < 900/6 = 150 s`, and at 150 s
  or slower the rule can never alarm. Below 0.44 s the average merges readings, the
  engine warns, and the count is off. Inside that range the verdict still depends on
  the tick, as the next two points show. The vectors exercise 60 s only.
- **Above 60 s, fast hunting is missed.** Replayed with sine and square swings of
  ±15 % speed and twice `pv_allowance_band`, with periods of 130 s to 250 s: at 60 s
  every period was reported, apart from the steady sine of 4 minutes described above.
  At 90 s the rule never reported 130 s, at 100 s neither 130 s nor 150 s, at 120 s
  nothing up to 200 s, and at 149 s none of them. Even at 60 s, swings of 2 minutes
  and faster can be missed.
- **Far below 60 s, noise counts as crossings.** While a slow signal passes its mean,
  noise carries it across several times. Replayed with a swing of 30 minutes, ±12 %
  speed and 2.5 times the band, which this rule is not meant to report, and random
  noise on both readings. At 60 s and 30 s it never alarmed, with noise up to 4 %
  speed and 0.4 times the band (standard deviation). At 5 s, half that noise made
  `yFault` true in 3 to 41 % of the frames, and at 1 s an eighth of it in 13 to 67 %.
- **Faster data become one reading a minute, not an average.** The average over a
  minute shrinks a fast swing. Replayed with a sine of ±14 % speed and twice the band:
  periods of 130 s to 170 s were reported from single readings and not from averages.
- **`count_scale` must match the tick.** At 5 s with 15 left in place, a square swing
  of 240 s is never reported. At 120 s with 15 left in place, one of 8 minutes is.
- **The graph waits after its own start, the host after every other return.**
  Averages over a window that is not yet full can turn a short burst into hunting,
  and the 5 minutes of persistence do not cover that. The first 1800 seconds are
  NO_EVAL both times, but the graph sees only engine start.
- **A settled average can still be off.** The averages rest on one reading per frame,
  so `speed_mad` can differ from that of the continuous signal: at 60 s frames by up
  to 20 % of the swing's amplitude for periods of 130 s to 4¼ minutes, and by up to
  10 % for periods of 4¼ to 5 minutes. For `process_mae` the figures are 38 % and
  25 %, the most for a swing that stays on one side of the setpoint. They were
  measured on sine and square swings; faster swings can be further off. Within that
  distance of the limit the verdict depends on the period, the phase and the engine
  version.
- **Moving averages are continuous-time integrals**, not sample statistics, and
  event history is half-open: an event exactly one window old has aged out.
- **Change-of-value and sub-tick blindness remain.** A wide COV deadband hides
  crossings; an even number of reversals between samples can return to the same
  observed value and disappear entirely.
- **Suppressions are instance-scoped.** VFD-0001 and VFD-0005 invalidate this
  drive's speed/automatic-loop premise. Their raw states should gate evaluation
  immediately; waiting for another rule's delayed alarm creates a race.
- No simulation FPR is claimed. The harness has neither a genuine VFD speed/PV/
  setpoint triplet nor a tick below 150 s.

## Notes

The diagnostic split is the investigation order. If only `ySpeedHunting` is
true, inspect speed command, feedback, limits, and mechanical response before
retuning the process loop. If only `yProcessUnstable` is true, the disturbance
or sensor is not being driven by measured VFD motion. When both are true, first
exclude a legitimate reset/load step, then compare their phase: process motion
leading speed suggests real load or noise; speed leading process suggests
tuning or actuator behavior.

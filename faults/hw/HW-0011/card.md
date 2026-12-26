---
schema: ocl/card/v1
kind: fault
derived_from: null
id: HW-0011
name: Hot-water temperature-control hunting
equipment: hw
status: verified
phase: 2
method: rule
severity: 3
category: EFFICIENCY_LOSS
confidence: MEDIUM
estimation_method: QUALITATIVE_ONLY
source:
  - "NIST, Automatically Detecting Faulty Regulation in HVAC Controls (2013), pp. 412 and 416-419 — oscillatory regulated/actuating variables, setpoint allowance, reset exclusions, and field-tuned parameters"
  - "LBNL Simulated Boiler Plant dataset inventory, PDF pp.4-8 — an explicitly faulted boiler-supply PI controller and one-minute HWS/setpoint/status/gas channels; no native normalized firing-rate percentage"
  - "Library precedent VFD-0004 — verified dual rolling-mean crossing-count plus rolling-deviation topology and its tick-coupled count contract"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [HW-0001, HW-0010, HW-0012]
playbooks: [hot-water-plant-faults]
operating_states: "one boiler, or one semantically continuous capacity-weighted aggregate, in settled normal automatic temperature control"
preconditions: "Use actual normalized firing feedback where available. A firing command or rated-input-normalized gas-power signal is a disclosed proxy; never average percentages across unequal boilers. Boiler stage identity and count must remain stable for both full evaluation windows. hws_temp and hws_temp_sp must be the same controlled loop/header in the same units, with a stable final active target. Exclude startup, purge/light-off, minimum-fire cycling that is normal for the appliance, setpoint reset, warm-up, lead/lag transfer, stage change, tuning tests, real load steps, and safety/current/fuel/demand/emissions limits, then restart the warm-up. The host must report NO_EVAL for the first two evaluation windows (60 min) after engine start and after every return to a valid state: a deviation is averaged around an average, so it rests on real readings only when both windows are full. The graph keeps its outputs false for startup_wait after engine start only. It cannot see a return to a valid state, so that wait is the host's, and its false outputs then mean NO_EVAL, not healthy. Use the exercised 60 s tick with the shipped count_scale of 30. At a different fixed tick, retune both count scales to evaluation_window / tick; irregular or change-of-value sampling invalidates the crossing counts. Firing-rate and temperature signals must be fresh, aligned, and resolved below the configured materiality bands."
points:
  - Firing_Rate_Sensor
  - Leaving_Hot_Water_Temperature_Sensor
  - Leaving_Hot_Water_Temperature_Setpoint
outputs:
  - name: yFault
    description: True after material firing-rate hunting and unstable temperature regulation overlap continuously for alarm_persistence
  - name: yFiringRateHunting
    description: Immediate diagnostic; true when rolling firing-rate mean crossings and rolling MAD both exceed their strict limits
  - name: yTemperatureUnstable
    description: Immediate diagnostic; true when temperature-error mean crossings and rolling MAE from setpoint both exceed their strict limits
params:
  initial_firing_above_mean:
    default: false
    unit: "1"
    description: Previous value of firingAboveMean.y used for the first sample.
    cxf: firingMeanCross.pre_u_start
  initial_temperature_above_mean:
    default: false
    unit: "1"
    description: Previous value of temperatureAboveMean.y used for the first sample.
    cxf: temperatureMeanCross.pre_u_start
  evaluation_window:
    default: 1800.0
    unit: s
    description: "ADOPTED_TUNABLE 30-minute hydronic evidence window. All six rolling means must change together, and startup_wait with them."
    cxf: [muFiring.delta, firingCrossRate.delta, firingMad.delta, muTemperatureError.delta, temperatureCrossRate.delta, temperatureMae.delta]
  startup_wait:
    default: 3600.0
    unit: s
    description: "DERIVED as 2 × evaluation_window. Keeps yFault and both diagnostics false after engine start, until the averages rest on full windows. Re-set it whenever evaluation_window changes; it is not a tunable of its own."
    cxf: windowsSettled.delayTime
  max_crossings_per_window:
    default: 6.0
    unit: "1"
    description: "ADOPTED_TUNABLE strict maximum for both lanes. Six clears and seven faults; one physical cycle normally contributes two mean crossings."
    cxf: [firingCrossHigh.t, temperatureCrossHigh.t]
  min_firing_rate_mad:
    default: 7.5
    unit: "%"
    description: "ADOPTED_TUNABLE rolling mean absolute firing-rate deviation in percentage points. For a square wave only, 7.5 MAD points correspond to the brief's 15-point peak-to-peak excursion."
    cxf: firingAmplitudeHigh.t
  temperature_allowance:
    default: 1.5
    unit: K
    description: "ADOPTED_TUNABLE strict rolling mean absolute temperature error from setpoint, not an instantaneous +/-1.5 K band."
    cxf: temperatureBandHigh.t
  count_scale:
    default: 30.0
    unit: "1"
    description: "DERIVED as evaluation_window / fixed tick = 1800/60. Both event-count multipliers must be retuned together whenever window or cadence changes."
    cxf: [firingCrossCount.k, temperatureCrossCount.k]
  alarm_persistence:
    default: 300.0
    unit: s
    description: "ADOPTED_TUNABLE five-minute continuous overlap after the already 30-minute rolling evidence."
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: Boiler modulation, hot-water temperature control, distribution, and burner/staging wear
  savings_range: "Context-dependent; oscillation can add fuel, distribution loss, purge/cycling loss, and mechanical wear"
  climate_sensitivity: heating-dominant
  runtime_estimation: "QUALITATIVE_ONLY. Instability hours do not determine avoidable fuel without a measured counterfactual and aligned fuel/load data."
emissions:
  scope: "1"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:12b67e2abf2793908c7eb654594ecae0a2a517769526235eb40d11867eaa806f"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:9c8845b02297261eaae7dbae39e723ec"
  mutants: { caught: 13, total: 13 }
---

## Description

This rule looks for a plant that is repeatedly moving its heat input and its
controlled water temperature without settling. It requires both actuator-side
and process-side evidence, rejecting harmless modulation with stable water and
temperature disturbance behind a steady burner. The two diagnostic outputs
show which half is present before the combined finding matures.

## Detection Logic

`persistent_both_error_directions` asserts two expiry ticks: the start-up wait ends at 3600 s, and the alarm follows at 3900 s.

```text
settled      = false for startup_wait after engine start, then true

firing_mean  = MovingAverage(boiler_firing_rate, evaluation_window)
firing_count = MovingAverage(Change(boiler_firing_rate > firing_mean), window)
               * count_scale
firing_mad   = MovingAverage(abs(boiler_firing_rate - firing_mean), window)
yFiringRateHunting = firing_count > max_crossings_per_window
                   AND firing_mad > min_firing_rate_mad
                   AND settled

temperature_error = hws_temp - hws_temp_sp
temperature_mean  = MovingAverage(temperature_error, evaluation_window)
temperature_count = MovingAverage(Change(temperature_error > temperature_mean), window)
                    * count_scale
temperature_mae   = MovingAverage(abs(temperature_error), window)
yTemperatureUnstable = temperature_count > max_crossings_per_window
                     AND temperature_mae > temperature_allowance
                     AND settled

yFault = TrueDelay(yFiringRateHunting AND yTemperatureUnstable,
                   alarm_persistence)
```

Block graph (`graph.cxf.jsonld`):

![HW-0011 block graph](diagram.svg)

Each `Change` pulse is converted Boolean -> Integer -> Real before its moving
average. `count_scale` converts a one-tick pulse area back to an event count.
Diagnostics age out with their trailing windows; the final delay drops on the
tick either diagnostic clears and uses `delayOnInit=true`.

`windowsSettled` is a delay on a constant that is always true. It keeps both
diagnostics, and with them the alarm, false for two evaluation windows after engine
start, because averages over windows that are not yet full can look like hunting.
The earliest alarm is therefore 65 minutes after engine start. If a site makes
`evaluation_window` longer and leaves `startup_wait` as it is, the outputs come on
while the averages are still part full, and a short burst can be reported as hunting;
nothing in this repository ties the two values together.

In replays of swings of ±15 to ±21 points and ±3 to ±4 K, hunting with a period of 3
to 8.5 minutes that was there from the start was reported at minute 65. Slower swings
barely reach seven crossings in a window: up to 8.8 minutes the report came as much as
3 hours later, and from 8.9 minutes on there was none. Hunting that began within the
first hour was reported at most 65 minutes after it began, and hunting that began
later at most 35 minutes after, both for periods of 3 to 8 minutes.

**An alarm can end while the hunt goes on.** After a load or setpoint step the
rolling mean needs up to a window to reach the new level. Until then the readings
stay on one side of it, few crossings are counted, and the alarm can end. These
figures come from replays of single steps during alarms on swings of ±15 to ±20
points and ±1.8 to ±4 K with periods of 3 to 8 minutes. They state the worst of
several step speeds and of two engine versions:

- A firing rate that moves to a new level ended no alarm up to 12 points, 11 % of
  them at 18 points, 47 % at 25 and 66 % at 30, for up to 43 minutes.
- A setpoint step that the water followed over 5 to 60 minutes ended about
  1 % at 1 K, 6 % at 2 K, 24 % at 4 K, 50 % at 6 K and 81 % at 10 K, for up to
  65 minutes at 6 K and 95 minutes at 10 K.

The alarm came back by itself in every one of these replays. It can stay off when
the step leaves a lasting offset of about 1 to 2 K: the average error of a swing
just above the limit (±1.8 K) can then fall to the limit, although the hunt goes on.

An alarm can also end with no step at all. At one reading per minute, a swing with a
period near 4 minutes is read at almost the same four points for a long time, and its
averages can read low. In replay, steady sine swings below about ±15 points or ±3.1 K,
with a period within 5 seconds of 4 minutes, lost the alarm for more than 2 hours at
a time, and at exactly 4 minutes some were never reported. Swings within 10 % of a
limit can do so at other periods too.

So an alarm that ends does not mean that the loop is repaired.

## Possible Diagnoses

1. Temperature-loop gain too high or integral time too short for plant delay.
2. Burner minimum-fire limit interacting with plant load or stage sequencing.
3. Noisy, quantized, biased, poorly placed, or intermittently stale HWS sensor.
4. Competing header, boiler-local, mixing-valve, and supervisory controllers.
5. Lead/lag transfers or an invalid aggregate firing signal admitted by host.
6. A real load/setpoint transition or safety/application limit not excluded.

## Energy Impact

The finding is qualitative. Hunting can add fuel and distribution loss through
overshoot, increase purge/light-off loss if modulation becomes cycling, and add
wear. The rule carries neither fuel nor useful-load data and cannot assign a
savings percentage from its rolling statistics.

## Emissions Impact

Scope-1 emissions may rise when hunting increases boiler fuel use, purge, or
light-off loss. The graph has no fuel channel, so it cannot quantify that change
or claim a portable emissions benefit.

## Deviations

- Mean crossings replace literal direction reversals, following VFD-0004 and
  VAV-0005. Periodic cycles normally produce two of either, but drift with
  ripple can differ; parameter names state the implemented statistic.
- The brief's 15-point excursion becomes 7.5 MAD points only for a square wave.
  A sine requires about 23.6 points peak-to-peak to reach MAD 7.5.
- `temperature_allowance` is rolling MAE, not repeated instantaneous exits
  from a +/-1.5 K band. A +/-1.5 K square is equality-clear; a sinusoid needs
  amplitude above about 2.36 K. The mean-crossing lane intentionally admits a
  one-sided oscillatory offset, pinned in vectors.
- This is an application of NIST regulation concepts, not its two-sided CUSUM.
- Event counts are tick-coupled. At 1800 s the pinned moving average retains
  the full window at 0.5 s history resolution; denser ticks can coalesce.
  Six crossings in a full window are clear. At most one crossing per tick
  is visible, so exceeding six needs `dt < 300 s` at the default window.
  The vectors exercise 60 s; sub-tick reversals can be missed.
- A `count_scale` that is slightly too low does not show at 60 s frames. Counts over
  a full window are whole numbers there, so 26 to 29 give the same verdicts as 30,
  and the vectors cannot tell them apart. They catch 25, which reads seven
  crossings as 5.8.
- Averages over a window that is not yet full can turn a short burst into hunting.
  The graph waits out two windows after engine start. After an excluded
  discontinuity the wait is the host's, whatever the raw outputs say.
- A settled average can still be off. The averages rest on one reading per frame, so
  `firing_mad` can differ from that of the continuous signal: at 60 s frames by up to
  7 % of the swing's amplitude for periods of 4¼ to 10 minutes, and by up to 16 % for
  periods of 2.5 to 4¼ minutes. For `temperature_mae` the figures are 23 % and 36 %,
  the most for a swing that stays on one side of the setpoint. They were measured on
  sine and square swings; faster swings can be further off. Within that distance of
  the limit the verdict depends on the period, the phase and the engine version.
- No simulation FPR/TPR is claimed. EnergyPlus lacks realistic burner PI
  dynamics and no local LBNL dataset copy was available for a faithful replay.

## Notes

If only `yFiringRateHunting` is true, inspect modulation feedback, burner
limits, and staging before retuning. If only `yTemperatureUnstable` is true,
look for a sensor, load, flow, or competing controller. When both are true,
first prove the host did not admit a legitimate transition.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
proxy vs measured firing; stage change mid-window; checkpoint vs re-prime;
irregular tick.

**Evidence.** Firing rate is actual feedback where available; a
command/gas-power proxy is disclosed at binding; never average percentages
across unequal boilers. Stage identity/count stable for
both full windows.
Tick/count-scales commissioned as a pair (60 s shipped); irregular sampling
invalidates counts.

**State.** NO_EVAL for the first two evaluation windows (60 min) after engine
start and after every valid-state entry (priming). The graph covers engine start
only: a host that keeps the engine running through an excluded state times the
wait itself. Every excluded state (startup, purge, minimum-fire
cycling, reset, warm-up, lead/lag transfer, stage change, tuning, load step,
safety limits) restarts the warm-up per the card; a valid gap-free checkpoint
restores without re-priming, invalid gaps/rebinding re-prime.

**Verdict.** FAULT only settled automatic control on a stable stage identity
with both windows fully primed.

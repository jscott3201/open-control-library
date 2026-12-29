---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0016
name: Simultaneous heating and cooling
equipment: ahu
status: verified
phase: 1
method: rule
severity: 2
category: CRITICAL_WASTE
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §9, AHU-0016"
  - "PNNL-27338 retuning measures (EEM-38)"
g36: null
clusters: [CLU-01]
suppresses: []
suppressed_by: []
related: [AHU-0004, AHU-0020, AHU-0025]
playbooks: [simultaneous-hc]
operating_states: all
preconditions: "Supply fan proven running. Do not bind the rule to a unit that heats and cools at the same time by design, such as one with a hot and a cold deck. Four states can open both valves on a healthy unit: freeze protection, valve exercise, commissioning tests, and cooling with reheat to dry the air. While one of them is active the verdict is NO_EVAL. The host must not infer any of them from the two valve commands, because the fault looks the same, nor reheat from humidity. For each state the host decides in this order. (1) Commissioning records once whether the unit has the function. A function that the unit does not have never blocks the rule; if this is not known, treat the state as one that cannot be read. (2) If the state can be read, or a schedule gives its times, use that; with a schedule in place, no entry means that it is not active. (3) Freeze protection that cannot be read is possible only in cold weather. The verdict is NO_EVAL while outdoor air is at or below a limit that the site enters, and until a hold time that the site enters has passed since the last reading at or below that limit; then the rule is judged again. The host needs an outdoor air reading for this, which is not an input of the graph. In a gap in the readings shorter than 15 minutes, after a reading at least 3 °C above the limit, the host goes on as before. In any other gap the verdict is NO_EVAL, and after it, or after a restart of the host, the hold time counts from the first good reading. Without the limit or the hold time, the verdict is NO_EVAL throughout. A protection that stays on until somebody resets it while the fan runs must be readable; if it is not, the verdict is NO_EVAL throughout. (4) Reheat to dry the air that cannot be read is NO_EVAL throughout, and so is a valve exercise with neither a status nor a schedule. A commissioning test is left out where the people who run it log it; a missing log does not block the rule. Host gates evaluation; when any gate is unmet, the verdict is NO_EVAL, not healthy."
points:
  - Valve_Position_Command__Heating_Valve
  - Valve_Position_Command__Cooling_Valve
outputs:
  - name: yFault
    description: True while both valves have been open beyond their thresholds for at least alarm_delay
params:
  htg_vlv_threshold:
    default: 5.0
    unit: "%"
    description: Minimum heating valve position considered open
    cxf: htgThr.t
  clg_vlv_threshold:
    default: 5.0
    unit: "%"
    description: Minimum cooling valve position considered open
    cxf: clgThr.t
  alarm_delay:
    default: 900.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: AHU heating + cooling energy
  savings_range: 10-30% of AHU thermal energy (PNNL-27338)
  climate_sensitivity: both
  runtime_estimation: "waste_kw = htg_vlv_cmd/100 × ahu_htg_capacity_kw + clg_vlv_cmd/100 × ahu_clg_capacity_kw"
emissions:
  scope: "1+2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:6178acd87dbc5ff9e5df103dc8b20f95f96630020c857c31c65a3ae3713fd9dc"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:d6f1d086788964d353821d679d0fc7dc"
  mutants: { caught: 3, total: 3 }
---

## Description

The heating coil valve and cooling coil valve are both commanded open beyond
their respective thresholds at the same time. The air stream is being heated
and then cooled (or vice versa) — energy is simultaneously added and removed
with no occupant benefit, so the entire overlap is waste. One of the most
common and highest-impact faults in commercial buildings; the trigger rule for
cluster CLU-01.

## Detection Logic

```
yFault = (htg_vlv_cmd > htg_vlv_threshold)
     AND (clg_vlv_cmd > clg_vlv_threshold)
     sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0016 block graph](diagram.svg)

`TrueDelay` implements the alarm persistence: `yFault` asserts only after the
combined condition has held continuously for `alarm_delay` seconds, and any
interruption restarts the timer. The comparison is strict (`>`), so a valve
sitting exactly at its threshold does not count as open. `persist` sets
`delayOnInit = true` so a condition already present at engine start still
waits out the full delay (engine-verified: the Modelica default of `false`
passes an initially-true input through immediately, which would fire the alarm
on the first tick after a controller restart).

## Possible Diagnoses

1. Control sequence error — heating and cooling loops fighting (missing
   interlock or overlapping deadbands)
2. Poorly tuned PID loops with overlapping deadbands
3. An override that holds one valve command open while the other loop answers it
   (AHU-0027 finds the flag itself)
4. A commissioning test that nobody logged. Nothing is wrong. Ask whether a test was
   running before a repair is ordered

A stuck valve and a wrongly wired one are not on this list. This rule reads the two
commands, so a valve that passes water at a command of 0% is invisible here. AHU-0014
sees it at the cooling coil and AHU-0015 at the heating coil, by the temperature
change across a coil commanded shut, but only while the other coil is idle or with
sensors around that coil. When the other coil makes up for the leak, stroke the valve
([stuck-actuator](../../../playbooks/stuck-actuator.md)). AHU-0020 compares command
with position.

## Energy Impact

CRITICAL_WASTE, PROXY_ESTIMATION. The rule reads two valve commands
and no heat, so the waste is an estimate from the commands and the design capacities,
which the host supplies:
`waste_kw = htg_vlv_cmd/100 × ahu_htg_capacity_kw + clg_vlv_cmd/100 ×
ahu_clg_capacity_kw`. It takes the heat of each coil to follow its command in
proportion. Savings range 10–30% of AHU thermal energy (PNNL-27338,
EEM-38). Present in the majority of buildings; wastes energy in all seasons.

Confidence is MEDIUM because a commissioning test that nobody logged can hold both valves
open on a healthy unit, and the rule judges it: a missing log does not block the rule
(preconditions). So ask whether a test was running before a repair is ordered.

## Emissions Impact

Scope 1 + 2 (gas heating waste + electric cooling waste), PROXY_EMISSIONS.
Typical range 2,000–15,000 kg CO₂e/yr. Avoided-emissions
basis: marginal operating emissions rate (MOER).

## Deviations

- **The estimate is a proxy
  ([#504](https://github.com/jscott3201/open-control-library/issues/504)).** This card
  said DIRECT_MEASUREMENT and DIRECT_EMISSIONS before. No point of this rule measures
  power or heat: it reads two valve commands, so it now says PROXY_ESTIMATION and
  PROXY_EMISSIONS.
- The `both_open` windows leave the 900 s expiry tick unasserted. A delay of
  930 s instead of 900 s therefore passes these vectors.
- The excluded states (freeze protection, valve exercise, commissioning tests,
  cooling with reheat) are a library addition
  ([#365](https://github.com/jscott3201/open-control-library/issues/365)), the
  same as on FCU-0007. The reference has none. Freeze protection and cooling with
  reheat both raise this alarm after 15 minutes on a unit that works as designed.
- The reference accepts "equipment in occupied mode or fan running". This card asks
  for a supply fan proven running
  ([#365](https://github.com/jscott3201/open-control-library/issues/365)). A freeze
  protection that stops the fan and opens both valves then needs no status point. Two
  valves open with the fan off are not judged.
- The 15 minutes and the 3 °C for a gap in the outdoor readings are choices of the
  library. A protection that begins in a gap needs the 15 minutes of `alarm_delay` before
  it alarms, so a shorter gap ends first. The 3 °C cover outdoor air that falls below the
  limit and comes back within the gap.
- The precondition is declared in frontmatter for host enforcement rather than encoded
  in the block graph. The CXF computes the pure fault condition; gating its
  evaluation (and the NO_EVAL verdict when data is bad or the unit is off) is
  the host's responsibility, matching the open-control engine's status-blind
  design.
- Threshold comparisons use zero hysteresis (`h = 0` on both
  `GreaterThreshold` blocks), like the reference. If command signals chatter
  around the threshold in practice, set `h` per site rather than raising `t`.
- `persist.delayOnInit = true` (Modelica/CDL default is `false`). The
  reference is silent on startup behavior; we require the persistence window
  even when the condition pre-exists at load, to avoid instant alarms after
  controller restarts.

## Notes

Fix the trigger first: resolving this rule typically clears the CLU-01 member
faults (mode mismatch, lockout issues) within 24–48 hours. Remote fix succeeds
~70% of the time (interlock/deadband/override corrections) at $0 cost.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only).

**What the site needs.** Settle these at commissioning. They decide whether this rule
can give a verdict on the unit at all.

- Supply fan: proof that it runs. Without it the rule stays silent.
- Freeze protection: not on the unit, or a point that reports it, or a limit, a hold
  time and a good outdoor air temperature, which this rule needs for nothing else. One
  that stays on until somebody resets it while the fan runs needs the point. A stage
  that stops the fan needs nothing here, because the rule is not judged then, such as
  the third stage of Guideline 36 (§5.16.12.3 in the 2018 edition). An earlier stage,
  with the fan still running, does.
- Reheat to dry the air: not on the unit, or a point that reports it. Otherwise the rule
  stays silent on this unit for good.
- Valve exercise: not on the unit, or a point that reports it, or its schedule. Otherwise
  the rule stays silent for good.
- Commissioning tests: a log. Without one the rule is still judged, and a test that holds
  both valves open for 15 minutes alarms. The people who test will know it.

**Limit and hold time.** Both are the site's own, and the library gives no value. The
limit is the highest outdoor temperature at which this unit's freeze protection can act,
plus the error of the outdoor sensor that the host reads. The hold time covers how long
the protection can go on after the cold; one that is too short brings the false alarm
back. It counts from the last reading at or below the limit.

**Missing outdoor readings.** In a gap shorter than 15 minutes the host goes on as before,
if the last reading was at least 3 °C above the limit. In any other gap the outdoor air
may have crossed the limit unseen, and a protection that began then may still be active.
The verdict is then NO_EVAL, and the hold time counts from the first good reading. A
restart of the host is such a gap. On a site that loses readings more often than the hold
time, this hides a fault in weather up to 3 °C above the limit, and gaps of 15 minutes or
more hide it in any weather.

**State.** While an excluded state is active or possible, the verdict is withheld and
persistence is discarded. When it ends the full delay runs again, so valves that stay
open together afterwards alarm 15 minutes later. A state that never ends hides this
fault: a drying mode held on by a failed humidity sensor, or a freeze protection that
stays on with the fan running. So does an outdoor sensor that has failed low, on a unit
whose freeze protection cannot be read.

**Verdict.** Any gate unmet → NO_EVAL. Show with it which state or fact is the reason,
for example "freeze protection status not readable" or "no freeze limit entered". A
reason that does not go away tells the site what is missing, and one that does not fit
the weather or the mode points to a failed sensor.

---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0003
name: Mixed air temperature too high
equipment: ahu
status: verified
phase: 1
method: rule
severity: 3
category: COMFORT_ENERGY
confidence: LOW
estimation_method: QUALITATIVE_ONLY
source:
  - "HVAC FDD Reference v1.0 §9, AHU-0003"
  - "G36 §5.16.14 FC#3"
  - "PNNL-25985 (EEM-01, sensor recalibration)"
  - "Bushby et al. 2001 (NIST/CEC PIER Project 2.3, APAR rules 26/27 — earliest form of this envelope test)"
g36: "§5.16.14 FC#3"
clusters: [CLU-09]
suppresses: []
suppressed_by: []
related: [AHU-0002, AHU-0028]
playbooks: [sensor-drift]
operating_states: "OS 1-5"
preconditions: "Supply fan running — MAT means nothing in still air. The host must not evaluate during coil freeze-protection or within a few minutes of an economizer mode transition, when MAT lags the mixture it is supposed to report. When a gate is unmet the verdict is NO_EVAL, not healthy."
points:
  - Outside_Air_Temperature_Sensor
  - Return_Air_Temperature_Sensor
  - Mixed_Air_Temperature_Sensor
outputs:
  - name: yFault
    description: True while MAT has stayed more than mat_tolerance above max(oat, rat) for at least alarm_delay
params:
  mat_tolerance:
    default: 2.0
    unit: "°C"
    description: "Combined sensor accuracy allowance; MAT may sit this far above the upper envelope bound before it counts as a fault. The 2.0 degC default is the reference ch.9 card's own eps_MAT (4 degF); G36-2018 Table 5.16.14.5 publishes eps_MAT = 3 degC — retune to 3.0 for strict G36 conformance"
    cxf: gapBig.t
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (30 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: AHU temperature sensing
  savings_range: "sensor-dependent; 0-5% site if causing downstream faults (PNNL-25985)"
  climate_sensitivity: neutral
  runtime_estimation: "none — a mis-read MAT burns nothing by itself; the cost is the economizer and mixing errors it induces, which the affected rules account for"
emissions:
  scope: "1|2"
  method: QUALITATIVE_EMISSIONS
validation:
  - kind: simulation_tpr
    harness: simharness/v1
    date: 2026-08-18
    fleet: "TPR: +/-3 degC OAT bias injected into replay inputs (faulted-sensor-as-seen-by-FDD), B2B OfficeMedium-4004 July week, 3 VAV loops; failures = missed detections; baseline-confounded rules excluded from attribution"
    scenarios: 3
    failures: 1
    notes: "-3 degC direction: detected 2/3 loops; correctly silent at +3"
  - kind: simulation_fpr
    harness: simharness/v1
    date: 2026-08-18
    fleet: "B2B OfficeMedium x8 ASHRAE climate zones (1-8), one July + one January week, 3 VAV loops each, host-gated (fan + OS)"
    scenarios: 48
    failures: 0
verified:
  content_id: "oce:canon1:89c71391f8a4d4d5bacf529a956a42dc197205f76e8ee849c38d02ff71c51888"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:055562204dfc387650aae1ea66bc2343"
  mutants: { caught: 3, total: 3 }
---

## Description

Mixed air is a blend of outdoor and return air, so it cannot be warmer than
both streams. When MAT reads more than combined sensor accuracy above the
warmer of OAT and RAT, the reading is impossible and something is wrong with
the measurement or the sensor's surroundings: a sensor out of calibration, or
one mounted where sunlight or a warm surface reaches it instead of the mixed
stream.

This is G36 §5.16.14 FC#3, the high half of the mixed-air envelope check.
AHU-0002 is its mirror on the low side; both sit in cluster CLU-09 (Sensor
Integrity Failure), whose registered trigger is SYS-0005. AHU-0028 is a member
that tests both sides of the envelope. The cluster lists roughly 15% prevalence
for sensor issues generally.

## Detection Logic

```
yFault = mat > max(oat, rat) + mat_tolerance,
         sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0003 block graph](diagram.svg)

`Max` rather than a fixed RAT-above-OAT assumption, because which stream is
warmer flips with the season. The threshold comparison is strict, so a MAT
sitting exactly 2.0 °C above the bound is healthy and 2.1 °C above is not.
`persist` requires 30 minutes of continuous violation — a MAT that spikes and
recovers during a damper stroke never alarms, and any interruption restarts the
timer — while recovery is immediate on the tick MAT drops back inside the
bound. Nothing below the envelope can trip this rule: a MAT 4 °C under both
sources violates the same physics and reads healthy here, because that case is
AHU-0002's.

## Possible Diagnoses

1. MAT sensor out of calibration, reading high
2. OAT sensor out of calibration, reading low
3. RAT sensor out of calibration, reading low
4. Solar gain at the MAT sensor location — the sensor sees radiant heat or a
   sun-struck duct wall rather than the mixed stream

## Energy Impact

COMFORT_ENERGY, QUALITATIVE_ONLY. A mis-read temperature costs
nothing directly; the cost is downstream. A MAT biased high reads as excess
heat in the mixture, so the mixed-air loop pulls in more outdoor air than the
mixture needs and the coil downstream pays for the difference — preheat in
winter, mechanical cooling in summer. PNNL-25985 EEM-01 (sensor recalibration)
puts the recoverable range at 0–5% of site energy across a whole sensor
population, sensor-dependent and climate-neutral. Prevalence ~15% of buildings
have sensor faults.

Confidence is LOW because three sensors contradict each other and the rule cannot say
which one is wrong. Before a repair, compare each of them with a reference reading on
site, and look for sun or a warm surface at the MAT sensor.

## Emissions Impact

QUALITATIVE_EMISSIONS; no direct emissions. Scope is `1|2`
because it depends on which subsystem the bad reading distorts: excess outdoor
air paid for at the preheat coil lands in Scope 1 (on-site combustion), the
same excess paid for at the cooling coil lands in Scope 2 (purchased
electricity). The same drifted sensor can do both in different seasons, so no
single scope is correct year-round. Avoided-emissions basis: N/A.

## Deviations

- **Single combined tolerance instead of G36's per-sensor error bands.** G36's
  precise form is `MAT_AVG − eps_MAT > max[(RAT_AVG + eps_RAT), (OAT_AVG +
  eps_OAT)]`; the HVAC FDD Reference collapses that to one `eps_MAT` applied
  once and this card inherits the simplification. At the default of 2.0 °C the
  combined band is narrower than the guideline's allowances added up (4 °C, or
  6 °C on the outdoor side with a global outdoor air sensor). The rule therefore
  fires at a smaller error and gives more false alarms. The G36 form would need
  three parameters and an offset block on each sensor path ahead of the `Max`.
- **Instantaneous samples instead of averaged signals.** G36 compares
  time-averaged temperatures; this rule compares raw samples and leans on the
  30-minute `persist` delay to reject noise. The two are not equivalent —
  averaging tolerates a signal that crosses the bound repeatedly while its mean
  stays outside, whereas persistence resets on every tick inside the envelope
  and can hide an oscillating MAT indefinitely. Steady drift, the fault this
  rule is for, reads the same either way.
- **Bound comparison rewritten as gap comparison.** `mat − max > tol ⟺
  mat > max + tol`, algebraically identical, but it keeps `mat_tolerance` a
  single positive `set_param` value. Matches AHU-0002 and AHU-0028 spelling
  for spelling.
- **Strict inequality at the threshold.** `GreaterThreshold` is `u > t`, so a
  sensor sitting precisely at its rated accuracy stays off the alarm list; the
  inclusive mutant shows the difference by negating a strict less-than test.
- **Shown beside AHU-0028, not suppressed by it.** AHU-0028 tests both sides of
  the same envelope with a shorter delay. An alarm there does not make this rule
  unreliable, because both report the same contradiction; suppression would only
  hide that the reading is on the high side. CLU-09 records membership.
- **Operating states and preconditions are frontmatter, not graph.** Freeze
  protection and the minutes after an economizer mode change are periods when
  MAT legitimately disagrees with the steady-state mixture; all of it is
  host-enforced, per the library's stance.
- `persist.delayOnInit = true` (Modelica/CDL default is `false`): a violation
  already present at load waits out the full 30 minutes rather than alarming on
  the first tick after a controller restart.
- Severity 3 (warning) comes from the reference's chapter 9 card, its only
  severity statement for this fault — the §5.8.1 index carries no severity
  column.

## Notes

The rule finds a contradiction between three sensors; it cannot say which one is
lying. Direction narrows the list — a high MAT means MAT reads high or one of its
bounds reads low — and solar gain earns a place on this side only: a sun-struck
sensor reads high, never low. Step 1 "Verify the fault" of the
[sensor-drift](../../../playbooks/sensor-drift.md) playbook resolves the
ambiguity one sensor at a time; the playbook prices recalibration or replacement
at $50–$200 per sensor, and relocating a MAT probe out of a sunlit spot fixes
what recalibration cannot.

AHU-0028 and this rule describe one event. At the shipped values AHU-0028 alarms
first, after 15 minutes. If MAT stays above the envelope for 30, this rule adds the
direction: the high side. A host may group the two as one finding.
[#356](https://github.com/jscott3201/open-control-library/issues/356) plans a
wider band and five-minute means for AHU-0002 and AHU-0003. A small deviation,
beyond the 2.0 °C of AHU-0028 but inside the wider band, will then show AHU-0028
alone, without a direction.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
unknown mode/fan/freeze states; sensor identity/location.

**Evidence.** Mirror of AHU-0002 on the high side: commissioned oat/rat/mat
identities, locations and uncertainties; fan and freeze states from
sequence/proof, not from the readings.

**State.** Eligibility loss (gate or invalid/stale samples) withholds the
verdict and discards persistence; the full delay re-runs on resumption.
Rebinding starts a new instance; state is never carried across. While a sensor
rule marks this unit's oat, rat or mat `invalid_while_active`, that point is
invalid here and the verdict is withheld. For a mark of `ambiguous`, the card of
that rule says what a host does; with SYS-0005 this verdict is NO_EVAL. An
AHU-0028 alarm is neither: this rule keeps its timer and its verdict beside it,
and needs no AHU-0028 instance to be evaluated.

**Verdict.** FAULT only from an eligible evaluation; unknown gate → NO_EVAL.

---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0002
name: Mixed air temperature too low
equipment: ahu
status: verified
phase: 1
method: rule
severity: 3
category: COMFORT_ENERGY
confidence: LOW
estimation_method: QUALITATIVE_ONLY
source:
  - "HVAC FDD Reference v1.0 §9, AHU-0002"
  - "G36 §5.16.14 FC#2"
  - "PNNL-25985 (EEM-01, sensor recalibration)"
  - "Bushby et al. 2001 (NIST/CEC PIER Project 2.3, APAR rules 26/27 — earliest form of this envelope test)"
g36: "§5.16.14 FC#2"
clusters: [CLU-09]
suppresses: []
suppressed_by: []
related: [AHU-0003, AHU-0028]
playbooks: [sensor-drift]
operating_states: "OS 1-5"
preconditions: "Supply fan running — MAT means nothing in still air. The host must not evaluate during coil freeze-protection or within a few minutes of an economizer mode transition, when MAT lags the mixture it is supposed to report. When a gate is unmet the verdict is NO_EVAL, not healthy."
points:
  - Outside_Air_Temperature_Sensor
  - Return_Air_Temperature_Sensor
  - Mixed_Air_Temperature_Sensor
outputs:
  - name: yFault
    description: True while MAT has stayed more than mat_tolerance below min(oat, rat) for at least alarm_delay
params:
  mat_tolerance:
    default: 2.0
    unit: "°C"
    description: "Combined sensor accuracy allowance; MAT may sit this far below the lower envelope bound before it counts as a fault. The 2.0 degC default is the reference ch.9 card's own eps_MAT (4 degF); G36-2018 Table 5.16.14.5 publishes eps_MAT = 3 degC — retune to 3.0 for strict G36 conformance"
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
    failures: 0
    notes: "+3 degC direction: detected 3/3 loops (~5-28 h); correctly silent at -3"
  - kind: simulation_fpr
    harness: simharness/v1
    date: 2026-08-18
    fleet: "B2B OfficeMedium x8 ASHRAE climate zones (1-8), one July + one January week, 3 VAV loops each, host-gated (fan + OS)"
    scenarios: 48
    failures: 0
verified:
  content_id: "oce:canon1:7f43e361c55bb3725441098315d074a1a755278a9078dfb822dc0a3cad290d9e"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:bc5f7a494c153f3f7e8d947d9001d41f"
  mutants: { caught: 3, total: 3 }
---

## Description

Mixed air is a blend of outdoor and return air, so it cannot be colder than
both streams. When MAT reads more than combined sensor accuracy below the
colder of OAT and RAT, the reading is impossible and a measurement is wrong.
Poorly mixed air is not the reason: outdoor air that reaches the MAT sensor
unmixed is still no colder than outdoor air, so it stays inside the envelope.

This is G36 §5.16.14 FC#2, the low half of the mixed-air envelope check.
AHU-0003 is its mirror on the high side; both sit in cluster CLU-09 (Sensor
Integrity Failure), whose registered trigger is SYS-0005. AHU-0028 is a member
that tests both sides of the envelope. The cluster lists roughly 15% prevalence
for sensor issues generally.

## Detection Logic

```
yFault = mat < min(oat, rat) − mat_tolerance,
         sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0002 block graph](diagram.svg)

`Min` rather than a fixed OAT-below-RAT assumption, because which stream is
colder flips with the season. The threshold comparison is strict, so a MAT
sitting exactly 2.0 °C below the bound is healthy and 2.1 °C below is not.
`persist` requires 30 minutes of continuous violation — a MAT that dips out and
recovers during a damper stroke never alarms, and any interruption restarts the
timer — while recovery is immediate on the tick MAT climbs back inside the
bound. Nothing above the envelope can trip this rule: a MAT 4 °C above both
sources violates the same physics and reads healthy here, because that case is
AHU-0003's.

## Possible Diagnoses

1. MAT sensor out of calibration, reading low
2. OAT sensor out of calibration, reading high
3. RAT sensor out of calibration, reading high

## Energy Impact

COMFORT_ENERGY, QUALITATIVE_ONLY. A mis-read temperature costs
nothing directly; the cost is downstream. A MAT biased low reads as excess cold
in the mixture, so the mixed-air loop closes outdoor air below what the mixture
needs — giving up free cooling in mild weather — and can call for preheat that
nothing requires. PNNL-25985 EEM-01 (sensor recalibration) puts the recoverable
range at 0–5% of site energy across a whole sensor population, sensor-dependent
and climate-neutral. Prevalence ~15% of buildings have sensor faults.

Confidence is LOW because three sensors contradict each other and the rule cannot say
which one is wrong. Before a repair, compare each of them with a reference reading on
site.

## Emissions Impact

QUALITATIVE_EMISSIONS; no direct emissions. Scope is `1|2`
because it depends on which subsystem the bad reading distorts: unnecessary
preheat lands in Scope 1 (on-site combustion), a disabled economizer calling
for mechanical cooling lands in Scope 2 (purchased electricity). The same
drifted sensor can do both in different seasons, so no single scope is correct
year-round. Avoided-emissions basis: N/A.

## Deviations

- **Single combined tolerance instead of G36's per-sensor error bands.** G36's
  precise form is `MAT_AVG + eps_MAT < min[(RAT_AVG − eps_RAT), (OAT_AVG −
  eps_OAT)]`; the HVAC FDD Reference collapses that to one `eps_MAT` applied
  once and this card inherits the simplification. At the default of 2.0 °C the
  combined band is narrower than the guideline's allowances added up (4 °C, or
  6 °C on the outdoor side with a global outdoor air sensor). The rule therefore
  fires at a smaller error and gives more false alarms. The G36 form would need
  three parameters and an offset block on each sensor path ahead of the `Min`.
- **Instantaneous samples instead of averaged signals.** G36 compares
  time-averaged temperatures; this rule compares raw samples and leans on the
  30-minute `persist` delay to reject noise. The two are not equivalent —
  averaging tolerates a signal that crosses the bound repeatedly while its mean
  stays outside, whereas persistence resets on every tick inside the envelope
  and can hide an oscillating MAT indefinitely. Steady drift, the fault this
  rule is for, reads the same either way.
- **Bound comparison rewritten as gap comparison.** `min − mat > tol ⟺
  mat < min − tol`, algebraically identical, but it keeps `mat_tolerance` a
  single positive `set_param` value instead of a negative offset in the graph.
  Same rewrite as AHU-0028.
- **Strict inequality at the threshold.** `GreaterThreshold` is `u > t`, so a
  sensor sitting precisely at its rated accuracy stays off the alarm list; the
  inclusive mutant shows the difference by negating a strict less-than test.
- **Shown beside AHU-0028, not suppressed by it.** AHU-0028 tests both sides of
  the same envelope with a shorter delay. An alarm there does not make this rule
  unreliable, because both report the same contradiction; suppression would only
  hide that the reading is on the low side. CLU-09 records membership.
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
lying. Direction narrows the list — a low MAT means MAT reads low or one of its
bounds reads high — which is why the diagnoses mirror AHU-0003's rather than
copy them. Step 1 "Verify the fault" of the
[sensor-drift](../../../playbooks/sensor-drift.md) playbook resolves the
ambiguity one sensor at a time; the playbook prices recalibration or replacement
at $50–$200 per sensor. If all three check out, look at where they sit, not at the
mixing box: unmixed air on the MAT sensor cannot cause this alarm.

AHU-0028 and this rule describe one event. At the shipped values AHU-0028 alarms
first, after 15 minutes. If MAT stays below the envelope for 30, this rule adds the
direction: the low side. A host may group the two as one finding.
[#356](https://github.com/jscott3201/open-control-library/issues/356) plans a
wider band and five-minute means for AHU-0002 and AHU-0003. A small deviation,
beyond the 2.0 °C of AHU-0028 but inside the wider band, will then show AHU-0028
alone, without a direction.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
unknown mode/fan/freeze states; sensor identity/location.

**Evidence.** Record the physical oat/rat/mat sensor identities, locations (MAT
stratification/sun exposure) and uncertainties; the combined tolerance assumes
that commissioned set. Fan-running and freeze-protection states come from
sequence/proof devices, never from the temperatures under test.

**State.** Eligibility loss (gate or invalid/stale samples) withholds the
verdict and discards persistence; the full delay re-runs on resumption.
Rebinding starts a new instance; state is never carried across. While a sensor
rule marks this unit's oat, rat or mat `invalid_while_active`, that point is
invalid here and the verdict is withheld. For a mark of `ambiguous`, the card of
that rule says what a host does; with SYS-0005 this verdict is NO_EVAL. An
AHU-0028 alarm is neither: this rule keeps its timer and its verdict beside it,
and needs no AHU-0028 instance to be evaluated.

**Verdict.** FAULT only from an eligible evaluation. Unknown mixing/fan/freeze
state → NO_EVAL, not healthy.

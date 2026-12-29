---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0028
name: Mixing box damper fault — MAT outside the OAT/RAT envelope
equipment: ahu
status: verified
phase: 2
method: rule
severity: 3
category: COMFORT_ENERGY
confidence: LOW
estimation_method: QUALITATIVE_ONLY
source:
  - "HVAC FDD Reference v1.0 §9, AHU-0028"
  - "Schein et al. 2006 (APAR Rule 1)"
  - "Bushby et al. 2001 (NIST/CEC PIER Project 2.3, APAR rules 26/27 — earliest form of this envelope test)"
  - "Torabi 2022"
  - "Gunay 2023"
g36: null
clusters: [CLU-09]
suppresses: [AHU-0005, AHU-0006, AHU-0008, AHU-0010, AHU-0012, AHU-0014, AHU-0015, AHU-0021, AHU-0030, RTU-0005, RTU-0006]
suppressed_by: []
related: [AHU-0002, AHU-0003]
playbooks: [sensor-drift]
operating_states: "all (supply fan running)"
preconditions: "Supply fan running and the dampers commanded to a mixing state. The host must not evaluate during coil freeze-protection or within 2 min of an economizer mode transition, when MAT lags the mixture it is supposed to report. When the fan is off or damper state is unknown, the verdict is NO_EVAL, not healthy."
points:
  - Outside_Air_Temperature_Sensor
  - Return_Air_Temperature_Sensor
  - Mixed_Air_Temperature_Sensor
outputs:
  - name: yFault
    description: True while MAT has stayed outside the min(oat, rat)–max(oat, rat) envelope by more than sensor_tolerance for at least alarm_delay
params:
  sensor_tolerance:
    default: 2.0
    unit: "°C"
    description: Combined sensor accuracy allowance applied to both envelope bounds; MAT may sit this far outside min/max before it counts as a fault
    cxf: [belowMin.t, aboveMax.t]
  alarm_delay:
    default: 900.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (15 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: AHU mixing box — sensor integrity gate
  savings_range: sensor-dependent; primary impact is downstream rule accuracy
  climate_sensitivity: neutral
  runtime_estimation: "none — no direct waste term; the cost of a bad MAT is the economizer and mixing errors it induces, accounted for by the rules this one gates"
emissions:
  scope: "1|2"
  method: QUALITATIVE_EMISSIONS
validation:
  - kind: simulation_tpr
    harness: simharness/v1
    date: 2026-08-18
    fleet: "TPR: +/-3 degC OAT bias injected into replay inputs (faulted-sensor-as-seen-by-FDD), B2B OfficeMedium-4004 July week, 3 VAV loops; failures = missed detections; baseline-confounded rules excluded from attribution"
    scenarios: 6
    failures: 1
    notes: "both directions: 3/3 at +3 degC (~4.5-28 h), 2/3 at -3 degC — empirical confirmation of the CLU-09 biased-OAT cascade"
  - kind: simulation_fpr
    harness: simharness/v1
    date: 2026-08-18
    fleet: "B2B OfficeMedium x8 ASHRAE climate zones (1-8), one July + one January week, 3 VAV loops each, host-gated (fan + OS)"
    scenarios: 48
    failures: 0
verified:
  content_id: "oce:canon1:c4a20007293727dc706550fff05c3c2dfb295ede2966ec5926d94c1338953f10"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:7afafe6d2c625a8d1c5b3f056c8ab9a3"
  mutants: { caught: 4, total: 4 }
---

## Description

Mixed air is a blend of outdoor and return air, so its temperature must lie
between the two source temperatures. When MAT falls outside the OAT–RAT
envelope by more than combined sensor accuracy, the physics has been violated
and a reading is wrong: a temperature sensor is out of calibration or failed, or the
sun or a coil nearby warms the MAT sensor. Stratified or unmixed air is not the
reason, because each part of it still lies between the two source temperatures. Nor is
any position of a damper, although the rule has its name from the reference. This is
APAR Rule 1 (Schein et al. 2006), the sanity check every mixed-air diagnostic is
built on — a member of cluster CLU-09 (Sensor Integrity Failure), whose trigger is SYS-0005 and the
library's first use of the suppression mechanism, since the rules that judge a
coil, a damper or the outdoor-air fraction from MAT are running on data known to
be wrong while it is active. Roughly 15% of buildings have at least one AHU with
a mixed-air sensor this far out.

## Detection Logic

```
T_min  = min(oat, rat) − sensor_tolerance
T_max  = max(oat, rat) + sensor_tolerance
yFault = (mat < T_min OR mat > T_max), sustained for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0028 block graph](diagram.svg)

The graph tests the same condition in gap form: `lowGap` computes
`min(oat, rat) − mat` and `highGap` computes `mat − max(oat, rat)`, and each
gap is compared against `sensor_tolerance` by a strict `GreaterThreshold` — a
gap of exactly 2.0 °C is not a fault, 2.1 °C is. `outOfRange` ORs the two sides
and `persist` requires the excursion to hold for the full `alarm_delay`, so a
MAT that swings out and back during a damper stroke never alarms. Recovery is
immediate; `delayOnInit = true` requires the full delay for a condition already true at initialization.
Which bound is which flips with the season — in cooling weather OAT is the upper
bound and RAT the lower — so `Min` and `Max` are used rather than a fixed
OAT-below-RAT assumption. During 100% outdoor-air or 100% return-air operation
the mixture legitimately pins to one bound, which is why `sensor_tolerance` is a
combined sensor-accuracy allowance and not a mixing-quality threshold.

## Possible Diagnoses

1. MAT sensor out of calibration or failed
2. OAT sensor out of calibration
3. RAT sensor out of calibration
4. MAT sensor in a poor location — solar gain, or radiant heat from a coil nearby, so
   that it reads high

A stratified plenum and outdoor air that strikes the sensor unmixed are not on this
list. They make MAT a poor measure of the mixture, but it stays inside the envelope and
this rule stays silent.

## Energy Impact

COMFORT_ENERGY, QUALITATIVE_ONLY. A mis-read MAT costs nothing
by itself; its cost is indirect and can be large, since a biased mixed-air
reading drives the economizer to the wrong damper position and can hold a coil
open against outdoor air that would have done the job for free. PNNL EEM-01
(sensor recalibration) puts the recoverable range at 0–5% of site energy across
an entire sensor population, sensor-dependent and climate-neutral. This rule's
value is the accuracy it restores to the rules it gates, not savings of its own.

Confidence is LOW because three sensors contradict each other and the rule cannot say
which one is wrong. Before a repair, compare each of them with a reference reading on
site, and look for sun or a warm surface at the MAT sensor.

## Emissions Impact

QUALITATIVE_EMISSIONS; no direct emissions — a sensor reading
neither burns fuel nor draws power. Scope is recorded as `1|2` because it
follows the subsystem the bad reading distorts: unnecessary preheat lands in
scope 1, disabled economizing or extra mechanical cooling in scope 2, and the
same drifted sensor can do both in different seasons. Avoided-emissions basis:
N/A.

## Deviations

- The reference's bound comparison is rewritten as a gap comparison. Compared
  directly against `T_min`/`T_max`, one card parameter would need two signed
  values, so a host retuning `sensor_tolerance` would have to negate one.
  Subtracting and comparing the gap against a positive threshold is
  algebraically identical (`min − mat > tol ⟺ mat < min − tol`) and leaves one
  number to retune, with both paths listed under `params.sensor_tolerance.cxf`.
- `GreaterThreshold` is `u > t`, so a gap of exactly `sensor_tolerance` reads
  healthy, matching the reference's strict `mat < T_min` / `mat > T_max`.
- Suppression is declared, not encoded. A status-blind engine of independent
  composites cannot silence sibling rules, so the relationship lives in
  `suppresses` and CLU-09 for the host to enforce. The graph is
  equipment-agnostic: the two RTU entries in `suppresses` are gated by this
  rule instantiated on the RTU's own mat/oat/rat points.
- **AHU-0002 and AHU-0003 are not suppressed.** Each tests one side of this same
  envelope, so they report the contradiction itself and do not lean on MAT to
  judge something else. Suppressing them would only hide which side failed.
- **A small deviation will show this rule alone once the pair is widened.**
  [#356](https://github.com/jscott3201/open-control-library/issues/356) plans a
  wider band and five-minute means for AHU-0002 and AHU-0003, not for this rule.
  A deviation beyond 2.0 °C but inside the wider band then has no direction. The
  same happens today where a site sets their `mat_tolerance` above
  `sensor_tolerance`.
- Freeze-protect operation and the two-minute window after an economizer mode
  change — periods when MAT legitimately disagrees with the steady-state
  mixture — are host-enforced preconditions rather than in-rule gates.
- `delayOnInit = true` on `persist`: a controller restart mid-excursion still
  waits out the full 15 min before alarming (startup conservatism per
  AHU-0016).

## Notes

The suppression contract matters more than the fault itself. While `yFault` is
true the host must silence all eleven rules in `suppresses` *and* report every
verdict that judges something else from MAT as NO_EVAL rather than healthy —
silence is not a clean bill of health. Both halves are necessary: a rule that
fires on garbage sensor data erodes operator trust, and a rule that reports "no
fault" from the same garbage hides real problems. Hence Step 1 "Verify the
fault", item 3 "A drifted sensor may be triggering false alarms", of the
[sensor-drift](../../../playbooks/sensor-drift.md) playbook — when several
faults fire on one AHU at once, suspect a shared sensor first. The fix is
on-site: recalibrate against a NIST-traceable reference, or replace ($30–$80).

An alarm here does not change the verdict of a rule that checks MAT itself:
AHU-0002, AHU-0003, or SYS-0005, SYS-0006, SYS-0009 or SYS-0010 bound to MAT.

AHU-0002 and AHU-0003 describe the same event as this rule. At the shipped values
this rule alarms first, after 15 minutes. If MAT stays outside on one side for 30,
AHU-0002 adds the direction for the low side, or AHU-0003 for the high side. A
MAT that swings from one side to the other can hold this alarm without a
direction. A host may group the three as one finding. The rule for the other side
reads healthy meanwhile, which says only that MAT is not on that side.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
suppressor active/missing/stale/unstamped/recovered on all 11 edges;
per-unit/RTU scope; SYS-0005 dispatch.

**Evidence.** Authority requires same-unit oat/rat/mat binding (an RTU instance
binds the RTU's own points), the stamped content id deployed, fresh inputs, and
its own gates met (fan running, mixing state known, not freeze-protection, not
within 2 min of an economizer transition). Sensor
identities/locations/uncertainties are binding records.

**State.** Eligibility loss (gate or invalid/stale samples)
withholds the verdict and discards persistence; the full delay re-runs on
resumption. Rebinding starts a new instance; state is never carried across.

**Verdict.** While asserting, this instance suppresses its eleven
`suppresses` targets per-instance (outward SUPPRESSED on the targets, never
OK); missing/stale/unstamped authority suppresses nothing and leaves targets
NO_EVAL. AHU-0002 and AHU-0003 are not targets and keep their own verdicts.
SYS-0005 (CLU-09's trigger) is a separate ambiguous-pair verdict —
consumers of its points go NO_EVAL; it neither suppresses nor is suppressed.

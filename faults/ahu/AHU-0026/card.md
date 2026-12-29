---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0026
name: Outdoor air damper not closed during unoccupied periods
equipment: ahu
status: verified
phase: 2
method: rule
severity: 3
category: CRITICAL_WASTE
confidence: MEDIUM
estimation_method: QUALITATIVE_ONLY
source:
  - "HVAC FDD Reference v1.0 §9, AHU-0026"
  - "PNNL RetuningOpps A11"
  - "PNNL-25985 EEM-06"
g36: null
clusters: [CLU-04]
suppresses: []
suppressed_by: []
related: [AHU-0018, AHU-0017]
playbooks: [after-hours-operation]
operating_states: all
preconditions: "Occupancy schedule data available and current; the host evaluates the schedule (time zone, calendar, holidays) into the boolean occ_schedule point. When schedule provenance is unknown or stale, the verdict is NO_EVAL, not healthy. Exclude the runs that open the damper outside the schedule on purpose: a morning warm-up purge, a scheduled pre-occupancy flush, a night purge, and economizer cooling while the controller calls for cooling and outdoor air is cooler than return air. The host needs to know which of these the unit has, when each one is active, and the longest that each one can take, as on AHU-0018. A run starts in an unoccupied period when the damper is open and one of these states is reported. It goes on until the damper command has been at or below oa_closed_threshold for at least 5 minutes or occupancy begins. A flag that drops out, a lost sample, a shorter closing, a fan that stops, or one state after another does not start a new run; where states follow each other, the longest time entered among them counts. While such a state is active and its run is inside the longest time, the verdict is NO_EVAL; after that the rule is judged again, whatever the flag says. A purge or flush before occupancy that cannot be read can only run within its longest time before the next occupied period: the verdict is NO_EVAL in that window, and the rule is judged for the rest of the night. The next occupied period comes from the schedule that gives occ_schedule; where the host does not know it, the verdict is NO_EVAL. A night purge or economizer cooling that cannot be read is NO_EVAL throughout. So is a unit for which it is not known which of these runs it has, or for which a longest time is missing. A warm-up, cool-down or setback run without outdoor air is not excluded, because its damper belongs shut. A timed tenant override is NO_EVAL until it ends, because people are there; the host takes the end from the override itself. One without an end is a manual hold and stays judged. If the host cannot tell whether an override is active, the verdict is NO_EVAL. Do not bind the rule to a unit with no return-air path (100%-outdoor-air or makeup-air): it cannot run with the damper shut."
points:
  - Fan_On_Off_Status__Supply_Fan
  - Occupancy_Command
  - Damper_Position_Command__Outside_Damper
outputs:
  - name: yFault
    description: True while the supply fan has run unoccupied with the OA damper commanded above oa_closed_threshold for at least alarm_delay
params:
  oa_closed_threshold:
    default: 5.0
    unit: "%"
    description: Damper command at or below which the outdoor air damper counts as closed
    cxf: dmprOpen.t
  alarm_delay:
    default: 900.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: AHU ventilation (outdoor-air conditioning) energy during unoccupied operation
  savings_range: "No savings range claimed; qualitative finding only (see runtime_estimation)"
  climate_sensitivity: heating-dominant
  runtime_estimation: "None in-rule: the rule reads oa_dmpr_cmd (a command), sf_status and occ_schedule only — no temperatures, flows or power. No signed waste term is computable from these inputs: an absolute |oat − rat| term would falsely present the estimate as signed and would count outdoor air that is in fact providing free cooling as waste. Attribution, where the host chooses to attempt it, must use separate metered site loads (metered OA flow with oat/rat and plant fuel/electric metering, or metered fan+coil energy during the flagged run) under stated operating conditions."
emissions:
  scope: "1+2"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:947f3abd4520cb61f1d46f36457c162c0dd32ddcc0eb9201e9c66ab370229136"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:87316609fd0e75f396729eccc457015b"
  mutants: { caught: 3, total: 3 }
---

## Description

The air handler runs outside the occupancy schedule with the outdoor air
damper still commanded open. Night setback and morning warmup need no ventilation:
there is nobody to ventilate for, so every cubic metre of outdoor air drawn in is
heated or cooled to no purpose. The exceptions are the runs that want outdoor air, a
purge, a flush or free cooling, and a tenant override with people in the space; the
preconditions leave them out. A damper left at its occupied minimum (typically
15–30%) through a
winter night puts the full outdoor-to-return enthalpy difference on the coils
for the entire run. The fix is usually a single
line in the unoccupied sequence. This is the ventilation half of the after-hours
pair: AHU-0018 asks whether the fan should be running at all, this one asks
whether it is dragging in outdoor air while it runs.

## Detection Logic

```
yFault = sf_status
     AND NOT occ_schedule
     AND oa_dmpr_cmd > oa_closed_threshold
     sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0026 block graph](diagram.svg)

`unoccRun` establishes that the fan is running while the schedule says unoccupied;
`dmprOpen` tests the damper command against the closed threshold with a strict
comparison, so a damper parked at exactly 5% (leakage band, or a minimum-position
parameter never zeroed but within tolerance) does not alarm. `persist` requires the
combination to hold for `alarm_delay`, which rides out the damper stroke at a
scheduled occupied→unoccupied transition. Any fan stop, return to occupancy, or
damper close resets the timer, and a damper that reopens restarts the full 15 min;
`delayOnInit = true` starts a fresh 15-minute window at a controller restart.

## Possible Diagnoses

1. Minimum OA position not set to 0% in the unoccupied sequence — the damper
   holds its occupied minimum around the clock
2. Check actuator feedback if a mechanical fault is suspected. A damper stuck open
   while commanded shut is invisible to this rule
3. Economizer logic overriding unoccupied damper control — the economizer
   sees a favorable outdoor condition and modulates the damper open without
   consulting occupancy, in a run that does not call for cooling
4. A purge or flush that does not end: past the longest time that the site has
   entered for it

## Energy Impact
CRITICAL_WASTE, QUALITATIVE_ONLY. The graph reads the occupancy schedule, fan status
and an outdoor-air damper *command*; it measures no outdoor-air flow, reads neither
outdoor nor return temperature, and meters no energy. No signed waste term is
computable from those inputs, and none is offered: an absolute
temperature-difference term would falsely claim a sign and would count outdoor air
providing genuine free cooling as waste. Where a host wants attribution, it must use
separate metered site loads under stated conditions — e.g. metered outdoor-air flow
with OAT/RAT and plant fuel/electric metering, or metered fan and coil energy during
the flagged unoccupied run — and establish that the air brought in served no
ventilation or free-cooling purpose in that period. Absent that metering, the
finding is qualitative: the unit ran unoccupied with its damper commanded open.

## Emissions Impact
Scope 1 + 2, QUALITATIVE_EMISSIONS; no emissions quantity is claimed. The
fuel/electric split and even the sign of any term depend on separately metered site
loads and temperatures (see Energy Impact): where host metering establishes waste,
fuel converts at a static combustion factor and electricity at the marginal
operating emissions rate (MOER) for the overnight hours. This rule alone attributes
nothing.

## Deviations

- **Energy/emissions classification (catalog correction, GitHub #165).** A damper command was scaled by design flow under an absolute-temperature term and presented as a measurement (was DIRECT_MEASUREMENT/DIRECT_EMISSIONS); classified QUALITATIVE_ONLY/QUALITATIVE_EMISSIONS. No signed estimate exists in-rule: this rule reads no temperatures, flows or power, an absolute term would falsely claim a sign and count beneficial economizing as waste, and any site attribution needs separate metered loads establishing mode and purpose for the flagged period. Generic percentages, the “about 10%” prevalence sentence and all annual kg figures are removed. The confidence, HIGH before, is MEDIUM because a healthy unit can alarm where the site enters too short a longest time for a run that opens the damper on purpose (Host requirements).

- No grace period, matching the reference, where AHU-0018 grants 30 minutes.
  The difference is deliberate: a setback or warmup run should have the OA damper
  closed from its start.
- The excluded runs and the tenant override are a library addition
  ([#365](https://github.com/jscott3201/open-control-library/issues/365)). The
  reference has none, and each of them raises this alarm after 15 minutes on a unit
  that works as designed.
- The 5 minutes that the damper must stay shut before a run ends are a choice of the
  library, as for the fan on AHU-0018.
- The reference's logic uses a schedule-evaluation predicate over an occupancy
  schedule object; as in AHU-0018 we consume the host-evaluated boolean
  `occ_schedule` point, leaving time zone, calendar, and holiday
  interpretation to the host (see `points/ahu.points.json` notes on
  `occ_schedule`).
- Severity 3 (warning), per the reference's chapter 9 card — its only severity
  statement for this fault, since the §5.8.1 index carries no severity column.
  This chapter's README previously mistranscribed it as 2, corrected alongside
  this card.
- The reference tags this fault for both AHU and RTU. This is the AHU-family
  instance; an RTU sibling would reuse the same block graph against the RTU
  point dictionary.
- `delayOnInit = true` on `persist`: a controller restart mid-condition still
  waits out the full persistence window (same startup-alarm rationale as
  AHU-0016 and AHU-0018).

## Notes

The remote fix is a sequence edit — zero the minimum OA position in unoccupied mode
and check the economizer occupancy gate. The after-hours-operation playbook covers
the separate schedule and override checks. Firing alongside AHU-0018 (the CLU-04
trigger), fix the schedule first: restoring the unoccupied period often closes the
damper as a side effect. If AHU-0018 is quiet, check its grace period and override
input before concluding the schedule is right. Then compare damper command with
feedback.

The `occ_schedule` input is the schedule itself, so the rule finds a unit that does not
follow it. A schedule that is itself wrong stays invisible: a unit on a 24-hour schedule
reads occupied all night and never alarms.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
schedule staleness; command vs position/flow evidence.

**Evidence.** oa_dmpr_cmd is a command: "damper not closed" as a device finding
needs position feedback (AHU-0020), outdoor-air flow, or a MAT signature beyond
it. Schedule source/freshness and independent fan proof as on AHU-0018.

**What the site needs.** Settle these at commissioning. They decide whether this rule
can give a verdict on the unit at all.

- Which runs open the damper on purpose. A run that the unit does not have never blocks
  the rule.
- For each one, the point or the hours that show when it is active, and the longest time
  that the sequence can take, including the first start after a weekend or a holiday. A
  shorter time makes a healthy unit alarm. A purge or flush before occupancy without
  either still leaves the rest of the night judged, as on AHU-0018. A night purge or
  economizer cooling without either keeps the rule silent on this unit for good.
- The start of the next occupied period, from the schedule that gives `occ_schedule`.
- Tenant overrides: not possible on this unit, or a point that reports one and its end.

**State.** Unknown/stale schedule → NO_EVAL and persistence restarts on
recovery, and the same for an excluded run or a tenant override. A damper that is
still open when it ends, or when its longest time is over, alarms 15 minutes later.
Keep one clock for each run, as on AHU-0018, but here only a damper command at or below
`oa_closed_threshold` for 5 minutes or the start of occupancy stops it. A tenant
override that ends days from now keeps the rule silent until then. Limit its length in
the controller: the [after-hours-operation](../../../playbooks/after-hours-operation.md)
playbook allows 2 hours.
Invalid samples are not fed and break continuity (timers restart on
recovery); rebinding starts a new instance.

**Verdict.** FAULT only in a fresh unoccupied window with the fan proven
running, outside the excluded runs and any timed tenant override. Show with NO_EVAL
which run or fact is the reason, for example "night purge status not readable".

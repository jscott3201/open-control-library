---
schema: cxf-library/fault-card/v1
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
estimation_method: PROXY_ESTIMATION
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
preconditions: "Occupancy schedule data available and current; the host evaluates the schedule (time zone, calendar, holidays) into the boolean occ_schedule point. When schedule provenance is unknown or stale, the verdict is NO_EVAL, not healthy."
points:
  - sf_status
  - occ_schedule
  - oa_dmpr_cmd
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
  savings_range: "No generic savings range claimed; site estimate only from host-supplied outdoor-air flow and temperatures (see runtime_estimation)"
  climate_sensitivity: heating-dominant
  runtime_estimation: "waste_kw ≈ oa_flow_m3s × ρ·cp × |oat − rat| — a sensible-heat proxy. This rule reads only oa_dmpr_cmd (a command, not an outdoor-air fraction or flow) plus schedule/status; oa_flow_m3s (host-supplied: measured OA flow preferred, or design OA flow × actual fraction if the host has it), oat, rat, density and specific heat are all host inputs with units stated. Scaling design OA flow by damper command alone assumes linear damper authority and must be validated. Latent load is excluded; thermal kW converts to fuel/electric only through plant efficiency."
emissions:
  scope: "1+2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:90cbf40e0442a486bbd849652509ae456807ee39a695e081572710fc7b3802ef"
  engine_version: "0.8.0"
  spec_id: "spec:fnv1a128:22206bdbfb5c4638229b4c177e749621"
  mutants: { caught: 3, total: 3 }
---

## Description

The air handler runs outside the occupancy schedule with the outdoor air
damper still commanded open. Unoccupied operation — night setback, morning
warmup, a tenant override — needs no ventilation: there is nobody to ventilate
for, so every cubic metre of outdoor air drawn in is heated or cooled to no
purpose. A damper left at its occupied minimum (typically 15–30%) through a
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
   consulting occupancy

## Energy Impact
CRITICAL_WASTE, MEDIUM confidence, PROXY_ESTIMATION. The graph reads schedule,
fan status and an outdoor-air damper *command*; it measures no outdoor-air
flow and reads neither outdoor nor return temperature. The conditioning load
on unnecessary outdoor air is therefore a host-side sensible-heat proxy:

```
waste_kw ≈ oa_flow_m3s × ρ·cp × |oat − rat|
```

The host supplies every quantity on the right with units: outdoor-air flow in
m³/s (measured preferred; design flow scaled by damper command only where
linear damper authority has been validated — a command is not a fraction),
density, specific heat, and OAT/RAT. Latent load is excluded and thermal kW is
not fuel or electric input. No generic percentage is claimed for this finding;
the conditioning of genuinely unnecessary ventilation during the flagged run
is waste by construction, but its size is the host estimate above.

## Emissions Impact
Scope 1 + 2, PROXY_EMISSIONS, MEDIUM confidence; no annual figure is claimed.
The split follows the heating/cooling source: tempering unnecessary outdoor
air with gas is Scope 1 (static combustion factor), with electricity Scope 2
(MOER; overnight hours priced at the marginal rate). Convert only the
host-estimated fuel/kWh change above.

## Deviations

- **Energy/emissions classification (catalog correction, GitHub #165).** A damper command was scaled by design flow and presented as a measurement (was DIRECT_MEASUREMENT/DIRECT_EMISSIONS/HIGH); classified PROXY_ESTIMATION/PROXY_EMISSIONS/MEDIUM, with the generic percentages, the “about 10%” prevalence sentence and all annual kg figures removed. The estimate is sensible-only and signed by the host’s temperature inputs.

- No grace period, matching the reference, where AHU-0018 grants 30 minutes.
  The difference is deliberate: legitimate unoccupied fan operation — setback,
  warmup, an authorized override — should still run with the OA damper closed,
  so there is no state this rule needs to forgive.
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

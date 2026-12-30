---
schema: ocl/card/v1
kind: fault
derived_from: null
id: VAV-0001
name: VAV minimum airflow setpoint too high
equipment: vav
status: verified
phase: 2
method: rule
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §10, VAV-0001"
  - "PNNL-25985 EEM-15 (minimum VAV flow reductions)"
  - "PNNL retuning"
  - "ANSI/ASHRAE 62.1-2019 §6.2.4.3.2 — a zone's minimum primary airflow under the simplified procedure (see Deviations for the 2025 edition)"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [AHU-0019, VAV-0003, VAV-0006]
playbooks: [vav-min-flow-reheat]
operating_states: "heating and deadband (host-gated)"
preconditions: "The AHU serving this VAV box is running and the zone is in occupied mode. Both are host-enforced: an unoccupied box sitting at a high programmed minimum costs nothing while no air is moving, and the ventilation requirement this rule compares against is an occupied-mode quantity. The host must also confirm that zone_airflow_sp_min carries the box's configured minimum in L/s — the number the damper loop clamps to, not the active setpoint and not a design value in CFM — and that ventilation_requirement has been set for this specific zone as the lowest primary airflow it needs for ventilation, not as its outdoor air (see Deviations; the shipped default is a placeholder from the reference's own test vectors, not a site value). A zone whose value is not known is NO_EVAL."
points:
  - Min_Air_Flow_Setpoint_Limit
  - Valve_Position_Command__Reheat_Valve
outputs:
  - name: yFault
    description: True while the programmed minimum exceeds the scaled ventilation requirement with reheat active, continuously for at least alarm_delay
params:
  ventilation_requirement:
    default: 70.0
    unit: L/s
    description: "The lowest primary airflow at which this zone still gets its ventilation at design occupancy: all the air the box takes from the air handler, outdoor and recirculated together. Take it from the site's ASHRAE 62.1 calculation: 1.5 × the zone outdoor airflow under the simplified procedure; the lowest zone primary airflow the calculation assumes under the alternative procedure; the zone outdoor airflow itself where the air handler supplies only outdoor air. PER-ZONE SITE CONFIGURATION — the reference gives no default and the shipped 70.0 is a placeholder; a host that leaves it unset is comparing against an arbitrary number."
    cxf: ventReq.k
  min_flow_multiplier:
    default: 1.5
    unit: "1"
    description: How far above the ventilation requirement a programmed minimum may sit before it counts as oversized. A margin on the primary airflow, not the 1.5 of ASHRAE 62.1 (see Deviations)
    cxf: scaled.k
  reheat_active_threshold:
    default: 10.0
    unit: "%"
    description: Reheat valve command above which the coil counts as actively heating
    cxf: rhtOn.t
  alarm_delay:
    default: 3600.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (60 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: VAV zone reheat plus AHU fan energy
  savings_range: 5-16% site energy (PNNL's top-performing EEM for offices); 10-20% excess reheat energy per affected box
  climate_sensitivity: heating-dominant
  runtime_estimation: "excess_reheat_kw = (zone_airflow_sp_min − ventilation_requirement) / zone_airflow_sp_min × rht_vlv_cmd/100 × vav_rht_capacity_kw — the fraction of the reheat load attributable to air the zone did not need"
emissions:
  scope: "1+2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:74494d6f4c739ae9abbc29c1c34d1bbabe573457b7e21e53e917560e176091bc"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:d8abc3f95bd828777f8603d0dbd02af3"
  mutants: { caught: 3, total: 3 }
---

## Description

The box is configured never to deliver less than some floor of airflow, and that
floor sits far above what the zone needs for ventilation. Every hour the zone is
not calling for cooling, the box pushes cold supply air it does not need into
the space and the reheat coil pays to warm it back up — the fan on one side, the
boiler on the other, with the zone comfortable throughout, so nothing about the
symptom points at the cause. The fault lives in a number a commissioning
technician typed rather than in any equipment behavior, which is why the second
term matters: an oversized minimum only costs money while the reheat coil is
running against it. The setpoint test finds the defect, the reheat test proves
it is being paid for now. The economics are multiplicative — the same
default-minimum habit repeats across every box in a building — and PNNL-25985
ranks minimum VAV flow reduction (EEM-15) as the highest-impact individual
retuning measure for offices, at 5–16% of site energy.

## Detection Logic

```
sp_high = zone_airflow_sp_min > (ventilation_requirement × min_flow_multiplier)
rht_on  = rht_vlv_cmd > reheat_active_threshold

yFault  = (sp_high AND rht_on) sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![VAV-0001 block graph](diagram.svg)

At the shipped defaults the trip point is 70 × 1.5 = 105 L/s (about 222 cfm), so
a box configured at the reference's 235 L/s is flagged and one at 95 L/s is not
— but the 70 L/s is a placeholder, and the rule is only as meaningful as the
per-zone `ventilation_requirement` a host binds in its place (see Deviations).
Both comparisons are strict, as the reference writes them: a box configured at
exactly the allowance and a valve reported at exactly 10% both clear. The
60-minute `persist` delay matters more here than the block count suggests.
Neither input is noisy — a configured minimum does not jitter — so the delay is
not filtering measurement noise; it is filtering morning warm-up, when a box
legitimately runs reheat at whatever minimum it has while the space recovers
from setback. An hour of continuous reheat against an oversized minimum is no
longer warm-up. `delayOnInit = true` requires a fresh window when starting from initial state.

## Possible Diagnoses

1. Minimum flow setpoint set too high during commissioning — the common case,
   usually a default the technician never revisited
2. Minimum flow reset logic disabled: the box supports a dynamic minimum
   (dual-maximum, or a ventilation reset driven by occupancy) and it was
   switched off or never enabled
3. Code-required minimum genuinely higher than necessary — overdesign in the
   original ventilation calculation, a design-review item rather than a BAS fix
4. A minimum that is rightly higher than ventilation needs: for a required air-change rate
   or room pressure, for the lowest airflow that the box can measure, for the zone's
   heating load, or for exhaust make-up. Nothing is wrong. Check these needs before the
   minimum is lowered

## Energy Impact

EXCESS_CONSUMPTION, PROXY_ESTIMATION. Two subsystems pay at
once: the reheat coil warms air the zone never needed and the supply fan moves
it. The reference's 10–20% excess reheat energy is the per-box figure;
PNNL-25985's EEM-15 gives the building-scale one at 5–16% of site energy, and
for a 50,000 ft² office at $2/ft² the playbook puts annual recovery at
$5,000–16,000. Estimation is PROXY because the rule sees a setpoint and a valve
command, not thermal flow: the waste share
`(zone_airflow_sp_min − ventilation_requirement) / zone_airflow_sp_min` leans
entirely on `ventilation_requirement` being right. Heating-dominant, though the
fan share runs whenever the box does.

Confidence is MEDIUM because a healthy box can give the alarm.
`ventilation_requirement` counts the air for ventilation only. The minimum may rightly
lie above the rule's limit, for a required air-change rate or room pressure, for the
lowest airflow that the box can measure, for the zone's heating load or for exhaust
make-up (diagnosis 4).

## Emissions Impact

Scope 1 + 2, PROXY_EMISSIONS; typically 200–1,500 kg CO₂e/yr
per zone. The split follows the two subsystems — gas at the boiler serving the
reheat coil is scope 1, fan electricity is scope 2 — and hydronic reheat off an
electric boiler or heat pump moves the whole thing into scope 2.
Avoided-emissions basis: marginal operating emissions rate (MOER).

## Deviations

- **`ventilation_requirement` ships with a placeholder default.** The reference
  gives it as "Config" — no number, because the value comes from that zone's
  ASHRAE 62.1 calculation. This card ships 70.0 L/s (the reference's own test
  value, about the outdoor air of an 1,800 ft² office at 8 occupants) so the document
  is runnable as delivered. **It is not a site value; hosts MUST set `ventReq.k` per box.**
  Set it 2× too high and the rule never fires on a genuinely oversized box, 2×
  too low and every box in the building alarms. It is the only parameter in the
  rule whose default carries no authority.
- **`ventilation_requirement` is primary air, not outdoor air.** A programmed
  minimum is air from the air handler, and part of that air is recirculated, so
  the requirement counts the same air. The reference says only "design minimum
  ventilation", not which air.
- **Two factors of 1.5 that must not be mixed.** ASHRAE 62.1 §6.2.4.3.2 asks for
  1.5 × the zone outdoor airflow as primary air. A zone with 70 L/s of outdoor air
  needs 105 L/s. Entered as 70, this rule's own 1.5 puts the limit at 105, so a box
  at 106 alarms though it is right. Entered as 105, the limit is 157.5.
- **Edition.** The clause was read in the 2019 edition. The text of the 2025
  edition, the current one, was not read: a manufacturer's newsletter that cites it
  (Trane, volume 55-5, November 2026) gives the same clause and factor, and ASHRAE's
  2026 errata sheets still number the next clause 6.2.4.4. Check the edition that
  applies to the site.
- **`reheat_active_threshold` is adopted, not transcribed.** It appears in the
  reference's equation but not its tunables table. This card adopts 10.0%, the
  value the same chapter gives VAV-0006's identically-named parameter, which
  asks the same question of the same point. Sites whose valve commands park at a
  nonzero rest position should retune above that position.
- **`zone_airflow` is dropped from the points list.** The reference's points
  table lists it but its equation never uses it — the test compares a configured
  setpoint against a ventilation requirement. It is verification context, not a
  rule input, and carrying it would force every host to bind a point the graph
  ignores. Precedent: AHU-0029 drops `oat` for the same reason.
- **A configuration value is consumed as a live point.** Hosts whose BAS does
  not expose the configured minimum as readable cannot run this rule from a
  trend archive alone; they need a config export bound as a point
  (`Min_Air_Flow_Setpoint_Limit` in the dictionary). Binding the *active*
  airflow setpoint instead breaks the rule — it rises above the minimum whenever
  the zone calls for cooling, producing alarms during normal cooling.
- `AlarmDelay = 60 min` becomes `persist.delayTime = 3600 s` with
  `delayOnInit = true` (Modelica/CDL default is `false`), the library's standing
  choice: a box already faulted at load waits out the full hour rather than
  alarming on the first tick after a restart.
- Operating states (heating, deadband) and preconditions (AHU running, zone
  occupied) are declared in frontmatter for host enforcement rather than encoded
  in the block graph, per the library's design stance.
- **Frontmatter `clusters` is empty.** CLU-05 covers this fault's neighbours
  (VAV-0006, SYS-0007) but chapter 7 does not list VAV-0001
  among its members, and this card does not edit the cluster definition. The
  relationship is carried by the shared playbook and by `related`; worth
  revisiting when the cluster set is next reviewed, since an oversized minimum
  is diagnosis 1 for VAV-0006.
- `g36: null`. This is a research-backed fault rule; G36 is not the source of the
  detection logic.
- **A minimum is not a share of design airflow.** Ventilation and the needs in
  diagnosis 4 set it. For ventilation by 62.1, the G36 addenda that ASHRAE publishes
  calculate the zone minimum unless the designer enters a value: 1.5 × the zone outdoor
  airflow, or that airflow itself while the air handler supplies only outdoor air
  (§5.2.1.3 in [Addendum j to the 2021 edition](https://www.ashrae.org/file%20library/technical%20resources/standards%20and%20guidelines/standards%20addenda/g36_2021_j_20240229.pdf)).
  The rest of the guideline was not read.
- **Energy codes have 20% of design airflow as an upper limit** on the airflow while the
  zone neither heats nor cools. California's Title 24 §140.4(d), in its
  [2016](https://energycodeace.com/site/custom/public/reference-ace-2016/Documents/section1404prescriptiverequirementsforspaceconditioningsystems.htm)
  and [2019](https://energycodeace.com/site/custom/public/reference-ace-2019/Documents/section1404prescriptiverequirementsforspaceconditioningsystems.htm)
  editions, limited this airflow, for zones with direct digital control, to the larger of
  20% of the peak primary airflow and the design zone outdoor airflow; the
  [2022 edition](https://www.energy.ca.gov/sites/default/files/2022-12/CEC-400-2022-010_CMF.pdf)
  kept only the outdoor airflow. Washington's
  [WAC 51-11C-40360](https://lawfilesext.leg.wa.gov/Law/WAC/WAC%20%2051%20%20TITLE/WAC%20%2051%20-%2011C%20CHAPTER/WAC%20%2051%20-%2011C-40360.htm),
  in effect from March 2024, still has the 20%, with exceptions. ASHRAE 90.1-2016
  allowed 20% until its Addendum au, says
  [Addendum e to G36-2018](https://www.ashrae.org/file%20library/technical%20resources/standards%20and%20guidelines/standards%20addenda/g36_2018_e_20190827.pdf).
  A box set to 20% of design alarms here, while reheat is active, when that is more
  than 1.5 × `ventilation_requirement`.

## Notes

Check the air handler before touching individual boxes: if this rule fires on
more than half the boxes on one AHU, the boxes are probably fine and the supply
air is too cold (AHU-0019). PNNL-27338's AIRCx check is the sharper version —
check the SAT reset when more than 25% of zones have reheat open and the
fleet-average reheat command exceeds 50%.

The remote fix is Step 2 "Remote fix", item 1 "Reduce the minimum airflow setpoint", of
the [vav-min-flow-reheat](../../../playbooks/vav-min-flow-reheat.md) playbook: reduce
the minimum to the lowest primary airflow the zone needs for ventilation, but not below
what a required air-change rate or room pressure needs, the lowest airflow that the box
can measure, what the heating load needs (on a dual-maximum box the heating maximum
covers that, not the minimum) or the make-up air. Do not change the minimum of a room
with a required air-change rate or pressure relation without the person who is
responsible for it.
Review the heating maximum on dual-maximum boxes at the same time. Where one of these
needs keeps the minimum above the rule's limit, the alarm stays while reheat is active:
do not lower the minimum further to clear it. Clearing this fault should also
quiet VAV-0006 on the same box, since an oversized minimum is its diagnosis 1; it will
not quiet VAV-0003, which reports a valve commanded open with the zone already warmer
than its heating setpoint asks for.

---
schema: ocl/card/v1
kind: fault
derived_from: null
id: RTU-0002
name: Evaporator coil fouling — reduced temperature split
equipment: rtu
status: verified
phase: 2
method: statistical
severity: 3
category: EFFICIENCY_LOSS
confidence: MEDIUM
estimation_method: BASELINE_COMPARISON
source:
  - "HVAC FDD Reference v1.0 §11, RTU-0002"
  - "Catrini & Piacentino (2023), Experimental performance characterization of variable-speed packaged rooftop units with fouled evaporator, doi:10.1016/j.applthermaleng.2023.121159"
  - "Ebrahimifakhar et al. (2020), Data-driven fault detection and diagnosis for packaged rooftop units using statistical machine learning classification methods, doi:10.1016/j.enbuild.2020.110318"
g36: null
clusters: []
suppresses: []
suppressed_by: [RTU-0003]
related: [RTU-0003, RTU-0007, RTU-0010, RTU-0011]
playbooks: [rtu-compressor-refrigerant]
operating_states: "mechanical cooling, compressor stage 1-4 with a commissioned positive baseline for that stage"
preconditions: "Drive the graph during pull-down. For 15 min after a start or stage change the host masks the outward verdict as NO_EVAL without pausing or resetting graph persistence. Suppress the result while SAT integrity rule RTU-0003 is active. A biased RAT sensor can mimic a reduced split."
points:
  - Return_Air_Temperature_Sensor
  - Supply_Air_Temperature_Sensor
  - Stages_Status__Compressor
outputs:
  - name: yFault
    description: True while the measured temperature split has stayed more than split_degradation_threshold below the baseline for the running stage, for at least alarm_delay
  - name: yStageOk
    description: Evaluability signal — true only when comp_stage is an exact integer 1-4 and the baseline commissioned for that stage is positive; false means NO_EVAL and the host must ignore yFault (which stays false)
params:
  split_degradation_threshold:
    default: 0.25
    unit: "1"
    description: Fractional shortfall of the measured split against the stage baseline that counts as fouling (0.25 = 25% below baseline)
    cxf: ratioHigh.t
  baseline_split_stage_1:
    default: 8.0
    unit: "°C"
    description: Expected rat − sat with one compressor stage running on a clean coil at design airflow
    cxf: base1.k
  baseline_split_stage_2:
    default: 12.0
    unit: "°C"
    description: Expected rat − sat with two compressor stages running on a clean coil at design airflow
    cxf: base2.k
  baseline_split_stage_3:
    default: 0.0
    unit: "°C"
    description: Expected rat − sat with three compressor stages running on a clean coil at design airflow. Shipped 0 means stage 3 is unmapped (NO_EVAL); commission a positive baseline for a three-stage unit
    cxf: base3.k
  baseline_split_stage_4:
    default: 0.0
    unit: "°C"
    description: Expected rat − sat with four compressor stages running on a clean coil at design airflow. Shipped 0 means stage 4 is unmapped (NO_EVAL); commission a positive baseline for a four-stage unit
    cxf: base4.k
  alarm_delay:
    default: 3600.0
    unit: s
    description: Continuous degradation required before the alarm asserts (60 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: RTU evaporator — reduced capacity plus fan power
  savings_range: "Catrini & Piacentino (2023): up to 47% more fan power when capacity is restored; modelled 13.3% capacity loss at high load."
  climate_sensitivity: cooling-dominant
  runtime_estimation: "waste_kw = (expected_split − actual_split) / expected_split × rtu_kw"
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:711ff6e3117767c55d8c89616acb45386c349c123ea295082128f05e65f18368"
  engine_version: "0.13.0"
  spec_id: "spec:fnv1a128:58bd92ec6de3c39779a539796a52b866"
  mutants: { caught: 6, total: 6 }
---

## Description

Compare the return-to-supply temperature drop with the clean-coil baseline for
the running compressor stage at design airflow. A persistently small drop can
indicate lost cooling capacity. Two temperatures and a stage code identify the
symptom; they cannot distinguish a fouled coil from the other diagnoses below.

## Detection Logic

```
actual_split   = rat − sat
expected_split = baseline_split_stage_1  if comp_stage = 1        (8 K)
                 baseline_split_stage_2  if comp_stage = 2        (12 K)
                 baseline_split_stage_3  if comp_stage = 3        (0 = unmapped)
                 baseline_split_stage_4  if comp_stage = 4        (0 = unmapped)
                 0 otherwise
yStageOk       = expected_split > 0
denominator    = expected_split if yStageOk else 1 K
degradation    = (expected_split − actual_split) / denominator

yFault   = degradation > split_degradation_threshold AND yStageOk,
           sustained for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![RTU-0002 block graph](diagram.svg)

An off or unmapped stage, or a nonpositive selected row, yields `yStageOk =
false` and `yFault = false`: NO_EVAL. On a stage-change tick, the new row
determines whether persistence continues. A 5 K split is degraded on **both**
shipped positive rows and accrues one continuous hour across a switch. A 7 K
split is degraded on stage 2 but clears immediately on stage 1. Returning to
stage 2 then starts a fresh hour. The same hour is required at initialization
(`delayOnInit = true`).

## Possible Diagnoses

1. Evaporator coil fouled — dust and lint bridging the fins, usually downstream
   of a filter that was never changed; a loaded filter alone gives the same
   reading and is the cheapest thing on this list to rule out
2. Low refrigerant charge from a leak, which shrinks the split the same way
3. Evaporator fan motor or drive degradation cutting airflow — belt slip, a
   failing motor, or a dirty blower wheel
4. Iced evaporator coil, itself usually a symptom of low charge or low airflow

## Energy Impact

EFFICIENCY_LOSS, MEDIUM confidence, BASELINE_COMPARISON. The degradation
fraction the rule already computes is the estimator:
`waste_kw = (expected_split − actual_split) / expected_split × rtu_kw`, treating
the capacity shortfall as proportional extra runtime at the unit's rated draw.
Catrini & Piacentino (2023) found up to 47% additional fan power where a
variable-speed unit compensated for fouling. Their separate high-load model
gave a 13.3% capacity loss. Neither figure supplies fixed-stage baselines.

## Emissions Impact

Scope 2, PROXY_EMISSIONS, MEDIUM confidence; typically 300–2,000 kg CO₂e/yr for
a commercial packaged unit, scaling with tonnage and cooling hours. Emissions
follow the added compressor and fan electricity, so the avoided-emissions basis
is the marginal operating emissions rate (MOER) — fouling costs most on hot
afternoons, when the grid is dirtiest and the unit runs longest.

## Deviations

- The reference supplies clean-coil splits for stages 1 and 2 only. The
  library reserves codes 3 and 4 without extrapolating a baseline. Commission
  each higher stage at design airflow, set its `base3.k` or `base4.k`, then
  emit and verify the site graph. Changing a row changes the subject's content
  ID. The [commissioning replays](../../../evidence/RTU-0002/README.md) use
  distinct test subjects; the bundle receipt covers only the shipped rows.
- **The four baselines state no smallest value.** Zero is a setting here: it leaves
  a stage unmapped, and stages 3 and 4 ship with it. A `min` above zero would
  forbid that. The graph guards the divisor at zero only, so set a mapped row to
  the split measured on the unit, several kelvins, and never below 1.2 K. Two
  sensors good to ±0.2 K differ by up to about 0.28 K (root sum of squares), and
  25% of 1.2 K is 0.30 K. A row of 0.5 K makes every ordinary split look better
  than its baseline, so the rule stays silent with `yStageOk` true, and Checked
  execution refuses the frame of a row near 1e-310.
  [#363](https://github.com/jscott3201/open-control-library/issues/363) adds the
  limit to the graph: a stage will then count as mapped from 1.2 K on.
- The reference playbook says “25% or greater”; the detector uses strict
  `> 0.25`. Exactly 6 K on stage 1 or 9 K on stage 2 is evaluable and clear.

## Notes

Start at the filter: it reproduces the fouled-coil signature exactly and costs
minutes to rule out. If a fresh filter does not restore the split, the question
is airflow versus refrigerant, and the two separate at the unit — airflow shows
in static pressure across the coil, charge shows in superheat and subcooling at
the service ports. Neither is visible from the points this rule reads.

The [rtu-compressor-refrigerant](../../../playbooks/rtu-compressor-refrigerant.md)
playbook orders the remediation (filter, coil cleaning, fan motor, ice) and
tests resolution at the split returning to within 15% of baseline — tighter than
the 25% this rule alarms at, so a coil cleaned back to 20% degraded clears the
alarm without being fixed. RTU-0007 (condenser airflow restriction) is the
condenser-side counterpart: its stage-and-OAT baseline ships as the
host-fitted point `cond_split_baseline`, and its own resolution-vs-alarm
gap mirrors this one.

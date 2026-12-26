---
schema: ocl/card/v1
kind: fault
derived_from: null
id: RTU-0002
name: Low cooling capacity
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
  - "NIST SP 1087, Kim, Yoon, Payne & Domanski, *Cooling Mode Fault Detection and Diagnosis Method for a Residential Heat Pump*, NIST, October 2008: §5.1 Table 5.2 and Table 5.1(a) (a rooftop unit, after Breuker & Braun 1998b), the direction of the evaporator air temperature change under each fault"
  - "Ebrahimifakhar et al. (2020), Data-driven fault detection and diagnosis for packaged rooftop units using statistical machine learning classification methods, doi:10.1016/j.enbuild.2020.110318"
g36: null
clusters: []
suppresses: []
suppressed_by: [RTU-0003]
related: [RTU-0003, RTU-0007, RTU-0008, RTU-0010, RTU-0011]
playbooks: [rtu-compressor-refrigerant]
operating_states: "mechanical cooling, compressor stage 1-4 with a commissioned baseline of at least 1.2 K for that stage"
preconditions: "Measure each baseline on this unit with the same mixed and supply air sensors that the rule reads, at the airflow at which that stage really runs, on a day with ordinary humidity for the site. Where a stage runs at more than one fan speed, each speed needs a baseline of its own; the rule holds one per stage, so the host reports NO_EVAL at any other speed. A stage is NO_EVAL until its baseline has been measured on this unit. The shipped 8 K and 12 K never count as measured; a measured value that happens to be 8 K or 12 K does. The host records for each stage that it was measured, because the graph cannot tell: yStageOk is true at the shipped values, so that output alone is not enough. The mixed air sensor must measure the air that enters the cooling coil, after outdoor and return air have mixed. A unit without that sensor is not judged: do not map return air or a computed value in its place. A mixed or supply air sensor that drifts or is badly placed can hide a reduced split or mimic one. The supply air sensor also sees anything after the cooling coil: while hot gas reheat or a heating section runs together with cooling, the host reports NO_EVAL. Drive the graph during pull-down. For 15 min after a start, a change of stage or fan speed, or the end of reheat or heating, the host masks the outward verdict as NO_EVAL without pausing or resetting graph persistence. A settling time that is too short gives false alarms. Running on finds the fault more often than a fresh start, but not every time. Suppress the result while sensor integrity rule RTU-0003 is active, and start this rule fresh when that one ends."
points:
  - Mixed_Air_Temperature_Sensor
  - Supply_Air_Temperature_Sensor
  - Stages_Status__Compressor
outputs:
  - name: yFault
    description: True while the measured temperature split has stayed more than split_degradation_threshold below the baseline for the running stage, for at least alarm_delay
  - name: yStageOk
    description: Evaluability signal — true only when comp_stage is an exact integer 1-4 and the baseline commissioned for that stage is at least 1.2 K; false means NO_EVAL and the host must ignore yFault (which stays false)
params:
  split_degradation_threshold:
    default: 0.25
    unit: "1"
    description: Fractional shortfall of the measured split against the stage baseline that counts as low cooling capacity (0.25 = 25% below baseline)
    cxf: ratioHigh.t
  baseline_split_stage_1:
    default: 8.0
    unit: "°C"
    description: Expected mat − sat with one compressor stage running on a healthy unit, measured at the airflow at which that stage really runs
    cxf: base1.k
  baseline_split_stage_2:
    default: 12.0
    unit: "°C"
    description: Expected mat − sat with two compressor stages running on a healthy unit, measured at the airflow at which that stage really runs
    cxf: base2.k
  baseline_split_stage_3:
    default: 0.0
    unit: "°C"
    description: Expected mat − sat with three compressor stages running on a healthy unit, measured at the airflow at which that stage really runs. Shipped 0 means stage 3 is unmapped (NO_EVAL), as is every value below 1.2; commission a baseline for a three-stage unit
    cxf: base3.k
  baseline_split_stage_4:
    default: 0.0
    unit: "°C"
    description: Expected mat − sat with four compressor stages running on a healthy unit, measured at the airflow at which that stage really runs. Shipped 0 means stage 4 is unmapped (NO_EVAL), as is every value below 1.2; commission a baseline for a four-stage unit
    cxf: base4.k
  alarm_delay:
    default: 3600.0
    unit: s
    description: Continuous degradation required before the alarm asserts (60 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: RTU compressors — longer running time for the same cooling
  savings_range: "No generic savings range claimed for this finding. The figures this card carried before (Catrini & Piacentino 2023) are for a fouled evaporator coil, which this rule does not detect."
  climate_sensitivity: cooling-dominant
  runtime_estimation: "waste_kw = (expected_split − actual_split) / expected_split × rtu_kw, at most rtu_kw"
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:c554ea04094ead971bb35cbd72e861516982d6c0b775132a82f5d8cbd1640a57"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:4c1cf1c676ea5cad21aff221ec3faa0e"
  mutants: { caught: 10, total: 10 }
---

## Description

A compressor stage that works takes a known number of kelvins out of the air
that crosses its coil. This rule compares the temperature drop from mixed to
supply air with the baseline for the running stage, and alarms when the drop has
stayed more than 25% short for an hour. That is low cooling capacity: lost
refrigerant, a weak compressor, a restricted liquid line, or a stage that is on
and does not run. The rule measures where the air enters the coil, so the amount
of outdoor air does not shift the measuring point. Its humidity still counts: the
more water the coil condenses, the smaller the drop.

Airflow moves the drop too, in both directions. Less air than at commissioning
raises it, so a fouled coil, a loaded filter or a weak fan is **not detected
here**. More air lowers it and can raise this alarm with **no capacity lost**.

## Detection Logic

```
actual_split   = mat − sat
expected_split = baseline_split_stage_1  if comp_stage = 1        (8 K)
                 baseline_split_stage_2  if comp_stage = 2        (12 K)
                 baseline_split_stage_3  if comp_stage = 3        (0 = unmapped)
                 baseline_split_stage_4  if comp_stage = 4        (0 = unmapped)
                 0 otherwise
yStageOk       = expected_split ≥ 1.2 K
denominator    = expected_split if yStageOk else 1 K
degradation    = (expected_split − actual_split) / denominator

yFault   = degradation > split_degradation_threshold AND yStageOk,
           sustained for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![RTU-0002 block graph](diagram.svg)

An off or unmapped stage, or a selected row below 1.2 K, yields `yStageOk =
false` and `yFault = false`: NO_EVAL. The divisor is then 1 K, so it is never
below 1 K and no baseline makes the division fail.

**The hour must be unbroken.** Every compressor stop starts it again, so a unit
that cycles, and never runs 60 minutes without a stop, is not judged. Its silence
does not mean that it is healthy. On a stage-change tick the new row determines
whether persistence continues. A 5 K split is degraded on **both** shipped rows and
accrues one continuous hour across a switch. A 7 K split is degraded on stage 2 but
clears immediately on stage 1; returning to stage 2 starts a fresh hour. The same
hour is required at initialization (`delayOnInit = true`). The vectors assert the
tick at which the hour ends, which catches a delay one step too long or too short.

## Possible Diagnoses

1. Low refrigerant charge from a leak. RTU-0008 reads it from superheat and
   subcooling where the unit has those sensors
2. Weak compressor: worn or leaking valves pump less refrigerant at the same speed
3. Liquid line restriction: a plugged filter-drier, a kinked line or a clogged
   metering device starves the coil
4. A stage that is on and does not run: a failed contactor or capacitor, an open
   safety, or a stage status that only repeats the command
5. Restricted condenser airflow, which also lowers the drop. RTU-0007 looks for it
6. More supply airflow than when the baseline was measured: a speed control fault,
   a drive in bypass, a changed sheave or speed tap. **The capacity is not lost.**
   The same heat taken out of 1.45 times the air turns 8 K into 5.5 K, 31% short. A
   real coil takes out somewhat more heat then, so it needs a larger rise to alarm
7. A sensor: the mixed air sensor reads cold or the supply air sensor reads warm.
   The mixed air sensor may have drifted or sit in a badly mixed spot
8. A baseline measured under other conditions, above all in drier air. In humid air
   the coil spends more of its capacity on condensing water

A fouled coil, a loaded filter and a weak or slipping fan are not on this list.
They raise the drop and leave the rule silent. Ice can show either way: ice that
blocks the air raises the drop, and a coil iced by low charge can lower it.

## Energy Impact

EFFICIENCY_LOSS, MEDIUM confidence, BASELINE_COMPARISON. The degradation
fraction the rule already computes is the estimator:
`waste_kw = (expected_split − actual_split) / expected_split × rtu_kw`, treating
the capacity shortfall as proportional extra runtime at the unit's rated draw.
The fraction passes 1 when supply air is warmer than mixed air. Count `rtu_kw` at
most, because the unit draws no more than that. Do not use the estimate when the
cause is too much airflow (diagnosis 6): the capacity is then still there. No
generic savings range is claimed: the figures this card carried before are for a
fouled coil (see Deviations).

## Emissions Impact

Scope 2, PROXY_EMISSIONS, MEDIUM confidence. No annual figure is claimed; the
former range was stated for a fouled coil. Emissions follow the added compressor
and fan electricity, so the avoided-emissions basis is the marginal operating
emissions rate (MOER). Lost capacity costs most on hot afternoons, when the unit
runs longest and the grid is often dirtiest.

## Deviations

- **The finding is low cooling capacity, not a fouled coil.** The reference names
  this test evaporator coil fouling. SP 1087, Table 5.2, has the evaporator air
  temperature change rise for an indoor airflow fault, and fall for lost
  refrigerant, a leaking compressor valve and, once the expansion valve can no
  longer make up for it, a restricted liquid line. Table 5.1(a) shows the same for a
  rooftop unit. The test is the reference's; its name and causes are corrected
  ([#363](https://github.com/jscott3201/open-control-library/issues/363)).
- **Mixed air, where the reference takes return air.** Outdoor air shifts
  return minus supply by its share of the airflow times the difference between
  outdoor and return air. At 38 °C outdoors, 24 °C return and 30% outdoor air, a
  healthy stage 2 reads 7.8 K that way and alarmed. In cool weather the same shift
  hid a weak coil. A baseline measured against return air must be measured again.
- The reference supplies baselines for stages 1 and 2 only, as return minus
  supply air. They ship unchanged and are placeholders: a stage is NO_EVAL until its
  baseline has been measured on the unit. `yStageOk` is true at the shipped values,
  so the host records for each stage that it was measured. The library reserves
  codes 3 and 4 without extrapolating a baseline.
  Commission each higher stage at the airflow at which it really runs, set its
  `base3.k` or `base4.k`, then emit and verify the site graph. Changing a row
  changes the subject's content ID. The
  [commissioning replays](../../../evidence/RTU-0002/README.md) use distinct test
  subjects; the bundle receipt covers only the shipped rows.
- **A stage counts as mapped from a baseline of 1.2 K, 1.2 K included.** For two
  sensors good to ±0.2 K, the error of the split is about 0.28 K as the root sum of
  squares and 0.4 K at worst, when both are off in opposite directions. The limit
  rests on the first: 25% of 1.2 K is 0.30 K. The worst case would need 1.6 K. The
  value belongs to the 25% threshold: a lower threshold needs a larger baseline,
  about 0.28 K divided by the threshold. Mixed air needs more in practice, because
  it is seldom even across the duct. Use the split measured on the unit, several
  kelvins.
- **The 1.2 K is fixed in the graph (`baselineLow.t`) and is not a card
  parameter.** The four baselines state no `min` either, because zero is a setting
  here: it leaves a stage unmapped, and stages 3 and 4 ship with it. Before, every
  value above zero counted as mapped. With a row of 0.5 K, any ordinary split looked
  healthy, and the rule stayed silent with `yStageOk` true.
- **One number per stage does not follow the weather.** SP 1087 predicts the
  healthy value from outdoor temperature, indoor temperature and indoor dew point.
  A fixed baseline is a simplification, and the 25% threshold has to cover it.
- **The energy and emissions figures left with the old name.** Catrini &
  Piacentino (2023, doi:10.1016/j.applthermaleng.2023.121159) measured a
  variable-speed unit with a fouled evaporator. They say nothing about lost
  refrigerant or a weak compressor, and supply no fixed-stage baseline.
- The reference playbook says “25% or greater”; the detector uses strict
  `> 0.25`. Exactly 6 K on stage 1 or 9 K on stage 2 is evaluable and clear.

## Notes

Check the two sensors first, then that every stage that reports on also runs, then
that the supply fan turns at the speed the baseline was measured at. Only then put
gauges on the unit: charge, compressor and liquid line separate by superheat,
subcooling and pressures at the service ports, and none of these is visible from
the points this rule reads. Nor is the airflow.

A sensor error works in both directions. A mixed air sensor that reads warm, or a
supply air sensor that reads cold, makes the drop look larger and can **hide** a
shortfall. The reverse fakes one. A constant error largely cancels, because the
baseline carries it too; a later drift does not, and nor does a single probe whose
spot sees more outdoor air when the damper moves. An averaging element across the
duct reduces that. A unit with no mixed air sensor is not judged at all. Return air
in its place brings back the hot-day alarms, and a computed value carries the error
of the outdoor air share it assumes.

RTU-0003 checks the same two sensors and suppresses this rule while it is active,
because the split is then not evidence. Two limits follow. RTU-0003 tolerates a
difference of 3 K on an idle unit, so its silence does not prove either sensor to
within the 25% this rule judges. And when supply air leaves more than 1 K
*warmer* than mixed air with a compressor on, RTU-0003 reports it first; its
causes include a compressor that moves no refrigerant.

The [rtu-compressor-refrigerant](../../../playbooks/rtu-compressor-refrigerant.md)
playbook orders the remediation and tests resolution at the split returning to
within 15% of baseline. That is tighter than the 25% this rule alarms at, so a
unit brought back to 20% short clears the alarm without being fixed. RTU-0007
(condenser airflow restriction) has the same gap on the condenser side.

---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0017
name: Economizer not operational when favorable
equipment: ahu
status: verified
phase: 1
method: rule
severity: 3
category: CRITICAL_WASTE
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §9, AHU-0017"
  - "PNNL-27338 §3"
  - "PNNL EEM-06"
  - "Cowan 2004 (54% of RTUs)"
  - "Sibling precedent: AHU-0006 (delta_min and yTempDeltaOk)"
g36: null
clusters: [CLU-03]
suppresses: []
suppressed_by: []
related: [AHU-0009, AHU-0011, AHU-0034]
playbooks: [economizer-failure]
operating_states: "OS 4 (mechanical cooling)"
preconditions: "Supply fan running. The rule applies only where the economizer changes over on a comparison of outdoor with return air temperature. On a unit that changes over at a fixed outdoor temperature it reports a fault while the unit works as designed: do not bind it there (jscott3201/open-control-library#221 is about those units). econ_damper_threshold must be set for each unit, above its highest minimum outdoor air position; until then a damper parked at a minimum of 25% or more is never reported. The temperature-difference gate is signalled in-rule by yTempDeltaOk; when it is false the verdict is NO_EVAL, not healthy. Hosts also gate on OAT sensor quality — a control sensor biased high can lock out free cooling while an independent, valid OAT input still shows favorable conditions (diagnosis 4). When any gate is unmet the verdict is NO_EVAL, not healthy."
points:
  - Outside_Air_Temperature_Sensor
  - Return_Air_Temperature_Sensor
  - Valve_Position_Command__Cooling_Valve
  - Damper_Position_Command__Outside_Damper
outputs:
  - name: yFault
    description: True while the outdoor-to-return temperature difference has been large enough to evaluate, outdoor conditions have favored economizing, mechanical cooling has run, and the OA damper has stayed below econ_damper_threshold, all continuously for at least alarm_delay
  - name: yTempDeltaOk
    description: Evaluability signal — true when |rat − oat| exceeds delta_min; false means NO_EVAL and the host must ignore yFault
params:
  temp_deadband:
    default: 1.0
    unit: "°C"
    description: Margin by which return air must be warmer than outdoor air before economizing counts as worthwhile. It gives the comparison its direction. Its size has no effect below delta_min, because the rule judges only above that
    cxf: ddbFav.t
  delta_min:
    default: 6.0
    unit: "°C"
    description: The rule judges only while |rat − oat| is above this; at or below it the error of the two sensors can decide which air reads cooler. Default 6.0 °C is AHU-0006's value (G36's dTMIN)
    cxf: deltaOk.t
  cooling_enabled_threshold:
    default: 10.0
    unit: "%"
    description: Cooling valve command above which mechanical cooling counts as active
    cxf: clgOn.t
  econ_damper_threshold:
    default: 25.0
    unit: "%"
    description: OA damper command below which the damper counts as parked at minimum position. Set it for each unit, above its highest minimum position; the default is silent at a minimum of exactly 25%
    cxf: dmprLow.t
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (30 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: AHU mechanical cooling energy
  savings_range: "No generic savings range claimed for this finding; PNNL-27338 §3’s 5–20% of cooling energy is an economizer-fault family result, not a prediction for this member"
  climate_sensitivity: cooling-dominant
  runtime_estimation: "waste_kw ≈ clg_vlv_cmd/100 × ahu_clg_capacity_kw — a command-scaled proxy only: it assumes delivered mechanical cooling scales linearly with valve command, which a host must validate at comparable load before using it. Preferred: metered chiller/compressor kW during flagged hours against a comparable free-cooling counterfactual. ahu_clg_capacity_kw is host-supplied nameplate/design capacity (kW thermal unless stated), not a measurement; converting thermal load to electric kW needs equipment efficiency."
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
validation:
  - kind: simulation_tpr
    harness: simharness/v1
    date: 2026-08-18
    fleet: "TPR physics-level: FaultModel:TemperatureSensorOffset:OutdoorAir +/-4 degC patched into the epJSON (controller acts on the biased sensor; FDD replays true node values), B2B OfficeMedium-4004 July week, 3 loops; failures = missed detections"
    scenarios: 3
    failures: 0
    notes: "+4 degC controller offset (locks out economizing early): detected 3/3 loops, ~3-4 h on two; correctly silent at -4. Envelope rules stayed silent — physically consistent sensors — the exact complement of the input-bias campaign. This run measured the rule's earlier graph, which judged at any difference above 1 °C; the present graph has not been swept"
  - kind: simulation_tpr
    harness: simharness/v1
    date: 2026-08-18
    fleet: "TPR: +/-3 degC OAT bias injected into replay inputs (faulted-sensor-as-seen-by-FDD), B2B OfficeMedium-4004 July week, 3 VAV loops; failures = missed detections; baseline-confounded rules excluded from attribution"
    scenarios: 3
    failures: 0
    notes: "-3 degC direction: detected 3/3 loops within ~40 min of the first gated window; correctly silent at +3 (direction mirror of AHU-0034). This run measured the rule's earlier graph, which judged at any difference above 1 °C; the present graph has not been swept"
  - kind: simulation_fpr
    harness: simharness/v1
    date: 2026-08-18
    fleet: "B2B OfficeMedium x8 ASHRAE climate zones (1-8), one July + one January week, 3 VAV loops each, host-gated (fan + OS)"
    scenarios: 32
    failures: 0
    notes: "This run measured the rule's earlier graph, which judged at any difference above 1 °C; the present graph has not been swept. Its delta_min gate can only remove alarms"
verified:
  content_id: "oce:canon1:a4e01949731a275a62462e77420f2aaf55f11576bf49160539acfcc75e3bc31b"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:d817a1f523e43679f922948fcdbbc2ad"
  mutants: { caught: 11, total: 11 }
---

## Description

Outdoor air is cool enough to do the cooling for free, but the outdoor-air damper
sits at or near its minimum position while the cooling coil runs. Every kilowatt the
compressor or chiller spends in that state buys cooling the economizer was standing
by to provide at fan power alone. For scale only: Cowan's 2004 survey of packaged RTU economizers found at least
one fault on 54% of the units surveyed — an RTU population, not an AHU prevalence,
and not a rate for this specific failure direction. Trigger rule for CLU-03 (Economizer Failure) — fix it first, then
check AHU-0009 and AHU-0011 in their applicable operating states. Both compare
outdoor temperature with the SAT setpoint; damper position alone does not establish
either fault.

## Detection Logic

```
yTempDeltaOk   = |rat - oat| > delta_min               (false ⇒ host reports NO_EVAL)
econ_favorable = (rat - oat) > temp_deadband

yFault = econ_favorable
     AND clg_vlv_cmd > cooling_enabled_threshold
     AND oa_dmpr_cmd < econ_damper_threshold
     AND yTempDeltaOk
     sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0017 block graph](diagram.svg)

`ddbFav` tests which air is cooler (`rat - oat` above `temp_deadband`), and
`deltaOk` tests whether the two sensors are far enough apart to say so. `deltaOk`
is both the output `yTempDeltaOk` and the last condition before the timer, so
`yFault` is false whenever the host is told to disregard it, and time at a
difference too small to judge never counts toward the alarm. While `temp_deadband`
is at or below `delta_min`, only its direction matters and its size changes nothing.
All four comparisons are strict: a damper at exactly 25% or a cooling valve at
exactly 10% does not trip the rule, and a difference of exactly 6.0 °C is not
judged. `persist` requires 30 minutes of continuous violation — long enough to
ride out damper strokes and changeover transitions — and any interruption
restarts the timer; `delayOnInit = true` makes a violation already present at
engine start wait out the full window.

## Possible Diagnoses

1. Economizer control sequence disabled or misconfigured in the BAS
2. OA damper stuck at minimum — a disconnected linkage or bound blades require
   position or inspection evidence. A low command alone cannot diagnose either.
3. Damper actuator failure — check actual position against command. This rule tests
   a low command; a damper mechanically stuck at minimum despite an open command is
   invisible here.
4. OAT sensor error, reading higher than actual, which locks out changeover
5. Economizer lockout active when it should not be (seasonal or manual)

The outdoor sensor this rule reads can also create the alarm by reading low, when
outdoor air is in truth no cooler than return air and the damper is right to be at
minimum.

## Energy Impact
CRITICAL_WASTE, PROXY_ESTIMATION. The rule reads a cooling valve *command*, not
delivered cooling, airflow, or metered power. The command-scaled form

```
waste_kw ≈ clg_vlv_cmd/100 × ahu_clg_capacity_kw
```

assumes delivered mechanical cooling scales linearly with command; validate
that at comparable load, or prefer metered chiller/compressor kW during flagged
hours against a comparable free-cooling counterfactual. `ahu_clg_capacity_kw`
is host-supplied design capacity, and thermal kW converts to electric kW only
through equipment efficiency. PNNL-27338 §3's 5–20% of cooling energy covers
economizer faults as a class; no percentage is claimed for this member.

## Emissions Impact
Scope 2, PROXY_EMISSIONS; no annual figure is claimed. The displaced energy is
electric compressor or chiller work (Scope 2). A site estimate needs the change in
purchased kWh (from metered power, or the command-scaled proxy above with its stated
assumptions) multiplied by the marginal operating emissions rate (MOER) for those
hours, not an annual average factor.

## Deviations

- **Energy/emissions classification (catalog correction, GitHub #165).** The finding rests on an actuator command and damper command, not measured cooling energy (was DIRECT_MEASUREMENT/DIRECT_EMISSIONS); classified PROXY_ESTIMATION/PROXY_EMISSIONS, with the PNNL family percentage and all annual kg figures removed as member predictions. The confidence, HIGH before, is MEDIUM because the outdoor sensor this rule reads can create the alarm by reading low (Possible Diagnoses).

- The reference's `econ_type` enum (`DDB` | `HL_DB`, default `DDB`) defines a
  fixed high-limit branch this library does not support. Only differential
  dry-bulb changeover is encoded; enthalpy or fixed high-limit changeover
  needs its own rule, not another value here.
- **Evaluability is an output, not just a precondition**
  ([#323](https://github.com/jscott3201/open-control-library/issues/323)). The
  `|rat - oat|` test is computable from this rule's own inputs, so SCHEMA.md
  requires exposing it as `yTempDeltaOk`. Without it the rule alarmed at a
  difference of 1.5 °C, which the error of two sensors can make alone. A false
  `yFault` under a false `yTempDeltaOk` means "unknown", not "healthy".
- `delta_min` is adopted, not transcribed: 6.0 °C is AHU-0006's value. PNNL-27338
  uses 5 °F (2.8 °C) for its outdoor-air-fraction work. The larger value costs
  coverage: with return air at 22 °C, an economizer that stays shut in 16 to 21 °C
  weather is not judged. A site may lower it here and in AHU-0034 once it has
  compared the two sensors, but not below their combined error.
- The OS-4 (mechanical cooling) operating-state restriction is declared for host
  enforcement rather than encoded in the block graph — operating state and data
  quality stay out of the rule, which computes the fault given valid data.
- All four comparisons are strict (`>`, `>`, `>`, `<`); the reference does not
  specify boundary behavior, so the library's strict convention applies. Readings
  in tenths of a degree can land just above the limit: 21.1 − 15.1 is
  6.000000000000002 in binary and is judged.
- `temp_deadband` is one card parameter bound to the single live comparator
  (`ddbFav.t`), matching the reference's single deadband. It is kept because it
  carries the direction, and because a site may set it above `delta_min` to ask
  for a larger margin in the favorable direction alone. At the defaults no
  scenario can reach its limit of 1.0 °C, so no vector tests its strictness.
- `econ_damper_threshold` is set for each unit; the default of 25% is only a
  starting value. The rule is silent on a unit whose minimum position is exactly 25% and
  alarms at 24% (both replayed). Set it above the highest minimum position the
  unit uses, or a damper parked there is never reported.
- `persist.delayOnInit = true` (Modelica/CDL default is `false`), the library's
  standing choice: a violation already present at load waits out the full 30
  minutes instead of alarming on the first tick after a controller restart.

## Notes

Only differential dry-bulb changeover is supported: the graph carries the
single `ddbFav` comparator on `rat - oat`, and verification covers that
comparison. The reference's fixed high-limit branch is not encoded here: a unit
whose economizer changes over on a fixed limit is out of scope for this rule. Such a
limit is a value that each site enters from its own controller. The site's energy
code and edition say what it should be; Guideline 36 points there too (36-2018
§5.1.17.1).

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
biased control vs diagnostic oat; command echo vs position/flow evidence.

**Evidence.** oat is the diagnostic sensor vs rat: record its identity/quality
separately from the control sensor (biased-high control oat locks out free
cooling invisibly if the same sensor feeds both — record that blind spot; do
not claim diagnosis 4 from it). Commands only: a stuck damper/linkage claim
needs damper position feedback or outdoor-air flow (AHU-0020), not oa_dmpr_cmd
alone.

**State.** Fan/OS#4 gate loss withholds the verdict and discards persistence;
full delay re-runs on resumption. The difference needs no host gate: the graph
restarts its own timer, so keep feeding samples while yTempDeltaOk is false.
Once it is true again, a false yFault shows a healthy unit only after a full
alarm_delay. Invalid samples are not fed and break continuity (timers restart on
recovery); rebinding starts a new instance.

**Verdict.** yTempDeltaOk false, unquality-gated oat, or a unit that does not
change over against return air → NO_EVAL.

---
schema: ocl/card/v1
kind: fault
derived_from: null
id: FPB-0004
name: Terminal fan airflow degradation
equipment: fpb
status: verified
phase: 3
method: statistical
severity: 3
category: EFFICIENCY_LOSS
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "LBNL FDD simulated FPU dataset, DOI 10.25984/1881324 — PFPU/SFPU topology and restricted-fan-flow fault class; future empirical replay source, not threshold evidence"
  - "Library host-baseline precedent PMP-0006 — positive-baseline cross-multiplied residual, numerical validity output, and explicit model-readiness obligations"
  - "Library-authored thresholds and persistence; no cited source publishes 50 L/s, 20%, or 900 s as portable FPB limits"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [FPB-0007, FPB-0008, FPB-0002, FPB-0005, FPB-0006]
playbooks: [fan-powered-terminal-faults]
operating_states: "stable automatic PFPU or SFPU fan operation with proven fan status and a ready same-path expected-airflow model"
preconditions: "fan_airflow_expected is host-fitted on a known-good period, frozen/versioned, fresh, and in-domain for the current fan command/speed, pressure, subtype, damper/topology, and operating state. Actual and expected must represent the same fan path: PFPU fan/plenum branch; SFPU series-fan path. fan_status must prove the same fan. Exclude startup, speed/mode/damper transitions, smoke operation, maintenance, local control, and invalid airflow sensing. During a speed, mode or damper transition the host reports NO_EVAL but keeps feeding the graph, so that the alarm delay runs on. The settling time is a site value that covers the longest normal transient; if it is not known, the verdict is NO_EVAL after such a change. A settling time that is too short gives false alarms. Running on finds the fault more often than a fresh start, but not every time. After every other gate the rule starts fresh. minimum_expected_airflow is adoption-blocking. yBaselineOk proves only numerical positivity; other unmet obligations are NO_EVAL, not healthy."
points: [Fan_On_Off_Status__Fan, Air_Flow_Sensor__Fan, Expected_Fan_Air_Flow]
outputs:
  - name: yFault
    description: True after proven fan operation and a valid expected baseline remain more than the allowed airflow fraction above actual delivery for sustained_duration
  - name: yBaselineOk
    description: "Evaluability flag — true only when fan_airflow_expected is strictly above minimum_expected_airflow. FALSE MEANS NO_EVAL"
  - name: yAirflowLow
    description: Diagnostic sub-condition flag; true when a numerically valid expected baseline exceeds actual fan-path airflow by more than the allowed fraction. False never means NO_EVAL
params:
  minimum_expected_airflow:
    default: 50.0
    unit: L/s
    description: "NO_PORTABLE_DEFAULT and adoption-blocking expected-airflow floor; equality is NO_EVAL."
    cxf: baselineOk.t
  max_airflow_drop_fraction:
    default: 0.20
    unit: "1"
    description: "ADOPTED_TUNABLE maximum actual-flow deficit as a fraction of positive expected flow; strict comparison."
    cxf: allowance.k
  sustained_duration:
    default: 900.0
    unit: s
    description: "ADOPTED_TUNABLE continuous low-delivery duration; commission against fan and baseline response."
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: terminal fan path, served airflow, and any compensating primary-air or reheat response
  savings_range: "Not directly estimated; airflow-deficit hours rank degraded terminals but do not establish fan-power savings"
  climate_sensitivity: both
  runtime_estimation: "PROXY_ESTIMATION only: integrate positive expected-minus-actual fan-path airflow over evaluable fault hours. Do not convert to kWh without pressure/power and a causal model."
emissions: {scope: "2", method: QUALITATIVE_EMISSIONS}
verified:
  content_id: "oce:canon1:bbee0cf153274204448759712c351514cd55fbad002dd5734daccc2a77bb29e3"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:6e8228d7e5a329ba8551dbf72714de1d"
  mutants: { caught: 3, total: 3 }
---

## Description

This rule detects fan-path airflow materially below a known-good, current-condition
baseline while the terminal fan is proven on. It reports delivery degradation,
not a specific dirty filter, fan, belt, damper, voltage, or sensor cause.

## Detection Logic

```
baseline_ok = fan_airflow_expected > minimum_expected_airflow
residual    = fan_airflow_expected - fan_airflow
allowance   = fan_airflow_expected * max_airflow_drop_fraction
airflow_low = baseline_ok AND residual > allowance
yBaselineOk = baseline_ok
yAirflowLow = airflow_low
yFault      = fan_status AND airflow_low, sustained for sustained_duration
```

![FPB-0004 block graph](diagram.svg)

Cross-multiplication makes the relative test safe without a `Divide`; all
comparisons are strict and persistence uses `delayOnInit=true`.

## Possible Diagnoses

1. Restricted intake/discharge, dirty filter, or obstructed fan-path damper.
2. Fouled/damaged wheel, slipping belt/coupling, low speed, voltage, or torque limit.
3. Different fan configuration, pressure, or subtype state than the baseline.
4. Actual/expected path mismatch, bad sensor, stale model, or degraded training data.

## Energy Impact

Low delivered airflow can extend fan/reheat/primary-air operation or miss load.
The residual is a delivery proxy, not measured power; no kWh is claimed.

## Emissions Impact

Scope 2 qualitative through fan and compensating HVAC electricity.

## Deviations

- **No Divide block is used.** Cross-multiplication is equivalent in the positive expected-flow domain and structurally safe at zero.
- **The expected point is site-fitted, not a universal fan curve.** Readiness, training, features, path scope, and domain checks remain host obligations.
- **All defaults require commissioning.** 50 L/s is adoption-blocking; 20% and 900 s are adopted tunables.
- **Proof remains related rather than a suppressor.** An FPB-0007 alarm (commanded, not proven) invalidates the premise. Under an FPB-0008 alarm (running without a command) this degradation signature can stay meaningful.
- **No empirical FPR/TPR is claimed.** LBNL mapping/replay is deferred to PR11.

---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0030
name: Excess outdoor air during heating mode
equipment: ahu
status: verified
phase: 2
method: rule
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §9, AHU-0030"
  - "Schein et al. 2006 (APAR)"
  - "PNNL-27338"
  - "Gunay 2023"
g36: null
clusters: []
suppresses: []
suppressed_by: [AHU-0028]
related: [AHU-0028, AHU-0021, AHU-0006]
playbooks: [economizer-failure]
operating_states: "heating (htg_vlv_cmd is tested in-rule; deeper mode gating stays host-side)"
preconditions: "Supply fan running. MAT must pass its integrity gate (AHU-0028, see suppressed_by) — the reference names that rule as this one's prerequisite, because the outdoor air fraction is a ratio of temperature differences and a biased mixed-air reading moves it directly. The temperature-difference gate is signalled in-rule by yTempDeltaOk; when it is false the verdict is NO_EVAL, not healthy."
points:
  - Outside_Air_Temperature_Sensor
  - Return_Air_Temperature_Sensor
  - Mixed_Air_Temperature_Sensor
  - Valve_Position_Command__Heating_Valve
outputs:
  - name: yFault
    description: True while the heating valve command has exceeded its threshold and the outdoor air fraction more than oa_excess_margin above design, for at least alarm_delay, with the temperature difference large enough to evaluate
  - name: yTempDeltaOk
    description: Evaluability signal — true when |oat − rat| exceeds min_delta; false means NO_EVAL and the host must ignore yFault
params:
  design_min_oa_fraction:
    default: 0.15
    unit: "1"
    description: Design minimum outdoor air fraction the unit should hold while heating (0–1)
    cxf: designConst.k
  oa_excess_margin:
    default: 0.15
    unit: "1"
    description: Tolerance above the design minimum fraction before the excess counts as a fault
    cxf: marginHigh.t
  min_delta:
    default: 6.0
    unit: "°C"
    min: 2.7
    range_basis: "PNNL-27338 (3.3, 3.5 and 3.6) calls this fraction reliable only from a difference of 4 to 5 °F (2.2 to 2.8 K); 2.7 K is the upper end rounded down so that a site can set 5 °F, and with sensors good to ±0.2 K it leaves the fraction known to about ±0.10 by root sum of squares, before stratification in the mixing box, inside this rule's 0.15 margin (see Deviations)."
    description: Minimum |oat − rat| for the fraction to be meaningful; at or below it the rule is not evaluable
    cxf: deltaOk.t
  valve_open_threshold:
    default: 5.0
    unit: "%"
    description: Heating valve command above which the coil counts as heating
    cxf: htgOn.t
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (30 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: AHU heating energy from excess ventilation
  savings_range: "No generic savings range claimed; site estimate only from host-supplied airflow with the formula in runtime_estimation"
  climate_sensitivity: heating-dominant
  runtime_estimation: "excess_htg_kw = (actual_oaf − design_min_oa_fraction) × airflow_m3s × ρ·cp × (rat − oat) — a signed sensible-heating proxy. actual_oaf is inferred from mat/rat/oat and recomputed by the host (the graph exports only Booleans); airflow in m³/s is host-supplied (measured preferred; design value is an assumption, to be stated), as are density and specific heat with units. The sign is preserved: a non-positive term claims no heating waste. Result is thermal kW at the coil, not fuel input."
emissions:
  scope: "1+2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:8fcc18efc0be79fee365a44d1f18e020ffa89c0f0343eb08e5fbc5bbc51e5eb0"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:091be9fd6f32f47483ef6a7f34545886"
  mutants: { caught: 6, total: 6 }
---

## Description

The heating coil is running and the unit is drawing well over its design minimum
outdoor air. This is AHU-0021's measurement narrowed to the operating state
where excess ventilation costs the most: every extra cubic metre arrives at
outdoor temperature and has to be lifted to supply temperature by the coil the
rule is watching — in a −5 °C hour against 22 °C return air, 27 °C of lift on
that share of the airflow. The classic cause is an economizer that never handed
back: dampers open for free cooling in a mild afternoon, outdoor air turns cold
overnight, and the sequence (or a stuck actuator, or a leaking blade seal)
leaves them there while the heating coil compensates. Nothing about it is
uncomfortable, so it survives until someone reads the fuel bill.

## Detection Logic

```
yTempDeltaOk = |oat − rat| > min_delta                (false ⇒ host reports NO_EVAL)
denominator  = oat − rat if yTempDeltaOk else 1 K
oaf          = (mat − rat) / denominator
yFault       = (oaf − design_min_oa_fraction > oa_excess_margin)
               AND (htg_vlv_cmd > valve_open_threshold)
               AND yTempDeltaOk,
               sustained for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0030 block graph](diagram.svg)

The fraction chain is AHU-0021's, unchanged: `matRat` and `oatRat` form the
two differences, `oaf` divides them, and `margin` subtracts the design fraction
so `marginHigh` tests the excess against a single positive threshold. `htgOn`
adds the heating condition and `and1` conjoins it with the excess; `and2` then
gates the whole finding on `deltaOk`, whose output is also the boundary output
`yTempDeltaOk`. `deltaOk` also guards the division, before it: while it is
false, `denominator` replaces `oat − rat` with 1 K, so `oat = rat` never reaches
`oaf` and a host in Checked execution never has a frame refused there. The
quotient it produces then means nothing and may raise `marginHigh`, and `and2`
stops it; above `min_delta` the divisor passes through unchanged. All three
comparisons are strict: the 5% heating-command edge and the fraction edge do not alarm. At exactly `min_delta`, `yTempDeltaOk` is false and the host reports NO_EVAL. `persist` requires 30 continuous
minutes, riding out damper strokes and the mixing transient after a mode change;
`delayOnInit = true` requires the full delay for a condition already true at initialization.

## Possible Diagnoses

1. OA damper stuck partially open
2. OA damper minimum setpoint configured too high
3. Economizer override not releasing after the transition out of free cooling
4. Leaking OA damper seals

## Energy Impact
EXCESS_CONSUMPTION, PROXY_ESTIMATION. The outdoor-air fraction is inferred from
three temperatures, not measured airflow, and the graph exports only `yFault` and
`yTempDeltaOk`. The host-side sensible-heating proxy, with its sign preserved:

```
excess_htg_kw = (actual_oaf − design_min_oa_fraction) × airflow × ρ·cp × (rat − oat)
```

The host recomputes `actual_oaf` and supplies airflow (m³/s; measured
preferred, design value stated as an assumption), density and specific heat.
A non-positive term claims no waste. The result is thermal kW at the heating
coil, not fuel input. No generic percentage is claimed for this finding.

## Emissions Impact
Scope 1 + 2, PROXY_EMISSIONS; no annual figure is claimed. Most of the heating load
is Scope 1 fuel where the plant burns gas (static combustion factor); electric heat
and the extra fan energy are Scope 2 (MOER). Convert only the host-estimated
fuel/kWh change above.

## Deviations

- **Energy/emissions classification (catalog correction, GitHub #165).** The fraction is temperature-inferred and airflow host-supplied (was DIRECT_MEASUREMENT/DIRECT_EMISSIONS); classified PROXY_ESTIMATION/PROXY_EMISSIONS, with the generic percentage, the “15% of buildings” prevalence sentence and all annual kg figures removed. The confidence, HIGH before, is MEDIUM because a mixed air sensor that reads a few degrees low can give the alarm while the true fraction is within the limit (Notes).

- `min_delta` is adopted, not transcribed: the reference states the fraction is
  computed only when `|OAT − RAT| > min_delta` but omits the parameter from its
  tunables table. 6.0 °C matches AHU-0021's `oaf_temp_threshold` so the two
  rules agree on when the shared measurement is meaningful (PNNL-27338 asks
  for at least 4 to 5 °F for the same computation); retune one and retune the other.
- `valve_open_threshold` is likewise absent from the reference's tunables
  table. 5% is what chapter 9 uses everywhere else a valve counts as open
  (AHU-0016, AHU-0025), so "heating" means the same thing chapter-wide.
- The reference writes the test as `oaf > (design_min_oa_fraction +
  oa_excess_margin)`, which would force the two tunables into one summed
  threshold. Feeding the design fraction as `Reals.Sources.Constant.k` and
  comparing the remaining margin against `oa_excess_margin` is algebraically
  identical and keeps both retunable alone.
- Evaluability is an output, not just a precondition: the `|oat − rat|` test is
  computable from this rule's own inputs, so SCHEMA.md requires exposing it as
  `yTempDeltaOk`. A false `yFault` under a false `yTempDeltaOk` means
  "unknown", not "healthy".
- Heating is in-graph because `htg_vlv_cmd` is a measured point; everything
  beyond it — occupancy, unit mode, morning warmup — stays host-side per this
  library's design stance, as in AHU-0017 and AHU-0021.
- All three comparisons are strict (`>`); the reference does not specify
  boundary behavior, so the library's strict convention applies.
- **The smallest `min_delta` counts the sensors' own errors only.** The ±0.10 in
  `range_basis` adds independent errors of ±0.2 K in the three sensors as a root
  sum of squares, for a fraction near 0.15. With all three wrong in the worst
  direction it is ±0.15 at 2.7 K, nearly all of `oa_excess_margin`. Sensor
  placement and stratification in the mixing box come on top, so go near 2.7 °C
  only where the mixed air sensor averages across the duct.
- **The divisor is guarded before the division, on `yTempDeltaOk`.** Checked
  execution, the engine's host default, checks every active block equation and
  refuses a frame whose quotient is non-finite, so gating after the division
  cannot help
  ([#322](https://github.com/jscott3201/open-control-library/issues/322)).
  `denominator` substitutes 1 K for `oat − rat` while the rule cannot judge;
  above `min_delta` the divisor passes through and the verdict is the unguarded
  graph's.
- `persist.delayOnInit = true` (Modelica/CDL default is `false`), the
  library's standing choice: an excess already present at load waits out the
  full 30 minutes instead of alarming on the first tick after a controller
  restart.

## Notes

This rule and AHU-0021 share the fraction core and differ in three ways, all
from their respective reference cards: the `htgOn` term is in-graph here where
FC-055 leaves its scope to the host, the excess margin is 0.15 against FC-055's
0.10, and the energy term uses the signed `(rat − oat)` because in heating the
sign is known. Deploying both is not redundant — this one alarms earlier in
winter with a sharper cost estimate, FC-055 watches the rest of the year.

Check the MAT sensor before acting. A clear AHU-0028, which the reference names a
prerequisite, does not prove it right: that rule finds only a reading outside the
outdoor and return temperatures. At −5 °C outdoors and 22 °C return air, a MAT sensor
reading 3 °C low adds 0.11 to the fraction. A unit at its design minimum of 0.15 stays
silent, but from a true fraction of about 0.19 the rule alarms although the limit is
0.30, and AHU-0028 stays silent throughout. If the fraction is genuinely high, command
the OA damper to minimum and watch MAT. It should climb toward return
temperature within minutes; if it does not, the problem is mechanical and Step 3
"On-site service" of the
[economizer-failure](../../../playbooks/economizer-failure.md) playbook applies. If it
does, the sequence never commanded minimum position and the fix is at a desk.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
demand-state known vs unknown; suppressor states.

**Evidence.** Commissioned design-minimum fraction and source; if DCV can raise
outdoor air above it during heating, the demand state is a required eligibility
input. Fraction is temperature-inferred (see AHU-0021).

**State.** Unknown demand state (where DCV applies) withholds the verdict and
restarts persistence. Eligibility loss (gate, invalid/stale samples,
suppression) withholds the verdict and discards persistence; the full delay
re-runs on resumption. Rebinding starts a new instance; state is never carried
across. Suppressor: only an AHU-0028 instance bound to this unit's own
oat/rat/mat at its stamped content id, gates met and inputs fresh, may
suppress; while it asserts the outward verdict is SUPPRESSED (reason
AHU-0028/instance), not OK. A missing, stale, draft, or differently-stamped
suppressor has no authority: verdict NO_EVAL (suppressor unavailable), never OK
and never a valid suppression. On its fresh recovery this rule restarts
persistence; pre-suppression ticks never count.

**Verdict.** yTempDeltaOk false → NO_EVAL.

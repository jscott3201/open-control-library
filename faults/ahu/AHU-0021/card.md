---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0021
name: Excess outdoor air during occupied hours
equipment: ahu
status: verified
phase: 2
method: rule
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §9, AHU-0021"
  - "PNNL-27338 §3"
  - "PNNL EEM-17 (demand control ventilation)"
g36: null
clusters: []
suppresses: []
suppressed_by: [AHU-0028]
related: [AHU-0006, AHU-0017, AHU-0030]
playbooks: [economizer-failure]
operating_states: "occupied, non-economizer operation (host-gated); reference OS 1, OS 4"
preconditions: "Supply fan running. The host must not evaluate during economizer operation — bringing in more than the design minimum is the point of economizing, and this rule cannot tell that apart from a stuck damper. MAT must pass its integrity gate (AHU-0028, see suppressed_by): the fraction is a ratio of temperature differences, so a biased mixed-air reading moves it directly. The temperature-difference gate is signalled in-rule by yTempDeltaOk; when it is false the verdict is NO_EVAL, not healthy. Additionally suspend evaluation (NO_EVAL) while demand-controlled ventilation or a ventilation-demand override holds outdoor-air flow above the minimum-OA state — at VAV turndown a constant ventilation flow becomes a large OA fraction and this rule fires on healthy operation (fleet-validated FP mechanism; see the validation block)."
points:
  - Mixed_Air_Temperature_Sensor
  - Return_Air_Temperature_Sensor
  - Outside_Air_Temperature_Sensor
outputs:
  - name: yFault
    description: True while the outdoor air fraction has stayed more than oaf_threshold above desired_oaf for at least alarm_delay, with the temperature difference large enough to evaluate
  - name: yTempDeltaOk
    description: Evaluability signal — true when |oat − rat| exceeds oaf_temp_threshold; false means NO_EVAL and the host must ignore yFault
params:
  desired_oaf:
    default: 0.15
    unit: "1"
    description: Design outdoor air fraction the unit should hold at minimum ventilation (0–1)
    cxf: designConst.k
  oaf_threshold:
    default: 0.10
    unit: "1"
    description: Tolerance above the design fraction before the excess counts as a fault
    cxf: marginHigh.t
  oaf_temp_threshold:
    default: 6.0
    unit: "°C"
    min: 2.7
    range_basis: "PNNL-27338 (3.3, 3.5 and 3.6) calls this fraction reliable only from a difference of 4 to 5 °F (2.2 to 2.8 K); 2.7 K is the upper end rounded down so that a site can set 5 °F, and with sensors good to ±0.2 K it leaves the fraction known to about ±0.10 by root sum of squares, before stratification in the mixing box, just inside this rule's 0.10 margin (see Deviations)."
    description: Minimum |oat − rat| for the fraction to be meaningful; at or below it the rule is not evaluable
    cxf: deltaOk.t
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (30 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: AHU ventilation thermal energy
  savings_range: "No generic savings range claimed; site estimate only from host-supplied airflow with the formula in runtime_estimation"
  climate_sensitivity: heating-dominant
  runtime_estimation: "delta_sensible_kw = (actual_oaf − desired_oaf) × airflow_m3s × ρ·cp × (oat − rat). Positive means added sensible heat; negative means heat removed. Count only a verified excess that increases the active coil load. actual_oaf is temperature-inferred; the host recomputes it and supplies airflow in m³/s (measured preferred; declare any design assumption), density in kg/m³ and specific heat in kJ/(kg·K). Fuel or electric input needs plant efficiency."
emissions:
  scope: "1+2"
  method: PROXY_EMISSIONS
validation:
  - kind: simulation_fpr
    harness: simharness/v1
    date: 2026-08-18
    fleet: "B2B OfficeMedium x8 ASHRAE climate zones (1-8), one July + one January week, 3 VAV loops each, host-gated (fan + OS)"
    scenarios: 47
    failures: 31
    notes: "same events as AHU-0006, from ventilation set per floor area, without demand control (see its note); winter-dominant"
verified:
  content_id: "oce:canon1:e012ec639d8b03218488a7b31f1cc116db7c5399383fc24aa476a19e12fe34a3"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:e27a8628efc9220e38a9ddb704c621f4"
  mutants: { caught: 5, total: 5 }
---

## Description

The unit is pulling in more outdoor air than its design minimum ventilation
requires, and it is not economizing — every extra cubic metre has to be heated
or cooled to supply temperature for no ventilation benefit. Unlike a failed
economizer, this fault is invisible from the zone: the space stays comfortable,
the coils simply work harder to keep it that way, through every occupied hour.
The outdoor air fraction is inferred from the mixing-box energy balance rather
than measured, which makes the diagnostic cheap — three temperatures, no airflow
station — and conditional, since the inference only holds when outdoor and
return air differ enough to locate the fraction; hence the explicit evaluability
output. AHU-0030 is the same measurement narrowed to heating operation, where
the excess is most expensive.

## Detection Logic

```
yTempDeltaOk = |oat − rat| > oaf_temp_threshold     (false ⇒ host reports NO_EVAL)
denominator  = oat − rat if yTempDeltaOk else 1 K
oaf          = (mat − rat) / denominator
yFault       = (oaf − desired_oaf > oaf_threshold) AND yTempDeltaOk,
               sustained for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0021 block graph](diagram.svg)

`matRat` and `oatRat` form the two differences, `oaf` divides them, and `margin`
subtracts the design fraction so that `marginHigh` tests the excess against a single
positive threshold. `oatRat` also drives `absDelta`, which feeds `deltaOk`. Its
output is both the boundary output `yTempDeltaOk` and the second input of `gate` —
so `yFault` is held down over exactly the interval the host is told to disregard it.
`deltaOk` also guards the division, before it: while it is false, `denominator`
replaces `oat − rat` with 1 K, so `oat = rat` never reaches `oaf` and a host in
Checked execution never has a frame refused there. The quotient it produces then
means nothing and may raise `marginHigh`, and `gate` is what stops it. Above
`oaf_temp_threshold` the divisor passes through unchanged, so every verdict there is
the unguarded graph's. Both comparisons are strict: a fraction sitting exactly at
`desired_oaf + oaf_threshold` is not a fault, and a temperature difference of
exactly `oaf_temp_threshold` is not evaluable. The fraction is signed consistently
across the year — summer both differences positive, winter both negative — so no
seasonal branch is needed. `persist` requires 30 continuous minutes, riding out
damper strokes and the mixing transient after a mode change; `delayOnInit = true`
starts the full window again at a restart.

## Possible Diagnoses

1. OA damper minimum position set too high
2. OA damper not closing to minimum — stuck, or the sequence never commands it
   back down after a purge or economizer period
3. Damper actuator issue: failed actuator, slipped linkage, or a position
   feedback that disagrees with the blade
4. Exhaust fan creating negative building pressure that pulls outdoor air in
   past the minimum position

## Energy Impact
EXCESS_CONSUMPTION, PROXY_ESTIMATION. The waste estimate is a temperature-inferred
mixing proxy, not measured airflow or metered energy:

```
delta_sensible_kw = (actual_oaf − desired_oaf) × airflow × ρ·cp × (oat − rat)
```

`actual_oaf` is inferred from the three temperatures and is internal to the
graph; a host estimating energy recomputes it and supplies airflow (m³/s;
measured preferred, design value stated as an assumption), density and
specific heat. Positive thermal kW adds sensible heat; negative thermal kW
removes it. Attribute a penalty only when the extra air is confirmed and the
coil has to offset the load. Air that serves a cooling demand is not a
cooling penalty. No generic percentage is claimed for this finding.

## Emissions Impact
Scope 1 + 2, PROXY_EMISSIONS; no annual figure is claimed. The split follows the
season and the plant: excess outdoor air in winter usually burns Scope 1 fuel at the
heating coil (static combustion factor), in summer it draws Scope 2 electricity at
the chiller (MOER). Convert only the host-estimated fuel/kWh change above.

## Deviations

- **Energy/emissions classification (catalog correction, GitHub #165).** The fraction is inferred from temperatures and airflow is host-supplied, not measured by the rule (was DIRECT_MEASUREMENT/DIRECT_EMISSIONS); classified PROXY_ESTIMATION/PROXY_EMISSIONS, with the generic percentage, the “15% of buildings” prevalence sentence and all annual kg figures removed. The confidence, HIGH before, is MEDIUM because a healthy unit can alarm where the temperature sensors are in error by more than the margin allows, above all at a small difference between outdoor and return air (the bullet on the smallest `oaf_temp_threshold` below).

- The reference's `AND NOT econ_favorable` term is not in the block graph.
  Economizer operation is an operating state, not a measurement, and this
  library keeps operating-state gating host-side (precedent: AHU-0017's OS-4
  restriction), so the term lives in `operating_states` and `preconditions`
  instead. A host that evaluates this rule during economizing will get a fault,
  and it will be the host's bug.
- The reference writes the test as `oaf > (desired_oaf + oaf_threshold)`, which
  would force the two tunables into one summed threshold. Feeding `desired_oaf`
  as `Reals.Sources.Constant.k` and comparing the remaining margin against
  `oaf_threshold` is algebraically identical and keeps both retunable alone.
- Evaluability is an output, not just a precondition: the `|oat − rat|` test is
  computable from this rule's own inputs, so SCHEMA.md requires exposing it as
  `yTempDeltaOk` (PNNL-27338 asks for at least 4 to 5 °F for the same
  computation; the reference's 6 °C default is adopted). A false `yFault` under a false
  `yTempDeltaOk` means "unknown", not "healthy".
- Both comparisons are strict (`>`); the reference does not specify boundary
  behavior, so the library's strict convention applies.
- **The smallest `oaf_temp_threshold` leaves no room in the margin.** The ±0.10 in
  `range_basis` adds independent errors of ±0.2 K in the three sensors as a root
  sum of squares, for a fraction near 0.15, and it uses up nearly
  all of the `oaf_threshold` of 0.10. With all three wrong in the worst direction it is
  ±0.15 at 2.7 K, and sensor placement and stratification in the mixing box come
  on top. So near 2.7 °C a healthy unit can alarm unless the sensors are better
  than ±0.2 K and the mixed air sensor averages across the duct, or
  `oaf_threshold` is raised with it.
- **The divisor is guarded before the division, on `yTempDeltaOk`.** Checked
  execution, the engine's host default, checks every active block equation and
  refuses a frame whose quotient is non-finite, so gating after the division
  cannot help
  ([#322](https://github.com/jscott3201/open-control-library/issues/322)).
  `denominator` substitutes 1 K for `oat − rat` while the rule cannot judge;
  above `oaf_temp_threshold` the divisor passes through and the verdict is the
  unguarded graph's.
- `persist.delayOnInit = true` (Modelica/CDL default is `false`), the
  library's standing choice: an excess already present at load waits out the
  full 30 minutes instead of alarming on the first tick after a controller
  restart.

## Notes

Check the minimum position setpoint before sending anyone to the roof — the
most common cause is a minimum dialled up during a ventilation complaint or a
commissioning shortcut, and it is a $0 desk fix. Step 3
"On-site service" of the
[economizer-failure](../../../playbooks/economizer-failure.md) playbook, with the
damper and its linkage, comes after that.

The rule is deliberately blind to why the fraction is high. A damper stuck at
40% and a building held under negative pressure by an oversized exhaust fan
produce the same number, and the second is invisible from the AHU's own points:
if commanding the damper closed does not move the fraction, measure building
pressure before replacing the actuator.

The 31 failures in the `validation` record come from a run with `desired_oaf` at the shipped 0.15,
which is not a setting of the models: they state no minimum fraction, only a ventilation flow per
floor area, and a given flow is a larger share of a smaller supply flow. So the failures measure
neither the rule nor a site setting. A constant ventilation flow alone, without demand control, can
make these rules alarm at low supply flow; the run that measures it is planned in
[#551](https://github.com/jscott3201/open-control-library/issues/551)
([#555](https://github.com/jscott3201/open-control-library/issues/555)).

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
DCV changes; economizer exclusion; inferred vs measured flow; suppressor
states.

**Evidence.** desired_oaf is the commissioned design-minimum fraction; the
fraction is temperature-inferred, so excess-air device claims need independent
flow/damper evidence. Economizer/DCV states come from sequence, above-minimum
demand stated below.

**State.** Economizer operation, DCV/demand above minimum, or unknown demand
state withholds the verdict and restarts persistence. Eligibility loss (gate,
invalid/stale samples, suppression) withholds the verdict and discards
persistence; the full delay re-runs on resumption. Rebinding starts a new
instance; state is never carried across. Suppressor: only an AHU-0028 instance
bound to this unit's own oat/rat/mat at its stamped content id, gates met and
inputs fresh, may suppress; while it asserts the outward verdict is SUPPRESSED
(reason AHU-0028/instance), not OK. A missing, stale, draft, or
differently-stamped suppressor has no authority: verdict NO_EVAL (suppressor
unavailable), never OK and never a valid suppression. On its fresh recovery
this rule restarts persistence; pre-suppression ticks never count.

**Verdict.** yTempDeltaOk false → NO_EVAL (in-graph silence under a false gate
is unknown, not healthy).

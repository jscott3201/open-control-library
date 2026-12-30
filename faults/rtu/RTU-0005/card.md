---
schema: ocl/card/v1
kind: fault
derived_from: null
id: RTU-0005
name: Excess outdoor air intake
equipment: rtu
status: verified
phase: 2
method: rule
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §11, RTU-0005"
  - "PNNL-23790 (RTU AFDD4/AFDD5)"
  - "PNNL EEM-17 (demand control ventilation)"
  - "PNNL EEM-23 (RTU advanced controls)"
g36: null
clusters: []
suppresses: []
suppressed_by: [AHU-0028]
related: [AHU-0021, AHU-0030, RTU-0006, RTU-0004, RTU-0010]
playbooks: [economizer-failure]
operating_states: "occupied operation with the economizer locked out (host-gated); the reference's economizer_should_be_inactive(oat, mode) term lives in preconditions, not in the graph"
preconditions: "Supply fan running. design_min_oa_fraction must be this unit's own: its design minimum outdoor airflow divided by its supply airflow. The default 0.15 is a placeholder, and until the site has entered the value the verdict is NO_EVAL: against 0.15, a healthy unit designed for 0.35 alarms after 30 minutes. Where the supply airflow changes, enter the highest fraction that the healthy unit reaches at minimum position, which is normally the one at its lowest supply airflow. The host must not evaluate while the economizer is legitimately open — drawing more than the design minimum is the point of economizing, and these three temperatures cannot tell that apart from a damper that never closed. MAT must pass its integrity gate (AHU-0028, see suppressed_by): the fraction is a ratio of temperature differences, so a biased mixed-air reading moves it directly. The temperature-difference gate is signalled in-rule by yTempDeltaOk; when it is false the verdict is NO_EVAL, not healthy."
points:
  - Outside_Air_Temperature_Sensor
  - Return_Air_Temperature_Sensor
  - Mixed_Air_Temperature_Sensor
outputs:
  - name: yFault
    description: True while the outdoor air fraction has stayed more than oa_excess_margin above design_min_oa_fraction for at least alarm_delay, with the temperature difference large enough to evaluate
  - name: yTempDeltaOk
    description: Evaluability signal — true when |oat − rat| exceeds min_delta; false means NO_EVAL and the host must ignore yFault
params:
  design_min_oa_fraction:
    default: 0.15
    unit: "1"
    description: "Design minimum outdoor air fraction the unit should hold when it is not economizing (0–1). PER-UNIT VALUE: 0.15 is a placeholder. Where the supply airflow changes, enter the highest fraction of the healthy unit"
    cxf: designConst.k
  oa_excess_margin:
    default: 0.15
    unit: "1"
    description: Tolerance above the design minimum before the excess counts as a fault
    cxf: marginHigh.t
  min_delta:
    default: 6.0
    unit: "°C"
    min: 2.7
    range_basis: "PNNL-27338 (3.3, 3.5 and 3.6) calls this fraction reliable only from a difference of 4 to 5 °F (2.2 to 2.8 K); 2.7 K is the upper end rounded down so that a site can set 5 °F, and with sensors good to ±0.2 K it leaves the fraction known to about ±0.10 by root sum of squares, before stratification in the mixing box, inside this rule's 0.15 margin (see Deviations)."
    description: Minimum |oat − rat| for the fraction to be meaningful; below it the rule is not evaluable
    cxf: deltaOk.t
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (30 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: RTU thermal energy spent conditioning excess ventilation air
  savings_range: 2-10% of unit thermal energy (HVAC FDD Reference §11; PNNL EEM-17, EEM-23)
  climate_sensitivity: heating-dominant
  runtime_estimation: "excess_oa_kw = (actual_oaf − design_min_oa_fraction) × airflow × cp × |oat − rat|"
emissions:
  scope: "1+2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:e02aae26742f6098f3d4dcb97d30ad8c4307206566336a444922871eccfc8d84"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:76a7f7bf25a3450438720562bad1b087"
  mutants: { caught: 4, total: 4 }
---

## Description

The unit is drawing well over its design minimum outdoor air at an hour when it
has no business economizing. Every extra cubic metre arrives at outdoor
temperature and has to be dragged to supply temperature by the gas heat or the
compressors, and none of it buys ventilation the code did not already have.
Nothing about it is uncomfortable — the space stays on setpoint, the unit simply
runs harder — so the defect survives until someone reads the fuel bill. Packaged
units make it common: economizer, minimum-position setting and dampers all live
in one weather-exposed cabinet, and Cowan's 2004 survey found at least one
economizer fault on 54% of units. The outdoor air fraction is inferred from the
mixing-box energy balance rather than measured, which is what makes the
diagnostic cheap — three temperatures, no airflow station — and also what makes
it conditional, hence the explicit evaluability output.

## Detection Logic

```
yTempDeltaOk = |oat − rat| > min_delta                  (false ⇒ host reports NO_EVAL)
denominator  = oat − rat if yTempDeltaOk else 1 K
oaf          = (mat − rat) / denominator
yFault       = (oaf − design_min_oa_fraction > oa_excess_margin) AND yTempDeltaOk,
               sustained for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![RTU-0005 block graph](diagram.svg)

The fraction core is AHU-0021's, unchanged, bound to the RTU point dictionary.
`deltaOk` guards the division before it: while it is false, `denominator` replaces
`oat − rat` with 1 K, so `oat = rat` never reaches `oaf` and a host in Checked
execution never has a frame refused there. The quotient it produces then means
nothing and may raise `marginHigh`, but cannot pass `gate`; above `min_delta` the
divisor passes through unchanged. Garbage arithmetic can only make the rule report
itself unevaluable. `yTempDeltaOk` leaves the block as well as feeding the gate, so
a host that reads it learns the difference between "not faulted" and "cannot tell".
Both comparisons are strict: a fraction sitting exactly at
`design_min_oa_fraction + oa_excess_margin` is not a fault, and a temperature
difference of exactly `min_delta` is not evaluable. The quotient is signed
consistently on both sides of the year — winter makes both differences negative,
summer both positive — so no seasonal branch is needed. `persist` requires 30
continuous minutes, riding out a damper stroke and the mixing transient after a
stage change; recovery is immediate, and `delayOnInit = true` requires a fresh 30
minutes if excess is present at initialization.

## Possible Diagnoses

1. OA damper minimum position set too high
2. OA damper not closing to the commanded minimum
3. Damper blade seals deteriorated
4. Economizer lockout not engaging

## Energy Impact

EXCESS_CONSUMPTION, PROXY_ESTIMATION. The rule reads three
temperatures and infers the outdoor air fraction from them. It measures no airflow
and no heat, so `excess_oa_kw = (actual_oaf − design_min_oa_fraction) × airflow × cp
× |oat − rat|` is an estimate with an airflow that the host supplies. The graph
computes the excess fraction, as `oaf − designConst.k`. Correcting minimum
ventilation is worth 2–10% of the unit's thermal energy, the upper half of that
range in heating-dominant climates where the outdoor-to-return difference is largest
for months at a time. The reference maps the fault to PNNL EEM-17 (demand control
ventilation) and EEM-23 (RTU advanced controls); this rule screens both, since a
unit that cannot hold its design fraction will not benefit from either until the
mechanical problem is fixed.

Confidence is MEDIUM because an error of ordinary size in the mixed air sensor gives the
alarm on a healthy unit: 2 °C is enough when outdoor and return air are 10 °C apart (see
Notes).

## Emissions Impact

Scope 1 + 2, PROXY_EMISSIONS; typically 300–2,500 kg CO₂e/yr
for the excess ventilation load. The split follows the season and the unit:
winter excess burns scope 1 gas at the furnace section, summer excess draws
scope 2 electricity at the compressors, and on an all-electric packaged unit the
whole exchange collapses to scope 2. Avoided-emissions basis: marginal operating
emissions rate (MOER).

## Deviations

- **The estimate is a proxy
  ([#504](https://github.com/jscott3201/open-control-library/issues/504)).** This card
  said DIRECT_MEASUREMENT and DIRECT_EMISSIONS before. No point of this rule measures
  power or heat: it reads three air temperatures, so it now says PROXY_ESTIMATION and
  PROXY_EMISSIONS.
- **The design fraction belongs to the unit, and it moves with the supply airflow.** A
  unit that holds its outdoor airflow while the fan slows down has a higher fraction at
  low speed. Replayed on a unit with 0.15 at full flow and 0.35 at its lowest, the rule
  alarms on the healthy unit at low flow with 0.15 entered and is silent with 0.35. The
  price is a blind spot at full flow, where 0.45 then passes; blades stuck open at 0.70
  still alarm after 30 minutes. RTU-0006 needs the other end of the range, so the two
  rules can carry different values.
- **`min_delta` default adopted, not transcribed.** The reference states the
  fraction is computed only when `|OAT − RAT| > min_delta` but omits the
  parameter from its tunables table. This card adopts 6.0 °C, matching
  AHU-0021, AHU-0030 and RTU-0006 so every rule running this quotient
  agrees on when it is meaningful (PNNL-27338 asks for at least 4 to
  5 °F for the same computation). A site that retunes one should retune all of them, but RTU-0006
  goes no lower than 5.3 °C.
- **The reference's `economizer_should_be_inactive(oat, mode)` term is not in
  the block graph.** Economizer state is an operating state, not a measurement,
  and this library keeps state gating host-side (precedent: AHU-0021, whose
  reference card carries the same term). A host that evaluates this rule while
  the unit is economizing gets a sustained fault, and it is the host's bug;
  `mode` is not a canonical RTU point in any case.
- **Design fraction as a constant, excess as a threshold.** The reference writes
  `oa_fraction > (design_min_oa_fraction + oa_excess_margin)`, which implemented
  literally would sum the two tunables into one threshold and stop a host
  retuning either alone. Feeding the design fraction in as
  `Reals.Sources.Constant.k` keeps both as independent `set_param` paths with no
  sign flips. Algebraically identical.
- **Evaluability is an output, not just a precondition.** The `min_delta` test
  is computable from this rule's own inputs, so SCHEMA.md requires exposing it
  as `yTempDeltaOk`. False `yFault` under false `yTempDeltaOk` means "unknown",
  not "healthy", and the host must treat it that way.
- **Both comparisons are strict** (`>`). The reference does not specify boundary
  behavior and CDL `Reals` offers no `GreaterEqual`, so the choice is made
  rather than inherited; the disagreement with an inclusive reading has measure
  zero on a real temperature signal and errs toward silence.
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
- The reference publishes no worked vectors for this fault, so every scenario in
  `vectors.json` is authored from the equation, following AHU-0021's suite
  shape.
- `persist.delayOnInit = true` (Modelica/CDL default is `false`), the library's
  standing choice: an excess already present at load waits out the full 30
  minutes instead of alarming on the first tick after a restart.

## Notes

`suppressed_by: [AHU-0028]` is transcribed from the reference and points
across equipment families on purpose: AHU-0028's graph consumes nothing but
`mat`, `oat` and `rat`, so the host instantiates it against this RTU's own three
points. Deploy the pair together — a MAT sensor reading 4.5 °C low in −5 °C
weather turns a compliant 0.15 fraction into 0.32 and manufactures this fault
out of nothing, and on a milder day with a 10 °C spread under 2 °C of bias does
the same.

RTU-0006 is this rule's mirror on the same three temperatures: this one alarms
more than 0.15 above design, that one more than 0.05 below. The margins are
deliberately asymmetric — excess air costs money, deficient air costs air
quality — and neither can fire while the other does. If the fraction is
genuinely high, command the OA damper to minimum and watch mixed air: it should
climb toward return temperature within minutes, and if it does not the problem
is mechanical (Step 3 "On-site service" of the
[economizer-failure](../../../playbooks/economizer-failure.md) playbook). Check the
minimum position setpoint first — the most common cause is a number dialled up during a
ventilation complaint, and that is a $0 fix.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
lockout-state source; suppressor states (RTU-bound AHU-0028).

**What the site needs.** The unit's own design minimum fraction, from the design outdoor
and supply airflows. Without it the rule stays silent. On a unit whose supply airflow
changes, the highest fraction hides a moderate excess at full airflow: with 0.35 entered, 0.45
is silent.

**Evidence.** RTU-bound oat/rat/mat identities; commissioned design-minimum
fraction; inferred fraction, not measured flow (see AHU-0021).

**State.** Economizer-locked-out state comes from the unit mode/lockout source,
independently of the temperatures; legitimate economizing withholds and
restarts. Eligibility loss (gate, invalid/stale samples, suppression) withholds
the verdict and discards persistence; the full delay re-runs on resumption.
Rebinding starts a new instance; state is never carried across. Suppressor:
only an AHU-0028 instance bound to this unit's own oat/rat/mat at its stamped
content id, gates met and inputs fresh, may suppress; while it asserts the
outward verdict is SUPPRESSED (reason AHU-0028/instance), not OK. A missing,
stale, draft, or differently-stamped suppressor has no authority: verdict
NO_EVAL (suppressor unavailable), never OK and never a valid suppression. On
its fresh recovery this rule restarts persistence; pre-suppression ticks never
count.

**Verdict.** yTempDeltaOk false, or no design fraction entered → NO_EVAL. Show with it
which of the gates is the reason.

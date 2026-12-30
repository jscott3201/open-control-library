---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0006
name: OA fraction deviation
equipment: ahu
status: verified
phase: 1
method: rule
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §5.8.1 (index; card abbreviated)"
  - "ASHRAE Guideline 36-2021 addendum p, §5.16.14, Table 5.16.14.7, FC#6. The card was first written from the public review of addendum u to 36-2018; the equation, the operating states and the default values are the same in addendum p"
  - "NISTIR 7365 (defaults provenance)"
  - "PNNL-25985 EEM-06 (OA damper faults), PNNL EEM-17 (demand control ventilation)"
g36: "§5.16.14 FC#6"
clusters: []
suppresses: []
suppressed_by: [AHU-0028]
related: [AHU-0021, AHU-0030, AHU-0017, AHU-0028]
playbooks: [economizer-failure]
operating_states: "OS#1 and OS#4 (minimum outdoor air states) — host-gated"
preconditions: "Supply fan running, and the unit in one of the two minimum-OA operating states G36 defines by actuator signature: OS#1 (HC > 0, CC = 0, OA damper at minimum) or OS#4 (HC = 0, CC > 0, OA damper at minimum). These are the states of G36 Table 5.16.14.4, for one common outdoor air damper; a unit with a return fan uses Table 5.16.14.2, whatever its outdoor air dampers, which goes by the return air damper and not by the outdoor air damper; one with relief dampers or relief fans and a separate minimum outdoor air damper uses Table 5.16.14.3. The rule must not be evaluated in OS#2 or OS#3, where the outdoor-air fraction is supposed to exceed the minimum — economizing looks identical to a stuck damper from these three temperatures — nor in OS#5, where no damper position is defined at all. Suspend evaluation for ModeDelay (30 min) after any mode or operating-state change in a zone group the AHU serves, while the dampers are still stroking and the mixing box has not settled. Silence the rule while AHU-0028 is active: the fraction is a ratio of temperature differences, so a MAT outside the OAT/RAT envelope moves it directly. `min_oa_fraction` must be retuned to track the active minimum-OA setpoint whenever the ventilation reset moves it (see Deviations). The temperature-difference conjunct is signalled in-rule by yTempDeltaOk; when it is false the verdict is NO_EVAL, not healthy, and the same is true whenever any of the gates above is unmet. Additionally suspend evaluation (NO_EVAL) while demand-controlled ventilation or a ventilation-demand override holds outdoor-air flow above the minimum-OA state — at VAV turndown a constant ventilation flow becomes a large OA fraction and this rule fires on healthy operation (fleet-validated FP mechanism; see the validation block)."
points:
  - Mixed_Air_Temperature_Sensor
  - Return_Air_Temperature_Sensor
  - Outside_Air_Temperature_Sensor
outputs:
  - name: yFault
    description: True while the outdoor air fraction has stayed further than oa_fraction_tolerance from min_oa_fraction, in either direction, for at least alarm_delay, with the outdoor-to-return temperature difference large enough to evaluate
  - name: yTempDeltaOk
    description: Evaluability signal — true when |rat − oat| exceeds delta_min (G36's dTMIN conjunct); false means NO_EVAL and the host must ignore yFault
params:
  min_oa_fraction:
    default: 0.15
    unit: "1"
    description: "The %OAmin the fraction is compared against — G36's active minimum-OA setpoint divided by actual total airflow, bound here as a static design minimum (0-1). Hosts that can read the ventilation reset should retune this through set_param as the active setpoint moves"
    cxf: minConst.k
  oa_fraction_tolerance:
    default: 0.30
    unit: "1"
    description: "How far the fraction may sit from min_oa_fraction in either direction before it counts as a fault. Default 0.30 is G36's eF (airflow error threshold, 30%), a NISTIR 7365 value that the guideline chose to keep false alarms rare"
    cxf: devBig.t
  delta_min:
    default: 6.0
    unit: "°C"
    min: 2.7
    range_basis: "PNNL-27338 (3.3, 3.5 and 3.6) calls this fraction reliable only from a difference of 4 to 5 °F (2.2 to 2.8 K); 2.7 K is the upper end rounded down so that a site can set 5 °F, and with sensors good to ±0.2 K it leaves the fraction known to about ±0.10 by root sum of squares, before stratification in the mixing box, a third of this rule's 0.30 band."
    description: "Minimum |rat − oat| for the mixing-box energy balance to locate the fraction. Default 6.0 °C is G36's dTMIN, whose stated purpose is to keep the mixing-box tests meaningful: the smaller the difference, the larger the share of sensor error in the quotient"
    cxf: deltaOk.t
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (G36 AlarmDelay, 30 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: AHU ventilation thermal energy
  savings_range: "No generic savings range claimed; site estimate only from host-supplied supply airflow with the formula in runtime_estimation"
  climate_sensitivity: heating-dominant
  runtime_estimation: "High branch only: delta_sensible_kw = (oaf − min_oa_fraction) × supply_airflow_m3s × 1.2 kg/m³ × 1.005 kJ/(kg·K) × (oat − rat). Positive means added sensible heat; negative means heat removed. Neither sign alone is wasted energy. Confirm the excess fraction, required ventilation and an opposing coil load before attribution. oaf is inferred from temperatures; state the basis of the host-supplied airflow. No waste estimate for under-ventilation."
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
    notes: "all failures come from the models' own ventilation, which is set per floor area, without demand control (no rate per person): at low supply flow it is a large share of the supply air, so OA fraction legitimately exceeds the fixed 0.15 (~86% at -7.8 degC OAT). What the rule does about it is open in jscott3201/open-control-library#551"
verified:
  content_id: "oce:canon1:4706266606b0a2e12d895331c10d9e7bfdeff03b4b5870e80255869190890e38"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:6e14110fd302ddbdcbf25afa1c5c7076"
  mutants: { caught: 5, total: 5 }
---

## Description

The unit should be sitting at its minimum outdoor-air setpoint, and the
mixing-box energy balance says it is not. Too much outdoor air costs money:
every extra cubic metre is heated or cooled to supply temperature for no
ventilation benefit. Too little has no energy signature at all — the building
is under-ventilated, an indoor-air-quality finding rather than a waste one. G36
tests both directions with one absolute value, so this rule alarms on either.

This is G36 §5.16.14 FC#6, evaluated in the two operating states where the
damper is supposed to be at minimum — OS#1 (heating) and OS#4 (mechanical
cooling on minimum outdoor air). In OS#2 and OS#3 the damper is opening
deliberately and the same three temperatures would read as a fault, so the host
gate matters more here than the equation does. The fraction is inferred from
three temperatures rather than measured, which is what makes the diagnostic
cheap and what makes it conditional: the closer outdoor and
return air are, the larger the share of sensor error in the quotient, and where they
meet there is no quotient at all.

## Detection Logic

```
yTempDeltaOk = |rat − oat| > delta_min                        (false ⇒ host reports NO_EVAL)
denominator  = oat − rat if yTempDeltaOk else 1 K
oaf          = (mat − rat) / denominator                      (G36 %OA)
yFault       = (|oaf − min_oa_fraction| > oa_fraction_tolerance) AND yTempDeltaOk,
               sustained for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0006 block graph](diagram.svg)

`minConst` holds `%OAmin` in a `Reals.Sources.Constant` rather than folded into
the threshold, so `min_oa_fraction` and `oa_fraction_tolerance` stay
independent single-value `set_param` paths — which matters here because the
setpoint is the parameter a host is expected to move at runtime.

The dTMIN branch goes to three places: into `denominator` as the divide guard,
into `gate` as G36's second conjunct, and out of the block as `yTempDeltaOk`. A
host that ignores the output still gets the right verdict; a host that reads it
learns the difference between "not faulted" and "cannot tell". As the guard, it
acts before the division: while `yTempDeltaOk` is false, `denominator` replaces
`oat − rat` with 1 K, so `oat = rat` never reaches `oaf` and a host in Checked
execution never has a frame refused there. The quotient it produces then means
nothing and may raise `devBig`, and `gate` stops it. Above `delta_min` the
divisor passes through unchanged, so every verdict there is the unguarded
graph's. Garbage arithmetic cannot assert a fault — only report the rule
unevaluable.

Both comparisons are strict. The fraction is signed consistently across the
year (winter, both differences negative; summer, both positive), so no seasonal
branch is needed. `persist` requires 30 continuous minutes and any interruption
restarts the timer; recovery is immediate on the tick the deviation falls back
inside tolerance.

## Possible Diagnoses

Transcribed from G36 §5.16.14 FC#6:

1. RAT sensor error
2. MAT sensor error
3. OAT sensor error
4. Leaking or stuck economizer damper or actuator

Three of the four are sensor errors, and the reason is arithmetic: a 1 °C bias
in MAT moves the apparent outdoor air by 5 percentage points across a 20 °C
outdoor-to-return spread, and by 17 points on a spread sitting at dTMIN. A
sensor within its rated accuracy can account for most of a deviation this rule
reports.

## Energy Impact
EXCESS_CONSUMPTION, PROXY_ESTIMATION. The outdoor-air fraction is inferred from
three temperatures (a mixing-box proxy), not measured airflow, and the graph exposes
no fraction or power. For the high branch only, and only where the host-recomputed
excess fraction is positive:

```
delta_sensible_kw = (oaf − min_oa_fraction) × supply_airflow_m3s × 1.2 × 1.005 × (oat − rat)
```

`supply_airflow_m3s` (m³/s), density (kg/m³) and specific heat (kJ/kg·K) are
assumptions or site values; state whether airflow is measured or a design value.
Positive thermal kW adds heat; negative thermal kW removes it. Establish that
the excess air is real and the coil offsets this load before assigning waste.
Sensor bias alone changes the inferred fraction without changing energy use.
There is no savings estimate for the under-ventilation branch.

## Emissions Impact
Scope 1 + 2, PROXY_EMISSIONS; no annual figure is claimed. On the high branch the
split follows the heating/cooling source: fuel at the heating coil is Scope 1
(static combustion factor), purchased cooling is Scope 2 (marginal operating
emissions rate, MOER). The low branch has nothing to attribute. Convert only the
host-estimated kWh/fuel change above.

## Deviations

- **Energy/emissions classification (catalog correction, GitHub #165).** The fraction is temperature-inferred and airflow is host-supplied, not measured by the rule (frontmatter previously said DIRECT_MEASUREMENT while emissions said PROXY); classified PROXY_ESTIMATION/PROXY_EMISSIONS, with the generic subsystem percentage removed as a site prediction.

- **The reference card is abbreviated; G36 is the normative text.** The HVAC
  FDD Reference carries AHU-0006 only as a §5.8.1 index row — a name and an
  energy profile. Detection logic, internal-variable defaults, and the
  diagnosis list come from ASHRAE Guideline 36 §5.16.14 FC#6, first read in the
  public review of addendum u to 36-2018; addendum p to 36-2021 keeps them.
- **An outdoor airflow station is not used.** For a unit that has one, addendum p to
  36-2021 (§5.16.14.5.c) also allows the outdoor air fraction to be the measured
  outdoor airflow over the total airflow. That needs no temperature difference. This
  rule encodes only the temperature method.
- **`%OAmin` is a static parameter, not the active setpoint.** G36 defines it
  as the *active* minimum-OA setpoint divided by *actual* total airflow, which
  a VAV system recomputes continuously; binding it as a constant (as AHU-0021
  does) keeps this a three-temperature diagnostic instead of one needing a flow
  station or zone-flow rollup. Hosts should retune `min_oa_fraction` through
  `set_param` as the reset moves it: left static, an active setpoint above the
  design minimum makes a correctly ventilating unit read high and measures an
  under-ventilating one against too low a bar. G36's defaults absorb up to 0.30
  of fraction before either error surfaces.
- **The low branch is nearly unreachable at G36's defaults, and that is G36's
  arithmetic.** With `%OAmin` = 0.15 and eF = 0.30 the low-side alarm point is
  a fraction below −0.15, which no physical mixing box can produce — not even a
  fully shut damper delivering zero ventilation. It fires only when the
  *inferred* fraction goes negative (MAT outside the OAT/RAT interval, so a
  sensor is lying) or when a host has retuned `min_oa_fraction` above the
  tolerance. A real under-ventilation alarm at a 15% minimum needs
  `oa_fraction_tolerance` well below eF, and the false-alarm rate NISTIR 7365
  chose eF to avoid.
- **G36's `≥` on the dTMIN conjunct becomes a strict `>`.** FC#6 mixes
  inequalities (`|RAT − OAT| ≥ dTMIN`, `|%OA − %OAmin| > eF`) and CDL `Reals`
  offers only strict comparisons, so the deviation term transcribes exactly
  while a spread of exactly 6.000 °C is evaluable to G36 and unevaluable here.
  Measure zero on a real signal, and it errs toward silence on the one term
  whose purpose is to suppress meaningless verdicts.
- **The smallest `delta_min` counts the sensors' own errors only.** The ±0.10 in
  `range_basis` adds independent errors of ±0.2 K in the three sensors as a root
  sum of squares, for a fraction near 0.15. With all three wrong in the worst
  direction it is ±0.15 at 2.7 K. Sensor placement and stratification in the
  mixing box come on top, and at 2.7 K the 1 °C MAT bias of the diagnoses above
  is 37 points, more than the whole band. Go below G36's 6.0 °C only where the mixed
  air sensor averages across the duct.
- **The divisor is guarded before the division, on `yTempDeltaOk`.** Checked
  execution, the engine's host default, checks every active block equation and
  refuses a frame whose quotient is non-finite, so gating after the division
  cannot help
  ([#322](https://github.com/jscott3201/open-control-library/issues/322)).
  `denominator` substitutes 1 K for `oat − rat` while the rule cannot judge;
  above `delta_min` the divisor passes through and the verdict is the unguarded
  graph's.
- **The high-side deviation boundary is not representable in binary.** A
  nominal 0.45 fraction against a 0.15 setpoint and 0.30 tolerance computes one
  ulp above 0.30, so the rule alarms where decimal arithmetic says it should
  not; no double gives a deviation of exactly 0.30 on the high side. The low
  side is exact, because the double nearest 0.15 doubles exactly into the
  double nearest 0.30. Read nothing into a fraction sitting on the threshold,
  especially with coarsely quantized temperatures.
- **Instantaneous samples instead of 5-minute rolling averages.** G36 defines
  rolling averages for measured points and writes the dTMIN conjunct on them,
  but writes `%OA` on unsubscripted MAT, RAT, and OAT in the same clause; this
  library consumes instantaneous points and lets the 30-minute AlarmDelay stand
  in. Not equivalent — persistence resets on every compliant tick, so an
  oscillating deviation (a hunting damper) can hide indefinitely, while a stuck
  damper or drifted sensor reads the same either way. The gap is wider here
  than on a single-signal rule: averaging the three inputs and averaging the
  quotient give different numbers.
- **Operating states and ModeDelay are host-side preconditions.** G36 scopes
  FC#6 to OS#1 and OS#4 and suspends evaluation for ModeDelay (30 min) after a
  mode change in a served zone group; none of it is in the graph, per the
  library's stance (precedent AHU-0029). The stakes are higher here than on
  most rules — a high outdoor-air fraction is the correct answer in OS#2 and
  OS#3, so a host that evaluates while the unit is economizing gets a sustained
  fault of its own making.
- **Severity 3 is the library's.** No chapter card exists to state one and the
  §5.8.1 index carries no severity column. G36 §5.16.14 makes every reported
  fault condition a Level 3 alarm, but that is an alarm-priority scheme rather
  than this library's 1–4 severity scale, so it corroborates without supplying.
- **The energy profile is no longer the index row's copied values.** The
  §5.8.1 row's confidence/estimation/savings/EEM fields were copied here
  originally; under GitHub #165 they are replaced by this library's own
  classification (PROXY_ESTIMATION/PROXY_EMISSIONS, no generic percentage — see the
  catalog-correction bullet above), because the fraction is temperature-inferred and
  airflow is host-supplied, not measured. Confidence is MEDIUM because a temperature
  sensor that reads wrong can give the alarm with the damper right (diagnoses 1 to
  3). Scope `1+2` follows AHU-0021's reading of the same physics; the formula is
  mirrored from AHU-0021 with the sign check added.
- `persist.delayOnInit = true` (Modelica/CDL default is `false`), the library's
  standing choice: a deviation already present at load waits out the full 30
  minutes instead of alarming on the first tick after a controller restart.

## Notes

This rule and AHU-0021 measure the same quotient and are not redundant.
AHU-0021 is a one-sided energy test with a 0.10 tolerance in any
non-economizing occupied hour; AHU-0006 is G36's symmetric test in the two
minimum-OA states, and its contribution is the low branch — which at G36's
defaults catches a fraction gone *negative*, a sensor or mixing-box
contradiction that AHU-0028 tests directly with a shorter delay. Expect the
pair to fire together and read AHU-0028 first; a genuine under-ventilation
alarm needs CO₂ or a measured outdoor-air flow. Check the minimum position
setpoint before sending anyone to the roof — a minimum dialled up during a
ventilation complaint is the most common high-side cause and a $0 desk fix,
ahead of Step 3 "On-site service" of the
[economizer-failure](../../../playbooks/economizer-failure.md) playbook. If commanding
the damper closed does not move the fraction, measure building pressure: an oversized
exhaust fan reads the same as a stuck damper from these three points.

The 31 failures in the `validation` record come from a run with `min_oa_fraction` at the shipped 0.15,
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
changed DCV demand; stale static min fraction; inferred fraction vs measured
flow; suppressor states.

**Evidence.** min_oa_fraction tracks the active minimum setpoint — retune it as
ventilation reset/DCV moves that setpoint, and record the DCV/demand state
source. The fraction is inferred from temperatures only; actual supply/outdoor
flow is not a graph input and no flow claim follows from this verdict alone.

**State.** DCV or any demand override above minimum, economizer OS#2/OS#3/OS#5,
and ModeDelay after a served-group change all withhold the verdict and restart
persistence. Eligibility loss (gate, invalid/stale samples, suppression)
withholds the verdict and discards persistence; the full delay re-runs on
resumption. Rebinding starts a new instance; state is never carried across.
Suppressor: only an AHU-0028 instance bound to this unit's own oat/rat/mat at
its stamped content id, gates met and inputs fresh, may suppress; while it
asserts the outward verdict is SUPPRESSED (reason AHU-0028/instance), not OK. A
missing, stale, draft, or differently-stamped suppressor has no authority:
verdict NO_EVAL (suppressor unavailable), never OK and never a valid
suppression. On its fresh recovery this rule restarts persistence;
pre-suppression ticks never count.

**Verdict.** FAULT only in OS#1/OS#4 with yTempDeltaOk true; yTempDeltaOk
false, DCV-above-minimum, or unknown demand state → NO_EVAL, not healthy.

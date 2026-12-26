---
schema: ocl/card/v1
kind: fault
derived_from: null
id: HX-0001
name: Hydronic heat-exchanger effectiveness degradation
equipment: hx
status: verified
phase: 2
method: statistical
severity: 3
category: EFFICIENCY_LOSS
confidence: MEDIUM
estimation_method: BASELINE_COMPARISON
source:
  - "EnergyPlus 25.1 Engineering Reference, Heat Exchangers — epsilon-NTU model using both flow-capacity rates and inlet temperatures: https://bigladdersoftware.com/epx/docs/25-1/engineering-reference/heat-exchangers.html"
  - "Guelpa and Verda, Applied Energy 258 (2020), DOI 10.1016/j.apenergy.2019.114059 — field fouling detection on 325 district-heating HX substations from primary mass flow and temperatures on both sides"
  - "DOE FEMP, Energy Management Information System Capabilities — reduced HX heat transfer from temperature sensors as a condition-based maintenance signal: https://www.energy.gov/cmei/femp/energy-management-information-system-capabilities"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [HX-0002, HX-0003]
playbooks: [hydronic-heat-exchanger-faults]
operating_states: "One indirect liquid-to-liquid HX exchanging heat in a settled heating or cooling state, with both branch flows established and a frozen clean/design expected-effectiveness model ready and in domain"
preconditions: "All six physical derivation inputs must describe the same HX: primary/secondary entering/leaving temperatures plus individual branch flows, aligned in time and correctly scaled. The host computes effectiveness only after proving positive finite thermal capacity rates, sufficient entering-temperature separation, configured density/cp for each fluid (including glycol concentration), and agreement of independently calculated side heat rates within commissioned uncertainty. It then checks the direction, before it takes the magnitude: heat must flow from the side with the warmer entering temperature to the side with the cooler one. Heat that runs the other way, a heat rate too small for its sign to be known, and entering temperatures that are equal or closer than the commissioned separation all mean no value. A result above 1 is physically impossible and means no value either, with no tolerance; exactly 1 is still judged. If results above 1 last, the host shows them as a sensor or data problem, not only as NO_EVAL. Check the sensor locations then, because entering and leaving sensors swapped on both sides give such results. The expected model must be frozen, independently fitted/commissioned, ready, fresh, and in domain for the current flow-capacity ratio, entering temperatures, direction, and control state. While the HX settles after a start or a change of setpoint, pump, isolating valve or stage, the host reports NO_EVAL but keeps feeding the graph, so that the alarm delay runs on. The settling time is a site value that covers the longest normal transient; if it is not known, the verdict is NO_EVAL after such a change. A settling time that is too short gives false alarms. Running on finds the fault more often than a fresh start, but not every time. A control valve that moves normally does not start it. After every other gate, such as a stop, a change of direction or a missing value, the rule starts fresh. A common-header flow, duplicated side point, same-window fitted target, imbalance, wrong or unknown direction, result above 1, or invalid denominator means NO_EVAL, not healthy. Steam/phase-change, air/refrigerant, potable, direct-contact, and aggregate-bank service are excluded."
points:
  - Heat_Exchanger_Effectiveness
  - Expected_Heat_Exchanger_Effectiveness
outputs:
  - name: yFault
    description: True after actual effectiveness remains more than effectiveness_allowance below the valid expected value for alarm_delay
  - name: yEffectivenessLow
    description: Diagnostic sub-condition flag; true when expected minus actual effectiveness strictly exceeds the allowance. False never means NO_EVAL
params:
  effectiveness_allowance:
    default: 0.125
    unit: "1"
    description: "NO_PORTABLE_DEFAULT executable placeholder: 0.125 effectiveness points is a binary-exact vector fixture, not a field recommendation. Commission from clean-model error, sensor/fluid-property uncertainty, and the minimum actionable degradation before enabling this rule."
    cxf: shortfallHigh.t
  alarm_delay:
    default: 900.0
    unit: s
    description: "ADOPTED_TUNABLE 15-minute persistence, which runs on while the HX settles. Retune to the installation time constant and data cadence; no cited source establishes a universal duration."
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: Hydronic exchange plus upstream heating/cooling and pumping needed to replace lost transfer
  savings_range: Site-specific; the field source estimates about 1.6% primary-energy reduction across its whole district network from cleaning detected fouling, not a per-HX savings claim
  climate_sensitivity: both
  runtime_estimation: "lost_kw = max(effectiveness_expected - effectiveness, 0) × min(C_primary, C_secondary) × abs(primary_entering_temp - secondary_entering_temp), evaluated only with the same validated host derivation"
emissions:
  scope: "1+2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:4c12bcc6c4e2b829160ec10231a487599489e878ca119646ced7e2e92894d490"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:e05ea8e99cacac14977aa1b77d61b744"
  mutants: { caught: 3, total: 3 }
---

## Description

An indirect liquid heat exchanger loses effectiveness when fouling, scale,
blocked channels, internal bypass, wrong fluid properties, or hydraulic changes
reduce the heat it moves for the opportunity available. This rule compares a
host-validated actual thermal effectiveness with a frozen clean/design expected
value for the same operating condition. It reports degradation, not a root
cause and not a raw "approach" temperature.

The four-port point identity matters as much as the arithmetic. Primary and
secondary are fixed topology labels; heating usually makes signed transfer
positive and cooling negative. Either is valid as long as the heat flows from the
warmer inlet to the cooler one. The host checks that first and only then takes the
magnitude, so the graph sees a positive effectiveness or no value at all.

## Detection Logic

```text
shortfall = effectiveness_expected - effectiveness
yEffectivenessLow = shortfall > effectiveness_allowance
yFault = yEffectivenessLow continuously for alarm_delay
```

![HX-0001 block graph](diagram.svg)

The graph has no `Divide`. The host publishes `effectiveness` only after safe
denominator, fluid-property, timestamp, side-energy-balance, and direction
checks, and only if the result is not above 1. A denominator guard downstream
of a division would not prevent that division from evaluating; moving the
validated thermodynamic derivation to the host also supports water/glycol
properties the CXF graph does not carry.

The direction check compares two signs. The first is that of
`primary_entering_temp - secondary_entering_temp`. The second is that of the
reconciled heat rate, positive from primary to secondary, from each side's own
entering and leaving temperatures and flow. They must be the same. Without the
check, a reading that is physically impossible becomes a plausible positive
effectiveness, and the exchanger looks healthy.

The limit of 1 comes last and finds what the other checks cannot. With entering and
leaving sensors swapped on both sides, the two heat rates still agree, and the
direction can still look right. But every reading that passes those checks is then
above 1. Calculated for equal capacity rates, an exchanger at 0.6, 0.7 or 0.9 reads
3.0, 1.75 or 1.125, and the graph calls each of them healthy. Exactly 1 is
still judged. If values above 1 last, the host shows them as a sensor or data problem,
not only as NO_EVAL.

Both comparisons use finite dimensionless scalars and the threshold is strict.
`yEffectivenessLow` is immediate diagnostic evidence; only `yFault` is delayed.

## Possible Diagnoses

1. Plate/tube fouling, scale, biological film, or blocked channels.
2. Internal gasket/bypass leakage or incorrect HX piping.
3. Insufficient or maldistributed flow not caught by the commissioned floors.
4. Degraded or misconfigured glycol concentration/fluid properties.
5. Temperature/flow sensor bias, time misalignment, or swapped side/location. The
   host's checks catch some of these as NO_EVAL instead: entering and leaving
   sensors swapped on one side give the two heat rates opposite signs. Swapped on
   both sides they fail the direction check or give a result above 1. A bias large
   enough to turn the direction around fails the direction check. The checks do not
   catch every wrong reading.
6. Expected model drift, wrong domain, or baseline trained on abnormal data.

## Energy Impact

EFFICIENCY_LOSS with BASELINE_COMPARISON and MEDIUM confidence. Lost transfer
must be replaced by upstream boilers, chillers, heat pumps, district energy, or
longer pumping. The estimator uses the same validated available-rate basis as
the effectiveness calculation; this two-point graph alone cannot produce kW.
Guelpa and Verda's 1.6% is a network-wide expected benefit from a cleaning
program across 325 substations, not a savings range to assign to one alarm.

## Emissions Impact

Scope 1+2, PROXY_EMISSIONS. Apply the marginal emissions rate of the actual
replacement heat source and electricity used while the fault is active. Do not
infer fuel/electric split from transfer direction alone.

## Deviations

- **The thermodynamic ratio is host-derived.** EnergyPlus documents the
  epsilon-NTU physics, but the repository graph intentionally compares two safe
  scalars instead of dividing inside CXF. This is a safety and fluid-property
  adaptation, not a claim that the host model is standardized.
- **`effectiveness_allowance = 0.125` is not portable.** No source supplies a
  universal threshold. The exact binary value makes strict-boundary vectors
  unambiguous; deployment must replace it before enabling evaluation.
- **The field method is precedent, not a transcribed algorithm.** Guelpa and
  Verda use a calibrated fouling workflow under variable district-heating
  conditions. This card keeps the baseline/error-domain obligation but does not
  claim to reproduce their full method.
- **No in-graph readiness flag.** Baseline/domain, denominator, balance, and
  direction validity depend on provenance and configuration beyond two boundary
  points; they are mandatory host NO_EVAL gates. So is the limit of 1, because the
  graph takes a value above 1 for a very good exchanger.
- **An exchanger that moves no measurable heat is NO_EVAL here, not a fault.** With
  flow on both sides and the inlets far enough apart, the direction of a heat rate
  inside its uncertainty is unknown, so there is no value to judge. A host shows
  that state: it can be a blocked or bypassed exchanger, or a wrong sensor.
- **No suppression.** HX-0002 may explain why HX-0001 is unevaluable, but rule
  IDs are not equipment-instance scoped. A host gates the same instance rather
  than globally suppressing every HX-0001 when any HX-0002 is active.
- **Initial scope excludes steam.** Phase change needs a different capacity and
  topology contract even though some trade usage calls it hydronic.

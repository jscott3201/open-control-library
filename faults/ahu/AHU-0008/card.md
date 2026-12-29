---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0008
name: SAT ≠ MAT in economizer mode
equipment: ahu
status: verified
phase: 1
method: rule
severity: 3
category: COMFORT_ENERGY
confidence: LOW
estimation_method: QUALITATIVE_ONLY
source:
  - "HVAC FDD Reference v1.0 §5.8.1 (index; card abbreviated)"
  - "ASHRAE Guideline 36-2021 addendum p, §5.16.14, Table 5.16.14.7, FC#8. The card was first written from the public review of addendum u to 36-2018; the equation, the operating states and the default values are the same in addendum p"
  - "NISTIR 7365 (defaults provenance)"
  - "PNNL-25985 (EEM-01, sensor recalibration)"
g36: "§5.16.14 FC#8"
clusters: []
suppresses: []
suppressed_by: [AHU-0028]
related: [AHU-0002, AHU-0003, AHU-0010, AHU-0028]
playbooks: [sensor-drift]
operating_states: "OS#2 (free cooling, modulating OA) — host-gated"
preconditions: "The unit must have a MAT sensor; G36 omits FC#8 where there is none. Evaluate only in OS#2, which G36 Table 5.16.14.4 defines by actuator signature: heating coil = 0, cooling coil = 0, minimum OA position < OA damper < 100% (the table for one common outdoor air damper; a unit with a return fan uses Table 5.16.14.2, whatever its outdoor air dampers, which goes by the return air damper and not by the outdoor air damper; one with relief dampers or relief fans and a separate minimum outdoor air damper uses Table 5.16.14.3). Outside that state a coil is legitimately working and SAT is supposed to differ from MAT, so the equation means nothing. Supply fan running, since neither temperature describes a stream that is not moving. Per §5.16.14.10 the host suspends evaluation while the AHU is off and for ModeDelay (30 min) after a mode change in any zone group the AHU serves, while the coils and damper are still stroking. Silence this rule while AHU-0028 is active: MAT is an input here and FC-062 is its integrity gate. When any gate is unmet the verdict is NO_EVAL, not healthy."
points:
  - Supply_Air_Temperature_Sensor
  - Mixed_Air_Temperature_Sensor
outputs:
  - name: yFault
    description: True while |sat − fan_rise − mat| has stayed above combined_error for at least alarm_delay
params:
  fan_rise:
    default: 1.0
    unit: "°C"
    description: "Temperature rise across the supply fan (G36 dTSF). Subtracted from the raw SAT − MAT difference so the comparison is about coil and sensor behavior rather than shaft work. A site that measures its own fan rise — a high-static or direct-drive plenum fan can be well off 1 °C — sets this to the measured value; the threshold is unaffected, since fan rise centers the band and sensor error sizes it."
    cxf: fanConst.k
  combined_error:
    default: 3.1623
    unit: "°C"
    description: "Half-width of the band the fan-heat-corrected difference may occupy, composed as the root-sum-square of the two sensor error bands: sqrt(eSAT² + eMAT²) = sqrt(1² + 3²) = sqrt(10) ≈ 3.1623 °C with the G36 Table 5.16.14.6 defaults. Errors add in quadrature rather than linearly because two independent sensors are unlikely to be wrong in the same direction at once. A site with a different MAT accuracy recomputes the root-sum-square: eMAT = 4 °C gives sqrt(1 + 16) = sqrt(17) ≈ 4.1231 °C."
    cxf: devBig.t
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (G36 AlarmDelay, 30 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: AHU coil valves and the supply/mixed air sensor pair
  savings_range: "sensor-dependent (HVAC FDD Reference §5.8.1 index row, mapped there to PNNL-25985 EEM-01)"
  climate_sensitivity: neutral
  runtime_estimation: "none — the rule sees two temperatures and no airflow, so the leak-through it may be reporting cannot be turned into a rate; the diagnosis has to land first, because a drifted sensor costs nothing directly and a leaking valve costs plant energy continuously"
emissions:
  scope: "1|2"
  method: QUALITATIVE_EMISSIONS
validation:
  - kind: simulation_fpr
    harness: simharness/v1
    date: 2026-08-18
    fleet: "B2B OfficeMedium x8 ASHRAE climate zones (1-8), one July + one January week, 3 VAV loops each, host-gated (fan + OS)"
    scenarios: 33
    failures: 0
verified:
  content_id: "oce:canon1:297ba768dcbc67b1bf90f954478dc9eca700a76dbee98a3a8590cb6952e9ab8f"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:6638f2f58653586e16a59480ad51c7fb"
  mutants: { caught: 3, total: 3 }
---

## Description

In OS#2 the air handler runs as a modulating economizer: both coils are
commanded shut, so the only thing between the mixed-air sensor and the
supply-air sensor doing any work is the supply fan. Air should leave at the
temperature it arrived plus the degree or so the fan puts in. A disagreement
larger than the two sensors' combined error after that fan rise is taken out
means something in between is adding or removing heat, or a sensor is not
reporting the stream it is mounted in.

This is the one state where the two sensors can be audited against each other
at no cost — everywhere else a coil is doing work and SAT is supposed to differ
from MAT. The fault is deliberately non-committal about direction: air leaving
too warm points at hot water leaking through a seated heating valve, too cold
at chilled water doing the same. Either way the plant is serving a coil nobody
commanded, which no command-following check can see.

## Detection Logic

```
G36 §5.16.14 FC#8, applies to OS#2 (omitted if the unit has no MAT sensor):

    | SAT_AVG − dTSF − MAT_AVG | > sqrt(eSAT² + eMAT²)

with the Table 5.16.14.6 defaults:

    | sat − 1.0 − mat | > sqrt(1² + 3²) ≈ 3.1623 °C

yFault = (|sat − fan_rise − mat| > combined_error), sustained for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0008 block graph](diagram.svg)

Fan rise and sensor error do different jobs, which is why they are separate
parameters: `fan_rise` positions the center of the acceptance band —
the difference the unit is expected to show — and `combined_error` sets its
half-width. Retuning one does not imply retuning the other. The fan-heat term
is a constant source into a `Subtract` rather than an `AddParameter` with a
negative parameter, so `fanConst.k` holds the physical quantity with its
physical sign and a host that measures a 1.4 °C rise can set 1.4 (precedent:
AHU-0021's `designConst`).

The comparison is strict. A deviation equal to the shipped 3.1623 °C threshold
reads clear; the unrounded root-sum-square limit is slightly lower. `persist` requires
30 minutes of continuous violation and any interruption restarts the timer.

## Possible Diagnoses

Per G36 §5.16.14 Table 5.16.14.7, FC#8:

1. SAT sensor error — cheapest to rule out with a hand-held reference in the
   supply duct
2. MAT sensor error — harder, since a mixed-air sensor can be in calibration
   and still read a stratified slice of the plenum instead of the mixture
   (AHU-0028 catches the gross version)
3. Cooling coil valve leaking or stuck open — chilled water through a valve
   commanded to 0 shows up here and nowhere in the command stream
4. Heating coil valve leaking or stuck open — the mirror case, and the more
   expensive one in this state: the unit chose free cooling because outdoor air
   was useful, and boiler energy is being spent to undo it

## Energy Impact

COMFORT_ENERGY, QUALITATIVE_ONLY — the grades in the
reference's §5.8.1 index row, which maps the fault to PNNL-25985 EEM-01 (sensor
recalibration) and publishes savings as sensor-dependent. Nothing is estimated
from the rule's inputs: two temperatures and no airflow give no power term, and
the difference is ambiguous between a lying sensor and a leaking valve. Those
have very different costs — a drifted sensor burns nothing directly, while a
valve leaking through in free cooling burns plant energy continuously, and
worse than the same leak elsewhere because the unit entered OS#2 on the finding
that outdoor air could do the job unaided. Climate-neutral.

Confidence is LOW because the rule cannot tell an error of the SAT or MAT sensor from a
leaking coil valve. Compare both sensors with a reference reading on site before a
valve is repaired.

## Emissions Impact

QUALITATIVE_EMISSIONS; the block is library-assigned, as the
§5.8.1 index carries no emissions column. Scope `1|2` because the equation
cannot tell which coil is leaking: a hot water valve passing flow lands in
Scope 1 (Scope 2 for electric resistance or heat pump heat), a chilled water
valve or stuck DX circuit in Scope 2. The sensor-error diagnoses have no direct
emissions. Avoided-emissions basis: N/A — no quantity is estimated.

## Deviations

- **The reference card is an index row, so this card is built from G36.**
  §5.8.1 gives the code, the name, and the energy grades, with no equation,
  vectors, or severity. The equation, OS#2 applicability, four diagnoses, and
  internal-variable defaults come from ASHRAE Guideline 36 §5.16.14, first read in
  the public review of addendum u to 36-2018. Addendum p to 36-2021 keeps them and
  renumbers the clauses and tables; the numbers on this card are addendum p's.
- **Severity 3 is library-assigned.** The index has no severity column, and
  G36's Level 3 alarm grading (§5.16.14.14) is a reporting priority rather than
  a ranking. The value matches every other G36 001-range card here.
- **Energy profile follows the §5.8.1 index row** (COMFORT_ENERGY /
  QUAL, EEM-01, savings "sensor-dependent"); the emissions block is
  library-assigned. The row's LOW grades the energy figure; the card's `confidence`
  rates the alarm and has its own reason (Energy Impact).
- **Root-sum-square threshold shipped as one number.** G36 writes the bound as
  `sqrt(eSAT² + eMAT²)`; the graph carries the rounded 3.1623 °C in
  `devBig.t`, so a host retunes one parameter and no square root runs at
  runtime. The composition is spelled out in the parameter description because
  the arithmetic is not linear: a 4 °C mixed-air sensor gives sqrt(1 + 16) ≈
  4.1231 °C, not 1 + 4.
- **The comparison stays strict.** Rounding the default limit up to four decimal
  places leaves a narrow interval above √10 that the shipped rule treats as clear.
- **Fan heat enters as a constant signal, not a negative parameter.** An
  `AddParameter` with `p = −1.0` computes the same deviation but stores the fan
  rise with an inverted sign, so a host setting a measured value through
  `set_param` would double the error instead of correcting it.
- **Instantaneous samples instead of averaged signals.** G36 compares 5-minute
  rolling averages sampled at 1-minute intervals; this rule compares raw
  samples and leans on the 30-minute `persist` delay. Not equivalent —
  persistence resets on every compliant tick, so an oscillating difference can
  hide indefinitely, while a drifted sensor and a leaking valve are steady
  offsets and read the same either way. (Honesty note carried from AHU-0002.)
- **Suppression is declared, not encoded.** AHU-0028 gates MAT integrity and
  silences this rule while active; the engine is status-blind, so the
  relationship lives in `suppressed_by` for the host to enforce.
- **Operating-state gating and NO_EVAL are frontmatter, not graph.** G36 scopes
  FC#8 to OS#2 (§5.16.14.7.b, Table 5.16.14.7), suspends evaluation for ModeDelay after a mode
  change, and suspends it entirely when the AHU is off (§5.16.14.10). A host
  that evaluates in OS#1 or OS#4 will see this rule assert continuously —
  correctly by the equation and meaninglessly in fact, because a working coil
  is exactly what the difference is measuring.
- `persist.delayOnInit = true` (Modelica/CDL default is `false`): a deviation
  already present at load waits out the full 30 minutes rather than alarming on
  the first tick after a controller restart. Library-wide choice, per
  AHU-0016.

## Notes

This rule and AHU-0010 are the G36 pair testing whether two temperatures that
ought to be equal actually are, and both are close cousins of AHU-0028.
FC-062 tests *containment* — MAT inside the OAT–RAT envelope — a law that holds
in every operating state; these two test *equality*, which holds in one state
each, and size their bands as the root-sum-square of two specific sensors'
error. The pair also splits the AHU at the fan: FC-010 compares MAT against
OAT, both upstream, and carries no fan-heat term. Run the
[sensor-drift](../../../playbooks/sensor-drift.md) playbook before touching a
valve — a hand-held reference settles the SAT question in minutes, and a sensor
runs $30–$80.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
wrong-mode evaluation; suppressor states.

**Evidence.** OS#2 from the actuator signature (both coils commanded 0, OA
damper between its commissioned minimum and 100%); a unit without a measured
MAT sensor is not commissioned (an inferred MAT would be circular).

**State.** Eligibility loss (gate, invalid/stale samples, suppression)
withholds the verdict and discards persistence; the full delay re-runs on
resumption. Rebinding starts a new instance; state is never carried across.
Suppressor: only an AHU-0028 instance bound to this unit's own oat/rat/mat at
its stamped content id, gates met and inputs fresh, may suppress; while it
asserts the outward verdict is SUPPRESSED (reason AHU-0028/instance), not OK. A
missing, stale, draft, or differently-stamped suppressor has no authority:
verdict NO_EVAL (suppressor unavailable), never OK and never a valid
suppression. On its fresh recovery this rule restarts persistence;
pre-suppression ticks never count.

**Verdict.** Outside OS#2 or inside ModeDelay → NO_EVAL.

---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0015
name: Inactive heating coil temperature rise
equipment: ahu
status: verified
phase: 1
method: rule
severity: 2
category: CRITICAL_WASTE
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §5.8.1 (index; card abbreviated)"
  - "ASHRAE Guideline 36-2021 addendum p, §5.16.14, Table 5.16.14.7, FC#15. The card was first written from the public review of addendum u to 36-2018; the equation, the operating states and the default values are the same in addendum p"
  - "NISTIR 7365 (defaults provenance)"
  - "PNNL EEM-03 (leaking coil valves; the §5.8.1 index row's EEM mapping)"
g36: "§5.16.14 FC#15"
clusters: []
suppresses: []
suppressed_by: [AHU-0028]
related: [AHU-0016, AHU-0020, AHU-0014, AHU-0012, AHU-0028]
playbooks: [stuck-actuator]
operating_states: "OS#2-#4 (heating coil commanded off) — host-gated"
preconditions: "Supply fan running, and the unit in one of the three states where G36 requires the heating coil to be off (Table 5.16.14.4, for one common outdoor air damper; a unit with a return fan uses Table 5.16.14.2, whatever its outdoor air dampers, which goes by the return air damper and not by the outdoor air damper; one with relief dampers or relief fans and a separate minimum outdoor air damper uses Table 5.16.14.3): OS#2 free cooling (HC = 0, CC = 0, minimum < OA damper < 100%), OS#3 mechanical plus economizer cooling (HC = 0, CC > 0, OA damper = 100%), or OS#4 mechanical cooling on minimum OA (HC = 0, CC > 0, OA damper at minimum). In OS#1 the coil is commanded to heat and a rise across it is the intended result, not a fault. Suspend evaluation for ModeDelay (30 min) after any mode or operating-state change in a zone group the AHU serves, and whenever the AHU is not operating (G36 §5.16.14.10) — a coil coasting down still shows its rise, and a preheat coil in freeze protection shows one on purpose. This binding reads the coil through MAT and SAT, so a unit with no MAT sensor cannot run the rule as shipped: install dedicated coil sensors and rebind, or omit. Silence the rule while AHU-0028 is active: a MAT outside the OAT/RAT envelope is not a coil entering temperature. When any gate is unmet the verdict is NO_EVAL, not healthy."
points:
  - Supply_Air_Temperature_Sensor
  - Mixed_Air_Temperature_Sensor
outputs:
  - name: yFault
    description: True while sat has stayed more than coil_rise_threshold above mat for at least alarm_delay
params:
  coil_rise_threshold:
    default: 4.1623
    unit: "°C"
    description: "Temperature rise across the heating coil that stops being fan heat and sensor noise and starts being heat. Composed from the G36 §5.16.14 internal variables as sqrt(eHCET² + eHCLT²) + dTSF = sqrt(3² + 1²) + 1 ≈ 4.1623, using the proxied epsilons Table 5.16.14.6 prescribes when the coil is read through MAT and SAT (eHCET = eMAT = 3 °C, eHCLT = eSAT = 1 °C) and the fan-heat term dTSF = 1 °C, which belongs here because the supply fan sits between the two sensors and its rise would otherwise be charged to the coil. Retunes: dedicated sensors bracketing the coil with the fan outside the pair drop the dTSF term and their own epsilons, giving sqrt(2)·1 ≈ 1.41 for a matched ±1 °C pair or 3.1623 if the entering sensor keeps a 3 °C band; a site that measures a fan rise other than 1 °C substitutes it directly"
    cxf: riseBig.t
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (G36 AlarmDelay, 30 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: AHU heating coil, and in OS#3-#4 the cooling coil paying to undo it
  savings_range: "No generic savings range claimed; site estimate only from host-supplied supply airflow with the formula in runtime_estimation"
  climate_sensitivity: cooling-dominant
  runtime_estimation: "waste_kw = supply_airflow_m3s × 1.2 kg/m³ × 1.005 kJ/kg·K × ((sat − mat) − dTSF) — signed net sensible heating between the two temperature sensors, with the fan-heat rise dTSF subtracted. supply_airflow_m3s is host-supplied (measured preferred; a design value is an assumption and must be stated). This is not heating-coil load alone: in OS#3–#4 an active cooling coil can mask part of it, and duct heat gain is unmeasured. If the quantity is not positive, no waste is claimed."
emissions:
  scope: "1+2"
  method: PROXY_EMISSIONS
validation:
  - kind: simulation_fpr
    harness: simharness/v1
    date: 2026-08-18
    fleet: "B2B OfficeMedium x8 ASHRAE climate zones (1-8), one July + one January week, 3 VAV loops each, host-gated (fan + OS)"
    scenarios: 48
    failures: 0
verified:
  content_id: "oce:canon1:e33cf9ebb75156f04d812f95c6a494d5c9fe0d738a936f97056d99cde9d08cb5"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:037b9164ffc48fcf0c327d9d667e699c"
  mutants: { caught: 3, total: 3 }
---

## Description

In OS#2, OS#3, and OS#4 the heating coil is closed by definition — G36 identifies
all three states partly by `HC = 0`. The fan warms the air, but in OS#3 and OS#4 the
active cooling coil can reduce the net rise or produce a drop. When SAT reads
several degrees above MAT anyway, hot water is moving through a valve that reports
itself shut, or an electric or gas stage is energized that nothing called for.

In OS#3 and OS#4 the cooling coil is running at the same time, so every
kilowatt the leaking coil adds is a kilowatt the chiller is paid to remove —
the AHU-0016 failure arriving through a different door. In OS#2 the leak
spends the economizer's savings by warming the outdoor air that was supposed to
do the cooling, often pushing the unit into mechanical cooling it did not need.
This rule and AHU-0014 are AHU-0016's silent siblings: that rule reads the
two valve *commands* and needs both past 5% open, so a valve reporting 0% and
flowing anyway is invisible to it.

## Detection Logic

```
rise   = sat − mat
yFault = rise > coil_rise_threshold,
         sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0015 block graph](diagram.svg)

G36 writes the test as `HCLT_AVG − HCET_AVG ≥ sqrt(eHCET² + eHCLT²) + ΔTSF*`,
footnoting the fan-heat factor as included or not depending on where the coil
sensors sit. This library binds `HCET := mat` and `HCLT := sat` — the
instrumentation most air handlers actually have — which brings the proxied
epsilons (3 °C mixed-air, 1 °C supply-air, root-sum-square 3.1623 °C) and puts
the supply fan inside the measurement, so the ΔTSF term applies: 3.1623 + 1 =
4.1623 °C.

Here the term is doing physical work rather than bookkeeping. A healthy
draw-through unit with both coils shut already reads `sat − mat` = +1.0 °C.
Drop the term and the test charges that degree to the coil: the threshold falls
to 3.1623 °C, a true coil rise of 2.17 °C reports as a leak, and on a unit
whose fan adds more than 3.16 °C the alarm never clears. With the term the
shipped test fires precisely when the coil's own contribution exceeds the
3.1623 °C sensor floor.

The comparison is strict, so a rise sitting exactly on 4.1623 °C reads healthy
where G36 would report the fault. `persist` requires 30 continuous minutes and
any interruption restarts the timer, which separates a leaking valve from a
coil giving up the hot water still standing in it after a state change.

## Possible Diagnoses

Transcribed from G36 §5.16.14 FC#15:

1. HCET sensor error
2. HCLT sensor error
3. Heating coil valve stuck open or leaking

The single-zone version of the same row (§5.18.13, Table 5.18.13.5 in addendum
p) adds "gas or electric heat stuck on", which applies to any unit with a
non-hydronic heat source even though the VAV row omits it.

Under this library's binding, diagnoses 1 and 2 read as MAT and SAT sensor
error, and they are the cheap ones to eliminate first. Diagnosis 3 dominates in
the field and is why the card carries the
[stuck-actuator](../../../playbooks/stuck-actuator.md) playbook: a two-way
valve whose seat has eroded, or an actuator that has lost its close position,
passes water at a command of 0% and no command-based rule will ever see it.

## Energy Impact
CRITICAL_WASTE, PROXY_ESTIMATION. The rule reads two temperatures, not airflow, coil
load from a meter, or valve leakage directly. The host-side estimate is signed net
sensible heating between MAT and SAT:

```
waste_kw = supply_airflow_m3s × 1.2 × 1.005 × ((sat − mat) − dTSF)
```

Inputs the host must supply and state: supply airflow in m³/s (measured
preferred; design airflow is an assumption), density and specific heat, and
dTSF, the fan-heat rise subtracted above. In OS#3–#4 the cooling coil can mask
some heating, so this is net heating, not the heating coil's load alone. No
generic percentage is claimed: the reference index maps leaking-valve
correction to PNNL EEM-03 at population level, but this finding is a
temperature signature and does not by itself confirm a leaking valve.

## Emissions Impact
Scope 1 + 2, PROXY_EMISSIONS; no annual figure is claimed. The unwanted heating is
Scope 1 for gas or Scope 2 for electric heat, and the cooling that removes it again
in OS#3–#4 is Scope 2 purchased electricity (MOER). On an all-electric site the
exchange collapses to Scope 2. When the cause is a sensor error there is nothing to
attribute.

## Deviations

- **Energy/emissions classification (catalog correction, GitHub #165).** The temperatures are measured but airflow and coil load are not, so the estimate is a proxy (was DIRECT_MEASUREMENT); classified PROXY_ESTIMATION with no generic savings percentage or annual emissions figure claimed.

- **The reference card is abbreviated; G36 is the normative text.** The HVAC
  FDD Reference carries AHU-0015 only as a §5.8.1 index row — no equation,
  internal variables, vectors, severity, diagnoses, or preconditions. Detection
  logic and the diagnosis list come from ASHRAE Guideline 36 §5.16.14 FC#15,
  first read in the public review of addendum u to 36-2018. Addendum p to 36-2021
  keeps them and renumbers the clauses and tables; this card uses its numbers. The
  fourth diagnosis comes from the single-zone table (Table 5.18.13.5) and is marked
  as such.
- **HCET and HCLT are bound to MAT and SAT.** G36 leaves the instrumentation
  open (§5.16.14.5) and Table 5.16.14.6 supplies the proxied epsilons. The
  consequence is that the rule sees the whole air path from the mixing box to
  the supply sensor: the fan is inside the measurement (handled by dTSF) and so
  is any duct heat gain between coil and sensor (not handled — on this fault it
  biases the rise upward and makes the rule slightly louder, the opposite of
  its effect on AHU-0014). A site with dedicated coil sensors rebinds the two
  boundary inputs at deployment and retunes `coil_rise_threshold` with its own
  sensor errors; because the fan is then outside the pair, that retune also
  drops the dTSF term.
- **The fan-heat term is included, and here it is what keeps healthy units
  quiet.** Fan heat and coil heat both raise SAT, so the measured rise is the
  true coil rise *plus* one dTSF and the threshold must discount the fan's own
  contribution before charging anything to the coil. On the cooling side the
  fan works the other way and AHU-0014 subtracts the term. Sites with a measured
  fan rise other than 1 °C substitute it in the sum directly.
- **G36's `≥` becomes a strict `>`.** CDL `Reals` offers only strict
  comparisons, so a rise of exactly 4.1623 °C reads healthy where G36 reports
  the fault. Measure zero on a real temperature signal, and it errs toward
  silence. A host binding coarsely quantized temperatures should retune the
  threshold down rather than rely on the signal overshooting.
- **The threshold is a rounded constant, not a root-sum-square computed in the
  graph.** sqrt(3² + 1²) + 1 = 4.16227766…, shipped as 4.1623 — high by
  2.2 × 10⁻⁵ °C, four orders of magnitude below the resolution of the sensors
  feeding it, and one number to retune instead of three.
- **Instantaneous samples instead of 5-minute rolling averages.** G36 computes
  every §5.16.14 signal as a 5-minute rolling average with 1-minute sampling;
  this library consumes instantaneous points and lets the 30-minute AlarmDelay
  stand in. Not equivalent — persistence resets on every compliant tick, so an
  oscillating rise (a short-cycling electric stage) can hide indefinitely,
  while the steady leak of a failed valve seat reads the same either way.
  (Honesty note from AHU-0002.)
- **Operating states, ModeDelay, and the not-operating suspension are host-side
  preconditions.** G36 scopes FC#15 to OS#2–#4 and suspends evaluation after a
  mode change in a served zone group and whenever the AHU is off; none of it is
  in the graph, per the library's stance. Freeze protection deserves its own
  mention there: a preheat coil driven open to protect itself produces this
  exact signature while doing its job. G36 attaches no "omit if no MAT sensor"
  qualifier to FC#15, but this library's binding needs MAT, so the qualifier
  applies to the shipped rule and lives in `preconditions`.
- **Severity 2 is the library's.** The §5.8.1 index carries no severity column.
  Severity 2 puts this fault with AHU-0016 and AHU-0020 rather than the
  001-range comparison rules at 3, which is where CRITICAL_WASTE points. G36's Level 3 alarm grading is a priority scheme, not this
  library's 1–4 scale.
- **The energy profile is no longer the index row's copied values.** The
  §5.8.1 row supplied the original energy profile (including its confidence,
  direct-measurement classification and EEM-03 percentage); under GitHub #165
  those are replaced by this library's own classification
  (PROXY_ESTIMATION/PROXY_EMISSIONS, no generic percentage — see the
  catalog-correction bullet above), because airflow and coil load are not measured.
  The confidence, HIGH before, is MEDIUM because an error of the MAT or the SAT
  sensor can give the alarm with the heating valve shut (diagnoses 1 and 2). The
  runtime formula, climate sensitivity and emissions block are the library's,
  reasoned from the operating states the fault is evaluated in.
- `persist.delayOnInit = true` (Modelica/CDL default is `false`), the library's
  standing choice: a violation already present at load waits out the full 30
  minutes instead of alarming on the first tick after a controller restart.

## Notes

This rule and AHU-0012 test the same sign, on the same two sensors, in overlapping
states, and both exist on purpose. AHU-0012 thresholds at eSAT + eMAT + ΔTSF = 5.0
°C — bands added linearly, worst case — while this one adds them in quadrature to
4.1623 °C, the sharper composition when the errors are independent, so this rule can
detect a sustained rise about 0.84 °C smaller; a step above both limits can trip
both at the same time. FC#12 includes cooling-capacity failures, unintended heating
and sensor errors; FC#15 specifically names the heating valve and the two coil
temperature sensors, so a host that wants one alarm should keep this one. Start at
the sensors, since a MAT reading low or a SAT reading high produces this trace with
nothing wrong in the mechanical room; an active AHU-0028 should already be
suppressing the rule. Then isolate the coil and watch the rise collapse to fan heat
— or, on electric or gas heat, check the stage's contactor or safety interlock.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
freeze-protect exclusion; suppressor states.

**Evidence.** OS#2–OS#4 (heating commanded off) from the actuator signature;
freeze-protection preheat is an explicit exclusion, as are AHU-off/coast-down.
Sensor pairing as AHU-0014.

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

**Verdict.** In OS#1, freeze-protect, or inside ModeDelay → NO_EVAL.

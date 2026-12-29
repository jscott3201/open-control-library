---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0014
name: Inactive cooling coil temperature drop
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
  - "ASHRAE Guideline 36-2021 addendum p, §5.16.14, Table 5.16.14.7, FC#14 (the fan heat term is subtracted)"
  - "ASHRAE Guideline 36-2018 addendum u, public review, §5.16.14 FC#14: the first source of this card; it added the fan heat term"
  - "NISTIR 7365 (defaults provenance)"
  - "PNNL EEM-03 (leaking coil valves; the §5.8.1 index row's EEM mapping)"
g36: "§5.16.14 FC#14"
clusters: []
suppresses: []
suppressed_by: [AHU-0028]
related: [AHU-0016, AHU-0020, AHU-0015, AHU-0005, AHU-0028]
playbooks: [stuck-actuator]
operating_states: "OS#1-#2 (cooling coil commanded off) — host-gated"
preconditions: "Supply fan running, and the unit in one of the two states where G36 requires the cooling coil to be off: OS#1 heating (Table 5.16.14.4: HC > 0, CC = 0, OA damper at minimum) or OS#2 free cooling (HC = 0, CC = 0, minimum < OA damper < 100%); that is the table for one common outdoor air damper; a unit with a return fan uses Table 5.16.14.2, whatever its outdoor air dampers, which goes by the return air damper and not by the outdoor air damper; one with relief dampers or relief fans and a separate minimum outdoor air damper uses Table 5.16.14.3. In OS#3 and OS#4 the coil is commanded to cool and a drop across it is the intended result, not a fault. Suspend evaluation for ModeDelay (30 min) after any mode or operating-state change in a zone group the AHU serves, and whenever the AHU is not operating (G36 §5.16.14.10) — a coil coasting down still shows its drop. This binding reads the coil through MAT and SAT, so a unit with no MAT sensor cannot run the rule as shipped: install dedicated coil sensors and rebind, or omit. Silence the rule while AHU-0028 is active: a MAT outside the OAT/RAT envelope is not a coil entering temperature. When any gate is unmet the verdict is NO_EVAL, not healthy."
points:
  - Mixed_Air_Temperature_Sensor
  - Supply_Air_Temperature_Sensor
outputs:
  - name: yFault
    description: True while mat has stayed more than coil_drop_threshold above sat for at least alarm_delay
params:
  coil_drop_threshold:
    default: 2.1623
    unit: "°C"
    description: "Measured drop mat − sat above which the coil's own drop is beyond the root-sum-square allowance for the two sensors' errors. Composed from the G36 §5.16.14 internal variables as sqrt(eCCET² + eCCLT²) − dTSF = sqrt(3² + 1²) − 1 ≈ 2.1623, using the proxied epsilons Table 5.16.14.6 prescribes when the coil is read through MAT and SAT (eCCET = eMAT = 3 °C, eCCLT = eSAT = 1 °C) and a fan rise dTSF of 1 °C. The term is subtracted because the supply fan sits between the two sensors and warms the air the coil cools, so mat − sat is the coil's drop minus the fan's rise. Retunes: a fan rise other than 1 °C goes into the sum, for a variable-speed fan the smallest one it runs at (2.6623 at 0.5 °C, the default of Addendum p to G36-2021 §5.18.13 for a single-zone unit); where the fan is not between the two sensors the term goes and the sensors' own errors remain, 3.1623 for a 3 °C entering and a 1 °C leaving sensor, or sqrt(2)·1 ≈ 1.41 for a matched ±1 °C pair at the coil"
    cxf: dropBig.t
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (G36 AlarmDelay, 30 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: AHU cooling coil, and in OS#1 the heating coil paying to undo it
  savings_range: "No generic savings range claimed; site estimate only from host-supplied supply airflow with the formula in runtime_estimation"
  climate_sensitivity: heating-dominant
  runtime_estimation: "waste_kw = supply_airflow_m3s × 1.2 kg/m³ × 1.005 kJ/kg·K × ((mat − sat) + dTSF) — signed net sensible cooling between the two temperature sensors, with the fan-heat correction dTSF added back. dTSF is the fan rise between the two sensors: zero where the fan is not between them. supply_airflow_m3s is host-supplied (measured preferred; a design value is an assumption and must be stated). This is not cooling-coil load alone: in OS#1 an active heating coil can mask part of it, and duct heat gain between coil and sensor is unmeasured. If the quantity is not positive, no waste is claimed."
emissions:
  scope: "1+2"
  method: PROXY_EMISSIONS
validation:
  - kind: simulation_fpr
    harness: simharness/v1
    date: 2026-08-18
    fleet: "B2B OfficeMedium x8 ASHRAE climate zones (1-8), one July + one January week, 3 VAV loops each, host-gated (fan + OS)"
    scenarios: 33
    failures: 0
    notes: "This run measured the rule at its earlier threshold of 4.1623 °C, on simulated sensors without error; 2.1623 °C has not been swept"
verified:
  content_id: "oce:canon1:2524307b1061bd45b71921939dc5df00ced4ec367271b9b6e198455a1a97841b"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:b3a3365cd865aa207f9dfb6db7c5b6f5"
  mutants: { caught: 5, total: 5 }
---

## Description

In OS#1 and OS#2 the cooling coil is closed by definition — G36 identifies both
states partly by `CC = 0`. In OS#2 the fan alone can account for a temperature rise.
In OS#1 the heating coil can also warm the air between the mixing box and the supply
sensor. When SAT instead reads several degrees *below* MAT, something is pulling
heat out of the stream: chilled water past a valve that reports itself shut, or a DX
circuit that never got the message to stop.

The waste is worst in OS#1, where every kilowatt the leaking coil removes is a
kilowatt the heating coil is paid to put back — the AHU-0016 failure arriving
through a different door. In OS#2 there is no heating bill, but chilled water
is still being made and pumped for air the economizer was cooling for nothing.
This rule and AHU-0015 are AHU-0016's silent siblings: that rule reads the
two valve *commands* and needs both past 5% open, so a valve reporting 0% and
flowing anyway is invisible to it. This pair reads the temperature signature
and does not care what the command says.

## Detection Logic

```
drop   = mat − sat
yFault = drop > coil_drop_threshold,
         sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0014 block graph](diagram.svg)

G36 writes the test as `CCET_AVG − CCLT_AVG ≥ sqrt(eCCET² + eCCLT²) − ΔTSF*`,
footnoting the fan-heat factor as included or not depending on where the coil
sensors sit. This library binds `CCET := mat` and `CCLT := sat` — the
instrumentation most air handlers actually have — which brings the proxied
epsilons (3 °C mixed-air, 1 °C supply-air, root-sum-square 3.1623 °C) and puts
the supply fan between the two sensors.

There the fan hides part of the coil's work. It warms the air by about 1 °C while
the coil cools it, whether it sits after the coil or before it, so `mat − sat` is
the coil's drop *minus* the fan's rise. A coil drop of 3.1623 °C, the allowance
for the two sensors, therefore reads 3.1623 − 1 = 2.1623 °C. This holds only with
the fan between the sensors. If SAT is read upstream of the fan, or dedicated
sensors sit at the coil, the measured drop is the coil's own: set the threshold to
the root-sum-square of the sensors' errors, without the fan term. Left at 2.1623 °C
the rule would then be 1 °C too sharp and could report healthy units.

The comparison is strict, so a drop sitting exactly on 2.1623 °C reads healthy
where G36 would report the fault. `persist` requires 30 continuous minutes and
any interruption restarts the timer, which separates a leaking valve from a
coil giving up the chilled water still standing in it after a state change.

## Possible Diagnoses

Transcribed from G36 §5.16.14 FC#14:

1. CCET sensor error
2. CCLT sensor error
3. Cooling coil valve stuck open or leaking
4. DX cooling stuck on

Under this library's binding, diagnoses 1 and 2 read as MAT and SAT sensor
error, and they are the cheap ones to eliminate first. Diagnosis 3 dominates in
the field and is why the card carries the
[stuck-actuator](../../../playbooks/stuck-actuator.md) playbook: a two-way
valve whose seat has eroded, or an actuator that has lost its close position,
passes water at a command of 0% and no command-based rule will ever see it.
Diagnosis 4 is the DX equivalent — a stuck contactor or a compressor a local
safety has latched on.

## Energy Impact
CRITICAL_WASTE, PROXY_ESTIMATION. The rule reads two temperatures, not airflow, coil
load from a meter, or valve leakage directly. The host-side estimate is signed net
sensible cooling between MAT and SAT:

```
waste_kw = supply_airflow_m3s × 1.2 × 1.005 × ((mat − sat) + dTSF)
```

Inputs the host must supply and state: supply airflow in m³/s (measured
preferred; design airflow is an assumption), density and specific heat, and the
fan-heat term dTSF: the fan's rise between the two sensors, zero where the fan is
not between them. In OS#1 the heating coil can mask some cooling, so this is
net cooling, not the cooling coil's load alone. No generic percentage is
claimed: the reference index maps leaking-valve correction to PNNL EEM-03 at
population level, but this finding is a temperature signature and does not by
itself confirm a leaking valve.

## Emissions Impact
Scope 1 + 2, PROXY_EMISSIONS; no annual figure is claimed. The unwanted cooling is
purchased electricity at the chiller or DX compressor (Scope 2, MOER); in OS#1 the
heating that cancels it is Scope 1 for gas or Scope 2 for electric heat. On an
all-electric site the exchange collapses to Scope 2. When the cause is a sensor
error there is nothing to attribute. Convert only the host-estimated energy change
above.

## Deviations

- **Energy/emissions classification (catalog correction, GitHub #165).** The temperatures are measured but airflow and coil load are not, so the estimate is a proxy (was DIRECT_MEASUREMENT); classified PROXY_ESTIMATION with no generic savings percentage or annual emissions figure claimed.

- **The reference card is abbreviated; G36 is the normative text.** The HVAC
  FDD Reference carries AHU-0014 only as a §5.8.1 index row — no equation,
  internal variables, vectors, severity, diagnoses, or preconditions. Detection
  logic and the diagnosis list come from ASHRAE Guideline 36 §5.16.14 FC#14,
  first read in the public review of addendum u to 36-2018. Addendum p to 36-2021
  corrects the sign of the fan-heat term, which this card follows, and renumbers the
  clauses and tables; this card uses its numbers.
- **CCET and CCLT are bound to MAT and SAT.** G36 leaves the instrumentation
  open (§5.16.14.5) and Table 5.16.14.6 supplies the proxied epsilons. The
  consequence is that the rule sees the whole air path from the mixing box to
  the supply sensor: the fan is inside the measurement (handled by dTSF) and so
  is any duct heat gain between coil and sensor (not handled — it biases the
  drop downward and makes the rule quieter; a duct that loses heat before the
  supply sensor makes it louder). A site with dedicated coil
  sensors rebinds the two boundary inputs at deployment and retunes
  `coil_drop_threshold` with its own sensor errors; because the fan is then
  outside the pair, that retune also drops the dTSF term.
- **The fan-heat term is subtracted, as Addendum p corrects it.** The rule first
  followed Addendum u to Guideline 36-2018, which adds the term: 4.1623 °C, reached
  only by a coil drop of 5.16 °C. Addendum p to Guideline 36-2021 changes the sign for
  FC#14, and the air path gives the same answer (Detection Logic); FC#15 keeps its
  plus, because there fan and coil both warm the air (AHU-0015, GitHub #208).
- **A healthy unit can alarm on sensor error alone.** With nothing leaking,
  `mat − sat` is the MAT error minus the SAT error minus the real fan rise. Errors
  inside the guideline's allowances can then pass 2.1623 °C: at a 1 °C rise a MAT 3 °C
  high with a SAT 1 °C low (3.0 °C), at 0.5 °C the MAT error alone (2.5 °C), at 0.3 °C
  a MAT 2 °C high with a SAT 0.5 °C low (2.2 °C). The earlier 4.1623 °C was out of
  their reach. OS#2 and a fan at low speed come closest; in OS#1 the heating coil's
  rise is margin. Where the fan rise falls below 1 °C, retune with the smallest one.
- **G36's `≥` becomes a strict `>`.** CDL `Reals` offers only strict
  comparisons, so a drop of exactly 2.1623 °C reads healthy where G36 reports
  the fault. Measure zero on a real temperature signal, and it errs toward
  silence. A host binding coarsely quantized temperatures should retune the
  threshold down rather than rely on the signal overshooting.
- **The threshold is a rounded constant, not a root-sum-square computed in the
  graph.** sqrt(3² + 1²) − 1 = 2.16227766…, shipped as 2.1623 — high by
  2.2 × 10⁻⁵ °C, four orders of magnitude below the resolution of the sensors
  feeding it, and one number to retune instead of three.
- **Instantaneous samples instead of 5-minute rolling averages.** G36 computes
  every §5.16.14 signal as a 5-minute rolling average with 1-minute sampling;
  this library consumes instantaneous points and lets the 30-minute AlarmDelay
  stand in. Not equivalent — persistence resets on every compliant tick, so an
  oscillating drop (a short-cycling DX stage) can hide indefinitely, while the
  steady leak of a failed valve seat reads the same either way. (Honesty note
  from AHU-0002.)
- **Operating states, ModeDelay, and the not-operating suspension are host-side
  preconditions.** G36 scopes FC#14 to OS#1–#2 and suspends evaluation after a
  mode change in a served zone group and whenever the AHU is off; none of it is
  in the graph, per the library's stance. G36 attaches no "omit if no MAT
  sensor" qualifier to FC#14 — it contemplates dedicated coil sensors — but this
  library's binding needs MAT, so the qualifier applies to the shipped rule and
  lives in `preconditions`.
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
  sensor can give the alarm with the cooling valve shut (diagnoses 1 and 2). The
  runtime formula, climate sensitivity and emissions block are the library's,
  reasoned from the operating states the fault is evaluated in.
- `persist.delayOnInit = true` (Modelica/CDL default is `false`), the library's
  standing choice: a violation already present at load waits out the full 30
  minutes instead of alarming on the first tick after a controller restart.

## Notes

In OS#1 this rule overlaps AHU-0005, which tests the same two sensors in the same
direction for the same 30 minutes against 3.0 °C. Both subtract the fan's rise; they
differ in how the sensor bands compose — linearly for AHU-0005 (3 + 1 − 1), in
quadrature here — so this rule is the sharper one by 0.84 °C. At the shipped values a
drop above 3.0 °C trips both and one between 2.1623 and 3.0 °C trips this rule alone.
This rule adds those smaller drops, and OS#2 as a whole, where AHU-0005 does not
apply. There the cold side of AHU-0008 reports the same drops, because it takes the
fan's 1 °C off first and compares with 3.1623 °C: one event, not two.

Check the threshold first. For a single-zone unit the guideline takes 0.5 °C of fan
heat, which makes it 2.6623 °C, and a fan at low speed adds less than its design rise.
Then the sensors, since a MAT reading high or a SAT reading low produces this trace
with nothing wrong in the mechanical room; an active AHU-0028 should already be
suppressing the rule. Stratified mixed air does the same without a bad sensor: in
OS#1 at minimum outdoor air a MAT 5 °C above the true mixture, with 1 °C of heating
and 1 °C of fan rise, reads a drop of 3.0 °C.

**Measured once.** On a test unit with a variable fan ([dataset](https://doi.org/10.25984/1824861)),
the rule alarmed on all 4 days that the dataset calls unfaulted, outside occupied hours. The fan
was at 10 % speed in every minute that the rule judged on those days, so the data cannot show
whether the low speed is the cause. Look at the sensor trends before anyone is sent for such an
alarm. The dataset's 50 % cooling valve leak on this unit was also judged only at 10 % fan speed,
and the rule alarmed in all 499 minutes. So an alarm at the lowest speed is a reason to check, not
a reason to dismiss it. A higher limit does not solve this. Even at 3.1623 °C, which assumes no fan
heat at all, 2 of the 4 days still alarm (35 minutes), while the leak falls from 499 to 44 minutes
in alarm.

To tell a sensor error from a leak, shut the cooling coil off at its isolation valve
(or lock out the DX circuit) and let it warm up. If the drop goes away, the coil was
cooling: the stuck-actuator playbook separates a failed actuator from an eroded seat.
If it stays, the coil is not the cause; look at the two sensors, at where MAT sits in
the mixing box and at heat lost from the duct before SAT. With both coils isolated and
the fan running, a good pair reads SAT about one fan rise above MAT.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
coil-off states; dedicated-sensor rebinding; suppressor states.

**Evidence.** OS#1/OS#2 (cooling commanded off) from the actuator signature;
AHU-off/coast-down are host states. Bound pair is mat/sat with the
supply fan between them, or dedicated coil sensors; the binding records which, and
where the fan is outside the pair, the card's retune (fan-heat term removed).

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

**Verdict.** In OS#3/OS#4, AHU off, or inside ModeDelay → NO_EVAL.

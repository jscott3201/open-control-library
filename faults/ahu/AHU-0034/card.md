---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0034
name: Economizing past changeover
equipment: ahu
status: verified
phase: 2
method: rule
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "Bushby, Castro, Schein, House (2001), NIST/CEC PIER Project 2.3 report — §4.2 Rule 9 (Table 1, p. 9): `Toa > Tco + εt` in Mode 3; Mode 1-5 actuator signatures §4.1-4.2 (pp. 6-7); threshold defaults §4.2.3 (p. 11)"
  - "House, Vaezi-Nejad, Whitcomb (2001), ASHRAE Transactions 107(1), 'An Expert Rule Set for Fault Detection in Air-Handling Units' — the paper the PIER report names as APAR's derivation"
  - "PNNL-27338 §3.4 (Katipamula et al. 2018) — the same test seventeen years later: a damper-position-only 'economizing when it should not' check, gated on the differential dry-bulb comparison rather than a fixed changeover temperature"
  - "Both reports were read through internal paraphrased digests; neither is redistributed with this library"
  - "Sibling precedent: AHU-0017 (mirrored graph, every parameter shape); AHU-0030 (the heating-side excess-OA relative); AHU-0006 (delta_min and yTempDeltaOk)"
  - "Library extension: the HVAC FDD Reference v1.0 ch.9's AHU entries correspond to AHU-0001–0031 in the current index — see faults/ahu/README.md"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [AHU-0017, AHU-0030]
playbooks: [economizer-failure]
operating_states: "OS#3 (mechanical cooling with 100% outdoor air) — host-gated. The actuator half of that signature, a modulating cooling coil with the OA damper open, is also tested in-rule by clgOn and dmprHigh; the mode determination itself is the host's."
preconditions: "Supply fan running, and the unit must have a return-air path — a 100%-outdoor-air or makeup-air unit has no changeover to miss and reads as a permanent fault. Bind the rule only to a unit that changes over on dry-bulb temperature. On a unit that changes over on enthalpy, the damper can be open on purpose in dry outdoor air that is warmer than return air: at 31 °C against 23 °C return air a healthy one alarms after 30 minutes. If this is not known, the verdict is NO_EVAL. The temperature-difference gate is signalled in-rule by yTempDeltaOk; when it is false the verdict is NO_EVAL, not healthy. Hosts also gate on the quality of the OAT sensor this rule reads. Outdoor air must read above return air, so a sensor that reads high creates this alarm with the economizer working correctly (diagnosis 5), and one that reads low hides the fault or makes yTempDeltaOk false. When any gate is unmet the verdict is NO_EVAL, not healthy."
points:
  - Outside_Air_Temperature_Sensor
  - Return_Air_Temperature_Sensor
  - Valve_Position_Command__Cooling_Valve
  - Damper_Position_Command__Outside_Damper
outputs:
  - name: yFault
    description: True while the outdoor-to-return temperature difference has been large enough to evaluate, outdoor conditions have been past changeover, mechanical cooling has run, and the OA damper command has stayed above econ_damper_high_threshold, all continuously for at least alarm_delay
  - name: yTempDeltaOk
    description: Evaluability signal — true when |oat − rat| exceeds delta_min; false means NO_EVAL and the host must ignore yFault
params:
  temp_deadband:
    default: 1.0
    unit: "°C"
    description: Margin by which outdoor air must be warmer than return air before economizing counts as unjustified. It gives the comparison its direction. Its size has no effect below delta_min, because the rule judges only above that. APAR's own value for this threshold is εt = 1.7 °C (§4.2.3, p. 11) — see Deviations
    cxf: ddbPast.t
  delta_min:
    default: 6.0
    unit: "°C"
    description: The rule judges only while |oat − rat| is above this; at or below it the error of the two sensors can decide which air reads warmer. Default 6.0 °C is AHU-0006's value (G36's dTMIN); APAR's own ∆Tmin is 5.6 °C / 10 °F (§4.2.3, p. 11)
    cxf: deltaOk.t
  cooling_enabled_threshold:
    default: 10.0
    unit: "%"
    description: Cooling valve command above which mechanical cooling counts as active
    cxf: clgOn.t
  econ_damper_high_threshold:
    default: 75.0
    unit: "%"
    description: OA damper command above which the unit counts as still economizing rather than holding a minimum position
    cxf: dmprHigh.t
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (30 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: AHU mechanical cooling energy, from outdoor air imported above the ventilation minimum
  savings_range: "No member-specific savings range claimed; PNNL-27338 §3’s 5–20% of cooling energy covers economizer faults as a family (see Energy Impact)"
  climate_sensitivity: cooling-dominant
  runtime_estimation: "excess_clg_kw = (oa_dmpr_cmd/100 − design_min_oa_fraction) × supply_airflow × ρ·cp × (oat − rat) — the sensible load the unit imports above its ventilation minimum. design_min_oa_fraction and supply_airflow are host values, not points of this rule. Signed sensible proxy only: command is not measured outdoor-air fraction; the formula does not measure latent load or cooling power"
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
    notes: "-4 degC controller offset (economizes past true changeover): detected 3/3 loops, one within ~5 min; correctly silent at +4. Complement of the input-bias campaign. This run measured the rule's earlier graph, which judged at any difference above 1 °C; the present graph has not been swept"
  - kind: simulation_tpr
    harness: simharness/v1
    date: 2026-08-18
    fleet: "TPR: +/-3 degC OAT bias injected into replay inputs (faulted-sensor-as-seen-by-FDD), B2B OfficeMedium-4004 July week, 3 VAV loops; failures = missed detections; baseline-confounded rules excluded from attribution"
    scenarios: 3
    failures: 0
    notes: "+3 degC direction: detected 3/3 loops ~2.3 h into the first gated window; correctly silent at -3 (direction mirror of AHU-0017). This run measured the rule's earlier graph, which judged at any difference above 1 °C; the present graph has not been swept"
  - kind: simulation_fpr
    harness: simharness/v1
    date: 2026-08-18
    fleet: "B2B OfficeMedium x8 ASHRAE climate zones (1-8), one July + one January week, 3 VAV loops each, host-gated (fan + OS)"
    scenarios: 26
    failures: 0
    notes: "This run measured the rule's earlier graph, which judged at any difference above 1 °C; the present graph has not been swept. Its delta_min gate can only remove alarms"
verified:
  content_id: "oce:canon1:580e013640015570b75e590592c6665a6efd91974e4938f6906ca0ea2680b4e8"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:1c16611c9b09beef867f1c818890d570"
  mutants: { caught: 11, total: 11 }
---

## Description

The cooling valve and outdoor-air damper are still commanded open after the
temperature comparison calls for changeover. At 30 °C outdoors and 22 °C
return, any extra outdoor air actually admitted replaces return air 8 K
cooler. The commands identify what to investigate; they do not establish
damper position, outdoor-air fraction or which part of the sequence failed. This is
AHU-0017 run backwards: same four points, same conditions, same graph with the
temperature and damper comparisons both reversed, and because one rule needs
outdoor air warmer than return and the other cooler, they cannot assert on one
unit at the same time. It is the quieter of the two failures — until the coil
runs out of capacity the unit holds setpoint and looks healthy. Library
extension: chapter 9 does not specify it, and the logic comes from APAR Rule 9
with the graph shape and parameter set taken from AHU-0017.

## Detection Logic

```
yTempDeltaOk    = |oat - rat| > delta_min              (false ⇒ host reports NO_EVAL)
past_changeover = (oat - rat) > temp_deadband

yFault = past_changeover
     AND clg_vlv_cmd > cooling_enabled_threshold
     AND oa_dmpr_cmd > econ_damper_high_threshold
     AND yTempDeltaOk
     sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0034 block graph](diagram.svg)

`ddbPast` tests which air is warmer (`oat - rat` above `temp_deadband`).
PNNL-27338 §3.4 gates on that differential dry-bulb comparison. APAR Rule 9 is
written against a fixed changeover temperature Tco — a source form this library
does not support (see Deviations). `oat` is the first operand of the subtraction
here and the second in AHU-0017, which makes this rule its reverse. `deltaOk`
tests whether the two sensors are far enough apart to say which air is warmer. It
is both the output `yTempDeltaOk` and the last condition before the timer, so
`yFault` is false whenever the host is told to disregard it, and time at a
difference too small to judge never counts toward the alarm. While `temp_deadband`
is at or below `delta_min`, only its direction matters. `clgOn` and `dmprHigh` carry
the APAR Mode-3 actuator signature in-graph, so the finding is self-evident from
the rule rather than dependent on how a host classified the mode; the cooling-command gate excludes high damper commands outside this mode
signature. It does not establish coil output or the reason for the damper command. All four comparisons are strict: a damper commanded to exactly 75% or
a cooling valve at exactly 10% does not trip the rule, and a difference of exactly
6.0 °C is not judged. `persist` requires 30 continuous minutes, long enough to ride out the
damper stroke and the marginal minutes either side of the changeover point;
`delayOnInit = true` requires the full delay for a condition already true at initialization.

## Possible Diagnoses

APAR establishes no fault set for its rules (§4.2.2), so this list is authored
from the mechanisms that raise an outdoor-air damper *command* past changeover,
or make the rule read it as past changeover:

1. Changeover setpoint too high, or a fixed high limit left at a factory default
   that does not fit the climate
2. Economizer enable logic with no disable path — the sequence opens on a
   favorable comparison and never re-tests it
3. The controller's OAT sensor reading low (sun-shielded, soffit-mounted, or
   drifted), so outdoor air still looks worth importing. The alarm shows it only
   when this rule reads another sensor: on a shared one the low reading also hides
   the fault
4. A changeover device — a dry-bulb switch — failed in its "economize" state, a single
   point of failure with no other symptom
5. The OAT sensor this rule reads is reading high — over a warm roof, in the sun,
   or drifted. A false alarm: outdoor air is not past changeover, and the open
   damper is correct
6. An override left in place after service (AHU-0027 finds the flag itself)

A freeze-protection or mixed-air low-limit loop is not on this list: it closes the
outdoor-air damper, so it hides this fault for as long as it acts.

A damper commanded to minimum but mechanically stuck open never raises
`oa_dmpr_cmd` and is invisible here — that is AHU-0020 and AHU-0021 territory, and
AHU-0030 while the unit heats, recorded as a blind spot under Deviations.

## Energy Impact
EXCESS_CONSUMPTION, PROXY_ESTIMATION. The sensible-load term for outdoor air
imported above the ventilation minimum is a proxy: the rule reads damper *command*,
not outdoor-air fraction or airflow:

```
excess_clg_kw = (oa_dmpr_cmd/100 − design_min_oa_fraction) × supply_airflow × ρ·cp × (oat − rat)
```

Host inputs with units: design minimum OA fraction, volumetric supply airflow
(m³/s; measured preferred), density and specific heat. Preserve the sign — a
non-positive term claims no cooling waste — and note the result is sensible
thermal kW, excluding latent load; electric kW additionally needs equipment
efficiency. PNNL-27338 §3's 5–20% of cooling energy covers economizer faults
as a class, including AHU-0017's direction, so no member-specific percentage
is claimed. Cooling-dominant and sharply seasonal.

## Emissions Impact
Scope 2, PROXY_EMISSIONS; no annual figure is claimed (the former 1,000–6,000 kg
CO₂e/yr range was scaled from AHU-0017 and is not an observed result). For purchased
cooling electricity, a host estimate needs the change in kWh for the flagged hours
multiplied by the marginal operating emissions rate (MOER) for those hours.

## Deviations

- **Energy/emissions classification (catalog correction, GitHub #165).** Damper command stood in for outdoor-air fraction and a family band plus a scaled annual range were carried as member results (was DIRECT_MEASUREMENT/DIRECT_EMISSIONS); classified PROXY_ESTIMATION/PROXY_EMISSIONS, sensible-only and signed, with no member-specific percentage or annual figure claimed. The confidence, HIGH before, is MEDIUM because an outdoor sensor that reads high gives the alarm with the damper right to be open (diagnosis 5).

- This rule is a library extension, not a transcription: the reference's AHU entries correspond to AHU-0001–0031 in the current index. The name, severity 3, phase 2 and `method: rule`
  are assigned here — severity 3 to match AHU-0017 and AHU-0030, phase 2
  because the rule presupposes a site that has already configured a
  differential changeover threshold for AHU-0017. The graph, parameters, diagnosis list and
  energy claim are authored from APAR Rule 9, PNNL-27338 §3.4 and FC-051.
- APAR Rule 9 is a Mode 3 rule, so `clgOn` tests cooling *active*, not closed:
  Mode 3 is mechanical cooling with 100% outdoor air, a modulating cooling coil
  with the damper fully open. The intuitive reading — "economizing" as Mode 2,
  both coils closed — is the wrong mode here and would invert the conjunct.
- Only differential dry-bulb is supported, even though Rule 9 is literally
  a fixed-changeover test (`Toa > Tco + εt`). AHU-0017 ships DDB, a mirrored
  pair configured two ways is worse than either, and PNNL-27338 §3.4 gates on
  the differential comparison. The fixed Tco form is a source limitation, not
  encoded. The rule judges a unit that changes over at a fixed outdoor
  temperature too, but from `delta_min` above return air and not from the
  unit's limit: an open damper between the two is not found.
- `temp_deadband` ships at 1.0 °C, AHU-0017's value, not APAR's flat εt = 1.7 °C.
  Both lie below `delta_min`, so either gives the same verdicts, and `delta_min` is
  what clears the combined error of the two sensors. The deadband is kept for the
  direction, and a site may set it above `delta_min` for a larger margin in this
  direction alone. At the defaults no scenario can reach 1.0 °C, so no vector tests
  its strictness.
- `econ_damper_high_threshold = 75%` sits between the two sources. APAR's
  "fully open" is above 98%, which would miss every damper hanging at 80%;
  PNNL-27338 §3.4's 30% would make this a damper-position restatement of
  AHU-0021. 75% is above any plausible minimum-position setting and mirrors
  AHU-0017's 25% line. Retuning to 30% buys PNNL's sensitivity and FC-055's
  overlap with it.
- The rule reads the damper command, not its position — what AHU-0017 reads
  and what APAR's `ud` is — so a damper commanded to minimum and mechanically
  stuck open produces the whole physical fault and none of this signature. Run
  AHU-0020 on the OA damper alongside this rule; the pairing is the coverage.
- **Evaluability is an output, and a library addition**
  ([#323](https://github.com/jscott3201/open-control-library/issues/323)). APAR
  gates Rules 2 and 18 on ∆Tmin and not Rule 9, which compares outdoor air with a
  fixed temperature. This graph compares two sensors, and without the gate it
  alarmed at a difference of 1.5 °C, which their combined error can make alone. A
  false `yFault` under a false `yTempDeltaOk` means "unknown", not "healthy".
- `delta_min` ships at 6.0 °C, the value of AHU-0006 and AHU-0017, not APAR's
  5.6 °C. The cost is coverage: with return air at 22 °C, a damper left open in 23
  to 28 °C weather is not judged here. AHU-0037 judges the damper command where the two
  are more than 2 °C apart. A site may lower `delta_min` here and in AHU-0017 once it has
  compared the two sensors, but not below their combined error.
- All four comparisons are strict (`>`); neither source specifies boundary
  behaviour, and the engine's `Reals` comparisons are strict in any case. Readings
  in tenths of a degree can land just above the limit: 33.2 − 27.2 is
  6.0000000000000036 in binary and is judged.
- `alarm_delay = 1800 s` is adopted from AHU-0017; neither source specifies a
  persistence. APAR evaluates per sample, PNNL-27338 averages a 15–60 minute
  window — a different mechanism with a similar effect — and 30 minutes keeps
  the pair's alarms comparable in latency.
- `persist.delayOnInit = true` (Modelica/CDL default is `false`), the library's
  standing choice: a unit already past changeover with its damper open when the
  controller restarts waits out the full 30 minutes instead of alarming on the
  first tick.
- CLU-03 is deliberately not claimed. Its contract is that fixing the trigger
  (AHU-0017) clears the members within 24-48 h, and that does not hold here —
  a damper stuck open is not cleared by repairing one stuck closed, and the two
  cannot be true of one unit at once. This card shares CLU-03's playbook and
  none of its clearing semantics.
- `suppresses` and `suppressed_by` are empty. AHU-0021 is the nearest
  candidate, since a damper open past changeover also inflates the outdoor-air
  fraction it measures, but both findings are true and separately actionable,
  and any edge would be an index-level decision declared on both cards.
- Neither source publishes test cases — APAR gives a rule table and threshold
  list, PNNL-27338 an algorithm — so every scenario in `vectors.json` is
  authored.
- Operating states and preconditions are declared in frontmatter for host
  enforcement rather than encoded in the block graph, per the library's design
  stance. APAR derives its five modes from coil-valve and damper signals alone
  with no mode sensor, which is the same host-side derivation this library's
  `operating_states` convention already assumes.

## Notes

Read this card and AHU-0017 as one policy. They bind the same four points and
share four parameter names and defaults (`temp_deadband`, `delta_min`,
`cooling_enabled_threshold`, `alarm_delay`). The fifth is the damper limit:
`econ_damper_high_threshold` is 75% here; the opposite-direction
`econ_damper_threshold` is 25% on the sibling. Retuning one without
the other is the mistake to guard against: lower `delta_min` here alone and
the band that neither rule judges goes lopsided.

Only differential dry-bulb is supported: the graph carries the single
`ddbPast` comparator, and verification covers that comparison. APAR Rule 9's
fixed-changeover form (`Toa > Tco + εt`) is a source limitation, not encoded
here. On a unit that changes over at a fixed outdoor temperature, an open
damper between that limit and `delta_min` (6 °C) above return air is not
found. An alarm there means that the limit lies more than 6 °C above the
return air of that moment, or that the damper does not follow the limit. Both
bring in air that is warmer than the return air while the unit cools.

Do not deploy on a unit without a return-air path: a 100%-outdoor-air or
makeup-air unit has its damper open by design and every conjunct will hold every
hot afternoon. When the alarm is real, command the OA damper to minimum and
watch MAT fall toward return temperature. If it moves, the sequence never
commanded minimum and the fix is at a desk; if it does not, AHU-0020 on the OA
damper is the rule that will say so. Check the OAT sensor before either — a low OAT used by the controller can keep its damper command high past true changeover. A low OAT supplied only to this diagnostic reduces `oat − rat` and can hide the fault.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
control-vs-diagnostic oat bias; command vs measured damper position; return-path
applicability.

**Evidence.** Diagnostic oat/rat identity, location and uncertainty recorded
per GitHub #123 (control-vs-diagnostic distinction; a biased-high diagnostic oat
manufactures this signature, a biased-low one hides the fault).
clg_vlv_cmd/oa_dmpr_cmd are commands: a stuck damper needs position/flow
evidence (AHU-0020).

**State.** OS#3 is host-gated (the mode determination is the host's, though
clgOn/dmprHigh are also in-graph); gate loss withholds and restarts persistence.
The difference needs no host gate: the graph restarts its own timer, so keep
feeding samples while yTempDeltaOk is false. Once it is true again, a false
yFault shows a healthy unit only after a full alarm_delay. Invalid samples are
not fed and break continuity (timers restart on recovery); rebinding starts a new
instance.

**Verdict.** yTempDeltaOk false, no return-air path (100%-OA/makeup unit), or
unquality-gated oat → NO_EVAL, not a permanent fault/healthy.

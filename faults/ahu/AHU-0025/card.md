---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0025
name: Heating or cooling coil lockout not active by OAT
equipment: ahu
status: verified
phase: 2
method: rule
severity: 3
category: CRITICAL_WASTE
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §9, AHU-0025"
  - "PNNL RetuningOpps A02"
  - "PNNL-25985"
g36: null
clusters: [CLU-01]
suppresses: []
suppressed_by: []
related: [AHU-0016]
playbooks: [simultaneous-hc]
operating_states: "all (fan running)"
preconditions: "Supply fan proven running — a coil lockout only matters while the unit moves air. The OAT reading must be trustworthy: a biased outdoor sensor produces this exact signature with no lockout defect present (diagnosis 4), so hosts should gate on OAT data quality. The states that AHU-0016 leaves out are left out here too, decided for each state in the same order, but each blocks only the half that it can affect. Freeze protection blocks the cooling half only. Where it cannot be read, the limit, the hold time, the rule for gaps in the outdoor readings and the rule for a protection that stays on until somebody resets it are those of AHU-0016. Reheat to dry the air blocks both halves while it is active. Reheat to dry the air that cannot be read blocks both halves throughout. Valve exercise blocks both halves while it is active, and throughout where it has neither a status nor a schedule. A commissioning test blocks both halves where the people who run it log it; a missing log does not block the rule. The host must not infer any of these states from the valve commands. The cooling half also needs an airside economizer in service. While the unit has no airside economizer, while the site has switched it off, or while this is not known, the verdict is NO_EVAL whenever OAT is below cooling_lockout_temp. A unit that takes in outdoor air only is the exception and stays judged there. The heating half does not need an economizer and stays judged. A unit that by design heats its supply air to a neutral temperature needs heating_lockout_temp raised to that temperature first. When any gate is unmet the verdict is NO_EVAL, not healthy."
points:
  - Valve_Position_Command__Heating_Valve
  - Valve_Position_Command__Cooling_Valve
  - Outside_Air_Temperature_Sensor
outputs:
  - name: yFault
    description: True while a coil has been open past valve_open_threshold on the wrong side of its OAT lockout for at least alarm_delay
params:
  valve_open_threshold:
    default: 5.0
    unit: "%"
    description: Valve command above which a coil counts as active; binds both branches
    cxf: [htgOpen.t, clgOpen.t]
  heating_lockout_temp:
    default: 18.0
    unit: "°C"
    description: OAT above which the heating coil should be locked out
    cxf: oatWarm.t
  cooling_lockout_temp:
    default: 10.0
    unit: "°C"
    description: OAT below which the cooling coil should be locked out
    cxf: oatCold.t
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (30 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: AHU heating or cooling energy (out-of-season operation)
  savings_range: "No generic savings range claimed; site estimate only from host-supplied coil capacities validated against delivered load (see runtime_estimation)"
  climate_sensitivity: both
  runtime_estimation: "Command-scaled proxies only: heating branch waste_kw ≈ htg_vlv_cmd/100 × ahu_htg_capacity_kw; cooling branch waste_kw ≈ clg_vlv_cmd/100 × ahu_clg_capacity_kw. Each assumes delivered coil load scales linearly with valve command and that no legitimate load (reheat, DHW, process, heat recovery) is being served — both host validations, not measurements by this rule. Capacities are host-supplied design values (kW thermal); confirm valve position/feedback and delivered capacity before attributing waste. Preferred: metered fuel/thermal or electric energy during flagged hours."
emissions:
  scope: "1+2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:e84897a38d45a0fb8177c4adf22d887a01998265e9d680a503acd183f8cd5233"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:8718b475fa75a16b30500ca781ec7411"
  mutants: { caught: 6, total: 6 }
---

## Description

The heating valve is commanded open in warm outdoor air, or the cooling valve is
commanded open in cold outdoor air. Either way the lockout that should have disabled
that coil may be missing or overridden. The graph reads commands: a mechanically
stuck valve commanded shut does not by itself satisfy either branch. Out-of-season
coil operation is waste where the load it serves is nonexistent or better met by
outdoor air. That is why the cooling half needs an economizer, and why the states in
the preconditions are left out. It usually runs for months before anyone notices, because
nothing about it is uncomfortable. a member
fault of CLU-01 (Simultaneous Heating & Cooling), whose trigger is AHU-0016.

## Detection Logic

```
yFault = (htg_vlv_cmd > valve_open_threshold AND oat > heating_lockout_temp)
      OR (clg_vlv_cmd > valve_open_threshold AND oat < cooling_lockout_temp)
      sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0025 block graph](diagram.svg)

The two branches are independent tests that share one persistence timer: `oat` fans
out to `oatWarm` and `oatCold`, each valve gets its own open test at the same
threshold, and `anyMiss` raises either finding. All four comparisons are strict, so
a valve parked at exactly 5% or an OAT sitting exactly on 18 °C or 10 °C does not
trip the rule. Between the two lockout temperatures — the 10–18 °C band where
economizer operation belongs — neither branch can fire regardless of valve position;
judging coil operation inside that band is AHU-0016's job, not this rule's.
`persist` requires 30 minutes of continuous violation, which rides out mode changes,
morning warmup tails, and short manual valve strokes.

## Possible Diagnoses

1. Lockout sequence never programmed in the BAS
2. Lockout overridden or disabled (often during a comfort complaint, then left)
3. Check feedback or flow before diagnosing a stuck valve; this rule sees an open
   command, not whether the valve obeyed it
4. Incorrect OAT sensor reading (sun-exposed or wall-heated sensor reads warm;
   a sensor in an exhaust path reads warm year-round)
5. An economizer that is in service but stays shut in cold weather, so the cooling
   coil carries a load that outdoor air should. Check AHU-0017, and AHU-0020 on the
   outdoor air damper, before the lockout

## Energy Impact
CRITICAL_WASTE, MEDIUM confidence, PROXY_ESTIMATION. The graph reads valve
*commands* against outdoor-air lockouts; it measures no flow, delivered load,
or energy. Command-scaled proxies, each valid only after the host confirms
valve position/delivered capacity and excludes legitimate loads (reheat, DHW,
process, heat recovery):

```
heating branch: waste_kw ≈ htg_vlv_cmd/100 × ahu_htg_capacity_kw
cooling branch: waste_kw ≈ clg_vlv_cmd/100 × ahu_clg_capacity_kw
```

Capacities are host-supplied design thermal kW. No generic percentage is
claimed for this finding; PNNL-25985 EEM-38's range prices simultaneous
heating-and-cooling correction, a different (two-coil) fault this rule does
not by itself establish.

## Emissions Impact
Scope 1 + 2, PROXY_EMISSIONS, MEDIUM confidence; no annual figure is claimed.
Branches land in different inventories: out-of-season heating is usually
Scope 1 gas (static combustion factor), out-of-season cooling is Scope 2
electricity (MOER). Convert only the host-validated fuel/kWh change above.

## Deviations

- **Energy/emissions classification (catalog correction, GitHub #165).** The estimate scales actuator commands by design capacity (was DIRECT_MEASUREMENT/DIRECT_EMISSIONS); classified PROXY_ESTIMATION/PROXY_EMISSIONS, MEDIUM confidence retained, with the generic percentage, the “15% of buildings” prevalence sentence and all annual kg figures removed.

- Severity 3 (warning), per the reference's chapter 9 card — its only severity
  statement for this fault, since the §5.8.1 index carries no severity column.
  This chapter's README previously mistranscribed it as 2, corrected alongside
  this card.
- The reference tags this fault for both AHU and RTU. This card is the
  AHU-family instance; an RTU-family sibling would restate it against staged
  compressor and gas-valve commands rather than modulating valve positions.
- Both valve commands use `>`; warm outdoor air uses `>` and cold air uses `<`; the
  reference does not specify boundary behavior, so an OAT parked exactly on a
  lockout setpoint stays out of the alarm.
- `valve_open_threshold` is one card parameter bound to two CXF paths
  (`htgOpen.t`, `clgOpen.t`), matching the reference's single threshold. Hosts
  must set both together; a site needing per-coil thresholds should retune the
  paths individually and note the divergence.
- Preconditions are declared in frontmatter for host enforcement rather than
  encoded in the block graph, as in AHU-0016. The reference asks for a running fan
  and a trustworthy OAT. The excluded states and the economizer are library
  additions ([#365](https://github.com/jscott3201/open-control-library/issues/365)):
  without them a unit that works as designed alarms after 30 minutes.
- Freeze protection blocks the cooling half only: it can open the cooling valve in cold
  weather, and the heating half judges warm weather. A heating valve that a protection
  still holds open at 25 °C outdoors therefore alarms, as it should.
- The cooling half needs an economizer, because without one the cooling coil is the only
  way to cool a core zone in cold weather. A unit that takes in outdoor air only stays
  judged there, because the air it moves is already cold.
- A unit that heats its supply air to a neutral temperature by design does not fit the
  default `heating_lockout_temp` of 18 °C: a healthy one that heats at 19 °C outdoors
  alarms after 30 minutes.
- `persist.delayOnInit = true` (Modelica/CDL default is `false`), the library's
  standing choice: a violation already present at load still waits out the full
  30 minutes instead of alarming on the first tick after a controller restart.

## Notes

Both branches feed one `persist` timer, so a violation that switches branches
without a gap keeps the timer running — which requires an OAT change greater than 8
°C between samples at the stamped limits. If both branches fire on the same day,
suspect the sensor before the sequence.

Fix order within CLU-01: clear the trigger (AHU-0016) first, since a valve held open
by a fighting control loop also reads as a missing lockout. When the lockout is
genuinely absent, add one with hysteresis — typically disable heating above 16 °C
and re-enable below 14 °C (playbook `simultaneous-hc`, Step 2 "Remote fix (BAS
changes, no site visit)", item 5 "Check whether the heating coil has an OAT lockout").

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
biased oat vs true lockout failure; command vs independent valve evidence.

**Evidence.** Commands only: this verdict states a coil was commanded against
the outdoor lockout, not that a valve is stuck/leaking — that needs position
feedback (AHU-0020), coil ΔT (AHU-0014/0015), or flow proof recorded alongside.
oat identity/quality is a binding record (a biased sensor manufactures the
signature).

**What the site needs.** Settle these at commissioning. They decide which half of this
rule can give a verdict on the unit at all.

- Both halves: proof that the supply fan runs and a good outdoor air temperature.
- Both halves: reheat to dry the air is not on the unit, or a point reports it. Valve
  exercise is not on the unit, or a point reports it, or its schedule is known. Otherwise
  the whole rule stays silent on this unit for good.
- Cooling half: freeze protection is not on the unit, or a point reports it, or the site
  enters the limit and the hold time of AHU-0016. One that stays on until somebody resets
  it while the fan runs needs the point. The rule for missing outdoor readings is that of
  AHU-0016. OAT is also an input of this graph, so here each lost reading restarts the 30
  minutes as well.
- Cooling half: whether the unit has an airside economizer, or takes in outdoor air only.
  An economizer is in service unless the site has switched it off, for repair or by
  design. A cooling coil served by a waterside economizer does not count as one.
- Heating half: the supply temperature that a unit for neutral air is designed for.
- A log of commissioning tests. Without one the rule is still judged, and a test of 30
  minutes on the wrong side of a lockout alarms.

**State.** Eligibility loss (gate or invalid/stale samples)
withholds the verdict and discards persistence; the full delay re-runs on
resumption. Rebinding starts a new instance; state is never carried across. A state that
never ends hides this fault, such as a drying mode held on by a failed humidity sensor,
and in the cooling half a freeze protection that stays on with the fan running. An
economizer that was switched off and never put back is not found by this rule: the
cooling half stays silent.

**Verdict.** Fan unproven or oat quality unknown → NO_EVAL. Reheat, valve exercise or
a logged test active, or one of the first two not known → NO_EVAL. Below
`cooling_lockout_temp` only: freeze protection active or possible, or no airside
economizer in service and not a unit with outdoor air only → NO_EVAL. The two halves
never overlap in OAT, so the heating half loses nothing by these. Show with NO_EVAL
which state or fact is the reason, for example "freeze protection status not readable"
or "no airside economizer in service".
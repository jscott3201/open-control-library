---
schema: ocl/card/v1
kind: fault
derived_from: null
id: RTU-0004
name: Economizer not modulating properly
equipment: rtu
status: verified
phase: 2
method: rule
severity: 3
category: CRITICAL_WASTE
confidence: HIGH
estimation_method: DIRECT_MEASUREMENT
source:
  - "HVAC FDD Reference v1.0 §11, RTU-0004"
  - "PNNL-23790 AFDD1/AFDD3"
  - "California Title 24 economizer FDD"
  - "PNNL EEM-06, EEM-23"
  - "Cowan 2004 (54% of RTUs)"
g36: null
clusters: [CLU-03]
suppresses: []
suppressed_by: []
related: [AHU-0017, RTU-0003, RTU-0005, RTU-0010, RTU-0011]
playbooks: [economizer-failure]
operating_states: "cooling call active"
preconditions: "Until the site has entered its own economizer limit, the host reports NO_EVAL for this rule, not healthy. The defaults of econ_lockout_temp and econ_relock_temp are placeholders and never count as entered: a site whose own limit is 21 °C still has to enter it. The limit to enter is the fixed dry-bulb high limit that the unit's own controller uses: that value as econ_lockout_temp and that value plus 1 °C as econ_relock_temp, always both, and again when the controller's limit changes. A unit without a fixed dry-bulb limit, such as one with differential or enthalpy control, has no value to enter, and the rule stays NO_EVAL there. A unit whose controller also locks free cooling out on a second condition, on enthalpy or on the difference to return air, is NO_EVAL while that condition forbids free cooling and the outdoor air is not above econ_relock_temp. If the host cannot read that condition, the rule is NO_EVAL whenever the outdoor air is not above econ_relock_temp. Above econ_relock_temp the rule judges as usual, because the dry-bulb limit alone forbids free cooling there and an open damper is a fault. When this gate ends, the host starts the rule again from its initial state. comp_status gates both branches inside the graph, so the rule is already silent with no mechanical cooling running; a false yFault under a stopped compressor is no verdict, not a healthy economizer. Everything above that stays host-side: mode transitions, morning warm-up, and any period when the damper is under manual override or a commissioning test. The OAT sensor must be trustworthy, and no rule in this family checks it: RTU-0003 (PNNL's AFDD0 sensor-consistency check) reads supply and mixed air, not outdoor air. A wrong reading that the unit controller shares can hide real waste, and one that only this rule reads can raise a false alarm with the economizer working as designed (diagnosis 4). Damper position is taken from the command, not a feedback signal: a unit whose actuator ignores the command reports the command's story here and is caught by the playbook's step 3. When any gate is unmet the verdict is NO_EVAL, not healthy."
points:
  - Outside_Air_Temperature_Sensor
  - Damper_Position_Command__Outside_Damper
  - On_Off_Status__Compressor
outputs:
  - name: yFault
    description: True while either economizer fault condition — damper at minimum while free cooling is available, or damper open while the economizer should be locked out — has held continuously with the compressor running for at least alarm_delay
params:
  econ_lockout_temp:
    default: 21.0
    unit: "°C"
    description: "Outdoor temperature below which the economizer is expected to be modulating open; branch 1 arms below it. NO_PORTABLE_DEFAULT: 21 °C is an adoption-blocking placeholder from the library's reference, not a code value. Enter the fixed dry-bulb high limit that the unit's own controller uses, also when it is 21 °C"
    cxf: oatLow.t
  econ_relock_temp:
    default: 22.0
    unit: "°C"
    description: "Outdoor temperature above which the economizer is expected to be at minimum position; branch 2 arms above it. NO_PORTABLE_DEFAULT: 22 °C is a placeholder like econ_lockout_temp. Always enter econ_lockout_temp + 1 °C, the reference's lockout_deadband, together with it"
    cxf: oatHigh.t
  min_oa_margin:
    default: 25.0
    unit: "%"
    description: Damper command that separates "parked at ventilation minimum" from "modulating for free cooling"; binds both branches
    cxf: [dmprLow.t, dmprHigh.t]
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (30 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: RTU mechanical cooling energy
  savings_range: 5-20% of cooling energy; 54% of RTU economizers carry at least one fault (Cowan 2004)
  climate_sensitivity: cooling-dominant
  runtime_estimation: "waste_kw = comp_status x rtu_cooling_kw — under branch 1 the whole compressor draw is mechanical cooling the economizer would have displaced; under branch 2 it is the extra load the open damper created"
emissions:
  scope: "2"
  method: DIRECT_EMISSIONS
verified:
  content_id: "oce:canon1:2c6eed80ef2cf041ee2ecca14e13616f2a8df262aa840523d50056e8c52246b4"
  engine_version: "0.13.0"
  spec_id: "spec:fnv1a128:789e4c281751ce6d3dbe91cc8cf4654f"
  mutants: { caught: 4, total: 4 }
---

## Description

A packaged unit's economizer has two jobs and this rule watches both of them
fail. Branch 1 catches the damper parked at ventilation minimum on a mild day
with mechanical cooling running — free cooling standing right there, unused;
branch 2 catches 30 °C outdoor air pouring through a damper that should have
closed, with the compressor absorbing the difference. The two failures come from
different places: stuck-at-minimum is usually mechanical (a popped rod end, a
dead actuator, economizing switched off), stuck-open is more often a
spring-return actuator that lost its return or a high limit that never locks
out. Cowan's 2004 survey found 54% of RTU economizers carrying at least one
fault, and both failures are invisible from a monthly bill.

## Detection Logic

```
fault_1 = oat < econ_lockout_temp AND comp_status AND oa_dmpr_cmd < min_oa_margin
fault_2 = oat > econ_relock_temp  AND comp_status AND oa_dmpr_cmd > min_oa_margin

yFault  = (fault_1 OR fault_2), sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![RTU-0004 block graph](diagram.svg)

`comp_status` is in the graph rather than in the frontmatter because it is not a
gate on data quality — it is part of the fault definition. Neither branch
describes waste without a compressor running: a damper at minimum on a cool
morning with the unit coasting is a unit that does not need cooling, not a
broken economizer. Between `econ_lockout_temp` and `econ_relock_temp` the rule
is deliberately silent — neither temperature test is true in that band, so a
unit changing over at 21.4 °C produces no verdict while its mixed-air loop
settles. That silence is what the reference's `lockout_deadband` buys. All four
comparisons are strict, so a damper resting exactly on `min_oa_margin` trips
neither branch and outdoor air resting exactly on either setpoint arms neither.
`persist` requires 30 minutes of continuous violation, which rides out a damper
stroke, a changeover, and the minimum-position dwell an economizer holds while
its own loop settles; `delayOnInit = true` requires a fresh 30 minutes if the violation is present at initialization.

## Possible Diagnoses

1. OA damper stuck at minimum — disconnected linkage, failed actuator, bound
   blades (branch 1, and the most likely one by a wide margin)
2. OA damper stuck open — spring return failed, actuator jammed off its seat
   (branch 2)
3. Economizer controller disabled or misconfigured in the unit controller
4. A wrong outdoor air reading. If the unit controller uses the same sensor and
   the same high limit as this rule, a wrong reading moves both together and this
   rule stays silent about it: a sensor that reads high locks the economizer out
   and also keeps branch 1 from arming. A wrong reading raises a false alarm only
   where the two differ: a rule-side sensor that reads low raises branch 1, and
   one that reads high raises branch 2, with the economizer working as designed.
   If only the controller's sensor is wrong, the alarm is right and that sensor
   is its cause
5. The rule's limit is not the unit's own, for example because the unit's limit
   was changed after the site entered it. The economizer then works as designed:
   enter the new limit in both parameters. A limit in the unit that differs from
   the one the site's energy code gives is a separate finding. This rule does not
   see it, because it judges the damper against the unit's own limit

## Energy Impact

CRITICAL_WASTE, HIGH confidence, DIRECT_MEASUREMENT. The waste is compressor
work the economizer position made unnecessary, and compressor status is one of
this rule's own inputs: `waste_kw = comp_status × rtu_cooling_kw` — under branch
1 the mechanical cooling free cooling would have displaced, under branch 2 the
load the open damper added. The reference's 5–20% of cooling energy is
consistent with PNNL EEM-06 (OA damper and controls) and EEM-23 (RTU advanced
controls, 3–11% of unit electricity). HIGH confidence: the condition is read
directly from a temperature and two commands with no model in between. Strongly
cooling-dominant, and worth the most in shoulder seasons.

## Emissions Impact

Scope 2, DIRECT_EMISSIONS, HIGH confidence; typically 800–5,000 kg CO₂e/yr for a
single packaged unit. The wasted energy is compressor electricity, so the whole
impact lands in purchased power. Free-cooling hours cluster in mild daytime and
overnight weather, so use the marginal operating emissions rate (MOER), not an
average grid factor, or the estimate misses by the width of the grid's daily
swing.

## Deviations

- **The two limits are placeholders, because a wrong limit alarms on a healthy
  unit.** Replayed at 21 and 22 °C with the compressor running: a unit whose own
  limit is 18 °C, correctly at 10 % in 19.5 °C air, alarms at 1800 s, and so does
  one whose limit is 24 °C, correctly economizing at 80 % in 23 °C air. With the
  unit's own limit entered in both parameters, both units are silent.
- **`min_oa_margin`'s default is adopted, not transcribed.** The reference
  states both branches in terms of it but omits it from the tunables table. This
  card adopts 25.0%, chapter 9's value for a damper parked at minimum
  (AHU-0017's `econ_damper_threshold`), so the phrase means the same thing
  across both economizer rules; the reference's own vectors (10% versus 75–80%)
  are decidable at any margin between those. AHU-0030 precedent.
- **The reference's `lockout_deadband` is folded into a second absolute
  threshold.** Branch 2 is written `oat > econ_lockout_temp + lockout_deadband`,
  but the shipped graph uses an independent absolute threshold for branch 2: `econ_relock_temp` = 22.0 °C
  = 21.0 + 1.0. Combined-parameter precedent AHU-0005.
- **Changing only one of the two gives a wrong band.** Replayed with the lockout at
  24 and the relock still at 22 °C, 23 °C air alarms with the damper at 10 % and at
  80 %: between the two, every command except the margin violates one branch. With
  18 and 22 °C, a damper stuck open at 80 % in 21 °C air is missed.
- **The rule knows no second lockout condition, so the host gates branch 1.** A unit can
  combine a fixed dry-bulb limit with a condition on enthalpy or on the difference to
  return air. While only that second condition forbids free cooling, the unit rightly
  stays at minimum, and branch 1 alarms: replayed at 10 % in 19 °C air, at 1800 s.
  `alarm_delay` has then run out, so a rule that keeps its state still alarms after the
  lockout ends, until the damper has passed `min_oa_margin`. A fresh start avoids that.
  Branch 2 stays right, so the gate stops at `econ_relock_temp`: replayed at 80 % in
  30 °C air during such a lockout, the rule alarms at 1800 s, as it should. The second
  condition often forbids free cooling on just such days, and a wider gate would hide a
  damper that is stuck open. A host that cannot read the condition keeps branch 2 only.
- **`min_oa_margin` is one card parameter bound to two CXF paths**
  (`dmprLow.t`, `dmprHigh.t`), matching the reference's single margin. Hosts
  must set both together: split them and a band of damper positions is either
  tested by neither branch or read as parked at minimum and as open at once.
  AHU-0025 precedent.
- **All four comparisons are strict** (`<`, `>`, `<`, `>`). The reference does
  not specify boundary behavior and the graph leaves equality clear. The deviation is measure-zero and it
  errs toward silence.
- **The changeover band is a blind spot, by construction.** Between the two limits
  neither branch can fire whatever the damper is doing, so an economizer that
  fails while the weather sits in that 1 °C band reports nothing until the
  weather moves. Reporting inside the band would alarm on every normal
  changeover, which is what the deadband exists to prevent.
- **`comp_status` is in-graph; everything else about mode is not.** The
  reference lists "cooling call active" as the operating state and
  `comp_status` as a term of both equations. The term is implemented; broader
  gating (unit mode, occupancy, manual override, a trusted outdoor air sensor)
  stays host-side, as in AHU-0017.
- **Damper command, not damper feedback.** The RTU dictionary carries no damper
  position feedback point, so an actuator reporting 80% while the blades sit
  closed is invisible here. That failure belongs to step 3 of the playbook.
  RTU-0003 reads no damper point and cannot see it either; RTU-0005 and RTU-0006
  see it only when it moves the outdoor air fraction past their limits.
- **RTU-0003 does not suppress this rule, although the reference has it do so.** It
  compares supply and mixed air, and this rule reads neither, so a drifting mixed
  air sensor would hide a valid economizer alarm.
- **No rule in this family checks the outdoor air sensor, and cover from outside
  it is partial.** SYS-0009 finds a frozen reading and SYS-0010 a spike; neither
  sees a steady offset (diagnosis 4). SYS-0005 compares values, but needs a second
  outdoor reading. SYS-0006 sees a steady offset, but needs a model value of the
  outdoor temperature. AHU-0028, where a host binds it to this unit, sees an offset
  only when mixed air falls outside the outdoor and return air envelope.
- Severity 3 (warning), phase 2, method `rule`, `alarm_delay` and the two
  placeholder limits are the reference's chapter 11 card; its §5.8.3 index
  corroborates and carries no severity column. `g36: null` — PNNL/Title 24-derived,
  not a G36 §5.16.14 clause.
- `persist.delayOnInit = true` (Modelica/CDL default is `false`), the library's
  standing choice: a violation already present at load waits out the full 30
  minutes instead of alarming on the first tick after a restart.

## Notes

This is AHU-0017's fault seen through packaged-unit points — an RTU has a
compressor contactor and a fixed dry-bulb high limit where the AHU has a
modulating valve and a differential changeover — so both sit in CLU-03 with
AHU-0017 as trigger and this card as member.

The high limit is a value that each site enters, unit by unit. What the limit
should be is for the site's energy code and its edition to say; what the rule
needs is the limit the unit's controller really uses. If the two differ, report
that on its own and not as an RTU-0004 fault.

Verify the outdoor air sensor first (step 1 of the
[economizer-failure](../../../playbooks/economizer-failure.md) playbook), then this
rule, then RTU-0005, whose excess outdoor air is often branch 2 seen from the
airflow side.

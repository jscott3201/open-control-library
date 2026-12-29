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
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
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
operating_states: "any compressor running (in-graph) — in outdoor air at or below econ_relock_temp only while it cools, above it in every mode; the mode is host-gated"
preconditions: "Until the site has entered its own economizer limit and min_oa_margin, the host reports NO_EVAL for this rule, not healthy. The defaults of econ_lockout_temp, econ_relock_temp and min_oa_margin are placeholders and never count as entered: a site whose own limit is 21 °C still has to enter it. The limit to enter is the fixed dry-bulb high limit that the unit's own controller uses: that value as econ_lockout_temp and that value plus 1 °C as econ_relock_temp, always both, and again when the controller's limit changes. A unit that changes over only on enthalpy or on the difference to return air has no fixed dry-bulb limit, and the rule does not apply to it. A unit that has one can also lock free cooling out on such a second condition. With outdoor air at or below econ_relock_temp, the rule is then NO_EVAL while the second lockout is active, or if the host cannot read it. With outdoor air above econ_relock_temp the rule is judged as usual, whatever the second lockout says, because above the unit's own dry-bulb limit free cooling is off anyway and an open damper is a fault. min_oa_margin is a damper command a few points above this unit's own minimum position: against the default 25 %, a healthy unit with a 30 % minimum alarms after 30 minutes in warm weather. Where the active minimum position moves (demand ventilation, a ventilation reset, a minimum that follows fan speed), enter a few points above its lowest value, and the host needs its present value: from a point that publishes it, or else from a short table over a named point, such as fan speed. A site may also enter the highest minimum that the design needs at any fan speed and occupancy. With outdoor air above econ_relock_temp, the rule asks whether the damper is open too far. The active minimum is then the lower of the present and the entered value, and a command above min_oa_margin but no more than 0.5 % above it is at minimum: the verdict is NO_EVAL. Where the present minimum is not known, the entered value is only an upper bound there: a command above min_oa_margin and more than 0.5 % above the bound is judged, and one above min_oa_margin but not above that is NO_EVAL. With outdoor air at or below econ_relock_temp, the rule asks whether the damper is open far enough, and the entered value does not replace the present one. A command above min_oa_margin but no more than 0.5 % above the present value can be a damper that is parked there, and the quiet result is NO_EVAL, not healthy. Where the present minimum is not known, the verdict there is NO_EVAL while the command is above min_oa_margin. With none of the three values, or if it is not known whether the minimum moves, the verdict is NO_EVAL in any weather while the command is above min_oa_margin. The mild-weather branch fits only an economizer that stays open while a compressor runs. On a unit that by design closes the damper to minimum when a compressor starts, or if this is not known, the rule is NO_EVAL with outdoor air at or below econ_relock_temp. When the rule can be judged again, the host starts it from its initial state. comp_status means that any compressor of the unit runs: true when one is on, false only when all read off, and NO_EVAL when none reads on and one cannot be read. Bound to one of several, it hides the fault while only another one runs. It gates both branches inside the graph, so the rule is silent while no compressor runs; a false yFault under a stopped compressor is no verdict, not a healthy economizer. It shows a running compressor, not a call for cooling. With outdoor air at or below econ_relock_temp, the verdict is therefore NO_EVAL while a compressor runs for something other than cooling: heating, defrost, or drying the air. Commissioning records once which of these the unit can do; what it cannot do never blocks the rule. The host reads the state from the commanded mode and from the defrost or drying status. If a state cannot be read, or it is not known whether the unit has it, the verdict is NO_EVAL at or below econ_relock_temp. Above it, an open damper is a fault in every mode, and the rule is judged. Everything else stays host-side too: mode transitions, morning warm-up, and any period when the damper is under manual override or a commissioning test. The OAT sensor must be trustworthy, and no rule in this family checks it: RTU-0003 (PNNL's AFDD0 sensor-consistency check) reads supply and mixed air, not outdoor air. A wrong reading that the unit controller shares can hide real waste, and one that only this rule reads can raise a false alarm with the economizer working as designed (diagnosis 4). Damper position is taken from the command, not a feedback signal: a unit whose actuator ignores the command reports the command's story here and is caught by Step 3 \"On-site service\" of the economizer-failure playbook. When any gate is unmet the verdict is NO_EVAL, not healthy."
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
    description: "Damper command that separates a damper parked at ventilation minimum from one that modulates for free cooling; binds both branches. PER-UNIT VALUE: enter a few points above this unit's own minimum position, above the lowest one where it moves. 25 % is a placeholder"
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
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:2c6eed80ef2cf041ee2ecca14e13616f2a8df262aa840523d50056e8c52246b4"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:789e4c281751ce6d3dbe91cc8cf4654f"
  mutants: { caught: 4, total: 4 }
---

## Description

A packaged unit's economizer has two jobs and this rule watches both of them
fail. Branch 1 catches the damper parked at ventilation minimum on a mild day
with mechanical cooling running — free cooling standing right there, unused;
branch 2 catches 30 °C outdoor air pouring through a damper that should have
closed, with the compressor absorbing the difference. The two failures come from
different places: a command that stays at minimum is an economizer switched off or
wrongly set up, one that stays open is a high limit that never locks out or a
minimum set too high. The rule reads the damper command, so it does not see a damper
that ignores it. Cowan's 2004 survey found 54% of RTU economizers carrying at least
one fault, and both failures are invisible from a monthly bill.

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

1. Economizer switched off or wrongly set up in the unit controller, so that it
   never commands the damper open (branch 1)
2. Economizer that never locks out: the controller goes on commanding the damper open
   above its own high limit (branch 2)
3. Minimum position raised above `min_oa_margin`, for example after a ventilation
   complaint (branch 2). Shown where the host has the minimum from commissioning, as one
   number or a table. Where a point publishes it, a minimum raised at its source is shown
   only if the site has entered the highest design minimum, and only above that value.
   Without that value it counts as the active minimum, so compare the point with the
   design by hand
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
   see it, because it judges the damper against the unit's own limit. The same goes for
   `min_oa_margin` after the minimum position was raised on purpose
6. A CO2 sensor stuck high, with demand ventilation (branch 2). It raises the published
   minimum, to 100 % at worst. Shown only if the site has entered the highest design
   minimum. Without that value a damper that is wide open for no reason is at its active
   minimum

Not detected here: a damper that does not follow its command, by a disconnected linkage,
a dead actuator, bound blades or a failed spring return. Replayed at a command of 100 % in
15 °C air with the blades stuck at minimum, and at 10 % in 30 °C air with the blades stuck
open, the rule is silent. RTU-0005 sees blades stuck open, and RTU-0006 blades stuck shut
while the unit is occupied, each only where its own card lets it judge. Both read blades
stuck at the minimum position as healthy, so no rule in this family finds the free cooling
lost that way. Command the damper open and watch it move
([economizer-failure](../../../playbooks/economizer-failure.md), Step 3 "On-site
service", item 1 "Manually command the OA damper").

## Energy Impact

CRITICAL_WASTE, PROXY_ESTIMATION. The waste is compressor work the
economizer position made unnecessary. The rule reads that a compressor runs, not
what it draws, so `waste_kw = comp_status × rtu_cooling_kw` is an estimate with a
power that the host supplies — under branch 1 the mechanical cooling free cooling
would have displaced, under branch 2 the load the open damper added. The reference's
5–20% of cooling energy is consistent with PNNL EEM-06 (OA damper and controls) and
EEM-23 (RTU advanced controls, 3–11% of unit electricity). Confidence is MEDIUM
because an outdoor sensor that reads a little low or high gives the alarm with the
economizer working as designed, where the unit has a sensor of its own (diagnosis 4).
Strongly cooling-dominant, and worth the most in
shoulder seasons.

## Emissions Impact

Scope 2, PROXY_EMISSIONS; typically 800–5,000 kg CO₂e/yr for a
single packaged unit. The wasted energy is compressor electricity, so the whole
impact lands in purchased power. Free-cooling hours cluster in mild daytime and
overnight weather, so use the marginal operating emissions rate (MOER), not an
average grid factor, or the estimate misses by the width of the grid's daily
swing.

## Deviations

- **The estimate is a proxy
  ([#504](https://github.com/jscott3201/open-control-library/issues/504)).** This card
  said DIRECT_MEASUREMENT and DIRECT_EMISSIONS before. No point of this rule measures
  power or heat: it reads an outdoor temperature, a damper command and a compressor
  status, so it now says PROXY_ESTIMATION and PROXY_EMISSIONS.
- **The two limits are placeholders, because a wrong limit alarms on a healthy
  unit.** Replayed at 21 and 22 °C with the compressor running: a unit whose own
  limit is 18 °C, correctly at 10 % in 19.5 °C air, alarms at 1800 s, and so does
  one whose limit is 24 °C, correctly economizing at 80 % in 23 °C air. With the
  unit's own limit entered in both parameters, both units are silent.
- **`min_oa_margin` belongs to the unit, and one number cannot follow a minimum that
  moves.** Replayed at 30 °C with the default 25 %, a healthy unit at its 30 % minimum
  alarms after 30 minutes; at 15 °C the same unit parked at minimum is missed. With 33 %
  entered, both come out right. Where demand ventilation moves the minimum between 20 and
  45 %, a limit of 48 % would miss a damper held at 40 % in hot weather and would alarm on
  a healthy economizer at 40 % in mild weather. So the limit stays above the lowest
  minimum, and the host leaves out the time at the present one. A damper commanded to
  80 % then still alarms after 30 minutes.
- **A published minimum can itself be the fault, so the site may cap it** with the highest
  design minimum
  ([#383](https://github.com/jscott3201/open-control-library/issues/383)). Replayed at
  30 °C with the published minimum and the damper at 100 %, the rule gives no verdict
  without that value and alarms after 30 minutes with 45 % entered. In mild weather the
  question is another one, whether the damper is parked, so there the host compares with
  the published value itself. With the lower of the two, a unit whose economizer is
  switched off and whose minimum was raised to 60 % would read healthy. Where the present
  minimum is not known, the entered 45 % is an upper bound: at 30 °C a command of 80 %
  alarms after 30 minutes, and one of 45 % gives no verdict
  ([#446](https://github.com/jscott3201/open-control-library/issues/446)).
- **A damper that closes by design when a compressor starts is a host gate.** Some older
  units never run the economizer and a compressor together. Replayed at 10 % in 15 °C air,
  such a unit alarms after 30 minutes although it works as designed. In warm weather its
  damper belongs at minimum like any other, so only the mild-weather branch is left out.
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
  damper that is stuck open. A unit whose second lockout the host cannot read still gets
  that alarm in warm weather.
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
- **`comp_status` is in-graph; what the compressor runs for is not.** The
  reference lists "cooling call active" as the operating state and
  `comp_status` as a term of both equations. The graph has only `comp_status`,
  and that shows a running compressor, not a cooling call. Replayed with the limits at 21
  and 22 °C, two healthy units alarm after 30 minutes: a heat pump that heats at 5 °C
  outdoors with its damper at 15 %, and a unit that dries the air at 18 °C with its
  economizer locked out by design. So the host leaves these states out in mild weather.
  Broader gating (occupancy, manual override, a trusted outdoor air sensor) stays
  host-side too, as in AHU-0017.
- **Damper command, not damper feedback.** The RTU dictionary carries no damper
  position feedback point, so an actuator reporting 80% while the blades sit
  closed is invisible here. That failure belongs to Step 3 "On-site service" of the
  `economizer-failure` playbook.
  RTU-0003 reads no damper point and cannot see it either; what RTU-0005 and
  RTU-0006 see of it is under Possible Diagnoses.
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

Verify the outdoor air sensor first (Step 1 "Verify the fault", item 2 "Compare the
OAT sensor", of the
[economizer-failure](../../../playbooks/economizer-failure.md) playbook), then this
rule, then RTU-0005, whose excess outdoor air is often branch 2 seen from the
airflow side.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only).

**What the site needs.** Settle these at commissioning. They decide whether this rule
can give a verdict on the unit at all.

- The dry-bulb high limit of the unit's controller, for `econ_lockout_temp` and
  `econ_relock_temp`, and whether the unit also locks out on a second condition.
- The unit's minimum damper position, for `min_oa_margin`, and whether it ever moves.
- For one that moves, the point that publishes it, or the table and the point it is read
  against. Without either the rule stays silent while the command is above
  `min_oa_margin`, except in warm weather above the next value.
- Optional where a point publishes the minimum, and of use where neither a point nor a
  table gives it: the highest damper position that the design needs as a minimum at any
  fan speed and occupancy. The design gives an airflow, so take the position from the
  balancing records: the one that gave the highest design minimum airflow at the lowest
  fan speed. Do not take the highest position seen in operation. It counts only above
  `econ_relock_temp`. Without it a raised minimum and a CO2 sensor stuck high stay
  hidden. With it, three false alarms are possible: a value entered too low; a purge or
  an air quality override that opens the damper further and that the host does not know
  of; and a damper that is modulated to hold a measured airflow, which can open further
  by design. Do not enter the value on a unit of that last kind.
- Whether the economizer stays open while a compressor runs. If it does not, or nobody
  knows, the rule stays silent at or below `econ_relock_temp`.
- Whether the unit can run a compressor to heat, to defrost or to dry the air, and the
  commanded mode and the status that show it. Without them the rule stays silent at or
  below `econ_relock_temp`.
- The status of every compressor, not only of the first.

**State.** When a gate closes, persistence is discarded and the full delay runs again
afterwards. What stays hidden:

- In warm weather, unless the highest design minimum is entered: an open damper behind a
  published minimum that is itself too high, or that reads too high at least once in every
  30 minutes.
- In mild weather, an economizer that is switched off or wrongly set up (diagnosis 1): for
  good on a unit that closes the damper when a compressor starts, or where nobody knows;
  while the damper is parked at a raised minimum; and while a heating mode or a drying
  status is left on, as a failed humidity sensor can do.

**A finding of its own.** Show the site a published minimum that is more than 0.5 % above
the highest design minimum, also while the damper is not judged.

**Verdict.** Any gate unmet → NO_EVAL. Show with it which state or fact is the reason, for
example "minimum position not entered". A reason that does not go away tells the site what
is missing.

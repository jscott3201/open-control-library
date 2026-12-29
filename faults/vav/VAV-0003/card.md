---
schema: ocl/card/v1
kind: fault
derived_from: null
id: VAV-0003
name: Reheat valve open with zone satisfied
equipment: vav
status: verified
phase: 2
method: rule
severity: 3
category: CRITICAL_WASTE
confidence: HIGH
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §10, VAV-0003"
  - "PNNL retuning"
  - "PNNL-25985 EEM-15/38"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [AHU-0016, VAV-0001, VAV-0006, VAV-0009]
playbooks: [vav-min-flow-reheat]
operating_states: "air handler running; whether the zone is satisfied (deadband) is no gate of the host, because the rule works that out itself"
preconditions: "The AHU serving this VAV box is running — with no supply air moving, a reheat valve position means nothing thermally and the zone temperature is drifting on envelope loads rather than on anything the box is doing. When the air handler stops, the rule starts fresh. Whether the zone is satisfied is no gate: the rule works it out from the zone temperature and both setpoints. Never read it from the mode of the controller. The extra heat of this fault ends the deadband mode again and again, and a host that then starts fresh never finds it. The host must bind the ACTIVE occupied-mode heating and cooling setpoints the zone loop is tracking, not schedule defaults: where a setback value is still bound while the loop already warms the zone to its occupied setpoint, an ordinary warm-up reads as this fault. The two setpoints must differ: the band is as wide as the distance between them, so a zone with one setpoint bound to both never alarms. The zone temperature sensor must be trustworthy and the one the zone loop controls to: where this rule reads another sensor and that one reads high, a genuinely cold space produces exactly this signature with nothing wrong. VAV-0010 can point at that sensor but does not gate this rule: the host keeps evaluating it and shows both findings side by side."
points:
  - Valve_Position_Command__Reheat_Valve
  - Zone_Air_Temperature_Sensor
  - Heating_Zone_Air_Temperature_Setpoint
  - Cooling_Zone_Air_Temperature_Setpoint
outputs:
  - name: yFault
    description: True while the reheat valve is commanded open past its threshold with the zone inside the satisfied band, continuously for at least alarm_delay
params:
  reheat_open_threshold:
    default: 15.0
    unit: "%"
    description: Reheat valve command above which the coil counts as open
    cxf: rhtOn.t
  zone_deadband:
    default: 0.5
    unit: °C
    description: "Distance above each setpoint at which the satisfied band starts and ends: from the heating setpoint plus this to the cooling setpoint plus this. Never negative: the band would then start below the heating setpoint, and the rule would alarm on healthy zones held there. A larger value moves both edges up and does not widen the band. The rule then alarms less near the heating setpoint and misses a valve held open in a zone at or below the new edge (see Deviations)"
    cxf: [aboveHtg.t, belowClg.t]
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (30 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: VAV zone reheat — pure waste while the zone is satisfied
  savings_range: 5-15% of zone thermal energy
  climate_sensitivity: heating-dominant
  runtime_estimation: "waste_kw = rht_vlv_cmd/100 × vav_rht_capacity_kw — with the zone above its heating setpoint there is no useful heating output to net out, so the whole coil load is waste"
emissions:
  scope: "1"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:398fb6eb0f1376f8a09a59bf2cf52eed0e5742ab101b5fdf5ce3c47735527463"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:a1023f0ce2c23d367ab201fc6ceeb301"
  mutants: { caught: 16, total: 16 }
---

## Description

The zone is comfortable — warmer than its heating setpoint asks for and not yet
too warm — and the controller still commands the reheat valve open. Unlike an
oversized minimum flow, where the reheat at least offsets air the ventilation
code required, every kilowatt through this coil is waste with no offsetting
benefit, which is why the category is CRITICAL_WASTE and the runtime estimate
has no efficiency term: `waste_kw = rht_vlv_cmd/100 × vav_rht_capacity_kw`, the
whole coil load. The fault hides well, because a satisfied zone with extra heat
in it drifts up until the cooling loop opens the damper and takes the heat back
out — the box masks its own symptom, and the only trace is two subsystems
working against each other at a scale too small to see on a meter until you
multiply by the number of boxes in the building.

## Detection Logic

```
rht_on    = rht_vlv_cmd > reheat_open_threshold
satisfied = zone_temp > (zone_temp_sp_htg + zone_deadband)
        AND zone_temp < (zone_temp_sp_clg + zone_deadband)

yFault    = (rht_on AND satisfied) sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![VAV-0003 block graph](diagram.svg)

At the shipped defaults and the reference's 21/23 °C setpoints the satisfied band
runs from 21.5 to 23.5 °C, exclusive at both ends. It starts above the heating
setpoint because a working loop holds a zone that needs heat at that setpoint,
with reheat open; at or below 21.5 °C the rule judges nothing (see Deviations).
Above 23.5 °C reheat is waste too, but this rule leaves it to VAV-0006, which asks
for warm weather and a damper at minimum, and to VAV-0008, which follows the
zone temperature.

The rule reads the valve **command**. It cannot see a valve that leaks, sticks or
is out of calibration: a loop that finds the zone too warm closes its command, and
the rule is silent whatever the valve does.

The 30-minute `persist` delay covers a short overshoot only: a heating loop that
carries the zone past the edge before it releases the coil. A zone held at its
setpoint keeps reheat open for hours, and the start of the band covers that, not
the delay. A break in any condition restarts the delay in full;
`short_break_restarts_the_delay` asserts the expiry tick itself.
`delayOnInit = true` starts a fresh delay when the rule loads with the condition
already true.

## Possible Diagnoses

1. Control sequence not releasing reheat when the zone is satisfied: the loop is
   still wound up from a warm-up, or the mode logic keeps a heating output alive
   past its drop-out point
2. Reheat command held open by an override or by a configured minimum output
3. The zone loop tracks a higher heating setpoint than the one bound here, such as
   a thermostat offset the host does not see: the box does what it is told and the
   binding is wrong

A leaking or miscalibrated valve is not a cause of this alarm. VAV-0009 looks for
heat that passes a valve commanded shut, on a box with a discharge air temperature
sensor.

## Energy Impact

CRITICAL_WASTE, HIGH confidence, PROXY_ESTIMATION. The reference gives 5–15% of zone
thermal energy, under PNNL-25985's EEM-15 and EEM-38 (minimum flow reduction and
eliminating simultaneous heating and cooling). Estimation is PROXY because the rule
reads the valve command, not heat. With the zone above its heating setpoint there is
no useful heating output to subtract, so coil load scaled by command position is the
whole figure. It rests on three assumptions: the coil's rated capacity, that the
valve follows its command, and that the heat follows the valve in proportion.
Heating-dominant, though the waste itself does not care about the weather and in
cooling season it compounds by loading the chiller as well.

## Emissions Impact

Scope 1, PROXY_EMISSIONS, HIGH confidence; typically 300–2,000 kg CO₂e/yr per
zone. Scope 1 covers the usual case of a hydronic coil on a gas boiler. Sites
with electric reheat or a heat-pump-fed hot water loop should read this as scope
2 and rescale — the kilowatts are the same but the inventory is not.
Avoided-emissions basis: marginal operating emissions rate (MOER).

## Deviations

- **The estimate is a proxy
  ([#504](https://github.com/jscott3201/open-control-library/issues/504)).** This card
  said DIRECT_MEASUREMENT and DIRECT_EMISSIONS before. No point of this rule measures
  power or heat: it reads a valve command, the zone temperature and its two setpoints,
  so it now says PROXY_ESTIMATION and PROXY_EMISSIONS.
- **The band starts above the heating setpoint, not below it**
  ([#324](https://github.com/jscott3201/open-control-library/issues/324)). The
  reference counts a zone as satisfied from `zone_temp_sp_htg − zone_deadband`. A
  working loop holds a zone within that distance of its heating setpoint with
  reheat open, at the end of a warm-up and for hours in cold weather, so the rule
  reported healthy boxes; the issue has the measurements.
- **What the rule no longer judges:** reheat open at or below heating setpoint plus
  `zone_deadband`, 20.5 to 21.5 °C at the shipped values. A loop that heats a little
  too much looks there like one that works. VAV-0001 reports reheat there in any
  weather, but only on a box with an oversized minimum airflow; VAV-0006 and SYS-0007
  only in warm weather. In cold weather no other zone rule reports it.
- **`clusters` is empty: the rule has left CLU-05**
  ([#324](https://github.com/jscott3201/open-control-library/issues/324)), where the
  library had it from the reference's chapter 7. The causes that cluster shares, an
  oversized minimum airflow and too cold supply air, make a zone need reheat at its
  heating setpoint, below this band, so their repair is not expected to clear this rule.
- **`zone_deadband` moves both edges up; it does not widen the band.** The default of
  0.5 °C is 0.9 °F, so a zone held 1 °F above its heating setpoint still alarms. Set
  it above the zone's normal swing over that setpoint, and to at least one step of
  the reading: 0.6 °C for whole °F, 1.0 °C for whole °C. The cost is at the lower
  edge: at 1.0 °C a valve held open in a zone 1 °C above its heating setpoint is
  missed. The higher cooling edge costs nothing, because reheat is waste there too.
- **The reference's `>=` and `<=` band bounds become strict.** CDL `Reals` has
  no `GreaterEqual` or `LessEqual`, so a zone sitting exactly on either edge reads
  as outside the satisfied band where the reference reads it inside. The
  disagreement has measure zero on a real temperature signal and errs toward
  silence. At a nominal 0.5 °C the binary difference can fall just to either side:
  16.1 − 15.6 comes out above 0.5 and counts as inside. The edge scenarios use
  values that are exact in binary.
- `zone_deadband` is one card parameter bound to two CXF paths (`aboveHtg.t`,
  `belowClg.t`), matching the reference's single tunable. Hosts must set both
  together; a site that wants to move one edge alone sets that path and
  notes the divergence. Precedent: AHU-0025's `valve_open_threshold`.
- **Band bounds are expressed as gaps rather than shifted setpoints.**
  Implementing `zone_temp > zone_temp_sp_htg + zone_deadband` literally would
  need a constant added to the setpoint and a two-input comparison per
  bound; the gap form gets the same answer with one `Subtract` and one threshold
  per bound and keeps `zone_deadband` a single positive `set_param` path.
- **A stuck or leaking valve and a wrong valve stroke are not among the
  diagnoses.** The equation reads the command, and neither of them holds a command
  open in a satisfied zone.
- `AlarmDelay = 30 min` becomes `persist.delayTime = 1800 s` with
  `delayOnInit = true` (Modelica/CDL default is `false`), the library's standing
  choice against alarming on the first tick after a controller restart.
- The rule does not test whether the AHU is running, whether the zone is
  occupied, or whether the zone temperature sensor is trustworthy; all three are
  frontmatter preconditions for host enforcement. The sensor one bites hardest
  where this rule and the zone loop read different sensors: one here that reads
  2 °C high puts a genuinely cold space inside the satisfied band with the coil
  correctly responding, and this rule calls that a fault.
- `g36: null`, and no G36 clause appears in `source`. G36 sequences terminal-unit
  reheat, but the reference derives this logic from the PNNL retuning work
  rather than from a Guideline 36 fault condition.
- Severity 3 (warning) is the reference's chapter 10 value, kept despite the
  CRITICAL_WASTE category: the category describes the character of the waste, the
  severity the response urgency, and reheat commanded open on one satisfied box is
  not an emergency. The reference's §5.8.2 index carries no severity column.

## Notes

The remote check is Step 2 "Remote fix", item 2 "If the reheat valve is commanded open",
of the [vav-min-flow-reheat](../../../playbooks/vav-min-flow-reheat.md) playbook. Start
at the controller and find what holds the command open: the loop output, the mode logic,
a configured minimum, an override, or a heating setpoint that differs from the one bound
here.

To check the valve as well, hold the command at 0% until the discharge air has
settled, and compare it with the supply air before you release the command.
Discharge air that stays clearly warmer means that the valve passes heat while shut.
That is a second fault, which this rule did not report: hand it to `stuck-actuator`.
The zone temperature does not settle the question, because sun and people warm a room
too. After the release, reheat that returns in a zone still above the band's start
means that a cause remains: the sequence, a configured minimum or the setpoint
(diagnoses 1 to 3). If the command stays shut, an override or a stale loop output had
held it.

VAV-0001, VAV-0006 and this rule watch the same valve command. VAV-0001 asks whether
the box is configured to force reheat, VAV-0006 whether reheat runs while the building
is trying to cool, and this rule whether reheat runs when the zone wanted nothing at
all. Where two of them fire on one box, work each: the repair for the other two is not
expected to clear this one.

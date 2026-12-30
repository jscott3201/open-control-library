---
schema: ocl/card/v1
kind: fault
derived_from: null
id: RTU-0003
name: Discharge and mixed air temperature inconsistency (AFDD0)
equipment: rtu
status: verified
phase: 2
method: rule
severity: 3
category: COMFORT_ENERGY
confidence: LOW
estimation_method: QUALITATIVE_ONLY
source:
  - "HVAC FDD Reference v1.0 §11, RTU-0003"
  - "PNNL-23790 (AFDD0)"
  - "Schein et al. 2006"
g36: null
clusters: []
suppresses: [RTU-0002]
suppressed_by: []
related: [RTU-0002, RTU-0004, AHU-0028, RTU-0010, RTU-0011]
playbooks: [sensor-drift]
operating_states: "all active modes — idle, mechanical cooling, and heating each get their own test"
preconditions: "Supply fan running and both sensors present; with the fan off there is no air to measure and the verdict is NO_EVAL, not healthy. comp_status means that any compressor of the unit runs, and htg_status that any heat stage is on. The host forms each from all of them: true when one is on, false only when all read off, and NO_EVAL when none reads on and one cannot be read. A comp_status bound to one of two compressors reads idle while the other one cools, and a healthy unit then alarms after 30 minutes. The host must also hold evaluation off for min_stage_runtime (10 min) after any compressor or heater stage change, while the coil or heat exchanger is still coming up to temperature and the two sensors legitimately disagree with the new state; it reads the change from each compressor and stage, because the combined status does not show it while another one stays on. During these 10 min the host reports NO_EVAL but keeps feeding the graph, so that the alarm delay runs on. A settling time that is too short gives false alarms. Running on finds the fault more often than a fresh start, but not every time. Two states make supply air warmer than mixed air on a healthy unit while a compressor runs: heating the air again after the cooling coil to dry it (reheat), and a heat pump that heats or defrosts. While one of them is active and a compressor runs, the verdict is NO_EVAL. Commissioning records once whether the unit has reheat and whether it is a heat pump; what the unit does not have never blocks the rule. The host reads the state from the reheat status, and on a heat pump from the commanded mode and the defrost status, never from the temperatures or the position of the reversing valve. If a state cannot be read, or it is not known whether the unit has it, the verdict is NO_EVAL while a compressor runs. With all compressors off the rule is judged as usual. When any gate is unmet the verdict is NO_EVAL, not healthy."
points:
  - Supply_Air_Temperature_Sensor
  - Mixed_Air_Temperature_Sensor
  - On_Off_Status__Compressor
  - Heating_Start_Stop_Status__Rooftop_Unit_Heater
outputs:
  - name: yFault
    description: True while the supply/mixed air temperature relationship has contradicted the compressor and heater state for at least alarm_delay
params:
  consistency_threshold:
    default: 3.0
    unit: "°C"
    description: Maximum |sat − mat| tolerated with no compressor and no heat running; covers combined sensor accuracy plus fan heat
    cxf: idleDev.t
  cooling_direction_threshold:
    default: 1.0
    unit: "°C"
    description: How far supply air may rise above mixed air with a compressor running before the cooling direction counts as contradicted
    cxf: coolDir.t
  heating_direction_threshold:
    default: 1.0
    unit: "°C"
    description: How far supply air may fall below mixed air with heat energized before the heating direction counts as contradicted
    cxf: htgDir.t
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous inconsistency required before the alarm asserts (30 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: RTU temperature sensing — prerequisite gate, no load of its own
  savings_range: sensor-dependent; gates RTU-0002
  climate_sensitivity: neutral
  runtime_estimation: "none in-rule; the reference points at Energy Impact Reference §4.4. A wrong sat or mat costs whatever the diagnostics and control loops downstream do with the bad number"
emissions:
  scope: "1|2"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:b4c09254f8b8eabc2d6664024a37d667a9e9cbf5bc68b6dcc7ad790c15299686"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:e4127f0f8505dc99a6715f3c555d52f7"
  mutants: { caught: 5, total: 5 }
---

## Description

Air leaving a rooftop unit has to be explained by what the unit is doing. With
no compressor and no heat, supply air should arrive at the mixed-air condition
give or take fan heat and sensor error; with a compressor running it must be
colder than the mixture; with gas or electric heat energized it must be warmer.
Half an hour of the temperatures saying otherwise means that a sensor or a status
point is wrong, or that a compressor runs and does not cool. One that moves no refrigerant
shows only when the fan adds more than 1 K of heat, and a heater that gives none does not
show at all. This is PNNL's AFDD0 (PNNL-23790), the sensor check that comes first there.
Here it gates one rule, RTU-0002, which reads the same two sensors. Present on roughly
15% of units.

## Detection Logic

```
dev_sm = sat − mat
idle   = NOT comp_status AND NOT htg_status

yFault = ( idle        AND |dev_sm|      > consistency_threshold       )
      OR ( comp_status AND  dev_sm       > cooling_direction_threshold )
      OR ( htg_status  AND  (mat − sat)  > heating_direction_threshold ),
         sustained for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![RTU-0003 block graph](diagram.svg)

The state gating is what makes the three branches safe to OR: a 12 °C spread
between supply and mixed air is a gross violation with nothing running and the
expected result with the compressor on, and `idle` holds the magnitude test off
in every active mode so the same numbers are never read by two branches with
opposite expectations. All three comparisons are strict `>` against positive
thresholds, so a deviation sitting exactly on one reads healthy — 3.0 °C while
idle is not a fault, 3.1 °C is. `persist` requires 30 continuous minutes and
resets on any tick where no branch is violated. The host masks the verdict
during post-stage settling; that mask does not pause the timer. A violation that hands off from one branch to another
within a tick does not reset the timer — the right reading of the physics, and
also why the host's `min_stage_runtime` precondition earns its keep, since the
minutes after a stage change are when a lagging sensor is most likely to carry a
stale disagreement across the handoff. `delayOnInit = true` requires a fresh 30 minutes if a violation is present at initialization.

## Possible Diagnoses

1. `sat` or `mat` sensor out of calibration
2. Supply air temperature sensor in the wrong location — reading a stratified
   slice of the discharge, or radiant heat from the heat exchanger
3. Compressor that runs and moves no refrigerant: lost charge or a failed
   compressor. The rule sees it only when the fan warms the air by more than 1 K
   between the two sensors. Replayed with mixed air at 26.0 °C, supply air at
   26.5 °C is silent and 27.2 °C alarms after 30 minutes
4. On a heat pump that is called to cool, a reversing valve stuck in heating
5. Sensor wiring: swapped `sat` and `mat` leads, a shorted or open sensor, or a
   status point wired to the wrong stage or to only one of several compressors or
   heat stages

A heater that is on and gives no heat is not on this list. Fan heat keeps supply air
at or above mixed air, so the heating test stays quiet: 18.0 °C mixed and 18.5 °C
supply air is silent. An alarm in heating with no compressor on points to a sensor or a
status point.
RTU-0011 sees a heater without heat, and a compressor that moves no refrigerant, on a
unit with a supply air temperature target: both alarm there after 15 minutes. RTU-0002
sees that compressor after 60 minutes.

## Energy Impact

COMFORT_ENERGY, QUALITATIVE_ONLY. Nothing here is directly
computable: a mis-read temperature burns no fuel by itself. PNNL EEM-01 (sensor
recalibration) covers it at 0–5% of site energy across a whole sensor population.
The value of the rule is the accuracy it restores to RTU-0002, which reads the same
two sensors.

Confidence is LOW because the rule cannot tell a wrong sensor from a wrong status point
or from a compressor that runs and does not cool. On site, compare both sensors with a
reference reading first, then check the status points, before the refrigerant circuit is
opened.

## Emissions Impact

QUALITATIVE_EMISSIONS. Scope is recorded as `1|2` because it
depends on what the wrong reading misdirects: a heating-branch violation on a
gas-fired RTU points at scope 1 combustion, a cooling-branch violation at scope
2 electricity, and an idle violation at whichever subsystem the bad reading
later misdirects. Avoided-emissions basis: N/A.

## Deviations

- **Two `Subtract` blocks rather than one difference and a negation.** The
  heating test is `mat − sat` against a positive threshold, i.e. `−dev_sm`, and
  CDL has no unary negate. This library keeps negative parameter values out of
  rule documents (precedent: AHU-0021's `designConst`); algebraically
  identical.
- **Three independent thresholds, two of which default to the same number.**
  The cooling and heating direction thresholds are both 1.0 °C but stay separate
  because the reference lists them separately and they are not the same physical
  quantity — evaporator approach on one side, heat exchanger effectiveness on
  the other.
- **`min_stage_runtime` (10 min) is a host precondition, not a block.** It gates
  on a stage transition the block graph cannot see, and this library keeps state
  gating host-side (the treatment the G36-derived AHU rules give ModeDelay). The
  30-minute persistence does not substitute: a unit that stages up and stays up
  starts the timer at the moment of the change.
- **Reheat and a heat pump that heats are host gates.** The graph has no point for
  either. Replayed with the compressor on, a healthy unit that reheats from 22 to
  23.5 °C alarms after 30 minutes, and so does a heat pump that heats from 18 to
  32 °C. Both states need a running compressor, so the gate leaves the idle test alone.
  A heat pump is judged by its commanded mode: a valve stuck in heating while the unit
  is called to cool still alarms, at 25 °C mixed and 35 °C supply air.
- **Fan-running is a precondition too.** With the fan off both sensors read
  stagnant air in different parts of a cabinet and the comparison means nothing.
- **RTU-0002 is suppressed because it reads the two sensors this rule checks.** An
  alarm here says that `sat` or `mat` may be wrong and cannot say which. RTU-0002's
  temperature split is `mat − sat`, so either one spoils it, and the split is not
  evidence until this alarm clears.
- **RTU-0004 is not suppressed, although the reference suppresses it.** It reads
  outdoor air, the damper command and compressor status. This rule reads neither
  outdoor air nor the damper, so a drifting mixed air sensor would hide a valid
  economizer alarm. Compressor status is the one shared input, and an alarm here
  does not single it out.
- **Suppression is declared, not encoded.** `suppresses` is enforced by the
  host; the engine is status-blind and each rule is an independent composite.
  Same treatment as AHU-0028, whose CLU-09 role this rule plays for
  the RTU chapter without being a cluster member — the reference defines no RTU
  sensor-integrity cluster, so `clusters` is empty rather than reusing an AHU
  cluster ID.
- **Simultaneous heating and cooling is reported, not refereed.** With both
  statuses true the idle branch is held off and both directional branches
  evaluate, so whichever direction the temperatures contradict raises the alarm.
  A unit heating and cooling at once is already broken; deciding which half is
  at fault belongs to whoever opens the panel.
- `persist.delayOnInit = true` (CDL default is `false`), the library's standing
  choice: an inconsistency already present when the controller starts waits out
  the full 30 minutes rather than alarming on the first tick.

## Notes

While `yFault` is true, RTU-0002 is computing on two readings of which at least
one may be wrong, and the host must report it as NO_EVAL rather than healthy — a
silenced rule is not a passing rule. RTU-0004 reads neither temperature and keeps
its verdict. RTU-0002 compares `mat − sat` with an 8 °C baseline, where a 3 °C
bias in either sensor moves the ratio by 37 percentage points: more than the
entire distance from a healthy unit to an alarm.

Check the sensors first, because it is the cheap end — two thermometers and ten
minutes settle whether `sat` and `mat` agree with reality, and the
[sensor-drift](../../../playbooks/sensor-drift.md) playbook covers the fix
($30–$80 per sensor). If both read true, check that `comp_status` and `htg_status`
cover every compressor and every heat stage. Only then does an alarm in cooling point
at diagnoses 3 and 4: a compressor that runs and cools nothing. An alarm in heating
does not point at a burner that gives no heat.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only).

**What the site needs.** Settle these at commissioning. They decide when this rule can
give a verdict on the unit.

- Supply fan: proof that it runs. Without it the rule stays silent.
- The status of every compressor and every heat stage, not only of the first.
- Reheat to dry the air: not on the unit, or a point that reports it.
- Heat pump: no, or the commanded mode and the defrost status.

For the last two, without the fact or the point, the rule stays silent whenever a
compressor runs and still judges the sensors on an idle unit and in heating without a
compressor.

**State.** When a gate closes, the verdict is withheld and persistence is discarded, and
the full delay runs again afterwards. The settling time after a stage change only masks
the verdict (see Detection Logic). A reheat status or a defrost status stuck on, or a mode
stuck in heating, hides the cooling test for good, but not the idle test. One dead
compressor of two does not show while the other one cools. A compressor status stuck on
makes the unit look active: a supply sensor that reads 5 °C low on the idle unit is then
not found.

**Verdict.** Any gate unmet → NO_EVAL. Show with it which state or fact is the reason, for
example "reheat status not readable". A reason that does not go away tells the site what
is missing.

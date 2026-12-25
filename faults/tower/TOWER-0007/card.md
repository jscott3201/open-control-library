---
schema: ocl/card/v1
kind: fault
derived_from: null
id: TOWER-0007
name: Tower fan fails to start
equipment: tower
status: verified
phase: 2
method: rule
severity: 1
category: PROTECTIVE
confidence: HIGH
estimation_method: QUALITATIVE_ONLY
source:
  - "ASHRAE Guideline 36-2018 addendum x, §5.20.17.6 — the pump and tower fan alarm of a chilled water plant: 15 s of status against command; the on side is judged once the fan has been commanded on for 15 s and is a Level 2 alarm"
  - "ASHRAE Guideline 36-2018 §5.1.6 — what proven means: the status point agrees with the state its command point set"
  - "EnergyPlus Engineering Reference, Cooling Towers and Evaporative Fluid Coolers — a variable-speed tower fan follows the leaving water and may stay off in free convection; control semantics only, not a source for the time"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [TOWER-0008, TOWER-0001, TOWER-0003, TOWER-0005]
playbooks: [cooling-tower-performance, proof-of-operation]
operating_states: "all states in which this fan or cell is commanded on, and in which its final command and an independent proof of that same fan are authoritative"
preconditions: "Bind tower_fan_cmd after cell staging, free-convection logic, minimum on and off times, vibration lockout and the ordinary safeties; the plant's tower enable is not the final command of one fan and raises false alarms. Bind tower_fan_status to an independent electrical, airflow, rotation or auxiliary-contact proof of the same fan, never to an echo of the command or to an OR over all cells. Use one instance per fan or cell with its own command. Reduce a multi-speed fan to booleans only when any commanded stage and any proven stage keep the real transitions. start_proof_time must exceed the VFD or starter acceleration, the pickup of the proof and the longest delay with which the host delivers the status. Both inputs must be fresh and aligned in time. Exclude maintenance, manual operation, exercise tests, vibration and OEM safety actions, and any state in which another controller owns the fan. Where one of these is not met the verdict is NO_EVAL."
points:
  - Start_Stop_Command__Cooling_Tower_Fan
  - Fan_On_Off_Status__Cooling_Tower_Fan
outputs:
  - name: yFault
    description: True while the tower fan has been commanded on without proof that it runs for start_proof_time without a break
params:
  start_proof_time:
    default: 15.0
    unit: s
    description: "How long the fan may be commanded on without proof. TRANSCRIBED from 36-2018 addendum x §5.20.17.6 (15 s), which suits a controller that reads the status on every scan. COMMISSION IT above the longest healthy start: VFD or starter acceleration, proof pickup and the host's delivery delay together. A large tower fan on a slow ramp needs more than 15 s; the earlier card allowed 120 s."
    cxf: startProof.delayTime
energy_impact:
  affected_subsystem: "Condenser heat rejection, and the lift of the chillers behind it"
  savings_range: "none — a fan that does not start uses no power. A warmer condenser can cost chiller energy, which needs separate plant data"
  climate_sensitivity: neutral
  runtime_estimation: "none — QUALITATIVE_ONLY; the rule reads two booleans and there is no energy term"
emissions:
  scope: "N/A"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:78c7edc6a261fa3aa144e4adb90356dc0b92c768a9f0b517217c9ad8a64215a8"
  engine_version: "0.13.0"
  spec_id: "spec:fnv1a128:15abc9bd18394962aaed136dfc917e96"
  mutants: { caught: 7, total: 7 }
---

## Description

This rule finds a cooling tower fan that was told to run and does not. The final command
of the fan is on and no independent proof comes, or the proof is lost during a run. A
drive, a starter, a belt, a motor, an interlock or the proof itself may have failed. The
cell then rejects less heat than the plant counts on. TOWER-0001, TOWER-0002 and
TOWER-0005 judge a cell whose fan runs, so the host reports NO_EVAL for them while this
alarm is active. TOWER-0008 reports the other direction, a fan that runs without a
command.

## Detection Logic

```
yFault = ( tower_fan_cmd AND NOT tower_fan_status )   without a break for start_proof_time
```

![TOWER-0007 block graph](diagram.svg)

The mismatch has to last without a break: a command that drops for one tick, or a proof
that shows for one tick, starts the 15 s again. The proof, or the end of the command,
ends the alarm at once. A proof that is lost late in a long run is caught in the same
way.

**What a site has to commission.** The shipped 15 s are the guideline's. They suit a
controller that reads the status on every scan, on a fan that proves within that time. A
slower fan alarms at every healthy start until `start_proof_time` is above it.

**What a slow host sees.** A host that evaluates only when it polls, slower than every
15 s, reports a failed start at the next poll that still shows it (60 s poll: after
60 s). A host that evaluates every second but refreshes the status more slowly reads an
old "off" after the start. With a fan that proves in 5 s, a healthy start then alarms in
4 of 15 phases of a 15 s refresh, in 19 of 30 at 30 s and in about 82% at 60 s, and in
none while refresh and proof together stay under 15 s. `start_proof_time` must exceed
the two together. The vectors show two healthy starts at a 60 s refresh, one with an
alarm and one without.

The vectors assert the tick on which the 15 s end, so a delay one second too short or
too long fails.

## Possible Diagnoses

1. VFD or starter trip, open disconnect, overload, or a failed motor, belt, gearbox or
   fan
2. A vibration, freeze, low-water, fire or OEM safety interlock is active
3. The final stage command of the cell was mapped to the wrong fan
4. A bad proof: switch, airflow or rotation sensor, auxiliary contact or integration
5. The command point sits ahead of the free-convection, anti-cycle or safety logic
6. A slow start or a slow reading: `start_proof_time` is shorter than the ramp or the
   poll, and the alarm comes at every start and clears by itself

## Energy Impact

None is claimed. A fan that does not start uses no power. A cell without its fan
threatens heat rejection and can raise the lift of the chillers, but two booleans cannot
price that: it needs a model of the condenser plant.

## Emissions Impact

None is claimed. The scope is `N/A`: there is no emitting stream to attribute to a fan
that stands still, and an effect on the chillers needs a model of the condenser plant.

## Deviations

- **One of a pair.** The clause gives the two directions different times and alarm
  levels, and the library gives a rule one severity. The pair replaces one combined rule
  ([#241](https://github.com/jscott3201/open-control-library/issues/241));
  `retired-ids.json` maps the old id.
- **The clause fits directly.** It names tower fans, in the chilled water plant section
  of the guideline. For a tower on another loop, such as heat pump or process water,
  this rule is a reading by analogy.
- **One timer does the work of two.** The clause asks for a status that differs from the
  command for 15 s, and does not judge before the fan has been commanded on for 15 s. A
  mismatch of 15 s already contains 15 s of on command, so a second timer would never
  decide anything.
- **Severity 1 comes from the clause's alarm level.** The guideline gives this direction
  Level 2, and the library puts levels 1 and 2 at severity 1. The source level stands
  only in this text; a field for it is the subject of
  [#230](https://github.com/jscott3201/open-control-library/issues/230).
- **15 s replaces an adopted 120 s.** The earlier card said that no source gives a time
  for a tower fan. The clause does. A healthy start slower than 15 s raises an alarm
  that clears by itself, and the vectors show it with a proof after 45 s.
- **The command comes after the normal tower logic.** Free convection, cell staging,
  minimum times and safeties can all rightly keep one fan off while the plant asks for
  its tower. The vectors pin the false alarm that a plant enable raises.
- **No suppression is encoded; the host reports NO_EVAL.** A failed start takes the
  ground from TOWER-0001, TOWER-0002 and TOWER-0005. While TOWER-0008 alarms they stay
  judged.
- **No validation by simulation is claimed.** EnergyPlus gives fan power or airflow,
  which can stand for the status, but no independent final command. A command derived
  from the status would make the proof prove itself.
- **`delayOnInit = true`** (class default `false`). A rule loaded while a fan is
  starting serves the whole time instead of alarming on its first tick, and restarts and
  fan starts come together in the morning.
- **`g36: null`.** That field is for the numbered fault conditions of the guideline's
  fault detection routine. This is one of its equipment alarms, so the clause is cited
  in `source`.
- **The scenarios are the library's own.** The guideline publishes no test cases. Each
  expectation was worked out from the clause before the replay.

## Notes

Confirm the authority over the fan and the identity of both points from the desk before
sending a technician. A good fan paired with the wrong cell's command gives the same false
diagnosis at every start.

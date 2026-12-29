---
schema: ocl/card/v1
kind: fault
derived_from: null
id: TOWER-0008
name: Tower fan runs without a command
equipment: tower
status: verified
phase: 2
method: rule
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "ASHRAE Guideline 36-2018 addendum x, §5.20.17.6 — the pump and tower fan alarm of a chilled water plant: 15 s of status against command; the off side is judged once the fan has been commanded off for 60 s and is a Level 4 alarm"
  - "ASHRAE Guideline 36-2018 §5.1.6 — what proven means: the status point agrees with the state its command point set"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [TOWER-0007, TOWER-0001, TOWER-0003, TOWER-0005]
playbooks: [cooling-tower-performance, proof-of-operation]
operating_states: "all states in which this fan or cell is commanded off, and in which its final command and an independent proof of that same fan are authoritative"
preconditions: "Bind tower_fan_cmd after cell staging, free-convection logic, minimum on and off times, vibration lockout and the ordinary safeties; the plant's tower enable is not the final command of one fan. Bind tower_fan_status to an independent electrical, airflow, rotation or auxiliary-contact proof of the same fan, never to an echo of the command or to an OR over all cells, which reads as a run in every cell that stands still. Use one instance per fan or cell with its own command. Reduce a multi-speed fan to booleans only when any commanded stage and any proven stage keep the real transitions. command_off_time must exceed ramp-down, coast-down, the drop-out of the proof and the longest delay with which the host delivers the status. Both inputs must be fresh and aligned in time. Exclude maintenance, approved manual operation, exercise tests, vibration and OEM safety actions, and any state in which another controller owns the fan. Where one of these is not met the verdict is NO_EVAL."
points:
  - Start_Stop_Command__Cooling_Tower_Fan
  - Fan_On_Off_Status__Cooling_Tower_Fan
outputs:
  - name: yFault
    description: True while the tower fan is proven running against an off command, once the mismatch has lasted stop_mismatch_time and the off command has lasted command_off_time, each without a break
params:
  stop_mismatch_time:
    default: 15.0
    unit: s
    description: "How long the fan may be proven running against an off command. TRANSCRIBED from 36-2018 addendum x §5.20.17.6 (15 s). It decides when a fan starts by itself long after its stop; after an ordinary stop command_off_time is the longer one. Raise it when the status chatters or arrives late; above command_off_time it alone decides, after an ordinary stop as well."
    cxf: mismatchHeld.delayTime
  command_off_time:
    default: 60.0
    unit: s
    description: "How long the off command must have lasted before the rule judges. TRANSCRIBED from 36-2018 addendum x §5.20.17.6 (60 s). This is the coast-down allowance: COMMISSION IT above ramp-down, coast-down, proof drop-out and the host's delivery delay together. A large tower fan coasts for longer than 60 s; the earlier card allowed 120 s. Keep it at least as long as stop_mismatch_time."
    cxf: commandOffHeld.delayTime
energy_impact:
  affected_subsystem: "Cooling tower fan motor"
  savings_range: "up to 100% of the tower fan's electrical energy while it runs without a command"
  climate_sensitivity: cooling-dominant
  runtime_estimation: "measured kW of the same fan × hours with yFault active, supplied by the host, as an upper bound: some of the heat it rejects may still be useful"
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:298320f116225d8e9deddf41f46e41677cd2c214a94716796d3c751925ee8195"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:eda0af0f3bb83d33a29afccd8b51e810"
  mutants: { caught: 12, total: 12 }
---

## Description

This rule finds a cooling tower fan that runs although its final command is off. Local
control, a stuck output or contactor, a second controller, or a command taken ahead of
the logic that really decides can all do it. The fan uses power for nothing and can
drive the water below its setpoint, which TOWER-0005 reports. TOWER-0001, TOWER-0002 and
TOWER-0005 judge a cell whose fan runs, and they stay judged while this alarm is active,
because the fan usually does run. A proof that is stuck on is the exception: they then
judge a cell without air. A technician who sees both alarms checks the proof first.
TOWER-0007 reports the other direction, a fan that does not start.

## Detection Logic

```
command_off = NOT tower_fan_cmd

yFault = ( tower_fan_status AND command_off )   without a break for stop_mismatch_time
     AND command_off                            without a break for command_off_time
```

![TOWER-0008 block graph](diagram.svg)

The two times run side by side, both have to be complete, and they do not add up. After
an ordinary stop the alarm comes 60 s after the off command. A fan that starts by itself
long after its stop is reported after 15 s, because its off command has long passed
60 s. A stop of the fan starts the 15 s again, an on command starts both again, and
either ends the alarm at once.

**What a site has to commission.** The shipped times are the guideline's. A fan that
coasts, or a status that lingers, for longer than 60 s alarms at every healthy stop
until `command_off_time` is above it.

**What a slow host sees.** A host that evaluates only when it polls, slower than every
15 s, reports a fan that starts by itself at the next poll that still shows it. With a
60 s poll both cases come after 60 s. A status that is refreshed more slowly than the
rule is evaluated lingers for up to one refresh, which `command_off_time` has to cover
as well. With a fan that stops in 5 s, a healthy stop alarms in 4 of 60 phases of a 60 s
refresh and in none at 30 s. The vectors show two healthy stops at a 60 s refresh, one
with an alarm and one without.

The vectors assert the ticks on which the 15 s and the 60 s end, so a delay one second
too short or too long fails.

## Possible Diagnoses

1. Local or manual mode, a service override or a second tower controller
2. Welded contactor, stuck output, or a run command that the VFD holds internally
3. The status of all cells bound to one fan
4. A proof that stays on: switch, airflow or rotation sensor, or auxiliary contact
5. A long coast-down: `command_off_time` is shorter than the ramp-down and coast-down,
   and the alarm comes at every stop and clears by itself
6. Wind that turns the stopped fan or blows through the cell, and so holds a rotation or
   airflow proof on. Nothing is broken. Measure the motor current: a fan that the wind
   turns looks like one that runs

## Energy Impact

EXCESS_CONSUMPTION, PROXY_ESTIMATION. The estimate is the measured kW of the same fan
times the hours with the alarm active. Read it as an upper bound, because some of the
heat that the fan rejects may still be useful.

Confidence is MEDIUM because wind can hold a rotation or airflow proof on while the fan
stands without power (diagnosis 6).

## Emissions Impact

Scope 2, PROXY_EMISSIONS, on the same upper bound: measured fan kW, the hours with the
alarm active and the electricity factor that applies to them.

## Deviations

- **One of a pair.** The clause gives the two directions different times and alarm
  levels, and the library gives a rule one severity. The pair replaces one combined rule
  ([#241](https://github.com/jscott3201/open-control-library/issues/241));
  `retired-ids.json` maps the old id.
- **The clause fits directly.** It names tower fans, in the chilled water plant section
  of the guideline. For a tower on another loop, such as heat pump or process water,
  this rule is a reading by analogy.
- **Two timers side by side, not one and not a chain.** The clause asks for 15 s of
  mismatch and judges only after 60 s of off command. One 60 s timer would report a fan
  that starts by itself 45 s too late. A chain would report an ordinary stop after 75 s,
  which the clause does not ask for.
- **Severity 3 comes from the clause's alarm level.** The guideline gives this direction
  Level 4, and the library puts level 4 at severity 3. The source level stands only in
  this text; a field for it is the subject of
  [#230](https://github.com/jscott3201/open-control-library/issues/230).
- **EXCESS_CONSUMPTION, where the earlier card had PROTECTIVE.** With the failed start
  in a rule of its own, what is left is a machine that uses energy for nothing. The
  category is the library's choice; the guideline gives only the alarm level.
- **15 s and 60 s replace one adopted 120 s.** The earlier card said that no source
  gives a time for a tower fan. The clause does. A healthy stop slower than 60 s raises
  an alarm that clears by itself, and the vectors show it with a coast-down of 90 s.
- **The command comes after the normal tower logic.** Minimum on times and staging can
  rightly keep one fan running after the plant has dropped its request.
- **No suppression is encoded, and the rules that need the fan stay judged.** The
  earlier card treated this direction in the same way: the fan usually runs, and this
  rule can then name the cause of a TOWER-0005 alarm, so it must not hide it. The price
  is a proof that is stuck on (cause 4), which two booleans do not show. While
  TOWER-0007 alarms TOWER-0001, TOWER-0002 and TOWER-0005 are NO_EVAL.
- **No validation by simulation is claimed.** EnergyPlus gives fan power or airflow,
  which can stand for the status, but no independent final command. A command derived
  from the status would make the proof prove itself.
- **`delayOnInit = true` on both timers** (class default `false`). A rule loaded while
  the fan runs without a command does not know how long the command has been off, so it
  counts from its first tick and reports the fan after 60 s.
- **Two mistakes cannot be seen at the shipped values, so no mutant shows them.** With
  `command_off_time` at least as long as `stop_mismatch_time`, the rule gives the same
  answers when the 15 s timer watches the status alone, and when only that timer drops
  `delayOnInit`. Both parts stay, because the clause asks for a mismatch and a site may
  change the times.
- **`g36: null`.** That field is for the numbered fault conditions of the guideline's
  fault detection routine. This is one of its equipment alarms, so the clause is cited
  in `source`.
- **The scenarios are the library's own.** The guideline publishes no test cases. Each
  expectation was worked out from the clause before the replay.

## Notes

Confirm the authority over the fan and the identity of both points from the desk before
sending a technician. A good fan paired with the wrong cell's command gives the same false
diagnosis at every stop.

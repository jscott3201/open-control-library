---
schema: ocl/card/v1
kind: fault
derived_from: null
id: FCU-0009
name: FCU fan runs without a command
equipment: fcu
status: verified
phase: 2
method: rule
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "ASHRAE Guideline 36-2021 addendum u, §5.22.5.2 — the supply fan alarm of a fan coil unit: 15 s of status against command; the off side is judged once the fan has been commanded off for 60 s and is a Level 4 alarm. The fan coil unit section itself came with 36-2018 addendum q, as §5.20"
  - "ASHRAE Guideline 36-2018 §5.1.6 — what proven means: the status point agrees with the state its command point set"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [FCU-0008, FCU-0001, FCU-0002, FCU-0003, FCU-0004, FCU-0005]
playbooks: [proof-of-operation, fcu-faults]
operating_states: "all states in which this FCU has an actively controlled fan that is commanded off, and in which its final fan command and its independent proof are authoritative"
preconditions: "The FCU must have a commanded fan; a passive or convection unit has none, and a host must not invent a pair for it. Bind fan_cmd to the final fan output after occupancy, mode, condensate, freeze and local interlock logic, not to the unit enable or the thermostat demand: a fan that the sequence runs on purpose, such as an off-delay, must be on in the command. Bind fan_status to an independent proof of the same fan (motor current, airflow, speed, rotation or auxiliary contact), never to an echo of the command. Exclude exercise, maintenance, freeze protection and approved local hand operation unless the final command shows them. command_off_time must exceed coast-down, the drop-out of the proof and the longest delay with which the host delivers the status. Both inputs must be fresh and aligned. Where one of these is not met the verdict is NO_EVAL, not healthy."
points:
  - Start_Stop_Command__Fan
  - Fan_On_Off_Status__Fan
outputs:
  - name: yFault
    description: True while the fan coil unit fan is proven running against an off command, once the mismatch has lasted stop_mismatch_time and the off command has lasted command_off_time, each without a break
params:
  stop_mismatch_time:
    default: 15.0
    unit: s
    description: "How long the fan may be proven running against an off command. TRANSCRIBED from 36-2021 addendum u §5.22.5.2 (15 s). It decides when a fan starts by itself long after its stop; after an ordinary stop command_off_time is the longer one. Raise it when the status chatters or arrives late; above command_off_time it alone decides, after an ordinary stop as well."
    cxf: mismatchHeld.delayTime
  command_off_time:
    default: 60.0
    unit: s
    description: "How long the off command must have lasted before the rule judges. TRANSCRIBED from 36-2021 addendum u §5.22.5.2 (60 s). This is the coast-down allowance: COMMISSION IT above coast-down, proof drop-out and the host's delivery delay together. A fan that the sequence runs on purpose must stay on in the final command. Keep it at least as long as stop_mismatch_time."
    cxf: commandOffHeld.delayTime
energy_impact:
  affected_subsystem: "FCU fan motor, and any heating or cooling its air carries"
  savings_range: "100% of the FCU fan's electrical energy while it runs without a command"
  climate_sensitivity: both
  runtime_estimation: "measured fan kW × hours with yFault active, supplied by the host. Unwanted heating or cooling needs its own data and is not included"
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:0605134a355310ad40bffec69aee4477d37fc6c6e438883eb1f70cea77caff7d"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:bed49b2485f89349e1992acebb2958a1"
  mutants: { caught: 12, total: 12 }
---

## Description

This rule finds an FCU fan that runs although its final command is off. The motor uses
power for nothing, and the air may carry heating or cooling that the zone did not ask
for. FCU-0002 to FCU-0005, whose temperatures need the airflow, stay judged while this
alarm is active, because the fan usually runs. A proof that is stuck on is the
exception: they then judge still air. A technician who sees both alarms checks the proof
first. This rule names the mismatch, not its cause. FCU-0008 reports the other
direction, a fan that does not start.

## Detection Logic

```
command_off = NOT fan_cmd

yFault = ( fan_status AND command_off )   without a break for stop_mismatch_time
     AND command_off                      without a break for command_off_time
```

![FCU-0009 block graph](diagram.svg)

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

1. A local thermostat, a hand switch or a second controller owns the fan
2. Welded contactor, or a controller output that stays on
3. An off-delay or a safety interlock that runs the fan and that the command does not
   show
4. A proof that stays on: current, airflow, speed or rotation sensing, or an auxiliary
   contact
5. A long coast-down: `command_off_time` is shorter than the fan needs, and the alarm
   comes at every stop and clears by itself
6. Ventilation air that is ducted through the unit and passes the stopped fan or turns it,
   and so holds an airflow, speed or rotation proof on. Nothing is broken. Measure the
   motor current

## Energy Impact

EXCESS_CONSUMPTION, PROXY_ESTIMATION. An FCU fan that runs without a command wastes its
electricity for as long as the alarm is active: measured fan kW times those hours.
Unwanted heating or cooling may come on top; it needs its own data and is not part of
the estimate.

Confidence is MEDIUM because ventilation air that is ducted through the unit can hold an
airflow, speed or rotation proof on while the fan stands without power (diagnosis 6).

## Emissions Impact

Scope 2, PROXY_EMISSIONS: the measured fan kW, the hours with the alarm active and the
operating emissions factor that applies to them.

## Deviations

- **One of a pair.** The clause gives the two directions different times and alarm
  levels, and the library gives a rule one severity. The pair replaces one combined rule
  ([#209](https://github.com/jscott3201/open-control-library/issues/209));
  `retired-ids.json` maps the old id.
- **The clause fits an FCU directly.** The guideline has a section for fan coil units,
  written for units that recirculate room air. A unit that takes outdoor air of its own
  is a reading by analogy.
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
- **15 s and 60 s replace one adopted 60 s.** The earlier card said that no source gives
  a time for this fan. The clause does. A healthy stop slower than 60 s raises an alarm
  that clears by itself, and the vectors show it with a coast-down of 90 s.
- **The command is final and belongs to this fan.** An enable, a demand or a request to
  a group of units can disagree with the status while everything downstream works.
- **No suppression is encoded, and the coil rules stay judged.** The earlier card
  treated this direction in the same way: the fan usually runs, and what FCU-0002 to
  FCU-0005 then see is real. The price is a proof that is stuck on (cause 4), which two
  booleans do not show. While FCU-0008 alarms those rules are NO_EVAL.
- **No false or missed alarm rate is claimed.** The simulations at hand do not give both
  an independent final command and a field-like proof for this fan.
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

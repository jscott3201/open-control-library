---
schema: ocl/card/v1
kind: fault
derived_from: null
id: FPB-0008
name: Terminal fan runs without a command
equipment: fpb
status: verified
phase: 2
method: rule
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "ASHRAE Guideline 36-2021 addendum u, §5.7.6.3 and §5.8.6.3 (parallel fan-powered terminals with a constant or a variable volume fan), §5.9.6.3 and §5.10.6.3 (series terminals, the same two) — the terminal fan alarm: 15 s of status against command; the off side is judged once the fan has been commanded off for 60 s and is a Level 4 alarm"
  - "ASHRAE Guideline 36-2018 §5.1.6 — what proven means: the status point agrees with the state its command point set"
  - "LBNL FDD simulated FPU dataset, DOI 10.25984/1881324 — documented parallel and series terminals and a source for later validation, not evidence for the times"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [FPB-0007, FPB-0002, FPB-0003, FPB-0004]
playbooks: [proof-of-operation, fan-powered-terminal-faults]
operating_states: "series or parallel fan-powered terminal states in which the terminal fan is commanded off, and in which its final command and its own independent proof are authoritative"
preconditions: "Bind fan_cmd after the subtype's sequence, the fan delay, occupancy, the low-flow and heating logic and the normal interlocks. An off-delay that the command does not show reads as a run without a command. Bind fan_status to an independent proof of the same fan, never to an echo of the command. A series fan may run through all occupied hours, while a parallel fan may rightly stay off in many modes: the rule judges agreement, not the schedule. Exclude smoke and emergency modes, freeze and condensate protection, exercise, maintenance and approved local hand operation. command_off_time must exceed the fan's coast-down, the drop-out of the proof and the longest delay with which the host delivers the status. Both inputs must be fresh and aligned. Where one of these is not met the verdict is NO_EVAL, not healthy."
points:
  - Start_Stop_Command__Fan
  - Fan_On_Off_Status__Fan
outputs:
  - name: yFault
    description: True while the terminal fan is proven running against an off command, once the mismatch has lasted stop_mismatch_time and the off command has lasted command_off_time, each without a break
params:
  stop_mismatch_time:
    default: 15.0
    unit: s
    description: "How long the terminal fan may be proven running against an off command. TRANSCRIBED from 36-2021 addendum u §5.7.6.3 and its siblings (15 s). It decides when a fan starts by itself long after its stop; after an ordinary stop command_off_time is the longer one. Raise it when the status chatters or arrives late; above command_off_time it alone decides, after an ordinary stop as well."
    cxf: mismatchHeld.delayTime
  command_off_time:
    default: 60.0
    unit: s
    description: "How long the off command must have lasted before the rule judges. TRANSCRIBED from 36-2021 addendum u §5.7.6.3 and its siblings (60 s). This is the coast-down allowance: COMMISSION IT above coast-down, proof drop-out and the host's delivery delay together. Keep it at least as long as stop_mismatch_time."
    cxf: commandOffHeld.delayTime
energy_impact:
  affected_subsystem: "Terminal fan motor, and the air and heat it moves into the zone"
  savings_range: "100% of the terminal fan's electrical energy while it runs without a command"
  climate_sensitivity: both
  runtime_estimation: "measured terminal fan kW × hours with yFault active, supplied by the host. The effect on delivered heat and airflow is not included"
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:68d31d0bbda3f39e719bdfb6927f1e6626f45a7c23589a71384251c60d4e0db7"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:721af0ee0bbd1667ad2a3612a789b747"
  mutants: { caught: 12, total: 12 }
---

## Description

This rule finds a fan inside a series or parallel fan-powered terminal that runs
although its final command is off. One terminal fan is small, but a building has many,
and one that runs all night is seldom noticed from the zone temperature. FPB-0003,
FPB-0004 and FPB-0006, which need a proven fan, stay judged while this alarm is active,
because the fan usually runs. A proof that is stuck on is the exception: they then judge
still air. A technician who sees both alarms checks the proof first. This rule judges
only whether command and proof agree. It says nothing about when a series or a parallel
fan should run. FPB-0007 reports the other direction, a fan that does not start.

## Detection Logic

```
command_off = NOT fan_cmd

yFault = ( fan_status AND command_off )   without a break for stop_mismatch_time
     AND command_off                      without a break for command_off_time
```

![FPB-0008 block graph](diagram.svg)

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

1. Local hand operation, or a thermostat that owns the fan
2. Welded contactor, stuck fan relay or a controller output that stays on
3. An off-delay or an interlock of this subtype that the command does not show
4. A proof that stays on: current, airflow, pressure, speed or rotation sensing, or an
   auxiliary contact
5. The wrong terminal, or the air handler's fan, bound to one of the two points
6. A long coast-down: `command_off_time` is shorter than the fan needs, and the alarm
   comes at every stop and clears by itself
7. Primary air that passes through the stopped fan or turns it, and so holds an airflow or
   rotation proof on. Nothing is broken. Measure the motor current

## Energy Impact

EXCESS_CONSUMPTION, PROXY_ESTIMATION. A terminal fan that runs without a command wastes
its electricity for as long as the alarm is active: measured fan kW times those hours.
It may also move heat or primary air that the zone did not ask for. Two booleans cannot
price that part.

Confidence is MEDIUM because primary air can hold an airflow or rotation proof on while
the fan stands without power (diagnosis 7).

## Emissions Impact

Scope 2, PROXY_EMISSIONS: the measured fan kW, the hours with the alarm active and the
electricity factor that applies to them.

## Deviations

- **One of a pair.** The clause gives the two directions different times and alarm
  levels, and the library gives a rule one severity. The pair replaces one combined rule
  ([#209](https://github.com/jscott3201/open-control-library/issues/209));
  `retired-ids.json` maps the old id.
- **The clauses fit directly.** The guideline has a section for each of the four kinds
  of fan-powered terminal, parallel or series, constant or variable volume, and all four
  give the same alarm levels and waiting times. Nothing here is a reading by analogy.
- **Two of the four clauses tie the 15 s to a change of the command, and the rule does
  not.** Addendum u strikes the words that do so for the terminals with a constant
  volume fan (§5.7.6.3, §5.9.6.3) and leaves them for those with a variable volume fan
  (§5.8.6.3, §5.10.6.3). The strike-out shows on the page and not in extracted text.
  This rule follows the first two, so it also reports a fan that starts by itself long
  after its stop. The clauses for air handlers and fan coil units read like the first
  two.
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
  a time for this fan. The clauses do. A healthy stop slower than 60 s raises an alarm
  that clears by itself, and the vectors show it with a coast-down of 90 s.
- **The schedule of the subtype stays with the host.** The same graph is right for a
  series fan that runs all day and for a parallel fan that starts now and then, because
  it judges agreement and not when the command should be on.
- **No suppression is encoded, and the rules that need the fan stay judged.** The
  earlier card treated this direction in the same way: the fan usually runs, and what
  FPB-0003, FPB-0004 and FPB-0006 then see is real. The price is a proof that is stuck
  on (cause 4), which two booleans do not show. While FPB-0007 alarms those rules are
  NO_EVAL.
- **No false or missed alarm rate is claimed.** The LBNL simulation has not been
  replayed against this rule, and one modelled run signal cannot stand for both inputs.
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

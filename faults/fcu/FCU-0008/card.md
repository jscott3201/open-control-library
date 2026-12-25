---
schema: ocl/card/v1
kind: fault
derived_from: null
id: FCU-0008
name: FCU fan fails to start
equipment: fcu
status: verified
phase: 2
method: rule
severity: 1
category: PROTECTIVE
confidence: HIGH
estimation_method: QUALITATIVE_ONLY
source:
  - "ASHRAE Guideline 36-2021 addendum u, §5.22.5.2 — the supply fan alarm of a fan coil unit: 15 s of status against command; the on side is judged once the fan has been commanded on for 15 s and is a Level 2 alarm. The fan coil unit section itself came with 36-2018 addendum q, as §5.20"
  - "ASHRAE Guideline 36-2018 §5.1.6 — what proven means: the status point agrees with the state its command point set"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [FCU-0009, FCU-0001, FCU-0002, FCU-0003, FCU-0004, FCU-0005]
playbooks: [proof-of-operation, fcu-faults]
operating_states: "all states in which this FCU has an actively controlled fan that is commanded on, and in which its final fan command and its independent proof are authoritative"
preconditions: "The FCU must have a commanded fan; a passive or convection unit has none, and a host must not invent a pair for it. Bind fan_cmd to the final fan output after occupancy, mode, condensate, freeze and local interlock logic, not to the unit enable or the thermostat demand: those raise false alarms. Bind fan_status to an independent proof of the same fan (motor current, airflow, speed, rotation or auxiliary contact), never to an echo of the command, which hides every failed start. Exclude maintenance, exercise, condensate-alarm shutdown and freeze protection unless the final command shows them. For an ECM or a multi-speed fan the boolean proves only that the fan runs, not that it runs at the speed asked for. start_proof_time must exceed acceleration, the pickup of the proof and the longest delay with which the host delivers the status. Both inputs must be fresh and aligned. Where one of these is not met the verdict is NO_EVAL, not healthy."
points:
  - Start_Stop_Command__Fan
  - Fan_On_Off_Status__Fan
outputs:
  - name: yFault
    description: True while the fan coil unit fan has been commanded on without proof that it runs for start_proof_time without a break
params:
  start_proof_time:
    default: 15.0
    unit: s
    description: "How long the fan may be commanded on without proof. TRANSCRIBED from 36-2021 addendum u §5.22.5.2 (15 s), which suits a controller that reads the status on every scan. COMMISSION IT above the longest healthy start: device response, acceleration, proof pickup and the host's delivery delay together."
    cxf: startProof.delayTime
energy_impact:
  affected_subsystem: "Airflow to the zone that the FCU serves, and the coil rules that need the fan"
  savings_range: "none — a fan that does not start uses no power. The cost is comfort, and the coverage of the rules that need the fan"
  climate_sensitivity: neutral
  runtime_estimation: "none — QUALITATIVE_ONLY; the rule reads two booleans and there is no energy term"
emissions:
  scope: "N/A"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:0b7b85e7f01ecbf7cf0095a441c69ab90fe7e76a83eb9888bfe00cb4e61027f8"
  engine_version: "0.13.0"
  spec_id: "spec:fnv1a128:95361cb429a5d088b504db6d5ecb2e6a"
  mutants: { caught: 7, total: 7 }
---

## Description

This rule finds an FCU fan that was told to run and does not. The final command is on
and no independent proof comes, or the proof is lost during a run. The zone gets no
conditioned air, while the unit's own points may look normal. FCU-0002 to FCU-0005 lose
the airflow that their temperatures depend on, so the host reports NO_EVAL for them
while this alarm is active. The rule names the mismatch, not its cause. FCU-0009 reports
the other direction, a fan that runs without a command.

## Detection Logic

```
yFault = ( fan_cmd AND NOT fan_status )   without a break for start_proof_time
```

![FCU-0008 block graph](diagram.svg)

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

1. Failed motor, ECM or controller, tripped breaker or contactor, or output wiring
2. Seized fan wheel, or a failed belt, coupling or bearing
3. A condensate, freeze or local safety interlock that the command does not show
4. A bad proof: current, airflow, speed or rotation sensing, or an auxiliary contact
5. A local switch in OFF, or a thermostat that owns the fan
6. A slow start or a slow reading: `start_proof_time` is shorter than the fan needs, and
   the alarm comes at every start and clears by itself

## Energy Impact

None is claimed. A fan that does not start uses no power. The finding is about
availability, comfort and lost coverage of the coil rules, and two booleans cannot price
it.

## Emissions Impact

None is claimed. The scope is `N/A`: there is no emitting stream to attribute to a fan
that stands still.

## Deviations

- **One of a pair.** The clause gives the two directions different times and alarm
  levels, and the library gives a rule one severity. The pair replaces one combined rule
  ([#209](https://github.com/jscott3201/open-control-library/issues/209));
  `retired-ids.json` maps the old id.
- **The clause fits an FCU directly.** The guideline has a section for fan coil units,
  written for units that recirculate room air. A unit that takes outdoor air of its own
  is a reading by analogy.
- **One timer does the work of two.** The clause asks for a status that differs from the
  command for 15 s, and does not judge before the fan has been commanded on for 15 s. A
  mismatch of 15 s already contains 15 s of on command, so a second timer would never
  decide anything.
- **Severity 1 comes from the clause's alarm level.** The guideline gives this direction
  Level 2, and the library puts levels 1 and 2 at severity 1. The source level stands
  only in this text; a field for it is the subject of
  [#230](https://github.com/jscott3201/open-control-library/issues/230).
- **15 s replaces an adopted 60 s.** The earlier card said that no source gives a time
  for this fan. The clause does. A healthy start slower than 15 s raises an alarm that
  clears by itself, and the vectors show it with a proof after 45 s.
- **The command is final and belongs to this fan.** An enable, a demand or a request to
  a group of units can disagree with the status while everything downstream works. The
  vectors pin that false alarm.
- **The status is an independent proof.** An echo of the command hides every failed
  start. The type of proof decides whether electrical operation, rotation or delivery
  was shown.
- **The pair proves that the fan runs, not its speed.** A fan at the wrong stage needs
  speed or stage feedback and is outside this graph. The vectors pin the blind spot.
- **No suppression is encoded; the host reports NO_EVAL.** A failed start takes the
  ground from FCU-0002 to FCU-0005. While FCU-0009 alarms they are NO_EVAL as well.
- **No false or missed alarm rate is claimed.** The simulations at hand do not give both
  an independent final command and a field-like proof for this fan.
- **`delayOnInit = true`** (class default `false`). A rule loaded while a fan is
  starting serves the whole time instead of alarming on its first tick, and restarts and
  fan starts come together in the morning.
- **`g36: null`.** That field is for the numbered fault conditions of the guideline's
  fault detection routine. This is one of its equipment alarms, so the clause is cited
  in `source`.
- **The scenarios are the library's own.** The guideline publishes no test cases. Each
  expectation was worked out from the clause before the replay.

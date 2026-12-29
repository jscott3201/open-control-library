---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0041
name: Supply fan runs without a command
equipment: ahu
status: verified
phase: 2
method: rule
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "ASHRAE Guideline 36-2021 addendum u, §5.16.13.2 — the supply fan alarm of a multiple-zone VAV air handler: 15 s of status against command; the off side is judged once the fan has been commanded off for 60 s and is a Level 4 alarm. §5.17.3.2 (heating fan of a dual-fan dual-duct air handler) and §5.18.12.2 (single-zone VAV air handler) say the same"
  - "ASHRAE Guideline 36-2018 §5.1.6 — what proven means: the status point agrees with the state its command point set"
  - "points/ahu.points.json sf_cmd and sf_status — the command and status pair, with the note that sf_cmd is a run enable and not a speed reference"
  - "SYS-0008 — the fan energy estimate, rated power times the cube of speed along a fixed system curve"
  - "Buildings.Controls.OBC.CDL.Logical.Proof (Hu & Wetter, March 2023), read at engine pin e2ff2f8 — the packaged command and status check, deliberately not used; see Deviations"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [AHU-0040, AHU-0018, AHU-0026, SYS-0008, VFD-0001]
playbooks: [proof-of-operation, vfd-pump-faults]
operating_states: "all — judged in every hour and every mode in which the supply fan is commanded off. A fan that runs at 03:00 without a command is a finding"
preconditions: "Bind sf_cmd to the run enable that the BAS writes to the starter or drive, not to the speed reference (sf_speed carries that): a percentage written into a boolean is either always on or always off. Bind sf_status to an INDEPENDENT proof of operation, never to an echo of the command. The TYPE of status device decides what a proof means, and the rule cannot tell which device it reads. A CURRENT SWITCH proves that the motor draws current. A DIFFERENTIAL PRESSURE SWITCH across the fan proves that air moves, but wind or stack pressure through an open outdoor air damper can hold it true on a stopped fan, which reads here as a run without a command. The run feedback of a VFD may mean 'drive enabled', which some configurations report at zero speed. command_off_time must exceed the fan's coast-down, whatever backdraft the status device still sees, and the longest delay with which the host delivers the status. One instance per fan: a dual-fan or fan-array air handler needs one per bound pair. Both booleans must be fresh: a status held at its last value fakes a run or hides one, and the host then reports NO_EVAL. There is no evaluability output in the rule."
points:
  - Start_Stop_Command__Supply_Fan
  - Fan_On_Off_Status__Supply_Fan
outputs:
  - name: yFault
    description: True while the supply fan is proven running against an off command, once the mismatch has lasted stop_mismatch_time and the off command has lasted command_off_time, each without a break
params:
  stop_mismatch_time:
    default: 15.0
    unit: s
    description: "How long the fan may be proven running against an off command. TRANSCRIBED from 36-2021 addendum u §5.16.13.2 (15 s). It decides when a fan starts by itself long after its stop; after an ordinary stop command_off_time is the longer one. Raise it when the status chatters or arrives late; above command_off_time it alone decides, after an ordinary stop as well."
    cxf: mismatchHeld.delayTime
  command_off_time:
    default: 60.0
    unit: s
    description: "How long the off command must have lasted before the rule judges. TRANSCRIBED from 36-2021 addendum u §5.16.13.2 (60 s). This is the coast-down allowance: COMMISSION IT above the longest healthy coast-down, the drop-out of the status device and the host's delivery delay together. A large plenum wheel, or a DP switch behind a slow-closing outdoor air damper, needs more. Keep it at least as long as stop_mismatch_time."
    cxf: commandOffHeld.delayTime
energy_impact:
  affected_subsystem: "Supply fan motor, and the conditioning of the air it moves"
  savings_range: "100% of the supply fan's electrical energy while it runs without a command, plus the conditioning that this air carries"
  climate_sensitivity: both
  runtime_estimation: "waste_kw = metered fan power while yFault is active. Without a meter, sf_rated_kw × (sf_speed/100)³ — SYS-0008's form — is only an estimate: a cube of speed along a fixed system curve. The host supplies all terms: this rule reads two booleans and no nameplate, speed or power"
emissions:
  scope: "1|2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:a0c14a9a09cce3c4eb2eaaa5d70f32de31be531deab279c8a655081e1af68c0a"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:19ec74cc109d17a8751d69eb8624d612"
  mutants: { caught: 12, total: 12 }
---

## Description

This rule finds a supply fan that runs although nobody asked for it: the status proves
the fan on while the BAS commands it off. The usual causes are a switch left in HAND, a
welded contactor or a miswired output. The building pays for the fan and for the air it
moves, mostly at night and at weekends, and a fan that cannot be stopped from the BAS is
a safety finding as well. The rule cannot tell such a fan from one that stands still
under a status device that is stuck on. While this alarm is active, the host therefore
reports NO_EVAL for every rule that needs a running fan, as it does under AHU-0040,
which reports the other direction, a fan that does not start.

## Detection Logic

```
command_off = NOT sf_cmd

yFault = ( sf_status AND command_off )   without a break for stop_mismatch_time
     AND command_off                     without a break for command_off_time
```

![AHU-0041 block graph](diagram.svg)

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

1. **HOA switch in HAND** at the starter or the drive keypad, left after a service call.
   Common, and free to put right once found
2. **Welded starter contactor or stuck control relay.** The BAS cannot stop the fan at
   all
3. **Drive on a local reference or in a fault state that keeps it running**
4. **A second controller or a local timeclock** that writes the same output, or an
   output wired to a normally-closed contact
5. **Status device stuck on.** A DP switch that reads wind or stack draft through an
   open outdoor air damper, or a current switch clamped on the wrong conductor
6. **A long coast-down.** `command_off_time` is shorter than the wheel needs. The alarm
   then comes at every stop and clears by itself

## Energy Impact

EXCESS_CONSUMPTION, PROXY_ESTIMATION. The whole fan is waste
for as long as the alarm is active: take its metered power. Without a meter,
`waste_kw = sf_rated_kw × (sf_speed/100)³`, SYS-0008's formula, is only an estimate: a
cube of speed along a fixed system curve. A fan in HAND at the starter,
or in bypass, runs at full speed, so do not use
the speed the BAS commands. The conditioning of air that nobody scheduled comes on top
and is often the larger term after hours. PROXY, because the rule reads two booleans and
takes every term from the host.

Confidence is MEDIUM because wind or stack pressure through an open outdoor air damper
can hold a differential pressure switch on while the fan stands still (diagnosis 5).

## Emissions Impact

Scope 1 or 2, PROXY_EMISSIONS. The fan is electric, so its share is Scope 2 on a
marginal operating emissions rate. Where a fuel-fired plant heats the air that the fan
moves, the larger term is Scope 1 and belongs to the heating rules that see it. No range
is published: it depends on the size of the fan and on how long nobody read the alarm.

## Deviations

- **One of a pair.** The clause gives the two directions different times and alarm
  levels, and the library gives a rule one severity. The pair replaces one combined rule
  ([#209](https://github.com/jscott3201/open-control-library/issues/209));
  `retired-ids.json` maps the old id.
- **Which air handlers the clause covers.** The guideline prints it for a multiple-zone
  VAV air handler, the heating fan of a dual-fan dual-duct air handler and a single-zone
  VAV air handler. For any other air handler, such as a constant volume or a dedicated
  outdoor air unit, this rule is a reading by analogy.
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
- **The 60 s are the guideline's; the coast-down is commissioning advice.** A healthy
  stop slower than 60 s raises an alarm that clears by itself. The vectors show it with
  a coast-down of 90 s.
- **`CDL.Logical.Proof` is not used.** It has one time for both directions, where the
  clause gives this one a time of its own. Tried at e2ff2f8, it also raises both outputs
  on a chattering status and holds them until 60 s after command and status agree again.
- **No `adjudicates` and no `suppresses`.** The status is usually right and the command
  is the half that does not hold, so the point is not marked invalid: that would also
  silence AHU-0018 and SYS-0008, which judge the run itself. But the status can be the
  half that fails (cause 5), and two booleans do not say which it is. So the host gives
  NO_EVAL to the rules that need a running fan, in this direction as in the other. After
  hours AHU-0018 reports the same event with its own numbers.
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

Read this rule before trusting any fan-gated verdict on the same air handler. The
[proof-of-operation playbook](../../../playbooks/proof-of-operation.md) has the field
checks: the HOA switch, the contactor and the question of which switch proves the fan.

### Host requirements

Host obligations, not graph behaviour. Conformance cases are specified, not yet
implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169).

**Evidence.** Record the type of the proof device. Wind or stack pressure can hold a
pressure switch true on a stopped fan, and drive feedback may mean enabled at zero speed.
Commission `command_off_time` above the measured coast-down, at the recorded reading
interval. One instance per fan.

**State.** Stale or held booleans give NO_EVAL, and both timers start again on fresh
readings. Do not feed invalid samples. A new binding starts a new instance.

**Verdict.** The alarm says that the command and the proof disagree. It never names the
cause: switch, contactor, drive, second controller or the proof device itself.

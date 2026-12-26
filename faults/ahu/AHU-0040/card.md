---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0040
name: Supply fan fails to start
equipment: ahu
status: verified
phase: 2
method: rule
severity: 1
category: PROTECTIVE
confidence: HIGH
estimation_method: QUALITATIVE_ONLY
source:
  - "ASHRAE Guideline 36-2021 addendum u, §5.16.13.2 — the supply fan alarm of a multiple-zone VAV air handler: 15 s of status against command; the on side is judged once the fan has been commanded on for 15 s and is a Level 2 alarm. §5.17.3.2 (heating fan of a dual-fan dual-duct air handler) and §5.18.12.2 (single-zone VAV air handler) say the same"
  - "ASHRAE Guideline 36-2018 §5.1.6 — what proven means: the status point agrees with the state its command point set"
  - "points/ahu.points.json sf_cmd and sf_status — the command and status pair, with the note that sf_cmd is a run enable and not a speed reference"
  - "Buildings.Controls.OBC.CDL.Logical.Proof (Hu & Wetter, March 2023), read at engine pin e2ff2f8 — the packaged command and status check, deliberately not used; see Deviations"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [AHU-0041, SYS-0008, VFD-0001]
playbooks: [proof-of-operation, vfd-pump-faults]
operating_states: "all — judged in every hour and every mode in which the supply fan is commanded on"
preconditions: "Bind sf_cmd to the run enable that the BAS writes to the starter or drive, not to the speed reference (sf_speed carries that): a percentage written into a boolean is either always on or always off. Bind sf_status to an INDEPENDENT proof of operation. With a starter auxiliary contact or a software echo of the command the two inputs are one input, and the rule can never fire while the card looks healthy. The TYPE of status device decides what a proof means, and the rule cannot tell which device it reads. A CURRENT SWITCH proves that the motor draws current: a broken belt or a sheared coupling is caught only where its trip point was set in the field above that motor's measured no-load current. A DIFFERENTIAL PRESSURE SWITCH across the fan proves that air moves, and catches the broken belt directly. The run feedback of a VFD may mean 'drive enabled', which some configurations report at zero speed. start_proof_time must exceed the drive's acceleration ramp, the response of the status device and the longest delay with which the host delivers the status. One instance per fan: a dual-fan or fan-array air handler needs one per bound pair. Both booleans must be fresh: a status held at its last value fakes a failed start or hides one, and the host then reports NO_EVAL. There is no evaluability output in the rule."
points:
  - Start_Stop_Command__Supply_Fan
  - Fan_On_Off_Status__Supply_Fan
outputs:
  - name: yFault
    description: True while the supply fan has been commanded on without proof that it runs for start_proof_time without a break
params:
  start_proof_time:
    default: 15.0
    unit: s
    description: "How long the fan may be commanded on without proof. TRANSCRIBED from 36-2021 addendum u §5.16.13.2 (15 s), which suits a controller that reads the status on every scan from a fan that proves quickly. COMMISSION IT above the longest healthy start: acceleration, the response of the status device and the host's delivery delay together. A belt-drive fan on a 30–60 s ramp alarms on every start at 15 s; as a starting point use 60 s for a direct drive across the line and 120 s for a belt drive on a VFD."
    cxf: startProof.delayTime
energy_impact:
  affected_subsystem: "Air delivery of the air handler, and the fan-on condition that most other AHU rules stand on"
  savings_range: "none — a fan that does not start uses no power. The cost is the space that is not served, and the coverage lost while the fan-on gate is wrong"
  climate_sensitivity: neutral
  runtime_estimation: "none — QUALITATIVE_ONLY; the rule reads two booleans and there is no energy term"
emissions:
  scope: "N/A"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:76ad47cc8e202f342e79e217b2e36251bca16e96e63240afb3e7a3ccb76528a2"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:6ef847fbf7c4f7c0c5edbd160807a6b4"
  mutants: { caught: 7, total: 7 }
---

## Description

Almost every AHU rule in this library opens with "while the supply fan is running". This
rule checks the start behind that sentence. It compares the run command that the BAS
writes with the status that the field reports, and alarms when the fan is commanded on
and nothing proves that it runs: a broken belt, a tripped overload, a faulted drive, an
open disconnect. The trend log looks scheduled and the air handler moves no air. While
this alarm is active, a rule that needs a running fan has nothing to stand on, and the
host reports NO_EVAL for it. AHU-0041 reports the other direction, a fan that runs
without a command.

## Detection Logic

```
yFault = ( sf_cmd AND NOT sf_status )   without a break for start_proof_time
```

![AHU-0040 block graph](diagram.svg)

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

1. **Broken belt or sheared coupling.** The motor turns and no air moves. A DP switch
   shows it; a current switch only if its trip point is above the motor's no-load
   current
2. **Tripped motor overload or a starter that dropped out.** Easy to confirm at the
   starter door
3. **VFD in LOCAL or HAND at the keypad, or faulted.** Overcurrent, phase loss, DC bus,
   or a drive in its fault state. The BAS output is right and nothing downstream listens
4. **Open disconnect, blown fuse or phase loss.** Often a lockout left in place after
   service
5. **A hard-wired safety in the start circuit.** Smoke detector, freezestat or high
   static pressure cutout. The sequence works as designed: check the safeties before the
   fan
6. **The status device itself.** A failed current switch, a DP switch with plugged or
   loose tubing, or a trip point above the real signal. The rule cannot tell that from a
   stopped fan
7. **Wiring.** The output or the status input landed on the wrong terminal
8. **A slow start or a slow reading.** `start_proof_time` is shorter than the ramp or
   the poll. The alarm then comes at every start and clears by itself

## Energy Impact

None is claimed. A fan that does not start uses no power. What it costs is comfort and
ventilation in the spaces it serves, and the coverage of every rule that needs a running
fan and quietly stops meaning anything. The rule reads two booleans and cannot price
either.

## Emissions Impact

None is claimed. The scope is `N/A`: there is no emitting stream to attribute to a fan
that stands still.

## Deviations

- **One of a pair.** The clause gives the two directions different times and alarm
  levels, and the library gives a rule one severity. The pair replaces one combined rule
  ([#209](https://github.com/jscott3201/open-control-library/issues/209));
  `retired-ids.json` maps the old id.
- **Which air handlers the clause covers.** The guideline prints it for a multiple-zone
  VAV air handler, the heating fan of a dual-fan dual-duct air handler and a single-zone
  VAV air handler. For any other air handler, such as a constant volume or a dedicated
  outdoor air unit, this rule is a reading by analogy.
- **One timer does the work of two.** The clause asks for a status that differs from the
  command for 15 s, and does not judge before the fan has been commanded on for 15 s. A
  mismatch of 15 s already contains 15 s of on command, so a second timer would never
  decide anything.
- **Severity 1 comes from the clause's alarm level.** The guideline gives this direction
  Level 2, and the library puts levels 1 and 2 at severity 1. The source level stands
  only in this text; a field for it is the subject of
  [#230](https://github.com/jscott3201/open-control-library/issues/230).
- **The 15 s are the guideline's; device times are commissioning advice.** A healthy
  start slower than 15 s raises an alarm that clears by itself. The vectors show it with
  a proof after 45 s.
- **`CDL.Logical.Proof` is not used.** Tried at e2ff2f8, it alarms on the tick on which
  the command comes on while the status is steadily off, with a `feedbackDelay` of 120 s
  and of 600 s alike, so every morning start would alarm. It also raises both outputs on
  a chattering status and holds them until 60 s after the two agree again.
- **No `adjudicates` and no `suppresses`.** The status usually tells the truth here: the
  fan really stands still, so the point is not invalid. This rule names the cause of
  what a fan-gated rule sees, and the host gives those rules NO_EVAL, as it does while
  AHU-0041 alarms. Only one of the causes above accuses the status device.
- **`delayOnInit = true`** (class default `false`). A rule loaded while a fan is
  starting serves the whole time instead of alarming on its first tick, and restarts and
  fan starts come together in the morning.
- **`g36: null`.** That field is for the numbered fault conditions of the guideline's
  fault detection routine. This is one of its equipment alarms, so the clause is cited
  in `source`.
- **The scenarios are the library's own.** The guideline publishes no test cases. Each
  expectation was worked out from the clause before the replay.

## Notes

Read this rule before trusting any fan-gated verdict on the same air handler. The
[proof-of-operation playbook](../../../playbooks/proof-of-operation.md) has the field
checks: the overload, the belt and the question of which switch proves the fan.

### Host requirements

Host obligations, not graph behaviour. Conformance cases are specified, not yet
implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169).

**Evidence.** Record the type and the trip point of the proof device. A current switch
trips above the measured no-load current, or it does not see a broken belt. Commission
`start_proof_time` above the measured start, ramp and device response together, at the
recorded reading interval. One instance per fan.

**State.** Stale or held booleans give NO_EVAL, and the timer starts again on fresh
readings. Do not feed invalid samples. A new binding starts a new instance.

**Verdict.** The alarm says that the command and the proof disagree. It never names the
failed part: belt, overload, drive, contactor or the proof device itself.

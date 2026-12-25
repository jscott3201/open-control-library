---
schema: ocl/card/v1
kind: fault
derived_from: null
id: FPB-0007
name: Terminal fan fails to start
equipment: fpb
status: verified
phase: 2
method: rule
severity: 1
category: PROTECTIVE
confidence: HIGH
estimation_method: QUALITATIVE_ONLY
source:
  - "ASHRAE Guideline 36-2021 addendum u, §5.7.6.3 and §5.8.6.3 (parallel fan-powered terminals with a constant or a variable volume fan), §5.9.6.3 and §5.10.6.3 (series terminals, the same two) — the terminal fan alarm: 15 s of status against command; the on side is judged once the fan has been commanded on for 15 s and is a Level 2 alarm"
  - "ASHRAE Guideline 36-2018 §5.1.6 — what proven means: the status point agrees with the state its command point set"
  - "LBNL FDD simulated FPU dataset, DOI 10.25984/1881324 — documented parallel and series terminals and a source for later validation, not evidence for the time"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [FPB-0008, FPB-0002, FPB-0003, FPB-0004]
playbooks: [proof-of-operation, fan-powered-terminal-faults]
operating_states: "series or parallel fan-powered terminal states in which the terminal fan is commanded on, and in which its final command and its own independent proof are authoritative"
preconditions: "Bind fan_cmd after the subtype's sequence, the fan delay, occupancy, the low-flow and heating logic and the normal interlocks. An enable ahead of them raises false alarms. Bind fan_status to an independent proof of the same fan; an echo of the command hides every failed start. A series fan may run through all occupied hours, while a parallel fan may rightly stay off in many modes: the rule judges agreement, not the schedule. Exclude smoke and emergency modes, freeze and condensate protection, exercise, maintenance, and any intended fan delay that the final command does not show. start_proof_time must exceed the fan's start, the pickup of the proof and the longest delay with which the host delivers the status. Both inputs must be fresh and aligned. Where one of these is not met the verdict is NO_EVAL, not healthy."
points:
  - Start_Stop_Command__Fan
  - Fan_On_Off_Status__Fan
outputs:
  - name: yFault
    description: True while the terminal fan has been commanded on without proof that it runs for start_proof_time without a break
params:
  start_proof_time:
    default: 15.0
    unit: s
    description: "How long the terminal fan may be commanded on without proof. TRANSCRIBED from 36-2021 addendum u §5.7.6.3 and its siblings (15 s), which suits a controller that reads the status on every scan. COMMISSION IT above the longest healthy start: fan response, proof pickup and the host's delivery delay together."
    cxf: startProof.delayTime
energy_impact:
  affected_subsystem: "Airflow and heat of the zone behind the terminal, and the FPB rules that need the fan"
  savings_range: "none — a fan that does not start uses no power. The cost is the zone's airflow and heat, and the coverage of the rules that need the fan"
  climate_sensitivity: neutral
  runtime_estimation: "none — QUALITATIVE_ONLY; the rule reads two booleans and there is no energy term"
emissions:
  scope: "N/A"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:544918817ef334c453515786d4819bf25e4730078051ea4da57bda915832ee19"
  engine_version: "0.13.0"
  spec_id: "spec:fnv1a128:ef553a330bbbe52994cdbb91fc6cfc3c"
  mutants: { caught: 7, total: 7 }
---

## Description

This rule finds a fan inside a series or parallel fan-powered terminal that was told to
run and does not. The final command is on and no independent proof comes, or the proof
is lost during a run. The zone then gets less air or less heat than its controller
believes, and FPB-0003, FPB-0004 and FPB-0006, which need a proven fan, have nothing to
judge: the host reports NO_EVAL for them while this alarm is active. The rule judges
only whether command and proof agree. It says nothing about when a series or a parallel
fan should run. FPB-0008 reports the other direction, a fan that runs without a command.

## Detection Logic

```
yFault = ( fan_cmd AND NOT fan_status )   without a break for start_proof_time
```

![FPB-0007 block graph](diagram.svg)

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

1. Failed motor, ECM, contactor or controller output, or a tripped breaker
2. Seized wheel, failed bearing, belt or coupling, or a stuck fan relay
3. An interlock of this subtype that the command does not show, such as an intended fan
   delay
4. A bad proof: current, airflow, pressure, speed or rotation sensing, or an auxiliary
   contact
5. The wrong terminal, or the air handler's fan, bound to one of the two points
6. A slow start or a slow reading: `start_proof_time` is shorter than the fan needs, and
   the alarm comes at every start and clears by itself

## Energy Impact

None is claimed. A fan that does not start uses no power. The finding is about comfort
and availability: the zone gets less air or heat than its controller believes. Two
booleans cannot price that, nor its effect on the plant.

## Emissions Impact

None is claimed. The scope is `N/A`: there is no emitting stream to attribute to a fan
that stands still.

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
  This rule follows the first two, so it also reports a proof that is lost long after
  the start. The clauses for air handlers and fan coil units read like the first two.
- **One timer does the work of two.** The clause asks for a status that differs from the
  command for 15 s, and does not judge before the fan has been commanded on for 15 s. A
  mismatch of 15 s already contains 15 s of on command, so a second timer would never
  decide anything.
- **Severity 1 comes from the clause's alarm level.** The guideline gives this direction
  Level 2, and the library puts levels 1 and 2 at severity 1. The source level stands
  only in this text; a field for it is the subject of
  [#230](https://github.com/jscott3201/open-control-library/issues/230).
- **15 s replaces an adopted 60 s.** The earlier card said that no source gives a time
  for this fan. The clauses do. A healthy start slower than 15 s raises an alarm that
  clears by itself, and the vectors show it with a proof after 45 s.
- **The schedule of the subtype stays with the host.** The same graph is right for a
  series fan that runs all day and for a parallel fan that starts now and then, because
  it judges agreement and not when the command should be on.
- **A final command and an independent proof are required.** An enable ahead of the
  sequence raises false alarms, and an echo of the command hides every failed start. The
  vectors pin both.
- **No suppression is encoded; the host reports NO_EVAL.** A failed start takes the
  ground from the rules that need the fan. FPB-0003, FPB-0004 and FPB-0006 read the
  proof themselves and stay silent, which must not be read as healthy. While FPB-0008
  alarms they are NO_EVAL as well.
- **No false or missed alarm rate is claimed.** The LBNL simulation has not been
  replayed against this rule, and one modelled run signal cannot stand for both inputs.
- **`delayOnInit = true`** (class default `false`). A rule loaded while a fan is
  starting serves the whole time instead of alarming on its first tick, and restarts and
  fan starts come together in the morning.
- **`g36: null`.** That field is for the numbered fault conditions of the guideline's
  fault detection routine. This is one of its equipment alarms, so the clause is cited
  in `source`.
- **The scenarios are the library's own.** The guideline publishes no test cases. Each
  expectation was worked out from the clause before the replay.

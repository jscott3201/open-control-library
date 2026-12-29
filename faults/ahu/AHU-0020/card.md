---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0020
name: Stuck or failed actuator
equipment: ahu
status: verified
phase: 1
method: rule
severity: 2
category: CRITICAL_WASTE
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §9, AHU-0020"
  - "PNNL retuning"
  - "Bie et al. 2025"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [AHU-0014, AHU-0015]
playbooks: [stuck-actuator]
operating_states: all
preconditions: "Both the command and the position feedback must be available and bound to the same physical device — a feedback point wired to a different actuator than the command produces a permanent false alarm. When the feedback point is absent, stale, or its device pairing is unverified, the verdict is NO_EVAL, not healthy."
points:
  - Position_Command__subject
  - Position_Sensor__subject
outputs:
  - name: yFault
    description: True while command and position feedback have differed by more than position_error_threshold continuously for stuck_duration plus alarm_delay
params:
  position_error_threshold:
    default: 10.0
    unit: "%"
    description: Command-vs-position delta above which the actuator counts as not tracking
    cxf: errBig.t
  stuck_duration:
    default: 1800.0
    unit: s
    description: How long the delta must persist before the actuator is judged stuck (30 min)
    cxf: stuck.delayTime
  alarm_delay:
    default: 300.0
    unit: s
    description: Additional debounce held after stuck_duration before the alarm asserts (5 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: The subsystem the stuck device serves — ventilation for a damper, coil thermal energy for a valve
  savings_range: 5-20% of the affected subsystem's energy, depending on the position the actuator is stuck in
  climate_sensitivity: depends on the stuck device — heating-dominant for a stuck heating valve, both directions for a stuck OA damper
  runtime_estimation: "stuck valve: the AHU-0014/AHU-0015 inactive-coil formulas (waste_kw from the coil ΔT across the stuck valve); stuck damper: the AHU-0026 command-based outdoor-air estimate adapted to measured position, waste_kw = (actuator_pos/100) × design_oa_flow × cp × |OAT − RAT|"
emissions:
  scope: "1|2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:d85c7942d00737d3337b7f7e6173362b4fbe15132d84e10604532ca1ea5e135d"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:abc3670c747f9aef6d8a23f5be185759"
  mutants: { caught: 4, total: 4 }
---

## Description

An actuator's command and its measured position disagree by more than the
tracking allowance and stay disagreed for half an hour. Whatever the sequence
told the device to do, it is not doing: the linkage has come off, the motor has
failed, the stem is seized in scale or debris, or the control signal never
reaches the actuator at all. This is the chapter's one template rule —
`actuator_cmd` and `actuator_pos` are a command/feedback pair the host binds per
actuated device, so a typical AHU carries three instances (outdoor air damper,
heating valve, cooling valve). Severity 2 because a stuck actuator defeats
whatever sequence commands it. The rules that read temperatures show the symptom. A
cooling valve stuck open shows in AHU-0014 and a heating valve stuck open in AHU-0015,
but only while the other coil is idle or with sensors around that coil; otherwise
stroke the valve. An outdoor air damper stuck open shows in AHU-0021, and in AHU-0030
while the unit heats. One stuck shut shows in AHU-0010, while the unit cools with the
damper commanded to 100%. When one of them fires alongside this rule on the same
device, this one is naming the cause. AHU-0016, AHU-0017 and AHU-0025 read commands,
so a stuck valve or damper does not raise them by itself.

## Detection Logic

```
yFault = |actuator_cmd − actuator_pos| > position_error_threshold
         sustained continuously for stuck_duration,
         then held for a further alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0020 block graph](diagram.svg)

`err` takes the signed difference and `absErr` strips the sign, so the test is
direction-blind: an actuator that will not open, one that will not close, and a
reverse-wired feedback reporting 80% against a 20% command all trip the same
threshold. `errBig` compares strictly, so a delta sitting exactly on 10% reads
healthy — the threshold is a tracking allowance, and an actuator at the edge of it
is within spec. The two timers chain rather than merge: `stuck` requires 30 minutes
of continuous mistracking, well beyond the 300 s stroke lag staged in the vectors,
and `persist` adds the reference's 5-minute debounce on top, putting the earliest
alarm at 2100 s under continuous mistracking. Either timer resets the moment
feedback comes back inside the allowance, so recovery is immediate. `delayOnInit =
true` starts both delays afresh at a controller restart.

## Possible Diagnoses

1. Actuator mechanical failure — motor, gear train, or spring return
2. Actuator linkage disconnected (the most common finding, and the cheapest fix)
3. Incorrect wiring — command and feedback bound to different devices
4. Valve or damper seized by corrosion or debris
5. Control signal not reaching the actuator (broken wire, blown fuse, failed
   pneumatic transducer)

## Energy Impact

CRITICAL_WASTE, MEDIUM confidence, PROXY_ESTIMATION. The waste depends on which
actuator is stuck and where it stopped: a heating valve stuck at 40% burns fuel
year-round; stuck closed it costs nothing in energy and shows up as a comfort
complaint. Estimating the loss means falling back on the affected subsystem's
formula — AHU-0014/AHU-0015 for a coil valve, the AHU-0026 estimate for an OA
damper, using measured position in place of command, which is why this card is
PROXY_ESTIMATION. The damper estimate further assumes flow scales with position. Use
design mass flow with specific heat, or volume flow with density times specific
heat. Repairing a stuck actuator returns 5–20% of the affected subsystem's energy
(PNNL retuning measures EEM-03 for leaking coil valves, EEM-06 for OA damper
faults). Climate sensitivity follows the device.

## Emissions Impact

PROXY_EMISSIONS, MEDIUM confidence; typical 200–2,000 kg CO₂e/yr, the wide band
reflecting the same device dependence as the energy estimate. Scope is recorded
as `1|2` because it follows the affected subsystem rather than the fault: a
stuck heating valve wastes on-site combustion (scope 1), a stuck cooling valve
or a damper feeding the chiller outdoor air wastes purchased electricity
(scope 2), and a stuck OA damper in a gas-heated building can do both across a
year. Hosts should attribute against the subsystem the bound device serves, not
against this rule. Avoided-emissions basis: MOER.

## Deviations

- NO_EVAL is a host precondition, not an output. The reference's data-absence
  case (command 50%, feedback missing) is not representable in a status-blind
  block graph — nothing here distinguishes "no feedback" from "feedback reads
  0", and an unbound point held at 0 against a 50% command alarms in 35 minutes.
  The host must confirm both points are present, fresh, and bound to the same
  device before interpreting `yFault`.
- `actuator_cmd` and `actuator_pos` label `Position_Command__subject` and
  `Position_Sensor__subject`. Bind both to the same actuator. The host selects
  the device-specific classes (for example, `Damper_Position_Command` or
  `Valve_Position_Command`); the graph alone cannot identify the device.
- `stuck_duration` and `alarm_delay` stay separate timers rather than one 2100 s
  `TrueDelay`, because the reference tunes them separately and they answer
  different questions: when an actuator counts as stuck, versus how much
  alarm-noise suppression the site wants on top.
- `errBig` uses `GreaterThreshold` (`u > t`), so a 10.0% delta is healthy and
  10.1% is not; the reference writes `> threshold`.
- `absErr` implements the reference's `|actuator_cmd − actuator_pos|` literally,
  so over-travel and reversed feedback wiring alarm on the same schedule as a
  jam — diagnosis 3 depends on it.
- The reference tags this fault for AHU, RTU, VAV, and FCU. This is the
  AHU-family instance; the other families reuse the block graph unchanged, since
  the template points carry no equipment-specific semantics.
- `delayOnInit = true` on both timers (Modelica/CDL default is `false`), the
  library's standing choice: an actuator already mistracking at load waits out
  the full 35 minutes rather than alarming after a controller restart.

## Notes

Deploy the three AHU instances together — the diagnosis often depends on which
one fired. Sites without position feedback on an actuator simply do not
instantiate the rule there; there is no degraded mode.

Remote fixes are limited to releasing overrides and checking for demand-limiting
that clamps the command range (playbook `stuck-actuator`, Step 2 "Remote
check (limited options)"). Everything else is on-site: $0–$50 to reconnect a linkage,
$200–$800 for an actuator, $500–$2,000 for a seized valve body. After the repair, stroke
the device 0 → 100 → 0 and confirm feedback tracks within 5%.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
command/feedback identity; feedback held at zero; repair rebinding.

**Evidence.** The binding record pairs command and feedback to the same
physical device; missing feedback is never a 0 position. This pair is the
independent position evidence device claims on AHU-0017/0025/0026 rely on.

**State.** Eligibility loss (gate or invalid/stale samples)
withholds the verdict and discards persistence; the full delay re-runs on
resumption. Rebinding starts a new instance; state is never carried across.

**Verdict.** Unverified pairing or absent/stale feedback → NO_EVAL, not a stuck
finding.

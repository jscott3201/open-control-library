---
schema: ocl/card/v1
kind: fault
derived_from: null
id: VFD-0003
name: At maximum speed with load unsatisfied
equipment: vfd
status: verified
phase: 2
method: rule
severity: 3
category: COMFORT_ENERGY
confidence: MEDIUM
estimation_method: QUALITATIVE_ONLY
source:
  - "PNNL Variable Speed Drives O&M Best Practice — output frequency/speed and the controlled process variable are core drive operating evidence; manufacturer and application limits remain site-specific"
  - "NIST, Automatically Detecting Faulty Regulation in HVAC Controls (2013) — generic failure-to-regulate and actuator-limit fault classes"
  - "Library-authored high-limit complement to VFD-0002, reusing its assembled speed boundary, symmetric process-error test, and 900 s persistence convention"
g36: null
clusters: []
suppresses: []
suppressed_by: [VFD-0001, VFD-0005]
related: [VFD-0002, VFD-0004]
playbooks: [vfd-pump-faults]
operating_states: "drive enabled, under remote automatic process control, and not intentionally capacity-limited"
preconditions: "The final drive enable and active-loop states are host gates; a stopped drive is NO_EVAL, not healthy. The drive must be accepting remote automatic control, with approved hand/bypass, commissioning, smoke/purge, lead/lag transition, and functional-test intervals excluded. VFD-0005 suppresses this rule only while it is active itself. In an approved bypass VFD-0005 is NO_EVAL and suppresses nothing, so this precondition is what keeps the rule quiet. After a suppression and after every other gate the rule starts fresh. vfd_speed must be trustworthy normalized feedback; VFD-0001 suppresses this rule during command/feedback tracking failure. The host must exclude intentional torque, current, safety, demand, or equipment-capacity limits. Where the highest output of the loop is limited to less than 100% for good, the site sets max_speed to it. At a limit of 97% or less the rule otherwise stays quiet, however far the loop is from its setpoint. A maximum that is set only in the drive holds the speed below its command. Where it lies further below the highest output of the loop than speed_error_threshold of VFD-0001 (5 points by default), VFD-0001 reports it, and it is not entered here. A closer one is entered as max_speed, like a limit of the loop, because VFD-0001 does not see it: that is 95 to 97% with the defaults and a loop that goes to 100%. vfd_process_value and vfd_process_sp must be the same loop in the same units, the setpoint must be settled for that loop's time constant, and pv_error_threshold must be configured in those units. When any gate is unmet the verdict is NO_EVAL, not healthy."
points:
  - Motor_Speed_Sensor
  - Sensor__process
  - Setpoint__process
outputs:
  - name: yFault
    description: True while speed is strictly above max_speed minus speed_tolerance and either directional process error has persisted for sustained_duration
  - name: yProcessHigh
    description: Immediate raw diagnostic; true when process value is more than pv_error_threshold above setpoint, whether or not speed is at maximum
  - name: yProcessLow
    description: Immediate raw diagnostic; true when process value is more than pv_error_threshold below setpoint, whether or not speed is at maximum
params:
  max_speed:
    default: 100.0
    unit: "%"
    description: "ADOPTED_TUNABLE: normalized maximum-speed reference. Configure to the highest output of the loop when it is not 100%. A maximum that is set only in the drive is entered here if it lies no further below that output than speed_error_threshold of VFD-0001 (5 points by default). One that lies further below is VFD-0001's."
    cxf: maxSpd.k
  speed_tolerance:
    default: 3.0
    unit: "%"
    description: "LIBRARY_PRECEDENT: margin below maximum that still counts as pinned at the high limit; inherited from VFD-0002's assembled limit shape."
    cxf: tol.k
  pv_error_threshold:
    default: 10.0
    unit: "1"
    description: "NO_PORTABLE_DEFAULT: absolute directional error in the bound loop's own units. The executable 10.0 is a placeholder; deployment is blocked until it is set for that loop."
    cxf: [processHigh.t, processLow.t]
  sustained_duration:
    default: 900.0
    unit: s
    description: "LIBRARY_PRECEDENT: continuous high-limit and process-error conjunction required before alarm (15 min), reused from VFD-0002."
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: VFD-driven fan, pump, or other regulated equipment at its high-speed limit
  savings_range: Context-dependent; may indicate obstruction, undersizing, a maximum set too low, sensor error, or reversed control action
  climate_sensitivity: neutral
  runtime_estimation: "Qualitative only. The rule identifies saturation hours but has no power, flow, load, or equipment curve from which to calculate avoided energy."
emissions:
  scope: "2"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:0389f92ef0235e50b9725783206af2596b330dfd08c4030124865385951c4c6f"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:5d78e89186c52ae15d3e3c9a884e0a13"
  mutants: { caught: 3, total: 3 }
---

## Description

A process loop has spent its last increment of actuator authority: the drive is
near its configured maximum, yet the quantity it regulates remains materially
away from setpoint. That signature does not identify one component. It can mean
an obstructed air or water path, undersized equipment, a bad process sensor, an
incorrect control direction, or a maximum that was commissioned too low. A drive
that current or torque protection holds at 85% does not reach `speed_ceiling`, so it
is not found here: its speed is below its command, and that is VFD-0001. What
it does identify is the useful decision boundary: more ordinary loop output is
no longer available, so waiting for the controller to recover is not a fix.

## Detection Logic

```text
speed_ceiling = max_speed - speed_tolerance
at_max        = vfd_speed > speed_ceiling
process_high  = vfd_process_value - vfd_process_sp > pv_error_threshold
process_low   = vfd_process_sp - vfd_process_value > pv_error_threshold

yProcessHigh = process_high
yProcessLow  = process_low
yFault       = TrueDelay(at_max AND (process_high OR process_low),
                         sustained_duration)
```

Block graph (`graph.cxf.jsonld`):

![VFD-0003 block graph](diagram.svg)

The high and low branches are separate rather than an absolute-value block so
the graph can expose the error direction without pretending to know the loop's
control sign. They are mutually exclusive at a positive threshold and remain
raw: either may be true while the drive is at mid-speed. Only their OR is gated
by `atMax` and delayed. Any release of the speed or process branch clears the
fault and resets the complete 900-second timer.

## Possible Diagnoses

1. Air- or water-side obstruction: dirty filter/coil, closed damper or valve,
   blocked strainer, or restricted duct/pipe.
2. Equipment or distribution system undersized for the present load.
3. Mechanical degradation in the driven equipment, belt, coupling, or impeller.
4. Process sensor stuck, or reading on the side that asks for more speed,
   setpoint/unit mismatch, reversed control action, or an output overridden to its
   maximum.
5. Highest output of the loop set too low, where `max_speed` is set to the same
   limit, or a setpoint that the equipment was not selected for.

Not found here: a drive that a current, torque or thermal limit, or a maximum set in
the drive, holds more than 5 points below its command (VFD-0001). No drive rule
reports two cases. One is a limit of the loop's output at 97% or less, or a maximum
in the drive at 95 to 97%, that the site has not entered as `max_speed`. The other is
a current, torque or thermal limit that holds the speed at 95 to 97%. These figures
are those of the defaults.

## Energy Impact

COMFORT_ENERGY, MEDIUM confidence, QUALITATIVE_ONLY. A saturated drive can spend
long periods near its largest electrical draw without meeting demand, but the
three inputs cannot distinguish useful peak-load operation from wasted work
behind an obstruction. Use the playbook to establish the cause before applying
fan/pump laws or claiming savings.

## Emissions Impact

Scope 2, qualitative. VFD-driven equipment is electric; any avoidable high-speed
runtime becomes purchased-electricity emissions. No avoided-emissions number is
defensible without measured power and a diagnosed correction.

## Deviations

- **This is a library-authored high-limit complement, not a transcribed PNNL or
  NIST equation.** Those sources support monitoring drive output and regulated
  process behavior; the exact 100%, 3-point, 10-unit, and 900-second choices are
  classified above rather than presented as published universal limits.
- **`pv_error_threshold` has no portable default.** The shipped 10.0 exists so
  the CXF graph is executable. A deployment that has not replaced it in the
  same units as the bound PV/setpoint is invalid.
- **Both comparisons are strict.** Exactly 97% is clear at the defaults and
  exactly +/-10 loop units leaves both direction flags false. The vectors pin
  every boundary from both sides.
- **Direction does not imply underdelivery.** `yProcessHigh` can be the bad side
  of one loop and the desired response of another. It is a diagnostic sign,
  not a cause label.
- **Two rules suppress this one.** While VFD-0005 is active, a local/hand or
  bypassed drive invalidates the automatic-loop saturation inference; VFD-0001
  does the same when feedback cannot establish where the drive actually is.
  Suppression must be instance-scoped to the same physical drive. In an approved
  bypass VFD-0005 is NO_EVAL, and the preconditions keep this rule quiet.
- **The graph has no enable input.** A stopped drive produces a raw process
  direction but cannot satisfy `at_max`; the host still reports NO_EVAL because
  the operating premise is absent.
- `persist.delayOnInit = true`, so a violation present at engine start waits the
  full 15 minutes.
- No simulation validation is claimed. The current harness has no actual drive
  feedback paired with that same loop's PV and setpoint; joining the pump-flow
  proxy to boiler temperature would be cross-loop fabrication.

## Notes

Read the sign before visiting the field, then read the loop definition. A high
PV at maximum speed may be correct action for a reverse-acting loop, evidence of
overdelivery, or proof that the drive limit is unrelated to the bound process.
The generic rule deliberately stops at that boundary. Resolve VFD-0005 and
VFD-0001 first, verify loop units and direction, then check the highest output of
the loop and the mechanical path.

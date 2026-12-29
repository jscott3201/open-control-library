# Playbook: VFD and Pump Faults

| | |
|---|---|
| **Applies to** | AHU-0040 (supply fan fails to start), AHU-0041 (supply fan runs without a command), PMP-0001, PMP-0002, PMP-0003, PMP-0004, PMP-0005, PMP-0006, VFD-0001, VFD-0002, VFD-0003, VFD-0004, VFD-0005 |
| **Fix complexity** | On-site service required |
| **Typical time** | 2–4 h |
| **Typical cost** | $200–$2,000 |
| **Energy impact** | Size a saving from the pump's measured power before and after the repair, at comparable flow and load. Along a fixed system curve, pump power goes with the cube of speed: 20% less speed takes about 49% less power. A reset of the differential pressure changes the valve positions and so the system curve, so this figure does not hold for it, and a pressure change alone gives no percentage. The reference gives 0.5–2% of site energy for the whole measure (EEM-10/11). A pump that runs against closed valves turns all of its energy into heat and risks mechanical damage. |

Adapted from HVAC FDD Reference v1.0, Remediation Playbooks (pp. 167–168).

Pump family index: [faults/pmp](../faults/pmp/README.md).

## Decision tree

Follow control authority before component replacement:

1. Confirm remote/auto/bypass state.
2. Compare speed command and feedback.
3. Determine whether the loop is pinned at minimum or maximum and read the
   process-error direction.
4. Check current, torque, safety, demand, and application limits plus mechanical
   restrictions.
5. Review tuning, process-sensor quality, and setpoint-reset behavior.
6. Inspect current/kW trends only after control-state findings are resolved.

Do not manually energize, transfer, or bypass a drive outside the site's
approved operating and electrical-safety procedure.

## Step 1 — Confirm control authority (VFD-0005)

1. Verify the final drive enable is actually commanded, not merely an upstream
   system request.
2. Read the HOA/keypad selector and configured command source. "Auto" must mean
   the commissioned remote BAS source, not local PID auto or terminal control.
3. Confirm bypass from authoritative drive mode or contactor/power-path proof.
   Bypass available, ready, or commanded is not active bypass.
4. Check whether maintenance, emergency, fire/smoke, commissioning, or a
   functional test explains the state. If approved, suppress the diagnostic
   rather than defeating the safety sequence. VFD-0001 to VFD-0004 are NO_EVAL in an
   approved bypass too, and start fresh when the drive is back in remote automatic
   control.
5. Restore authority only through approved procedures, then allow the loop and
   setpoint to settle before evaluating downstream faults.

## Step 2 — Compare speed command and feedback (VFD-0001)

1. Verify command and feedback are both normalized to percent of rated speed;
   do not compare percent with Hz.
2. Check command-source configuration and fieldbus communication.
3. Check the drive display for current, torque, thermal derating, and fault
   codes such as overcurrent, overvoltage, or ground fault. Read the maximum speed
   that is set in the drive, and compare it with the highest output of the loop.
4. Check the cooling fan and heatsink — overheating can cause quiet derating
   before the drive trips.
5. Compare drive-reported speed with a tachometer only after confirming what
   each point measures.

## Step 3 — Inspect loop saturation (VFD-0002, VFD-0003)

1. Confirm process value and setpoint are from the same loop, share units, and
   use a commissioned site-specific error threshold.
2. At minimum speed (VFD-0002), read the direction of the error. Where more speed
   would help, the loop has not asked for it. Check that the loop is on and in
   automatic, that its output is not clamped or overridden, that it acts in the
   right direction, and that the rule reads the same points as the loop. Do not
   look for an obstruction here: it drives the loop to maximum speed. Where the
   loop delivers too much, check the process sensor, then the minimum speed.
3. At maximum speed (VFD-0003), check the highest output that is set in the loop, the
   process sensor, and the direction of the loop before calling the equipment
   undersized. A drive that a current, torque, or thermal limit, or a maximum set in
   the drive, holds more than 5 points below its command is VFD-0001: go back to
   Step 2 "Compare speed command and feedback". A maximum in the drive that is closer
   (95 to 97% with the defaults) is not
   seen by VFD-0001. Enter it as `max_speed` of VFD-0003.
4. At maximum speed, inspect filters, coils, strainers, dampers, valves, belts,
   couplings, impellers, and the distribution path for restrictions or
   degradation.
5. Confirm the setpoint was settled long enough for the application's time
   constant; a real reset/load step is not a capacity fault.

## Step 4 — Inspect hunting (VFD-0004)

1. Acquire speed, process value, and setpoint together at 60 seconds or faster, and
   give the rule one frame every 60 seconds with `count_scale` at 15. From faster data
   take one reading a minute, not the average of the minute. At a longer interval the
   rule misses fast hunting: a swing of 130 seconds at a 90-second interval, and
   everything up to 200 seconds at a 120-second one. At an interval of a few seconds
   sensor noise counts as crossings, and a slow swing can alarm. If the site
   cannot give 60 seconds, set `count_scale` to 900 divided by its fixed interval in
   seconds, and check the trend by eye before you trust the verdict either way.
   Change-of-value logs can hide crossings.
2. If only speed hunts, inspect command, feedback, drive limits, and mechanical
   backlash. If only the process hunts, inspect its sensor and external load.
3. If both hunt, compare phase before retuning: process movement leading speed
   suggests a real disturbance or sensor problem; speed leading process suggests
   aggressive tuning or actuator/drive behavior.
4. Exclude startup, staging, setpoint reset, smoke/purge, and manual tuning tests.
5. Change one tuning parameter at a time and preserve protective/current/torque
   limits. Observe for at least two evaluation windows after each change.

## Step 5 — Electrical and drive service

1. Check VFD input and output power and calculate drive efficiency only after
   mode, scaling, and control-state findings are resolved.
2. Check harmonic distortion where symptoms or site requirements justify it.
3. Follow the manufacturer's diagnostics for the exact drive and motor.
4. If the VFD is failing, replacement is typically $500–$2,000 depending on
   motor horsepower; confirm the diagnosis before replacement.

## Step 6 — Separate pump delivery signatures (PMP-0001, PMP-0002, PMP-0003, PMP-0005)

1. Validate command and independent run proof first. An active PMP-0003 makes
   a stopped/running inference unreliable; resolve that before replacing a
   hydraulic component.
2. Confirm flow and DP belong to this individual pump branch. A common-header
   flow point cannot distinguish a failed lag branch or a passing check valve.
3. Running with no flow is PMP-0001. Running with high pump DP and low flow is
   the more specific deadhead signature PMP-0002. A stopped branch with flow is
   PMP-0005; do not treat these mutually different premises as one alarm.
4. For PMP-0005, verify meter sign and zero, then compare flow with other-pump
   status and header pressure. Inspect the discharge check valve, isolation
   valves, bypass paths, and approved gravity/free-cooling arrangements.
5. **Remote fix:** check the differential pressure setpoint — it may be set too
   high, forcing the active pump to work against closed valves.
6. **Remote fix:** implement a differential pressure reset sequence if one
   doesn't exist — the same trim-and-respond logic as air-handler duct static
   pressure reset (see the [missing-reset](missing-reset.md) playbook).
   EEM-10: 0.5–2% site energy savings.
7. **On-site:** check for closed isolation valves and a blocked strainer.
8. **On-site:** verify the pump impeller and coupling — damage can produce
   no flow despite the motor running.
9. For variable-primary CHW systems, verify the minimum-flow bypass valve is
   functioning. Without it, the lead pump may deadhead when all AHU valves
   close.

## Step 7 — Review starts and staging (PMP-0004)

1. Use per-pump proof. The rule needs a frame on every 60-second sample
   instant and one for each reading, and its verdict is NO_EVAL while
   `yWindowValid` is false; COV loss can hide starts.
   Slow readings miss starts, and the rule has no alarm delay, so with readings
   further apart than 60 seconds the verdict is NO_EVAL altogether. A quiet
   result also needs readings no further apart than the pump's shortest times on
   and off, so for it the smaller of the two holds. After a longer gap this lasts
   for 61 minutes.
2. Compare each start with plant enable, lead/lag transfer, DP/temperature
   demand, minimum on/off timers, and any approved exercise sequence.
3. Check whether VFD speed/process hunting (VFD-0004) is repeatedly crossing a
   run threshold. Fix the unstable loop before changing motor protection.
4. Inspect overload, safety, and drive fault histories for trip/auto-reset
   cycling. A chattering proof device can create the same count.
5. Apply the pump/motor manufacturer's starts-per-hour limit; the library's
   default is only a commissioning placeholder.

## Step 8 — Compare actual and expected power (PMP-0006)

1. Confirm actual and expected kW cover the same pump motor/drive circuit and
   the expected model is ready, fresh, in-domain, and fitted on known-good data.
2. Compare power with speed, individual-branch flow, differential pressure,
   staging, and fluid condition. A model indexed on a different pump
   configuration is not a degradation finding. Note which inputs the model reads:
   they decide what an excess can mean (table on the PMP-0006 card).
3. Resolve same-drive VFD tracking or mode/bypass findings before trusting a
   baseline that uses those signals. Scope any suppression to this pump/drive.
4. Check power-sensor scaling and phase coverage before mechanical work.
5. After control and sensor checks, inspect coupling, alignment, bearings, seals,
   motor, and drive. With a model on speed, look for more flow than usual next, such
   as an open bypass. A worn impeller or a blocked strainer lowers the power at a
   given speed. So inspect the impeller only where the model reads the flow and not
   the speed, and the strainer only where it reads the flow alone. Refit the baseline
   only after the equipment is known clean; never train the fault into normal.

## Step 9 — Confirm resolution

1. Verify the drive remains in the commissioned remote-auto state with bypass
   inactive whenever normal operation is expected.
2. Verify output tracks command within the commissioned tolerance.
3. Verify the process returns within its allowance band without sustained
   minimum/maximum saturation or material hunting.
4. For pumps, verify expected branch flow/DP, zero stopped-branch flow, and a
   compliant per-pump start count over at least one full evaluation window.
5. Where PMP-0006 applies, verify actual power returns inside the commissioned
   residual band without refitting on the faulty interval.
6. Confirm suppressions release on the same equipment instance and observe for
   at least two hunting/baseline windows before closing an instability or
   degradation finding.

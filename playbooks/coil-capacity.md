# Playbook: Coil Capacity (Saturated Valve, Air Still Wrong)

| | |
|---|---|
| **Applies to** | AHU-0007 (SAT too low at full heating), AHU-0013 (SAT too high at full cooling) |
| **Fix complexity** | Remote diagnosis · On-site mechanical/hydronic service |
| **Typical time** | Not estimated — depends on the cause found |
| **Typical cost** | Site-specific; do not price a valve, coil, or plant repair from the temperature alarm alone |
| **Energy impact** | Cause-dependent: a starved or fouled coil moves the deficit downstream to terminal reheat or unmet load, while a fighting heat source pays twice. Size only from verified airflow, temperatures, and the cause found. |

**Library-authored playbook** for the saturated-coil pair. A valve command at
its stop with supply air still on the wrong side of setpoint is evidence that
the loop has run out of authority — it is not evidence about which end of the
coil, valve, plant, or sensor chain failed. In particular, temperatures alone
do not identify a moving or leaking valve: AHU-0007 and AHU-0013 read coil
*commands*, not stem position, flow, or leakage, so neither rule can tell a
valve that never moved from one that moved into a starved, air-bound, or fouled
coil.

## Step 1 — Verify the fault and clear the cheap explanations first

1. Confirm the unit is in the rule's host-gated operating state — OS#1
   (heating) for AHU-0007, OS#3–OS#4 (mechanical cooling) for AHU-0013 — the
   fan is proven running, and no warm-up, pull-down, setpoint step,
   override, or commissioning test is in progress. Both rules output only
   `yFault`; there is no in-graph evaluability flag to read instead.
2. Prove the setpoint being compared is the final active setpoint delivered to
   the coil loop — not a schedule entry, a design-day constant, or last
   season's reset value. A setpoint the unit was never sized to meet can
   produce this signature with a healthy coil (see
   [missing-reset](missing-reset.md)); the comparison tolerance is the
   `sat_error_threshold` parameter (1.0 °C shipped on both cards), not a
   generic band.
3. Trend, on one chart, SAT, the active setpoint, MAT, the relevant coil
   command, and fan proof. Confirm the command is genuinely at its stop for
   the rule's full delay, not briefly parked there.
4. **Explicit sensor-drift checks (AHU-0012 and AHU-0013).** Before blaming a
   coil, test the SAT reading and, for AHU-0012, the MAT reading against an
   independent reference at the sensor location:
   - AHU-0012 is the SAT-versus-MAT gap in cooling. Its first two diagnoses
     are SAT sensor error and MAT sensor error, and either one can manufacture
     the gap. Check both sensors; an active AHU-0028 mixing-box finding may
     already be suppressing the rule.
   - AHU-0013 uses SAT alone. If AHU-0012 and AHU-0013 trip together, a single
     biased-high SAT sensor satisfies both comparisons by itself — check SAT
     against an independent measurement, and follow
     [sensor-drift](sensor-drift.md), before opening the coil.
   Nothing in this step requires AHU-0012 or AHU-0013 to bind the
   sensor-drift guide directly; the check is part of this diagnosis.
5. Look for a fighting heat source, but prove it with field evidence, not
   temperatures alone: a temperature pattern consistent with heating in
   cooling (or cooling in heating) sends you to
   the command-and-observe valve checks of [simultaneous-hc](simultaneous-hc.md)
   Step 3 "On-site service (if remote fix doesn't resolve)" and to the inactive-coil
   rules AHU-0014/AHU-0015, whose temperature
   change while commanded closed is an indication to investigate at the
   valve, not proof of leakage by itself.

## Step 2 — Remote fix (only what the evidence already proves)

1. Release overrides on the coil command and confirm the output at the
   controller actually reaches its stop.
2. Correct a proven wrong setpoint binding or a disabled reset; do not widen
   gains or raise a command limit to hide a saturated coil.
3. Measure the medium actually entering *this* coil (hot water, chilled
   water, or refrigerant, as fitted) against what that loop should deliver.
   Only if that measurement proves the plant leaving condition wrong,
   correct the plant sequence first and re-observe before condemning the
   coil; a header reading alone does not prove what arrives at a remote coil.

## Step 3 — On-site service: separate valve, flow, coil, and plant

Work in this order; each step is a field measurement, not an inference from
SAT.

1. **Did the valve move?** Command the actuator through its range and observe
   stem travel or position feedback, linkage, and coupling directly. Command
   at the stop with no travel is an actuator/linkage failure — see
   [stuck-actuator](stuck-actuator.md) — regardless of what SAT does.
2. **Did water move?** With the valve proven open, verify flow through this
   coil: branch isolation and balancing valves open, strainer not blocked,
   air bled at high points, pump proven, and coil pressure drop consistent
   with flow. Measure coil inlet and outlet water temperatures.
3. **Did the coil transfer?** At measured flow, record entering/leaving
   temperatures on both sides together with airflow and duty. Flow with
   little measured transfer is consistent with fouling or air binding (and
   undersizing is a design-duty comparison, not a field inference from
   temperatures); no measured flow with travel proven points back at Step 3
   "On-site service: separate valve, flow, coil, and plant", item 2 "Did water move?".
4. **Does the plant arrive?** Measure entering conditions and available
   differential pressure *at this coil's branch* and compare with the
   commissioned design for its circuit. A header temperature or a collapsed
   branch pressure cannot be inferred from SAT; a branch shortfall is
   proved only by those branch measurements.
5. **Is something else adding or removing heat?** Check the opposite coil's
   valve for leakage with the same command-and-observe test (command proven
   shut *and* travel/flow/temperature evidence of passage), DX or electric
   heat stages for stuck-on operation, and economizer damper *travel or
   feedback* — command alone is not position — for a stuck damper.

## Step 4 — Confirm resolution

1. Reproduce comparable conditions: same mode and load range, active setpoint
   proven at the controller, fan proven running.
2. Command the coil through its range and confirm stem/feedback tracks the
   command at both stops, then return to automatic.
3. Re-observe at comparable duty: `yFault` should stay false through the
   rule's `alarm_delay` (30 min shipped) with the sensors verified and the
   command able to modulate below its stop. A single reading back inside
   `sat_error_threshold` is not confirmation.
4. Confirm the companion checks are quiet: no AHU-0012 SAT-to-MAT gap with the
   sensors independently verified, and no inactive-coil temperature change
   (AHU-0014/AHU-0015) if leakage was the cause.
5. Record which step found the cause — valve, flow, coil, plant, fighting
   source, or sensor. "SAT recovered after adjustment" without that record
   does not close a capacity finding.

## Related guides

- [coil-valve-baseline-maintenance](coil-valve-baseline-maintenance.md) — the
  *cooling* coil that still tracks setpoint but buys it with rising valve
  *command* (AHU-0038, `clg_vlv_cmd` against its baseline — not measured
  position) is the in-control counterpart of this saturated case.
- [sat-tracking-tuning](sat-tracking-tuning.md) — a miss below saturation is
  AHU-0033's case, not this one; do not retune a saturated coil.
- [sensor-drift](sensor-drift.md) — the AHU-0012/AHU-0013 sensor checks in
  Step 1 "Verify the fault and clear the cheap explanations first" of this guide, and any
  SAT or MAT reading that fails them.
- [stuck-actuator](stuck-actuator.md) — when Step 3 "On-site service: separate valve,
  flow, coil, and plant", item 1 "Did the valve move?", of this guide proves the valve
  did not move.
- [simultaneous-hc](simultaneous-hc.md) — when a fighting source is proven.

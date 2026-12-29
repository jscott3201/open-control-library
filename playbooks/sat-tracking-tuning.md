# Playbook: Supply Air Temperature Tracking and Loop Tuning

| | |
|---|---|
| **Applies to** | AHU-0033 (supply air temperature tracking error) |
| **Fix complexity** | Remote controls review · on-site actuator/sensor service as evidence requires |
| **Typical time** | Not estimated — retune and re-observe over representative duty |
| **Typical cost** | Site-specific; do not price actuator or sensor work from the tracking alarm |
| **Energy impact** | A loop parked off setpoint makes zones compensate with airflow and reheat. Size from the reheat and fan evidence found, not from the tracking error alone. |

**Library-authored playbook** for AHU-0033: the absolute gap between measured
supply air and its active setpoint exceeds `sat_error_threshold` (1.7 °C
shipped) for `alarm_delay` (60 min shipped) with no saturation conjunct in the
graph. The rule outputs only `yFault`; occupied-mode eligibility is a host
gate, not an in-graph flag (Step 1 "Verify the fault before
touching the loop" of this guide). That absence of a saturation conjunct
is the point — and the limit. AHU-0033 says the unit is not delivering what it
was asked for; it does not say whether the cause is tuning, valve authority,
stiction, a sensor, a sequence writing over the loop, or a coil quietly short
of capacity. This guide works those apart in field order.

## Step 1 — Verify the fault before touching the loop

1. Confirm an evaluable state: occupied in one of OS#1–OS#4 (the four APAR
   occupied modes; unknown mode is excluded host-side), supply fan proven
   running, and stable operation — exclude start-up, setpoint and mode
   steps, reset ramps, warm-up/cool-down, economizer transitions, and freeze
   or smoke sequences, including the card's ModeDelay after a mode change.
2. Prove the setpoint is the final active, mode-specific target delivered to
   the SAT loop. A design constant bound where a reset output belongs makes a
   healthy loop miss all afternoon (see [missing-reset](missing-reset.md)).
3. Check the SAT sensor before the gains: compare it with an independent
   reference, confirm its location and averaging are the ones the sequence
   assumes, and follow [sensor-drift](sensor-drift.md) if it fails. A biased
   sensor makes a well-tuned loop "track" a temperature the air never had.
4. Read the sign of the miss from the trend — the rule computes the magnitude
   and does not report the direction (the trend of Step 1 "Verify the
   fault before touching the loop" is where the sign comes from; the card's Notes use the
   same reading). Direction is a
   prompt for checks, not a diagnosis: a consistently warm miss in cooling
   is consistent with capacity, authority, tuning, sensor, or fighting-coil
   causes alike, and a sign-changing miss does not by itself prove hunting.
5. Check whether the actuator is saturated. At its stop, stop here: that is
   [coil-capacity](coil-capacity.md) (AHU-0007/AHU-0013), not a tuning
   problem. Modulating below saturation is the case this guide owns.

## Step 2 — Remote fix: separate tuning, authority, and sequence fights

1. Plot SAT, active setpoint, and coil command together over at least one
   full load cycle, with enough resolution to see response lag, deadband,
   and limit cycling. The trend suggests where to look; it proves none of
   these without the field checks of Step 3 "On-site service: prove
   the actuator can do fine work":
   - a wide proportional band or slow integral action leaving a steady offset;
   - hunting around setpoint (compare AHU-0022) rather than a parked offset;
   - a command that moves in steps too coarse, or too fast, for the coil and
     duct lag it drives;
   - reset steps faster than the unit can follow;
   - two sequences writing the same output, an override in hand, or output
     limits/anti-windup settings that park the command short of what the
     error asks for.
2. Retune one loop at a time and record the pre-change trend, the exact
   settings changed, and the post-change trend at comparable load. Change the
   sample/interval and reset behaviour before reaching for aggressive gains:
   a loop chasing a noisy or biased SAT sensor does not need more gain.
3. If zone demand requests never reach the AHU controller, fix that path
   first; retuning against a setpoint the zones are not driving wastes the
   visit.
4. Release any proven manual override on the coil output (AHU-0027 reports
   overrides directly) and find who placed it before closing the finding.

## Step 3 — On-site service: prove the actuator can do fine work

1. Command the valve or damper in small increments across the modulating
   range and observe position feedback or stem travel at each step. Travel
   that sticks, jumps, or only begins after a large command change is
   stiction or a slipping linkage — AHU-0020 catches the frank case; see
   [stuck-actuator](stuck-actuator.md).
2. Check valve authority at the coil by measurement: record command against
   measured flow (or measured temperature response at known entering
   conditions), so an oversized/greedy valve is proved from data rather
   than swapped on suspicion.
3. If the loop is in control but buys setpoint with steadily rising command,
   that creep is AHU-0038's signature, not this one — hand the coil to
   [coil-valve-baseline-maintenance](coil-valve-baseline-maintenance.md).
4. If small commands produce no measured air-side response at measured
   flow, do not increase gains: return to the field measurements of
   [coil-capacity](coil-capacity.md) Step 3 "On-site service: separate valve, flow,
   coil, and plant" (travel, flow, entering conditions, fighting
   source) — the absence of response alone proves none of them.

## Step 4 — Confirm resolution

1. Re-observe through a representative occupied period at comparable load:
   `yFault` should stay false — absolute error within `sat_error_threshold`
   (1.7 °C shipped) sustained for `alarm_delay` (60 min shipped) — in both
   directions if the duty allows. That is the rule's own test, applied
   after the change, not a visual trend judgement.
2. Confirm the command moves smoothly and modestly — no saturation, no
   limit-cycle hunting, and no new steady offset in the opposite direction.
3. Confirm downstream behaviour agrees: zone dampers and reheat should not
   have to compensate for supply air that is now tracking.
4. Keep the tuning record with the trend that justified it. A loop that only
   tracks with this week's weather has not been confirmed.

## Related guides

- [coil-capacity](coil-capacity.md) — the saturated case (AHU-0007/AHU-0013),
  including the explicit AHU-0012/AHU-0013 sensor-drift checks.
- [coil-valve-baseline-maintenance](coil-valve-baseline-maintenance.md) — the
  in-control valve-creep case (AHU-0038) that tracking tests cannot see.
- [sensor-drift](sensor-drift.md) — SAT/MAT verification before any retune.
- [stuck-actuator](stuck-actuator.md) — when Step 3 "On-site service: prove
  the actuator can do fine work" of this guide proves stiction or a slipping linkage.
- [missing-reset](missing-reset.md) — when the setpoint itself never moves.

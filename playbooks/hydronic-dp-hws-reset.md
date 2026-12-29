# Playbook: Hydronic DP and Hot-Water Supply Reset

| | |
|---|---|
| **Applies to** | HW-0006 (HW loop DP reset not functioning), HW-0008 (HWS temperature reset not functioning) |
| **Fix complexity** | Remote sequence review and programming · on-site sensor or valve service as evidence requires |
| **Typical time** | Not estimated — confirm over the rule's own evaluation window |
| **Typical cost** | Site-specific; do not price work from a flat-setpoint alarm |
| **Energy impact** | Not sized by either rule. Size only from measured pump power or fuel against a documented counterfactual; HW-0005/HW-0007 alarms alone confirm neither energy nor cause. |

**Library-authored playbook** for the two hot-water reset rules. HW-0006
binds the flat-setpoint test to the loop differential-pressure setpoint
(`hw_dp_sp`) with pump-speed variation as its activity gate
(`yPumpSpeedVaried`; false makes the verdict NO_EVAL). HW-0008 binds the same
shape to the hot-water supply setpoint (`hws_temp_sp`) with outdoor-air
variation as its evaluability gate (`yOatVaried`; false makes the verdict
NO_EVAL). Neither gate is the commissioned reset driver: pump-speed movement
only shows the loop is active, and outdoor air may not be the variable the
commissioned sequence resets from at all. Both rules are therefore starting
evidence for a sequence investigation, not findings of cause by themselves.

HW-0005, HW-0006, HW-0007, and HW-0008 form a **hydronic investigation
group**, not a cluster. Coincident flat setpoints, high pump speed at mild
weather, and hot supply water at low load do not prove a common root cause
and do not share one repair that clears all four. Investigate them together;
conclude separately. HW-0005 (pump speed high while weather is mild,
gated by its own `yMildWeather`) and HW-0007 (supply temperature high at low
load, gated by its own `yLoopOk`) support the investigation only: neither
binds this guide directly, and neither alarm confirms a missing reset, a
cause, or an energy figure. Many non-reset conditions produce the same
values.

## Step 1 — Verify against the commissioned sequence

1. Obtain the commissioned sequence for this loop: reset variable and
   endpoints, base setpoint, sensor location, demand inputs, minimum limits
   (boiler minimum return, domestic hot water, freeze protection), and which
   controller owns the final setpoint. Judge the plant against that sequence,
   not against a generic schedule.
2. Trend the final active setpoint — not a schedule table entry — against the
   *commissioned* reset driver from Step 1 "Verify against the commissioned
   sequence", item 1 "Obtain the commissioned sequence" (for example outdoor air,
   valve-position/zone demand, load, or return temperature, whichever the
   design specifies) over the rule's evaluation window, in both directions:
   what the driver did, and what the setpoint did in response. Keep the
   rules' own gates separate from that driver: HW-0006's `yPumpSpeedVaried`
   is pump activity, not the DP reset driver, and HW-0008's `yOatVaried` is
   weather variation, which is the design driver only if the commissioned
   sequence says so. If the commissioned driver did not vary, there is
   nothing to reset against, whatever the gate outputs say — and a frozen
   outdoor-air sensor disables HW-0008 (`yOatVaried` false) while also
   starving any OAT-based sequence.
3. Prove the setpoint point is live: a BAS that only trends the reset output
   while reset is enabled shows a flat last-known value no plant is following.
4. Cross-read the group as supporting investigation evidence only:
   - HW-0005 (high pump speed above its `mild_weather_oat`) is consistent
     with excess differential pressure, and can also occur with a reset
     whose whole commissioned range sits high — but also with balancing,
     sensor-placement, override, or legitimate-load causes. It confirms
     neither a missing reset, a cause, nor pump energy; measure DP, flow,
     and pump power before sizing anything.
   - HW-0007 (hot supply water at low pump speed, `yLoopOk` true) is
     consistent with a missing or high-floored reset and with boiler-local
     control ignoring the BAS, but also with minimum-temperature
     protection, DHW, legacy emitter requirements, and sensor/binding
     errors. It confirms neither cause nor energy.
   - HW-0010 tracking evidence can support separating "setpoint resets but
     water does not follow" from "setpoint never resets" — a trend
     question, answered from the setpoint and delivery trends, not from
     HW-0005/HW-0007 alone. See [hot-water-plant-faults](hot-water-plant-faults.md)
     Step 3 "Investigate distribution, setpoint, and tracking".

## Step 2 — Remote fix: commission the designed reset

1. If reset is programmed but disabled or overridden to a fixed value,
   re-enable it and release the override; record who set it and why (a
   cold-weather complaint override left in place is the usual history).
2. If endpoints are programmed so close together the plant never leaves its
   design value, judge that against the commissioned endpoints from Step 1 "Verify
   against the commissioned sequence":
   where the design calls for a wider range, commission it; a legitimately
   narrow commissioned range is a design limitation to record, not a
   missing reset to invent.
3. Prove that each commissioned driver reaches the loop controller: valve or
   zone requests for demand-based DP reset, and outdoor temperature for a
   weather-based HWS reset. Check sensor range and calibration. A correct sequence fed by a dead input
   is a sensor/driver finding, not a reset finding — see
   [sensor-drift](sensor-drift.md).
4. Respect the commissioned floors. Boiler minimum-temperature protection,
   domestic hot water priority, and emitter requirements can legitimately
   hold a setpoint up; where a floor is the finding, the fix is the mixing,
   buffering, or emitter work the sequence assumes, not a lower number typed
   over it.

## Step 3 — On-site service

1. For DP reset: compare the installed differential-pressure sensor
   location and setpoint basis with the design — the sensing point the
   commissioned sequence was designed around and the critical circuit it
   must protect. A sensor at the hydraulically most remote coil is one
   legitimate scheme; a pump-discharge sensor with a setpoint commissioned
   to cover distribution loss to that critical circuit can be another.
   Only a location/setpoint basis that differs from the design (or that
   leaves the critical circuit unprotected at the reset base setpoint) is a
   finding; do not condemn a discharge scheme merely for being at the pump.
2. For temperature reset: verify boilers are following the BAS plant setpoint
   rather than local aquastats, and that any mixing or buffer arrangement
   passes the reset value to the distribution loop the rule measures.
3. Check balancing: hard-throttled branch valves at the far end can force a
   high base setpoint no reset schedule can fix. Record which far coils stay
   authority-limited after the reset is commissioned before rebalancing.

## Step 4 — Confirm resolution

1. Allow the rule's evaluation window to complete with the reset live and
   its gate evaluated (`yPumpSpeedVaried` for HW-0006, `yOatVaried` for
   HW-0008). Confirm from trends, not from the programming screen: the
   setpoint moves with its *commissioned* driver (Step 1 "Verify against
   the commissioned sequence", item 2 "Trend the final active setpoint"), delivered
   water follows it, and the critical circuit stays served.
2. Do not use HW-0005/HW-0007 clearing as confirmation of anything. HW-0005
   clearing when weather turns cold is its `yMildWeather` gate going false
   (NO_EVAL), not a repair; HW-0007 or HW-0005 still firing after a sequence
   change is a separate investigation finding, not proof the reset failed.
   Confirmation is the driver→setpoint→delivered-temperature/DP trend.
3. Confirm no comfort or protection regression: far zones satisfied at the
   reset base setpoint, boiler minimum return and DHW floors intact.
4. Record the commissioned endpoints and the override history. A reset that
   silently reverts to fixed at the next complaint is this finding
   recurring.

## Related guides

- [missing-reset](missing-reset.md) — the air-side originals (AHU SAT/DSP
  reset, and the CHW-0002/CHW-0003 plant pair); the trend method is the same
  shape one system upstream or downstream.
- [hot-water-plant-faults](hot-water-plant-faults.md) — the full plant
  guide, including HW-0005/HW-0007 consequence checks and HW-0010 tracking.
- [coil-valve-baseline-maintenance](coil-valve-baseline-maintenance.md) —
  hot-water coils only as an analogue: AHU-0038 is a *chilled-water* cooling
  coil, so its low-DP branch cause is the chilled-water reset (CHW-0003 via
  [missing-reset](missing-reset.md)), not this hot-water guide.
- [low-delta-t](low-delta-t.md) — HW-0004 trends may prompt separate
  distribution checks on the hot-water loop; they do not by themselves show
  whether reset or distribution is the constraint.
- [vfd-pump-faults](vfd-pump-faults.md) — pump speed and drive evidence
  behind the HW-0005 consequence check.

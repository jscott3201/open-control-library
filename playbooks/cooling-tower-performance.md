# Playbook: Cooling Tower Performance, Control, and Freeze Protection

| | |
|---|---|
| **Applies to** | TOWER-0001 (approach high), TOWER-0002 (range collapse), TOWER-0003 (fan short-cycling), TOWER-0005 (overcooling with fan energy), TOWER-0006 (basin freeze protection), TOWER-0007 (fan fails to start), TOWER-0008 (fan runs without a command), CHW-0005 (condenser approach high), CLU-10 |
| **Fix complexity** | Remote controls review or qualified on-site tower/electrical service |
| **Typical time** | 15–30 min remote triage; 1–4 h on-site after safe access is established |
| **Typical cost** | Site-specific; freeze/electrical protective findings are not safely reducible to a generic service-cost range |
| **Energy impact** | Degradation raises chiller lift; overcooling and unexpected fan operation can waste fan electricity. Freeze-protection findings are asset-protection alarms, not savings opportunities. |

CLU-10 names this guide as its primary playbook (trigger TOWER-0001, members TOWER-0002 and CHW-0005); CHW-0005 also binds [chiller-efficiency](chiller-efficiency.md) directly, where it is a CLU-06 member.

**Library-authored playbook.** Mechanisms and safety constraints are grounded in
DOE FEMP/PNNL tower O&M guidance, BEE chiller guidance, NREL tower-control
discussion, and SPX/EVAPCO manufacturer material. Numeric rule thresholds remain
commissioning or site/OEM values as stated on each card.

> **Freeze/electrical safety:** follow the site and OEM freeze plan before field
> inspection. Do not bypass low-water cutoff, thermostat, over-temperature,
> vibration, fire, or other interlocks. Do not force a contactor or manually
> energize an unverified immersion heater. Confirm water level and electrical
> isolation using qualified personnel and the site's lockout/tagout procedure.

## Step 1 — Verify identity, applicability, and mode

1. Confirm point topology first: tower leaving water is the cold stream going to
   the chiller condenser; tower entering water is the warm chiller return.
2. Confirm every fan command, proof, speed, and outlet temperature belongs to
   the same tower object/cell. Do not pair a fleet OR or common header with one
   arbitrarily selected fan.
3. Confirm normal automatic ownership. Exclude maintenance, hand/local, tests,
   free cooling/waterside economizer, storage charging, emergency heat
   rejection, drain-down, deicing, or another approved low-water mode.
4. For TOWER-0006, establish that this is a wet tower with water intentionally
   present, the monitored heater/equivalent is part of the active freeze plan,
   basin level and low-water cutoff are healthy, and the configured basin limit
   and response time come from that site's OEM plan. Otherwise report NO_EVAL.
5. Check freshness, time alignment, scaling, and sensor calibration. A command
   echo is not run proof; a heater contactor proves less than measured current,
   and current proves less than delivered basin heat.

## Step 2 — Select the diagnostic branch

### A. No fan proof or unexpected fan operation — TOWER-0007, TOWER-0008

1. Read which rule alarms; the repairs differ.
2. The fan does not start (TOWER-0007): check VFD/starter faults, disconnect/overload, vibration or
   OEM interlock, motor/belt/gearbox, final cell-stage command, and proof source.
3. The fan runs without a command (TOWER-0008): check local/manual mode, service override, second controller,
   stuck output/contactor, VFD internal command, and normal coast-down timing.
4. Compare with TOWER-0003. Cycling plus intermittent proof often points to a
   drive/overload/control issue before it points to tower thermal performance.

### B. Overcooling while fan is loaded — TOWER-0005

1. Confirm the active setpoint is the final target for the same cold outlet.
2. Read `yOvercooled` and `yFanLoaded` separately. Cold water with the fan off is
   normal free convection and must not be dispatched as waste.
3. Check stale/local setpoints, VFD minimum speed, cell-stage deadbands, fan
   hand/override, sensor bias, and isolation/bypass valve sequence.
4. Review setpoint, mode, fan-state, or cell-count changes before the alarm; add
   a site holdoff longer than the normal response if required.
5. Do not assume colder condenser water always wastes whole-plant energy. Tune
   tower fan versus chiller lift from measured plant performance.

### C. Basin freeze protection — TOWER-0006

1. Treat `yHeaterFailToRun` as electrical/command-proof evidence and
   `yLowBasinTemp` as thermal evidence. A proven heater cannot mask cold water.
2. From a safe state, verify basin water level, low-water cutoff, local
   thermostat/controller state, disconnect/breaker/fuses, contactor, current or
   power proof, and representative submerged temperature.
3. Confirm the sensor is away from the heater plume and not in a dry or stagnant
   pocket. Confirm local OAT represents the tower exposure.
4. Remember that a basin heater protects the basin/discharge area only; it does
   not by itself protect exposed piping, pumps, or heat exchangers.
5. Command false with status true is outside the current graph but can indicate
   an uncontrolled or dry heater hazard. Follow the OEM/site safety workflow
   immediately; do not treat it as a harmless energy-only condition.

### D. Performance degradation — TOWER-0001, TOWER-0002, CHW-0005

1. For approach high, confirm full fan capacity, and check that the wet-bulb is
   not below the lowest value entered for this tower. Compare matched-load,
   matched-wet-bulb history against the commissioned design approach. Compare the
   active setpoint with the wet-bulb plus the approach that the clean tower
   reaches at that wet-bulb. A setpoint below that keeps the fan at full speed for
   nothing: raise the setpoint. It does not raise the approach, so go on with
   Step 2D "Performance degradation", item 4 "If tower approach is high at
   capacity", if the approach is high.
2. For range collapse, check condenser-water flow and actual heat rejection
   first, then the sensors. Excess flow or an unloaded loop mimics tower failure.
   An open bypass, worn fill or an idle cell raises the leaving temperature and
   does not lower the range of the loop.
3. For chiller condenser approach high with normal tower approach, investigate
   condenser tubes, refrigerant-side non-condensables, saturation-temperature
   derivation, and flow before cleaning tower fill. For the flow, compare how much
   the water warms up in the condenser at the same load: a low flow raises that,
   fouling does not.
4. If tower approach is high at capacity, inspect fill, spray/nozzle
   distribution, louvers, drift eliminators, air recirculation, fan delivery,
   and water-treatment records.

### E. Fan short-cycling — TOWER-0003

1. Confirm independent motor starts and a complete warmed-up trailing hour.
   Slow readings miss starts: a quiet result says nothing while two readings lie
   further apart than the fan's shortest time on or off, nor in the first 76
   minutes after the last such gap. An alarm counts, unless the readings paused
   for longer than the alarm delay (15 minutes as shipped). Then it says nothing
   either, until 76 minutes after the pause.
   Then check the contact of the proof and the trip log of the drive, the
   overload and the vibration switch. The host takes nothing out of the proof
   until the site enters a set time, so a contact that drops out for a moment
   counts as a start. Look at the proof with readings a few seconds apart before
   you change anything. Where the site has entered a set time, look at the
   number of dropouts that the host took out and at the notices that it showed
   before the alarm. Both can come from the contact, or from a trip after which
   the fan starts again within that time. A notice without an alarm means that
   without the cleaning the count would be above the limit, so check the contact
   and the trip log in the same way. A low number does not rule flicker out.
   Where every gap between polled readings is longer than half that time, the
   host takes nothing out.
2. Review leaving-water deadband, cell-stage sequence, and minimum on/off times.
   A fan that chases a setpoint it cannot reach stays on. It does not cycle.
3. If sequence corrections do not resolve it, inspect VFD/starter, overload,
   belt/gearbox, vibration switches, and proof chatter.

## Step 3 — Correct remotely where authorized

1. Remove only approved stale overrides and restore normal automatic ownership.
2. Correct wrong point/setpoint mapping before changing physical controls.
3. Tune fan minimum, cell staging, deadband, and minimum on/off timers against
   measured response and manufacturer limits.
4. Never remotely defeat a protective interlock or raise/lower a freeze limit
   merely to clear an alarm.

## Step 4 — Confirm resolution

1. Fan command and independent proof should agree after their configured
   direction-specific delays; cycling should remain below its warmed-up limit, in
   readings no further apart than the fan's shortest time on or off.
2. During normal mechanical heat rejection, leaving water should recover inside
   its active setpoint allowance without unnecessary loaded-fan persistence.
3. For degradation, compare approach/range and chiller kW/ton at matched load,
   flow, and weather over the next suitable operating period.
4. For freeze protection, follow the OEM/site commissioning procedure and verify
   water level, all safeties, independent electrical proof, and representative
   basin temperature. Do not close the finding solely because the graph cleared.

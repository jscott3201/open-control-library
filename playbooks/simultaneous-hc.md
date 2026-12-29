# Playbook: Simultaneous Heating & Cooling

| | |
|---|---|
| **Applies to** | AHU-0004, AHU-0005, AHU-0012, AHU-0016, AHU-0025, AHU-0029, AHU-0032, FCU-0007, CLU-01 |
| **Fix complexity** | Remote fix (70%) · On-site service (30%) |
| **Typical time** | 30 min remote / 2–4 h on-site |
| **Typical cost** | $0 remote / $200–$1,500 on-site (actuator replacement) |
| **Energy impact** | EEM-38: 10–30% of AHU thermal energy. Simultaneous heating and cooling is pure waste with no occupant benefit. Scope note: EEM-38 prices correcting simultaneous two-coil operation; AHU-0025 in this playbook flags a single coil *commanded* open out of season, for which no percentage is claimed (see its card). |

Adapted from HVAC FDD Reference v1.0, Remediation Playbooks (pp. 153–154). FCU-0001 is a CLU-01 member but does not bind this guide directly — it binds [fcu-faults](fcu-faults.md) — so it is not listed in the header row; membership alone never creates a direct binding. A saturated coil with a fighting source is worked in [coil-capacity](coil-capacity.md).

## Step 1 — Verify the fault

1. Pull a 24-hour trend of the heating valve command and cooling valve command
   for the same AHU or FCU on one chart.
2. Confirm both commands are above the rule's configured material thresholds
   for its configured duration. AHU-0016 and FCU-0007 intentionally use
   different library defaults; verify the deployed parameters before triage.
3. Check data quality flags — rule out bad sensor readings before acting.
4. Check for intentional cooling-plus-reheat/dehumidification, freeze
   protection, valve exercise, commissioning, or mode transition. All of them but the
   mode transition are NO_EVAL for FCU-0007 unless the deployed sequence explicitly says
   otherwise; a commissioning test that nobody logged is still judged. So is a mode
   transition: FCU-0007 alarms when it leaves both commands above their thresholds for
   the configured duration.
   The cards of AHU-0016 and AHU-0025 say how the host leaves out all of them but the
   mode transition, and which it can miss, such as a test that nobody logged.
5. If position feedback sensors exist, compare command vs. actual position to
   determine whether the problem is the control sequence (software) or a
   physical issue (stuck valve).
6. For AHU-0004, count the changes of the operating state per hour; more than 7
   is excessive. Slow readings miss changes: a quiet result says nothing while
   two readings lie further apart than the shortest time that the unit stays in
   one state, nor in the first 125 minutes after the last such gap. An alarm
   counts, also after a pause in the readings.
   Before a visit, look at the number of dropouts that the host took out of the
   mode. Many of them point to the signal itself. A low number does not rule
   flicker out. Where every gap between polled readings is longer than half the
   time that the site set for this (15 s with the 30 s to start with), the host
   takes nothing out, and an alarm there can be flicker. A dropout is sure to go only
   when its length plus twice the longest gap between readings is at most that
   time. With 30 s, a dropout of 10 s needs readings never more than 10 s apart,
   one of 20 s never more than 5 s. Between the two, it depends on where the
   readings fall: some dropouts go, some stay, and at one site it can be all or
   none. So look at the mode with readings a few seconds apart before you change
   the sequence.
7. Do not price command overlap alone. Quantify only from verified valve
   position/flow and delivered heating/cooling energy during the overlap.

## Step 2 — Remote fix (BAS changes, no site visit)

1. First confirm the unit is not designed for intentional cooling-plus-reheat;
   do not add an interlock that defeats humidity, freeze, or equipment protection.
2. Check the ordinary control sequence for a heating/cooling interlock:
   - The heating valve should close to 0% before the cooling valve may open,
     and vice versa. If no interlock exists, add one — the most common fix.
   - G36 §5.16 specifies a minimum deadband of 2.8 °C (5 °F) between heating
     and cooling loops.
3. Check for a deadband between the heating and cooling PID loops:
   - At least 1 °C (2 °F) between where heating stops and cooling starts; if
     the loops overlap, insert a deadband.
   - For single-duct VAV systems, verify the SAT setpoint is above the reheat
     lockout temperature before investigating individual zone interlocks.
4. Check for stuck manual overrides on either valve command (BACnet priority
   array). Release any override holding a valve open — among the most common
   retro-commissioning findings (PNNL-27338).
5. Check whether the heating coil has an OAT lockout; if outdoor temps are warm
   enough that heating shouldn't run, enable one (typical: disable heating when
   OAT > 16 °C with 2 °C hysteresis).
6. If the AHU serves mixed interior/perimeter zones, verify perimeter reheat is
   not fighting the central cooling coil — SAT reset (see
   [missing-reset](missing-reset.md)) often resolves this.

## Step 3 — On-site service (if remote fix doesn't resolve)

Only qualified personnel may open panels or work on hydronic valves. Follow the
site's lockout/tagout procedure and never bypass freeze, condensate, pressure,
or electrical safeties to clear an FDD finding.

1. Inspect the heating valve actuator: command to 0% from the BAS and
   physically verify full closure; check the mechanical linkage (disconnected
   linkages are common on older systems); verify normally-open vs.
   normally-closed — an NO valve opens whenever the actuator loses its signal.
2. Inspect the cooling valve actuator with the same checks.
3. On pneumatic-to-digital conversions: normally-open pneumatic valves need
   spring-return actuators; check for air leaks in the tubing — small leaks can
   prevent full closure.
4. If a valve cannot close mechanically, replace the actuator ($200–$800) or
   valve body ($500–$1,500).
5. Check for coil bypass: on older AHUs a face-and-bypass damper can mix hot
   and cold decks — inspect the bypass damper actuator and linkage.

## Step 4 — Confirm resolution

1. Monitor both valve commands for 48 hours after the fix. For AHU-0004, monitor
   the operating state too, with readings no further apart than the shortest time
   that the unit stays in one state.
2. Verify both commands do not overlap above their configured thresholds during
   applicable modes; separately confirm intentional dehumidification still works.
3. The fault should clear automatically. FCU-0004/0005 may remain if physical
   valve leakage persists after the command conflict is fixed.
4. Recalculate impact from measured thermal input/output, not command percentage.

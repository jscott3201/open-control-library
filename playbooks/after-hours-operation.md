# Playbook: After-Hours Operation

| | |
|---|---|
| **Applies to** | AHU-0018 (unoccupied override running), AHU-0026 (OA damper not closed when unoccupied), AHU-0027 (manual override active), SYS-0003 (lighting on with no occupancy), SYS-0004 (exhaust fan running during unoccupied hours), CLU-04 |
| **Fix complexity** | Remote fix (95%) · On-site (5%) |
| **Typical time** | 15–30 min remote |
| **Typical cost** | $0 |
| **Energy impact** | Population estimates for after-hours/setback correction measures: EEM-04 3–9% site energy; EEM-16 (deadbands/setbacks) 3–16%, top measure nationally at 7.7%. For AHU-0026 (damper open during unoccupied run) the card is QUALITATIVE_ONLY: its command/schedule/status inputs attribute no energy or emissions, and host flow/temperature values alone do not create an estimate for this finding. Any site attribution needs separate metered loads (fan/coil metering, measured OA flow and temperatures) establishing the mode and purpose of the flagged period — that the air served no ventilation or free-cooling purpose then. PNNL-27338 AIRCx flags fans running during more than 30% of unoccupied hours, or duct static pressure above 0.2 in. w.g. during unoccupied periods. |

Adapted from HVAC FDD Reference v1.0, Remediation Playbooks (pp. 157–159). SYS-0004 also binds [exhaust-fan-schedule-misalignment](exhaust-fan-schedule-misalignment.md), the primary playbook of CLU-08; the cluster token therefore appears in that guide's header row, not here, where CLU-04 is the primary-playbook cluster.

## Step 1 — Verify the fault

1. Pull a 7-day trend of the run status and lay two things over it: the schedule
   that drives the equipment, and the hours when the space is meant to be in use.
   - Running outside its own schedule: AHU-0018 and AHU-0026 judge by this one.
     Look for an override, a relay or a second controller.
   - Running inside its own schedule but outside the hours of use: look for a
     reason first. A planned start, a run-on, a purge and a night flush are meant to
     run then. When none of them accounts for the run, the schedule is wrong.
   - SYS-0003 and SYS-0004 judge by the hours of use. SYS-0004 stays quiet for these
     reasons when the site reports them as an override. SYS-0003 has no such input:
     lights on before or after the hours of use are a finding, planned or not.
   - AHU-0018 and AHU-0026 cannot see a wrong schedule, so make this comparison for
     the air handler by hand.
2. Check for legitimate after-hours reasons: morning warmup / night cooldown
   (normal but should be time-limited to 1–2 hours) and tenant override
   requests (should be time-limited, never indefinite). A timed tenant override
   counts as hours of use until it ends, because the space is in use. One without
   an end is a manual hold: it counts neither as hours of use nor as an override.
3. PNNL-27338 checks: unoccupied fan runtime > 30% of total unoccupied hours,
   or duct static pressure > 0.2 in. w.g. during unoccupied hours.
4. Check the BAS time zone setting — daylight saving mismatches are a common
   culprit.
5. Quantify only from site metering: metered fan kW × unoccupied runtime
   hours for the fan term, plus separately metered conditioning energy where
   the host actually meters coil/fuel/electric use during the flagged run.
   No generic thermal-penalty multiplier (such as 1.5–3× fan energy) is
   assumed; for AHU-0026 the damper-command finding alone prices nothing
   (see its card).

## Step 2 — Remote fix

1. Correct the schedule if it's wrong — the most common fix. Do not change the hours
   of use to match the schedule.
   - Air handlers: the hours of use plus the planned start before them.
   - Exhaust fans: the same, plus a run-on where the space needs one. Report both to
     SYS-0004 as an override, each with a longest time.
   - Lighting: the hours of use alone. Time when people need the light, cleaning for
     example, belongs to the hours of use.
2. Remove stuck overrides: check the BACnet priority array on the fan command
   and release any manual override (a top retro-commissioning finding,
   PNNL-27338).
3. If morning warmup / evening cooldown runs too long: limit pre-conditioning
   to 1–2 hours maximum, ideally with an optimal start algorithm (PNNL
   EEM-27/28 starts the AHU just in time to reach setpoint by occupancy).
4. Set after-hours override time limits: each override event auto-expires
   after at most 2 hours; ensure an override can never run indefinitely.
5. Verify holiday schedules are current — missed holidays are a common source
   of after-hours waste.
6. Building-wide issues: fix the master schedule and verify all air handlers,
   exhaust fans, and lighting reference the same schedule. Add the planned start and
   the run-on for the fans only, not in the master schedule. Keep the hours of use
   that SYS-0003 and SYS-0004 read out of that link, or a wrong master schedule
   hides itself.
7. Enable night setback temperatures: widen the unoccupied deadband to ~13 °C
   heating / ~29 °C cooling (55/85 °F, or site-appropriate values). EEM-16’s
   3–16% is a population estimate for deadband/setback correction across
   building types, not a prediction for this site; quantify from metered
   pre/post energy at comparable conditions.

## Step 3 — On-site service (rare)

1. If the fan runs despite a correct off command: check for a welded/stuck
   contactor or relay, a hardwired VFD run-signal bypass, or a hand-off-auto
   switch left in Hand.
2. If an occupancy sensor falsely detects occupancy: check location and
   sensitivity — PIR sensors trigger from HVAC air currents, rodents, or
   direct sunlight on the lens.

## Step 4 — Confirm resolution

1. Monitor fan status during 3 consecutive unoccupied periods.
2. All after-hours faults should clear within 24–48 hours.
3. Verify lighting (SYS-0003) and exhaust fans (SYS-0004) also shut down
   on the corrected schedule — these often share the same root cause.

# Playbook: VAV Minimum Flow / Reheat Waste

| | |
|---|---|
| **Applies to** | VAV-0001, VAV-0003, VAV-0006, VAV-0007, VAV-0008, VAV-0009, SYS-0007, CLU-05 |
| **Fix complexity** | Remote fix |
| **Typical time** | 15 min per box (can be done in batch on most BAS platforms, once the needs in Step 2 "Remote fix", item 1 "Reduce the minimum airflow setpoint", are checked for each box) |
| **Typical cost** | $0 |
| **Energy impact** | EEM-15: 5–16% site energy, 7.7% national — the single highest-impact individual measure across all building types in the PNNL study. Medium and large offices see the greatest benefit. For a 50,000 ft² office at $2/ft² energy cost, correcting VAV minimums can save $5,000–$16,000/yr. |

Adapted from HVAC FDD Reference v1.0, Remediation Playbooks (pp. 160–161).

## Step 1 — Verify the fault

1. For each flagged VAV box, compare the programmed minimum airflow setpoint
   with the lowest primary airflow the zone needs for ventilation, and with the
   actual airflow during low-demand periods. Take the need from the site's
   ventilation calculation. By the simplified procedure of ASHRAE 62.1
   ([VAV-0001](../faults/vav/VAV-0001/card.md) names the clause and the edition):
   - outdoor air where people breathe, for a typical office: floor area ×
     0.06 cfm/ft² + occupants × 5 cfm/person;
   - zone outdoor airflow: that figure ÷ the zone's air distribution
     effectiveness;
   - lowest primary airflow: 1.5 × the zone outdoor airflow, because part of the
     air the box delivers is recirculated. On an air handler that supplies only
     outdoor air it is the zone outdoor airflow itself.

   VAV-0001 reads the last figure as `ventilation_requirement`, in L/s. The rates
   above give cfm: multiply by 0.472 before you enter `ventReq.k`. A figure entered
   in cfm is about twice as high as it should be and hides an oversized minimum.
   The reference finds many boxes set 2–5× above the first figure.
2. If the minimum airflow setpoint is significantly higher than that primary
   airflow (VAV-0001 alarms above 1.5 times), it is set too high, unless one of
   the needs in Step 2 "Remote fix", item 1 "Reduce the minimum airflow setpoint",
   explains it.
3. Check whether the zone is in deadband (satisfied) or heating mode — is the
   reheat valve active?
4. Count how many boxes are flagged (leave out boxes that only VAV-0003
   flags: cold supply air does not cause that alarm, see Step 2 "Remote fix",
   item 2 "If the reheat valve is commanded open"):
   - More than 50% of boxes flagged → likely an air-handler-level issue
     (supply air temperature set too low, forcing excess reheat). See the
     [missing-reset](missing-reset.md) playbook. PNNL-27338 AIRCx check
     (§2.2.2–2.2.3): if more than 25% of zones have their reheat valve above 10%
     and the average reheat command is above 50%, the AHU SAT may be too low.
     *(Library note: these are two quantities. The reference runs them together
     as "25% of zones above 50%". See AHU-0019's Deviations.)*
   - Only 1–3 boxes flagged → a zone-level configuration problem.

## Step 2 — Remote fix

1. Reduce the minimum airflow setpoint to the lowest primary airflow the zone
   needs for ventilation (Step 1 "Verify the fault", item 1 "For each flagged VAV
   box"). Check these needs first:
   - the airflow that a required air-change rate or a pressure relation to the rooms
     beside it needs, as in patient rooms, isolation rooms and some laboratories.
     This goes before the ventilation figure: do not change the minimum of such a
     room without the person who is responsible for it;
   - the lowest airflow that the box can measure;
   - the airflow that the zone's heating load needs. On a dual-maximum box the
     heating maximum covers it, not the minimum;
   - the make-up air for what is exhausted from the zone.

   The minimum does not go below the highest of them, nor below the ventilation
   figure. Do not go down to the zone's outdoor air figure when part of the air is
   recirculated: the zone would get too little outdoor air.
   Do not set a share of the design airflow as the minimum: a box is often larger
   than its zone needs. Where an energy code names 20%, it is a ceiling, not a value
   to set ([VAV-0001](../faults/vav/VAV-0001/card.md), Deviations).
   For dual-maximum VAV boxes, also review the heating maximum flow — it may
   be higher than necessary.
2. If the reheat valve is commanded open while the zone is already satisfied
   (VAV-0003): find what holds the command open and correct it — the zone
   heating loop, the mode logic, a minimum output, an override, or a setpoint
   that differs from the one the rule reads. The rule reads the command, so it
   says nothing about the valve itself. To check that, hold the valve at 0%
   until the discharge air settles and compare it with the supply air; the zone
   temperature alone does not tell, because sun and people warm a room too. If
   the discharge air stays clearly warmer, the valve is physically stuck or
   leaking — see the [stuck-actuator](stuck-actuator.md) playbook. VAV-0009
   finds a leaking valve on its own, on boxes with a discharge air temperature
   sensor and only while air moves through the box (see its preconditions).
3. Enable a summer reheat lockout if not already active: when outdoor air is
   above 21 °C (70 °F) and the zone is satisfied, disable the reheat valve
   entirely. SYS-0007 specifically detects zone reheat active during warm
   weather (~20% of buildings).
4. For buildings with many flagged boxes, consider a dual-maximum control
   strategy: one airflow maximum for heating and another for cooling. The airflow
   is at the minimum while the zone neither heats nor cools, and in the first part
   of heating, while the discharge air gets warmer; an electric heater can need more
   than the minimum. With more heating demand the airflow rises to the heating
   maximum, so that maximum has to carry the zone's heating load. (Source: the
   Guideline 36 reheat box in the Modelica Buildings Library,
   [DamperValves](https://github.com/lbl-srg/modelica-buildings/blob/eccb40b3974bb10eef120c5670a6454e43ca36e3/Buildings/Controls/OBC/ASHRAE/G36/TerminalUnits/Reheat/Subsequences/DamperValves.mo).)
   First check, for each box, the needs in Step 2 "Remote fix", item 1
   "Reduce the minimum airflow setpoint", of this playbook.

## Step 3 — On-site service

Only if the reheat valve is physically stuck or leaking: see the
[stuck-actuator](stuck-actuator.md) playbook for valve inspection and
replacement procedures.

## Step 4 — Confirm resolution

1. After reducing minimums, verify zone airflow during satisfied/deadband
   periods sits close to the new minimum, not below it, and reheat energy has
   dropped (valve mostly closed when the zone is comfortable).
2. Faults should clear within 24 hours. VAV-0003 clears on the correction in
   Step 2 "Remote fix", item 2 "If the reheat valve is commanded open", not on a lower
   minimum. While reheat is active, VAV-0001 goes on alarming on a box whose minimum
   stays above 1.5 times the ventilation figure for one of the needs in Step 2 "Remote
   fix", item 1 "Reduce the minimum airflow setpoint": do not lower it further to clear
   the alarm.
3. If more than 50% of boxes were affected, the air-handler-level fault (SAT
   setpoint too low) should also improve or resolve.
4. At 5–16% of site energy, this fix alone often pays for the entire FDD
   deployment within the first year.

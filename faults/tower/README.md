# TOWER Fault Rules

Cooling tower rules (`TOWER-*`) are library-authored: no HVAC FDD Reference
chapter covers towers. The fan alarms TOWER-0007 and TOWER-0008 take their times
from ASHRAE Guideline 36-2018 addendum x §5.20.17.6. For the other rules, BEE, DOE/PNNL, NREL, ASHRAE, SPX, and EVAPCO
sources corroborate the mechanisms and safety constraints, but they do not
publish portable executable limits for approach/range degradation, loaded-fan
overcooling, or basin thermal response. Each of those cards therefore
labels adopted values and site/OEM adoption blockers explicitly.

The first batch's quantitative grounding remains the committed 4-climate
simulation study (`tools/simharness` README, "Tower groundwork"): healthy
approach spans 1.6–13.3 °C un-gated, from fan speed, load and wet-bulb together,
which the study does not separate. That is why TOWER-0001 judges only at full fan
and at or above a wet-bulb temperature that the site enters. Range holds a stable
healthy band. TOWER-0003's 4–5 starts/hour mechanism is literature-backed. TOWER-0005 and
TOWER-0006 add loaded-fan overcooling and an explicitly site/OEM-governed
wet-basin freeze watchdog. TOWER-0007 and TOWER-0008 are the fan alarms, one
rule for each direction.

Point dictionary: [`points/tower.points.json`](../../points/tower.points.json)
— note the loop-side semantics (tower-leaving = cold = *entering* condenser
water), the `oa_wetbulb` host psychrometric obligation, and provisional 223
topology for basin points.

## Index

| ID | Name | Sev | Method | Status |
|---|---|---|---|---|
| TOWER-0001 | Tower approach high at fan capacity | 3 | rule | **verified** |
| TOWER-0002 | Tower range collapse | 3 | rule | **verified** |
| TOWER-0003 | Tower fan short-cycling | 3 | rule | **verified** |
| TOWER-0005 | Condenser water overcooling with fan energy | 3 | rule | **verified** |
| TOWER-0006 | Cooling-tower basin freeze-protection failure | 2 | rule | **verified** |
| TOWER-0007 | Tower fan fails to start | 1 | rule | **verified** |
| TOWER-0008 | Tower fan runs without a command | 3 | rule | **verified** |

The ids that are no longer in use, with the rules that replace them, are in
[`retired-ids.json`](../../retired-ids.json).

## Relationships

- **CLU-10 (Condenser-Side Degradation)**: TOWER-0001 is the trigger,
  TOWER-0002 and CHW-0005 (chiller condenser approach) the members;
  `playbooks/cooling-tower-performance.md` is the family playbook.
  TOWER-0002 is a member for the order of the work, not as a symptom of a
  degraded tower: a low range says that the flow is above design or the heat is
  low, and that is settled before the tower is blamed.
  CHW-0005 is the tube-side vs fill-side discriminator: tower approach
  normal + condenser approach high → clean the tubes, not the fill.
- **TOWER-0003** stays outside CLU-10 — a drive/control fault, not the
  degradation syndrome; it shares the `cooling-tower-performance` playbook, with
  Step 2E "Fan short-cycling" of its own. It counts
  fan starts: a quiet result needs readings no further apart than the fan's
  shortest time on or off, and an alarm needs readings without a pause longer
  than the alarm delay (see the card). The host cleans nothing until the site
  enters a set time, so an alarm can come from a flickering contact. With a set
  time it takes out a drop of the proof (on, off, on), by the cleaning rule on
  the card, and never a short on. It shows a notice when the starts before the
  cleaning are above the limit and those after it are not.
- **TOWER-0005, TOWER-0007 and TOWER-0008** stay outside CLU-10. Proof
  disagreement and overcooling control waste do not share the cluster's
  degradation repair contract. TOWER-0007 takes away the running-fan premise of
  TOWER-0005; TOWER-0008 can name its cause. No suppression is encoded.
- **TOWER-0006** stays independent and synthetic-only. It applies only to a
  wet, filled basin with monitored heater/equivalent protection and configured
  site/OEM limits. A basin heater is not protection for external piping.
- The pending primary sources when they are acquired: a CTI/ASHRAE tower
  chapter for approach/range fault bands, ASHRAE RP-1043 for the chiller
  condenser-approach threshold.

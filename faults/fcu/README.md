# FCU Fault Rules

Fan coil unit fault detection rules (`FCU-*`). Source grounding: HVAC FDD
Reference v1.0 ch.12 and ASHRAE Guideline 36 §5.22.6 for the 001-range (the
FCU analog of the AHU §5.16.14 set). FCUs are two-coil air handlers in
miniature, distributed by the dozens; faults persist because nobody is
watching any single unit.

Point dictionary: [`points/fcu.points.json`](../../points/fcu.points.json).

## Index

| ID | Name | Sev | Method | Status |
|---|---|---|---|---|
| FCU-0001 | Excessive operating state changes | 3 | rule | **verified** |
| FCU-0002 | SAT too low in full heating | 3 | rule | **verified** |
| FCU-0003 | SAT too high in full cooling | 3 | rule | **verified** |
| FCU-0004 | Inactive cooling coil temperature drop (leak) | 3 | rule | **verified** |
| FCU-0005 | Inactive heating coil temperature rise (leak) | 3 | rule | **verified** |
| FCU-0007 | Simultaneous heating and cooling commands | 2 | rule | **verified** |
| FCU-0008 | FCU fan fails to start | 1 | rule | **verified** |
| FCU-0009 | FCU fan runs without a command | 3 | rule | **verified** |

The ids that are no longer in use, with the rules that replace them, are in
[`retired-ids.json`](../../retired-ids.json).

Severity and method for FCU-0001..005 follow the reference's ch.12 cards (its
§5.8.5 index carries no severity column); FCU-0008 and FCU-0009 are the two fan
alarms of ASHRAE Guideline 36-2021 addendum u §5.22.5.2, and FCU-0007 is the
command-level FCU adaptation of the simultaneous-conditioning signature. The first five rules are siblings
of AHU patterns:
FCU-0001 mirrors AHU-0004's rolling transition counter, FCU-0002/0003 mirror the
AHU-0007/AHU-0013 saturated-coil pair, FCU-0004/0005 mirror the AHU-0014/AHU-0015
inactive-coil signatures with rat/sat as the entering/leaving proxies.

## Relationships

- Every FCU rule uses the fcu-faults playbook.
- FCU-0001 counts the changes of the operating state, as AHU-0004 does. A quiet
  result needs readings no further apart than the shortest time that the unit
  stays in one state. An alarm stays valid after a pause in the readings,
  because the alarm delay is as long as the window. The host takes out a mode that
  drops back for a moment, by the cleaning rule on the card. Where every gap
  between polled readings is longer than half of its set time it takes nothing
  out, and an alarm can be flicker.
- FCU-0008 and FCU-0009 compare the final fan command with independent proof.
  FCU-0008 (commanded, not proven) contests the airflow premise of FCU-0002..005.
  Under FCU-0009 (running without a command) those temperature signatures can stay
  meaningful. No suppression is encoded for either.
- Passive/convection terminal units instantiate neither FCU-0008 nor FCU-0009.
- FCU-0007 detects a control-command conflict; FCU-0004/0005 detect thermal
  evidence while the corresponding command is closed. They are related and do
  not suppress one another. Intentional cooling-plus-reheat is host-excluded.
- FCU-0007 shares the simultaneous-hc workflow but remains outside CLU-01:
  the cluster's AHU-0016 trigger cannot causally clear a local FCU conflict.
- FCU-0004/0005 are the zone-scale members of the simultaneous-conditioning
  family (AHU-0016's world): a leaking valve conditions air nobody asked
  to condition.

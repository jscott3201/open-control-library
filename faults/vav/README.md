# VAV Fault Rules

VAV terminal unit fault detection rules (`VAV-*`). Source grounding: HVAC
FDD Reference v1.0 ch.10 (adapted authority — see each card's Deviations
section). The chapter's economics are multiplicative: a building has dozens or
hundreds of boxes, so a small per-box inefficiency — an oversized minimum, a
leaking reheat valve — compounds into the "74% problem" class of building-wide
waste. Excess minimum flow (VAV-0001) is PNNL's top-performing office EEM.

Point dictionary: [`points/vav.points.json`](../../points/vav.points.json).

## Index

| ID | Name | Sev | Method | Status |
|---|---|---|---|---|
| VAV-0001 | Minimum airflow setpoint too high | 3 | rule | **verified** |
| VAV-0002 | Rogue zone driving AHU reset | 3 | rule | **verified** |
| VAV-0003 | Reheat valve open with zone satisfied | 3 | rule | **verified** |
| VAV-0004 | Airflow tracking error | 3 | rule | **verified** |
| VAV-0005 | Damper hunting / oscillation | 3 | rule | **verified** |
| VAV-0006 | Reheat waste during cooling season | 3 | rule | **verified** |
| VAV-0010 | Zone temperature sensor drift (neighbor-median) | 3 | statistical | **verified** |
| VAV-0007 | VAV airflow tracking CUSUM | 3 | statistical | **verified** |
| VAV-0008 | Zone temperature CUSUM | 3 | statistical | **verified** |
| VAV-0009 | Reheat coil leakage CUSUM | 3 | statistical | **verified** |

Severity and method per the reference's ch.10 cards (its §5.8.2 index carries
no severity column). VAV-0010 is the neighbor-median drift rule the CUSUM
batch reserved: it adjudicates `zone_temp` (verdict: ambiguous). VAV-0003 and the
VPACC temperature channel, VAV-0008, use that point and keep their verdicts beside it.

VAV-0007/VAV-0008/VAV-0009 are the VPACC trio (NIST/CEC PIER Project 2.3 §5.1):
two-sided CUSUM charts over the three per-box error signals, the library's
first feedback-loop topology (`Discrete.UnitDelay` accumulators with in-graph
occupancy reset). A box without a discharge-air sensor runs VAV-0007 and VAV-0008 as the
source's reduced two-channel VPACC; VAV-0009 is the one channel that needs
`vav_dat`. Parameter defaults are calibrated by the committed harness method
(tools/simharness `vavcal`) plus the source's Iowa Energy Center campaign, and
remain per-box commissioning values on every card.

## Relationships

- **VAV-0001 / VAV-0003 / VAV-0006** are the zone-level reheat-waste family — the
  terminal-unit end of CLU-02's "74% problem" (AHU-0019/AHU-0023 see the same
  defect from the air handler's side via `zone_reheat_fraction`). VAV-0003 covers
  one part of it: reheat commanded in a zone more than `zone_deadband` above its
  heating setpoint. Reheat that holds a zone at that setpoint is below its band.
  VAV-0001 reports it in any weather where the configured minimum airflow is
  oversized, and VAV-0006 and SYS-0007 report it in warm weather. In cold weather no
  other zone rule does.
- **VAV-0002** is the zone-side cause of the reset failures AHU-0023/AHU-0024
  detect at the AHU: one rogue zone holds the reset down for everyone.
- **VAV-0004/VAV-0005** are the box-mechanics pair (tracking and stability);
  VAV-0005 is AHU-0022's zone-level sibling and reuses its detector
  patterns.

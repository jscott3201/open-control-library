# HW Fault Rules

Hot water / boiler plant fault detection rules (`HW-*`). Core source grounding:
HVAC FDD Reference v1.0 ch.14 (pdf pages 124–127) — the three boiler plant
problems it specifies: short-cycling, combustion efficiency degradation, and
the missing OAT lockout. Only for that lockout (HW-0003): while the fault is
active with no legitimate heating/DHW/freeze/process load being served, the
metered plant draw being summed is waste in full (see the card). No
prevalence figure is claimed for HW-0003.

Point dictionary: [`points/hw.points.json`](../../points/hw.points.json).
Supplementary deep-read sources per the project’s internal research triage (licensed sources; not distributed)
(G36 heating-plant AFDD document, FEMP O&M guide, PNNL-13890) —
paraphrase-and-cite only. HW-0010..0012 extend the family with regulation and
staging checks grounded in NIST regulation concepts, the LBNL simulated boiler
plant inventory, and verified library graph precedents. Their numeric settings
are explicitly classified; HW-0012's load/stage thresholds are adoption-blocking
placeholders rather than portable defaults.

## Index

| ID | Name | Sev | Method | Status |
|---|---|---|---|---|
| HW-0001 | Boiler short-cycling | 2 | rule | **verified** |
| HW-0002 | Boiler efficiency degradation | 3 | statistical | **verified** |
| HW-0003 | Boiler/HW pump on above OAT lockout | 3 | rule | **verified** |
| HW-0004 | HW loop low delta-T | 3 | rule | **verified** |
| HW-0005 | HW loop DP too high (pump speed vs mild OAT) | 3 | rule | **verified** |
| HW-0006 | HW loop DP reset not functioning | 3 | statistical | **verified** |
| HW-0007 | HW supply temperature too high at low load | 3 | rule | **verified** |
| HW-0008 | HWS temperature reset not functioning | 3 | statistical | **verified** |
| HW-0009 | Boiler proof-of-operation failure | 2 | rule | **verified** |
| HW-0010 | Hot-water supply temperature tracking failure | 3 | rule | **verified** |
| HW-0011 | Hot-water temperature-control hunting | 3 | rule | **verified** |
| HW-0012 | Excess boiler stages at low plant load | 3 | rule | **verified** |

Severity and method for HW-0001 through HW-0003 per the reference's ch.14 cards.
HW-0004 through HW-0008 are **library-authored** rules grounded in PNNL-27338's hot-water
distribution measure-identification algorithms (§4; adapted via an internal
paraphrased deep-read digest, not distributed) — the reference's
ch.14 specifies only three rules, so these five extend the family under the
same numbering with explicit non-reference sourcing; severities are
library-assigned by analogy to the AHU/CHW siblings.

## Relationships

- **HW-0001** is the boiler member of the short-cycling family
  (AHU-0004, RTU-0001, FCU-0001, HP-0002's frequency branch) and
  shares their sampled event counter, strict guard and clock condition. A quiet
  result also needs readings no further apart than the burner's shortest time on
  or off, and an alarm needs readings without a pause longer than the alarm delay
  (see the card). The other counting rules need close readings for a quiet result
  too. What an alarm needs differs from rule to rule, and each card says it.
- **HW-0002** follows the HP-0001 host-fitted baseline pattern
  (efficiency vs firing rate, single regressor).
- **HW-0003** is the heating-plant cousin of AHU-0018's after-hours
  operation — equipment running when conditions say it cannot be useful;
  Scope 1 emissions make it unusually consequential per kWh.
- **HW-0004** judges only a loop whose flow falls with the load by design, with
  pumps that slow down, and only above their speed at the minimum flow. CHW-0004
  judges constant flow too, because it has a load to raise its floor on.
- **HW-0010** mirrors CHW-0007's strict two-sided hydronic tracking form, but
  gates on firing plus established circulation and compares a coherent plant
  header with its final active target.
- **HW-0011** adapts VFD-0004's dual mean-crossing/MAD regulation topology to
  capacity-normalized boiler firing and HWS error. The vectors exercise a fixed 60 s tick.
  The graph stays quiet for 3600 s after engine start, and the host masks as long after
  every other return to a valid state.
  Both count scales must match the window divided by the tick.
- **HW-0012** uses a native integer firing-unit count and a host-derived 0..1
  useful-load fraction. `yLoadOk` is an evaluability output; fleet membership,
  capacity basis, and the allowed staging map are commissioning obligations.
- **HW-0005–HW-0008 are a hydronic investigation group, not a cluster.**
  They are worked together in `playbooks/hydronic-dp-hws-reset.md` (which
  binds HW-0006 and HW-0008 directly) against each loop's commissioned
  sequence, but coincident flat setpoints, high pump speed at mild weather,
  and hot supply water at low load do not prove a common root cause and do
  not share one repair that clears all four.
- **HW-0009** binds `playbooks/proof-of-operation.md` directly alongside
  this family's guide: the boiler command/proof mismatch is worked there as
  well as in the plant sequence above.
- No Boiler Control Instability cluster is created. Cycling, hunting, tracking,
  and over-staging can co-occur, but they do not share a reliable first trigger
  or one repair that clears all members.

---
schema: ocl/card/v1
kind: fault
derived_from: null
id: VAV-0010
name: Zone temperature sensor drift (neighbor-median)
equipment: vav
status: verified
phase: 3
method: statistical
severity: 3
category: COMFORT_ENERGY
confidence: LOW
estimation_method: QUALITATIVE_ONLY
source:
  - "Yang, H., Cho, S., Tae, C.-S., Zaheeruddin, M. (2008). Sequential rule based algorithms for temperature sensor fault detection in air handling units. Energy Conversion and Management 49(8), 2291-2306. doi:10.1016/j.enconman.2008.01.029 — drift as a distinct sensor-fault class detected by rule-based comparison against a reference, and the isolation caveat this card inherits"
  - "Library-authored: no reference card exists for a neighbor-comparison drift rule; name, severity, thresholds and the median reference are argued here. This is the rule VAV-0008's diagnosis 3 and faults/vav/README.md have pointed at since the CUSUM batch"
  - "Library precedent: SYS-0005 (pairwise cross-validation — this card is its fleet-referenced descendant) and FPB-0005 (one sensor against a reference), both with the ambiguous verdict this card takes, HP-0001 (commissioning parameters shipped as documented placeholders)"
  - "points/vav.points.json zone_temp_neighbor_median — the self-excluding median contract (population >= ~5 zones, divergent-purpose zones excluded) this rule stands on"
g36: null
clusters: [CLU-09]
suppresses: []
suppressed_by: []
adjudicates:
  points: [Zone_Air_Temperature_Sensor]
  verdict: ambiguous
related: [SYS-0005, SYS-0009, SYS-0010, VAV-0008]
playbooks: [sensor-drift]
operating_states: "occupied, host-enforced. Unoccupied setback diverges zones legitimately — different masses recover at different rates — so the comparison means something only while every zone is holding an occupied setpoint. The comparison has no occupancy input; the host gates the verdict while the persistence delay keeps running (contrast the VAV-0007/0008/0009 accumulators, which had to reset in-graph)."
preconditions: "The median contract does the heavy lifting — read points/vav.points.json zone_temp_neighbor_median before instantiating: the median EXCLUDES this zone (a drifting sensor must not pull its own reference), covers >= ~5 sibling zones on the same AHU, and omits zones whose setpoints legitimately diverge (server rooms, vestibules, unconditioned buffers). drift_threshold must exceed the site's occupied SETPOINT SPREAD plus normal zone-to-zone scatter: zones commanded to different setpoints differ by design, and a threshold inside that spread alarms on the design. Delivery quality is resolved before this rule runs — a held-over stale value reads as divergence, and the rule is right about the number and wrong about the sensor (SYS-0005's caveat, inherited). Per the sensor-health family's standing constraint, no other card may list this rule in its suppresses."
points:
  - Zone_Air_Temperature_Sensor
  - Median_Neighbor_Zone_Air_Temperature
outputs:
  - name: yFault
    description: True while this zone's temperature has stayed more than drift_threshold from its neighbor median, in either direction, continuously for persist_time. The verdict names THIS zone's sensor — see adjudicates
  - name: yHigh
    description: "Sub-condition flag, undelayed — the zone reads above the median by more than drift_threshold right now. Not an evaluability output; false never means NO_EVAL"
  - name: yLow
    description: "Sub-condition flag, undelayed — the zone reads below the median by more than drift_threshold. Same kind as yHigh"
params:
  drift_threshold:
    default: 3.0
    unit: "°C"
    description: "Divergence from the neighbor median beyond which this zone is the outlier. COMMISSIONING PLACEHOLDER: it must clear the site's occupied setpoint spread plus honest zone-to-zone scatter, which no source publishes as a portable number. 3.0 is deliberately wider than SYS-0005's 2.0 pair band — a median of different rooms is a looser reference than a co-located pair. One value feeds both directions through the in-graph negation."
    cxf: [highCmp.t, lowCmp.t]
  persist_time:
    default: 7200.0
    unit: s
    description: "Continuous divergence required before the alarm asserts (2 h). Drift is permanent, so latency is cheap and false positives are not: two hours rides out lunch loads, solar swings, and a propped-open door. delayOnInit = true serves the full persistence on a controller restart."
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: Zone sensing accuracy — zone control and diagnostics that use this temperature reading
  savings_range: "sensor-dependent; the recalibration itself is near-free, and the recovered waste belongs to whatever the wrong reading was driving (a zone held 2 °C cold buys cooling nobody asked for)"
  climate_sensitivity: neutral
  runtime_estimation: "none — no direct waste term. The cost of a drifted zone sensor is the conditioning bought against a false reading and the diagnostic coverage lost while it is believed; both are accounted for by the rules that read this point (Energy Impact Reference §4.4, SYS-0005's treatment)"
emissions:
  scope: "1|2"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:0cacc5d8778e25a6c2971b61d18263be28215ea261b5ed1aa24b8456b463bf91"
  engine_version: "0.13.0"
  spec_id: "spec:fnv1a128:abc6e99f022dfeef95c17107deacac3e"
  mutants: { caught: 4, total: 4 }
---

## Description

A zone temperature sensor that drifts takes its whole zone with it: the box
dutifully conditions the room to a wrong number, the occupants adjust the
setpoint to fight it, and VAV diagnostics that consume `zone_temp` inherit the error.
A single drifted sensor is invisible from inside its own control loop — the
loop closes on the sensor, so the trend looks healthy. Sibling zones on the same
air handler see the same supply air and roughly the same weather, so a zone that
reads persistently far from its neighbors' median is the outlier. The median says
which zone that is, not why. A working loop holds the reading at setpoint, so
this rule sees a drift only when the box runs out of capacity, the loop is not
holding the zone, or the occupants have moved the setpoint far enough from the
neighbors'. A box out of capacity with a true sensor trips it as easily.

## Detection Logic

```
err     = zone_temp − zone_temp_neighbor_median

yHigh   = err  > drift_threshold          this zone reads above the fleet
yLow    = −err > drift_threshold          below the fleet (in-graph negation)

yFault  = (yHigh OR yLow) continuously for persist_time
```

Block graph (`graph.cxf.jsonld`):

![VAV-0010 block graph](diagram.svg)

Six blocks; only the persistence delay has state. The median is computed by the host per the point
contract — self-excluding, so a drifting sensor cannot drag its own
reference toward itself. Trunk-level events are free immunity: a failed AHU
or a building-wide swing moves the zone *and* the median together, and the
subtraction sees only the residual (`median_moves_with_zone` pins it). The
Or sits before the single persistence delay, so a sensor that flips from
reading high to reading low without ever closing is one continuous fault.
Both comparisons are strict; equality at the threshold reads healthy.

## Possible Diagnoses

1. **Sensor drift or failed calibration** — the finding this card is named for.
   Verify with a handheld reference at the thermostat; recalibrate or
   replace, per the [sensor-drift](../../../playbooks/sensor-drift.md)
   playbook.
2. **Bad placement rather than bad electronics** — a sensor over a copier,
   in supply-air wash, or on a sun-struck wall drifts with the source, not
   with age. Same signature, different work order: move it.
3. **A genuinely divergent zone that belongs out of the population** — a
   space repurposed since commissioning (new server load, new wall). The fix
   is the median population list, not the sensor.
4. **The zone really is out of control** — starved airflow or a failed box
   holds the space off setpoint while the sensor tells the truth. The VAV
   family's own rules (VAV-0004, VAV-0008) fire alongside this one in that
   case. VAV-0008 also fires for a drifted sensor on a box at its limit, so
   only a reference reading at the thermostat separates the two.

## Energy Impact

COMFORT_ENERGY, LOW confidence, QUALITATIVE_ONLY. The drifted sensor itself
consumes nothing; the waste is whatever the wrong number drives — typically
over-conditioning of one zone and setpoint-fighting by its occupants — and
that is counted by the downstream rules that read this point. Confidence is
LOW on SYS-0005's grounds: the mechanism is literature-backed but the shipped
thresholds are placeholders with no fault-injection validation behind them
yet. Climate-neutral.

## Emissions Impact

Scope 1 or 2 by what the false reading drives (reheat vs cooling),
QUALITATIVE_EMISSIONS. No direct term; abatement rides the downstream fix.

## Deviations

- **The verdict is `ambiguous`, as on SYS-0005 and FPB-0005.** Five or more
  siblings carry a majority that a pair does not, so the median says which zone
  is the outlier. It cannot say whether that zone's sensor drifted or the zone
  itself left the group. Population size and composition are host obligations the
  graph cannot check.
- **`invalid_while_active` would silence valid alarms.** VAV-0003 and VAV-0008
  read `zone_temp`. A box out of capacity trips this rule and VAV-0008 together,
  and VAV-0008 is then right. VAV-0003 fires only between 0.5 °C above the zone's
  own heating setpoint and 0.5 °C above its cooling setpoint, where this rule can
  trip because the zone is kept at another setpoint than its neighbors, and that
  does not excuse an open reheat command.
- **The `yFault` description says that the verdict names this zone's sensor.**
  That text is part of the graph's records and has not changed. Read it as the
  point this card adjudicates; the front matter has the verdict.
- **drift_threshold 3.0 °C and persist_time 7200 s are library defaults, not
  literature values.** Yang et al. (2008) validate pairwise comparison
  thresholds on co-located AHU sensors; no source publishes a
  neighbor-median band. Shipped wider (3.0 vs the pair's 2.0) and slower
  (2 h single delay vs the pair's chained 60 + 30 min) because rooms are a
  looser reference than a shared duct; both retune at commissioning against
  the measured occupied spread.
- **One delay, not SYS-0005's chained two.** The reference specified that
  card's `drift_duration` + `AlarmDelay` split, so it was transcribed; this
  card has no source to honor and one `persist_time` is one fewer number to
  commission wrong.
- **The negation is in-graph** (`MultiplyByParameter · k = −1`) so the one
  published threshold stays positive and feeds both comparators — the same
  reason VAV-0008 keeps its constants positive rather than shipping a
  negative the retuner must remember.
- **Host-side occupancy gating, against the batch-19 precedent and for the
  house default.** The CUSUM trio gated in-graph because accumulators need
  their sums reset. This rule leaves the occupancy decision to the host
  (`operating_states: occupied`). The persistence delay does run
  through unoccupied hours — a 3 a.m. assertion is possible and the host
  discards it as NO_EVAL, which is suppression of output, not state, and
  does not guarantee a fresh two hours of occupied divergence on return.
- **`delayOnInit = true`** (CDL default `false`), the library's standing
  choice, does real work: a controller restart serves the full two hours
  before re-alarming rather than re-asserting into a zone that may have
  been fixed. The sustained high and low scenarios assert `yFault` on the
  7200 s expiry tick.
- **Severity 3, `category: COMFORT_ENERGY`, name** are library-authored;
  mirrored from SYS-0005, the nearest shipped relative. `g36: null` — G36
  has no fleet-relative sensor check.

## Notes

VAV-0003 and VAV-0008 read `zone_temp` and keep their verdicts while this rule is
active. The airflow and discharge-temperature charts do not read that point. If
VAV-0008 and this rule both assert, compare the sensor with a reference
instrument first: until then a drifted sensor and a zone that is really out of
control (diagnoses 1 and 4) look the same.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
five-other-siblings minimum; self-exclusion; setpoint-spread commissioning;
mask-only occupancy vs population restart.

**Evidence.** Median excludes the subject zone. Eligible population: at least
five other zones on the same AHU (GitHub #108 owner ruling) on occupied,
non-diverging setpoints (server rooms/vestibules/buffers excluded by record);
below five the instance is not created. drift_threshold commissioned above the
occupied setpoint spread plus scatter.

**State.** Occupied gate is mask-only exactly as the card states: verdict
withheld while unoccupied, persistence keeps running. Population/freshness
failure is different evidence: median invalid → NO_EVAL and persistence
restarts on recovery.

**Verdict.** While asserting, zone_temp is suspect, not invalid: the host keeps
evaluating the rules that read it (VAV-0003 and VAV-0008) and shows this finding
beside theirs. FPB-0005 does not invalidate its point either. SYS-0005 asks for
NO_EVAL on the rules that read either member of its pair; this card does not.
Stale held values are resolved host-side before the rule runs, never fed as
divergence.

---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0035
name: Supply air temperature too high for the zone population
equipment: ahu
status: verified
phase: 2
method: rule
severity: 3
category: COMFORT_ENERGY
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "PNNL-27338 §2.3 (High SAT AIRCx) — the two-conjunct zone-population test and its published thresholds: percent_damper_threshold 60%, percent_reheat_threshold 25%, zone_high_damper_threshold 90%, reheat_on_threshold 10%, data_window 15 min"
  - "PNNL-27338 §2.3.1 — the auto-correction bounds (SAT setpoint lowered by sat_retuning = 1 °F per cycle, floored at min_sat_stpt = 50 °F), carried here as retuning guidance rather than graph"
  - "PNNL-25985 EEM-05 (SAT reset) — the savings basis shared with AHU-0019 and AHU-0023"
  - "Sibling precedent: AHU-0019, the cold half of the same PNNL SAT AIRCx pair — graph shape, occupied gating, and the fraction-unit convention are mirrored from it; AHU-0031 for a host-derived zone aggregate as a boundary point"
  - "Library extension: the HVAC FDD Reference v1.0 ch.9 carries no high-SAT population rule — see faults/ahu/README.md"
g36: null
clusters: [CLU-02]
suppresses: []
suppressed_by: []
related: [AHU-0019, AHU-0012, AHU-0013, AHU-0023]
playbooks: [missing-reset]
operating_states: "Occupied (OS 2, 3, 4) with the supply fan running — host-gated. PNNL-27338 §2.3 states the test for a running fan; dampers parked at an unoccupied position carry no cooling demand to read."
preconditions: "AHU serving multiple zones, and both fractions aggregated by the host over the SAME zone population from the same scan — a damper fraction counted over all boxes against a reheat fraction counted over only the reheat-capable ones compares two different denominators and can change the verdict. When the zone data is missing, stale, or covers too few zones for either fraction to mean anything, the verdict is NO_EVAL, not healthy. Written for single-duct VAV AHUs whose heating happens at the terminal box (PNNL-27338 §2.3): on a unit with its own heating coil, zone reheat is no longer the whole heating story and the second conjunct loses its meaning. Hosts should also suspend evaluation through morning pull-down, which produces this exact population signature while the building is still catching up."
points:
  - Zone_Damper_Open_Fraction
  - Zone_Reheat_Fraction
outputs:
  - name: yFault
    description: True while more than damper_fraction_threshold of zones have held their dampers above the host's high-open counting threshold with fewer than reheat_fraction_threshold of zones reheating, for at least alarm_delay
params:
  damper_fraction_threshold:
    default: 0.60
    unit: "1"
    description: Fraction of served zones (0-1) above the host's high-open damper counting threshold beyond which the population is demonstrably starved for cooling. PNNL-27338 §2.3's percent_damper_threshold = 60%, against a per-zone zone_high_damper_threshold of 90% that lives in host configuration
    cxf: dmprHigh.t
  reheat_fraction_threshold:
    default: 0.25
    unit: "1"
    description: Fraction of served zones (0-1) reheating below which no zone population is asking for warmer air. PNNL-27338 §2.3's percent_reheat_threshold = 25%; the report is explicit that above it the setpoint must not be lowered
    cxf: rhtLow.t
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (30 min) — two of PNNL-27338's 15-minute data_window cycles. See Deviations for why this rule sits between the source's cadence and AHU-0019's hour
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: Supply fan power and zone comfort; secondarily the chilled-water plant, whose load moves the other way once the setpoint comes down
  savings_range: "1-4.4% of site energy for a working SAT reset, 2.5% national median (PNNL-25985 EEM-05): a population estimate, not a prediction for this site"
  climate_sensitivity: cooling-dominant
  runtime_estimation: "no direct waste term — the cost is airflow the zones would not need at a lower SAT. Preferred: matched measured fan kW — metered fan power before/after the setpoint is lowered, at comparable cooling load, zone setpoints and outdoor conditions; the fan saving is the measured difference, and the extra chiller power is counted against it. No estimate from an airflow, and no cube of one: fan power goes with the cube of speed only along a FIXED system curve, and a lower SAT lets the zone dampers close, which changes the system resistance. This rule reads no airflow, speed or power"
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:57bb6732a59810f64a437841644a172d3817cdf1a64208e18fa999c8f75f3046"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:5c40688b8c4aa31068eaabeb20a164c7"
  mutants: { caught: 4, total: 4 }
---

## Description

Most of the zones this air handler serves are holding their dampers near wide
open trying to make their space setpoints, and almost none of them are
reheating. Supply air that warm forces every box toward maximum flow to deliver
the same cooling: the zones drift off setpoint anyway, the fan runs harder than
the load requires, and the air reaching the space is wetter than it needs to be.
The low reheat fraction is the corroboration — PNNL-27338 §2.3 is explicit that
the setpoint must not be lowered while more than a quarter of the zones are
reheating, because that population is telling the opposite story. This is the
warm half of the SAT retuning pair AHU-0019 covers from the cold side, and it
costs comfort and fan energy before it costs anything else.

## Detection Logic

```
yFault = zone_dmpr_fraction_open > damper_fraction_threshold
     AND zone_reheat_fraction    < reheat_fraction_threshold
     sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0035 block graph](diagram.svg)

Two threshold tests feed one conjunction and one timer, a structure shared with AHU-0019. That rule compares the SAT setpoint and reheat fraction; this one compares the open-damper and reheat fractions. Note what this rule does *not* read: no supply
air temperature and no setpoint. PNNL-27338 §2.3 infers "too high" entirely from
the zone population, which means the rule fires just as readily on a unit that
cannot make a correct setpoint as on one whose setpoint is set wrong — AHU-0013
and AHU-0012 are the single-unit tests that split those two, and neither can see
this fault, because a unit sitting exactly on a bad setpoint looks healthy to
every sensor it owns. Both fractions are 0–1, not percent, and both comparisons
are strict, so exactly 60% of dampers open or exactly 25% of zones reheating
reads healthy. `persist` requires 30 continuous minutes, and `delayOnInit = true`
serves that window in full after a fresh start.

## Possible Diagnoses

1. **SAT setpoint parked too high** — set for a load profile that no longer
   exists, or a reset whose upper bound is above what the zones can absorb. The
   [missing-reset](../../../playbooks/missing-reset.md) playbook carries this
   heuristic verbatim at step 2.5.
2. **The AHU cannot make its setpoint** — chilled-water valve not modulating,
   chiller off, CHW pumps failing (PNNL-27338 §2.3 names all three). Identical
   population signature, entirely different work order; AHU-0013 and AHU-0012
   separate it from the AHU's own sensors, and both should be checked before
   anyone touches the setpoint.
3. **Genuine peak load** — at design conditions, wide dampers with no reheat is
   correct operation. Confirm the setpoint is not already at its low limit
   before treating this as a retuning opportunity.
4. **Starved airflow rather than warm air** — a duct static pressure setpoint
   too low leaves dampers open with the SAT perfectly correct (AHU-0001, and the
   DSP half of CLU-02 through AHU-0024).

## Energy Impact

COMFORT_ENERGY, MEDIUM confidence, PROXY_ESTIMATION. There is no waste integral
to compute here — nothing is being simultaneously added and removed, as it is on
the cold side. The cost is airflow: every zone that has to open further to
compensate for warm supply air costs fan power, and the comfort it buys is
negative, because the zones are losing the space while they do it. The preferred
estimate is matched measured fan kW: metered power before and after the setpoint
is lowered, at comparable cooling load, zone setpoints and outdoor conditions.
The airflow must not be matched, because less airflow is what the correction
brings. No cube is applied. Fan power goes with the cube of speed only along a
fixed system curve, and a lower supply temperature lets the zone dampers close,
which changes the system resistance.
Correcting the setpoint recovers 1–4.4% of site energy on the EEM-05 basis
(2.5% national median), partly offset by the extra chiller load colder air
implies — PNNL-27338 §2.3 names that trade explicitly. Cooling-dominant, and the
latent benefit of drier supply air grows with humidity.

## Emissions Impact

Scope 2, PROXY_EMISSIONS, MEDIUM confidence; no annual figure is claimed.
Convert only the measured change in kWh, net of the chiller power the correction
adds. Avoided-emissions basis: marginal operating emissions rate (MOER).

## Deviations

- **The auto-correction is card prose, not graph.** PNNL-27338 §2.3.1 lowers the
  setpoint by `sat_retuning` = 1 °F per cycle and floors it at `min_sat_stpt` =
  50 °F, guarding the low-limit thermostat and the economizer's cold-air path.
  This library detects; those bounds belong in the retune, and the floor is the
  number to check first when this rule will not clear.
- **PNNL's windowed averages are replaced by a persistence delay.** The source
  averages `percent_dmpr` and `percent_rht` over a ≥15-minute `data_window` with
  at least 5 samples. A `TrueDelay` on the conjunction is the engine-native
  equivalent and is stricter — it requires the condition to hold every tick
  rather than on average — which suits a detect-only rule that must not cry wolf.
- **`alarm_delay` = 1800 s, between the source's cadence and AHU-0019's hour.**
  One `data_window` (900 s) reproduces PNNL's correction cadence, but PNNL nudges
  1 °F while this card raises an alarm, and morning pull-down shows this exact
  signature for longer than one window. AHU-0019's 3600 s is too slow in the
  other direction: warm supply air is a comfort complaint already in progress,
  so latency has an occupant cost the cold side does not carry. Sites wanting the
  literal source cadence set 900.
- **No `sat_sp` input, unlike AHU-0019.** The source's high-SAT test reads the
  setpoint array only to decide whether auto-correction is *possible* (§2.3.3
  step 6), never as a detection term. Adding a setpoint threshold would have made
  the two cards symmetric and the rule wrong: a unit whose setpoint is correct and
  whose coil has failed is exactly the case this population test is good at.
- **Both fractions are 0–1, not percent.** The source states 60% and 25%; the
  points compared against carry unit `1`. If percentages are supplied unscaled, a damper fraction entered as 45 exceeds 0.60 and reheat entered as 10 exceeds 0.25. This can hide a fault when reheat is nonzero or create a false one when reheat is zero.
- **Per-zone counting thresholds are not parameters of this rule.** Library v1
  avoids array boundary points, so the counting happens host-side (the
  `zone_reheat_fraction` precedent AHU-0019 set). The 10% reheat threshold is
  fixed in `points/ahu.points.json`; the 90% damper threshold behind
  `zone_dmpr_fraction_open` is host configuration.
- **Boxes without a reheat coil weaken the reheat test.** They are in the divisor as
  zones that are not reheating, so the more of them the unit serves, the lower the
  share. When fewer than a quarter of the boxes have a coil, the share stays below
  0.25 with all of them at full reheat, and the test no longer holds an alarm back.
- **`confidence: MEDIUM`, against AHU-0019's HIGH.** The population evidence is
  unambiguous about the symptom and the source publishes every threshold, but
  three unrelated causes produce it (diagnoses 2–4) and the graph cannot rank
  them. `severity: 3` and `category: COMFORT_ENERGY` follow the mirror
  asymmetry: the cold side burns fuel to undo cooling, the warm side loses the
  space first and the fan bill second.
- **Strict comparisons** (`>`, `<`); the source does not specify boundary
  behavior, so the library's strict convention applies.
- **Occupied/fan-on gating and the multi-zone precondition are frontmatter**, for
  host enforcement rather than block graph, per the library's design stance.
- **`persist.delayOnInit = true`** (CDL default `false`), the library's standing
  choice: a condition already present at load waits out the full 30 minutes
  instead of alarming on the first tick after a fresh start.

## Notes

Bound to `missing-reset` rather than a playbook of its own: step 2.5 of that
playbook already carries both PNNL heuristics, this one included, and the fix is
the same trim-and-respond programming AHU-0023 asks for — from the other end of
the reset band. Run the pair. AHU-0019 firing on the same unit at a different
hour is not a contradiction; it is a reset whose band is wrong in both
directions, and CLU-02's trigger is the rule to fix. CLU-02 lists this card alongside AHU-0019 in `clusters/clusters.json`.

### Host requirements

Evaluate a single-duct VAV AHU with terminal heating only, occupied in OS 2,
3 or 4 with the supply fan running, outside morning pull-down. Record the
served zones, the per-zone damper-command counting threshold (the reheat one is
10%, see the dictionary), freshness and minimum reporting count. Compute both 0–1 fractions
from the same eligible zones on the same scan; do not narrow the reheat
denominator to the reheat-capable boxes. A box without a reheat coil counts as a
zone that is not reheating. An electric heater counts by its command, above 10% like
a valve, a staged one while any stage is on. Record how many boxes have no coil:
when fewer than a quarter have one, an alarm rests on the dampers alone.

Keep persistence across eligible scans while the high-damper fraction stays
above its graph threshold and the reheat fraction stays below its threshold.
A change in either numerator is not a reset; a false conjunct clears the
timer. Unknown or excluded operating conditions, missing, stale, thin or
mismatched aggregates, or absent commissioning criteria yield NO_EVAL and
break continuity. Restart on recovery or when the population definition,
counting criteria or bindings change.

Planned host cases ([#169](https://github.com/jscott3201/open-control-library/issues/169)):
changing numerators through alarm maturity, one fraction crossing its limit,
mismatched scans or denominators, pull-down and eligible recovery. The stamp
covers graph replay only.

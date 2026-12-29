---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0019
name: Supply air temperature setpoint too low (over-cooling)
equipment: ahu
status: verified
phase: 1
method: rule
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §9, AHU-0019"
  - "PNNL-27338"
  - "PNNL-25985 EEM-05/EEM-15"
g36: null
clusters: [CLU-02]
suppresses: []
suppressed_by: []
related: [VAV-0001, AHU-0022, AHU-0023]
playbooks: [missing-reset]
operating_states: "Occupied (OS 2, 3, 4)"
preconditions: "AHU in occupied mode and serving multiple zones; zone reheat data available and aggregated by the host into zone_reheat_fraction. When the zone data is missing, stale, or covers too few zones for the fraction to mean anything, the verdict is NO_EVAL, not healthy."
points:
  - Supply_Air_Temperature_Setpoint
  - Zone_Reheat_Fraction
outputs:
  - name: yFault
    description: True while the SAT setpoint has stayed below sat_sp_low_limit with more than reheat_fraction_threshold of zones reheating, for at least alarm_delay
params:
  sat_sp_low_limit:
    default: 12.0
    unit: "°C"
    description: Minimum recommended SAT setpoint; below this the air is colder than any zone needs
    cxf: spLow.t
  reheat_fraction_threshold:
    default: 0.5
    unit: "1"
    description: Fraction of served zones reheating (0-1) above which the cold air is demonstrably being reheated
    cxf: rhtHigh.t
  alarm_delay:
    default: 3600.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (60 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: AHU cooling + downstream VAV reheat
  savings_range: 5-15% of AHU cooling plus reheat energy (PNNL-25985 EEM-05 SAT reset + EEM-15 VAV minimum flow, combined)
  climate_sensitivity: heating-dominant
  runtime_estimation: "excess_reheat_kw = Σ over reheating zones of (rht_vlv_cmd_i/100 × vav_rht_capacity_kw_i)"
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:13b5b20ac2ef81201e0d07a8bdbe48815a87cd46ed136377159ef4cf138eeeb3"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:4efe67b4c1b654cc89a5549884b9d0cf"
  mutants: { caught: 4, total: 4 }
---

## Description

The supply air temperature setpoint sits below the minimum recommended value while a
large share of the zones served are running reheat. Air colder than any zone asked
for costs chiller energy to make and then boiler or electric reheat energy to undo,
so every degree of over-cooling is paid for twice — and the zones stay comfortable
throughout, which is why a setpoint parked at 10 °C survives for years. The
missing-reset playbook reports 74% prevalence for the combined SAT/DSP reset problem
(PNNL 151-building study); this is the CLU-02 member fault that shows the missing
reset actually costing money.

## Detection Logic

```
yFault = sat_sp < sat_sp_low_limit
     AND zone_reheat_fraction > reheat_fraction_threshold
     sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0019 block graph](diagram.svg)

Two threshold tests feed one conjunction and one timer. `spLow` watches the
setpoint, not the measured SAT: this rule is about what the sequence asked for,
while a unit that cannot hold its setpoint (AHU-0007, AHU-0013) or hunts around it
(AHU-0022) is a separate finding. `rhtHigh` supplies the corroboration that turns
"cold setpoint" into "waste" — without a reheat majority, a 10 °C setpoint may
simply be serving a high-load hour. Both comparisons are strict, so a setpoint
parked exactly on the 12 °C limit, or exactly half the zones reheating, does not
trip the rule. `persist` requires 60 minutes of continuous violation — enough to
ride out morning cool-down and the reheat spike after an occupied-mode transition —
and `delayOnInit = true` starts that full window again at a controller restart.

## Possible Diagnoses

1. SAT setpoint too aggressive — set low at commissioning and never reset since
2. SAT reset logic disabled or misconfigured (the CLU-02 root cause; confirm
   with AHU-0023)
3. A single rogue zone dragging the AHU setpoint down through the
   trim-and-respond request path — one starved or mis-sensored box can hold the
   whole system at its minimum setpoint

A setpoint that is low on purpose to dry the air, with many zones reheating, gives the
alarm on a healthy unit. Ask for the humidity needs before the setpoint is raised.

## Energy Impact

EXCESS_CONSUMPTION, PROXY_ESTIMATION. The waste is a reheat
integral: `excess_reheat_kw = Σ over reheating zones of (rht_vlv_cmd_i/100 ×
vav_rht_capacity_kw_i)`, plus the chiller energy spent making air nobody
wanted. Raising the setpoint into the reset band saves 5–15% of AHU cooling
plus reheat energy (PNNL-25985 EEM-05 SAT reset and EEM-15 VAV minimum flow
reduction, combined — the two interact, since a high minimum flow forces reheat
no setpoint change can eliminate). Heating-dominant: the reheat half of the
bill grows with hours spent below balance point.

Confidence is MEDIUM because a supply setpoint that is low on purpose to dry the air,
with many zones reheating, is a healthy state that gives the alarm.

## Emissions Impact

Scope 2, PROXY_EMISSIONS; typical 800–5,000 kg CO₂e/yr (excess
cooling plus reheat). Sites with gas or steam reheat move that half of the
inventory into scope 1; the card reports scope 2 because electric reheat and
electric chilling are the common case. Avoided-emissions basis: marginal
operating emissions rate (MOER).

## Deviations

- The reference's single 50% zone-count fraction diverges from its own PNNL source:
  PNNL-27338 §2.2.2–2.2.3 tests two quantities — zones with reheat valves open
  (>10%) exceeding 25%, AND fleet-average reheat command above 50%. This card
  follows the reference. Retuning `reheat_fraction_threshold` to 0.25 reproduces
  only the zone-count test, because `zone_reheat_fraction` counts valves above 10%.
  The fleet-average command is a separate conjunct; this graph has no such input.
- The reference counts reheating zones across a per-zone valve command array.
  Library v1 avoids array boundary points, so the host does the counting and
  feeds the scalar `zone_reheat_fraction` (flagged `derived` in the dictionary,
  same pattern as `zone_dmpr_pos_max` in AHU-0031). A zone counts as reheating
  above a 10% valve command, the default of the PNNL checks; the dictionary holds
  the number, so AHU-0019 and AHU-0035 read one value.
- **Boxes without a reheat coil can blind this rule.** They are in the divisor as
  zones that are not reheating, so the more of them the unit serves, the less the
  rule can see. With two such boxes and two at full reheat the share is 0.50 and the
  rule is silent. When half of the boxes or more have no coil, it cannot alarm.
- `reheat_fraction_threshold` is a fraction 0–1, not a percent: the reference
  states 50%, but the point compared against carries unit `1`, so the parameter
  is 0.5. Hosts feeding a 0–100 percentage fire this rule on nearly every tick.
- Both comparisons are strict (`<`, `>`); the reference does not specify
  boundary behavior, so the library's strict convention applies.
- The reference tags this fault for both AHU and RTU. This card is the AHU-family
  instance; an RTU counterpart would need the discharge setpoint and served-zone
  reheat fraction. RTU-0004 is an economizer rule.
- Operating-state gating (OS 2, 3, 4 — occupied) and the multi-zone
  precondition are declared in frontmatter for host enforcement rather than
  encoded in the block graph, per the library's design stance.
- `persist.delayOnInit = true` (Modelica/CDL default is `false`), the library's
  standing choice: a violation already present at load waits out the full
  60 minutes instead of alarming on the first tick after a controller restart.

## Notes

AHU-0023 and this rule are the two halves of the same CLU-02 story. AHU-0023 is the
statistical trigger: it tests for daily setpoint variation at or below a tolerance, not exact
constancy. This rule is the harm case: the setpoint is parked low *and* the zones
downstream are burning fuel to undo it. A setpoint fixed at 12.8 or 13 °C never
alarms here, because it is above the 12 °C limit, and AHU-0023 is the rule that
finds it. Check the SAT reset first (playbook
`missing-reset`, Step 2 "Remote fix", item 2 "If no SAT reset exists"). This rule clears
when either the low setpoint or widespread reheat condition ends. The playbook calls for
seven days of follow-up trending. High minimum flows can contribute to reheat; one box
reheating cannot by itself satisfy the rule's majority test on a multi-zone system.

### Host requirements

On a multi-zone AHU in occupied OS 2, 3 or 4, use the active cooling SAT
setpoint including reset. Record the served-zone population, per-zone freshness
limit and minimum reporting count. For each eligible scan, divide the zones with
a reheat valve command above 10% by all eligible reporting zones;
`zone_reheat_fraction` is 0–1. A box without a reheat coil is in the divisor, as a
zone that is not reheating. An electric heater counts by its command in the same
way, a staged one while any stage is on. Record how many boxes have no coil: when
half of them or more have none, this rule cannot alarm, and its silence says
nothing about the setpoint.

Keep the timer running across eligible scans while the setpoint remains low
and the fraction remains above its graph threshold, even if different boxes
are reheating or the fraction changes. A valid false conjunct clears the
timer normally. Unknown or ineligible OS, a missing, stale or too-thin
aggregate, or uncommissioned criteria yield NO_EVAL; start the delay afresh
on recovery. A changed population definition, counting criterion or point
binding also starts fresh.

Planned host cases ([#169](https://github.com/jscott3201/open-control-library/issues/169)):
changed reheat count just before alarm maturity, threshold crossing, loss and
recovery of coverage, and rebinding. The stamp covers graph replay only.

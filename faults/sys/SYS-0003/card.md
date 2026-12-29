---
schema: ocl/card/v1
kind: fault
derived_from: null
id: SYS-0003
name: Lighting on with no occupancy
equipment: sys
status: verified
phase: 2
method: rule
severity: 4
category: CRITICAL_WASTE
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §16, SYS-0003 (pdf pp. 140-141) — equation, AlarmDelay 30 min, severity 4 (info), the four diagnoses, and the whole impact profile"
  - "The reference's own provenance line for that card: Mazzetto 2025 — 1,149 occurrences in 10 months at one facility"
  - "PNNL EEM-18 (lighting occupancy sensors) — the reference's PNNL cross-reference for the 15-20% annual figure"
  - "Library precedent: AHU-0018 (the host-evaluated occupancy boolean, and the same Not/And/TrueDelay shape)"
g36: null
clusters: [CLU-04]
suppresses: []
suppressed_by: []
related: [AHU-0018, SYS-0004, SYS-0008]
playbooks: [after-hours-operation]
operating_states: "all — the conjunction is self-gating, since two of its three terms are the unoccupied test"
preconditions: "The occupancy sensor and the lighting circuit must cover the same space. This is a per-instance binding claim the graph cannot check, and getting it wrong is the rule's main false-positive path: a corridor PIR paired with an open-plan circuit reports a fault every time the corridor empties. occ_scheduled is TRUE while THAT space is meant to be in use, by hours the site enters (see the point dictionary). It is not the schedule that drives the lights, nor a copy of it, nor the AHU's: a wrong lighting schedule is diagnosis 4, and lights on a 24-hour schedule would then never alarm. A timed tenant override counts as hours of use until it ends; one without an end is a manual hold and does not count. Hours of use that were never entered, or are out of date, are NO_EVAL rather than unoccupied. There is no input for a planned lead or run-on: lights on before or after the hours of use are a finding, also when that was planned. lighting_status should be a proven circuit status (current sensor, relay auxiliary contact, panel feedback) and not the command: a command point makes this rule an audit of the BAS's intent, which is exactly the thing diagnosis 1 says has already failed. Occupancy-sensor timeout is the host's to reconcile — a sensor whose timeout is long relative to alarm_delay delays the finding, and one that drops a stationary occupant produces a fault that is true given the data and wrong about the building."
points:
  - On_Off_Status__Lighting_Equipment
  - Occupancy_Sensor
  - Occupied_Mode_Status
outputs:
  - name: yFault
    description: True while the lighting circuit has been energized with the occupancy sensor unoccupied outside the hours of use, continuously for alarm_delay
params:
  alarm_delay:
    default: 1800.0
    unit: s
    description: "Continuous persistence required before the alarm asserts (30 min). The reference's only tunable for this rule."
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: Lighting electrical energy
  savings_range: "100% of lighting energy while active; 15-20% annually (EEM-18, lighting occupancy sensors)"
  climate_sensitivity: neutral
  runtime_estimation: "waste_kw = lighting_circuit_kw"
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:e3c3a28719e0ac67d60eae46591923b5ef62e897b2f8fd9959d1a121148e0a6d"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:5ab700a75b53ef54d9de987868992b1b"
  mutants: { caught: 2, total: 2 }
---

## Description

Lights burning in an empty building after hours. The rule wants two independent
witnesses before it says the space is empty — the occupancy sensor and the
schedule — because either alone is wrong often enough to be useless: a schedule
says nothing about the person working late, a PIR says nothing about the person
sitting still. That is what makes a finding worth dispatching, and it is also
why the rule under-reports: lights on all night in a room whose sensor has
failed to a permanent "occupied" are invisible here. Prevalence is the reason
the card exists — Mazzetto (2025) logged 1,149 occurrences in ten months at a
single facility, and every hour of it is 100% waste. It is the only card in the
library that leaves the mechanical plant, and it earns its place because the
schedule that is wrong here is usually the master schedule that the air handlers
follow too (hence CLU-04) and the fix is the same BAS work order.

## Detection Logic

```
yFault = lighting_status
     AND NOT occ_sensor
     AND NOT occ_scheduled
     sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![SYS-0003 block graph](diagram.svg)

Five blocks, no arithmetic and no thresholds — every input is already a boolean,
so there is nothing to compare and nothing to tune but the delay.

Each of the three conjuncts blocks the fault by itself, and any of them going
the other way drops a live alarm on the same tick: `TrueDelay` delays the rising
edge only, so a schedule that opens mid-fault clears the finding immediately and
a later unoccupied period starts a fresh 30 minutes.

`persist` asserts at exactly `T + delayTime`, so the realized test is "lit and
unoccupied for at least `alarm_delay`" at tick resolution. Continuous
means continuous — someone crossing the room discards the elapsed time rather
than pausing it, which is the intended trade: a full timer restart per PIR trip
means an intermittent sensor produces silence rather than a stream of 30-minute
findings. `delayOnInit = true` (CDL default `false`) makes a controller restart
into an already-lit empty building wait out the full 30 minutes.

## Possible Diagnoses

The reference's four, in its order:

1. Lighting control override active — a panel in HAND, or a BACnet
   priority-array entry holding the circuit on. Most common, cheapest to fix
2. Occupancy sensor bypassed — disconnected, taped over, or decommissioned in
   software after nuisance-switching complaints
3. Timer or photocell failure — a local astronomic timeclock that drifted or
   lost its battery, or a photocell reading a lit interior
4. BAS schedule misconfiguration — the lighting schedule never edited from the
   default, or wrong holidays and time zone (the same root cause as AHU-0018)

## Energy Impact

CRITICAL_WASTE, PROXY_ESTIMATION — the reference's profile except for the method and
the confidence (see Deviations). While the fault is active the whole circuit is
waste: `waste_kw = lighting_circuit_kw`, with no thermal term and no baseline to
model. Confidence is MEDIUM because a sensor that drops a person who sits still
gives the alarm after hours (preconditions). The rule reads a circuit status, an
occupancy sensor and the hours of use, so the host supplies the power: metered, or
else from the nameplate. EEM-18 puts occupancy-based lighting control at 15-20% of
annual lighting energy. Climate-neutral: the waste scales with unoccupied hours, not
weather. The reference's severity 4 (info) against CRITICAL_WASTE answers a
different question — every kilowatt-hour is unnecessary, but nothing breaks and
nobody is uncomfortable, so it is a work order for the next scheduled visit rather
than a callout.

## Emissions Impact

Scope 2, PROXY_EMISSIONS; the reference's range is 500-5,000 kg CO₂e/yr, and its
parenthetical is the point — "lighting waste, high MOER overnight."
Avoided-emissions basis MOER (marginal). A closed schedule can include weekends and
holidays in daylight. Use the grid's marginal rate for the hours when the lights
actually run.

## Deviations

- **The estimate is a proxy
  ([#504](https://github.com/jscott3201/open-control-library/issues/504)).** The
  reference rates the estimate DIRECT_MEASUREMENT. No point of this rule measures power
  or heat: it reads a lighting status, an occupancy sensor and the hours of use, so this
  card says PROXY_ESTIMATION, and PROXY_EMISSIONS to match.
- **MEDIUM confidence, where the reference has HIGH
  ([#514](https://github.com/jscott3201/open-control-library/issues/514)).** A
  sensor that drops a person who sits still gives the alarm after hours although the
  space is not empty (preconditions).
- **Severity 4 (info).** The family index records the chapter severity.
- **`occ_scheduled` replaces the reference's schedule-evaluation call.** The
  reference writes `NOT in_occupied_schedule(current_time, occ_schedule)`, a
  function over a calendar; the block graph has no clock, so the host evaluates
  the hours (time zone, holidays, exceptions) and feeds the boolean.
  `points/sys.points.json` records it as a derived point.
- **`occ_scheduled` is the hours of use, not the lighting schedule.** The
  reference says only "occupancy schedule". Judged by the schedule that drives
  the lights, the rule cannot see that this schedule is wrong. AHU-0018 reads
  the schedule itself (`occ_schedule`), so one value must not feed both.
- **A planned lead or run-on is a finding.** The reference gives this rule no
  override input, so lights that are planned on from 07:00 to 19:00 around hours of
  use from 08:00 to 18:00 alarm at 07:30 and at 18:30 in an empty space. Time when
  people need the light, cleaning included, belongs to the hours of use.
- **One delay, not two.** This card's reference entry lists a single tunable,
  `AlarmDelay = 30 min`, so there is one `TrueDelay` and time-to-alarm is 30
  minutes flat. AHU-0018 carries a `grace_period` because its own entry gives
  it one; none was invented here to match the sibling's shape.
- **No thresholds, so the library's strict-comparison deviation does not apply.**
  Every input is a boolean and the graph contains no `Reals` block, so there is
  nothing to retune per binding.
- **`delayOnInit = true`** (CDL default `false`), the library's standing choice:
  a controller restart into an already-lit empty building waits out the full 30
  minutes rather than alarming on the first tick.
- **`TrueDelay` asserts at exactly `T + delayTime`,** so the realized test is
  "lit and unoccupied for at least `alarm_delay`" at tick resolution.
- **The rule sees status, never power.** `lighting_circuit_kw` in
  `runtime_estimation` is a host-side nameplate or metered value; no such point
  is bound and the graph produces a boolean. Accumulation is the host's.
- Operating states and preconditions are declared in frontmatter for host
  enforcement rather than encoded in the block graph. There is no NO_EVAL logic
  in the graph: it computes the fault given valid data.

## Notes

If the occupancy sensor and the hours of use disagree, either occupied signal
inhibits the alarm. Check both against actual use before changing a schedule.
When both are unoccupied but the lights stay on, compare the lighting command
with circuit status before attributing the finding to a HAND switch, a welded
relay or a local timeclock.

Where this fires alongside AHU-0018 on the same nights, treat it as one
finding. The [after-hours-operation](../../../playbooks/after-hours-operation.md)
playbook is shared for that reason, and CLU-04 exists to make the master
schedule the thing that gets fixed rather than three symptoms of it.

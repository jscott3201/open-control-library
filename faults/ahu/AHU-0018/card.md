---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0018
name: Unoccupied override — equipment running during off-hours
equipment: ahu
status: verified
phase: 1
method: rule
severity: 3
category: CRITICAL_WASTE
confidence: HIGH
estimation_method: DIRECT_MEASUREMENT
source:
  - "HVAC FDD Reference v1.0 §9, AHU-0018"
  - "PNNL-27338 §2"
  - "Mazzetto 2025"
g36: null
clusters: [CLU-04, CLU-08]
suppresses: []
suppressed_by: []
related: [SYS-0003, SYS-0004, AHU-0026]
playbooks: [after-hours-operation]
operating_states: all
preconditions: "Occupancy schedule data available and current; the host evaluates the schedule (time zone, calendar, holidays) into the boolean occ_schedule point. When schedule provenance is unknown or stale, the verdict is NO_EVAL, not healthy. This input is the schedule itself, so the rule finds a unit that does not follow it, and a schedule that is itself wrong stays invisible: a unit on a 24-hour schedule reads occupied all night and never alarms. Exclude the runs that the unit's own sequence starts outside the schedule: warm-up, cool-down, night setback or setup, and purge. The host needs to know which of these the unit has, when each one is running, and the longest time that the site allows for each. The controller's mode point says when, if it means that this run is under way and not only that the building is unoccupied; a run at fixed hours may be taken from those hours. While such a run is inside its longest time, the verdict is NO_EVAL. After that time the rule is judged again, from a fresh start, so a run that does not end is still found. If the host does not know whether such a run is under way, or no longest time is entered, the verdict is NO_EVAL."
points:
  - Fan_On_Off_Status__Supply_Fan
  - Occupancy_Command
  - Overridden_Status
outputs:
  - name: yFault
    description: True after the schedule has been unoccupied for grace_period and the fan-on, past-grace, no-override condition then persists for alarm_delay
params:
  grace_period:
    default: 1800.0
    unit: s
    description: Time after the occupied period ends before unoccupied operation counts against the rule
    cxf: unoccGrace.delayTime
  alarm_delay:
    default: 900.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: Entire AHU energy during unoccupied run
  savings_range: 3-16% site energy (PNNL-25985); 100% of AHU energy while the fault is active
  climate_sensitivity: neutral
  runtime_estimation: "waste_kw = ahu_fan_design_kw × (sf_speed/100)³ + active heating/cooling"
emissions:
  scope: "1+2"
  method: DIRECT_EMISSIONS
verified:
  content_id: "oce:canon1:3aa067c16cfe1f8e81a8ab1b4e9c89c9e80681308d5d916968a5f17a26edc6d6"
  engine_version: "0.13.0"
  spec_id: "spec:fnv1a128:58b9b49b8f8ccd7aedea4fa345859a23"
  mutants: { caught: 3, total: 3 }
---

## Description

The supply fan is operating outside the defined occupancy schedule when no
active override or demand condition justifies it. While this fault is active,
essentially the entire AHU energy draw — fan power plus any heating or cooling
of outdoor air — is waste. Roughly 15% of buildings exhibit it, usually from
schedule misconfiguration or a stuck override, and it is the trigger rule for
both the After-Hours Operation (CLU-04) and Schedule Dysfunction (CLU-08)
clusters. It is also among the fastest faults to pay back: the fix is almost
always a $0 schedule or override correction.

## Detection Logic

```
yFault = sf_status
     AND (NOT occ_schedule  sustained for grace_period)
     AND NOT override_active
     sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0018 block graph](diagram.svg)

`unoccGrace` implements the reference's grace period: the unoccupied state must
persist for `grace_period` before it counts, so normal operation continuing briefly
past schedule end never alarms. `persist` then requires the full justification-free
condition (fan on · unoccupied past grace · no override) to hold for `alarm_delay`.
Re-occupancy resets both timers; a fan stop or active override resets only the final
timer. If the fan stays on and no override intervenes, alarm maturity is 45 minutes
after schedule end. A fan starting after grace has elapsed needs only the 15-minute
alarm delay. That is every warm-up: a fan that starts two hours before occupancy
would alarm 15 minutes later, which is why the preconditions leave planned runs out.

## Possible Diagnoses

1. Schedule misconfiguration or incorrect time zone (DST mismatches are a
   common culprit)
2. Stuck override in the BAS (BACnet priority array holding the fan on)
3. Fan relay or contactor stuck closed
4. Fan control responding to a spurious occupancy signal while `occ_schedule`
   remains false and no override is reported
5. Night setback / morning warmup running too long: past the longest time that the
   site has entered for it

## Energy Impact

CRITICAL_WASTE, HIGH confidence, DIRECT_MEASUREMENT. While active, the entire
AHU draw is waste: `waste_kw = ahu_fan_design_kw × (sf_speed/100)³ + active
heating/cooling` (cubed fan law on speed; thermal penalty typically 1.5–3× the
fan energy). Savings range 3–16% of site energy (PNNL-25985 EEM-04 shortened
schedules / EEM-16 night setbacks). Climate-neutral: waste scales with
operating hours, not weather. Prevalence ~15%.

## Emissions Impact

Scope 1 + 2, DIRECT_EMISSIONS, HIGH confidence; typical 3,000–20,000 kg
CO₂e/yr (full AHU energy during unoccupied hours). After-hours waste lands in
evening/overnight hours when the marginal grid generator is often coal or gas
peaking — in solar-heavy regions the nighttime MOER can be 2–3× the midday
value, so this fault's emissions rank can exceed its energy-cost rank.
Avoided-emissions basis: MOER.

## Deviations

- The reference's logic calls `in_occupied_schedule(current_time,
  occ_schedule)` — a schedule-evaluation function over a schedule object. Our
  rule consumes the host-evaluated boolean `occ_schedule` point instead;
  schedule interpretation (time zone, calendar, holiday exceptions) is a host
  concern, consistent with this library's precondition philosophy and with
  223P/Brick having no schedule vocabulary to describe one (see
  `points/ahu.points.json` notes).
- The reference lists `grace_period` as "minutes after schedule end to allow."
  We implement it as a `TrueDelay` on the unoccupied signal, which grants the
  same grace after schedule end and equally after any occupied→unoccupied
  transition — equivalent for schedule-driven hosts, and safer for hosts that
  drive `occ_schedule` from occupancy sensing.
- The planned runs in the preconditions are a library addition
  ([#365](https://github.com/jscott3201/open-control-library/issues/365)). The
  reference's grace period counts from the end of occupancy, so it cannot cover a
  run that starts later in the night.
- `delayOnInit = true` on both timers: a controller restart mid-condition
  still waits out the full grace + persistence window (same startup-alarm
  rationale as AHU-0016).

## Notes

Remote fix succeeds ~95% of the time at $0 (schedule correction, override
release, setback enablement). When this rule fires, check SYS-0003
(lighting) and SYS-0004 (exhaust fans) — they frequently share the same
master-schedule root cause, which is why this rule triggers two clusters.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
schedule provenance/staleness; override composition; fan proof vs echo; outage
recovery.

**Evidence.** Commissioning records the schedule source itself (calendar, time
zone, holidays) with a freshness limit, the fan proof device (independent
proof, not a command echo), and override_active's composition — which point(s)
justify this fan's run (per-point role split pending GitHub #123). For each
planned run, record the point or the hours that show it and its longest time. The
[after-hours-operation](../../../playbooks/after-hours-operation.md) playbook limits
warm-up and cool-down to 1 to 2 hours. A longest time as long as the night would hide
diagnosis 5.

**State.** Unknown/stale schedule makes the verdict NO_EVAL and restarts
grace+persistence on recovery; ticks behind a schedule outage never count.
A planned run does the same. The longest time counts from the start of each run. A
run that goes on past it alarms 45 minutes later (`grace_period` + `alarm_delay`), so
an overrun shorter than that is not reported, nor are many short runs in one night.
Invalid samples are not fed and break continuity (timers restart on recovery);
rebinding starts a new instance.

**Verdict.** FAULT only with fresh schedule, proven fan, no recorded
justifying override, and no planned run inside its longest time.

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
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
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
preconditions: "Occupancy schedule data available and current; the host evaluates the schedule (time zone, calendar, holidays) into the boolean occ_schedule point. When schedule provenance is unknown or stale, the verdict is NO_EVAL, not healthy. Exclude the runs that the unit's own sequence starts outside the schedule: warm-up, cool-down, night setback or setup, and purge. The host needs to know which of these the unit has, when each one is active, and the longest that each one can take. The controller's mode point says when, if it means that this state is active and not only that the building is unoccupied; a run at fixed hours may be taken from those hours. A run starts in an unoccupied period when the fan is on and one of these states is reported. It goes on until the fan has been proven off for at least 5 minutes or occupancy begins. A flag that drops out, a lost sample, a shorter stop, or one state after another does not start a new run. Where states follow each other, the longest time entered among them counts, so where a setback can pass into warm-up without a stop of the fan, enter one that covers both. While such a state is active and its run is inside the longest time, the verdict is NO_EVAL. After that time the rule is judged again, from a fresh start, whatever the flag says, so a run that does not end is still found. A warm-up, cool-down or purge before occupancy that cannot be read can only run within its longest time before the next occupied period: the verdict is NO_EVAL in that window, and the rule is judged for the rest of the night. The next occupied period comes from the schedule that gives occ_schedule; where the host does not know it, the verdict is NO_EVAL. A setback, setup or night purge that cannot be read is NO_EVAL throughout. So is a unit for which it is not known which of these runs it has, or for which a longest time is missing."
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
  runtime_estimation: "waste_kw = metered fan power + active heating/cooling. Without a meter, ahu_fan_design_kw × (sf_speed/100)³ is only an estimate of the fan power: a cube of speed along a fixed system curve"
emissions:
  scope: "1+2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:3aa067c16cfe1f8e81a8ab1b4e9c89c9e80681308d5d916968a5f17a26edc6d6"
  engine_version: "0.14.0"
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
6. Wind or stack pressure, through an open damper, that holds an airflow or pressure proof
   on while the fan stands still. Nothing is broken. Measure the motor current

## Energy Impact

CRITICAL_WASTE, PROXY_ESTIMATION. While active, the entire
AHU draw is waste: the metered fan power plus the active heating or cooling
(thermal penalty typically 1.5–3× the fan energy). The rule reads a fan status, the
schedule and an override flag, so the host supplies both terms. Without a meter,
`ahu_fan_design_kw × (sf_speed/100)³` is only an estimate of the fan power: a
cube of speed along a fixed system curve. Savings range 3–16% of site energy
(PNNL-25985 EEM-04 shortened
schedules / EEM-16 night setbacks). Climate-neutral: waste scales with
operating hours, not weather. Prevalence ~15%.

Confidence is MEDIUM because the rule takes the run status alone as the sign that the fan
runs. Wind or stack pressure, through an open damper, can hold an airflow or pressure
proof on while the fan stands still (diagnosis 6).

## Emissions Impact

Scope 1 + 2, PROXY_EMISSIONS; typical 3,000–20,000 kg
CO₂e/yr (full AHU energy during unoccupied hours). After-hours waste lands in
evening/overnight hours when the marginal grid generator is often coal or gas
peaking — in solar-heavy regions the nighttime MOER can be 2–3× the midday
value, so this fault's emissions rank can exceed its energy-cost rank.
Avoided-emissions basis: MOER.

## Deviations

- **The estimate is a proxy
  ([#504](https://github.com/jscott3201/open-control-library/issues/504)).** This card
  said DIRECT_MEASUREMENT and DIRECT_EMISSIONS before. No point of this rule measures
  power or heat: it reads a fan status, the schedule and an override flag, so it now
  says PROXY_ESTIMATION and PROXY_EMISSIONS.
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
- The 5 minutes that the fan must be proven off before a run ends are a choice of the
  library. A healthy setback stays off longer between two runs, and one false status would
  otherwise start the longest time again.
- `delayOnInit = true` on both timers: a controller restart mid-condition
  still waits out the full grace + persistence window (same startup-alarm
  rationale as AHU-0016).

## Notes

Remote fix succeeds ~95% of the time at $0 (schedule correction, override
release, setback enablement). When this rule fires, check SYS-0003
(lighting) and SYS-0004 (exhaust fans) — they frequently share the same
master-schedule root cause, which is why this rule triggers two clusters.

The `occ_schedule` input is the schedule itself, so the rule finds a unit that does not
follow it. A schedule that is itself wrong stays invisible: a unit on a 24-hour schedule
reads occupied all night and never alarms.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
schedule provenance/staleness; override composition; fan proof vs echo; outage
recovery.

**Evidence.** Commissioning records the schedule source itself (calendar, time
zone, holidays) with a freshness limit, the fan proof device (independent
proof, not a command echo), and override_active's composition — which point(s)
justify this fan's run (per-point role split pending GitHub #123).

**What the site needs.** Settle these at commissioning. They decide whether this rule
can give a verdict on the unit at all.

- Which planned runs the unit has. A run that it does not have never blocks the rule.
- For each one, the point or the hours that show when it is active. A warm-up, cool-down
  or purge before occupancy without either still leaves the rest of the night judged. A
  fan that somebody switches on inside that window is then not found. A setback, setup
  or night purge without either keeps the rule silent on this unit for good.
- For each one, the longest time that the sequence can take, including the first start
  after a weekend or a holiday. On a Guideline 36 sequence that is 3 hours for warm-up and
  cool-down (§5.4.6.2 and §5.4.6.3 in the 2018 edition). A shorter time makes a healthy
  unit alarm after a cold weekend. The 1 to 2 hours in the
  [after-hours-operation](../../../playbooks/after-hours-operation.md) playbook are a
  target for the repair, not the value to enter here. A time as long as the night would
  hide diagnosis 5. Where a setback can pass into warm-up without a stop of the fan, the
  two are one run, so enter a time that covers both.
- The start of the next occupied period, from the schedule that gives `occ_schedule`.

**State.** Unknown/stale schedule makes the verdict NO_EVAL and restarts
grace+persistence on recovery; ticks behind a schedule outage never count.
A planned run does the same. Keep one clock for each run. Only a fan proven off for 5
minutes or the start of occupancy stops it: one false off status does not, nor a lost
sample of the fan or of the mode, nor a flag that drops. Otherwise a setback flag that
comes back every 70 minutes would hide a fan that is on all night. A healthy setback
that stops the fan each time starts a new clock each time. A run that goes on past its
longest time alarms 45 minutes later (`grace_period` + `alarm_delay`), so an overrun
shorter than that is not reported, nor are many short runs in one night.
Invalid samples are not fed and break continuity (timers restart on recovery);
rebinding starts a new instance.

**Verdict.** FAULT only with fresh schedule, proven fan, no recorded
justifying override, and no planned run inside its longest time. Show with NO_EVAL
which run or fact is the reason, for example "setback status not readable".

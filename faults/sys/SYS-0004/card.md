---
schema: ocl/card/v1
kind: fault
derived_from: null
id: SYS-0004
name: Exhaust fan running during unoccupied hours
equipment: sys
status: verified
phase: 2
method: rule
severity: 3
category: CRITICAL_WASTE
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §16, SYS-0004 (pdf pp. 141-142) — equation, AlarmDelay 15 min, severity 3 (warning), the four diagnoses, and the whole impact profile"
  - "The reference's own provenance line for that card: Mazzetto 2025"
  - "PNNL EEM-07 (exhaust fan control); PNNL-25985 for the 0.5-3% site figure; PNNL RetuningOpps S08 for the ~35% prevalence"
  - "Library precedent: AHU-0018 (host-evaluated occupancy boolean, override conjunct, Not/And/TrueDelay shape)"
g36: null
clusters: [CLU-04, CLU-08]
suppresses: []
suppressed_by: []
related: [AHU-0018, SYS-0003, SYS-0008]
playbooks: [exhaust-fan-schedule-misalignment, after-hours-operation]
operating_states: "all — the conjunction is self-gating on unoccupied hours with no override"
preconditions: "demand_override_active must aggregate EVERY legitimate hold on this fan before the rule is trusted: kitchen hood interlock, restroom or locker-room call, fume-hood or lab makeup, DCV purge, night flush, planned start before use, post-occupancy runout. The site enters a longest time for the planned start and for the runout: with a start of 8 hours and a runout of 6 around 10 hours of use, a fan that runs for 24 hours never alarms. A manual hold in the controller is not a legitimate hold: one that somebody forgot is diagnosis 2, and in this input it would hide itself. The graph receives only the aggregate Demand_Override_Status, so it cannot check that the host wired them all in, and each one missed is a nightly false positive with a real reason behind it. Fans that must run continuously by code — general lab exhaust, elevator machine rooms, battery and chemical storage — are not instances of this rule at all, and are excluded by not binding them rather than by anything the graph does. ef_status should be proven run status (current switch, differential pressure, VFD run feedback), not the start command, since diagnosis 3 is a relay that closed without being told to. occ_scheduled is TRUE while the space this fan serves is meant to be in use, by hours the site enters (see the point dictionary); a fan that serves several zones is in use while any of them is. It is not the schedule that drives the fan, nor a copy of it: a wrong fan schedule is diagnosis 1, and a fan on a 24-hour schedule would then never alarm. A timed tenant override counts as hours of use until it ends; one without an end is a manual hold and counts neither there nor in demand_override_active. Hours of use that were never entered, or are out of date, are NO_EVAL rather than unoccupied."
points:
  - Fan_On_Off_Status__Exhaust_Fan
  - Occupied_Mode_Status
  - Demand_Override_Status
outputs:
  - name: yFault
    description: True while the exhaust fan has been proven running outside the hours of use with no demand override active, continuously for alarm_delay
params:
  alarm_delay:
    default: 900.0
    unit: s
    description: "Continuous persistence required before the alarm asserts (15 min). The reference's only tunable for this rule."
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: Exhaust fan energy + conditioning
  savings_range: "100% fan energy while active; 0.5-3% site energy (PNNL-25985, EEM-07); ~35% prevalence (PNNL RetuningOpps S08)"
  climate_sensitivity: heating-dominant
  runtime_estimation: "waste_kw = metered fan power + conditioning penalty. Without a meter, ef_rated_kw × (ef_speed/100)³ is only an estimate of the fan power: a cube of speed along a fixed system curve"
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:524869bde1ab7565836bb4d5b3561038fceb6a796333333a12c4eea28878f4d6"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:755c892c98c87a71744d0effb622d273"
  mutants: { caught: 2, total: 2 }
---

## Description

An exhaust fan running all night in an empty building. The fan's own kilowatts
are the small half of the bill: every cubic metre it throws away is replaced by
outdoor air pulled through whatever the envelope offers, and that air gets
conditioned — or it does not, and the building sits at negative pressure until
morning with the heating plant chasing infiltration it was never sized for.
That is why the reference calls a fan motor's waste heating-dominant. It is also
unusually common: PNNL's retuning survey puts exhaust-fan schedule problems in
roughly 35% of buildings, because exhaust fans are commissioned by a different
trade than the AHU, often sit on their own timeclock, and appear on no graphic.
The third term is where the engineering is — plenty of after-hours exhaust is
correct, so the rule only accuses a fan running with nothing claiming
responsibility for it.

## Detection Logic

```
yFault = ef_status
     AND NOT occ_scheduled
     AND NOT demand_override_active
     sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![SYS-0004 block graph](diagram.svg)

Five blocks, all boolean: no thresholds, nothing to retune but the delay.

Each conjunct blocks the fault by itself. An override that expires while the fan
keeps running starts the clock from the expiry, not from the start of the run.
The reverse edge is instant — `TrueDelay` delays only the rising edge, so a
matured finding drops on the tick the occupied period opens.

`persist` asserts at exactly `T + delayTime`, so the realized test is "running
unoccupied and unjustified for at least `alarm_delay`" at tick
resolution, and an interruption discards the elapsed time rather than pausing
it. `delayOnInit = true` (CDL default `false`) makes a controller restarting at
02:00 into a running fan wait out the full 15 minutes.

Fifteen minutes is the reference's number and it is short for this library
(most rules hold for 30). The condition it guards is a discrete state rather
than a noisy analog signal, so the delay buys immunity to short legitimate runs
and to a status point that flickers at startup, and nothing else.

## Possible Diagnoses

The reference's four, in its order:

1. Schedule misconfiguration — the fan's schedule was never built, or is a copy
   of an occupied-hours-plus-buffer schedule nobody trimmed. Most common, $0
2. Override stuck in the BAS — a manual hold or a BACnet priority-array entry
   from a service call that nobody released
3. Fan relay stuck closed — the controller is commanding off and the fan runs
   anyway, the case that separates a proven `ef_status` from a command point
4. Interlock with the AHU not configured — the fan has no relationship to the
   air handler it belongs with, which is SYS-0008's subject

A fifth is the library's: wind or stack pressure, through an open damper, holds an airflow
or pressure proof on while the fan stands still. Nothing is broken. Measure the motor
current before the schedule or the relay is changed.

## Energy Impact

CRITICAL_WASTE, PROXY_ESTIMATION — the reference's profile except for
the method (see Deviations).
The waste is the metered fan power plus the conditioning penalty, the thermal
cost of replacing what went out the roof. The rule reads a fan status, the hours of use
and an override flag, so the host supplies both terms. Without a meter,
`ef_rated_kw × (ef_speed/100)³` is only an estimate of the fan power: a cube of
speed along a fixed system curve. PNNL-25985
puts EEM-07 at 0.5-3% of site energy, modest per fan and additive because
buildings have many of them and roughly a third have the problem. Climate
sensitivity is heating-dominant: the fan does not care about the weather, the
makeup air does, and an unbalanced building in January pays for every cubic
metre twice — once to heat it and once in perimeter complaints next morning.

Confidence is MEDIUM because the rule takes the run status alone as the sign that the fan
runs. Wind or stack pressure, through an open damper, can hold an airflow or pressure
proof on while the fan stands still (Possible Diagnoses).

## Emissions Impact

Scope 2, PROXY_EMISSIONS; the reference's range is 200-2,000
kg CO₂e/yr covering the fan plus the conditioning penalty. Avoided-emissions
basis MOER (marginal) — the unoccupied schedule can include daylight hours, and
marginal emissions depend on the region and actual operating hours. The conditioning half is Scope 1 wherever the makeup
air is heated by a fuel-fired plant; the reference assigns the whole card Scope
2 and this transcribes that assignment rather than splitting it.

## Deviations

- **The estimate is a proxy
  ([#504](https://github.com/jscott3201/open-control-library/issues/504)).** The
  reference rates the estimate DIRECT_MEASUREMENT. No point of this rule measures power
  or heat: it reads a fan status, the hours of use and an override flag, so this card
  says PROXY_ESTIMATION, and PROXY_EMISSIONS to match.
- **`occ_scheduled` replaces the reference's schedule-evaluation call.** The
  reference writes `NOT in_occupied_schedule(current_time, occ_schedule)`, a
  function over a calendar. The block graph has no clock, so the host evaluates
  the hours and feeds the boolean; `points/sys.points.json` records it as a
  derived point.
- **`occ_scheduled` is the hours of use, not the fan's schedule.** The reference
  says only "occupancy schedule". Judged by the schedule that drives the fan, the
  rule cannot see that this schedule is wrong. AHU-0018 reads the schedule itself
  (`occ_schedule`), so one value must not feed both.
- **`demand_override_active` labels `oco:Demand_Override_Status`.** The class
  describes the aggregate, but only the host can check that every hold is wired.
  That responsibility lands in `preconditions` rather
  than in the graph: the rule treats "no override" as "no justification," and a
  site that has not wired every legitimate hold into that one boolean gets
  nightly false positives it will learn to ignore.
- **Planned start and run-on go into `demand_override_active`.** The reference
  names demand alone. A fan that is planned on from 07:00 to 19:00 around hours of
  use from 08:00 to 18:00 alarms at 07:15 and at 18:15 without them. The point
  dictionary says what belongs in this input and what does not.
- **One delay, not two.** The reference lists a single tunable for this rule,
  `AlarmDelay = 15 min`, so there is one `TrueDelay` and no grace period. The
  sibling AHU-0018 has a `grace_period` because its own entry gives it one;
  none was invented here to match.
- **No thresholds, so the library's strict-comparison deviation does not apply.**
  Every input is a boolean and the graph contains no `Reals` block.
- **`delayOnInit = true`** (CDL default `false`), the library's standing choice:
  a controller restarting at 02:00 into a running fan waits out the full 15
  minutes rather than alarming on its first tick.
- **`TrueDelay` asserts at exactly `T + delayTime`,** so the realized test is
  "running unoccupied and unjustified for at least `alarm_delay`" at
  tick resolution.
- **Overlaps SYS-0008 and neither rule suppresses the other.** A fan running
  unoccupied with its AHU off satisfies this rule and SYS-0008's condition 1
  at once; this one alarms at 900 s and that one at 2700 s. Both findings are
  true and they carry different fixes — turn the fan off after hours here,
  synchronize it with the AHU there — so `suppresses` stays empty both ways and
  CLU-08 groups them. Whether the cluster should promote one to trigger is a
  `clusters/clusters.json` question for whoever owns that file (CLU-08's trigger
  today is AHU-0018).
- **The rule sees run status, never speed or power.** `ef_speed` and
  `ef_rated_kw` in `runtime_estimation` are host-side; no such point is bound,
  and a VFD-driven fan idling at 20% trips this rule exactly as hard as one at
  full speed, although its motor draws far less. Accumulation and ranking are
  the host's.
- Operating states and preconditions are declared in frontmatter for host
  enforcement rather than encoded in the block graph. There is no NO_EVAL logic
  in the graph: it computes the fault given valid data.

## Notes

Trend the fan's status against the AHU's for a week before touching anything.
Three patterns come out of that plot with different fixes: a fan running 24/7
has no schedule at all, a fan that stops hours after the AHU has a schedule
copied and never trimmed, and a fan starting at odd hours is following an
override or a local switch. Only the first two are $0.

Where the finding is a local timeclock or a wall switch outside the BAS, the fix
is not a schedule edit. The
[exhaust-fan-schedule-misalignment](../../../playbooks/exhaust-fan-schedule-misalignment.md)
playbook files that case under Step 2 "Remote fix", item 3 "For exhaust fans controlled by
standalone timers", and it is not one — someone
has to stand at the panel. Bringing the fan under BAS control is a small capital
job, worth saying so in the work order rather than discovering it on site.

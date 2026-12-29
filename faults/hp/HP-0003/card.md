---
schema: ocl/card/v1
kind: fault
derived_from: null
id: HP-0003
name: Reversing valve fault
equipment: hp
status: verified
phase: 2
method: rule
severity: 2
category: CRITICAL_WASTE
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §11, HP-0003"
  - "Barandier & Mendes 2024"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [HP-0001, HP-0002, HP-0006, HP-0007]
playbooks: [heat-pump-faults]
operating_states: "heating and cooling, compressor running (host-gated)"
preconditions: "The compressor must be running. A heat pump idling on its indoor fan drifts its discharge toward room temperature, which reads as too warm for cooling and too cold for heating at the same time, so an unrunning unit must not be evaluated. The host must map its own mode enum onto heating_mode_code and cooling_mode_code and must report NO_EVAL — not healthy — for every other mode it can command (off, auto, emergency heat, dehumidify): the graph is structurally silent on codes it does not carry. Defrost is the sharp case: during a defrost cycle the unit deliberately runs the reversing valve in cooling while mode_command still reads HEATING, so the host should gate this rule on defrost_status. The rule survives a normal defrost only because alarm_delay outlasts it — see Deviations. Auxiliary heat can lift the supply air above sat_heating_min while the valve is stuck in cooling. Do not stop the rule for it, because an alarm in heating is right with or without it. But while heating is commanded, a quiet result is NO_EVAL, not healthy, as long as auxiliary heat runs, for alarm_delay after it stops, and wherever the host cannot read whether it runs. Commissioning records once whether the unit has auxiliary heat; a unit without it needs nothing, and cooling is not affected. sat must be trustworthy; nothing in this rule cross-checks it, and a discharge sensor reading 15 °C low fabricates a heating-mode fault on a healthy unit."
points:
  - Mode_Command
  - Supply_Air_Temperature_Sensor
outputs:
  - name: yFault
    description: True while the discharge temperature has contradicted a settled mode command continuously for at least alarm_delay
params:
  heating_mode_code:
    default: 1
    unit: "1"
    description: Value of mode_command meaning HEATING
    cxf: kHeat.k
  cooling_mode_code:
    default: 2
    unit: "1"
    description: Value of mode_command meaning COOLING
    cxf: kCool.k
  sat_cooling_max:
    default: 18.0
    unit: "°C"
    description: Discharge temperature above which the unit is not cooling, judged after the mode has settled. ADOPTED — the reference states no default (see Deviations)
    cxf: satHigh.t
  sat_heating_min:
    default: 28.0
    unit: "°C"
    description: Discharge temperature below which the unit is not heating, judged after the mode has settled. ADOPTED — the reference states no default (see Deviations)
    cxf: satLow.t
  mode_switch_settle_time:
    default: 600.0
    unit: s
    description: How long a mode command must stand before the discharge temperature is judged against it (10 min); binds both selector timers
    cxf: [heatSettled.delayTime, coolSettled.delayTime]
  alarm_delay:
    default: 900.0
    unit: s
    description: Continuous contradiction required before the alarm asserts (15 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: Heat pump — running in the wrong mode
  savings_range: 20-50% of mode energy while the unit runs against its command
  climate_sensitivity: both
  runtime_estimation: "waste_kw = hp_capacity_kw × (1 + 1/COP) — the delivered heat (or cooling) that has to be undone plus the electricity spent delivering it"
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:617cce91fc4600f6730cdfb848c67a11177b3e214f1383147a45f10f7b3e1904"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:b95aea87a1fd719bd915ae4e13caab1c"
  mutants: { caught: 4, total: 4 }
---

## Description

A heat pump is one refrigeration circuit run in either direction, and the
reversing valve chooses the direction. When the valve does not shift, the unit
keeps doing what it was doing last: cooling a building that asked for heat, or
heating one that asked to be cooled. Nothing looks broken — the compressor runs,
the fans run, the controller reports the mode it commanded — and the zone
thermostat responds by asking for more of what it is already not getting. That
feedback loop is why this is severity 2. The unit is not merely inefficient, it
is adding load in the wrong direction, so whatever else serves the space pays to
undo the work; the reference's estimator `hp_capacity_kw × (1 + 1/COP)` is
exactly that accounting.

## Detection Logic

```
in_heating = (mode_command = heating_mode_code) held for mode_switch_settle_time
in_cooling = (mode_command = cooling_mode_code) held for mode_switch_settle_time

heat_bad   = in_heating AND sat < sat_heating_min
cool_bad   = in_cooling AND sat > sat_cooling_max

yFault     = (heat_bad OR cool_bad) sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![HP-0003 block graph](diagram.svg)

`kHeat` and `kCool` decode `mode_command` through two `Integers.Equal`
selectors, and each selector passes through its own `TrueDelay` before it is
allowed to judge anything. That settle delay is the whole reason the rule can be
this simple: for ten minutes after a changeover the duct is still full of air
from the previous mode, and a unit that switched correctly looks exactly like a
unit that did not.

The two temperature tests are absolute limits rather than a comparison against
return air, because `rat` is not among the points the reference gives this rule.
`satHigh` and `satLow` are strict, so a discharge sitting exactly at 18.0 °C in
cooling or 28.0 °C in heating reads healthy. Between the limits, 22 °C is too warm for cooling and too cool for
heating. Either settled command therefore starts the alarm timer.

`anyBad` ORs the two branches so one output covers both directions, and
`persist` requires 15 continuous minutes. The chain matters more than either
delay alone: from a cold start in a bad mode the alarm lands at 1500 s, so
a bad discharge present from startup must last 25 minutes. In an already
settled mode only the 15-minute alarm delay remains (see Deviations).

## Possible Diagnoses

1. Reversing valve stuck or failed — usually mechanically seized; replacement
   runs $500–$2,000 plus refrigerant recovery
2. Reversing valve solenoid failure — the cheap end ($100–$300), and the one the
   playbook's click test isolates in a minute
3. Wiring issue between the controller and the solenoid: the valve is fine and
   never got the signal
4. Refrigerant charge too low for the valve to shift — the valve needs a
   pressure differential to move, so check charge before condemning the valve
5. Sequencing error upstream of the valve — the unit faithfully executing a mode
   the building did not want, usually a stuck `mode_command` in the BAS priority
   array

Auxiliary heat can hide the first four in heating. Replayed with heating commanded and
the valve stuck in cooling, supply air at 12 °C alarms after 25 minutes. With auxiliary
heat that lifts it to 30 °C the rule is silent; at 26 °C it still alarms. When the
auxiliary heat stops, the alarm comes 15 minutes later, so heat that always comes on again
within 15 minutes hides the valve for good. The supply air also takes a few minutes to
cool after the heat stops, and the 15 minutes start only when it is below
`sat_heating_min`. For those few minutes before the alarm the rule can read healthy. To find
a stuck valve sooner, switch the auxiliary heat off and
compare supply air with return air.

## Energy Impact

CRITICAL_WASTE, PROXY_ESTIMATION. The reference gives 20–50% of mode energy and the
estimator `waste_kw = hp_capacity_kw × (1 + 1/COP)`, counting both the misdirected
thermal output and the electricity that produced it. PROXY because the rule sees a
command and a temperature, not capacity or power — `hp_capacity_kw` and `COP` come
from the nameplate or from HP-0001's fitted baseline. The cost depends on how long
the fault ran and what else was compensating. Confidence is MEDIUM because a
discharge sensor that reads far too low gives the alarm in heating on a healthy
unit, and nothing in the rule cross-checks it (preconditions). Both climates: a heat
pump has two ways to be in the wrong mode and this rule watches both.

## Emissions Impact

Scope 2, PROXY_EMISSIONS; typically 1,000–6,000 kg CO₂e/yr while a unit runs in the
wrong mode — the largest single-fault range in the heat pump chapter. An
all-electric heat pump puts the whole impact in scope 2, and the avoided-emissions
basis is the marginal operating emissions rate (MOER): a valve stuck in heating on a
hot afternoon draws its worst power at the hour the grid is dirtiest.

## Deviations

- **`sat_cooling_max` and `sat_heating_min` are adopted, not transcribed.** The
  reference's equation names both, but its tunables table lists only
  `mode_switch_settle_time` and `AlarmDelay`. The playbook states the test
  relative to return air, which this card's point list does not carry, so fixed
  limits stand in: 18.0 °C is above any plausible cooling discharge (10–14 °C)
  and below occupied space temperature, 28.0 °C is below any plausible heating
  discharge (30–45 °C) and above room temperature. Both are judgment calls and
  both are wrong for low-lift and inverter-driven units at part load, which
  produce discharge temperatures near room temperature — retune or accept false alarms when a healthy discharge falls between
  the limits.
- **The reference's "`mode_command` changed AND after `mode_switch_settle_time`"
  becomes a dwell test, not an edge test.** The block graph has no "time since
  last change" quantity, so the condition is expressed as the selector having
  been continuously true for the settle time. The two agree where it matters —
  any change flips at least one selector and restarts its timer — and the dwell
  form is stronger at boot, where `delayOnInit = true` makes a unit already
  sitting in a mode wait out the settle rather than be judged on its first tick.
- **A normal defrost cycle is ridden out by `alarm_delay`, and only just.**
  During defrost the unit reverses into cooling while `mode_command` still reads
  HEATING, so `heatSettled` is already mature and `satLow` goes true as soon as
  the discharge cools; only the 15-minute `persist` stands between a defrost and
  a false alarm, and HP-0002 puts `max_defrost_duration` at exactly 15 minutes.
  Hosts should gate on `defrost_status` or raise `alarm_delay` above their unit's
  longest legitimate defrost. A cold-weather cycle reaching 15 minutes also starts HP-0002's
  duration branch, but its alarm requires another 30 minutes unless another
  anomaly has already started persistence.
- **`rat` is not consumed**, because the reference's required points for this
  card are `mode_command` and SAT only and the HP dictionary carries no `rat`
  entry to bind. Recorded as the obvious upgrade if it gains one: `sat > rat` in
  cooling / `sat < rat` in heating needs no adopted constants and has no dead
  band.
- **The 1/2 mode encoding is this library's convention**, matching the point
  dictionary's `mode_command` entry, and both codes are parameters (`kHeat.k`,
  `kCool.k`) so a host with its own enum rebinds constants rather than editing
  the graph. Precedent: AHU-0029's `expected_mode`.
- **An unmapped `mode_command` leaves the rule structurally silent.** Both
  selectors go false and no discharge temperature can raise a fault, however
  wrong it is. That silence is NO_EVAL, not a health claim, and the host must
  treat it as such — the same stance as AHU-0029, which faces the identical gap.
- **Strict comparisons at both limits.** CDL Reals has no `GreaterEqual` or
  `LessEqual`, so a discharge sitting exactly on a limit is not a fault. The
  disagreement is measure-zero on a real-valued signal, and both sides of both
  limits are pinned.
- `delayOnInit = true` on all three timers (CDL default is `false`), the
  library's standing choice: a unit already in the wrong mode when the controller
  restarted waits out the settle and the alarm delay instead of alarming on the
  first tick.
- Operating states (compressor running) and the defrost exclusion live in
  frontmatter for host enforcement rather than in the block graph, per the
  library's design stance.
- Frontmatter `clusters` is empty: the reference lists no cluster for this fault
  and this card does not invent one. The relationship to HP-0001 and HP-0002
  is carried by `related` and the shared playbook.
- The reference publishes no test vectors for this card; every scenario in
  `vectors.json` is authored from the equation.

## Notes

The [heat-pump-faults](../../../playbooks/heat-pump-faults.md) playbook orders
the service. Step 1 "Verify the fault", item 5 "Reversing valve", is the manual version
of this rule — command a mode change, wait ten minutes, compare the discharge against
return air. Step 3 "On-site service", item 4 "Reversing valve", is the diagnosis: listen
for the solenoid click first, because no click is a $100–$300 solenoid rather than a
$500–$2,000 valve body; then the wiring; then the charge. Expect company — a valve
failing to shift cleanly usually degrades COP first, so HP-0001 may be reporting on the
same unit, and a unit short enough of charge to stall the valve is short enough to lose
its COP. Fix the charge before replacing anything.

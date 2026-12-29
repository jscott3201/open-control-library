---
schema: ocl/card/v1
kind: fault
derived_from: null
id: TOWER-0001
name: Tower approach high at fan capacity
equipment: tower
status: verified
phase: 2
method: rule
severity: 3
category: EFFICIENCY_LOSS
confidence: LOW
estimation_method: PROXY_ESTIMATION
source:
  - "Library-authored: no reference chapter covers cooling towers — the TOWER family opens with this card (see faults/tower/README.md)"
  - "cxf-library simulation study — tools/simharness/README.md, 'Tower groundwork (condenser-loop stats)': 4-climate healthy-operation approach envelope; the fan-at-capacity gate is that study's design result and the band's only quantitative grounding"
  - "BEE Best Practice Manual: HVAC Chillers (2006) §2.8 — approach and range defined and ranked, one worked design point (26 °C wet-bulb, 3 °C approach); design guidance, no fault band (paraphrased)"
  - "DOE FEMP/PNNL, O&M Best Practices Guide Release 3.0 §9.5 and PNNL-13890 §7.5 — causes of poor tower performance (scale, clogged nozzles, poor airflow); fouling's symptom named as a larger water-to-refrigerant temperature difference, with no magnitude attached (paraphrased)"
  - "Sibling precedent: HP-0001 (commissioning-placeholder parameters, y…Ok evaluability output), HW-0004 (library-extension framing)"
g36: null
clusters: [CLU-10]
suppresses: []
suppressed_by: []
related: [TOWER-0002, TOWER-0003, TOWER-0007, TOWER-0008, TOWER-0005, CHW-0005]
playbooks: [cooling-tower-performance]
operating_states: "Cooling season, tower rejecting heat: condenser water pumps running and the fan cell(s) serving the sensed water commanded on. The at-capacity half of that state is in-rule (tower_fan_speed); the tower-on half is host-enforced, and a tower that has just started needs its loop to turn over before approach means anything."
preconditions: "tower_leaving_temp must be the COLD water leaving the tower basin, the water that goes on to enter the chiller condenser — which is why the dictionary grounds it as brick:Entering_Condenser_Water_Temperature_Sensor. Bind the warm return instead (tower_entering_temp, or the chw dictionary's cwst, the same physical stream) and approach reads several degrees high forever: a permanently faulted tower that looks like a working rule. oa_wetbulb is the weak input. Almost no site has a wet-bulb sensor, so it is a host psychrometric derivation from dry-bulb, humidity and station pressure — a multivariable calculation, least accurate near saturation, which is exactly when a tower matters most. Its error passes into approach one-for-one against a 5 K band, so the host must document the routine and its accuracy, and must not resample stale humidity into a live derivation. tower_fan_speed must be a real variable-speed feedback for the cell(s) whose water is being measured: a single- or two-speed fan reads 100% whenever it runs, the gate then admits every part-load hour, and the rule degenerates into the un-gated form the simulation study rejects. On a multi-cell tower sensed only at the common headers, all cells must be staged together and the speed bound must be the least-loaded cell's — one cell off or ramping makes the header approach a mixture that belongs to no tower. approach_high_band must be set from this tower's commissioned design approach before any verdict means anything; the shipped 5.0 K is a placeholder (see Deviations). The verdict is NO_EVAL while oa_wetbulb is below the lowest wet-bulb temperature that the site has entered for this tower, and the rule starts fresh when oa_wetbulb is back at that value or above it. Cool air takes up less heat for each kelvin, so a clean tower at full fan has a larger approach in cool weather and would alarm. The value is the lowest wet-bulb temperature at which the clean tower, with the fan at fan_capacity_threshold, design water flow and its highest load, stays below approach_high_band by at least the error of the measured approach (oa_wetbulb and tower_leaving_temp together). It comes from the performance data of the tower or from a measurement on the clean tower, never from the controller. When in doubt enter a higher value. If the value is not known, the verdict is NO_EVAL (Host requirements). The host applies this condition itself: yWetBulbOk does not cover it. Evaluability of the wet-bulb input is signalled in-rule by yWetBulbOk; when it is false the verdict is NO_EVAL, not a healthy tower."
points:
  - Entering_Condenser_Water_Temperature_Sensor
  - Outside_Air_Wet_Bulb_Temperature_Sensor
  - Motor_Speed_Sensor__Cooling_Tower_Fan
outputs:
  - name: yFault
    description: True while the tower's approach has stayed above approach_high_band with the fan above fan_capacity_threshold, continuously for at least alarm_delay
  - name: yWetBulbOk
    description: Evaluability signal — true while the computed approach is positive, the thermodynamic floor evaporative cooling cannot cross. False means the wet-bulb derivation (or a water temperature sensor) is wrong and the verdict is NO_EVAL; the host must ignore yFault
params:
  approach_high_band:
    default: 5.0
    unit: "°C"
    description: "Approach above which a tower at capacity is judged degraded. PER-TOWER SITE CONFIGURATION AND A COMMISSIONING PLACEHOLDER — no literature fault band exists (see Deviations). Retune to roughly 2 × this tower's commissioned design approach, measured at full fan with the design flow; the shipped 5.0 K is 2 × the 2.5 K class of design approach a modern tower is selected for, and sits above the ~2.3 K healthy p95 the simulation study observed at design-like loaded conditions."
    cxf: appHigh.t
  fan_capacity_threshold:
    default: 95.0
    unit: "%"
    description: "Fan speed above which the tower is treated as out of capacity, so approach becomes diagnostic. 95% leaves a little headroom for a drive that never quite commands 100%; lower it toward 90% for a drive that tops out short, and never set it low enough to admit ordinary part-load operation — that is the whole design of the rule."
    cxf: fanMax.t
  alarm_delay:
    default: 1800.0
    unit: s
    description: "Continuous high approach at capacity required before the alarm asserts (30 min). Shorter than the library's usual hour because the fan gate already excludes part-load operation and the at-capacity window itself may only last an hour or two on a shoulder-season peak."
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: Chiller compressor energy via condenser lift (the tower fan is already at capacity and spends nothing extra)
  savings_range: "2-4% chiller power per °C of added lift (BEE 2006; the DOE/PNNL O&M guides' chiller chapter gives 1.2-1.7% per °F split by compressor type, reciprocating to centrifugal) — so a tower running 3 K above its commissioned approach costs roughly 6-12% of chiller power while it does"
  climate_sensitivity: cooling-dominant
  runtime_estimation: "waste_kw ≈ chiller_kw × lift_sensitivity × (approach − design_approach), with lift_sensitivity 0.02-0.04 per K. chiller_kw and the design approach are neither points of this rule nor of the tower dictionary, so the host supplies both; the approach term is the difference the graph already computes."
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:b49e312092da1ef0d390112cad5d9533ddb502a4abf63da4ae7b90a1ecff3662"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:1cd0c8e9b8b2ce6223d2a0f805cb1cf7"
  mutants: { caught: 3, total: 3 }
---

## Description

A cooling tower pushes its leaving water down toward the ambient wet-bulb, and
how close it gets — the approach — measures whether the fill, the water
distribution and the airflow still do what they were bought to do. Scale,
clogged spray nozzles, blocked air inlets and recirculated discharge air all
read the same way: more air needed than before for the same water. A
variable-speed fan hides every bit of that. At part load the drive backs off and
approach rides wherever the control loop is satisfied, so a large approach
often means a lightly loaded tower rather than a dirty one. Cool weather makes
the approach of a clean tower larger too. So this rule asks the question only
when the fan has nothing left to give and the air is warm enough: approach above
the band **while the fan is at capacity** is then the tower failing to deliver,
and the chiller pays for it.

## Detection Logic

```
approach = tower_leaving_temp − oa_wetbulb

yWetBulbOk = approach > 0                            (false ⇒ host reports NO_EVAL)
yFault     = approach > approach_high_band
             AND tower_fan_speed > fan_capacity_threshold,
             sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![TOWER-0001 block graph](diagram.svg)

The fan conjunct is not a data-quality gate but the rule's premise: the study
behind this card measured a healthy approach of 1.6 to 13.3 K over six runs, four
climates in July and two of them in January (`tools/simharness` README, "Tower
groundwork"). Fan speed, load and wet-bulb all differ between those runs, and the
study does not separate them. An ungated threshold inside that span alarms on
healthy towers in half the fleet, and one above it never fires anywhere. The fan
conjunct settles the fan speed, and the host settles the wet-bulb
(preconditions). Both conjuncts compare strictly, so a tower exactly on the band,
or a drive exactly at 95%, reads healthy.

`wbOk` tests the sign of the same difference: a tower cannot make water colder
than the wet-bulb, so a non-positive approach means the psychrometric derivation
or a water sensor is wrong and the silence underneath is NO_EVAL. It is a
boundary output only — it cannot change `yFault`, since a non-positive approach
already fails the high test.

`persist` requires 30 continuous minutes and carries `delayOnInit = true`; its
falling edge is immediate, and fans backing off at the end of the day is the
ordinary way this alarm clears with nothing fixed.

## Possible Diagnoses

1. Scale or biological fouling on the fill — the classic cause, and the one the
   O&M guides name first; usually accompanied by a water-treatment record that
   stopped being kept
2. Clogged or broken spray nozzles, or a distribution basin flooding to one
   side — the fill only works where the water actually falls
3. Air-side blockage: plugged inlet louvers, collapsed drift eliminators, debris
   screens, or a new structure that has put the tower into its own discharge
4. Fan or drive not delivering the airflow the command implies — slipping belt,
   worn gearbox, blade pitch drifted, or a motor running backwards after service
5. Condenser water flow above design, which lowers the range and raises the
   approach a little: by 12 to 22% at 1.5 times the flow in our calculation, so
   it is rarely the whole reason (TOWER-0002 reads the range, and flow is the
   first thing to check when both fire)
6. A tower now undersized for the load on it — added chiller capacity, a
   changed process, or a derate the selection never carried
7. A wet-bulb derivation reading low, which inflates approach with no physical
   change at all; `yWetBulbOk` only catches the opposite error

A condenser water setpoint that the tower cannot reach is not a cause. It keeps
the fan at full speed for nothing, and the fix is the setpoint
(`cooling-tower-performance`, Step 2D "Performance degradation", item 1 "For approach
high"). But it does not raise the approach: at or above the lowest wet-bulb
temperature a clean tower stays below the band.

## Energy Impact

EFFICIENCY_LOSS, PROXY_ESTIMATION. The fan is already at capacity, so the fault
costs nothing extra on the tower side — the whole bill is the chiller's, which sees
warmer condenser water and lifts against it at roughly 2–4% more power per K (BEE
2006; the DOE/PNNL O&M guides' chiller chapter gives 1.2–1.7%/°F split by compressor
type). A tower 3 K off its commissioned approach therefore costs something like
6–12% of chiller power for as long as it stays at capacity, which is the hottest and
most expensive hours of the year. The sensitivity ratio is well corroborated.
Confidence is LOW because the alarm is only a hint, and no repair should be ordered
on it before a check on site: the three sources read for this card give no approach
at which a tower counts as degraded (Deviations), so the band is a commissioning
number rather than a published one, and a wet-bulb derivation that reads low gives
the alarm on a clean tower (diagnosis 7).

## Emissions Impact

Scope 2, PROXY_EMISSIONS. All of it is chiller electricity, so the basis is the
marginal operating emissions rate, and the fault concentrates in exactly the hours a
summer-peaking grid is dirtiest — the avoided emissions are worth more than the
annual-average kWh figure implies. No published emissions range exists for tower
degradation; the estimate is the host's chiller kW times its own factors.

## Deviations

- **The band is a commissioning placeholder and its fault-side corroboration is
  pending.** Three sources were read for a degraded-approach magnitude — BEE
  2006, PNNL-13890, and DOE/PNNL O&M Best Practices 3.0 — and all three are
  silent: they give design approach bands and named causes of poor performance,
  never a number at which approach becomes a fault. The only quantitative
  grounding under the shipped 5.0 K is this library's own 4-climate simulation
  envelope (`tools/simharness/README.md`, "Tower groundwork"), which measures
  healthy operation, not faulted. A CTI or ASHRAE tower-chapter source is the
  outstanding gap; until it is read, treat `approach_high_band` the way
  HP-0001 asks its baseline coefficients to be treated — as a value the site
  must set, not a value the library has established.
- **The fan-at-capacity conjunct is the study's design result, not a
  convenience.** Healthy approach ran 1.6–13.3 K across Miami, Atlanta, Tucson
  and Buffalo, with Miami and Tucson in January too, from fan speed, load and
  wet-bulb together. So no fixed ungated threshold is defensible. At design-like
  loaded conditions healthy p95 was ~2.3 K, which is what makes the gated form
  thresholdable at all, in warm weather. The vector
  `part_load_high_approach_stays_silent` pins an 8 K healthy approach staying
  silent at 60% fan.
- **`fan_capacity_threshold = 95%` is adopted, and it is what a two-speed tower
  breaks.** The simulation ran variable-speed cells; the number is a judgment
  about drive headroom rather than a measured line. A single- or two-speed fan
  reads full speed whenever it runs, which silently restores the ungated rule —
  that limit is `preconditions` text because no block can see it.
- **`yWetBulbOk` is an evaluability output that is deliberately not wired into
  the conjunction.** With any positive band, a non-positive approach already
  fails the high test, so an `And` term would add a block and change no verdict.
  What the flag buys is the distinction a host cannot otherwise make: a quiet
  rule because the tower is fine, versus a quiet rule because the psychrometric
  input is nonsense.
- **That sign test only catches one direction of wet-bulb error.** A derivation
  reading too high shrinks approach and, far enough, inverts it — caught. A
  derivation reading too low inflates approach and produces a false fault that
  looks exactly like fouling — not caught by anything in the graph, and the
  reason the derivation's accuracy is a precondition rather than a footnote.
- **The validity floor is 0 K and is not exposed as a card parameter.** It is
  the thermodynamic limit of evaporative cooling, not a tunable, and it is CDL's
  own `GreaterThreshold` default, which SCHEMA.md says to leave unwritten. A
  small negative tolerance for sensor noise would read better on a real site but
  would need a negative parameter, which this library ships only where a fitted
  sign demands it (HP-0001's regression slope).
- **`alarm_delay = 1800 s` departs from the hour its siblings use.** CHW-0004
  and HW-0004 require 60 minutes because their gates admit a lot of ordinary
  operation; here the fan gate already excludes part-load operation, and a
  full-capacity window on a shoulder-season afternoon can be shorter than the
  alarm delay itself. Thirty minutes still covers a staging transition and a
  load step.
- **There is no range or flow conjunct, so a flow fault can read as a tower
  fault.** Condenser flow above design raises approach a little without any tower
  degradation (diagnosis 5), and the tower dictionary carries no flow point to
  test it with.
  TOWER-0002 measures the range half of that signature and the playbook orders
  flow before fill; folding both into one card would have produced a rule that
  alarms on neither cleanly.
- **Severity 3, `method: rule` and `phase: 2` are library choices.** No
  reference chapter or index covers cooling towers — there is nothing to
  transcribe and nothing whose severity column to follow. The classification
  follows the sibling condenser-side cards: a degradation that costs money
  continuously and threatens nothing.
- **Guideline 36 looks at another quantity.** ASHRAE Guideline 36-2018
  addendum x, §5.20.18.6, FC#14, also judges a tower at full fan speed, but it
  compares the condenser water supply temperature with the lowest design
  temperature of the chillers. It reads no wet-bulb temperature, so it does not
  give an approach. This is as of that addendum; the later editions have not been
  read for this card.
- **`clusters: [CLU-10]`.** This rule triggers the condenser-side cluster.
  CHW-0005 is a member because a fouled condenser raises the same lift, and
  TOWER-0002 for the order of the work: the flow is settled before the tower is
  blamed.
- `persist.delayOnInit = true` (CDL default `false`), the library's standing
  choice: a tower already over the band at controller restart waits out the full
  30 minutes rather than alarming on the first tick.
- No published test vectors exist for this fault — there is no published
  algorithm — so every scenario in `vectors.json` is authored from the equation
  and replayed against the pinned engine rev.
- Operating states and preconditions are declared in frontmatter for host
  enforcement rather than encoded in the block graph, per the library's design
  stance.

## Notes

Read `yWetBulbOk` before `yFault`, and read the fan speed before either: this
alarm ends every evening when the load falls away and the fans back off, and
nothing about that is a repair. Trend approach against wet-bulb over a week of
full-capacity hours before dispatching anyone — a tower whose approach has
drifted up season over season at matched wet-bulb is fouling. One that reads high
only in cool weather is partly fouled, or the value entered for the lowest
wet-bulb temperature is too low. Compare it with the clean tower at the same
wet-bulb.

Where CHW-0005 fires and this card does not, the fouling is on the condenser
tubes rather than in the tower; where both fire, do the water treatment first,
since the same water made both deposits.

### Host requirements

**The lowest wet-bulb temperature.** Below it a clean tower at full fan has a large approach too,
because saturated air takes up 4.2 kJ/kg for each kelvin at 25 °C but only 2.3 kJ/kg at 10 °C. The
maker's curve or table gives the approach of the clean tower at each wet-bulb temperature. Read it
for the fan at `fan_capacity_threshold`, design water flow and the highest load. Enter the lowest
wet-bulb temperature at which that approach is below `approach_high_band` by at least the error of
the measured approach, which is the error of `oa_wetbulb` and `tower_leaving_temp` together. When in
doubt enter a higher value, because a lower one gives false alarms.

The margin belongs on the approach, not on the wet-bulb temperature. A sensor error goes in full into
the approach, but it takes 3 to 4 K of wet-bulb temperature to change the approach of the clean tower
by 1 K. So for each kelvin of error the value entered rises by 3 to 4 K. If the data hold only for
100% fan speed, add 1 K to the value for a threshold of 95%. Both figures are calculated for the two
assumed towers below.

Without performance data or a measurement the verdict is NO_EVAL. The design wet-bulb temperature is
no substitute. It would give no false alarm where `approach_high_band` lies above the design approach
by more than that error, but the rule would find almost nothing. In our calculation 0.4 to 5% of a
year was left, and a tower with half of its transfer units had no alarm in ten years.

Two tower models, a Merkel calculation and YorkCalc, gave two assumed clean towers twice their design
approach at a wet-bulb temperature 11 to 15 K below the design one, at full load. Other designs can
lie outside that range, and it is calculated and not measured. So take the value from the tower's own
data.

**What it costs.** Only a part of the year can be judged, and a degraded tower is found later in a
cool climate. The larger the error of the measured approach, the smaller that part. This is
calculated for the two assumed towers and ten years of assumed weather, with `approach_high_band` at
twice the design approach:

| Error of the measured approach | Part of a year that is judged, design approach 2.5 K | The same, design approach 3.9 K |
|---|---|---|
| 0.5 K | 19 to 33% | 29 to 41% |
| 1.0 K | 12 to 24% | 23 to 37% |
| 1.5 K | 6 to 16% | 17 to 31% |

So a better pair of sensors buys judged time: at 0.5 K instead of 1.5 K the first tower is judged two
to three times as long. Look at the sensors before you give up on the rule at a site.

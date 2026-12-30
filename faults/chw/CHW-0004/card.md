---
schema: ocl/card/v1
kind: fault
derived_from: null
id: CHW-0004
name: Chilled water low delta-T syndrome
equipment: chw
status: verified
phase: 2
method: rule
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §13 (ch. 'Chilled Water Plants', pdf pp. 122-123), CHW-0004"
  - "PNNL-27338 §3"
  - "PNNL-25985"
g36: null
clusters: [CLU-06]
suppresses: []
suppressed_by: []
related: [CHW-0001, CHW-0003, AHU-0014, FCU-0004]
playbooks: [low-delta-t]
operating_states: "chilled water plant producing, with chiller_load above min_load_for_eval — yLoadOk checks load; the host confirms that the plant is producing"
preconditions: "chwst, chwrt and chiller_load must describe the same hydraulic loop at the same moment. On a primary/secondary plant that is the precondition most often violated: the chiller's own entering/leaving temperatures see primary flow and read a healthy delta-T while the secondary loop that actually serves the coils is short-circuiting through the decoupler, which is the fault. Bind the temperatures where the coils are — the secondary supply and return headers on a decoupled plant, the chiller connections on a variable-primary one — and bind chiller_load from the same plant. Both temperatures must be in °C (the rule converts nothing) and design_delta_t must be this loop's design value, not the shipped 5.6 °C, before any verdict means anything. The rule needs a loop whose flow falls with the load. Where the flow stays constant, the delta-T falls with the load instead: at 45% load a healthy plant then has 45% of its design delta-T, and it would alarm after 60 min. So the site enters the lowest flow of this loop as a share f of its design flow, from the design or from a measurement on a loop that is known to be sound. With constant flow, or where this is not known, f is 1. It is also 1 where constant-speed pumps start in stages and the flow is constant between the stages (Host requirements). min_load_for_eval must be at least f × (100 × low_dt_fraction + m), and never below the shipped 40%. The margin m is the larger of 10 and 100 × e / design_delta_t, where e is the sensor error of the delta-T, 0.5 K if it is not known. With the shipped values that is 60% for constant flow. At or below the floor the verdict is NO_EVAL (yLoadOk). It is a floor on the load of the loop: where the loop has more than one chiller, chiller_load must be the cooling output of the whole loop in percent of its design load, whatever f is. If the host only has the load of one chiller, the verdict is NO_EVAL while another one runs (Host requirements). Motor current is not the cooling output, and a part load from a chiller controller counts as motor current until the site has checked it. With either, the verdict is NO_EVAL at every flow until the site has entered how far it reads too high, as the highest value over the condenser water temperatures at which the chiller runs, and NO_EVAL while more than one chiller runs (Host requirements). The two sensors must also be in the right places: nothing in the rule can tell a swapped supply/return pair from a genuine low delta-T (see Deviations), and a supply sensor reading high biases delta-T low in exactly the direction that alarms. Sensor calibration is worth confirming before a first deployment, because a 0.5 K offset on a 2.8 K trip line is 18% of the decision. Evaluability is signalled in-rule by yLoadOk: when it is false the verdict is NO_EVAL, not a healthy plant."
points:
  - Leaving_Chilled_Water_Temperature_Sensor
  - Entering_Chilled_Water_Temperature_Sensor
  - Chiller_Load_Sensor
outputs:
  - name: yFault
    description: True while the chilled water delta-T has stayed below design_delta_t × low_dt_fraction with the chiller loaded above min_load_for_eval, continuously for at least alarm_delay
  - name: yLoadOk
    description: Evaluability signal — true when chiller_load is above min_load_for_eval, the load below which a small delta-T says nothing about the plant. False means NO_EVAL and the host must ignore yFault
params:
  design_delta_t:
    default: 5.6
    unit: "°C"
    description: "Design chilled water delta-T (the reference's 5.6 °C = 10 °F). PER-LOOP SITE CONFIGURATION — read it off the plant's design documents; a 6.7 K (12 °F) plant and a 4.4 K (8 °F) plant are both common and neither is served by the shipped value."
    cxf: designDt.k
  low_dt_fraction:
    default: 0.5
    unit: "1"
    description: "Fraction of design delta-T below which the plant is faulted (the reference's 50%). Kept as its own parameter rather than folded into the trip line so that a site can retune the tolerance and the design value independently — see Deviations."
    cxf: lowDtLimit.k
  min_load_for_eval:
    default: 40.0
    unit: "%"
    description: "Load of the loop at or below which delta-T is not evaluated. The reference's min_load_for_eval: where the flow does not fall with the load, a lightly loaded plant has a small delta-T because there is little load, not because anything is wrong. Raise it as the preconditions say for a loop with constant flow (at least 60%), with a high minimum flow, or with only the motor current as the load."
    cxf: loadOk.t
  alarm_delay:
    default: 3600.0
    unit: s
    description: "Continuous low delta-T at load required before the alarm asserts (60 min). The reference's AlarmDelay, renamed to the library's convention"
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: CHW pump energy + staging inefficiency
  savings_range: "5-15% pump energy; forces extra pumping"
  climate_sensitivity: cooling-dominant
  runtime_estimation: "excess_pump_kw ≈ chw_pump_kw × (design_dt − actual_dt) / design_dt — the reference's formula. chw_pump_kw is not one of this rule's points and is not in the CHW dictionary, so the host supplies it; actual_dt is the delta-T the graph already computes"
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
validation:
  - kind: simulation_fpr
    harness: simharness/v1
    date: 2026-12-29
    fleet: "Example model ASHRAE901_OfficeLarge_STD2019_Denver.idf (ExampleFiles) with the weather file USA_CO_Golden-NREL.724666_TMY3.epw (WeatherData), both as shipped with EnergyPlus 25.1.0. The weather is Golden, Colorado, not Denver. 6 to 12 July, plant mode at 60 s"
    scenarios: 1
    failures: 0
    notes: "No alarm at the secondary supply and return headers, where this card asks for the temperatures. The replay used the design delta-T of this loop, 8.33 °C from the EnergyPlus sizing results, so the rule could alarm after 60 minutes without a break below 4.165 °C. The longest such time was 9 minutes, and the lowest delta-T in the windows was 3.53 °C. Gated on the cooling output of both chillers together in percent of the design load of the loop, 2,102 kW from the same sizing results, with the floor at 40%: 11 windows with 2,315 ticks of 60 s, each window from 1800 s after the load passes the floor. The rule judged in all of them (yLoadOk). It could alarm in 1,985 of them, because the first 30 minutes of each window come less than 60 minutes after the load passed the floor. An example of a wrong binding, not counted here: read at the primary loop in the same week, with the floor left at 40%, where that loop needs 60%, the delta-T was below 4.165 °C for up to 43 minutes without a break. That gave no alarm either, but it was much closer to one. The harness refuses a model with chillers on two loops, so this run says nothing about such a plant. 6 to 12 January has no window above the floor and is not counted. Engine at commit e0f3815f. Worked out by evidence/CHW-0004/simulation-fpr.sh. It replaces a run that used the shipped 5.6 °C and the temperatures of the primary loop"
verified:
  content_id: "oce:canon1:cf1b2a775db0fc32628b2a82ffeb8634f2a571f78f0ec4a735f61778d007fd1e"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:337ea496e6f58e08b0d06ddba5813df2"
  mutants: { caught: 3, total: 3 }
---

## Description

A chilled water plant is sized on a temperature difference, not on a flow.
Design the coils for 5.6 K between supply and return and the pumps move enough
water to carry the peak load; let that difference fall to 2 K and the same load
needs nearly three times the flow, so the pumps run faster, the second pump
starts, and eventually a second chiller comes on to make water the first could
have made if the water had come back warm enough to use. That is low delta-T
syndrome, and its signature is that nothing looks broken — every zone is
comfortable and the only symptom is a plant working much harder than the
building it serves. It is measured at the plant because that is where the
individual causes add up: a bypassing three-way valve, a fouled coil, a filter
nobody changed, each too small to see from the AHU that owns it.

## Detection Logic

```
delta_t   = chwrt − chwst
low_limit = design_delta_t × low_dt_fraction        (5.6 × 0.5 = 2.8 K)

yLoadOk = chiller_load > min_load_for_eval          (false ⇒ host reports NO_EVAL)
yFault  = delta_t < low_limit AND yLoadOk,
          sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![CHW-0004 block graph](diagram.svg)

`designDt` and `lowDtLimit` assemble the trip line inside the graph rather than
shipping a pre-multiplied 2.8, so both of the reference's numbers survive as
independent `set_param` targets; they are retuned for different reasons.

`lowDt` is strict, so a plant sitting exactly on the trip line reads healthy,
and the boundary is bit-exact rather than approximate: 5.6 halved is the double
nearest 2.8, which a realistic temperature pair can reach exactly, so the
comparison is decided by the strictness and not by rounding. `loadOk` is the
reference's `min_load_for_eval` and the whole NO_EVAL story — at 20% load and
constant flow a healthy plant makes a delta-T of about 1 K, and exposing the
conjunct as `yLoadOk` lets the host tell that from a plant that is loaded and
fine. `persist` requires 60 continuous minutes and carries `delayOnInit = true`;
low delta-T is a plant condition, and anything shorter is a valve stroking or a
coil catching up.

## Possible Diagnoses

From the reference's CHW-0004 card, without its last cause (see Deviations):

1. Three-way valve bypass allowing CHW to short-circuit, on a loop that is meant
   to have variable flow — the classic cause, and worst as the building unloads,
   because that is when the bypass is widest
2. AHU/FCU coil fouling, so the water leaves the coil colder than it should.
   AHU-0014 and FCU-0004 see this from the air side, one unit at a time
3. Low airflow across cooling coils — dirty filters, a slow fan, a closed damper
4. CHW valve leaking or stuck partially open — the same arithmetic as a bypass
   valve with a different part number
5. A `design_delta_t` that the installed coils were not selected for — the site
   value is wrong, not the loop. This one is the library's

Causes 1 through 4 are local defects this plant-level rule aggregates: a building
with forty coils can reach the trip line with four misbehaving and thirty-six
fine, which is what makes the finding hard to chase and worth having.

## Energy Impact

EXCESS_CONSUMPTION, MEDIUM confidence, PROXY_ESTIMATION. The reference's
estimator is `excess_pump_kw ≈ chw_pump_kw × (design_dt − actual_dt) / design_dt`
— a plant at 2.8 K on a 5.6 K design spends about half its pump energy on water
that comes back too cold to be worth moving — with a published range of 5–15% of
pump energy. That understates the cost: the expensive consequence is staging, a
second chiller serving a load the first could have carried, and the compressor
energy dwarfs the pumps. The reference names "staging inefficiency" without
putting a number on it and neither does this card, because the number depends on
the plant's staging logic. Confidence is MEDIUM because the finding is
plant-level and the repair is not. Cooling-dominant.

## Emissions Impact

Scope 2, PROXY_EMISSIONS, MEDIUM confidence; the reference's typical range is
200–2,000 kg CO₂e/yr for pump and staging inefficiency together, on a marginal
operating emissions rate basis. All of it is purchased electricity, so the scope
does not vary by site the way a heating fault's does, and the timing works
against the building: low delta-T bites hardest on the hottest afternoons, which
are also the hours when the marginal generator is dirtiest.

## Deviations

- **The trip line is assembled in the graph rather than folded into a
  threshold.** A single `Reals.LessThreshold` with `t = 2.8` would compute the
  same verdict with one block instead of three and would lose both of the
  reference's tunables — a site with a 6.7 K design could no longer change it
  without recomputing the product, and the 50% fraction would stop being visible.
  Precedent: VFD-0002's assembled speed floor, which adds two constants where
  this rule multiplies, because the reference's composition is a product.
- **Strict `<` at the trip line.** The reference writes `<` too, and CDL `Reals`
  has no `LessEqual` in any case, so a plant at exactly 2.8 K reads healthy. The
  disagreement is measure-zero, and the on-the-line vector uses a 5 °C supply
  temperature rather than the published vectors' 6 °C for an arithmetic reason:
  8.8 − 6.0 lands two binary64 ulps above 2.8 and would have pinned the wrong side.
- **Strict `>` at the load floor, same treatment.** The reference writes
  `chiller_load > min_load_for_eval`, so a chiller at exactly 40% is NO_EVAL.
- **The load floor depends on the lowest flow of the loop.** The reference has
  one floor for every loop. 40% is right only where the flow falls with the load:
  with constant flow the trip line lies at 50% load, so a healthy plant alarms
  between 40% and 50%. The graph has no flow input, so the site raises
  `min_load_for_eval` (Host requirements).
- **`yLoadOk` is the library's shape for the reference's NO_EVAL row.** The
  reference writes the load test as a conjunct of the fault condition and
  publishes a NO_EVAL vector for it; the graph computes that conjunct and
  additionally exposes it as a boundary output, which adds no logic and changes
  no verdict. It is a comparison of an input against a parameter rather than an
  echo of an input, which is what SCHEMA.md asks. Same stance as HP-0001's
  `yPowerOk`.
- **Nothing guards against an inverted delta-T.** A swapped supply/return pair,
  or sensors on the wrong side of a decoupler, produces a negative delta-T that
  is below any positive trip line and alarms permanently. The block set could
  express a guard, but suppressing negative delta-T would also suppress the
  genuine short-circuit case on a plant whose sensors are fine, so the honest
  answer is a documented blind spot. Commissioning check: swap the leads and
  watch the sign, once, before trusting the rule.
- **The rule is blind to which coil is responsible, and to how many.** That is
  the reference's design rather than a simplification — the individual coil
  faults are usually too small to detect one at a time, which is why the syndrome
  is measured in the return header. AHU-0014 and FCU-0004 are the coil-side
  rules worth running alongside it; neither is wired to this one.
- **Persistence stands in for averaging.** The rule consumes instantaneous points
  and the reference specifies no averaging, so a delta-T alternating above and
  below the line every 20 minutes never accumulates the hour and never alarms,
  though a plant spending half its day low is a genuine finding. A steady
  syndrome — a bypassing valve or a fouled coil — reads the same either way.
- **`AlarmDelay` is renamed `alarm_delay`.** The reference's tunables table
  spells the fault-persistence parameter in G36's PascalCase while spelling its
  three neighbours in snake_case; the library uses `alarm_delay` throughout and
  the value is unchanged at 60 min.
- `persist.delayOnInit = true` (CDL default `false`), the library's standing
  choice: a plant already below the line at controller restart waits out the full
  hour rather than alarming on the first tick.
- **A system oversized for its load is no longer a cause.** The reference lists it.
  Such a loop mostly runs at a low load, and there the rule does not judge. Above
  the floor a healthy loop stays over the trip line whatever its size. Replayed with
  a loop at 15 to 45% of its design load: no alarm. HW-0004 leaves the cause out for
  the same reason.
- **`chiller_load` is the load of the loop, as the delta-T is.** The reference
  names the load of one chiller and does not address a plant with several. There
  the load of one machine says too much: with two equal chillers, one of them at
  50% is a loop at 25%, and a healthy loop can be below the trip line. So this card
  asks for the output of the whole loop, not for the lead chiller or the highest
  load (Host requirements).
- **Three published test vectors, the rest authored.** The reference publishes
  normal delta-T, low delta-T and low load (NO_EVAL); all three are transcribed
  into `vectors.json` and pass. The remainder — the trip line and load floor
  boundaries, the mid-run collapse and recovery edges, the evaluability release,
  the intermittent case and the swapped-sensor blind spot — are library-authored.
- **The chapter's Notes line for this fault is truncated in the source
  extract.** It reads "One of the most common and costly CHW plant issues.
  Forces" and stops. Nothing here depends on the missing clause: the "forces
  extra pumping" reading in `energy_impact.savings_range` comes from the
  chapter's own Savings Range row, which is complete.
- **`clusters: [CLU-06]` is the existing cluster set's membership, not this
  card's authorship.** `clusters/clusters.json` already lists this fault as a
  member of "Chilled Water Plant Inefficiency" with CHW-0001 as the trigger,
  and that cluster's `playbook` slug resolves to
  `playbooks/chiller-efficiency.md`.
- **`playbooks` cites `low-delta-t`,** the reference's own playbook, whose
  Applies-To row names this card directly.
- Operating states and preconditions are declared in frontmatter for host
  enforcement rather than encoded in the block graph, per the library's design
  stance. Severity 3, `method: rule` and the fault name are the reference's
  chapter 13 card.

## Notes

Source-pointer precision: the reference's ch.13 card cites "PNNL-27338 §3", but
in PNNL-27338's own numbering the low delta-T algorithm sits in the hot-water
distribution chapter (§4.6), and that document names chilled-water diagnostics
as future work. The citation is an analog/pattern source — the HW delta-T
algorithm mirrored to CHW — not a CHW-specific specification.

Read `yLoadOk` before `yFault`. A plant that is off, or coasting through a mild
morning at 25% load, holds `yLoadOk` false for hours, and every `yFault = false`
underneath it means "not evaluated" rather than "delta-T is fine".

Trend delta-T against plant load for a week before sending anyone: a delta-T
that degrades as the building unloads points at bypass and leaking control
valves, while one that is flat and low across the range points at fouling or at
a wrong `design_delta_t`. On a loop with constant flow the delta-T
always falls with the load, and that is no finding. Then check the largest
coils, because the syndrome is a sum. CHW-0001 shares this rule's cluster and the
two reinforce each other — extra pumping and an early-staged chiller both push
kW/ton up — so treat the delta-T as the trigger and the efficiency alarm as its
consequence.

### Host requirements

**The lowest flow of the loop,** as a share f of its design flow. What counts is the flow, not the
pump. Three-way valves give a constant flow, and so does a variable-speed pump with a high minimum
speed: f is 1, or close to it. A constant-speed pump against two-way valves gives a flow that falls.
If f is not known, use 1: that only judges less. Measure f only on a loop that is known to be sound.
A bypass that is stuck open raises f, and with it the floor, and so hides itself.

**Constant-speed pumps that start in stages,** such as one pump for each chiller of a primary loop.
Where the flow is constant between the stages, it falls only when a pump stops, and the lowest flow
says too little. With two equal pumps it is half of the design flow, and the formula below gives a
floor of 40%. But at a load of 45% with both pumps running, a healthy loop has 45% of its design
delta-T, and that is below the trip line. So use f = 1, which gives a floor of 60% with the shipped
values. This is about the loop whose temperatures you bind. At the secondary headers the flow of the
secondary loop counts, and not the stages of the primary pumps.

**`min_load_for_eval`** is at least f × (100 × `low_dt_fraction` + m), and never below 40%. The
delta-T as a share of its design value is the load divided by the flow, so at the lowest flow a
healthy loop reaches the trip line at a load of f × 50%. The margin m is for the sensors. It is the
larger of 10 and 100 × e / `design_delta_t`, where e is the error of the delta-T, so of the
**difference** between the two sensors. Use 0.5 K for e, and more if your sensors can differ by more.
A healthy loop then gives no false alarm within that sensor error. The 0.5 K and the 10 points are
choices of the library.

With the shipped fraction and 0.5 K, rounded up:

| `design_delta_t` | f = 1, or not known | f = 0.8 | f = 0.6 or less |
|---|---|---|---|
| 5 K or more, so also the shipped 5.6 K | 60% | 48% | 40% |
| 4.4 K | 61.4% | 49.1% | 40% |
| 3 K | 66.7% | 53.4% | 40% |

**What a higher floor costs.** Loads up to the floor are not judged. With constant flow the rule
finds only a flow that is too high: more than 1.2 times the design at 60% load, and more than twice
the design at full load. A bypassing valve or a fouled coil does not change the delta-T of such a
loop, because the whole flow takes up the whole load either way.

**The load signal.** The floor is a floor on the load of the loop. Where the loop has more than one
chiller, `chiller_load` must be the cooling output of the whole loop in percent of its design load,
whatever f is. For example, add up the outputs of all chillers and divide by the design load of the
loop.

If the host only has the load of one chiller, the verdict is NO_EVAL while another one runs. While
that chiller runs alone, use its load in percent times its design capacity, divided by the design
load of the loop. When the other chillers have stopped, the rule starts fresh: `alarm_delay` counts
from the moment from which only this chiller runs, and nothing from before counts. With two equal
chillers this judges only loop loads between the floor and 50%, so nothing at a floor of 60%.

**Motor current is not the output.** At part load it can lie above it or below it, depending on the
machine and on the condenser water temperature, and at low load it reads high most of all. Treat a
"part load" from a chiller controller as motor current until you have checked how it is made. Two
signals are better:

1. The cooling output from the flow and the temperature difference. The flow must be measured. With
   the design flow in its place the load only repeats the delta-T.
2. A load figure from the chiller that is known to be output and not current.

If only the current is available, the verdict is NO_EVAL at every flow until the site has entered by
how much it reads too high. A healthy loop can alarm up to a load of f × (100 × `low_dt_fraction` +
m), so that is the output that counts. Take the highest value that the signal you feed shows at this
output or below it, over all condenser water temperatures at which the chiller runs. It comes from
the part-load data of the chiller or from a measurement. As a rule it is the value at the warmest
water. Part-load tables often give the low loads only with cold condenser water, where the current is
lower. Without values at the warmest water the verdict is NO_EVAL. If you feed the current, take the
current itself and not the power, because at low load the power of a motor falls further than its
current. The excess is the value that you found minus that load, and never less than 0.

Add the excess to that load to get `min_load_for_eval`, again never below 40%. Do it in this one
place, and do not also subtract it from the reading. An example with f = 0.6 and a design delta-T of
5.6 K: a healthy loop can alarm up to 0.6 × 60% = 36%. At that output the chiller draws at most 48%
of its rated current, with the warmest condenser water. The excess is 12 points, and
`min_load_for_eval` is 36% + 12 = 48%.

With several chillers and only their currents, the verdict is NO_EVAL while more than one runs,
because the excess then depends on how they share the load. While one runs alone, scale its current
as above. Take the excess in the scaled value too, and use the largest one of all chillers that can
run alone.

Without the excess a healthy loop alarms. In replay, with a delta-T that reads 0.5 K low and the
floor at 40%, it took a current that reads 1 point too high at f = 0.67, 5 at 0.6, 11 at 0.5 and 23
at 0.3. With the excess entered there was no alarm. The condenser water matters too. On an assumed
chiller whose current falls by 2% of itself for each kelvin of colder condenser water, with f = 0.6
and water of 18 to 30 °C, the excess read at 18 °C gave a healthy loop 2,419 minutes of alarm in 28
days. The excess read at 30 °C gave none.

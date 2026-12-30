---
schema: ocl/card/v1
kind: fault
derived_from: null
id: CHW-0003
name: CHW loop DP reset not functioning
equipment: chw
status: verified
phase: 2
method: statistical
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 ch.13, CHW-0003 (pdf pp. 121-122)"
  - "PNNL RetuningOpps C03"
  - "PNNL-25985 EEM-10"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [CHW-0002, CHW-0004, AHU-0024]
playbooks: [missing-reset]
operating_states: "CHW distribution running (variable-speed secondary or primary pumps enabled) with coils served, for 5 h or more on at least 2 of the last 4 calendar days"
preconditions: "dp_sp must be the setpoint the pumps actually control to, on the same loop as the coils feeding chw_valve_max. chw_valve_max is host-derived — the maximum across the CHW coil valves the loop serves — and the aggregate must span every coil on the loop: a maximum taken over a subset can sit at 55% while an unmonitored coil is wide open and starving, which is exactly the case the fault claims to have excluded. When the aggregate is stale, partial, or missing the verdict is NO_EVAL, not healthy; there is no in-rule evaluability output to catch it, because a stale feed is indistinguishable from a genuine low reading at the boundary. Where the reset follows the valves or requests from them, bind the same valve signal that it or the request reads, even if that is the command, because high_valve_threshold is a position of that signal (Host requirements). If the host cannot see that signal, or does not know which one it is, the verdict is NO_EVAL at all times. Where the design has no reset, prefer valve position feedback over valve command if both exist — a command reads low on a valve that is stuck open. The rule assumes modulating two-way valves; a loop on two-position valves or with three-way bypasses has no meaningful maximum position and must not be bound at all. The plant must have run for 5 h or more on at least 2 of the last 4 calendar days, today included; with fewer such days the verdict is NO_EVAL. While the plant is stopped, and after its start until it has settled, the verdict is NO_EVAL too, but the graph runs on, and a stop of any length does not start the rule fresh: it needs 4 days, and a plant that stops at night would otherwise never be judged. In the frames of all that time both inputs carry their last settled values from before the stop, because with live values a setpoint that goes to another value in each stop would hide the fault. The stop begins with the command to shut down: a reading that is already falling must not reach the rule. The settling time is the site's own value and covers the longest normal start of the plant. A settling time that is too short can give false alarms or hide the fault. An alarm that was active when the verdict was hidden is 'not judged since', and cleared only by a quiet verdict that the host shows after 4 days that were judged for 5 h or more each without an alarm, and more than 4 × 24 h after the last fresh start. The first frame comes when every input of this rule has a reading made since the rule was started, from a plant that runs and has settled. Until then the verdict is NO_EVAL. This holds after every fresh start, such as the very first one. The first frame gives the reference for the whole window, so its values must never come from a stopped plant. The site enters from the design the lowest pressure that the reset may reach, and the position of the most open valve at which the reset stops lowering the pressure; with a reset that follows requests, that is the position below which a coil withdraws its request, not the one at which it sends it. They are never read from the controller, and without them the verdict is NO_EVAL. A design without any reset is a case of its own (Host requirements). high_valve_threshold must not lie above that valve position. The verdict is also NO_EVAL while dp_sp lies no more than sp_flat_tolerance above the lowest pressure, or below it (Host requirements). The host must make a frame on every 259200 s sample instant, with the last reading of every input of this rule at or before that instant, and one frame for each reading of any input of this rule, with the time of that reading and the last reading of every other input. Where both fall together, that is one frame (the clock condition). It makes no other frame: one that only repeats the last reading can end a delay between two readings and change the verdict. A host that needs frames closer together reads the value again, and that is a reading. A host that makes one set of frames for all its rules gives this rule only those that belong to it: a frame for a sample instant of another rule, or for a reading that this rule does not take, only repeats the last reading here. The sample instants are the whole multiples of 259200 s of the time that the frames carry. A host whose frame times count from a zero that is not a whole number of 259200 s away has other sample instants and can reach another verdict. A frame made only for the instant is not a new reading, so it does not shorten a gap between readings. A common zero of time is needed only for hosts that are compared with each other or with a replay, and zeros that are a whole number of sample periods apart, for every rule compared, are enough. During a stop, and until the plant has settled again, the host makes a frame on the sample instants only, with the last settled values. That time begins with the stop command and ends when the plant has settled: a reading stamped at the command belongs to it, a reading stamped at its end does not. A reading in that time makes no frame and is never used: the last settled value of an input stands until its first reading after that time. When that time ends, the host reads every input again, also one that it otherwise receives only on a change. The first frame for a reading after that time comes when every input has been read again, with the last reading of every input and the time of the last of these readings. A sample instant before it still carries the last settled values of all inputs, and the verdict stays NO_EVAL until that frame. A stop that begins before that frame goes on with the one before: no reading between the two is used, and the values from before the first one stand. While a plant stops again and again within the time that the readings need, the verdict stays NO_EVAL. All of this goes before the clock condition. An alarm that falls due in that time shows at the first frame for a reading after it. If the flat window ends in that time, the alarm delay starts only at the next frame. The sample period is the parameter evaluation_window, 259200 s as shipped. Where the site sets another value, the sample instants are the whole multiples of that value."
points:
  - Chilled_Water_Differential_Pressure_Setpoint
  - Max_Chilled_Water_Coil_Valve_Position
outputs:
  - name: yFault
    description: True while the CHW loop differential-pressure setpoint has stayed flat over the evaluation window with every served coil valve below high_valve_threshold, for at least alarm_delay
params:
  evaluation_window:
    default: 259200.0
    unit: s
    description: Window over which setpoint flatness and low valve demand are assessed (3 days)
    cxf: [spRef.samplePeriod, spFlatHeld.delayTime, vlvLowHeld.delayTime]
  sp_flat_tolerance:
    default: 7.5
    unit: kPa
    description: Max deviation of dp_sp from its sampled baseline to count as flat (half the reference's 15 kPa min_expected_sp_range)
    cxf: spFlat.t
  high_valve_threshold:
    default: 90.0
    unit: "%"
    description: "Position below which the most-open coil valve still has authority, so the loop is not at maximum demand and the setpoint could have come down. Adopted — the reference names high_valve_threshold in the logic but ships no default (see Deviations)"
    cxf: vlvLow.t
  alarm_delay:
    default: 86400.0
    unit: s
    description: Fault persistence before alarm (24 h)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: CHW pump energy
  savings_range: "0.5-2% site energy for the whole measure (PNNL-25985 EEM-10, as the reference quotes it). No percentage from a change of the pressure setpoint."
  climate_sensitivity: neutral
  runtime_estimation: "Preferred: matched measured pump kW for a commissioned reset — metered pump input power before/after at comparable flow, served load and staging; the saving is the measured difference. No estimate from a pressure setpoint alone. A speed-cube form, pump_waste_kw ≈ measured_chw_pump_kw × [1 − (target_speed/actual_speed)³], is an affinity illustration only along a FIXED system curve at homologous operating points (same served valves/resistance and pump staging, flow proportional to speed, site-calibrated pump model); commissioning a reset changes valve positions and hence system resistance, so cubing across the reset — or across changed staging — is not valid, and not at simultaneously-fixed flow conditions that the reset itself changes. Cubing a DP-setpoint reduction is never valid."
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:075292a4db347f2b842fc389b33f2bd05c79b57e6661380c603d2af7892a8f36"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:06750e305fb08019af758ea178ddbb10"
  mutants: { caught: 6, total: 6 }
---

## Description

The chilled water loop differential-pressure setpoint never moves while every
coil valve on the loop is throttling. The pumps hold a design-day pressure
against a building that is not asking for one, and the valves burn the
difference across their seats. What a lower setpoint saves is what the pump
draws less at comparable flow, and only a measurement of its power before and
after shows that. What buys it is a sequence, not a pump. The valve conjunct is
what makes the finding safe to act on — a flat setpoint alone is also what a
working reset looks like when a starving coil has pinned it at its upper limit.
Found in more than 30% of buildings (PNNL 151-building study), usually alongside
its supply-temperature twin CHW-0002 and for the same reason.

## Detection Logic

```
baseline(dp_sp) = dp_sp sampled and held every evaluation_window (3 days)
sp_flat         = |dp_sp − baseline(dp_sp)| < sp_flat_tolerance,
                  continuously for evaluation_window
low_demand      = chw_valve_max < high_valve_threshold,
                  continuously for evaluation_window

yFault = sp_flat AND low_demand, sustained for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![CHW-0003 block graph](diagram.svg)

The setpoint chain follows the former sampled-baseline AHU-0024 detector:
a `Discrete.Sampler` refreshed once per window
supplies the reference value, and `spFlatHeld` asserts only after the setpoint
has stayed within `sp_flat_tolerance` of it continuously for a full window.

The demand condition needs no baseline. The reference's
`max(chw_valve_positions) < high_valve_threshold` over the window is exactly
equivalent, at evaluator ticks, to the most-open valve reading below the
threshold at every tick in the window. One `LessThreshold` plus a dwell
tests this; an excursion between ticks is invisible. Both comparisons are strict, so a valve at exactly 90% is not low
demand and a setpoint deviating exactly 7.5 kPa is not flat; both boundaries
fall on the no-fault side. Every `TrueDelay` carries `delayOnInit = true`, and
the earliest possible alarm from cold start is after `evaluation_window + alarm_delay` —
4 days.

## Possible Diagnoses

1. DP reset never programmed
2. DP reset disabled or overridden
3. Valve position feedback not connected
4. DP sensor at wrong location

## Energy Impact

EXCESS_CONSUMPTION, PROXY_ESTIMATION (EEM-10, PNNL-25985). Savings 0.5–2% of site
energy for the whole measure, climate-neutral. The preferred estimate for a
commissioned reset is matched measured pump kW: metered power before and after at
comparable flow, served load and staging. A speed cube (`measured_chw_pump_kw × [1 −
(target_speed/actual_speed)³]`) holds only along a fixed system curve. A reset
changes the valve positions and with them the system resistance, so no cube is
applied, and cubing a reduction of the pressure setpoint is never valid. The rule
reads a setpoint and a valve position, and neither says how much slower the pump can
run. Confidence is MEDIUM because another fault can give the alarm: valve feedback
that is not connected can read as a low maximum (diagnosis 3). Prevalence above 30%
of buildings. Diagnosis 4 changes the economics — moving a DP sensor to the
hydraulically most remote coil is a pipe-fitting job rather than a desk job, and the
reference lists it because a sensor at the pump discharge makes a correct reset
impossible rather than merely absent.

## Emissions Impact

Scope 2, PROXY_EMISSIONS. No annual figure is claimed, because the reference's range
rests on the pressure cube. Convert only the measured change in kWh.
Avoided-emissions basis: MOER (marginal).

## Deviations

- **`chw_valve_positions` (vector) → host-derived `chw_valve_max` (scalar).**
  Library v1 has no vector boundary points, so the host aggregates and feeds one
  scalar (`derived: true` in the point dictionary). As with `zone_dmpr_pos_max`
  on AHU-0031, the cost is in `preconditions`: the
  graph cannot tell a maximum over ten coils from a maximum over three.
- **Windowed range → deviation from a sampled baseline** on the setpoint chain,
  with `sp_flat_tolerance = min_expected_sp_range/2`;
  CDL has no windowed min/max block. A 10 kPa excursion from the held baseline and back resets the dwell even
  though its full range is below 15 kPa. The valve chain tests low demand
  directly at evaluator ticks.
- **Sampling limits.** The pressure test uses deviation from a sampled
  reference, not a moving average. The readings can be as close together as the
  host likes, each with its own frame (preconditions). How far apart they lie is
  what to watch: an excursion between two readings is invisible to the dwells.
  Read every 5–15 min.
- **`high_valve_threshold` is adopted, not transcribed.** The chapter names it
  in the equation but its tunables line lists only `evaluation_window`,
  `min_expected_sp_range` and `AlarmDelay`. The shipped 90% is deliberately
  permissive on the fault side — the conjunct's only job is to exclude a loop
  genuinely pinned at maximum demand, and a modulating two-way valve at 90% is
  within a hair of having no authority left. It must not lie above the valve
  position at which the site's reset stops lowering the pressure, or below
  which a coil withdraws its request (Host requirements). Note the direction:
  raising this number makes the rule fire more often.
- **No evaluability output.** The valve test is a conjunct of the reference's
  fault condition, not an evaluability gate (contrast CHW-0002's
  `yLoadVaried`, which mirrors the reference's own NO_EVAL semantics). An output
  carrying `chw_valve_max < high_valve_threshold` would only echo one boundary
  input through a threshold, so the rule ships `yFault` alone and the staleness
  question stays in `preconditions`.
- **The reference's formula is not used.** It takes the cube of the pressure.
  Pump power goes with the cube of speed along a fixed system curve, and a reset
  opens the valves while the flow stays, so the pump's head decides. The reference's
  emissions range rests on that formula, so this card states no range.
- **MEDIUM confidence, where the reference has HIGH.** Diagnosis 3 gives the same
  alarm, and the rule cannot tell it from a missing reset (Blind spots).
- **`AlarmDelay` = 24 h implemented as `TrueDelay` on the fault conjunction**;
  the evaluation window itself is enforced by the two dwells. `delayOnInit =
  true` on every `TrueDelay` (startup conservatism per AHU-0016).
- **Transcription gaps in the source.** The chapter gives CHW-0003 no
  description paragraph, no operating-states line and no test vectors, so all
  vectors here are constructed. Its Required Points line reads
  "DP_SP, chw_valve_positions"; canonical names come from
  `points/chw.points.json`. The chapter's heading is "CHW loop differential
  pressure reset not functioning"; `name` carries the shorter index spelling
  from `faults/chw/README.md`, which owns names.
- **Blind spots.** The rule sees the setpoint, not the pressure: a loop whose
  setpoint resets correctly while the pumps fail to track it is a different
  fault. Diagnosis 4 is invisible here — a badly placed sensor produces a
  plausible flat setpoint this rule reports as a missing reset, which is why the
  sensor-location check in this card's Notes matters. Diagnosis 3 is worse
  than invisible: it corrupts the input the rule leans on, and a defaulted-to-zero
  feedback reads as a permanent low maximum. And a loop whose pumps are off reads
  as it did before the stop, because the host feeds the last settled values; only
  the host knows, and hides the verdict.

## Notes

Fix path is the [missing-reset](../../../playbooks/missing-reset.md) playbook.
Its programming steps cover the AHU-side pair only; the plant-side procedure is the same
shape one system upstream — plot `dp_sp` against the most-open coil valve over
the window, confirm the DP sensor is at the hydraulically most remote coil, then
program the reset.

`clusters` is deliberately empty: CLU-02 ("Missing Reset Strategy") is currently
AHU-scoped and triggered by AHU-0023, and membership is
`clusters/clusters.json`'s to declare. A plant failing both CHW-0002 and
CHW-0003 has one root cause and should be dispatched as one visit. Expect
CHW-0004 (low delta-T) nearby for the opposite reason: low delta-T drives flow
up and can hold coil valves open, which is the condition that legitimately
suppresses this fault.

### Host requirements

A working reset can rest for weeks, at its lowest pressure or where the most open valve asks for no
change. The conditions here tell that from a setpoint that is never reset
([#460](https://github.com/jscott3201/open-control-library/issues/460)). The graph runs on in all of
them, and only the verdict is hidden.

**Values of the site.** The lowest pressure that the reset may reach, and the position of the most
open valve at which the reset stops lowering the pressure. With a reset that follows requests it is
the position below which a coil withdraws its request, not the one at which it sends it. Both values
come from the design or from commissioning and are never read from the controller, because a
controller that was left at an old fixed value would hide its own fault. If one is not known, the
verdict is NO_EVAL. If the entered pressure lies below what the reset really reaches, a healthy
reset can alarm again, so when in doubt enter a slightly higher one. Where the whole range is about
as small as `sp_flat_tolerance`, the rule can hardly judge.

**`high_valve_threshold`** must not lie above that valve position, or the rule takes a reset at rest
for one that is missing. Both are positions of the valve signal that the reset reads or, with a
reset that follows requests, that the request reads. If the host cannot see that signal, or does not
know which one it is, the verdict is NO_EVAL at all times. With an even load and a feedback 2 points
below the command that the reset reads, a healthy loop alarmed in 70 of 84 replays. With the shipped
90% on a reset that stops at 85%, a healthy loop with an even load alarmed in 91 of 105 replays,
with 85% in none. Do not set it much lower than that position: the rule then misses faults on days
with more load.

**At the lowest pressure.** NO_EVAL while `dp_sp` lies no more than `sp_flat_tolerance` above it, or
anywhere below it. A setpoint that is stuck there is not found. At the highest pressure the rule
needs no condition, because it reads the valves itself.

**A coil whose request is ignored** but whose valve stays open hides the fault: the rule sees only
the most open valve, and stays quiet.

**A reset that follows neither the valves nor requests from them** has no such position, and the
verdict is NO_EVAL. A design without any reset has none either, but if the site states this, the
shipped 90% may stay, and the lowest pressure is what the design allows. An empty field is not that
statement and stays NO_EVAL. If the design has a reset that is switched off or was never set up, the
site enters the two values of the design, and does not state "no reset".

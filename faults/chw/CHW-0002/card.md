---
schema: ocl/card/v1
kind: fault
derived_from: null
id: CHW-0002
name: CHWST reset not functioning
equipment: chw
status: verified
phase: 2
method: statistical
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 ch.13, CHW-0002 (pdf pp. 119-121)"
  - "PNNL RetuningOpps C01"
  - "PNNL-25985 EEM-11"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [CHW-0003, CHW-0007, AHU-0023, AHU-0024]
playbooks: [missing-reset]
operating_states: "Chiller plant enabled and producing chilled water, for 5 h or more on at least 4 of the last 8 calendar days"
preconditions: "chwst_sp and chiller_load must belong to the same plant: bind the setpoint the chillers actually track (the plant controller's active CHWST setpoint, not a schedule table entry) and a load signal from the same loop. That signal must be the cooling output, or the very signal that the reset follows. Motor current, and a part load from a chiller controller that the site has not checked, change with the condenser water temperature while the load is even, so a healthy setpoint that stays put can alarm. With them the verdict is NO_EVAL, unless the reset itself follows that signal. On a multi-chiller plant, bind the lead chiller or a plant-level load — a lagging machine's own load percentage is pinned by staging, not by the building, and reads flat while the plant swings. The plant must have run for 5 h or more on at least 4 of the last 8 calendar days, today included; with fewer such days the verdict is NO_EVAL. While the plant is stopped, and after its start until it has settled, the verdict is NO_EVAL too, but the graph runs on, and a stop of any length does not start the rule fresh: it needs 8 days, and a plant that stops at night would otherwise never be judged. In the frames of all that time both inputs carry their last settled values from before the stop, because with live values a load that falls to zero every night would count as a load that varies, and a setpoint that goes to another value in each stop would hide the fault. The stop begins with the command to shut down: a reading that is already falling must not reach the rule. The settling time is the site's own value and covers the longest normal start of the plant. A settling time that is too short can give false alarms or hide the fault. An alarm that was active when the verdict was hidden is 'not judged since', and cleared only by a quiet verdict that the host shows after 8 days that were judged for 5 h or more each without an alarm, and more than 8 × 24 h after the last fresh start. The first frame comes when every input of this rule has a reading made since the rule was started, from a plant that runs and has settled. Until then the verdict is NO_EVAL. This holds after every fresh start, such as the very first one. The first frame gives the reference for the whole window, so its values must never come from a stopped plant. The site enters from the design the highest and the lowest setpoint that the reset may reach, what the reset follows and, for a reset on a line, the slope of that line. These values are never read from the controller, and without them the verdict is NO_EVAL. A setpoint that follows the outdoor temperature has no such slope for the load, so the verdict is NO_EVAL. A design without any reset is a case of its own (Host requirements). load_variation_tolerance must be at least sp_flat_tolerance divided by that slope, and never below its default. The verdict is also NO_EVAL while chwst_sp lies no more than sp_flat_tolerance below the highest setpoint, or above it; the same goes for a flat part of the line. At the lowest setpoint, a reset that follows the load gets a limit on chiller_load: the host feeds no more than the load at which the reset reaches that setpoint. With a reset that follows valves, the verdict is NO_EVAL at any setpoint while the reset is asked for more, and for one hour after; the host reads the same valve signal that the reset reads, even if that is the command. Where it does not see that signal, the verdict is NO_EVAL at all times. With a reset that follows requests, it is NO_EVAL within sp_flat_tolerance of the lowest setpoint, or below it, while there are more requests than the reset ignores, and for one hour after; where the host does not see them, it is NO_EVAL there at all times. The hour, or the longer time of a slower design, counts only while the plant runs and has settled; a stop does not use it up (Host requirements). Evaluability is signalled in-rule by yLoadVaried: when it is false the verdict is NO_EVAL, not healthy. The host must also confirm the setpoint point is not simply unwritten — a BAS that trends the reset output only while the reset is enabled will show a flat last-known value that no plant is following. The host must make a frame on every 604800 s sample instant, with the last reading of every input of this rule at or before that instant, and one frame for each reading of any input of this rule, with the time of that reading and the last reading of every other input. Where both fall together, that is one frame (the clock condition). It makes no other frame: one that only repeats the last reading can end a delay between two readings and change the verdict. A host that needs frames closer together reads the value again, and that is a reading. A host that makes one set of frames for all its rules gives this rule only those that belong to it: a frame for a sample instant of another rule, or for a reading that this rule does not take, only repeats the last reading here. The sample instants are the whole multiples of 604800 s of the time that the frames carry. A host whose frame times count from a zero that is not a whole number of 604800 s away has other sample instants and can reach another verdict. A frame made only for the instant is not a new reading, so it does not shorten a gap between readings. A common zero of time is needed only for hosts that are compared with each other or with a replay, and zeros that are a whole number of sample periods apart, for every rule compared, are enough. During a stop, and until the plant has settled again, the host makes a frame on the sample instants only, with the last settled values. That time begins with the stop command and ends when the plant has settled: a reading stamped at the command belongs to it, a reading stamped at its end does not. A reading in that time makes no frame and is never used: the last settled value of an input stands until its first reading after that time. When that time ends, the host reads every input again, also one that it otherwise receives only on a change. The first frame for a reading after that time comes when every input has been read again, with the last reading of every input and the time of the last of these readings. A sample instant before it still carries the last settled values of all inputs, and the verdict stays NO_EVAL until that frame. A stop that begins before that frame goes on with the one before: no reading between the two is used, and the values from before the first one stand. While a plant stops again and again within the time that the readings need, the verdict stays NO_EVAL. All of this goes before the clock condition. An alarm that falls due in that time shows at the first frame for a reading after it. If the flat window ends in that time, the alarm delay starts only at the next frame. But an alarm that stands can go out over a stop, and one that has not shown yet can fail to show, when the other input has been within its tolerance of the reference for a window, the time in the stop included: on a sample instant before the first frame for a reading, or at that frame if the new reading still lies within that tolerance or the frame falls on a sample instant. If the fault lasts, the alarm comes back, or shows, about one alarm delay after that input has moved away from the reference by its tolerance or more. Until then the finding of an alarm that the host showed before the stop stays 'not judged since'. The sample period is the parameter evaluation_window, 604800 s as shipped. Where the site sets another value, the sample instants are the whole multiples of that value."
points:
  - Leaving_Chilled_Water_Temperature_Setpoint
  - Chiller_Load_Sensor
outputs:
  - name: yFault
    description: True while the CHWST setpoint has stayed flat over the evaluation window despite sufficient chiller-load variation, for at least alarm_delay
  - name: yLoadVaried
    description: Evaluability signal — true until load has stayed within its strict flatness tolerance for a full window, including during initial warm-up; false means NO_EVAL and the host must ignore yFault
params:
  evaluation_window:
    default: 604800.0
    unit: s
    description: Window over which setpoint flatness and load variation are assessed (7 days); drives both baseline sample periods and both dwell timers
    cxf: [spRef.samplePeriod, loadRef.samplePeriod, spFlatHeld.delayTime, loadFlatHeld.delayTime]
  sp_flat_tolerance:
    default: 0.75
    unit: "°C"
    description: Max deviation of chwst_sp from its sampled baseline to count as flat (half the reference's 1.5 °C min_expected_sp_range)
    cxf: spFlat.t
  load_variation_tolerance:
    default: 10.0
    unit: "%"
    description: "Max deviation of chiller_load from its sampled baseline to still count as flat (half the adopted 20 % min_load_range; the reference names min_load_range in the logic but ships no default — see Deviations)"
    cxf: loadFlat.t
  alarm_delay:
    default: 86400.0
    unit: s
    description: Fault persistence before alarm (24 h)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: Chiller plant efficiency
  savings_range: 0.5-2% site energy; 1 °C CHWST raise → 2-3% chiller efficiency gain (PNNL-25985 EEM-11)
  climate_sensitivity: cooling-dominant
  runtime_estimation: "savings_kw = chiller_design_kw × 0.025 × potential_chwst_increase_°C — the reference's formula verbatim, and only an estimate that usually reads high: it takes the chiller's design power, while a reset raises the setpoint mostly at part load, and it leaves out the extra power of the chilled water pumps with warmer water. Both inputs are outside the rule: design kW is nameplate data and the achievable setpoint rise is a plant judgement the host makes from coil performance, so the graph supplies only the trigger"
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:02217e72b991db7fb4517ee6bf149fc7ba312dcf09ce318c184c5ffe149f04e1"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:d59a0fadd1354bd9c0224199db8f105f"
  mutants: { caught: 7, total: 7 }
---

## Description

The chilled water supply temperature setpoint sits at one value week after week
while the plant's load moves underneath it. A working CHWST reset raises the
setpoint as cooling demand falls, and a chiller making 8 °C water instead of
6 °C does the same job for 4–6% less power, because the compressor lifts against
a smaller temperature difference. PNNL's 151-building study found this in more
than 30% of buildings — the plant-side half of the story AHU-0023 and
AHU-0024 tell about air handlers, and the fix is desk work.

What the rule cannot do is distinguish a plant that will not reset from one that
has nothing to reset against. A hospital chiller pinned at full load all week has
a defensible reason to hold its setpoint, so the load signal must move before a
flat setpoint is evidence — that is `yLoadVaried`, and why the host reads it
first.

## Detection Logic

```
baseline(x)  = x sampled and held every evaluation_window (7 days)
sp_flat      = |chwst_sp − baseline(chwst_sp)| < sp_flat_tolerance,
               continuously for evaluation_window
load_flat    = |chiller_load − baseline(chiller_load)| < load_variation_tolerance,
               continuously for evaluation_window

yLoadVaried  = NOT load_flat      (false ⇒ host reports NO_EVAL)
yFault       = sp_flat AND yLoadVaried, sustained for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![CHW-0002 block graph](diagram.svg)

This follows the former weekly AHU-0023 detector. Two symmetric
chains compare each signal against a weekly `Discrete.Sampler` baseline, which
emits the live input on its first tick, so there is no startup artifact.
`spFlatHeld` asserts only after the setpoint has stayed within tolerance
at every tick for a full window. An absolute deviation of 0.75 °C or more
from the current sampled reference restarts the dwell. `loadFlatHeld` does the same for load, and its negation is
`yLoadVaried` — "not varied" means a full window of continuous flatness, so the
signal is optimistically true during the first window after startup, which is
harmless because `yFault` needs that same window.

Both dwell timers fire on the same tick when the plant is flat in both signals,
so the fault conjunction is false by construction on that tick and there is no
boundary race. `persist` (24 h) filters the remainder and every `TrueDelay`
carries `delayOnInit = true`. The earliest possible alarm from cold start is after
`evaluation_window + alarm_delay` — 8 days. Comparisons are strict, so a signal
sitting exactly on a tolerance falls on the *not-flat* side.

## Possible Diagnoses

1. CHWST reset never programmed
2. CHWST reset disabled by operator
3. Reset overridden to fixed value
4. Valve request signals not reaching the plant controller

## Energy Impact

EXCESS_CONSUMPTION, PROXY_ESTIMATION (EEM-11, PNNL-25985). Raising CHWST by 1 °C
typically improves chiller efficiency by 2–3%; the whole-site figure is 0.5–2%,
cooling-dominant. Prevalence is above 30% of buildings (PNNL 151-building study).
The savings are pure sequence work, but they are capped by the coils: past what they
can still dehumidify with, chiller kW is traded for humidity complaints. So the host
supplies the `potential_chwst_increase` of the reference's estimate. That estimate
usually reads high: it takes the chiller's design power, while a reset raises the
setpoint mostly at part load, and it leaves out the pumps, which draw more on a
variable-flow loop because warmer water needs more flow. Confidence is MEDIUM
because the rule cannot check the limits that the site enters: where one lies beyond
what the reset really reaches, a healthy reset can still alarm (Host requirements).
Measure chillers and pumps together, before and after, at comparable load and
weather.

## Emissions Impact

Scope 2, PROXY_EMISSIONS; typical 500–5,000 kg CO₂e/yr for a suboptimal reset
strategy. Avoided-emissions basis: MOER (marginal).

## Deviations

- **Windowed range → deviation from a weekly sampled baseline.** The reference
  computes `max(CHWST_SP) − min(CHWST_SP)` over the window; CDL's elementary
  library has no windowed min/max, so both chains compare against a
  `Discrete.Sampler` hold with tolerances at half the reference ranges.
  A 1 °C excursion from the held baseline and back breaks flatness even
  though the full range is below 1.5 °C. Monotonic drift can also differ: a setpoint ramping by
  1.4 °C across the week clears the dwell where a range test would still call it
  flat.
- **The formula leaves out two things, and PNNL-25985 notes both.** The pumps work
  harder with warmer water (p. 4.10), and the savings come from operation at part
  load (p. 6.1). It also says that its own simulated savings for this measure are
  not strictly accurate, because the model's fans speed up where a real building's
  would not (p. A.20).
- **MEDIUM confidence, where the reference has HIGH.** A healthy reset can still
  alarm where an entered limit lies beyond what the reset really reaches (Host
  requirements). HW-0008 has MEDIUM too.
- **Sampling limits.** A moving average would measure a mean, not the
  deviation from the weekly reference. The readings can be as close together as
  the host likes, each with its own frame (preconditions). How far apart they lie
  is what to watch: a reset excursion between two readings is invisible to the
  flatness test, so read every 5–15 min.
- **`min_load_range` is adopted, not transcribed.** The chapter names it in the
  equation but its tunables line lists only `evaluation_window`,
  `min_expected_sp_range` and `AlarmDelay`, so the parameter has no published
  default. The shipped 20% (as `load_variation_tolerance = 10 %`, half-range)
  serves the same purpose as the former AHU-0023 weather gate: a low bar a
  real plant clears easily, not a discriminating threshold. A load that stays strictly within 10 points of its sampled reference
  for seven days makes the verdict NO_EVAL; check for base load or a dead
  load point.
- **Strict comparisons on both tolerances.** `Reals.LessThreshold` is `u < t`,
  so a setpoint deviating exactly 0.75 °C clears the flatness dwell and a load
  deviating exactly 10% counts as varied. Equality is measure-zero in continuous
  data but perfectly reachable in a BAS that scales setpoints to fixed
  increments, so both boundaries are pinned from both sides.
- **NO_EVAL is surfaced as `yLoadVaried`.** Boolean block logic has no
  tri-state, so evaluability is a second boundary output the host consults
  before interpreting `yFault` — false means NO_EVAL, never healthy.
- **`AlarmDelay` = 24 h implemented as `TrueDelay` on the fault conjunction**;
  the evaluation window itself is enforced by the two flatness dwells.
  `delayOnInit = true` on every `TrueDelay` (startup conservatism per
  AHU-0016), so a rule loaded into an already-faulted plant still waits the
  full window plus delay.
- **Transcription gaps in the source.** The chapter gives CHW-0002 no
  description paragraph, no operating-states line and no test vectors, so
  `operating_states`, `preconditions` and every scenario in `vectors.json` are
  this card's judgement. The chapter's heading is "Chilled water supply
  temperature reset not functioning"; `name` carries the shorter index spelling
  from `faults/chw/README.md`, which owns names.
- **Blind spots.** The rule reads the setpoint, never the water: a plant whose
  setpoint moves while the chillers fail to track it is covered by CHW-0007.
  Diagnoses 1–3 are one signature. A reset driven by something other than plant
  load — an OAT-scheduled CHWST reset in stable weather, or a demand-limited
  plant — is flat for legitimate reasons and reads as a fault whenever the load
  happens to move. The host hides that: a reset by the outdoor temperature is not
  judged at all, and any other one not near the ends of the range, nor where the
  slope for the load is not known (Host requirements). A plant
  that is off reads as it did before the stop, because the host feeds the last
  settled values; only the host knows, and hides the verdict.

## Notes

Fix path is the [missing-reset](../../../playbooks/missing-reset.md) playbook:
verify by plotting CHWST setpoint against plant load over the window, then
program the reset in the plant controller. The programming steps there cover
the AHU-side pair only (SAT and DSP); the plant-side procedure is the same shape one
system upstream.

`clusters` is deliberately empty. CLU-02 ("Missing Reset Strategy") is currently
an AHU-scoped cluster triggered by AHU-0023, and membership is
`clusters/clusters.json`'s to declare — `faults/chw/README.md` calls this pair
the CLU-02-style root cause one system further upstream. A plant failing both
CHW-0002 and CHW-0003 has one root cause, no reset strategy ever
commissioned, and should be dispatched as one visit.

### Host requirements

A working reset can rest at one end of its range for weeks while the load moves. The conditions here
tell that from a setpoint that is never reset
([#460](https://github.com/jscott3201/open-control-library/issues/460)). The graph runs on in all of
them, and only the verdict is hidden.

**Values of the site.** The highest and the lowest setpoint that the reset may reach, what the reset
follows, and the value that goes with it below. They come from the design or from commissioning and
are never read from the controller, because a controller that was left at an old fixed value, or set
to ignore no requests, would hide its own fault. If a value is not known, the verdict is NO_EVAL. If
an entered limit lies beyond what the reset really reaches, a healthy reset can alarm again, so when
in doubt enter a value a little inside the range. Where the whole range is about as small as
`sp_flat_tolerance`, the rule can hardly judge.

**The slope of a reset on a line.** Where the reset moves its setpoint on a line with the load, a
weak line looks like no reset: the load leaves its tolerance while the setpoint stays within its
own. So the site also enters the design slope of that line. `load_variation_tolerance` must be at
least `sp_flat_tolerance` divided by this slope, and never less than the shipped 10%. The quotient
has no margin: enter a little more, for sensor noise and for a setpoint that follows slowly. The
shipped value is too small for a line of less than 0.075 °C for each percent of load: at 0.06 °C the
quotient is 12.5%, so enter about 14%. The price is that the rule finds a missing reset less often
in mild weather, and with a very weak slope it may not find it there at all.

With several slopes, the weakest one that is not flat counts. A flat part inside the range is
treated like an end of the range: NO_EVAL while `chwst_sp` lies no more than `sp_flat_tolerance`
from it. If the slope is not known, the verdict is NO_EVAL. **Chilled water reset by the outdoor
temperature** has no slope for the load, so the verdict is NO_EVAL at all times there, and a missing
reset is not found on such a plant. A line on any other signal has none either, so the slope is not
known, unless the design gives one. A reset that follows valves or requests has no line, and the
shipped value stays.

**At the highest setpoint.** NO_EVAL while `chwst_sp` lies no more than `sp_flat_tolerance` below
it, or anywhere above it. A setpoint that is stuck there is not found.

**At the lowest setpoint** it depends on what the reset follows. "There" means no more than
`sp_flat_tolerance` above this setpoint, or anywhere below it. Other than at the highest setpoint,
the verdict is NO_EVAL there only where this list says so:

- *The load.* Feed `chiller_load` as no more than the load at which the reset reaches this setpoint,
  because above it a working reset has nothing left to do. When in doubt enter a lower load. A plant
  that stays above this load all week is not judged.
- *Coil valves.* NO_EVAL while the reset is asked for more, and for one hour after that, not only at
  this end but at every setpoint: one coil with an even load can hold a working reset in the middle
  of its range too. The reset is asked for more while the most open valve is at or above the
  position at which the reset stops raising the setpoint. The site enters that position from the
  design. Read the same valve signal that the reset reads, even if that is the command: the question
  is what the reset was asked, not what the valve did. If the host does not see this signal, the
  verdict is NO_EVAL at all times. It is the point to add if the site wants a verdict: the host
  reads it, the rule itself has no input for it. The hour, for valves and for requests, is a choice
  of the library: it has to be long enough for a working reset to leave the tolerance. Where the
  design is slower, enter `sp_flat_tolerance` divided by the design rate of raising the setpoint,
  for example almost 2 hours for 0.75 °C at 0.1 °C in 15 minutes. The hour, or the longer time,
  counts only while the plant runs and has settled. A stop does not use it up.
- *Requests.* NO_EVAL while `chwst_sp` lies no more than `sp_flat_tolerance` above it, or below it,
  and there are more requests than the reset ignores, and for one hour after that. The site enters
  that number from the design. In the middle of its range such a reset never rests, and the rule is
  quiet there without a condition.
- *Something else, or requests that the host does not see.* NO_EVAL at all times while `chwst_sp`
  lies there. A setpoint that is stuck at its lowest value, the most common form of this fault, is
  then not found.
- *Nothing, because the design has no reset.* The site states this; an empty field is not that
  statement and stays NO_EVAL. No condition at this end, and no slope. As the highest setpoint,
  enter what the design allows. If the design has a reset that is switched off or was never set up,
  the site enters the design limits and what that reset should follow, and does not state "no
  reset".

**One coil or zone that asks for more all the time** hides a setpoint that is never reset: at the
lowest setpoint, and with a reset that follows the valves wherever it is stuck. Show it as the
reason for the NO_EVAL, and look at it first: it also keeps a working reset away from the highest
setpoint, so that the reset saves little or nothing.

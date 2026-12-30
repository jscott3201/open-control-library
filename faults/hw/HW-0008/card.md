---
schema: ocl/card/v1
kind: fault
derived_from: null
id: HW-0008
name: HWS temperature reset not functioning
equipment: hw
status: verified
phase: 2
method: statistical
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "PNNL-27338 §4.5.2 (no HW supply-temperature reset; daily MAX−MIN of the HWS setpoint against a 10 °F range), pp. 4.16-4.17"
  - "PNNL-27338 §4.4.2 (high HW supply temperature), pp. 4.12-4.13 — the fault this reset exists to prevent"
  - "PNNL-27338 (Katipamula et al. 2018) — adapted via an internal paraphrased deep-read digest, not distributed (rule candidate 7)"
  - "Sibling-rule precedent: the former weekly AHU-0023 (window, OAT-range evaluability, half-range tolerance), CHW-0002 (plant-side binding of the sampled-reference detector)"
  - "Library extension: HVAC FDD Reference v1.0 ch.14 specifies HW-0001 through HW-0003 only — index framing in faults/hw/README.md"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [HW-0006, HW-0010, CHW-0002, AHU-0023]
playbooks: [missing-reset, hot-water-plant-faults, hydronic-dp-hws-reset]
operating_states: "Heating season — boiler plant enabled and serving the loop, for 5 h or more on at least 4 of the last 8 calendar days"
preconditions: "hws_temp_sp must be the active setpoint the boilers track — the plant controller's live value, not a design figure in a schedule table or a boiler's local panel setting that the BAS overrides. On a multi-boiler plant bind the plant-level setpoint; an individual boiler's leaving-water setpoint is set by staging logic and reads flat while the plant resets. oat must be a trustworthy outdoor reading: the whole evaluability test rests on it, and the same sensor that HW-0003's diagnosis 5 warns about (in the sun, above a warm roof, or dead at its last value) feeds this rule too. A plant that must hold a fixed supply temperature for a domestic hot water load has a legitimate reason to keep the setpoint flat — Legionella control sets a floor no reset may cross — and combined heating/DHW plants must either be excluded, be bound to a heating-only boiler where the plant has one, or be gated host-side on the DHW load. The plant must have run for 5 h or more on at least 4 of the last 8 calendar days, today included; with fewer such days the verdict is NO_EVAL. While the plant is stopped, and after its start until it has settled, the verdict is NO_EVAL too, but the graph runs on, and a stop within the heating season does not start the rule fresh: it needs 8 days, and a plant that stops at night would otherwise never be judged. In the frames of all that time both inputs carry their last settled values from before the stop, because with live values the weather of the night would count although no reset could follow it, and a setpoint that goes to another value in each stop would hide the fault. The stop begins with the command to shut down: a reading that is already falling must not reach the rule. The settling time is the site's own value and covers the longest normal start of the plant. A settling time that is too short can give false alarms or hide the fault. An alarm that was active when the verdict was hidden is 'not judged since', and cleared only by a quiet verdict that the host shows after 8 days that were judged for 5 h or more each without an alarm, and more than 8 × 24 h after the last fresh start. The first frame comes when every input of this rule has a reading made since the rule was started, from a plant that runs and has settled. Until then the verdict is NO_EVAL. This holds after every fresh start, such as the very first one. The first frame gives the reference for the whole window, so its values must never come from a stopped plant. The site enters from the design the highest and the lowest setpoint that the reset may reach, what the reset follows and, for a reset on a line, the slope of that line. These values are never read from the controller, and without them the verdict is NO_EVAL. A design without any reset is a case of its own (Host requirements). oat_variation_tolerance must be at least sp_flat_tolerance divided by that slope, and never below its default. The verdict is also NO_EVAL while hws_temp_sp lies no more than sp_flat_tolerance above the lowest setpoint, or below it; the same goes for a flat part of the line. At the highest setpoint, a reset that follows the outdoor temperature gets a limit on oat: the host feeds no less than the outdoor temperature at which the reset reaches that setpoint. With a reset that follows valves, the verdict is NO_EVAL at any setpoint while the reset is asked for more, and for one hour after; the host reads the same valve signal that the reset reads, even if that is the command. Where it does not see that signal, the verdict is NO_EVAL at all times. With a reset that follows requests, it is NO_EVAL within sp_flat_tolerance of the highest setpoint, or above it, while there are more requests than the reset ignores, and for one hour after; where the host does not see them, it is NO_EVAL there at all times. The hour, or the longer time of a slower design, counts only while the plant runs and has settled; a stop does not use it up (Host requirements). A boiler off for the season holds the setpoint still for reasons this rule cannot see; the rule starts fresh with the next season. Evaluability is signalled in-rule by yOatVaried: when it is false the verdict is NO_EVAL, not healthy. The host must make a frame on every 604800 s sample instant, with the last reading of every input of this rule at or before that instant, and one frame for each reading of any input of this rule, with the time of that reading and the last reading of every other input. Where both fall together, that is one frame (the clock condition). It makes no other frame: one that only repeats the last reading can end a delay between two readings and change the verdict. A host that needs frames closer together reads the value again, and that is a reading. A host that makes one set of frames for all its rules gives this rule only those that belong to it: a frame for a sample instant of another rule, or for a reading that this rule does not take, only repeats the last reading here. The sample instants are the whole multiples of 604800 s of the time that the frames carry. A host whose frame times count from a zero that is not a whole number of 604800 s away has other sample instants and can reach another verdict. A frame made only for the instant is not a new reading, so it does not shorten a gap between readings. A common zero of time is needed only for hosts that are compared with each other or with a replay, and zeros that are a whole number of sample periods apart, for every rule compared, are enough. During a stop, and until the plant has settled again, the host makes a frame on the sample instants only, with the last settled values. That time begins with the stop command and ends when the plant has settled: a reading stamped at the command belongs to it, a reading stamped at its end does not. A reading in that time makes no frame and is never used: the last settled value of an input stands until its first reading after that time. When that time ends, the host reads every input again, also one that it otherwise receives only on a change. The first frame for a reading after that time comes when every input has been read again, with the last reading of every input and the time of the last of these readings. A sample instant before it still carries the last settled values of all inputs, and the verdict stays NO_EVAL until that frame. A stop that begins before that frame goes on with the one before: no reading between the two is used, and the values from before the first one stand. While a plant stops again and again within the time that the readings need, the verdict stays NO_EVAL. All of this goes before the clock condition. An alarm that falls due in that time shows at the first frame for a reading after it. If the flat window ends in that time, the alarm delay starts only at the next frame. But an alarm that stands can go out over a stop, and one that has not shown yet can fail to show, when the other input has been within its tolerance of the reference for a window, the time in the stop included: on a sample instant before the first frame for a reading, or at that frame if the new reading still lies within that tolerance or the frame falls on a sample instant. If the fault lasts, the alarm comes back, or shows, about one alarm delay after that input has moved away from the reference by its tolerance or more. Until then the finding of an alarm that the host showed before the stop stays 'not judged since'. The sample period is the parameter evaluation_window, 604800 s as shipped. Where the site sets another value, the sample instants are the whole multiples of that value."
points:
  - Leaving_Hot_Water_Temperature_Setpoint
  - Outside_Air_Temperature_Sensor
outputs:
  - name: yFault
    description: True while the hot water supply temperature setpoint has stayed flat over the evaluation window despite sufficient outdoor-air variation, for at least alarm_delay
  - name: yOatVaried
    description: Evaluability signal — true until OAT has remained within tolerance of its sampled baseline for a full window, including during startup; false means NO_EVAL and the host must ignore yFault
params:
  evaluation_window:
    default: 604800.0
    unit: s
    description: Window over which setpoint flatness and OAT variation are assessed (7 days); drives both baseline sample periods and both dwell timers
    cxf: [spRef.samplePeriod, oatRef.samplePeriod, spFlatHeld.delayTime, oatFlatHeld.delayTime]
  sp_flat_tolerance:
    default: 2.75
    unit: "°C"
    description: Max deviation of hws_temp_sp from its sampled baseline to count as flat — half of PNNL-27338 §4.5.2's 10 °F (5.6 °C) minimum expected setpoint range
    cxf: spFlat.t
  oat_variation_tolerance:
    default: 4.0
    unit: "°C"
    description: "Max deviation of oat from its sampled baseline to still count as flat (half the adopted 8 °C minimum OAT range; PNNL-27338 states no weather gate for this check — see Deviations)"
    cxf: oatFlat.t
  alarm_delay:
    default: 86400.0
    unit: s
    description: Fault persistence before alarm (24 h)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: Boiler plant efficiency and distribution standby loss
  savings_range: "No generic savings range claimed. The former combined 1–3% of site energy figure for supply-temperature and DP reset together is removed: its source and attribution were unconfirmed."
  climate_sensitivity: heating-dominant
  runtime_estimation: "No annual estimate is claimed from the setpoint trend alone. A host may estimate waste only from metered boiler fuel against a documented reset counterfactual at comparable weather/load (distribution/standby losses fall with water-to-space temperature difference, and a condensing boiler gains once return water drops below roughly 55 °C); the fuel figure and any recovered fraction are host measurements, not defaults this rule supplies."
emissions:
  scope: "1"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:8da1d060f3a00d84830b3e8128e144000fc1ed9408ac4e725bdbc8d4319af5ea"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:08c852f75360aeba4ebc2c00f8aa2c35"
  mutants: { caught: 7, total: 7 }
---

## Description

The hot water supply setpoint sits at its design value from October to April
while the weather moves through thirty degrees underneath it. A working reset
schedules supply temperature against outdoor air, and the savings arrive by two
routes: every metre of distribution pipe sheds less heat, and a condensing
boiler that sees return water below roughly 55 °C picks up something like ten
points of combustion efficiency it cannot reach at design temperature.

This rule is a **library extension** — the reference's ch.14 specifies three hot
water rules and no reset checks. The detection is grounded in PNNL-27338 §4.5.2,
which flags a plant whose supply setpoint moves less than 10 °F across a day;
the window, the weather gate and every block in the graph are this library's.
The weather gate is what makes a flat setpoint evidence: a week where the
weather did not move is a week where a correct reset had nothing to do, and a
frozen OAT sensor — one of the things that *causes* a flat setpoint — flattens
the driver and takes the rule out of service rather than letting it report a
fault it cannot substantiate.

## Detection Logic

`fixed_setpoint` asserts the exact combined dwell and alarm expiry at 691200 s.

```
baseline(x)  = x sampled and held every evaluation_window (7 days)
sp_flat      = |hws_temp_sp − baseline(hws_temp_sp)| < sp_flat_tolerance,
               continuously for evaluation_window
oat_flat     = |oat − baseline(oat)| < oat_variation_tolerance,
               continuously for evaluation_window

yOatVaried   = NOT oat_flat        (false ⇒ host reports NO_EVAL)
yFault       = sp_flat AND yOatVaried, sustained for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![HW-0008 block graph](diagram.svg)

This follows the former weekly AHU-0023 detector. Two
symmetric chains compare each signal against a weekly `Discrete.Sampler`
baseline, which emits the live input on its first tick, so there is no startup
artifact. `spFlatHeld` asserts only after the setpoint has stayed within
tolerance continuously for a full window, and an absolute deviation of 2.75 °C or
more from the current reference restarts it. `oatFlatHeld` does the same for outdoor air, and its negation
is `yOatVaried` — "not varied" means a full window of continuous flatness, so
the signal is optimistically true during the first window after startup, which
is harmless because `yFault` needs that same window.

Both dwell timers fire on the same tick when plant and weather are flat
together, so the fault conjunction is false by construction on that tick and
there is no boundary race. `persist` (24 h) filters the remainder, and every
`TrueDelay` carries `delayOnInit = true`. The earliest alarm from cold start is
`evaluation_window + alarm_delay` (8 days) if the setpoint stays flat and
weather still qualifies. Comparisons are strict, so
a signal sitting exactly on a tolerance falls on the *not-flat* side.

## Possible Diagnoses

The reference algorithm publishes a detection test and no diagnosis list; these
are this library's, in the order a technician should work them.

1. HWS reset never programmed — the common case, and a desk fix
2. Reset programmed but disabled, or the setpoint overridden to a fixed value
   after a cold-weather complaint and never released
3. Reset schedule configured with endpoints so close together that the plant
   never leaves its design temperature — programmed, reviewed, and useless
4. Boilers running to their own local panel setpoints and ignoring the BAS
   value, in which case the trended setpoint may even reset while the water
   does not
5. Domestic hot water load holding the plant at a fixed temperature. Not a
   fault; a precondition this rule cannot check (see Deviations)

## Energy Impact
EXCESS_CONSUMPTION, MEDIUM confidence, PROXY_ESTIMATION. No generic savings
percentage is claimed (the former combined 1–3% figure is removed as
unconfirmed), and no share of any combined reset saving is attributed to this
rule. The share belonging to a reset on a given plant is site-specific: on a
non-condensing plant the recovery is distribution and standby loss; on a
condensing plant a reset that drops return water under about 55 °C during
mild hours additionally recovers condensing efficiency. Quantify either only
from metered fuel against a documented counterfactual at comparable load —
the flat setpoint trend alone prices nothing. Heating-dominant, and the
strongest case for the fix is in mild climates and shoulder seasons.

## Emissions Impact
Scope 1, PROXY_EMISSIONS, MEDIUM confidence; no annual figure is claimed.
Combustion at the site prices on a static fuel factor, so an electrically
decarbonised site still owns the fuel-side term; electrically heated plants
move the accounting to Scope 2 at the marginal operating emissions rate
(MOER), and the host owns that classification. Convert only a host-estimated
fuel/kWh change from metered data.

## Deviations

- **This rule extends the reference rather than transcribing it.** Ch.14 covers
  HW-0001, HW-0002 and HW-0003 only, so there is no reference card behind this one —
  no published description, operating states, diagnosis list, tunables line or
  test vectors. The detection is paraphrased from PNNL-27338 §4.5.2 (Katipamula
  et al. 2018); `name`, `severity` and `method` come from `faults/hw/README.md`.
- **Daily MAX−MIN → rolling sampled baseline plus dwell.** PNNL's reset checks
  run once a day at midnight over the prior day's array; this rule retains
  the weekly sampled reference. Tolerances are half the reference range — the
  half-range convention, because a signal swinging ±t about a baseline spans 2t.
  Detection is equivalent for a setpoint that moves and returns, and slightly
  conservative for monotonic drift inside one window, where a range test would
  still call it flat.
- **10 °F becomes a 2.75 °C half-range.** The point dictionary carries
  `hws_temp_sp` in °C, so the conversion happens here once: a 10 °F interval is
  5.56 °C, half-range 2.78, shipped as 2.75 (a 5.5 °C range). The rounding is 1%
  tight — a hair less willing to call the setpoint flat, so it errs toward
  silence — and 2.75 is exactly representable in binary, which lets the boundary
  be pinned to the bit rather than to within a rounding error.
- **The 7-day window comes from the former AHU-0023, not from PNNL.** PNNL's window
  is one calendar day, which works there because the daily batch discards its
  evidence at every midnight; a rolling dwell does not, and a one-day dwell would
  alarm on the first stable weekend of the season. Seven days is also what makes
  the weather gate meaningful, since a front takes days to move through.
  `evaluation_window` drives all four timing parameters together and hosts must
  set them as a group.
- **The OAT gate is a library addition; §4.5.2 has none.** PNNL's test is a bare
  range test on the setpoint trend with no driver condition, so a plant holding
  its setpoint through a genuinely stable week is a fault by that algorithm and
  NO_EVAL by this one. The conjunct can only make the rule quieter — it never
  creates a finding — and it buys the degradation property above: a dead OAT
  sensor suppresses the rule rather than having the flat setpoint it caused
  reported as a controls fault.
- **The 8 °C minimum OAT range comes from the former AHU-0023** (shipped as
  `oat_variation_tolerance = 4 °C`, half-range), because PNNL has no gate and so
  supplies no figure. It is a low bar any heating season clears — 8 °C of
  movement across a week is unremarkable weather anywhere a boiler runs.
  Lowering it makes the rule evaluable more often and therefore noisier.
- **The DHW case is a precondition, not a detection.** A plant holding 60 °C for
  domestic hot water has a legitimate flat setpoint, and nothing in two points
  distinguishes it from a plant nobody programmed. Same limitation HW-0003
  records, same answer: exclude the rule, bind a heating-only boiler where the
  plant has one, or gate host-side on the DHW load. Widening `sp_flat_tolerance`
  would convert a false positive into a blind spot.
- **NO_EVAL is surfaced as `yOatVaried`.** Boolean logic has no tri-state, so
  evaluability is a second boundary output the host consults before interpreting
  `yFault` — false means NO_EVAL, never healthy. The output is a stateful
  window test over the signal's own sampled baseline.
- **Sampling limits.** A moving average would measure a mean. This detector
  needs a held reference and continuous dwell inside a band. A reset excursion
  entirely between ticks is invisible; the vectors exercise a 5-minute tick.
- **Strict comparisons on both tolerances.** `Reals.LessThreshold` is `u < t`, so
  a setpoint deviating exactly 2.75 °C clears the flatness dwell and an outdoor
  temperature deviating exactly 4 °C counts as varied. Equality is measure-zero
  in continuous data and perfectly reachable in a BAS that quantises setpoints
  to whole degrees, so both boundaries are pinned from both sides.
- **`alarm_delay` = 24 h implemented as `TrueDelay` on the fault conjunction**;
  the evaluation window itself is enforced by the two flatness dwells.
  `delayOnInit = true` on every `TrueDelay` (startup conservatism per
  AHU-0016), so a rule loaded onto an already-faulted plant still waits the
  full window plus delay. PNNL has no analog to the delay, its evaluation being
  one shot per midnight.
- Both `missing-reset` and `hot-water-plant-faults` list HW-0008. The former
  illustrates the trend method on air systems; the latter's Step 3
  "Investigate distribution, setpoint, and tracking" checks the
  distribution-side supply temperature, reset endpoints and operating state.
- **Blind spots.** The rule reads the setpoint, never the water: a plant whose
  setpoint schedules beautifully while the boilers make design-temperature water
  anyway is diagnosis 4 and invisible here — pair with HW-0002 and HW-0007
  to see it. Diagnoses 1–3 are one signature. A reset driven by something other
  than weather (a valve-request trim-and-respond sequence, which some hot water
  plants run) can stay flat for good reasons while the weather moves, because one
  coil holds it. The host hides that near the ends of the range and, with a reset
  that follows the valves, at every setpoint while it is asked for more (Host
  requirements). Weather also varies while the plant is off, but the rule does not
  see it: the host feeds it the last settled values until the first frame for a reading after
  the stop.

## Notes

See [Missing Reset](../../../playbooks/missing-reset.md) for the trend method and
[Hot Water Plant Faults](../../../playbooks/hot-water-plant-faults.md)
Step 3 "Investigate distribution, setpoint, and tracking"
for the distribution-side checks. The commissioned-sequence workup is
[Hydronic DP and HWS Reset](../../../playbooks/hydronic-dp-hws-reset.md), which
binds this card and HW-0006 directly. Plot
`hws_temp_sp` against `oat` over the window first: a flat line against moving
weather is this fault, and a line that moves but never leaves a 2 °C band is
diagnosis 3, which looks programmed in a screenshot and behaves almost as badly.

`clusters` is deliberately empty. CLU-02 ("Missing Reset Strategy") is an
AHU-scoped cluster triggered by AHU-0023, and membership is
`clusters/clusters.json`'s to declare — the same call the CHW pair made. If both findings occur, investigate both resets on the same visit;
the two flat setpoints do not prove a common cause.

### Host requirements

Confirm what the heating reset follows. Bind `hws_temp_sp` to the live setpoint
the plant tracks (the plant-level target on a staged plant), and `oat` to a
qualified outdoor sensor. Record the evidence of plant enable and service to
the heating loop, its freshness limit, and the time that the plant needs to
settle after its longest normal start. Service counts by the days in the
conditions above. An unspecified settling time, off-season operation or a DHW
load holding the setpoint fixed yields NO_EVAL.

Report FAULT/OK from `yFault` only with heating service proven now and settled,
enough such days, `yOatVaried` true and no condition of the next paragraphs
hiding it; otherwise report NO_EVAL.
During a known plant stop, count no service time. The last settled setpoint
and OAT from before the stop, in the frames on the sample instants, drive the
sampled references, dwell and alarm delay on the original clock until the
first frame for a reading after the stop, and the verdict is NO_EVAL until
that frame. Too few such days hide the verdict and discard nothing. Loss of
season or reset applicability, unknown service, invalid inputs or rebinding
discards history. Prime a new full window from the first settled observations;
the initial true `yOatVaried` does not establish readiness.

A working reset can rest at one end of its range for weeks while the weather
moves. The conditions here tell that from a setpoint that is never reset
([#460](https://github.com/jscott3201/open-control-library/issues/460)). The graph
runs on in all of them, and only the verdict is hidden.

**Values of the site.** The highest and the lowest setpoint that the reset may reach, what the reset
follows, and the value that goes with it below. They come from the design or from commissioning and
are never read from the controller, because a controller that was left at an old fixed value, or set
to ignore no requests, would hide its own fault. If a value is not known, the verdict is NO_EVAL. If
an entered limit lies beyond what the reset really reaches, a healthy reset can alarm again, so when
in doubt enter a value a little inside the range. Where the whole range is about as small as
`sp_flat_tolerance`, the rule can hardly judge.

**The slope of a reset on a line.** Where the reset moves its setpoint on a line with the outdoor
temperature, a weak line looks like no reset: the outdoor temperature leaves its tolerance while the
setpoint stays within its own. So the site also enters the design slope of that line.
`oat_variation_tolerance` must be at least `sp_flat_tolerance` divided by this slope, and never less
than the shipped 4 °C. The quotient has no margin: enter a little more, for sensor noise and for a
setpoint that follows slowly. The shipped value is too small for a line of less than 0.69 °C for
each degree outdoors: at 0.6 °C the quotient is 4.6 °C, so enter about 5 °C. The price is that the
rule finds a missing reset less often in mild weather, and with a very weak slope it may not find it
there at all.

With several slopes, the weakest one that is not flat counts. A flat part inside the range is
treated like an end of the range: NO_EVAL while `hws_temp_sp` lies no more than `sp_flat_tolerance`
from it. If the slope is not known, the verdict is NO_EVAL. A line on another signal has no slope
for the outdoor temperature, so it is not known either, unless the design gives one. A reset that
follows valves or requests has no line, and the shipped value stays.

**At the lowest setpoint.** NO_EVAL while `hws_temp_sp` lies no more than `sp_flat_tolerance` above
it, or anywhere below it. A setpoint that is stuck there is not found.

**At the highest setpoint** it depends on what the reset follows. "There" means no more than
`sp_flat_tolerance` below this setpoint, or anywhere above it. Other than at the lowest setpoint,
the verdict is NO_EVAL there only where this list says so:

- *The outdoor temperature.* Feed `oat` as no less than the outdoor temperature at which the reset
  reaches this setpoint, because in colder weather a working reset has nothing left to do. When in
  doubt enter a warmer one. A plant that stays below this temperature all week is not judged.
- *Coil valves.* NO_EVAL while the reset is asked for more, and for one hour after that, not only at
  this end but at every setpoint: one coil with an even load can hold a working reset in the middle
  of its range too. The reset is asked for more while the most open valve is at or above the
  position at which the reset stops lowering the setpoint. The site enters that position from the
  design. Read the same valve signal that the reset reads, even if that is the command: the question
  is what the reset was asked, not what the valve did. If the host does not see this signal, the
  verdict is NO_EVAL at all times. It is the point to add if the site wants a verdict: the host
  reads it, the rule itself has no input for it. The hour, for valves and for requests, is a choice
  of the library: it has to be long enough for a working reset to leave the tolerance. Where the
  design is slower, enter `sp_flat_tolerance` divided by the design rate of lowering the setpoint,
  for example almost an hour and a half for 2.75 °C at 0.5 °C in 15 minutes. The hour, or the longer
  time, counts only while the plant runs and has settled. A stop does not use it up.
- *Requests.* NO_EVAL while `hws_temp_sp` lies no more than `sp_flat_tolerance` below it, or above
  it, and there are more requests than the reset ignores, and for one hour after that. The site
  enters that number from the design. In the middle of its range such a reset never rests, and the
  rule is quiet there without a condition.
- *Something else, or requests that the host does not see.* NO_EVAL at all times while `hws_temp_sp`
  lies there. A setpoint that is stuck at its highest value, the most common form of this fault, is
  then not found.
- *Nothing, because the design has no reset.* The site states this; an empty field is not that
  statement and stays NO_EVAL. No condition at this end, and no slope. As the lowest setpoint, enter
  what the design allows. If the design has a reset that is switched off or was never set up, the
  site enters the design limits and what that reset should follow, and does not state "no reset".

**One coil or zone that asks for more all the time** hides a setpoint that is never reset: at the
highest setpoint, and with a reset that follows the valves wherever it is stuck. Show it as the
reason for the NO_EVAL, and look at it first: it also keeps a working reset away from the lowest
setpoint, so that the reset saves little or nothing.

Planned host cases ([#169](https://github.com/jscott3201/open-control-library/issues/169)):
weather versus request/DHW operation, short stop across a sample tick versus
insufficient heating-service time, flat or stale OAT, and recovery. The stamp
covers graph replay only.

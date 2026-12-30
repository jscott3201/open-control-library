---
schema: ocl/card/v1
kind: fault
derived_from: null
id: HW-0006
name: HW loop DP reset not functioning
equipment: hw
status: verified
phase: 2
method: statistical
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "PNNL-27338 §4.3.2 (no DP reset; daily MAX−MIN of the loop DP setpoint against a 2.5 psi range), pp. 4.10-4.11"
  - "PNNL-27338 §4.2.2 (high loop DP), pp. 4.7-4.8 — establishes pump VFD speed as the HW loop's load proxy"
  - "PNNL-27338 (Katipamula et al. 2018) — adapted via an internal paraphrased deep-read digest, not distributed (rule candidate 5)"
  - "Sibling-rule precedent: CHW-0003 (window, alarm delay, half-range tolerance), CHW-0002 (sampler+dwell activity conjunct and its NO_EVAL output)"
  - "Library extension: HVAC FDD Reference v1.0 ch.14 specifies HW-0001 through HW-0003 only — index framing in faults/hw/README.md"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [HW-0008, CHW-0003, AHU-0024]
playbooks: [missing-reset, hot-water-plant-faults, hydronic-dp-hws-reset]
operating_states: "Heating season, HW distribution running on variable-speed pumps, for 5 h or more on at least 3 of the last 4 calendar days"
preconditions: "hw_dp_sp must be the setpoint the pumps actually control to — the active value in the pump controller, not a design figure in a schedule table — and hw_pump_vfd_speed must be the speed of a pump on that same loop. On a lead/lag set bind the lead pump: a lag pump's speed is pinned by staging logic rather than by the building, and it reads flat while the loop swings. On primary/secondary plants bind the secondary (distribution) pumps; a constant-speed primary has no reset to fail. A loop whose pumps have no drive at all must not be bound: there is no DP reset to detect and the speed input has nothing to say. The plant must have run for 5 h or more on at least 3 of the last 4 calendar days, today included; with fewer such days the verdict is NO_EVAL. While the plant is stopped, and after its start until it has settled, the verdict is NO_EVAL too, but the graph runs on, and a stop of any length does not start the rule fresh: it needs 4 days, and a plant that stops at night would otherwise never be judged. In the frames of all that time both inputs carry their last settled values from before the stop, because with live values a pump speed that falls to zero every night would count as a speed that varies, and a setpoint that goes to another value in each stop would hide the fault. The stop begins with the command to shut down: a reading that is already falling must not reach the rule. The settling time is the site's own value and covers the longest normal start of the plant. A settling time that is too short can give false alarms or hide the fault. An alarm that was active when the verdict was hidden is 'not judged since', and cleared only by a quiet verdict that the host shows after 4 days that were judged for 5 h or more each without an alarm, and more than 4 × 24 h after the last fresh start. The first frame comes when every input of this rule has a reading made since the rule was started, from a plant that runs and has settled. Until then the verdict is NO_EVAL. This holds after every fresh start, such as the very first one. The first frame gives the reference for the whole window, so its values must never come from a stopped plant. The site enters from the design the highest and the lowest pressure that the reset may reach, what the reset follows and, for a reset on a line, the slope of that line. These values are never read from the controller, and without them the verdict is NO_EVAL. A design without any reset is a case of its own (Host requirements). pump_variation_tolerance must be at least sp_flat_tolerance divided by that slope, and never below its default. The verdict is also NO_EVAL while hw_dp_sp lies no more than sp_flat_tolerance above the lowest pressure, or below it; the same goes for a flat part of the line. At the highest pressure, a reset on a line with the pump speed gets a limit on hw_pump_vfd_speed: the host feeds no more than the speed at which the reset reaches that pressure. With a reset that follows valves, the verdict is NO_EVAL at any pressure while the reset is asked for more, and for one hour after; the host reads the same valve signal that the reset reads, even if that is the command. Where it does not see that signal, the verdict is NO_EVAL at all times. With a reset that follows requests, it is NO_EVAL within sp_flat_tolerance of the highest pressure, or above it, while there are more requests than the reset ignores, and for one hour after; where the host does not see them, it is NO_EVAL there at all times. The hour, or the longer time of a slower design, counts only while the plant runs and has settled; a stop does not use it up (Host requirements). Evaluability is signalled in-rule by yPumpSpeedVaried: when it is false the verdict is NO_EVAL, not healthy. Finally, confirm the setpoint point is actually written: a BAS that trends the reset output only while the reset is enabled shows a flat last-known value that no pump is following. The host must make a frame on every 259200 s sample instant, with the last reading of every input of this rule at or before that instant, and one frame for each reading of any input of this rule, with the time of that reading and the last reading of every other input. Where both fall together, that is one frame (the clock condition). It makes no other frame: one that only repeats the last reading can end a delay between two readings and change the verdict. A host that needs frames closer together reads the value again, and that is a reading. A host that makes one set of frames for all its rules gives this rule only those that belong to it: a frame for a sample instant of another rule, or for a reading that this rule does not take, only repeats the last reading here. The sample instants are the whole multiples of 259200 s of the time that the frames carry. A host whose frame times count from a zero that is not a whole number of 259200 s away has other sample instants and can reach another verdict. A frame made only for the instant is not a new reading, so it does not shorten a gap between readings. A common zero of time is needed only for hosts that are compared with each other or with a replay, and zeros that are a whole number of sample periods apart, for every rule compared, are enough. During a stop, and until the plant has settled again, the host makes a frame on the sample instants only, with the last settled values. That time begins with the stop command and ends when the plant has settled: a reading stamped at the command belongs to it, a reading stamped at its end does not. A reading in that time makes no frame and is never used: the last settled value of an input stands until its first reading after that time. When that time ends, the host reads every input again, also one that it otherwise receives only on a change. The first frame for a reading after that time comes when every input has been read again, with the last reading of every input and the time of the last of these readings. A sample instant before it still carries the last settled values of all inputs, and the verdict stays NO_EVAL until that frame. A stop that begins before that frame goes on with the one before: no reading between the two is used, and the values from before the first one stand. While a plant stops again and again within the time that the readings need, the verdict stays NO_EVAL. All of this goes before the clock condition. An alarm that falls due in that time shows at the first frame for a reading after it. If the flat window ends in that time, the alarm delay starts only at the next frame. But an alarm that stands can go out over a stop, and one that has not shown yet can fail to show, when the other input has been within its tolerance of the reference for a window, the time in the stop included: on a sample instant before the first frame for a reading, or at that frame if the new reading still lies within that tolerance or the frame falls on a sample instant. If the fault lasts, the alarm comes back, or shows, about one alarm delay after that input has moved away from the reference by its tolerance or more. Until then the finding of an alarm that the host showed before the stop stays 'not judged since'. The sample period is the parameter evaluation_window, 259200 s as shipped. Where the site sets another value, the sample instants are the whole multiples of that value."
points:
  - Hot_Water_Differential_Pressure_Setpoint
  - Motor_Speed_Sensor__Hot_Water_Pump
outputs:
  - name: yFault
    description: True while the HW loop differential-pressure setpoint has stayed flat over the evaluation window despite sufficient pump-speed variation, for at least alarm_delay
  - name: yPumpSpeedVaried
    description: Evaluability signal — true until pump speed has remained within tolerance of its sampled baseline for a full window, including during startup; false means NO_EVAL and the host must ignore yFault
params:
  evaluation_window:
    default: 259200.0
    unit: s
    description: Window over which setpoint flatness and pump-speed variation are assessed (3 days); drives both baseline sample periods and both dwell timers
    cxf: [spRef.samplePeriod, pumpRef.samplePeriod, spFlatHeld.delayTime, pumpFlatHeld.delayTime]
  sp_flat_tolerance:
    default: 8.625
    unit: kPa
    description: Max deviation of hw_dp_sp from its sampled baseline to count as flat — half of PNNL-27338 §4.3.2's 2.5 psi (17.24 kPa) minimum expected setpoint range
    cxf: spFlat.t
  pump_variation_tolerance:
    default: 10.0
    unit: "%"
    description: "Max deviation of hw_pump_vfd_speed from its sampled baseline to still count as flat (half an adopted 20-point minimum speed range; PNNL-27338 states no activity gate for this check — see Deviations)"
    cxf: pumpFlat.t
  alarm_delay:
    default: 86400.0
    unit: s
    description: Fault persistence before alarm (24 h)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: "HW distribution pump energy"
  savings_range: "No generic savings range claimed. The former combined 1–3% of site energy figure for supply-temperature and DP reset together is removed: its source and attribution were unconfirmed, and the AHU EEM-12 figure sometimes cited for it prices fan DSP reset, not HW pumps."
  climate_sensitivity: heating-dominant
  runtime_estimation: "Preferred: matched measured pump kW for a commissioned reset — metered pump input power before/after at comparable flow, served load and staging; the saving is the measured difference. No estimate from a pressure setpoint alone. A speed-cube form, pump_waste_kw ≈ measured_hw_pump_kw × [1 − (target_speed/actual_speed)³], is an affinity illustration only along a FIXED system curve at homologous operating points (same served valves/resistance and pump staging, flow proportional to speed, site-calibrated pump model); commissioning a reset changes valve positions and hence system resistance, so cubing across the reset — or across changed staging — is not valid, and not at simultaneously-fixed flow conditions that the reset itself changes. Cubing a DP-setpoint reduction is never valid."
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:527a6de3504e1b1a48626863642cfb06a9739d67c001ee608ce58e0fcde02c5c"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:5c6ff844c264862e31788559af6b96ce"
  mutants: { caught: 7, total: 7 }
---

## Description

The hot water loop holds one differential-pressure setpoint all winter while the
pumps modulate underneath it. Whatever the design-day pressure was is what the
loop gets in November and in March, and the coil valves throttle away the
surplus. Pump power goes with the cube of speed only along a fixed system curve.
A reset opens the valves and so changes that curve, so the saving of a lower
setpoint is measured and not calculated — a fifth off the *setpoint* is not a
fifth off speed. What buys it is a sequence, not a pump.

This rule is a **library extension** — the reference's ch.14 specifies three hot
water rules and no reset checks. The detection is grounded in PNNL-27338 §4.3.2,
which flags a loop whose DP setpoint moves less than 2.5 psi across a day; the
window, the activity conjunct and every block in the graph are this library's.
The pump-speed conjunct is what makes a flat setpoint mean something: a loop
that is off, or whose pumps sit at a fixed speed, holds its setpoint flat for
reasons that have nothing to do with a missing reset.

## Detection Logic

`fixed_setpoint` asserts the exact combined dwell and alarm expiry at 345600 s.

```
baseline(x)      = x sampled and held every evaluation_window (3 days)
sp_flat          = |hw_dp_sp − baseline(hw_dp_sp)| < sp_flat_tolerance,
                   continuously for evaluation_window
pump_flat        = |hw_pump_vfd_speed − baseline(hw_pump_vfd_speed)|
                   < pump_variation_tolerance,
                   continuously for evaluation_window

yPumpSpeedVaried = NOT pump_flat     (false ⇒ host reports NO_EVAL)
yFault           = sp_flat AND yPumpSpeedVaried, sustained for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![HW-0006 block graph](diagram.svg)

This is CHW-0002's detector with the heating loop's points bound to it. Two
symmetric chains compare each signal against a `Discrete.Sampler` hold refreshed
once per window; the sampler emits the live input on its first tick, so there is
no startup artifact. `spFlatHeld` asserts only after the setpoint has stayed
within tolerance continuously for a full window, and an absolute deviation of
8.625 kPa or more from the current reference restarts it. `pumpFlatHeld` does the same for speed, and its
negation is `yPumpSpeedVaried` — "not varied" means a full window of continuous
flatness, so the signal is optimistically true during the first window after
startup, which is harmless because `yFault` needs that same window.

Both dwell timers fire on the same tick when the loop is flat in both signals,
so the fault conjunction is false by construction on that tick and there is no
boundary race. `persist` (24 h) filters the remainder, and every `TrueDelay`
carries `delayOnInit = true`. The earliest alarm from cold start is
`evaluation_window + alarm_delay` (4 days). It takes longer if the setpoint
dwell resets or the driver ceases to qualify. Comparisons are strict, so a signal sitting
exactly on a tolerance falls on the *not-flat* side.

## Possible Diagnoses

The reference algorithm publishes a detection test and no diagnosis list; these
are this library's, in the order a technician should work them.

1. Loop DP reset never programmed — the common case, and a desk fix
2. Reset programmed but disabled, or the setpoint overridden to a fixed value
   and the override never released
3. Valve-position or zone requests never reach the pump controller, so a
   correctly written reset has nothing to respond to
4. DP sensor mounted at the pump discharge rather than at the hydraulically most
   remote coil — a pipe-fitting job, and it makes a correct reset impossible to
   commission
5. Reset running but writing to a different point than the one trended — a
   monitoring artifact and the cheapest thing on the list to rule out

## Energy Impact
EXCESS_CONSUMPTION, PROXY_ESTIMATION. No generic savings percentage is claimed: the
former combined 1–3% of site energy figure for supply-temperature and DP reset
together is removed (source and attribution unconfirmed; the AHU EEM-12 figure
sometimes cited for it prices fan DSP reset, not hot-water pumps). The graph reads a
DP setpoint trend and pump speed; it measures no power. Preferred estimate for a
commissioned reset is matched measured pump kW — metered power before/after at
comparable flow, served load and staging. The affinity cube (`measured_hw_pump_kw ×
[1 − (target_speed/actual_speed)³]`) holds only along a fixed system curve at
homologous operating points with a site-calibrated pump model; a reset changes valve
positions and system resistance, so no cube is applied across changed
resistance/staging, and cubing a pressure-setpoint reduction is never valid.
The saving depends on surplus pressure and achieved speed these points cannot
measure. Confidence is MEDIUM because the rule cannot check the limits that the site
enters: where one lies beyond what the reset really reaches, a healthy reset can
still alarm (Host requirements). Heating-dominant because that is where the loop
runs for months.

## Emissions Impact
Scope 2, PROXY_EMISSIONS; no annual figure is claimed (the former range was by
analogy with a chilled-water case and is removed). Pump waste is purchased
electricity, so it prices at the marginal operating emissions rate (MOER) and
shrinks as the grid does — unlike HW-0008's fuel-side counterpart. Convert only the
host-estimated kWh change above.

## Deviations

- **This rule extends the reference rather than transcribing it.** Ch.14 covers
  HW-0001, HW-0002 and HW-0003 only, so there is no reference card behind this one —
  no published description, operating states, diagnosis list, tunables line or
  test vectors. The detection is paraphrased from PNNL-27338 §4.3.2 (Katipamula
  et al. 2018); `name`, `severity` and `method` come from `faults/hw/README.md`.
- **Daily MAX−MIN → rolling sampled baseline plus dwell.** PNNL's reset checks
  run once a day at midnight over the prior day's array; this rule retains
  the sampled-reference design used by CHW-0002/CHW-0003. Detection is equivalent for a
  setpoint that moves and returns, and slightly conservative for monotonic drift
  inside one window, where a range test would still call the day flat.
- **2.5 psi becomes an 8.625 kPa half-range.** The point dictionary carries
  `hw_dp_sp` in kPa and rules do no unit conversion, so it happens here once:
  2.5 psi = 17.24 kPa, half-range 8.62, shipped as 8.625 (a 17.25 kPa range).
  The half-range is the library's convention, because a signal swinging ±t about
  a baseline spans 2t. The 0.08% difference from an exact conversion is far
  below any BAS's setpoint resolution, and 8.625 is exactly representable in
  binary, which is what lets the boundary be pinned to the bit.
- **The 3-day window is adopted from CHW-0003, not from PNNL.** PNNL's window
  is one calendar day, which works there because the daily batch discards its
  evidence at every midnight; a rolling dwell does not, and a one-day dwell plus
  a 24 h alarm delay would fire on any quiet weekend. Three days spans a weekend
  plus a working day. `evaluation_window` drives all four timing parameters
  together and hosts must set them as a group.
- **Pump-speed range is the activity conjunct, and it is not CHW-0003's valve
  test.** The hot water dictionary has no valve aggregate to bind, so the honest
  analog is the load proxy PNNL's own HW algorithms use (§4.2.2 and §4.4.2 both
  test `avg_pump_vfd`). What it buys is weaker: pump-speed range answers "is
  this loop alive and modulating", not "is any coil starving". A loop pinned at
  its DP limit by a starving coil usually runs its pumps flat out, which
  collapses the speed range and correctly yields NO_EVAL — but a loop that still
  modulates below full speed against a maxed-out setpoint reads as a missing
  reset here, so the host hides the verdict while the reset is asked for more
  (Host requirements). HW-0005 (high loop DP) separates those two on the
  same loop.
- **The 20-point minimum speed range is adopted, and argued rather than cited.**
  §4.3.2 has no activity gate at all, so there is no figure to transcribe;
  `pump_variation_tolerance = 10 %` (half-range) follows CHW-0002's adopted
  `min_load_range` in shape and intent — a low bar a live loop clears easily,
  not a discriminating threshold. A variable-speed loop that never swings 20
  points across three days is riding its minimum-speed floor, running against a
  fixed bypass, or reporting a dead feedback, and NO_EVAL is right in all three.
  Lowering it makes the rule fire more often, not less.
- **NO_EVAL is surfaced as `yPumpSpeedVaried`, where CHW-0003 ships no
  evaluability output at all.** That rule's valve test is a conjunct of the
  fault condition — a starving coil makes the flat setpoint legitimate, not
  unmeasurable. The pump-speed test here is an evaluability question, which is
  CHW-0002's `yLoadVaried` semantics exactly, and it earns its place as an
  output rather than an echo by being a stateful window test over the signal's
  own baseline. Boolean logic has no tri-state, so the host must read it first:
  false means NO_EVAL, never healthy.
- **Sampling limits.** A moving average would measure a mean. This detector
  needs a held reference and continuous dwell inside a band. A reset excursion
  entirely between ticks is invisible; the vectors exercise a 5-minute tick.
- **Strict comparisons on both tolerances.** `Reals.LessThreshold` is `u < t`,
  so a setpoint deviating exactly 8.625 kPa clears the flatness dwell and a pump
  speed deviating exactly 10 points counts as varied. Equality is measure-zero
  in continuous data and perfectly reachable in a BAS that scales setpoints to
  fixed increments, so both boundaries are pinned from both sides.
- **`alarm_delay` = 24 h implemented as `TrueDelay` on the fault conjunction**;
  the evaluation window itself is enforced by the two flatness dwells.
  `delayOnInit = true` on every `TrueDelay` (startup conservatism per
  AHU-0016), so a rule loaded onto an already-faulted loop still waits the
  full window plus delay. 24 h is the value every reset rule in this library
  carries; PNNL's daily batch has no analog, its evaluation being one shot per
  midnight.
- Both `missing-reset` and `hot-water-plant-faults` list HW-0006. The former
  illustrates reset trends on air systems; the latter's Step 3
  "Investigate distribution, setpoint, and tracking" checks the
  actual DP target and the feedback used to adjust reset.
- **Blind spots.** The rule reads the setpoint, never the pressure: a loop whose
  setpoint resets correctly while the pumps fail to track it is a different
  fault. Diagnoses 1–3 produce one signature and cannot be separated here.
  Diagnosis 4 is worse than invisible — it produces a plausible flat setpoint
  this rule reports as a missing reset, which is why Step 1 "Verify
  against the commissioned sequence", item 1 "Obtain the commissioned sequence", of the
  `hydronic-dp-hws-reset` playbook asks where the sensor is. A loop cycling on and off
  around a fixed speed reads as one steady speed, because the host feeds the last
  settled values through each stop, so its verdict is NO_EVAL. And a reset written
  backwards is a working reset as far as a range test is concerned.

## Notes

Compare `hw_dp_sp` with `hw_pump_vfd_speed` over the evaluation window.
[Missing Reset](../../../playbooks/missing-reset.md) illustrates the trend method;
[Hot Water Plant Faults](../../../playbooks/hot-water-plant-faults.md)
Step 3 "Investigate distribution, setpoint, and tracking"
checks sensor taps, loop identity and representative feedback before adjusting reset.
The commissioned-sequence workup for this pair is
[Hydronic DP and HWS Reset](../../../playbooks/hydronic-dp-hws-reset.md), which
binds this card and HW-0008 directly and investigates HW-0005–HW-0008 as a
group without implying a common root cause.

`clusters` is deliberately empty. CLU-02 ("Missing Reset Strategy") is an
AHU-scoped cluster triggered by AHU-0023, and membership is
`clusters/clusters.json`'s to declare — the same call CHW-0002 and CHW-0003
made one system upstream. If both findings occur, investigate both resets on the same visit;
the two flat setpoints do not prove a common cause.

### Host requirements

A working reset can rest at one end of its range for weeks while the pump speed moves. The
conditions here tell that from a setpoint that is never reset
([#460](https://github.com/jscott3201/open-control-library/issues/460)). The graph runs on in all of
them, and only the verdict is hidden.

**Values of the site.** The highest and the lowest pressure that the reset may reach, what the reset
follows, and the value that goes with it below. They come from the design or from commissioning and
are never read from the controller, because a controller that was left at an old fixed value, or set
to ignore no requests, would hide its own fault. If a value is not known, the verdict is NO_EVAL. If
an entered limit lies beyond what the reset really reaches, a healthy reset can alarm again, so when
in doubt enter a value a little inside the range. Where the whole range is about as small as
`sp_flat_tolerance`, the rule can hardly judge.

**The slope of a reset on a line.** Where the reset moves its pressure on a line with the pump speed
or the load, a weak line looks like no reset: the pump speed leaves its tolerance while the pressure
stays within its own. So the site also enters the design slope of that line.
`pump_variation_tolerance` must be at least `sp_flat_tolerance` divided by this slope, and never
less than the shipped 10%. The quotient has no margin: enter a little more, for sensor noise and for
a pressure that follows slowly. The shipped value is too small for a line of less than 0.87 kPa for
each percent: at 0.57 kPa the quotient is 15%, so enter about 17%. The price is that the rule finds
a missing reset less often in mild weather, and with a very weak slope it may not find it there at
all.

With several slopes, the weakest one that is not flat counts. A flat part inside the range is
treated like an end of the range: NO_EVAL while `hw_dp_sp` lies no more than `sp_flat_tolerance`
from it. If the slope is not known, the verdict is NO_EVAL. A line on another signal has no slope
for the pump speed, so it is not known either, unless the design gives one. A reset that follows
valves or requests has no line, and the shipped value stays.

**At the lowest pressure.** NO_EVAL while `hw_dp_sp` lies no more than `sp_flat_tolerance` above it,
or anywhere below it. A setpoint that is stuck there is not found.

**At the highest pressure** it depends on what the reset follows. "There" means no more than
`sp_flat_tolerance` below this pressure, or anywhere above it. Other than at the lowest pressure,
the verdict is NO_EVAL there only where this list says so:

- *The pump speed.* Feed `hw_pump_vfd_speed` as no more than the speed at which the reset reaches
  this pressure, because above it a working reset has nothing left to do. When in doubt enter a
  lower speed. A loop whose pumps stay above this speed for the whole window is not judged.
- *Coil valves.* NO_EVAL while the reset is asked for more, and for one hour after that, not only at
  this end but at every setpoint: one coil with an even load can hold a working reset in the middle
  of its range too. The reset is asked for more while the most open valve is at or above the
  position at which the reset stops lowering the pressure. The site enters that position from the
  design. Read the same valve signal that the reset reads, even if that is the command: the question
  is what the reset was asked, not what the valve did. If the host does not see this signal, the
  verdict is NO_EVAL at all times. It is the point to add if the site wants a verdict: the host
  reads it, the rule itself has no input for it. The hour, for valves and for requests, is a choice
  of the library: it has to be long enough for a working reset to leave the tolerance. Where the
  design is slower, enter `sp_flat_tolerance` divided by the design rate of lowering the pressure,
  for example more than 2 hours for 8.625 kPa at 1 kPa in 15 minutes. The hour, or the longer time,
  counts only while the plant runs and has settled. A stop does not use it up.
- *Requests.* NO_EVAL while `hw_dp_sp` lies no more than `sp_flat_tolerance` below it, or above it,
  and there are more requests than the reset ignores, and for one hour after that. The site enters
  that number from the design. In the middle of its range such a reset never rests, and the rule is
  quiet there without a condition.
- *Something else, or requests that the host does not see.* NO_EVAL at all times while `hw_dp_sp`
  lies there. A setpoint that is stuck at its highest value, the most common form of this fault, is
  then not found.
- *Nothing, because the design has no reset.* The site states this; an empty field is not that
  statement and stays NO_EVAL. No condition at this end, and no slope. As the lowest pressure, enter
  what the design allows. If the design has a reset that is switched off or was never set up, the
  site enters the design limits and what that reset should follow, and does not state "no reset".

**One coil or zone that asks for more all the time** hides a setpoint that is never reset: at the
highest pressure, and with a reset that follows the valves wherever it is stuck. Show it as the
reason for the NO_EVAL, and look at it first: it also keeps a working reset away from the lowest
pressure, so that the reset saves little or nothing.

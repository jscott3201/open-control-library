---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0022
name: Supply air temperature hunting / oscillation
equipment: ahu
status: verified
phase: 2
method: statistical
severity: 3
category: COMFORT_ENERGY
confidence: LOW
estimation_method: QUALITATIVE_ONLY
source:
  - "HVAC FDD Reference v1.0 §9, AHU-0022"
  - "Research-backed; PID instability detection"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [AHU-0004, VAV-0005]
playbooks: []
operating_states: "all (fan running)"
preconditions: "Supply fan running — SAT scatter means nothing in a dead air stream. No verdict for the first 62 min after engine start and after every return to a valid state: smoothing_window + 2 × window (120 + 900 + 900 s) until the averages rest on real readings only, plus alarm_delay (1800 s). Before then an alarm can rest partly on unsettled averages and a false yFault says nothing, so the host reports NO_EVAL. A site that changes one of these parameters adds them up again. SAT sensor integrity is a precondition, not a conclusion: a sensor that flatlines and then jumps produces this same scatter signature (diagnosis 4), so sensor checks clear first. When any of these gates is unmet the verdict is NO_EVAL, not healthy. Frames: the rule asks for one every 30 s or faster. 60 s is supported and is not a NO_EVAL, but there random sensor noise above 1.5 K (standard deviation) can raise false alarms (see Deviations)."
points:
  - Supply_Air_Temperature_Sensor
outputs:
  - name: yFault
    description: True while the smoothed SAT deviation has stayed above oscillation_threshold, and has gone both ways, for at least alarm_delay
params:
  oscillation_threshold:
    default: 1.2
    unit: "°C"
    description: "Mean absolute deviation of the smoothed SAT above which scatter counts as oscillation. MAD units, not standard deviation: the reference's 1.5 °C rolling std-dev corresponds to 1.20 MAD under a Gaussian reading (std = 1.2533 × MAD) and 1.35 under a pure-sine reading (std = 1.1107 × MAD); the default takes the lower bound"
    cxf: absHigh.t
  smoothing_window:
    default: 120.0
    unit: s
    description: "Average taken of SAT before anything else (2 min), so that random sensor noise does not count as hunting. It works only while several frames fall inside it: at frames of 120 s and slower it does nothing. A longer window hides fast hunting: at 180 s a ±3 K sine with a 5 min period is lost"
    cxf: smooth.delta
  window:
    default: 900.0
    unit: s
    description: Scatter window, 15 min — drives the mean stage and the averages of the deviation without and with its sign; a host must move all three paths together
    cxf: [mu.delta, mad.delta, drift.delta]
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (30 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: AHU control loop efficiency
  savings_range: 1-3% of AHU energy while hunting, from valve and damper cycling losses
  climate_sensitivity: neutral
  runtime_estimation: "none in-rule — QUALITATIVE_ONLY; size the opportunity from Energy Impact Reference §4.4 (hunting hours × AHU coil and fan power), not from this rule's output"
emissions:
  scope: "2"
  method: QUALITATIVE_EMISSIONS
validation:
  - kind: simulation_fpr
    harness: simharness/v1
    date: 2026-08-18
    fleet: "B2B OfficeMedium x8 ASHRAE climate zones (1-8), one July + one January week, 3 VAV loops each, host-gated (fan + OS)"
    scenarios: 48
    failures: 0
    notes: "This run measured the rule's earlier graph, which compared SAT scatter with the unit's own 2 h baseline; the present graph has not been swept"
verified:
  content_id: "oce:canon1:af6e4b5539dba24edbd1e6de4ecdd81e8c5cb3ee6bb5db9b9c762ce0a26504ee"
  engine_version: "0.13.0"
  spec_id: "spec:fnv1a128:652e67a409ef730d417e9fa0b20c5fee"
  mutants: { caught: 4, total: 4 }
---

## Description

Supply air temperature swings around its setpoint instead of settling on it.
The signature is scatter, not offset: SAT may average exactly on setpoint while
crossing it every few minutes. An oscillating loop keeps its valve or damper in
continuous motion, wearing the actuator and burning coil energy on overshoot it
then has to undo. The usual cause is proportional gain set too high, or integral
time too short, for the coil's actual authority — often after a valve or
actuator was replaced with a differently sized part. The rule reports hunting
for as long as it lasts, whether it started today or was there when the unit was
commissioned: it asks how far SAT swings and whether it swings both ways, not
whether the unit used to be calmer. Present in roughly 5% of buildings;
severity 3, nothing here is unsafe.

## Detection Logic

```
y      = MovingAverage(sat, smoothing_window)      SAT without the fast noise
mu     = MovingAverage(y, window)
mad    = MovingAverage(|y − mu|, window)           scatter, as a mean absolute deviation
drift  = MovingAverage(y − mu, window)             the same deviation with its sign

yFault = mad > oscillation_threshold
         AND |drift| < 0.8 × mad                   SAT swings both ways
         sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0022 block graph](diagram.svg)

`smooth` averages SAT over two minutes, so that random sensor noise does not
count as hunting. `mu`, `err`, `dev` and `mad` then form a rolling mean absolute
deviation over 15 minutes, since the engine has no rolling standard deviation
(see Deviations for the conversion). `persist` requires 30 minutes of continuous
violation, which rides out one-off disturbances: an economizer changeover or a
setpoint reset lifts `mad` for about one window and then flushes out.
`delayOnInit = true` holds that delay across a restart.

`drift` averages the same deviation with its sign. While SAT swings, the two
sides cancel and `drift` is small. While SAT moves one way, the 15 minute mean
trails behind it, all of the deviation has one sign, and `drift` is as large as
`mad` although nothing swings. A steady cool-down is normal operation, so the
scatter counts only while the size of `drift` is below 0.8 of `mad`. The 0.8 is
fixed in the graph and is not a site setting. `absHigh` and `twoSided` are strict.

`yFault` follows the hunting. For swings of ±3 to ±5 K with a period of 5 to 20
minutes, it rises 34 to 44 minutes after the hunt begins in a unit that was
steady before, stays true while SAT keeps swinging, and clears within 17 minutes
after it stops (21 minutes at ±15 K).

A host shows hunting that was there from the start from minute 62, when the
NO_EVAL time ends. Raw `yFault` can rise earlier, between minute 32 and minute 57
in replay. The averages are still settling then, so the same hunting can be
reported up to 11 minutes earlier or 14 minutes later, depending on the engine
version and on the phase of the swing. From minute 62 on it was on in every
replay.

The rule finds a sine of ±3 K or more with a period of about 5 to 20 minutes at
60 s frames, and from about 4 minutes at 30 s frames. Faster hunting is partly
smoothed away and can stay silent. At ±2.5 K and below the verdict can come and
go or stay silent, depending on the period. Swings slower than about 22 minutes
are not reported: within 15 minutes they look like a one-way change. Hunting on
top of a fast steady change can be hidden for the same reason: ±3 K on a change
of 12 °C per hour is mostly not reported while the change lasts.

## Possible Diagnoses

1. PID loop poorly tuned (oscillating) — gain too high or integral time too
   short for the coil's authority
2. Valve or damper actuator hunting — worn linkage, sticking stem, or a
   positioner fighting its own feedback
3. Conflicting control loops — two sequences acting on the same air stream
   (e.g. a coil loop and a face-and-bypass or mixing loop with overlapping
   ranges)
4. Intermittent sensor signal — a loose SAT wire or failing transmitter reads
   as oscillation with no control defect present

## Energy Impact

COMFORT_ENERGY, LOW confidence, QUALITATIVE_ONLY. There is no direct waste term
to compute: an oscillating loop delivers roughly the right average temperature,
and the loss is in the cycling itself — strokes that overshoot and correct, coil
energy on excursions that cancel out, and the fan and pump work behind them. The
reference puts this at 1–3% of AHU energy while the hunting lasts; confidence is
LOW because no controlled study isolates oscillation losses from the tuning
changes that fix them. Runtime estimation follows Energy Impact Reference §4.4
(hunting hours × AHU coil and fan power) — this rule contributes the hours, not
the kilowatts. Climate-neutral.

## Emissions Impact

Scope 2, QUALITATIVE_EMISSIONS, LOW confidence. Minimal in absolute terms —
control-loop inefficiency, not a stuck-open coil. No avoided-emissions basis is
published for this fault; a host that wants a number should apply its standard
electricity factor to the fan and pump energy attributed above and treat the
result as an order-of-magnitude estimate.

## Deviations

- **No comparison with the unit's own baseline.** The reference also requires the
  short-window scatter to be more than twice the scatter over 2 h. That test finds
  only the start of hunting: a loop that keeps hunting becomes its own baseline,
  so the alarm drops while the fault goes on, and a loop that always hunts is
  never reported. This rule leaves the test out, and reports the reference's
  noisy-but-consistent case at the ±3 K that `vectors.json` gives it.
- **Scatter counts only when it goes both ways.** The reference has no such test.
  Without it a steady change raises alarms with no loop hunting, because the
  15 min mean trails 7.5 min behind SAT: at 12 °C per hour `mad` stands at 1.5 K.
  In replay at 30 s frames, a start from 25 to 13 °C in a straight line over 30 to
  60 min and a change of 12 °C per hour for 45 min or longer both alarmed. The
  price is that hunting slower than about 22 min is not reported.
- **SAT is smoothed over 120 s first.** The reference has no such step. With no
  baseline test, 2 K of random sensor noise would alarm with no loop hunting. The
  price is some sensitivity to fast or square swings: a sine with a 5 min period
  loses a quarter of its amplitude, and a square wave with a 15 min period has to
  swing ±1.39 K instead of ±1.2 K.
- **Frames of 30 s or less.** Two minutes hold four frames at 30 s, and 2 K of
  random noise (standard deviation) stays quiet in replay. At 60 s they hold two:
  noise up to 1.5 K stays quiet and noise above it can raise false alarms. At 120 s
  and slower the smoothing does nothing, so this card claims no protection from
  noise there, and hunts can be missed: at 300 s, one with a 5 min period is, and
  one of 10 or 20 min can be, depending on when the frames fall. Noise of that size
  on a supply air sensor is itself a fault to look at.
- Rolling standard deviation → rolling mean absolute deviation. The reference
  uses `rolling_std`, and the engine's elementary block set has no variance or
  standard-deviation block, so MAD is computed from two `MovingAverage` instances
  plus a subtract and an absolute value.
- The threshold is restated in MAD units, which differ by waveform: for
  Gaussian noise `std = 1.2533 × MAD`, for a pure sine `std = 1.1107 × MAD`, so
  the reference's 1.5 °C std is a MAD of 1.20–1.35. The default takes the lower
  bound, 1.2; a site wanting the conservative end sets 1.35.
- `Reals.MovingAverage` is a continuous-time integral mean, not a sample mean —
  the engine accumulates `u·dt` forward-Euler and divides by the window — so
  hand-computed sample statistics do not match it exactly.
- The reference's "sufficient data in both windows" precondition is implemented
  host-side: the frontmatter requires the host to report NO_EVAL for the first
  62 min. The averages follow one another, so they reach back 120 + 900 + 900 s,
  and `persist` can start to count on them before they have settled. In replay the
  start still changed a verdict at 61.5 min, and never after 62 min.
- `window` binds three CXF parameter paths (the mean stage and the two averages of
  the deviation), where `valve_open_threshold` in AHU-0025 binds two. Hosts must
  set all three together; splitting them changes what the statistic means.
- Both comparisons are strict. The threshold boundary is pinned by bracketing
  rather than an exact-equality tick, because `mad` is a computed
  statistic and cannot be parked exactly on 1.2 the way a staged input can.
- The reference states its test vectors as statistical summaries rather than
  tick traces; each is re-expressed here as a SAT trajectory producing the
  stated scatter. The noisy-but-consistent case runs at a larger amplitude than
  the reference's: at the reference's own numbers it is below the threshold and
  stays quiet here too.
- Severity 3 (warning) and method `statistical` follow the reference's chapter
  9 card.
- The reference tags this fault for AHU and RTU; this card is the AHU-family
  instance, and an RTU-family sibling would restate it against the RTU's discharge-air
  sensor.
- `persist.delayOnInit = true` (Modelica/CDL default is `false`), the library's
  standing choice: a violation already present at load waits out the full 30
  minutes instead of alarming on the first tick after a controller restart.

## Notes

Diagnosis 4 deserves its precondition: a SAT transmitter with an intermittent
connection produces textbook oscillation statistics behind a perfectly tuned
loop. Read the raw trend before touching tuning parameters — control hunting is
smooth and roughly periodic, a failing sensor is neither. No playbook is bound;
Step 2 of [sat-tracking-tuning](../../../playbooks/sat-tracking-tuning.md), written
for AHU-0033, covers a loop that hunts around its setpoint.

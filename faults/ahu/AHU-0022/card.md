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
preconditions: "Supply fan running — SAT scatter means nothing in a dead air stream. While the rule may not judge, the host drops its state, and starts it fresh on the return. No verdict for the first 62 min after engine start and after every such return: smoothing_window + 2 × window (120 + 900 + 900 s) until the averages rest on real readings only, plus alarm_delay (1800 s). Before then an alarm can rest partly on unsettled averages and a false yFault says nothing, so the host reports NO_EVAL. A site that changes one of these parameters adds them up again. SAT sensor integrity is a precondition, not a conclusion: a sensor that flatlines and then jumps produces this same scatter signature (diagnosis 4), so sensor checks clear first. When any of these gates is unmet the verdict is NO_EVAL, not healthy. Frames: the rule asks for one every 30 s or faster. 60 s is supported and is not a NO_EVAL, but there random sensor noise above 1.5 K (standard deviation) can raise false alarms (see Deviations)."
points:
  - Supply_Air_Temperature_Sensor
outputs:
  - name: yFault
    description: True once the smoothed SAT deviation has stayed above oscillation_threshold and gone both ways for alarm_delay, until it falls back to the threshold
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
  content_id: "oce:canon1:697ac3c5abab738454054e797b0ccebba427d5533170fa6b6238c32713825e4c"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:76cf2fb14e496269a6bef3a7449b23ae"
  mutants: { caught: 6, total: 6 }
---

## Description

Supply air temperature swings around its setpoint instead of settling on it.
The signature is scatter, not offset: SAT may average exactly on setpoint while
crossing it every few minutes. An oscillating loop keeps its valve or damper in
continuous motion, wearing the actuator and burning coil energy on overshoot it
then has to undo. The usual cause is proportional gain set too high, or integral
time too short, for the coil's actual authority — often after a valve or
actuator was replaced with a differently sized part. The rule reports hunting
that started today and hunting that was there when the unit was commissioned: it
asks how far SAT swings and whether it swings both ways, not whether the unit
used to be calmer. It goes on reporting while the hunting lasts, within the limits
that Detection Logic gives for a setpoint that moves. Present in roughly 5% of
buildings; severity 3, nothing here is unsafe.

## Detection Logic

```
y      = MovingAverage(sat, smoothing_window)      SAT without the fast noise
mu     = MovingAverage(y, window)
mad    = MovingAverage(|y − mu|, window)           scatter, as a mean absolute deviation
drift  = MovingAverage(y − mu, window)             the same deviation with its sign

start  = mad > oscillation_threshold
         AND |drift| < 0.8 × mad                   SAT swings both ways
         sustained continuously for alarm_delay
yFault = on from start until mad falls back to oscillation_threshold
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
alarm starts only while the size of `drift` is below 0.8 of `mad`. The 0.8 is
fixed in the graph and is not a site setting. `absHigh` and `twoSided` are strict.

`alarm` is a latch. `persist` sets it, and `calm` clears it when the scatter falls
back to the threshold. The direction does not clear it: after a setpoint step the
deviation goes mostly one way for a while although the loop still hunts. Without
the latch, a 5 K step ended the alarm of a ±3 K hunt in 119 of 128 replays, for up
to 51 minutes, which reads as a repair.

`yFault` follows the hunting. For swings of ±3 to ±5 K with a period of 5 to 20
minutes around a setpoint that does not move, it rises 34 to 44 minutes after the
hunt begins in a unit that was steady before, stays true while SAT keeps
swinging, and clears within 22 minutes after it stops (27 minutes at ±15 K).

**An alarm can end while the hunt goes on.** A sudden setpoint step of more than
about 1 K, up to 5 K, can cancel part of a ±3 K swing, and then the scatter falls
to the threshold. In replay up to 1 in 20 single steps ended the alarm, for up to
44 minutes each. Steps that SAT followed over 10 minutes did the same. Repeated
steps can keep the alarm off for hours. So on a unit whose setpoint moves like
this, an alarm that ends does not mean that the loop is repaired.

A host shows hunting that was there from the start from minute 62, when the
NO_EVAL time ends. Raw `yFault` can rise earlier, between minute 32 and minute 57
in replay. The averages are still settling then, so the same hunting can be
reported some minutes earlier or later, depending on the engine version and on the
phase of the swing. From minute 62 on it was on in every replay.

The rule finds a sine of ±3 K or more with a period of about 5 to 20 minutes at
60 s frames, and from about 4 minutes at 30 s frames. Faster hunting is partly
smoothed away and can stay silent. At ±2.5 K and below the verdict can come and
go or stay silent, depending on the period. Swings slower than about 22 minutes
are not reported: within 15 minutes they look like a one-way change.

**A setpoint that moves often can hide a new hunt.** Swings in both directions must
hold for 30 minutes between two moves. These limits come from replays with moves
back and forth, and state the worse of two engine versions:

- Safe: moves of 1 K every 30 minutes or slower, and moves of up to 5 K an hour or
  more apart. Every ±3 K hunt with a period of 5 to 20 minutes was reported, after
  95 minutes at most, or 111 minutes where SAT takes longer than 15 minutes to
  follow a move. A sudden step can still end the alarm for a while, as above.
- Not safe: larger moves, or moves that come more often. Of 56 hunts in each case,
  sudden moves every 30 minutes hid 2 at 2 K, 7 at 3 K, 28 at 4 K and 48 at 5 K, and
  every 45 minutes 2 at 4 K and 3 at 5 K. These hunts were not reported in
  10.5 hours.

On a unit whose setpoint swings by several K more than once an hour, a quiet rule
therefore says little. A supply air setpoint that moves 3 K or more every 45 minutes
or faster is itself worth a look: check the reset that drives it before the loop.

A fast steady change also delays the first alarm: ±3 K on 12 °C per hour is mostly
not reported until the change is over, and then within an hour. An alarm that was on
before such a one-way change stays on through it.

The latch has a cost. When hunting stops and a one-way change of about 10 °C per
hour or more begins at once, the scatter does not fall and the alarm stays until
shortly after the change ends: up to 131 minutes for 12 °C per hour over 2 hours.
On an engine that holds its inputs over a frame, hunting that stops within the
first hour of a fresh start can leave such an alarm on after minute 62, when the
change begins at once (1 of 144 replays).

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

COMFORT_ENERGY, QUALITATIVE_ONLY. There is no direct waste term to compute: an
oscillating loop delivers roughly the right average temperature, and the loss is in
the cycling itself — strokes that overshoot and correct, coil energy on excursions
that cancel out, and the fan and pump work behind them. The reference puts this at
1–3% of AHU energy while the hunting lasts; no controlled study isolates oscillation
losses from the tuning changes that fix them. Confidence is LOW because the alarm is
only a hint, and no repair should be ordered on it before a check on site: a loose
SAT wire or a failing transmitter gives the same scatter on a loop that is tuned
well (diagnosis 4). Runtime estimation follows Energy Impact Reference §4.4 (hunting
hours × AHU coil and fan power) — this rule contributes the hours, not the
kilowatts. Climate-neutral.

## Emissions Impact

Scope 2, QUALITATIVE_EMISSIONS. Minimal in absolute terms — control-loop
inefficiency, not a stuck-open coil. No avoided-emissions basis is published for
this fault; a host that wants a number should apply its standard electricity factor
to the fan and pump energy attributed above and treat the result as an
order-of-magnitude estimate.

## Deviations

- **No comparison with the unit's own baseline.** The reference also requires the
  short-window scatter to be more than twice the scatter over 2 h. That test finds
  only the start of hunting: a loop that keeps hunting becomes its own baseline,
  so the alarm drops while the fault goes on, and a loop that always hunts is
  never reported. This rule leaves the test out, and reports the reference's
  noisy-but-consistent case at the ±3 K that `vectors.json` gives it.
- **An alarm starts only when the scatter goes both ways.** The reference has no
  such test.
  Without it a steady change raises alarms with no loop hunting, because the
  15 min mean trails 7.5 min behind SAT: at 12 °C per hour `mad` stands at 1.5 K.
  In replay at 30 s frames, a start from 25 to 13 °C in a straight line over 30 to
  60 min and a change of 12 °C per hour for 45 min or longer both alarmed. The
  price is that hunting slower than about 22 min is not reported.
- **The alarm is latched.** The reference has neither a latch nor a test of
  direction. Here that test starts the alarm, and only the scatter ends it.
- **SAT is smoothed over 120 s first.** The reference has no such step. With no
  baseline test, 2 K of random sensor noise would alarm with no loop hunting. The
  price is some sensitivity to fast or square swings: a sine with a 5 min period
  loses a quarter of its amplitude, and a square wave with a 15 min period has to
  swing ±1.39 K instead of ±1.2 K.
- **Frames of 30 s or less.** Two minutes hold four frames at 30 s, and 2 K of
  random noise (standard deviation) stays quiet in replay. At 60 s they hold two:
  noise up to 1.5 K stays quiet and noise above it can raise false alarms. At 120 s
  and slower the smoothing does nothing, so this card claims no protection from
  noise there, and hunts can be missed. In replay at 300 s, a hunt with a 5 min
  period always was, one of 10 min in 2 of 8 runs and one of 20 min in 4 of 8,
  depending on when the frames fall; others came late or came and went. Noise of
  2 K on a supply air sensor is itself a fault to look at.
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
  62 min of a fresh start. The averages follow one another, so they reach back
  120 + 900 + 900 s, and `persist` can start to count on them before they have
  settled. In replay a fresh start still changed a verdict at 61.5 min.
- **A host that keeps the state through a gap** instead of starting fresh gets the
  right verdict after 62 min when the readings are steady or hunting. An alarm that
  was on before the gap can stay on while a one-way change of about 10 °C per hour
  or more goes on, until shortly after that change ends: in replay until minute 102
  at most for a straight-line start of up to 90 min.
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
Step 2 "Remote fix: separate tuning, authority, and sequence fights" of
[sat-tracking-tuning](../../../playbooks/sat-tracking-tuning.md), written
for AHU-0033, covers a loop that hunts around its setpoint.

---
schema: ocl/card/v1
kind: fault
derived_from: null
id: SYS-0006
name: Virtual sensor drift detection
equipment: sys
status: verified
phase: 2
method: statistical
severity: 3
category: COMFORT_ENERGY
confidence: LOW
estimation_method: QUALITATIVE_ONLY
source:
  - "HVAC FDD Reference v1.0 §16, SYS-0006 (pdf pp. 144-145) — the residual equation, both published thresholds, the four diagnoses, the whole impact profile, and the Koo & Yoon note"
  - "The reference's own provenance line for that card: Koo & Yoon 2022; Sun et al. 2024 (virtual sensor RMSE 0.30 °C, bias > 1 °C detected reliably)"
  - "Accepted design: internal sensor-health design note (local-only, not distributed) (§2 stance, §2.3 the adjudicates contract, §4.3 MovingAverage history, §4.4 vector strategy)"
  - "Library precedent: SYS-0005 (the pair form of the same question), SYS-0009/SYS-0010 (the role-point sensor family), AHU-0022 (Reals.MovingAverage), HP-0001 and VAV-0001 (host-fitted baselines consumed as ordinary points)"
g36: null
clusters: [CLU-09]
suppresses: []
suppressed_by: []
adjudicates:
  points: [Sensor__physical]
  verdict: invalid_while_active
related: [SYS-0005, SYS-0009, SYS-0010, AHU-0028, RTU-0003]
playbooks: [sensor-drift]
operating_states: "all, within the operating envelope the virtual sensor was trained on. The graph has no gate and evaluates whenever the host publishes a prediction, so the envelope is the host's to enforce: a Ridge model fitted over a summer learning period is extrapolating in January, and its extrapolation error arrives here as a residual indistinguishable from sensor drift. Where the host cannot vouch for the prediction it should stop publishing virtual_value rather than publish a guess."
preconditions: "physical_sensor and virtual_value label Sensor__physical and Sensor__virtual: the host's instance configuration records which real point physical_sensor is bound to, and that record is what resolves this card's adjudicates target. Both thresholds are in the BOUND point's units — the reference's 1.5 and 3.0 are its temperature defaults and MUST be retuned for any other quantity kind. Four host obligations decide whether this rule means anything. (1) The model must never take the accused sensor as one of its own features: a model that uses physical_sensor as a feature can reproduce its error and hide drift in the residual. (2) The learning period must be known-good. A model trained while the sensor was already 2 K high can absorb that offset. Further drift away from the fitted baseline can still produce a detectable residual. (3) Model health is a separate question with a separate rule: the reference's META-FC-050 (statistical model confidence degradation) is what says the Ridge fit has stopped tracking, and a host running it should read a degraded model as NO_EVAL here rather than as sensor drift. (4) Delivery quality is resolved before this rule runs, not by it — a value held over from a dead subscription reads as a residual, and the rule is right about the number it was given and wrong about the sensor (design doc §2.2). Recommended: report NO_EVAL for the first `window` after load, where both statistics are computed over a partial window; the graph will still produce a verdict there, and `bias_present_at_load` pins what that verdict looks like."
points:
  - Sensor__physical
  - Sensor__virtual
outputs:
  - name: yFault
    description: True once the residual has broken either the bias band or the noise band continuously for alarm_delay. While true, the host treats physical_sensor as invalid for every rule bound to this equipment instance that consumes it (see adjudicates), weighed against diagnosis 4
  - name: yBias
    description: "Sub-condition flag, undelayed — the window mean of the residual is outside bias_threshold. True with yFault means diagnosis 1 (calibration drift). Not an evaluability output: a false yBias never means NO_EVAL"
  - name: yNoise
    description: Sub-condition flag, undelayed — the window variance of the residual is above noise_threshold squared. True with yFault means diagnosis 2 (intermittent failure). Not an evaluability output
params:
  bias_threshold:
    default: 1.5
    unit: "varies (the bound point's own units)"
    description: "How far the window-mean residual may sit from zero before the sensor is accused of a calibration bias. The reference's 1.5 °C, which sits above the ~1 °C floor Koo & Yoon report this method detects reliably and above the 0.30 °C RMSE of their model. PER-BINDING: it is a temperature number, and a pressure or humidity binding needs its own."
    cxf: biasHigh.t
  noise_threshold:
    default: 3.0
    unit: "varies (the bound point's own units)"
    description: "Residual standard deviation above which the sensor is accused of intermittent failure rather than bias. The reference's 3.0 °C, published in natural units and kept that way — the graph squares it internally (see Deviations), so a host retunes `noiseThr.k` in degrees and never in degrees squared. PER-BINDING, same caveat as bias_threshold."
    cxf: noiseThr.k
  window:
    default: 3600.0
    unit: s
    description: "Rolling window both statistics are computed over (60 min). LIBRARY-CHOSEN — the reference's tunables line is truncated in the source pdf and publishes no window. One card parameter binds both MovingAverage instances and hosts must set them together. The pinned block retains the full window at a 30 s tick as well as at the shipped 60 s tick."
    cxf: [muResid.delta, muSq.delta]
  alarm_delay:
    default: 1800.0
    unit: s
    description: "Continuous persistence required after either branch trips before the alarm asserts (30 min). LIBRARY-CHOSEN for the same reason as `window`; 30 min is the AlarmDelay the reference publishes for its sibling sensor rule SYS-0005."
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: Virtual sensor health — cascading downstream
  savings_range: "Sensor-dependent; the impact arrives through downstream faults rather than at the sensor (EEM-01, sensor recalibration)"
  climate_sensitivity: neutral
  runtime_estimation: "none — no direct waste term. A drifted sensor spends nothing by drifting; the cost is the decisions taken on it and the diagnostic coverage lost while it is believed, which belongs to the rules this one adjudicates (Energy Impact Reference §4.4)"
emissions:
  scope: "1|2"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:754cc5fc3bb32f4d7a606d9f34edc70efb2ce28636da40414bcbd45d3a92b7a0"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:2fb61cebb744fbc30bd1f8b2d4fc0186"
  mutants: { caught: 5, total: 5 }
---

## Description

Give a sensor a second opinion built from every other point that correlates with
it, and the difference between the two is evidence the sensor cannot supply
about itself. That second opinion is the virtual sensor: a Ridge regression the
host fits over a learning period on three or more correlated features,
publishing a prediction of the accused point every tick. Koo & Yoon (2022)
report an RMSE of 0.30 °C for that kind of model and reliable detection of
biases above about 1 °C, which is the basis for putting a 1.5 °C band around the
residual and believing what crosses it. The graph does two statistics on that
one signal: the window mean, which catches the slow monotone bias, and the
window variance, which catches the transmitter that has started jumping — the
reference's diagnoses 1 and 2, kept separable in the output rather than merged.

**The `adjudicates` contract.** While `yFault` is active, `physical_sensor` is
invalid: the host must return NO_EVAL for every rule on this equipment instance
that consumes it, deriving that set by intersecting each card's `points` with
`adjudicates.points`. The verdict is `invalid_while_active` rather than
SYS-0005's `ambiguous` because the rule names one sensor — its two inputs are
not interchangeable, one being a measurement and the other a computation — and
it is weighed against diagnosis 4 before acting.

## Detection Logic

```
residual = physical_sensor − virtual_value

yBias  = |MovingAverage(residual, window)| > bias_threshold
yNoise = MovingAverage(residual², window) − MovingAverage(residual, window)²
                                          > noise_threshold²
yFault = (yBias OR yNoise) held continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![SYS-0006 block graph](diagram.svg)

Thirteen blocks, one subtraction and two branches off it. The noise branch is
the identity `Var(r) = E[r²] − (E[r])²` built from blocks that exist: `sqResid`
squares the residual by feeding it into both ports of a `Reals.Multiply`, `muSq`
averages that, `meanSq` squares the mean the bias branch already computed, and
`variance` subtracts. `noiseThr`/`thrSq` do the same to the threshold, which is
why the published tunable stays in the bound point's units — retune `noiseThr.k`
to 2.0 °C and the graph compares against 4.0.

Both comparisons are strict, as the reference writes them: a steady residual of
exactly 1.5 reads healthy forever, and so does a square wave of amplitude
exactly 3.0, whose variance is exactly 9.0.

**The window is memory, and it cuts both ways.** `Reals.MovingAverage` is a
continuous-time integral mean, so the statistics migrate rather than jump: a 2.5
bias appearing after a clean hour takes 0.6 of a window (1.5/2.5) to drag the
mean across the band, and the same arithmetic runs backwards after a repair. A
host expecting the finding to disappear the moment the technician closes the
ticket will conclude the repair failed.

The warmup convention is the exception to that patience: until the window fills,
`MovingAverage` divides by elapsed time rather than by the window, so a bias
already present when the controller starts is in the mean within one tick and
the alarm lands one `alarm_delay` later. `persist` asserts at exactly
`T + delayTime` and the disjunction must be held continuously. The timer resets only when
both branches are false on the same tick. `delayOnInit = true` (CDL default `false`) on
`persist`.

## Possible Diagnoses

The reference's four, in its order:

1. **Target sensor calibration drift (bias error)** — what `yBias` names: a
   transmitter reading a fixed amount high or low, with nothing about it that
   looks broken
2. **Target sensor intermittent failure (noise increase)** — what `yNoise`
   names: the reading still averages correctly and has stopped being steady (a
   failing A/D channel, a loose terminal, an element on its way out)
3. **Target sensor wiring degradation** — presents either way: a corroded splice
   adds a bias, a marginal connection adds noise, and one cable can do both
4. **Correlated sensors have drifted (cross-check)** — the residual is a
   difference and this rule attributes all of it to the accused sensor, because
   that is the only point it was pointed at; a drifted model input produces an
   identical output with the accused transmitter in perfect health

Diagnosis 4 is the residual ambiguity to weigh against `invalid_while_active`.
The cheap discriminator is the family: run SYS-0005, SYS-0009 and SYS-0010
on the model's *input* sensors, and a clean bill on the features turns this
rule's finding from a suspicion into an accusation. The expensive one is a
reference instrument, which is where the playbook ends up anyway.

## Energy Impact

COMFORT_ENERGY, LOW confidence, QUALITATIVE_ONLY — the reference's profile.
There is no runtime waste term and this card does not invent one: a drifted
sensor spends nothing by drifting. The cost is entirely cascade, through EEM-01
(sensor recalibration) and the downstream faults a believed-but-wrong reading
causes or hides, and it is accounted for by the rules this one adjudicates.
Confidence is LOW for a structural reason: the statistic is sound and its
detection floor is published (near 1 °C of bias against a 0.30 °C model RMSE),
but the verdict rests on a model that rests on other sensors and on a learning
period nobody in the graph can audit. Diagnosis 4 is a standing false positive
with no in-rule remedy; a model fitted on an already-drifted sensor is a
standing false negative.

## Emissions Impact

Scope 1 or 2 depending on what the mis-measurement drives, QUALITATIVE_EMISSIONS,
LOW confidence, avoided-emissions basis N/A — the reference's assignment. The
ambiguity in `scope` is real: a drifted sensor biasing a boiler is Scope 1, the
same sensor biasing a chiller or economizer is Scope 2, and the sensor itself
emits nothing. The quantity is entirely cascade, which is why
`runtime_estimation` is empty.

## Deviations

- **The Ridge regression is host-side and never enters the graph.** The
  reference's equation begins `virtual_value =
  regression_model.predict(correlated_features)`, none of which is expressible
  in CDL elementary blocks; the prediction arrives as the derived role point
  `virtual_value`, the same way HP-0001 and VAV-0001 consume host-fitted
  baselines. The consequence is that the correlated features are invisible here
  — the rule binds two points where the reference names four or more, which is
  exactly why diagnosis 4 is invisible to it.
- **`rolling_std` becomes variance against the squared threshold.** The engine
  has no standard-deviation block, but `Var(r) = E[r²] − (E[r])²` is buildable
  and `variance > threshold²` is equivalent to `std > threshold` for
  non-negative quantities. Publishing `noise_threshold_sq = 9.0` and skipping
  two blocks was rejected: the reference publishes 3.0 °C, and a tunable in
  degrees-squared is hostile to whoever retunes it on site.
- **AHU-0022 uses mean absolute deviation** against a fixed threshold.
  SYS-0006 instead computes variance from the first two moments; neither rule
  needs a dedicated standard-deviation block.
- **The absolute value on the bias branch is an addition.** The reference writes
  `rolling_mean(residual, window) > bias_threshold` with no `| |`, which as
  written detects only sensors reading *high* — a transmitter drifting 3 K low
  produces a mean of −3 and passes. `absMu` fixes that, matching the treatment
  the reference gives its own paired-sensor rule SYS-0005. The finding does
  not name the direction; the trend does.
- **`window` and `alarm_delay` are library-chosen, because the source publishes
  neither** — the reference's tunables line for this card is truncated in the
  source pdf. `window = 3600 s` is long enough that a process transient averages
  out and short enough that a drifted sensor is named inside a shift, and it
  matches the 60 min `drift_duration` the reference publishes for SYS-0005;
  `alarm_delay = 1800 s` is SYS-0005's published `AlarmDelay`. A site with a
  slower trend interval should raise `window` before anything else.
- **Both statistics need the same history.** The pinned moving average
  sizes its checkpoint ring from `delta`; a 30 s tick still covers the full
  hour. Set `muResid.delta` and `muSq.delta` together so the mean and second
  moment describe the same interval.
- **No window-fill gate in the graph**, because the block divides by elapsed
  time until its window fills — a residual present at load is in the mean within
  one tick. That is the honest behaviour of a statistic computed over the data
  available, but it is less data, so `preconditions` recommends the host report
  NO_EVAL for the first `window` after a restart. AHU-0022 asks for more, because
  its averages follow one another. A transient can exceed the threshold over a partial window even if it
  would have stayed inside the band with a full hour of history.
- **`virtual_value` is consumed and deliberately not adjudicated.** It is not a
  sensor, nothing downstream consumes it, and its health is a model question the
  reference gives its own rule (META-FC-050); a host running that rule should
  read a degraded model as NO_EVAL here rather than as sensor drift. The
  `adjudicates` fan-out is not enumerated on this card by design, so it stays
  complete as rules are added, and this card must not appear in any other card's
  `suppresses`.
- **Two extra boundary outputs, sub-conditions rather than evaluability
  signals.** `yBias` and `yNoise` exist because diagnoses 1 and 2 are different
  failures with different repairs and the `Or` destroys the distinction. They
  are read *with* `yFault`, never instead of it: both are undelayed, so either
  can flicker during a transient without the alarm moving, and a false `yBias`
  never means NO_EVAL — this rule has no evaluability output, because its
  evaluability question (is the model still fit?) lives outside the graph.
- **Thresholds are in the bound point's units.** As in SYS-0005 and SYS-0009,
  the canonical names identify roles. One graph deploys against many real
  points, so the host's instance
  configuration records each binding. Both published thresholds are the
  reference's temperature numbers; a humidity or pressure binding left at 1.5
  and 3.0 is comparing against a band nobody chose.
- **Both comparisons are strict, matching the reference's own operators,** so
  the library's standing `>=` → `>` deviation does not apply here.
- **`persist.delayOnInit = true`** (CDL default `false`), the library's standing
  choice: a residual already outside the band at controller restart waits out
  the full 30 minutes rather than alarming on the first tick. `TrueDelay`
  asserts at exactly `T + delayTime`, so the alarm matures when the OR has stayed true for at least
  `alarm_delay`, including the maturity tick.
- **`clusters: [CLU-09]` is a declaration, not an edit.** CLU-09 already lists
  SYS-0006 as a member with SYS-0005 as trigger, and
  `playbooks/sensor-drift.md` already names this rule in its Applies-To row and
  in Step 1 "Verify the fault", item 2 "If the FDD system's virtual sensor model".
  Both files predate this card and neither needs an edit.
- **`category: COMFORT_ENERGY` transcribed, not argued.** SYS-0009 departs to
  `PROTECTIVE` on the grounds that a sensor gate delivers avoided false alarms
  rather than energy, and the argument applies word for word here; it is not
  taken because the reference publishes a profile for *this* card and it says
  COMFORT_ENERGY. The family is now split between the two labels, and making it
  consistent is a library-wide call. Severity 3 and `method: statistical`
  likewise.
- Operating states and preconditions are declared in frontmatter for host
  enforcement rather than encoded in the block graph, per the library's design
  stance.

## Notes

Reference note, transcribed: "Koo & Yoon (2022): virtual sensor RMSE of 0.30 °C,
bias > 1 °C reliably".

Read `yBias` and `yNoise` before dispatching, because they change the work
order. A bias finding is a calibration — the transmitter is fine, its zero is
not. A noise finding is rarely a calibration at all; it is a connection, a
channel, or an element that has begun to fail, and recalibrating it wastes a
visit. A sensor showing both is usually the second one.

Check the model's inputs before believing the model: diagnosis 4 costs nothing
to rule out from a desk. A residual that starts the day a chiller was rebalanced
or an air handler changed sequence is a stale model, not a drifted sensor, and
META-FC-050 is the rule that says so.

Retraining resets what this rule can see, so build it into the procedure. A
model refitted on biased readings may absorb the bias into its baseline.
The finding can clear without a repair; subsequent drift away from the new
baseline can still raise it again. Retrain after the
calibration, never before, and treat a fault that cleared without a work order
as a retraining event to be explained.

The family's members answer different questions about the same transmitter:
SYS-0009 catches the sensor that has stopped moving, SYS-0010 the one that
jumps further than the process can, SYS-0005 the one that disagrees with a
partner in the same air stream, and this one the one that disagrees with
everything else at once. The
[sensor-drift](../../../playbooks/sensor-drift.md) playbook covers the
verification and service workflow for all four.

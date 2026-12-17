# Event counters under CDL event semantics

[Issue #260](https://github.com/jscott3201/open-control-library/issues/260).
The Engine's [CDL semantics audit](https://github.com/jscott3201/open-control-engine/blob/development/docs/design/cdl-semantics-audit.md)
ruled that this redesign lands before Engine slice 13, event iteration. Its
order A puts slice 12, block-wise hold, first. This note proposes; it changes
no bundle, card, vector or tool.

## Decision in brief

- **The counter.**
  - A free-running `Integers.OnCounter` counts the events.
  - The window count is the count at the latest sample instant minus the
    count n instants earlier.
  - A `Discrete.Sampler` and n chained `Discrete.UnitDelay` blocks read the
    count on one sample period Ts, and the comparison is made as an
    Integer.
- **The sample period** is the host tick the card is commissioned at, and
  n·Ts = W. At that tick the window is exact to the frame, as today's is.
- **A guard built from CDL blocks** reports NO_EVAL in two cases:
  - for the first window;
  - for one window after any frame interval that holds more than one sample
    instant.

  Such a host would otherwise get wrong verdicts with no diagnostic.
- **Blocks.** Every block is an existing CDL elementary block.
- **Measured.**
  - The counter and the guard match OpenModelica.
  - 12 of the 148 committed scenarios change. 10 are first-window artefacts,
    and 2 report an alarm later.
  - The 8 rules without a continuous class give the same changes at a
    second, faster frame period.
- **[Not verified](#not-verified)** lists what is argued, not measured.

## The routines

A scan of all 663 `.oce` files at `74c4e93` covered the fault graphs and
mutants, the routines and their mutants, and the binding subjects: 137 fault
graphs and 499 fault mutants. It confirms the audit's list.

- **Where.** Event blocks occur only in these 11 rules: 13 lanes, in 60 of
  the rules' 61 documents. PMP-0004's `count_running_samples` mutant has no
  event block.
- **The lane.** Every lane runs this chain:
  1. `Change` or `Edge`;
  2. `BooleanToInteger`;
  3. `IntegerToReal`;
  4. `MovingAverage(W)`;
  5. `MultiplyByParameter(k = W/tick)`;
  6. `GreaterThreshold`.
- **The trigger blocks.** The lanes hold 2 `Integers.Change`, 6 `Edge` and
  5 `Logical.Change`.
- **Nothing else.** Nothing was missed, and nothing was wrongly included. The
  corpus has no `Integrator`, `Timer`, `TimerAccumulating`, `Latch` or
  `Toggle`.

| Rule | Event | W (s) | k | Count > | Persist (s) | Tick (s) | Source of the count |
|---|---|---|---|---|---|---|---|
| [AHU-0004](../../faults/ahu/AHU-0004/card.md) | `Integers.Change` | 3600 | 12 | 7 | 3600 | 300 | G36-2018 §5.16.14, FC#4: a sliding one-hour count of operating-state changes |
| [CHW-0009](../../faults/chw/CHW-0009/card.md) | `Edge` | 3600 | 60 | 3 | none | 60 | PNNL-29078 §10.1: chiller starts |
| [FCU-0001](../../faults/fcu/FCU-0001/card.md) | `Integers.Change` | 3600 | 20 | 7 | 3600, window gate | 180 | The card's G36 citation names no edition; its limit follows G36-2018 §5.16.14 |
| [HP-0002](../../faults/hp/HP-0002/card.md) | `Edge` | 3600 | 12 | 4 | 1800 | 300 | HVAC FDD Reference v1.0 HP-0002: defrosts per hour |
| [HW-0001](../../faults/hw/HW-0001/card.md) | `Edge` | 3600 | 12 | 4 | 900 | 300 | HVAC FDD Reference v1.0 HW-0001: starts per hour |
| [HW-0011](../../faults/hw/HW-0011/card.md) | 2 × `Change(Greater(u, MovingAverage(u)))` | 1800 | 30 | 6 | 300 | 60 | NIST 2013: oscillations per window |
| [PMP-0004](../../faults/pmp/PMP-0004/card.md) | `Edge` | 3600 | 60 | 4 | none | 60 | DOE/HI sourcebook: repeated starts |
| [RTU-0001](../../faults/rtu/RTU-0001/card.md) | `Edge` | 3600 | 60 | 6 | 900 | 60 | HVAC FDD Reference v1.0 RTU-0001: starts per hour |
| [TOWER-0003](../../faults/tower/TOWER-0003/card.md) | `Edge` | 3600 | 60 | 5 | 900 | 60 | DOE/PNNL O&M guide §9.5.6: starts per hour |
| [VAV-0005](../../faults/vav/VAV-0005/card.md) | `Change(Greater(u, MovingAverage(u)))` | 1800 | 30 | 10 | 900 | 60 | HVAC FDD Reference v1.0 VAV-0005: reversals per window |
| [VFD-0004](../../faults/vfd/VFD-0004/card.md) | 2 × `Change(Greater(u, MovingAverage(u)))` | 900 | 15 | 6 | 300 | 60 | NIST 2013: oscillations per window |

The tick column is both the vector clock and the tick each card is
commissioned at. Every source counts events in a trailing window, and none
defines a duration.

**Other tick-coupled idioms.** These are coupled to a sample period, not to a
pulse:

- `UnitDelay` and `Sampler` appear in AHU-0023 and AHU-0024, SYS-0009,
  SYS-0010, VAV-0007 to VAV-0009, HW-0006, HW-0008, CHW-0002 and CHW-0003.
  - The SYS-0010 and VAV cards require the sample period to equal the host
    tick.
  - All of them share the host constraint described below.
- The hunting rules compare a continuous signal with its moving mean. The
  Engine sees a crossing between frames only at the next frame, and
  `ZERO-CROSSING` is deferred past 1.0.
- The cards' `MovingAverage` tick bands predate the current history sizing.
  An example is 57.15 s, from a 64-slot ring.

## What CDL computes

OpenModelica 1.25.1 ran AHU-0004's counting path on four traces:
- eight changes 300 s apart;
- eight changes 60 s apart;
- each of those, moved 1 ms earlier.

The setup:
- the Engine's pinned image,
  `openmodelica/openmodelica@sha256:79ddca5f56265f2b5811140589eccd809f7522ec5c553ae631ef606eeb8f9864`;
- the solver settings of the Engine's `tools/openmodelica-event-reference`;
- Modelica Buildings `eccb40b3`, whose CDL classes used here are
  byte-identical to the Engine's vendored `a131864e`;
- MSL `7a4bf7de`;
- two unrelated example models that 1.25.1 cannot parse, masked.

The `MovingAverage` output is 0 in all 166 output rows of the four runs.
- A `Change` lasts no time, so the shipped counter never trips under CDL.
- Slice 13 gives the Engine that value.

Today's Engine holds the pulse for a frame, so its count depends on the
frame period.
- On the 300 s trace at 300 s frames, `k = 12` reaches 10.67 in the first
  hour and is above 7 on 11 of 25 frames.
- At 60 s frames the same graph peaks at 2.13 and never trips.

## Candidates

| | (a) Count − delayed copy | (b) Tumbling window | (c) Sampled sliding count | (d) Duration |
|---|---|---|---|---|
| Blocks | `OnCounter`, `UnitDelay(W)`, `Subtract`. CDL has no continuous delay. | `Sampler(W)` − `UnitDelay(W)` on the counter, or `OnCounter` reset by `SampleTrigger` and read through `Pre` | `OnCounter`, `Sampler(Ts)`, n × `UnitDelay(Ts)`, `Subtract`, `RealToInteger`, `Integers.GreaterThreshold` | `TimerAccumulating` reset per window |
| Window | W to 2W, depending on phase | Fixed blocks of W; a burst across a boundary is split | W, ending at the latest sample instant | Time, not events |
| Start-up | A lower bound | A partial first block | A lower bound | Partial |
| Memory | 2 values | 2 values | n + 1 values | 2 values |
| OpenModelica vs Engine today | Agree (argued) | Sampler form agrees (argued). The reset form is a frame late through `Pre` (`EVT-ITERATE`). | Agree (measured) | `TimerAccumulating.u` holds a continuous input |
| Slices 12 and 13 | Unchanged | Reset form changes at 13 | Unchanged | Changes at 12 |
| Source fit | The window runs past the source's hour | The source asks for a sliding window, and persistence changes meaning | Meets it to the sample period | No source counts time |

Three variants of (c) were rejected.

- **`TriggeredMovingMean`.** One form recovers the count n samples back from
  two triggered means, (n+1)·mean(n+1) − n·mean(n). Another averages the
  per-sample increments.
  - Both extrapolate during warm-up.
  - In today's Engine, neither samples when the frame period equals Ts. A
    data input that a pulse reaches keeps the rising edge (the execution
    profile's fallback rule), and a `SampleTrigger` that is true on every
    frame never rises.
  - Against OpenModelica, 19 of 25 frames differ at 300 s frames.
  - At 60 s frames the Engine also drops the start sample at t = 0, and 20
    and 25 of 121 frames differ.
- **A pulse stretched by `TrueFalseHold` into `MovingAverage`.**
  - It depends on internal time events (slice 14).
  - It merges changes closer together than the hold.
  - It keeps the warm-up divisor.
- **`MovingAverage` of held per-sample increments.**
  - It is a continuous block (slice 12).
  - It gives fractional counts between grid instants.
  - It extrapolates during warm-up.

## Recommended counter

```
status, or Change(u)
  → OnCounter(trigger; reset = Constant(false)) → IntegerToReal = count

count → Sampler(Ts) ───────────────────────────────────┐
count → UnitDelay(Ts) → … → UnitDelay(Ts)   (n stages) ─┴→ Subtract → RealToInteger

  → Integers.GreaterThreshold(t = limit) → And(guard: no skip) → persistence, as today
```

- **Trigger.** `OnCounter` counts rises of its trigger.
  - The 6 `Edge` lanes feed the status in directly, which removes the pulse
    from those lanes. Every scenario and every checked instant is identical
    with or without the `Edge` (measured).
  - The `Change` lanes keep their `Change`.
- **Register.** The `Sampler` and the first `UnitDelay` both read the count.
  Under CDL a `UnitDelay` stores its input at each sample instant and
  outputs the previous store, so stage j holds the count j instants back.
- **Window.** The count on [k·Ts, (k+1)·Ts) is the number of events in
  ((k − n)·Ts, k·Ts].
  - This half-open form is the Engine's order at an instant: host inputs of
    frame k take effect at t(k) (`DVG-000013`).
  - OpenModelica sees an input that changes exactly on an instant after that
    instant's sample. The cross-checks therefore move inputs 1 ms earlier.
  - A burst that spans exactly W is always split.
  - An event enters the count at the first sample instant at or after it.
    It leaves n instants later.
- **Start-up.**
  - `OnCounter` and every `UnitDelay` start at 0 (`y_start = 0`). These
    values are fixed in the graph, not card parameters.
  - The first window counts the events since start: a lower bound that never
    extrapolates.
- **Frame 0.** `OnCounter` does not count a trigger already true at
  initialisation, in either OpenModelica or the Engine (the execution
  profile's frame-0 rule). The start-value card parameters no longer reach
  the verdict and retire: `pre_u_start`, `initial_state`,
  `initial_operating_state`, `initial_running_status`, `initial_above_mean`
  and `initial_process_above_mean`.
- **State per lane.** The figures count the Engine's per-instance state.
  - The Engine holds one `i64` count, n + 1 Reals, and a sample index per
    sampled block. The Real difference stays exact to 2^53 events.
  - In OpenModelica the count is a Modelica `Integer`, which is guaranteed
    32 bits: 2^31 events, 68 years at one per second.
- **Arrays.** CDL accepts the register as `UnitDelay del[n]`, and the
  OpenModelica pilots use that form. The Library writes n blocks, because
  SCHEMA G-12 and the Engine refuse instance arrays until `ARRAY-STRUCT`
  (slice 17).

**Evidence.** The OpenModelica setup is as above; the Engine runs used a
prebuilt `oce` 0.12.0, which reproduces all 11 committed receipts.

- **Two frame periods.** The counter gives the same values at 300 s and 60 s
  frames at every 300 s instant:
  - 1 to 8 from 600 s to 2700 s;
  - above the limit from 2700 s to 3900 s;
  - 7 at 4200 s.
- **Consecutive changes.** Changes on consecutive 60 s frames count
  separately.
- **OpenModelica.** The reference is the 1 ms-earlier trace. The Engine
  matches it in all three replays (25 frames at 300 s, then 121 and 121
  frames at 60 s) on:
  - the count;
  - the window count;
  - the Integer verdict;
  - a Real threshold of 7.5.

  A Real `> 7` disagrees only at exact equality after a fall, where
  OpenModelica holds the relation: 1 frame at 300 s and 5 at 60 s. The
  Integer comparison avoids it.

## Sample period: which way the window errs

**Today's counter.** At frame period f, with k matched to f, today's counter
alarms exactly when a count at frame resolution over (t − W, t] does. This
was measured on PMP-0004 and RTU-0001 at 60 s frames, with no missed and no
false alarm.

A burst stays wholly inside the window for E = W − span. With persistence P,
it alarms when E − P is at least one frame.

**A sampled count.** When Ts is longer than f, a sampled count sees each
event up to Ts − f late. The question is which way that lateness errs. The
three options:

- **(i) n·Ts = W.** Never a false alarm: each grid count is the count of a
  real W window. It misses, at some phases, a burst whose E exceeds P by
  Ts − f or less.
- **(ii) n·Ts = W + Ts.** Never misses a burst that some W window holds. It
  alarms, at some phases, on a burst up to Ts wider than that.
- **(iii) Ts = f, the commissioned tick.** Neither error at that tick.
  - A faster host f′ misses like (i), within Ts − f′.
  - A slower host breaks the constraint below and reads NO_EVAL.

| Rule (lanes) | W | P | Tick f | (i) register; missed band | (ii) register; false band | (iii) register |
|---|---|---|---|---|---|---|
| AHU-0004 | 3600 | 3600 | 300 | 300 s × 12; none | 300 s × 13; 300 s | 300 s × 12 |
| CHW-0009 | 3600 | 0 | 60 | 300 s × 12; 240 s | 300 s × 13; 300 s | 60 s × 60 |
| FCU-0001 | 3600 | 3600 | 180 | 300 s × 12; 120 s | 300 s × 13; 300 s | 180 s × 20 |
| HP-0002 | 3600 | 1800 | 300 | 300 s × 12; none | 300 s × 13; 300 s | 300 s × 12 |
| HW-0001 | 3600 | 900 | 300 | 300 s × 12; none | 300 s × 13; 300 s | 300 s × 12 |
| HW-0011 (2) | 1800 | 300 | 60 | 120 s × 15; 60 s | 120 s × 16; 120 s | 60 s × 30 |
| PMP-0004 | 3600 | 0 | 60 | 300 s × 12; 240 s | 300 s × 13; 300 s | 60 s × 60 |
| RTU-0001 | 3600 | 900 | 60 | 300 s × 12; 240 s | 300 s × 13; 300 s | 60 s × 60 |
| TOWER-0003 | 3600 | 900 | 60 | 300 s × 12; 240 s | 300 s × 13; 300 s | 60 s × 60 |
| VAV-0005 | 1800 | 900 | 60 | 120 s × 15; 60 s | 120 s × 16; 120 s | 60 s × 30 |
| VFD-0004 (2) | 900 | 300 | 60 | 60 s × 15; none | 60 s × 16; 60 s | 60 s × 15 |

A band is the range of burst spans next to the alarm boundary, E = P, in
which some phases of the grid give the wrong verdict. Today's counter and
(iii) have no such band at the commissioned tick.

**Measured, at 60 s frames.**

The review's PMP-0004 case: five starts at 7440, 8340, 9240, 10080 and
10920 s, 2 min each. A window at frame resolution holds all 5, so the case
should alarm.

| Counter | Engine | OpenModelica |
|---|---|---|
| Today, k = 60 | Alarms at 10920 s | Not run |
| (i) 300 s × 12 | Never alarms | Never alarms |
| (ii) 300 s × 13 | Alarms at 11100 s | Alarms at 11100 s |
| (iii) 60 s × 60 | Alarms at 10920 s | Alarms at 10920 s |

Sweeps over burst span at each of the five 60 s phases of the 300 s grid:

| Rule | Spans | (i) | (ii) | (iii) and today |
|---|---|---|---|---|
| PMP-0004, 5 starts, P = 0 | 3240 to 3840 s | Misses 10 of the 20 runs that should alarm, at spans 3360 to 3540 s | Alarms on 15 of the 25 runs that should stay clear, at spans 3600 to 3840 s | No error |
| RTU-0001, 7 starts, P = 900 s | 2400 to 3000 s | Misses 10, at spans 2460 to 2640 s | 15 false, at spans 2700 to 2940 s | No error |

The committed vectors, at the committed clocks (148 scenarios):

| Design | Scenarios that change |
|---|---|
| (i) | 18. With FCU-0001 replayed at 60 s, 19: its `burst_ages_out_of_window` alarms at 8700 s, after the window that starts at 8640 s. |
| (ii) | 36. Its boundary scenarios flip to alarms, among them `half_open_window_boundary_clear` and `count_exactly_allowed`. |
| (iii) as the review states it: Ts = 60 s for the 60 s rules, FCU-0001 at 300 s × 12 | 12 (408 stages) |
| (iii) at every card's tick, FCU-0001 at 180 s × 20 | 12; FCU-0001 0/9 at 180 s and at 60 s |

**Cost of (iii).** The register's length follows the tick.
- The 60 s start counters carry 60 stages each.
- The 11 graphs hold 416 stages, against 171 under (i).
- Until slice 17 lets n be a parameter of `UnitDelay del[n]`, a site
  commissioned at another tick needs a regenerated graph.

## The host constraint and the window-valid guard

**The constraint.** No frame interval may hold more than one sample instant
of Ts.
- Frames need not land on the grid. 180 s frames against Ts = 300 s obey it,
  and so do 45 s frames against Ts = 60 s.
- A host that drops frames for longer than Ts breaks it, even at a compliant
  frame period.

**What a host that breaks it sees today.** The Engine fires the merged
instants once, so the register shifts once for several instants.
- The oldest copy is then older than W until the gap leaves the register, up
  to W later.
- The window over-counts, which mostly gives false alarms.
- There is no refusal and no diagnostic.

Measured on PMP-0004 at 60 s × 60, with no guard:

| Host | Starts | Alarm |
|---|---|---|
| 60 s frames, all present | 4020, 5040, 6060, 7080 and 7920 s, never more than 4 in any hour | None |
| The same, frames from 6360 to 6840 s dropped | Same | False alarm from 7920 to 8100 s |
| 300 s frames | 5 starts 1500 s apart, never more than 3 in any hour | False alarm from 7500 s to the end of the run |

Every probe reported zero diagnostics, and every receipt zero warnings.

**The guard.** One guard per rule, built on the smallest Ts in the rule:

```
CivilTime / Constant(Ts) → AddParameter(0.5) → Round(n = 0)        (= floor(t/Ts) + 1)
  → Sampler(Ts) − UnitDelay(Ts) → LessThreshold(1.5) → TrueDelay(W)          = no skip
Constant(true) → TrueDelay(W, delayOnInit = true) → And(no skip)            = yWindowValid
```

- **What it measures.** The difference is the number of sample instants
  since the previous sample.
  - Under CDL every instant is evaluated, so the difference is always 1 and
    the guard never fires.
  - In the Engine the difference is 2 or more exactly when a frame interval
    held several instants. That covers:
    - dropped frames;
    - a slow host;
    - a state snapshot restored after a gap;
    - after slice 14, a re-anchored gap.
- **What it does.**
  - No skip gates each lane before its persistence, so a merged window
    cannot raise an alarm.
  - `yWindowValid` is false in these cases, and false means NO_EVAL:
    - for W after a start at t = 0;
    - for up to W + 2·Ts after a start or a restart without a snapshot at
      any other time, because the guard's own `UnitDelay` starts at 0;
    - for W + Ts after a skip.
  - FCU-0001's existing `yWindowFull` takes this meaning.
  - Each card gains the precondition and maps a false `yWindowValid` to
    NO_EVAL.
- **What it costs.**
  - 13 blocks per rule, or 11 for FCU-0001, which already has the
    full-window timer.
  - One `And` per lane.
  - One output on 10 rules.
  - Adding the guard changes no committed scenario (measured).

**Probes.** The guard was probed on PMP-0004 (Ts = 60 s) and AHU-0004
(Ts = 300 s) with the prebuilt `oce`:

| Probe | No skip | `yWindowValid` | `yFault` |
|---|---|---|---|
| 60 s frames, no starts | Always true | True from 3600 s | Clear |
| 300 s frames against Ts = 60 s, with the starts above | True at frame 0 only | Never true | Clear: the false alarm is suppressed |
| Frames 6360 to 6840 s dropped, with the starts above | False from 6900 to 10500 s | True to 6300 s and from 10560 s | Clear: the false alarm is suppressed |
| Restart without a snapshot at 50000 s, 60 s frames | True from 53720 s | True from 53720 s | Clear |
| 45 s frames against Ts = 60 s | Always true | True from 3600 s | Clear |
| AHU-0004, 180 s frames against Ts = 300 s | Always true | True from 3600 s | Clear |
| AHU-0004, 420 s frames against Ts = 300 s | False from 1260 s | Never true | Clear |

OpenModelica ran the same guard on a 60 s grid with W = 3600 s.
- From a start at t = 0, the difference is 1 in every output row, and
  `yWindowValid` holds from 3600 s.
- From a start at 50000 s, the difference is 834 and 835 at the first two
  samples, then 1. `yWindowValid` holds from 53700 s.
- The Engine's 53720 s is its first frame at or after 53700 s.

**After slice 14,** a frame that spans several instants evaluates each one,
up to the event budget, beyond which the Engine refuses with a typed error.
A re-anchored gap does not shift the register, and the guard reads it as a
skip.

**An Engine diagnostic** for merged instants would complement the guard, not
replace it.
- It would cover every sampled block in any sequence, at no block cost.
- It is not CDL, so it says nothing to OpenModelica or another CDL tool.
- It reaches only a host that reads diagnostics, while the guard reaches the
  verdict.

## Hunting rules

**Comparator sampling.** Both comparator inputs are sampled every Ts_c before
the `Greater`. A crossing then happens on a sample instant, never between
frames.

The cost is bandwidth: an oscillation whose period is 2·Ts_c or shorter
aliases. VFD-0004's card allows ticks from 14.3 s, and VAV-0005's any tick
under 180 s.

VFD-0004 was measured at 15 s frames, with a square wave from 1200 s:

| Oscillation period | Ts_c = 60 s | Ts_c = 15 s | Today, k = 60 for 15 s |
|---|---|---|---|
| 30 s and 60 s | Never flagged | Flagged | Flagged |
| 90, 120 and 240 s | Flagged | Flagged | Flagged |

Today's counter sees crossings only at frames, so its bandwidth is already
2·f. Sampling at the commissioned tick keeps that bandwidth (question 3).

**Frame independence.** On a 4 min square wave, a sampled 15 × 60 s counter
gives identical counts at 20, 30 and 60 s frames while the signal swings.

**Moving averages.** The mean and amplitude lanes stay `MovingAverage`.
- Today that block applies a frame's input over the interval before the
  frame, so it depends on the frame period.
- Replayed at 30 s instead of 60 s, three boundary scenarios change:
  - HW-0011 `firing_mad_just_below_threshold`;
  - VAV-0005 `amplitude_just_over_threshold`;
  - VAV-0005 `count_just_over_threshold`.
- Slice 12 replaces that behaviour, and with it these rules' values.

**Ties.** A signal that settles on its own mean still chatters around it
(question 5).

## Migration

All 11 graphs were rewritten in scratch on the recommended design and
replayed against their committed vectors at the committed clocks, with
mutants removed. The design was (iii) at each card's tick, with the status
fed in directly, the comparators sampled at 60 s and the guard.

12 of 148 scenarios change:
- **10 first-window artefacts.** In each, the shipped counter extrapolates a
  raw alarm in the first window, which the cards already put under NO_EVAL.
  The sampled count stays a lower bound and does not raise it.
- **2 alarms reported later.** In both, the persistence timer no longer
  starts on an extrapolated first-window count.
  - AHU-0004 `sustained_thrash` alarms at 6000 s instead of 3900 s, 35 min
    later.
  - VAV-0005 `severe_hunting` first alarms at 2220 s instead of 1800 s,
    7 min later.

At a second, faster clock (60 s for the 300 s and 180 s rules, 30 s for the
60 s rules), the 8 rules without a continuous class change in the same
scenarios. The 3 hunting rules add the 3 `MovingAverage` scenarios above:
15 in all.

| Rule | Counter | Scenarios that change | Existing mutants and their new form | Register mutants that today's vectors kill (n − 1, n + 1, bypass) |
|---|---|---|---|---|
| AHU-0004 | 300 s × 12, > 7 | 1/10, a later alarm | 2: limit → 6; persistence unchanged | yes, yes, no |
| CHW-0009 | 60 s × 60, > 3 | 1/12 | 3: count stops, limit − 1, fewer stages | yes, yes, no |
| FCU-0001 | 180 s × 20, > 7 | 0/9, and 0/9 at 60 s | 5: `oldest_interval_omitted` → 19 stages; window-gate pair kept; limit − 1; delay unchanged | yes, no, no |
| HP-0002 | 300 s × 12, > 4 | 0/14 | 4: count completions, limit − 1; two delays unchanged | yes, no, no |
| HW-0001 | 300 s × 12, > 4 | 1/11 | 4: count stops, limit − 1, fewer stages; delay unchanged | yes, yes, no |
| HW-0011 | 2 × (60 s × 30, > 6) | 3/25 | 12: undercount → n − 1; short crossing window → fewer stages; the rest unchanged | yes, yes, no |
| PMP-0004 | 60 s × 60, > 4 | 1/13 | 3: `count_running_samples` → `And(status, SampleTrigger(Ts))`; limit − 1; fewer stages | yes, yes, no |
| RTU-0001 | 60 s × 60, > 6 | 1/10 | 4: count stops, limit − 1, fewer stages; delay unchanged | yes, no, no |
| TOWER-0003 | 60 s × 60, > 5 | 1/10 | 3: count stops, limit − 1; delay unchanged | yes, no, no |
| VAV-0005 | 60 s × 30, > 10 | 2/15, one a later alarm | 6: limit − 1, fewer stages; the rest unchanged | yes, no, no |
| VFD-0004 | 2 × (60 s × 15, > 6) | 1/19 | 4: limits − 1; the rest unchanged | yes, yes, no |

**Register mutants.** The migration adds three mutants per lane, 39 in all:
one stage short, one stage extra, and the `Sampler` bypassed.
- Today's vectors kill all 11 one-short mutants and 6 of the 11 one-extra
  mutants.
- They kill none of the bypassed mutants, at the committed clocks or the
  faster ones. A bypass reads the count without the grid and differs only
  for events off the Ts grid.
- Each kind has a scenario that kills it, measured on PMP-0004:
  - one stage short: a burst spanning W − f, on which the recommended
    counter alarms;
  - one stage extra: a burst spanning exactly W, on which the recommended
    counter stays clear;
  - bypass: a burst spanning exactly W with its events 30 s off the 60 s
    grid, at 30 s frames.

**Every rule.**
- **Identities.** All 61 documents change bytes and `verified.content_id`,
  so this is one **Breaking (identity)** fragment with a migration note.
- **Cards.**
  - `count_scale` and the tick bands retire. `sample_period` and `stages`
    replace them.
  - The host constraint and the `yWindowValid` NO_EVAL become preconditions.
  - The warm-up section becomes the lower-bound statement.
  - FCU-0001's deviation, that `OnCounter` forces a tumbling count, becomes
    false.
- **Size.**
  - CXF for the 61 documents grows from 1.33 MB to about 5.9 MB before the
    39 register mutants; (i) would give about 3.0 MB.
  - The Engine's three `AHU-0004` fixtures are replaced from the migrated
    Library, as the audit plans.

## Acceptance evidence for the migration

1. **Re-blessing.** Each rule's vectors are re-blessed at its commissioned
   tick, and every mutant is killed, the 39 register mutants included.
2. **A second frame period.** A witness under `evidence/<rule>/` replays the
   scenarios at a faster frame period that meets the constraint, such as
   60 s for the 300 s and 180 s rules or 30 s for the 60 s rules.
   - The precedent is AHU-0004's `history-30s.json`.
   - For the 8 rules without a continuous class, expectations must agree at
     every shared instant.
   - The hunting rules' witnesses wait for slice 12.
3. **Added scenarios.**
   - changes on consecutive frames;
   - a change on a sample instant;
   - a start in a non-default state, with no count at t = 0;
   - per lane, bursts spanning W − f, W, and W off the grid;
   - a long run;
   - dropped frames, a slow host and a restart, each reading NO_EVAL.
4. **OpenModelica.** The pinned image runs each lane's counter and the guard
   on two scenarios, with the 1 ms-earlier convention.
   - The Integer verdict must be equal at every frame.
   - The pilot and its rows are committed. The run is by hand, not in the
     gate.
5. **Engine slices.**
   - For the 8 rules without a continuous class, no scenario outcome may
     change at slices 12 and 13. Receipt bytes still change, because a
     receipt records the Engine version.
   - HW-0011, VAV-0005 and VFD-0004 keep `MovingAverage`, so slice 12
     re-blesses their evidence. The same holds for AHU-0022 and SYS-0006,
     the other Library rules with a continuous class.

## Engine gap

There is no gap in what the design can express: every block exists and can
be authored. Three limits remain.

- Until slice 14 the Engine merges sample instants without a diagnostic.
  The guard covers it.
- The register is written out longhand until slice 17 adds arrays.
- CDL cannot express a continuous-time sliding event count from elementary
  blocks, because it has no transport delay. A grid-exact count is the most
  it can express. This is an upstream observation, not an Engine defect.

## Not verified

These claims are argued, not measured:

- **Slices 12 to 14.** Behaviour through those slices, including the guard
  across a re-anchored gap and the event budget. The slices do not exist
  yet; the claims follow the audit and the execution profile.
- **Candidates (a) and (b).** The OpenModelica-versus-Engine cells.
- **Bands and exactness.** The missed and false bands for lanes other than
  PMP-0004 and RTU-0001, and (iii)'s exactness at the tick for those lanes.
  They follow from the arithmetic that the two sweeps confirmed.
- **The hunting rules in OpenModelica.** They ran only in the Engine.
  OpenModelica covered AHU-0004's lane, the review's PMP-0004 case under the
  three registers, and the guard.
- **The mutant mapping.** The existing mutants' new forms were not run.
- **Register mutants per lane.** The register mutants of the two-lane rules
  were run with both lanes mutated together.
- **Question 2's gated and reset counters.** Argued from the CDL sources.
- **The G36 attributions.** AHU-0004's clause, and the statement that
  Addendum u to G36-2018 and Addendum p to G36-2021 keep the sliding hour,
  were read from licensed text that this repository cannot hold.
- **The binary.** Every Engine run used a prebuilt `oce` 0.12.0 at
  `7be709bc`, not one built at `ENGINE_PIN`. It reproduces all 11 committed
  receipts byte for byte.

## Questions for the owner

1. **Which way may the window err?**

   | | Missed alarms | False alarms | Register (11 graphs) | Scenarios that change |
   |---|---|---|---|---|
   | (i) n·Ts = W | Within Ts − f at some phases, up to 240 s on the 60 s start counters; silent | None | 171 stages | 18 (19 with FCU-0001 at 60 s) |
   | (ii) n·Ts = W + Ts | None | Within Ts at some phases | 184 stages | 36 |
   | (iii) Ts = the commissioned tick | None at that tick | None at that tick | 416 stages; a regenerated graph per tick until slice 17 | 12 |

   **Recommendation: (iii)**, at every card's tick: FCU-0001 at 180 s × 20,
   and AHU-0004, HP-0002 and HW-0001 at 300 s × 12, with the guard.
   - It is the only option that keeps today's frame exactness.
   - (i) fails silently.
   - The cost is register length and document size, not correctness.

2. **First window and re-entry.** The first-window NO_EVAL stays: a clear
   verdict from a lower bound is not evidence. Three ways to handle re-entry
   after an excluded period:
   - **(a) Keep the host's NO_EVAL** for a window after each valid-state
     entry, as HW-0011's and VFD-0004's cards already require.
     `yWindowValid` covers start, restart and skips in the graph. No block
     cost.
   - **(b) An enable input.** A bound Boolean replaces the full-window
     timer's `Constant(true)`, so `yWindowValid` is false for W after every
     entry.
     - Events from the excluded period leave the window within that W, so
       the counter needs no gate.
     - Cost: one input on each of the two rules, and no blocks.
     - The input is a host-computed validity flag, which the Library's point
       binding does not model today.
   - **(c) Reset the counter on entry.** Not viable. The register still
     holds pre-reset counts, so the window count is negative for W, and
     CDL's `UnitDelay` has no reset.

   **Recommendation: (a) now**, with `yWindowValid` on every rule. File (b)
   as a follow-up if re-entry should move into the graph.
3. **Hunting comparator period.** Sample the comparators at the same
   `sample_period` as the register: the commissioned tick, 60 s by default.
   - Bandwidth stays at today's 2·tick, stated on the card.
   - A 15 s commissioning of VFD-0004 then means 60 stages per lane.
   - The alternative is a fixed 60 s, which is blind to 30 s and 60 s
     periods at a 15 s tick.

   **Recommendation:** the commissioned tick.
4. **Second-period evidence.** **Recommendation:** `evidence/<rule>/`
   witnesses rather than a SCHEMA change for a second clock.
5. **Hunting deadband.** Sampling makes crossings frame-independent, but a
   signal resting on its mean still chatters. **Recommendation:** a separate
   issue to use `Reals.Greater`'s own hysteresis `h`, which changes the
   rules' meaning.
6. **Upstream.** **Recommendation:** do not ask OBC for a windowed-count
   block now. Revisit G-12 for `UnitDelay del[n]` when slice 17 lands.

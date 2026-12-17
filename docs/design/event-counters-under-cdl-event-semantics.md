# Event counters under CDL event semantics

[Issue #260](https://github.com/jscott3201/open-control-library/issues/260).
The Engine's [CDL semantics audit](https://github.com/jscott3201/open-control-engine/blob/development/docs/design/cdl-semantics-audit.md)
ruled that this redesign lands before Engine slice 13, event iteration. Its
order A puts slice 12, block-wise hold, first. This note proposes; it changes
no bundle, card, vector or tool. Every decision that belongs to the owner is a
numbered [question](#questions-for-the-owner) with the costs of each option.

## Decision in brief

- **The counter.**
  - A free-running `Integers.OnCounter` counts the events.
  - The window count is the count at the latest sample instant minus the
    count n instants earlier.
  - A `Discrete.Sampler` and n chained `Discrete.UnitDelay` blocks read the
    count on one sample period Ts, with n·Ts = W, and the comparison is
    made as an Integer.
- **The sample period** is the tick the card is commissioned at (question 1).
- **The host clock.** The card requires that each frame falls in the grid
  cell after its own sample instant (question 2).
  - A host meets it by supplying the nominal instants `t0 + k·period`, the
    form the Engine's host contract already names.
  - A host may instead supply real instants scheduled half a tick off the
    grid.
- **The guard.** A guard built from CDL blocks detects a frame interval that
  held more than one sample instant (question 3).
  - It reports NO_EVAL for the first window.
  - It keeps an alarm raised before the skip, and reports NO_EVAL in place of
    any alarm that a stretched window could have invented.
- **Blocks.** Every block is an existing CDL elementary block.
- **Measured.**
  - In the Engine, on PMP-0004, the counter is exact to the frame whenever
    the guard reports the window valid, on each of 24 host clocks.
  - On those clocks today's counter invents up to 12 alarm episodes, and
    never reports NO_EVAL.
  - OpenModelica agrees on what it was run on: AHU-0004's lane, the review's
    PMP-0004 case under three registers, and the guard from three start
    times.
  - 12 of the 148 committed scenarios change: 10 first-window artefacts and
    2 alarms reported later.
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

**Tick bands.** Today a host retunes `count_scale` within each card's tick
band. Some examples:
- HW-0001: any tick under 360 s;
- RTU-0001: under 300 s;
- VAV-0005: under 180 s;
- VFD-0004: 14.3 s to 150 s;
- FCU-0001 and HW-0011: fixed at their one tick already.

**Other tick-coupled idioms.** These are coupled to a sample period, not to a
pulse:

- `UnitDelay` and `Sampler` appear in AHU-0023 and AHU-0024, SYS-0009,
  SYS-0010, VAV-0007 to VAV-0009, HW-0006, HW-0008, CHW-0002 and CHW-0003.
  - The SYS-0010 and VAV cards require the sample period to equal the host
    tick.
  - All of them share the host clock described below.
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
- On a host clock that is not exactly the tick, its scaled average also
  misses the integer threshold (see [the host clock](#the-host-clock)).

## Candidates

| | (a) Count − delayed copy | (b) Tumbling window | (c) Sampled sliding count | (d) Duration |
|---|---|---|---|---|
| Blocks | `OnCounter`, `UnitDelay(W)`, `Subtract`. CDL has no continuous delay. | `Sampler(W)` − `UnitDelay(W)` on the counter, or `OnCounter` reset by `SampleTrigger` and read through `Pre` | `OnCounter`, `Sampler(Ts)`, n × `UnitDelay(Ts)`, `Subtract`, `RealToInteger`, `Integers.GreaterThreshold` | `TimerAccumulating` reset per window |
| Window | W to 2W, depending on phase | Fixed blocks of W; a burst across a boundary is split | W, ending at the latest sample instant | Time, not events |
| Start-up | A lower bound | A partial first block | A lower bound | Partial |
| Engine state | 2 blocks | 2 blocks | n `UnitDelay` of 5 words, a `Sampler` of 4 | 1 block |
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

  → Integers.GreaterThreshold(t = limit) → guard (below) → persistence, as today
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
- **Fixed in the graph.** `Ts` and n are literals in the graph, not card
  parameters. A card parameter for the sample period alone would silently
  give a window of n·Ts′.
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
- **State per lane.**
  - In the Engine: n `UnitDelay` blocks of 5 state words each, one `Sampler`
    of 4, and the `OnCounter` count as an `i64`. The Real difference stays
    exact to 2^53 events.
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

**Today's counter.** At frame period f, with k matched to f and an exact
clock, today's counter alarms exactly when a count at frame resolution over
(t − W, t] does. This was measured on PMP-0004 and RTU-0001 at 60 s frames,
with no missed and no false alarm.

A burst stays wholly inside the window for E = W − span. With persistence P,
it alarms when E − P is at least one frame.

**A sampled count.** When Ts is longer than f, the count is exact at each
sample instant and held between instants. Onsets and clears are therefore up
to Ts − f late. The options:

- **(i) n·Ts = W, with Ts of 300, 120 and 60 s.**
  - Never alarms on a burst that no W window holds.
  - It misses, at some phases, a burst whose E exceeds P by Ts − f or less.
  - A real alarm can clear up to Ts − f late.
- **(ii) n·Ts = W + Ts.** Never misses a burst that some W window holds. It
  alarms, at some phases, on a burst up to Ts wider than that.
- **(iii) Ts = f, the commissioned tick.**
  - Exact to the frame at that tick, under the host clock of question 2.
  - A faster host keeps the tick's resolution: onsets and clears up to
    Ts − f′ late.
  - A slower host fails the clock condition and reads NO_EVAL.
- **(iv) Ts = 2f, n·Ts = W.** This is (i) with a band of one frame. It
  tolerates any clock phase (question 2).

| Rule (lanes) | W | P | Tick f | (i) register; missed band | (ii) register; false band | (iii) register | (iv) register |
|---|---|---|---|---|---|---|---|
| AHU-0004 | 3600 | 3600 | 300 | 300 s × 12; none | 300 s × 13; 300 s | 300 s × 12 | 600 s × 6 |
| CHW-0009 | 3600 | 0 | 60 | 300 s × 12; 240 s | 300 s × 13; 300 s | 60 s × 60 | 120 s × 30 |
| FCU-0001 | 3600 | 3600 | 180 | 300 s × 12; 120 s | 300 s × 13; 300 s | 180 s × 20 | 360 s × 10 |
| HP-0002 | 3600 | 1800 | 300 | 300 s × 12; none | 300 s × 13; 300 s | 300 s × 12 | 600 s × 6 |
| HW-0001 | 3600 | 900 | 300 | 300 s × 12; none | 300 s × 13; 300 s | 300 s × 12 | 600 s × 6 |
| HW-0011 (2) | 1800 | 300 | 60 | 120 s × 15; 60 s | 120 s × 16; 120 s | 60 s × 30 | 120 s × 15 |
| PMP-0004 | 3600 | 0 | 60 | 300 s × 12; 240 s | 300 s × 13; 300 s | 60 s × 60 | 120 s × 30 |
| RTU-0001 | 3600 | 900 | 60 | 300 s × 12; 240 s | 300 s × 13; 300 s | 60 s × 60 | 120 s × 30 |
| TOWER-0003 | 3600 | 900 | 60 | 300 s × 12; 240 s | 300 s × 13; 300 s | 60 s × 60 | 120 s × 30 |
| VAV-0005 | 1800 | 900 | 60 | 120 s × 15; 60 s | 120 s × 16; 120 s | 60 s × 30 | 120 s × 15 |
| VFD-0004 (2) | 900 | 300 | 60 | 60 s × 15; none | 60 s × 16; 60 s | 60 s × 15 | 180 s × 5 |

A band is the range of burst spans next to the alarm boundary, E = P, in
which some phases of the grid give the wrong verdict. Today's counter and
(iii) have no such band at the commissioned tick on an exact clock. In (iv)
the missed band is f wide, and 2f for VFD-0004.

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

**A random run.** PMP-0004 ran 26 hours of random 2 min starts, at about 5
an hour, on an exact 60 s clock. The reference was a count of the rises in
the last 60 frames. Over the 25 hours after the first window:

| Counter | Frames wrong | Longest wrong run | Alarm episodes |
|---|---|---|---|
| (iii) 60 s × 60 | 0 | 0 | 22 of 22 |
| (iv) 120 s × 30 | 20 | 1 frame | 2 of 22 missed whole, none invented |
| (i) 300 s × 12 | 82 | 4 frames | 2 of 21 missed whole, none invented |

The committed vectors, at the committed clocks (148 scenarios):

| Design | Scenarios that change |
|---|---|
| (i) | 18. With FCU-0001 replayed at 60 s, 19: its `burst_ages_out_of_window` alarms at 8700 s, after the window that starts at 8640 s. |
| (ii) | 36. Its boundary scenarios flip to alarms, among them `half_open_window_boundary_clear` and `count_exactly_allowed`. |
| (iii) as the review states it: Ts = 60 s for the 60 s rules, FCU-0001 at 300 s × 12 | 12 |
| (iii) at every card's tick, FCU-0001 at 180 s × 20 | 12; FCU-0001 0/9 at 180 s and at 60 s |

**Cost of (iii).**
- **Register length.** The register's length follows the tick: the 60 s
  start counters carry 60 stages each, and the 11 graphs hold 416 stages
  against 171 under (i).
- **Tick retune.** The tick retune is lost.
  - Today a host anywhere in a card's tick band retunes `count_scale`.
  - Under (iii) a host faster than the tick still evaluates, at the tick's
    resolution.
  - A host slower than the tick reads NO_EVAL for good. It needs a graph
    built at its own tick, which is a new document with a new content id.
  - Until slice 17 lets n follow a parameter in `UnitDelay del[n]`, that
    graph is either shipped by the Library (one bundle per supported tick)
    or regenerated by the site, which leaves the Library's verification
    behind.
  - Under (i) one graph serves every host from Ts down. Under (iv), every
    host up to 2f.

## The host clock

**What the Engine does.**
- The four sampled `Discrete` classes number their instants from the start
  time rounded down to a multiple of Ts, to six decimals.
- A frame within `min(1e-9 + 4·ulp/Ts, 1/4)` cells before an instant counts
  as on it. At Ts = 60 s that is 6e-8 s plus four units in the last place of
  the time, about 1e-6 s at UNIX-epoch seconds.
- A frame interval that holds several instants fires once, and the register
  then shifts once for all of them. The source for all three points is the
  execution profile and the Engine's periodic-sample-index design note.
- **The span warning.** The execution profile's sentence on a span warning
  sits in the passage on all five periodic classes. In the source only
  `SampleTrigger` emits it, once per instance. `Sampler` and `UnitDelay` emit
  nothing.

**What the Engine asks of a host.** The host contract leaves cadence to the
host.
- It asks for each frame's instant to within a unit in the last place,
  either the nearest binary64 to the real instant or `t0 + k·period`.
- It warns that a clock built by adding the period drifts.

So both a host that stamps real, jittered instants and one that stamps
nominal instants meet the Engine's contract. A count on a grid of Ts needs
more than that.

**The condition (iii) needs.** At the commissioned tick, no frame interval
may hold two sample instants. In practice frame k must fall in the grid cell
that starts at instant k.

PMP-0004 at 60 s ticks, 26 hours, random starts at about 5 an hour; the share
of frames that the guard reports valid, from W + 2·Ts after the first frame:

| Host clock | (iii) 60 s × 60 | (iv) 120 s × 30 | (i) 300 s × 12 |
|---|---|---|---|
| Nominal `t0 + k·60`, on the grid, at t = 0 or at UNIX epoch seconds | 100% | 100% | 100% |
| Nominal, half a tick off the grid | 100% | 100% | 100% |
| Real instants, ±1 ms to ±29 s around the grid | 0% | 99.9 to 100% | 99.9 to 100% |
| Real instants, ±1 ms to ±29 s around the half-tick | 99.9 to 100% | 99.9 to 100% | 99.9 to 100% |
| Real instants, 0 to 59 s after the grid, never before | 100% | 99.9 to 100% | 99.9 to 100% |
| Period 59.94 s (0.1% fast) | 100% | 100% | 100% |
| Period 60.06 s (0.1% slow) | 95.9% | 100% | 100% |
| Period 60.6 s (1% slow) | 39% | 100% | 100% |
| Float noise of ±1e-8 s around the grid | 100% (0% without the guard's tolerance) | 100% | 100% |

No run of (iv) or (i) flagged a skip in that range; their 99.9% rows lose a
frame or two at its start.

Verdicts on the 24 clocks, against the count of the last 60 frames, in the
frames the guard reported valid:

| Counter | Frames wrong in about 1500 | Longest wrong run | Alarm episodes missed whole | Episodes with no reference alarm |
|---|---|---|---|---|
| (iii) 60 s × 60 | 0 on every clock | 0 | 0 | 0 |
| (iv) 120 s × 30 | 18 to 27 | 1 to 3 frames | 0 to 3 of 21 or 22 | 1, on 2 clocks (±29 s at the grid; ±1 s at epoch seconds) |
| (iv) lengthened, 120 s × 31 | 57 to 72, mostly extra alarm frames | not measured | not measured | not measured |
| (i) 300 s × 12 | 59 to 88 | 4 or 5 frames | 2 to 4 of 21 | 0 |
| Today, k = 60, exact clocks | 0 | 0 | 0 | 0 |
| Today, k = 60, the other 19 clocks | 22 to 302 | up to 31 frames | 0 to 2 of 22 | up to 12, on 18 of the 19 clocks |

- Against a count by time over (t − W, t], a jittered clock moves a start
  that lies W ± jitter back to either side of the boundary. This cost (iii)
  7 to 22 frames in 1500, and no whole episode. The two (iv) episodes above
  are probably the same ambiguity; that was not checked.

Jitter each design tolerates, in the supplied instants:

| Design and host practice | Tolerated |
|---|---|
| (iii), nominal instants | None beyond the Engine's lattice tolerance. Real polling jitter never reaches the Engine. |
| (iii), real instants scheduled half a tick off the grid | Less than ±Ts/2, measured to ±29 s at 60 s. The cadence must not drift: 0.1% slow reads NO_EVAL 4% of the time. |
| (iii), real instants never before the grid | 0 to Ts late, measured to 59 s at 60 s. |
| (iv) | Less than ±f/2 at any phase (argued), measured to ±29 s, with any cadence up to 2f. |
| (i) | Less than ±(Ts − f)/2 at any phase, ±120 s at 60 s ticks (argued), measured to ±29 s. |

**Today's counter on the same clocks.** Its count is a scaled average, so on
any clock that is not exactly the tick a count equal to the limit reads a
hair above or below it, and the verdict flips.
- The table above has the numbers: up to 12 alarm episodes that the
  reference never had, and wrong runs of up to 31 frames.
- It does this at its commissioned 60 s tick with k matched: ±1 ms of jitter
  gave 8 such episodes, and ±1e-8 s of float noise gave 4.
- The two period rows are also off its tuning, since k stayed 60.
- It never reports NO_EVAL for any of this.

The review's view that today's counter only degrades to a small bias is right
about the count and wrong about the verdict.

## Skips and the guard

**A skip.** A frame interval that holds more than one sample instant shifts
the register once for all of them. The causes include:
- a dropped frame;
- a slow host;
- a snapshot restored after a gap;
- after slice 14, a re-anchored gap.

The oldest copy is then older than W until the gap leaves the register, up to
W later. The window over-counts, so a clear verdict stays trustworthy and an
alarm does not.

**Measured on PMP-0004 with no guard:**

| Host | Starts | Alarm |
|---|---|---|
| 60 s frames, all present | 4020, 5040, 6060, 7080 and 7920 s, never more than 4 in any hour | None |
| The same, frames from 6360 to 6840 s dropped | Same | False alarm from 7920 to 8100 s |
| 300 s frames | 5 starts 1500 s apart, never more than 3 in any hour | False alarm from 7500 s to the end of the run |

Every probe reported zero diagnostics, and every receipt zero warnings.

**Detecting a skip,** one detector per rule, on the smallest Ts in the rule:

```
CivilTime / Constant(Ts) → AddParameter(p = K + 0.5 + δ) → Round(n = 0)     (= floor(t/Ts + δ) + 1 + K)
  → Sampler(Ts) − UnitDelay(Ts, y_start = K) → LessThreshold(1.5) → TrueDelay(W)     = no skip
Constant(true) → TrueDelay(W, delayOnInit = true)                                   = window full
```

- **The difference.** It is the number of sample instants since the
  previous sample.
  - Under CDL it is 1 from the first sample of a start at t = 0. From a start
    at any other time it is 1 after at most the first two samples.
  - In the Engine it is 2 or more exactly when a frame interval held several
    instants.
- **K = 10^6** keeps the `Round` on its positive branch down to t = −10^6·Ts.
  With p = 0.5, a run that starts below zero flagged a false skip at t = 0.
- **δ = 10^-6 cells** puts the guard's index ahead of the Engine's lattice
  tolerance. Without it, ±1e-8 s of float noise around the grid read NO_EVAL
  at every frame.
- **Between the two tolerances.** A frame that lands between the Engine's
  tolerance and δ before an instant puts the guard one instant ahead. At
  Ts = 60 s that band is about 60 µs wide.
  - The guard then flags the interval that ends on that frame, one frame
    early, and reads the next interval one instant short.
  - On one probe, no skip read false over the same span as for a plain drop,
    to 9660 s: frame 6000 s dropped, and the next frame supplied 30 µs early.
  - In general this is argued, not measured.
  - Nominal instants and the half-tick practice never land in the band.
- **Cost.** 13 blocks per rule.

**What the guard does with a skip.** Three designs (question 3):

- **Strict.**
  - Each lane's high is gated by no skip before its persistence.
  - `yWindowValid` is the window-full timer AND no skip.
  - The whole rule reads NO_EVAL for W + Ts after a skip. 1 block per lane.
- **Hold.**
  - A high that was already true while the window was whole stays,
    latched, until the high falls (`Latch(u = And(high, no skip),
    clr = Not(high))`).
  - A high that rises during a stretch is held back, and `yWindowValid`
    goes false only while one is held back.
  - Clear verdicts stay valid. 6 blocks per lane and 1 or 2 per rule.
- **None.** Wrong verdicts, mostly false alarms, for up to W after a skip,
  silent.

**Measured: one dropped frame, per rule,** in the scenario with each rule's
longest alarm, at the committed clock. "Not reported" counts alarm frames
that the host would show as clear or NO_EVAL.

| Rule | Bound, W + Ts + P | Strict: not reported, mid-alarm | Hold: not reported, mid-alarm | A new high during the stretch, strict and hold | Clear late, hold and none |
|---|---|---|---|---|---|
| AHU-0004 | 7500 s | 5700 s, to the end of the run | 0 | none in the scenario | 0 |
| CHW-0009 | 3660 s | 1860 s, to the alarm's end | 0 | 2460 s, NO_EVAL | 60 s |
| FCU-0001 | 7380 s | 7380 s | 0 | none in the scenario | 0 |
| HP-0002 | 5700 s | 3900 s: NO_EVAL hides the defrost-duration branch, which the skip does not touch | 0 | none in the scenario | 0 |
| HW-0001 | 4800 s | 4800 s | 0 | 2400 s, 1800 s of it NO_EVAL | 0 |
| HW-0011 | 2160 s | 2160 s | 0 | none in the scenario | 0 |
| PMP-0004 | 3660 s | 1740 s, to the alarm's end | 0 | 2220 s, NO_EVAL | 60 s |
| RTU-0001 | 4560 s | 4560 s | 0 | 1860 s, NO_EVAL | 0 |
| TOWER-0003 | 4560 s | 4560 s | 0 | 1980 s, NO_EVAL | 0 |
| VAV-0005 | 2760 s | 2760 s | 0 | none in the scenario | 0 |
| VFD-0004 | 1260 s | 1260 s | 0 | none in the scenario | 0 |

Notes on the table:
- In AHU-0004 and HW-0001 every frame of the alarm changes the input, so
  the dropped frame also loses an event. That cost HW-0001 600 s with no
  guard at all.
- Hold and no guard clear 60 s late in CHW-0009 and PMP-0004. These are the
  two rules with no persistence, and the only two whose alarm ends within W
  of the drop; the other alarms run to the end of the scenario. The late
  clear is the stretched window's own over-count.
- HP-0002's start-up NO_EVAL is left out of its row.
- A drop near the end of the alarm: strict hid 120 to 600 s, to the end of
  the alarm or of the run; hold hid nothing.
- Adding either guard changes no committed scenario.
- Neither guard can recover an event inside a dropped frame.

**Other guard probes,** strict, with p = 0.5 (before K and δ), on PMP-0004
(Ts = 60 s) and AHU-0004 (Ts = 300 s):

| Probe | No skip | `yWindowValid` | `yFault` |
|---|---|---|---|
| 60 s frames, no starts | Always true | True from 3600 s | Clear |
| 300 s frames against Ts = 60 s, starts 1500 s apart | True at frame 0 only | Never true | Clear: the false alarm is suppressed |
| Frames 6360 to 6840 s dropped | False from 6900 to 10500 s | True to 6300 s and from 10560 s | Clear: the false alarm is suppressed |
| Restart without a snapshot at 50000 s | True from 53720 s | True from 53720 s | Clear |
| 45 s frames against Ts = 60 s; AHU-0004 at 180 s against 300 s | Always true | True from 3600 s | Clear |
| AHU-0004, 420 s frames against Ts = 300 s | False from 1260 s | Never true | Clear |

**OpenModelica** ran the guard on a 60 s grid with W = 3600 s, with
p = 0.5 and again with K and δ:
- From t = 0 the difference is 1 in every output row, and the window is
  valid from 3600 s.
- From 50000 s it is 834 and 835 at the first two samples, then 1, and the
  window is valid from 53700 s. The Engine's 53720 s is its first frame at or
  after that instant.
- From −7200 s, with K, it is −119 at the first sample, then 1.

**NO_EVAL at start-up** therefore lasts:
- W after a start at t = 0;
- up to W + 2·Ts after a start or a restart without a snapshot at any other
  time.

Like today's card preconditions, it applies to the whole rule. That hides
HP-0002's defrost-duration alarm from 2700 to 3600 s in its committed
scenario.

**After slice 14,** a frame that spans several instants evaluates each one,
up to the event budget, beyond which the Engine refuses with a typed error.
A re-anchored gap does not shift the register, and the guard reads it as a
skip.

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
2·f. Sampling at the commissioned tick keeps that bandwidth (question 5).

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
(question 9).

## Migration

All 11 graphs were rewritten in scratch on the recommended design and
replayed against their committed vectors at the committed clocks, with
mutants removed. The design: (iii) at each card's tick, the status fed in
directly, the comparators sampled at 60 s, and the guard, strict or hold.

12 of 148 scenarios change, the same 12 with either guard or none:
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
  mutants. The two-lane rules were run with both lanes mutated together.
- They kill none of the bypassed mutants, at the committed clocks or at the
  faster ones.
  - At a clock equal to Ts every frame is a sample instant, so the `Sampler`
    passes the count through unchanged and its bypass is an equivalent
    mutant.
  - It differs only when events fall off the Ts grid, which needs a faster
    clock than the bundle's one clock.
- Each kind has a scenario that kills it, measured on PMP-0004:
  - one stage short: a burst spanning W − f, on which the recommended
    counter alarms;
  - one stage extra: a burst spanning exactly W, on which it stays clear;
  - bypass: a burst spanning exactly W with its events 30 s off the 60 s
    grid, at 30 s frames.

**Every rule.**
- **Identities.** All 61 documents change bytes and `verified.content_id`
  (question 8).
- **Cards.**
  - `count_scale` and the tick bands retire (question 7).
  - The host clock condition and the `yWindowValid` NO_EVAL become
    preconditions.
  - The warm-up section becomes the lower-bound statement.
  - FCU-0001's deviation, that `OnCounter` forces a tumbling count, becomes
    false.
- **Size.** CXF bytes for the 61 documents, the guard included. 23 of the 50
  mutants could not be rewritten mechanically and are counted at their
  graph's size.

  | Design | All 61 documents | Largest document |
  |---|---|---|
  | Shipped | 1.33 MB | |
  | (i) | 4.02 MB | 111 kB |
  | (ii) | 4.13 MB | 114 kB |
  | (iii), the review's form | 5.79 MB | 154 kB |
  | (iii) at each tick, strict guard | 5.86 MB | 154 kB |
  | (iii) at each tick, hold guard | 6.38 MB | 168 kB |
  | (iv) | 4.18 MB | 111 kB |

  - The 39 register mutants add about 3.7 MB under (iii).
  - No document comes near an Engine load limit. The limits are 8 MiB of
    CXF, 65,536 `@graph` nodes, 65,536 JSON values and 2^22 state words.
  - The largest document, HW-0011 with the hold guard, has 168 kB and 485
    `@graph` nodes.
  - The longest registers, 60 stages in a graph, hold 300 state words.
- **The Engine's fixtures.** The Engine's three `AHU-0004` fixtures are
  replaced from the migrated Library, as the audit plans.

## Acceptance evidence for the migration

1. **Re-blessing.** Each rule's vectors are re-blessed at its commissioned
   tick. Every mutant is killed by the vectors or, for the bypass mutants, by
   the carrier question 6 chooses.
2. **A second frame period.** A faster clock that meets the host condition,
   such as 60 s for the 300 s and 180 s rules or 30 s for the 60 s rules.
   - Its scenarios include events off the Ts grid.
   - For the 8 rules without a continuous class, expectations must agree at
     every shared instant.
   - The hunting rules wait for slice 12.
3. **Added scenarios.** Per lane:
   - changes on consecutive frames;
   - a change on a sample instant;
   - a start in a non-default state, with no count at t = 0;
   - bursts spanning W − f, W, and W off the grid;
   - a long run.
4. **Skips and clocks.** The carrier of question 6 holds:
   - a dropped frame mid-alarm and before an onset;
   - a slow host;
   - a restart at a time other than 0;
   - a jittered clock at the half-tick and around the grid.

   Each states its `yWindowValid` and `yFault` frame by frame.
5. **OpenModelica.** The pinned image runs each lane's counter and the guard
   on two scenarios, with the 1 ms-earlier convention.
   - The Integer verdict must be equal at every frame.
   - The pilot and its rows are committed. The run is by hand, not in the
     gate.
6. **Engine slices.**
   - For the 8 rules without a continuous class, no scenario outcome may
     change at slices 12 and 13. Receipt bytes still change, because a
     receipt records the Engine version.
   - HW-0011, VAV-0005 and VFD-0004 keep `MovingAverage`, so slice 12
     re-blesses their evidence. The same holds for AHU-0022 and SYS-0006,
     the other Library rules with a continuous class.

## Engine gap

There is no gap in what the design can express: every block exists and can
be authored. Four limits remain.

- **Merged instants are silent.** Until slice 14 the Engine merges sample
  instants with no diagnostic from `Sampler` or `UnitDelay`. The guard
  covers it in the verdict.
  - A typed frame diagnostic would complement the guard for hosts that read
    diagnostics. It would cover every sampled block in any sequence, at no
    block cost.
  - It would not be CDL, so it would say nothing to another CDL tool.
- **Grid phase.** The sampled `Discrete` classes have no phase parameter in
  CDL: their first instant is computed from the start time.
  - `SampleTrigger` has a `shift`, but CDL has no triggered unit delay to
    build a register on it.
  - A half-tick offset is therefore the host's to choose: by scheduling its
    frames there, or by mapping model time to wall time with that offset,
    which the host contract leaves to the host.
- **Arrays.** The register is written out longhand until slice 17 adds
  arrays.
- **No sliding count in CDL.** CDL cannot express a continuous-time sliding
  event count from elementary blocks, because it has no transport delay. A
  grid-exact count is the most it can express. This is an upstream
  observation, not an Engine defect.

## Not verified

These claims are argued, not measured:

- **Slices 12 to 14.** Behaviour through those slices: the guard across a
  re-anchored gap, the event budget, and the 8 rules' outcomes. The slices do
  not exist yet; the claims follow the audit and the execution profile.
- **Slice 17.** That arrays will let n follow a parameter, so that one graph
  serves several ticks.
- **Candidates (a) and (b).** The OpenModelica-versus-Engine cells.
- **Bands for the other lanes.** The missed and false bands for lanes other
  than PMP-0004 and RTU-0001, and (iii)'s exactness at the tick for those
  lanes. They follow from the arithmetic that the two sweeps confirmed.
- **Host clocks for the other rules.** The host-clock tables were measured
  on PMP-0004 only. The other rules share the arithmetic.
- **The tolerance formulas.** The jitter limits ±Ts/2, ±f/2 and
  ±(Ts − f)/2 follow from the cell argument. The runs confirmed them to
  ±29 s; nothing nearer the limit was run.
- **The hunting rules in OpenModelica.** They ran only in the Engine.
- **The hold guard in OpenModelica.** It was run only in the Engine. Its
  added blocks are Boolean logic and a `Latch`.
- **The hold guard on jittered clocks.** It was run on the committed vectors
  and the dropped-frame runs, not on the 24 clocks. It differs from strict
  only after a flagged skip.
- **The band between the two tolerances.** That a frame in it never hides a
  skip rests on one probe and the argument above.
- **The stage n − 1 guard** of question 3 was not built.
- **The cause of the two (iv) episodes** with no reference alarm.
- **The mutant mapping.** The existing mutants' new forms were not run.
- **Sizes.** 23 of the 50 mutants' sizes are estimates at their graph's
  size. The register mutants' 3.7 MB is an estimate.
- **The diagnostic.** The proposed Engine diagnostic, and what it would
  give a host.
- **Question 4's gated and reset counters.** Argued from the CDL sources.
- **The G36 attributions.** AHU-0004's clause, and the statement that
  Addendum u to G36-2018 and Addendum p to G36-2021 keep the sliding hour,
  were read from licensed text that this repository cannot hold.
- **The binary.** Every Engine run used a prebuilt `oce` 0.12.0 at
  `7be709bc`, not one built at `ENGINE_PIN`. It reproduces all 11 committed
  receipts byte for byte.

## Questions for the owner

1. **Sample period: which way may the window err?**

   | | Missed alarms | Alarms on bursts no window holds | Clock it tolerates | Retune to another tick | Register, 11 graphs | CXF, 61 documents | Scenarios that change |
   |---|---|---|---|---|---|---|---|
   | (i) n·Ts = W | Silent, within Ts − f: up to 240 s at the 60 s start counters; 2 of 21 episodes in the random run | None; clears up to Ts − f late | ±(Ts − f)/2 at any phase, argued; ±29 s measured | None needed below Ts | 171 stages | 4.02 MB | 18 (19 with FCU-0001 at 60 s) |
   | (ii) n·Ts = W + Ts | None | Within Ts | As (i) | As (i) | 184 stages | 4.13 MB | 36 |
   | (iii) Ts = tick | None at the tick; NO_EVAL when the clock fails question 2 | None at the tick | Question 2: nominal instants at any phase; real instants within ±Ts/2 of the half-tick, or 0 to Ts late; slower hosts NO_EVAL | A new graph per tick until slice 17 | 416 stages | 5.86 MB | 12 |
   | (iv) Ts = 2·tick | Silent, within one tick: 0 to 3 of 22 episodes over 24 clocks, wrong runs up to 3 frames | None on an exact clock; 1 episode on 2 of 24 jittered clocks, against the frame count; clears up to one tick late | ±tick/2 at any phase, ±29 s measured; cadence to 2·tick | A new graph per tick until slice 17 | 203 stages | 4.18 MB | 12, the same 12 as (iii) |

   **Recommendation: (iii).**
   - It is the only option that never misses or invents an alarm at the
     commissioned tick.
   - Its price is register length, document size, a graph per tick, and the
     clock condition of question 2.
   - A clock that would corrupt the window reads NO_EVAL; a faster clock only
     delays a verdict to the next grid instant.
   - Choose (iv) instead if a counter must run on any host clock. Its price
     is silent misses of short episodes, about 1 in 10 in the random run.
   - Today's counter invents alarms on the same clocks and never reports
     NO_EVAL.

2. **What the card requires of the host clock (under (iii)).**
   - **(a) Nominal instants `t0 + k·period` only.**
     - Exact, at any phase, at the grid or epoch seconds (measured).
     - The host maps every poll to its scheduled instant.
     - A host that stamps real instants is out of contract. At the grid it
       reads NO_EVAL.
   - **(b) The cell condition.** Each frame falls in the grid cell after its
     own instant. Three practices meet it:
     - nominal instants;
     - real instants scheduled half a tick off the grid, with jitter below
       ±Ts/2 (100% valid measured at ±29 s);
     - real instants never earlier than the grid and less than a tick late
       (100% valid measured at 0 to 59 s).

     A slow cadence reads NO_EVAL part of the time: 4% at 0.1% slow, 61% at
     1% slow. The guard detects every violation that corrupts the window, so
     the card's condition fails loudly, though the Engine cannot check it.
   - **(c) No requirement.** Rely on the guard. A host stamping real
     instants around the grid reads NO_EVAL at every frame (measured from ±1
     ms to ±29 s).

   **Recommendation: (b).** State nominal instants as the preferred practice,
   since the Engine's host contract already names that form.

3. **Adopt the guard, and in which form?**

   | | Wrong verdicts after a skip | A real alarm already raised | A new alarm during the stretch | Blocks |
   |---|---|---|---|---|
   | None | Silent, mostly false alarms, for up to W | Kept | Raised, possibly false | 0 |
   | Strict | None | NO_EVAL for up to W + Ts + P per dropped frame: 1260 s (VFD-0004) to 7500 s (AHU-0004, 5700 s measured to the end of its run); hides other branches too (HP-0002, 3900 s) | NO_EVAL until W + Ts after the skip | 13 per rule + 1 per lane, 156 in all |
   | Hold | An established alarm can clear up to Ts late per merged instant (60 s measured), as with no guard | Kept | NO_EVAL until the stretch ends, 1860 to 2460 s measured | 13 per rule + 6 per lane + 1 or 2 per rule, 234 in all |

   **Recommendation: hold.** It never hides an alarm that was already raised,
   and it never invents one. Its only silent error is a clear at most one Ts
   late per merged instant, inside the window's own resolution.

   A further form was argued, not built. It would compare the stage n − 1
   copy, which spans exactly W through a single merge, and could also raise
   new alarms during the stretch. It costs 3 more blocks per lane and a
   second detector.

4. **First window and re-entry.** The first-window NO_EVAL stays: a clear
   verdict from a lower bound is not evidence.
   - **(a) Keep the host's NO_EVAL** for a window after each valid-state
     entry, as HW-0011's and VFD-0004's cards already require.
     - No block cost.
     - It rests on a host precondition the Engine cannot check.
   - **(b) An enable input.** A bound Boolean replaces the full-window
     timer's `Constant(true)`, so `yWindowValid` is false for W after every
     entry.
     - Cost: one input on each of the two rules, and no blocks.
     - The input is a host-computed validity flag, which the Library's point
       binding does not model today.
   - **(c) Reset the counter on entry.** Not viable. The register still
     holds pre-reset counts, so the window count is negative for W, and
     CDL's `UnitDelay` has no reset.

   **Recommendation: (a) now**, with `yWindowValid` on every rule. File (b)
   as a follow-up.

5. **Hunting comparator period.**
   - **(a) The commissioned tick.** Bandwidth stays at today's 2·tick, and
     VFD-0004 at 15 s means 60 stages per lane.
   - **(b) A fixed 60 s.** Blind to 30 s and 60 s periods at a 15 s tick,
     with shorter registers.

   **Recommendation: (a).**

6. **What carries the evidence vectors cannot.** One clock per vector set,
   starting at 0, cannot kill a bypassed `Sampler` or express a dropped
   frame, a restart or a jittered clock.
   - **(a) Drop the bypass mutants** as equivalent at the bundle's clock.
     - No cost.
     - Nothing in the bundle then pins the `Sampler`, which matters on a
       faster host and in CDL.
   - **(b) A per-scenario clock or frame list.**
     - This changes the Engine's `oce/vectors/v1` (in place, per the
       revision rule) and the Library SCHEMA.
     - It needs an Engine issue first.
     - Everything lives in the bundle and is gated with its mutants.
   - **(c) Witnesses under `evidence/<rule>/` that carry mutants and are
     gated.**
     - A faster-clock witness kills the bypass mutants, and a slower-clock
       witness shows the slow host's NO_EVAL.
     - This is a Library SCHEMA rule and a gate step.
     - It still cannot express a dropped frame or a restart.
   - **(d) Replay witnesses.** A committed frame list, the `oce replay`
     trace, and expected outputs, gated, for:
     - dropped frames;
     - a restart;
     - jittered clocks.

     This needs a Library gate step.

   **Recommendation: (c) and (d) now**, which needs no Engine change. File
   (b) with the Engine if per-scenario frames should live in the bundle.

7. **Retire the tick bands?**
   - **(a) Retire them.** Ts and n are fixed in each graph.
     - A faster host runs at the tick's resolution.
     - A slower host reads NO_EVAL and needs a graph at its tick.
   - **(b) Ship one bundle per supported tick,** for example 60, 120 and
     300 s. That triples bundles, vectors and mutants for the affected rules.
   - **(c) Keep a `sample_period` parameter.** Not safe: a host that sets it
     alone silently gets a window of n·Ts′.

   **Recommendation: (a)**, with (b) only for a tick a real site needs.

8. **The identity break of the 61 documents.**
   - **(a) One migration PR.** One Breaking (identity) fragment and one
     migration note; every consumer re-fetches once.
   - **(b) Sub-issues per rule or group,** such as the 6 start counters, the
     2 state-change counters and the 3 hunting rules. Each breaks its own
     documents with its own fragment, in smaller pieces that are easier to
     verify. Slice 13 waits for the last one.
   - **(c) New rule ids beside the old ones.** Duplicate rules, against the
     project's change-in-place rule before 1.0.

   **Recommendation: (b)**, after questions 1 to 3 are settled.

9. **Hunting deadband.**
   - **(a) A separate issue** to use `Reals.Greater`'s hysteresis `h`. Ties
     keep chattering until then, frame-independently.
   - **(b) Now.** It changes the rules' meaning and needs new vectors inside
     this migration.

   **Recommendation: (a).**

10. **Upstream.**
    - **(a) Ask OBC for a windowed-count block now.** An outside dependency
      with no date. It does not change this design.
    - **(b) Wait.** Registers stay longhand (up to 60 stages per lane, about
      6.4 MB of CXF with the hold guard), and a graph per tick, until slice 17.

    **Recommendation: (b).** Revisit G-12 for `UnitDelay del[n]` when slice
    17 lands.

# Event counters under CDL event semantics

[Issue #260](https://github.com/jscott3201/open-control-library/issues/260).
The Engine's [CDL semantics audit](https://github.com/jscott3201/open-control-engine/blob/development/docs/design/cdl-semantics-audit.md)
ruled that this redesign lands before Engine slice 13, event iteration
([engine #1166](https://github.com/jscott3201/open-control-engine/issues/1166)),
which waits on it. This note records the decided design and the
measurements behind it. It changes no bundle, card, vector or tool; the
[build plan](#build-plan) does, in PR-sized steps.

## Decisions

The owner ruled on 2026-12-17. The record is
[the decision comment on #260](https://github.com/jscott3201/open-control-library/issues/260#issuecomment-7825064611).

1. **Sample period.** The counter samples at the tick each card is
   commissioned at: option (iii).
   - Each rule's card states the host clock condition.
   - [Engine #1190](https://github.com/jscott3201/open-control-engine/issues/1190)
     adds a facade helper that supplies nominal instants `t0 + k·period` to
     a host.
2. **Guard.** Strict, with the persistence term.
   - Any skipped sample instant reads NO_EVAL until the window refills and
     the persistence it restarts has run: W + Ts + P.
   - Every rule gains the output `yWindowValid`.
3. **Tick bands.** Retired, with `count_scale` and the start-value card
   parameters.
   - A bundle per extra tick ships only where a site needs one.
   - The record names six start-value parameters. The cards hold seven,
     listed under [the counter](#the-counter); `pre_u_start` is the CDL
     block parameter they bind.

The same record settles the remaining items on this note's recommendations:

4. **First window and re-entry.** The host's NO_EVAL for a window after each
   valid-state entry stays, as HW-0011's and VFD-0004's cards require, with
   `yWindowValid` on every rule. An enable input is a follow-up issue.
5. **Hunting comparator period.** Both comparator inputs are sampled at the
   commissioned tick.
6. **Evidence carriers.** Two kinds, both gated:
   - clock witnesses under `evidence/<rule>/` that carry mutants;
   - replay witnesses: a frame list, the replay trace and the expected
     outputs.
7. **Identity break.** One sub-issue per rule group: the 2 state-change
   counters, the 6 start counters and the 3 hunting rules.
8. **Hunting deadband.** A separate issue.
9. **Upstream.** No request to OBC now. The registers stay longhand until
   Engine slice 17.

## The design in brief

- **The counter.**
  - A free-running `Integers.OnCounter` counts the events.
  - The window count is the count at the latest sample instant minus the
    count n instants earlier.
  - A `Discrete.Sampler` and n chained `Discrete.UnitDelay` blocks read the
    count on one sample period Ts, with n·Ts = W, and the comparison is
    made as an Integer.
- **The sample period and the host clock.** Ts is the tick the card is
  commissioned at.
  - The card requires that no frame interval holds two sample instants.
    Hosts that supply the nominal instants `t0 + k·period`, the form the
    Engine's host contract already names, meet it at any phase.
  - Hosts that stamp real instants close to the grid do not, and read
    NO_EVAL. The helper of engine #1190 serves them.
  - Engine slice 14 is expected to lift the condition. That is argued from
    the audit, not measured.
- **The guard.** A guard built from CDL blocks detects a frame interval that
  held more than one sample instant.
  - The rule reads NO_EVAL for W + Ts + P after each skip, P being the
    counting lane's persistence.
  - Strict was the only form measured with no silent error: in 175 cases on
    all 11 rules, covering dropped frames, gaps of up to 3 h and an event
    lost in a dropped frame.
- **Blocks.** Every block is an existing CDL elementary block.
- **Measured.**
  - In the Engine, on PMP-0004, the counter is exact to the frame against
    the count of the last 60 frames whenever the guard reports the window
    valid, on each of 24 host clocks. On 6 of them it is never valid.
  - On those clocks today's counter invents up to 12 alarm episodes, and
    never reports NO_EVAL.
  - OpenModelica 1.25.1 agrees on what it was run on: AHU-0004's lane, a
    PMP-0004 burst case under three registers, and the guard from three
    start times.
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
  - Both counts come from OpenModelica 1.25.1 driving `SampleTrigger`. That
    version keeps a sample true through the whole event iteration, a defect
    the Engine's move to 1.27.2 or later removes
    ([engine #1187](https://github.com/jscott3201/open-control-engine/issues/1187)),
    so they may change. The
    rejection rests on the warm-up extrapolation in either case.
- **A pulse stretched by `TrueFalseHold` into `MovingAverage`.**
  - It depends on internal time events (slice 14).
  - It merges changes closer together than the hold.
  - It keeps the warm-up divisor.
- **`MovingAverage` of held per-sample increments.**
  - It is a continuous block (slice 12).
  - It gives fractional counts between grid instants.
  - It extrapolates during warm-up.

## The counter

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
  profile's frame-0 rule). The start-value card parameters therefore no
  longer reach the verdict, and retire (decision 3): `initial_state`
  (AHU-0004), `initial_operating_state` (FCU-0001), `initial_running_status`
  (CHW-0009, PMP-0004, RTU-0001, TOWER-0003), `initial_above_mean` (VAV-0005,
  VFD-0004), `initial_process_above_mean` (VFD-0004), and
  `initial_firing_above_mean` and `initial_temperature_above_mean`
  (HW-0011). Each binds a trigger block's `pre_u_start`.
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
  - Exact to the frame at that tick, under the host clock of decision 1.
  - A faster host keeps the tick's resolution: onsets and clears up to
    Ts − f′ late.
  - A slower host fails the clock condition and reads NO_EVAL.
- **(iv) Ts = 2f, n·Ts = W.** This is (i) with a band of one frame. It
  tolerates any clock phase.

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

A PMP-0004 burst case: five starts at 7440, 8340, 9240, 10080 and 10920 s,
2 min each. A window at frame resolution holds all 5, so the case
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
| (iii) with Ts = 60 s for the 60 s rules and FCU-0001 at 300 s × 12 | 12 |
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
of frames that the strict guard reports valid, from W + 2·Ts after the first
frame:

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

- **Never valid.** (iii) is never valid on 6 of the 24 clocks: jitter of
  ±1 ms, ±0.1 s, ±1 s, ±10 s and ±29 s around the grid from t = 0, and ±1 s
  around the grid at epoch seconds. It is 39% valid on a seventh, the 1%
  slow period. Its "0 wrong" below counts only valid frames, so it does not
  mean (iii) works on those clocks.
- **The 0% rows are the worst phase.** A host at an arbitrary phase fails
  only when its jitter reaches across the grid.
  - Measured at 11 phases each, with ±1 s and ±10 s: every phase within the
    jitter of the grid was 0% valid, and every phase farther from it 99.9 to
    100%.
  - So about 2J/Ts of phases fail: 3% at ±1 s and 33% at ±10 s, at 60 s.
- **The validity figures here are the strict guard's.** The guards differ
  on these clocks; see [skips and the guard](#skips-and-the-guard).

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

Today's counter thus errs only slightly in its count, but its verdict flips.

**Dropped frames,** measured on PMP-0004 at 60 s frames:

| Design | Consecutive dropped frames never seen as a skip | Measured |
|---|---|---|
| (iii) 60 s × 60 | None: every drop is a skip, and reads NO_EVAL for W + Ts + P under strict | Each drop flagged |
| (iv) 120 s × 30 | One: the sample moves to the next frame | One drop not flagged; two flagged |
| (i) 300 s × 12 | Four (argued) | Up to three drops not flagged |

A drop that is not a skip is exact unless an input state fell wholly inside
it. Then the count under-reads with no flag. This is argued from the same
mechanism that the guard measurements below show for the bounded hold.

**After Engine slice 14** ([engine #1167](https://github.com/jscott3201/open-control-engine/issues/1167)),
a sample instant that falls between two frames is evaluated at its own
instant.
- A jittered or drifting clock would then no longer merge instants, so the
  clock condition of (iii) is expected to lapse. The guard would flag only a
  re-anchored gap.
- This is argued from the audit and the issue's scope, not measured: the
  slice does not exist yet.

**The host helper** ([engine #1190](https://github.com/jscott3201/open-control-engine/issues/1190))
is the cheapest way to make (iii) tolerate real instants before slice 14.
- It supplies nominal instants: it maps each poll to its scheduled instant
  `t0 + k·period`, so a missed poll leaves a gap that the guard flags.
- It needs no Library change.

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

**The guard** (decision 2) is strict, with a persistence term:

```
difference < 1.5 → TrueDelay(W)          = no skip; gates each lane's high before its persistence
difference < 1.5 → TrueDelay(W + P)      = no skip, persistence covered
yWindowValid = window full ∧ no skip, persistence covered
```

- `yWindowValid` is false for W + Ts + P after a skip.
- P is the persistence on the counting lanes' path. Where P = 0 (CHW-0009
  and PMP-0004) the two delays are one block.
- **Blocks:** 165 over the 11 rules, with the 13-block detector per rule.

**Why the persistence term.** A gated high restarts the persistence timer
when it passes again.
- Without the term, `yWindowValid` returns after W + Ts. The rule then reads
  clear for up to P while the true verdict is an alarm.
- That is a silent miss of 300 to 3600 s per skip, measured on the 9 rules
  that have persistence.
- The term keeps `yWindowValid` false for P more, at 1 `TrueDelay` per rule.

**Forms compared.** Each was measured with its own persistence term:

- **None.** Wrong verdicts for up to W after a skip, mostly false alarms,
  all silent.
- **Hold.**
  - A high that was true before the skip stays latched until the high falls
    (`Latch(u = And(high, no skip), clr = Not(high))`).
  - A high that rises during a stretch is held back, and `yWindowValid`
    goes false while one is held back, and for P after.
  - Clear verdicts stay valid. 243 blocks.
- **Bounded hold.**
  - Hold when the skip lost exactly one instant: the guard's step is 2.
  - Strict when it lost more, for clear verdicts too, because the gap may
    have held events the count never saw. 298 blocks.
  - A variant that keeps clear verdicts valid after a longer gap measured
    the same silent errors below, because no gap in the matrix holds an
    event. It reads the clear verdict at once after a gap, where this form
    reads NO_EVAL (measured); that its clear can then be wrong is argued.

**Measured: dropped frames and gaps on all 11 rules.**
- **Method.**
  - Each rule's longest counting alarm runs at the committed clock, with a
    quiet tail so every alarm ends in the run.
  - A gap is cut before the alarm (while the window fills or the persistence
    runs), during it, and just after it.
  - In the reference the gap's frames are present and repeat the last input,
    so no event falls inside the gap. The gapped run omits them.
  - Separately, the frames of a one- or two-frame input pulse are dropped
    before the onset, so a real event is lost.
- **Silent error.** A frame the host would show as valid and wrong. Every
  none and hold error in the gap rows is a false alarm; the lost-event errors
  are misses.

| Case | None | Strict | Hold | Bounded hold |
|---|---|---|---|---|
| One dropped frame (33 cases) | 3 rules, up to 300 s | none; NO_EVAL 1260 to 7500 s | 3 rules, up to 300 s, all late clears; NO_EVAL up to 2820 s for a new high | as hold |
| Two consecutive dropped frames (33) | 4 rules, up to 1080 s | none; NO_EVAL as above | 4 rules, up to 1080 s | none; NO_EVAL as strict |
| Gap of 15 min (33) | 7 rules, up to 4200 s | none | 7 rules, up to 4200 s | none |
| Gap of 1 h or 3 h (66) | 11 rules, up to 5700 s | none | 11 rules, up to 5700 s | none |
| An event lost in one or two dropped frames (10; HW-0011 has no short pulse) | 3 rules, misses up to 2880 s | none: the NO_EVAL covers the time the lost event would have counted | 3 rules, up to 2880 s | 2 rules (CHW-0009, PMP-0004: a one-frame start), up to 2880 s |

- **NO_EVAL per skip under strict** is W + Ts + P:
  - VFD-0004 1260 s;
  - HW-0011 2160 s;
  - VAV-0005 2760 s;
  - CHW-0009 and PMP-0004 3660 s;
  - RTU-0001 and TOWER-0003 4560 s;
  - HW-0001 4800 s;
  - HP-0002 5700 s;
  - FCU-0001 7380 s;
  - AHU-0004 7500 s.
- **Two gap cases** show what hold does after a longer gap:
  - *Stale alarm.* PMP-0004, with gaps of 15 min, 1 h and 3 h: hold and no
    guard report an alarm for 2100 s after the resume, while the true count
    is 0.
  - *Invented alarm.* RTU-0001, with gaps of 10 min, 1 h and 3 h: hold and no
    guard raise an alarm of 14 to 16 frames after the resume. The latched
    high fed a persistence timer that counted model time across the gap.
  - Strict and the bounded hold report NO_EVAL in both.
- **Adding any of the guards** changes no committed scenario.

**On host clocks** (PMP-0004, the 24 clocks above), the guards differ in
validity:
- At a 1% slow period: strict 39% valid, hold and bounded hold 86%.
- At 0.1% slow: strict 95.9%, the others 100%.
- With symmetric jitter around the grid: strict 0% valid. Hold and bounded
  hold are 21% to 32% valid, and 0 to 3 of their valid frames are wrong in
  1500.

**What each guard can and cannot detect:**

- **None of them can recover an event lost inside a dropped frame.** The
  count under-reads until that event would have left the window.
- **Strict** flags every frame interval that holds more than one sample
  instant.
  - At the commissioned tick every dropped frame is such an interval. Its
    NO_EVAL therefore covers the whole time a lost event could change a
    verdict.
  - A host faster than the tick can drop a frame between two instants
    unseen. An event lost there is silent under every guard.
- **Hold** detects the same intervals, but treats every one as a single lost
  instant. After a longer gap it keeps a stale high and lets it reach the
  persistence timer.
- **Bounded hold** tells one lost instant from several. For one, it assumes
  that no input state fell wholly inside the dropped frame.
  - A card precondition that every counted state lasts at least two frames
    would make that true.
  - Each of the 8 rules without a continuous class has a committed scenario
    that holds its counted input for a single frame. AHU-0004's and
    FCU-0001's thrash at the highest rate their cards allow is an example.
    Those scenarios would break the precondition.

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
  - *Erratum (2026-12-18, #267).* W + 2·Ts (plus P) bounds a host that
    frames every Ts. The window counts from the first frame at or after the
    second sample instant, and the delay expires at a frame, so on a faster
    host NO_EVAL can last up to two of its frame intervals longer: on
    PMP-0004, a start at 50099 s with 59 s frames reads valid 3776 s later.
    After a skip it is W + Ts + P on a host at Ts, and on a faster host
    within W + P + Ts plus two frame intervals: 3630 to 3717 s on PMP-0004
    and 4530 to 4602 s on RTU-0001 at 30 to 59.5 s frames. A start inside the
    first sample period is a start at another time, not at 0: from 30 s
    with 60 s frames PMP-0004 reads valid at 3750 s.
  - *Erratum (2026-12-18, #267).* Measured on the two 300 s rules too. On a
    host at Ts, a start between two instants or inside the first sample
    period reads valid W + 2·Ts + P later, 5100 s on HW-0001 and 6000 s on
    HP-0002, and a start on an instant W + Ts + P later, 4800 s and 5700 s.
    In the cases measured, off-grid starts at 7 to 299 s frames read valid
    4860 to 5382 s and 5760 to 6279 s later, and a skip at 7 to 300 s frames
    4800 to 5083 s and 5700 to 5980 s later.

Like today's card preconditions, it applies to the whole rule. That hides
HP-0002's defrost-duration alarm from 2700 to 3600 s in its committed
scenario. Per-branch validity is a follow-up.

- *Erratum (2026-12-18, #282).* Not only in the first hour: after a skip or
  a start at another time the whole-rule NO_EVAL hides an overlong or
  mild-weather defrost for up to 5700 to 6000 s. HP-0002's guard gates only
  the counted branch, so its `yFault` is a lower bound at every frame;
  [per-branch validity](#per-branch-validity) measures the options.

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
2·f. Sampling at the commissioned tick keeps that bandwidth (decision 5).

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
(decision 8).

## Migration

All 11 graphs were rewritten in scratch on the decided design and replayed
against their committed vectors at the committed clocks, with mutants
removed. The design: (iii) at each card's tick, the status fed in directly,
the comparators sampled at 60 s (the hunting rules' tick), and each guard
form compared above.

12 of 148 scenarios change, the same 12 with every guard form or none:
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
  - one stage short: a burst spanning W − f, on which the counter alarms;
  - one stage extra: a burst spanning exactly W, on which it stays clear;
  - bypass: a burst spanning exactly W with its events 30 s off the 60 s
    grid, at 30 s frames.

**Every rule.**
- **Identities.** All 61 documents change bytes and `verified.content_id`
  (decision 7).
- **Cards.**
  - `count_scale`, the tick bands and the start-value parameters retire
    (decision 3).
  - The host clock condition and the `yWindowValid` NO_EVAL become
    preconditions.
  - The warm-up section becomes the lower-bound statement.
  - FCU-0001's deviation, that `OnCounter` forces a tumbling count, becomes
    false.
- **Size.** CXF bytes for the 61 documents. Every redesigned row but the
  last includes the strict guard with its persistence term. 23 of the 50 mutants
  could not be rewritten mechanically and are counted at their graph's size.

  | Design | All 61 documents | Largest document |
  |---|---|---|
  | Shipped | 1.33 MB | |
  | (i) | 4.11 MB | 113 kB |
  | (ii) | 4.22 MB | 116 kB |
  | (iii) with Ts = 60 s for the 60 s rules and FCU-0001 at 300 s × 12 | 5.88 MB | 156 kB |
  | (iii) at each tick, the decided design | 5.94 MB | 156 kB |
  | (iv) | 4.27 MB | 113 kB |
  | (iii) at each tick, bounded hold instead | 6.91 MB | 178 kB |

  - The 39 register mutants add about 3.7 MB under (iii).
  - No document comes near an Engine load limit. The limits are 8 MiB of
    CXF, 65,536 `@graph` nodes, 65,536 JSON values and 2^22 state words.
  - The largest document, HW-0011, has 447 `@graph` nodes with the strict
    guard and 516 with the bounded hold.
  - The longest registers, 60 stages in a graph, hold 300 state words.
- **The Engine's fixtures.** The Engine's three `AHU-0004` fixtures are
  replaced from the migrated Library, as the audit plans.

## Engine gap

There is no gap in what the design can express: every block exists and can
be authored. Four limits remain.

- **Merged instants are silent.** Until slice 14 the Engine merges sample
  instants with no diagnostic from `Sampler` or `UnitDelay`. The guard
  covers it in the verdict.
  - A typed frame diagnostic would complement the guard for hosts that read
    diagnostics. It would cover every sampled block in any sequence, at no
    block cost. It is filed as
    [engine #1181](https://github.com/jscott3201/open-control-engine/issues/1181).
  - It would not be CDL, so it would say nothing to another CDL tool.
  - The execution profile's span-warning sentence is filed as
    [engine #1188](https://github.com/jscott3201/open-control-engine/issues/1188).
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

## Alternatives considered

Each option not chosen, with the measurement that decided against it. The
sections above hold the full tables.

**Sample period** (decision 1):
- **(i) n·Ts = W.**
  - Misses, silently, a burst within Ts − f of the boundary: 10 of the 20
    PMP-0004 sweep runs that should alarm, and 2 of 21 episodes in the
    random run.
  - 18 committed scenarios change.
- **(ii) n·Ts = W + Ts.** Alarms on bursts that no W window holds: 15 of the
  25 sweep runs that should stay clear. 36 committed scenarios change.
- **(iv) Ts = 2·tick.**
  - Tolerates any clock phase, but misses silently within a tick: 2 of 22
    episodes in the random run, and 18 to 27 wrong frames in 1500 on the 24
    clocks.
  - It does not see a single dropped frame.
  - Moving to (iii) after slice 14 would be a second identity break.
- **Candidates (a), (b) and (d), and three variants of (c),** are in
  [Candidates](#candidates).

**Host clock requirement** (decision 1):
- **Nominal instants only.** It turns away hosts at the half-tick, which
  measured 99.9 to 100% valid, for no gain.
- **No requirement.** A host stamping real instants around the grid reads
  NO_EVAL on every frame, measured from ±1 ms to ±29 s.

**Guard** (decision 2):
- **None.** Silent errors on 3 to 11 rules per kind of gap, up to 5700 s.
- **Hold.** Stale and invented alarms after gaps of two frames or more: on
  up to 11 rules, up to 5700 s.
- **Bounded hold.**
  - It keeps an alarm visible through one dropped frame, but its silent
    errors are late clears of up to 300 s on 3 rules, and a one-frame state
    lost in a dropped frame on 2 rules, up to 2880 s.
  - Closing the second would need a two-frame dwell precondition, which a
    committed scenario of each of the 8 rules without a continuous class
    breaks.
- **A stage n − 1 comparison** that spans exactly W through one merge was
  argued and not built; the bounded hold covers the same case.
- **Per-branch validity for HP-0002.** It would keep the defrost-duration
  branch valid through a skip and the first window, for one more output and
  binding. Not now.
  - *Erratum (2026-12-18, #282).* Revisited on the owner's decision of
    2026-12-18. One option needs no output and no binding change: reading
    today's outputs three-valued ([per-branch validity](#per-branch-validity)).

**Tick bands** (decision 3):
- **One bundle per supported tick** for every rule. It triples bundles,
  vectors and mutants for the affected rules.
- **A `sample_period` parameter.** Set alone, it silently gives a window of
  n·Ts′.

**The remaining items:**
- **First window (decision 4).**
  - An enable input replacing the full-window timer's `Constant(true)` needs
    a host-computed flag that the point binding does not model today; it is
    a follow-up.
  - A counter reset on entry is not viable: the register still holds
    pre-reset counts, so the window count goes negative for W, and CDL's
    `UnitDelay` has no reset.
- **A fixed 60 s comparator (decision 5).** Blind to 30 s and 60 s periods
  at a 15 s tick.
- **Evidence (decision 6).**
  - Dropping the bypass mutants leaves nothing that pins the `Sampler`.
  - A per-scenario clock or frame list in the bundle changes the Engine's
    `oce/vectors/v1`. It is an Engine issue, to file only if per-scenario
    frames should live in the bundle.
- **Identity break (decision 7).**
  - One migration PR puts all 61 documents into one change, which is harder
    to verify than one group at a time.
  - New rule ids beside the old ones break the change-in-place rule.
- **Hunting deadband now (decision 8).** It changes the rules' meaning
  inside the migration.
- **A windowed-count block from OBC now (decision 9).** An outside
  dependency with no date, which would not change this design.

## Build plan

Each step is one PR and one sub-issue of #260. "Starts now" means the step
needs nothing from the Engine beyond the current `ENGINE_PIN`.

| Step | Touches | Depends on | Engine work it waits for |
|---|---|---|---|
| 1. Register and guard writer | `tools/` | none | none: starts now |
| 2. Clock witnesses | `SCHEMA.md`, `tools/lint/`, the gate | none | none: starts now |
| 3. Replay witnesses | `SCHEMA.md`, `tools/`, the gate | none | none: starts now |
| 4. State-change counters | AHU-0004, FCU-0001 | 1, 2, 3 | none; must land before engine #1166 |
| 5. Start counters | CHW-0009, HP-0002, HW-0001, PMP-0004, RTU-0001, TOWER-0003 | 1, 2, 3; after 4 | none; must land before engine #1166 |
| 6. Hunting rules | HW-0011, VAV-0005, VFD-0004 | 1, 2, 3; after 4 | none to land, before engine #1166; second-clock evidence in step 9 |
| 7. OpenModelica cross-check | `evidence/<rule>/` for the 11 rules | 4, 5, 6 | engine #1187 |
| 8. Cards name the helper | the 11 cards, replay witnesses | 4, 5, 6 | engine #1190 |
| 9. Pin advances past slices 12 and 13 | `ENGINE_PIN`, the 11 rules' receipts and witnesses | 4, 5, 6 | engine #1165, then #1166 |
| 10. The clock condition after slice 14 | the 11 cards and witnesses | 9 | engine #1167 |

**Before step 4: two points to settle.**
- **Timer start values.** The guard's two no-skip delays use
  `delayOnInit = false`, so a rule with no skip is valid from the end of
  the first window. SCHEMA's reader rule sets `delayOnInit = true` on every
  `TrueDelay`.
  - With `true` the delays would gate each high and hold `yWindowValid`
    false for W + P from start-up. That changes the start-up behaviour and
    was not measured.
  - So either SCHEMA records an exception for delays that wait out the
    absence of a skip, or step 4 measures the `true` form on the committed
    scenarios.
  - *Erratum (2026-12-18, #266).* Settled on `false`, measured on both
    forms of AHU-0004 and FCU-0001. SCHEMA records the exception;
    `guardFull` keeps `true`. With `true` on the two no-skip delays:
    - W-18's `guard_persistence_dropped`, `guard_removed_from_valid` and
      `guard_delay_removed` die at the bundle's own clock, which W-12
      refuses;
    - FCU-0001's `early_window_ready` and `window_gate_after_timer`
      become equivalent everywhere, since the window gate is redundant;
    - start-up NO_EVAL is W + P, not W, and AHU-0004's
      `sustained_thrash` alarms at 7200 s, 55 min later, not 6000 s.
    After a restart at t ≠ 0 the two forms are identical. Amending the
    Engine's `TrueDelay` convention note is Engine #1228.
- **Window parameters.** Under (iii) the counting window is n·Ts in the
  graph. A card parameter that sets it today can no longer do so:
  `count_window`, `evaluation_window` or `eval_window`.
  - In the hunting rules the same parameter also sets the `MovingAverage`
    mean lanes. Tuning it alone would part the two windows.
  - Following decision 3's reasoning, the window is stated as fixed in all
    11 cards. Decision 3's record does not name these parameters.

**1. Register and guard writer.** One tool writes, from a rule's Ts, n,
limits, lanes and P:
- each lane's register;
- the strict guard and `yWindowValid`;
- the three register mutants per lane: one stage short, one stage extra,
  and the `Sampler` bypassed.

The registers run to 60 stages per lane and the guard adds 165 blocks over
the 11 rules, across 61 documents and 39 new mutants. Writing them by hand
invites transcription errors.
- **Proof:** unit tests. Its PMP-0004 output passes G-1 and G-2 and
  reproduces the measured verdicts on the committed vectors.

**2. Clock witnesses (decision 6).** A SCHEMA rule and a gate step for
witness vectors under `evidence/<rule>/`.
- A witness runs at a clock other than the bundle's, carries the mutants it
  must kill, and runs with the pinned `oce verify`.
- A faster-clock witness kills the bypass mutants. A slower-clock witness
  pins the NO_EVAL.
- **Proof:** lint tests, and a fixture witness that kills a planted bypass
  mutant and fails on a wrong expectation.

**3. Replay witnesses (decision 6).** A SCHEMA rule and a gate step for a
committed frame list, the `oce replay` trace and the expected outputs.
- `yFault` and `yWindowValid` are given frame by frame.
- A replay witness also names the mutants it must kill. Only a replay can
  express a skip, so only a replay can kill a guard mutant.
  - *Erratum (2026-12-17, #264).* Too strong. A clock slower than Ts skips
    sample instants on some or all frames, so a clock witness kills guard
    mutants too. Measured on PMP-0004 (60 s × 60, P = 0) with five 5 min
    starts 1500 s apart, and pinned by a gate test (SCHEMA.md, "Witnesses",
    has the table):
    - the guard removed from `yWindowValid` is killed at every clock tried
      above 60 s: 60.5, 61, 90, 100, 120 and 300 s;
    - the guard removed from the lane's high is killed at 120 and 300 s,
      where the merged register over-counts, and survives at 60.5 to
      100 s;
    - the guard's delay removed (its `TrueDelay` at 0 s) is killed at 60.5,
      61, 90 and 100 s, and survives at 120 and 300 s, where every frame
      skips;
    - the delay halved is killed at 60.5 and 61 s, and the delay one Ts
      short only at 60.5 s, where the frames between skips span more than
      W and the graph reads valid between them.
  - So a slower clock just above Ts, about 1.02 × Ts, exercises the guard's
    delay; 1.5 × Ts kills only the delay removed.
  - What remains for replay witnesses: an isolated dropped frame or a long
    gap followed by normal frames, which times the refill and P exactly; a
    restart without a snapshot at t ≠ 0; and jittered instants.
- **Proof:** a fixture witness with a dropped frame and a gap, which a
  planted mutant without the guard fails.
- *Erratum (2026-12-17, #265).* The gate does not compare the `oce replay`
  trace. `oce replay` prints a trace and compares nothing, and the vector
  format runs only on a uniform grid. The frame list is the library format
  `ocl/replay-witness/v1`, and the gate runs it through
  `oce verify --commission`. That verifier replays the frames at their
  recorded times and compares each Boolean output exactly at every frame.
  The lint writes the trend files and the spec, and reads the receipt.
  SCHEMA W-13 to W-17 gate it. Measured on PMP-0004 (60 s × 60, P = 0):
  - one dropped frame kills the delay one Ts short at 9660 s and one Ts
    long at 9720 s: the frame after the drop reads the skip, and the flag
    returns W + Ts after it;
  - an hour's gap kills them at 13200 s and 13260 s, and a restart at
    50000 s at 53660 s and 53720 s, W + 2 Ts after the restart;
  - the guard's index without δ dies only on float noise of 1e-8 s around
    the grid, at the frame just before 3600 s. No uniform clock kills it.

**4 to 6. The rule groups.** Each group step carries, for every rule in it:
- **Graph.**
  - The counter at the commissioned tick, from the
    [sample-period table](#sample-period-which-way-the-window-errs).
  - The `Edge` lanes take the status directly.
  - The strict guard with its persistence term.
  - The new output `yWindowValid`, which the card describes as an
    evaluability flag.
- **Card.**
  - `count_scale`, the tick band and the start-value parameters retire.
  - The window parameter is stated as fixed.
  - The host clock condition and the `yWindowValid` NO_EVAL become
    preconditions.
  - The warm-up section becomes the lower-bound statement.
- **Mutants.**
  - The existing mutants in their new forms, from the
    [migration table](#migration).
  - The three register mutants per lane.
  - Two guard mutants: the guard removed, and the persistence term removed.
    - *Erratum (2026-12-17, #264).* Not bundle mutants. With every frame
      present no frame skips a sample instant, so every guard mutant is
      equivalent at the bundle's clock (measured on PMP-0004), and
      `vectors.json` cannot kill it. They ship in the rule's witness
      folder, named `guard_…`, and a slower clock witness names them
      (SCHEMA W-10, W-12). Where P > 0, a mutant that drops only P is
      killed by a clock witness only where the frames between skips span
      more than W + P; just above Ts, at 61 s here, neither delay runs out
      (argued, not measured). A replay witness kills it.
    - *Erratum (2026-12-17, #265).* Now measured, on PMP-0004's lane behind
      a 900 s persistence (W + P = 4500 s), on the slower witnesses'
      starts:
      - the mutant whose held delay drops P dies at 60.5 s, at 10950.5 s;
      - it survives 30, 60, 61, 90, 100, 120 and 300 s, and so do its
        delays one Ts short and long;
      - a replay with one dropped frame kills it at 9720 s, W + Ts after
        the frame that reads the skip, where the graph returns at 10620 s.
      - None of the clock witnesses a rule owes kills it: 60.5 s shows no
        NO_EVAL, so it cannot be the slower witness, and 61 s survives it.
        So `tools/sampled_counter.py` writes it for P > 0, as
        `guard_persistence_dropped`, and SCHEMA W-18 gates it by name: a
        graph that declares the held delay owes that mutant in its witness
        folder, and a witness must name and kill it. A replay with a
        dropped frame is the practical route.
      - The high's delay removed dies on no clock tried. It dies only once
        a skip lands while an alarm stands, at 7020 s on that replay.
- **Vectors,** re-blessed at the commissioned tick. Per lane they add:
  - changes on consecutive frames;
  - a change on a sample instant;
  - a start in a non-default state, with no count at t = 0;
  - bursts spanning W − f and exactly W;
  - a long run.
- **Clock witnesses (step 2).**
  - A faster clock: 60 s for the 300 s and 180 s rules, 30 s for the 60 s
    rules. Its scenarios include events off the Ts grid, and it kills the
    bypass mutants.
  - A slower clock, which reads NO_EVAL.
  - *Erratum (2026-12-17, #264).* Two slower clocks: an integer multiple of
    Ts, which kills the guard removed, and one just above Ts, about
    1.02 × Ts (61 s for the 60 s rules), which kills the guard's delay
    removed or halved. SCHEMA W-10 gates a faster witness that names every
    lane's bypass mutant and a slower one that reads NO_EVAL and names a
    guard mutant, W-12 requires each of those mutants equivalent at the
    bundle's clock, and W-11 recommends the clock just above Ts.
  - For the 8 rules without a continuous class, expectations agree at
    every shared instant.
- **Replay witnesses (step 3).** Each states `yFault` and `yWindowValid`
  frame by frame. Together they kill the guard mutants. They cover:
  - *Erratum (2026-12-17, #264).* Not all the guard mutants: the clock
    witnesses kill most of them (step 3's erratum). Replay witnesses kill
    those that no clock witness the rule carries kills, such as a delay one
    Ts short, which survives every clock tried but 60.5 s, or, where P > 0,
    the persistence term dropped.
  - *Erratum (2026-12-17, #265).* Step 3's fixtures measure what each
    replay kills (SCHEMA.md, "Witnesses", has the tables). A mutant only
    replay witnesses name must survive every clock witness the rule
    carries (W-17); one a clock witness kills is named there as well.
  - one dropped frame and two consecutive ones, before, during and after
    an alarm;
  - a gap of an hour or more;
  - an event lost inside a dropped frame;
  - a restart without a snapshot at a time other than 0;
  - a jittered clock at the half-tick, which reads valid, and around the
    grid, which reads NO_EVAL.
- **Proof.**
  - The receipts show every mutant caught.
  - The witnesses pass in the gate.
  - The scenarios that change are exactly those listed below.
- **A Breaking (identity) fragment and a migration note.** Hosts bind
  `yWindowValid`, stop setting the retired parameters, and meet the clock
  condition.

- **4. State-change counters:** AHU-0004 at 300 s × 12, FCU-0001 at 180 s ×
  20.
  - AHU-0004 `sustained_thrash` alarms 35 min later. FCU-0001 changes no
    scenario.
  - Retires `initial_state` and `initial_operating_state`.
  - FCU-0001's deviation, that `OnCounter` forces a tumbling count, becomes
    false.
  - FCU-0001's `yWindowFull` is the guard's full term; `yWindowValid`
    replaces it, so the rule has one evaluability flag.
  - The Engine then replaces its three `AHU-0004` fixtures from this step,
    before its slice 13.
  - *Erratum (2026-12-18, #266).* FCU-0001's `oldest_interval_omitted` is
    the same mistake as the writer's `change_one_stage_short`, a register
    of 19 stages, so it ships only under the writer's name.
  - *Erratum (2026-12-18, #266).* `alarm_delay` is fixed too, like the
    window (owner decision). The guard's held delay is the literal
    W + P, so a retuned `alarm_delay` would leave `yWindowValid` wrong
    with no error. Both cards state the value and no longer offer it as a
    parameter; Engine #1228 asks for a derived parameter that would let
    it be tunable again.
- **5. Start counters:** CHW-0009, PMP-0004, RTU-0001 and TOWER-0003 at
  60 s × 60; HP-0002 and HW-0001 at 300 s × 12.
  - One scenario changes in each of CHW-0009, HW-0001, PMP-0004, RTU-0001
    and TOWER-0003; HP-0002 changes none.
  - Retires `initial_running_status`.
  - PMP-0004's `count_running_samples` mutant becomes
    `And(status, SampleTrigger(Ts))`. That form was not run, and
    `SampleTrigger`'s semantics move with engine #1187 and slice 13, so
    step 9 checks it again.
  - *Erratum (2026-12-18, #267).* Now run at the pin: the form is caught by
    `first_sample_true_is_inert` at 240 s and ships under its old name.
    The four 60 s rules land first, as the split by tick allows; HP-0002
    and HW-0001 follow in their own pull request.
  - *Erratum (2026-12-18, #267).* Confirmed for the two 300 s rules:
    HW-0001's `warmup_pace_asserts_on_two_starts` moves, from an alarm at
    1200 to 1500 s to clear, and none of HP-0002's 14 scenarios does.
  - HP-0002's defrost-duration branch reads NO_EVAL with the rule.
    - *Erratum (2026-12-18, #282).* The loss this causes, and the options
      for it, are in [per-branch validity](#per-branch-validity).
  - If review repeats, the step splits by tick, into the four 60 s rules
    and the two 300 s rules.
- **6. Hunting rules:** HW-0011 at 2 × 60 s × 30, VAV-0005 at 60 s × 30,
  VFD-0004 at 2 × 60 s × 15.
  - Both comparator inputs are sampled at the commissioned tick. The mean
    and amplitude lanes stay `MovingAverage`.
  - Scenarios that change: HW-0011 3, VAV-0005 2 (`severe_hunting` alarms
    7 min later), VFD-0004 1.
  - Retires `initial_above_mean`, `initial_process_above_mean`,
    `initial_firing_above_mean` and `initial_temperature_above_mean`.
  - The second-clock agreement waits for step 9, because `MovingAverage`
    depends on the frame period until slice 12. At 30 s three boundary
    scenarios change today.
  - *Erratum (2026-12-17, #264).* Each rule that lands without its
    witnesses takes an entry in `evidence/witness-deferrals.json`, naming
    the issue that owes them (SCHEMA W-10). Step 9 removes the entries.
  - *Erratum (2026-12-18, #265).* An entry also names the rules it defers,
    W-10 for the clock witnesses, W-18 for the persistence mutant, or both;
    a deferral of one does not excuse the other.

**7. OpenModelica cross-check.** Waits for engine #1187, so that the
committed rows are taken once, on the image the Engine's tables use.
- The pinned image runs each lane's counter and the guard on two scenarios,
  with the 1 ms-earlier convention.
- The Integer verdict must be equal at every frame.
- The pilot and its rows are committed under `evidence/<rule>/`. The run is
  by hand, not in the gate.
- The counter and the guard act only on a sample's rise, so 1.25.1 is not
  expected to differ (argued). It is no substitute for the committed rows.

**8. Cards name the helper.** Waits for engine #1190.
- The 11 cards' clock condition names the helper as the way a host that
  stamps real instants meets it.
- A replay witness with real, jittered instants through the helper reads
  valid.

**9. Pin advances past slices 12 and 13.** These are the Library's ordinary
pin-advance PRs; this step lists what they must show for the 11 rules.
- **Past slice 12 (engine #1165):**
  - The 8 rules without a continuous class keep every scenario outcome.
    Receipt bytes change, because a receipt records the Engine version.
  - The 3 hunting rules re-bless their `MovingAverage` evidence and add the
    second-clock witnesses.
    - *Erratum (2026-12-17, #264).* The same PR removes their entries from
      `evidence/witness-deferrals.json`; W-10 refuses an entry whose rule
      meets it.
  - AHU-0022 and SYS-0006, the other Library rules with a continuous class,
    re-bless with them.
- **Past slice 13 (engine #1166):**
  - No scenario outcome of the 11 rules changes.
  - PMP-0004's `SampleTrigger` mutant is still caught.

**10. The clock condition after slice 14.** Waits for engine #1167 and a pin
advance past it.
- Re-run the 24 clocks and a re-anchored gap on PMP-0004, then on one rule
  of each group.
- If every clock is exact, the cards drop the clock condition. The guard
  stays for re-anchored gaps.
- The lapse is argued today; this step measures it.

**Follow-up issues, not steps:**
- the hunting deadband (decision 8);
- the enable input (decision 4);
- per-branch validity for HP-0002, now
  [#282](https://github.com/jscott3201/open-control-library/issues/282) and
  [its section](#per-branch-validity);
- per-scenario frames in the vector format, an Engine issue, only if
  wanted;
- `UnitDelay del[n]` and SCHEMA G-12 when slice 17
  ([engine #1170](https://github.com/jscott3201/open-control-engine/issues/1170))
  lands.

The merged-instant diagnostic is
[engine #1181](https://github.com/jscott3201/open-control-engine/issues/1181).
It complements the guard and is no dependency of any step.

## Per-branch validity

[Issue #282](https://github.com/jscott3201/open-control-library/issues/282).
The owner decided on 2026-12-18 that #281 merges with whole-rule validity
on HP-0002, and that per-branch validity is the next Library step, before the
remaining counter rules. This section works the options through on HP-0002's
graph and measures them. It changes no bundle, card or SCHEMA rule;
[its build plan](#per-branch-build-plan) does.

**The loss.** HP-0002 ORs three branches and persists the union once:

```
yFault = persist( (freqHigh ∧ guardNoSkip) ∨ tooLong ∨ (Defrost_Status ∧ mildOat) )
```

Only `freqHigh` reads the count. The card makes the host report the whole
rule NO_EVAL while `yWindowValid` is false: 5700 s after a skip, and up to
6000 s after a start at any time but 0, on a host at 300 s. A defrost long
enough to alarm (45 minutes, or 30 at mild outdoor air) that starts and ends
inside that time is never reported. The old rule, whose NO_EVAL was the
first hour after a start, reported it.

**What the graph already does.** The guard gates the counted branch and
nothing else, and the other two branches read no count:

- `guardNoSkip` keeps `freqHigh` off the `Or` tree from the frame that reads
  a skip until the window has refilled, so the count reaches `persist` only
  while it is exact. In the first hour after a start at t = 0 it is the
  starts since the start, a lower bound of the trailing hour's.
- `tooLong` and `persist` keep `delayOnInit = true`: a condition already true
  at a start is timed from the start, never assumed to have run.
- `Or`, `And` and `TrueDelay` are monotone, so lower bounds into the tree give
  a lower bound out.

So `yFault` is a lower bound, at every frame, of what a host with every frame
and the whole history reads. A true `yFault` is a fault whatever
`yWindowValid` says; only a false one needs the window. `yWindowValid` true
still means that `yFault` equals that host's verdict.

**Measured** with `oce` 0.12.0 built from `ENGINE_PIN` (`2fc24871`), which
reproduces HP-0002's content id, receipt and eight replay witnesses frame by
frame. Random traces (defrosts of 150 to 4800 s, 150 to 5400 s apart;
outdoor air at −5, 2 or 10 °C, in steps 1800 to 14400 s apart), each beside a
reference run that has every frame from t = 0, at least 9000 s before a
restart, compared on the frames where the reference's own `yWindowValid` is
true:

| Runs | Frames compared | `yWindowValid` true, `yFault` not the reference's | `yFault` true, the reference's false |
|---|---|---|---|
| HP-0002 at 300 s: 2000 runs with one to three dropped frames, 2000 restarts without a snapshot on or off the sample grid | 392,879 | 0 | 0 where no dropped frame hid an input change; 105 frames in 35 runs where one did |
| HP-0002 at 300 s, started at t = 0, the first 9000 s, against a reference with 20100 s of history | 31,000 | 0 | 0 |
| HP-0002 at 60 s: 300 with drops, 300 restarts | 296,787 | 2: an alarm a frame late after a drop, which a faster host does not read as a skip | 0 |
| The seven single-branch counter rules at their ticks, 300 runs each | 667,647 | 0 | 0 |

All 105 frames come from the uncounted branches, in runs where a dropped frame
hid an input change (952 of the 2000): the graph held a defrost, or mild
outdoor air, through a frame on which the reference saw it end, so its delays
ran on. Today's contract hides those frames in the skip's NO_EVAL; the old
rule reported them. In the HP-0002 runs at 300 s, `yFault` was true while
`yWindowValid` was false on 7,295 frames in 1,587 runs; 7,190 of them are true
on the reference, and today's contract withholds them.

### The options

Each option was written on HP-0002's graph in scratch, validated and
replayed; none is in the bundle.

**(a) A fault output per branch.** `persistDuration`, on `tooLong ∨
needless`, drives `yFaultDuration`; `persistFrequency`, on the guarded count,
drives `yFaultFrequency`; `yFault` is their `Or`: "one group has held for
1800 s". `yWindowValid` applies to `yFaultFrequency` alone. The uncounted
output needs its own start-up bound, 2700 s after a start
([below](#validity-of-the-uncounted-branches)), as a card precondition or
another output.

- The union loses its single persistence, which the reference states and the
  card's deviation "One alarm delay on the disjunction" keeps. Measured: five
  300 s defrosts starting from 3900 s to 6300 s, then one from 6900 s to
  9000 s. Today's graph alarms from 8100 s to 8700 s and (a) never does: the
  union holds for 1800 s, and neither group does on its own.
- No committed scenario or witness moves: `yFault` is today's in all 17
  scenarios and all 8 replay witnesses.
- A variant keeps today's `yFault` and adds the two outputs as diagnostics.
  Its `yFault` is today's (measured on the same 25 runs); the outputs only
  say which group alarmed.

**(b) One `yFault` and a validity output per branch.** Today's graph with
`yDurationValid`, a `TrueDelay` of 2700 s on `true`, beside `yWindowValid`,
which then speaks for the counted branch. The host can report a true
`yFault` only because the graph gates the counted branch, which is (c)'s
reading, and `yWindowValid` true implies `yDurationValid` true:
`yWindowValid` is false for at least 3600 s after any start. So the new
output never changes a three-state result. It tells a richer host that the
uncounted part is evaluated and clear.

**(c) Read today's outputs three-valued.** The graph gates only the counted
branch with the window's guard, as today's graph already does, so no block
or connection changes. The host reads a true `yFault` as FAULT whatever
`yWindowValid` says, and a false one as CLEAR only while `yWindowValid` is
true. NO_EVAL then means "not cleared": the branches the host can evaluate
are clear, and the counted branch is not evaluated. It never hides a fault
the graph can establish.

- The output descriptions are records, which the content id does not cover.
  Rewritten, they leave `oce:canon1:96fe2ea5…` and the receipt byte for byte
  as they are, and change the CXF bytes (measured).
- *(c′)* gates the counted branch with all of `yWindowValid` (`guardValid`)
  instead of `guardNoSkip`. It is sound too, and loses alarms: every
  frequency alarm after a NO_EVAL period comes 1800 s later, because the
  persistence restarts when the gate opens. It moves 6 of the 8 replay
  witnesses (after a dropped frame, from 8700 s to 10500 s) and none of
  the 17 scenarios.

**(d) Two rules.** HP-0002 keeps the frequency branch, its persistence and
`yWindowValid`, and loses its outdoor-air input. HP-0009, the next free id,
takes `tooLong`, `mildOat` and `needless` with their own 1800 s persistence
and no window, so it owes no witness folder (W-10). It owes the same 2700 s
start-up bound as (a), loses the union's single persistence as (a) does, and
turns one reference card into two.

**Host results.** F is FAULT, C CLEAR and N NO_EVAL. Today and (c), on
`yFault` and `yWindowValid`; (b) and (c′) read as (c):

| `yFault` | `yWindowValid` | Today | (c) |
|---|---|---|---|
| true | true | F | F |
| false | true | C | C |
| true | false | N | F |
| false | false | N | N |

(b)'s third output never changes the result; `yWindowValid` true with
`yDurationValid` false cannot occur:

| `yFault` | `yWindowValid` | `yDurationValid` | (b) |
|---|---|---|---|
| true | either | either | F |
| false | true | true | C |
| false | false | true | N: the uncounted part is evaluated and clear |
| false | false | false | N |

(a), and (d) read as one rule: each group has a state, and the rule's is
their three-valued `Or`. The uncounted state is F when `yFaultDuration` is
true, C once the start-up bound has passed, N before it. The counted state
is F when `yFaultFrequency` is true, C when `yWindowValid` is true, N
otherwise.

| Uncounted group, then counted group: | F | C | N |
|---|---|---|---|
| F | F | F | F |
| C | F | C | N |
| N | F | N | N |

The bound has always passed while `yWindowValid` is true, so the rule's
result under (a) is (c)'s on `yFault = yFaultDuration ∨ yFaultFrequency`.
What (a) and (d) add is each group's own state: a site sees the uncounted
branches clear from 2700 s after a start, and which group alarmed. Read as
two rules, (d)'s HP-0002 has today's table or (c)'s, and HP-0009 reads F on
a true `yFault`, C on a false one once the start-up bound has passed, and N
before it.

**What each option changes:**

| | (a) | (b) | (c) | (d) |
|---|---|---|---|---|
| HP-0002's blocks | two persistences and an `Or` replace one persistence | + one `TrueDelay` | none | split into two graphs |
| Outputs | + `yFaultDuration`, `yFaultFrequency`, and a start-up flag or a precondition | + `yDurationValid` | descriptions only | HP-0002 loses an input; HP-0009 has two inputs and `yFault` |
| Content id | changes: **Breaking (identity)** | changes: **Breaking (identity)** | unchanged: **Rule behaviour** | HP-0002's changes; HP-0009 is new |
| SCHEMA | a branch verdict among the output kinds, the three-valued `Or`; W-14 lets a replay witness's frames state outputs beyond `yFault` and `yWindowValid` | (c)'s reading, a branch-validity kind, W-14 | the meaning of `yWindowValid` and the soundness condition below | none for HP-0009; HP-0002 as today or as (c) |
| Card | outputs, Detection Logic, preconditions, the deviation on one persistence | outputs, preconditions | output descriptions, preconditions, Detection Logic, Deviations | a new card; HP-0002's narrowed; `related`, the family index, the playbook |
| Registry | regenerated | regenerated | file digests only | one more row |
| Semantic subjects fixture | two or three output rows more | one output row more | two output descriptions | HP-0002 one input row fewer; three rows for HP-0009 |
| Points dictionary | none | none | none | none |
| Binding evidence | re-pin of HP-0002's base request: `c`, `g` and the CXF digest | as (a) | as (a) | not a re-pin: HP-0002's answer loses an input, and HP-0009 adds a request and an answer (140 baseline requests, 162 envelopes) |
| Witnesses | re-blessed, with replays that state the new outputs | re-blessed | two new replay witnesses | HP-0002's re-blessed without the outdoor-air column |
| Engine | no copy of HP-0002 and no receipt of it (checked on the Engine's `development`) | as (a) | as (a) | as (a) |

### The measured cases

Frames every 300 s, outdoor air at −5 °C. The reference has every frame and
the whole history. Every graph, the old one included, reads `yFault` the
same in both cases; the options differ in what the host reports.

| | Case 1: frame 19500 s dropped; a defrost from 20100 s to 24300 s | Case 2: a restart without a snapshot at 50000 s, frames from it; a defrost from 51000 s to 55200 s, seen from 51200 s to 55100 s |
|---|---|---|
| `yFault` of every graph and of the reference | 22800–24000 s | 53900–55100 s |
| `yWindowValid` | false 19800–25200 s | false to 55700 s |
| Old rule, NO_EVAL for the first hour | FAULT 22800–24000 s | NO_EVAL to 53300 s; FAULT 53900–55100 s |
| Today | NO_EVAL 19800–25200 s: 5 alarm frames withheld | NO_EVAL to 55700 s: 5 alarm frames withheld |
| (a) as a rule, (b), (c), (c′) | NO_EVAL 19800–22500 s; FAULT 22800–24000 s; NO_EVAL 24300–25200 s | NO_EVAL to 53600 s; FAULT 53900–55100 s; NO_EVAL 55400–55700 s |
| (a) and (d), uncounted group | FAULT 22800–24000 s, CLEAR before and after it | NO_EVAL to 52400 s, the 2700 s bound; FAULT 53900–55100 s |
| Against the reference | no false alarm and no false clear under any option | the same |

With frames back on the grid after the restart (50000 s, 50100 s,
50400 s, …) the alarm is 53700–54900 s, and the options compare the same way.

Against the old rule every option recovers both alarms. (b), (c) and (c′) keep
a longer NO_EVAL before a clear: 5700 s after a skip and 5700 to 6000 s after
a start at any time but 0, where the old rule had none after a skip and an
hour after a start. (a) and (d) report the uncounted group clear from 2700 s
after a start. In the 17 scenarios, (a), (b), (c) and (c′) report five
first-hour alarms that today and the old rule hold back:
`mild_oat_advances_the_alarm` from 1800 s; `defrost_overlong`,
`oat_exactly_at_the_mild_threshold` and `alarm_clears_when_defrost_ends` from
2700 s instead of 3600 s; and `defrost_released_one_tick_later` at 2700 s,
which neither today nor the old rule reports. The other 12 scenarios and all 8
replay witnesses report the same under (a), (b), (c) and today; (c′) moves 6
witnesses, above.

### Validity of the uncounted branches

**Mild weather.** `needless` is `Defrost_Status ∧ mildOat`. It reads no count,
and its only timing is `persist`. It belongs with `tooLong` in the uncounted
group. The card's deviations already say what it adds at the defaults: a
cycle long enough to persist it has passed `tooLong`'s delay too, so it
brings the alarm 900 s forward and reaches no verdict of its own.

**After a start the delays are lower bounds.** A defrost already running at
a start is timed from the start. Restarts without a snapshot at 50000 s
during a defrost, frames every 300 s, the uncounted group alone, for each
choice of `delayOnInit` on `tooLong` and on `persist` (the bundle's is
true, true):

| Defrost | Reference alarm | true, true | false, false | true, false | false, true |
|---|---|---|---|---|---|
| 47000–52700 s, 3000 s old | 50000–52400 s | none: missed | 50000–52400 s | none | 51800–52400 s |
| 49900–50600 s, 100 s old | none | none | 50000–50300 s: false | none | none |
| 49000–54000 s, 1000 s old | 51800–53900 s | 52700–53900 s: 900 s late | 50000–53900 s: 6 frames false | 52700–53900 s | 51800–53900 s |
| 49900–53000 s, 100 s old | 52700 s | 52700 s | 50000–52700 s: 9 frames false | 52700 s | 51800–52700 s: 3 frames false |
| 49000–51500 s at 10 °C, 1000 s old | 50900–51200 s | none: missed | 50000–51200 s: 3 frames false | 50000–51200 s: 3 frames false | none |

In these cases only true, true never alarms where the reference is clear, and
only false, false never misses, as the blocks imply. The bundle keeps true,
true. Its alarm comes up to the defrost's age at the start late, or not at all
when the defrost ends within 2700 s of the start (1800 s at mild outdoor air).
A false `yFault` from the uncounted group is therefore a clear only from
`tooLong.delayTime + persist.delayTime` = 2700 s after a start, or from the
first frame after a start on which `Defrost_Status` is false. The 2700 s bound
is measured: in the 2000 restart runs the uncounted output never differed from
the reference from 2700 s on.

- Under (b) and (c) `yWindowValid` already covers it: it is false for at
  least 3600 s after any start. The card states the reason; the host
  contract gains no term. No restart case above gives a false clear under
  (c).
- Under (a) and (d) the uncounted output needs the bound itself, as a card
  precondition or an output. Without it the restart cases give 9, 3 and 2
  false-clear frames.

**After a dropped frame a chained delay is a frame late.** A dropped frame on
which `tooLong` would have matured starts `persist` a frame later, so the
alarm comes a frame late: 13200 s instead of 12900 s for a defrost from
10000 s. Under (c) that frame reads NO_EVAL; under (a) and (d) the uncounted
group reads clear. The random runs show 27 such frames with no input change
hidden. The old rule had the same lag.

### Other rules with the same shape

Event blocks occur only in the 11 rules of [the routines](#the-routines). A
scan of today's graphs finds:

- **HP-0002** is the only rule that ORs a counted branch with branches that
  read no count.
- **Seven single-branch rules.** AHU-0004, CHW-0009, FCU-0001, HW-0001,
  PMP-0004, RTU-0001 and TOWER-0003 run the guarded count, with or without a
  persistence, straight to `yFault`; FCU-0001 also gates it with the window's
  full term. Their `yFault` is a lower bound for the same reasons (measured
  above). It is true while `yWindowValid` is false only in the first hour
  after a start at t = 0: CHW-0009's `warmup_four_starts_assert_raw` (1200 to
  3540 s), PMP-0004's `warmup_rate_raw_asserts` (1500 to 3540 s), and the
  float-noise replays of CHW-0009, PMP-0004, RTU-0001 and TOWER-0003 (37, 31,
  4 and 10 frames). After a skip or another start the gated count and the
  restarted persistence keep `yFault` false until `yWindowValid` returns.
- **The three hunting rules, not yet migrated ([#268](https://github.com/jscott3201/open-control-library/issues/268)).**
  HW-0011, VAV-0005 and VFD-0004 AND each counted lane with an amplitude
  lane, a `MovingAverage` of the absolute deviation that the design keeps.
  The amplitude lane needs no register, but it is not a lower bound in its
  first window, where the average divides by elapsed time. Under (c)'s
  reading their graphs must hold `yFault` false while that window fills, an
  `And` with the window's full term that #268 places; after a skip the gated
  count already does. (c)'s reading then equals today's for them. A quiet
  amplitude lane proving a clear while the count is unknown, the mirror of
  HP-0002's case, needs an upper-bound output: not now.

**The soundness condition** (c) rests on, for a rule with `yWindowValid`:
each counted high reaches `yFault` only through the guard's no-skip term;
every other branch is a lower bound at every frame (delays with
`delayOnInit = true`, a count that never exceeds the full history's, so
frame 0 is not counted, and no average over a partial window); and the
blocks between them and `yFault` are monotone.

### Recommendation

**(c), for every rule that has `yWindowValid`.** It recovers both cases of
#282 exactly, with no false alarm and no false clear against the reference,
and with no change of logic, identity or outputs, no change of witness
format and no binding answer that moves. It keeps the reference's single
persistence on the union, which (a) and (d) lose. (b) breaks the identity
for an output that changes no result, and (c′) delays every frequency alarm
after a NO_EVAL period.

One meaning of `yWindowValid` across the library, not HP-0002's alone: a host
reads the flag the same way on every rule, and the seven single-branch rules
already meet the condition (measured). They then report a lower-bound alarm
in the first hour after a start at t = 0, which today waits for the window.

What (c) costs:

- **What a site sees changes.** An alarm during NO_EVAL is reported: on
  HP-0002 an overlong or mild-weather defrost after a skip or a start, and on
  the single-branch rules a first-hour alarm after a start at t = 0.
- **A hidden input change can alarm during NO_EVAL.** A dropped frame that
  hides the end of a defrost lets its delays run on (35 of the 2000 random
  runs with dropped frames at 300 s), as under the old rule and on any rule
  with a `TrueDelay`. Today's contract hides it only on a host at 300 s,
  where every dropped frame is a skip; SCHEMA leaves data quality to the
  host.
- **No branch is named.** The host reports the rule, not which branch
  alarmed. The card already sends all three branches to one service call. If
  sites need the branch, (a)'s variant that keeps today's `yFault` adds it
  later as diagnostics, with an identity break.

### Decisions

The owner's, because they change what a site sees or the card contract of
every rule:

1. Adopt (c): a true `yFault` is a fault whatever `yWindowValid` says, and a
   false one is a clear only while `yWindowValid` is true. #282 proposes
   the duration branch's own output or validity flag, (a) or (b); (c)
   departs from that text.
2. Its scope: every rule with `yWindowValid`, the hunting rules once #268
   meets the soundness condition, or HP-0002 alone.
3. Accept that a dropped frame that hides an input change can raise an alarm
   during NO_EVAL, as the old rule could.
4. Whether sites need to know which branch alarmed. If so, (a) or (d), each
   with an identity break, and (d) with a new rule id and binding answers
   that move.

The lead's, as mechanics:

- the card and SCHEMA wording, and where SCHEMA states the soundness
  condition: a `reader` rule, with the witnesses below as its gated half;
- the replay witnesses that pin a true `yFault` during NO_EVAL, and the
  mutant they kill: the uncounted branches gated by `guardNoSkip`, which is
  equivalent at the bundle's clock;
- the binding re-pin by the four recorded steps, and the fragments: a
  **Rule behaviour:** entry and a migration note for hosts;
- how #268 holds the hunting rules' `yFault` false while their first window
  fills.

### Per-branch build plan

For (c) on every rule, one pull request, because the meaning of a shared
output changes for the whole corpus at once, as AGENTS rule 4 asks of a
SCHEMA change:

1. **The reading, on the eight rules.**
   - SCHEMA: the meaning of `yWindowValid` and the soundness condition.
   - The eight cards and the output records of their graphs: descriptions,
     preconditions, and HP-0002's Detection Logic and Deviations with the
     start-up statement above. The CXF is re-emitted.
   - HP-0002: two replay witnesses, case 1 and a restart during a defrost
     (the 1000 s old case), each stating `yFault` true while `yWindowValid`
     is false, and the mutant that gates the uncounted branches with
     `guardNoSkip`.
   - The registry regenerated, the semantic subjects fixture, the binding
     re-pin of the eight base requests (`c`, `g` and the CXF digest), and
     #282's other review items.
   - It proves: every content id unchanged and every receipt reproduced
     byte for byte; the new witnesses pass and kill the mutant; all 161
     answer bodies byte-identical.
2. **#268** builds the hunting rules to the condition. It is not a step of
   its own.

For (c) on HP-0002 alone, step 1 covers HP-0002, and SCHEMA names the rules
whose flag has this meaning. For (a) or (d), step 1 is SCHEMA and the replay
witness format (W-14) with their fixtures, and step 2 the bundle
change with its identity break; for (d), a binding decision on #282 comes
before the re-pin.

**Argued, not measured,** in this section:

- that the uncounted group is exact from the first frame after a start on
  which `Defrost_Status` is false;
- the single-branch rules' soundness at clocks other than their own;
- the hunting rules, which are not migrated;
- the reach of the random runs: one trace generator; one to three dropped
  frames and restarts, at 300 s and 60 s; no longer gap and no jitter.

## Not verified

These claims are argued, not measured:

- **Slices 12 to 14.** Behaviour through those slices: the guard across a
  re-anchored gap, the event budget, the 8 rules' outcomes, and that slice 14
  lifts the clock condition. The slices do not exist yet; the claims follow
  the audit, the execution profile and engine #1167.
- **Slice 17.** That arrays will let n follow a parameter, so that one graph
  serves several ticks.
- **Candidates (a) and (b).** The OpenModelica-versus-Engine cells.
- **Bands for the other lanes.** The missed and false bands for lanes other
  than PMP-0004 and RTU-0001, and (iii)'s exactness at the tick for those
  lanes. They follow from the arithmetic that the two sweeps confirmed.
- **Host clocks for the other rules.** The host-clock tables, the phase
  sweep and the guards' validity on clocks were measured on PMP-0004 only.
- **What "exact" is measured against.** "Exact to the frame" is against the
  count of the last 60 frames. Against a count by time over (t − W, t], the
  cost was 7 to 22 frames in 1500.
- **The tolerance formulas.** The jitter limits ±Ts/2, ±f/2 and
  ±(Ts − f)/2, and the 2J/Ts share of failing phases, follow from the cell
  argument. The runs confirmed them to ±29 s, and the phase sweep at 11
  phases each for two jitters.
- **Real hosts.** No real host's stamping practice was surveyed. Whether the
  hosts the Library must serve supply `t0 + k·period` is the owner's fact
  (decision 1).
- **The host helper** is filed as engine #1190, not built.
- **The guard matrix's reach.**
  - One scenario per rule.
  - One alignment per gap, and three positions.
  - A reference in which nothing happens during the gap.
  - One pulse per rule for the lost event, on 10 rules.
  - Other alignments, longer real activity during a gap, and gaps on the
    jittered clocks were not run.
- **Drops under (iv) and (i).** That a drop which is not a skip under-reads
  silently when a state falls inside it is argued from the mechanism, not
  run for those designs.
- **The guards in OpenModelica.** Only the strict detector ran there. Hold,
  bounded hold and the persistence term ran only in the Engine; their added
  blocks are Boolean logic, a `Latch`, `LessThreshold` and `TrueDelay`.
- **The OpenModelica version.** Every OpenModelica run used the Engine's
  pinned 1.25.1, which keeps a sample true through the whole event
  iteration; 1.27 fixed it.
  - The counter, the guard and the PMP-0004 burst case act only on a
    sample's rise, through `Sampler` and `UnitDelay`, so they are not
    expected to change.
  - The rejected `TriggeredMovingMean` pilots (19 of 25 frames different)
    are driven by `SampleTrigger`, and rest on 1.25.1's behaviour.
  - None was rerun on 1.27.2 or later, where the Engine is moving
    (engine #1187).
- **The hunting rules in OpenModelica.** They ran only in the Engine.
- **The band between the two tolerances.** That a frame in it never hides a
  skip rests on one probe and the argument above.
- **The cause of the two (iv) episodes** with no reference alarm.
- **The mutant mapping.** The existing mutants' new forms were not run.
  PMP-0004's `count_running_samples` maps onto `SampleTrigger`, whose
  event-iteration semantics change with slice 13 and the pin advance.
  - *Erratum (2026-12-18, #267).* Now run for the four 60 s rules; every
    new form is caught by the re-blessed vectors.
  - *Erratum (2026-12-18, #267).* And for HP-0002 and HW-0001: every new
    form is caught. HP-0002's one-stage-extra register needs a new
    zero-margin scenario, as the table above predicts.
- **Sizes.** 23 of the 50 mutants' sizes are estimates at their graph's
  size. The register mutants' 3.7 MB is an estimate.
- **The diagnostic.** The proposed Engine diagnostic, and what it would
  give a host.
- **Decision 4's enable input and reset counter.** Argued from the CDL
  sources.
- **The guard's delays with `delayOnInit = true`.** The start-up behaviour
  of that form, raised before step 4 of the build plan, was not run.
  - *Erratum (2026-12-18, #266).* Now measured; see
    [before step 4](#build-plan). The library keeps `false`.
- **The G36 attributions.** AHU-0004's clause, and the statement that
  Addendum u to G36-2018 and Addendum p to G36-2021 keep the sliding hour,
  were read from licensed text that this repository cannot hold.
- **The binary.** Every Engine run used a prebuilt `oce` 0.12.0 at
  `7be709bc`, not one built at `ENGINE_PIN`. It reproduces all 11 committed
  receipts byte for byte.
  - *Erratum (2026-12-18, #282).* The runs of
    [per-branch validity](#per-branch-validity) used `oce` 0.12.0 built at
    `ENGINE_PIN` (`2fc24871`); what they argue rather than measure is listed
    at the end of that section.

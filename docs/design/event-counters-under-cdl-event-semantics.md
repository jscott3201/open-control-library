# Event counters under CDL event semantics

[Issue #260](https://github.com/jscott3201/open-control-library/issues/260).
The Engine's [CDL semantics audit](https://github.com/jscott3201/open-control-engine/blob/development/docs/design/cdl-semantics-audit.md)
ruled that this redesign lands before Engine slice 13, event iteration. Its
order A puts slice 12, block-wise hold, first. This note proposes; it changes
no bundle, card, vector or tool.

## Decision in brief

Count events with a free-running `Integers.OnCounter`. Take the window as the
count now minus the count n samples ago. A `Discrete.Sampler` and n chained
`Discrete.UnitDelay` blocks share one sample period Ts, with W = n·Ts.
Compare the difference as an Integer. Every block is an existing CDL
elementary block. The count is exact on the Ts grid in OpenModelica. In the
Engine it is exact today at every frame period that divides Ts, and stays so
through slices 12 and 13. From slice 14 it holds at any frame period. It
never extrapolates.

## The routines

A scan of all 663 `.oce` files at `74c4e93` checked 137 fault graphs, 499
fault mutants, the routines and their mutants, and the binding subjects. It
confirms the audit's list.

- Event blocks occur only in these 11 rules: 13 lanes in 60 documents.
- Every lane runs `Change`/`Edge` → `BooleanToInteger` → `IntegerToReal` →
  `MovingAverage(W)` → `MultiplyByParameter(k = W/tick)` →
  `GreaterThreshold`.
- Nothing was missed and nothing was wrongly included.

| Rule | Event | W (s) | k | Count > | Persist (s) | Vector clock | Source (count per window) |
|---|---|---|---|---|---|---|---|
| [AHU-0004](../../faults/ahu/AHU-0004/card.md) | `Integers.Change` | 3600 | 12 | 7 | 3600 | 300 s | G36-2018 §5.16.14, FC#4. ΔOS counts changes in the previous 60 min, a moving window; Addendum u to G36-2018 and Addendum p to G36-2021 keep it. |
| [CHW-0009](../../faults/chw/CHW-0009/card.md) | `Edge` | 3600 | 60 | 3 | none | 60 s | PNNL-29078 §10.1, starts |
| [FCU-0001](../../faults/fcu/FCU-0001/card.md) | `Integers.Change` | 3600 | 20 | 7 | 3600, window gate | 180 s | "G36 §5.22.6 FC#1": edition unverified, see the questions. ΔOS MAX comes from G36-2018 §5.16.14. |
| [HP-0002](../../faults/hp/HP-0002/card.md) | `Edge` | 3600 | 12 | 4 | 1800 | 300 s | HVAC FDD Reference v1.0 HP-0002, defrosts per hour |
| [HW-0001](../../faults/hw/HW-0001/card.md) | `Edge` | 3600 | 12 | 4 | 900 | 300 s | HVAC FDD Reference v1.0 HW-0001, starts per hour |
| [HW-0011](../../faults/hw/HW-0011/card.md) | 2 × `Change(Greater(u, MovingAverage(u)))` | 1800 | 30 | 6 | 300 | 60 s | NIST 2013, oscillations per window |
| [PMP-0004](../../faults/pmp/PMP-0004/card.md) | `Edge` | 3600 | 60 | 4 | none | 60 s | DOE/HI sourcebook, repeated starts |
| [RTU-0001](../../faults/rtu/RTU-0001/card.md) | `Edge` | 3600 | 60 | 6 | 900 | 60 s | HVAC FDD Reference v1.0 RTU-0001, starts per hour |
| [TOWER-0003](../../faults/tower/TOWER-0003/card.md) | `Edge` | 3600 | 60 | 5 | 900 | 60 s | DOE/PNNL O&M guide §9.5.6, starts per hour |
| [VAV-0005](../../faults/vav/VAV-0005/card.md) | `Change(Greater(u, MovingAverage(u)))` | 1800 | 30 | 10 | 900 | 60 s | HVAC FDD Reference v1.0 VAV-0005, reversals per window |
| [VFD-0004](../../faults/vfd/VFD-0004/card.md) | 2 × `Change(Greater(u, MovingAverage(u)))` | 900 | 15 | 6 | 300 | 60 s | NIST 2013, oscillations per window |

Every source counts events in a trailing window; none defines a duration.
The corpus has no `Integrator`, `Timer`, `TimerAccumulating`, `Latch` or
`Toggle`.

**Other tick-coupled idioms.** These are coupled to a sample period, not a
pulse, so slices 12 and 13 leave them alone when frames land on their grid:

- `UnitDelay` and `Sampler` in AHU-0023 and AHU-0024, SYS-0009, SYS-0010,
  VAV-0007 to VAV-0009, HW-0006, HW-0008, CHW-0002 and CHW-0003. The SYS-0010
  and VAV cards require the sample period to equal the host tick.
- The hunting rules' crossings compare a continuous signal with its moving
  mean. The Engine sees a crossing between frames only at the next frame, and
  `ZERO-CROSSING` is deferred past 1.0.
- The cards' `MovingAverage` tick bands, such as 57.15 s from a 64-slot ring,
  predate the current history sizing.

## What CDL computes

OpenModelica 1.25.1 ran AHU-0004's counting path on four input traces. The
image is the Engine's pinned image
`openmodelica/openmodelica@sha256:79ddca5f56265f2b5811140589eccd809f7522ec5c553ae631ef606eeb8f9864`,
with the solver settings of the Engine's `tools/openmodelica-event-reference`.
The libraries were Modelica Buildings `eccb40b3` and MSL `7a4bf7de`. The CDL
classes used are byte-identical to the Engine's vendored `a131864e`. Two
unrelated example models that 1.25.1 cannot parse were masked.

The four traces:
- eight changes 300 s apart;
- eight changes 60 s apart;
- the same two traces moved 1 ms earlier.

The `MovingAverage` output is 0 in every one of the 166 output rows of all
four runs, and the threshold is never crossed. A `Change` lasts no time, so
the shipped counter never trips under CDL. Slice 13 gives the Engine that
value.

Today's Engine holds the pulse for one frame and gives a number that depends
on the frame period. On the 300 s trace at 300 s frames, `k = 12` reaches
10.67 in the first hour and is above 7 on 11 of 25 frames. At 60 s frames,
the same graph peaks at 2.13 and never trips.

## Candidates

| | (a) Count − delayed copy | (b) Tumbling window | (c) Sampled sliding count | (d) Duration |
|---|---|---|---|---|
| Blocks | `OnCounter`, `UnitDelay(W)`, `Subtract`. CDL has no continuous delay. | `Sampler(W)` − `UnitDelay(W)` on the counter, or `OnCounter` reset by `SampleTrigger` read through `Pre` | `OnCounter`, `Sampler(Ts)`, n × `UnitDelay(Ts)`, `Subtract`, `RealToInteger`, `Integers.GreaterThreshold` | `TimerAccumulating` reset per window |
| Window | W to 2W, depending on phase | Fixed blocks of W; a burst across a boundary is split | Exactly W, ending at the latest grid instant | Time, not events |
| Start-up | Changes since start | Partial first block | Changes since start, a lower bound | Partial |
| Several events in a frame | One per frame per input, as the host samples it | Same | Same | n/a |
| Memory | 2 values | 2 values | n + 2 values | 2 values |
| OpenModelica vs Engine today | Agree | Sampler form agrees. The reset form is a frame late through `Pre` (`EVT-ITERATE`). | Agree; measured below | `TimerAccumulating.u` holds a continuous input |
| Slices 12 and 13 | Unchanged | Reset form changes at 13 | Unchanged | Changes at 12 |
| Source fit | Fails "previous 60 min" | Fails "moving window" and moves the persist meaning | Meets it at Ts resolution | No source counts time |

Three variants of (c) were rejected:

- **`TriggeredMovingMean`.** One form recovers the count n samples back from
  two triggered means, (n+1)·mean(n+1) − n·mean(n). Another averages the
  per-sample increments. Both extrapolate during warm-up. In today's Engine,
  neither samples at frames equal to Ts: a data input that a pulse reaches
  keeps the rising edge (the execution profile's fallback rule), and a
  `SampleTrigger` true on every frame never rises. Against OpenModelica:
  - at 300 s frames, 19 of 25 frames differ;
  - at 60 s frames, the Engine also drops the start sample at t = 0, and 20
    and 25 of 121 frames differ.
- **A pulse stretched by `TrueFalseHold` into `MovingAverage`.** It depends on
  internal time events (slice 14), merges changes closer than the hold, and
  keeps the warm-up divisor.
- **`MovingAverage` of held per-sample increments.** It is a continuous block
  (slice 12), gives fractional counts between grid instants and extrapolates
  during warm-up.

## Recommended counter

```
event → OnCounter(trigger; reset = Constant(false)) → IntegerToReal
      → Sampler(Ts) ─────────────────────────────┐
      → UnitDelay(Ts) → … → UnitDelay(Ts)  [n] ──┴→ Subtract → RealToInteger
      → Integers.GreaterThreshold(t = limit) → (persist as today)
```

- **Window.** The output on [k·Ts, (k+1)·Ts) is the number of events in
  ((k − n)·Ts, k·Ts].
  - A burst spanning at most W − Ts is always counted whole.
  - A burst spanning between W − Ts and W is counted whole or split,
    depending on phase.
  - An event enters the count at the next grid instant, at most Ts late, and
    leaves exactly W after that instant.
- **Plan.**

  | W | Ts | n | Ambiguity band |
  |---|---|---|---|
  | 3600 s | 300 s | 12 | 8.3% of W |
  | 1800 s | 120 s | 15 | 6.7% |
  | 900 s | 60 s | 15 | 6.7% |

  Every Ts is a multiple of 60 s.
- **Start-up.** Each `UnitDelay` starts at 0, so the first window counts
  events since start. It never extrapolates, so a true verdict in the first
  window is real.
- **Frame 0.** `OnCounter` does not count a pulse or level already true at
  initialisation, in either OpenModelica or the Engine (execution profile,
  frame 0). The `pre_u_start` and `initial_*` card parameters therefore no
  longer reach the verdict.
- **Host contract until slice 14.** Ts must be a whole multiple of the frame
  period, with frames at every k·Ts. A frame that spans several sample
  instants shifts the register only once. This was measured: with Ts = 60 s,
  22 of the 44 scenarios run at 300 s and 180 s clocks fail. Slice 14
  evaluates each instant at its own time, after which any frame period
  works.
- **Hunting rules.** Sample both comparator inputs on a 60 s grid before the
  `Greater`. The crossing then happens at a sample instant, never between
  frames.
- **Memory.** n + 1 Reals, one Integer and the sample indices. The Engine's
  `OnCounter` is `i64`, and the Real difference stays exact to 2^53 events.
- **Arrays.** CDL accepts the register as `UnitDelay del[n]`. The pilot uses
  that form. The Library writes n blocks, because SCHEMA G-12 and the Engine
  refuse instance arrays until `ARRAY-STRUCT` (slice 17).

**Evidence (prototype, OpenModelica as above, prebuilt `oce` 0.12.0).** The
prebuilt `oce` reproduces all 11 committed receipts.

- **Two frame periods.** The counter gives the same values at 300 s and
  60 s frames at every 300 s instant: 1 to 8 from 600 s to 2700 s, high from
  2700 s to 3900 s, and 7 at 4200 s.
- **Consecutive changes.** Changes on consecutive 60 s frames count
  separately.
- **OpenModelica.** The reference is the 1 ms-earlier trace, which matches
  the Engine's order at an instant (`DVG-000013`). Without the shift,
  OpenModelica counts a change on a sample instant at the next sample. The
  Engine matches it on:
  - the count;
  - the window count;
  - the Integer verdict;
  - a 7.5 Real threshold.

  This held in all three replays: 25 frames at 300 s, then 121 and 121 frames
  at 60 s. The Real `> 7` disagrees only at exact equality after a fall,
  where OpenModelica holds the relation: 1 frame at 300 s and 5 at 60 s. The
  Integer comparison avoids it.
- **Hunting rules (Engine only).** On a 4 min square wave, a sampled 15 ×
  60 s counter gives identical counts at 20, 30 and 60 s frames while the
  signal swings.
  - Once the signal settles on its own mean, the frame periods differ. Today
    `MovingAverage` puts a step into the interval before the frame, which
    slice 12 replaces.
  - A tie between a signal and its mean stays sensitive to rounding (question
    5).

## Migration

All 11 graphs were rewritten in scratch on this plan and replayed against
their committed vectors, with mutants removed. 18 of 148 scenarios change
verdict at some instant. 12 of them pin the first-window extrapolation;
their cards call it an artefact and require NO_EVAL. The other 6 are onsets
or clears that move by at most Ts at 60 s clocks.

| Rule | New counter | Scenarios that change (measured) | Mutants |
|---|---|---|---|
| AHU-0004 | 300 s × 12, > 7 | 1/10: `sustained_thrash` alarms at 6000 s, not 3900 s, because the warm-up pace is gone | 2: limit → 6; persistence unchanged |
| CHW-0009 | 300 s × 12, > 3 | 2/12: warm-up raw; chatter onset +60 s | 3: count stops, limit − 1, fewer stages |
| FCU-0001 | 300 s × 12, > 7; keep `yWindowFull` | 0/9; the 180 s clock must move to 60 s or 300 s | 5: `oldest_interval_omitted` → 11 stages; window-gate pair kept; limit − 1; delay unchanged |
| HP-0002 | 300 s × 12, > 4 | 0/14 | 4: count completions, limit − 1; two delays unchanged |
| HW-0001 | 300 s × 12, > 4 | 1/11: warm-up | 4: count stops, limit − 1, fewer stages; delay unchanged |
| HW-0011 | 2 × (120 s × 15, > 6), sampled comparators | 3/25: all warm-up | 12: undercount → n − 1; short crossing window → fewer stages; the rest unchanged |
| PMP-0004 | 300 s × 12, > 4 | 3/13: warm-up; two onsets +60 to 120 s | 3: `count_running_samples` → `And(status, SampleTrigger(Ts))`; limit − 1; fewer stages |
| RTU-0001 | 300 s × 12, > 6 | 4/10: warm-up; three onsets or clears +60 to 180 s | 4: count stops, limit − 1, fewer stages; delay unchanged |
| TOWER-0003 | 300 s × 12, > 5 | 1/10: warm-up | 3: count stops, limit − 1; delay unchanged |
| VAV-0005 | 120 s × 15, > 10, sampled comparators | 2/15: both warm-up | 6: limit − 1, fewer stages; the rest unchanged |
| VFD-0004 | 2 × (60 s × 15, > 6), sampled comparators | 1/19: warm-up | 4: limits − 1; the rest unchanged |

Changes that apply to every rule:

- **Identities.** All 60 documents change bytes and `verified.content_id`, so
  this is one **Breaking (identity)** fragment with a migration note.
- **Cards.**
  - `count_scale` and the tick constraints retire, and `sample_period` and
    `stages` replace them.
  - The warm-up and NO_EVAL sections become a lower-bound statement.
  - FCU-0001's deviation, that `OnCounter` forces a tumbling count, becomes
    false.
- **Verdicts.** No steady-state verdict changes.

## Acceptance evidence for the migration

1. Each rule's vectors are re-blessed at a clock that divides its Ts, and every mutant is killed.
2. **The same verdict at a second frame period.** A witness under
   `evidence/<rule>/` replays the same scenarios at a second divisor of Ts,
   such as 60 s for 300 s clocks or 30 s for 60 s clocks. The precedent is
   AHU-0004's `history-30s.json`. Expectations must agree at every shared
   instant.
3. **Added scenarios.**
   - changes on consecutive frames;
   - a change on a sample instant;
   - a start in a non-default state, with no count at t = 0;
   - bursts spanning W − Ts and W;
   - a long run with no reset.
4. **OpenModelica.** The pinned image runs each lane on two scenarios with
   the 1 ms-earlier convention. The Integer verdict must be equal at every
   frame. The pilot and rows are committed; the run is by hand, not in the
   gate.
5. **Engine slices.** When slices 12 and 13 land, no receipt of these 11
   rules may change.

## Engine gap

No gap for this design: every block exists and is authorable. Three limits
remain.

- Off-grid frames work only from slice 14.
- The register is written out longhand until slice 17 adds arrays.
- CDL cannot express a continuous-time sliding event count from elementary
  blocks, because it has no transport delay. A grid-exact count is the most
  it can express. This is an upstream observation, not an Engine defect.

## Questions for the owner

1. **Ts and n.** Recommend 300 s × 12, 120 s × 15 and 60 s × 15. With 60 s
   everywhere (n = 60, 30, 15), the 60 s clocks lose all 6 latency changes.
   That needs frames that divide 60 s until slice 14, and 60-stage registers
   copied into every mutant.
2. **First window.** Recommend retiring the NO_EVAL-first-window precondition
   and keeping FCU-0001's `yWindowFull`, which then means "the count covers a
   full window".
3. **Second-period evidence.** Recommend `evidence/<rule>/` witnesses over a
   SCHEMA change for a second clock.
4. **FCU-0001's clause.** The card cites "§5.22.6 FC#1" with no edition. No
   fan coil section exists in G36-2018 or in the G36-2018 and G36-2021
   addenda read for this note. Recommend that the card cite the edition that
   has it, or drop the clause and keep G36-2018 §5.16.14.
5. **Hunting deadband.** Sampling makes crossings frame-independent, but a
   signal resting on its mean still chatters. Recommend a separate issue to
   add a band through `Reals.Hysteresis` on u − mean, which changes the
   rules' meaning.
6. **Upstream.** Recommend not asking OBC for a windowed-count block now.
   Revisit G-12 for `UnitDelay del[n]` when slice 17 lands.

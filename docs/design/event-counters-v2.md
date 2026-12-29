# Event counters v2: a ring of age timers and a continuity input

[Issue #285](https://github.com/jscott3201/open-control-library/issues/285) is the contract. Part of
[#260](https://github.com/jscott3201/open-control-library/issues/260); it replaces the mechanism
designed on [#282](https://github.com/jscott3201/open-control-library/issues/282). The Engine side
is [engine #1239](https://github.com/jscott3201/open-control-engine/issues/1239).

**Status: reviewed on 2026-12-24, accepted with changes, and amended.** The [independent
review](https://github.com/jscott3201/open-control-library/pull/286#issuecomment-8045547513) tried
to break the counter and could not. Its ten findings, and the
[correction](https://github.com/jscott3201/open-control-library/pull/286#issuecomment-8045752208) of
the same day, are worked into this text. On 2026-12-27 CHW-0009 and PMP-0004 got a [window of
3200 s](#the-window-of-chw-0009-and-pmp-0004).

This note specifies the counter and the continuity input, states what each output guarantees, and
records the measurements behind it. It changes no bundle, card, vector or tool; the [build
plan](#build-plan) does, in PR-sized steps. The [earlier
note](event-counters-under-cdl-event-semantics.md) stays as history.

Each claim is marked **measured**, **argued**, or **review** where only the independent review
measured it. The ring alone was measured on `oce` 0.12.0 (`2fc24871`). Everything that uses the
continuity input was measured again on `oce` 0.13.0 (`00ee4ddd`), the pin of that time, with the
flag computed by that commit's `oce-cadence` crate. Scratch graphs and harnesses are not committed;
the writer step commits its own evidence.

**Terms.** A *reading* is a value of an input with the time at which the host took it. A *frame* is
one execution of the graph; it uses the newest reading of each input. A *gap* is the time between
two readings of one input that frames used, one after the other. An *event* is a start or a change
that a frame shows.

## Decisions this note builds on

The owner ruled on 2026-12-18 (#285):

1. **The counter is a ring of N+1 resettable age timers in elementary CDL blocks.** Each event
   restarts the timer of the next slot. The count is the number of used slots whose age is still
   inside the window. It has no sample period, no tick band and no register, and the window and the
   alarm delay can be tuned again.
2. **Gap knowledge comes from outside the graph.** A host supplies a Boolean continuity input. It
   resets the counter and gates persistence, and validity is chained delays on it. This replaces the
   civil-time guard and the host-period parameter.

The owner [ruled again on
2026-12-24](https://github.com/jscott3201/open-control-library/issues/285#issuecomment-8045547922):

3. **A counter rule accepts a short gap.** The continuity input is false when a gap is longer than
   the rule's [longest gap](#the-longest-gap), which the card states. A shorter gap does not reset
   the rule. This replaces "false after a missed poll" in decision 2. A lapsed subscription, a
   restore after a gap and a re-anchor still make the input false.

Carried over from #282 unchanged: explicit `yFault` and `yClear`, with
`yClear = And(Not(yFault), valid)`; one fault output per rule; HP-0002's `tooLong` and `persist`
gated; the soundness and exactness [conditions](#conditions), restated for v2; and no
backward-compatibility cost before 1.0.

Two lessons from the superseded design work, both kept here:

- **Chain the validity delays on the conjunction of "window full" and "no gap".** Chaining the held
  delay on a no-gap delay alone gave false clears after a start at t = 0. In v2 one signal is both:
  `TrueDelay(W, delayOnInit = true)` on the continuity input is false at the first frame, and true
  only once the window has filled since the start or since the last false.
- **Gate HP-0002's uncounted delays with the raw continuity input, not a held copy.** A hold made
  the duration alarms a frame late.

## The design in brief

- **The ring.** An `OnCounter` counts events. The count modulo N_max + 1 picks the slot each event
  restarts: a `TimerAccumulating` with `u = true` and threshold W. A slot's `passed` says that its
  event has left the window. The slots that are used and not passed are summed, and the sum is
  compared with the limit N, which a site can set up to N_max.
- **The continuity input.** `Observation_Continuity`, one flag for one rule on one piece of
  equipment. False resets the counter, so every slot reads unused. It also restarts persistence, and
  HP-0002's duration delay with it. Validity is `TrueDelay(P, true)` on `TrueDelay(W, true)` of the
  input, and the limit must fit the ring.
- **The longest gap.** Each card states it: 128 to 225 s for the eight rules. It leaves two readings
  in each state at one event above the limit. The host computes the flag from it with the Engine's
  tracker.
- **Exact.** The count equals the number of events the frames show in the trailing window, on every
  frame. **Measured:** 0 mismatches on 7,982,254 frames of the ring alone and 12,435,951 frames of
  the eight rules. **Review:** 0 on 610,000 frames, and 0 on 27,000 lane frames in OpenModelica.
- **Sound.** A count over the limit means more than N real events in the window widened by one gap
  and the age of the reading.
  **Measured:** 0 exceptions on 11,210,113 frames.
- **Safe on a slow host.** A host that reads its points too slowly gets NO_EVAL, not clear.
- **Cost.** 78 to 87 blocks for the six start rules, 95 and 96 for the two change rules. Three rules
  need faster polls and frames than the 300 s they are commissioned at today.

## The counter

### Blocks and wiring

The writer emits one ring per counting lane. Below, `<p>` is the lane's prefix, `ev` the event port
and `C` the continuity input.

```
start lane:  ev = the status input (a level; OnCounter counts its rising edges)
change lane: ev = Integers.Change(u).y (a pulse; every frame on which the value differs counts)

C → Not = <p>Gap ──────────────────────────────► <p>Count.reset        (OnCounter, y_start = 0)
ev ────────────────────────────────────────────► <p>Count.trigger
<p>Count → IntegerToReal → Modulo(u2 = Constant(N_max + 1)) → RealToInteger = <p>Slot

for each slot i = 0 … N_max:
  <p>Slot == Constant(i)            (Integers.Equal)            = <p>iSelected
  ev and <p>iSelected               (Logical.And)               = <p>iHit
  TimerAccumulating(t = W, u = Constant(true), reset = <p>iHit) = <p>iAge

tunable limit (N ≤ N_max), the form of the eight rules:
  <p>iYoung = Nor(<p>iAge.passed, <p>Count < u_i)    u_i = i for i ≥ 1, N_max + 1 for slot 0
  <p>Sum    = MultiSum(BooleanToInteger(<p>iYoung) …)                  = yCount
  <p>High   = Integers.Greater(<p>Sum, <p>Limit)     <p>Limit = Integers.Sources.Constant(N)
  limitOk   = Integers.LessEqualThreshold(t = N_max)(<p>Limit)         ANDed into validity
fixed limit (N = N_max), for a lane whose limit is not a site's to set:
  <p>High = (<p>Count ≥ N + 1) and not MultiOr(<p>0Age.passed … <p>NAge.passed)
```

| Form | Shared blocks | Per slot | Total |
|---|---|---|---|
| Tunable | `Not` (gap), `OnCounter`, `IntegerToReal`, `Reals.Sources.Constant(N_max+1)`, `Modulo`, `RealToInteger`, `Logical.Sources.Constant(true)`, `MultiSum`, `Integers.Greater` | `Integers.Sources.Constant(i)`, `Integers.Equal`, `And`, `TimerAccumulating`, `Integers.LessThreshold`, `Nor`, `BooleanToInteger` | 7(N_max + 1) + 9, and 3 for the guard: the limit's `Constant`, `Integers.LessEqualThreshold`, `And` |
| Fixed | the first seven above, `Integers.GreaterEqualThreshold(N+1)`, `MultiOr`, `Not`, `And` | the first four above | 4(N + 1) + 11 |

**The ring's size.** N_max is 8 for the six start rules and 10 for the two change rules. The limit
is a card parameter in all eight today, so the fixed form would take something away from a site.

**The guard on the limit.** The count stops at N_max + 1. A limit above N_max could therefore never
be exceeded, and the rule would read clear for ever. **Measured**, 12 starts an hour, limit 9,
P = 900 s:

| Ring | `yFault` | `yClear` |
|---|---|---|
| N_max = 4, no guard | never | from 4500 s to the end |
| N_max = 9, no guard | from 3900 s to the end | never |
| N_max = 4 or 8, with the guard | never | never: NO_EVAL |

Every block is an existing CDL elementary class. The slots are written out, not as arrays (SCHEMA
G-12 refuses arrays until Engine slice 17).

### One instant: counter, slot, reset, count

Within a frame the wiring fixes the order: `OnCounter`, the slot index, each slot's `Hit`, the
`TimerAccumulating` resets, then the count or `High`. `OnCounter` and the resets feed through. So at
the event's frame the count is the new one, and the restarted slot reads age 0 and `passed = false`.
The graph is acyclic: no output reaches its own `trigger` or `reset`, and no `Pre` is needed.

**Under CDL event semantics (argued; review: confirmed in OpenModelica).**

- At the event instant, `OnCounter`'s `when {trigger, reset}` assigns `y = pre(y) + 1`, or `y_start`
  if `reset` is true. Reset wins.
- The slot index and `Hit` are algebraic in `y` and the event. In the same event iteration, `Hit` of
  the new slot rises from `pre(Hit) = false`, so `TimerAccumulating`'s `when reset` fires there: the
  accumulated time restarts at 0 and `passed` is false.
- The old slot's `Hit` cannot rise. Its selection falls at that instant, and a start lane's status
  was false before the edge.
- Each `when` condition rises at most once per instant and the sorted equations have no loop. The
  result therefore does not depend on how many event iterations the instant takes.

The review ran the ring on OpenModelica 1.28.0-dev.beta.2 with the CDL sources the Engine vendors,
at limit 3 with a 900 s delay. Count and high agreed with the Engine at every frame, events exactly
one window apart and several false frames in a row included.

**In the Engine (read from the source, and measured).** EventSettled-v1's settled-value rule (issue
#800) gives the same result:

- On a start lane the `Hit` cone holds only levels, so `reset` fires on its rising edge.
- On a change lane the cone holds one pulse, so `reset` fires on every frame where the pulse and the
  selection are both true. That includes changes on consecutive frames (case H below).

The slot an event restarts is (count after the event) mod (N_max + 1). The first event after a reset
takes slot 1, and the (N_max + 1)-th takes slot 0. Each event overwrites the slot of the event
N_max + 1 events before it.

### What the count is, and saturation

Let c be the counter: the events counted since the last reset. Let n be how many of them were shown
at frames τ with t − τ inside the window at frame t (next section).

- The slots hold the min(c, N_max + 1) most recent events, one each.
- A slot is used once the counter has assigned it since the reset: c ≥ i for slot i ≥ 1, and
  c ≥ N_max + 1 for slot 0. An unused slot may hold an age from before the reset, and is never read.
- Ages rise with how far back an event was shown. So the young events among the most recent min(c,
  N_max + 1) are the min(n, N_max + 1) most recent: **count = min(n, N_max + 1).**
- **Saturation.** For a limit N ≤ N_max, count > N ⟺ min(n, N_max + 1) > N ⟺ n > N, because
  N_max + 1 > N. With more events in the window the count stays at N_max + 1, and "more than N"
  stays true. The fixed form is the case N = N_max: c ≥ N + 1 and no slot has passed ⟺ n ≥ N + 1.
- `passed` is a latch, so an old slot stays old until it is reused.

**Measured.** Every frame of every run below checks count = min(n, N_max + 1) and `High` = (n > N).

**The output `yCount`** is for diagnosis only. The card says that it stops at N_max + 1, that it
restarts from zero after the input was false, and that it is therefore a floor.

### The window's ends

**Measured, and read from `dwell.rs`.** An event shown at frame τ is counted at frame t when

    t − τ < W − tol(t),   tol(t) = min(1e-9·W + 4·ulp(max(|t|, W)), W/4)

`tol` is the Engine's dwell-expiry tolerance (#883). For W = 3600 s it is 3.6 µs near t = 0 and
about 4.6 µs at epoch-second times.

So the window is **(t − W, t] in the times the frames show**. The event at the new end, shown at
this frame, counts. The event at the old end, shown exactly W earlier, does not. Within the
tolerance the old end is decided as reached.

- An event W after another that left at the same frame reuses its slot, and the count is unchanged
  (case G).
- The card says: *an event leaves the count at the first frame at least W after the frame that
  showed it, within the Engine's dwell tolerance (under 10 µs).*
- OpenModelica has no tolerance band (argued). Within 5 µs of the old end the two can differ, an
  Engine artefact of #883 (see the [table](#inherent-against-artefact)).

### The first frame, and frame 0

- `OnCounter` starts at 0 and every slot starts unused.
- A level already true at the first frame does not fire a CDL `when` at initialisation, in the
  Engine or in OpenModelica. So a status that is on at frame 0 is not a start (case E). Likewise a
  first mode that differs from `Integers.Change.pre_u_start` is not a change (case I).
- The first window is a lower bound: it counts the events since the start and never extrapolates. A
  count over the limit in the first hour is real, so `yFault` may rise then. `yClear` waits W + P.

### Two events between two readings

A frame shows a level. A start, stop and restart between two readings read as one start; a change
and its return read as none (case C). This is inherent to sampled data. N + 1 starts inside W need
2N intervals between the first and the last, and N + 1 changes need N. So a regular clock can alarm
at all only below W/(2N) for starts (450 s for N = 4) and W/N for changes (514 s for N = 7).

Those are the slowest clocks that can *ever* alarm. The [longest gap](#the-longest-gap) is shorter,
and it decides evaluation.

### Ages in floating point

`TimerAccumulating` adds each frame step to its stored age. It does not subtract the reset time from
the frame time, as `TimerAccumulating.mo` does.

- **Argued.** From 4096 s on, every frame time is a whole multiple of 2^-40 s. Every step, and every
  partial sum below 8192 s, then fits in 53 bits. So the stored age equals t − τ bit for bit until
  it passes W.
- **Measured.** At epoch-second times: 0 differences from t − τ in 40 days of 60 s frames, a week of
  10 s frames with ±45 % jitter, and a day of 1 s frames. On clocks that start at 0 with fractional
  frame times: at most 9.1e-13 s after 40 days. `passed` never disagreed with the exact age.

### The Engine classes as they behave

| Class | What the ring relies on |
|---|---|
| `Integers.OnCounter` | Fires when `trigger` or `reset` rises (settled-value rule). `y = y_start` if `reset` is true at that event, else `pre(y) + 1`, so reset wins and holds while high. Feeds through. A level true at the initial frame never fires. Counts in `i64`, wrapping on overflow; 4 state words. |
| `Logical.TimerAccumulating` | With `u` held true: `y` is 0 at the first frame and at a reset frame, and otherwise the previous `y` plus the frame step. A reset sets `passed` to `t <= 0`, which is false. `passed` latches once `y` reaches `t` within the dwell tolerance. Feeds through from `u` and `reset`. |
| `Integers.Change` | A pulse: true when the input differs from the previous frame's (`pre_u_start` at the first frame, default 0). |
| `Reals.Modulo`, `Conversions.RealToInteger` | `u1 − floor(u1/u2)·u2`, then round half away from zero. Exact while the count stays below 2^53 divided by the slot count (argued). |
| `Logical.TrueDelay` (`delayOnInit = true`) | False at the first frame. True once the input has been true for `delayTime` within the dwell tolerance. False at once when the input falls. |
| `And`, `Not`, `Nor`, `MultiOr`, `MultiSum`, `Integers.Equal`, `Integers.Greater`, the thresholds | Algebraic. |

## The continuity input

### Name and meaning

- **Name:** `Observation_Continuity` (label `observation_continuity`), of the class
  `oco:Observation_Continuity` below `oco:SoftwareSignal`. It has no qualifier and no role. A
  qualifier would need a `role` (SCHEMA N-B9), and the `provided` table for host-computed inputs,
  decided on [engine #1273](https://github.com/jscott3201/open-control-engine/issues/1273), refuses
  an input that has one. A value that a host computes gets a named class
  ([decision](https://github.com/jscott3201/open-control-ontology/issues/36), 2026-12-19).
- **The class is not released yet.** [Ontology
  #69](https://github.com/jscott3201/open-control-ontology/issues/69) tracks it. The dictionary
  entry (step 4) and the migration of the rules (step 5) wait until this library pins a `core`
  release that has it.
- **Meaning:** true at a frame when, for each input of this rule, the reading in use is no older
  than the rule's longest gap, and no longer gap ended since the previous frame. False after:
  - a longer gap, whatever its cause;
  - a subscription that lapsed, as far as the host knows;
  - a restore or a restart after downtime;
  - a re-anchor of model time (engine #1167);
  - a frame that the Engine refused and the host did not run again.
- **One flag for one rule on one piece of equipment.** It covers the inputs of that rule instance
  and nothing else. One flag for a whole host would fall whenever any point anywhere was lost, and
  the longest gap differs between rules.
- **A frame that runs on a held value is not an observation.** Only a new reading is.
- **Errors in either direction.** False when nothing was missed costs NO_EVAL and delays alarms; it
  is never unsound. True after a longer gap is the one silent failure.

### The longest gap

**The rule.** Two readings must fall in each state when the equipment runs at one event above the
limit, with equal on and off times:

- **Start lane.** N + 1 starts in W make a cycle of W/(N + 1) and a state of half that. The longest
  gap is **W / (4 (N + 1))**.
- **Change lane.** Each state lasts W/(N + 1). The longest gap is **W / (2 (N + 1))**.

**Why.** A flag that only says "the host kept its own schedule" fails in two ways.

- *A slow host reads clear for a fault that it cannot see.* **Measured** on HW-0001's shape, a
  boiler that starts every 300 s: at 60 s frames the rule alarms from 2400 s. At 900 s frames it
  never alarms and reads clear from 4500 s to the end.
- *One lost poll blanks the rule for W + P.* A 60 s host with one gap of 120 s read NO_EVAL, and a
  host that polls every 120 s by choice was judged. The host with more data got less.

Two readings, not one, leave room for uneven states: each state still gets a reading while the on
time is between 25 % and 75 % of the cycle. The [measurements](#a-plant-around-the-limit) show both
cures.

W is 3200 s in CHW-0009 and PMP-0004 and 3600 s in the other six rules. Values are rounded down to
a whole second.

| Rule | Lane | Limit | Longest gap (s) | A site stays below (s) | Slowest shared poll and frame period that may lose a poll (s) | Commissioned clock (s) |
|---|---|---:|---:|---:|---:|---:|
| CHW-0009 | start | 3 | 200 | 533 | 100 | 60 |
| HP-0002 | start | 4 | 180 | 450 | 90 | **300** |
| HW-0001 | start | 4 | 180 | 450 | 90 | **300** |
| PMP-0004 | start | 4 | 160 | 400 | 80 | 60 |
| TOWER-0003 | start | 5 | 150 | 360 | 75 | 60 |
| RTU-0001 | start | 6 | 128 | 300 | 64 | 60 |
| AHU-0004 | change | 7 | 225 | 514 | 112 | **300** |
| FCU-0001 | change | 7 | 225 | 514 | 112 | 180 |

- **HP-0002, HW-0001 and AHU-0004 are commissioned at 300 s today and need faster polls and
  frames.** The gap runs between readings that frames used, so 30 s polls with 300 s frames still
  leave the input false (**measured**).
- **What a site may change.** It may shorten the gap at any time. It may raise the gap to the
  shortest on time or off time that its equipment enforces, and always below W/(2N) for starts and
  W/N for changes, the fifth column. A longer W or a lower limit does not lengthen the gap.
- **The host computes the gap again when the site changes the limit or the window.** The formula can
  only shorten the card's value: a higher limit gives 112 s at seven starts, and 100 s at eight. In
  CHW-0009 and PMP-0004 it gives 100 s at seven, and they do not take eight. A 60 s host then no
  longer accepts a lost poll, and separate timers need 30 s polls and 30 s frames.
  A longer W or a lower limit leaves the card's value in force. The
  [rules](#what-schema-and-the-dictionaries-need-step-4) for every combination are with the ranges.
- **The gap is card data. It is not in the graph,** and no block checks it.
- **An accepted gap can hide a state that is shorter than the gap,** or date an event one reading
  late. This is the price of accepting a gap. It is measured [below](#the-eight-rules-under-losses).

### How a host computes the flag

The Engine needs no change. The host runs the tracker of `oce-cadence` (engine #1239, merged) with
**one `FrameContinuity` on `MaxGap::reported(start, gap)` for each input** of the rule instance:

1. Before the verdict of a frame, call `sighted` with the time of the reading that this frame uses,
   and only when it is a new reading. That is the time of the reading, not of its arrival and not of
   the frame.
2. Take the verdict, and supply "all of them true" as the flag.
3. Call `accept` when the Engine accepted the frame. If it refused the frame and the host does not
   run it again, report `Refused`: the reading was sighted, and no frame used it.
4. Report what the times do not show: a lapsed subscription, a restore under a running tracker, a
   re-anchor, a clock that lost time. The Engine's [host
   responsibilities](https://github.com/jscott3201/open-control-engine/blob/development/docs/host-responsibilities.md#frame-continuity-is-host-computed)
   list these duties, with one exception here. **Do not report `MissedPoll` for a lost poll**: that
   would reset the rule at every one. Run the frame on the last value; the gap measures the loss.
   Never run it on a default, which could show an event that never happened.

No tracker of the frames is needed. While frames stall, no reading is used, and the next used
reading shows the gap (**measured** on the crate: false after a stall of ten minutes with polls
going on).

The host uses no `Cadence` for this input. **Measured** on the crate's default 60 s cadence: jitter
of 30 % of the period makes 23 % of the frames read false, so a window never fills. Under the
longest gap, jitter of 45 % costs nothing.

**How often to poll and to run a frame**, so that one lost poll does not reset the rule:

- *Each poll is read by its own frame.* One lost poll gives a gap of two periods. So the frame
  period is at most half the longest gap. 60 s is short enough in all eight rules.
- *Polls and frames run on separate timers.* A frame can miss a reading by a moment, and the next
  frame can find a newer one. One lost poll gives a gap of one frame period plus two poll periods.
  So the frame period is at most the longest gap less two poll periods. When frames are faster than
  polls, every reading is used, and the gap is two poll periods.

| Polls / frames, separate timers | Largest gap with one lost poll, argued | Measured on 4,000 schedules with 5 % poll jitter |
|---|---:|---:|
| 60 s / 60 s | 180 s | 184.6 s |
| 60 s / 30 s | 120 s | 125.7 s |
| 30 s / 60 s | 120 s | 121.2 s |
| 30 s / 30 s | 90 s | 92.3 s |

180 s is too long for PMP-0004, RTU-0001 and TOWER-0003, and leaves no margin for HP-0002 and
HW-0001. **These five cards recommend 30 s polls, with frames at most 60 s apart, on such a host.**

The time of the reading matters. A flag from arrival times, together with a tracker of the frames,
read true across a gap of 181.4 s against RTU-0001's 128 s (measured on the crate; review: 179 s).

*Event-driven inputs.* A notification that carries the value is a reading, and so is a successful
re-read. The host reads the input again at least once in each longest gap. **Measured** with 2 % of
notifications lost: NO_EVAL on 100 % of frames with a re-read every 900 s, and on 4.3 % with one
every 120 s.

### What false does

| Element | At a frame with the input false |
|---|---|
| Ring | `OnCounter` resets to 0: every slot reads unused and the count is 0. An event shown at that frame is not counted; its time is anywhere in the unobserved interval. Ages are not touched; they are unread until reused. |
| Persistence, single-branch rules | The ring's `High` is false at that frame, so `persist` restarts. No gate is needed in the reset mode. |
| HP-0002 | `tooLong.u = And(Defrost_Status, C)` and `persist.u = And(anyFault, C)`, with the raw input (lesson 2). Both restart. |
| FCU-0001's window gate | `persist.u = And(High, validWindow)`. The rule's first-hour choice is kept, and it now also drops at a gap. |
| Validity | `validWindow = TrueDelay(W, true)(C)`, `validPersist = TrueDelay(P, true)(validWindow)` (`validWindow` alone when P = 0), and `valid = And(validPersist, limitOk)`. All fall, and `yClear` returns W + P after the first frame with the input true again. |
| `yFault` | False from that frame until a branch holds again: the ring sees more than N new events, for P more where P > 0. |

### Reset, or keep and invalidate

The alternative keeps the history across a gap. It masks only the event shown at the first frame
after the gap and invalidates for W + P. "Recall" is the share of the all-frames host's alarm frames
on which the host with losses also alarms. **Measured**, eight rules × 15 seeds, each at its longest
gap:

| Frames | Reset: recall / NO_EVAL | Keep, `persist` gated | Keep, ungated | `yFault` where the all-frames host is clear: reset / gated / ungated |
|---|---|---|---|---|
| 60 s, 3 % lost | 0.979 / 5.8 % | 0.986 / 5.5 % | 0.989 / 5.4 % | 133 / 133 / 133 |
| 120 s, 3 % lost | 0.393 / 69.7 % | 0.642 / 61.6 % | 0.761 / 57.8 % | 0 / 0 / 0 |
| 60 s, re-anchor after 1 to 3 h, elapsed time paused | 0.906 / 17.0 % | 0.946 / 14.9 % | 0.959 / 14.1 % | **0 / 720 / 1,055** |

**Reset stands** (review). Keep is sound only if the elapsed time across a gap is real elapsed time,
and the re-anchor of engine #1167 pauses it. Reset never reads an age from before the gap. The cure
for a host that loses polls is the longest gap: at 60 s, reset then costs almost nothing. The cure
for the 120 s host is faster polls and frames.

### The first frame after a start, and restarts

- **A fresh start (no state).** The tracker reads true at the first frame when that frame uses a
  reading: nothing was lost before it. The ring starts empty, and `validWindow` has
  `delayOnInit = true`.
- **A restore of saved state.** A new tracker over an engine that holds a frame reads false at its
  first frame. The ring resets, and validity restarts.
- **Measured** at 60 s frames, against the all-frames host. Restarts without state, and gaps of 1 to
  6 h with state kept, gave no wrong frame, with recall 0.961 and 0.890. The same gaps with the
  input held true gave 210 frames of `yFault` where that host was clear and 12,165 of `yClear` where
  it alarmed. On 56 frames real events did not support the count.

## Conditions

*The all-frames host* saw every scheduled frame of the same clock, with the input true throughout.
*The truth by time* is computed from the true event times in continuous time. A reading's *age* is
the time from the reading to the frame that uses it: 0 when each poll is read by its own frame.

### Soundness of `yFault`

**Guaranteed**, when the flag follows the [recipe](#how-a-host-computes-the-flag):

1. Each counted event happened inside the gap before the reading that showed it, and that gap was no
   longer than the longest gap. So a true `High` at frame t means more than N real events in
   **(t − W − gap − age, t]**.
2. A true `yFault` means that `High` held at every frame in [t − P, t] since the last false input.
3. Where no gap was accepted beyond the host's own schedule, a true `yFault` at t means that the
   all-frames host's `yFault` is true at t.

**Measured.** 0 frames against 1 on 11,210,113 frames. 0 frames against 3 on 7,197,971 frames of the
patterns where nothing was lost or every loss made the input false. **Review:** 0 against 3 on
275,991 frames.

### Exactness of `yClear`

**Guaranteed** when every on state and every off state (every mode, on a change lane) lasts at least
the longest gap, and each frame uses a reading of its own time: when `yClear` is true at frame t, at
some moment in [t − P − gap, t] the real count was within the limit. The count may be over the limit
at t itself, for less than P + gap.

**Argued.**

- `valid` at t means the input was true at every frame in (t − W − P, t]. So each state was read at
  least once, and each real event was shown at the first frame at or after it.
- So at every frame the count is at least the real count in (t − W, t]. A frame with `High` false is
  a frame at which the real count is within the limit.
- HP-0002's duration condition can start one gap late and mature one gap late. Its bound is two
  gaps.

**Measured**, states of at least the longest gap, eight rules × 60 runs for each host:

| Each frame uses | Frames | Wrong `yClear` |
|---|---:|---:|
| a reading of its own time (60 s; ±45 % jitter; 3 % lost and no frame run) | 2,567,366 | 0 |
| one timer, 3 % of polls lost, the frame run on the held value | 864,480 | 205 |
| separate timers, 60 or 30 s polls, 60 s frames, 3 % lost | 1,728,960 | 853 |

The wrong frames have one cause (argued). With an older reading, an event can leave the count before
the event that follows it is read. The count dips and persistence starts again, so a wrong clear can
last for up to P after that frame, rounded up to a whole frame. Only 17 of the 205 are held frames
themselves. A host with one timer has this only after a frame that ran on a held value.

**Against the all-frames host.** Where the input was false after every loss, `yClear` was never true
where that host alarmed: 0 of 7,197,971 frames. An accepted gap gives that up for the states it
hides.

**The ranges of the parameters.** `valid` covers W + P. HP-0002's duration and mild-weather
conditions are not counted, and each has a delay of its own or none. **The card's ranges must keep
every uncounted delay at or below W.** Otherwise the all-frames host can alarm while this one reads
clear. **Measured**, HP-0002's shape, a defrost from 1200 s on, limit 1800 s, P = 300 s, input false
at 4860 s:

| W | `yFault` after the gap | `yClear` after the gap |
|---:|---|---|
| 600 s | from 7020 s | **from 5820 to 6960 s**; the all-frames host alarms throughout |
| 1800 s | from 7020 s | never |

### Inherent against artefact

| What limits a result | Inherent to sampled data, or an artefact? | Size |
|---|---|---|
| A state wholly between two readings, or several events merged into one gap | Inherent | At most the longest gap; the rule reads NO_EVAL beyond it |
| An event dated by the frame that shows it | Inherent | Up to one gap and one reading's age at the window's old end |
| The slowest clock that can ever alarm: W/(2N) for starts, W/N for changes | Inherent | 450 s for N = 4 starts; the longest gap is well below it |
| A long gap the host does not flag | Inherent to an input-based contract; the host's responsibility | 210 and 12,165 frames of 326,890 |
| The dwell tolerance at the window's old end | Engine artefact (#883); OpenModelica has none (argued) | Under 5 µs at W = 3600 s |
| Expiries and deadlines read only at frames | Engine artefact until engine #1167 | See [internal time events](#what-the-engines-planned-slices-change-argued) |
| `TimerAccumulating` accumulating steps instead of subtracting the reset time | Engine artefact | 0 at epoch times; at most 9.1e-13 s from t = 0 |
| History and the event at the false frame discarded | Design choice (reset), [measured above](#reset-or-keep-and-invalidate) | W + P of NO_EVAL for each longer gap |
| A level already true at frame 0 is not an event | CDL initialisation, the same in OpenModelica | One event at most |
| The count output stopping at N_max + 1 | Design (ring size) | Never changes "more than N" while N ≤ N_max, which the guard enforces |

## Measurements

CHW-0009 and PMP-0004 ran with W = 3600 s and longest gaps of 225 and 180 s in all of these. Their
window of 3200 s came later. With it PMP-0004 no longer accepts a gap of 180 s, and the scenarios of
both rules are worked out again in step 5.

### Setup

Every v2 graph is scratch, written by a generator, and validates. The graphs of the eight rules have
the form this note specifies: the tunable ring with N_max of 8 or 10, the guard, and `yCount`. Each
replay used `oce replay --mode checked`.

- **The flag.** The pinned `oce-cadence` crate computed it, by the
  [recipe](#how-a-host-computes-the-flag) and with each rule's longest gap. The first draft's
  figures, from a model of a helper that was never built, are gone.
- **Signals near the limit.** On and off runs, and mode changes, at rates from just below to well
  above each limit. Some states last 3 to 90 s. HP-0002 has defrosts of up to 90 min, and outside
  air that steps between −5 and 10 °C, either side of 7 °C.
- **Clocks.** 7 s to 900 s, half from t = 0 and half from 1.8e9 s plus a random phase, with jitter
  of up to ±45 % of the period.
- **Losses.** 3 % of polls, independent of each other; gaps of 1 to 6 h; restarts without state; and
  re-anchors that pause elapsed time.

### The ring alone

- **Coverage** (`oce` 0.12.0). Two lanes × limits 3 to 7 × 14 frame patterns × 20 seeds: 2,800 runs
  and 7,982,254 frames, with 516,859 events seen and 24,259 frames whose input was false. Each run
  was replayed with the fixed limit, with N_max = N, and with N_max = 11.
- **Reference.** The events the frames show, history cleared at a frame whose input is false, and
  the window and tolerance above. It does not depend on what sets the input.
- **Result.** 0 count mismatches and 0 `High` mismatches. The forms never disagreed. The runs of the
  eight rules below check the same count on `ENGINE_PIN`: 0 mismatches on 12,435,951 frames.

Constructed cases, N = 3, run again on `ENGINE_PIN` with N_max = 3 and 8, all 0 mismatches:

| Case | Frames and inputs | Count where it changes (N_max = 3) |
|---|---|---|
| A. Saturation | 60 s frames; a start every 120 s from 600 to 3000 s | 1 at 600 s … 4, high from 960 s; 3 at 6240 s |
| B. The old end | starts at 600, 1200, 1800, 2400 s; frames at 4199.99999, 4199.999999, 4200 s | high from 2400 s; at 4199.99999 s still 4 (short by 1e-5 s); 3 from 4199.999999 s (inside the 3.6 µs tolerance) |
| C. On, off and on between two frames | 60 s frames, status off at 600 s, on at 660 s | one start |
| D. A start on a false frame | input false at 2400 s, where a start shows | 3 → 0 at 2400 s; 1 at 3000 s |
| E. Input false at frame 0, status on at frame 0 | 60 s frames | 0 at frame 0; high from 1500 s |
| F. Input held false for six frames | 60 s frames, starts every 120 s | 3 → 0 at 900 s; next count at 1320 s |
| G. A start every 900 s | each start reuses the slot whose age reaches W at that frame | high from 3600 s, steady |
| H. Changes on four consecutive frames | change lane | 1 … 4, high from 780 s |
| I. First mode differs from `pre_u_start` | change lane | 0 at frame 0 |
| J. Epoch clock, a frame one unit (2.4e-7 s) before W | t0 = 1.8e9 s | the start is out at that frame (inside the tolerance) |

A deadband crossing feeds the ring the same way. On `Hysteresis(uLow = -1, uHigh = 1)` →
`Logical.Change` with N = 10 and W = 1800 s: 47,050 frames, 9,350 crossings, 0 mismatches.

### A plant around the limit

A simulated plant whose rate wanders between 1.5 and 10 starts an hour, or 2 and 12 changes, with on
and off times between 35 % and 65 % of the cycle. 20 runs of 4 days for each row. "Found" is the
share of frames with a real alarm on which the rule alarms. Only alarms that have lasted 30 minutes
count, so a short lag is no error. The review's figures come from its own plant and its own model of
the rule.

HW-0001's shape, limit 4, P = 900 s:

| Host | NO_EVAL | Found | Clear in a real alarm | Review: NO_EVAL, found, clear |
|---|---:|---:|---:|---|
| 60 s, nothing lost | 1.1 % | 100 % | 0 of 115,220 | 1.2 %, 100 %, 2 of 115,200 |
| 60 s, 3 % lost, input false after every loss | 83.9 % | 21 % | 0 of 111,725 | 84.1 %, 21 %, 1 of 111,766 |
| 60 s, 3 % lost, longest gap 180 s | 1.2 % | 99.9 % | 0 of 111,743 | not run |
| 60 s, 3 % lost, longest gap 150 s | 6.3 % | 96 % | 0 of 111,743 | 6.6 %, 95 %, 4 of 111,766 |
| 180 s, nothing lost | 1.1 % | 99.6 % | 77 of 38,420 | not run |
| 300 s, nothing lost, input true | 1.3 % | 28 % | **8,510 of 23,060** | 1.4 %, 26 %, 9,016 of 23,040 |
| 900 s, nothing lost, input true | 1.3 % | 0 % | **4,229 of 7,700** | 1.6 %, 0 %, 4,053 of 7,680 |
| 300 s or 900 s, longest gap 180 s | 100 % | 0 % | 0 | 100 %, 0 %, 0 (900 s, gap 150 s) |

The two agree. The review measured a gap of 150 s; this rule's is 180 s.

The change lane at limit 7 with the input true, two modes that alternate: 0.01 % of the frames with
a real alarm read clear at 225 s, 4 to 6 % at 300 s and 29 to 31 % at 450 s. The review's plant gave
1.1 %, 8.0 % and 29.5 %. With five modes in turn the shares are 0 %, 0.2 % and 3.8 %. In every plant
the step comes above the longest gap.

All eight rules at their own longest gap, 3 % of polls lost, NO_EVAL / found:

| Rule | Longest gap (s) | 60 s, each poll read by its own frame | 60 s polls and 60 s frames, separate timers | 30 s polls and 60 s frames, separate timers |
|---|---:|---:|---:|---:|
| CHW-0009 | 225 | 0.8 % / 100 % | 0.6 % / 100 % | 0.6 % / 100 % |
| HP-0002 | 180 | 1.4 % / 99.8 % | 6.0 % / 95.3 % | 1.4 % / 100 % |
| HW-0001 | 180 | 1.2 % / 99.9 % | 3.8 % / 97.7 % | 1.1 % / 100 % |
| PMP-0004 | 180 | 0.8 % / 100 % | 3.4 % / 98.0 % | 0.8 % / 100 % |
| TOWER-0003 | 150 | 6.1 % / 96.0 % | 7.8 % / 95.8 % | 1.3 % / 100 % |
| RTU-0001 | 128 | 7.8 % / 93.1 % | 8.7 % / 95.3 % | 1.5 % / 99.7 % |
| AHU-0004 | 225 | 2.7 % / 99.0 % | 2.5 % / 99.5 % | 2.0 % / 100 % |
| FCU-0001 | 225 | 2.8 % / 99.6 % | 2.4 % / 100 % | 2.1 % / 99.9 % |

Clear in a real alarm: 0 of 894,091 frames with own frames, 113 of 921,760 and 90 of 921,760 with
separate timers.

### The eight rules under losses

The signals near the limit, 31 frame patterns × 8 rules × 30 seeds (fewer at 7 and 15 s): 12,435,951
frames of 30 h runs. Each run is compared with the all-frames host of the same clock. Today's eight
graphs ran on the same patterns and are compared with themselves on the all-frames host, read the
three-state way (FAULT = `yFault`; CLEAR = not `yFault` and `yWindowValid`).

| Frames | v2 frames | v2 FAULT, all-frames clear | v2 CLEAR, all-frames alarm | v2 NO_EVAL | Today FAULT, all-frames clear | Today CLEAR, all-frames alarm | Today NO_EVAL |
|---|---:|---:|---:|---:|---:|---:|---:|
| 60 s | 432,240 | 0 | 0 | 4.4 % | 0 | 0 | 4.0 % |
| 97 s | 267,360 | 0 | 0 | 4.5 % | 0 | 0 | 52.3 % |
| 180 s | 144,240 | 0 | 0 | 28.5 % | 0 | 0 | 52.3 % |
| 300 s and 900 s | 115,680 | 0 | 0 | 100 % | 0 | 0 | 64.2 %, 95.4 % |
| 60 s, ±45 % jitter | 432,240 | 0 | 0 | 4.4 % | 0 | 0 | 25.0 % |
| 30 s, 3 % lost | 838,335 | 635 | 1,044 | 4.3 % | 217 | 1,041 | 7.0 % |
| 60 s, 3 % lost | 419,356 | 277 | 1,404 | 5.8 % | 66 | 434 | 46.3 % |
| 60 s, 3 % lost, input false after every loss | 419,404 | 0 | 0 | 87.6 % | 69 | 352 | 45.9 % |
| 120 s, 3 % lost | 209,689 | 0 | 0 | 69.8 % | 54 | 654 | 58.8 % |
| 60 s, ±45 % jitter, 3 % lost | 419,437 | 228 | 805 | 14.5 % | 68 | 513 | 49.8 % |
| 60 s, 3 % of polls lost, frames run on held values | 432,240 | 104 | 1,403 | 5.8 % | 199 | 1,521 | 4.0 % |
| 60 s polls and frames, separate timers, 3 % lost | 432,240 | 234 | 1,118 | 7.4 % | 175 | 1,311 | 4.9 % |
| 30 s polls, 60 s frames, separate timers, 3 % lost | 432,240 | 396 | 731 | 4.4 % | 396 | 664 | 4.9 % |
| 60 s, gaps of 1 to 6 h, state kept | 326,380 | 0 | 0 | 17.7 % | 114 | 0 | 18.4 % |
| 60 s, restart without state | 409,595 | 0 | 0 | 9.2 % | 0 | 0 | 9.4 % |
| 60 s, re-anchor with elapsed time paused | 364,054 | 0 | 0 | 17.2 % | 5,860 | 4,841 | 4.8 % |
| event-driven, re-read every 120 s, 2 % lost | 253,465 | 69 | 381 | 4.3 % | 2 | 202 | 53.3 % |
| 60 s, gaps of 1 to 6 h, input held true | 326,890 | 210 | 12,165 | 5.8 % | 177 | 0 | 18.3 % |

Rows not shown: 7, 15, 30 and 120 s, ±30 % jitter, and 30 s and 300 s with the input false after
every loss read 0 and 0. 30 s polls and 30 s frames on separate timers read 302 and 2,319 of
864,240. The rest hold the input true, or never evaluate.

- **An accepted loss is not free.** Rows with 3 % lost differ from the all-frames host on under
  0.5 % of frames. The lost reading was the only one to show a short state, or showed an event one
  reading earlier (argued). The row with the input false after every loss has none, and evaluates
  12 % of the time.
- **180 s frames** suit HP-0002, HW-0001, AHU-0004 and FCU-0001, and not the other four. They leave
  no room for jitter in the two at limit 4.

### The committed cases

The 173 committed cases are 109 scenarios and 64 replay witnesses. Today's graphs and v2 replayed
them, with the flag from the crate, read three-state.

| Cases | v2 against today |
|---|---|
| 109 scenarios at 60 s frames, the clock the vectors move to | `yFault` is the same on all 28,589 frames, and all 194 `yFault` expectations hold. 76 scenarios change, from W to W + P only: CLEAR → NO_EVAL. Today's held delay reads clear before persistence has had P to run. |
| The same at 30 s frames, the clock witness's | The same result. |
| HP-0002, HW-0001 and AHU-0004 at their 300 s clock: 42 scenarios, 24 replays | Never evaluated. 24 of the scenarios' 78 `yFault` expectations fail. |
| CHW-0009, PMP-0004, TOWER-0003 and RTU-0001 at 60 s: `dropped_frame`, `event_lost_in_dropped_frame` | One lost poll is accepted: NO_EVAL → FAULT on 454 frames, → CLEAR on 642. A lost event is not counted. |
| The same four: `two_dropped_frames` | 180 s: accepted by CHW-0009 and PMP-0004, false in TOWER-0003 and RTU-0001. |
| The same four: `long_gap`; `restart`, with no state kept | False at the first frame after the gap. True after the restart: v2 alarms from new events, and today reads the restart as a skip. |
| The same four: `jitter_across_grid`, `jitter_half_tick`; `float_noise` | True throughout: NO_EVAL → FAULT on 926 frames of jitter. No change under float noise. |
| FCU-0001's replays, 180 s frames | False after any lost frame (360 s), and at every second frame of `jitter_half_tick` (358 s). |

**The witness classes at 60 s frames**, measured on all eight rules while an alarm stands:

| Class | Gap | Result |
|---|---:|---|
| Just inside the limit: one lost poll | 120 s | True in all eight, and the alarm stands. |
| Two lost polls | 180 s | True in six. False in TOWER-0003 and RTU-0001. |
| Just beyond the limit: three lost polls | 240 s | False at the next frame in all eight, then NO_EVAL until the ring alarms again. |
| A restart on a kept engine | 60 s | False at the first frame in all eight. |
| Jitter inside the gap, ±45 % | up to 114 s | True in all eight. |
| An event lost inside an accepted gap | 120 s | Item 5 in the next table. |

### The counterexamples from #283

HP-0002's cases were built for 300 s frames, at which it no longer evaluates. They ran again at 60 s
frames with the same times, and no frame where the original lost one. Outside air is at 10 °C for
CE1 and −5 °C otherwise. Times are those of the first and last frame.

| Case | All-frames host `yFault` | Today, degraded | v2, degraded |
|---|---|---|---|
| CE1: 300 s defrosts every 600 s from 3900 to 7500 s, defrost 9000 to 12000 s, no frame between 8400 and 9000 s | 8100–8640, 10800–11940 | 8100–11940: FAULT on 30 frames where clear | 8100–8400, 10860–11940: one frame late, none wrong |
| CE2: delayed edge, defrost 7800–8400 and 8650–11000 s, no frame between 8100 and 9000 s | none | 10800–10980: FAULT on 4 frames | none |
| CE2c: the same to 12600 s | 11400–12540 | from 10800: 10 frames early | from 11760: six frames late |
| Item 3, RTU-0001: 97 s frames, a start every 480 s, frames 4850 and 4947 s lost | from 4171; today never (97 s > Ts) | never | 4171–4753, from 9021 |
| Item 5, AHU-0004: 60 s frames, a 40 s leave-and-return shown only by the lost poll at 9000 s | 12600–12660 | CLEAR there | **CLEAR there: the gap of 120 s is accepted** |
| Item 5 with three polls lost | 12600–12660 | CLEAR there | NO_EVAL there |

The two cases from #282 give the all-frames result on v2. Item 4, a restart without state, alarms
7080 s after it, as after any start. Item 5 is the price of accepting a gap, in its smallest form.

## Cost

### Blocks and state

Counted on the scratch graphs, which validate at `ENGINE_PIN`:

| Rule | Limit | N_max | P (s) | Today | v2 |
|---|---:|---:|---:|---:|---:|
| HP-0002 | 4 | 8 | 1800 | 40 | 87 |
| AHU-0004 | 7 | 10 | 3600 | 36 | 95 |
| FCU-0001 | 7 | 10 | 3600 | 45 | 96 |
| CHW-0009 | 3 | 8 | 0 | 81 | 78 |
| PMP-0004 | 4 | 8 | 0 | 81 | 78 |
| RTU-0001 | 6 | 8 | 900 | 83 | 80 |
| TOWER-0003 | 5 | 8 | 900 | 83 | 80 |
| HW-0001 | 4 | 8 | 900 | 35 | 80 |

- **Growth.** 7 blocks and one timer of 5 state words for each step of N_max, whatever the clock.
  Today's register grows with W/Ts.
- **The hunting lanes** use the tunable form, because their limit is a card parameter today: 86
  blocks per lane for VAV-0005 at N_max 10, 72 per lane for HW-0011 and VFD-0004 at N_max 8, and 3
  per limit for the guard. Step 6 settles N_max.

### What a site sets

- **The continuity input**, by the [recipe](#how-a-host-computes-the-flag). The host computes the
  longest gap again after a change of W or the limit.
- **W and P**, card parameters again. One sequence parameter W binds all timers' `t` and
  `validWindow.delayTime`, and one P binds `persist` and `validPersist`. Their
  [ranges](#what-schema-and-the-dictionaries-need-step-4) keep every uncounted delay at or below W.
- **The limit**, up to N_max. Its unit becomes `1`, "events in the window". "Per hour" is wrong once
  a site can change W.
- **Nothing else.** No sample period, tick band or host clock condition.

### The window of CHW-0009 and PMP-0004

These two rules have no alarm delay. A start is dated by the frame that shows it, so a start that is
read late stays in the window for too long. With W = 3600 s, equipment right at its limit then shows
N + 1 for a moment, and alarms. **Measured** in a model of the ring, with 60 s polls and frames and
3 % of polls lost, on equipment that often has exactly N starts in an hour and never more: 105 of 120
runs of 60 hours had a false alarm.

**Both rules get W = 3200 s, and still no alarm delay.** The limit stays "more than 3 (4) starts in an
hour".

- **Why it closes the gap (argued).** A start lies after the last reading that did not show it. The
  reading that shows it comes at most one gap later, and is used at most one gap after it was taken:
  the tracker's flag is false when either is longer. So N + 1 starts on the ring are N + 1 real starts
  within W plus twice the gap. When that sum is at most 3600 s, every alarm means more than N real
  starts within one hour. It holds at each frame by itself. So late starts cannot join, it does not
  matter that no frame sees a start expire, and the host has no duty beyond the
  [recipe of the flag](#how-a-host-computes-the-flag).
- **The condition** is rule 7 of the [ranges](#what-schema-and-the-dictionaries-need-step-4). At the
  default gaps the sum is 3600 s (CHW-0009) and 3520 s (PMP-0004).
- **Measured** in the same model: no false alarm in the 120 runs, and none in a scan of the worst
  case (the reading that shows the first start comes one gap late and is used up to one gap later;
  every second of the frames' phase). With W = 3300 s the same scan alarms on both rules once that
  reading is 95 s (CHW-0009) or 136 s (PMP-0004) old. The scan is blind to the last 2 s; the
  argument is not, and the review checked the edge itself: quiet at a sum of 3600 s, alarm at 3601
  s. The first case of that kind is from the [review of
  #496](https://github.com/jscott3201/open-control-library/pull/496).
- **What a site sees.** Steady starts alarm when they come less than W / N apart. The first clear comes
  after 53 min 20 s.

  | Rule | Alarm today: starts closer than | With W = 3200 s | Starts an hour |
  |---|---:|---:|---:|
  | CHW-0009 | 20 min | 17 min 46 s | about 3.4 |
  | PMP-0004 | 15 min | 13 min 20 s | about 4.5 |

- **What stays quiet.** Steady cycling only just above the limit, and N starts in a burst that comes
  again after more than 53 min 20 s but within the hour. The second case has up to 2N starts in one
  hour, and today's window alarms on it. On average it is still about N starts in 53 min. Both are
  accepted, because the limits are placeholders that the site sets. A site that wants to catch
  bursts of N sets the limit one lower. Bursts of N − 1 can then still put 2N − 2 starts in an hour.
- **The cards** say that the count runs over 53 min 20 s, so that a late reading cannot push it past
  the hour. They give the table's figures, and say that up to 2N starts in an hour can read clear and
  what a site does about it. The migration note does too. `yClear` promises what it promises on every
  rule, over W ([exactness](#exactness-of-yclear)).
- **Vectors.** Quiet: the repeating case of
  [#390](https://github.com/jscott3201/open-control-library/issues/390), and starts at 482, 602,
  722, 4083, 4203 and 4323 s (PMP-0004 also 842 and 4443 s), 60 s each, with readings at 60 k + 1 s
  and frames at 60 k s, from 3600 s on at 60 k + 3 s and 60 k + 4 s. Steady starts every 17 min
  (CHW-0009) and 13 min (PMP-0004) alarm; every 19 min and 14 min 30 s they stay quiet. One burst
  for each rule stays quiet too, as a documented choice: starts at 600, 720 and 840 s (PMP-0004 also
  960 s), 60 s each, and the same again every 3240 s, which is 6 (7) starts in one hour. With the
  limit one lower it alarms. If the graph shows other figures, they are corrected here.

Two other answers were dropped. An alarm delay of 300 s hides one late start, but several in a row can
join: a late start expires between two frames, a start of the next hour shows at the second of them,
and no frame sees the count drop. The case at 482 s above alarms in spite of that delay. A window of 3300 s
holds only while each reading is used within 94 s (CHW-0009) or 135 s (PMP-0004), and nothing in the
rule or the tracker checks that.

### Breaking changes

All eight rules in one identity break, with the output pair, as #285 orders:

- a new input, `Observation_Continuity`, and a new output, `yCount`, on each rule;
- `yWindowValid` replaced by `yClear`, and start-up validity at W + P instead of W;
- the register, guard and sample-period literals gone, and with them every content id;
- W and P as card parameters again, and a new unit for the limit;
- W = 3200 s in CHW-0009 and PMP-0004;
- faster polls and frames for HP-0002, HW-0001 and AHU-0004, and vectors at 60 s for all eight
  rules.

### What SCHEMA and the dictionaries need (step 4)

- **The count output.** G-8 says that every boundary output of a fault graph is Boolean, and the
  paragraph on outputs says the same. Both change to allow one Integer output of a third kind, a
  diagnostic count that no verdict reads.
- **A `host` dictionary**, `points/host.points.json`, with no equipment class. Each family that has
  a counter rule imports it. P-1 lets only `sys` and `zone` have no equipment class, so P-1 and the
  lints' list of families change. It holds the one shared entry, `Observation_Continuity`.
- **The entry.** No component, no belonging, no role, and a `derivation` that says how the host
  computes it: no function, no input classes, and the longest gap named in the prose. The counts in
  SCHEMA's `derivation` paragraph move. It waits for the class.
- **The longest gap on the card.** Every entry of `params` needs a block path (C-7), and the gap has
  none. The card gets a field of its own, and a lint computes the value from lane, limit and window.
- **Binding.** `oce-bind` reports the input as host-provided through the `provided` table of engine
  #1273, not as an unbound building point. In a semantic profile it is a `software-signal`, which
  already accepts subclasses of `oco:SoftwareSignal`.
- **The ranges.** W, P and the limit get `min`, `max` and `range_basis`, the card fields that
  [#330](https://github.com/jscott3201/open-control-library/issues/330) adds in 0.4.0. The planning
  project checked them in a model of the ring, not in engine replays:

  | Parameter | `min` | `max` | `range_basis` |
  |---|---|---|---|
  | The limit N | 1 | N_max: 8 starts, 10 changes; 7 in CHW-0009 and PMP-0004, by rule 2 | The ring holds N_max + 1 ages. |
  | W | 360 (N + 1) s for starts, 180 (N + 1) s for changes, with N at its default: CHW-0009, AHU-0004, FCU-0001 1440 s; HP-0002, HW-0001, PMP-0004 1800 s; TOWER-0003 2160 s; RTU-0001 2520 s | 7200 s; CHW-0009 and PMP-0004 3200 s, by rule 7 and one figure for both | The longest gap stays at 90 s or more. In HP-0002 no uncounted delay is above W. Ages below 8192 s are exact. |
  | P, in the six rules with a delay | start rules: the default longest gap plus 60 s, 188 to 240 s; change rules: 2355 s at the defaults, and rule 7 gives it for other settings | 3600 s | One event dated a reading late raises no alarm by itself; what several can do is in rule 7. The first clear waits W + P. |
  | HP-0002's `max_defrost_duration` | 180 s, its default longest gap | 1800 s | One lost poll does not make a defrost overlong by itself. It is an uncounted delay, so it stays at or below the `min` of W. |

  The ranges hold for one parameter at a time. These rules hold for every combination, and the card
  states them:

  1. The gap in force is the smaller of the card's default longest gap and the formula at the site's
     N and W. The host computes it again after every change of N or W.
  2. The gap in force is at least 90 s: W ≥ 360 (N + 1) s for starts, W ≥ 180 (N + 1) s for changes.
     At N_max that is 3240 s and 1980 s. The host refuses a combination below it at commissioning.
  3. P is at most W. So in the two change rules W is never shorter than the P that rule 7 asks for.
     Near the limit, a delay of twice the window found about half as many faults as one equal to it
     (starts, 1.25 times the limit).
  4. A site that raises the gap to its equipment's shortest on or off time also raises P, or
     shortens W, by rule 7, and keeps HP-0002's `max_defrost_duration` at or above that gap.
  5. The gap in force must also suit the host's own clock: at least two frame periods when each poll
     is read by its own frame, or one frame period plus two poll periods on separate timers, plus
     jitter. Below that a lost poll costs the rule its verdict for W + P. At 90 s that means 30 s
     polls, each read by its own frame. On separate timers, 30 s polls and 30 s frames need slightly
     more than 90 s, so a lost poll can still cost the verdict there.
  6. The limit counts events in W. A site that changes W changes the limit too, or the allowed rate
     moves. Where the scaled limit would pass N_max, W cannot be that long. CHW-0009 and PMP-0004
     are the exception: they count over 3200 s for a limit that is stated for the hour.
  7. A late reading raises no alarm by itself. The *lag* is the gap in force plus the longest time
     between two frames.
     - CHW-0009 and PMP-0004: W plus twice the gap in force is at most 3600 s. The flag holds both
       parts of that sum, so nothing else has to be checked.
     - The four start rules with a delay: P is at least the lag. Until the engine has
       [#1167](#what-the-engines-planned-slices-change-argued), several late starts can still join.
     - The two change rules: P is at least N times the lag plus N − 1 times the longest time between
       two frames, 2355 s at the defaults and 60 s frames. A change needs no reading of the old
       state in between, so up to N late changes can join. With #1167, N times the lag is enough.
       Argued in the review, as long as N × (lag + frame time) is at most W, which the defaults meet
       (2415 s).
     - Both lines for P need each reading to be in hand at the next frame. One that travels for longer
       lets late events join, with #1167 too.

  **Why rule 1 does not let the gap grow** (the same model): at W = 7200 s, with a gap that grew and
  P at the default gap, one event dated late raised a false alarm in 30 to 40 of 40 runs at limits 4, 6
  and 7. With P at least the gap in force, none of these runs did; rule 7 adds the frame period. At
  limit 1 that gap is 900 s, and equipment that starts at three times the limit with short runs read
  clear 77 % of the time. With the gap held at 225 s: 0 %.

  **The lint** computes the default gap from lane, N and W, and checks it against the card. It
  checks the defaults against rules 2 and 3. For every N from 1 to N_max, with W at its `min`,
  default and `max`, it checks that rule 1 gives at least 90 s wherever rule 2 allows the
  combination. Its failing tests: limit 8 with W = 960 s, and one for each line of rule 7 at 60 s
  frames.
- **The witnesses.** W-10, W-11, W-12, W-18 and W-19 are rewritten. The slower clock witnesses
  retire, and each rule keeps one at 30 s. W-7 stands. The mutant of that witness is the ring with
  its window 30 s short. At 60 s frames every age is a multiple of 60 s, so the mutant changes
  nothing: **measured**, 0 of 28,589 frames in the 109 scenarios. At 30 s frames it changes `yFault`
  in at least four scenarios of every rule. Replay witnesses use 60 s frames, in the five classes of
  [decision 6](#decisions).
- **The continuity column.** The replay format gains the column and a list of the breaks that times
  do not show, such as a restart. A small generator writes the column from the frame times, which
  are the reading times in these files, the card's gap and that list, and a lint computes it again.
  `vectors.json` drops no frame, so its scenarios state the input by hand: true, unless the scenario
  tests a false input.
- **During the move.** A rule with `yWindowValid` keeps the old witness rules, and a rule with the
  continuity input follows the new ones, until step 5 ends.
- **`delayOnInit`.** The exception for the guard's no-skip delays goes. Every `TrueDelay` in a
  counter rule takes `true` again.

### Hunting rules (#268)

**Can a deadband crossing feed the ring? Yes.** `Hysteresis(u − mean)` → `Logical.Change` is a pulse
cone, like the change lane, [measured](#the-ring-alone) above. Whether to add a deadband is #260's
decision 8, a separate issue. The longest gap by the same formula is 81 s for VAV-0005, 128 s for
HW-0011 and 64 s for VFD-0004 (argued).

**The amplitude lane needs more than the ring (argued).** `MovingAverage` of |u − mean|, and the
mean that defines a crossing, are not event counts. They depend on the frames seen, and across a gap
they average a held value. So each moving average in the cone of `yFault` needs continuity over its
window, `delta`, for soundness and not only for `yClear`. A counted crossing is only as good as the
moving mean it crosses, and the amplitude is a mean of the deviation from a moving mean:

- `TrueDelay(delta + W, true)(C)` is ANDed into the crossing branch, and
  `TrueDelay(2·delta, true)(C)` into the amplitude branch;
- validity becomes `TrueDelay(P, true)` on `TrueDelay(delta + max(W, delta), true)(C)`.

The three cards drive both windows with one parameter today, so W = delta and both give 2·delta. The
#268 step measures this.

**Open for step 6.** A 60 s host suits only HW-0011. In a model of the flag with 3 % of polls lost,
VAV-0005 has no verdict 90 % of the time at 60 s and VFD-0004 67 %, even when each poll is read by
its own frame. With polls and frames both at 30 s this falls to 14 % and 7 %, or 23 % and 13 % on
separate timers. 30 s polls with 60 s frames do not help: 92 % and 72 %. Step 6 decides between a
30 s clock for these two rules and a longer gap, before it moves them.

### What the Engine's planned slices change (argued)

- **Event iteration (#1166).** The ring's cone is acyclic, and each `when` condition rises at most
  once per instant. Event iteration resolves the order of [one
  instant](#one-instant-counter-slot-reset-count) as the settled-value rule does today. Unchanged;
  the review's OpenModelica run agrees.
- **Block-wise hold (slice 12).** Unchanged: `TimerAccumulating.u` is a constant.
- **Internal time events between frames (#1167) change `yFault` and `yClear` at some frames, in the
  six rules with a delay.** The count and `High` at a frame stay the same. But a slot expires
  between two frames. If the next event shows at the next frame, no frame sees the count dip. The
  persistence delay does see it, once the expiry is evaluated at its own instant, and starts again.
  Delays that feed other delays mature at their own instants too.
  - **Measured**: limit 3, P = 900 s, a start every 905 s, frames at each start and 300 and 600 s
    after it. On frames alone `yFault` is true from 4220 s to the end. With one held frame added at
    each expiry, `yFault` is never true and `yClear` is true from 4520 s. **Review:** OpenModelica
    gives the second result.
  - **Measured** with held frames at every deadline, 6 runs of each of the eight rules: `yFault`
    differs on 0 of 115,296 frames at 60 and 180 s, 1,337 of 53,472 at 97 s, 1,358 of 86,448 at 60 s
    with ±30 % jitter, 110 of 83,908 at 60 s with 3 % lost, and 558 of 50,928 with event-driven
    frames. So on a regular clock nothing changes when W and P are multiples of the period. CHW-0009
    and PMP-0004 have no delay and never change.
  - **It ends the joining of late starts in the four start rules with a delay,** if each reading is
    in hand at the next frame. Until then several late starts in a row can keep the count above N
    for longer than one lag, because no frame sees the count dip. In the model RTU-0001 alarmed so
    with 59 s frames, TOWER-0003 with 61 s and HW-0001 with 89 s, on equipment that is never above
    its limit. With each expiry evaluated at its own instant none did (**review**). So until the pin
    has #1167 the cards of the six rules keep the sentence that the starts are real, but the hour
    can be up to one reading longer, and on separate timers by the age of the reading too. On the
    two change rules it is a caution: their default delay already covers every join.
  - **Consequence.** HP-0002, HW-0001, TOWER-0003, RTU-0001, AHU-0004 and FCU-0001 say so on their
    cards. The 905 s case becomes a fixture. The pin advance that brings #1167 plans a re-bless. The
    ring itself does not change.
- **The re-anchor call (#1167).** The host reports it, and the input is false at the next frame.
  Reset does not depend on whether elapsed-time blocks pause across it.

## Build plan

The order of #285. Each step is one pull request unless stated.

1. **This note.** Amended on 2026-12-24.
2. **Adversarial review.** Done on 2026-12-24.
3. **The ring writer** (`tools/`, beside `tools/sampled_counter.py`, which goes in step 5). *Waits
   for:* this note only. Nothing in it depends on what sets the flag.
   - It writes the tunable ring (the fixed form when a lane needs it), the guard, the continuity
     wiring and the validity chain, as AGENTS rule 5 allows.
   - Component evidence: the ring alone against its [reference](#the-ring-alone), gated with the
     pinned `oce`. Frame patterns, from t = 0 and from 1.8e9 s: clocks of 7, 30, 60, 97, 300 and
     900 s; 60 s with ±45 % jitter; 60 s with 3 % lost, the input true or false after a loss; held
     values; a gap of hours; a restart; a re-anchor; and a frame at each event. Fixtures: cases A to
     J, the 905 s case, a limit above the ring, and a window shorter than an uncounted delay.
   - Mutants that each must die: one slot short; the slot index off by one; the reset taken off;
     `passed` read from the wrong slot; the old-end comparison inclusive; the gap no longer
     resetting; the P delay chained on the input alone (lesson 1); HP-0002 gated with a held copy
     (lesson 2); the guard on the limit taken off.
4. **SCHEMA and lints**, [as listed](#what-schema-and-the-dictionaries-need-step-4), and a lint that
   a counter rule's ring equals the writer's output. *Waits for:* step 3. The dictionary entry also
   waits for the class.
5. **The eight rules move to v2** in the same identity break as the output pair. One sub-issue per
   group: the two change counters, the six start counters (HP-0002's two gates included). *Waits
   for:* step 4 and the class.
   - Cards: the longest gap and what a site may change, the recommended poll and frame periods (30 s
     polls with frames at most 60 s apart on separate timers, for HP-0002, HW-0001, PMP-0004,
     TOWER-0003 and RTU-0001), the condition under which `yClear` is exact, the window's ends, W and
     P with their ranges and the seven rules for every combination, what `yCount` is, and the effect
     of #1167 on the six rules with a delay.
   - CHW-0009 and PMP-0004: the [window of 3200 s](#the-window-of-chw-0009-and-pmp-0004) with its
     reason, its figures and its vectors.
   - Vectors at 60 s with start-up at W + P, and the witnesses of step 4.
   - The cases in which today's graphs alarm on equipment that is never above the limit, kept as
     replays: [#389](https://github.com/jscott3201/open-control-library/issues/389) for the change
     counters and [#390](https://github.com/jscott3201/open-control-library/issues/390) for the start
     counters.
   - Fragments: identity and migration.
   - HP-0002's duration and mild-weather conditions time a defrost and do not count, so the longest
     gap does not replace their limit. For these two the card keeps the limit of
     [#500](https://github.com/jscott3201/open-control-library/issues/500): readings no further apart
     than the smaller of 300 s and the shortest time between two defrosts, which the site enters.
     A longest gap of 180 s is within the 300 s, but not within a shorter time between two defrosts.
   - HP-0002 moves as it is, with one count. Its three separate conditions are
     [#372](https://github.com/jscott3201/open-control-library/issues/372), which follows this step
     and decides whether it needs a second count.
   - The last pull request removes `tools/sampled_counter.py`, its tests and its uses in the gate,
     the workflow and its checker, the witness lint, SCHEMA and AGENTS.
6. **Hunting rules (#268) and the rest of #260** on v2: crossings into the ring, and the moving
   averages gated by continuity. It first settles the [open point](#hunting-rules-268) on the clock.
   *Waits for:* step 5.
7. **OpenModelica cross-check**
   ([#269](https://github.com/jscott3201/open-control-library/issues/269)), a committed repeat of
   the check that the review ran, at more limits and with a slot that expires between two frames. It
   compares the count and high only. The run sits beside the Engine's other OpenModelica evidence,
   because AGENTS rule 5 lets this repository compile no graph. The rows are committed here, in
   `evidence/<rule>/`. *Waits for:* step 3 and [engine
   #1187](https://github.com/jscott3201/open-control-engine/issues/1187), which moves the pinned
   image.

## Decisions

**The owner's**, 2026-12-24:

- **What counts as continuous:** no gap longer than the rule's longest gap. It replaces "false after
  a missed poll" in the decision of 2026-12-18.

**Settled by the planning project's review**, 2026-12-24:

1. **The name.** `Observation_Continuity`, class `oco:Observation_Continuity`, one shared entry in a
   `host` dictionary. The value is per rule instance.
2. **The limit** is the form a site can tune, with the guard. N_max is 8 for the six start rules and
   10 for the two change rules.
3. **Reset stands.** The cure for a host that loses polls is the longest gap, not keeping the count.
4. **The count is an output**, `yCount`, for diagnosis only.
5. **FCU-0001 keeps its first-hour gate.** It costs one block and delays an alarm in the first hour:
   7200 s against about 6500 to 6900 s for a change every 400 s. In return its `yFault` is never
   true before the rule is valid.
6. **The clocks and classes that follow from the owner's decision.** The vectors of all eight rules
   run at 60 s, with one clock witness at 30 s. The replay witnesses use 60 s frames, because all
   eight rules accept a gap of 120 s and none accepts 240 s. Their classes are: a gap just inside
   the limit, a gap just beyond it, a restart on a kept engine, an event lost inside an accepted
   gap, and jitter that stays inside the gap.

**Settled by the planning project**, 2026-12-27: the [window](#the-window-of-chw-0009-and-pmp-0004) of
3200 s for CHW-0009 and PMP-0004, what it leaves quiet, the bound for the change rules until #1167,
and the replays of the cases on #389 and #390. The lag in rule 7 is the lead's, after the review.

**The lead's:** block names and the writer's interface, the mutant list, the witness re-expression,
the name of the card field for the longest gap, and the sub-issue split.

## Not verified

- The plants are simulated, in this note and in the review. How often real equipment runs near a
  limit is not known.
- OpenModelica ran limit 3 with a 900 s delay only (review), on a development build. The project's
  pin is 1.25.1 until engine #1187.
- Behaviour under event iteration and between-frame events was not run in the Engine. The
  OpenModelica run and the held frames above stand in for it. Block-wise hold is argued.
- The window of 3200 s was checked in a model of the ring, not in a graph.
- The mutants of step 3 and the hunting rules' amplitude lanes were not built. The parameter ranges
  were checked in a model of the ring, not in the Engine.
- The class `oco:Observation_Continuity` and the `provided` table are not released.
- The flag was measured with simulated hosts on the crate. No host that embeds the engine has run
  it.

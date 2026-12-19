# Event counters v2: a ring of age timers and a continuity input

[Issue #285](https://github.com/jscott3201/open-control-library/issues/285) is the contract. Part of
[#260](https://github.com/jscott3201/open-control-library/issues/260); it replaces the mechanism
designed on [#282](https://github.com/jscott3201/open-control-library/issues/282). The Engine side is
[engine #1239](https://github.com/jscott3201/open-control-engine/issues/1239).

This note specifies the counter and the continuity input, states what each output guarantees, and
records the measurements behind it. It changes no bundle, card, vector or tool; the
[build plan](#build-plan) does, in PR-sized steps, after an independent review whose job is to
break the design. The [earlier note](event-counters-under-cdl-event-semantics.md) stays as history.

Each claim is marked **measured** or **argued**. Measurements ran `oce` 0.12.0 built from
`ENGINE_PIN` (`2fc24871`). The Engine classes were read at `development` (`b2f02d1a`). Between the two
commits the classes the ring uses differ only in debug assertions and comments. Scratch graphs
and harnesses are not committed; the writer step commits its own evidence.

## Decisions this note builds on

The owner ruled on 2026-12-18 (#285):

1. **The counter is a ring of N+1 resettable age timers in elementary CDL blocks.** Each event
   restarts the timer of the next slot. The count is the number of used slots whose age is still
   inside the window. It has no sample period, no tick band and no register, and the window and
   the alarm delay can be tuned again.
2. **Gap knowledge comes from outside the graph.** A host supplies a Boolean continuity input,
   true when no scheduled observation was missed since the previous frame. It resets the counter
   and gates persistence, and validity is chained delays on it. The Engine ships a helper that
   computes it (engine #1239). This replaces the civil-time guard and the host-period parameter.

Carried over from #282 unchanged:

- explicit `yFault` and `yClear`, with `yClear = And(Not(yFault), valid)`;
- one fault output per rule;
- HP-0002's `tooLong` and `persist` gated;
- the soundness and exactness conditions, restated [below](#conditions) for v2;
- no backward-compatibility cost before 1.0.

Two lessons from the superseded design work, both kept here:

- **Chain the validity delays on the conjunction of "window full" and "no gap".** Chaining the
  held delay on a no-gap delay alone gave false clears after a start at t = 0. In v2 one signal
  is both: `TrueDelay(W, delayOnInit = true)` on the continuity input is false at the first
  frame, and true only once the window has filled since the start or since the last gap.
- **Gate HP-0002's uncounted delays with the raw continuity input, not a held copy.** A hold
  made the duration alarms a frame late.

## The design in brief

- **The ring.** An `OnCounter` counts events. The count modulo N_max + 1 picks the slot each event
  restarts: a `TimerAccumulating` with `u = true` and threshold W. A slot's `passed` says that its
  event has left the window.
  - With a fixed limit N = N_max, the window holds more than N events exactly when all N + 1 slots
    are used and none has passed. Four blocks decide that.
  - With a limit that can be tuned up to N_max, the slots that are used and not passed are summed,
    and the sum is compared with N.
- **The continuity input.** Proposed name `SoftwareSignal__frame_continuity`. False resets the
  counter, so every slot reads unused. It also restarts persistence, and HP-0002's duration delay
  with it. Validity is `TrueDelay(P, true)` on `TrueDelay(W, true)` of the input.
- **Exact.** The count equals the number of events the frames show in the trailing window, on every
  frame. **Measured:** 0 mismatches on 7,982,254 frames and constructed edge cases.
- **Sound and exact against a host that saw every frame.**
  - Wherever every missed observation is flagged, `yFault` is never true where that host's is
    false, and `yClear` is never true where that host alarms.
  - **Measured:** 0 and 0 on 10,606,215 degraded frames of the eight rules.
  - What remains is inherent to sampled data, or a host that does not flag a gap.
- **Cost.**
  - The fixed-limit ring is 4(N + 1) + 11 blocks; the tunable form is 7(N_max + 1) + 9.
  - AHU-0004 and FCU-0001 grow by 13 and 5 blocks, HP-0002 and HW-0001 by 3 and 1; the four
    60 s start counters lose 39 to 51.
  - A host that drops frames often reads NO_EVAL most of the time: 86 % at 3 % drops on 60 s
    frames, where today's graph reads 1,079 false clears instead.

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

fixed limit (N = N_max):
  <p>High = (<p>Count ≥ N + 1) and not MultiOr(<p>0Age.passed … <p>NAge.passed)
tunable limit (N ≤ N_max):
  <p>iYoung = Nor(<p>iAge.passed, <p>Count < u_i)    u_i = i for i ≥ 1, N_max + 1 for slot 0
  <p>Sum    = MultiSum(BooleanToInteger(<p>iYoung) …)
  <p>High   = <p>Sum > N
```

Fixed-limit blocks, 4(N + 1) + 11:

| Shared (11) | Per slot (4) |
|---|---|
| `Not` (gap), `OnCounter`, `IntegerToReal`, `Reals.Sources.Constant(N+1)`, `Modulo`, `RealToInteger`, `Logical.Sources.Constant(true)`, `Integers.GreaterEqualThreshold(N+1)`, `MultiOr(nin = N+1)`, `Not`, `And` | `Integers.Sources.Constant(i)`, `Integers.Equal`, `And`, `TimerAccumulating` |

The tunable form drops the last four shared blocks. It adds `Integers.LessThreshold`, `Nor` and
`BooleanToInteger` to each slot, and `MultiSum` and `Integers.GreaterThreshold` to the shared
blocks: 7(N_max + 1) + 9. Only the tunable form has a count output. It saturates at N_max + 1.

Every block is an existing CDL elementary class. The slots are written out, not as arrays (SCHEMA
G-12 refuses arrays until Engine slice 17).

### One instant: counter, slot, reset, count

Within a frame the ring is evaluated in this order, and the order is fixed by the wiring:

1. `OnCounter`. It feeds through, so its output at the event's frame is the new count.
2. The slot index.
3. Each slot's `Hit`.
4. The `TimerAccumulating` reset. It feeds through, so the restarted slot reads age 0 and
   `passed = false` at that frame.
5. The count, or `High`.

The graph is acyclic: no output reaches its own `trigger` or `reset`, and no `Pre` is needed.

**Under CDL event semantics (argued).**

- At the event instant, `OnCounter`'s `when {trigger, reset}` assigns `y = pre(y) + 1`, or `y_start`
  if `reset` is true. Reset wins.
- The slot index and `Hit` are algebraic in `y` and the event. In the same event iteration,
  `Hit` of the new slot rises from `pre(Hit) = false`, so `TimerAccumulating`'s `when reset` fires
  there: the accumulated time restarts at 0 and `passed` is false.
- The old slot's `Hit` cannot rise. Its selection falls at that instant, and a start lane's
  status was false before the edge.
- Each `when` condition rises at most once per instant and the sorted equations have no loop. The
  result therefore does not depend on how many event iterations the instant takes.

**In the Engine (read from the source, and measured).** EventSettled-v1's settled-value rule
(issue #800) gives the same result:

- On a start lane the `Hit` cone holds only levels, so `reset` fires on its rising edge.
- On a change lane the cone holds one pulse, so `reset` fires on every frame where the pulse and the
  selection are both true. That includes changes on consecutive frames (case H below).

The slot an event restarts is (count after the event) mod (N_max + 1). The first event after a
reset takes slot 1, and the (N_max + 1)-th takes slot 0. Each event overwrites the slot of the
event N_max + 1 events before it.

### What the count is, and saturation

Let c be the counter: the events counted since the last reset. Let n be how many of them were
shown at frames τ with t − τ inside the window at frame t (next section).

- The slots hold the min(c, N_max + 1) most recent events, one each.
- A slot is used once the counter has assigned it since the reset: c ≥ i for slot i ≥ 1, and
  c ≥ N_max + 1 for slot 0. An unused slot may hold an age from before the reset, and is never
  read.
- Ages rise with how far back an event was shown. So the young events among the most recent
  min(c, N_max + 1) are the min(n, N_max + 1) most recent: **count = min(n, N_max + 1).**
- **Saturation.** For a limit N ≤ N_max, count > N ⟺ min(n, N_max + 1) > N ⟺ n > N, because
  N_max + 1 > N. With more than N_max + 1 events in the window the count stays at N_max + 1, and
  "more than N" stays true.
- **Fixed limit.** For N = N_max, `High` ⟺ c ≥ N + 1 and no slot has passed ⟺ all N + 1 slots
  are used and young ⟺ n ≥ N + 1.
- `passed` is a latch, so an old slot stays old until it is reused. `u` never falls, and once the
  age reaches W, `passed` holds until the next reset.

**Measured.** Every frame of every ring run below checks count = min(n, N_max + 1) and `High` = (n > N)
for both forms. One form runs N_max = 11 under limits 3 to 7. Case A puts 21 starts in 2,400 s
against N = 3: the count holds 4 and `High` holds until the fourth newest start leaves.

### The window's ends

**Measured, and read from `dwell.rs`.** An event shown at frame τ is counted at frame t when

    t − τ < W − tol(t),   tol(t) = min(1e-9·W + 4·ulp(max(|t|, W)), W/4)

`tol` is the Engine's dwell-expiry tolerance (#883). For W = 3600 s it is 3.6 µs near t = 0 and
about 4.6 µs at epoch-second times.

So the window is **(t − W, t] in the times the frames show**. The event at the new end, shown at
this frame, counts. The event at the old end, shown exactly W earlier, does not. Within the
tolerance the old end is decided as reached.

- An event W after another that left at the same frame reuses its slot, and the count is
  unchanged (case G).
- The card says: *an event leaves the count at the first frame at least W after the frame that
  showed it, within the Engine's dwell tolerance (under 5 µs).*
- OpenModelica has no tolerance band (argued). Within 5 µs of the old end the two can differ, an
  Engine artefact of #883 (see the [table](#inherent-against-artefact)).

### The first frame, and frame 0

- `OnCounter` starts at 0 and every slot starts unused.
- A level already true at the first frame does not fire a CDL `when` at initialisation, in the
  Engine or in OpenModelica. So a status that is on at frame 0 is not a start (case E). Likewise a
  first mode that differs from `Integers.Change.pre_u_start` is not a change (case I).
- The first window is a lower bound: it counts the events since the start and never extrapolates.
  A count over the limit in the first hour is real, so `yFault` may rise then. `yClear` waits W + P.

### Two events between two frames

A frame shows a level. A start, stop and restart between two frames read as one start; a change
and its return read as none (case C). This is inherent to sampled data. The slowest clock at which
a rule can still alarm follows from it, and the card states it as an observability bound, not an
evaluation condition:

- **Start lane.** N + 1 starts inside W need 2N frame intervals between the first and the last, so
  a regular clock's period must be below W/(2N): 450 s for N = 4 and 300 s for N = 6.
- **Change lane.** N intervals, so below W/N: 514 s for N = 7.

Every rule's commissioned clock is inside its bound. At 900 s frames none of the seven
single-branch rules alarmed in any run (measured).

### Ages in floating point

`TimerAccumulating` adds each frame step to its stored age. It does not subtract the reset time from
the frame time, as `TimerAccumulating.mo` does.

- **Argued.** From 4096 s on, every frame time is a whole multiple of 2^-40 s. Every step, and
  every partial sum below 8192 s, then fits in 53 bits. So the stored age equals t − τ bit for bit
  until it passes W.
- **Measured.**
  - At epoch-second times (t0 = 1.8e9 s): 0 differences from t − τ in 40 days of 60 s frames, a
    week of 10 s frames with ±45 % jitter, and a day of 1 s frames.
  - Clocks that start at 0 with fractional frame times: at most 9.1e-13 s after 40 days.
  - `passed` never disagreed with the exact age.
- The error does not grow with the run's length. Only an age below W is ever read, and `passed`
  latches.

### The Engine classes as they behave

| Class | What the ring relies on (`development`, `b2f02d1a`) |
|---|---|
| `Integers.OnCounter` | Fires when `trigger` or `reset` rises (settled-value rule). `y = y_start` if `reset` is true at that event, else `pre(y) + 1`, so reset wins and holds while high. Feeds through. A level true at the initial frame never fires. Counts in `i64`, wrapping on overflow; 4 state words. |
| `Logical.TimerAccumulating` | With `u` held true: `y` is 0 at the first frame and at a reset frame, and otherwise the previous `y` plus the frame step. A reset sets `passed` to `t <= 0`, which is false. `passed` latches once `y` reaches `t` within the dwell tolerance. Feeds through from `u` and `reset`. |
| `Integers.Change` | A pulse: true when the input differs from the previous frame's (`pre_u_start` at the first frame, default 0). |
| `Reals.Modulo`, `Conversions.RealToInteger` | `u1 − floor(u1/u2)·u2`, then round half away from zero. Exact while the count stays below 2^53 divided by the slot count (argued). |
| `Logical.TrueDelay` (`delayOnInit = true`) | False at the first frame. True once the input has been true for `delayTime` within the dwell tolerance. False at once when the input falls. |
| `And`, `Not`, `Nor`, `MultiOr`, `MultiSum`, `Integers.Equal`, the thresholds | Algebraic. |

## The continuity input

### Name and meaning

- **Proposed name:** `SoftwareSignal__frame_continuity` (label `frame_continuity`, class
  `oco:SoftwareSignal`). It follows `SoftwareSignal__sample_ok` and `SoftwareSignal__local_day`,
  AHU-0023's host-supplied inputs. The name is the owner's.
- **Meaning:** true at a frame when no scheduled observation of the rule's inputs was missed since
  the previous frame. False after:
  - a missed poll;
  - a lapsed subscription;
  - a restore or a restart after downtime;
  - a re-anchor of model time (engine #1167);
  - anything else that leaves an interval the host meant to observe and did not.
- **Who decides.** The host does, from its own schedule. Engine #1239 ships a helper that computes
  the flag from frame times and a declared schedule, and projects `oce-replay`'s skip records into
  it.
- **Errors in either direction.**
  - Saying false when nothing was missed costs NO_EVAL and delays alarms. It is never unsound.
  - Saying true after a miss is the one silent failure.

### What false does

| Element | At a frame with the input false |
|---|---|
| Ring | `OnCounter` resets to 0: every slot reads unused and the count is 0. An event shown at that frame is not counted; its time is anywhere in the unobserved interval. Ages are not touched; they are unread until reused. |
| Persistence, single-branch rules | The ring's `High` is false at that frame, so `persist` restarts. No gate is needed in the reset mode chosen below. |
| HP-0002 | `tooLong.u = And(Defrost_Status, C)` and `persist.u = And(anyFault, C)`, with the raw input (lesson 2). Both restart. |
| FCU-0001's window gate | `persist.u = And(High, validWindow)`. The rule's first-hour choice is kept, and it now also drops at a gap. |
| Validity | `validWindow = TrueDelay(W, true)(C)` and `valid = TrueDelay(P, true)(validWindow)` (W alone when P = 0). Both fall, and `yClear` returns W + P after the first frame with the input true again. |
| `yFault` | False from that frame until a branch holds again: the ring sees more than N new events, for P more where P > 0. |

### Reset, or keep and invalidate

The alternative keeps the history across a gap. It masks only the event shown at the gap frame,
with the event ANDed with C as the trigger (an `Edge` block on a start lane), and invalidates for
W + P. Two variants were measured:
persistence gated with C, and ungated. Ungated is sound for single-branch rules when ages are real
elapsed time. Here "recall" is the share of the all-frames host's alarm frames that the degraded
host also alarms on.

| Frames | Reset: recall / NO_EVAL | Keep, gated | Keep, ungated | `yFault` where the all-frames host is clear: reset / keep gated / keep ungated |
|---|---|---|---|---|
| 30 s, 3 % drops | 0.061 / 96.6 % | 0.455 / 76.2 % | 0.748 / 60.7 % | 0 / 0 / 0 |
| 60 s, 3 % drops | 0.210 / 85.8 % | 0.544 / 69.6 % | 0.728 / 60.0 % | 0 / 0 / 0 |
| 300 s, 3 % drops | 0.623 / 43.3 % | 0.655 / 42.5 % | 0.658 / 41.9 % | 0 / 0 / 0 |
| 60 s, gaps of 1 to 6 h | 0.840 / 23.3 % | 0.844 / 23.5 % | 0.854 / 22.8 % | 0 / 0 / 0 |
| event-driven, 2 % lapses | 0.678 / 34.4 % | 0.807 / 25.7 % | 0.876 / 20.7 % | 0 / 0 / 0 |
| 60 s, re-anchor after 1 to 3 h gaps, elapsed time paused | 0.830 / 23.7 % | 0.893 / 20.0 % | 0.929 / 16.7 % | **0 / 1,277 / 1,836** |

Rows are the eight rules × 30 seeds for reset and × 15 seeds for keep.

**Decision (lead, by measurement): reset.**

- Keep alarms more often under frequent drops.
- But keep is sound only if the elapsed time across a gap is real elapsed time.
  - The re-anchor of engine #1167 does not give that. The Engine's semantics audit (its gap
    rule) pauses timers and delays across a re-anchored interval.
  - A paused re-anchor made keep alarm on 1,277 and 1,836 frames where the all-frames host was
    clear.
- Reset never reads an age from before the gap, so it does not depend on how time crosses a gap.
- Reset needs no `Edge` block.

The owner may prefer keep for hosts with chronic drops; that needs a second host input or an
Engine guarantee about elapsed time across a re-anchor.

### The first frame after a start, and restarts

- **A fresh start (no state).** The helper reports true at the first frame: no observation was
  scheduled before it. False costs one frame and nothing else. The ring starts empty
  either way, and `validWindow` has `delayOnInit = true`.
- **A restore of saved state.** The first frame after it is false whenever any observation was
  scheduled during the downtime, which is the usual case. The ring resets, and validity restarts.
- **Measured.**
  - Restarts without state 6 to 18 h into a run: 0 and 0 against the all-frames host,
    recall 0.940.
  - Gaps of 1 to 6 h with state kept, as after a restore, flagged: 0 and 0.
  - The same gaps unflagged: 203 frames of `yFault` where the all-frames host was clear, and
    19,575 of `yClear` where it alarmed.

### What stays silent

- **A host that does not flag a gap.** Measured on unflagged drops and restores: 766 frames of
  `yFault` true where the all-frames host was clear, and 27,639 frames of `yClear` true where it
  alarmed. Against the by-time truth the count still never overstated, with the window widened by
  the longest frame interval.
  - Those `yFault` frames come from what only the dropped frame showed (argued): an event it showed
    is dated one interval late and stays in the window longer, or a dip of the condition at that
    frame would have restarted persistence.
  - The `yClear` frames come from events hidden in the unflagged interval.
- **Events wholly between two frames.** On any host, an event that starts and ends between two
  frames, or several merged into one frame interval, is invisible. A host polling slower than the
  equipment cycles sees fewer events. Inherent.

## Conditions

The all-frames host is a host that saw every scheduled frame of the same clock, with the input
true throughout. The by-time truth is the count of the true event times in continuous time.

### Soundness of `yFault`

**Guaranteed.** If every frame after a missed observation carries continuity false, then:

1. When `yFault` is true at frame t, the all-frames host's `yFault` is true at t.
2. Each counted event happened inside the interval before the frame that showed it. So a true
   `High` at t means that more than N true events happened in (t − W − δ, t]. Here δ is the longest
   interval between consecutive frames.
3. A true `yFault` means `High` held at every frame in [t − P, t] since the last gap.

**Measured.** 0 frames against 1 on 10,606,215 frames. 0 frames against 2 on all 11,381,617, the
unflagged patterns included, and 0 against 3 on the seven single-branch rules' share of them.

**Inherent.** The δ widening: an event is dated by the frame that shows it. A dip in a condition
between two frames is invisible to persistence. Both hold for every sampled host.

### Exactness of `yClear`

**Guaranteed.** Under the same flagging, when `yClear` is true at frame t, the all-frames host's
`yFault` is false at t.

**Argued.**

- `valid` at t means the input was true at every frame in (t − W − P, t].
- So every event the all-frames host counts in any window ending in [t − P, t] was also shown to
  this host, at the same frame, after its last reset.
- `High` and persistence then agree. HP-0002's uncounted delays, 900 s and 1800 s, also fit inside
  W + P.

**Measured.** 0 frames on 10,606,215.

**Inherent.** Against the by-time truth, on the seven single-branch rules, `yClear` was true on
187,747 frames where more than N true events lay in every window ending in [t − P, t]. The
all-frames host read clear on every one of them too: 18,175 true events were invisible to it.

### Inherent against artefact

| What limits a result | Inherent to sampled data, or an artefact? | Size |
|---|---|---|
| An event wholly between two frames, or several merged into one interval | Inherent | 18,175 events in the flagged runs, invisible to the all-frames host too |
| An event dated by the frame that shows it | Inherent | Up to one frame interval at the window's old end |
| The slowest clock that can still alarm: W/(2N) for starts, W/N for changes | Inherent | 450 s for N = 4 starts |
| A gap the host does not flag | Inherent to an input-based contract; the host's responsibility (engine #1239) | 766 and 27,639 frames in the unflagged runs |
| The dwell tolerance at the window's old end | Engine artefact (#883); OpenModelica has none (argued) | Under 5 µs |
| `TimerAccumulating` accumulating steps instead of subtracting the reset time | Engine artefact | 0 at epoch times; at most 9.1e-13 s from t = 0 |
| History and the gap frame's event discarded at a gap | Design choice (reset), [measured above](#reset-or-keep-and-invalidate) | Recall 0.21 at 3 % drops on 60 s frames |
| A level already true at frame 0 is not an event | CDL initialisation, the same in OpenModelica | One event at most |
| The count output saturating at N_max + 1 | Design (ring size) | Never changes "more than N" |

What v2 removes, all artefacts of the sampled design:

- the sample period, and with it a host slower than Ts never evaluating, and events quantised to
  sample instants;
- a dropped frame on a faster host going unseen;
- the guard's dependence on the Engine evaluating sample instants only at frames.

## Measurements

### Setup

All runs used scratch graphs written by a generator, not the shipped bundles. Each replay used
`oce replay` at `--mode checked`. Every v2 graph validated.

- **Signals.** On and off runs, and mode changes, at rates near, at and above each limit, some
  shorter than one frame. HP-0002 has defrosts from under one frame to 90 min, and outside air
  stepping between −5 and 10 °C, either side of 7 °C.
- **Clocks.** 7 s to 900 s, from t = 0 or from 1.8e9 s plus a random phase, with jitter up to
  ±49 % of the period.
- **Gaps.** Flagged and unflagged drops of 3 %, gaps of 1 to 6 h, restarts without state, and
  re-anchors that pause elapsed time.
- **Event-driven frames.** A frame at every input change, plus a 900 s heartbeat.

### The ring alone

- **Coverage.** Two lanes (starts, changes) × limits 3 to 7 × 14 frame patterns × 20 seeds:
  2,800 runs and 7,982,254 frames, with 516,859 events seen and 24,259 flagged gaps.
- **Forms.** Each run was replayed in three forms: the fixed limit, the tunable form with
  N_max = N, and the tunable form with N_max = 11.
- **Reference.** The events the frames show, history cleared at a frame whose input is false, and
  the window and tolerance above.
- **Result.** 0 count mismatches and 0 `High` mismatches. No mismatch fell at the window's boundary.
  The forms never disagreed. The keep mode, against its own reference: 1,996,713 frames, 0.

Constructed cases, N = 3 (four slots), all 0 mismatches:

| Case | Frames and inputs | Count where it changes |
|---|---|---|
| A. Saturation | 60 s frames; a start every 120 s from 600 to 3000 s | 1 at 600 s … 4, high from 960 s; 3 at 6240 s |
| B. The old end | starts at 600, 1200, 1800, 2400 s; frames at 4199.99999, 4199.999999, 4200 s | high from 2400 s; at 4199.99999 s still 4 (short by 1e-5 s); 3 from 4199.999999 s (inside the 3.6 µs tolerance) |
| C. On, off and on between two frames | 60 s frames, status off at 600 s, on at 660 s | one start |
| D. A start on a gap frame | input false at 2400 s, where a start shows | 3 → 0 at 2400 s; 1 at 3000 s |
| E. Input false at frame 0, status on at frame 0 | 60 s frames | 0 at frame 0; high from 1500 s |
| F. Input held false for six frames | 60 s frames, starts every 120 s | 3 → 0 at 900 s; next count at 1320 s |
| G. A start every 900 s | each start reuses the slot whose age reaches W at that frame | high from 3600 s, steady |
| H. Changes on four consecutive frames | change lane | 1 … 4, high from 780 s |
| I. First mode differs from `pre_u_start` | change lane | 0 at frame 0 |
| J. Epoch clock, a frame one unit (2.4e-7 s) before W | t0 = 1.8e9 s | the start is out at that frame (inside the tolerance) |

A deadband crossing feeds the ring the same way. On `Hysteresis(uLow = -1, uHigh = 1)` → `Logical.Change`
with N = 10 and W = 1800 s: 47,050 frames, 9,350 crossings, 0 mismatches.

### The eight rules

The rule shapes have limits 3 to 7, W = 3600 s, and P from 0 to 3600 s. HP-0002 keeps its two
uncounted branches, and FCU-0001 its window gate. That is 23 frame patterns × 8 rules × 30 seeds:
5,520 runs and 11,381,617 degraded frames. Each was compared with the all-frames host of the same
clock. Today's eight graphs ran on the same patterns with 15 seeds, read the three-state way
(FAULT = `yFault`; CLEAR = not `yFault` and `yWindowValid`).

| Frames | v2 frames | v2 FAULT, all-frames clear | v2 CLEAR, all-frames alarm | v2 NO_EVAL | Today FAULT, all-frames clear | Today CLEAR, all-frames alarm | Today NO_EVAL |
|---|---:|---:|---:|---:|---:|---:|---:|
| 7 s | 3,702,861 | 0 | 0 | 4.1 % | 0 | 0 | 4.9 % |
| 60 s | 432,000 | 0 | 0 | 4.1 % | 0 | 0 | 4.9 % |
| 97 s | 267,227 | 0 | 0 | 4.3 % | 0 | 0 | 53.0 % |
| 300 s | 86,400 | 0 | 0 | 4.6 % | 0 | 0 | 64.6 % |
| 900 s | 28,800 | 0 | 0 | 4.6 % | 0 | 0 | 98.6 % |
| 60 s, ±45 % jitter | 432,000 | 0 | 0 | 4.2 % | 0 | 0 | 47.7 % |
| 30 s, 3 % drops | 838,226 | 0 | 0 | 96.6 % | 294 | 4,993 | 7.6 % |
| 60 s, 3 % drops | 419,057 | 0 | 0 | 85.8 % | 88 | 1,079 | 46.4 % |
| 300 s, 3 % drops | 83,841 | 0 | 0 | 43.3 % | 1 | 0 | 79.8 % |
| 60 s, gaps of 1 to 6 h | 269,120 | 0 | 0 | 23.3 % | 196 | 0 | 25.2 % |
| 60 s, restart without state | 258,480 | 0 | 0 | 7.0 % | 0 | 0 | 8.1 % |
| 60 s, re-anchor with elapsed time paused | 320,273 | 0 | 0 | 23.7 % | 3,650 | 3,952 | 6.7 % |
| event-driven, 2 % lapses | 106,771 | 0 | 0 | 34.4 % | 0 | 0 | 98.9 % |
| 60 s, 3 % drops, unflagged | 418,974 | 473 | 5,436 | 4.2 % | 64 | 830 | 46.8 % |
| 60 s, gaps, unflagged | 272,658 | 203 | 19,575 | 6.1 % | 88 | 0 | 26.6 % |

The full table has 23 patterns. The rows not shown (15, 30, 180 and 450 s; 300 s with jitter; 60 s
with jitter and drops; 300 s gaps) read 0 and 0 for v2. The last, 300 s with unflagged drops, reads
90 and 2,628.

- **Reading the table.** Today's NO_EVAL over 50 % from 97 s on means the rules whose sample period
  is shorter than the frame period never evaluate. Today's low NO_EVAL at 30 s with drops is
  bought with false clears: the guard does not see a dropped frame on a faster host.
- **The cost of v2.** It is the NO_EVAL under frequent flagged drops. A 3 % drop rate leaves a
  60 s host at NO_EVAL 86 % of the time.
- **Counted branch by time.** `High` was never true without more than N true events in
  (t − W − δ, t]: 0 frames on all 11,381,617. On the seven single-branch rules, `yFault` was never
  true without that at every frame of [t − P, t]: 0 frames.

### The committed cases

The 173 committed cases are 109 scenarios and 64 replay witnesses. They were replayed on today's
graphs and on v2.

- **Input.** The continuity input came from a scratch model of the helper: each frame takes the
  nearest scheduled instant of the case's clock, and the input is false when an instant was
  skipped.
- **Reading.** Three-state, as above.

133 cases change on at least one frame: 3,706 of 28,332 frames.

| Class | Cases | Change | Why |
|---|---:|---|---|
| Scenarios | 109 | 76 change, all at start-up only: CLEAR → NO_EVAL from W to W + P (887 frames). `yFault` is the same on every frame of all 109, and all 194 `yFault` expectations hold. | v2 waits W + P after a start. Today's held no-skip delay keeps the class default `delayOnInit = false`, so today reads clear from W, before persistence has had P to run. The P = 0 rules (29 scenarios) and four HP-0002 scenarios do not change. |
| `dropped_frame`, `two_dropped_frames` | 16 | 16: NO_EVAL → FAULT on 544 frames (14 cases), start-up on 82 | After a flagged gap the ring restarts from zero and alarms once more than N new events are seen; today's guard withholds the count for W. |
| `long_gap` | 8 | 8: NO_EVAL → FAULT on 145 frames (7), start-up on 61 | The same. |
| `restart` | 8 | 8: NO_EVAL → FAULT on 138 frames | Today's guard reads the restart as a skip and withholds the count for W; v2 counts from the restart. |
| `event_lost_in_dropped_frame` | 8 | 6, start-up only (71 frames) | The flagged gap keeps the lost events from a clear, as today. |
| `float_noise` | 8 | 3, start-up only (31 frames) | This helper reads 1e-7 s noise as on schedule. A one-frame-per-cell helper does not: frames 1e-7 s past each instant read as skips, and 947 frames go FAULT → NO_EVAL. |
| `jitter_across_grid` | 8 | 8: NO_EVAL → FAULT on 945 frames | Today is never valid: every other interval spans two sample instants. v2 counts by time. |
| `jitter_half_tick` | 8 | 8: FAULT → NO_EVAL on 802 frames | Frames 2 s and 598 s apart on a 300 s schedule leave an instant without a frame, so this helper flags a gap every 600 s. A helper that takes one frame per period cell does not: then 141 frames go NO_EVAL → FAULT instead. The tolerance is engine #1239's to set. |

The 24 clock-witness files (32 scenarios, 7,922 frames) retire with the sample period. 30 scenarios
change, and 26 of their 70 `yFault` expectations break.

- **Faster clocks.** Alarms move to the times the frames show (22 frames CLEAR → FAULT, 12
  FAULT → CLEAR), plus start-up (481 frames CLEAR → NO_EVAL).
- **Slower clocks.** v2 evaluates where today reads NO_EVAL: 878 frames to CLEAR, 202 to FAULT.

### The review's counterexamples from #283

All frames 300 s unless stated. HP-0002 has outside air at 10 °C for CE1 and −5 °C otherwise.

| Case | All-frames host `yFault` | Today, degraded | v2, degraded (gap flagged) |
|---|---|---|---|
| CE1: one-frame defrosts every 600 s from 3900 to 7500 s, defrost 9000 to 11700 s, frame 8700 dropped | 8100–8400, 10800–11400 | 8100–11400: FAULT on 6 frames where clear | 8100–8400, 11100–11400: one frame late, none wrong |
| CE2: delayed edge, defrost 7800–8400 and 8650–11000 s, frames 8400 and 8700 dropped | none | 10800: FAULT on 1 frame | none |
| CE2c: the same to 12600 s | 11400–12300 | from 10800: 2 frames early | from 12000: two frames late |
| #282 case 1: frame 19500 dropped, defrost 20100–24300 s | 22800–24000 | 22800–24000 | 22800–24000 |
| #282 case 2: restart at 50000 s without state | 53900–55100 | 53900–55100; clear from 56000 | 53900–55100; clear from 55400 |
| Item 4, AHU-0004: restart at 10800 s without state, eight changes an hour continuing | 7200–25200 | from 18300, never clear | from 17700, never clear |
| Item 3, RTU-0001: 97 s frames, a start every 480 s, frames 4850 and 4947 s dropped | v2 from 4365; today never (97 s > Ts) | never | 4365–4753, from 9215 |
| Item 5, AHU-0004: 60 s frames, a leave-and-return shown only by the dropped frame at 9000 s | 12600 | CLEAR at 12600 | NO_EVAL at 12600; unflagged, CLEAR at 12600 |

Item 5 in aggregate is the 30 s and 60 s drop rows above: today 4,993 and 1,079 false clears, v2 0.

## Cost

### Blocks and state

| Rule | Limit | P (s) | Today | v2, fixed limit | v2, tunable (N_max = limit) |
|---|---:|---:|---:|---:|---:|
| HP-0002 | 4 | 1800 | 40 | 43 | 56 |
| AHU-0004 | 7 | 3600 | 36 | 49 | 71 |
| FCU-0001 | 7 | 3600 | 45 | 50 | 72 |
| CHW-0009 | 3 | 0 | 81 | 30 | 40 |
| PMP-0004 | 4 | 0 | 81 | 34 | 47 |
| RTU-0001 | 6 | 900 | 83 | 44 | 63 |
| TOWER-0003 | 5 | 900 | 83 | 40 | 56 |
| HW-0001 | 4 | 900 | 35 | 36 | 49 |

Today's counts include the guard's 13 blocks, 14 where P > 0.

- **Growth with N.** The ring grows by 4 blocks per unit of N (fixed) or 7 (tunable), whatever the
  clock. Today's register grows with W/Ts.
- **State.**
  - v2: N + 1 timers of 5 words each, plus `OnCounter`'s 4.
  - Today: W/Ts + 1 `UnitDelay` of 5 words, and two `Sampler`s.
- **The hunting lanes.** VAV-0005 (more than 10 in 1800 s) needs 55 blocks per lane fixed and 86
  tunable. HW-0011 and VFD-0004 have two lanes of N = 6 each: 39 blocks per lane fixed.

### What a site sets

- **The continuity input.** Wired to the Engine helper with the host's declared schedule, or
  computed by the host to the same contract.
- **W and P.** Card parameters again. All N + 1 timers' `t` and `validWindow.delayTime` bind one
  sequence parameter W, and `persist` and `validPersist` bind one P. A card parameter's `cxf` may
  list several paths that a host sets together (SCHEMA).
- **The limit.**
  - Structural in the fixed form: a different limit is a different bundle.
  - A card parameter up to N_max in the tunable form.
- **Nothing else.** No sample period, tick band or host clock condition. The card states the
  observability bound and the window's ends.

### Breaking changes

All eight rules in one identity break, with the output pair, as #285 orders:

- a new input, the continuity point, on each rule;
- `yWindowValid` replaced by `yClear`;
- every content id changes;
- the register, guard and sample-period literals go;
- W and P return as card parameters;
- vectors gain the continuity column, and start-up validity expectations move from W to W + P;
- the clock witnesses retire, and the replay witnesses gain the continuity column;
- `tools/sampled_counter.py` gives way to the ring writer;
- SCHEMA's `delayOnInit = false` exception for the guard's no-skip delays goes, so every
  `TrueDelay` in a counter rule takes `true` again;
- W-10, W-11, W-12 and W-18 are rewritten for the ring;
- the mutants are regenerated.

### The continuity point, the dictionary and `oce-bind`

- **Dictionary.** The point has no building point behind it. Following `sample_ok`, it is a
  dictionary entry of class `oco:SoftwareSignal` with no component and a derivation that says the
  host computes it from its own observation schedule. It needs one entry in each family dictionary
  a counter rule uses, or one shared entry; the owner decides.
- **Binding profile.** A `software-signal` role, which SCHEMA defines as an `oco:` class with no
  physical mapping.
- **`oce-bind`.** It must report the input as host-provided, not as an unbound building point
  (engine #1239's last item). AHU-0023's `sample_ok` is the precedent.

### Hunting rules (#268)

**Can a deadband crossing feed the ring? Yes.**

- `Hysteresis(u − mean)` → `Logical.Change` is a pulse cone, like the change lane.
- Measured above: 47,050 frames, 0 mismatches. Whether to add a deadband is #260's decision 8, a
  separate issue.
- The crossing count then has no `MultiplyByParameter(k = W/tick)` and no tick band.

**The amplitude lane needs more than the ring (argued).**

- `MovingAverage` of |u − mean|, and the mean that defines a crossing, are not event counts.
  - They depend on the frames seen, and on the frame period until slice 12.
  - Across a gap they average a held value.
- So for soundness, not only for `yClear`, each moving average in the cone of `yFault` needs
  continuity over its window, `delta`. A mean of the deviation from a moving mean spans two.
  - This means `TrueDelay(2·delta, true)(C)` ANDed into the branches that read a moving average.
  - Validity then becomes `TrueDelay(P, true)` on `TrueDelay(max(W, 2·delta), true)(C)`.
- The #268 step measures this.

### What the Engine's planned slices change (argued)

- **Event iteration (#1166).** The ring's cone is acyclic, and each `when` condition rises at most
  once per instant. Event iteration resolves the order of [one instant](#one-instant-counter-slot-reset-count)
  as the settled-value rule does today. Unchanged. Step 7's OpenModelica run checks it.
- **Block-wise hold (slice 12).** The ring has no continuous input; `TimerAccumulating.u` is a
  constant. Unchanged. The hold note must say that a re-anchor sets the input false (engine #1239).
- **Sample instants between frames (#1167).**
  - The ring has no sampler. `passed` crossing W and the `TrueDelay` deadlines would be evaluated
    at their own instants between frames.
  - A frame then reads the same latched `passed` and the same delay outputs, because with constant
    inputs between frames both are monotone in elapsed time.
  - So v2's frame outputs do not change. Today's guard, and the host-period parameter decided
    earlier on #282, stop seeing dropped frames under #1167. That is the step-back's finding, not
    measured here.
- **The re-anchor call (#1167).** The host sets the input false at a re-anchor. Reset mode does not
  depend on whether elapsed-time blocks pause across it (measured above).
- **Engine #1190**, nominal sample instants for the host, is no longer needed by the counters.

## Build plan

The order of #285. Each step is one pull request unless stated.

1. **This note**, as a draft. *Proves:* the design and its measurements are written down where a
   reviewer can attack them.
2. **Adversarial review.** One independent reviewer, briefed to break the ring:
   - construct a frame list where it is not exact;
   - a `when` ordering that differs in OpenModelica;
   - a flagging pattern where `yFault` is unsound or `yClear` inexact.

   *Proves:* the claims survive someone trying to falsify them. Findings return to this note.
3. **The ring writer** (`tools/`, replacing `tools/sampled_counter.py`).
   - It writes the ring (fixed or tunable form), the continuity wiring and the validity chain, as
     AGENTS rule 5 allows.
   - Component evidence: the ring alone against the sampled reference on the frame patterns above,
     gated with the pinned `oce`, and cases A to J as fixtures.
   - Mutants that each must die:
     - one slot short;
     - the slot index off by one;
     - the reset taken off;
     - `passed` read from the wrong slot;
     - the old-end comparison inclusive;
     - the gap no longer resetting;
     - the P delay chained on the input alone (lesson 1);
     - HP-0002 gated with a held copy (lesson 2).

   *Proves:* the generated sub-graph is exact and each mutant is caught.
4. **SCHEMA and lints.**
   - the continuity point and its dictionary entry or entries;
   - a lint that a counter rule's ring equals the writer's output;
   - simpler witness rules: clock witnesses retire, and replay witnesses carry the continuity
     column;
   - the `delayOnInit` exception removed.

   *Proves:* no hand edit can drift from the proven component.
5. **The eight migrated rules move to v2** in the same identity break as the output pair. One
   sub-issue per group: the two change counters, the six start counters (HP-0002's two gates
   included).
   - Cards: the continuity contract, the window's ends, the observability bound, W and P
     parameters.
   - Vectors: the continuity column, start-up at W + P.
   - Witnesses: the 64 re-expressed, classes as [above](#the-committed-cases).
   - Fragments: identity and migration.

   *Proves:* every committed case is accounted for: unchanged, or changed for a stated reason.
6. **Hunting rules (#268) and the rest of #260** on v2: crossings into the ring, and the moving
   averages gated by continuity. *Proves:* the amplitude-lane argument above, measured.
7. **OpenModelica cross-check** of the ring component: the `when` chain, frame 0, saturation and the
   old end outside the dwell tolerance. *Proves:* the Engine and the CDL reference agree on the
   component.

**Engine side (#1239).** `docs/host-responsibilities.md` defines frame continuity. A helper above the
facade computes it, with tests for jitter tolerance and the first frame. `oce-replay`'s skip records
project into it. The hold note says a re-anchor sets it false. `oce-bind` treats a host-provided
input explicitly. The helper's jitter tolerance decides the `jitter_half_tick` witnesses. Steps 3
and 4 can start before #1239 lands, with the scratch helper model as a fixture; step 5 waits for it.

## Decisions needed

**The owner's:**

1. The continuity input's name, and one dictionary entry per family or one shared entry.
2. Fixed or tunable limit. The fixed form is smaller; the tunable form lets a site set the limit
   up to N_max, and its count output can be shown.
3. Whether reset (chosen here by measurement) stands for hosts with chronic drops. The
   alternative, keep, needs either a second host input or an Engine guarantee of real elapsed time
   across a re-anchor.
4. Whether `yCount` becomes an output where the tunable form is used.
5. FCU-0001's first-hour window gate: kept here, as the card's choice.
6. The helper's jitter tolerance, on engine #1239. A nearest-instant model loses the
   `jitter_half_tick` witnesses to NO_EVAL; a one-frame-per-cell model loses `float_noise`.

**The lead's:**

- block names and the writer's interface;
- the mutant list;
- the witness re-expression;
- the scratch helper model used until #1239 lands;
- the sub-issue split.

## Not verified

- No OpenModelica run of the ring (step 7). The `when` ordering under CDL is argued.
- Behaviour under the Engine's event iteration, block-wise hold and between-frame slices is argued,
  not measured.
- The helper of engine #1239 does not exist yet. A scratch model stood in for it. Its tolerance
  decides between the `jitter_half_tick` and `float_noise` classes: neither of the two models tried
  keeps both.
- The amplitude lanes of the hunting rules were not built.
- No independent review yet (step 2). Everything above was produced and measured by one author.

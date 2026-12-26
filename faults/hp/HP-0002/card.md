---
schema: ocl/card/v1
kind: fault
derived_from: null
id: HP-0002
name: Defrost cycle anomaly
equipment: hp
status: verified
phase: 2
method: rule
severity: 3
category: EFFICIENCY_LOSS
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §11, HP-0002"
  - "HVAC FDD Reference v1.0, Remediation Playbooks pp. 169-170"
  - "Barandier 2023"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [HP-0001, HP-0003, HP-0007, HP-0008]
playbooks: [heat-pump-faults]
operating_states: "heating mode, as the controller commands it; a stop of the compressor is no gate"
preconditions: "The controller must command heating mode; outside it defrost_status carries no information this rule can read. That is the only state of the unit that the host gates on. It reads the mode that the controller commands, never the reversing valve and never a mode that changes during a defrost, because each defrost would then close the gate. The end of a compressor run belongs to what this rule counts: the host keeps feeding the rule the live values and the counts and the alarm delay run on, because a rule that starts fresh at each run never completes its hour. While the compressor is off a quiet result is NO_EVAL. An alarm that ends only because the compressor stopped is 'not judged since', and cleared only after the rule has been judged without an alarm for 100 min in one run of the compressor; the minutes of several runs do not add up. When the controller leaves heating mode, the rule starts fresh once it commands heating again. The host must deliver a frame at every 300 s sample instant or more often (the clock condition), and must report NO_EVAL for the whole rule, its duration and mild-weather branches included, while yWindowValid is false. Clean defrost_status before the rule reads it: every off-to-on that a frame shows is a defrost, so a flag that drops out for a moment counts twice. A slower frame only samples fewer dropouts, and one that lands on a frame still counts. A frame interval that holds two sample instants skips one, and the count can then miss or merge starts, so yWindowValid stays false from the frame that reads the skip until the window and the alarm delay have passed from the next sample: 5700 s on a host that frames every 300 s, and less than two of its frame intervals longer on a faster host. It is false for the first hour after a start at t = 0, and for up to 6000 s after a start at any other time, one inside the first sample period included (5700 s after a start on a sample instant; less than two frame intervals longer on a faster host). A host that frames exactly every 300 s with timestamps that jitter across the sample instants skips on every other frame and reads NO_EVAL permanently. defrost_status must be the unit's own defrost-active flag, framed faster than its shortest cycle; a defrost shorter than one frame interval is invisible to the counter."
points:
  - Defrost_Status
  - Outside_Air_Temperature_Sensor
outputs:
  - name: yFault
    description: True while the combined defrost-anomaly signal has held continuously for 1800 s. More than max_defrost_frequency defrost starts in the trailing hour, counted at 300 s sample instants, a cycle reaching max_defrost_duration, or defrost at mild outdoor temperature can keep that signal true; read it only while yWindowValid is true
  - name: yWindowValid
    description: Evaluability output; true once the first hour's window has filled and no 300 s sample instant has been skipped for the window plus the alarm delay. False means NO_EVAL for the whole rule, its duration and mild-weather branches included, and yFault is uninterpretable
params:
  max_defrost_frequency:
    default: 4
    unit: "1/h"
    description: Defrost cycles per hour above which the cadence counts as excessive. The count is an integer and the comparison strict, so four cycles in an hour read clear and five alarm. It must stay below six, the most starts a 300 s frame can show in an hour
    cxf: freqHigh.t
  max_defrost_duration:
    default: 900.0
    unit: s
    description: "Continuous defrost time at which an ongoing cycle counts as overlong (15 min). It does not alarm yet: on its length alone, a defrost alarms only after 45 unbroken minutes, these 15 and the 30 of the alarm delay"
    cxf: tooLong.delayTime
  defrost_unnecessary_temp:
    default: 7.0
    unit: "°C"
    description: Outdoor temperature above which a coil should not need defrosting at all, so a cycle running here indicts the defrost sensor or board. Adopted from the reference's remediation playbook, not from its tunables table
    cxf: mildOat.t
energy_impact:
  affected_subsystem: HP heating efficiency during defrost
  savings_range: 3-10% heating energy from excessive defrost
  climate_sensitivity: heating-dominant
  runtime_estimation: "waste_kw ≈ defrost_fraction × hp_heating_kw, where defrost_fraction is the share of heating hours spent in defrost above the cadence the coil actually needs"
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:e80af9fa2c2bb18c33b5f8bc890b68f9b7a4e594714ff8ae49ae46a3d70bd53e"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:c84ae2ed5f59d27f551050c22b4a3efc"
  mutants: { caught: 6, total: 6 }
---

## Description

Defrost is a heat pump running backwards on purpose: the reversing valve swaps,
the outdoor coil becomes a condenser, and for five to fifteen minutes the unit
cools the outdoors with the heat it owed the building — usually with resistance
heat propping up the supply air so nobody notices. The question is whether the
unit is buying more of those minutes than the coil needs. There are three ways
to buy too many and the reference tests all three: cycling too often, a cycle
that will not terminate, and a cycle initiated where there is no ice to clear.
They share a fault code because they share a service call — somebody opens the
outdoor unit and looks at the coil, the defrost sensor, and the board. None of
it is visible from the space, which is what makes this a metered-energy fault.

## Detection Logic

```
count     = starts of defrost_status in ((k − 12)·300 s, k·300 s],
            held from the sample instant k·300 s to the next

too_often = count > max_defrost_frequency, unless a skip was read
            in the last 3900 s
too_long  = defrost_status held continuously for max_defrost_duration
needless  = defrost_status AND oat > defrost_unnecessary_temp

yFault       = (too_often OR too_long OR needless) sustained continuously for 1800 s
yWindowValid = an hour since start, and no skip read in the last 5700 s
                          (false ⇒ host reports NO_EVAL for the whole rule)
```

Block graph (`graph.cxf.jsonld`):

![HP-0002 block graph](diagram.svg)

The frequency branch is the sampled start counter RTU-0001 uses, at a 300 s
sample period. `startCount`, an `Integers.OnCounter` whose reset is a constant
false, counts every rise of `defrost_status` since start; `startNow` samples
that count at each 300 s instant and the twelve `UnitDelay` stages hold it one
to twelve instants back, so `startInWindow`, the count now less the count
twelve instants ago, is the number of defrost starts in the trailing hour as of
the latest sample instant. It is a difference of two whole counts, exact, and
`freqHigh` compares it as an Integer and strictly, so four cycles an hour read
clear and five alarm. Because a start needs a frame without defrost before a
frame with it, the fastest observable cadence is one start every two frames,
6/h at a 300 s frame.

The guard reads a frame interval that holds two sample instants as a skip, as
RTU-0001's does: such an interval shifts the register once for both, so the
oldest stage is older than an hour and the window can over-count until the gap
has left it. `guardNoSkip` keeps the frequency branch off the `Or` tree until a
window has passed from the next sample, 3900 s from the frame that reads the
skip, and `guardNoSkipHeld` holds `yWindowValid` false for the window, one
sample period and the alarm delay, 5700 s, so a persistence timer that the skip
restarted cannot report clear while the true verdict is an alarm. Those are the
figures on a host that frames every 300 s; the preconditions give the bound on a
faster host. The guard gates only the frequency branch, but `yWindowValid`
covers the whole rule: the duration and mild-weather branches read no count,
and still report NO_EVAL with it. `defrost_overlong` alarms at 2700 s, inside
the first hour, and the host reports that alarm from 3600 s. Per-branch
validity is a follow-up the design note records.

`tooLong` needs no counting: a `TrueDelay` on `defrost_status` matures when one
cycle has run continuously for `max_defrost_duration` and falls the instant the
cycle ends — inclusive at its boundary, where the two threshold comparisons are
strict. The alarm delay comes after it, so a defrost must last 45 unbroken minutes to
alarm on its length alone. Replayed at 0 °C, one of 40 minutes is silent, and so is one of
16 minutes in every hour; one that does not end alarms 45 minutes after it began. A flag
that drops for one frame starts the 45 minutes again, and with a drop every 40 minutes a
defrost that never ends stays silent.

`mildOat` and `needless` are the third branch, and the conjunction
matters: a mild outdoor temperature is not a fault and a defrost cycle is not a
fault; a defrost cycle *at* a mild outdoor temperature is. `persist` applies the
reference's single 30-minute delay once, after the `Or` tree, so the branches
accumulate rather than each having to persist alone.

The sample period (300 s), the twelve stages, the window (3600 s) and the alarm
delay (1800 s) are literals in the graph, not card parameters. A sample period
on its own would silently give a window of twelve times the new period, and the
guard's held delay, `guardNoSkipHeld`, is the window plus the alarm delay,
5400 s: an alarm delay retuned on its own would leave `yWindowValid` true for
the difference while a restarted timer reads clear. A site that needs another
sample period, window or alarm delay asks for a variant of this rule.
[Engine #1228](https://github.com/jscott3201/open-control-engine/issues/1228)
asks for the derived parameter that would let one card parameter set both
delays.

## Possible Diagnoses

1. Outdoor coil heavily fouled or iced — the coil genuinely needs the cycles it
   is taking, and the fix is cleaning rather than controls
2. Defrost sensor failure — the one cause that can produce all three branches,
   since it both initiates cycles that are not needed and fails to terminate
   the ones that are. A cycle that ends late alarms on its length only after 45
   unbroken minutes
3. Defrost control board malfunction, including a time-initiated defrost timer
   left at a setting the manufacturer no longer recommends
4. Refrigerant charge issue — low charge lowers coil temperature and brings on
   frost that would not otherwise form, showing here as cadence rather than as
   capacity (HP-0001 is the rule that sees it as capacity)

## Energy Impact

EFFICIENCY_LOSS, MEDIUM confidence, PROXY_ESTIMATION. Every defrost cycle costs
twice — the heat pulled back out of the building, plus the supplementary heat
brought on to cover the gap — and the reference puts the excess at 3–10% of
heating energy. `waste_kw ≈ defrost_fraction × hp_heating_kw` scales the unit's
heating draw by the share of hours spent in unnecessary defrost. PROXY, and
MEDIUM, for the same reason: the cycle counts are solid but the share of them
that was unnecessary is an inference, and a coil that is genuinely icing is
being correctly served by cycles this rule flags. Heating-dominant, worst in the
humid part of the season around 0–5 °C where frost forms fastest.

## Emissions Impact

Scope 2, PROXY_EMISSIONS, MEDIUM confidence; typically 200–1,500 kg CO₂e/yr from
excess defrost energy. All electric — compressor plus whatever supplementary
heat covers the cycle — so the avoided-emissions basis is the marginal operating
emissions rate (MOER). Cold mornings are both when the fault costs most and when
the grid is dirtiest, which pushes the marginal figure above the average one.

## Deviations

- **`comp_status` is dropped from the points list.** The reference's Required
  Points row lists it but its equation never uses it — all three branches read
  `defrost_status` and `oat`. The operating state is the heating mode that
  the controller commands, whether the compressor runs or not. Operating states
  are declared in frontmatter here rather than binding a point the graph ignores,
  and the host needs the compressor status only to hide a quiet result while the
  compressor is off. Precedent: VAV-0001 drops `zone_airflow`, AHU-0029 drops
  `oat`.
- **`defrost_unnecessary_temp` has no default in the reference's tunables
  table** — the card names it in the equation and then lists only the other
  three. The 7.0 °C shipped here comes from the same document's remediation
  playbooks; the library's heat-pump playbook repeats it in Step 1, item 4
  (defrost should not be needed above 7 °C / 45 °F).
- **A trailing-hour count read at 300 s sample instants, because the block set
  has no windowed counter.** `Integers.OnCounter` counts from start, and the
  register differences it against its own samples, so "cycles in the trailing
  hour" is a rolling count, not the tumbling count a host-driven hourly reset
  would give, whose verdict would depend on where the boundary fell. A defrost
  start enters the count at the first sample instant at or after it and leaves
  twelve instants later. On a host that frames faster than 300 s, an onset or a
  clear is therefore reported up to one sample period, less one frame, late.
  RTU-0001, AHU-0004 and FCU-0001 count with the same register and guard,
  written by `tools/sampled_counter.py`.
- **The clock condition replaces `count_scale`.** The host must deliver a frame
  at every 300 s sample instant or more often (preconditions). A faster host
  keeps the 300 s resolution and needs no setting, so the silent failure of a
  `count_scale` left at 12.0 on a 60 s tick, which read a fifth of the true
  cadence, is gone, and `count_window` and `count_scale` are retired. The
  counter reads every frame, though, so a host that frames every few seconds
  also counts a flickering flag as defrosts. Replayed with three defrosts an
  hour and a flag that drops out for 10 s in each: at 5 s frames it always
  alarms. At 30 s and 60 s frames it alarms when the dropout lands on a frame,
  as 120 s into each defrost, and not when it falls between two. So clean such a
  flag before the rule reads it.
  The rule formerly accepted any regular tick under 450 s with `count_scale` retuned; a
  host on a regular tick between 300 and 450 s now skips often enough to read
  NO_EVAL most of the time, and in a 100-hour run one at 325 s or slower never
  reads valid. A slower host or a dropped frame skips a sample instant, and the
  count can over-count until the gap has left the register, so a clear verdict
  stays trustworthy and an alarm does not. The guard reads the skip, withholds
  the alarm and reports NO_EVAL for 5700 s. A host that frames exactly every
  300 s with timestamps that jitter across the sample instants reads a skip on
  every other frame and NO_EVAL for good: it fails safe, and
  `replay-jitter_across_grid` shows it. The witnesses under
  `evidence/HP-0002/witnesses/` run the rule at 60 s, 306 s and 600 s frames,
  and replay one and two dropped frames, a gap, a start lost in a dropped
  frame, a restart, jitter and float noise.
- **Sampling floor on the point itself.** A defrost cycle shorter than one
  frame interval is invisible to the counter — the point may never be sampled
  true. The point dictionary flags this on `defrost_status`; at a 300 s frame
  against a 5–10 minute cycle the margin is thin, and a host that can afford a
  60 s frame should take it, which needs no setting.
- **The start-up NO_EVAL is a bound.** A start at t = 0 reads valid from
  3600 s. A start at any other time reads a skip: on a sample instant at its
  first frame; between two instants at its first frame and again at the first
  frame after the next instant, because `guardIndexPrev` holds its start value
  until then; inside the first sample period at that later frame only, so it is
  a start at another time, not at 0. `yWindowValid` then turns true the window
  and the alarm delay, 5400 s, after the first sample that reads no skip: 5700 s
  after a start on a sample instant and 6000 s after one between two or inside
  the first sample period, on a host that frames every 300 s
  (`replay-restart`, `replay-jitter_half_tick`), and less than two of its frame
  intervals later on a faster host.
- **The first hour is a lower bound, not an extrapolation.** Every stage starts
  at zero, so until an hour has passed the window counts the defrost starts
  since start and never extrapolates a rate: a first start at 300 s reads one.
  The rule's earlier moving-average counter divided by elapsed time and read
  that start as 12/h, and it relied on the host's first-hour NO_EVAL to hide the
  extrapolated rate; `yWindowValid` now carries that NO_EVAL. No scenario's
  verdict moved with the counter.
- **The duration branch is inclusive at its boundary, where the reference is
  strict.** The reference writes `defrost_duration > max_defrost_duration`, but
  `Logical.TrueDelay` asserts when accumulated true-time *reaches* `delayTime`,
  so the realized test is `≥`. Observable resolution is one frame either way,
  and the timer restarts from the next rising edge rather than resuming.
- **Strict `>` on the other two thresholds.** The frequency comparison is on an
  Integer, exact at the boundary: exactly 4 cycles an hour reads clear and 5
  alarms. CDL Reals has no `GreaterEqual`, so a cycle at exactly 7.0 °C does not
  count as needless, a measure-zero boundary on a real-valued signal.
- **The third branch cannot reach a verdict on its own at the reference's
  defaults**, and that is arithmetic rather than a wiring choice. `needless` is
  true only while a cycle runs, the single alarm delay is 30 minutes, and a
  normal defrost is 5–15, so a cycle long enough to fill the persistence window
  has already tripped the duration branch. What the branch contributes is
  timing — it starts the clock at the beginning of a mild-weather cycle, landing
  the alarm 900 s sooner — which is why repeated mild-weather defrosting is
  reported through the frequency branch instead. Calling unnecessary defrost on
  its own evidence needs an alarm delay below a typical cycle length, at the
  cost of twitchier other branches, and the delay is now a literal, so that is a
  variant of this rule.
- **One alarm delay on the disjunction, not three.** The reference states a
  single 30-minute delay for the card and this rule applies it once, after the
  `Or` tree, so a cycle that is both overlong and needless does not need each
  branch to persist separately — only their union.
- **Frame 0 is not counted.** `OnCounter` does not count a trigger that is
  already true at initialisation, the execution profile's frame-0 rule, so a
  unit already in defrost at load is not a start (`defrost_overlong`). The
  rule's earlier `Logical.Edge`, whose `pre_u_start` gave a spurious start at
  load, is gone with the moving average.
- **The alarm delay is fixed at 1800 s.** The card offered it as the parameter
  `alarm_delay`; here it is a literal, for the reason under Detection Logic, and
  a site that retunes it asks for a variant.
- `delayOnInit = true` on `persist` and `tooLong` (CDL default `false`), the
  library's standing choice, and both matter here. On `tooLong` a defrost
  already running at load is timed from the controller start rather than
  assumed to have run forever: at `false` `defrost_overlong` would alarm at
  1800 s instead of 2700 s. On `persist` a unit already in defrost at a mild
  outdoor temperature at load waits out the full 30 minutes: at `false`
  `mild_oat_advances_the_alarm` would alarm on the first frame. The count cannot
  reach `persist` at load, since it is zero on the first frame.
  `guardFull.delayOnInit = true` matters too: at `false` its constant-true input
  would pass on frame 0 and the window would read full when it was empty.
  `guardNoSkip` and `guardNoSkipHeld` keep the class default `false`, the
  exception SCHEMA.md states for the guard's no-skip delays: their input is the
  absence of a skip, which a start at t = 0 has from its first frame and a
  start at any other time reads as a skip. At `true` they would hold the
  frequency branch back for the first hour and keep `yWindowValid` false for
  the first 5400 s.
- Operating state (heating mode) is declared in frontmatter for host enforcement
  rather than encoded in the block graph. Severity 3 and `method: rule` are the
  reference's chapter 11 card; its §5.8.4 index carries no severity column.
- The reference publishes no test vectors. Every scenario in `vectors.json` is
  authored from the equation, and each window agrees with a model of the rule as
  this card states it, written apart from the engine, and with a replay of the
  graph at the pinned engine. The start-versus-completion scenario waits for the
  counting window to fill, so its timing follows directly from the starts in
  each trailing hour.
- `seven_starts_alarm_for_one_tick` asserts the exact expiry ticks of
  `guardFull` at 3600 s and of `persist` at 8400 s, and
  `defrost_released_one_tick_later` that of `persist` at 2700 s.

## Notes

The three branches point at different service work even though they share a
playbook. Cadence with normal-length cycles is a coil or a charge problem; a
cycle that will not terminate is the defrost sensor or the board, and the branch
most likely to be a single failed part, but it shows here only from 45 minutes on;
cycles at mild outdoor temperatures are almost always the sensor reading low. Step 3, item 3 of the
[heat-pump-faults](../../../playbooks/heat-pump-faults.md) playbook covers those checks. Its resolution test (Step 4, item 3) is deliberately stricter than this alarm — under
4 cycles/h *and* under 10 minutes each over 48 h, so a unit with four evenly spaced 14-minute cycles per hour in cold weather
is within the count and duration limits but spends 56 of every 60 minutes
in defrost. Check HP-0001 on the same unit before ordering a
coil cleaning: low charge frosts a coil sooner, and if both rules fire the
charge is the more likely root cause and the cheaper one to verify.

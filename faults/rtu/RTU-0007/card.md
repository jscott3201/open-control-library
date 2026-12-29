---
schema: ocl/card/v1
kind: fault
derived_from: null
id: RTU-0007
name: Condenser airflow restriction (fouling)
equipment: rtu
status: verified
phase: 2
method: statistical
severity: 3
category: EFFICIENCY_LOSS
confidence: MEDIUM
estimation_method: BASELINE_COMPARISON
source:
  - "HVAC FDD Reference v1.0 §11 — this chapter's condenser card (listed pre-renumbering as RTU-FC-100): the condenser-split equation, the 30% relative-excess threshold, the 15-minute compressor-runtime gate, the four diagnoses, and the 5-15% compressor-energy band"
  - "HVAC FDD Reference v1.0, Remediation Playbooks (pp. 168-169), original step numbers (the library playbook is renumbered): original Step 1.3 (measure leaving-condenser-air minus OAT against the baseline for the current stage and OAT; a 30% or greater increase indicates fouling), original Step 2.3 (coil, fan motor, blade, adjacent-unit recirculation, in that order) and original Step 3.3 (confirm the split back within 20% of baseline)"
  - "PNNL-23790 — the RTU AFDD algorithm report the rest of this chapter binds (AFDD0 in RTU-0003, AFDD1/AFDD3 in RTU-0004, AFDD4/AFDD5 in RTU-0005, AFDD6 in RTU-0006), cited here for its refrigerant-side fault studies; this condenser test is not one of its numbered algorithms"
  - "Catrini & Piacentino (2023) — packaged-unit fouling measurements (13.3% capacity reduction, up to 47% additional fan power, on the fouled/airflow-restricted units studied); cited here only as evidence that a coil-side restriction shows up as a temperature split, not as an energy figure for this rule"
  - "PNNL EEM-23 (advanced RTU controls, 3–11% electricity) — a retrofit-package population estimate sometimes mapped to this finding; not an energy claim for this rule and not carried in savings_range"
  - "BEE/Devki Energy Consultancy, Best Practice Manual: HVAC Chillers (2006) §2.5.2 — a water-cooled-chiller lift thumb-rule formerly used in runtime_estimation; removed (see Deviations), retained here only as the record of that former proxy"
  - "points/rtu.points.json cond_split_baseline — the host-fitted baseline contract (per-stage curve against OAT, published at or above min_baseline) that this rule divides by, and cond_leaving_temp, whose not-assumed presence on a packaged unit was the second half of the original deferral"
  - "Sibling precedent: RTU-0002 (relative-degradation ratio against a stage baseline, statistical method label, evaluability output), CHW-0005 (host-derived point the graph cannot see behind), HP-0004 (compressor settling as a runtime gate)"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [RTU-0002, HP-0004, RTU-0011]
playbooks: [rtu-compressor-refrigerant]
operating_states: "mechanical cooling, compressor running and settled — one instance per unit, each carrying that unit's own fit. The rule's yRuntimeOk covers the settling half of that state in-graph."
preconditions: "cond_leaving_temp must read the air LEAVING the condenser coil, not the air entering it: entering-air is outdoor air, so a probe on the wrong side of the coil reduces the split to sensor error and the rule goes permanently silent. Most packaged units carry no such sensor at all — a strap-on or discharge-plenum probe is the usual retrofit, and its radiation shielding matters, because an unshaded probe in the condenser discharge reads the sun as fouling. cond_split_baseline must be this unit's own fit against its own stage and OAT, refreshed after any coil cleaning or fan replacement, and the host must publish it at or above min_baseline (0.1 K). A baseline below that floor, zero and negative values included, is never divided by: the graph sets yBaselineInvalid true and raises yFault on purpose once yRuntimeOk is true, so read yBaselineInvalid before sending anyone to the coil. oat sits on both sides of the test — it makes the split and it selects the baseline — so a biased outdoor-air sensor moves both and the graph cannot see it; shield and calibrate it before trusting a marginal finding. The host must additionally hold evaluation off across a compressor STAGE change: comp_status does not move when a unit stages 1 to 2, so yRuntimeOk stays armed while the published baseline switches instantly and the physical split takes minutes to follow. During these minutes the host reports NO_EVAL but keeps feeding the graph the live values, so that the 15 min of yRuntimeOk run on. The settling time is a site value that covers the longest normal transient; if it is not known, the verdict is NO_EVAL after such a change. A settling time that is too short gives false alarms, and gives them at once, because this rule has no alarm delay. After every other gate, such as a stop of the compressor or a missing reading, the rule starts fresh. Condenser fan speed must be at its normal control point for the conditions — a head-pressure control that is deliberately slowing the fan on a cool day widens the split by design, and that is not this fault. Evaluability is signalled in-rule by yRuntimeOk; when it is false the verdict is NO_EVAL, not a clean coil. yBaselineInvalid is not an evaluability gate: it explains yFault and never blocks it. On an idle unit whose fit publishes 0 while the compressor is off it is true with yFault false, which needs no action."
points:
  - Condenser_Leaving_Air_Temperature_Sensor
  - Outside_Air_Temperature_Sensor
  - Condenser_Air_Temperature_Split_Baseline
  - On_Off_Status__Compressor
outputs:
  - name: yFault
    description: True while the condenser split has exceeded the host's published baseline by more than fouling_threshold, or while that baseline is below min_baseline (yBaselineInvalid true), on a compressor that has been running continuously for at least min_compressor_runtime
  - name: yRuntimeOk
    description: Evaluability signal — true when comp_status has been continuously true for min_compressor_runtime, the settling time below which the split says nothing about the coil. False means NO_EVAL and the host must ignore yFault
  - name: yBaselineInvalid
    description: "Sub-condition flag — true while the host's published baseline is below min_baseline. It explains a true yFault, which is then an alarm about the baseline and not about the coil. It is not an alarm by itself and does not wait for yRuntimeOk, and false never blocks the verdict"
params:
  fouling_threshold:
    default: 0.30
    unit: "1"
    description: "Fractional excess of the measured condenser split over the host's baseline that counts as a restriction (0.30 = 30% wider than expected). The reference's own number, and the one original Step 1.3 of its playbook states for the field measurement. Carried as a fraction, not a percentage, because the graph compares it against a dimensionless quotient — a host that sets 30 here disables the rule."
    cxf: excessHigh.t
  min_compressor_runtime:
    default: 900.0
    unit: s
    description: "Continuous compressor runtime before the split is read (15 min). Head pressure and condenser discharge climb for minutes after a start, so a unit that just came on looks restricted; this is a settling gate, not an alarm debounce, and it drives yRuntimeOk. Same 15 minutes RTU-0002 and HP-0004 require after a start or a capacity step, and the reference's own figure."
    cxf: runtimeOk.delayTime
  min_baseline:
    default: 0.1
    unit: K
    min: 0.1
    range_basis: "A library choice: 0.1 K is at most 1% of the 10 to 16 K splits of a working condenser, so no real fit is this small, and the quotient of any real temperatures stays finite."
    description: "Smallest published baseline the rule divides by. A library choice, not a reference figure: 0.1 K is at most 1% of the 10–16 K baselines the ordinary vectors use, so it does not touch a normal fit, and it is large enough that the quotient of any real temperatures stays finite. A host may raise it and not lower it: with a floor of 0 a baseline of 1e-310 passes the test, the division overflows and Checked execution refuses the frame. It is not a plausibility limit for a site's fit (see Deviations)."
    cxf: baselineLow.t
energy_impact:
  affected_subsystem: RTU compressor — condensing pressure lift
  savings_range: "No generic savings range claimed for this finding. The former 5–15% of compressor energy band is a reference-chapter figure for this fault and the PNNL EEM-23 3–11% figure prices an advanced-RTU-controls retrofit package, not this fault; neither is carried as a site prediction here."
  climate_sensitivity: cooling-dominant
  runtime_estimation: "Matched metering only: metered compressor power during flagged hours against a comparable clean-coil counterfactual at matched load, stage and OAT; the waste is the metered difference. Leave out hours with yBaselineInvalid true, which say nothing about the coil. No multiplier estimate is offered — an air-side split does not establish refrigerant-side lift, a per-degree power sensitivity, or which power basis (current faulted vs baseline corrected) a fraction would multiply (cf. RTU-0008/RTU-0009). Without matched metering this finding is qualitative."
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:7b291d58ef15a2bd44463f5f3962fcb0355bef92925b2afa32a20cb8c16703b5"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:b588df51dd58b0840d4b426be91ed6fc"
  mutants: { caught: 10, total: 10 }
---

## Description

An air-cooled condenser rejects heat by warming the air it pulls through the
coil, so the split between leaving air and outdoor air is a signature of how
much air moves across how much clean fin area. Restrict either and the same heat
leaves in less air: cottonwood seed matted into the fins, a fan motor losing
speed, a bent blade, a discharge hood aimed so the neighbouring unit's hot air is
drawn back in. The split widens, head pressure climbs with it, and the
compressor pays for the extra lift every hour the unit cools — without missing a
setpoint, which is why nobody on the ground notices. Two temperatures and a
baseline is the whole measurement, and the baseline has to come from the host:
the split a healthy unit makes depends on both compressor stage and outdoor air.

## Detection Logic

```
condenser_split = cond_leaving_temp − oat
relative_excess = (condenser_split − cond_split_baseline) / divisor
divisor         = 1 K if yBaselineInvalid else cond_split_baseline

yBaselineInvalid = cond_split_baseline < min_baseline
                   (true ⇒ a true yFault is about the baseline)

yRuntimeOk = comp_status held continuously true for min_compressor_runtime
             (false ⇒ host reports NO_EVAL)
yFault     = (relative_excess > fouling_threshold OR yBaselineInvalid) AND yRuntimeOk
```

Block graph (`graph.cxf.jsonld`):

![RTU-0007 block graph](diagram.svg)

`runtimeOk` is the only timer, and it debounces the compressor rather than the
ratio: it asserts exactly 900 s after comp_status rises, any stop restarts it,
and once armed `yFault` follows the split tick by tick with no persistence of
its own (`excess_flickering_across_the_threshold_chatters` pins that). The
`delayOnInit = true` house choice makes a compressor already running at engine
start wait out the full window, which is the right reading here — the rule
cannot know how long that machine has been on.

`baselineLow` guards the division before it. While the published baseline is
below `min_baseline`, `denominator` feeds the divider 1 K, so no finite baseline
makes Checked execution refuse a frame, and `alarm` raises the fault on purpose
whatever the split reads. At or above the floor the baseline passes through
unchanged and the verdict is the plain quotient's: against a 10 K baseline a
13.0 K split stays silent and 13.01 K alarms.

`yBaselineInvalid` explains a true `yFault`; it is not an alarm by itself. It
does not wait for the runtime gate, and `yFault` does. An idle unit whose fit
publishes 0 while the compressor is off therefore shows it true with `yFault`
false, which needs no action.

Both comparisons are strict. A baseline exactly at the floor keeps the contract
and is divided by; a split exactly 30% wide reads healthy, bit-exact for a
baseline of 10.0 and a split of 13.0. The vectors pin both sides of each.

## Possible Diagnoses

1. Fouled condenser coil — cottonwood seed, leaves, grass clippings, or roof
   grit matted into the fins. The most common cause, the cheapest to confirm
   (look at the coil from outside the unit) and the cheapest to fix
2. Condenser fan motor degradation — a failing motor or slipping mount turning
   the same blade slower, which moves less air across a coil that is clean
3. Blade damage or obstruction — a bent or cracked blade, or something set down
   on the condenser guard; the split widens the same way as a fouled coil
4. Hot-air recirculation from an adjacent rooftop unit discharging into this
   unit's condenser intake. The coil is clean, the fan is fine, and the fix is
   sheet metal rather than service — indistinguishable from causes 1-3 on this
   signal, and the one to suspect when a cleaned coil does not clear the alarm
5. Neither: an unshaded leaving-air probe, a biased outdoor-air sensor, or a
   baseline fitted while the coil was already dirty. Rule these out first —
   they cost nothing and the third one silences the rule permanently
6. A broken baseline: `yFault` with `yBaselineInvalid` true means that the host
   published a value below `min_baseline`. Correct the fit; the coil has not been judged

## Energy Impact
EFFICIENCY_LOSS, MEDIUM confidence, BASELINE_COMPARISON. Matched metering
only: metered compressor power during flagged hours against a comparable
clean-coil counterfactual at matched load, stage and outdoor-air
temperature; the waste is the metered difference. Hours flagged while
`yBaselineInvalid` is true say nothing about the coil and are left out. No
multiplier estimate is offered — the excess air-side split the graph computes
does not establish refrigerant-side lift, a per-degree power sensitivity, or a
power basis to multiply (current faulted vs baseline corrected give different
forms, as in RTU-0008/RTU-0009), so the former `compressor_kw × 0.025/K × excess-split`
proxy is removed rather than re-based. No generic compressor-energy
percentage is claimed for this finding. Without matched metering the
finding is qualitative. Cooling-dominant, and worst on design days when
the condenser is already working hardest.

## Emissions Impact
Scope 2, PROXY_EMISSIONS, MEDIUM confidence; no annual figure is claimed (the
former range was carried by analogy from RTU-0002 and is removed). The waste
is compressor/fan electricity: convert the host-estimated kWh change at the
marginal operating emissions rate (MOER) for the flagged hours.

## Deviations

- **The deferral was resolved by the point dictionary, not by new blocks.**
  `faults/rtu/README.md` carried this rule as deferred because its baseline is a
  function of two variables (stage and OAT) and the block set expresses no
  baseline curve. Publishing the fit as the host-derived point
  `cond_split_baseline` moves that curve out of the graph entirely, as CHW-0005
  and HP-0004 do with derived saturation temperatures.
- **The stage dependence lives in the host fit, so `comp_stage` is not a point
  of this rule.** The baseline the host publishes already answers "which stage",
  and re-deriving the stage in-graph would add a binding and a block for
  information the rule cannot act on. The cost is real and declared in
  `preconditions`: a 1-to-2 stage-up switches the baseline instantly while the
  physical split takes minutes to follow, and nothing in-graph holds evaluation
  off across it.
- **`comp_status` is the runtime gate, not `comp_stage > 0`.** The gate asks one
  question — is a compressor running — which `comp_status` answers directly.
  This rule may use an explicitly documented any-running aggregate while the
  integer route needs an `Integers.GreaterThreshold` to reach the same boolean.
  The dictionary's OR-undercount warning is about counting starts (RTU-0001),
  not about whether anything is running, so it does not bite here.
- **The TrueDelay sits on the compressor condition, not on the fault
  condition.** Settling is a property of the machine, not of the finding: a
  timer fed the AND would restart its clock every time the split dipped under
  the line, so a marginal unit could run all afternoon and never complete a
  window it had physically earned in the first 15 minutes. The consequence is
  that `yFault` has no debounce of its own.
- **No `alarm_delay` was invented to supply that debounce.** The reference names
  two parameters, and `min_baseline`, the third here, guards the divisor and is
  not a delay. The arithmetic supports the choice:
  ±0.5 K of sensor error on a 14 K baseline is ~3.5% of the ratio against a 30%
  line, so the decision is not normally made on noise. A unit that genuinely
  oscillates across the line will chatter, which the vectors pin rather than
  hide, and the host's alarm layer is where that hold-off belongs.
- **The divisor is guarded, and a broken baseline alarms on purpose.** Checked
  execution, the engine's host default, refuses a frame whose quotient is not
  finite, so a zero baseline used to stop the rule there and alarm only in
  Reference mode
  ([#329](https://github.com/jscott3201/open-control-library/issues/329)). The
  other guarded rules stay silent when they cannot judge
  ([#322](https://github.com/jscott3201/open-control-library/issues/322)),
  because their zero divisor is normal operation. This one is a host error that
  silence would hide.
- **Behaviour change: every baseline below `min_baseline` alarms once the
  compressor has run long enough, whatever the split.** A baseline that small
  cannot be a real fitted split, so the alarm asks someone to fix the published
  value. A negative baseline read silent for every positive split and now alarms.
  A small positive one alarmed for an ordinary split and stayed silent for a
  small one: 0.05 K with no split was silent and now alarms. At or above 0.1 K
  nothing changes.
- **The floor is an arithmetic limit, not a plausibility check.** A baseline of
  0.5 K passes it, and an ordinary split then alarms with `yBaselineInvalid` false, as
  `small_baseline_above_the_floor_alarms_without_the_flag` pins. Judging whether
  a fit is right for the unit stays with the host.
- **No shipped mutant removes the safe divisor alone.** Removing the `Switch`,
  setting `one.k` to 0, or feeding `denominator.u1` from the baseline changes no
  output in Reference mode, where `oce verify` replays the mutants: the alarm masks the
  non-finite quotient. Each shows only in Checked execution, as refused frames.
  `baseline_guard_removed` drops the switch and the alarm together. A safe divisor
  that reaches above the floor does show there: `divisor_at_least_one_kelvin` and
  `divisor_switched_at_two_tenths` stay silent on a 0.14 K split over 0.1 K.
- **Strict `>` where the reference's playbook is inclusive** ("a 30% or greater
  increase indicates fouling"). The rule uses a strict threshold, so a split
  exactly 30% over baseline reads healthy. The disagreement is measure-zero on a
  real-valued signal and both sides are pinned, one of them bit-exact.
- **`method: statistical` describes where the baseline comes from, not what the
  graph does** — RTU-0002's stance, and more literally true here: the fit is
  regressed from this unit's own clean-operation history rather than adopted
  from a population, which is also why `estimation_method` is
  `BASELINE_COMPARISON` rather than RTU-0002's shipped constants.
- **The sensor half of the original deferral is not resolved, only declared.**
  A condenser leaving-air sensor is not assumed present on a packaged unit, so this rule is
  retrofit-gated in a way none of its RTU siblings are; the point dictionary
  says so and `preconditions` repeats it. A library that shipped this rule as
  broadly deployable would be overstating what a typical RTU can bind.
- **No proxy estimator is offered; matched metering only.** BEE 2006
  §2.5.2's 2–4% of compressor power per °C of lift is stated for water-cooled
  machines; applying it to a DX rooftop unit via an air-side split needs a
  power basis (current vs baseline) the multiplier form left ambiguous, so
  the former proxy is removed from `runtime_estimation` outright rather than
  re-based. The reference's former 5–15% band is likewise removed from
  `savings_range`; the estimate is matched metered compressor power against
  a comparable clean-coil counterfactual.
- **The playbook's resolution target is tighter than this rule's alarm.** In
  `rtu-compressor-refrigerant`, Step 4 "Confirm resolution", item 3 "Condenser fouling",
  confirms the fix at the split returning within 20% of baseline while the
  rule alarms at 30%, so a coil cleaned back to 25% over clears the alarm
  without being fixed — the same trap as for RTU-0002 (Step 4 "Confirm
  resolution", item 2 "Low cooling capacity"). The playbook carries this fault in its Applies-To row and also in
  Step 1 "Verify the fault", item 5 "Condenser fouling", which reads
  `yBaselineInvalid` before the split, and Step 3 "On-site service", item 3
  "Condenser fouling".
- **`clusters: []` and `suppressed_by: []`, both deliberate.** CLU-10
  (condenser-side degradation) is the water-side syndrome behind a shared
  cooling tower; an air-cooled packaged condenser shares no loop with it, so
  membership would be a false neighbour. And no rule in this family adjudicates
  `oat` or `cond_leaving_temp` — RTU-0003's AFDD0 consistency check covers
  `sat`/`mat` — so there is nothing honest to be suppressed by. Both are the
  index owner's to revisit.
- **The CXF uses the common bundle namespace.** The sequence is `rtu_0007`;
  its root identifier is `urn:open-control-library:bundle:rtu_0007`.
- `runtimeOk.delayOnInit = true` against the CDL default of `false`, the
  library's standing choice, and load-bearing here: a compressor already running
  at load raises no edge for the timer to key on. Threshold hysteresis stays at
  the CDL default `h = 0`; a site whose split chatters should add hold-off at
  the host rather than widen the band.
- **No published test vectors exist.** The reference supplies no cases for this
  test, so every scenario in `vectors.json` is authored from the equation and
  replayed against the pinned engine rev. Operating states and preconditions are
  declared in frontmatter for host enforcement rather than encoded in the graph.
  Severity 3 and `method: statistical` are the row `faults/rtu/README.md` has
  carried for this rule since the chapter was indexed; `confidence: MEDIUM` and
  `estimation_method: BASELINE_COMPARISON` are this card's own, and match the
  chapter's other baseline-referenced finding, RTU-0002.

## Notes

Read `yRuntimeOk` first: it stays false while every compressor run is shorter
than 15 minutes, and that silence is RTU-0001's finding rather than a clean coil.
Read `yBaselineInvalid` next: while it is true the alarm is about the published
baseline, and nobody needs to visit the unit. Then look at the coil,
which is visible from outside the unit and is cause 1 in both the diagnosis list
and the playbook. If washing it does not restore the split, take the fan next
(motor speed, then the blade), and the neighbours last — hot-air recirculation is
common on dense rooftops, invisible from the trend, and fixed with sheet metal
rather than service. Trend the split against outdoor temperature for a week
before scheduling any of it: a gap that grows with OAT points at the coil or the
fan, while one flat and wide across the range points at recirculation or at a
baseline fitted while the unit was already dirty.

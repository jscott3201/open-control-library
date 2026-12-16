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
  - "HVAC FDD Reference v1.0, Remediation Playbooks (pp. 168-169), original step numbers (the library playbook is renumbered): Step 1.3 (measure leaving-condenser-air minus OAT against the baseline for the current stage and OAT; a 30% or greater increase indicates fouling), Step 2.3 (coil, fan motor, blade, adjacent-unit recirculation, in that order) and Step 3.3 (confirm the split back within 20% of baseline)"
  - "PNNL-23790 — the RTU AFDD algorithm report the rest of this chapter binds (AFDD0 in RTU-0003, AFDD1/AFDD3 in RTU-0004, AFDD4/AFDD5 in RTU-0005, AFDD6 in RTU-0006), cited here for its refrigerant-side fault studies; this condenser test is not one of its numbered algorithms"
  - "Catrini & Piacentino (2023) — packaged-unit fouling measurements RTU-0002 is built on (13.3% capacity reduction, up to 47% additional fan power, on the fouled/airflow-restricted units studied); cited here only as evidence that a coil-side restriction shows up as a temperature split, not as an energy figure for this rule"
  - "PNNL EEM-23 (advanced RTU controls, 3–11% electricity) — a retrofit-package population estimate sometimes mapped to this finding; not an energy claim for this rule and not carried in savings_range"
  - "BEE/Devki Energy Consultancy, Best Practice Manual: HVAC Chillers (2006) §2.5.2 — a water-cooled-chiller lift thumb-rule formerly used in runtime_estimation; removed (see Deviations), retained here only as the record of that former proxy"
  - "points/rtu.points.json cond_split_baseline — the host-fitted baseline contract (per-stage curve against OAT, published strictly positive) that this rule divides by, and cond_leaving_temp, whose not-assumed presence on a packaged unit was the second half of the original deferral"
  - "Sibling precedent: RTU-0002 (relative-degradation ratio against a stage baseline, statistical method label, evaluability output), CHW-0005 (host-derived point the graph cannot see behind), HP-0004 (compressor settling as a runtime gate)"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [RTU-0002, HP-0004, RTU-0011]
playbooks: [rtu-compressor-refrigerant]
operating_states: "mechanical cooling, compressor running and settled — one instance per unit, each carrying that unit's own fit. The rule's yRuntimeOk covers the settling half of that state in-graph."
preconditions: "cond_leaving_temp must read the air LEAVING the condenser coil, not the air entering it: entering-air is outdoor air, so a probe on the wrong side of the coil reduces the split to sensor error and the rule goes permanently silent. Most packaged units carry no such sensor at all — a strap-on or discharge-plenum probe is the usual retrofit, and its radiation shielding matters, because an unshaded probe in the condenser discharge reads the sun as fouling. cond_split_baseline must be this unit's own fit against its own stage and OAT, refreshed after any coil cleaning or fan replacement, and the host must publish it strictly positive: the graph divides by it with no guard (see Deviations). oat sits on both sides of the test — it makes the split and it selects the baseline — so a biased outdoor-air sensor moves both and the graph cannot see it; shield and calibrate it before trusting a marginal finding. The host must additionally hold evaluation off across a compressor STAGE change: comp_status does not move when a unit stages 1 to 2, so yRuntimeOk stays armed while the published baseline switches instantly and the physical split takes minutes to follow. Condenser fan speed must be at its normal control point for the conditions — a head-pressure control that is deliberately slowing the fan on a cool day widens the split by design, and that is not this fault. Evaluability is signalled in-rule by yRuntimeOk; when it is false the verdict is NO_EVAL, not a clean coil."
points:
  - Condenser_Leaving_Air_Temperature_Sensor
  - Outside_Air_Temperature_Sensor
  - Condenser_Air_Temperature_Split_Baseline
  - On_Off_Status__Compressor
outputs:
  - name: yFault
    description: True while the condenser split has exceeded the host's published baseline by more than fouling_threshold, on a compressor that has been running continuously for at least min_compressor_runtime
  - name: yRuntimeOk
    description: Evaluability signal — true when comp_status has been continuously true for min_compressor_runtime, the settling time below which the split says nothing about the coil. False means NO_EVAL and the host must ignore yFault
params:
  fouling_threshold:
    default: 0.30
    unit: "1"
    description: "Fractional excess of the measured condenser split over the host's baseline that counts as a restriction (0.30 = 30% wider than expected). The reference's own number, and the one its playbook Step 1.3 states for the field measurement. Carried as a fraction, not a percentage, because the graph compares it against a dimensionless quotient — a host that sets 30 here disables the rule."
    cxf: excessHigh.t
  min_compressor_runtime:
    default: 900.0
    unit: s
    description: "Continuous compressor runtime before the split is read (15 min). Head pressure and condenser discharge climb for minutes after a start, so a unit that just came on looks restricted; this is a settling gate, not an alarm debounce, and it drives yRuntimeOk. Same 15 minutes RTU-0002 and HP-0004 require after a start or a capacity step, and the reference's own figure."
    cxf: runtimeOk.delayTime
energy_impact:
  affected_subsystem: RTU compressor — condensing pressure lift
  savings_range: "No generic savings range claimed for this finding. The former 5–15% of compressor energy band is a reference-chapter figure for this fault and the PNNL EEM-23 3–11% figure prices an advanced-RTU-controls retrofit package, not this fault; neither is carried as a site prediction here."
  climate_sensitivity: cooling-dominant
  runtime_estimation: "Matched metering only: metered compressor power during flagged hours against a comparable clean-coil counterfactual at matched load, stage and OAT; the waste is the metered difference. No multiplier estimate is offered — an air-side split does not establish refrigerant-side lift, a per-degree power sensitivity, or which power basis (current faulted vs baseline corrected) a fraction would multiply (cf. RTU-0008/RTU-0009). Without matched metering this finding is qualitative."
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:b85b772e3547085c5125a87ffa6b95451832b86e28cd2f982a1f3a9123f1b353"
  engine_version: "0.12.0"
  spec_id: "spec:fnv1a128:10d6e43bdb47e33b385a8cfde08f53a5"
  mutants: { caught: 3, total: 3 }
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
relative_excess = (condenser_split − cond_split_baseline) / cond_split_baseline

yRuntimeOk = comp_status held continuously true for min_compressor_runtime
             (false ⇒ host reports NO_EVAL)
yFault     = relative_excess > fouling_threshold AND yRuntimeOk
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

`cond_split_baseline` reaches the graph twice, once as the subtrahend and once
as the divisor, and nothing guards the division: the point contract carries that
obligation (see Deviations). The threshold comparison is strict, so a split
exactly 30% wide reads healthy; the boundary is bit-exact for a baseline of 10.0
and a split of 13.0, and both sides are pinned.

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

## Energy Impact
EFFICIENCY_LOSS, MEDIUM confidence, BASELINE_COMPARISON. Matched metering
only: metered compressor power during flagged hours against a comparable
clean-coil counterfactual at matched load, stage and outdoor-air
temperature; the waste is the metered difference. No multiplier estimate is
offered — the excess air-side split the graph computes does not establish
refrigerant-side lift, a per-degree power sensitivity, or a power basis to
multiply (current faulted vs baseline corrected give different forms, as in
RTU-0008/RTU-0009), so the former `compressor_kw × 0.025/K × excess-split`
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
  two parameters and this card ships two. The arithmetic supports the choice:
  ±0.5 K of sensor error on a 14 K baseline is ~3.5% of the ratio against a 30%
  line, so the decision is not normally made on noise. A unit that genuinely
  oscillates across the line will chatter, which the vectors pin rather than
  hide, and the host's alarm layer is where that hold-off belongs.
- **The division relies on the point contract instead of an in-graph guard.**
  `points/rtu.points.json` requires the host to publish `cond_split_baseline`
  strictly positive, which it is by construction — an expected temperature rise
  across a working condenser. A host that publishes 0 anyway drives the quotient
  non-finite and the rule alarms permanently rather than going quiet, which
  `zero_baseline_violates_the_point_contract_and_alarms` pins: the survivable
  direction for a misconfiguration, but still a contract violation.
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
- **The playbook's resolution target is tighter than this rule's alarm.** Step 4 item 3
  confirms the fix at the split returning within 20% of baseline while the
  rule alarms at 30%, so a coil cleaned back to 25% over clears the alarm
  without being fixed — the same trap RTU-0002 documents against its own
  playbook step. The playbook already carries this fault in its Applies-To row
  and its Step 1 item 5, Step 3 item 3 and Step 4 item 3, so no playbook edit was needed.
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

Read `yRuntimeOk` first: it stays false while every compressor run is shorter than 15 minutes, and that
silence is RTU-0001's finding rather than a clean coil. Then look at the coil,
which is visible from outside the unit and is cause 1 in both the diagnosis list
and the playbook. If washing it does not restore the split, take the fan next
(motor speed, then the blade), and the neighbours last — hot-air recirculation is
common on dense rooftops, invisible from the trend, and fixed with sheet metal
rather than service. Trend the split against outdoor temperature for a week
before scheduling any of it: a gap that grows with OAT points at the coil or the
fan, while one flat and wide across the range points at recirculation or at a
baseline fitted while the unit was already dirty.

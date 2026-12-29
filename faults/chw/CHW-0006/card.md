---
schema: ocl/card/v1
kind: fault
derived_from: null
id: CHW-0006
name: Chiller evaporator approach high
equipment: chw
status: verified
phase: 2
method: rule
severity: 3
category: EFFICIENCY_LOSS
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0, Remediation Playbooks (pp. 161-163), in the reference's own step numbers (playbooks/chiller-efficiency.md no longer states the two figures quoted here, the 2x design and the 1-2 °F): original Step 1.3 compares BOTH approaches to design and states that an approach more than 2x design indicates fouling on that side — the rule of thumb behind approach_fault_multiple; original Step 3.2 names evaporator tube fouling and chilled-water flow as the evaporator-side repairs; its 'design typically 1-2 °F' is the only evaporator-specific approach magnitude any source in this card's grounding states"
  - "BEE/Devki Energy Consultancy, Best Practice Manual: HVAC Chillers (2006), §2.5.2 and §3.2 (Table 3.2) — each 1 °C gained on the EVAPORATING side buys roughly 2-4% lower specific power, stated in this card's own direction; §3.10 — fouling and oil carryover as heat-transfer mechanisms, with a 4x-design fouling factor associated with roughly 20% energy loss. §3.8 gives approach bands for condensers ONLY and states no evaporator equivalent (see Deviations)"
  - "DOE/PNNL, O&M Best Practices Guide Release 3.0 (2010) §9.4, and PNNL-13890 (2002) §7.4 — fouling described as requiring an enlarged temperature difference between water and refrigerant, the mechanism this rule detects, plus the compressor-type-split sensitivity (1.7%/°F centrifugal, 1.2%/°F reciprocating) stated for chilled-water supply temperature, which is this card's own side of the machine"
  - "ASHRAE RP-1043 — PENDING primary source for a fault-grade evaporator approach threshold, named in faults/chw/README.md"
  - "Sibling precedent: CHW-0005 (graph shape, in-graph band assembly, yLoadOk evaluability output, commissioning-placeholder contract), CHW-0004 (load floor and alarm delay on the same chiller_load point)"
  - "Library extension: the HVAC FDD Reference v1.0 ch.13 specifies CHW-FC-050 through 053 only (this library's CHW-0001 through CHW-0004), and its remediation playbook cites CHW-FC-008/009 without ever defining them (see Deviations)"
g36: null
clusters: [CLU-06]
suppresses: []
suppressed_by: []
related: [CHW-0001, CHW-0005, CHW-0007]
playbooks: [chiller-efficiency]
operating_states: "Chiller running and loaded above min_load_for_eval, settled after a start or a capacity step — one instance per machine, each carrying that machine's commissioned clean approach. The rule's yLoadOk covers the load half of that state; running and settled are the host's to enforce."
preconditions: "chwst and evap_sat_temp must describe the same machine at the same moment, in °C, and chwst must be the COLD water LEAVING the evaporator on its way to the loop. Binding the return (chiller-entering) water instead adds the evaporator range — commonly 5-6 K — to every reading, which can lift a clean barrel's indicated approach above the shipped 10 K band (pinned by chilled_water_return_bound_by_mistake); it is the evaporator-side twin of the mis-binding CHW-0005's cwst note warns about. evap_sat_temp is host-derived: either the saturated suction temperature the chiller controller already publishes, which is the cheaper and safer source, or a P-T lookup the host runs against the machine's own refrigerant. A lookup against the wrong refrigerant biases the approach by whole kelvin in either direction, and the graph cannot see the derivation. clean_approach must be this machine's commissioned clean-evaporator approach measured at a load comparable to the evaluation window, not the shipped 5.0 K, and re-measured after any tube cleaning. Until the site has entered clean_approach, the verdict is NO_EVAL. The shipped limit of 10 K finds nothing useful on a water chiller: with water leaving at 6 °C the refrigerant would have to evaporate at −4 °C, below the freezing point of water (see Deviations). Chilled water flow must be near the flow at which clean_approach was measured. With less water the approach to the leaving water can rise or fall, so a low flow can also hide a fouled evaporator. The rule does not read the flow. On a glycol or process machine the band still applies, but its commissioned baseline is that machine's, not a water chiller's. The machine must also have settled after a start or a capacity step. While the machine settles after either, the host reports NO_EVAL but keeps feeding the graph the live values, so that the alarm delay runs on. The settling time is a site value that covers the longest normal transient; if it is not known, the verdict is NO_EVAL after such a change. A settling time that is too short gives false alarms. Running on finds the fault more often than a fresh start, but not every time. After every other gate, such as a stop of the machine or a missing reading, the rule starts fresh. chiller_load must be the load of this same machine, not that of the plant or of another machine. It is only a floor here, so motor current may stand in for the cooling output: it reads high at low load and opens the floor too early, but the approach is smaller there, so a clean machine does not alarm. Evaluability is signalled in-rule by yLoadOk; when it is false the verdict is NO_EVAL, not a clean evaporator."
points:
  - Leaving_Chilled_Water_Temperature_Sensor
  - Evaporating_Refrigerant_Saturation_Temperature
  - Chiller_Load_Sensor
outputs:
  - name: yFault
    description: True while the evaporator approach has stayed above clean_approach × approach_fault_multiple with the chiller loaded above min_load_for_eval, continuously for at least alarm_delay
  - name: yLoadOk
    description: Evaluability signal — true when chiller_load is above min_load_for_eval, the load below which approach says nothing about the evaporator because the heat flux driving it is small. False means NO_EVAL and the host must ignore yFault
params:
  clean_approach:
    default: 5.0
    unit: "°C"
    description: "The machine's commissioned clean-evaporator approach — leaving chilled water temperature minus saturated evaporating temperature with clean tubes, full charge, and design flow at a load comparable to the evaluation window. PER-MACHINE SITE CONFIGURATION, and the parameter this card exists to be retuned on: no source in this card's grounding states an evaporator design band, so the shipped 5.0 is CHW-0005's condenser number carried across for symmetry (see Deviations). A flooded barrel typically runs a few kelvin. Measure it, do not adopt it."
    cxf: cleanApproach.k
  approach_fault_multiple:
    default: 2.0
    unit: "1"
    description: "Multiple of the clean approach that must be exceeded to flag high evaporator approach. 2.0 is the reference's remediation-playbook rule of thumb — an approach more than 2x design indicates fouling on that side — applied to the evaporator half of the same sentence CHW-0005 applies to the condenser half. Kept separate from clean_approach so a site can retune the tolerance and the commissioned baseline independently."
    cxf: approachLimit.k
  min_load_for_eval:
    default: 40.0
    unit: "%"
    description: "Chiller load at or below which approach is not evaluated. Approach scales with the heat flux across the tubes, so a lightly loaded machine makes a small approach whether its evaporator is clean or fouled. ADOPTED from CHW-0004 and CHW-0005's floor on the same chiller_load point; the sources supply no load gate of their own."
    cxf: loadOk.t
  alarm_delay:
    default: 3600.0
    unit: s
    description: "Continuous high approach at load required before the alarm asserts (60 min). ADOPTED from CHW-0005; fouling and a lost charge are conditions of the machine, not events, and an hour rides out a capacity step or a chilled-water reset."
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: Chiller compressor energy (evaporator lift)
  savings_range: "2-4% of chiller power per °C of avoided lift (BEE 2006 §2.5.2, stated for the evaporating side), which the DOE/PNNL guides split by compressor type at 1.7%/°F centrifugal and 1.2%/°F reciprocating for chilled-water supply temperature; BEE §3.10 puts roughly 20% energy loss against a fouling factor 4x the design allowance, the upper end of what this rule sees"
  climate_sensitivity: cooling-dominant
  runtime_estimation: "waste_kw ≈ chiller_kw × lift_sensitivity × (approach − clean_approach), with lift_sensitivity ≈ 0.031 /°C for a centrifugal machine and 0.022 /°C for a reciprocating one. chiller_kw is not one of this rule's points; the host supplies it, as it does for CHW-0005, while approach is the difference the graph already computes"
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:40fdfec9c056a416f0a6c25967db8178c57127b865b83f51a94a5b8319fc0648"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:e82f1367e19636dba1f83b1b344ade08"
  mutants: { caught: 3, total: 3 }
---

## Description

An evaporator absorbs heat through a temperature difference. Refrigerant boils
below the water leaving the barrel by an approach a clean machine holds nearly
constant at a given load, and everything that gets between water and refrigerant
widens it: scale and biofilm on the tubes, oil that has drained out of the
compressor and coats them, a charge too low to wet the bundle. The machine still makes its chilled water setpoint — it just boils
colder to do it, and the compressor pays for the extra lift at roughly 2-4% of its
power per degree. This rule watches the approach while the machine is loaded and
alarms when it stays above that machine's commissioned band. It is the evaporator
half of the pair CHW-0005 opens on the condenser side.

## Detection Logic

```
approach   = chwst − evap_sat_temp
band_limit = clean_approach × approach_fault_multiple   (5.0 × 2.0 = 10.0 K)

yLoadOk = chiller_load > min_load_for_eval        (false ⇒ host reports NO_EVAL)
yFault  = approach > band_limit AND yLoadOk,
          sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![CHW-0006 block graph](diagram.svg)

The subtraction is water-minus-refrigerant, so a working chiller makes a positive
approach and a widening one moves toward the trip. The test is single-sided: an
approach smaller than commissioned is better heat transfer, not a fault.

`cleanApproach` and `approachLimit` assemble the band inside the graph rather than
shipping a pre-multiplied 10.0 — the commissioned approach is measured on the
machine, the multiple is a tolerance, and they are retuned separately.

`approachHigh` is strict and the boundary is bit-exact (5.0 doubled is exactly
10.0), so a machine sitting on the band reads healthy. `loadOk` is the whole
NO_EVAL story: approach scales with heat flux, so at 20% load a fouled evaporator
and a clean one both look fine, and `yLoadOk` is what lets a host tell that silence
from a verdict. `persist` requires 60 continuous minutes and carries
`delayOnInit = true`.

## Possible Diagnoses

1. Evaporator tube fouling — scale, biofilm, or silt on the water side; the
   playbook's evaporator-side branch, and the one a tube cleaning fixes
2. Low refrigerant charge — undercharge starves the barrel, leaving tube surface
   dry and pulling suction pressure down, which reads here as a widened approach.
   `chiller-efficiency`, Step 6 "On-site service after controls and sensors are
   cleared", item 2 "High evaporator approach", puts the leak test and the charge
   first, and BEE 2006's case study 1 is the same fault at plant scale
3. Excess oil in the evaporator, drained out of the compressor and filming the
   tubes; no point observes it (BEE 2006 §3.10)
4. Water treatment lapsed — the cause behind cause 1, and the one that decides
   how soon the tubes foul again after cleaning
5. Chilled water flow far below design — a failing pump, a fouled strainer, a
   valve in the wrong position. Less water gives up the same heat, so it cools
   down more on its way through the evaporator. Read that first, because fouling
   does not change it. The approach to the leaving water changes much less: by
   calculation it stays below twice the clean approach at half the flow, so a low
   flow is rarely the whole reason
6. Neither: a wrong-refrigerant P-T lookup, chwst bound to the return water, or a
   drifting sensor. Rule this out first, because it costs nothing and it is common

## Energy Impact

EFFICIENCY_LOSS, PROXY_ESTIMATION. The estimator is `waste_kw ≈ chiller_kw ×
lift_sensitivity × (approach − clean_approach)`: the share of compressor power spent
boiling colder than the machine should have to. A machine 5 K past its commissioned
approach spends roughly 11-16% of its compressor power on it, bracketing BEE 2006
§3.10's report of about 20% at four times the design fouling factor. Both source
families state the sensitivity for this side of the machine, so the ratio is firmer
here than on the condenser side, but the excess it multiplies is only as good as the
commissioned baseline. Confidence is MEDIUM because a wrong-refrigerant P-T lookup,
chwst bound to the return water or a drifting sensor can give the alarm with a clean
evaporator (diagnosis 6). Cooling-dominant, worst on design days.

## Emissions Impact

Scope 2, PROXY_EMISSIONS; the same order as CHW-0001's 1,000-10,000 kg CO₂e/yr,
since both findings are compressor electricity on one machine, and toward the lower
end of it because this rule accuses one heat exchanger rather than the whole
machine. Marginal operating emissions rate basis. The timing works against the
building: the approach costs most at high load, which is when the dirtiest generator
on the grid is dispatched.

## Deviations

- **This card resolves half of a dangling reference.** The HVAC FDD Reference
  v1.0's chiller-efficiency playbook (pp. 161-163) has the technician compare both
  approaches to design and cites rule IDs CHW-FC-008/009 for them, but its ch.13
  rule set defines CHW-FC-050 through 053 only — those two IDs are named and never
  specified anywhere in the reference. This library resolves the pair as CHW-0005
  (condenser) plus this card (evaporator), in its own `{EQUIP}-{NNNN}` namespace
  rather than adopting the dangling legacy codes.
- **The band is a commissioning placeholder, not a threshold — and more so than on
  the condenser side.** BEE 2006 §3.8 gives approach bands for condensers by
  heat-exchanger type (plate 1-5 °C, shell-and-tube 5-10 °C) and states no
  evaporator equivalent anywhere; symmetry is engineering judgment, not something
  that text supports. ASHRAE RP-1043 is the pending primary source. The shipped
  `clean_approach` is a placeholder in the same sense as HP-0001's regression
  coefficients, so the verdict is NO_EVAL until the site has entered its own.
- **The shipped 5.0 K is CHW-0005's condenser number, and it is no limit that a
  site can use.** On a water chiller with water leaving at 6 °C, the shipped limit
  of 10 K needs refrigerant at −4 °C. The one evaporator-specific magnitude in the
  grounding is the reference playbook's "design typically 1-2 °F", which would put
  the trip near 2 K and alarm on healthy barrels that run 2-3 K. So no shipped
  value is right for all machines. The rule does not say whether freeze protection
  has tripped.
- **Not the fault condition of Guideline 36.** ASHRAE Guideline 36-2018
  addendum x, §5.20.18.6, FC#9, looks at the same difference with one fixed,
  adjustable threshold (§5.20.18.5: 3 °F, 1.7 K). It uses 5-minute averages of
  samples taken each minute, waits 30 min before it reports, and does not judge
  for 30 min after a change of stage. This rule uses a multiple of the approach
  measured on this machine, reads momentary values, and has a load floor and
  60 min. A quiet result of one says nothing about the other. This is as of that
  addendum; the later editions have not been read for this card.
- **`approach_fault_multiple = 2.0` is the one fault-side number any source
  supplies**, and it is literally the same sentence CHW-0005 cites — the
  reference's original playbook states it for whichever side the approach was
  measured on, and `chiller-efficiency` no longer gives a multiple. Shipping the same
  value on both cards is what makes the pair readable as a pair, not a second
  derivation.
- **The reference's sign order is corrected.** Its original playbook writes the
  evaporator approach as "refrigerant evaporating temp − chilled water leaving temp",
  which is negative on every working chiller; this card computes
  `chwst − evap_sat_temp`. `chiller-efficiency` no longer gives a formula. Same
  correction CHW-0005 made to the condenser half of the same paragraph, which is
  written backwards in the same way.
- **Single-sided, and the low side is not a fault.** A smaller-than-commissioned
  approach is better heat transfer — a cleaned barrel, a machine below the load its
  baseline was taken at, a conservative `clean_approach`. Pinned by
  `low_approach_is_never_a_fault`. The corollary is a real blind spot: an approach
  reported *negative* is thermodynamically impossible and can only be a bad
  derivation, and this rule reads it as healthy (`negative_approach_reads_healthy`).
  A host wanting that check reads the approach itself, not `yFault`.
- **The energy model uses its sensitivity in the native direction.** BEE §2.5.2
  states the 2-4%/°C rule for the evaporating side and the DOE/PNNL split
  (1.7%/°F centrifugal, 1.2%/°F reciprocating) is stated for chilled-water supply
  temperature, so this card borrows nothing across the machine the way CHW-0005 had
  to, and its ratio is firmer.
- **`min_load_for_eval` is entirely adopted; no source gates this test.** 40% is
  CHW-0004's and CHW-0005's floor on the same `chiller_load` point, so the three
  chiller rules read the load axis identically. Approach shrinks with heat flux, so
  a low-load machine hides a fouled evaporator rather than faking one, and the
  failure the gate prevents is a host reading silence as health.
- **A fixed band across the whole load range is a simplification.** Evaporator
  approach rises with load on a clean machine too, so one line evaluated anywhere
  above 40% is closer to the clean-machine approach at 90% load than at 45%. A load-normalized band is the
  RP-1043-shaped successor; nothing in the sources says how approach should scale,
  so it is not expressible as a placeholder.
- **Strict `>` at the band and at the load floor.** CDL `Reals` has no
  `GreaterEqual`; a machine exactly on the band reads healthy, one at exactly 40%
  load reads NO_EVAL. Both disagreements are measure-zero and err toward silence.
- **`yLoadOk` is an evaluability output, not an echo of an input** — a boundary
  input compared against a parameter, which is what SCHEMA.md asks. Same stance as
  CHW-0004's and CHW-0005's `yLoadOk`.
- **Nothing guards the mis-binding in either direction.** Bound to the chilled
  water return, the rule adds the evaporator range to every reading and can
  alarm on a clean barrel. A saturation estimate biased high enough to bring
  the indicated approach back inside the band can hide a real fault. Both are pinned as vectors and left to
  `preconditions`, because the graph cannot see a derivation it does not perform.
  Commissioning check: read the approach once on a machine known clean and confirm
  it lands where the manufacturer's data says it should.
- **CHW-0001 and CHW-0005 are the efficiency and condenser-side siblings.** CHW-0001 is the symptom this rule explains
  (kW/ton up, one heat exchanger named) and CHW-0005 is the other half of the pair;
  no suppression either way, because both approach rules can be true at once and
  each names a different repair.
- **Persistence stands in for averaging.** The rule consumes instantaneous points,
  so repeated excursions below the band interrupt the timer. No alarm matures
  unless a loaded, above-band episode lasts the full hour.
  Fouling and a lost charge are steady and read the same either way; a hunting
  expansion device does not, and is a finding this rule cannot make.
- `persist.delayOnInit = true` (CDL default `false`), the library's standing
  choice: a machine already above its band at controller restart waits out the full
  hour rather than alarming on the first tick.
- **`clusters: [CLU-06]`, and CLU-10 is deliberately not mirrored from CHW-0005.**
  CLU-06 (chilled water plant inefficiency, trigger CHW-0001) fits: a fouled
  evaporator drives kW/ton up exactly as that cluster describes. CLU-10 is named
  Condenser-Side Degradation and its trigger is TOWER-0001 — an evaporator finding
  shares neither its causes nor its investigation path, so claiming membership
  would be a false lead. `clusters/clusters.json` lists this rule as a
  CLU-06 member, for the common evaporator condition that drives kW/ton up
  as the cluster describes.
- **`playbooks: [chiller-efficiency]`.** The Applies-To row names CHW-0006
  individually. In `chiller-efficiency`, Step 5 "Then evaluate efficiency, reset,
  delta-T, and approach", item 4 "Compare condenser (CHW-0005) and evaporator (CHW-0006)
  approaches", compares the two; Step 6 "On-site service after controls and sensors are
  cleared", item 2 "High evaporator approach", gives the evaporator-side remediation.
- **No published test vectors exist.** No source specifies cases for this test, so
  every scenario in `vectors.json` is authored from the equation and replayed
  against the pinned engine rev.
- Operating states and preconditions are declared in frontmatter for host
  enforcement, not encoded in the block graph. Severity 3, `method: rule`, and
  MEDIUM confidence match CHW-0005 and the CHW chapter's other efficiency-loss
  cards.

## Notes

Read `yLoadOk` before `yFault`, and read this card next to CHW-0005 and CHW-0001.
When kW/ton is high, the two approach rules are the split — condenser, evaporator,
or neither — and "neither" is the playbook's cue to check the charge and the
compressor. Even then the split is not clean: an undercharged machine widens the
evaporator approach too. To commission `clean_approach`, trend approach against
load for a week on a machine known clean, take the baseline at the load the alarm
will be evaluated at, and re-measure after every tube cleaning.

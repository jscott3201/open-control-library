---
schema: ocl/card/v1
kind: fault
derived_from: null
id: CHW-0005
name: Chiller condenser approach high
equipment: chw
status: verified
phase: 2
method: rule
severity: 3
category: EFFICIENCY_LOSS
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "BEE/Devki Energy Consultancy, Best Practice Manual: HVAC Chillers (2006), §3.8 — condenser approach design bands by heat-exchanger type (plate 1-5 °C, shell-and-tube 5-10 °C), the anchor for the shipped clean_approach; §3.10 — tube fouling and non-condensable gas as the two mechanisms, with a 4x-design fouling factor associated with roughly 20% energy loss; §2.5.2 — the 2-4% per °C of lift thumb-rule"
  - "DOE/PNNL, O&M Best Practices Guide Release 3.0 (2010) §9.4, and PNNL-13890 (2002) §7.4 — fouling described as requiring an enlarged temperature difference between water and refrigerant, the mechanism this rule detects, plus the compressor-type-split lift sensitivity (1.7%/°F centrifugal, 1.2%/°F reciprocating) used in the energy model"
  - "HVAC FDD Reference v1.0, Remediation Playbooks (pp. 161-163): an approach more than 2x design indicates fouling on that side — the only fault-side rule of thumb behind approach_fault_multiple; playbooks/chiller-efficiency.md no longer states it"
  - "tools/simharness/README.md, 'Tower groundwork (condenser-loop stats)' — this library's 4-climate simulation study, source of the batch's 2x-design band shape; its healthy envelope measures the tower's water-to-wet-bulb approach, not this card's refrigerant-to-water approach (see Deviations)"
  - "ASHRAE RP-1043 — PENDING primary source for a fault-grade condenser approach threshold, named in faults/chw/README.md"
  - "Sibling precedent: CHW-0004 (graph shape, two-parameter trip line, yLoadOk evaluability output), HP-0001 (commissioning-placeholder contract)"
  - "Library extension: the HVAC FDD Reference v1.0 ch.13 specifies CHW-0001 through 053 only"
g36: null
clusters: [CLU-06, CLU-10]
suppresses: []
suppressed_by: []
related: [CHW-0001, CHW-0004, CHW-0007, TOWER-0001, TOWER-0005, HP-0004]
playbooks: [cooling-tower-performance, chiller-efficiency]
operating_states: "Chiller running and loaded above min_load_for_eval, settled after a start or a capacity step — one instance per machine, each carrying that machine's commissioned clean approach. The rule's yLoadOk covers the load half of that state; running and settled are the host's to enforce."
preconditions: "cond_sat_temp and cwst must describe the same machine at the same moment, in °C, and cwst must be the WARM water leaving the condenser on its way to the tower. The point dictionary flags this as the entry's main hazard: trade usage often calls the cold tower-leaving water 'CW supply', and binding that instead adds the condenser range — commonly 3-5 K — to every reading, which can lift a clean machine's indicated approach above the shipped 10 K band (pinned by entering_condenser_water_bound_by_mistake). cond_sat_temp is host-derived: either the saturated condensing temperature the chiller controller already publishes, which is the cheaper and safer source, or a P-T lookup the host runs against the machine's own refrigerant. A lookup against the wrong refrigerant biases the approach by whole kelvin in either direction, and the graph cannot see the derivation. clean_approach must be this machine's commissioned clean-condenser approach measured at a load comparable to the evaluation window, not the shipped 5.0 K, and re-measured after any tube cleaning. Until the site has entered clean_approach, the verdict is NO_EVAL (see Deviations). Sensor calibration decides marginal findings — a 0.5 K offset on the shipped 10 K line is 5% of the decision, and much more of it once a site commissions a tighter band. Condenser water flow must be near the flow at which clean_approach was measured. With less water the approach to the leaving water can rise or fall, so a low flow can also hide a fouled condenser. The rule does not read the flow. The machine must also have settled after a start or a capacity step. While the machine settles after either, the host reports NO_EVAL but keeps feeding the graph the live values, so that the alarm delay runs on. The settling time is a site value that covers the longest normal transient; if it is not known, the verdict is NO_EVAL after such a change. A settling time that is too short gives false alarms. Running on finds the fault more often than a fresh start, but not every time. After every other gate, such as a stop of the machine or a missing reading, the rule starts fresh. chiller_load must be the load of this same machine, not that of the plant or of another machine. It is only a floor here, so motor current may stand in for the cooling output: it reads high at low load and opens the floor too early, but the approach is smaller there, so a clean machine does not alarm. Evaluability is signalled in-rule by yLoadOk; when it is false the verdict is NO_EVAL, not a clean condenser."
points:
  - Condensing_Refrigerant_Saturation_Temperature
  - Leaving_Condenser_Water_Temperature_Sensor
  - Chiller_Load_Sensor
outputs:
  - name: yFault
    description: True while the condenser approach has stayed above clean_approach × approach_fault_multiple with the chiller loaded above min_load_for_eval, continuously for at least alarm_delay
  - name: yLoadOk
    description: Evaluability signal — true when chiller_load is above min_load_for_eval, the load below which approach says nothing about the condenser because the heat flux driving it is small. False means NO_EVAL and the host must ignore yFault
params:
  clean_approach:
    default: 5.0
    unit: "°C"
    description: "The machine's commissioned clean-condenser approach — saturated condensing temperature minus leaving condenser water temperature with clean tubes at a load comparable to the evaluation window. PER-MACHINE SITE CONFIGURATION, and the parameter this card exists to be retuned on: BEE 2006 §3.8's shell-and-tube design band is 5-10 °C while a plate condenser sits at 1-5 °C and the reference's own remediation playbook quotes 1-2 °F for a chiller condenser, so the shipped 5.0 spans an order of magnitude of real machines (see Deviations). Measure it, do not adopt it."
    cxf: cleanApproach.k
  approach_fault_multiple:
    default: 2.0
    unit: "1"
    description: "Multiple of the clean approach that must be exceeded to flag high condenser approach. 2.0 is the reference's remediation-playbook rule of thumb — an approach more than 2x design indicates fouling on that side — and is the same band shape batch 18's tower cards adopt. Kept separate from clean_approach so a site can retune the tolerance and the commissioned baseline independently."
    cxf: approachLimit.k
  min_load_for_eval:
    default: 40.0
    unit: "%"
    description: "Chiller load at or below which approach is not evaluated. Approach scales with the heat flux across the tubes, so a lightly loaded machine makes a small approach whether its condenser is clean or fouled. ADOPTED from CHW-0004's floor for the same chiller_load point; the sources supply no load gate of their own."
    cxf: loadOk.t
  alarm_delay:
    default: 3600.0
    unit: s
    description: "Continuous high approach at load required before the alarm asserts (60 min). ADOPTED from CHW-0004; fouling is a condition of the tubes, not an event, and an hour rides out a capacity step or a condenser water reset."
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: Chiller compressor energy (condenser lift)
  savings_range: "2-4% of chiller power per °C of avoided lift (BEE 2006 §2.5.2), which the DOE/PNNL guides split by compressor type at 1.7%/°F centrifugal and 1.2%/°F reciprocating; BEE §3.10 puts roughly 20% energy loss against a fouling factor 4x the design allowance, the upper end of what this rule sees"
  climate_sensitivity: cooling-dominant
  runtime_estimation: "waste_kw ≈ chiller_kw × lift_sensitivity × (approach − clean_approach), with lift_sensitivity ≈ 0.031 /°C for a centrifugal machine and 0.022 /°C for a reciprocating one. chiller_kw is not one of this rule's points; the host supplies it, as it does for CHW-0004's pump power, while approach is the difference the graph already computes"
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:99294cd0ef59f76026b8128793f813f0ef1441d95e1d78a5e4846640ef1d1007"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:6c1cdb5c3441d125dff8dbc40901d8c3"
  mutants: { caught: 3, total: 3 }
---

## Description

A condenser rejects heat through a temperature difference. Saturated condensing
temperature sits above the water leaving the condenser by an approach a clean
machine holds nearly constant at a given load, and everything that gets between
refrigerant and water widens it: scale and biofilm on the tubes, non-condensables
collected in the shell, oil carryover. None of it looks like a breakdown — the
chiller still makes its chilled water setpoint, it just lifts further to do it,
and the compressor pays for the extra lift at roughly 2-4% of its power per
degree. This rule watches the approach while the
machine is loaded and alarms when it stays above that machine's commissioned band.

## Detection Logic

```
approach   = cond_sat_temp − cwst
band_limit = clean_approach × approach_fault_multiple   (5.0 × 2.0 = 10.0 K)

yLoadOk = chiller_load > min_load_for_eval        (false ⇒ host reports NO_EVAL)
yFault  = approach > band_limit AND yLoadOk,
          sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![CHW-0005 block graph](diagram.svg)

`cleanApproach` and `approachLimit` assemble the band inside the graph rather
than shipping a pre-multiplied 10.0: the commissioned approach is measured on the
machine and the multiple is a tolerance, and they are retuned separately.

`approachHigh` is strict, and the boundary is bit-exact — 5.0 doubled is exactly
10.0, which a realistic temperature pair reaches exactly — so a machine sitting
on the band reads healthy by the strictness rather than by rounding. `loadOk` is
the whole NO_EVAL story: approach scales with heat flux, so at 20% load a fouled
condenser and a clean one both look fine, and `yLoadOk` is what lets a host tell
that silence from a verdict. `persist` requires 60 continuous minutes and carries
`delayOnInit = true`.

Being differential is what makes this rule worth having next to the tower cards:
warm condenser water raises condensing temperature and leaving water together, so
a tower that cannot make its setpoint is TOWER-0001's finding, not this one.

## Possible Diagnoses

1. Condenser tube fouling — scale, biofilm, or silt on the water side, the
   mechanism both cited sources name first, and the one a tube cleaning fixes
2. Non-condensable gas in the shell, from a leaking seal or an evacuation that
   was cut short; it raises condensing pressure and separately degrades the
   heat-transfer coefficient, and on this signal alone it is indistinguishable
   from fouling (BEE 2006 §3.10). A purge unit that runs constantly is the tell
3. Oil carried over into the condenser, coating tubes; no point observes it
4. Water treatment lapsed — the cause behind cause 1, and the one that decides
   how soon the tubes foul again after cleaning
5. Condenser water flow far below design — a failing pump, a fouled strainer, a
   valve in the wrong position. Less water takes up the same heat, so it warms up
   more on its way through the condenser. Read that first, because fouling does
   not change it. The approach to the leaving water changes much less: by
   calculation it stays below twice the clean approach at half the flow, so a low
   flow is rarely the whole reason
6. Neither: a wrong-refrigerant P-T lookup, a mis-bound cwst, or a drifting
   sensor. Rule this out first, because it costs nothing and it is common

## Energy Impact

EFFICIENCY_LOSS, PROXY_ESTIMATION. The estimator is `waste_kw ≈ chiller_kw ×
lift_sensitivity × (approach − clean_approach)`: the share of compressor power spent
lifting across a resistance that should not be there. A machine 5 K past its
commissioned approach spends roughly 11-16% of its compressor power on it, which
brackets BEE 2006 §3.10's report of about 20% at four times the design fouling
factor. The sensitivity ratio is well corroborated, while the excess it multiplies
is only as good as the commissioned baseline. Confidence is MEDIUM because a
wrong-refrigerant P-T lookup, a mis-bound cwst or a drifting sensor can give the
alarm with a clean condenser (diagnosis 6). Cooling-dominant, worst on design days.

## Emissions Impact

Scope 2, PROXY_EMISSIONS; the same order as CHW-0001's 1,000-10,000 kg CO₂e/yr,
since both findings are compressor electricity on one machine, and toward the lower
end of it because this rule accuses one heat exchanger rather than the whole
machine. Marginal operating emissions rate basis. The timing works against the
building: condenser fouling costs most on hot afternoons, which are also the hours
the dirtiest generator is dispatched.

## Deviations

- **The band is a commissioning placeholder, not a threshold.** Three deep-read
  sources — BEE 2006, PNNL-13890, and the DOE/PNNL O&M Best Practices Guide 3.0 —
  corroborate the mechanism and supply no fault-grade approach magnitude for a
  chiller condenser; ASHRAE RP-1043 is the pending primary source for that number.
  The shipped `clean_approach` is a placeholder in the same sense as HP-0001's
  regression coefficients, so the verdict is NO_EVAL until the site has entered
  its own.
- **The shipped 5.0 K spans an order of magnitude of real machines.** BEE §3.8
  gives shell-and-tube condensers a 5-10 °C approach and plate condensers 1-5 °C,
  while the reference's remediation playbook quotes 1-2 °F design for a chiller
  condenser; neither defines the difference precisely enough to reconcile them,
  and the playbook writes it in the order that cannot be right physically. The
  shipped pair reproduces BEE's shell-and-tube band (5 K clean, 10 K trip). On a
  machine whose true clean approach is 1 K it would stay quiet until the approach
  is ten times as large, so it is no limit that a site can use.
- **`approach_fault_multiple = 2.0` is the one fault-side number any source
  supplies.** The reference's remediation playbook states that an approach more
  than 2x design indicates fouling on that side; the deep-read literature offers
  nothing to compare it against. It is also the band shape batch 18's tower cards
  adopt, so the condenser side and the tower side read the same way — a design
  consistency choice, not a second derivation.
- **The simulation study grounds the band's shape, not its magnitude.** The
  4-climate healthy envelope committed in `tools/simharness/README.md` measures a
  tower's leaving-water-to-wet-bulb approach (healthy p50 1.6-11.5 °C over runs
  that differ in fan speed, load and weather). This card's approach is refrigerant-to-water inside the chiller
  barrel — a different quantity that the study does not bound — so the honest
  claim is the 2x band form the study argued for, and nothing numeric.
- **Not the fault condition of Guideline 36.** ASHRAE Guideline 36-2018
  addendum x, §5.20.18.6, FC#8, looks at the same difference with one fixed,
  adjustable threshold (§5.20.18.5: 4 °F, 2.2 K). It uses 5-minute averages of
  samples taken each minute, waits 30 min before it reports, and does not judge
  for 30 min after a change of stage. This rule uses a multiple of the approach
  measured on this machine, reads momentary values, and has a load floor and
  60 min. A quiet result of one says nothing about the other. The guideline's
  CWRT is the water that leaves the condenser, this card's `cwst`. This is as of
  that addendum; the later editions have not been read for this card.
- **The energy model applies an evaporator-side sensitivity to the condenser
  side.** The DOE/PNNL guide's 1.7%/°F centrifugal and 1.2%/°F reciprocating split
  is stated for chilled-water supply temperature; both sources argue lift
  symmetrically and BEE §2.5.2 states the symmetric form directly, so the split
  crosses over as a lift sensitivity — an approximation, which is why
  `runtime_estimation` writes it as one.
- **The same document family's condenser-side numbers disagree by about 2x.** Its
  chiller chapter puts condenser water lowered 2-3 °F at 2-3% efficiency; its
  cooling-tower chapter puts 2.5-3.5% per °F of condenser temperature. Neither
  cites a derivation. This card uses the chiller-chapter figure, which is
  consistent with BEE's independent 2-4%/°C band, and treats the tower-chapter
  number as a loose ceiling rather than a second measurement.
- **`min_load_for_eval` is entirely adopted; no source gates this test.** 40% is
  CHW-0004's floor on the same `chiller_load` point, so the two chiller rules
  read the load axis identically. The gate matters more here than there: approach
  shrinks with heat flux, so a low-load machine hides a fouled condenser rather
  than faking one, and the failure it prevents is a host reading silence as health.
- **A fixed band across the whole load range is a simplification.** Approach rises
  with load on a clean machine too, so one line evaluated anywhere above 40% is
  closer to the clean-machine approach at 90% load than at 45%. A load-normalized band is the RP-1043-shaped
  successor; nothing in the sources says how approach should scale, so it is not
  expressible as a placeholder.
- **Strict `>` at the band and at the load floor.** CDL `Reals` has no
  `GreaterEqual`; a machine exactly on the band reads healthy, one at exactly 40%
  load reads NO_EVAL. Both disagreements are measure-zero and err toward silence.
- **`yLoadOk` is an evaluability output, not an echo of an input** — a boundary
  input compared against a parameter, which is what SCHEMA.md asks. Same stance as
  CHW-0004's `yLoadOk` and HP-0001's `yPowerOk`.
- **Nothing guards the mis-binding in either direction.** Bound to the entering
  (cold) condenser water, the rule adds the condenser range to every reading and
  can alarm on a clean machine. A saturation estimate biased low enough to
  bring the indicated approach back inside the band can hide a real fault. Both are pinned as vectors and left to
  `preconditions`, because the graph cannot see a derivation it does not perform.
  Commissioning check: read the approach once on a machine known clean and confirm
  it lands where the manufacturer's data says it should.
- **Persistence stands in for averaging.** The rule consumes instantaneous points,
  so repeated excursions below the band interrupt the timer. No alarm matures
  unless a loaded, above-band episode lasts the full hour.
  Fouling is steady and reads the same either way; a hunting condenser water valve
  does not, and is a finding this rule cannot make.
- `persist.delayOnInit = true` (CDL default `false`), the library's standing
  choice: a machine already above its band at controller restart waits out the
  full hour rather than alarming on the first tick.
- **`clusters: [CLU-06, CLU-10]`.** `clusters/clusters.json` lists this rule
  in chilled-water plant inefficiency (trigger CHW-0001) and condenser-side
  degradation (trigger TOWER-0001).
- **Both cited playbooks cover CHW-0005.** `cooling-tower-performance`
  names it in the Applies-To row and addresses condenser approach in
  Step 2D "Performance degradation", item 3 "For chiller condenser approach high".
  `chiller-efficiency` names CHW-0005 individually (with CHW-0001, CHW-0006,
  CHW-0007, CHW-0008, and CHW-0009 — CHW-0002/CHW-0003 bind `missing-reset`
  and CHW-0004 binds `low-delta-t`, so none of those is listed there) and
  compares the two approaches in Step 5 "Then evaluate efficiency, reset, delta-T,
  and approach", item 4 "Compare condenser (CHW-0005) and evaporator (CHW-0006)
  approaches", of `chiller-efficiency`.
- **No published test vectors exist.** No source specifies cases for this test, so
  every scenario in `vectors.json` is authored from the equation and replayed
  against the pinned engine rev.
- Operating states and preconditions are declared in frontmatter for host
  enforcement, not encoded in the block graph. Severity 3 and `method: rule` are
  this card's own, matching the CHW chapter's efficiency-loss cards.

## Notes

Read `yLoadOk` before `yFault`, and read this rule next to CHW-0001. A fouled
condenser raises kW/ton, so the efficiency alarm usually fires first and says
only that the machine costs more than it should; the approach says which heat
exchanger to open. If condenser approach is normal but kW/ton is high, check evaporator
approach with CHW-0006; it reads `evap_sat_temp` and leaving chilled-water
temperature. Trend approach against load for a week before scheduling a cleaning:
an approach that widens with load points at fouling, while one flat and wide
across the range points at non-condensables or at a mis-set `clean_approach`. For
the flow, look at how much the water warms up in the condenser at the same load.

---
schema: ocl/card/v1
kind: fault
derived_from: null
id: RTU-0009
name: Refrigerant overcharge — high liquid subcooling
equipment: rtu
status: verified
phase: 2
method: rule
severity: 3
category: EFFICIENCY_LOSS
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "NIST SP 1087, Kim, Yoon, Payne & Domanski, *Cooling Mode Fault Detection and Diagnosis Method for a Residential Heat Pump* (October 2008), Table 5.2 — for refrigerant overcharge on a TXV-equipped unit, subcooling, condensing temperature and discharge temperature all rise together while superheat does not move"
  - "NIST SP 1087 §5.4.2 — the 0.5 °C upstream-subcooling test that selects which fault chart applies; Figs. 5.16-5.17 and Table 5.17 — overcharge is the least EER-sensitive fault tested, and was diagnosed correctly at fault levels its own EER-degradation detector never flagged"
  - "Li, H. & Braun, J.E. (2009), *Decoupling features and virtual sensors for diagnosis of faults in vapor compression air conditioners*, HVAC&R Research 15(1) — the virtual-refrigerant-charge sensor built from surface-mounted temperatures and validated across unitary systems; the lineage for reading charge off the temperatures this card reads, cited for the measurement rather than for a threshold"
  - "Kim, W. & Braun, J.E. (2020), Energy and Buildings 225 — integrated virtual sensors demonstrated on rooftop units, the packaged-equipment continuation of that work"
  - "Hu, Y. et al. (2021), Energy and Buildings 248 — single-feature charge inference degrades when other faults are present; the simultaneous-fault caveat, which on a rooftop is the normal case"
  - "HVAC FDD Reference v1.0 §11 specifies no refrigerant-charge rule for this family; name, severity 3 and method: rule are argued on this card. Its Remediation Playbooks (pp. 168-169), in the original numbering, touch charge once — original Step 2.1.2, 'check subcooling and superheat against manufacturer specs', filed under short-cycling"
  - "points/rtu.points.json cond_sat_temp and liquid_temp — the host-derived P-T contract and the RTU-0008/RTU-0009 charge pair the dictionary notes name"
  - "Sibling precedent: HP-0005 (the heat-pump instance of this rule, whose graph this mirrors), RTU-0007 (condenser-side degradation, in-graph runtime gate), RTU-0002 (a fixed baseline shipped as a named simplification of a fitted model)"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [HP-0005, RTU-0008, RTU-0007, RTU-0010, RTU-0011]
playbooks: [rtu-compressor-refrigerant]
operating_states: "mechanical cooling, compressor running and settled — the packaged-unit analogue of the source's tested mode. One instance per refrigerant circuit; a two-circuit rooftop needs two, each with its own probes and its own band."
preconditions: "The host gates this rule end to end and there is no in-rule evaluability output: silence outside the gates is NO_EVAL by frontmatter, not a healthy charge. comp_status must have been true continuously for at least 10 min — subcooling on the source's rig took roughly 5-8 min to settle after a start — and the host must hold evaluation off across a compressor STAGE change, which comp_status does not report: unloading leaves the condenser holding more liquid than the running stage needs. During these 10 min after a start or a stage change the host reports NO_EVAL but keeps feeding the graph, so that the alarm delay runs on. A settling time that is too short gives false alarms. Running on finds the fault more often than a fresh start, but not every time. After every other gate, such as a compressor stop or a missing reading, the rule starts fresh. Evaluation must also be suspended while low-ambient head-pressure control is active — cycled or slowed condenser fans, or a flooded-condenser valve, hold liquid in the coil on purpose and produce this rule's exact signature on a correctly charged unit. No point in this dictionary reports that state, so the gate can only be host-side. cond_sat_temp is host-derived through a refrigerant P-T lookup and the lookup must match the refrigerant actually in the machine; on rooftops replaced since the A2L transition that is often no longer the R-410A a site template assumes, and the wrong table offsets every subcooling reading by a near-constant the rule cannot distinguish from charge. liquid_temp must be sensed between the condenser outlet and the metering device, insulated from the condenser discharge airstream it sits in. subcooling_high_band must be commissioned against this unit's own known-good subcooling before any verdict means anything (see Deviations)."
points:
  - Condensing_Refrigerant_Saturation_Temperature
  - Liquid_Line_Refrigerant_Temperature_Sensor
outputs:
  - name: yFault
    description: True while liquid subcooling (cond_sat_temp − liquid_temp) has stayed above subcooling_high_band continuously for at least alarm_delay
params:
  subcooling_high_band:
    default: 12.0
    unit: "°C"
    description: Liquid subcooling above which the circuit is holding more refrigerant than it should. PER-UNIT COMMISSIONING VALUE — the shipped 12.0 is roughly double a typical commissioned packaged-unit target of 5-8 °C and catches gross overcharge only. Set it to this unit's own known-good subcooling plus about 3 °C; on a fixed-orifice unit there is no published subcooling target to read it off (see Deviations)
    cxf: scHigh.t
  alarm_delay:
    default: 900.0
    unit: s
    description: "Continuous excess subcooling required before the alarm asserts (15 min). Half HP-0005's window because a rooftop compressor cycles: the alarm has to fit inside a run cycle or it never matures. Long enough to ride out a stage change or a load step, and overcharge itself does not come and go"
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: RTU compressor energy; condensing pressure and discharge temperature
  savings_range: "No generic savings range claimed for packaged RTUs. NIST SP 1087 Figs. 5.16–17 report 1.1–3.4% EER loss at 20% overcharge (reaching 5% only at 32–42% overcharge) on its TXV-equipped test machine (a laboratory population); retained in Energy Impact for scale only, with that population stated."
  climate_sensitivity: cooling-dominant
  runtime_estimation: "waste_kw ≈ eer_penalty × compressor_kw ONLY where eer_penalty is a host-stated EER-loss fraction for THIS unit and compressor_kw’s basis is stated: against current faulted power P the extra draw is P × d (d = EER-loss fraction); against baseline (corrected) power it is P_base × d/(1 − d). SP 1087’s 1.1–3.4% at 20% overcharge is that laboratory study’s figure for its TXV machine, not a penalty this fault assigns to a site unit, and the rule reads temperatures only. Preferred: matched metering of compressor energy per unit cooling before/after recovering to nameplate charge at comparable conditions."
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:37a4ff7df2d128b09a08e8d7db297f4b453b6af47c1913155f450ca7db924fc6"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:7dc7a7ecf0a0af332f0bfa3d5c763701"
  mutants: { caught: 3, total: 3 }
---

## Description

Overcharge is refrigerant the circuit has no room for. The surplus backs up into
the outlet end of the condenser, turning surface that should be condensing into
extra subcooling area, and the liquid line leaves colder relative to its own
condensing saturation temperature — subcooling rises, which is what this rule
reads. NIST SP 1087 imposed 10%, 20% and 30% overcharge on a TXV-equipped
machine in cooling and measured subcooling, condensing temperature and discharge
temperature all rising together while superheat did not move at all. On a
packaged rooftop unit the fault is service-induced almost by definition: the
machine leaves the factory charged, carries no field line set to justify an
adder, and so any surplus arrived on a service visit. On SP 1087's TXV test
machine the EER cost was small (1.1–3.4% at 20% overcharge in that laboratory
population); the reliability cost in head pressure and discharge temperature
is the larger concern.

## Detection Logic

```
liquid_subcooling = cond_sat_temp − liquid_temp

yFault = liquid_subcooling > subcooling_high_band,
         sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![RTU-0009 block graph](diagram.svg)

One subtraction, one comparison, one timer — HP-0005's graph on packaged-unit
points and a shorter window. `liquid_subcooling` is computed in-graph rather
than bound as a point: the dictionary defines subcooling as exactly this
difference and both operands are already boundary inputs.

There is deliberately no superheat term and no evaluability output. Compressor
state, stage changes and head-pressure control are host preconditions, and the
last of those is the one that bites on a rooftop: a low-ambient control holding
liquid in the condenser reproduces this signature on a correctly charged unit.

The comparison is strict, so a unit exactly on the band reads healthy. `persist`
requires 15 continuous minutes and `delayOnInit = true` requires a fresh 15 minutes if subcooling is high at initialization. Everything here is a difference, so head pressure alone
never fires it: high lift with normal subcooling is RTU-0007's finding.

## Possible Diagnoses

1. Charge added on a no-cooling call whose real fault was air-side. The rooftop
   failure path: a loaded filter or a fouled condenser presents as a pressure
   complaint, gauges go on, gas goes in, and the original fault is still there
   underneath the overcharge. Check the filter and read RTU-0007 over the same
   period before touching the charge. RTU-0002 does not detect low airflow
2. Charged by pressure rather than by weight, or topped up for several summers
   with no leak ever found. A factory-charged packaged unit's target is the
   nameplate weight, and with no field line set there is no length adder to
   justify a deviation from it — the split-system excuse does not exist here
3. Liquid-line restriction: a plugged filter-drier, a kinked line, or a clogged
   metering-device screen backs refrigerant up ahead of the restriction and
   raises subcooling identically. The source separates the two by condensing
   temperature falling and superheat rising, neither of which this rule reads
4. Non-condensable gas from a short or skipped evacuation — raises head pressure
   and subcooling together; confirm off-cycle against standstill pressure and
   ambient saturation, which is why the source excluded it from its online method
5. Not a charge fault at all: a P-T lookup running the wrong refrigerant, an
   uninsulated liquid-line probe sitting in the condenser airstream, or
   low-ambient head-pressure control doing its job. Rule these out first — they
   cost nothing and one of them alarms every cool morning

## Energy Impact
EFFICIENCY_LOSS, MEDIUM confidence, PROXY_ESTIMATION. Overcharge was the fault
EER tolerated best on the machine NIST SP 1087 tested: 20% too much
refrigerant cost 1.1–3.4% of EER across four operating conditions in that
laboratory population, and a 5% hit took 32–42% overcharge. Those figures are
retained for scale only, with their population stated; no generic percentage
is claimed for packaged RTUs, and the fault pattern does not establish a
penalty fraction for a site unit. Any `eer_penalty × compressor_kw` form must
state its power basis (against current faulted power the extra draw is
`P × d`; against baseline power, `P_base × d/(1 − d)` — the same discipline
as RTU-0008). Preferred: matched metering of compressor energy per unit
cooling before/after recovering to nameplate charge at comparable
conditions. The reliability cost (head pressure, discharge temperature)
this rule cannot size is the larger reason to correct the charge.

## Emissions Impact
Scope 2, PROXY_EMISSIONS, MEDIUM confidence; no annual figure is claimed (the
former range was scaled from a sibling card and is removed). The waste is
compressor electricity, converted at the marginal operating emissions rate
(MOER) for the flagged hours. Separately, surplus refrigerant must be
recovered rather than vented; any vented amount is a Scope 1 term outside
this card's estimate.

## Deviations

- **A fixed nominal band replaces the source's regressed reference model — the
  central simplification, carried from HP-0005.** The source predicts each
  feature from a third-order polynomial in outdoor drybulb, indoor drybulb and
  indoor dew point and tests the residual against a measured noise band. No CDL
  block expresses that regression, so this card tests an absolute subcooling the
  way charging practice states one. RTU-0002 names the same substitution.
- **`subcooling_high_band` is a commissioning placeholder, and on a packaged
  unit there may be no chart to read it off.** Fixed-orifice and piston metering
  are still common on small rooftops, and their manufacturer charging procedure
  targets superheat, not subcooling — so the commissioner takes the band from
  this unit's own known-good operation rather than from a published target. It
  fails silently in both directions: set low, every hot afternoon alarms; set
  high, nothing ever does.
- **No superheat conjunct, for a different reason than HP-0005's.** On a TXV the
  valve holds superheat against the fault and the source records it unchanged at
  every level tested. On a fixed-orifice unit overcharge does move superheat
  down — but metering type is not a point in this dictionary, so a superheat
  conjunct would make the rule fire on part of the fleet only. Subcooling rises
  under both, and RTU-0008 is where superheat carries the discriminating
  information.
- **`alarm_delay` is 900 s, half the 1800 s HP-0005 and RTU-0008 both use.** The
  window has to fit inside a run cycle. It runs on through the 10 minutes of
  settling, so the compressor has to run for more than 15 minutes — on a unit
  that cycles faster this is a loaded-afternoon detector. The
  measurand affords the shorter window where RTU-0008's does not: subcooling
  responds to inventory and settles in minutes, while the superheat half of the
  undercharge pattern hunts with the metering device, which is what that card's
  30 minutes is spent outlasting. A host wanting coverage on shorter cycles
  lowers it further and buys transient exposure with the difference.
- **The compressor gate stays a host precondition, unlike RTU-0007's in-graph
  `yRuntimeOk`, and the reason is the failure direction.** Ungated readings on
  this measurement point away from the alarm: off-cycle the high side equalises
  and subcooling collapses toward zero, and just after a shutdown the falling
  saturation temperature under a still-hot liquid line drives it negative
  (`ungated_off_cycle_stays_silent`). A missed gate here costs coverage. On
  RTU-0007 it points the other way — a compressor still building head pressure
  reads as a restricted condenser — which is why that card had to hold its gate
  in the graph.
- **The gate that actually matters on a rooftop cannot be expressed at all.**
  Low-ambient head-pressure control holds liquid in the condenser deliberately
  and sustains 15 K of subcooling on a correct charge; no point in this
  dictionary reports condenser fan state or head-pressure control mode, so the
  precondition is prose and the vectors pin the consequence
  (`low_ambient_head_pressure_control_alarms_as_designed`) rather than hide it.
- **No evaluability output.** The source's 0.5 °C two-phase test is satisfied by
  construction by any subcooling large enough to trip this rule, so the flag
  would be true whenever `yFault` is and false only where "not overcharged" is a
  sound verdict rather than NO_EVAL. Publishing it would invite hosts to discard
  a correct answer.
- **This card lists RTU-0007 as `related`; neither rule suppresses the other.** A
  condenser restriction raises condensing pressure and lowers subcooling, as RTU-0008,
  HP-0004 and HP-0006 say. So it does not raise this alarm, and it can hide it: replayed
  at a subcooling of 14 °C the rule alarms after 15 minutes, and with 4 °C taken off by a
  blocked condenser it is silent. The two are also referenced differently:
  RTU-0007 measures an air-side split against that unit's own per-stage,
  per-OAT fit, while this card reads an absolute refrigerant-side inventory.
  Neither may silence the other, for two reasons: RTU-0007 is retrofit-gated on
  a condenser leaving-air sensor most rooftops lack, so a suppression edge would
  break silently wherever it is unbound; and overcharge on a fouled condenser is
  a real and common combination, exactly the case Hu et al. (2021) warn
  single-fault-fitted diagnosis misreads. The pair is the diagnosis (see Notes).
- **Strict `>` at the band.** The graph leaves a unit exactly on the band clear where a technician would call it high —
  measure-zero on a real-valued signal, and both sides are pinned, one of them
  bit-exact.
- `persist.delayOnInit = true` against the CDL default `false`, the library's
  standing choice: a unit already overcharged at controller start waits out the
  full 15 minutes rather than alarming on the first tick.
- **Single-fault provenance.** The source's chart is fit from singly imposed
  faults, and the virtual-charge lineage this card borrows its measurement from
  (Li & Braun 2009; Kim & Braun 2020) is calibrated the same way. One boolean on
  one feature inherits no ranking error, but read the diagnosis list as a family
  whenever a second fault is plausible.
- **The playbook lists this rule.** In `rtu-compressor-refrigerant`, Step 1
  "Verify the fault", item 6 "Refrigerant charge", checks subcooling
  and superheat against the charging chart. Step 3 "On-site service", item 1.2
  "Refrigerant charge: low charge", also covers
  charge in the short-cycling investigation.
- Severity 3, `category: EFFICIENCY_LOSS` and `clusters: []` are authored — the
  reference chapter has no card for this fault. `method: rule` describes this
  graph, not the source, whose own diagnosis is a probabilistic classifier over
  regressed residuals. No published test vectors exist; every scenario in
  `vectors.json` is authored from the equation and replayed against the pinned
  engine rev.

## Notes

Take the service history before the gauges: the surplus came from a visit, and
the visit usually had another reason. Read RTU-0007 and RTU-0002 over the same
window — if the condenser split is also wide, the coil is the trigger and the
charge is what a previous tech did about it, so clean and re-measure before
recovering anything. The blocked coil held subcooling down, so expect it to rise after
the cleaning. RTU-0007 silent with this card firing puts the surplus in
the inventory: charge, a restriction, or non-condensables. RTU-0008 cannot alarm at the
same time on the same circuit: it needs a subcooling below its low band, and this rule one
above its high band. If both do, they are bound to different circuits or sensors, or the
bands overlap. Resolve to the nameplate weight with the recovered refrigerant
weighed, and rule out the liquid-line restriction first: pulling charge out of a
unit with a plugged drier makes it worse.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
settling vs persistence; stage change without a restart; wrong refrigerant table;
uncommissioned band.

**Evidence.** cond_sat_temp's refrigerant P–T table must match the actual
charge (record it — post-A2L units are often not the template's R-410A); liquid
sensor between condenser outlet and metering device, insulated.
subcooling_high_band commissioned from this unit's known-good operation;
uncommissioned → NO_EVAL (shipped value is a placeholder). One instance per
refrigerant circuit.

**State.** A start and a stage change (invisible to comp_status) begin 10 min of
settling: the verdict is NO_EVAL, but the graph runs on, so the first alarm can
come 15 min after a start. A compressor stop and low-ambient head-pressure
control start the rule fresh; the latter is a named host exclusion whose source
must be recorded.

**Verdict.** FAULT only settled, single-stage, no head-pressure control, on a
commissioned band and correct table.

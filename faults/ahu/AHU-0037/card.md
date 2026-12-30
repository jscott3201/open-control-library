---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0037
name: Economizing when it should not (damper position)
equipment: ahu
status: verified
phase: 2
method: rule
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "PNNL-27338 §3.4 (pp. 3.15-3.18) — the 'economizing when it should not' AIRCx process: gated on econ_condition == False, then a damper-position test with no temperature ratio in it, avg_damper_signal > excess_damper_threshold. Published parameters min_damper_sp = 20%, excess_damper_threshold = min_damper_sp × 1.5 = 30%, data_window = 30 minutes"
  - "PNNL-27338 §3.1 (p. 3.2) — econ_condition itself, the differential-dry-bulb comparison this card encodes, with temp_deadband = 1 °F; §3.1 also defines a fixed-high-limit branch this library does not support"
  - "PNNL-27338 §3.5 (pp. 3.20-3.23) — the excess-OA process, which runs this same raw-damper test alongside its OAF ratio against the same 30% line and reports both causes when both trip"
  - "Sibling precedent: AHU-0017 and AHU-0034 (the same differential temperature comparator and temp_deadband); AHU-0021 (feeding a published knob as a Constant so it stays retunable alone)"
  - "Library extension: the HVAC FDD Reference v1.0 ch.9's AHU entries correspond to AHU-0001–0031 in the current index — see faults/ahu/README.md"
  - "PNNL-27338 is not redistributed with this library"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [AHU-0021, AHU-0030, AHU-0006, AHU-0034]
playbooks: [economizer-failure]
operating_states: "occupied, supply fan running — host-gated. Whether outdoor conditions favor economizing is not a host mode here: it is tested in-rule from oat and rat. Unoccupied hours belong to AHU-0026, where the damper expectation is closed rather than minimum."
preconditions: "Bind the rule only to a unit that changes over on the difference between the outdoor and return dry-bulb temperatures. On a unit that changes over on enthalpy or at a fixed temperature, the damper can be open on purpose in outdoor air that is warmer than return air: in dry air at 31 °C against 23 °C return air, a healthy enthalpy changeover alarms after 30 minutes. If this is not known, the verdict is NO_EVAL throughout. Supply fan running, and the unit past its start-up transient — a morning warm-up purge or a scheduled pre-occupancy flush opens the damper by design and needs a host NO_EVAL, not a fault. min_damper_sp must be set to the unit's own commissioned minimum damper position before deployment: the default 20% minimum gives a strict threshold of 30%. A command at 30% does not alarm; a higher commissioned minimum left unconfigured can cause a false alarm during unfavorable conditions. The verdict is also NO_EVAL while outdoor and return air are no more than 2.0 °C apart. This margin is the default and the smallest value. The site raises it to the sum of the possible errors between this rule's two readings and the controller's, plus the controller's own changeover deadband, if that is more. On shared sensors the errors are zero and the deadband remains. The graph has no output for this, so the host computes |oat − rat| from this rule's own inputs. Where the active minimum position moves and can rise above min_damper_sp × excess_damper_multiplier (demand ventilation, a ventilation reset, a minimum that follows fan speed), the host needs its present value: from a point that publishes it, or else from a short table over a named point, such as fan speed. A command above the rule's line but no more than 0.5% above the active minimum is at minimum, and the verdict is NO_EVAL. A site may also enter the highest minimum that the design needs at any fan speed and occupancy. This rule asks whether the damper is open too far, so where a point publishes the present minimum, the active minimum is then the lower of the two. Where the present minimum is not known, the entered value is only an upper bound: a command above the rule's line and more than 0.5% above it is judged, and one above the line but not above that is NO_EVAL. A unit whose minimum moves in this way with none of these values, or a unit for which this is not known, is NO_EVAL throughout. OAT sensor quality is a host gate: when this rule reads another sensor than the controller, its own sensor reading high makes this alarm out of a working economizer. Do not bind the rule to a unit with no return-air path (100%-outdoor-air or makeup-air): it has no minimum position to hold. The rule reads the damper command, so it is silent on a damper commanded to minimum and stuck open — that is AHU-0020, and AHU-0021 or AHU-0030 by the outdoor air fraction. When any gate is unmet the verdict is NO_EVAL, not healthy."
points:
  - Outside_Air_Temperature_Sensor
  - Return_Air_Temperature_Sensor
  - Damper_Position_Command__Outside_Damper
outputs:
  - name: yFault
    description: True while outdoor conditions have not favored economizing and the OA damper command has stayed above min_damper_sp × excess_damper_multiplier, both continuously for at least alarm_delay
params:
  min_damper_sp:
    default: 20.0
    unit: "%"
    description: Minimum outdoor-air damper position the unit should hold when economizing is not favorable. PNNL-27338 §3.4's own site value; retune it to the unit's commissioned minimum, and the excess threshold follows
    cxf: minDmpr.k
  excess_damper_multiplier:
    default: 1.5
    unit: "1"
    description: Multiple of min_damper_sp above which the damper counts as economizing. PNNL-27338 §3.4 publishes excess_damper_threshold as min_damper_sp × 1.5 = 30%; the multiplier stays a separate knob so the threshold tracks a retuned minimum instead of being recomputed by hand
    cxf: excessThr.k
  temp_deadband:
    default: 1.0
    unit: "°C"
    description: Margin by which outdoor air must beat the changeover point before economizing counts as favorable. It gives the comparison its direction. Its size has no effect as long as it is no larger than the margin in the preconditions. A larger one makes the rule alarm in weather that is good for free cooling. PNNL-27338 §3.1's own value is 1 °F — see Deviations
    cxf: ddbUnfav.t
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (30 min, the length of PNNL-27338 §3.4's data_window)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: AHU mechanical cooling energy, from outdoor air imported above the ventilation minimum while outdoor air is no cheaper than return air
  savings_range: "No generic savings range claimed; PNNL-27338 §3.4 publishes no annual percentage for this fault (see Energy Impact)"
  climate_sensitivity: cooling-dominant
  runtime_estimation: "excess_clg_kw = (oa_dmpr_cmd − active_min)/100 × supply_airflow × ρ·cp × (oat − rat) — the sensible load imported above the ventilation minimum, with active_min the active minimum of the preconditions (min_damper_sp where the minimum never moves), and with active_min and supply_airflow host values rather than points of this rule. PNNL-27338 §3.4 prices each event from measured temperatures with a (mat − oat) term plus fan-speed/efficiency inputs this rule does not bind; that term is differently signed from the (oat − rat) term above (mat lies between oat and rat, so mat − oat carries rat − oat’s sign, opposite to oat − rat) and is not reproduced here as the same quantity. These are sensible proxies; damper command does not measure outdoor-air fraction. The first expression is signed and can be negative below RAT or zero at equality while the rule is active; latent load is not measured"
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:dcdb93a46d623a887e4d4efe9cc1ddb6e8d476027109e8cc912c82bf0cb5c677"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:aabd3aba0a1676e527ef4f58bfe764ab"
  mutants: { caught: 4, total: 4 }
---

## Description

The outdoor-air damper command stays above the scaled minimum while the
temperature comparison calls for minimum outdoor air. Damper position, actual
outdoor-air fraction and coil load are not inputs. This is
the raw-damper half of the economizer question. AHU-0021 and AHU-0030 estimate the
outdoor-air fraction from three temperatures; this rule needs no mixed air sensor. It
asks only whether the damper had any business being open, and answers from the
command the controller wrote.

## Detection Logic

```
econ_unfavorable = (rat − oat) < temp_deadband

yFault = econ_unfavorable
     AND oa_dmpr_cmd > min_damper_sp × excess_damper_multiplier
     sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0037 block graph](diagram.svg)

`ddbUnfav` applies a strict less-than threshold to the differential gap
(`rat − oat`), exactly as AHU-0017 does — same subtraction, same operand
order, same `temp_deadband`, with `LessThreshold` where that card has
`GreaterThreshold`. AHU-0017 also stays silent until the two temperatures are more
than its `delta_min` apart. This graph has no such gate, so the host applies one, with a
margin of its own (see the preconditions). The strict unfavorable and favorable
comparisons leave their common equality point in neither category. `minDmpr` and `excessThr` keep PNNL's
two published numbers as two live knobs: the 30% line is computed on the wire, so
retuning a site's minimum position to 30% moves the threshold to 45% without
anyone redoing the arithmetic. Both comparisons are strict, so a damper commanded
to exactly 30% and a changeover gap of exactly 1.0 °C both read healthy — the
second is one boundary point more conservative than PNNL's
`NOT (rat − oat > temp_deadband)`.
`persist` requires 30 continuous minutes, the length of PNNL's averaging window,
which rides out the damper stroke and the minutes either side of changeover;
`delayOnInit = true` requires the full delay for a condition already true at initialization.

## Possible Diagnoses

PNNL-27338 §3.4 emits a diagnostic message rather than a fault set, so this list
is authored from the mechanisms that hold an OA damper *command* above minimum
when nothing favors economizing. The host judges the rule only beyond the temperature
difference in the preconditions, called the margin below, and only above the active
minimum. That hides some of these causes, so each one says when the alarm can show it:

1. Minimum position set well above the ventilation design minimum — dialled up during
   a complaint or a commissioning shortcut, and a $0 desk fix. Check it before anything
   else. Shown where the host has the minimum from commissioning, as one number or a
   table. Where a point publishes it, or nothing does, a minimum raised at its source is
   shown only if the site has entered the highest design minimum. Without that value,
   compare the minimum with the design by hand
2. Economizer enable with no disable path: the sequence opens on a favorable
   comparison and never re-tests it. Shown in weather beyond the margin
3. Changeover limit set too high. Shown only if it is too high by more than the margin
4. A changeover device — a dry-bulb switch — failed in its "economize" state, a single
   point of failure with no other symptom. Shown in weather beyond the margin
5. OAT sensor of the controller reading low, so outdoor air still looks worth
   importing. Shown only if it reads low by more than the margin, and only when this
   rule reads another sensor: on a shared one the low reading also hides the fault
6. An override left in place after service (AHU-0027 finds the flag itself). Shown in
   weather beyond the margin
7. A CO2 sensor stuck high, with demand ventilation. It raises the active minimum, to
   100% at worst. Shown only if the site has entered the highest design minimum. Without
   that value a damper that is wide open for no reason counts as at its active minimum

A freeze-protection or mixed-air low-limit loop is not on this list: it closes the
outdoor-air damper, so it hides this fault for as long as it acts.

The sensor this rule reads can also make the alarm by reading high, when outdoor air
is in truth good for free cooling and the damper is right to be open. That happens
only with separate sensors. On a shared one the controller reads high too and closes
the damper.

## Energy Impact
EXCESS_CONSUMPTION, PROXY_ESTIMATION. At the stamped defaults the rule sees a high
damper *command* when outdoor air is less than 1 K cooler than return air or warmer.
If command tracks fraction, the signed sensible-load proxy is:

```
excess_clg_kw = (oa_dmpr_cmd − active_min)/100 × supply_airflow × ρ·cp × (oat − rat)
```

with `active_min` the active minimum of the preconditions (`min_damper_sp` where the
minimum never moves) and with volumetric airflow (m³/s), density and specific heat
supplied by the host. Preserve the sign: the term is zero at equal temperatures and can be
negative while the graph still alarms, in which case no cooling waste is claimed.
Where the host judges the rule and it alarms, outdoor air is the warmer and the term
is positive. The graph measures neither outdoor-air fraction nor latent load, and the
alarm can occur with no mechanical cooling running. PNNL-27338 §3.4 publishes no
annual percentage for this fault. Cooling-dominant and sharply seasonal.

## Emissions Impact
Scope 2, PROXY_EMISSIONS; no annual figure is claimed (the former range was
inherited from AHU-0034). Because the alarm can occur without mechanical cooling,
avoided emissions exist only where the host establishes actual excess outdoor-air
flow and mechanical cooling: then use the change in purchased kWh at the marginal
operating emissions rate (MOER) for those hours.

## Deviations

- **Energy/emissions classification (catalog correction, GitHub #165).** A damper command was treated as measured cooling energy with an inherited annual range (was DIRECT_MEASUREMENT/DIRECT_EMISSIONS); classified PROXY_ESTIMATION/PROXY_EMISSIONS, sensible-only and signed, with the annual figure removed and no energy claimed where the signed term is non-positive or no mechanical cooling is running. The confidence, HIGH before, is MEDIUM because the outdoor sensor this rule reads can make the alarm by reading high, when the damper is right to be open (Possible Diagnoses).

- **This card is a library extension, not a transcription**: the reference's AHU entries correspond to AHU-0001–0031 in the current index. Name, severity 3, phase 2 and `method: rule` are
  assigned here — severity 3 to match every other economizer card, phase 2
  because the rule presupposes a site that has already configured a
  differential changeover threshold for AHU-0017. The algorithm and every
  threshold are PNNL-27338 §3.4's.
- **The economizing-unfavorable gate is in the graph, where AHU-0021 and
  AHU-0030 leave it to the host.** Those cards gate on the unit's economizer
  *mode*, an operating state no measurement establishes. PNNL-27338 §3.1 computes
  `econ_condition` from two temperatures at every time step, which is a
  measurement — the library's standing line (AHU-0030: measured points in, modes
  out) — and AHU-0017 and AHU-0034 already carry that comparison in-graph. Here
  it is load-bearing: host-side, this rule would be a bare damper threshold.
- **Only differential dry-bulb is supported, even though §3.1 defines both
  branches.** §3.4's prose is written around the dry-bulb case, and AHU-0017
  and AHU-0034 encode only the differential comparison; this card does the
  same, with `temp_deadband` unchanged. The fixed high-limit branch §3.1
  defines is a source limitation, not encoded here. A unit that changes over at a fixed
  temperature or on enthalpy is out of scope for this rule, as the preconditions say.
- **`min_damper_sp` × `excess_damper_multiplier` ships as two parameters, not one
  30% threshold.** PNNL publishes the minimum as the site value and the excess
  threshold as its derivative; collapsing them makes a site with a 30% minimum
  remember to type 45. Feeding the minimum as `Reals.Sources.Constant.k` and the
  factor as `MultiplyByParameter.k` is algebraically identical and keeps both of
  PNNL's published names retunable alone (AHU-0021's precedent for `desired_oaf`).
- **Persistence replaces PNNL's window average.** §3.4 averages `damper_signal`
  over a 30-minute `data_window` (with `no_required_data = 10`) and tests the
  mean; this card tests the instantaneous comparison through a 30-minute
  `TrueDelay`. The latency matches, the semantics do not: a damper spending half
  the window wide open and half closed would trip the average and does not trip
  the delay. Persistence is the house form and the stricter of the two.
- **`temp_deadband` ships at 1.0 °C, not PNNL's 1 °F (0.56 °C).** The value is
  AHU-0017's and AHU-0034's, and the unfavorable and favorable gates both exclude
  equality at their common boundary. All three are judged only at a larger difference,
  those two by their `delta_min` and this one by its host gate, so the size of the
  deadband has no effect there. Sharing the number is worth more than half a degree of
  fidelity to a threshold PNNL itself calls adjustable.
- **No evaluability output.** AHU-0021 and AHU-0030 publish `yTempDeltaOk`
  because their quotient becomes meaningless as `|oat − rat|` shrinks, and this
  rule has no quotient. AHU-0017 and AHU-0034 publish it because sensor error can
  decide which of two close readings is higher. The same holds here, and a damper that
  is still open just inside the changeover is healthy. This graph is unchanged, so the
  host computes the difference itself
  ([#365](https://github.com/jscott3201/open-control-library/issues/365)).
- **The margin is 2.0 °C, not the 6.0 °C of `delta_min` on AHU-0017 and AHU-0034.** It is
  a choice of the library, twice the rule's own deadband. It has to settle only which air
  is the warmer. At 6.0 °C it hid a changeover limit 4 °C too high and a controller sensor
  that reads 5 °C low
  ([#446](https://github.com/jscott3201/open-control-library/issues/446)).
- **The active minimum is a host gate.** `min_damper_sp` is one number for a unit. Where
  demand ventilation or fan speed moves the minimum, a command that follows it can stay
  above the 30% line all day on a healthy unit
  ([#365](https://github.com/jscott3201/open-control-library/issues/365)). A published
  minimum can itself be the fault, so the site may cap it with the highest design minimum
  ([#446](https://github.com/jscott3201/open-control-library/issues/446)).
- **Both comparisons are strict** (`>` on the damper, `<` on the changeover gap).
  At `rat − oat` exactly equal to `temp_deadband` this rule stays silent where
  PNNL's `NOT (rat − oat > temp_deadband)` would evaluate — one boundary point,
  in the direction the library's strict convention always takes.
- **`fan_sp` is not bound.** §3.4.1 lists it among the process's required points,
  but it appears only in the energy estimate of §3.4 step 7, never in the detection
  test; fan speed belongs to the host's energy accounting, and binding a point a
  rule does not read would misstate the rule's data requirement.
- **The unoccupied case in §3.4's prose is left to AHU-0026.** PNNL extends the
  check to unoccupied periods, where the damper should be closed rather than at
  minimum; AHU-0026 already tests exactly that against `occ_schedule`, so this
  card's `operating_states` restricts it to occupied hours instead of carrying a
  second expectation for the same actuator.
- **The rule reads the damper command, not a measured position** (PNNL's own
  `damper_signal`, from the controller). A damper commanded to minimum and
  mechanically stuck open produces the entire physical fault and none of this
  signature; run AHU-0020 on the OA damper alongside, as AHU-0034 does.
- **`suppresses` and `suppressed_by` are empty although this rule nests
  AHU-0034.** At shipped defaults its changeover gate implies this one, its
  damper threshold is higher, and it adds a cooling conjunct — so every AHU-0034
  assertion is also one of these. Both findings are
  true and separately actionable — AHU-0034's is the sharper diagnosis, this one
  the wider net — and any suppression edge would be an index-level decision
  declared on both cards, which single-writer authoring cannot do from here.
- **`savings_range` is inherited, not transcribed.** PNNL-27338 publishes no
  annual percentage for any of its five economizer diagnostics; the band quoted
  is AHU-0034's, carried so the family reads consistently, and the card's own
  claim is the runtime integral.
- **`persist.delayOnInit = true`** (Modelica/CDL default is `false`), the
  library's standing choice: a damper already open past changeover when the
  controller restarts waits out the full 30 minutes instead of alarming on the
  first tick.
- **Every vector is authored** — PNNL-27338 publishes an algorithm and a flow
  chart, not test cases. Only differential dry-bulb is supported, so the
  vectors cover the single `ddbUnfav` comparator; §3.1's fixed high-limit
  branch is not encoded.

## Notes

AHU-0021, AHU-0030 and this rule look for excess outdoor air, and all three are judged
only while outdoor and return air are far enough apart. AHU-0021 and AHU-0030 infer the
fraction from `(mat − rat) / (oat − rat)`, AHU-0030 only while the unit heats. This rule
reads the damper command, and speaks only where outdoor air is the warmer of the two.
There AHU-0021 can evaluate too, but AHU-0030 needs heating on, and a high command alone
does not establish excess measured fraction: PNNL-27338 §3.5 runs the raw damper test
beside its OAF check against the same 30% line and reports both causes when both trip.
In genuine free-cooling weather this rule is silent by construction.

The margin costs coverage. A damper left open in outdoor air that is warmer than return
air by no more than the margin is judged by none of these rules, although that air is a
real load. A changeover limit or a controller sensor that is wrong by less than the
margin is therefore never found.

Check the minimum-position parameter before sending anyone to the roof, then
command the damper to minimum and watch it move. If the command changes and the
fault clears, the sequence never asked for minimum and the fix is at a desk
([economizer-failure](../../../playbooks/economizer-failure.md), "Too much outdoor
air").
If `oa_dmpr_cmd` already sits at minimum while the space says otherwise, this
rule was never going to see it, and AHU-0020 is the one to run.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
flush/warm-up exclusion; minimum commissioning; command vs measured position.

**What the site needs.** Settle these at commissioning. They decide whether this rule
can give a verdict on the unit at all.

- Which quantity the economizer changes over on. Only a difference of dry-bulb
  temperatures fits this rule.
- The margin: 2.0 °C, or more where the sensors differ from the controller's or its
  deadband is wide.
- `min_damper_sp`, and whether the minimum position ever moves above the rule's line.
- For one that moves, the point that publishes it, or the table and the point it is read
  against.
- Optional where a point publishes the minimum, and needed where neither a point nor a
  table gives it: the highest damper position that the design needs as a minimum at any
  fan speed and occupancy. The design gives an airflow, so take the position from the
  balancing records: the one that gave the highest design minimum airflow at the lowest
  fan speed. Do not take the highest position seen in operation.

With none of the last two the rule stays silent for good on a unit whose minimum moves.
Without the highest design minimum, a raised minimum and a CO2 sensor stuck high stay
hidden. With it, three false alarms are possible: a value entered too low; a purge or an
air quality override that opens the damper further and that the host does not know of;
and a damper that is modulated to hold a measured airflow, which can open further by
design. Do not enter the value on a unit of that last kind. The lower of the two values
fits only the question of this rule, whether the damper is open too far. A rule that
asks whether it is open far enough keeps the published one.

**Evidence.** min_damper_sp must be commissioned before deployment — the
shipped 20% (→30% strict threshold) is a placeholder; uncommissioned → NO_EVAL.
A minimum that never moves goes there. For one that moves, enter neither its highest nor
its lowest value there. The 0.5% covers rounding, and a command exactly on
minimum plus 0.5% counts as at minimum. Round |oat − rat| to 0.01 °C before the
comparison, so that readings in tenths that are 2.0 °C apart count as 2.0.
oat/rat quality-gated with recorded identities, and with whether the controller reads
the same outdoor sensor. oa_dmpr_cmd is a command:
stuck-open claims need AHU-0020 feedback or flow evidence.

**State.** Eligibility loss (gate or invalid/stale samples)
withholds the verdict and discards persistence; the full delay re-runs on
resumption. Rebinding starts a new instance; state is never carried across.

**A finding of its own.** Show the site a published minimum that is more than 0.5% above
the highest design minimum, also while the damper is not judged.

**Verdict.** Warm-up purge and scheduled pre-occupancy flush are named
exclusions → NO_EVAL; unoccupied hours belong to AHU-0026. |oat − rat| no more
than the margin → NO_EVAL. Command at the active minimum → NO_EVAL. Command above the
rule's line with that minimum not known → NO_EVAL, unless it is more than 0.5% above the
highest design minimum. Changeover not on a dry-bulb difference, or not
known → NO_EVAL. Show with NO_EVAL which of these is the reason.

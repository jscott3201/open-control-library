---
schema: ocl/card/v1
kind: fault
derived_from: null
id: RTU-0006
name: Insufficient ventilation air
equipment: rtu
status: verified
phase: 2
method: rule
severity: 2
category: COMFORT_ENERGY
confidence: MEDIUM
estimation_method: QUALITATIVE_ONLY
source:
  - "HVAC FDD Reference v1.0 §11, RTU-0006"
  - "PNNL-23790 (RTU AFDD6)"
  - "ASHRAE Standard 62.1"
  - "PNNL EEM-06 (OA damper faults)"
g36: null
clusters: []
suppresses: []
suppressed_by: [AHU-0028]
related: [RTU-0005, AHU-0006, AHU-0026, RTU-0010]
playbooks: [economizer-failure]
operating_states: "occupied with the supply fan running — both conjuncts are in the graph (occ_schedule, sf_status), because the reference writes them into the fault equation and both are canonical RTU points"
preconditions: "Occupancy schedule data available and current; the host evaluates the schedule (time zone, calendar, holidays) into the boolean occ_schedule point, and a stale or unknown schedule makes the verdict NO_EVAL rather than healthy. design_min_oa_fraction must be this unit's own: its design minimum outdoor airflow divided by its supply airflow. The default 0.15 is a placeholder, and until the site has entered the value the verdict is NO_EVAL: against 0.15, a healthy unit designed for 0.08 alarms after 30 minutes. Where the supply airflow changes, enter the lowest fraction that the healthy unit may have, which is normally the one at its highest supply airflow. An entered fraction of 0.05 or less is NO_EVAL throughout, because even no outdoor air at all is then within the margin. A measured fraction that low is the fault itself. Demand ventilation, by CO2 or by an occupancy sensor, runs the unit below its design minimum on purpose, and while it does the verdict is NO_EVAL. Commissioning records once whether the unit has it; a unit without it needs nothing. The host reads the state from the present minimum that the controller asks for, compared with the design minimum in the same unit, or from a status that means that the minimum is below design now. A status that says only that demand ventilation is enabled or active does not count, because it would close the gate for good. The state is never read from the outdoor air fraction, because the fault looks the same. If neither can be read, or it is not known whether the unit has demand ventilation, the verdict is NO_EVAL throughout. MAT must pass its integrity gate (AHU-0028, see suppressed_by): the fraction is a ratio of temperature differences, so a biased mixed-air reading moves it directly, and a low MAT biases the fraction downward when oat > rat but upward when oat < rat. The temperature-difference gate is signalled in-rule by yTempDeltaOk; when it is false the verdict is NO_EVAL, not healthy."
points:
  - Outside_Air_Temperature_Sensor
  - Return_Air_Temperature_Sensor
  - Mixed_Air_Temperature_Sensor
  - Fan_On_Off_Status__Supply_Fan
  - Occupancy_Command
outputs:
  - name: yFault
    description: True while the outdoor air fraction has stayed more than oa_deficit_margin below design_min_oa_fraction, occupied and with the supply fan running, for at least alarm_delay, with the temperature difference large enough to evaluate
  - name: yTempDeltaOk
    description: Evaluability signal — true when |oat − rat| exceeds min_delta; false means NO_EVAL and the host must ignore yFault
params:
  design_min_oa_fraction:
    default: 0.15
    unit: "1"
    description: "Design minimum outdoor air fraction the unit owes its occupants (0–1). PER-UNIT VALUE: 0.15 is a placeholder. Where the supply airflow changes, enter the lowest fraction of the healthy unit. At or below oa_deficit_margin even no outdoor air at all does not alarm"
    cxf: designConst.k
  oa_deficit_margin:
    default: 0.05
    unit: "1"
    description: Tolerance below the design minimum before the shortfall counts as a fault
    cxf: deficitBig.t
  min_delta:
    default: 6.0
    unit: "°C"
    min: 5.3
    range_basis: "A rule of thumb from sensor accuracy: at 5.3 K, sensors good to ±0.2 K leave the fraction known to about ±0.05 by root sum of squares, before stratification in the mixing box, which is all of this rule's 0.05 margin; PNNL-27338 (3.6) uses that margin from only 4 to 5 °F (2.2 to 2.8 K), where such sensors give about ±0.10 (see Deviations)."
    description: Minimum |oat − rat| for the fraction to be meaningful; below it the rule is not evaluable
    cxf: deltaOk.t
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (30 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: RTU outdoor air intake — indoor air quality rather than energy
  savings_range: "IAQ primary; energy impact secondary — under-ventilation saves thermal energy while failing the occupants"
  climate_sensitivity: neutral
  runtime_estimation: "none — the reference publishes no formula and there is no waste term to compute. Fixing this fault costs energy rather than recovering it, so a host must not accumulate savings from yFault"
emissions:
  scope: "1|2"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:3ddfc3f969cabb673305c879c5b289171d39fc961f4b5cd3538fb6e560a06a8b"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:24f329c3df9457ef999b5f379cee1c36"
  mutants: { caught: 4, total: 4 }
---

## Description

The unit is not delivering the outdoor air its occupants are owed: the building
is occupied, the fan is running, and the mixing-box energy balance puts the
outdoor share of the supply below the design minimum by more than the allowance.
Unlike every other fault on this quotient the finding is a health one — ASHRAE
62.1 sets the minimum for a reason, and a unit that misses it accumulates CO₂,
humidity and whatever else the space generates — which is why the reference
rates it severity 2 against its excess-air twin's 3. Nothing about
under-ventilation announces itself: the space holds temperature better than it
should, and the energy signature runs the wrong way, so a bill review will never
find it. The fraction is inferred from three temperatures rather than measured,
which makes the diagnostic cheap and makes it conditional — hence the explicit
evaluability output.

## Detection Logic

```
yTempDeltaOk = |oat − rat| > min_delta                  (false ⇒ host reports NO_EVAL)
denominator  = oat − rat if yTempDeltaOk else 1 K
oaf          = (mat − rat) / denominator
yFault       = (design_min_oa_fraction − oaf > oa_deficit_margin)
               AND occ_schedule AND sf_status AND yTempDeltaOk,
               sustained for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![RTU-0006 block graph](diagram.svg)

The fraction core is RTU-0005's, unchanged; `deficit` subtracts the other way
round so the test is a positive gap against a positive threshold — the same
identity read from the other side, since `oaf < design − margin` exactly when
`design − oaf > margin`. Occupancy and fan status are conjoined in-graph and
participate in the persistence: the 30-minute clock starts when the last
conjunct becomes true, so a deficit that predates occupancy is timed from the
start of the occupied period, not from the start of the deficit. `deltaOk` guards
the division before it: while it is false, `denominator` replaces `oat − rat`
with 1 K, so `oat = rat` never reaches `oaf` and a host in Checked execution
never has a frame refused there. The quotient it produces then means nothing
and may raise `deficitBig`, but cannot pass `gate`; above `min_delta` the
divisor passes through unchanged. Garbage arithmetic can only make the rule
report itself unevaluable. Both comparisons are strict: a fraction sitting exactly at
`design_min_oa_fraction − oa_deficit_margin` is not a fault, and a difference of
exactly `min_delta` is not evaluable. `persist` requires 30 continuous minutes,
riding out a damper stroke and a purge cycle; recovery is immediate, and
`delayOnInit = true` requires a fresh 30 minutes if a deficit is present at initialization.

## Possible Diagnoses

1. OA damper stuck closed or nearly closed
2. OA damper minimum position set too low
3. OA intake blocked — debris, snow, or ice
4. Exhaust fan creating negative building pressure

## Energy Impact

COMFORT_ENERGY, MEDIUM confidence, QUALITATIVE_ONLY, mapped to PNNL EEM-06 (OA
damper faults). The reference publishes no savings range or runtime formula
because there is nothing to compute: under-ventilation is not waste. A unit
conditioning 5% outdoor air instead of 15% spends less on that air than it
should, and correcting the damper raises the heating and cooling load rather
than lowering it.

**A host that accumulates energy savings across the fault library must exclude
this rule explicitly.** AHU-0006 carries the same warning for its low branch;
this rule is that branch made reachable, so it matters more here. The number
worth carrying runs the other way — the ventilation the occupants did not get —
and the rule has the fraction for it (`deficit.y`) but not the airflow to turn
it into cubic metres.

## Emissions Impact

Scope 1 or 2 depending on how the unit heats, QUALITATIVE_EMISSIONS, MEDIUM
confidence. The reference's figure is 50–300 kg CO₂e/yr with IAQ primary and
emissions secondary; the sign is negative, in that fixing the fault raises
emissions slightly by restoring the ventilation load the unit was supposed to
carry. No avoided-emissions basis applies, and none is claimed.

## Deviations

- **Demand ventilation is a host gate.** The graph compares with the design minimum and
  knows no lower one. Replayed at 0.07 against a design of 0.15, a healthy unit in a
  half-empty building alarms after 30 minutes. The gate also takes away real findings: a
  damper that is shut while the controller asks for less than the design is not found
  then, only in 30 unbroken minutes at the design minimum.
- **The design fraction belongs to the unit, and it moves with the supply airflow.**
  Replayed on a unit with 0.35 at its lowest flow and 0.15 at full flow, the rule alarms on
  the healthy unit at full flow with 0.35 entered and is silent with 0.15. RTU-0005 needs
  the other end of the range, so the two rules can carry different values.
- **`min_delta` default adopted, not transcribed.** The reference states the
  fraction is computed only when `|OAT − RAT| > min_delta` but omits the
  parameter from its tunables table. This card adopts 6.0 °C, the value
  RTU-0005, AHU-0021 and AHU-0030 use, so every rule running this quotient
  agrees on when it is meaningful (PNNL-27338 asks for at least 4 to
  5 °F for the same computation). A site that retunes one should retune all of them, but this rule
  goes no lower than 5.3 °C.
- **The smallest `min_delta` is higher here than in the other rules on this
  quotient.** At the smallest value the sensor error should be no larger than the
  rule's margin. The other rules meet that at 2.7 °C with margins of 0.10 or more,
  this one with its 0.05 only from 5.3 °C. The ±0.05 in `range_basis` adds
  independent errors of ±0.2 K in the three sensors as a root sum of squares, for
  a fraction near 0.15. With all three wrong in the worst direction it is ±0.08 at
  5.3 K, and sensor placement and stratification in the mixing box come on top. If
  [#370](https://github.com/jscott3201/open-control-library/issues/370) changes the
  margin, the 5.3 °C is worked out again there.
- **The deficit is computed as a positive gap.** The reference writes
  `oa_fraction < (design_min_oa_fraction − oa_deficit_margin)`, which
  implemented literally folds the two tunables into one threshold and stops a
  host retuning either alone. Subtracting the fraction from a
  `Reals.Sources.Constant` keeps both as independent `set_param` paths, keeps
  every parameter non-negative, and is algebraically identical.
- **Occupancy and fan status are in the graph, unlike RTU-0005's economizer
  term.** `occ_schedule` and `sf_status` are canonical RTU points with measured
  or host-published values, so the reference's `in_occupied_schedule AND
  sf_status = ON` transcribes directly rather than needing a mode enumeration
  the point dictionary does not carry (precedents: AHU-0018, AHU-0030). What
  stays host-side is the schedule's provenance — time zone, calendar, holidays.
- **Evaluability is an output, not just a precondition.** The `min_delta` test
  is computable from this rule's own inputs, so SCHEMA.md requires exposing it
  as `yTempDeltaOk`. False `yFault` under false `yTempDeltaOk` means "unknown",
  not "healthy", and on a health fault that distinction is the whole point.
- **Both comparisons are strict** (`>`). The reference does not specify boundary
  behavior and CDL `Reals` offers no `GreaterEqual`. One caveat on the deficit
  edge: the nominal alarm point — a fraction of exactly 0.10 against a 0.15
  design and a 0.05 margin — is not representable in binary, and the computed
  gap lands two ulps below the double nearest 0.05, so it reads healthy. Decimal
  arithmetic gives the same verdict through the strict `>`, so the rounding
  hides nothing; a host binding coarsely quantized temperatures should still not
  read anything into a fraction sitting on the threshold.
- **The divisor is guarded before the division, on `yTempDeltaOk`.** Checked
  execution, the engine's host default, checks every active block equation and
  refuses a frame whose quotient is non-finite, so gating after the division
  cannot help
  ([#322](https://github.com/jscott3201/open-control-library/issues/322)).
  `denominator` substitutes 1 K for `oat − rat` while the rule cannot judge;
  above `min_delta` the divisor passes through and the verdict is the unguarded
  graph's.
- The reference publishes no worked vectors for this fault, so every scenario in
  `vectors.json` is authored from the equation.
- `persist.delayOnInit = true` (Modelica/CDL default is `false`), the library's
  standing choice: a deficit already present at load waits out the full 30
  minutes instead of alarming on the first tick after a restart.

## Notes

This rule catches what AHU-0006 cannot. FC#6 tests the same quotient
symmetrically against a 0.30 tolerance, so with `%OAmin` at 0.15 its low-side
alarm point is a fraction below −0.15 — which no physical mixing box can
produce, so a damper welded shut reads healthy there. Here the alarm point is a
fraction below 0.10 and the same shut damper alarms. The two are complementary:
FC#6 polices deviation from a G36 minimum-OA state in either direction with a
band sized to suppress false alarms, and this is the dedicated under-ventilation
alarm. A site that wants a real ventilation-deficit alarm deploys this one.

A negative inferred fraction reads as a large deficit and alarms. With honest
sensors that is a genuine finding — a shut damper plus heat picked up before the
sensor. With a lying `mat` it is not a ventilation finding at all, which is what
the `suppressed_by: [AHU-0028]` contract exists to silence: AHU-0028's graph
consumes nothing but `mat`, `oat` and `rat`, so the host instantiates it against
this RTU's own three points and deploys the pair together. When both are active
the sensor is the story and the fraction is noise.

Field-verify before dispatching a damper repair: a CO₂ reading in the space, or
a smoke pencil at the intake, measures the thing that matters and costs an
afternoon. If the fraction is genuinely low, command the damper open and watch
mixed air move toward outdoor — no movement means actuator, linkage, or a
blocked intake ([economizer-failure](../../../playbooks/economizer-failure.md)
playbook), movement means the sequence never commanded minimum position and the
fix is at a desk. Check the intake screen first in a climate that gets snow.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
schedule staleness; suppressor states; biased mat in both orderings.

**What the site needs.** Settle these at commissioning. They decide whether this rule
can give a verdict on the unit at all.

- The unit's own design minimum fraction, from the design outdoor and supply airflows.
- Demand ventilation: not on the unit, or a point that shows when the minimum is below
  design. Otherwise the rule stays silent for good.
- For a point that publishes the present minimum: the design minimum in the unit of that
  point, damper position or airflow, and for each fan speed where it varies. Allow for
  rounding, or a reading of 19.9 % against a design of 20 % closes the gate for good.

**Evidence.** Commissioned design fraction (deficit reverses with oat/rat
order, so MAT bias matters both ways); occ_schedule provenance/freshness and
independent sf_status proof as on AHU-0018, AHU-0040 and AHU-0041.

**State.** Eligibility loss (gate, invalid/stale samples, suppression)
withholds the verdict and discards persistence; the full delay re-runs on
resumption. Rebinding starts a new instance; state is never carried across.
Suppressor: only an AHU-0028 instance bound to this unit's own oat/rat/mat at
its stamped content id, gates met and inputs fresh, may suppress; while it
asserts the outward verdict is SUPPRESSED (reason AHU-0028/instance), not OK. A
missing, stale, draft, or differently-stamped suppressor has no authority:
verdict NO_EVAL (suppressor unavailable), never OK and never a valid
suppression. On its fresh recovery this rule restarts persistence;
pre-suppression ticks never count. Demand ventilation below design withholds and restarts in
the same way. It hides three real faults: a damper that is shut, for as long as demand
ventilation is never at the design minimum for more than 30 minutes; a CO2 sensor stuck low,
which keeps a full room short of air; and a minimum set too low at its source. If "demand
ventilation below design" stays the reason in a busy building, measure the CO2.

**Verdict.** yTempDeltaOk false, a stale schedule, no design fraction entered or one of
0.05 or less, or demand ventilation below design or not known → NO_EVAL. Show with it
which of these is the reason.

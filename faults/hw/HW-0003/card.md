---
schema: ocl/card/v1
kind: fault
derived_from: null
id: HW-0003
name: Boiler or HW pump operating above OAT lockout temperature
equipment: hw
status: verified
phase: 2
method: rule
severity: 3
category: CRITICAL_WASTE
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §14 (ch. 'Hot Water Plants', pdf pp. 126-127), HW-0003"
  - "PNNL RetuningOpps H01 (provenance identifier only; no prevalence figure is cited for this fault)"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [HW-0001, HW-0002, AHU-0018]
playbooks: [hot-water-plant-faults]
operating_states: all
preconditions: "oat must be a trustworthy outdoor reading. A sensor in the afternoon sun or above a warm roof reads high, and the rule then alarms on a plant that is right to run in cool weather. A sensor that reads low hides the fault: the plant runs above the lockout temperature and the rule does not see it. Where the rule reads the same sensor as the plant's own lockout, a high reading raises no alarm, because the plant locks out on it too, but a low one still hides the fault. Cross-check against a nearby weather station or a second outdoor sensor before dispatching on a fleet of these. The plant must not be serving a domestic hot water load: diagnosis 4 is DHW demand legitimately keeping a boiler firing in July, and nothing in three points distinguishes a boiler making 60 °C service water from a boiler heating an empty building. Sites with combined heating/DHW plants must exclude this rule, gate it on the DHW valve position host-side, or accept that the summer months are noise. boiler_status and hw_pump_status must belong to the same plant as oat; on a multi-boiler plant either may legitimately be bound to the OR across boilers, which is the one place in this library where that aggregation is correct (contrast HW-0001, where it destroys the measurement). Both status points should be proof of operation — a current switch or a flow proof — rather than the command echoed back from a relay."
points:
  - Run_Status
  - Pump_On_Off_Status__Hot_Water_Pump
  - Outside_Air_Temperature_Sensor
outputs:
  - name: yFault
    description: True while the boiler or the HW pump has been running with the outdoor air temperature above heating_plant_lockout_temp, continuously for lockout_check_duration
params:
  heating_plant_lockout_temp:
    default: 16.0
    unit: "°C"
    description: Outdoor air temperature above which the heating plant should be locked out. 16 °C (61 °F) is the reference's default and a common code and retro-commissioning value; sites with high-mass buildings or 24-hour perimeter loads sometimes set it higher, and that is a finding rather than a reason to retune
    cxf: mildOat.t
  lockout_check_duration:
    default: 3600.0
    unit: s
    description: How long the plant must run above the lockout temperature before the alarm asserts (60 min). This is the rule's only timer — the reference states no separate AlarmDelay for this card, so the duration is the persistence (see Deviations)
    cxf: sustained.delayTime
energy_impact:
  affected_subsystem: Entire HW plant above lockout temp
  savings_range: "No generic savings range claimed. Only where the host independently meters fuel per firing boiler and power per running pump, and attributes the summed draw to flagged hours with no legitimate heating/DHW/freeze/process load being served, is that metered sum waste (see runtime_estimation); the rule itself has no meter input"
  climate_sensitivity: both (worst in the swing seasons)
  runtime_estimation: "Contingent host-side estimate only — this rule has NO meter input (its points are boiler_status, hw_pump_status and oat), so nothing here is measured by the rule. If the host independently meters both sums, waste_kw = (sum of metered fuel input over boilers actually firing) + (sum of metered electrical draw over pumps actually running) — the plant-level OR in the graph detects that anything is running; energy is summed per firing/running unit, never a single boiler’s value for a multi-boiler plant. Neither term is in this rule’s point set: the host supplies metered fuel power (HW-0002’s fuel_power where metered) and pump electrical draw, per unit."
emissions:
  scope: "1+2"
  method: PROXY_EMISSIONS
validation:
  - kind: simulation_fpr
    harness: simharness/v1
    date: 2026-08-20
    fleet: "EnergyPlus 25.1 OfficeLarge STD2019 Denver, one July + one January week, plant mode at 60 s"
    scenarios: 2
    failures: 0
    notes: "single RunPeriod with timeline/cadence validation; supersedes earlier outputs whose 900 s source cadence had been mislabeled as 300 s"
verified:
  content_id: "oce:canon1:75e60efa99f897386ad75fa03d6ac2024a3451c31524f0955dcd0fb93819f5df"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:33da010e715f9073eb345ca4b6cd4dac"
  mutants: { caught: 3, total: 3 }
---

## Description

The reference calls the outdoor air lockout one of the simplest and
highest-return fixes in its catalogue, and the arithmetic is why: above about
16 °C, where no legitimate heating, DHW, freeze-protection or process load is
being served, every therm the boiler burns and every kilowatt the pump draws
is waste in full — not a percentage of waste, the whole thing. The familiar
shapes are lockouts left out of a sequence, set to a temperature nobody
revisited, or overridden one cold April morning and never released. No
prevalence figure is claimed for this fault. The pump half matters as much as the boiler half and is easier
to miss — a circulator running all summer costs its full draw, keeps the piping
warm and pushes heat into ceilings the cooling plant then removes, which is why
the equation is a disjunction rather than a boiler test with a pump footnote.

## Detection Logic

`plant_stops_one_tick_later` asserts the exact 3600 s expiry tick.

```
yFault = (boiler_status OR hw_pump_status)
     AND oat > heating_plant_lockout_temp
     sustained continuously for lockout_check_duration
```

Block graph (`graph.cxf.jsonld`):

![HW-0003 block graph](diagram.svg)

`plantOn` is evaluated tick by tick rather than per point, so a lead pump handing
over to a boiler keeps the condition continuously true across the handover; a
rule written as two per-point tests would miss that hour. `mildOat` is strict, so
exactly 16.0 °C is not above the lockout.

`sustained` is the whole timing story: one `Logical.TrueDelay` at 60 minutes,
which is simultaneously the reference's `lockout_check_duration` and the only
persistence this card has (see Deviations). An hour rides out a morning warm-up
finishing as the sun comes up, a boiler completing the cycle it was in when the
outdoor temperature crossed, and a flow proof chattering on a pump changeover.
Persistence is continuous, not accumulated — a dip back under the lockout
discards the elapsed time rather than pausing it — and `delayOnInit = true`, so
a plant already running above its lockout at restart waits out the full hour.
The alarm falls the instant the plant stops, with no release delay.

## Possible Diagnoses

From the reference's HW-0003 card. Diagnosis 5 is narrowed to the one case of a
low sensor that raises this alarm:

1. Boiler lockout sequence never programmed — the most common cause and a $0
   remote fix
2. Lockout setpoint set too high — a plant locked out at 21 °C looks programmed
   and behaves almost as badly; this survives a casual review of the sequence
3. Lockout overridden by an operator, usually a shoulder-season cold snap with
   no expiry on the override
4. Domestic hot water demand keeping the boiler on — not a fault, and invisible
   to this rule; a host precondition rather than a diagnosis (see Deviations)
5. The plant's own OAT sensor reading low, where this rule reads another one that
   is right. The plant then does not know that it is warm outside. Free to rule
   out: compare the two sensors with each other and with a weather station

## Energy Impact
CRITICAL_WASTE, PROXY_ESTIMATION — contingent on host metering this rule does not
perform. The rule's inputs are two operation proofs and outdoor-air temperature; it
has no fuel, thermal or electrical meter input, so hardware the plant may not have
determines whether any number exists at all. Where the host independently meters
both sums and no legitimate heating/DHW/freeze/process load is being served:

```
waste_kw = Σ fuel_power over firing boilers + Σ pump_kw over running pumps
```

Every summed term is waste under those conditions; the graph's plant-level
OR detects *that* something is running, and a single boiler's value never
prices a multi-boiler plant. Where either sum is unmetered, the finding is
qualitative only (plant proven running above lockout) and no kW figure is
claimed. Climate sensitivity is "both": cost peaks in swing seasons, and in
a cooling-dominant climate the shed pipe heat also loads the chillers.
Confidence is MEDIUM because a plant that is right to run can still give the alarm:
one that serves a process load, which no precondition excludes, or one on a cool day
that an outdoor sensor in the sun reads as warm.

## Emissions Impact
Scope 1 + 2, PROXY_EMISSIONS, contingent as in Energy Impact; no annual figure is
claimed. Only where the host meters the fuel and pump sums above: boiler fuel is
Scope 1 on a static combustion factor, pump electricity is Scope 2 on the marginal
operating emissions rate (MOER). Where the sums are unmetered there is no emissions
quantity to convert, only the qualitative finding that fuel/electricity are being
spent above lockout.

## Deviations

- **Energy/emissions classification (catalog correction, GitHub #165).** The rule has no meter input — boiler_status, hw_pump_status and oat only — so its energy/emissions classification cannot be unconditional: reclassified from DIRECT_MEASUREMENT/DIRECT_EMISSIONS to contingent PROXY_ESTIMATION/PROXY_EMISSIONS, quantified only where the host independently meters fuel per firing boiler and power per running pump. The confidence, HIGH before, is MEDIUM for a reason of its own (Energy Impact). The former >25% lockout-prevalence figure is deleted (unsupported: no primary page or denominator supplied).

- **There is one timer, and it is the reference's `lockout_check_duration`.**
  The tunables line ends at "`lockout_check_duration = 60 min,`" and no
  `AlarmDelay` appears for this card anywhere in the chapter. Rather than adopt
  one and stack two hours of delay on a fault that is fully decided in one, the
  rule reads the duration as the persistence, which is what "sustained for
  lockout_check_duration" says in the equation. A host wanting a separate alarm
  persistence must add it downstream.
- **Diagnosis 4 and the rule's own outdoor sensor are host preconditions, not
  detections.** A boiler firing in July for a DHW load and one firing because the
  lockout was never programmed produce identical values on all three points. So do
  a plant that runs on a cool day and one that runs on a warm day with a sensor
  reading 8 °C low. The DHW case generates false positives at scale — combined
  heating/DHW plants are common in older buildings. A low sensor generates silent
  misses and a high one false alarms, and neither has an in-rule remedy. All are
  recorded in `preconditions` so a host can gate or cross-check. The reference
  lists a low sensor as a cause without saying whose. Where rule and plant share
  it, it cannot raise this alarm.
- **Strict `>` at the lockout temperature,** as the reference writes it; CDL
  `Reals` has no `GreaterEqual` in any case. A plant running at exactly 16.0 °C
  reads clear. The disagreement is measure-zero and errs toward silence, but a
  BAS that quantises outdoor temperature to whole degrees will sit on the
  boundary often, and should set the parameter between two quantisation levels.
- **The disjunction is plant-level, and the OR across boilers is correct here.**
  This rule asks whether *anything* is running, so an OR of individual boiler
  statuses preserves the question exactly — the opposite of HW-0001, which
  counts transitions of a specific burner and is destroyed by the same
  aggregation. Both cards state the constraint.
- **`TrueDelay` asserts at exactly `T + delayTime`,** so the realized test is
  "above the lockout for at least `lockout_check_duration`, including the maturity tick" at tick
  resolution: a plant that stops on the maturity tick is never reported, and one
  that runs a single tick longer asserts for that tick and clears.
- **`operating_states: all`, deliberately.** Every other rule in the hot water
  chapter is gated to the heating season; this one detects a plant behaving as
  though it were the heating season when it is not, so gating it that way would
  delete it. The graph needs no operating state — two proofs of operation and a
  temperature.
- **`clusters: []`.** `clusters/clusters.json` defines no cluster containing a
  hot water plant rule. CLU-07 (Unnecessary Plant Operation) is the syndrome
  this fault belongs to on the heating side and this card is a candidate member;
  adding it is the cluster owner's edit.
- **The energy formula's inputs are not this rule's inputs.**
  `waste_kw = boiler_current_kw + hw_pump_kw` needs a fuel measurement and a
  pump power measurement, and the hot water point dictionary carries neither as
  a plant-power point. The host supplies them — `fuel_power` from HW-0002's
  point set where metered, pump draw from the pump or drive family — and the
  formula is otherwise transcribed unchanged. On a multi-boiler plant the
  boiler term is the sum over boilers actually firing (and the pump term the
  sum over pumps actually running): the graph detects plant-level operation
  with an OR, but a single boiler's fuel input does not price the plant.
- **No test vectors are transcribed, because the reference publishes none.** All
  twelve scenarios in `vectors.json` are authored from the equation and replayed
  against the pinned engine rev.
- Severity 3, phase 2, `method: rule`, `category: CRITICAL_WASTE` and both
  tunable defaults are the reference's chapter 14 card. `g36: null` — a PNNL
  retro-commissioning finding (RetuningOpps H01), not a G36 clause.

## Notes

Settle the DHW question before deployment, not after. On a combined heating/DHW
plant this rule alarms every summer day, and the right response is not to widen
the parameter — 16 °C is correct — but to exclude the rule, gate it host-side on
the heating loop's isolation valve or the DHW valve position, or bind
`boiler_status` to a boiler that does not serve DHW where the plant has a
dedicated one. Widening the lockout converts a false positive into a real fault.

Check the outdoor air sensors before dispatching anyone. The rule's sensor in the
sun makes a false alarm, and the plant's own sensor reading low is diagnosis 5.
The check is free, and the plant's sensor often feeds the reset schedules of the
building too, so finding it resolves more than this fault. AHU-0018 is the same
finding at another scale; where both fire, fix the plant first, and expect one
cause — a commissioning phase that got cut.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only). Conformance cases specified, not yet implemented, in the host matrix at
[GitHub #169](https://github.com/jscott3201/open-control-library/issues/169):
DHW summer firing; biased oat both ways; proof vs echo; plant-OR scope.

**Evidence.** boiler_status/hw_pump_status are operation proof (current/flow),
not relay echo. A multi-boiler OR is accepted here — lockout is a plant
statement (contrast HW-0001). oat plant-local and quality-gated/cross-checked
(preconditions).

**State.** DHW load is a named exclusion: combined heating/DHW plants gate on
DHW valve/load host-side or are not bound. Invalid samples are not fed and
break continuity (timers restart on recovery); rebinding starts a new instance.

**Verdict.** FAULT only same-plant points, DHW excluded, oat trustworthy.

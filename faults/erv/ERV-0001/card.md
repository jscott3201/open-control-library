---
schema: ocl/card/v1
kind: fault
derived_from: null
id: ERV-0001
name: Sensible effectiveness degradation
equipment: erv
status: verified
phase: 2
method: statistical
severity: 3
category: EFFICIENCY_LOSS
confidence: MEDIUM
estimation_method: BASELINE_COMPARISON
source:
  - "HVAC FDD Reference v1.0 §15, ERV-0001"
  - "Nehasil et al. 2021"
  - "Mattera et al. 2020"
  - "PNNL EEM-37 (optimized heat recovery wheel)"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [ERV-0002]
playbooks: [erv-effectiveness]
operating_states: "ERV enabled with both supply and exhaust fans running"
preconditions: "Both fans must be running. The graph consumes erv_enabled and holds the alarm down while it is false, but an enable command is not proof that air is moving: a unit enabled with a failed exhaust fan reads as low effectiveness, correctly in arithmetic and wrongly in diagnosis, and the ERV dictionary carries no fan-status point to separate the two. The host must also not evaluate during frost protection — a unit in preheat, wheel-speed reduction, or bypass is recovering less on purpose, and erv_frost_prot (ERV-0002's point) is the flag to gate on. Frost protection that cannot be read is possible only in cold weather: the verdict is then NO_EVAL while the entering air is at or below a limit that the site enters, and until a hold time that the site enters has passed after it. In a gap in the readings shorter than 15 minutes, after a reading at least 3 °C above the limit, the hold time goes on as before. In any other gap the verdict is NO_EVAL, and after it, or after a restart of the host, the hold time counts from the first good reading. Without the two, or on a unit whose protection stays on until somebody resets it, the verdict is NO_EVAL throughout. The host must not evaluate either while the unit stops or slows its wheel, or leads air past the core, for free cooling or to keep the supply air from getting too warm. A healthy unit alarms after 30 minutes with its wheel stopped at 14 °C outdoors and 23 °C exhaust air, and with its wheel slowed to hold 13 °C at 0 °C outdoors and 22 °C exhaust air. Both count as free cooling here. It is possible only while the entering air is at or above a lower limit that the site enters, the lowest temperature at which the unit does one of the two, and cooler than the exhaust air. On a unit that changes over on enthalpy or at a fixed temperature, or if this is not known, it is possible above the exhaust temperature too. While it is possible, the verdict is NO_EVAL if the state is active or cannot be read. While it is not possible, the rule is judged whatever the state says. If the site enters no lower limit, free cooling counts as possible at any lower temperature. The state comes from the mode or from the command to the wheel or the bypass damper, never from a rotation proof or a damper position, because a dead wheel or a stuck bypass damper would then excuse itself. A mode point that leaves one of the two out does not count for that one. For both states commissioning records once whether the unit has the function; one that it does not have never blocks the rule, and if this is not known, the state counts as one that cannot be read. Each time the rule starts or a gate opens, the quiet result is NO_EVAL, not healthy, until the rule was judged without a break for the whole alarm_delay: on a unit whose frost control runs for 5 minutes in every 30, that never happens, and a dead wheel is not found. All three temperature sensors must be trustworthy and correctly positioned: entering upstream of the recovery device, leaving downstream of it and upstream of any coil, exhaust on the building side. A leaving-air sensor mounted after the preheat coil measures the coil, not the wheel. Temperature-difference evaluability is signalled in-rule by yTempDeltaOk; when it is false the verdict is NO_EVAL, not healthy."
points:
  - Outside_Air_Temperature_Sensor__Energy_Recovery_Ventilation_Unit
  - Recovery_Leaving_Outside_Air_Temperature_Sensor
  - Exhaust_Air_Temperature_Sensor
  - Enable_Status
outputs:
  - name: yFault
    description: True while the measured sensible effectiveness has stayed more than effectiveness_threshold below baseline_effectiveness for at least alarm_delay, with the ERV enabled and the temperature difference large enough to evaluate
  - name: yTempDeltaOk
    description: Evaluability signal — true when |erv_exhaust_temp − erv_oa_entering_temp| exceeds min_delta_for_eval; false means NO_EVAL and the host must ignore yFault
params:
  baseline_effectiveness:
    default: 0.75
    unit: "1"
    description: Design sensible effectiveness of the recovery device (0–1). Per-unit configuration — the shipped 0.75 is the reference's population default, not this unit's rating (see Deviations)
    cxf: base.k
  effectiveness_threshold:
    default: 0.15
    unit: "1"
    description: Shortfall below baseline that counts as degradation (0.15 = 15 effectiveness points)
    cxf: shortHigh.t
  min_delta_for_eval:
    default: 5.0
    unit: "°C"
    min: 2.0
    range_basis: "A rule of thumb from sensor accuracy: at 2 K, sensors good to ±0.2 K leave the effectiveness known to about ±0.13 by root sum of squares, just inside this rule's 0.15 margin, and not far below it sensor error alone decides the verdict (see Deviations)."
    description: Minimum |exhaust − entering| for the effectiveness ratio to be meaningful; at or below it the rule is not evaluable. The smaller the difference, the larger the share of sensor error in the ratio
    cxf: deltaOk.t
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous degradation required before the alarm asserts (30 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: Energy recovery — lost heat/cool recovery
  savings_range: 10-30% of recovery energy lost
  climate_sensitivity: both
  runtime_estimation: "lost_kw = (baseline_eff − actual_eff) × airflow × cp × |erv_exhaust_temp − erv_oa_entering_temp|"
emissions:
  scope: "1+2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:f8c27a1510fa3b1dc58a1f0a4cabaccccb866e5c18af1078107b28dfb8275884"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:d7b9a32414965badb66067d7134771e6"
  mutants: { caught: 4, total: 4 }
---

## Description

An energy recovery device is a heat exchanger between two air streams, and its
whole value is the fraction of the available temperature difference it manages
to move. That fraction is measurable from three temperatures: how far the
incoming outdoor air was dragged toward the exhaust temperature, over how far it
could have been dragged. A wheel that has stopped turning, a plate core packed
with dust, a bypass damper stuck open, a run-around loop that lost its pump —
all read the same way, and none of them shows anywhere else. Ventilation is
still delivered and the extra load lands on the downstream coils looking like
ordinary weather. Nehasil et al. (2021) report a 90% detection rate for this
diagnostic; the reference cites Mattera et al. (2020) alongside it.

## Detection Logic

```
yTempDeltaOk  = |erv_exhaust_temp − erv_oa_entering_temp| > min_delta_for_eval
                                                    (false ⇒ host reports NO_EVAL)
denominator   = erv_exhaust_temp − erv_oa_entering_temp if yTempDeltaOk else 1 K
effectiveness = (erv_oa_leaving_temp − erv_oa_entering_temp) / denominator
shortfall     = baseline_effectiveness − effectiveness

yFault        = shortfall > effectiveness_threshold AND yTempDeltaOk AND erv_enabled,
                sustained for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![ERV-0001 block graph](diagram.svg)

`rise` is the temperature the device actually delivered, `avail` the temperature
it had to work with, and `eff` divides them. `base` carries the design
effectiveness as a constant so `shortfall` can subtract the measured value from
it and `shortHigh` can test the remainder against one positive threshold — the
AHU-0021 arrangement. The ratio needs no seasonal branch: in summer both
numerator and denominator go negative and the quotient reads as it does in
winter.

`avail` fans out into `absDelta` and `deltaOk`, which does two jobs — the
reference's `min_delta_for_eval` precondition, exposed as the boundary output
`yTempDeltaOk` because it is computable from this rule's own inputs, and the
guard on the division. While it is false, `denominator` replaces `avail` with
1 K before `eff`, so an exhaust temperature equal to the entering temperature
never reaches the division and a host in Checked execution never has a frame
refused there; above `min_delta_for_eval` the divisor passes through unchanged.
The quotient produced while it is false means nothing. Because `deltaOk` also
drives `gate`, that number can make this rule unevaluable; it cannot make it
fire.

`armed` adds the enable state, so a unit that is switched off is not accused of
recovering nothing. Both comparisons are strict — the temperature-difference
boundary is exact, the effectiveness boundary is not representable at all (see
Deviations) — and `persist` requires 30 continuous minutes, long enough to ride
out a brief frost-control excursion.

## Possible Diagnoses

1. Energy recovery wheel fouled or contaminated — dust bridging the media, the
   most common cause and the cheapest to correct ($200–$1,000 for cleaning)
2. Energy recovery wheel motor stopped — a failed drive motor or broken belt
   leaves the wheel stationary and produces the most extreme readings this rule
   sees
3. Bypass damper stuck open, routing air around the core entirely
4. Plate heat exchanger fouled — same failure, no moving parts to check
5. Run-around coil pump failure or glycol degradation, on the loop-type
   installations where the two air streams never meet

## Energy Impact

EFFICIENCY_LOSS, MEDIUM confidence, BASELINE_COMPARISON. The reference gives
10–30% of recovery energy lost and the estimator `lost_kw = (baseline_eff −
actual_eff) × airflow × cp × |exhaust − entering|`, whose first factor is the
shortfall this rule already computes; airflow and `cp` are not rule inputs, so
the conversion to kilowatts is the host's. PNNL EEM-37 (optimized heat recovery
wheel) is the related measure. A wheel at half its rated effectiveness is not
saving half as much energy — it is handing the coils half of the ventilation
load it was bought to eliminate. Both climates, and worth most where the
outdoor-to-exhaust difference is largest, which is when the rule is most
evaluable.

## Emissions Impact

Scope 1 + 2, PROXY_EMISSIONS, MEDIUM confidence; typically 400–3,000 kg CO₂e/yr
for lost recovery. The split follows the season and the plant: the unrecovered
winter load usually burns scope 1 fuel at a heating coil, the summer load draws
scope 2 electricity at a chiller, and an all-electric building puts both in
scope 2. Avoided-emissions basis: marginal operating emissions rate (MOER).

## Deviations

- **`min_delta_for_eval` is 5.0 °C, and the reference disagrees with itself
  about that number.** The chapter's tunables table gives 5 °C; the
  `erv-effectiveness` playbook gives the same gate as |OAT − RAT| > 10 °F
  (5.56 °C), a Fahrenheit rule of thumb the reference never reconciles with its
  metric restatement. This card adopts the tunables value, the library's standing
  precedent when a chapter card and its playbook disagree numerically (RTU-0002
  does the same). The cost is a narrow 5.0–5.56 °C band where this rule evaluates
  and the playbook would not; hosts preferring the playbook set `deltaOk.t =
  5.56`. The playbook's |OAT − RAT| is this rule's |exhaust − entering| — exhaust
  air entering the ERV *is* return air measured at the device.
- **The smallest `min_delta_for_eval` counts the sensors' own errors only.** The
  ±0.13 in `range_basis` adds independent errors of ±0.2 K in the three sensors
  as a root sum of squares, at the 0.75 baseline. With all three wrong in the
  worst direction it is ±0.20 at 2 K, more than the 0.15 margin, and an uneven
  temperature across the leaving duct comes on top. So go near 2 °C only with
  sensors better than ±0.2 K or with a wider margin.
- **The evaluability gate is also the divide guard, deliberately.** SCHEMA.md
  requires exposing an in-rule evaluability test as a boolean output, which is
  `yTempDeltaOk`; the same signal switches `denominator` to 1 K before the
  division, because Checked execution, the engine's host default, checks every
  active block equation and refuses a frame whose quotient is non-finite
  ([#322](https://github.com/jscott3201/open-control-library/issues/322)), and
  it drives `gate`, because the guarded quotient means nothing and can raise the
  alarm. A host that read `yTempDeltaOk` as advisory would be reading that
  number.
- **The effectiveness boundary is not representable, and the nominal case lands
  on the fault side.** With the shipped 0.75 and 0.15 as IEEE-754 doubles, no
  measured effectiveness makes the shortfall exactly equal the threshold: near
  0.6 the subtraction `0.75 − eff` is exact (Sterbenz), so equality would require
  `0.75 − 0.15` to be a double, and it is not. An effectiveness of exactly 60.0%
  computes 0.15000000000000002, one ulp above the threshold, so the strict `>`
  fires where paper arithmetic says it should not. Both sides of the machine
  crossing are pinned. Invisible in practice — sensors resolve 0.1 °C at best —
  but "exactly 15 points below baseline is safe" is wrong by one ulp, toward
  alarming.
- **`erv_enabled` is in the block graph, not only the frontmatter.** Operating
  states are normally host-side here, but the enable half is a dictionary point
  ERV-0002 already consumes and the failure mode is nightly: a disabled unit
  recovers nothing by construction, so an ungated rule alarms every unoccupied
  period on every healthy ERV. Precedent: RTU-0006 consumes `sf_status` and
  `occ_schedule`. The fans-running half stays a host precondition — the
  dictionary has no ERV fan-status point.
- **`baseline_effectiveness` ships the reference's default, which is a
  population value.** 75% is reasonable for a well-specified wheel and it is what
  the reference publishes, so it carries more authority than a placeholder — but
  it is not this unit's rating. Devices in service run 50–80%, and the
  interaction with the threshold is unforgiving at the low end: a unit rated 60%
  operating exactly at its rating alarms. Set `base.k` to the certified sensible
  effectiveness at design airflow, or to the commissioning measurement.
- **The comparison is written `baseline − measured > threshold`, not `measured <
  (baseline − threshold)`.** Algebraically identical to the reference's form;
  implemented this way so both tunables stay independent single-value parameters
  and the threshold stays positive, clear of the library's prohibition on
  negative parameters.
- **`method: statistical` describes where the baseline comes from, not what the
  graph does.** Two subtractions, a division, a comparison — nothing statistical
  happens on a tick. The classification is the reference's and it is fair: the
  baseline is a design or commissioning figure, and the detection literature
  behind the card (Nehasil et al. 2021, Mattera et al. 2020) is statistical. Same
  stance as RTU-0002.
- **Latent recovery is out of scope.** The reference specifies sensible
  effectiveness and this rule computes only that, so an enthalpy wheel whose
  desiccant coating has failed while sensible transfer is intact passes. Humidity
  points are not in the ERV dictionary; the gap is recorded, not papered over.
- **Frost protection is not excluded in-graph.** A unit in its frost sequence is
  recovering less on purpose. The 30-minute `alarm_delay` rides out short
  excursions, but a long cold snap with frost control active for hours will
  alarm, so the host gates on `erv_frost_prot`, which exists in the dictionary
  for ERV-0002. Not added as a fifth input because the reference does not list
  it for this fault.
- **Free cooling is a host gate, and only in the weather that allows it.** The unit
  recovers nothing on purpose when the building needs cooling and outdoor air is cool.
  The same gate covers a wheel that is slowed to keep the supply air from getting too warm.
  Replayed at 14 °C entering, 14 °C leaving and 23 °C exhaust air, a healthy unit alarms
  after 30 minutes. A gate on the state alone would hide a dead wheel all winter behind a
  free cooling mode that was left on. Judged at 0 °C entering air, that wheel alarms after
  30 minutes, whatever the mode says.
- **Strict `>` on both comparisons**, as CDL requires — there is no
  `GreaterEqual` in Reals. The temperature-difference boundary is exactly
  representable and pinned from both sides: 5.0 °C is not evaluable, 5.1 °C is.
- `persist.delayOnInit = true` (CDL default is `false`), the library's standing
  choice: a wheel already degraded when the controller starts waits out the full
  30 minutes rather than alarming on the first tick.
- All three of the reference's published test vectors are reproduced and their
  computed effectiveness matches its stated values to the digit — the cheapest
  available confirmation that the ratio is wired the right way up. The remaining
  scenarios in `vectors.json` are authored.

## Notes

The [erv-effectiveness](../../../playbooks/erv-effectiveness.md) playbook starts
with operating/frost state, proves any active recovery device, and compares the
two air streams before recalculating effectiveness or cleaning the core. That
order avoids condemning heat-transfer media for a stopped wheel, intentional
frost sequence, bypass condition, or airflow problem. Its resolution target is
effectiveness back within 15 percentage points of the commissioned value, the
same absolute 0.15 shortfall this rule alarms at. A device restored just inside
the alarm point has therefore met the target by exactly the margin that clears
the alarm and is worth re-measuring next season.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only).

**What the site needs.** Settle these at commissioning. They decide when this rule can
give a verdict on the unit.

- Both fans: proof that they run.
- The rated or commissioned effectiveness, for `baseline_effectiveness`.
- Frost protection: not on the unit, or a point that reports it. For one that cannot be
  read, the highest outdoor temperature at which it can act, plus the error of the entering
  air sensor, and how long it can go on after the cold. Without them the rule stays silent
  for good.
- Free cooling, and a wheel or bypass that also holds the supply air temperature: not on the
  unit, or the lowest outdoor temperature at which either can act, less the error of the
  entering air sensor, and what the unit changes over on. A limit of 10 °C on a sensor that
  reads 9.6 °C at 10 °C brings the false alarm back. Control of the supply air can act far
  below that, so its limit is the one to enter where the unit has both.
- A point that reports the mode, or the command to the wheel or the bypass damper, lets the
  rule judge that weather as well. Without the limit, and without a point, the rule is
  judged only while the entering air is warmer than the exhaust air, and only on a unit
  that changes over on the difference of dry-bulb temperatures. On one that changes over on
  enthalpy or at a fixed temperature, or where this is not known, it is never judged.
- A mode point that reports free cooling but not a wheel slowed for the supply air does
  not count for the second state. It reads inactive there, and a healthy slowed wheel
  alarms. Use the command, or treat that state as one that cannot be read.

**State.** When a gate closes, the verdict is withheld and persistence is discarded, and the
full delay runs again afterwards. That gives a wheel that starts up again 30 minutes. In the
weather that allows free cooling, a dead wheel is hidden while a free cooling mode is left on,
and always where the mode cannot be read. There, a limit entered too low hides it in the cold
as well, and an entering air sensor stuck at a mild reading hides it in any weather. Where
frost protection cannot be read, a sensor stuck at a cold reading does the same.

A wheel that is slowed in error is hidden as well, because the mode or the command says that it
is slowed on purpose: for example with a supply air sensor that reads high, or with a supply air
setpoint that is too low.

A frost control that comes on at least once in every 30 minutes hides a dead wheel for as
long as it does so, and so does a frost protection status that is stuck on. ERV-0003 reports
such a status, but only in milder weather. Show the reason with the lasting NO_EVAL, and check
the wheel by hand.

**Missing readings of the entering air.** The 15 minutes and the 3 °C are those of
AHU-0016. The entering air is also an input of this graph, so each lost reading restarts
the 30 minutes as well. Where frost protection cannot be read, on a site that loses readings
more often than the hold time, a dead wheel stays hidden in weather up to 3 °C above the
limit. Gaps of 15 minutes or more that come that often hide it in any weather.

**Verdict.** yTempDeltaOk false, or any gate unmet → NO_EVAL. Show with it which state or fact
is the reason, for example "free cooling mode not readable". An alarm while the unit still
reports free cooling points to a mode that did not end.

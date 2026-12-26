---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0031
name: Supply fan operating at excessive static pressure
equipment: ahu
status: verified
phase: 2
method: rule
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §9, AHU-0031"
  - "PNNL-25985 EEM-12/EEM-15"
  - "NIST TN 2024"
  - "PNNL-27338"
g36: null
clusters: [CLU-02]
suppresses: []
suppressed_by: []
related: [AHU-0024, AHU-0001, FPB-0002]
playbooks: [missing-reset]
operating_states: "Occupied, fan running"
preconditions: "AHU serves multiple zones; zone damper feedback available and aggregated by the host into zone_dmpr_pos_max. When zone damper data is missing or stale, the verdict is NO_EVAL, not healthy. The host also needs to know whether the setpoint is reset and, if it is, the lowest setpoint that commissioning found the zones need. While dsp_sp is no more than 2 Pa above that value, the reset has nothing left to trim and the verdict is NO_EVAL. This value is not the lower limit found in the controller: a limit left at the old fixed setpoint is diagnosis 2 and must stay visible. A setpoint that is not reset is judged at any value. If the host does not know whether there is a reset, or the value is not entered, the verdict is NO_EVAL."
points:
  - Supply_Air_Static_Pressure_Sensor
  - Supply_Air_Static_Pressure_Setpoint
  - Max_Zone_Damper_Position
  - Fan_On_Off_Status__Supply_Fan
outputs:
  - name: yFault
    description: True while duct static pressure has held above high_sp_fraction of its setpoint with every zone damper below low_demand_damper_threshold and the fan running, for at least alarm_delay
params:
  high_sp_fraction:
    default: 0.95
    unit: "1"
    description: Fraction of the DSP setpoint above which the fan counts as running at the top of its pressure band
    cxf: scaled.k
  low_demand_damper_threshold:
    default: 50.0
    unit: "%"
    description: Highest zone damper position below which no zone is asking for the pressure being delivered
    cxf: dmprLow.t
  alarm_delay:
    default: 1800.0
    unit: s
    description: Continuous fault persistence required before the alarm asserts (30 min)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: AHU fan energy
  savings_range: "No generic savings range claimed; the cited 5–30% of fan energy is a population estimate for excessive-static-pressure correction, not a prediction for this site (see runtime_estimation)"
  climate_sensitivity: neutral
  runtime_estimation: "Preferred: matched measured fan kW for a setpoint change — metered fan power before/after at comparable airflow, zone-damper demand and staging; the excess is the measured difference. No estimate from pressure alone, and no pressure-ratio cube: affinity relates power to speed along a FIXED system curve at homologous operating points (same damper positions/system resistance, flow proportional to speed, site-calibrated fan model). Lowering the setpoint changes damper positions and hence resistance, so a speed cube across that change — or across changed staging — is not valid; the optional bounded form excess_fan_kw ≈ measured_fan_kw × [1 − (needed_speed/actual_speed)³] applies only within one fixed system curve with measured speeds and metered power, never at simultaneously-fixed flow across a resistance change."
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:a74d2720ac5557d6ab1aa28d63feab2830b5b7acf803e46ac22e55a7ebcba72f"
  engine_version: "0.13.0"
  spec_id: "spec:fnv1a128:82a427383a72d89d9d7b7b9da402d493"
  mutants: { caught: 4, total: 4 }
---

## Description

The fan holds duct static pressure at the top of its band while every zone
damper sits well below fully open. Together those facts say the setpoint is
higher than the system needs: the dampers are throttling away pressure the fan
spent energy producing, and the excess leaves as noise, leakage, and heat. Trimming an excessive setpoint can reduce fan energy. The pressure and damper
readings alone do not say how much power a 20% setpoint change would save. DSP reset is absent in 74%
of buildings (PNNL 151-building study); this is the CLU-02 member that catches
the resulting operating symptom.

## Detection Logic

```
yFault = dsp > dsp_sp × high_sp_fraction
     AND zone_dmpr_pos_max < low_demand_damper_threshold
     AND sf_status
     sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0031 block graph](diagram.svg)

`scaled` turns the live setpoint into the top-of-band pressure — a ratio rather
than a fixed offset, so the test travels with a setpoint the reset is allowed
to move. `spHigh` compares the measurement against that band and `dmprLow`
against the host-aggregated damper maximum; `demand` requires both, which is the
whole diagnostic content of the rule. Note what the pair excludes: high pressure
with an open damper is a system doing its job. It does not exclude a reset that
rests at its lowest setpoint with every damper low, because the pressure is compared
with the setpoint of the moment. The preconditions leave that state out. `gated`
adds the fan-running condition, since `dsp`
and `dsp_sp` mean nothing with the fan off and a stale reading would otherwise
alarm overnight. `persist` requires 30 minutes of continuous violation, riding
out morning start-up and the settling period after a setpoint change;
`delayOnInit = true` requires the full delay for a condition already true at initialization.

## Possible Diagnoses

1. DSP setpoint configured too high — a design-static value entered once and
   never revisited
2. Trim-and-respond active but not aggressive enough (trim magnitude too small,
   trim interval too long, or a minimum setpoint floor set at the old fixed
   value)
3. DSP reset responding to one rogue zone — a single box with a stuck damper or
   a failed flow sensor requests pressure continuously and holds the whole
   system up
4. Zone damper feedback not wired back to the AHU controller, so the reset has
   nothing to respond to and parks at maximum

## Energy Impact
EXCESS_CONSUMPTION, MEDIUM confidence, PROXY_ESTIMATION (EEM-12). This rule
reads duct static pressure and damper commands; it measures no fan speed
and no power. Preferred estimate for reducing an excessive setpoint is
matched measured fan kW — metered power before/after at comparable airflow,
damper demand and staging. Cubing a pressure ratio is dimensionally the
wrong law (affinity relates power to speed), and cubing speeds across the
setpoint change itself is also invalid: the change moves zone dampers,
hence system resistance, away from the fixed system curve (homologous
operating points, flow proportional to speed, site-calibrated fan model)
where the affinity cube holds. Within one unchanged system curve, with
measured speeds at that curve's operating points and metered power,
`measured_fan_kw × [1 − (needed_speed/actual_speed)³]` bounds the excess;
otherwise meter. The reference's 5–30% of fan energy is a population
estimate for this correction class, not a site prediction. Climate-neutral.

## Emissions Impact
Scope 2, PROXY_EMISSIONS, MEDIUM confidence; no annual figure is claimed.
Excess fan energy is purchased electricity: convert only the matched
measured kWh difference for the setpoint change (metered fan power
before/after at comparable airflow/damper demand/staging) at the marginal
operating emissions rate (MOER) for the occupied hours. A speed-cube
illustration along an unchanged system curve at homologous points is a
separate fan-model exercise, not an estimate across the setpoint change,
and converts to no emissions figure here.

## Deviations

- **Energy/emissions classification (catalog correction, GitHub #165).** The previous `(needed_dsp/actual_dsp)³` pressure-ratio cube is replaced: affinity relates power to speed, not pressure (was PROXY/HIGH with an annual kg range); classified PROXY_ESTIMATION/PROXY_EMISSIONS/MEDIUM. For a setpoint change the estimate is matched measured fan kW only; a speed cube survives solely as a separate illustration along an unchanged system curve at homologous operating points under a site-calibrated fan model, never as an estimate across the change (which moves dampers/resistance and possibly staging).

- The reference's `dsp >= dsp_sp × high_sp_fraction` becomes a strict `>`:
  CDL has no `Reals.GreaterEqual`, the exact-equality case has measure zero on
  a measured pressure signal, and the strict form errs toward silence.
- The reference takes `max()` over a per-zone damper array; library v1 avoids
  array boundary points, so the host aggregates and feeds the scalar
  `zone_dmpr_pos_max`, flagged `derived` in the point dictionary.
- The fan-running condition is in the block graph rather than the
  preconditions: the library gates operating state host-side, but the reference
  states `sf_status = ON` as part of its detection logic and `sf_status` is a
  canonical point, so it is wired as a boundary input (as in AHU-0018). The
  multi-zone and damper-data preconditions stay in frontmatter.
- The gate on the lowest commissioned setpoint is a library addition
  ([#365](https://github.com/jscott3201/open-control-library/issues/365)). The
  reference has none, and a reset that rests there with every damper below 50%
  alarms after 30 minutes although it has done its work. The 2 Pa cover the rounding
  error of a setpoint kept to 0.01 in. w.g., which is at most half a step or 1.25 Pa,
  but not a whole step (2.5 Pa). They stay well below one trim step (12 Pa in Guideline
  36).
- `high_sp_fraction` is dimensionless (0–1), consistent with the reference's
  0.95; `low_demand_damper_threshold` stays in percent because
  `zone_dmpr_pos_max` is a percent point.
- `persist.delayOnInit = true` (Modelica/CDL default is `false`), the library's
  standing choice: a violation already present at load waits out the full
  30 minutes instead of alarming on the first tick after a controller restart.

## Notes

This rule and AHU-0024 are the DSP half of CLU-02 from opposite sides. AHU-0024 checks the completed day's setpoint range;
the graph of this rule does not ask whether a reset exists, only whether the fan is
pushing pressure nobody is asking for. The host does ask, because it leaves out a
reset that rests at its lowest setpoint. A misconfigured but active reset can leave
AHU-0024 quiet while this rule alarms — diagnosis 2. Both share the `missing-reset`
playbook and the same $0 fix per G36 §5.16.1.

Before touching the setpoint, check for a rogue zone (playbook step 1.2).
Healthy operation puts most zone dampers in the 50–75% band; all near 0% with
pressure at maximum is this rule's signature, and all near 100% is the opposite
fault (AHU-0001, insufficient static pressure).

### Host requirements

Bind measured `dsp`, its active `dsp_sp`, independent supply-fan run proof
(`sf_status`) and the full served-zone list for this multi-zone AHU.
`zone_dmpr_pos_max` requires fresh damper position feedback from every zone
on that list. If even one position is missing or stale under the commissioned
freshness limit, report NO_EVAL and restart persistence on complete data.
Do not use the maximum of the remaining boxes. Removing a served zone is an
explicit rebinding and starts a new instance.

Record whether `dsp_sp` is reset and, if it is, the lowest setpoint that
commissioning found the zones need. Do not copy the lower limit from the
controller without checking it at the zones: that would hide a limit set too high. Enter
it in the resolution of the point that reports the setpoint.

This gate hides a fan that does not follow its setpoint. With the drive in hand at 400
Pa the dampers close, a reset lowers the setpoint to its lowest value, here 125 Pa, and
from then on the rule is NO_EVAL although the pressure is three times too high. No other
air handler rule names the fan: AHU-0024 can alarm at the end of a day on which the
setpoint did not move, but it points to the reset. Compare `dsp` with `dsp_sp` by hand
when the setpoint stays at its lowest value.

Publish `yFault` only while occupied, with the fan proven running and valid
pressure and damper inputs, and, where the setpoint is reset, while it is more than
2 Pa above that lowest value. Otherwise report NO_EVAL. A known fan stop clears
the graph timer; loss of eligibility or invalid data breaks continuity.
Successive complete scans keep the timer while the graph conjunction holds,
even when a different zone supplies the maximum.

Planned host cases ([#169](https://github.com/jscott3201/open-control-library/issues/169)):
change of most-open zone versus stale feedback from that zone, recovery
versus rebinding, and fan proof versus command echo. The stamp covers graph
replay only.

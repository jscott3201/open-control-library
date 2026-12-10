---
schema: cxf-library/fault-card/v1
kind: fault
derived_from: null
id: AHU-0024
name: Duct static pressure reset not functioning
equipment: ahu
status: verified
phase: 2
method: statistical
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §9, AHU-0024"
  - "PNNL RetuningOpps A01"
  - "PNNL-25985 EEM-12"
g36: null
clusters: [CLU-02]
suppresses: []
suppressed_by: []
related: [AHU-0001, AHU-0023, AHU-0031, FPB-0002]
playbooks: [missing-reset]
operating_states: "Occupied, fan running"
preconditions: "AHU serves multiple zones; zone damper feedback available and aggregated by the host into zone_dmpr_pos_max. When zone damper data is missing or stale, the verdict is NO_EVAL, not healthy."
points:
  - dsp_sp
  - zone_dmpr_pos_max
outputs:
  - name: yFault
    description: True while the DSP setpoint has stayed flat over the evaluation window despite all zone dampers staying well below fully open, for at least alarm_delay
params:
  evaluation_window:
    default: 259200.0
    unit: s
    description: Window over which setpoint flatness and low damper demand are assessed (3 days)
    cxf: [spRef.samplePeriod, spFlatHeld.delayTime, dmprLowHeld.delayTime]
  sp_flat_tolerance:
    default: 25.0
    unit: Pa
    description: Max deviation of DSP_SP from its sampled baseline to count as flat (half the reference's 50 Pa min expected range)
    cxf: spFlat.t
  high_damper_threshold:
    default: 70.0
    unit: "%"
    description: Max zone damper position below which the setpoint could safely drop
    cxf: dmprLow.t
  alarm_delay:
    default: 86400.0
    unit: s
    description: Fault persistence before alarm (24 h)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: AHU fan energy (cubic fan-speed estimate)
  savings_range: "1–3% of site energy is PNNL-25985 EEM-12’s population estimate for correcting missing DSP reset in AHUs; it is not a prediction for this site"
  climate_sensitivity: neutral
  runtime_estimation: "Preferred: matched measured fan kW for a commissioned reset — metered fan power before/after at comparable airflow, zone-damper demand and operating conditions; the saving is the measured difference. A speed-cube form, saved_kw ≈ baseline_fan_kw × [1 − (new_speed/baseline_speed)³], is an affinity illustration only along a FIXED system curve at homologous operating points (same damper positions/system resistance and staging, flow proportional to speed, with a site-calibrated fan model); a reset changes damper positions and hence system resistance, so cubing across the reset — or across changed staging — is not valid, and no estimate follows from speeds at simultaneously-fixed flow conditions that the reset itself changes. This rule reads no speed or power."
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:8c85bc6140c92f9362233a93fccc6d325940823198cabbc16d5afc423fa82337"
  engine_version: "0.8.0"
  spec_id: "spec:fnv1a128:a64f33d4826e367db7d8f77778f67e6e"
  mutants: { caught: 7, total: 7 }
---

## Description

The duct static pressure setpoint remains fixed despite varying zone demand. A
functioning DSP reset (G36 §5.16.1 trim-and-respond) lowers the setpoint when zone
dampers are not widely open; lower pressure demand can reduce fan speed and power.
This rule is a member of CLU-02. The missing-reset playbook cites 74% prevalence for
the combined SAT/DSP reset problem in the PNNL 151-building study, and describes
the remote sequence fix.

## Detection Logic

```
baseline(dsp_sp) = dsp_sp sampled and held every evaluation_window (3 days)
sp_flat          = |dsp_sp − baseline(dsp_sp)| < sp_flat_tolerance,
                   continuously for evaluation_window
low_demand       = zone_dmpr_pos_max < high_damper_threshold,
                   continuously for evaluation_window

yFault = sp_flat AND low_demand, sustained for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0024 block graph](diagram.svg)

The setpoint chain mirrors AHU-0023's sampled-baseline flatness detector. The demand
condition needs no baseline at all: the reference's `max(zone_dmpr_pos_all) < 70%`
over the window is *exactly* equivalent to "the highest zone damper stays below 70%
continuously," which is one `LessThreshold` plus a dwell `TrueDelay` on the
host-aggregated maximum. Earliest alarm from cold start under continuous flatness
and low demand: `evaluation_window + alarm_delay` (4 days).

## Possible Diagnoses

1. DSP reset never programmed in the BAS
2. DSP reset disabled by an operator
3. Trim-and-respond parameters misconfigured
4. Zone damper feedback not connected to the AHU controller

## Energy Impact
EXCESS_CONSUMPTION, MEDIUM confidence, PROXY_ESTIMATION (EEM-12). This rule
reads a duct-static-pressure setpoint and the maximum zone damper command;
it measures no fan speed and no power. Preferred estimate for a commissioned
reset is matched measured fan kW — metered power before/after at comparable
airflow, damper demand and operating conditions. The affinity cube
(`baseline_fan_kw × [1 − (new_speed/baseline_speed)³]`, e.g. a 20% *speed*
reduction giving ~49% less power, 0.8³ = 0.512) describes operation along a
fixed system curve at homologous points with a site-calibrated fan model;
it does not survive the reset itself, which changes damper positions and
system resistance (and possibly staging). No cube is applied across changed
resistance/damper/staging, and a pressure-setpoint change alone yields no
estimate. PNNL-25985 EEM-12's 1–3% of site energy is a population estimate
for DSP-reset correction in AHUs, retained here only with that scope.
Climate-neutral.

## Emissions Impact
Scope 2, PROXY_EMISSIONS, MEDIUM confidence; no annual figure is claimed.
Excess fan energy is purchased electricity: convert only the matched
measured kWh difference for the reset (metered fan power before/after at
comparable airflow/damper demand) at the marginal operating emissions rate
(MOER). A speed-cube illustration along an unchanged system curve at
homologous points is a separate fan-model exercise, not an estimate across
the reset, and converts to no emissions figure here.

## Deviations

- **Energy/emissions classification (catalog correction, GitHub #165).** For a reset, the estimate is matched measured fan kW before/after at comparable conditions only; a speed cube is retained solely as a separate illustration along an unchanged system curve at homologous operating points under a site-calibrated fan model, never as an estimate across the reset (which changes dampers/resistance and possibly staging). Formerly stated without those inputs at HIGH confidence with an annual kg range; classified PROXY_ESTIMATION/PROXY_EMISSIONS/MEDIUM. A pressure setpoint change alone yields no energy estimate.

- **`zone_dmpr_pos_all` (array) → host-derived `zone_dmpr_pos_max` (scalar).** The
  reference consumes every zone damper position; library v1 avoids array boundary
  points, so the host aggregates the maximum across the zones served and feeds one
  scalar (flagged `derived` in the point dictionary). The VAV dictionary defines
  `zone_dmpr_pos`; the AHU dictionary marks its host-computed maximum as derived and
  provisional.
- **Windowed range → sampled-baseline flatness** on the setpoint chain, as AHU-0023
  (`sp_flat_tolerance = min_expected_sp_range/2`; compares against a held sample
  rather than a moving mean). The damper condition is an exact transformation, not
  an approximation: `max over window < t` ⇔ `continuously below t`.
- `delayOnInit = true` on all `TrueDelay`s (startup conservatism per
  AHU-0016).

## Notes

Evaluate together with AHU-0023: both fire → CLU-02 confirmed, one trim-and-respond
programming visit fixes both. The reference's PNNL-27338 AIRCx corollary — DSP > 0.2
in. w.g. during unoccupied hours — is a separate diagnostic. AHU-0018 checks fan
status, schedule and override; it does not measure duct pressure.

### Host requirements

Bind the active `dsp_sp` and record every zone this AHU serves.
`zone_dmpr_pos_max` is the maximum of fresh VAV `zone_dmpr_pos` feedback from
that entire multi-zone population. One missing or stale position makes the
maximum unknown: report NO_EVAL and discard the window. Never omit that zone;
removing a zone requires an explicit rebinding and a new history.

Commission the fan-proof source, its freshness limit and the minimum fraction
of the full `evaluation_window` that must be occupied with the fan proven on.
Publish FAULT/OK from `yFault` only when occupied, proven on now and a full
window meets the recorded criterion; otherwise report NO_EVAL, including if
the criterion was never set. During a brief known fan stop, continue the
sampled reference and dwell timers on their original clock with the valid
setpoint and complete damper maximum. The stop earns no run credit; it does
not itself reset the timers. If coverage is lost, occupancy or proof is
unknown, an input is invalid or the binding changes, report NO_EVAL and
re-prime a full window from valid data. Do not carry forward an old maximum
or setpoint to bridge a gap.

Planned host cases ([#169](https://github.com/jscott3201/open-control-library/issues/169)):
occupied run coverage, a brief stop across a reference tick versus loss of
coverage, and a stale most-open damper followed by complete feedback. The
stamp covers the sampled-reference graph only. The [#168 replacement](https://github.com/jscott3201/open-control-library/issues/168)
keeps a continuous clock but admits only eligible setpoint samples to the
completed local day's range; it has no damper gate or additional alarm delay.

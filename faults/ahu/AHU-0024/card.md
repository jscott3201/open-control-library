---
schema: ocl/card/v1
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
  - "PNNL-27338 (Katipamula et al., 2018), §2.1 Fig. 2.2 and §§2.8.1–2.8.2 (daily duct static pressure setpoint range)"
g36: null
clusters: [CLU-02]
suppresses: []
suppressed_by: []
related: [AHU-0001, AHU-0023, AHU-0031, FPB-0002]
playbooks: [missing-reset]
operating_states: "Only fan-proven samples enter the range; the fan need not be running when yesterday's verdict is published."
preconditions: "Drive every 300 s slot, including masked slots. Supply the local civil-day ordinal in the site's time zone. Fail closed on an invalid clock, out-of-order dates or rollback. Start at a known local midnight or mask the first partial day's result after an unreplayed restart."
points:
  - Supply_Air_Static_Pressure_Setpoint
  - SoftwareSignal__sample_ok
  - SoftwareSignal__local_day
outputs:
  - name: yDayOk
    description: True for the close tick of a sufficiently sampled previous day; otherwise there is no daily verdict.
  - name: yFault
    description: True on an evaluable close when the previous day's accepted duct pressure setpoints spanned less than 62.2722275 Pa.
params:
  sp_range_flat_threshold:
    default: 62.2722275
    unit: Pa
    description: Exclusive upper bound on a flat pressure range (0.25 in. w.g. using 249.08891 Pa per inch)
    cxf: rangeThreshold.t
  sufficient_sample_count:
    default: 9
    unit: "1"
    description: Exclusive lower bound on accepted samples (ten qualify)
    cxf: sufficient.t
energy_impact:
  affected_subsystem: AHU fan energy (cubic fan-speed estimate)
  savings_range: "1–3% of site energy is PNNL-25985 EEM-12’s population estimate for correcting missing DSP reset in AHUs; it is not a prediction for this site"
  climate_sensitivity: neutral
  runtime_estimation: "Preferred: matched measured fan kW for a commissioned reset — metered fan power before/after at comparable airflow, zone-damper demand and operating conditions; the saving is the measured difference. A speed-cube form, saved_kw ≈ baseline_fan_kw × [1 − (new_speed/baseline_speed)³], is an affinity illustration only along a FIXED system curve at homologous operating points (same damper positions/system resistance and staging, flow proportional to speed, with a site-calibrated fan model); a reset changes damper positions and hence system resistance, so cubing across the reset — or across changed staging — is not valid, and no estimate follows from speeds at simultaneously-fixed flow conditions that the reset itself changes. This rule reads no speed or power."
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:6d3f756d17d226e2d69a9d36a0204070a9368e2c0d2ded088ad264340e86265f"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:668994351a5c0396ea6681bf62211763"
  mutants: { caught: 9, total: 9 }
---

## Description

This rule flags a completed local day when the duct static pressure setpoint
varied by less than 0.25 in. w.g. while the fan was running. Check zone demand
before concluding the controller should have reset it. A functioning DSP
reset (G36 §5.16.1 trim-and-respond) lowers the setpoint when zone
dampers are not widely open; lower pressure demand can reduce fan speed and power.
This rule is a member of CLU-02. The missing-reset playbook cites 74% prevalence for
the combined SAT/DSP reset problem in the PNNL 151-building study, and describes
the remote sequence fix.

## Detection Logic

```
on each 300 s tick, before admitting today's sample:
  yDayOk = local_day − prior_day == 1 AND prior_count > sufficient.t
  yFault = yDayOk AND (prior_max − prior_min < rangeThreshold.t)
  on any date change: discard the accumulated samples
  if sample_ok: add this tick's dsp_sp to the current day's samples
```

![AHU-0024 block graph](diagram.svg)

Four `UnitDelay` blocks hold the previous date, count and signed extrema. The
first accepted setpoint seeds both extrema. A jump of more than one day or a
rollback discards the prior day without evaluating it.

## Host requirements

Bind `dsp_sp` to the active duct static pressure setpoint, including reset.
Drive every 300 s slot on the site's local-date clock. Set `sample_ok` only
for one fresh, valid observation with the supply fan proven on. Use measured
speed **>20%** only if no proof is configured; a failed or stale configured
proof does not permit that fallback. Reject duplicate observations. A finite
placeholder with `sample_ok` false does not enter the day's range.

At a +1 date change, capture `yDayOk` and `yFault` for the date just closed,
even if the fan is off. Fewer than ten accepted samples gives NO_EVAL.
On other ticks, retain the last dated result; a false graph output is not
a new healthy verdict. After an unreplayed mid-day restart, mask the partial
day's close. The [planned host tests in #169](https://github.com/jscott3201/open-control-library/issues/169#issuecomment-7570131835)
cover sample qualification, restart and publication. The receipt verifies the graph.

## Possible Diagnoses

1. DSP reset disabled, overridden or never programmed.
2. Trim-and-respond parameters misconfigured. One case is a lower limit left at the old
   fixed setpoint. AHU-0031 relies on this rule for it where it takes the lowest setpoint
   from the controller.
3. Zone damper feedback or requests not reaching the AHU controller.

## Energy Impact
EXCESS_CONSUMPTION, PROXY_ESTIMATION (EEM-12). This rule reads accepted
duct-static-pressure setpoints; it measures neither zone damper demand nor fan speed
or power. Preferred estimate for a commissioned reset is matched measured fan kW —
metered power before/after at comparable airflow, damper demand and operating
conditions. The affinity cube (`baseline_fan_kw × [1 −
(new_speed/baseline_speed)³]`, e.g. a 20% *speed* reduction giving ~49% less power,
0.8³ = 0.512) describes operation along a fixed system curve at homologous points
with a site-calibrated fan model; it does not survive the reset itself, which
changes damper positions and system resistance (and possibly staging). No cube is
applied across changed resistance/damper/staging, and a pressure-setpoint change
alone yields no estimate. PNNL-25985 EEM-12's 1–3% of site energy is a population
estimate for DSP-reset correction in AHUs, retained here only with that scope.
Climate-neutral.

## Emissions Impact
Scope 2, PROXY_EMISSIONS; no annual figure is claimed. Excess fan energy is
purchased electricity: convert only the matched measured kWh difference for the
reset (metered fan power before/after at comparable airflow/damper demand) at the
marginal operating emissions rate (MOER). A speed-cube illustration along an
unchanged system curve at homologous points is a separate fan-model exercise, not an
estimate across the reset, and converts to no emissions figure here.

## Deviations

- **Energy/emissions classification (catalog correction, GitHub #165).** For a reset, the estimate is matched measured fan kW before/after at comparable conditions only; a speed cube is retained solely as a separate illustration along an unchanged system curve at homologous operating points under a site-calibrated fan model, never as an estimate across the reset (which changes dampers/resistance and possibly staging). Formerly stated without those inputs and with an annual kg range; classified PROXY_ESTIMATION/PROXY_EMISSIONS. A pressure setpoint change alone yields no energy estimate. The confidence, HIGH before, is MEDIUM because a working reset can give a flat day (below).

- Use Fig. 2.2's main-process minimum of ten accepted samples; §2.8.2 permits
  five. There is no additional coverage fraction.
- **The 0.25 in. w.g. range and the ten samples are PNNL-27338's, not Guideline
  36's.** The guideline describes the reset (36-2021 §5.16.1.2, as in addendum s) and
  numbers no fault condition for a missing one. The 300 s slots and the conversion to
  pascals are the library's.
- **A working reset can give a flat day.** The setpoint of that reset rests at its
  minimum while few zones ask for pressure and at its maximum while many do. A day
  spent at one end is reported although nothing is wrong, and so is every day where
  the two ends are less than 0.25 in. w.g. apart. Check the requests and both ends
  before changing the sequence.
- **A setpoint that is stuck can give a day that is not flat.** One accepted sample at
  another value is enough, for example a start value of 120 Pa in the slot after the fan
  starts, before the lower limit of 400 Pa applies. Leaving out the first 15 minutes after
  a start would find that limit, but it would also report a healthy quiet day that starts
  at 120 Pa and rests at 40 Pa
  ([#446](https://github.com/jscott3201/open-control-library/issues/446)).
- Use §2.8.2's strict daily limit, stored as 0.25 × 249.08891 = 62.2722275 Pa.
  Equality is not flat. The three-day reference, low-damper-demand gate and
  additional 24-hour alarm delay are removed; damper trends remain useful
  when diagnosing the result.

## Notes

Review the completed-day result alongside AHU-0023 using the
[missing-reset playbook](../../../playbooks/missing-reset.md). The PNNL-27338
AIRCx check for duct static pressure above 0.2 in. w.g. during unoccupied
hours is a separate diagnostic. AHU-0018 checks fan status, schedule and
override; it does not measure duct pressure.

---
schema: ocl/card/v1
kind: fault
derived_from: null
id: AHU-0023
name: Supply air temperature reset not functioning
equipment: ahu
status: verified
phase: 2
method: statistical
severity: 3
category: EXCESS_CONSUMPTION
confidence: MEDIUM
estimation_method: PROXY_ESTIMATION
source:
  - "HVAC FDD Reference v1.0 §9, AHU-0023"
  - "PNNL RetuningOpps A03"
  - "PNNL-25985 EEM-05"
  - "PNNL-27338 (Katipamula et al., 2018), §2.1 Fig. 2.2 and §§2.4.1–2.4.2 (daily SAT setpoint range)"
g36: null
clusters: [CLU-02]
suppresses: []
suppressed_by: []
related: [AHU-0019, AHU-0024]
playbooks: [missing-reset]
operating_states: "Only fan-proven samples enter the range; the fan need not be running when yesterday's verdict is published."
preconditions: "Drive every 300 s slot, including masked slots. Supply the local civil-day ordinal in the site's time zone. Fail closed on an invalid clock, out-of-order dates or rollback. Start at a known local midnight or mask the first partial day's result after an unreplayed restart."
points:
  - Supply_Air_Temperature_Setpoint
  - SoftwareSignal__sample_ok
  - SoftwareSignal__local_day
outputs:
  - name: yDayOk
    description: True for the close tick of a sufficiently sampled previous day; otherwise there is no daily verdict.
  - name: yFault
    description: True on an evaluable close when the previous day's accepted SAT setpoints spanned at most 10/9 K.
params:
  sp_range_flat_threshold:
    default: 1.1111111111111112
    unit: K
    description: Maximum SAT setpoint range counted as flat (2 °F difference, equality included)
    cxf: rangeThreshold.t
  sufficient_sample_count:
    default: 9
    unit: "1"
    description: Exclusive lower bound on accepted samples (ten qualify)
    cxf: sufficient.t
energy_impact:
  affected_subsystem: AHU cooling + downstream VAV reheat
  savings_range: "1–4.4% of site energy (2.5% national weighted median) is PNNL-25985 EEM-05’s population estimate for enabling SAT reset in AHUs; retained only with that scope, not a site prediction"
  climate_sensitivity: heating-dominant
  runtime_estimation: "No annual estimate is claimed from the setpoint trend alone. The former savings_fraction = 0.025 × climate_htg_factor form is removed: the factor was invented and no runtime inputs (fan/coil/reheat energy, loads) are read by this rule. A host estimate needs metered cooling/reheat energy before/after enabling reset at comparable load/weather; EEM-05’s 2.5% is a population median (see savings_range), not a site coefficient."
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
verified:
  content_id: "oce:canon1:7816d742c335fb8817fa1644e906e086d8994fa331bcdac2e437289b0dad6f70"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:8347000551553b816604c3fa9164dea5"
  mutants: { caught: 9, total: 9 }
---

## Description

This rule flags a completed local day when the supply air temperature setpoint
stayed within a 2 °F band while the fan was running. A flat day is a reason
to check whether loads called for a reset; the detector does not measure demand.
A functioning SAT reset (G36 §5.16.2 trim-and-respond) raises the setpoint as loads decrease, cutting
mechanical cooling and downstream VAV reheat. The missing-reset playbook reports
**74%** for the combined SAT/DSP reset problem in that study (PNNL 151-building
study, as cited in the playbook). This rule triggers CLU-02; its DSP counterpart
AHU-0024 is a member. The [playbook](../../../playbooks/missing-reset.md)
describes the typical $0 remote sequence change and when a controller upgrade is needed. EEM-05’s
~2.5% of site energy is its population median for SAT-reset correction, not a
prediction for one site (see Energy Impact).

## Detection Logic

```
on each 300 s tick, before admitting today's sample:
  yDayOk = local_day − prior_day == 1 AND prior_count > sufficient.t
  yFault = yDayOk AND (prior_max − prior_min ≤ rangeThreshold.t)
  on any date change: discard the accumulated samples
  if sample_ok: add this tick's sat_sp to the current day's samples
```

![AHU-0023 block graph](diagram.svg)

Four `UnitDelay` blocks hold the previous date, count and signed extrema. The
first accepted setpoint seeds both extrema. A jump of more than one day or a
rollback discards the prior day without evaluating it.

## Host requirements

Bind `sat_sp` to the active supply-air temperature setpoint, including reset.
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

1. SAT reset disabled, overridden or never programmed.
2. Trim-and-respond parameters misconfigured.
3. Zone requests not reaching the AHU controller.

## Energy Impact
EXCESS_CONSUMPTION, PROXY_ESTIMATION (EEM-05). A fixed-low SAT over-cools the air
stream and drives downstream VAV reheat. PNNL-25985 EEM-05’s 1–4.4% of site energy
(2.5% national weighted median) is a population estimate for enabling SAT reset in
AHUs, retained only with that scope; no site savings figure follows from the
accepted SAT setpoints. The rule reads neither outdoor-air temperature nor energy.
The former runtime form applying the 2.5% median through an invented climate factor
to annual energy is removed. The 74% prevalence applies to the combined SAT/DSP
missing-reset problem in the PNNL 151-building study as cited in the missing-reset
playbook, not to this rule alone. Heating-dominant by climate.

## Emissions Impact
Scope 2, PROXY_EMISSIONS; no annual figure is claimed (the former typical range is
removed). Excess cooling/reheat electricity converts only from a host-metered kWh
change (before/after enabling reset at comparable load/weather) at the marginal
operating emissions rate (MOER); the rule itself reads no energy.

## Deviations

- **Energy/emissions classification (catalog correction, GitHub #165).** Energy/prevalence only (behavior unchanged): the former runtime formula applied EEM-05’s 2.5% population median through an invented climate factor to annual energy, with an annual kg range. Removed; classified PROXY_ESTIMATION/PROXY_EMISSIONS, with EEM-05 and the 74% combined-problem figures retained only scoped to their study populations and no annual estimate claimed from the setpoint trend. The confidence, HIGH before, is MEDIUM because a working reset can give a flat day in hot and in cold weather (below).

- Use Fig. 2.2's main-process minimum of ten accepted samples; §2.4.2 says
  *more than* ten. There is no additional coverage fraction.
- **The 2 °F range and the ten samples are PNNL-27338's, not Guideline 36's.** The
  guideline describes the reset (36-2021 §5.16.2.2, as in addenda s and z) and numbers
  no fault condition for a missing one. The 300 s slots and the conversion of 2 °F to
  10/9 K are the library's.
- **A working reset can give a flat day, in hot and in cold weather.** While outdoor
  air is at or above the site's upper outdoor limit, that reset holds the setpoint at
  its lowest value. While it is at or below the lower outdoor limit, only cooling
  requests move the setpoint, and without them it stays at its highest value. A day
  spent wholly in either state is reported although nothing is wrong. Compare the
  day's outdoor temperatures with both limits, and on a cold day check for cooling
  requests, before changing the sequence.
- Use the completed day's full 2 °F range from §2.4.2. The weekly reference,
  outdoor-temperature variation gate and additional 24-hour alarm delay are
  removed. The [playbook's](../../../playbooks/missing-reset.md) seven-day
  plot is for operator review.

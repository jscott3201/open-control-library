---
schema: cxf-library/fault-card/v1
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
g36: null
clusters: [CLU-02]
suppresses: []
suppressed_by: []
related: [AHU-0019, AHU-0024]
playbooks: [missing-reset]
operating_states: "Occupied cooling modes (OS 2, 3, 4)"
preconditions: "AHU running for the bulk of the evaluation window. Sufficient outdoor-air variation is signaled in-rule via the yOatVaried output: when it is false, the host must report NO_EVAL, not healthy."
points:
  - sat_sp
  - oat
outputs:
  - name: yFault
    description: True while the SAT setpoint has stayed flat over the evaluation window despite sufficient OAT variation, for at least alarm_delay
  - name: yOatVaried
    description: Evaluability signal — true until a full continuous window of flat OAT completes, including during startup; false means NO_EVAL
params:
  evaluation_window:
    default: 604800.0
    unit: s
    description: Window over which setpoint flatness and OAT variation are assessed (7 days); drives both baseline sample periods and both dwell timers
    cxf: [spRef.samplePeriod, oatRef.samplePeriod, spFlatHeld.delayTime, oatFlatHeld.delayTime]
  sp_flat_tolerance:
    default: 1.0
    unit: "°C"
    description: Max deviation of SAT_SP from its sampled baseline to count as flat (half the reference's 2 °C min expected range)
    cxf: spFlat.t
  oat_variation_tolerance:
    default: 4.0
    unit: "°C"
    description: Max deviation of OAT from its sampled baseline to still count as flat (half the reference's 8 °C min OAT range)
    cxf: oatFlat.t
  alarm_delay:
    default: 86400.0
    unit: s
    description: Fault persistence before alarm (24 h)
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: AHU cooling + downstream VAV reheat
  savings_range: "1–4.4% of site energy (2.5% national weighted median) is PNNL-25985 EEM-05’s population estimate for enabling SAT reset in AHUs; retained only with that scope, not a site prediction"
  climate_sensitivity: heating-dominant
  runtime_estimation: "No annual estimate is claimed from the setpoint trend alone. The former savings_fraction = 0.025 × climate_htg_factor form is removed: the factor was invented and no runtime inputs (fan/coil/reheat energy, loads) are read by this rule. A host estimate needs metered cooling/reheat energy before/after enabling reset at comparable load/weather; EEM-05’s 2.5% is a population median (see savings_range), not a site coefficient."
emissions:
  scope: "2"
  method: PROXY_EMISSIONS
validation:
  - kind: simulation_fpr
    harness: simharness/v1
    date: 2026-08-18
    fleet: "B2B OfficeMedium x8 ASHRAE climate zones (1-8), one July + one January week, 3 VAV loops each, host-gated (fan + OS)"
    scenarios: 48
    failures: 0
verified:
  content_id: "oce:canon1:27b8ebf318d87b8ca8994d472e0c487688b61191380d62d9df38b0954ef723ac"
  engine_version: "0.8.0"
  spec_id: "spec:fnv1a128:caaf90cf6b5fabde61a1aa82b25abf24"
  mutants: { caught: 9, total: 9 }
---

## Description

The supply air temperature setpoint remains fixed over an extended evaluation window
despite varying outdoor-air and load conditions. A functioning SAT reset (G36
§5.16.2 trim-and-respond) modulates the setpoint warmer as loads decrease, cutting
mechanical cooling and downstream VAV reheat. The missing-reset playbook reports
**74%** for the combined SAT/DSP reset problem in that study (PNNL 151-building
study, as cited in the playbook). This rule triggers CLU-02; its DSP counterpart
AHU-0024 is a member, and the fix is a $0 desk-only sequence change. EEM-05’s
~2.5% of site energy is its population median for SAT-reset correction, not a
prediction for one site (see Energy Impact).

## Detection Logic

```
baseline(x)  = x sampled and held every evaluation_window (7 days)
sp_flat      = |sat_sp − baseline(sat_sp)| < sp_flat_tolerance,
               continuously for evaluation_window
oat_flat     = |oat − baseline(oat)| < oat_variation_tolerance,
               continuously for evaluation_window

yOatVaried   = NOT oat_flat        (false ⇒ host reports NO_EVAL)
yFault       = sp_flat AND yOatVaried, sustained for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![AHU-0023 block graph](diagram.svg)

Two symmetric chains compare each signal against a weekly sample-and-hold baseline
(`Discrete.Sampler`, which emits the live input on its first tick — no startup
artifact). `spFlatHeld` asserts only after the setpoint has stayed within tolerance
of its baseline continuously for a full window; a deviation of at least 1 °C from
the currently held baseline resets it. `oatFlatHeld` does the same for OAT, and its
negation is `yOatVaried`: "not varied" is defined as a full window of continuous
flatness. In the synchronous dataflow both dwell timers fire on the same tick in the
all-flat case, so the fault conjunction is false by construction. With continuously
flat setpoint and qualifying weather, the earliest alarm from cold start is
`evaluation_window + alarm_delay` (8 days).

## Possible Diagnoses

1. SAT reset sequence never programmed in the BAS
2. SAT reset sequence disabled by an operator
3. SAT setpoint overridden to a fixed value
4. Trim-and-respond parameters misconfigured
5. Zone request signals not reaching the AHU controller

## Energy Impact
EXCESS_CONSUMPTION, MEDIUM confidence, PROXY_ESTIMATION (EEM-05). A fixed-low
SAT over-cools the air stream and drives downstream VAV reheat. PNNL-25985
EEM-05’s 1–4.4% of site energy (2.5% national weighted median) is a population
estimate for enabling SAT reset in AHUs, retained only with that scope; no
site savings figure follows from this rule, which reads setpoints and
temperatures, not energy. The former runtime form applying the 2.5% median
through an invented climate factor to annual energy is removed. The 74%
prevalence applies to the combined SAT/DSP missing-reset problem in the PNNL
151-building study as cited in the missing-reset playbook, not to this rule
alone. Heating-dominant by climate.

## Emissions Impact
Scope 2, PROXY_EMISSIONS, MEDIUM confidence; no annual figure is claimed (the
former typical range is removed). Excess cooling/reheat electricity converts
only from a host-metered kWh change (before/after enabling reset at
comparable load/weather) at the marginal operating emissions rate (MOER);
the rule itself reads no energy.

## Deviations

- **Energy/emissions classification (catalog correction, GitHub #165).** Energy/prevalence only (behavior unchanged): the former runtime formula applied EEM-05’s 2.5% population median through an invented climate factor to annual energy, at HIGH confidence with an annual kg range. Removed; classified PROXY_ESTIMATION/PROXY_EMISSIONS at MEDIUM confidence, with EEM-05 and the 74% combined-problem figures retained only scoped to their study populations and no annual estimate claimed from the setpoint trend.

- Windowed range → deviation from a weekly sampled baseline. The reference computes
  `max − min` over the window and CDL has no windowed min/max, so each signal is
  compared against a `Discrete.Sampler` hold refreshed once per window, with
  tolerances at half the reference ranges. The baseline test is not a rolling range:
  a change coincident with a sample becomes the new reference, and a one-sided
  deviation can reach half the range without traversing the full range. A moving
  average measures a mean instead of distance from a held reference.
- NO_EVAL is surfaced as the second output `yOatVaried`, since boolean block
  logic cannot express a tri-state; false means NO_EVAL, never healthy. Its
  inverted-flat semantics make it optimistically true during the first window
  after startup, when `yFault` cannot fire anyway because `spFlatHeld` needs
  the same full window.
- `AlarmDelay` = 24 h is a `TrueDelay` on the fault conjunction; the evaluation
  window itself is enforced by the flatness dwell timers.
- `delayOnInit = true` on all `TrueDelay`s (startup conservatism per
  AHU-0016).

## Notes

Fastest payback in the catalog together with AHU-0024: remote fix ~90%,
$0, programmed per G36 §5.16.2 (start 18 °C; trim +0.2 °F when satisfied;
respond −0.5 °F per cooling request; range 13–18 °C). See the
[missing-reset](../../../playbooks/missing-reset.md) playbook.

### Host requirements

Bind `sat_sp` to the active SAT setpoint including reset, and `oat` to the
commissioned outdoor sensor. Record the fan-proof source, its freshness limit
and the minimum fraction of the full `evaluation_window` for which the fan
must be proven on to count as running for the bulk of that window. Without
that criterion, report NO_EVAL.

Report `yFault` as FAULT/OK only when occupied in cooling OS 2, 3 or 4, the
fan is proven on now, a full window meets the run-time criterion, and
`yOatVaried` is true. Otherwise report NO_EVAL, including during priming when
`yOatVaried` can already be true. During a brief known fan stop, keep feeding
valid SAT setpoint and OAT on the original clock: the samplers, dwell and alarm
delay follow those inputs, but off time earns no fan-on credit. Resume from
that state if the window still qualifies. If run coverage is lost, proof is
unknown, inputs are stale or missing, or a binding changes, discard the old
history and prime a new full window from valid observations. Never fill a gap.

Planned host cases ([#169](https://github.com/jscott3201/open-control-library/issues/169)):
occupied OS and weather gates, off/on across a sampling tick with retained
history, and insufficient run coverage or stale OAT requiring re-priming.
The stamp covers the sampled-reference graph only. The [#168 replacement](https://github.com/jscott3201/open-control-library/issues/168)
keeps a continuous clock but admits only eligible setpoint samples to the
completed local day's range; it has no OAT gate or additional alarm delay.

---
schema: ocl/card/v1
kind: fault
derived_from: null
id: ERV-0002
name: Frost protection not engaging
equipment: erv
status: verified
phase: 2
method: rule
severity: 2
category: PROTECTIVE
confidence: MEDIUM
estimation_method: QUALITATIVE_ONLY
source:
  - "HVAC FDD Reference v1.0 §15, ERV-0002"
  - "Engineering best practice"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [ERV-0001]
playbooks: [erv-effectiveness]
operating_states: "ERV enabled, heating season — the rule cannot fire above frost_threshold"
preconditions: "oat must be a live, sane outdoor-air reading. This rule trusts it completely, so it cannot see that this sensor reads warmer than the air, which is diagnosis 2 where the frost sequence shares it: a sun-struck or failed-high sensor produces silence, not an alarm. erv_frost_prot must be bound to the frost sequence's *active* state — the preheat stage, wheel speed reduction, or bypass modulation the unit actually uses — and not to an enable or permissive flag, which reads true all winter and silences the rule permanently. Both supply and exhaust fans must be running: the enable half of the operating state is in the graph as erv_enabled, the fan half is not, and a unit enabled with stopped fans is not moving the air that would frost the core. The rule fits a frost control that turns on at an outdoor temperature and stays on for as long as it is colder, such as preheat, a slower wheel or a modulated bypass. Commissioning records the kind of control and that temperature; until both are known the verdict is NO_EVAL. Enter the temperature, less the error of the sensor, as frost_threshold: the default -10 °C alarms after 5 minutes on a healthy unit whose control turns on at -20 °C, and misses a dead one that should turn on at -5 °C while it is warmer than -10 °C. Do not bind the rule to a control that reads the exhaust air leaving the core or the pressure drop across it, because it is rightly off in cold, dry weather. A timed defrost, which runs for a few minutes in each cycle, does not fit the default alarm_delay either: with 5 minutes in every 30, a healthy unit alarms after 10 minutes. It fits only with an alarm_delay longer than the longest pause between two defrosts; if that pause is not known, do not bind the rule. Units with no frost-protection sequence at all must be excluded host-side — they hold this fault true for the entire heating season, which is a design finding rather than an operating one."
points:
  - Outside_Air_Temperature_Sensor
  - Frost_Protection_Status
  - Enable_Status
outputs:
  - name: yFault
    description: True while the ERV is enabled and outdoor air is below frost_threshold with the frost sequence reporting inactive, continuously for at least alarm_delay
params:
  frost_threshold:
    default: -10.0
    unit: "°C"
    description: "Outdoor-air temperature below which the frost-protection sequence is expected to be engaged. PER-UNIT VALUE: enter the temperature at which this unit's own control turns on, less the error of the sensor. Signed by construction — this is a point on the Celsius scale, not a magnitude"
    cxf: coldOat.t
  alarm_delay:
    default: 300.0
    unit: s
    description: "Continuous unprotected operation required before the alarm asserts (5 min). For a timed defrost, enter more than the longest pause between two defrosts"
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: ERV equipment protection
  savings_range: Avoided equipment damage (frozen coils, cracked plates)
  climate_sensitivity: heating-dominant
  runtime_estimation: "Qualitative — the reference gives no per-fault model and points to Energy Impact Reference §4.4. The loss is avoided damage, not metered energy"
emissions:
  scope: "2"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:3b02a1a44be71dddd563a9ddae9451002162d9bc813ee8c40056dafa68f2b695"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:498b752d4064fe99061ad29760e0b75e"
  mutants: { caught: 3, total: 3 }
---

## Description

Below roughly -10 °C the moisture in the exhaust airstream starts freezing onto
the recovery core as it gives up its heat, so every ERV that runs in a cold
climate carries a frost-protection sequence — preheat the incoming air, slow the
wheel, or bypass part of the outdoor air around the core. This rule watches for
that sequence failing to appear when the weather calls for it. It is a watchdog
on a control sequence, not on a physical measurement: nothing here observes ice,
only that the conditions for ice are present and the thing meant to prevent it
reports itself inactive. The failure is silent — frost accumulates over hours
and the first symptom is usually a collapsed plate core or a seized wheel found
in spring — which is what severity 2 and PROTECTIVE reflect: the cost is a core.

## Detection Logic

```
cold    = oat < frost_threshold                (-10.0 °C)
noFrost = NOT erv_frost_prot

yFault  = (cold AND noFrost AND erv_enabled) sustained continuously for alarm_delay
```

Block graph (`graph.cxf.jsonld`):

![ERV-0002 block graph](diagram.svg)

`coldOat` carries a negative parameter, which the library normally avoids — see
Deviations for why a sub-zero temperature threshold is the exception. `noFrost`
inverts the frost status so the conjunction reads as a single sentence: cold
outside, protection off, unit running. `unprotected` combines the first two and
`armed` adds the enable, which is the reference's third conjunct rather than a
host-side gate — so with the ERV disabled `yFault` reads false, and that false
means *not applicable*, not *protected*.

The comparison is strict and so is the reference's, so nothing is lost at the
boundary: outdoor air at precisely -10.0 °C is not a fault and -10.1 °C is.
`persist` requires 5 continuous minutes, and the delay does real work despite
the short window — frost sequences stage in and out around their own setpoint,
and an outdoor reading crossing -10 °C on a windy afternoon can toggle the cold
term several times before the sequence latches. Any engagement of the sequence,
however brief, drops the timer and discards the accumulated time.

## Possible Diagnoses

1. Frost protection control sequence disabled — switched off during
   troubleshooting, or never enabled at commissioning
2. The outdoor sensor of the frost sequence reads warmer than the air. This gives
   the alarm only where the sequence has a sensor of its own. Where it shares the
   rule's sensor, the rule stays silent as well
3. Frost protection damper or valve actuator failure — the sequence commands,
   nothing moves, and the status point may or may not admit it
4. Preheat coil not functioning: no hot water, a closed isolation valve, or a
   failed electric element behind a status point that still reports "on"

## Energy Impact

PROTECTIVE, QUALITATIVE_ONLY. There is no energy model here and the reference does
not attempt one — it points to the Energy Impact Reference §4.4 and stops. The value
is avoided equipment damage: frozen plate cores crack, iced wheels stall their drive
motors, and both end in replacement rather than repair (the `erv-effectiveness`
playbook prices a core at $2,000-$5,000). Heating-dominant by construction — the
rule is unreachable above -10 °C. The second-order energy cost is unmodelled but
ordered: a partially iced core is a degraded core, so a unit that runs unprotected
through a cold snap shows up in ERV-0001's effectiveness test afterwards, as a
consequence rather than a coincidence. Confidence is MEDIUM because the rule cannot
check the `frost_threshold` that the site enters: where it lies above the
temperature at which the frost control turns on, a healthy unit alarms
(preconditions).

## Emissions Impact

Scope 2, QUALITATIVE_EMISSIONS. The reference's typical range is "protective; pump
energy minor; equipment damage primary" with no avoided-emissions basis — the
consequence is the embodied carbon of a replacement core plus the conditioning
energy spent while the recovery device is out of service, neither of which this rule
can meter.

## Deviations

- **The emissions are qualitative
  ([#515](https://github.com/jscott3201/open-control-library/issues/515)).** The
  card said DIRECT_EMISSIONS before. This rule can meter neither part of the
  consequence, so there is no figure to convert. The reference rates the confidence
  of the emissions above that of the energy; `confidence` rates the finding, so this
  card does not carry that.
- **The threshold parameter is negative, deliberately.** The library normally
  expresses negatives as a `Sources.Constant` plus a `Subtract` so every literal
  reads as a magnitude, but a sub-zero temperature threshold is the documented
  exception: -10 °C is a point on a scale with a fixed zero, not a negated quantity,
  and `0 − 10` would invent arithmetic the physics does not have. `coldOat.t =
  -10.0` is what an operator types into the BAS, and a host retuning for a milder
  climate sets -7.0, not 7.0.
- **`erv_enabled` is a conjunct in the graph, not a host-side operating-state
  gate.** The library keeps operating-state gating in frontmatter, but the
  reference writes the enable into the equation itself, so the graph implements
  what the reference states. ERV-0001 makes the same choice with the same
  point, so the pair behaves consistently on a unit that is off.
- **No evaluability output.** SCHEMA.md asks for one when the reference's
  semantics include an in-rule evaluability condition; the only gating term here
  is `erv_enabled`, which the host binds as a boundary input and can read
  directly. Contrast ERV-0001's `yTempDeltaOk`, which is computed from three
  temperatures and cannot be seen from outside the rule.
- **The frost test reads `oat`, the site sensor, not `erv_oa_entering_temp`,**
  following the reference's required-points list and the point dictionary, whose
  `oat` entry names this frost test as a consumer. On most units the two are the
  same sensor; where they are not, a well-sited inlet sensor is arguably the
  better measure of what the core sees, but a rooftop `oat` in direct sun reads
  warm, which silences the rule (diagnosis 2 where the frost sequence shares it).
- **Fan status stays a host precondition.** The reference's ERV operating state
  is "ERV enabled, both supply and exhaust fans running". The enable is in the
  graph because the equation names it; fan status is not in this rule's required
  point list and is not invented here.
- **The rule expects a control that stays on in the cold.** Replayed at -15 °C, a timed
  defrost of 5 minutes in every 30 alarms after 10 minutes on a healthy unit, and a control
  that reads the leaving exhaust air alarms after 5 minutes while it is rightly off. With an
  `alarm_delay` of 1800 s, longer than the 25-minute pause, the timed unit is silent, and one
  whose defrost never runs alarms after 30 minutes. A defrost that comes too seldom shows
  only once a pause is longer than that delay. The other control has no such value.
- **A unit with no frost sequence looks identical to a broken one.** The rule
  reads a status point and cannot ask whether the sequence exists, so deploying
  it on a unit that never had frost protection produces a season-long standing
  alarm. That is a real finding, but it belongs in a design review, so the
  exclusion is host-side.
- `AlarmDelay = 5 min` becomes `persist.delayTime = 300 s` with
  `delayOnInit = true` (CDL default is `false`), the library's standing choice: a
  unit already running unprotected at controller start waits out the full five
  minutes rather than alarming on the first tick.
- Frontmatter `clusters` is empty: the reference defines no cluster containing an
  ERV rule, and this card does not edit the cluster set. The relationship to
  ERV-0001 is carried by `related` and the shared playbook.
- Frontmatter `g36` is null. This is a research-backed 050-range rule sourced to
  engineering best practice; G36 has no ERV frost sequence to cite.
- The reference publishes no test vectors for this card; every scenario in
  `vectors.json` is library-authored.

## Notes

The [erv-effectiveness](../../../playbooks/erv-effectiveness.md) playbook now
starts with a dedicated mode/frost-state check: verify the OAT against a second
local sensor, confirm the point means active protection rather than a permissive,
and exercise one safe transition through the installed sequence. Continue by
checking the damper, valve, wheel, or preheat source that implements protection.
A unit that ran unprotected through a cold snap should have its core inspected
for damage before it is trusted again.

### Host requirements

Host obligations, not graph-verified behaviour (the stamp covers graph replay
only).

**What the site needs.** Settle these at commissioning. They decide whether this rule
can give a verdict on the unit at all.

- The kind of frost control, and the outdoor temperature at which it turns on. Only a
  control by outdoor temperature fits, or a timed one with a longer `alarm_delay`.
- For a timed one, the longest pause between two defrosts, in the mildest weather in which
  they are due.
- A point that reports the frost sequence as active, not as allowed.
- Both fans: proof that they run.

**State.** A `frost_threshold` entered too low hides a dead control in all weather above it, so
take the value from the unit and enter it again when the control is changed.

**Verdict.** Any gate unmet → NO_EVAL. Show with it which fact is the reason, for example
"kind of frost control not entered". No other rule in this library checks that the frost
control turns on, so a unit that stays without a verdict needs it checked by hand before
winter.

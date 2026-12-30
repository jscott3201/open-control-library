---
schema: ocl/card/v1
kind: fault
derived_from: null
id: VAV-0008
name: Zone temperature CUSUM
equipment: vav
status: verified
phase: 3
method: statistical
severity: 3
category: COMFORT_ENERGY
confidence: MEDIUM
estimation_method: QUALITATIVE_ONLY
source:
  - "Bushby, Castro, Schein, House (2001), NIST/CEC PIER Project 2.3, §5.1.1 — the normalized statistic (eq. 1) and the two-sided CUSUM recursion (eqs. 2-3); Figure 9's k = 0.5 / h = 5 pair, stated there as a synthetic illustration"
  - "Bushby, Castro, Schein, House (2001), NIST/CEC PIER Project 2.3, §5.1.3 — the three generic VPACC error signals, the Temperror piecewise, the faults the temperature chart is claimed to detect, and the occupied-only / first-hour-excluded computation rule"
  - "Bushby, Castro, Schein, House (2001), NIST/CEC PIER Project 2.3, §5.1.4 — VPACC's point requirements: room temperature, both setpoints and occupancy status are already in the local VAV controller"
  - "Bushby, Castro, Schein, House (2001), NIST/CEC PIER Project 2.3, §5.1.5 — slack parameters come from normal-operation data and alarm limits from fault-injection data, collected per VAV box type; no portable values are published"
  - "Bushby, Castro, Schein, House (2001), NIST/CEC PIER Project 2.3, §5.2 — Iowa Energy Center fault-injection validation, 8:00-17:00 occupied schedule, data collected at 1-minute intervals"
  - "Harness calibration (committed method): tools/simharness/harness.py `vavcal` mode and tools/simharness/README.md — healthy occupied Temperror measured across 15 zones of B2B OfficeMedium-4004 for a July and a January week"
  - "Library-authored: the HVAC FDD Reference v1.0 publishes no CUSUM card, so name, severity, category and every parameter default are argued on this card"
  - "Sibling precedent: SYS-0010 (the library's only prior Discrete.UnitDelay), SYS-0006 (statistical card with sub-condition direction flags), HP-0001 and VAV-0001 (commissioning parameters shipped as documented placeholders)"
  - "Engine pin e2ff2f8: crates/oce-blocks/src/discrete.rs (UnitDelay sample grid, loop-cut contract, y_start seeding), crates/oce-graph/src/topo.rs (the emit-before sort that admits this feedback path)"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [VAV-0003, VAV-0007, VAV-0009]
playbooks: [vav-min-flow-reheat]
operating_states: "occupied, gated in-graph rather than host-side. While occ_scheduled is false — and for exclusion_time after it goes true — both accumulators are forced to zero, which is what CUSUM semantics require and what the source specifies. yArmedOk publishes that state."
preconditions: "Four host obligations, then the commissioning one. (1) Bind the ACTIVE occupied-mode setpoints the zone loop is tracking, not schedule defaults, and guarantee zone_temp_sp_htg <= zone_temp_sp_clg — crossed setpoints turn the piecewise into nonsense rather than into a wider band (see Deviations). (2) The AHU serving this box must be delivering air at its setpoint; a failed air handler puts every zone on the trunk out of band at once and this rule will blame each box in turn. Suppress while the AHU is down or off schedule. (3) The zone temperature sensor must be trustworthy. A working loop holds the reading in the band and hides a drift from this rule, but where the box cannot hold it, an offset raises this alarm with the box in good order. VAV-0010 (neighbor-comparison drift) can point at the sensor but does not gate this rule: the host keeps evaluating it and shows both findings side by side. (4) The host must make one frame on every whole multiple of 300 s of the time that the frames carry (the sample instants), with the last reading of every input at or before that instant, and none in between. A new reading in between would take the place of the last one in the sum for that moment, so the alarm could come or go between two sample instants. The first frame comes when every input of this rule has a reading made since the rule was started. Until then the verdict is NO_EVAL. A common zero of time is needed only for hosts that are compared with each other or with a replay, and zeros that are a whole number of sample periods apart, for every rule compared, are enough. The sample period is the parameter sample_period, 300 s as shipped. Where the site sets another value, the sample instants are the whole multiples of that value. Finally, slack_k, alarm_limit_h and error_sigma are commissioning values, not portable constants — §5.1.5 says so in as many words, and until a site has set them from its own data the verdict means only what the shipped illustrative pair means. yArmedOk is the in-rule evaluability output: false means NO_EVAL, not healthy."
points:
  - Zone_Air_Temperature_Sensor
  - Heating_Zone_Air_Temperature_Setpoint
  - Cooling_Zone_Air_Temperature_Setpoint
  - Occupied_Mode_Status
outputs:
  - name: yFault
    description: True while either cumulative sum is strictly above alarm_limit_h — the zone has been outside its occupied deadband, in one direction, for long enough that the accumulated normalized error passed the limit
  - name: yHigh
    description: "Sub-condition flag, undelayed — the S (upper) chart is above the limit: the zone has been riding above its cooling setpoint. Not an evaluability output; a false yHigh never means NO_EVAL"
  - name: yLow
    description: "Sub-condition flag, undelayed — the T (lower) chart is above the limit: the zone has been riding below its heating setpoint. Not an evaluability output"
  - name: yArmedOk
    description: "Evaluability flag — true only while the schedule is occupied AND exclusion_time has elapsed since it went occupied. FALSE MEANS NO_EVAL: the accumulators are held at zero and yFault is silent by construction, not by evidence"
params:
  slack_k:
    default: 0.5
    unit: "1 (standard deviations per sample)"
    description: "Slack. The normalized error must exceed k before it accumulates at all, which is what filters normal-operation variation out of the sums. COMMISSIONING PARAMETER: §5.1.5 says slack parameters come from normal-operation data collected across VAV box types and publishes none, so 0.5 is Figure 9's synthetic illustration and nothing stronger. One constant feeds both charts."
    cxf: slackK.k
  alarm_limit_h:
    default: 5.0
    unit: "1 (accumulated standard deviations)"
    description: "Alarm limit. Either sum strictly above it means out of control. COMMISSIONING PARAMETER on the same terms as slack_k — §5.1.5 derives alarm limits from fault-injection data; 5 is Figure 9's pair-mate to k = 0.5. One card parameter binds both charts; a site wanting the source's per-chart limits sets sAlarm.t and tAlarm.t individually and records the split."
    cxf: [sAlarm.t, tAlarm.t]
  error_sigma:
    default: 0.5
    unit: "°C"
    min: 0.05
    range_basis: "A tenth of the default, just under the 0.1 °F (0.056 K) that the NIST/CEC report measured for this error (5.2.2, Table 4), so that a site can set the report's own figure."
    description: "Normalization denominator, eq. 1's sigma-hat. The shipped value is NOT a measured healthy standard deviation: in the library's simulated zones the healthy Temperror is identically zero (see Deviations), and division by zero is undefined. It is a FLOOR: the smallest sustained deviation the site is willing to treat as noise, in degrees. With slack_k it sets the detection floor, since nothing below slack_k × error_sigma (0.25 °C at the defaults) ever accumulates. Lower it only to the scatter measured on this box without a fault, never just to make the rule more sensitive."
    cxf: sigmaK.k
  error_mean:
    default: 0.0
    unit: "°C"
    description: "Expected Temperror under normal operation, eq. 1's x-bar. 0.0 is measured rather than assumed: the piecewise is zero everywhere inside the deadband, and a healthy occupied zone stays there (harness vavcal, 15 zones × 2 seasons). A site whose zones habitually ride a setpoint edge can raise it, accepting that the charts then measure departure from that habit."
    cxf: meanK.k
  sample_period:
    default: 300.0
    unit: s
    description: "The CUSUM clock. Both unit delays advance on this grid and each accumulator gains one increment per period, so time-to-alarm is roughly alarm_limit_h / (z − slack_k) periods. SET IT TO THE HOST'S TICK INTERVAL and set both paths together. The source's own Iowa Energy Center data was 1-minute (§5.2); a site trending at 60 s and leaving the limit alone alarms five times sooner than this card's worked numbers."
    cxf: [sPrev.samplePeriod, tPrev.samplePeriod]
  exclusion_time:
    default: 3600.0
    unit: s
    description: "How long after each occupied-period start the accumulators stay held at zero, so steady-state conditions can develop — the source's first hour (§5.1.3), taken literally. Also covers a controller restart, since the delay is armed from init."
    cxf: occArmed.delayTime
energy_impact:
  affected_subsystem: VAV zone temperature control — sustained deviation outside the occupied deadband
  savings_range: "not separable at this rule; the waste belongs to whatever is failing (a starved damper's unmet load, a leaking or driven-open reheat coil, an AHU delivering the wrong air) and is counted by the component rule the direction points at"
  climate_sensitivity: neutral
  runtime_estimation: "none in-rule — QUALITATIVE_ONLY. This card supplies out-of-band hours and a direction; the kilowatts belong to VAV-0003 (reheat while satisfied), VAV-0004 (airflow tracking) or the AHU family, per Energy Impact Reference §4.4"
emissions:
  scope: "1|2"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:04ce9859ca7a23b800e1cfcb699c8e1c74b5cf8162426130160dafb6871d6340"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:2e78d4080fc838b487c8eaa27cdc15f0"
  mutants: { caught: 4, total: 4 }
---

## Description

A zone that misses its setpoints by a little, all day, is invisible to a
threshold. Half a degree past the cooling setpoint is not worth an alarm on any
one reading, and no fixed band will catch it without also catching every
transient. A cumulative sum chart catches it by accumulating: the deviation is
normalized, a slack term is subtracted so ordinary variation nets out, and what
survives is added to a running total that only moves in one direction until the
zone comes back inside its band. Small and persistent beats large and brief,
which is the opposite of what every other VAV card in this library does.

Two totals run, one per direction, so the finding names which way the zone is
failing — a zone stuck above its cooling setpoint and a zone stuck below its
heating setpoint have almost no repairs in common. The accumulators are held at
zero outside the occupied schedule and for the first hour inside it: an
unoccupied zone is supposed to drift, and a zone still recovering from setback
has not yet failed at anything.

## Detection Logic

```
Temperror = max(0, zone_temp − zone_temp_sp_clg)     above the cooling setpoint
          + min(0, zone_temp − zone_temp_sp_htg)     below the heating setpoint
                                                     both zero inside the deadband

z_i       = (Temperror_i − error_mean) / error_sigma

armed_i   = occ_scheduled held continuously true for exclusion_time

S_i       = armed_i ? max(0,  z_i − slack_k + S_{i−1}) : 0
T_i       = armed_i ? max(0, −z_i − slack_k + T_{i−1}) : 0

yHigh     = S_i > alarm_limit_h        yLow = T_i > alarm_limit_h
yFault    = yHigh OR yLow
```

Block graph (`graph.cxf.jsonld`):

![VAV-0008 block graph](diagram.svg)

The two accumulators are the library's first feedback loops. Each closes
through a `Discrete.UnitDelay`, whose output at tick *i* is its input at tick
*i−1* by construction — that is what makes the cycle legal rather than an
algebraic loop, and the engine's block-level sort admits it because a
loop-breaker's input is read only by the deferred state update. Both delays run
on `sample_period`, which must be the host's tick interval: between sample
instants a delay holds its last value, so the accumulator recomputes from the
same history instead of advancing, and the published sum is a preview.

There is no persistence timer, because the accumulation is the persistence — a
quiet in-band sample at the default mean subtracts `slack_k` from each
sum, down to zero. The alarm clears as soon as both sums are at or below
`alarm_limit_h`. The number of quiet samples depends on the accumulated
excess, not on a fixed ten-sample delay. Both comparisons are
strict, so a sum landing exactly on the limit reads healthy.

The occupancy reset is applied to the published sum and to the delay input
together, so an unoccupied tick emits a true zero rather than a one-tick
recomputation from zero — CUSUM needs the state cleared, not the output muted.

## Possible Diagnoses

The source attributes this channel to damper faults, valve faults and
temperature sensor faults (§5.1.3); the direction flags split them.

1. **Damper fault** — `yHigh` with a stuck or hunting damper that will not open
   past minimum starves the zone of cooling; `yLow` with a damper stuck open
   overcools it on primary air. Check position feedback against command before
   anything else.
2. **Reheat valve fault** — `yLow` where the valve cannot open (failed
   actuator, no hot water, air-bound coil) and the zone never reaches its
   heating setpoint; `yHigh` where it leaks or is driven open. VAV-0003 reads the
   valve command, so it can see only the second, and only up to 0.5 °C above the
   cooling setpoint; VAV-0009 looks for the leak.
3. **Zone temperature sensor drift or bad placement** — the sensor is wrong and
   the box is fine. A sensor in a supply-air stream, above a copier, or on a
   sunlit wall produces a permanent one-sided error that no repair to the box
   will clear. VAV-0010 tests for this divergence against the sibling-zone median.
4. **Primary air wrong or absent** — supply air temperature off its setpoint,
   duct static starved, fan down. Every box on the trunk trips in the same
   direction within a few samples of each other, which is the tell.
5. **Load beyond the box's capacity** — a re-purposed or over-occupied zone
   whose terminal was sized for something else. A commissioning finding, not a
   fault, and the only one on this list that a work order cannot close.

## Energy Impact

COMFORT_ENERGY, QUALITATIVE_ONLY. The rule reports that a
zone spent hours outside its band and in which direction; it cannot say what
that cost, because the cost depends entirely on which of the five diagnoses is
true. A starved zone wastes almost nothing directly and delivers the discomfort
the whole system exists to prevent; a zone held above its cooling setpoint by a
leaking reheat coil is burning heat and then paying to remove it, which is
VAV-0009's finding. Confidence is MEDIUM because, where a box cannot
hold the reading in its band, a zone sensor that has drifted or sits in a poor
place raises the alarm with the box in good order (diagnosis 3). Climate-neutral: a zone out of band is out of band in every climate.

## Emissions Impact

Scope 1 or 2 depending on which side trips and what serves the box,
QUALITATIVE_EMISSIONS, avoided-emissions basis N/A. A `yLow`
finding on a hydronic box points at heating energy, Scope 1 where the boiler
burns gas; a `yHigh` finding points at cooling and fan energy, Scope 2. The
split is real and this card does not collapse it, because the direction flag
that decides it is one of the two things the rule actually knows.

## Deviations

- **Temperror is signed here; the source's third branch is not.** §5.1.3 writes
  `Temperror = HSP − Temproom` below the heating setpoint, a positive magnitude,
  so its Temperror is non-negative in both directions. Taken literally that
  makes eq. 3's T chart dead on this channel — with a non-negative error and the
  measured x-bar of zero, `−z − k` is never positive and `yLow` could never
  assert. This card negates that branch (`zone_temp − zone_temp_sp_htg`), which
  leaves the magnitude identical to the source's and puts the source's own
  two-sided recursion back to work. The cost is that a zone alternating between
  hot and cold excursions accumulates in neither chart as fast as a magnitude
  signal would; VAV-0005 tests for damper oscillation separately and requires position evidence.
- **The piecewise is built as `max(0, e_clg) + min(0, e_htg)`** rather than as a
  three-way selection. For `zone_temp_sp_htg <= zone_temp_sp_clg` the two terms
  are never both non-zero and the sum reproduces all three branches exactly, in
  five blocks with no boolean routing. It relies on that ordering: crossed
  setpoints make both terms live and the sum meaningless, which is why the
  frontmatter demands the ordering rather than clamping it in-graph.
- **`error_sigma` is a floor, not a statistic.** The committed harness method
  (`vavcal`) computes exactly this piecewise over occupied ticks and reports the
  cross-zone median mean and standard deviation; on B2B OfficeMedium-4004, 15
  zones, one July and one January week, healthy Temperror came back identically
  zero in both seasons. That is a fact about a well-controlled simulated
  thermostat as much as about the piecewise, and simulation noise (order 0.01-
  0.03 °C) is cleaner than any real sensor — but it does establish that a
  simulation gives no healthy standard deviation to divide by. The report's four
  real boxes gave 0.1 °F (0.056 K; §5.2.2, Table 4), which is what the smallest
  `error_sigma` leaves room for. So sigma ships as a documented
  floor in degrees, and the consequence is stated plainly: any sustained
  deviation above `slack_k × error_sigma` accumulates without limit.
- **`slack_k = 0.5` and `alarm_limit_h = 5` are Figure 9's illustrative pair.**
  §5.1.5 declines to publish production values and describes a per-box-type
  calibration campaign instead; Figure 9's numbers annotate a synthetic
  normal-distribution example, not a VAV box. They ship because a card needs
  defaults, and the parameter descriptions say exactly what they are. Contrast
  the APAR half of the same report, which commits a full threshold table.
- **The occupancy reset is in the graph, against the library's usual stance.**
  Operating-state gating is normally host-side, but suppressing the output is
  not the same as resetting the state: a frozen non-zero accumulator would carry
  yesterday afternoon's excursion across the night and alarm on the first armed
  tick. The source is explicit that the CUSUMs reset to zero (§5.1.3), so the
  reset must be where the state is. Binding `occ_scheduled` as an ordinary point
  follows AHU-0026 and SYS-0008.
- **The reset drives the published sum, not only the feedback path.** Switching
  only the delay's input would leave the current tick free to publish
  `max(0, z − k)` while unoccupied, so a single large unoccupied excursion could
  assert `yFault` at `alarm_limit_h` below 1. The Switch sits between the clamp
  and both consumers instead.
- **The first hour is a `Logical.TrueDelay` on `occ_scheduled`,** not a
  host-side convention: `armed` goes true only after the schedule has been true
  continuously for `exclusion_time`, and falls immediately when it drops.
  `delayOnInit = true` (CDL default `false`) is the library's standing choice
  and does real work here — a controller restarting mid-afternoon serves a fresh
  exclusion hour rather than arming empty accumulators into a running zone. The occupancy
  vectors assert `yArmedOk` on the 3600 s expiry tick.
- **`sample_period` binds two CXF paths and couples the rule to the host's
  tick.** `Discrete.UnitDelay` advances on the whole multiples of the period;
  between instants it holds, so a host ticking faster than the period sees
  the accumulator recompute from an un-advanced history rather than climb. A
  tick that skips an instant loses the increment of that sample. Set both paths
  together, and set them to the tick.
- **`UnitDelay` seeds from `y_start` for up to two sample periods when the run
  starts off-grid** (engine-verified: the block samples on `when sampleTrigger`
  with no `initial()` clause, so a mid-interval start stages nothing until the
  next true instant). At `y_start = 0` — the default, left unset — that is
  indistinguishable from the reset state, so the quirk costs nothing here; it
  would matter to any future card seeding a delay non-zero.
- **No alarm delay on `yFault`.** As on the other two VPACC channels, the
  accumulation already is the persistence test and stacking a timer on top would
  make the effective detection time two unrelated parameters deep. The source
  alarms when the sum exceeds the limit, full stop.
- **Slack, limit, mean and sigma are `Reals.Sources.Constant` values, not
  `AddParameter`/`MultiplyByParameter` gains.** The memo's sketch used
  `AddParameter(p = −k)`, which would make the shipped tunable a negative number
  the retuner has to remember to negate. Constants keep every published
  parameter positive and in its natural unit, the same reason SYS-0006 squares
  its noise threshold in-graph rather than publishing the square.
- **One `alarm_limit_h` binds both charts.** §5.1.5 speaks of alarm limits for
  the S and T sums separately, so an asymmetric site is within the source's
  intent; the card exposes one parameter because symmetric is the sane default,
  and both CXF paths are listed so a host can split them deliberately.
- **Both comparisons are strict (`>`),** matching "exceeds" in §5.1.1. The edge
  is pinned exactly rather than by bracketing, because at the shipped defaults a
  0.5 °C excursion produces an increment of exactly 0.5 and the sum lands on
  5.0 and then 5.5 on consecutive samples with no floating-point slack.
- **Three extra boundary outputs, and they are not the same kind.** `yHigh` and
  `yLow` are sub-condition flags in SYS-0006's sense — diagnostic detail, read
  *with* `yFault`, and a false one never means NO_EVAL. `yArmedOk` is an
  evaluability flag in AHU-0006's sense: the occupancy gate lives inside this
  graph, so without it a host cannot tell a silent healthy zone from a zone
  nobody was watching.
- **Severity 3, `category: COMFORT_ENERGY`, `confidence: MEDIUM` and the name
  are library-authored.** The HVAC FDD Reference has no CUSUM card to transcribe
  and the source assigns no severity to anything. Severity 3 matches VAV-0003,
  the neighbouring zone-comfort card; the category follows the fault's character
  (a zone out of band costs comfort first and energy second).
- **`g36: null` and no G36 clause in `source`.** G36 sequences terminal units,
  but this detector implements a 2001 statistical-process-control method,
  not a Guideline 36 fault condition.

## Notes

The engine accepted the feedback loop without complaint on the first load, which
is worth recording because it was the open question for the whole family:
`Discrete.UnitDelay` declares no feedthrough from `u` to `y`, so the connector
DAG never sees a cycle and the block-level emit-before sort skips the cut input
entirely. Nothing about the loop needed working around.

`VAV-0010` compares the zone with its neighbours and can point at the
`zone_temp` sensor this rule reads (diagnosis 3). It does not gate this rule.
When both alarm, the host shows both findings side by side, and a reference
reading at the thermostat settles whether the sensor or the box is at fault.

The family splits by error signal, not by fault: VAV-0007 accumulates airflow
error, this card zone temperature error, VAV-0009 the reheat-coil temperature
rise. A box in real trouble usually trips more than one, and which ones it trips
is most of the diagnosis.

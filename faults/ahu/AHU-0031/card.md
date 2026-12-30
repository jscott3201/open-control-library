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
preconditions: "AHU serves multiple zones; zone damper feedback available and aggregated by the host into zone_dmpr_pos_max. When zone damper data is missing or stale, the verdict is NO_EVAL, not healthy. dsp must be the pressure that the fan loop controls. The host also needs to know whether the setpoint is reset and, if it is, the lowest setpoint: the one that commissioning found the zones need or, without that, the lower limit in the controller. A setpoint that is not reset is always judged. One that is reset is not judged in two states. The first is a reset that is still lowering it: over the last 10 minutes dsp_sp fell by at least half of what the design trim gives, and by no less than 2 Pa. For that the site enters the trim step and the trim interval that the design intends, never those read from the controller. With a design interval of more than 15 minutes, the host looks back one interval instead of 10 minutes, and without a reading that old the verdict is NO_EVAL. Only readings of dsp_sp since the latest of these three count: the last start of the fan, the last fresh start of the host, and the end of the last time without a reading for longer than its freshness limit. Without the two values, a fall of at least 2 Pa in 10 minutes is NO_EVAL, and the reason is that the design trim is not entered. The second is dsp_sp no more than 2 Pa above the lowest setpoint, or anywhere below it, where dsp and the measured fan speed decide. dsp above dsp_sp by no more than 25 Pa or 10% of dsp_sp, whichever is more: NO_EVAL, the reset has done its work. dsp higher and the fan at its minimum speed, within 2 percentage points: NO_EVAL, the fan cannot go lower. dsp higher and the fan faster than that: judged, because the fan does not follow its setpoint. dsp higher and the speed or its minimum not known: NO_EVAL. The speed is feedback from the drive in percent of full speed, never the command, and with several supply fans it is that of the fastest one. A speed more than 2 points below the minimum counts as not known, and an active bypass counts as above the minimum. If the host does not know whether there is a reset, or if there is one and the host has neither value for the lowest setpoint, the verdict is NO_EVAL."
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
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:82a427383a72d89d9d7b7b9da402d493"
  mutants: { caught: 4, total: 4 }
---

## Description

The fan holds duct static pressure at the top of its band while every zone
damper sits well below fully open. Together those facts say the setpoint is
higher than the system needs, or the fan does not follow it: the dampers are
throttling away pressure the fan spent energy producing, and the excess leaves as
noise, leakage, and heat. Trimming an excessive setpoint can reduce fan energy. The pressure and damper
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
with the setpoint of the moment. It does not exclude a reset on its way down either: at 12
Pa every 2 minutes, a healthy fall from 450 to 125 Pa takes 54 minutes. The preconditions
leave both states out, unless the pressure stays high because the fan does not follow, or
the setpoint falls more slowly than half of the design trim. `gated`
adds the fan-running condition, since `dsp`
and `dsp_sp` mean nothing with the fan off and a stale reading would otherwise
alarm overnight. `persist` requires 30 minutes of continuous violation, riding
out morning start-up and the settling period after a setpoint change;
`delayOnInit = true` requires the full delay for a condition already true at initialization.

## Possible Diagnoses

1. DSP setpoint configured too high — a design-static value entered once and
   never revisited
2. Trim-and-respond active but not aggressive enough (trim magnitude too small,
   trim interval too long, or a lower limit left at the old fixed setpoint). A trim
   below half of the design is shown while the setpoint falls, if the site has entered the
   design trim. The limit is shown here only where
   the lowest setpoint comes from commissioning. Where the host takes it from the
   controller, AHU-0024 has to find it, with the gaps named under Host requirements
3. DSP reset responding to one rogue zone — a single box requests pressure again
   and again and holds the whole system up. Guideline 36 lets a box ask only
   after its damper position is above 95% (36-2021 addendum h, §5.6.8.2). All
   dampers read low here, so look first for a served zone whose damper the host
   does not read, then for a stuck damper, whose command is high while its
   feedback reads low
4. Zone damper feedback not wired back to the AHU controller, so the reset has
   nothing to respond to and parks at maximum
5. The fan does not follow its setpoint: the drive is in hand, the fan runs on its
   bypass, or the loop was left in manual. The setpoint is then not the cause. Check this
   first: compare `dsp` with `dsp_sp`, and the speed feedback with the command. An alarm
   at the lowest setpoint points to this cause, or to a wrong speed fact (see Host
   requirements)

## Energy Impact
EXCESS_CONSUMPTION, PROXY_ESTIMATION (EEM-12). This rule reads duct static pressure
and damper commands; it measures no fan speed and no power. Preferred estimate for
reducing an excessive setpoint is matched measured fan kW — metered power
before/after at comparable airflow, damper demand and staging. Cubing a pressure
ratio is dimensionally the wrong law (affinity relates power to speed), and cubing
speeds across the setpoint change itself is also invalid: the change moves zone
dampers, hence system resistance, away from the fixed system curve (homologous
operating points, flow proportional to speed, site-calibrated fan model) where the
affinity cube holds. Within one unchanged system curve, with measured speeds at that
curve's operating points and metered power, `measured_fan_kw × [1 −
(needed_speed/actual_speed)³]` bounds the excess; otherwise meter. The reference's
5–30% of fan energy is a population estimate for this correction class, not a site
prediction. Climate-neutral.

## Emissions Impact
Scope 2, PROXY_EMISSIONS; no annual figure is claimed. Excess fan energy is
purchased electricity: convert only the matched measured kWh difference for the
setpoint change (metered fan power before/after at comparable airflow/damper
demand/staging) at the marginal operating emissions rate (MOER) for the occupied
hours. A speed-cube illustration along an unchanged system curve at homologous
points is a separate fan-model exercise, not an estimate across the setpoint change,
and converts to no emissions figure here.

## Deviations

- **Energy/emissions classification (catalog correction, GitHub #165).** The previous `(needed_dsp/actual_dsp)³` pressure-ratio cube is replaced: affinity relates power to speed, not pressure (was PROXY with an annual kg range); classified PROXY_ESTIMATION/PROXY_EMISSIONS. For a setpoint change the estimate is matched measured fan kW only; a speed cube survives solely as a separate illustration along an unchanged system curve at homologous operating points under a site-calibrated fan model, never as an estimate across the change (which moves dampers/resistance and possibly staging). The confidence, HIGH before, is MEDIUM because a healthy reset or pressure loop can still give the alarm (Host requirements, "False alarms that remain").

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
- The gate at the lowest setpoint is a library addition
  ([#365](https://github.com/jscott3201/open-control-library/issues/365),
  [#446](https://github.com/jscott3201/open-control-library/issues/446)). The
  reference has none, and a reset that rests there with every damper below 50%
  alarms after 30 minutes although it has done its work. The 2 Pa cover the rounding
  error of a setpoint kept to 0.01 in. w.g., which is at most half a step or 1.25 Pa,
  but not a whole step (2.5 Pa). They stay well below one trim step (12 Pa in Guideline
  36). The 25 Pa, the 10% and the 2 percentage points of fan speed are choices of the
  library too, not values from a source.
- The gate for a reset on its way down is a library addition as well
  ([#446](https://github.com/jscott3201/open-control-library/issues/446)). The 10
  minutes with their 5 minutes of tolerance, the half of the design trim, the 2 Pa and
  the 15 minutes of design interval are choices of the library. So is the rule on which
  readings count.
- The fan speed is read by the host, not by the graph. The command cannot stand in for it:
  with the drive in hand the controller lowers its command to the minimum while the fan
  runs on, so the command would hide the fault.
- `high_sp_fraction` is dimensionless (0–1), consistent with the reference's
  0.95; `low_demand_damper_threshold` stays in percent because
  `zone_dmpr_pos_max` is a percent point.
- `persist.delayOnInit = true` (Modelica/CDL default is `false`), the library's
  standing choice: a violation already present at load waits out the full
  30 minutes instead of alarming on the first tick after a controller restart.

## Notes

This rule and AHU-0024 are the DSP half of CLU-02 from opposite sides. AHU-0024 checks the completed day's setpoint range;
the graph of this rule does not ask whether a reset exists, only whether the fan is
pushing pressure nobody is asking for. The host does ask, because a reset that rests at
its lowest setpoint is judged only when the fan does not follow. A misconfigured but
active reset can leave AHU-0024 quiet while this rule alarms — diagnosis 2. Both share
the `missing-reset` playbook and, for a setpoint that is too high, the same $0 fix per
G36 §5.16.1. Where the drive reports its mode, VFD-0005 names a drive that is in hand or
in bypass directly.

Before touching the setpoint, check that the fan follows it, then check for a rogue zone.
The `missing-reset` playbook has the first check above the list of Step 1 "Verify the
fault", and the second in Step 1 "Verify the fault", item 2 "Read AHU-0024's
completed-day verdict".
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

**What the site needs.** Settle these at commissioning.

- Whether `dsp_sp` is reset.
- If it is, the lowest setpoint. The value that commissioning found the zones need comes
  first. Without it, use the lower limit in the controller. Record which of the two it is
  and show it with the verdict, for example "at the controller's lower limit, not checked
  at the zones". Enter it in the resolution of the point that reports the setpoint.
  Without either the rule stays silent for good.
- The trim step and the trim interval that the design intends, for example 12 Pa every 2
  minutes. Enter them from the sequence of operation, never from the controller. A step
  that was set ten times too small would otherwise count as the design, and the rule
  would be silent for more than 10 hours. If a building system writes the setpoint less
  often than every 15 minutes, enter the time between two writes as the interval, and
  the trim that adds up in that time as the step.
- The speed feedback of the supply fan, its full speed and its minimum. Without them a fan
  that does not follow its setpoint is not found at the lowest setpoint.

**Fan speed.** Feedback is a reading that would differ from the command if the drive did
not follow it. A point that only repeats the command is not feedback, whatever its name.
Check this once, with the drive in hand at a speed other than the command.

- Use percent of full speed. Convert a reading in rpm or Hz with the recorded full speed,
  for example 1750 rpm or 60 Hz. In raw rpm a healthy fan at 528 against a minimum of 525
  would count as above it.
- Take the minimum from the feedback itself, with the command at its minimum. That also
  gives the limit of the drive where it is above the one in the controller.
- If the minimum moves, for example up while a heating or cooling stage runs, bind the
  point that publishes the present minimum. Or enter one minimum for each state, with the
  point that shows the state. Without either the minimum is not known.

**A reset on its way down.** The setpoint is still being lowered while, over the last 10
minutes, it fell by at least half of what the design trim gives, and by no less than 2
Pa. At 12 Pa every 2 minutes the design gives 60 Pa in 10 minutes, so the line is 30 Pa.
This state is NO_EVAL. A slower fall, a setpoint that is held and one that rises are
judged. Check this state before the next one: it also covers the first minutes after the
setpoint has reached its lowest value.

| Design trim interval | Compare with the newest reading | Line | No reading that old |
|---|---|---|---|
| Up to 15 minutes | 10 to 15 minutes old | Half of the design trim in 10 minutes, at least 2 Pa | Not being lowered |
| More than 15 minutes | One interval old, up to 5 minutes more | Half of one trim step, at least 2 Pa | NO_EVAL |
| Step or interval not entered | 10 to 15 minutes old | 2 Pa; the reason is "design trim not entered" | Not being lowered |

The limit of 15 minutes comes from the start of the fan. The setpoint is first held at
its start value, in Guideline 36 for 10 minutes, and the first step comes one interval
later. With 15 minutes that is after 25 minutes, which leaves room before the 30 minutes
of this rule for uneven steps and for a reading every 5 minutes. With 20 minutes and a
look back of only 10, a healthy reset can alarm. For a longer interval there is nothing
to compare with until one interval after a start, so an alarm comes that much later.

**Which readings count.** For every row of the table, only the readings of `dsp_sp`
since the latest of these three:

- the last start of the fan. Many controllers show the lowest setpoint while the fan is
  off. Next to that the setpoint looks raised after every start, and with a long design
  interval a healthy reset would alarm 30 minutes later;
- the last fresh start of the host;
- the end of the last gap, a time without a reading of `dsp_sp` for longer than its
  freshness limit.

A host that goes on from its saved state, as `SCHEMA.md` allows, has not started fresh,
and its earlier readings still count. It must then have saved them too: those of the
last 15 minutes, or of one interval and 5 minutes more. Without them it starts fresh.
Otherwise the saved 30 minutes run on while the host cannot see that the setpoint falls,
and a healthy reset can alarm.

With a design interval of 10 to 15 minutes, keep the freshness limit of `dsp_sp` at 5
minutes or little more. The longer it is, the more often a gap within the limit hides a
trim, and a healthy reset alarms.

**At the lowest setpoint** (`dsp_sp` no more than 2 Pa above it, or anywhere below it):

| `dsp` above `dsp_sp` | Measured fan speed | Verdict |
|---|---|---|
| At most 25 Pa or 10% of `dsp_sp`, whichever is more | Any | NO_EVAL: the reset has done its work |
| More | Within 2 points of its minimum | NO_EVAL: the fan cannot go lower |
| More | More than 2 points above its minimum | Judged: the fan does not follow |
| More | It or its minimum not known | NO_EVAL: fan speed not known |

The speed is not known if the reading is older than the commissioned freshness limit. It
is also not known if the reading is more than 2 points below the minimum with the fan
proven on: a drive that is bypassed can report 0% while the fan runs at full speed. Where
the status of the bypass is read, an active bypass counts as a speed above the minimum.

**What this hides.**

- At the lowest setpoint, a drive in hand at or near the minimum speed, or at a speed that
  keeps the pressure within the 25 Pa or 10%. Also any fan that does not follow while its
  speed feedback is frozen at the minimum, or while it runs on a bypass whose status is not
  read.
- A minimum speed that is set too high, in the controller, in the drive or in the entered
  value.
- A trim between half of the design and the design, while the setpoint falls. A slower
  one is found after 30 minutes. With a design interval of 3 to 15 minutes the limit can
  lie lower than half, because one step more or less in the 10 minutes counts: at 34% of
  the design for 15 minutes, and at 28% for 9.
- A zone that asks again and again while every damper that the host reads is low. Two
  gaps can cause it. The first is a zone whose damper the host does not read;
  `zone_dmpr_pos_max` requires every served zone, as the start of these requirements
  says. The second is a zone that asks although its damper reads low, for example a
  stuck damper. Each time the zone lets go, the setpoint falls at the design rate, and
  the 30 minutes start again. At 12 Pa every 2 minutes and 15 Pa for a request, that
  hides a zone that asks for up to about 24 minutes at a time and then pauses for 8
  minutes or more. With a pause of 6 minutes it is found after about 30 minutes, while
  the setpoint still climbs. At the highest setpoint a pause of 5 or 6 minutes can be
  enough to hide it. The same readings also come from a healthy box whose damper opens
  only between two readings. If the setpoint keeps moving while all dampers read low,
  look for a single zone that asks again and again (a rogue zone:
  `missing-reset`, Step 1 "Verify the fault", item 2 "Read AHU-0024's completed-day
  verdict").
- With a design interval of more than 15 minutes, every fault of a unit with a reset, if
  the fan stops, the host starts fresh or the readings have a gap again and again, one
  interval plus 30 minutes apart or less. At an interval of 45 minutes that is every 75
  minutes.
- A drive in hand while the setpoint falls. It is found 30 minutes after the setpoint
  has reached its lowest value: 90 minutes for a fall from 450 to 125 Pa.
- Without the design trim, any fall of 2 Pa or more in 10 minutes: a trim that is too
  small or too slow, a zone that moves the setpoint up and down, and a setpoint that
  wavers by 1 Pa or more to either side. A setpoint that is held still is found.
- With a design trim of 8 Pa or less in 10 minutes, a setpoint that wavers by 2 Pa or
  more to either side.
- With the controller's lower limit as the lowest setpoint, a limit that is too high. One
  left at the old fixed setpoint keeps the setpoint flat, and AHU-0024 reports that at the
  end of the day, so AHU-0024 has to run on the same unit. Neither rule finds it if the
  setpoint still moves 0.25 in. w.g. (62.3 Pa) or more in a day. One accepted sample is
  enough for that, for example a start value of 120 Pa just after the fan starts.

**False alarms that remain.**

- On a healthy fan at minimum speed the pressure can stay above the lowest setpoint. A
  feedback frozen above the minimum, or a minimum entered too low, then raises the alarm.
- A healthy reset without the design trim entered, if it trims less often than every 15
  minutes. Also one whose setpoint is written less often than the entered interval says.
- A controller that holds the setpoint after a fan start for so long that the first trim
  comes after 30 minutes or later.
- With a design interval of 10 to 15 minutes, uneven steps together with late or missing
  readings of `dsp_sp`, for example a gap of 5 minutes just when the first trim after a
  fan start comes.
- A healthy pressure loop that follows the setpoint about 25 minutes late or more. The
  pressure is still high when the setpoint has reached its lowest value.
- Away from the lowest setpoint, or without a reset, the host does not ask for the speed,
  and a fan that cannot go lower can alarm.

Publish `yFault` only while occupied, with the fan proven running, valid pressure and
damper inputs, and a state that the preconditions judge. Otherwise report NO_EVAL and show
the reason. The timer runs on while the state is judged, also when `dsp_sp` moves on or
off its lowest value. A known fan stop clears the graph timer; loss of eligibility or
invalid data breaks continuity.
Successive complete scans keep the timer while the graph conjunction holds,
even when a different zone supplies the maximum.

Planned host cases ([#169](https://github.com/jscott3201/open-control-library/issues/169)):
change of most-open zone versus stale feedback from that zone, recovery
versus rebinding, and fan proof versus command echo. The stamp covers graph
replay only.

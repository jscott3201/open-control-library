# Stage selection and daily reset range

**For owner review — [issue #168](https://github.com/jscott3201/open-control-library/issues/168).**
The [ruling](https://github.com/jscott3201/open-control-library/issues/108#issuecomment-7569326244)
calls for replacing three detectors. This note records the choices needed
before authoring their replacements; the [source derivation](https://github.com/jscott3201/open-control-library/issues/108#issuecomment-7569505566)
is on #108.

## RTU-0002: select a baseline for the actual compressor stage

The [card](../../faults/rtu/RTU-0002/card.md) and
[service guide](../../playbooks/rtu-compressor-refrigerant.md) use the
clean-coil return-to-supply air temperature difference at design airflow.
The card gives **8 K** at stage 1 and **12 K** at stage 2. Neither source
specifies the number or encoding of higher stages, or a baseline for any of
them. The cited [Catrini and Piacentino study](https://doi.org/10.1016/j.applthermaleng.2023.121159)
of a variable-speed unit does not supply a fixed-stage baseline table.

**Decision requested:** Which physical stage codes and positive baselines
should the bundle support? Alternatively, may a site supply a commissioned
mapping, and where must that mapping be validated and bound? A widened integer
bound alone would evaluate stage 3 against the stage-1 baseline.

Use the same mapping to decide `yStageOk` and select the denominator. Off,
unmapped and uncommissioned stages yield `NO_EVAL`; no computation divides by
zero. Preserve the strict shortfall test `(baseline − split) / baseline > 0.25`,
60-minute persistence and 15-minute host settling after start or stage change.
The host masks the outward verdict during settling; that mask does not stop the
graph clock.

## AHU-0023 and AHU-0024: measure the whole range for a completed day

The [SAT card](../../faults/ahu/AHU-0023/card.md) and
[pressure card](../../faults/ahu/AHU-0024/card.md) compare to periodic samples.
The [missing-reset guide](../../playbooks/missing-reset.md) asks an operator
to inspect a seven-day trend. Neither a reference sample nor the duration of
that plot defines the new diagnostic interval.

[PNNL-27338](https://pnnldoc.pnnl.gov/main/publications/external/technical_reports/PNNL-27338.pdf),
§§2.1, 2.4.2 and 2.8.2, assesses **yesterday at midnight**, before adding
today's first sample (Fig. 2.2). Proposed comparisons on eligible per-step
averages:

| Card | Fault condition for an adequately observed day | Minimum samples: decision required |
|---|---|---|
| AHU-0023 | `max(SAT setpoint) − min(SAT setpoint) ≤ 2 °F` temperature difference (10/9 K). Equality qualifies. | §2.4.2 says **more than 10**; Fig. 2.2 and the common default allow **10**. |
| AHU-0024 | `max(DSP setpoint) − min(DSP setpoint) < 0.25 in. w.g.` (about 62.3 Pa). Equality does not qualify. | §2.8.2 permits **5**; the common main-process gate at its default requires **10**. |

The old full-range antecedents of 2 K and 50 Pa are not conversions of these
limits. Specify one pressure conversion for the stored threshold and its tests.
At the day boundary, evaluate the old day's extrema and count, then start the
new day with its first eligible sample. A gap or missing day is not evidence
of a flat setpoint.

**Decisions requested:**

- Select the minimum count for each detector. Define validity, fan-on coverage,
  maximum gaps, warm-up and partial-day behavior. §2.1 describes fan proof or
  a speed above 20% when proof is unavailable, and polling at most five minutes
  apart. Fig. 2.1 calls Schedule Reset *before* the fan-off and warm-up branches;
  the source does not establish a fan-qualified fraction for a valid day.
- Assign responsibility for local civil-day boundaries (including 23- and
  25-hour days), eligibility and missing samples. An excluded fan-off extreme
  must not enter the range if the owner selects fan-qualified sampling.
- Decide whether SAT's weather gate and `yOatVaried`, DSP's damper-demand gate,
  and the additional one-day alarm delay should survive. They are absent from
  the cited reset subroutines. Preserve or remove each explicitly.

## What the pinned engine can express

At [the engine pin](../../ENGINE_PIN),
[`CDL.Discrete.TriggeredSampler` and `TriggeredMax`](https://github.com/jscott3201/open-control-engine/blob/603641e211ffecbf7c3c02f40dd61213536c69b0/crates/oce-blocks/src/discrete.rs)
sample on events. `TriggeredMax` takes the maximum **absolute** sample on
subsequent trigger edges and has no daily clear input. The instantaneous
real `Min` and `Max` blocks do not retain observations. A composition with
explicit state must demonstrate first-sample initialization, rejected samples
and the two distinct operations at midnight before it can stand in for a
resettable pair of signed extrema.

[`CDL.Reals.Sources.CalendarTime`](https://github.com/jscott3201/open-control-engine/blob/603641e211ffecbf7c3c02f40dd61213536c69b0/crates/oce-blocks/src/reals_sources.rs)
uses a fixed offset and no daylight-saving rules. If the required day is the
site's civil day, propose that the host supply its boundary, including DST
and recovery after a gap. For a finite commissioned RTU mapping, exact stage
comparisons and real switches are candidates; proving that every eligible
code selects its own baseline still requires vectors.

## Independent evidence after approval

Derive expected outputs from the approved card before emitting any graph.
Examples below illustrate discriminating observations; they do not set a
minimum count, additional stage baseline, or required fan-on fraction.

| Observation | Expected result or distinction |
|---|---|
| Settled RTU: split 7 K at stage 1, then 7 K at stage 2 | Shortfalls are 1/8 and 5/12. Only stage 2 exceeds 25%; with continuous degradation its alarm matures at 60 min, not one graph tick earlier. Splits of 6 K and 9 K respectively are exact no-alarm boundaries. |
| Commissioned higher stage; off; unmapped code | Choose a split that puts the approved higher-stage baseline and a wrong fallback on opposite sides of the threshold. For off or unmapped, inspect `yStageOk` and the host verdict, not just `yFault=false`. |
| Eligible SAT setpoints of 14, 13.2 and 14.8 °C within one day | Each excursion is at most 0.8 K from the first sample, yet the full range is 1.6 K: no flat-reset finding on an otherwise eligible day. |
| Eligible pressure setpoints of 150, 130 and 170 Pa within one day | Range 40 Pa: flat under the proposed limit. Move the 170 Pa sample to midnight; the previous day's maximum becomes 150 Pa and the new day's first maximum is 170 Pa. |
| Pressure 130–170 Pa while eligible; observe 220 Pa at midnight | Yesterday's 40 Pa range qualifies as flat; including today's first sample would produce 90 Pa and reverse the verdict. Separately, put 220 Pa in yesterday's fan-off interval: if fan-qualified samples are approved, the result must still be 40 Pa. |

For each day record the accepted sample count, extrema, units, coverage and
reason for `NO_EVAL` or the verdict. Test the approved count and one less;
test either side of each limit and equality at the stored binary64 threshold.
Put the midnight extreme in a case where attributing it to the wrong day also
changes the outward verdict. Challenge selection, eligibility, strictness,
extrema, day assignment and any retained persistence independently. Exercise
host-only decisions at the host boundary.

Replay the unchanged cases against the old subjects, then report intentional
differences before authoring replacement vectors. An exact daily range is a
requirement: if the pinned engine cannot express the approved design, record
the missing operation rather than substituting sampled references.

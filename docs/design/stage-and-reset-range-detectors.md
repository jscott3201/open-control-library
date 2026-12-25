# Stage selection and daily reset range

[Issue #168](https://github.com/jscott3201/open-control-library/issues/168)
implements the [owner's decisions](https://github.com/jscott3201/open-control-library/issues/108#issuecomment-7569919256)
on the [source derivation](https://github.com/jscott3201/open-control-library/issues/108#issuecomment-7569505566).

## RTU-0002: compare the split with the running stage

> Changed on 2026-12-25 by
> [#363](https://github.com/jscott3201/open-control-library/issues/363). The rule now
> reports low cooling capacity, its split is `mat − sat`, and a row counts from 1.2 K,
> where this note says a fouled coil, `rat − sat` and any positive row. The text below
> records the design of #168. The selection, the 25% limit and the hour are as described.

The [card](../../faults/rtu/RTU-0002/card.md) and
[service guide](../../playbooks/rtu-compressor-refrigerant.md) give clean-coil
splits at design airflow of 8 K for stage 1 and 12 K for stage 2. Neither
gives a baseline for a higher stage. The [Catrini and Piacentino study
(2023)](https://doi.org/10.1016/j.applthermaleng.2023.121159) concerns a
variable-speed unit and does not supply such a table.

The replacement matches integer codes 1–4 to four independent rows. Shipped
baselines are **8/12/0/0 K**. Off, an unknown code or a nonpositive selected
row gives `yStageOk = false` (NO_EVAL); a 1 K denominator keeps arithmetic
defined. For an eligible stage, the measured split is `rat − sat`. Its
fractional shortfall against the selected baseline must exceed 0.25
continuously for 60 min. A change of stage selects the new baseline **on the
switch tick**. The host masks the outward verdict for 15 min after a start or
stage change while the graph keeps running.

| Shipped-subject trace | Expected graph result |
|---|---|
| Split 5 K; stage 1 at 0 s → stage 2 at 1800 s | Both rows are degraded: clear through 3300 s, fault at 3600 s. |
| Split 7 K; stage 2 → 1 at 4200 s → 2 at 4500 s | The mature fault clears at 4200 s, still evaluable. A fresh hour ends at 8100 s. |
| Split 5 K; stage 1 → 3 at 4200 s → 2 at 4500 s | NO_EVAL on the stage-3 tick. Evaluable again at 4500 s; fault at 8100 s. |
| Split 6 K at stage 1 or 9 K at stage 2 | Exactly 25% shortfall: clear. Vectors also move SAT one binary64 step either side of equality. |

The [separate commissioning replays](../../evidence/RTU-0002/README.md)
distinguish positive upper rows, a negative row, a swapped selector and an
eligibility check capped at two stages. Each modified subject is emitted
before replay. Only cases run against the shipped subject count in its stamp.

## AHU-0023 and AHU-0024: assess the completed local day

[PNNL-27338 (2018)](https://www.pnnl.gov/publications/automatic-identification-retro-commissioning-measures),
§2.1 Fig. 2.2, assesses yesterday at midnight before incorporating today's
first sample. The owner chose the main-process minimum of **ten accepted
samples** for both rules, with no additional coverage fraction. Each card
records the discrepancy with its specific subroutine:

| Rule | Flat-day criterion on accepted setpoints | Subroutine count |
|---|---|---|
| [AHU-0023](../../faults/ahu/AHU-0023/card.md), §2.4.2 | SAT `max − min ≤ 10/9 K` (2 °F difference; equality faults) | More than ten |
| [AHU-0024](../../faults/ahu/AHU-0024/card.md), §2.8.2 | Pressure `max − min < 62.2722275 Pa` (0.25 in. w.g. at 249.08891 Pa/in.; equality clears) | At least five |

On each regular 300 s tick, four `UnitDelay` blocks expose the previous
date, accepted count, minimum and maximum. The graph reads that state **before**
admitting the tick's setpoint. On a +1 date transition it publishes `yDayOk`
for exactly one tick if the count is sufficient, and `yFault` if the range is
also flat. Any date change discards the prior accumulation. The first accepted
sample seeds both signed extrema. At every other tick, including an
insufficient close or a date jump, both outputs are false (NO_EVAL).

| Trace supplied to the graphs | Expected graph result |
|---|---|
| Exactly ten samples, a flat setpoint, then rejected extremes | Only the accepted values enter the range: fault on close. With nine samples there is no verdict. |
| SAT starts at 14 °C, dips to 13.2 °C, rises to 14.8 °C | Range 1.6 K: clear although neither excursion from the first sample exceeds 10/9 K. |
| Eligible range exactly at the stored limit, then one binary64 step below or above | At equality SAT faults and pressure clears; below, both fault; above, both clear. |
| Large accepted setpoint change at midnight | Yesterday closes on its prior extrema. The midnight sample seeds **today** and counts once. |
| A full flat day rolls back one date; nine accepted samples before the next +1; then ten flat samples | The rollback and insufficient close both give NO_EVAL. Only the final close faults. A separate +2 case rejects a skipped date. |
| A supplied ordinal advances after 276 or 300 ticks | Same one-tick close on a 23 h or 25 h day; no fixed 288-tick window. |

**Host contract and evidence boundary.** The host supplies the civil-day
ordinal for the site's time zone and drives every 300 s slot. It accepts at
most one fresh, good-quality setpoint per slot with independent fan proof
(or measured speed **>20%** only if no proof is configured). A duplicate,
stale value, invalid reading or placeholder cannot qualify; drive the slot
with `sample_ok = false`. Fail closed on an invalid clock or out-of-order
date. Begin at known local midnight, replay history, or mask the first
partial-day result after restart. Capture yesterday's verdict even if the fan
is off at the close tick. Graph vectors exercise `sample_ok` and `local_day`
as supplied; they do not execute host quality checks, timezone conversion,
restart/publication policy or RTU settling. Host conformance testing is planned
in [#169](https://github.com/jscott3201/open-control-library/issues/169).
A seven-day trend or post-repair
observation period in the [playbook](../../playbooks/missing-reset.md) is an
operator check, not the diagnostic interval.

## Comparison with the previous subjects

The [pre-implementation replay and scoring](https://github.com/jscott3201/open-control-library/issues/168#issuecomment-7570014233)
recorded the pinned originals: RTU 13 scenarios / 3 mutants, SAT 7/9 and
pressure 8/7. The default RTU mapping agreed at all **42** original assertion
boundaries: the old selector fell back internally but its eligibility gate
already excluded off and higher stages.

The old AHU cases lacked fan and date inputs. Rescoring assumed **synthetic
fan-on samples and local midnight at t = 0**; it is not measured host
evidence. Both working-reset cases remained clear at close. Fixed SAT with
little weather variation and fixed pressure with high damper demand could
now fault from the first close; neither old gate nor either 24 h alarm delay
remains. The SAT `reset_resumes` trace faults on days 0–3 and clears on days
4–8. Between closes there is no new verdict. The earlier AHU-0023 card's
simulation stamp was for a different subject and was removed.

| Rule | Previous `oce:canon1:` digest | Shipped replacement `oce:canon1:` digest |
|---|---|---|
| RTU-0002 | `8fa0b54661a0b1d5ba91e11078296c3839657530024ffe96cc8a31614f88d509` | `4726f5405fa3746e6fbbe8b3a191a799f60a711ae68acc64c1e2693710cd3e27` |
| AHU-0023 | `27b8ebf318d87b8ca8994d472e0c487688b61191380d62d9df38b0954ef723ac` | `f06be3612c51932f256216091cb81564bc747dc898292a8f75d5be1739eb045d` |
| AHU-0024 | `8c85bc6140c92f9362233a93fccc6d325940823198cabbc16d5afc423fa82337` | `1176d779d09128664db4d0d583b43c5ac1e077443436f8ae0b342de519f3c390` |

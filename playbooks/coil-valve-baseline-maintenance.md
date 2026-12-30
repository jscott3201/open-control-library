# Playbook: Coil and Valve Baseline Maintenance

| | |
|---|---|
| **Applies to** | AHU-0038 (cooling coil valve-position creep) |
| **Fix complexity** | Remote baseline review · on-site coil, valve, or hydronic service as evidence requires |
| **Typical time** | Not estimated — depends on the cause found |
| **Typical cost** | Site-specific; do not price a refit, cleaning, or valve work from the creep alarm |
| **Energy impact** | Qualitative: excess valve travel at constant duty shows up downstream as flow, pumping, and plant delta-T cost. Do not price it from command percentage alone. |

**Library-authored playbook** for AHU-0038: while the loop is still in
control — SAT inside its band — the cooling valve command sits above the
baseline fitted when the coil was clean. This is a **cooling** coil on the
chilled-water circuit — hot-water reset findings do not apply to it. The rule
reads the valve *command* (`clg_vlv_cmd`), not measured position or flow, and
detects hydraulic excess; it cannot name the cause. Fouling, valve authority
loss, an air-bound coil, a starved chilled-water branch, and a baseline that
no longer describes operations are all consistent with the same command creep;
none is proved by it. This guide discriminates them at the coil, where
the plant-level [low-delta-t](low-delta-t.md) guide can only see their sum.

## Step 1 — Verify the finding and the baseline before dispatching anyone

1. Read `yInControlOk` before `yFault`. Outside the in-control band the
   comparison is meaningless and the verdict is NO_EVAL: a coil that has lost
   control belongs to [sat-tracking-tuning](sat-tracking-tuning.md)
   (AHU-0033) or, at saturation, to [coil-capacity](coil-capacity.md), and is
   the more urgent of the two.
2. Audit the baseline the excess is measured against: record its fit period,
   confirm that period was a known-clean coil at comparable duty, the fit
   version, and its validation error at the current operating point. A
   baseline fitted on an already-fouled coil stays silent by construction,
   and a baseline fitted for a retired setpoint strategy alarms on a healthy
   coil. Fixing the baseline is a finding, not a repair.
3. Confirm the trend: command above baseline at comparable load, entering
   water temperature, and airflow, sustained — not a single hot afternoon
   against a mild-weather fit.
4. Compare individual coils — supporting evidence, not proof. Several coils
   on one chilled-water branch creeping together is consistent with a common
   branch/plant condition (and also with a common load or source change);
   one coil creeping alone can still be branch-local. Either pattern still
   needs coil-level measurements (Step 3 "On-site service: discriminate the four
   physical causes") before a cause is named.

## Step 2 — Remote fix (only proven configuration causes)

1. If the baseline is proven stale — setpoint strategy, load, or coil changed
   since the fit — refit on a disjoint known-good interval and record the new
   fit period and version. Never refit on the fault episode.
2. If low chilled-water differential pressure at the coil is *proven by
   measurement* (Step 3 "On-site service: discriminate the four physical causes",
   item 4 "Low chilled-water differential pressure at the coil", of this guide), correct
   the commissioned chilled-water DP reset —
   CHW-0003, worked in [missing-reset](missing-reset.md) and
   [low-delta-t](low-delta-t.md) Step 2 "Remote fix" — rather than cleaning every coil on
   the branch. The hot-water guide does not govern this circuit.
3. Release proven overrides on the coil command and re-observe before
   scheduling mechanical work.

## Step 3 — On-site service: discriminate the four physical causes

1. **Air-bound coil.** Bleed air at the coil high point and re-observe
   command at the same duty. A fall after bleeding supports air binding;
   no fall does not by itself prove another cause.
2. **Fouled coil.** Inspect air-side fins and filters and, where the
   installation allows, the water side. Even at measured flow and proven
   valve travel, excess command is only consistent with lost transfer until
   entering/leaving air and water temperatures and flow are recorded
   against duty; clean and re-measure before replacing anything.
3. **Valve authority degradation.** Command the actuator, observe stem
   travel or feedback, and *measure* delivered flow against command at
   known differential pressure. Only that measurement — not command creep
   alone — separates a valve delivering less flow per point (worn seat,
   wrong trim, slipping coupling) from a coil problem; see
   [stuck-actuator](stuck-actuator.md) for the actuator end of this test.
4. **Low chilled-water differential pressure at the coil.** Measure the
   differential pressure available at this branch against the commissioned
   design value for the critical circuit it serves, together with flow and
   valve travel at this coil, and compare individual neighbouring coils on
   the same branch at comparable duty. A measurement below design, with
   travel proven, supports a branch/DP cause; correct the throttling or
   the commissioned chilled-water DP reset (CHW-0003), not a hot-water reset.

## Step 4 — Confirm resolution

1. After the repair, re-observe at comparable duty with the loop in control:
   command should return toward the (still valid) baseline and stay there
   through the rule's full delay. If the baseline itself was the finding,
   confirm the refit came from a disjoint known-clean interval.
2. Confirm SAT still tracks inside its band — a repair that "fixes" creep by
   losing control has traded findings, not resolved one.
3. Where CHW-0004 also alarmed, recheck plant delta-T as supporting
   context only: it may stay low for other coils or plant reasons after this
   coil is repaired, and its recovery alone does not prove this coil's cause.
   Confirmation here is this coil's command returning toward its valid
   baseline at comparable duty.
4. Record the discriminated cause and the new baseline version. Creep is
   seasonal; without that record the next instance starts from suspicion
   again.

## Related guides

- [low-delta-t](low-delta-t.md) — the chilled-water plant-level sum
  (CHW-0004) behind individual creeping *cooling* coils. HW-0004 is the
  separate hot-water loop analogue and is not evidence for this coil.
- [coil-capacity](coil-capacity.md) — the same coil after it stops being able
  to hold setpoint at all (AHU-0007/AHU-0013).
- [sat-tracking-tuning](sat-tracking-tuning.md) — a loop out of its
  in-control band, where this rule is NO_EVAL by design.
- [missing-reset](missing-reset.md) — CHW-0003, the commissioned
  chilled-water DP reset, when the measurement of Step 3 "On-site service:
  discriminate the four physical causes", item 4 "Low chilled-water differential
  pressure at the coil", of this guide proves the branch, not the coil, is starved.
- [stuck-actuator](stuck-actuator.md) — when Step 3 "On-site service: discriminate
  the four physical causes", item 3 "Valve authority degradation", of this guide proves
  travel or linkage failure.

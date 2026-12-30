# Playbook: RTU Compressor & Refrigerant Faults

| | |
|---|---|
| **Applies to** | RTU-0001, RTU-0002, RTU-0007, RTU-0008, RTU-0009, RTU-0011 |
| **Fix complexity** | On-site service required |
| **Typical time** | 1–4 h on-site |
| **Typical cost** | $100–$500 (cleaning/filter) / $500–$2,000 (capacitor/charge) / $2,000–$8,000 (compressor) |
| **Energy impact** | No generic percentage is claimed for these findings. EEM-23 (3–11% electricity) prices an advanced-RTU-controls retrofit package, not these faults. For a fouled evaporator, which no rule here detects, Catrini & Piacentino (2023) measured up to 47% more fan power when capacity was restored; their separate high-load model gave a 13.3% capacity reduction. Estimate refrigerant/compressor energy on site per each card (metered power preferred). |

Adapted from HVAC FDD Reference v1.0, Remediation Playbooks (pp. 168–169).

## Step 1 — Verify the fault

1. **Supply-fan prerequisite (RTU-0010):** before interpreting capacity,
   temperature split, or refrigerant signatures, compare the final supply-fan
   command with independent proof for that fan. A fail-to-start contests the
   airflow premise of RTU-0002 through RTU-0006. A commanded post-heat fan run
   must keep the final command true; purge, smoke control, and local hand modes
   omitted from the command are host NO_EVAL, not timer exceptions. Follow the
   [proof-of-operation](proof-of-operation.md) playbook for the mismatch itself.
2. **SAT tracking (RTU-0011):** confirm `sat_sp` is the final active
   mode-specific target, then verify stable supply-fan proof and mechanical
   heating/cooling status. Exclude startup, setpoint/mode steps, defrost,
   post-heat, demand response, normal DX off-cycles, and OEM limiting. Use
   `yTooWarm`/`yTooCold` only as direction evidence, not a root-cause verdict.
3. **Compressor short-cycling (RTU-0001):** pull the compressor run status
   trend and count starts per hour — more than 6 starts/hr indicates
   short-cycling. Check minimum on-time per cycle: less than 5 minutes is
   abnormal. (Albayati et al. 2023 achieved 95.7% accuracy on RTU fault
   classification with semi-supervised learning; the trend check remains the
   ground truth.)
   Slow readings miss starts: a quiet result says nothing while two readings lie
   further apart than the compressor's shortest time on or off, nor in the first 76
   minutes after the last such gap. An alarm counts, unless the readings paused
   for longer than the alarm delay (15 minutes as shipped). Then it says nothing
   either, until 76 minutes after the pause.
4. **Low cooling capacity (RTU-0002):** calculate the temperature split
   MAT − SAT during steady-state cooling and compare to the baseline split
   for the current compressor stage, measured on the same two sensors. A
   reduction **strictly greater than** 25% below that stage's baseline,
   sustained for 60 unbroken minutes, indicates low cooling capacity; exactly
   25% below is not a fault. The shipped baselines, 8 °C (14 °F) at stage 1 and
   12 °C (22 °F) at stage 2, are placeholders: RTU-0002 is NO_EVAL for a stage
   until its baseline has been measured on the unit. A stage evaluates
   only where its baseline is at least 1.2 °C (2.2 °F); otherwise — and
   whenever the compressor is off — RTU-0002 reports NO_EVAL for that stage,
   not a healthy unit. A unit that cycles, or that has no mixed air sensor, is
   not judged either. For 15 minutes after a start, a change of stage or fan
   speed, or the end of reheat or heating, the host hides the verdict without
   pausing the rule's persistence timer. A split
   **above** the baseline is a different fault: it points at low airflow
   (Step 3 "On-site service", item 4 "Low airflow across the evaporator"), which RTU-0002
   does not detect.
5. **Condenser fouling (RTU-0007):** read `yBaselineInvalid` first. When it
   is true, the alarm says that the host published a baseline below
   `min_baseline`: correct the baseline, because the coil has not been judged.
   Otherwise measure condenser leaving air temperature minus OAT and compare
   to baseline for the current stage and OAT. A 30% or greater increase
   indicates fouling.
6. **Refrigerant charge (RTU-0008/0009):** with the compressor settled at a
   steady stage, measure suction superheat and liquid subcooling at the
   service ports and compare to the unit's charging chart for the current
   conditions. High superheat with low subcooling indicates undercharge;
   subcooling well above the chart with normal-to-low superheat indicates
   overcharge. Rule out condenser airflow restriction (RTU-0007) first:
   it lowers subcooling, so it can look like an undercharge and hide an
   overcharge. Low-ambient head-pressure control can mimic overcharge on a
   correctly charged unit.

## Step 2 — Remote triage

1. Confirm command, proof, temperature, and stage timestamps are fresh and
   aligned, and that each command/status pair has the same equipment scope.
2. Review local/remote state, smoke and freeze safeties, purge and post-heat
   states, compressor lockouts, and recent overrides or service activity.
3. Correct only verified BAS binding or sequence defects. Never bypass smoke,
   freeze, condensate, high/low-pressure, electrical, or OEM safeties, and do
   not repeatedly reset compressor or fan lockouts.
4. For RTU-0011, compare the tracking direction with economizer command,
   compressor/heating stage, fan proof, and OEM limit history before changing
   setpoints or tuning. A bad active-target binding is not a capacity fault.

## Step 3 — On-site service

Only qualified HVAC/refrigeration personnel may open panels, enter OEM service
mode, or work on a refrigerant circuit. Follow the manufacturer's procedure,
lockout/tagout requirements, and applicable refrigerant-recovery rules before
approaching belts, capacitors, contactors, fans, or compressors.

1. **Short-cycling — check in order of likelihood:**
   1. Thermostat differential: increase from 1 °F to 2–3 °F to prevent rapid
      cycling.
   2. Refrigerant charge: low charge causes low suction pressure, tripping
      the low-pressure safety. Check subcooling and superheat against
      manufacturer specs.
   3. Run capacitor: a weak capacitor makes the compressor struggle to
      start. Test with a capacitance meter — replace below 90% of rated
      value ($50–$150).
   4. Oversized equipment: if the unit is significantly oversized for the
      load, cycling is inherent — staging controls or a compressor VFD may
      help.
2. **Low cooling capacity (RTU-0002) — check in this order:**
   1. Sensors: compare the mixed and supply air sensors with a reference
      thermometer. Take the mixed air reading at several points across the duct.
      A mixed air sensor that reads cold fakes a shortfall. One that reads warm
      hides one.
   2. Reheat: confirm that no hot gas reheat or heating section runs while the unit
      cools. It warms the supply air after the coil.
   3. Stages: confirm that every compressor whose stage is on also runs — check
      contactor, overload, safeties and running current.
   4. Supply fan speed: compare it with the speed at which the baseline was
      measured. More air makes the split smaller with no capacity lost. Look for a
      failed speed control, a drive in bypass and a changed sheave or speed tap.
      Correct the speed. If the new speed is intended, measure the baseline again.
   5. Ice on the coil: it indicates low refrigerant charge or low airflow (Step 3
      "On-site service", item 4 "Low airflow across the evaporator").
      Let it melt before you measure anything. Ice that blocks the air makes the
      split larger, not smaller.
   6. Condenser: rule out restricted airflow (Step 3 "On-site service", item 3
      "Condenser fouling"), which lowers the
      split too.
   7. Refrigerant charge: measure superheat and subcooling (Step 1 "Verify the
      fault", item 6 "Refrigerant charge"). Find
      and repair the leak before charging by weight.
   8. Liquid line: check for a temperature drop across the filter-drier, a kinked
      line or a clogged metering device.
   9. Compressor: compare suction and discharge pressures with the manufacturer's
      data — a leaking valve narrows the difference.
3. **Condenser fouling (RTU-0007):**
   1. Inspect the condenser coil from outside the unit — cottonwood seeds,
      leaves, and debris are the most common culprits.
   2. Clean the coil from the inside out with a garden hose or pressure
      washer ($0–$200).
   3. Check the condenser fan motor and blade condition.
   4. Check that adjacent RTUs are not discharging hot air into this unit's
      condenser intake — rearranging discharge hoods can fix this.
4. **Low airflow across the evaporator (split above the baseline):**
   1. Replace the air filter — the most common cause and the cheapest fix
      ($50–$200/bank).
   2. Inspect the evaporator coil; clean with coil cleaner and low-pressure
      water ($200–$500).
   3. Check the evaporator fan motor — degraded motors reduce airflow across
      the coil, mimicking fouling.

## Step 4 — Confirm resolution

1. **Short-cycling:** monitor starts per hour over 48 hours. Target: fewer
   than 6 starts/hr with minimum 5-minute on-time, in readings no further apart
   than the compressor's shortest time on or off.
2. **Low cooling capacity:** recalculate the temperature split MAT − SAT — it
   should return to within 15% of baseline. (Note: this resolution target is
   tighter than RTU-0002's 25% alarm threshold — the fault clears well
   before the capacity is fully recovered, so confirm against the 15% target,
   not against the alarm clearing.)
3. **Condenser fouling:** recalculate the condenser split — it should return
   to within 20% of baseline.
4. **Supply fan:** through a normal controller-owned cycle, verify the final
   command and independent proof agree after commissioned pickup/dropout times.
   Do not force operation or bypass an interlock.
5. **SAT tracking:** after the causal repair, trend final active setpoint, SAT,
   fan proof, and conditioning proof across normal heating/cooling cycles. The
   error should remain inside the commissioned band once settled.
6. **Low airflow across the evaporator:** recalculate the temperature split
   MAT − SAT at the same stage and fan speed — it should come down to within 15%
   of baseline. No rule here alarms on a split above the baseline, so nothing
   clears to confirm the repair.
7. Schedule preventive maintenance: quarterly filter changes, annual coil
   cleaning. For multi-RTU sites, service all units in the same visit.

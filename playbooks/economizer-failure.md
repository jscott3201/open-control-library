# Playbook: Economizer Failure

| | |
|---|---|
| **Applies to** | AHU-0006, AHU-0009, AHU-0011, AHU-0017, AHU-0021, AHU-0030, AHU-0034, AHU-0037, RTU-0004, RTU-0005, RTU-0006, CLU-03 |
| **Fix complexity** | Remote fix (40%) · Remote + on-site (40%) · On-site only (20%) |
| **Typical time** | 30 min remote / 1–3 h on-site |
| **Typical cost** | $0 remote / $100–$400 linkage repair / $500–$1,200 actuator |
| **Energy impact** | No site percentage is claimed for a single finding. EEM-06 (0–7% site) and EEM-23 (3–11% electricity) are population estimates for economizer-fault/control corrections, not predictions for one unit. Cowan (2004) found at least one fault on 54% of the packaged RTU economizers surveyed (an RTU study population); in that survey disconnected linkages were the most frequent mode found. Estimate energy on site from metered/command-validated flows and temperatures per the applicable card. |

Adapted from HVAC FDD Reference v1.0, Remediation Playbooks (pp. 156–157).

## Step 1 — Verify the fault

1. Wait for favorable conditions (outdoor air cooler than return air and above
   the low-limit cutoff). Is the OA damper stuck at minimum? Is mechanical
   cooling active (cooling valve open or compressor running)? Both true =
   confirmed waste. AHU-0017 needs outdoor air more than 6 °C (10.8 °F) below
   return air, the default `delta_min`. AHU-0034 looks for the opposite, a damper
   left open in hot weather: it needs outdoor air more than 6 °C above return air.
   Closer than that neither rule judges: `yTempDeltaOk` and `yFault` are false.
2. Compare the OAT sensor to a nearby weather station — a sensor reading high
   can lock out the economizer. PNNL-27338 AIRCx computes outdoor air fraction
   OAF = (MAT − RAT)/(OAT − RAT), reliable only when |OAT − RAT| > 5 °F.
3. Check both failure modes: (1) economizer not activating when favorable, and
   (2) economizer staying open when OAT is above the lockout — the second
   brings in excess hot outdoor air.

## Step 2 — Remote fix

1. Check the economizer enable/disable flag in the BAS; enable if off.
2. Check the high-limit setpoint. Fixed dry-bulb: compare the unit's limit with
   the one that the site's energy code, in the edition that applies, gives for this
   site, and correct the unit if they differ. RTU-0004 needs the limit the unit
   really uses: after a change, enter the new limit in `econ_lockout_temp` and that
   value plus 1 °C in `econ_relock_temp`. If the unit also locks out on enthalpy or
   on the difference to return air, follow the gate in RTU-0004's preconditions.
   Differential: free cooling should enable whenever OA is cooler than RA.
3. Remove seasonal lockouts blocking free cooling during mild weather.
4. If the OAT sensor has drifted, apply a calibration offset as a temporary
   fix.
5. RTUs with integrated economizers: verify DX staging allows the economizer
   to run with and without mechanical cooling — non-integrated operation loses
   significant free-cooling opportunity.

## Step 3 — On-site service

1. Manually command the OA damper to 100% and watch it physically move.
2. If it doesn't move: check actuator power/air supply; check the linkage —
   in Cowan's (2004) survey of RTU economizers, disconnected rod ends were the
   most frequent failure mode found (rod-end pop-off, bent crank arm, stripped
   set screw, broken plastic clip); that ranking is that survey's RTU
   population, not a general fleet law. Replace linkage components ($50–$150).
3. If the actuator has failed, replace it ($300–$800).
4. RTUs: verify barometric relief / power exhaust works — inadequate relief
   creates positive pressure that prevents the damper opening fully.
5. Inspect damper blade seals — worn seals cause excess outdoor air when
   commanded closed (RTU-0005).

## Step 4 — Confirm resolution

1. Wait for the next favorable free-cooling period.
2. Verify the OA damper modulates between minimum and 100% as conditions
   change, and mechanical cooling drops during favorable periods.
3. The fault should clear within 24 hours. For AHU-0017 and AHU-0034, count a
   clear result only after `yTempDeltaOk` has been true for the whole
   `alarm_delay` (30 min) in the weather that rule needs (step 1): a false
   `yFault` at a small temperature difference says nothing about the repair.
4. Multi-RTU sites: survey sibling units on the same roof; no proportion of
   affected siblings is assumed.

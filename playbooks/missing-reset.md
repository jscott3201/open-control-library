# Playbook: Missing Reset Strategy (SAT / DSP)

| | |
|---|---|
| **Applies to** | AHU-0019 (SAT setpoint too low), AHU-0023 (SAT reset), AHU-0024 (DSP reset), AHU-0031 (excess static pressure), AHU-0035 (SAT too high for zone population), AHU-0036 (DSP too low for zone population), CHW-0002 (CHWST reset), CHW-0003 (CHW DP reset), HW-0006 (HW DP reset), HW-0008 (HWS temperature reset), CLU-02 |
| **Fix complexity** | Remote fix (90%) · Controller upgrade (10%) |
| **Typical time** | 1–4 h remote (sequence programming) |
| **Typical cost** | $0 remote / $2,000–$5,000 if controller upgrade needed |
| **Energy impact** | AHU scope only: EEM-05 (SAT reset) 1–4.4% site energy, 2.5% national median; EEM-12 (DSP reset) 1–3% site energy. Combined, absent in 74% of the buildings in the PNNL 151-building study. For CHW-0002 and CHW-0003 the reference gives 0.5–2% of site energy each, for the whole measure (EEM-11, EEM-10). No percentage is claimed for the HW-0006/HW-0008 plant-side additions, and no pressure-setpoint change converts to an energy saving by a cube law (see Step 4 "Confirm resolution"). |

Adapted from HVAC FDD Reference v1.0, Remediation Playbooks (pp. 154–156).
The reference covers AHUs. The library also uses this guide for CHW-0002,
CHW-0003, HW-0006 and HW-0008. AHU-0035 and AHU-0036 both bind it directly;
only AHU-0035 is a member of CLU-02.

## Step 1 — Verify the fault

**A flat day can also be a working reset, so check that first.**

- SAT (AHU-0023): compare the day's outdoor temperatures with the two outdoor
  limits of the reset. On a day wholly at or above the upper limit, the setpoint
  rests at its lowest value. On a day wholly at or below the lower limit, without
  cooling requests, it rests at its highest.
- DSP (AHU-0024): the setpoint rests at its minimum while few zones ask for
  pressure, and at its maximum while many do. Check that minimum too. A lower limit left
  at the old fixed setpoint keeps the setpoint flat, and that is a fault: lower the limit
  to what the zones need (Step 2 "Remote fix", item 3 "If no DSP reset exists").
- Chilled water (CHW-0002): plot the setpoint against the cooling output, or against the
  signal that the reset follows. Any other motor current misleads: it moves with the condenser
  water temperature while the load is even.

If that explains the day and the limits are right, the verdict shows no fault. Judge the
reset on a day that should move the setpoint.

**For AHU-0031, check that the fan follows its setpoint before you change the setpoint.**
Compare the duct pressure with its setpoint. If it is no more than 25 Pa or 10% above,
whichever is more, the fan follows: go on with the steps below. If it is higher, read the
speed at the drive itself, because a frozen feedback point looks the same. Use percent of
full speed for the speed, the command and the minimum.

- Check in this order:
  1. **The fan is at its minimum speed:** it cannot go lower, and a lower setpoint changes
     nothing. The minimum of the drive can be above the one in the controller: a speed of 30%
     at a command of 20% is then not a drive in hand. A heating or cooling stage can also
     hold the speed up. Check whether the minimum is higher than the fan, its motor and the
     stage need.
  2. **Speed above the command, or 0% while the fan runs:** the drive is in hand, or the fan
     runs on its bypass. Find out why, then put it back in automatic.
  3. **Speed equal to the command, both above minimum:** the pressure loop was left in manual
     or its output is overridden. Release it.

Then wait until the pressure is back at its setpoint, and judge the setpoint again.

1. Read AHU-0023's completed-day verdict. It accumulates the fan-proven
   SAT setpoint over one local day (at least 10
   accepted 300 s samples) and, at midnight, reports that day flat if
   MAX(sat_stpt) − MIN(sat_stpt) ≤ 2 °F (10/9 K; equality counts as flat).
   A setpoint that varies without correlating to zone demand means
   misconfigured reset logic. A 7-day plot is still a useful human check,
   but it is not the detector's interval, and there is no weather/OAT gate.
2. Read AHU-0024's completed-day verdict the same way: the day is flat if
   MAX(dsp_stpt) − MIN(dsp_stpt) < 0.25 in. w.g. (stored as 62.2722275 Pa at
   the adopted 249.08891 Pa/in. convention; equality is not flat). Damper
   position is operator context, not a gate on the verdict: a flat setpoint
   with dampers well below 100% is typical of a missing reset, but a working
   reset that rests at its minimum looks the same (see above).
   The day verdict stands on the setpoint range alone. Good operation: most
   zone dampers 50–75% open; bad: all near 100% or all near 0%. A setpoint
   that a working reset holds up or keeps moving, while all dampers read low, can
   come from one box that asks for pressure again and again (a rogue zone). Look
   for it in the requests. First check that the damper of every served zone is
   read, then look for a stuck damper, whose command is high while its feedback
   reads low. AHU-0023 is
   the CLU-02 trigger in the cluster manifest and AHU-0024 a member; both
   detectors also bind this guide directly.
3. Check whether zone-level demand requests reach the AHU controller — if no
   requests arrive, the issue is at the zone level or the comms path.
4. For a plant, trend the active setpoint against the driver in the commissioned
   sequence. For HW-0006/HW-0008, see [hydronic DP and HWS reset](hydronic-dp-hws-reset.md);
   [hot-water plant faults](hot-water-plant-faults.md) covers the wider investigation.
5. If the setpoint responds but SAT does not track it, use
   [SAT tracking and tuning](sat-tracking-tuning.md). If the coil command is
   saturated, use the [coil capacity checks](coil-capacity.md).

## Step 2 — Remote fix

1. If the reset sequence exists but is disabled: re-enable it; verify all VAV
   boxes send requests to the correct air handler.
2. If no SAT reset exists, program the one in ASHRAE Guideline 36-2021 §5.16.2.2
   (as in addenda s and z). Two things move the setpoint. Outdoor air: it is the
   lowest cooling SAT in hot weather and rises to an upper limit in cool weather.
   Demand: trim-and-respond moves that upper limit. Start it at the highest cooling
   SAT; every 2 minutes, raise it 0.1 °C (0.2 °F), or lower it 0.2 °C (0.3 °F) for
   each cooling request above the ignored ones, at most 0.6 °C (1.0 °F) at a time.
   The site sets the lowest and the highest cooling SAT (36-2018 §3.1.4.1): the
   lowest no lower than the coil's design leaving temperature, the highest typically
   18 °C (65 °F), or 16 °C (60 °F) and less in humid climates.
3. If no DSP reset exists, program trim-and-respond as in Guideline 36-2021
   §5.16.1.2 (as in addendum s): start at 120 Pa (0.5 in. w.g.); every 2 minutes,
   lower it 12 Pa (0.05 in.), or raise it 15 Pa (0.06 in.) for each static pressure
   request above the ignored ones, at most 32 Pa (0.13 in.) at a time. Keep it
   between 25 Pa (0.1 in.) and the duct's design maximum static pressure.
4. If trim-and-respond is active but ineffective, check the 2-minute step, the
   request thresholds at the VAV boxes and the number of ignored requests. Addendum
   s starts that number at 10% of the zones served, and at zero for critical zones.
   All these values are the guideline's starting points, to be tuned on site. The
   respond step need not be larger than the trim step: since addendum b to 36-2018,
   a step does one or the other, never both.
5. High-SAT heuristics (PNNL-27338): >60% of zone dampers above 90% open → SAT
   too high, lower it; >25% of zones with reheat valves above 10%, and an
   average reheat command above 50% → SAT too low. The share of zones is what
   AHU-0019 and AHU-0035 read as `zone_reheat_fraction`; the average is a second
   quantity, which neither rule reads. Boxes without a reheat coil count in that
   share as not reheating. When half of the boxes or more have none, AHU-0019
   cannot alarm: compare the boxes that have a coil by hand.

## Step 3 — On-site service (rarely needed)

1. If the AHU controller doesn't support trim-and-respond logic, upgrade the
   controller ($2,000–$5,000 including labor) — uncommon outside legacy
   pneumatic or first-generation digital controls.
2. Verify zone controllers communicate with the AHU controller; check trunk
   cabling, repeaters, protocol converters (e.g. MSTP-to-IP routers).

## Step 4 — Confirm resolution

1. Monitor setpoints after programming; a 7-day trend remains a good human
   confirmation that reset is modulating.
2. SAT setpoint should modulate up during low demand, down during high demand;
   DSP setpoint should decrease when zone dampers are mostly closed.
3. For AHU-0023/AHU-0024, check the first completed local day after repair
   with at least ten accepted samples and enough demand variation to exercise
   the reset. A SAT range above its limit or a pressure range at or above its
   limit is a valid clear on the close tick. A day with too few accepted
   samples reports NO_EVAL.
4. Population estimates (AHU only): ~2.5% of site energy from SAT reset alone
   (PNNL national median, EEM-05); EEM-12's 1–3% for DSP reset. The "20%
   reduction yields ~49%" figure is a fan-*speed* affinity illustration
   (0.8³ = 0.512) along a fixed system curve at homologous operating points
   with a site-calibrated fan model — not a pressure-setpoint conversion, and
   not valid across the damper/resistance/staging changes a reset itself
   makes. Preferred for AHU-0024/AHU-0031, CHW-0003 and HW-0006: matched measured
   kW before/after at comparable conditions. No percentage is claimed for
   HW-0006/HW-0008.

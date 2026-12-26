# Playbook: Stuck or Failed Actuator

| | |
|---|---|
| **Applies to** | AHU-0014 (inactive cooling coil temperature drop), AHU-0015 (inactive heating coil temperature rise), AHU-0020 (stuck or failed actuator), SYS-0001 (CHW flow with no cooling demand), SYS-0002 (HW flow with no heating demand), VAV-0004, VAV-0007 |
| **Fix complexity** | On-site service required |
| **Typical time** | 1–4 h on-site |
| **Typical cost** | $200–$1,200 (actuator + labor) |
| **Energy impact** | Population estimates for the underlying corrections, retained only with that scope: simultaneous heating/cooling 10–30% of AHU thermal, economizer correction 0–7% of site, leaking-valve correction (EEM-03) 0.5–5% of site in cold climates. AHU-0014/AHU-0015 detect a temperature signature at a coil commanded shut; they do not by themselves confirm a stuck actuator or a leaking valve, and no percentage above is a prediction for one finding. |

Adapted from HVAC FDD Reference v1.0, Remediation Playbooks (pp. 159–160).

## Step 1 — Verify the fault

1. Plot the command signal vs. position feedback over 24 hours; confirm a
   persistent gap of more than 10% for more than 30 minutes.
2. From the BAS, manually command the actuator through its full range (0% →
   100% → back). If feedback tracks the command, it was likely a temporary
   glitch — monitor for recurrence. If feedback stays flat regardless of
   command, the actuator or linkage has failed.
3. Check for downstream faults this actuator causes: a heating valve stuck open →
   temperature rise across a coil commanded shut (AHU-0015); a cooling valve stuck
   open → temperature drop across it (AHU-0014). These two see it only while the
   other coil is idle or with sensors around that coil. Otherwise stroke the valve
   and watch the coil's leaving temperature. An OA damper stuck open → too much
   outdoor air (AHU-0021, and AHU-0030 while the unit heats); one stuck shut → mixed
   air that stays at the return temperature with the damper commanded to 100%
   (AHU-0010); a coil valve that will not travel → saturated SAT miss
   (AHU-0007/AHU-0013 in [coil-capacity](coil-capacity.md)) or a modulating loop
   that sticks and jumps (AHU-0033 in
   [sat-tracking-tuning](sat-tracking-tuning.md)); a plant valve held open → flow
   with no demand (SYS-0001/SYS-0002, bound here directly); a terminal damper that
   will not track → VAV-0004/VAV-0007, also bound here directly. AHU-0016, AHU-0017
   and AHU-0025 read commands, so a stuck device does not raise them by itself and
   their silence does not clear it. Command evidence alone never proves this guide's
   finding: observe travel, linkage, or feedback.

## Step 2 — Remote check (limited options)

1. Release any manual overrides on the command point.
2. Check whether BAS auto-tuning or demand-limiting features are restricting
   the command range.
3. Pneumatic actuators: check the pneumatic transducer output against the
   command signal.
4. Check the controller's alarm/fault log — some DDC controllers log
   communication errors or actuator timeout events that pinpoint the failure.

## Step 3 — On-site service

1. At the actuator, check in order: (1) is the linkage still connected —
   disconnected linkages are the most common cause; (2) is the actuator
   receiving its control signal (voltage / air pressure at the actuator);
   (3) manually stroke the valve or damper — does it move freely?
2. Disconnected linkage: reconnect and tighten ($0–$50).
3. No signal at the actuator: trace wiring back to the controller; check
   fuses and breakers.
4. Signal present but no motion: replace the actuator — small valve actuators
   $200–$600, large damper actuators $300–$800, multi-section damper banks
   $500–$1,200.
5. Valve body seized from corrosion or debris: replace the valve
   ($500–$2,000).
6. Normally-open heating coil valves: verify the actuator has a spring
   return — without it, any power or signal loss opens the valve and creates
   simultaneous heating and cooling.

## Step 4 — Confirm resolution

1. After repair, command the actuator through its full range from the BAS;
   verify position feedback tracks within 5%.
2. The fault should clear immediately.
3. If this actuator was causing simultaneous H&C or economizer failure, check
   all downstream fault codes within 24 hours — they should resolve too.

## Related guides

- [coil-capacity](coil-capacity.md) — when the stuck valve is why a coil saturates.
- [sat-tracking-tuning](sat-tracking-tuning.md) — stiction below saturation.
- [coil-valve-baseline-maintenance](coil-valve-baseline-maintenance.md) — travel proven, authority lost.
- [simultaneous-hc](simultaneous-hc.md) — the heating/cooling conflict a stuck valve creates.

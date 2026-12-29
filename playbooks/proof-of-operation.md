# Playbook: Proof-of-Operation Failure

| | |
|---|---|
| **Applies to** | AHU-0040 (supply fan fails to start), AHU-0041 (supply fan runs without a command), PMP-0003 (pump), HW-0009 (boiler), ERV-0004 (active recovery device), FCU-0008 (FCU fan fails to start), FCU-0009 (FCU fan runs without a command), FPB-0007 (terminal fan fails to start), FPB-0008 (terminal fan runs without a command), RTU-0010 (supply fan), HP-0007 (compressor), TOWER-0007 (tower fan fails to start), TOWER-0008 (tower fan runs without a command) |
| **Fix complexity** | Remote (40%) · On-site (60%) |
| **Typical time** | 5–15 min remote; 30 min–2 h on-site |
| **Typical cost** | $0 remote / $100–$800 on-site (belt, contactor, overload reset; motor or drive repairs run higher) |
| **Energy impact** | Direction-dependent: fail-to-start costs delivery, not energy; unexpected-run wastes power (for a tower fan the measured energy is an upper bound, because some of the heat it rejects may still be useful) — a 10 kW pump left in HAND over a weekend is ~640 kWh nobody asked for. A fan in HAND at the starter runs at full speed. Along a fixed system curve fan power goes with the cube of speed, so by that estimate it draws about twice what it draws at 80% |

**Library-authored playbook** for the proof-of-operation family: command
versus status, in both directions: a device that is commanded on and not proven,
and a device that is proven on and not commanded. The fan rules of air handlers,
fan coil units, fan powered boxes and cooling towers have one rule for each
direction: AHU-0040, FCU-0008, FPB-0007 and TOWER-0007 for a fan that does not
start, AHU-0041, FCU-0009, FPB-0008 and TOWER-0008 for a fan that runs without a
command. The other rules here have one `yFault` for both and name the direction in
`yFailToStart` and `yUnexpectedRun`.
Grounded in ASHRAE Guideline
36's proof definition (36-2018 §5.1.6) and its alarm instances, paraphrased:
fans in 36-2021 addendum u (§5.16.13.2), pumps and tower fans in 36-2018
addenda x (§5.20.17.6) and y (§5.21.10.5), boiler prove in addendum y (§5.21.3).

## Step 1 — Verify the fault

1. Confirm mode, schedule, maintenance/test state, and point scope before
   touching equipment. Compare the final device command with independent proof;
   inspect interlocks and OEM alarms before assuming a mechanical failure.
2. Identify the status device — the diagnosis depends on it. A
   **current switch** proves the motor draws amps (a broken belt can still
   read ON); a **DP or flow switch** proves air/water actually moves; a
   **VFD status word** proves only what the drive believes; an **aux
   contact** proves the starter closed and nothing downstream.
3. For a device that does not start (`yFailToStart`, AHU-0040, FCU-0008,
   FPB-0007, TOWER-0007): confirm the command is actually reaching the
   equipment — read the BAS output at the controller, then the terminal.
   Check the HOA/HOA-equivalent switch position, the overload/reset flag,
   the drive's local/remote mode and fault code, and the disconnect.
4. For a device that runs without a command (`yUnexpectedRun`, AHU-0041,
   FCU-0009, FPB-0008, TOWER-0008): look for HAND at the starter or drive, a local
   override, or a welded contactor. A qualified person must apply lockout/tagout
   and verify absence of hazardous energy before opening panels or approaching
   belts, fans, capacitors, contactors, or compressors.
5. Boilers (HW-0009, bound here and in [hot-water-plant-faults](hot-water-plant-faults.md)): a failed prove usually means the burner-management
   system locked out — that is the BMS doing its safety job. Read the
   lockout code at the boiler. **Never bypass or repeatedly reset a
   safety lockout to clear an FDD alarm**; repeated lockout-retry cycles
   also surface as short-cycling (HW-0001).
6. Active recovery (ERV-0004): identify the technology before interpreting
   proof. Wheel speed/rotation can prove the media; motor current alone cannot
   prove a belt. Runaround-loop pump proof has the same current/flow distinction
   as PMP-0003. Passive plate cores have no proof rule.
7. Cooling tower fans: a vibration switch or an OEM interlock can hold the fan off.
   Never reset or bypass one only to clear this alarm. A commanded fan can start
   without warning, and draft can turn an idle one: a qualified person locks out the
   drive and secures the fan against turning before anyone enters the fan stack or
   touches the drive. Branch A of
   [cooling-tower-performance](cooling-tower-performance.md) has the other checks, and
   says when to compare with TOWER-0003.
8. FCU/FPB/RTU fans: inspect subtype sequence, condensate, freeze, smoke,
   purge, post-heat, and local ownership before mechanical work. Heat pumps:
   inspect defrost, pump-down,
   pressure/oil/electrical lockouts, inverter state, and matched compressor
   scope. Never bypass a safety to make command and proof agree.

## Step 2 — Remote fix

1. Release BAS/software overrides on the command point; confirm the
   output actually changes state at the controller.
2. Reset a tripped overload or OEM lockout only when a qualified person, the
   manufacturer procedure, and site policy explicitly allow one reset. Record
   the code first; a repeated trip requires service, not another reset.
3. If the status point is derived (VFD word, current threshold), sanity
   check its configuration — a current-switch threshold set above the
   motor's actual draw reports a running fan as off forever.

## Step 3 — On-site service

Only qualified personnel following site LOTO and OEM procedures may open
electrical/refrigerant compartments or service rotating equipment. Refrigerant
work and forced compressor cycles require the appropriate licensed technician.

1. HOA in HAND: return to AUTO and find out why someone put it there —
   HAND is usually a workaround for a control problem this library has a
   rule for.
2. Broken or slipping belt, failed coupling: replace; check sheave
   alignment and tension. A current switch that kept reporting ON while
   the belt was broken should be replaced with a DP switch on rebuild.
3. Welded contactor or failed starter: replace the contactor; check coil
   voltage and cycling rate (chronic short-cycling welds contacts — see
   the equipment's short-cycling rule).
4. Drive faults: record the fault history before clearing; recurring
   drive faults are a power-quality or motor problem, not a reset ritual.
5. Boiler lockouts: service per the burner-management manual — flame
   sensor, pilot assembly, fuel train. FDD's job here ends at reporting
   availability; the fix belongs to a qualified burner technician.

## Step 4 — Confirm resolution

1. When the OEM procedure and operating conditions permit, coordinate a safe
   stop→start→stop cycle from the final command and watch both directions prove
   within the times on the rule's card. Never force past smoke, freeze, condensate,
   vibration, high/low-pressure, oil, electrical, or burner safeties.
2. The alarm, and the direction flag where the rule has one, should clear
   immediately on agreement; the fault should not reassert across at least one scheduled
   occupied/unoccupied transition.
3. If the same equipment reappears here monthly, the root cause is
   upstream: sizing, power quality, or an operator working around a
   control defect with the HOA switch.

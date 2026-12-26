---
schema: ocl/card/v1
kind: fault
derived_from: null
id: VFD-0005
name: VFD not in remote automatic control
equipment: vfd
status: verified
phase: 2
method: rule
severity: 2
category: EXCESS_CONSUMPTION
confidence: HIGH
estimation_method: QUALITATIVE_ONLY
source:
  - "PNNL Variable Speed Drives O&M Best Practice — BAS-connected drive operation and the consequence that active bypass supplies full voltage to the motor"
  - "Library-authored operating-mode watchdog distinguishing final enable, verified remote-auto authority, and confirmed active bypass"
  - "Brick 1.4.4 VFD_Enable_Command and Manual_Auto_Status; ASHRAE 223 artifact 1.0.0-ppr.2.1 binary command/operating-mode property patterns (see points/vfd.points.json)"
g36: null
clusters: []
suppresses: [VFD-0001, VFD-0002, VFD-0003, VFD-0004]
suppressed_by: []
related: [VFD-0001, PMP-0006]
playbooks: [vfd-pump-faults]
operating_states: "final drive enable commanded while remote automatic control is expected"
preconditions: "Remote BAS automatic operation must be expected for this exact interval. Exclude approved maintenance or emergency bypass, fire/smoke operation, commissioning, functional tests, manual tuning, and authorized local operation. vfd_enable_cmd must be the final drive-level request downstream of normal schedule and interlocks; a system enable several sequence layers upstream is insufficient. vfd_auto_status must prove the commissioned source/authority is remote BAS auto, not merely local PID auto, keypad auto, enabled, ready, or remotely on. vfd_bypass_status must prove the active motor power path, not bypass availability, readiness, or command. Unknown multi-state values and stale telemetry are NO_EVAL, not false. Suppression and evaluation must be scoped to the same drive instance."
points:
  - VFD_Enable_Command
  - Manual_Auto_Status
  - Bypass_Status
outputs:
  - name: yFault
    description: True after an enabled drive remains not-remote-auto or actively bypassed for mode_settle_time
  - name: yNotAuto
    description: Immediate enable-gated diagnostic; true while the final enable is on and verified remote-auto status is false
  - name: yBypass
    description: Immediate enable-gated diagnostic; true while the final enable is on and active bypass is proven
params:
  mode_settle_time:
    default: 300.0
    unit: s
    description: "ADOPTED_TUNABLE: continuous enabled nonautomatic/bypass state required before alarm (5 min). No PNNL or manufacturer-universal default is claimed."
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: VFD-driven equipment and any process reset sequence the bypass/local mode defeats
  savings_range: Context-dependent; active bypass may run a motor at full line frequency while local mode can hold an unintended fixed command
  climate_sensitivity: neutral
  runtime_estimation: "Qualitative only. The booleans identify mode duration but not motor power, speed, load, or whether approved emergency operation was necessary."
emissions:
  scope: "2"
  method: QUALITATIVE_EMISSIONS
verified:
  content_id: "oce:canon1:bb88ad3d06673e860a39d6e44c1ab8cbecfbea70f58a57d9a3248befc8471960"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:942f5f1614df0f79ccc26f13e7a162ef"
  mutants: { caught: 2, total: 2 }
---

## Description

The BAS expects to regulate a running motor, but the drive is not accepting that
authority or the motor has been transferred around the drive. Either state can
defeat pressure/temperature reset, force an unintended fixed or full-line speed,
and make otherwise useful command, saturation, and hunting diagnostics
meaningless. The finding is operational rather than electrical: it says where
control authority is, not why the operator or drive put it there.

## Detection Logic

```text
not_auto = NOT vfd_auto_status

yNotAuto = vfd_enable_cmd AND not_auto
yBypass  = vfd_enable_cmd AND vfd_bypass_status
yFault   = TrueDelay(yNotAuto OR yBypass, mode_settle_time)
```

The CXF uses an equivalent factored candidate, `vfd_enable_cmd AND (not_auto OR
vfd_bypass_status)`, so the final enable has one meaning throughout.

Block graph (`graph.cxf.jsonld`):

![VFD-0005 block graph](diagram.svg)

The direction outputs are immediate and enable-gated; they normally precede the
fault by five minutes. A direct handoff from local mode to bypass does not reset
the timer because the candidate OR never becomes false. Clearing enable or the
last active mode branch drops every applicable output immediately.

## Possible Diagnoses

1. HOA/keypad selector left in hand/local after service.
2. Drive command source configured for keypad, terminals, fieldbus, or internal
   PID instead of the commissioned BAS source.
3. Active bypass contactor or integrated bypass mode left engaged.
4. BAS mode mapping inverted or bound to an availability/command point rather
   than authoritative status.
5. Normal emergency, fire/smoke, commissioning, or maintenance operation that
   the host failed to exclude.

## Energy Impact

EXCESS_CONSUMPTION, HIGH confidence in the state when direct commissioned
telemetry is present, QUALITATIVE_ONLY for magnitude. Bypass commonly applies
full line voltage and local mode may defeat resets, but neither Boolean reports
motor kW or load. Downgrade confidence or report NO_EVAL when the point binding
cannot prove control authority and active power path.

## Emissions Impact

Scope 2, qualitative. Any additional runtime or speed becomes purchased motor
electricity. Use metered drive/motor energy during the verified state to size
emissions; do not infer full-load kW from bypass alone.

## Deviations

- **This is a library-authored watchdog.** PNNL supports BAS drive monitoring
  and documents bypass consequences but publishes neither this Boolean equation
  nor a universal five-minute delay.
- **Automatic is not synonymous with remote BAS authority.** Brick's exact
  `Manual_Auto_Status` class does not distinguish local automatic control from
  remote BAS control, so `vfd_auto_status` remains provisional and deployment
  must verify the value mapping.
- **Brick has no exact bypass-status class in 1.4.4.** `Bypass_Command` is not
  used because a request is not active-path proof. The point is provisional and
  may be backed by authoritative drive mode or bypass-contactor telemetry.
- **Diagnostics are enable-gated.** Both flags are false while disabled; that
  means not applicable, not proof of healthy auto mode or an open bypass path.
- **One shared delay follows the OR.** A local-to-bypass handoff without a clean
  automatic tick preserves accumulated time. That is intentional because
  remote authority never returned.
- **Approved operation is host-gated.** Maintenance/emergency bypass has the
  same raw signature and the vectors pin that it alarms unless the host reports
  NO_EVAL.
- **Suppression covers the other four same-drive rules.** They share no input with
  this rule. They share a premise that it reads directly: the drive follows its
  remote command. Raw mode gates should apply immediately rather than waiting for
  this rule's delayed `yFault`.
- **VFD-0001 compares the command with the speed feedback**, and in bypass or
  local control the drive does not follow that command. With bypass on, a 60%
  command and a speed of 0, this rule alarms at 5 minutes and VFD-0001 at 10,
  pointing at an internal drive fault.
- **VFD-0002, VFD-0003 and VFD-0004 read the speed feedback as the output of the
  automatic loop**: pinned at its minimum, pinned at its maximum, or hunting.
  Without remote authority, that speed is not the loop's.
- `persist.delayOnInit = true`, so a drive already in local/bypass at engine
  start waits the full configured settle time.
- No replay validation is claimed: the harness exposes no real auto-authority
  or bypass-path telemetry, and neither may be synthesized from speed.

## Notes

Check this rule before tuning or chasing capacity. If `yNotAuto` is true, confirm
the selector position and configured command source; if `yBypass` is true,
confirm the contactor/power path and why it transferred. VFD-0001 is silent
meanwhile, so a drive fault that caused the transfer has to be found at the
drive. While this rule is active, it suppresses VFD-0001. In an approved bypass
this rule is NO_EVAL and suppresses nothing, and VFD-0001 is quiet by its own
precondition that the drive accepts remote automatic control. Restore authority
only through the site's approved sequence and safety procedure. Once the mode
finding is resolved, VFD-0001 through VFD-0004 become interpretable again.

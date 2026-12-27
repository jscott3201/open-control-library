---
schema: ocl/card/v1
kind: fault
derived_from: null
id: CHW-0007
name: Chilled-water supply temperature tracking failure
equipment: chw
status: verified
phase: 2
method: rule
severity: 3
category: COMFORT_ENERGY
confidence: MEDIUM
estimation_method: QUALITATIVE_ONLY
source:
  - "PNNL-29078, Building Re-Tuning Training Guide: Central Utility Plant Heating and Cooling Control Guide, PDF pp.91 and 96 (§10) — the plant maintains a chilled-water supply target and should trend supply temperature during operation"
  - "EPA Facilities Manual, Volume 2, ch.9 Table 9-2 — chiller BAS monitoring includes leaving-water setpoint, start/stop, failure, and chilled-water temperature above setpoint"
  - "Library-authored executable adaptation of AHU-0033's strict mirrored tracking-error topology; no source publishes the shipped 1 K / 20% / 900 s combination as portable"
g36: null
clusters: []
suppresses: []
suppressed_by: []
related: [CHW-0001, CHW-0002, CHW-0005, CHW-0006, CHW-0008, CHW-0009]
playbooks: [chiller-efficiency]
operating_states: "normal automatic chiller operation after startup, with the individual machine proven running and loaded above minimum_load"
preconditions: "chwst and chwst_sp must describe the same controllable leaving-water target. Prefer this chiller's evaporator outlet temperature and the final active setpoint used by its controller. A common-header measurement/setpoint is acceptable only when the deployment proves the staged machine(s) truly control that same mixed-header target; it is not interchangeable with an individual barrel outlet by assumption. chiller_status and chiller_load must belong to the same machine, not a fleet OR/max. chiller_load must be the cooling output. Motor current reads high at low load, so the floor opens too early, and a healthy machine that cannot unload further drives the water below its setpoint there. With motor current, or with a part load from the controller that the site has not checked, the site takes the value that the signal it feeds shows while this machine runs at its lowest output, over all condenser water temperatures at which it runs. minimum_load goes above the highest of these values, and never below 20%. As a rule that is the value at the warmest water. Tables often give the lowest output only with cold water, where the current is lower. Without a value at the warmest water the verdict is NO_EVAL. With the cooling output too, a machine whose lowest output is above 20% needs minimum_load above that output. Where the load is the cooling output and the site does not know the lowest output, only a too-cold alarm is NO_EVAL: yFault does not count while yTooCold is true, so a host that reads only yFault has to read yTooCold too. A too-warm alarm and a quiet result count. A chiller that really runs too cold is then not reported, until the site enters its lowest output. The maker's data has it (Deviations). Flow and minimum-flow permissives must be established. Exclude startup pull-down, setpoint/reset ramps, staging transfers, pump/valve transients, ice-making, and manufacturer current/lift/surge/freeze/demand limits. Temperature points must be healthy, fresh, aligned, and in degC. yLoadOk is numerical evaluability only: false means NO_EVAL; true does not prove any of the host obligations. A stopped chiller is also NO_EVAL even though yLoadOk can remain true."
points:
  - Leaving_Chilled_Water_Temperature_Sensor
  - Leaving_Chilled_Water_Temperature_Setpoint
  - Run_Status
  - Chiller_Load_Sensor
outputs:
  - name: yFault
    description: True while a running, meaningfully loaded chiller has remained outside either side of the active CHWST band for sustained_duration
  - name: yTooWarm
    description: Diagnostic direction flag — true when the chiller is running, yLoadOk is true and leaving-water temperature is more than tracking_error above setpoint
  - name: yTooCold
    description: Diagnostic direction flag — true when the chiller is running, yLoadOk is true and leaving-water temperature is more than tracking_error below setpoint
  - name: yLoadOk
    description: Evaluability flag — true only when chiller_load is strictly above minimum_load; false means NO_EVAL
params:
  tracking_error:
    default: 1.0
    unit: K
    description: "Symmetric leaving-water tracking allowance. ADOPTED_TUNABLE: commission above combined sensor uncertainty and the settled control deadband; equality is clear."
    cxf: [warm.t, cold.t]
  minimum_load:
    default: 20.0
    unit: "%"
    description: "Per-machine load floor. ADOPTED_TUNABLE: excludes low-load cycling and unloading behavior; equality is not evaluable. It must lie above what chiller_load shows at this machine's lowest output (preconditions)."
    cxf: loadOk.t
  sustained_duration:
    default: 900.0
    unit: s
    description: "Continuous out-of-band duration. LIBRARY_PRECEDENT informed by hydronic/SAT tracking timescales; verify against this plant's pull-down, reset, and staging dynamics."
    cxf: persist.delayTime
energy_impact:
  affected_subsystem: Chiller compressor, chilled-water plant, and air-side cooling delivery
  savings_range: "Site-dependent; overcooling increases lift while undercooling can increase pump/fan demand and compromise comfort or humidity control"
  climate_sensitivity: cooling-dominant
  runtime_estimation: "QUALITATIVE_ONLY. Error-hours do not determine excess kW without load, lift, flow, air-side response, and an efficiency baseline"
emissions:
  scope: "2"
  method: QUALITATIVE_EMISSIONS
validation:
  - kind: simulation_fpr
    harness: simharness/v1
    date: 2026-08-20
    fleet: "EnergyPlus 25.1 OfficeLarge STD2019 Denver, July week, two individual parallel chillers, plant mode at 60 s"
    scenarios: 2
    failures: 0
    notes: "single RunPeriod with timeline/cadence validation; strictly positive per-machine electricity is the run-status proxy, PLR is per-machine load, and direct evaporator outlet temperature is compared with the shared target. Expectations begin 1800 s after the same machine runs above 20%; January had no evaluable window and is not counted"
verified:
  content_id: "oce:canon1:9e66bab027e5094ae00a73eca1278e4216444fd39b5675d522d7ccdd18f124ac"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:3374e3807c58723bcb80fbb26aea6c50"
  mutants: { caught: 4, total: 4 }
---

## Description

This rule reports a chiller or genuinely representative plant leaving-water
temperature that cannot hold its active target under meaningful load. A warm
direction can mean insufficient capacity, lost flow, fouling, refrigerant or
sensor trouble, or a current/lift limit. A cold direction can mean aggressive
staging, a misapplied setpoint, or a control loop driving below target. The
direction narrows investigation; it does not identify the failed component.

## Detection Logic

```
error          = chwst - chwst_sp
load_ok        = chiller_load > minimum_load
running_loaded = chiller_status AND load_ok
warm           = error > tracking_error
cold           = -error > tracking_error

yLoadOk  = load_ok
yTooWarm = running_loaded AND warm
yTooCold = running_loaded AND cold
yFault   = running_loaded AND (warm OR cold), sustained for sustained_duration
```

![CHW-0007 block graph](diagram.svg)

Both directional comparisons are strict. The diagnostic flags are gated by
machine status and load but are not persistence outputs. The single
`TrueDelay(delayOnInit=true)` follows their OR, so a sampled direct handoff from
too warm to too cold preserves timing: the machine never re-entered its band.
Any in-band, stopped, or low-load tick resets the timer, and recovery clears
immediately.

## Possible Diagnoses

1. Insufficient evaporator flow, closed isolation valve, or failed pump proof
2. Fouled evaporator tubes or low refrigerant charge
3. Compressor current, demand, surge, lift, or freeze-limit operation
4. Incorrect staging or a machine too small for the present load
5. Leaving-water sensor bias, stale value, or machine/header misbinding
6. Active setpoint not delivered to the chiller controller
7. Over-responsive local control, bad tuning, or unexcluded setpoint reset
8. Intentional ice-making or other non-comfort operating mode not host-gated

## Energy Impact

COMFORT_ENERGY and QUALITATIVE_ONLY. Overcooling normally increases compressor
lift; water that is too warm can force more air/water flow and can miss space or
humidity targets. This graph has no causal baseline or flow/power measurement,
so it does not turn temperature error into claimed savings.

## Emissions Impact

Scope 2, qualitative. Any avoided electrical energy is established only after
the host quantifies the chiller, pump, and air-side response.

## Deviations

- **All three defaults require commissioning.** PNNL supports the control and
  low-load context, not a universal 1 K error, 20% load floor, or 900 s delay.
- **The default of 20% does not fit every machine.** A healthy chiller that cannot
  unload further drives the water below its setpoint when the building needs less.
  Replayed over 28 days with the cooling output as the load, on assumed healthy
  chillers that stop 1.5 to 3 K below their setpoint: no false alarm at a lowest
  output of 10%, 0 to 15 hours a week at 25%, and 0.1 to 28 hours a week at 50%. One
  that stops 4 K below, on a large loop, had 42 hours a week at 25%. All of these
  alarms were too cold. That is why a too-cold alarm counts only once the lowest
  output is known and `minimum_load` lies above it. With motor current the whole rule
  is NO_EVAL until then, because the signal says less about the load.
- **Confidence is MEDIUM rather than the brief's proposed HIGH.** The signature
  is direct, but operating limits, setpoint transitions, and machine/header
  topology can produce the same evidence until binding and host gates are
  commissioned.
- **Common-header binding is conditional.** A mixed-header temperature can be a
  real plant target, but cannot validate an individual barrel by name alone.
- **Direction handoff preserves persistence.** One timer after the OR measures
  continuous out-of-band operation; an actual in-band sample resets it.
- **No automatic suppression is added.** CHW-0008 cannot suppress only its
  fail-to-start direction in current rule-wide metadata, and tracking during an
  unexpected run remains useful evidence. Hosts order diagnosis by direction.
- **CLU-06 is unchanged.** This control-capability signature is related to
  efficiency and approach findings, but the existing cluster is not broadened
  into a mixed staging/proof cluster in this slice.

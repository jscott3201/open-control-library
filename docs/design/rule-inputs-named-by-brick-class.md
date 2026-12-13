# Rule inputs named by Brick class

Design note for [GitHub #123](https://github.com/jscott3201/open-control-library/issues/123).
Status: **draft for review**. The build waits for review and merge of
[GitHub #127](https://github.com/jscott3201/open-control-library/pull/127).
**Settled** records the owner's rulings. **Lead decision** records how the library applies them.
**Proposed** marks the detail for review; **checked** says what was counted or read.

## 1. What is decided already

**Settled.** A fault rule binds directly on a Brick site model. `zone_airflow` becomes
`Supply_Air_Flow_Sensor`. There is no translation table. Points Brick cannot name take classes
written in Brick's form in an open extension; they are not offered to Brick. A point's component
tells it apart from another of the same class. A different position on a flow path can warrant a
different class. A computed value keeps a Brick class when one fits, with its derivation beside it.
See the [first ruling](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7243189134)
and the [computed-value exception](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7244008042).

The rename was to land inside the corpus conversion, then
[immediately after it](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7260228886).
The [December rulings, items 1–14](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7646346302)
supersede both dates. The conversion is done. The rename and re-pin belong to **Brick-native
inputs**, after L5, alongside [engine 0.11.0](https://github.com/jscott3201/open-control-engine/issues/1012).
The rename has its own pull request so its effect on every output can be checked in isolation.

## 2. The measured starting point

**Checked** at `c0bfc4ec`, the development head merged into this draft. Recount at the rename
head (item 13). The 15 dictionaries have 185 entries, 148 distinct bare names, 61 entries with
`brick: null` and 39 with `derived: true`. Count each entry once, putting roles first:

| After the rename | Entries |
|---|---:|
| Direct Brick point, including eight computed values | 124 |
| Measured extension point other than a flow position | 11 |
| Flow-position extension point | 10 |
| Computed extension point under `DerivedSignal` | 28 |
| Role input (ten Brick, two extension) | 12 |

Excluding roles, 124 entries use 61 distinct Brick classes and 49 use 43 distinct `oco` classes.
**Including roles**, 134 entries use 66 Brick classes and 51 use 44 `oco` classes.
The 39 computations are the 28, the eight and three roles. Qualifiers do not change these counts.
The 137 fault graphs read 179 entries in 367 input slots (142 distinct bare names). Every graph
changes, hence all 137 content ids; 499 authored fault mutants use the same inputs as their graphs.
The gate's 501 includes two routine mutants.
The six unread entries are `hw#hw_dp`, `hx#control_valve_position` and the four HX temperatures
in section 3.5. **Settled (item 11):** keep all four temperatures as playbook evidence.

## 3. The input name

### 3.1 Form

The [draft's two forms](https://github.com/jscott3201/open-control-library/pull/127) are:

```
<Class>                    Supply_Air_Flow_Sensor
<Class>__<Qualifier>       Valve_Position_Command__Heating_Valve
```

Use the exact local name. Neither class nor qualifier contains `__`. A graph, card point list
or vector carries no namespace. The host reads it from the pin record or the dictionary's
`namespaces`, held equal to that record (section 5). It never types the namespace.

**Checked.** At `ENGINE_PIN`, `oce-author` accepts `[A-Za-z_][A-Za-z0-9_]*` subject to its
reserved words, keywords and byte limit. The longest proposed name is exactly 64 bytes:
`Outside_Air_Temperature_Sensor__Energy_Recovery_Ventilation_Unit`.

**Settled (N-B11, [item 10 amended](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7675145121)).**
The lint refuses a name, qualifier included, over 64 bytes until `ENGINE_PIN` includes
[engine #1008](https://github.com/jscott3201/open-control-engine/issues/1008), then over 128
bytes. The increase is for 0.11.0. The rename fits today. Decide how to shorten a name when the
first real case exceeds the applicable limit.

### 3.2 Which class

| # | Rule |
|---|---|
| N-B1 | Use the most specific true point class: `Fan_On_Off_Status` for a fan's status. |
| N-B2 | Use capitalised words joined by single underscores for new extension classes. Never shadow a Brick class, aliases and deprecated names included. Only measured points take a point-kind suffix such as `_Sensor` or `_Status`. |
| N-B3 | Refuse deprecated classes and aliases. Use the primary name, not the name carrying `brick:aliasOf`. |
| N-B4 | For water use entering and leaving rather than supply and return. |
| N-B5 | For air use supply rather than discharge. |

These are the [four replacements](https://github.com/jscott3201/open-control-library/issues/123)
and one alias correction. Other live Brick names stand unless section 3.5 gives a position.

| Today | Brick class from slice 1 | `brick` at `c0bfc4ec` |
|---|---|---|
| `sys#chw_flow` | `Leaving_Chilled_Water_Flow_Sensor` | `Chilled_Water_Supply_Flow_Sensor` |
| `sys#hw_flow` | `Leaving_Hot_Water_Flow_Sensor` | `Hot_Water_Supply_Flow_Sensor` |
| `zone#zone_temp_sp_htg` | `Heating_Zone_Air_Temperature_Setpoint` | `Zone_Air_Heating_Temperature_Setpoint` |
| `zone#zone_temp_sp_clg` | `Cooling_Zone_Air_Temperature_Setpoint` | `Zone_Air_Cooling_Temperature_Setpoint` |
| `vav#vav_dat` | `Supply_Air_Temperature_Sensor` | `Discharge_Air_Temperature_Sensor` |

**Settled.** All eight of these entries carry `derivation`. The
[November four](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7244008042)
are joined by [four more (item 8)](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7646346302).

| Today | Brick class |
|---|---|
| `hp#thermal_power`, `hw#thermal_power`, `hx#heat_transfer_rate` | `Thermal_Power_Sensor` |
| `tower#oa_wetbulb` | `Outside_Air_Wet_Bulb_Temperature_Sensor` |
| `ahu#operating_state`, `fcu#operating_state` | `Operating_Mode_Status` |
| `sys#occ_scheduled`, `vav#occ_scheduled` | `Occupied_Mode_Status` |

[Q2](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7260228886)
accepts the schedule fit. `Overridden_On_Status` would require equipment on against an off
schedule. A demand override need not mean that. Item 9 puts `Demand_Override_Status` under
`Overridden_Status`: a demand override satisfies a general request, not the converse.

### 3.3 The component qualifier

**Settled.** [N-B6](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7260228886):
a point of a part always carries the part class, even for the only fan in the dictionary.
[Items 2–5](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7646346302)
replace the draft's collision test and exact-match option:

- **N-B6a.** Record the relationship, not whether another entry shares the class. An own or
  serving equipment qualifier stays when a dictionary grows or shrinks. `erv#oat` stays plain:
  it belongs to the site.
- **N-B7.** Match the requested class or a subclass. Use the most general equipment class the
  rule needs. `Zone_Damper` satisfies `Damper`. The
  [valve refinement](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7660443022)
  defers `Chilled_Water_Valve ⊑ Cooling_Valve` for domain review: a bypass valve need not serve
  a cooling coil. A rule needing a chilled-water valve names it explicitly.
- **N-B8.** `component.relation` has three meanings only: part, own equipment, serving equipment.
  For a part, follow `brick:isPointOf` to the part and its part relationship to the owner.
  For own equipment use the subject itself; for serving equipment find what serves the subject.
  Record site or zone/space belonging separately. Do not make a plant pump a part of a boiler,
  or invent a `sys` device to own a pair of fans.

**Proposed assignments**, with [item 4's final equipment names](https://github.com/jscott3201/open-control-library/pull/127#issuecomment-7663879995).
Append `__` and the qualifier to the point class. The last three rows distinguish the ERV
inlet from site air and terminal discharge from the serving air handler's supply.

| Today | Qualifier |
|---|---|
| `ahu#htg_vlv_cmd`, `fcu#htg_vlv_cmd` | `Heating_Valve` |
| `ahu#clg_vlv_cmd`, `fcu#clg_vlv_cmd` | `Cooling_Valve` |
| `fpb#rht_vlv_cmd`, `sys#rht_vlv_cmd`, `vav#rht_vlv_cmd` | `Reheat_Valve` |
| `hx#control_valve_cmd`, `hx#control_valve_position` | `Isolation_Valve` |
| `ahu#oa_dmpr_cmd`, `rtu#oa_dmpr_cmd` | `Outside_Damper` |
| `vav#zone_dmpr_pos` | `Damper` |
| `ahu#sf_cmd`, `rtu#sf_cmd`, `ahu#sf_status`, `rtu#sf_status`, `sys#sf_status`, `ahu#sf_speed` | `Supply_Fan` |
| `sys#ef_status` | `Exhaust_Fan` |
| `fcu#fan_cmd`, `fpb#fan_cmd`, `fcu#fan_status`, `fpb#fan_status`, `fpb#fan_airflow` | `Fan` |
| `tower#tower_fan_cmd`, `tower#tower_fan_status`, `tower#tower_fan_speed` | `Cooling_Tower_Fan` |
| `tower#tower_basin_heater_cmd`, `tower#tower_basin_heater_status` | `Collection_Basin_Water_Heater` |
| `hp#comp_cmd`, `hp#comp_status`, `rtu#comp_status`, `rtu#comp_stage`, `hp#elec_power` | `Compressor` |
| `hw#hw_pump_status`, `hw#hw_pump_vfd_speed` | `Hot_Water_Pump` |
| `erv#erv_recovery_cmd`, `erv#erv_recovery_status` | `Energy_Recovery_Device` |
| `hp#aux_heat_status` | `Auxiliary_Heater` |
| `rtu#htg_status` | `Rooftop_Unit_Heater` |
| `sys#lighting_status` | `Lighting_Equipment` |
| `erv#erv_oa_entering_temp` | `Energy_Recovery_Ventilation_Unit` |
| `vav#vav_dat` | `Variable_Air_Volume_Box` |
| `vav#sat` | `Air_Handling_Unit` |

### 3.4 Role inputs

**Settled.** A role takes a parent class and a role qualifier. The parent can be a Brick class
or `oco:SoftwareSignal`, directly under `brick:Point`
([ontology ruling 6](https://github.com/jscott3201/open-control-ontology/pull/6#issuecomment-7660442855)).
The [two AHU roles](https://github.com/jscott3201/open-control-library/pull/127#issuecomment-7664272516)
and `sys#virtual_value` carry `derivation`; none takes a derived class.

**Settled** by the [software-role ruling](https://github.com/jscott3201/open-control-ontology/issues/11#issuecomment-7664272325).
For both AHU roles `derivation` describes the host computation without a registry function.
`local_day` is the increasing local date ordinal with zero point inputs. `sample_ok` combines
setpoint freshness and fan proof for the detector instance.

**Checked — existing dictionary contract** ([AHU entries](https://github.com/jscott3201/open-control-library/blob/81e8c918/points/ahu.points.json#L352-L373)).
Advance the ordinal once per local calendar day, even on a 23- or 25-hour day. Require
one fresh, valid setpoint observation in the sample slot and independent fan proof.
Only if proof is not installed may measured speed above 20% stand in. Missing or stale
evidence fails the gate; keep clocking the date.

| Today | Proposed input name |
|---|---|
| `sys#sensor_value` | `Sensor__subject` |
| `sys#sensor_value_a` | `Sensor__primary` |
| `sys#sensor_value_b` | `Sensor__redundant` |
| `sys#physical_sensor` | `Sensor__physical` |
| `sys#virtual_value` | `Sensor__virtual` |
| `sys#equip_active` | `Status__owning_equipment` |
| `ahu#actuator_cmd` | `Position_Command__subject` |
| `ahu#actuator_pos` | `Position_Sensor__subject` |
| `vfd#vfd_process_value` | `Sensor__process` |
| `vfd#vfd_process_sp` | `Setpoint__process` |
| `ahu#local_day` | `SoftwareSignal__local_day` |
| `ahu#sample_ok` | `SoftwareSignal__sample_ok` |

**N-B9, N-B10.** A role is lower-case snake case, a component starts with a capital. Always
qualify a role, even the only one in the rule. Apply the rule once per matching subject.
[Item 1](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7646346302)
requires a rule with two roles to state the Brick relationship that pairs them. For AHU-0020,
both points must belong to the same actuator. Find pairs in the model; name a pair by hand only
when Brick has no relationship for it. Independent matches do not establish a pair.

**Proposed.** Record the pairing in rule-specific prose here and in the dictionary's `role`
descriptions. Defer a structured pairing field and its binding checks to M8 `oce-bind`.
These are all nine two-role rules. “None” means name the pair by hand at deployment.

| Rule | Relationship or deployment check |
|---|---|
| AHU-0020 | Both command and position `brick:isPointOf` the same actuator. |
| AHU-0023, AHU-0024 | None. Pair the site's civil day with the sample gate for this instance's supply temperature or static pressure setpoint respectively. |
| SYS-0005 | None. Name the redundant pair, common units and conditions under which both see the same quantity. |
| SYS-0006 | None. Name the physical sensor and its independent virtual estimate. |
| SYS-0009 | Sensor and active status belong to the same equipment, a part of it, or the equipment serving it. |
| VFD-0002, VFD-0003, VFD-0004 | None. Name the process value and target of the same control loop in the same units. A common equipment owner alone does not identify the loop. |

### 3.5 Extension classes

**Checked** against the [released declarations](https://github.com/jscott3201/open-control-ontology/blob/v0.1.0/extensions/brick_extension_oco.ttl).
The four equipment qualifiers in [ontology #19](https://github.com/jscott3201/open-control-ontology/pull/19)
are under `brick:HVAC_Equipment`. `Energy_Recovery_Ventilation_Unit` names the whole ERV;
`Energy_Recovery_Device` names the controlled part. A run-around pump need not be a heat
exchanger. `Auxiliary_Heater` and `Rooftop_Unit_Heater` likewise prescribe no technology.
Lighting uses `brick:Lighting_Equipment` directly.

**Settled** by [ontology #18](https://github.com/jscott3201/open-control-ontology/pull/18)
and the [suction-line correction](https://github.com/jscott3201/open-control-library/pull/127#issuecomment-7663879995).
Load and firing rate are `brick:Sensor` with quantity `DimensionlessRatio`. All three refrigerant
measurements are under `brick:Temperature_Sensor` with tag and substance `Refrigerant`.

| Today | `oco` class |
|---|---|
| `vfd#vfd_bypass_status` | `Bypass_Status` |
| `chw#chiller_load` | `Chiller_Load_Sensor` |
| `hp#comp_discharge_temp` | `Compressor_Discharge_Refrigerant_Temperature_Sensor` |
| `hp#defrost_status` | `Defrost_Status` |
| `sys#demand_override_active` | `Demand_Override_Status` |
| `hw#boiler_firing_rate` | `Firing_Rate_Sensor` |
| `erv#erv_frost_prot` | `Frost_Protection_Status` |
| `hp#liquid_temp`, `rtu#liquid_temp` | `Liquid_Line_Refrigerant_Temperature_Sensor` |
| `hp#suction_temp`, `rtu#suction_temp` | `Suction_Line_Refrigerant_Temperature_Sensor` |

The [HX ruling](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7663376460)
replaces both draft parents. Branch flow does not depend on where the meter sits. The narrower
HX leaving-temperature class would import ice-tank tags. Under
[ruling 3](https://github.com/jscott3201/open-control-ontology/pull/18#issuecomment-7663376205)
both leaving classes carry `Heat` and `Exchanger` explicitly. Revisit their parent if Brick
fixes the upstream tag defect. Position is in the class, not a qualifier.

| Today | `oco` class | Brick parent |
|---|---|---|
| `fpb#rht_coil_entering_temp` | `Reheat_Coil_Entering_Air_Temperature_Sensor` | `Air_Temperature_Sensor` |
| `fpb#rht_coil_leaving_temp` | `Reheat_Coil_Leaving_Air_Temperature_Sensor` | `Air_Temperature_Sensor` |
| `erv#erv_oa_leaving_temp` | `Recovery_Leaving_Outside_Air_Temperature_Sensor` | `Air_Temperature_Sensor` |
| `rtu#cond_leaving_temp` | `Condenser_Leaving_Air_Temperature_Sensor` | `Air_Temperature_Sensor` |
| `hx#primary_entering_temp` | `Primary_Entering_Water_Temperature_Sensor` | `Entering_Water_Temperature_Sensor` |
| `hx#secondary_entering_temp` | `Secondary_Entering_Water_Temperature_Sensor` | `Entering_Water_Temperature_Sensor` |
| `hx#primary_leaving_temp` | `Primary_Leaving_Water_Temperature_Sensor` | `Leaving_Water_Temperature_Sensor` |
| `hx#secondary_leaving_temp` | `Secondary_Leaving_Water_Temperature_Sensor` | `Leaving_Water_Temperature_Sensor` |
| `hx#primary_flow` | `Primary_Water_Flow_Sensor` | `Water_Flow_Sensor` |
| `hx#secondary_flow` | `Secondary_Water_Flow_Sensor` | `Water_Flow_Sensor` |

**Item 12.** These 28 entries use 24 classes and 16 functions from
[ontology #20](https://github.com/jscott3201/open-control-ontology/pull/20) and
[ontology #21](https://github.com/jscott3201/open-control-ontology/pull/21).
The first eleven are under `DerivedAggregate`, itself under `DerivedSignal`, which is under
`SoftwareSignal`. The others are direct children of `DerivedSignal`.

| Today | `oco` class | `oco` function |
|---|---|---|
| `ahu#zone_dmpr_pos_max` | `Max_Zone_Damper_Position` | `MaximumValue` |
| `ahu#zone_reheat_fraction` | `Zone_Reheat_Fraction` | `FractionAboveThreshold` |
| `ahu#zone_dmpr_fraction_open` | `Zone_Damper_Open_Fraction` | `FractionAboveThreshold` |
| `ahu#zone_dmpr_high_avg` | `Zone_Damper_Command_Top_Half_Average` | `TopHalfAverage` |
| `ahu#zone_dmpr_low_avg` | `Zone_Damper_Command_Bottom_Half_Average` | `BottomHalfAverage` |
| `chw#chw_valve_max` | `Max_Chilled_Water_Coil_Valve_Position` | `MaximumValue` |
| `sys#ahu_clg_vlv_max` | `Max_Cooling_Valve_Commanded_Position` | `MaximumValue` |
| `sys#ahu_htg_vlv_max` | `Max_Heating_Valve_Commanded_Position` | `MaximumValue` |
| `hw#boiler_stage_count` | `Active_Boiler_Stage_Count` | `ActiveMemberCount` |
| `vav#satisfied_zone_fraction` | `Satisfied_Zone_Fraction` | `SatisfiedFraction` |
| `vav#zone_temp_neighbor_median` | `Median_Neighbor_Zone_Air_Temperature` | `MedianExcludingSubject` |
| `chw#evap_sat_temp`, `hp#evap_sat_temp`, `rtu#evap_sat_temp` | `Evaporating_Refrigerant_Saturation_Temperature` | `EvaporatingSaturationTemperature` |
| `chw#cond_sat_temp`, `hp#cond_sat_temp`, `rtu#cond_sat_temp` | `Condensing_Refrigerant_Saturation_Temperature` | `SaturationTemperatureFromPressure` |
| `ahu#clg_vlv_baseline` | `Cooling_Coil_Valve_Command_Baseline` | `SiteFittedBaseline` |
| `ahu#expected_mode` | `Expected_Operating_Mode` | `ExpectedOperatingMode` |
| `fpb#fan_airflow_expected` | `Expected_Fan_Air_Flow` | `SiteFittedBaseline` |
| `fpb#primary_airflow_reference` | `Primary_Air_Flow_Reference` | `IndependentAirFlowReference` |
| `fpb#rht_delta_t_expected` | `Expected_Reheat_Coil_Air_Temperature_Rise` | `SiteFittedBaseline` |
| `hw#fuel_power` | `Fuel_Input_Power` | `FuelInputPower` |
| `hw#hw_plant_load_fraction` | `Hot_Water_Plant_Load_Fraction` | `PlantLoadFraction` |
| `hx#effectiveness` | `Heat_Exchanger_Effectiveness` | `HeatExchangerEffectiveness` |
| `hx#effectiveness_expected` | `Expected_Heat_Exchanger_Effectiveness` | `CleanHeatExchangerModel` |
| `pmp#pump_kw_expected` | `Expected_Pump_Power` | `SiteFittedBaseline` |
| `rtu#cond_split_baseline` | `Condenser_Air_Temperature_Split_Baseline` | `SiteFittedBaseline` |

**Settled** by the [aggregate rulings](https://github.com/jscott3201/open-control-library/pull/127#issuecomment-7664339532).
Maxima use `Max_`. For `chw#chw_valve_max` prefer feedback to command. `ActiveMemberCount`
returns no value for an empty eligible set and zero for a non-empty set all off.
[Ruling 1](https://github.com/jscott3201/open-control-ontology/issues/11#issuecomment-7664339390)
gives `evap_sat_temp` its own `EvaporatingSaturationTemperature` function: either a suction-pressure
lookup or a commissioned evaporator-coil surface temperature proxy. No implicit fallback or
averaging. Condensing stays pressure-only.

**Lead decision:** put that function in the dictionary entry's `derivation`; bind the selected
input in each deployment's manifest rather than choosing one input for all sites.

**Settled** by the [model rulings](https://github.com/jscott3201/open-control-ontology/issues/11#issuecomment-7665193263).
`Expected_Operating_Mode` is the prescribed mode, independent of the commands under test.
Fitted inputs are possible live evaluation inputs, never historical training targets. The
manifest selects features, fit window, parameters and validity domain. `Fuel_Input_Power` is
fuel-neutral; the manifest names the fuel and heating-value convention. Five fits share
`SiteFittedBaseline`; expected HX effectiveness uses `CleanHeatExchangerModel`.

## 4. What becomes of the point dictionaries

**Settled.** Keep one dictionary per family at revision 1. A point's unit belongs to the entry,
not the class: `Thermal_Power_Sensor` can mean kW in one family and tons in another.
[Items 2, 5, 6 and 8](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7646346302)
require the relationship, lint-checked family `equipment_class`, derivation inputs and coverage.

| Field | After the rename |
|---|---|
| `name` | The input name. Its canonical identity is `points/<family>.points.json#<name>`. |
| `label` | Today's short name, unique in its dictionary. Display only; never resolve by label. |
| `class` | Replaces `brick`. **Lead decision:** `ontology` is `brick` or `oco`; `name` equals the class before `__`. Neither is null. |
| `component` | Required. Either null or an equipment class (`ontology`, `name`) and `relation` from N-B8. Its name must equal the component qualifier. A separate field records site or zone/space belonging. |
| `role` | Exactly for role inputs: the role and what the host binds. `component` is null. |
| `derivation` | Replaces `derived` for all 39 computations. Record the function and inputs, or the host computation for a role as in section 3.4, allowing zero point inputs for `local_day`. An input can name a class without a dictionary entry. Use the extension's function declarations for section 3.5. |
| `notes` | Correct stale pins and references. Keep the description, units, 223 pattern and provisional flag where still true. |

**[Lead decision (GitHub #198)](https://github.com/jscott3201/open-control-library/issues/198#issuecomment-7676874358).**
Class references are closed `{ontology, name}` objects. Require `belonging` on every entry:
`space` on the four zone points, `site` on the six unqualified outdoor temperatures
(ahu, erv, hw, sys, tower, vav) and tower outdoor wet bulb, otherwise null.
[Amendment](https://github.com/jscott3201/open-control-library/issues/198#issuecomment-7677312568):
RTU and HP outdoor temperatures belong to the unit; a shared sensor must represent the coil inlet.
Non-null belonging excludes components and roles. A role is `{name, binds}`: the qualifier
and nonempty deployment prose including the pairing in §3.4.

A derivation is `{function, inputs, computation}`. For §3.5's 28 entries use the exact
`oco:derivationFunction` reference and `oco:inputClass` set, with null computation.
For §3.2's eight computed Brick points and §3.4's three computed roles, use null function,
nonempty computation prose and the corresponding input class references. Empty arrays apply
only to the local date and the AHU and FCU state enumerations read directly from the sequence.

**Settled** by [Q4–Q6 and the diagram ruling](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7260228886).
Drop same-name aliases. `sys` and `vav` already import `zone`. An import suffices for the
occupancy sensor, zone temperature and both zone setpoints. `pmp#pump_dp` and `chw#dp_sp`
take QUDT `Pressure`; their class and 223 pattern express the difference. Percent signals keep
the 223 kind; the lint does not compare it with Brick's. Diagrams keep their short labels.
Check them against `label`; redraw none.

### 4.1 Family anchors and affected rules

**Proposed.** The class names were checked against Brick 1.5.0 and the extension, the
rule ranges against the registry. Require exactly these
`equipment_class` values and relations. Each range includes every intervening rule id.
An unqualified point has `component: null`. For qualified equipment points default to `part`
only where the table gives no exception. Roles never use that default.

| Family | `equipment_class` | Exceptions to `part` | Fault rules | Count |
|---|---|---|---|---:|
| ahu | `brick:Air_Handling_Unit` | — | AHU-0001–AHU-0039 | 39 |
| chw | `brick:Chiller` | Loop-common inputs only where the card permits. | CHW-0001–CHW-0009 | 9 |
| erv | `oco:Energy_Recovery_Ventilation_Unit` | `erv_oa_entering_temp`: own equipment | ERV-0001–ERV-0005 | 5 |
| fcu | `brick:Fan_Coil_Unit` | — | FCU-0001–FCU-0007 | 7 |
| fpb | `brick:Terminal_Unit` | Require fan-powered topology. | FPB-0001–FPB-0006 | 6 |
| hp | `brick:HVAC_Equipment` | Require a heat pump; do not assume a packaged unit. | HP-0001–HP-0008 | 8 |
| hw | `brick:Boiler` | `hw_pump_status`, `hw_pump_vfd_speed`: serving equipment (`Hot_Water_Pump` on the commissioned plant loop) | HW-0001–HW-0012 | 12 |
| hx | `brick:Heat_Exchanger` | — | HX-0001–HX-0003 | 3 |
| pmp | `brick:Pump` | — | PMP-0001–PMP-0006 | 6 |
| rtu | `brick:Rooftop_Unit` | — | RTU-0001–RTU-0011 | 11 |
| sys | `null` | See the four bindings below. | SYS-0001–SYS-0010 | 10 |
| tower | `brick:Cooling_Tower` | — | TOWER-0001–TOWER-0006 | 6 |
| vav | `brick:Variable_Air_Volume_Box` | `vav_dat`: own equipment; `sat`: serving equipment | VAV-0001–VAV-0010 | 10 |
| vfd | `brick:Variable_Frequency_Drive` | — | VFD-0001–VFD-0005 | 5 |
| zone | `null` | Space belonging required. Imported points only. | — | 0 |

Only `sys` and `zone` allow null. Brick 1.5.0 deprecates both `Location` and `HVAC_Zone`.
For `sys`, interpret N-B8 relative to the rule's actual subject:

- `sf_status`: `part`, the `Supply_Fan` of the paired air handler; `ef_status`: `own equipment`,
  the `Exhaust_Fan` itself in the SYS-0008 pair.
- `rht_vlv_cmd`: `part`, the `Reheat_Valve` of the terminal serving the selected zone.
- `lighting_status`: `own equipment`, the monitored `Lighting_Equipment` circuit.

Check the equipment and relation fields against these assignments. A reader checks actual
plant service and ownership; the `hw` pump serves the plant, not necessarily a single boiler.

## 5. The ontology pin, and how the data reaches a host

The [amendment to item 7](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7646423647)
moves `SoftwareSignal`, `DerivedSignal` and `DerivedAggregate` to open-control-ontology, a
standalone graph importing Brick. [Ruling 1](https://github.com/jscott3201/open-control-ontology/pull/6#issuecomment-7660442855)
sets `oco:`. Compare full IRIs, never fetch them. [Pages serves the Turtle](https://github.com/jscott3201/open-control-ontology/issues/10#issuecomment-7668293385);
the w3id redirect is independent of binding.

**Lead decision** after [review](https://github.com/jscott3201/open-control-library/pull/127#issuecomment-7675470612).
In `routines/ontology/ontology-pins.json` add `oco` **alongside** `local`. Keep `local`
pinning `routines/ontology/ocl-vocabulary.ttl` for profiles, bindings, manifests and catalog
properties. Update its digest whenever those bytes change. For `oco` follow
[ontology §4](https://github.com/jscott3201/open-control-ontology/blob/v0.1.0/docs/design/brick-extension.md#4-what-crosses-repository-boundaries).
Pin the [full release record](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7667436183),
never a branch or bare tag:

| Field | Checked at `v0.1.0` |
|---|---|
| Tagged commit | `3fcde558b71e05a68a8fc29bbb829bd22198f3da` |
| Artefact | `dist/brick-extension.nt` |
| SHA-256 | `7a210a0df063cc3592bd677dbee8e8ba16a061a5fd23c2e2b182d798b8933ee7` |
| Namespace | `https://w3id.org/open-control/brick#` |
| Revision | `owl:versionInfo "0.1.0"` |
| `pins/upstream.json` SHA-256 | `dfb1581137c848adb44279575894de342746dbd76ecd87c9a37f189a56634af6` |

Slice 1 commits the verified artefact as `routines/ontology/brick-extension.nt`. Check the
digest before parsing; refuse mismatches and package/pin skew. Slice 2 packages those same
bytes, superseding the extension filename in
[GitHub #128](https://github.com/jscott3201/open-control-library/issues/128).

### 5.1 Retire the moved declarations

**Lead decision.** Make this an atomic routine-consumer step at the slice 2 package cutover,
after slice 1 verifies both vocabularies and before the fault rename. Change these together:

- In `routines/ontology/ocl-vocabulary.ttl` remove the four declarations at lines 15–17 and 19:
  `SoftwareSignal`, `DerivedSignal`, `DerivedAggregate`, `DerivationFunction`. Change the range
  of `ocl:signalId` (32) to `oco:SoftwareSignal`. Refresh `local.sha256` in
  `routines/ontology/ontology-pins.json`.
- In `routines/ontology/shacl/open-control-routine-shapes.ttl` change the function class (502)
  and allowed output types (528) to `oco:`. Keep the binding classes under `ocl:`.
- In `routines/schemas/routine-derivation-manifest.schema.json` update the function and output
  types (14, 30) and software-source class reference (68). In
  `routines/schemas/routine-semantic-profile.schema.json` extend the shared JSON-LD context
  with `oco` and replace the `oclClass` restriction (20, 225–226, 243–244) for signal classes.
  Use `^oco:[A-Z][A-Za-z0-9_]*$` so concrete classes such as `oco:Max_Zone_Damper_Position`
  fit the same schema.
- In `tools/lint/routine_semantics.py` update the pinned digest, shape term checks and
  `_check_local_class` to validate each namespace against its own verified graph. Update
  `tools/lint/tests/fixtures/routine_semantics/routine-derivation-manifest.jsonld` and
  `tools/lint/tests/fixtures/routine_semantics/routine-semantic-profile.jsonld` (both contexts
  and moved terms), and `tools/lint/tests/test_routine_semantics.py` including the synthetic
  source at line 341. Prove stale terms and digest mismatches fail.
- Update `SCHEMA.md` in place. Give routine consumers a separate `**Breaking (format):**`
  fragment and matching `-migration.md` explaining the new IRIs and retained local terms.

## 6. Changes to `SCHEMA.md`

**Proposed.** Change each contract in place with the data it governs.

| Rule | Change |
|---|---|
| P-1, P-2 | Add `equipment_class`, remove `aliases`, replace the suffix convention with section 3 and check label uniqueness. |
| P-4, P-5 | Remove alias lookup. Resolve a bare name in the family or its imports. Refuse missing and ambiguous names regardless of search order. |
| P-6 to P-8 | Hold namespaces to the pins. Check section 4's fields, class ancestry, aliases, deprecation and derivation references. Keep 223 term review. Pairing is prose under section 3.4 until M8. |
| N-B1 to N-B11 | Lint spelling, collisions, qualifier/field agreement, permitted relations and length. A reader checks point specificity, flow position, real ownership and whether a pairing expresses the rule's intention. |
| C-4, C-6, G-7, T-2 | Card `points` still equal graph inputs; `adjudicates.points` stays a subset. Vector inputs still use bare graph names. |
| G-9, G-11 | No boundary tags. The host supplies the dictionary unit. |
| D rules | Add label agreement beside D-2's fit check. Prose, equations, runtime estimates and playbooks may use display labels. |
| K rules | Check packaged files and the additive lookup by family, including how a host follows imports. |

**P-7 direction.** Replace `_cmd` and `_sp` tests in `tools/lint/point_semantics.py` with
ancestry of the point class, including the class itself. For mapped physical points compare
`Command`, `Setpoint` and `Limit` ancestry with `s223.property_class`. Commands and setpoints
require the actuatable class for the value kind; check limits by their reviewed direction.
Rekey `REVIEWED_MAPPING_EXPECTATIONS` by dictionary and new name. Pin these four cases by
entry; never infer a general exemption from the class:

- `ahu#occ_schedule` and `rtu#occ_schedule`: each `Occupancy_Command` drives the unit but
  represents the schedule state read by the rule, hence `EnumeratedObservableProperty`.
- `hp#mode_command`: `Mode_Command` has `s223: null`; the site-mapped mode codes lack a
  standard 223 enumeration.
- `vav#zone_airflow_sp_min`: `Min_Air_Flow_Setpoint_Limit` is under `Limit`, yet the
  configurable floor is `QuantifiableActuatableProperty`.

## 7. Build plan

The [owner's order](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7675145121)
applies after review and merge. Each slice has its own evidence. **Proposed checks:**

1. **Pins and lint.** Pin Brick 1.5.0, QUDT 3.3.0 and section 5's record. Update pin declarations
   together. Change `.github/workflows/pr-gate.yml` first, then `.agents/gate.sh`, then
   `.github/scripts/check_workflow_gates.py`. Of these ontology inputs fetch only Brick and
   QUDT by digest in the gate. Commit section 5's `.nt`, extend `routine_semantics.py`'s
   closed `ONTOLOGY_FILES` and pin checks, and have `point_semantics` load verified Brick
   and the digest-checked tracked `.nt`.

   Keep the gate green in this slice. Change **metadata only** in the live dictionaries:

   - In all 15 `namespaces` records set `brick.verified_version` to `1.5.0` and both
     `quantitykind.verified_version` and `unit.verified_version` to `QUDT 3.3.0`.
     `point_semantics.py` requires exact agreement with the pins.
   - Apply section 3.2's five `brick` corrections (four deprecated classes and one alias).
     Change `s223.quantitykind` from `PressureDifference` to `Pressure` for `chw#dp_sp`
     and `pmp#pump_dp`. QUDT 3.3.0 has no `PressureDifference`.

   **Checked** at `c0bfc4ec`: these are the only corrections among 124 non-null Brick
   values and 119 quantity kinds. All `qudt_unit` and `s223.unit` values resolve.
   Keep every input `name`, graph, vector, mutant and `content_id` unchanged. Reject bad
   digests and unknown, deprecated or aliased terms now. Exercise the new `class`, `component`,
   `equipment_class`, `oco` ancestry and name-length rules only in refusal fixtures until
   slice 3 adds `namespaces.oco` and enforces the new schema on the live dictionaries.
2. **Data package ([GitHub #128](https://github.com/jscott3201/open-control-library/issues/128)).**
   Ship dictionaries, pins and verified `.nt` through an additive API. Perform section 5.1's
   routine migration in the same change. Check package contents
   and byte equality with the pinned inputs. Prove a host can find the family and imports from
   a bundle without parsing a card.
3. **Atomic rename.** Convert the dictionaries, `SCHEMA.md`, resolvers and lints, 137 authored
   graphs, cards and vectors, and 499 authored fault mutants together. Update the point-reference
   pattern in `routine-semantic-profile.schema.json` (15) and its synthetic references.
   Regenerate emitted graphs,
   mutants, receipts, stamps, registry and package data. Update dataset and simulation harnesses,
   fixtures, book anchors and point pages. Check diagram labels. Prove the identities and replay
   result below, reproduce the receipts and run the full gate.
4. **Follow-ups.** Check commissioned role bindings separately (section 8). Give
   [GitHub #124](https://github.com/jscott3201/open-control-library/issues/124) its own evidence
   for clearing time and parameter ranges. When the engine pin includes #1008, prove 128 bytes
   accepted and 129 refused.

### 7.1 Proof of the atomic rename

**Lead decision (item 14, [review](https://github.com/jscott3201/open-control-library/pull/127#issuecomment-7675470839)).**
Keep `ENGINE_PIN` fixed. `df80f1f7` includes
[engine #961's replay command](https://github.com/jscott3201/open-control-engine/pull/987).
Require all three checks, identical scenario coverage and every scenario passing.

**(a) Compare trace payloads.** `oce replay` defaults to `--format json`. Use the report's
`trace`, not the envelope or whole `--format canonical` stream: the `OCETRACE` header stores
each input's CXF path, which changes. Require the expected row count and order. At every tick
compare `times`, `status` and each `outputs` column's `path`, `kind` and entry in `values`. Compare Real cells
and times by raw IEEE-754 binary64 bits (round-trip finite JSON numbers, preserving signed zero;
use the encoded hexadecimal bits for non-finite Real cells). Compare other kinds exactly.
Compare complete ordered `diagnostics` and `refusals` including frame, cause and details.
Require every frame executed, no ignored columns and no refusals. A missing or incomplete
report fails; never accept two failed runs as equivalent.

**(b) Hold observations fixed.** Materialise each scenario's CSV once from the pre-rename
`vectors.json`, including its clock and step changes. Replay the original graph against it.
Replay the renamed graph against those same bytes and options, repeating `--map <new>=<old>`
for every input. The left side is the new graph's full input path or unique dot-delimited suffix; the right
side is the old CSV header. Generate the bijection `(family, old_name) → new_name` from the
new dictionaries by `entry.label == old_name`, not from graph or vector edits. For each family,
include imports and require complete one-to-one coverage in both directions. Review every
label against the original dictionary entry and every new name against section 3's tables.

**(c) Reverse the substitution.** Before re-stamping, apply the inverse bijection only to input
identifiers in every `graph.oce` and `mutants/*.oce`, scenario input keys in `vectors.json`,
and `points` and `adjudicates.points` in `card.md`. Require the same file set and byte-for-byte
reproduction of the originals, including whitespace. Verify generated stamps separately and
allow only the independently reproduced stamp updates after that check. This proves blocks,
wires, parameters, thresholds, expectations, tolerances and mutant logic did not change.
Replay alone can miss a consistent swap of two same-type inputs. Even reversal catches that
swap only if the bijection itself is right; the entry-by-entry label review is essential.

### 7.2 Changelog

**Lead decision.** Use the [bulk form](https://github.com/jscott3201/open-control-library/blob/c0bfc4ec/changelog.d/README.md):
copy the [rule table](#41-family-anchors-and-affected-rules) to GitHub #123 at the rename
head, then give each family's count and an absolute link to that issue comment in the
fragments. The 39 comma-and-space-separated AHU ids alone take 388 characters.
Use three entries: `**Breaking (dictionary):**` for rebinding, `**Breaking (identity):**`
for new ids, `**Breaking (format):**` for the `points/*.points.json` schema. Each gets a
`-migration.md`; explain reader changes and link to the registry for new ids. Keep to 300
characters per entry and 500 per migration. Six fragments stay below `BULK_ADDS = 20`:
`scripts/changelog.py` treats more than 20 additions in one commit as a bulk move and omits
automatic first-parent commit links. Leave `CHANGELOG.md` to release preparation.

## 8. Out of the rename

[Ruling 4, questions 15–19](https://github.com/jscott3201/open-control-library/issues/108#issuecomment-7569326244)
and the [consumer checks](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7569507170)
settle the roles. Replay cannot prove that a site selected the right points. Check these in
follow-ups, without interim aliases:

| Role | Commissioned binding check |
|---|---|
| Supply air target | Economizer for AHU-0009/0011, heating for AHU-0007, cooling for AHU-0013, active including reset for AHU-0033. Check AHU-0019/0023/0038 too. |
| Boiler | Separate plant enable, call and firing proof. HW-0009 needs independent proof on the called boiler; mask enabled but satisfied. HW-0010 allows aggregate proof only on a common header. |
| Override | AHU-0027 ages each point independently across hand-offs. AHU-0018 uses an equipment operating exception. |
| Outdoor and return air | For AHU-0009/0010/0011/0017/0032/0034 check control versus diagnostic identity, local versus shared outdoor air, position relative to fan rise, uncertainty and minimum separation. |
| Zone population | Record whether VAV-0002 includes the subject; require five other eligible siblings for VAV-0010. Check freshness and minimum counts, one population for both AHU-0035 fractions, high/low groups for AHU-0036 and coverage for AHU-0019/0024/0031. Site thresholds and odd-population policy remain separate decisions. |

# Rule inputs named by Brick class

Design note for issue #123. Status: **draft for review**. Nothing in this note is applied to the
tree. It settles the naming rules for the rename of every fault rule's boundary inputs. The rename
is a pull request of its own, made right after the one-time corpus conversion (#108).

Each statement below is marked **settled** (an owner decision), **proposed** (this note's
recommendation, for the review to accept or change), **checked** (verified first-hand, with what
was read or run) or **open** (a question this note does not answer; section 12). Section 11 lists
every owner decision the note rests on and where it is recorded.

## 1. What is decided already

Recorded on #123 on 2026-11-28. This note does not reopen them.

- The site model is Brick-first and a rule binds on Brick. A rule's boundary inputs are renamed
  from the library's own names (`zone_airflow`) to Brick class names (`Supply_Air_Flow_Sensor`).
- Points Brick cannot name get classes in the library's open extension namespace, written in
  Brick's form. They stay local and are not offered to Brick.
- A value the host computes is an extension class under one derived-value parent, linked to the
  points it is computed from and to a named derivation. A computed value Brick can already name
  keeps the Brick class with a derivation link beside it (four points).
- Points that share a class within a family are told apart by the component they belong to. Only
  points that differ by position on a flow path get a more specific extension class.
- A role or schedule input takes a Brick parent class, and the rule is applied once per matching
  point.
- No rule's blocks, wiring, parameters or thresholds change. All 137 content ids change.

Decided on 2026-11-29 (section 11 has the full list):

- **The rename is its own pull request, right after #108.** This replaces the decision of
  2026-11-28 that the rename lands inside #108. #108 stays the mechanical conversion its issue
  describes.
- **A point that belongs to a part of the equipment always carries the part's class as a
  qualifier**, whether or not another point shares its class. This extends the fourth bullet above.
- **Diagrams keep short display labels.** No diagram is redrawn.
- **The dictionaries, the ontology pin record and the extension vocabulary reach a host through
  the data package** (#128).

## 2. The measured starting point

**Checked.** Counted by script from the 15 dictionaries and the 137 rule graphs at library commit
`fe7060a`, against the released `Brick.ttl` of 1.5.0 (section 13). There are 183 dictionary points.
The 137 rules read 177 of them. The six that no rule reads are `hw#hw_dp`,
`hx#control_valve_position`, `hx#primary_entering_temp`, `hx#primary_leaving_temp`,
`hx#secondary_entering_temp` and `hx#secondary_leaving_temp`.

Today 124 points have a Brick class and 59 have none. What happens to each point:

| What happens to the point | Points |
|---|---|
| Has a Brick class and keeps it (one, `vav#vav_dat`, moves from an alias to the primary name) | 112 |
| Its class was deprecated in Brick 1.3 and is replaced | 4 |
| Has no class today and takes a Brick class | 8 |
| Has a Brick class and moves to a flow-position extension class under it | 8 |
| Has no class today and gets a flow-position extension class | 2 |
| Role input, typed by a Brick parent class | 10 |
| Measured point Brick cannot name: a new extension class (9 classes) | 11 |
| Computed value under the derived-value parent | 28 |

So 124 points sit directly on a Brick 1.5.0 class after the rename, and 134 if the ten
flow-position classes, each a subclass of a Brick class, are counted with them. Of the 37 points
marked `derived: true` today, 28 go under the derived-value parent, 8 take a Brick class, and one,
`sys#virtual_value`, is a role input (section 3.4).

How many rules bind on Brick alone depends on what is counted. Today 80 of 137 rules have every
input on a Brick class. After the rename:

| Every input of the rule is | Rules |
|---|---|
| directly on a Brick 1.5.0 class | 88 |
| on a Brick class or a flow-position subclass of one | 91 |
| on a Brick class or a role input typed by a Brick parent | 96 |
| any of the three | 99 |

The first draft of this note said 95; no definition tried here gives that number. The answer to
Q2 (section 3.2) accounts for one rule in each row: `sys#demand_override_active` is read by
SYS-0004 alone.

20 points share a class with another point of their family once the alias `vav#vav_dat` uses is
resolved: 12 are told apart by the equipment or part they belong to, and 8 by position on a flow
path. Two more points get a flow-position class without sharing one today
(`erv#erv_oa_leaving_temp`, `rtu#cond_leaving_temp`). The counts on #123 (22, 12 and 10) counted
those two among the sharing points. Nine rules read both members of a pair: AHU-0016, AHU-0025,
AHU-0029, FCU-0007, FPB-0003, FPB-0006, HX-0002, SYS-0008 and VAV-0009.

## 3. The input name

### 3.1 Form (proposed)

A boundary input name is one of two forms.

```
<Class>                    Supply_Air_Flow_Sensor
<Class>__<Qualifier>       Valve_Position_Command__Heating_Valve
```

- `<Class>` is the local name of a point class: a Brick 1.5.0 class under `brick:Point`, or a class
  of the library's extension. It is written exactly as the ontology spells it, capitals and
  underscores included.
- `__` (two underscores) separates the class from the qualifier. No Brick 1.5.0 class name holds
  two underscores in a row, and rule N-B2 below keeps extension names clear of it, so a name
  splits in exactly one way.
- `<Qualifier>` is present exactly when section 3.3 or 3.4 requires it. A name with a qualifier
  that no rule requires is refused, so the same point is never spelled two ways.
- The name carries no namespace. The dictionary says which ontology the class belongs to
  (section 5). The extension's identifier is a URN today and may move. It is in nine tracked files
  today (among them `SCHEMA.md`, the pin record and the vocabulary), and section 5 copies it into
  each dictionary's `namespaces`. A host reads it from the pin record (`local.namespace`), or from
  a dictionary's `namespaces`, which is held equal to it, and never types it. It is never written
  inside a graph, a card or a vector file.

**Checked (Q1).** The engine's authoring crate accepts these names and limits their length. At
engine `development` commit `21ef42e`, `crates/leverage/oce-author/src/identifier.rs` defines an
authored name, a boundary input included, as `[A-Za-z_][A-Za-z0-9_]*`, at most 64 bytes
(`MAX_IDENTIFIER_BYTES`), and not a Modelica reserved word or a text-form keyword. Capitals and a
double underscore are inside that pattern. The text-form keywords include three capitalised type
names (`Real`, `Integer`, `Boolean`), and the non-finite words are matched in any case; none of the
155 names enumerated for this note equals a reserved word or a keyword (section 13). The limit is
real: the longest name in this note is 58 bytes, 6 short of it. Rule N-B11 below holds every input
name to it. The check was read from the source at that commit; it was not run through `oce`, which
the present `ENGINE_PIN` does not have.

### 3.2 Which class (proposed)

| # | Rule |
|---|---|
| N-B1 | The class is the most specific class that is true of the point. A fan status is `Fan_On_Off_Status`, not `On_Off_Status`. |
| N-B2 | An extension class name is written as Brick writes one (words with a capital first letter, joined by single underscores, ending in the kind of point, such as `_Sensor`, `_Status`, `_Setpoint` or `_Command`), holds no double underscore, and is not the local name of any class in the pinned Brick release, deprecated classes and aliases included. |
| N-B3 | No deprecated class and no alias. Where Brick declares two names for one class, the name is the one Brick does not mark with `brick:aliasOf`. `Discharge_Air_Temperature_Sensor` is an alias of `Supply_Air_Temperature_Sensor`, so a terminal unit's discharge sensor is `Supply_Air_Temperature_Sensor`, qualified by its equipment where its dictionary also holds the air handler's (N-B6a). |
| N-B4 | Water is entering and leaving, never supply and return. Brick 1.5 added `Supply_` and `Return_` water classes beside the `Entering_` and `Leaving_` ones; they are not aliases, and the library uses entering and leaving throughout. |
| N-B5 | Air at an air handler or a terminal is supply air at the class level, never discharge air (N-B3). |
| N-B11 | An input name, qualifier included, is at most 64 bytes, the engine's limit for an authored name. An extension class is named so that its qualified forms fit. |

The four replacements: `Chilled_Water_Supply_Flow_Sensor` to `Leaving_Chilled_Water_Flow_Sensor`,
`Hot_Water_Supply_Flow_Sensor` to `Leaving_Hot_Water_Flow_Sensor`,
`Zone_Air_Heating_Temperature_Setpoint` to `Heating_Zone_Air_Temperature_Setpoint`, and
`Zone_Air_Cooling_Temperature_Setpoint` to `Cooling_Zone_Air_Temperature_Setpoint`.

Eight points have no class today and take a Brick class: `ahu#operating_state` and
`fcu#operating_state` on `Operating_Mode_Status`; `hp#thermal_power`, `hw#thermal_power` and
`hx#heat_transfer_rate` on `Thermal_Power_Sensor`; `tower#oa_wetbulb` on
`Outside_Air_Wet_Bulb_Temperature_Sensor`; and `sys#occ_scheduled` and `vav#occ_scheduled` on
`Occupied_Mode_Status`. **Checked:** all four classes exist in Brick 1.4.4 as well as in 1.5.0,
none deprecated and none an alias. The dictionaries left these points without a class because the
host computes them, not because Brick 1.4.4 lacked the class.

**Settled (Q2, owner decision of 2026-11-29).** The schedule inputs take `Occupied_Mode_Status`,
a near fit that is accepted. `sys#demand_override_active` does not take `Overridden_On_Status`:
Brick defines that class as equipment turned on while the schedule says off, which is narrower
than a demand-response override. It gets a local extension class, placeholder name
`Demand_Override_Status`. Section 12 asks whether that class is declared under Brick's
`Overridden_Status`.

### 3.3 The component qualifier

**Settled (owner decision of 2026-11-29).** A point that belongs to a part of the equipment the
rule is applied to always carries the part's class as its qualifier, whether or not another point
of the dictionary shares its class. A name therefore does not change when a dictionary gains a
point: adding a return fan's status to `ahu` leaves `Fan_On_Off_Status__Supply_Fan` as it is.

| # | Rule |
|---|---|
| N-B6 | A point that belongs to a part of the equipment carries a component qualifier, always. A point that belongs to no part carries none, unless N-B6a applies. The dictionary entry says which case holds (`component`, section 4), so the name follows from the entry and a lint compares the two. |
| N-B6a | **Proposed, and open (section 12).** A qualifier that names the equipment itself, or the equipment that serves it, is used only where two points of one dictionary would otherwise have the same name. Three points have one today (the second table below). |
| N-B7 | A component qualifier is a class of the pinned Brick release under `brick:Equipment`, or an extension equipment class, by the same rules N-B1 to N-B3. |
| N-B8 | The qualifier names equipment the point is related to in the site model. For a part, the point is a point of that part (`brick:isPointOf`), and the part is a part of the equipment the rule is applied to. Which relationship the other qualifiers stand for is open (section 12). |

N-B6 and N-B10 do not overlap: a role input's qualifier is a role and starts with a lower-case
letter (N-B9), and a role input has no component.

**Proposed: the part each point belongs to.** 38 points belong to a part. The longest of their
names is 49 bytes.

| Part (qualifier) | Points | Input names |
|---|---|---|
| `Heating_Valve` | `ahu#htg_vlv_cmd`, `fcu#htg_vlv_cmd` | `Valve_Position_Command__Heating_Valve` |
| `Cooling_Valve` | `ahu#clg_vlv_cmd`, `fcu#clg_vlv_cmd` | `Valve_Position_Command__Cooling_Valve` |
| `Reheat_Valve` | `fpb#rht_vlv_cmd`, `sys#rht_vlv_cmd`, `vav#rht_vlv_cmd` | `Valve_Position_Command__Reheat_Valve` |
| `Isolation_Valve` | `hx#control_valve_cmd`, `hx#control_valve_position` | `Valve_Position_Command__Isolation_Valve`, `Valve_Position_Sensor__Isolation_Valve` |
| `Outside_Damper` | `ahu#oa_dmpr_cmd`, `rtu#oa_dmpr_cmd` | `Damper_Position_Command__Outside_Damper` |
| `Damper` | `vav#zone_dmpr_pos` | `Damper_Position_Sensor__Damper` |
| `Supply_Fan` | `ahu#sf_cmd`, `rtu#sf_cmd`; `ahu#sf_status`, `rtu#sf_status`, `sys#sf_status`; `ahu#sf_speed` | `Start_Stop_Command__Supply_Fan`, `Fan_On_Off_Status__Supply_Fan`, `Speed_Sensor__Supply_Fan` |
| `Exhaust_Fan` | `sys#ef_status` | `Fan_On_Off_Status__Exhaust_Fan` |
| `Fan` | `fcu#fan_cmd`, `fpb#fan_cmd`; `fcu#fan_status`, `fpb#fan_status`; `fpb#fan_airflow` | `Start_Stop_Command__Fan`, `Fan_On_Off_Status__Fan`, `Air_Flow_Sensor__Fan` |
| `Cooling_Tower_Fan` | `tower#tower_fan_cmd`, `tower#tower_fan_status`, `tower#tower_fan_speed` | `Start_Stop_Command__Cooling_Tower_Fan`, `Fan_On_Off_Status__Cooling_Tower_Fan`, `Motor_Speed_Sensor__Cooling_Tower_Fan` |
| `Collection_Basin_Water_Heater` | `tower#tower_basin_heater_cmd`, `tower#tower_basin_heater_status` | `Start_Stop_Command__Collection_Basin_Water_Heater`, `On_Off_Status__Collection_Basin_Water_Heater` |
| `Compressor` | `hp#comp_cmd`; `hp#comp_status`, `rtu#comp_status`; `rtu#comp_stage`; `hp#elec_power` | `Start_Stop_Command__Compressor`, `On_Off_Status__Compressor`, `Stages_Status__Compressor`, `Active_Power_Sensor__Compressor` |
| `Hot_Water_Pump` | `hw#hw_pump_status`, `hw#hw_pump_vfd_speed` | `Pump_On_Off_Status__Hot_Water_Pump`, `Motor_Speed_Sensor__Hot_Water_Pump` |
| `Heat_Exchanger` | `erv#erv_recovery_cmd`, `erv#erv_recovery_status` | `Start_Stop_Command__Heat_Exchanger`, `On_Off_Status__Heat_Exchanger` |

The assignment was made by reading each entry's description and notes. It is the part of this
section the review should check point by point. Points on the equipment's own air or water
streams (a supply air temperature, a leaving water temperature) belong to no part. A computed
value under the derived-value parent belongs to no part. The flow-position classes of section 3.5
say where the point sits in their own name and carry no qualifier.

**Proposed: the three qualifiers that are not parts (N-B6a).**

| Family | Today | Proposed input name | The qualifier names |
|---|---|---|---|
| erv | `erv_oa_entering_temp` | `Outside_Air_Temperature_Sensor__Energy_Recovery_Ventilator` | the equipment itself |
| erv | `oat` | `Outside_Air_Temperature_Sensor` | nothing: the site's outdoor air |
| vav | `vav_dat` | `Supply_Air_Temperature_Sensor__Variable_Air_Volume_Box` | the equipment itself |
| vav | `sat` | `Supply_Air_Temperature_Sensor__Air_Handling_Unit` | the equipment that serves it |

**Checked (Q3).** Each qualifier in both tables was looked up in the Brick 1.5.0 release file by
script (section 13). All fourteen part qualifiers, and `Variable_Air_Volume_Box` and
`Air_Handling_Unit`, are Brick classes under `brick:Equipment`, not deprecated and not aliases.
Four of them have aliases: `Supply_Fan` (`Discharge_Fan`), `Heat_Exchanger` (`HX`),
`Variable_Air_Volume_Box` (`VAV`) and `Air_Handling_Unit` (`AHU`, `Air_Handler_Unit`); the name
used is the one Brick does not mark with `brick:aliasOf` (N-B3). Brick 1.5.0 has no basin heater
class other than `Collection_Basin_Water_Heater`, and no class for an energy recovery ventilator
at all (`Heat_Wheel` is one kind of recovery device, not the unit), so
`Energy_Recovery_Ventilator` is an extension equipment class. `Heat_Exchanger` is the Brick class
above `Heat_Wheel` and `Plate_Heat_Exchanger`, which is why it is proposed for the ERV's recovery
device.

How Brick arranges the valve classes matters to a host that matches by subclass (section 12).
`Hot_Water_Valve` and `Reheat_Valve` are subclasses of `Heating_Valve`. `Cooling_Valve` has no
subclass: `Chilled_Water_Valve` is under `HVAC_Valve` and `Water_Valve`, not under
`Cooling_Valve`.

### 3.4 Role inputs (proposed)

Ten inputs name a role, not a point. The class is a Brick parent class and the qualifier is the
role, in lower case, which no class name is.

| Today | Proposed input name |
|---|---|
| `sys#sensor_value` | `Sensor__subject` |
| `sys#sensor_value_a`, `sys#sensor_value_b` | `Sensor__primary`, `Sensor__redundant` |
| `sys#physical_sensor`, `sys#virtual_value` | `Sensor__physical`, `Sensor__virtual` |
| `sys#equip_active` | `Status__owning_equipment` |
| `ahu#actuator_cmd`, `ahu#actuator_pos` | `Position_Command__subject`, `Position_Sensor__subject` |
| `vfd#vfd_process_value`, `vfd#vfd_process_sp` | `Sensor__process`, `Setpoint__process` |

`sys#virtual_value` is a role input whose value the host computes. It is named and counted as a
role input, its class is the Brick class `Sensor` like the other sensor roles, and its entry
carries a `derivation` (section 4). It is not one of the 28 points under the derived-value parent.

| # | Rule |
|---|---|
| N-B9 | A role input's qualifier starts with a lower-case letter, is snake case and holds no double underscore. A component qualifier starts with a capital. The first letter after `__` therefore says which kind the input is. |
| N-B10 | A role input always carries a qualifier, also when it is the only input of its class in the rule. A bare parent class such as `Sensor` is never an input name. |

Eight rules read a role input, and seven of them read two: AHU-0020, SYS-0005, SYS-0006,
SYS-0009, VFD-0002, VFD-0003 and VFD-0004. SYS-0010 reads one. How a rule with two role inputs is
applied is open (section 12).

### 3.5 Extension classes (proposed names)

The names are placeholders until the extension's class list is fixed. Who fixes it, and how it
fits the vocabulary file the library already tracks, is open (section 12). The form is fixed
here; the list is fixed before the rename pull request starts.

Measured points Brick cannot name, 11 points in 9 classes: `Bypass_Status`, `Chiller_Load_Sensor`,
`Compressor_Discharge_Refrigerant_Temperature_Sensor`, `Defrost_Status`, `Demand_Override_Status`
(Q2), `Firing_Rate_Sensor`, `Frost_Protection_Status`, `Liquid_Line_Refrigerant_Temperature_Sensor`
and `Suction_Refrigerant_Temperature_Sensor`.

Flow-position classes, 10 points. Eight are subclasses of the Brick class the point has today.
Two (`erv_oa_leaving_temp` and `cond_leaving_temp`) have no class today and go under
`Air_Temperature_Sensor`.

| Family | Today | Proposed class | Brick parent |
|---|---|---|---|
| fpb | `rht_coil_entering_temp` | `Reheat_Coil_Entering_Air_Temperature_Sensor` | `Air_Temperature_Sensor` |
| fpb | `rht_coil_leaving_temp` | `Reheat_Coil_Leaving_Air_Temperature_Sensor` | `Air_Temperature_Sensor` |
| erv | `erv_oa_leaving_temp` | `Recovery_Leaving_Outside_Air_Temperature_Sensor` | `Air_Temperature_Sensor` |
| rtu | `cond_leaving_temp` | `Condenser_Leaving_Air_Temperature_Sensor` | `Air_Temperature_Sensor` |
| hx | `primary_entering_temp`, `secondary_entering_temp` | `Primary_…` and `Secondary_Entering_Water_Temperature_Sensor` | `Entering_Water_Temperature_Sensor` |
| hx | `primary_leaving_temp`, `secondary_leaving_temp` | `Primary_…` and `Secondary_Leaving_Water_Temperature_Sensor` | `Heat_Exchanger_Leaving_Water_Temperature_Sensor` |
| hx | `primary_flow`, `secondary_flow` | `Primary_…` and `Secondary_Water_Flow_Sensor` | `Entering_Water_Flow_Sensor` |

Computed values, 28 points, each a class under the extension's derived-value parent. Seven of them
(the saturation temperatures in `chw`, `hp` and `rtu`, and `hw#fuel_power`) are computed on most
sites and reported directly by some controllers; the class is the same either way and the site
model says which. The other 21 are aggregates across equipment, fitted baselines and expected
values. Their names follow N-B2 and say what the value is, not how it is made
(`Maximum_Zone_Damper_Position`, `Expected_Pump_Power`). The 28 names are not listed in this note,
so their lengths and collisions are not checked yet (section 12 lists the points).

## 4. What becomes of the point dictionaries

**Proposed: the dictionaries stay**, one per family, as the record of what a rule's input means.
They are not folded into the bundle: a point is shared by many rules, and the unit, the 223
pattern and the derivation are facts about the point.

What changes in `points/<family>.points.json`, in place, at revision 1:

| Field | Today | Proposed |
|---|---|---|
| `name` | The library's snake-case name. | The input name of section 3. It is the key cards, graphs and vectors use. |
| `label` | none | **Settled in substance (owner decision of 2026-11-29); the field name is proposed.** A short display label, unique within the dictionary: today's snake-case name. Diagrams show it. It identifies nothing: no tool resolves an input by its label. |
| `brick` | A Brick local name, or `null`. | Removed. Replaced by `class`. |
| `class` | none | `{ "ontology": "brick" \| "ocl", "name": "<Class>" }`. `name` equals the part of the input name before `__`. Never null. |
| `component` | none | Required on every entry. `null` says the point belongs to no part and has no other component qualifier. Otherwise `{ "ontology": …, "name": "<Qualifier>", "relation": "part" \| … }`, and the input name carries that qualifier. `relation` is `part` for the 38 points of section 3.3; its other values wait on section 12. A role input has `component: null`. |
| `role` | none; role points have `brick: null` and `s223: null`. | Present exactly when the input name has a role qualifier: the role, and one sentence on what the host binds. |
| `derived` | `true` on a host-computed point; the derivation is prose in `notes`. | Replaced by `derivation`: `{ "function": "<name>", "inputs": ["<input name>", …] }`, on every point under the derived-value parent, on `sys#virtual_value` and on the four computed points that keep a Brick class by the decision of 2026-11-28. Section 12 asks about four more computed points and about the shape of `inputs`. |
| `notes` | Free text. | Rewritten where it is no longer true: 77 entries cite "Brick 1.4.4" and more than 60 cite another point by its old name. |
| `unit`, `qudt_unit`, `kind`, `s223`, `provisional`, `description` | as today | Unchanged. |

With `component` required and never omitted, "a qualifier exactly where required" is a lint: the
name has a component qualifier exactly when `component` is not null, and the qualifier equals
`component.name`. Whether an entry is right to say `null` is for a reader. A site's outdoor air
temperature and the points of a zone have `component: null`; how a host finds them is open
(section 12).

The old names stop being identifiers. No file maps an old name to a new one and no tool reads the
old shape: formats change in place (standing rule 4). The old names do stay in the tree as display
labels (`label`). The rename pull request holds the full old-to-new table in its description and
`CHANGELOG.md` lists the rules by id.

**Settled (Q4, owner decision of 2026-11-29): same-name aliases are dropped; an import is
enough.** An alias exists today so a family can use a `zone` point under the family's own bare
name. After the rename the bare name is the class name in both files, so an alias would have the
same name on both sides and say nothing.

**Proposed, following from Q4.** A bare name resolves as a concrete point of the family
dictionary or of a dictionary it imports. A name that more than one of those dictionaries defines
is refused as ambiguous, so the order in which they are searched does not matter. The `aliases`
key goes away unless the rename finds a point that must keep a different name on each side; none
is known. #108 brings the twelve dictionaries that have no `aliases` key today to one shape with
an empty `aliases` list (`zone` has one already); the rename pull request removes the key. Two
dictionaries carry non-empty aliases today, four in all, each a same-name alias of a `zone` point:
`sys` has `occ_sensor`, and `vav` has `zone_temp`, `zone_temp_sp_htg` and `zone_temp_sp_clg`.
#108 converts them unchanged. Under Q4 the rename pull request drops all four: `sys` and `vav`
already import `zone`, so the four renamed `zone` points resolve through the import under P-5 as
proposed here, and no rule's input changes because of it.

**Checked: one class does not always carry one unit.** `Thermal_Power_Sensor` is kW on
`hp#thermal_power`, `hw#thermal_power` and `hx#heat_transfer_rate`, and tons on
`chw#chiller_tons`. `Outside_Air_Temperature_Sensor` is written `°C` in five dictionaries and
`degC` in three, with one QUDT unit (`DEG_C`). **Proposed:** the unit belongs to the dictionary
entry, so two families may differ, and the book says so on the point's page; the two spellings of
one unit are made one.

## 5. The ontology pin, and how the data reaches a host

`routines/ontology/ontology-pins.json` is already the one authority for ontology versions (P-6).
It already holds, for Brick, the release, the commit, the asset URL and a SHA-256 digest, and for
QUDT the tag, the commit and a digest per file.

**Proposed:**

- It names Brick **1.5.0** and QUDT **3.3.0**, the version Brick 1.5.0 imports. The dictionaries
  and `SCHEMA.md` say 1.4.4 and 3.1.4 today. The Brick block's values change (release, commit,
  URL, digest), and so do the QUDT block's (tag, commit, and the path, blob id and digest of the
  quantity-kind file and of the unit file).
- The gate fetches `Brick.ttl` by its digest into the untracked `target/` directory, as it fetches
  mdBook, and fails on any other bytes. The file is not committed. Brick is BSD-3-Clause.
- The re-pin, the fetch and the extension class list are **a separate issue, not filed yet**. It
  names the source, the licence and the pin, as standing rule 8 asks, and lands before the rename
  pull request.
- `tools/lint/point_semantics.py` loads that file and checks every `class` and `component` with
  `ontology: brick`: the class exists, is under `brick:Point` (or `brick:Equipment` for a
  component), carries no `owl:deprecated true` and no `brick:aliasOf`. This replaces today's
  review-by-reading (P-8, `reader`) for Brick terms. `rdflib` and `pyshacl` are already among the
  pinned Python requirements (`tools/lint/requirements-routine-schemas.txt`), so no new
  requirement is needed.
- The same lint checks every `ontology: ocl` name against the tracked extension vocabulary and
  applies N-B2. Which file that is depends on section 12, item 7.
- The 223 terms keep their present pin and their present `reader` status. Whether ASHRAE 223 is
  published, and under what licence, is not confirmed, so no 223 file is fetched or committed.

**Settled (owner decision of 2026-11-29).** The dictionaries, the pin record and the extension
vocabulary reach a host through the data package, in a pull request of its own after the package
lands (#128; the package is #125). A host reads the extension namespace identifier from that data
and never types it into its own code.

**Proposed, following from it.** A dictionary's `namespaces` gains the extension's identifier,
equal to `local.namespace` in the pin record (P-6 already holds `namespaces` to the pin record).
A host that reads a dictionary alone can then resolve `ontology: ocl` without a second file.

**Settled (Q5, owner decision of 2026-11-29).** The two differential pressure points,
`pmp#pump_dp` and `chw#dp_sp`, take the QUDT kind `Pressure`; the Brick class and the 223 pattern
say that the value is a difference. **Checked:** `PressureDifference`, which the two points use
today, is in neither the QUDT 3.3.0 quantity-kind file nor the 3.1.4 file the repository pins
(whose digest matches the pin record), so the two entries have been wrong since the 3.1.4 pin.
`Pressure` is in both files. The dictionary lint checks Brick terms only; checking QUDT terms
against the pinned files would have caught this and is proposed with the re-pin.

**Settled (Q6, owner decision of 2026-11-29).** Brick and the dictionaries' 223 patterns disagree
on the kind of a percent signal (Brick: `Position`, `Speed`; the dictionaries:
`DimensionlessRatio`). The dictionary keeps the 223 pattern's kind, and the lint does not compare
it with Brick's.

## 6. Changes to `SCHEMA.md`

Made in the rename pull request, with the corpus, as standing rule 4 requires.

| Rule | Change |
|---|---|
| P-1 | The closed key set loses `aliases`. |
| P-2 | Rewritten. A point's canonical identity stays `points/<family>.points.json#<name>`; `name` is an input name in the form of section 3. The snake-case and suffix convention (`_sp`, `_cmd`, `_status`, `_fbk`) is removed: the class says what the point is. `label` is added, with its uniqueness check. |
| P-4, P-5 | Rewritten (Q4). P-4's alias rules are removed with the `aliases` key. P-5: a bare name resolves as a concrete point of the family dictionary or of a dictionary it imports; a name defined in more than one of them is refused. Both resolvers take the change: `tools/point_resolution.py` and `tools/verify/src/point_resolution.rs`. |
| P-6 | The rule is unchanged. The values in the pin record change with the re-pin (section 5), and `namespaces` gains the extension's identifier. |
| P-7 | Rewritten for `class`, `component`, `role` and `derivation`. The direction rule (a command or a setpoint maps to an actuatable property) stays. |
| P-8 | Brick terms move from `reader` to the lint of section 5. 223 terms stay `reader`. |
| Role points, `derived: true` | Both paragraphs are replaced by the `role` and `derivation` fields. The exception "a role entry has `brick: null`" ends: every entry has a class. |
| New: N-B1 to N-B11 | Added under the point dictionaries, each with its check. Lint: the form of a name (3.1), N-B2, N-B3, N-B6 as far as "the name agrees with `component`", N-B6a as far as "a non-part qualifier appears only where two points of one dictionary would otherwise share a name", N-B7, N-B9, N-B10, N-B11. `reader`: N-B1, N-B4, N-B5, N-B6a as far as which point of a colliding pair takes the qualifier, N-B8, and whether an entry's `component` is true. |
| C-6 | Unchanged as a rule: `adjudicates.points` is still a subset of the card's `points`, and `tools/verify` still resolves it. The names in it are the new input names (section 7). |
| D rules | New: each boundary input of a rule appears in `diagram.svg` under its dictionary `label`. Checked by `tools/lint/svg_fitment.py` or a lint beside it. D-2 (a label fits its rectangle) is unchanged. |
| C-4, G-7 | Unchanged. The card's `points` are still bare names that resolve in the family dictionary, and still equal the graph's boundary inputs. The names are different names. |
| G-9, G-11 | Unchanged, and still read correctly. The input name is a name. The graph carries no `@brick` tag and no unit; the dictionary holds the class and the unit, and the host feeds the unit the dictionary states. |
| T-2 | Unchanged: a vector names an input bare, as `graph.oce` declares it. |

## 7. What the rename touches

The first draft named the graphs, the cards' `points`, the vectors and the dictionaries. The
rename reaches further. **Checked** by script and `grep` at `fe7060a`.

| Where | What is there today | What the rename does (proposed unless marked) |
|---|---|---|
| `faults/*/*/diagram.svg`, 137 files | Every one of the 365 rule inputs is drawn as a text label with today's name. The fitment lint (D-2) measures each label against its rectangle. | **Settled:** nothing is redrawn. The labels stay and become the dictionary's `label` values; a lint holds the two together (section 6). By the fitment lint's width model most input labels would overflow their rectangles if drawn with the new names (estimated, not run through the lint). |
| Card prose | All 137 card bodies name at least one input in running text or in the equation block. | Prose and equations use the display label, so they do not change. The card's `points` list uses the input name. |
| Card `adjudicates.points` | Six cards list bare input names here: FPB-0005, SYS-0005, SYS-0006, SYS-0009, SYS-0010 and VAV-0010. C-6 requires each to be among the card's `points`, and `tools/verify` resolves them. | Uses the input name, like `points`, so C-6 still holds. |
| `energy_impact.runtime_estimation` | 41 cards name an input in this formula. | Uses the display label, like the prose. |
| `faults/*/README.md`, `playbooks/*.md` | Six family READMEs (`chw`, `hx`, `rtu`, `sys`, `tower`, `vav`) and three playbooks (`chiller-efficiency`, `hydronic-heat-exchanger-faults`, `rtu-compressor-refrigerant`) name points by today's name in backticks. | **Proposed:** the rule that prose uses the display label covers README and playbook prose too, so these do not change. |
| `tools/lint/tests/test_point_resolution.py` | Resolves today's names (`zone_temp`, `occ_sensor`) through the P-4 aliases. | Rewritten with the P-4 and P-5 change. |
| Dictionary `notes` | 77 entries cite "Brick 1.4.4"; more than 60 cite another point by its old name. | Rewritten where no longer true (section 4). |
| `tools/dataset_harness/` | The LBNL adapter, its test and the fixture manifest map dataset columns to input names. | Converted with the rename. #108 lists the harnesses as callers converted in L4 (#109); the rename pull request says which of the two changes them. |
| `tools/simharness/harness.py` | Builds vector files with input names written in the script. | As for the dataset harness. |
| `tools/book/generate.py` and its test | Builds page anchors and point pages from the point name. | Anchors are built from the input name; the page shows the label beside it. |
| `tools/point_resolution.py`, `tools/verify/src/point_resolution.rs` | Two resolvers that implement P-4 and P-5. | Both take the P-5 change, or the one the conversion has not removed by then does. |
| `tools/lint/point_semantics.py` and its tests | Hold reviewed mappings by point name (P-7). | Rewritten for the new fields. |

## 8. Sequence

**Settled (owner decision of 2026-11-29): the rename is its own pull request, right after #108.**

1. This note is reviewed and ruled on. What remains for the review is every statement marked
   proposed and every question in section 12.
2. The separate issue of section 5 lands: the re-pin to Brick 1.5.0 and QUDT 3.3.0, the fetch of
   the Brick file, and the extension class list. This step is open: tracking issue #105 places
   the Brick 1.5 and QUDT 3.3 pass in L6, outside the milestone (section 12, item 13).
3. #107 runs as planned, on the present names. It converts three fault bundles (AHU-0004,
   AHU-0016, AHU-0022) and two routine bundles by hand and stamps them. It proves the bar; it is
   not the rename.
4. #108 runs as its issue says: a mechanical conversion with no term, unit or Brick class change,
   and 1,760 fault scenarios before and after. Its conversion set leaves out the three fault
   bundles #107 already converted. The dictionaries reach one shape there, with their content
   untouched.
5. The rename pull request applies this note to all 137 fault bundles, the three from #107
   included: the dictionary fields, the renamed inputs in every graph, card `points` list and
   vector file, the lints, and the `SCHEMA.md` changes of section 6. The two routine bundles are
   not touched.
6. #124 (clearing time and parameter ranges) is a change of its own, after its own design note.
   It is not part of #108 and not part of the rename pull request, because it adds scenarios and
   may change graphs. Its issue text, which places it in the same change as the rename, is
   amended to match.

A fault rule's content id therefore changes more than once: in #107 or #108, again in the rename
pull request, and again where #124 changes a graph. The decision of 2026-11-28 wanted one
generation of packs. **Proposed:** that aim is kept by making no release between #108 and the
rename pull request.

**Proposed proof that the rename changed no behaviour.** It is run on the rename pull request
alone, which is why the rename is separate. In a vector file only input keys change. For every
scenario, every boundary output at every tick has the value it had before the rename, compared
exactly, and the scenario total is the same before and after. A scenario that differs is a finding
(standing rule 1), not something to adjust.

**Open: what runs that proof** (section 12, item 14). Comparing every output at every tick needs a
tool that exports them, and standing rule 5 bars writing one here. At engine `development` commit
`21ef42e`, the replay library `oce-replay` keeps a per-frame trace (`Trace`, one row per attempted
frame with one cell per output), but no `oce` command and no receipt was found that writes every
output at every tick (read with `git grep`; not run). So the proof needs either an engine
capability that does this, consumed at `ENGINE_PIN`, or an engine issue filed and landed first.

## 9. What a host may rely on afterwards

These hold whatever section 12 decides.

- An input name is stable: it changes only when the point's class or part changes, never because
  another point was added to a dictionary. (While N-B6a is collision-driven, any name that carries
  no part qualifier is the exception until section 12 is answered: a point of the same class added
  to its dictionary can give a plain name a qualifier, and one removed can take an N-B6a qualifier
  away.)
- The dictionary entry for an input says its class and the class's ontology, its part if it has
  one, its role if it is a role input, its unit, and its derivation if the host computes it.
- The extension namespace identifier is read from the pinned data (section 5), never typed.
- An input whose entry has a `derivation` is produced by the host from the listed inputs, unless
  the site model marks the point as measured.

How a host finds the point for an input in a site model (by which relationship, and whether by
exact class or by subclass) is not settled here; section 12 lists what is open.

## 10. Consequences recorded

All 137 fault content ids change in the rename pull request; `CHANGELOG.md` lists them by rule id.
The routine bundles are untouched, as the issue's do-not-touch list requires. Rule logic, vectors'
expected outputs, tolerances and `ENGINE_PIN` are not changed by the rename.

This note adds `docs/design/`, a directory the repository layout table in `AGENTS.md` does not
list. Whether design notes live there is for the review.

## 11. Decisions and checks

Owner decisions. The first group is recorded on #123 in two comments of 2026-11-28. The second
group was taken by the owner on decision cards on 2026-11-29 and is recorded on #123 in a comment
of that date.

| # | Question | Answer | Decided |
|---|---|---|---|
| | The six statements at the head of section 1 | As listed there. | 2026-11-28 |
| Q2 | Accept the two near-fit Brick classes? | `Occupied_Mode_Status` for the schedule inputs; a local class for the demand override. | 2026-11-29 |
| Q4 | Keep same-name aliases? | No. An import makes the imported names resolvable. | 2026-11-29 |
| Q5 | Quantity kind for the two differential pressure points? | QUDT `Pressure`. | 2026-11-29 |
| Q6 | Whose quantity kind for percent signals? | The 223 pattern's; the lint does not compare it with Brick's. | 2026-11-29 |
| S1 | When does the rename land? | In its own pull request right after #108. #108 stays mechanical and #124 is separate. Replaces the timing decision of 2026-11-28. | 2026-11-29 |
| S2 | When does a point carry a component qualifier? | Always, when it belongs to a part of the equipment. | 2026-11-29 |
| S3 | What do diagrams show? | Short display labels held in the dictionary. No diagram is redrawn. | 2026-11-29 |
| S4 | How do the dictionaries and the extension vocabulary reach a host? | Through the data package, in a follow-up to it (#128). | 2026-11-29 |

Checks made for this note:

| # | Question | Answer |
|---|---|---|
| Q1 | Does the engine accept these boundary names? | Yes, up to 64 bytes. Read from `oce-author`'s identifier rules at engine commit `21ef42e`; not run through `oce`. Adds N-B11. |
| Q3 | Is each component qualifier a Brick class? | The fourteen part qualifiers and two of the three others are. An energy recovery ventilator has no Brick class and becomes an extension equipment class. |

## 12. Open for review

None of these is decided. Each is stated with the evidence and the choices seen so far.

**1. How is a rule with role inputs applied?** Section 1 says a role input's rule "is applied once
per matching point". Seven rules read two role inputs each, and the two must go together: a
redundant pair (SYS-0005), a physical sensor and its virtual twin (SYS-0006), a sensor and its
owning equipment's status (SYS-0009), an actuator's command and position (AHU-0020), a drive's
process value and setpoint (VFD-0002 to VFD-0004). Matching each input on its own does not say
which sensor goes with which. Choices: (a) the deployment names each tuple, and "once per matching
point" holds only for rules with one role input (SYS-0010); (b) each such rule states the
relationship that pairs its inputs, so a host can find the tuples in the model.

**2. Which relationship does a qualifier stand for, and how are site and zone points found?** A
part qualifier means the point is a point of a part of the equipment. The other three qualifiers
mean something else: the equipment itself (`…__Variable_Air_Volume_Box`,
`…__Energy_Recovery_Ventilator`) and the equipment that serves it (`…__Air_Handling_Unit` on a
terminal). Unqualified `Outside_Air_Temperature_Sensor` is in eight dictionaries and is a point of
the site, not of the equipment; the four `zone` points belong to a space. Choices: (a) the
dictionary's `component.relation` names the relationship from a short closed list (part, own
equipment, serving equipment), and a second field says a point belongs to the site or the zone;
(b) only parts are qualified, and the three other cases get flow-position or equipment-specific
extension classes instead. The same question decides whether N-B6a stays collision-driven, which
leaves those three names unstable in the way the owner's decision removed for parts. N-B6a also
does not say which of two colliding points takes the qualifier: in `vav` both do
(`…__Variable_Air_Volume_Box` and `…__Air_Handling_Unit`), in `erv` only one does
(`erv_oa_entering_temp`; `oat` stays plain).

Five of the 38 part points do not fit N-B8 as written ("a part of the equipment the rule is
applied to"), by their dictionaries' own notes. `hw#hw_pump_status` and `hw#hw_pump_vfd_speed`
belong to a hot water pump, which in the plant is a sibling of the boiler, not a part of it.
`sys` is a cross-equipment dictionary with no single owning equipment: `sys#sf_status` is the
supply fan of the air handler paired with an exhaust fan (SYS-0008), `sys#ef_status` the exhaust
fan of that pair, and `sys#rht_vlv_cmd` a zone's reheat valve (SYS-0007); each is a part of
equipment of another family, not of a `sys` equipment. N-B8 is not widened here; which relationship
these five qualifiers stand for is part of this question.

**3. Does a host match a class exactly or by subclass?** The note does not say. With subclass
matching, a site's `Hot_Water_Valve` or `Reheat_Valve` satisfies `…__Heating_Valve`, but a site's
`Chilled_Water_Valve` does not satisfy `…__Cooling_Valve`, because Brick 1.5.0 does not place it
under `Cooling_Valve` (checked, section 3.3). With exact matching neither does. The proposed part
qualifiers mix general and specific classes (`Heating_Valve`, `Reheat_Valve`, `Damper`,
`Outside_Damper`, `Fan`, `Supply_Fan`), so the answer changes which sites bind. One instance:
`vav#zone_dmpr_pos` is proposed with the qualifier `Damper`, while Brick 1.5.0 has `Zone_Damper`,
a subclass of `Damper`; with exact matching a site that types the box's damper `Zone_Damper` does
not bind.

**4. Parts Brick cannot name.** Five points belong to something for which the first pass found no
fitting Brick equipment class. `hp#aux_heat_status` is the status of an auxiliary heat source and
`rtu#htg_status` of a gas, electric or coil heat source; both are left without a part here.
`erv#erv_recovery_cmd` and `erv#erv_recovery_status` are proposed on `Heat_Exchanger`, though the
commanded device may be a wheel drive or a run-around pump. `sys#lighting_status` is
`On_Off_Status` of lighting equipment, in a dictionary with no single owning equipment. Two live
Brick 1.5.0 classes are candidates (checked: declared, not deprecated, not aliases):
`Lighting_Equipment`, under `brick:Equipment`, for `sys#lighting_status`, and `Heating_Coil`, under
`Coil`, for `rtu#htg_status`, though it fits only the coil case. Choices for each: an extension
equipment class, the nearest Brick class (those two included), or no part.

**5. Where is the family's own equipment class recorded?** A dictionary's `equipment` is a key
(`vav`). The Brick class of the equipment a rule is applied to is prose in the dictionary's notes
(`Variable_Air_Volume_Box_With_Reheat` for `vav`; `fpb` has none in Brick). A host would have to
type a table from family to class. Choice seen: a dictionary field holding the equipment class or
classes, checked by the lint of section 5.

**6. What may `derivation.inputs` name, and where are derivation functions defined?** Some
computed points are made from points in no dictionary (a refrigerant pressure behind a saturation
temperature, the damper positions of other equipment behind an aggregate). `function` is a name
with no list behind it. Choices: inputs may name a class with no dictionary entry; or every input
gets an entry; and the functions are listed in the extension vocabulary or in a file of their own.

**7. Who owns the extension classes, and how do they fit the tracked vocabulary?** The first draft
said the class list is fixed by a vocabulary outside this repository. The library already tracks
`routines/ontology/ocl-vocabulary.ttl`, with its digest in the pin record and its own classes
`DerivedSignal`, `SoftwareSignal` and `DerivedAggregate`. The "one derived-value parent" of
section 1 is not yet reconciled with them. Choices: the classes of this note are added to that
file, with `DerivedSignal` as the parent; or they live in a second file with its own pin.

**8. Four computed points that take a Brick class lose their marker.** `ahu#operating_state`,
`fcu#operating_state`, `sys#occ_scheduled` and `vav#occ_scheduled` are `derived: true` today and
take a Brick class. They are not among the four points the decision of 2026-11-28 names, so as
proposed they carry no `derivation` and read as measured. Choices: give them a `derivation` too;
or accept that the site model says which.

**9. Is the demand override class declared under `Overridden_Status`?** Q2 settled a local class.
Brick 1.5.0 (and 1.4.4) has `Overridden_Status`, not deprecated, the parent of
`Overridden_On_Status`, defined as an expected operating status that has been overridden;
`ahu#override_active` already uses it. Declaring `Demand_Override_Status` a subclass of it would
let a point a site typed `Overridden_Status` be found by subclass (question 3). This refines Q2;
it does not reverse it.

**10. Brick classes that are too long.** Twelve Brick 1.5.0 classes are themselves longer than 64
bytes (the longest is 73), and 250 are longer than 40. A point on such a class cannot be an input
name at all, and a qualifier adds to the length. No point of the library uses one today. The note
has no rule for the day one does.

**11. The four heat-exchanger temperature points no rule reads.** `hx#primary_entering_temp`,
`hx#primary_leaving_temp`, `hx#secondary_entering_temp` and `hx#secondary_leaving_temp` each get
an extension class, and no rule reads them. Choices: keep them, as playbook evidence; or leave
them out of the rename until a rule needs them.

**12. The 28 computed-value class names.** They are not written down, so N-B2 and N-B11 are not
checked for them. The points: `ahu#clg_vlv_baseline`, `ahu#expected_mode`,
`ahu#zone_dmpr_fraction_open`, `ahu#zone_dmpr_high_avg`, `ahu#zone_dmpr_low_avg`,
`ahu#zone_dmpr_pos_max`, `ahu#zone_reheat_fraction`, `chw#chw_valve_max`, `chw#cond_sat_temp`,
`chw#evap_sat_temp`, `fpb#fan_airflow_expected`, `fpb#primary_airflow_reference`,
`fpb#rht_delta_t_expected`, `hp#cond_sat_temp`, `hp#evap_sat_temp`, `hw#boiler_stage_count`,
`hw#fuel_power`, `hw#hw_plant_load_fraction`, `hx#effectiveness`, `hx#effectiveness_expected`,
`pmp#pump_kw_expected`, `rtu#cond_sat_temp`, `rtu#cond_split_baseline`, `rtu#evap_sat_temp`,
`sys#ahu_clg_vlv_max`, `sys#ahu_htg_vlv_max`, `vav#satisfied_zone_fraction` and
`vav#zone_temp_neighbor_median`.

**13. How does the re-pin fit tracking issue #105?** #105 lists L6 ("Brick 1.5 and QUDT 3.3 pass,
semantic records in every bundle") outside the milestone, waiting on engine M8 and `oce-bind`, and
says that in the milestone names and layout change once. The separate re-pin issue of section 5
pulls part of L6 forward (the pins, the fetch, the Brick lint), and the rename changes names a
second time after #108. Section 8 places the re-pin before #107 and #108; nothing yet says whether
it may land before #108, only after it, or must wait for L6. Choices seen: amend #105 to take the
re-pin into the milestone and say where it lands relative to #108; or keep L6 as #105 states it,
which moves the re-pin, and with it the Brick lint of section 5, out of this sequence.

**14. What tool proves the rename changed no behaviour?** Section 8 asks for every boundary output
at every tick to compare exactly before and after. The engine's `oce-replay` library keeps such a
trace, but no `oce` command or receipt found at engine commit `21ef42e` exports it, and standing
rule 5 bars writing one here. Choices seen: an existing engine capability, if one is found, named
in the rename issue and consumed at `ENGINE_PIN`; or an engine issue for one, landed before the
rename pull request.

## 13. How the checks were made

The counts of sections 2 to 4 and 7 were made by script over the tracked files at `fe7060a`: the
15 dictionaries, the boundary inputs of the 137 `rule.cxf.jsonld` files (which equal the cards'
`points` lists), the cards and the diagrams. The 155 input names that can be written today (all
but the 28 computed-value classes) were enumerated under the rules of section 3: none collides
within its dictionary or with a dictionary it imports, none holds a character outside
`[A-Za-z0-9_]`, none equals a reserved word or keyword of the engine's identifier rules, and the
longest is 58 bytes (`Outside_Air_Temperature_Sensor__Energy_Recovery_Ventilator`).

The Brick checks read the release asset `Brick.ttl` of `v1.5.0`, `owl:versionInfo "1.5.0"`,
SHA-256 `f665c93e5426a66257a8f34173ceb87a4674b9b15286e0390a5a61cfb905f8a9`, fetched on 2026-11-29,
and the 1.4.4 asset whose digest matches the pin record. They looked for the class declaration,
`owl:deprecated`, `brick:aliasOf` and `rdfs:subClassOf`. No class name in the 1.5.0 file holds two
underscores in a row. The file was read as text; it was not loaded into an RDF library or run
through a SHACL validator.

The QUDT checks read the quantity-kind and unit files of tag `v3.3.0` from the QUDT repository, and
the 3.1.4 quantity-kind file whose digest matches the pin record. The 3.3.0 files were fetched for
this note and are not pinned; their digests are recorded when the re-pin issue lands. No ontology
file was added to the repository.

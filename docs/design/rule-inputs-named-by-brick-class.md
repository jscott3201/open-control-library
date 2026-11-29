# Rule inputs named by Brick class

Design note for issue #123. Status: **draft for review**. Nothing in this note is applied to the
tree. It settles the naming rules the one-time corpus conversion (#108) applies, so that every
fault rule's boundary changes once and every content id is recomputed once.

Each statement below is marked **settled** (an owner decision), **proposed** (this note's
recommendation, for the review to accept or change) or **checked** (verified first-hand, with what
was read). The six questions the first draft left open were answered on 2026-11-29: four by the
owner and two by checks. Section 10 lists them.

## 1. What is decided already

Recorded on #123 on 2026-11-28. This note does not reopen them.

- The site model is Brick-first and a rule binds on Brick. A rule's boundary inputs are renamed
  from the library's own names (`zone_airflow`) to Brick class names (`Supply_Air_Flow_Sensor`).
- The rename lands inside #108, in the same change as the conversion.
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

## 2. The measured starting point

From the per-point alignment pass against the released `Brick.ttl` for 1.5.0, at library commit
`fe7060a`. Of 183 dictionary points (the 137 rules read 166 of them):

| What happens to the point | Points |
|---|---|
| Keeps its Brick class | 120 |
| Its class was deprecated in Brick 1.3 and is replaced | 4 |
| Has no class today and Brick 1.5 can name it | 9 |
| Sits on a generic Brick class and needs a flow-position class | 2 |
| Role input, typed by a Brick parent class | 9 |
| Measured point Brick cannot name: a new extension class (8 classes) | 10 |
| Computed value under the derived-value parent | 29 |

So 135 points carry a Brick 1.5 class, and 95 of 137 rules bind on Brick classes alone. (The
answer to Q2 in section 3.2 moves one of those points, read by one rule, to an extension class.) 22 points
share a class within their family: 12 are told apart by component and 10 by flow position. Six
rules read both members of a pair: AHU-0016, AHU-0025, AHU-0029, FCU-0007, HX-0002 and SYS-0008.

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
- `<Qualifier>` is present only when section 3.3 or 3.4 requires it. A name with a qualifier that
  no rule requires is refused, so the same point is never spelled two ways.
- The name carries no namespace. The dictionary says which ontology the class belongs to
  (section 5). The extension's identifier is a URN today and may move, so it is written in one
  place and never inside a graph, a card or a vector file.

**Checked (Q1).** The engine's authoring crate accepts these names and limits their length. At
engine `development` commit `21ef42e`, `crates/leverage/oce-author/src/identifier.rs` defines an
authored name, a boundary input included, as `[A-Za-z_][A-Za-z0-9_]*`, at most 64 bytes
(`MAX_IDENTIFIER_BYTES`), and not a Modelica reserved word or a text-form keyword. Capitals and a
double underscore are inside that pattern, and every reserved word is lower case, so no class name
collides with one. The limit is real: the longest name in this note is 58 bytes. Rule N-B11 below
holds every input name to it. The check was read from the source at that commit; it was not run
through `oce`, which the present `ENGINE_PIN` does not have.

### 3.2 Which class (proposed)

| # | Rule |
|---|---|
| N-B1 | The class is the most specific class that is true of the point. A fan status is `Fan_On_Off_Status`, not `On_Off_Status`. |
| N-B2 | An extension class name is written in Brick's form, holds no double underscore, and is not the local name of any class in the pinned Brick release, deprecated classes and aliases included. |
| N-B3 | No deprecated class and no alias. Where Brick declares two names for one class, the name is the one Brick does not mark as the alias. `Discharge_Air_Temperature_Sensor` is an alias of `Supply_Air_Temperature_Sensor`, so a terminal unit's discharge sensor is `Supply_Air_Temperature_Sensor`, qualified by its equipment where a rule also reads the air handler's. |
| N-B4 | Water is entering and leaving, never supply and return. Brick 1.5 added `Supply_` and `Return_` water classes beside the `Entering_` and `Leaving_` ones; they are not aliases, and the library uses entering and leaving throughout. |
| N-B5 | Air at an air handler or a terminal is supply air at the class level, never discharge air (N-B3). |
| N-B11 | An input name, qualifier included, is at most 64 bytes, the engine's limit for an authored name. An extension class is named so that its qualified forms fit. |

The four replacements: `Chilled_Water_Supply_Flow_Sensor` to `Leaving_Chilled_Water_Flow_Sensor`,
`Hot_Water_Supply_Flow_Sensor` to `Leaving_Hot_Water_Flow_Sensor`,
`Zone_Air_Heating_Temperature_Setpoint` to `Heating_Zone_Air_Temperature_Setpoint`, and
`Zone_Air_Cooling_Temperature_Setpoint` to `Cooling_Zone_Air_Temperature_Setpoint`.

The points Brick 1.5 can name: `ahu#operating_state` and `fcu#operating_state` on
`Operating_Mode_Status`; `hp#thermal_power`, `hw#thermal_power` and `hx#heat_transfer_rate` on
`Thermal_Power_Sensor`; `tower#oa_wetbulb` on `Outside_Air_Wet_Bulb_Temperature_Sensor`;
and `sys#occ_scheduled` and `vav#occ_scheduled` on `Occupied_Mode_Status`. All of these classes
exist in the Brick 1.5.0 release file, none deprecated and none an alias (checked, section 10).

**Settled (Q2, owner decision of 2026-11-29).** The schedule inputs take `Occupied_Mode_Status`,
a near fit that is accepted. `sys#demand_override_active` does not take `Overridden_On_Status`:
Brick defines that class as equipment turned on while the schedule says off, which is narrower
than a demand-response override. It gets a local extension class, placeholder name
`Demand_Override_Status`. That makes eight points Brick 1.5 newly names, not nine, and eleven
measured points in nine extension classes, not ten in eight; 134 of the 183 points then carry a
Brick 1.5 class.

### 3.3 The component qualifier (proposed)

Twelve points share a class with another point of their family and differ by the component they
belong to. The qualifier is the Brick class local name of that component: the equipment or part
the point is a point of.

| Family | Today | Proposed input name |
|---|---|---|
| ahu, fcu | `htg_vlv_cmd` | `Valve_Position_Command__Heating_Valve` |
| ahu, fcu | `clg_vlv_cmd` | `Valve_Position_Command__Cooling_Valve` |
| sys | `sf_status` | `Fan_On_Off_Status__Supply_Fan` |
| sys | `ef_status` | `Fan_On_Off_Status__Exhaust_Fan` |
| tower | `tower_fan_cmd` | `Start_Stop_Command__Cooling_Tower_Fan` |
| tower | `tower_basin_heater_cmd` | `Start_Stop_Command__Collection_Basin_Water_Heater` |
| erv | `erv_oa_entering_temp` | `Outside_Air_Temperature_Sensor__Energy_Recovery_Ventilator` |
| erv | `oat` | `Outside_Air_Temperature_Sensor` |
| vav | `vav_dat` | `Supply_Air_Temperature_Sensor__Variable_Air_Volume_Box` |
| vav | `sat` | `Supply_Air_Temperature_Sensor__Air_Handling_Unit` |

| # | Rule |
|---|---|
| N-B6 | A qualifier is used only where two points of one family dictionary share a class. Then every point of that class in that dictionary carries one, except a point that belongs to no component of the equipment (the site's outdoor air temperature beside a unit's own sensor). |
| N-B7 | A component qualifier is a class of the pinned Brick release under `brick:Equipment`, or an extension equipment class, by the same rules N-B1 to N-B3. |
| N-B8 | The qualifier names what the point is a point of in the site model (`brick:isPointOf`), so a host resolves the input by class and by that one relationship, and by nothing else. |

**Checked (Q3).** Each qualifier in the table was looked up in the Brick 1.5.0 release file
(section 10). `Heating_Valve`, `Cooling_Valve`, `Supply_Fan`, `Exhaust_Fan`, `Cooling_Tower_Fan`,
`Collection_Basin_Water_Heater`, `Variable_Air_Volume_Box` and `Air_Handling_Unit` are Brick
classes. `Supply_Fan`, `Variable_Air_Volume_Box` and `Air_Handling_Unit` each have an alias
(`Discharge_Fan`, `VAV`, `AHU`); the name used is the one Brick does not derive from the other
(N-B3). Brick 1.5.0 has no basin heater class other than `Collection_Basin_Water_Heater`, and no
class for an energy recovery ventilator at all, so `Energy_Recovery_Ventilator` is an extension
equipment class. More specific valve classes exist (`Hot_Water_Valve`, `Chilled_Water_Valve`); the
qualifier is the general one, because a rule does not depend on the coil's medium.

### 3.4 Role inputs (proposed)

Nine inputs name a role, not a point: the rule is deployed once per matching point. The class is a
Brick parent class and the qualifier is the role, in lower case, which no class name is.

| Today | Proposed input name |
|---|---|
| `sys#sensor_value` | `Sensor__subject` |
| `sys#sensor_value_a`, `sys#sensor_value_b` | `Sensor__primary`, `Sensor__redundant` |
| `sys#physical_sensor` | `Sensor__physical` |
| `sys#equip_active` | `Status__owning_equipment` |
| `ahu#actuator_cmd`, `ahu#actuator_pos` | `Position_Command__subject`, `Position_Sensor__subject` |
| `vfd#vfd_process_value`, `vfd#vfd_process_sp` | `Sensor__process`, `Setpoint__process` |

| # | Rule |
|---|---|
| N-B9 | A role input's qualifier starts with a lower-case letter and is snake case. A component qualifier starts with a capital. The first letter after `__` therefore says which kind the input is. |
| N-B10 | A role input always carries a qualifier, also when it is the only input of its class in the rule. A bare parent class such as `Sensor` is never an input name. |

### 3.5 Extension classes (proposed names)

The names are placeholders until the extension vocabulary's draft (the planning project targets
13 Dec 2026 for the draft and 18 Jan 2027 for a stable list). The form is fixed here; the list is
fixed there, before #108 starts.

Measured points Brick cannot name, 11 points in 9 classes: `Bypass_Status`, `Chiller_Load_Sensor`,
`Compressor_Discharge_Refrigerant_Temperature_Sensor`, `Defrost_Status`, `Demand_Override_Status`
(Q2), `Firing_Rate_Sensor`,
`Frost_Protection_Status`, `Liquid_Line_Refrigerant_Temperature_Sensor` and
`Suction_Refrigerant_Temperature_Sensor`.

Flow-position classes, 10 points, each a subclass of the Brick class the point has today:

| Family | Today | Proposed class | Brick parent |
|---|---|---|---|
| fpb | `rht_coil_entering_temp` | `Reheat_Coil_Entering_Air_Temperature_Sensor` | `Air_Temperature_Sensor` |
| fpb | `rht_coil_leaving_temp` | `Reheat_Coil_Leaving_Air_Temperature_Sensor` | `Air_Temperature_Sensor` |
| erv | `erv_oa_leaving_temp` | `Recovery_Leaving_Outside_Air_Temperature_Sensor` | `Air_Temperature_Sensor` |
| rtu | `cond_leaving_temp` | `Condenser_Leaving_Air_Temperature_Sensor` | `Air_Temperature_Sensor` |
| hx | `primary_entering_temp`, `secondary_entering_temp` | `Primary_…` and `Secondary_Entering_Water_Temperature_Sensor` | `Entering_Water_Temperature_Sensor` |
| hx | `primary_leaving_temp`, `secondary_leaving_temp` | `Primary_…` and `Secondary_Leaving_Water_Temperature_Sensor` | `Heat_Exchanger_Leaving_Water_Temperature_Sensor` |
| hx | `primary_flow`, `secondary_flow` | `Primary_…` and `Secondary_Water_Flow_Sensor` | `Entering_Water_Flow_Sensor` |

Computed values, 29 points, each a class under the extension's derived-value parent. Seven of them
(the saturation temperatures in `chw`, `hp` and `rtu`, and `hw#fuel_power`) are computed on most
sites and reported directly by some controllers; the class is the same either way and the site
model says which. The other 22 are aggregates across equipment, fitted baselines and expected
values. Their names follow Brick's form and say what the value is, not how it is made
(`Maximum_Zone_Damper_Position`, `Expected_Pump_Power`). `sys#virtual_value` is a role input and a
computed value at once; it is named as a role input, `Sensor__virtual`, under the derived-value
parent.

## 4. What becomes of the point dictionaries

**Proposed: the dictionaries stay**, one per family, as the record of what a rule's input means.
They are not folded into the bundle: a point is shared by many rules, and the unit, the 223
pattern and the derivation are facts about the point.

What changes in `points/<family>.points.json`, in place, at revision 1:

| Field | Today | Proposed |
|---|---|---|
| `name` | The library's snake-case name. | The input name of section 3. It is the key cards and graphs use. |
| `brick` | A Brick local name, or `null`. | Removed. Replaced by `class`. |
| `class` | none | `{ "ontology": "brick" \| "ocl", "name": "<Class>" }`. `name` equals the part of the input name before `__`. Never null. |
| `component` | none | Present exactly when the input name has a component qualifier: `{ "ontology": …, "name": "<Qualifier>" }`. |
| `role` | none; role points have `brick: null` and `s223: null`. | Present exactly when the input name has a role qualifier: the role, and one sentence on what the host binds. |
| `derived` | `true` on a host-computed point; the derivation is prose in `notes`. | Replaced by `derivation`: `{ "function": "<name>", "inputs": ["<input name>", …] }`, on every point under the derived-value parent and on the four computed points that keep a Brick class. |
| `unit`, `qudt_unit`, `kind`, `s223`, `provisional`, `notes`, `description` | as today | Unchanged. |

The old names are not kept in any file: formats change in place and carry no reader for an older
shape (standing rule 4). The pull request of #108 holds the full old-to-new table in its
description and `CHANGELOG.md` lists the rules by id.

**Settled (Q4, owner decision of 2026-11-29): an import is enough.** An alias exists today so a
family can use a `zone` point under the family's own bare name. After the rename the bare name is
the class name in both files, so an alias would have the same name on both sides and say nothing.
Same-name aliases are dropped: a bare name resolves first as a concrete point of the family
dictionary and then as a concrete point of a dictionary it imports. A name that two imported
dictionaries both define, or that the family and an import both define, is refused as ambiguous.
The `aliases` key goes away unless the conversion finds a point that must keep a different name
on each side; none is known.

**Not verified:** that one class carries one unit across every family. Where two families feed the
same class in different units today, the conversion finds it; the rule proposed is that the unit
belongs to the dictionary entry, so two families may differ, and the book says so on the point's
page.

## 5. The ontology pin

`routines/ontology/ontology-pins.json` is already the one authority for ontology versions (P-6).

**Proposed:**

- It names Brick **1.5.0** and QUDT **3.3.0**, the version Brick 1.5.0 imports. The dictionaries
  and `SCHEMA.md` say 1.4.4 and 3.1.4 today. The BACnet namespace is the one Brick 1.5 uses.
- It records, for the Brick release asset `Brick.ttl`, the release URL and a SHA-256 digest. The
  gate fetches the file by that digest into the untracked `target/` directory, as it fetches
  mdBook, and fails on any other bytes. The file is not committed. Brick is BSD-3-Clause; the
  issue that adds the fetch names the source, the licence and the pin, as standing rule 8 asks.
- `tools/lint/point_semantics.py` loads that file and checks every `class` and `component` with
  `ontology: brick`: the class exists, is under `brick:Point` (or `brick:Equipment` for a
  component), is not deprecated and is not an alias. This replaces today's review-by-reading
  (P-8, `reader`) for Brick terms. It needs an RDF parser among the pinned Python requirements;
  the alternative, a committed list of class names extracted once, would be a second copy of the
  ontology to keep true.
- The extension's classes live in `routines/ontology/ocl-vocabulary.ttl`, which is tracked, and
  the same lint checks every `ontology: ocl` name against it and applies N-B2.
- The 223 terms keep their present pin and their present `reader` status. Whether ASHRAE 223 is
  published, and under what licence, is not confirmed, so no 223 file is fetched or committed.

**Settled (Q5, owner decision of 2026-11-29).** The quantity kind `PressureDifference`, used on
`pmp#pump_dp` and `chw#dp_sp`, does not exist in QUDT 3.3.0. The two points take the QUDT kind
`Pressure`; the Brick class and the 223 pattern say that the value is a difference. That
`Pressure` is in the QUDT 3.3.0 quantity-kind file is confirmed when that file is pinned; this
note did not load it.

**Settled (Q6, owner decision of 2026-11-29).** Brick and the dictionaries' 223 patterns disagree
on the kind of a percent signal (Brick: `Position`, `Speed`; the dictionaries:
`DimensionlessRatio`). The dictionary keeps the 223 pattern's kind, and the lint does not compare
it with Brick's.

## 6. Changes to `SCHEMA.md`

Made in the pull request of #108, with the corpus, as standing rule 4 requires.

| Rule | Change |
|---|---|
| P-2 | Rewritten. A point's canonical identity stays `points/<family>.points.json#<name>`; `name` is an input name in the form of section 3. The snake-case and suffix convention (`_sp`, `_cmd`, `_status`, `_fbk`) is removed: the class says what the point is. |
| P-4, P-5 | Rewritten (Q4). P-4's alias rules are removed with the `aliases` key. P-5: a bare name resolves as a concrete point of the family dictionary, then of a dictionary it imports; a name defined in more than one of them is refused. P-1 loses `aliases` from the closed key set. |
| P-6 | Unchanged. The pin record gains the Brick asset's URL and digest. |
| P-7 | Rewritten for `class`, `component`, `role` and `derivation`. The direction rule (a command or a setpoint maps to an actuatable property) stays. |
| P-8 | Brick terms move from `reader` to the lint of section 5. 223 terms stay `reader`. |
| Role points, `derived: true` | Both paragraphs are replaced by the `role` and `derivation` fields. The exception "a role entry has `brick: null`" ends: every entry has a class. |
| New: N-B1 to N-B11 | Added under the point dictionaries, each with its check: the lint for form, existence, deprecation, aliases and "a qualifier only where required"; `reader` for N-B1 and N-B8. |
| C-4, G-7 | Unchanged. The card's `points` are still bare names that resolve in the family dictionary, and still equal the graph's boundary inputs. The names are different names. |
| G-9, G-11 | Unchanged, and still read correctly. The input name is a name. The graph carries no `@brick` tag and no unit; the dictionary holds the class and the unit, and the host feeds the unit the dictionary states. |
| T-2 | Unchanged: a vector names an input bare, as `graph.oce` declares it. |

## 7. Sequence

1. This note is reviewed and ruled on. Q1 to Q6 are answered (section 10); what remains for the
   review is every statement marked proposed.
2. The extension vocabulary's class list is fixed (section 3.5), and the Brick asset's digest is
   recorded.
3. #107 (five bundles) runs as planned, on the present names. It proves the bar; it is not the
   rename. Its five bundles are converted again in #108 with the rest, which recomputes every id
   in any case.
4. #108 applies, in one pull request: the dictionary shape, the renamed inputs in every
   `graph.oce`, card and `vectors.json`, the lint, and the `SCHEMA.md` changes of section 6. #124
   (clearing time and parameter ranges) lands in the same pull request, so each rule is stamped
   once.

**Proposed proof that the rename changed no behaviour.** In a vector file only input keys change.
For every scenario, every boundary output at every tick has the value it had before the rename,
compared exactly, as the re-pin to engine `v0.4.0` was proved. A scenario that differs is a finding
(standing rule 1), not something to adjust.

## 8. What a host may rely on afterwards

- An input name with no qualifier is found in a site model by its class and the equipment the rule
  is applied to.
- An input name with a component qualifier is found by its class and `isPointOf` that component.
- An input name with a role qualifier is not found by the model: the deployment says which point
  plays the role, once per instance.
- An input whose dictionary entry has a `derivation` is produced by the host from the listed
  inputs, unless the site model marks the point as measured.

## 9. Consequences recorded

All 137 fault content ids change, once, in #108; `CHANGELOG.md` lists them by rule id. The routine
bundles are untouched, as the issue's do-not-touch list requires. Rule logic, vectors' expected outputs, tolerances and `ENGINE_PIN` are not changed
by the rename.

## 10. Questions answered on 2026-11-29

| # | Question | Answer | By |
|---|---|---|---|
| Q1 | Does the engine accept these boundary names? | Yes, up to 64 bytes. Read from `oce-author`'s identifier rules at engine commit `21ef42e`; not run through `oce`. Adds N-B11. | check |
| Q2 | Accept the two near-fit Brick classes? | `Occupied_Mode_Status` for the schedule inputs; a local class for the demand override. | owner |
| Q3 | Is each component qualifier a Brick class? | Eight are. The basin heater is `Collection_Basin_Water_Heater`. An energy recovery ventilator has no Brick class and becomes an extension equipment class. | check |
| Q4 | Keep same-name aliases? | No. An import makes the imported names resolvable. | owner |
| Q5 | Quantity kind for the two differential pressure points? | QUDT `Pressure`. | owner |
| Q6 | Whose quantity kind for percent signals? | The 223 pattern's; the lint does not compare it with Brick's. | owner |

The Brick checks (Q3 and the class names of section 3.2) read the release asset `Brick.ttl` of
`v1.5.0`, `owl:versionInfo "1.5.0"`, SHA-256
`f665c93e5426a66257a8f34173ceb87a4674b9b15286e0390a5a61cfb905f8a9`, fetched on 2026-11-29. They
looked for the class declaration, `owl:deprecated`, and which of two equivalent classes is
declared a subclass of the other. No class name in that file holds two underscores in a row. The
file was read as text; it was not loaded into an RDF library or run through a SHACL validator.


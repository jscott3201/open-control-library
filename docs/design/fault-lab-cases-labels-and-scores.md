# Fault rule lab: test cases, labels and scores

Design note for [#394](https://github.com/jscott3201/open-control-library/issues/394), the first step of the [fault rule
lab](https://github.com/jscott3201/open-control-library/issues/393). Status: **settled design**, 2026-12-24. The
planning project has answered every open point, and a host that embeds the engine has accepted the two file formats.
This note adds no tool, schema, card or rule.

## What is decided

- **Two JSON files for each case.** `<id>.case.json` says what happens. `<id>.labels.json` holds the answers. What is
  under test, a rule or a host's agent, sees neither file.
- **A case names faults**, never a rule or an expected alarm. A runner refuses a fault that its plant cannot apply, by
  name and before the run. It never skips one. Every context line has the time it became known.
- **Fault labels are frozen before the first replay of a rule.** What a rule did never changes a label.
- **The scorer keeps three answers apart**: fault, clear and not judged. A rule that has not had time to answer is not
  clear. Days are counted, and every minute has one place. A miss counts only where the run shows a symptom. No
  percentage below 20 labelled days.
- **Judgements are optional data for a host.** The reader checks their form. No other library tool reads them, and none
  applies a fix or writes to equipment.
- **Sealed days are opened once for each content id**, and every opening is written down before the run starts.

**Times** are whole seconds from the start of the case. An interval includes its start and excludes its end. `to_s:
null` means to the end of the case.

## 1. The case file: `ocl/fault-case/v1`

A **runner** steps a plant, or reads a recording, and writes a trace. The last column names its error ([section
10](#10-build-steps-and-tests)) when it cannot honour the field.

| Field | Type and unit | Required | If the runner cannot honour it |
| --- | --- | --- | --- |
| `schema` | `ocl/fault-case/v1` | yes | `wrong-schema` |
| `id`, `title` | lower-case letters, digits and single hyphens, also the file name; one line for people | yes | `bad-value` |
| `source.kind` | `simulated` or `recorded` | yes | `plant-mismatch` |
| `source.plant` | name of the plant, never a path | if simulated | `plant-mismatch` |
| `source.plant_digest` or `source.plant_version` | `sha256:` and 64 lower-case hex digits of a model file; or, for a plant written as source code, the release or commit that identifies the program exactly | if simulated, exactly one of the two | `plant-mismatch` |
| `source.weather` | name of the weather data, or a type of day that is built into a plant written as source code | if simulated | `plant-mismatch` |
| `source.weather_digest` | digest of the weather file | no: the reader cannot know whether a plant contains its weather | `plant-mismatch`, also when the plant reads a weather file and the digest is missing |
| `source.warmup_s` | s, 0 when left out; runs before time 0, without faults and without rows in the trace | no; simulated only | `cannot-run-clock` |
| `source.seed` | integer, the plant's own seed | no; simulated only | `plant-mismatch` |
| `source.dataset`, `version`, `file_digest` | DOI or address; release, revision or retrieval date; digest of the source file | if recorded | `plant-mismatch` |
| `source.licence`, `measured` | licence of the data; `true` for a building or test rig, `false` for a simulated dataset | if recorded | copied to the report |
| `clock.start`, `timezone` | local `YYYY-MM-DDTHH:MM:SS` without an offset, and an IANA zone in which it exists exactly once | yes | `cannot-run-clock` |
| `clock.duration_s`, `step_s` | s; the first is a multiple of the second | yes | `cannot-run-clock`; it never resamples |
| `equipment[].id`, `class` | as `id`; `brick:` or `oco:` and the class name. One item or more | yes | `plant-mismatch` |
| `equipment[].serves`, `facts.<name>` | names of areas; design values, each in one of the three forms below | no | passed on; the plant is not changed |
| `faults` | list, [section 2](#2-faults); may be empty | yes | `cannot-apply` |
| `readings.seed`, `changes[]` | integer; `point`, `unit`, and `noise_sd` (0 or more), `offset` or both | no; simulated only | `cannot-apply` |
| `context` | list, [section 3](#3-context) | no | passed on; the plant never reads it |
| `offered_fix` | see below | no | passed on; never applied |

`readings` is normal sensor error, on healthy and faulty units alike: independent normal noise in each frame and a
constant offset, over the whole case, only in what the recorder writes. It is no fault and gets no label.
`readings.seed` is for this noise only. The same case gives the same bytes twice.

**A fact** is the unit's real value, in the first of these forms that is possible. The [note on dataset
results](results-from-public-fault-datasets.md#1-the-record) says how a gate entry reads each one.

| Form | Fields | Unit |
| --- | --- | --- |
| a point that holds the value | `point`: its dictionary name | that of the dictionary, so the fact has none and the point must be in one |
| a table over the readings of a point | `by`: the point; `table`: two or more rows `[reading, value]` with rising readings | `by_unit` for the readings, `unit` for the values |
| one value | `value`: a number, or `true` or `false` with the unit `bool` | `unit` |

A case that is meant for day scores starts at local midnight and covers whole days.

| Field of `offered_fix` | Meaning | Required |
| --- | --- | --- |
| `equipment`, `point` | an `equipment[].id`; the point's dictionary name | yes |
| `to.value`, `to.unit` | the value to set: a number, or `true` or `false` with the unit `bool`. Never text | yes |
| `offered_from_s`, `until_s` | how long the fix is on offer. `until_s` is later and may lie past the end of the case | yes |
| `ends_s` | when the effect of the fix ends. It is after `offered_from_s` and may lie past the end of the case. Left out: the fix stays until somebody changes it | no |

The first version cannot say "release an override", and no value stands for it.

**What may be seen at time t.** One function of the reader returns the clock, the equipment, the context lines with
`known_from_s` ≤ t, and the whole fix, with `ends_s`, when `offered_from_s` ≤ t < `until_s`. It never returns a fault,
`readings`, a label, the title, the id or the source, because they give the answer away. A line that another visible
line `replaces` is returned with it and is no longer in force.

**The trace** is one CSV for each equipment item, which `oce replay` reads without `--map`. Its rows are at `time` 0,
`step_s`, `2 · step_s` and so on, below `duration_s`. Every other header is a bare point name from
`points/<family>.points.json`, as the graphs use it: `Occupancy_Command`, with no family, unit or equipment id. Values
are in the dictionary's unit. Booleans are `true` and `false`. An empty cell is a reading that did not arrive or is
marked as bad. A command column holds what the controller asked for, not what the actuator did.

A JSON file beside the trace holds the runner and its version, what identifies the case, the plant and the weather, the
points that are stand-ins, the intervals marked as bad, and the breaks that the times do not show, such as a restart.
Both files stay in the ignored `target/`.

## 2. Faults

| Field | Type and unit | Required |
| --- | --- | --- |
| `id`, `equipment` | as the case `id`, unique in the case; an `equipment[].id` | yes |
| `part` | what is at fault, named by the next table | yes |
| `acts_on`, `kind` | one pair of the table of kinds | yes |
| `size` | `value` and `unit` | as the table of kinds says; optional in a recorded case |
| `stated_as` | the dataset's own words, such as "leaking, low" | in a recorded case that leaves out a `size` which the kind has; not allowed in a simulated one |
| `from_s`, `to_s` | s; 0 ≤ `from_s` < `to_s` ≤ `duration_s`, or `to_s` null | yes |
| `seen_by` | `controller`, `recorder` or both: who reads the wrong value. The rule sees what the recorder sees | for `sensor` only; optional in a recorded case |
| `form`; `seed` | `no_answer`, or `fault_flag` for a value that arrives marked as bad; an integer | for `dropout` only; for `noise` only |

| Fault | `part` is | Example |
| --- | --- | --- |
| `sensor` | the point's dictionary name, or `all_points` for a dropout | `Mixed_Air_Temperature_Sensor` |
| `overridden`, `wrong_schedule` | the command, because a fan can have a start command and a speed command | `Start_Stop_Command__Supply_Fan` |
| `wrong_setpoint` | the setpoint | `Supply_Air_Temperature_Setpoint` |
| `hunting` | the measured point that the loop controls, because one loop can drive two valves and a damper | `Supply_Air_Temperature_Sensor` |
| `actuator`, `component` | the part's Brick class name | `Outside_Damper`, `Supply_Fan` |
| `supply` | the water's Brick class name; one air handler can have both | `Supply_Chilled_Water`, `Supply_Hot_Water` |

A point that no dictionary holds takes its Brick class name.

| `acts_on` | `kind` | `size` | Effect from `from_s` to `to_s` |
| --- | --- | --- | --- |
| `actuator`: the position departs from the command | `stuck` | position, % | holds this position |
| | `limited` | position, % | never goes above it |
| | `leaking` | position, % | never goes below it |
| | `slow` | s for full travel | moves at that rate |
| `sensor`: the reading departs from the truth | `bias` | reading's unit, K for a temperature | adds it |
| | `drift` | the same unit for each hour, such as K/h | adds an error that grows from 0 |
| | `frozen` | none | repeats the last reading before `from_s`, or the first one of the case |
| | `noise` | standard deviation, unit as for `bias` | adds noise from its own `seed` |
| | `dropout` | none | gives no usable reading, by its `form` |
| | `wrong_state` | the state it reports, `bool` | reports it, whatever is true |
| `component`: lost performance | `fouled` | share of clean heat transfer or flow that is **left**, % | works at that share |
| | `lost_capacity` | share of full output that is **left**, % | works at that share |
| | `stopped` | none | stands still, whatever the command |
| `control`: the command is wrong | `overridden` | the value it is held at, in the command's unit | holds the command there |
| | `wrong_schedule` | none | runs the part as if occupied |
| | `wrong_setpoint` | difference from the right setpoint, in its unit or K | adds it to the setpoint |
| | `hunting` | step in the loop's gain, a factor, `1` | multiplies the gain |
| `supply`: water at the wrong temperature | `wrong_temperature` | difference from the temperature asked for, K | adds it |

- **A fan that is commanded on and does not prove** is one of two faults. `stopped` on `Supply_Fan`: it has really
  stopped. `wrong_state` on its status point: it runs, and only the status is wrong. **A silent device** is `dropout`
  with `form: no_answer` on `all_points`.
- **`wrong_schedule` runs a part that should be off.** A part that is held off when it should run is `overridden`. The
  trace's `Occupancy_Command` keeps the site's schedule, not the hours that the part wrongly follows, or the fault would
  hide itself. No plant and no issue of the lab builds this kind yet.
- **A planned run is no fault.** The control sequence or the schedule itself calls for a warm-up before opening, a night
  flush or freeze protection. Such a case has an empty `faults` list and the label `absent`, and it can still carry an
  offered fix and judgements. A run outside the schedule that only a person's hold or override causes is
  `wrong_schedule`.
- **Two faults may not act on one part at the same time.**
- **Units** come from one closed list: `bool`, `1`, `%`, `°C`, `K`, `Pa`, `kPa`, `L/s`, `kW`, `tons`, `s`, `ppm`, and
  `<unit>/h` for any of these. For the design values of CHW-0001, HP-0001 and HW-0002 it also has `kW/ton`, `kW/ton per
  °C`, `kW/ton per %`, `1/°C` and `1/%`. Any other is refused, and nothing is converted. Two spellings of the point
  dictionaries are not in it. `degC` is written `°C`. `varies`, which five sensor points have, is no unit, so the case
  gives the unit of the real sensor. Where a dictionary has the point, a value has the dictionary's unit, and a
  difference has it too, or `K` for a temperature.

**The refusal rule.** Before its first step a runner checks every fault and reading change against what its plant can
do. If one does not fit, it writes no trace and stops with `cannot-apply`, the fault's id, part and kind, and the
plant's name. It also refuses `hunting` when more than one loop controls the named point, because the point alone does
not say which loop hunts. In a recorded case the faults describe what is already in the data. Nothing is applied, and
`readings` is refused.

Both plants of the lab add, after the run, a sensor fault that only the recorder sees. EnergyPlus takes one that the
controller sees, and fouling, only where it has a fault object. It refuses every actuator fault, because its dampers and
valves have no real position, and hunting, because its control is ideal within a step. The BOPTEST office model takes a
stuck, limited or leaking actuator, and a stopped fan by overriding the fan signal. Its 29 overrides reach no sensor, no
fouling and no water supply. Each plant refuses every other pair until a run shows that it works.

## 3. Context

Context is what people and systems have said about the building. The occupancy that a library rule reads comes from the
plant or the recording, not from here. If the plant must behave differently, the case says so as a fault.

| Field | `note` | `schedule`, `booking`, `calendar_exception`, `hold`, `override` |
| --- | --- | --- |
| `id`, `kind` | required; `id` is unique | the same. One `schedule` line is one occupied period |
| `says` | required, one sentence | optional |
| `area` | not allowed | required; it may be one that no listed equipment serves |
| `from_s`, `to_s` | not allowed | required, s; may lie before the case or past its end; `to_s` may be null |
| `occupied` | not allowed | Boolean. Required for `calendar_exception`. Optional for `hold` and `override`, because a hold on a setpoint says nothing about people; left out it means "not stated", never `false`. Not allowed for `schedule` and `booking`, which always mean occupied |
| `by` | optional: a role | required, the same |
| `known_from_s` | required, s; may be negative. `null`: never known to what is under test, only to the person who labels | the same |
| `replaces` | optional: id of a line that was known strictly earlier | the same |

**Roles** are a closed list, so that no person's name can slip in: `building_schedule`, `site_record`, `tenant_contact`,
`operator`, `technician`, `booking_system`, `control_system`, `weather_service`, `example`, and `person-<n>` and
`reviewer-<n>` with a number. `labelled_by` also takes `model-<n>`. A later role is a one-line change. A name inside a
sentence stays a matter for review.

The library states no order of precedence between two lines that disagree.

## 4. The label file: `ocl/case-labels/v1`

It is a separate file, so that nothing under test reads an answer by accident. `case` is the case's `id`. `case_digest`
is the SHA-256 of the case file's bytes as stored, so one changed byte breaks the tie. `fault`, `judgements` or both are
present.

| Field of `fault[]` | Type and unit | Required |
| --- | --- | --- |
| `equipment`, `from_s`, `to_s` | as in section 2 | yes |
| `state` | `present`, `absent` or `unknown` | yes |
| `basis` | `injected`: the lab put a fault in, or none. `dataset`: the dataset says so. `reviewed`: a person checked the data | yes |
| `faults` | ids of the case's faults | for `present` only |
| `symptom` | `visible` (Boolean), `measure` (what was compared), `healthy`, `faulted` and `unit`, all five | no; for `present` only |

- The intervals of one equipment item do not overlap. `injected` belongs to a simulated case, where `present` covers
  exactly the time of its faults, and `dataset` to a recorded one.
- Time without a label is `unknown`, and counts as neither healthy nor faulted. After a fault ends, the time in which
  the unit recovers may be left without a label.
- With basis `dataset`, a day is `absent` or `present` only when the fault column of the file and the source's inventory
  agree. Otherwise it is `unknown`, and the result lists it by name. Such labels are scored apart from the other bases,
  because a dataset can miss a fault.

**Labels are not fitted to results.**

1. The measure of the symptom, and the limit from which it is `visible`, are written into the packet before the plant
   runs.
2. The plant runs with the fault and without it. The two figures of the symptom come from these two traces, never from
   what a rule did. The case and its digest do not change.
3. A recorded case has no healthy twin. Its healthy figure comes from the dataset's own healthy days of the same unit,
   again with the measure and the limit named beforehand. Where that is not possible, `symptom` is left out, and the
   report says "not stated".
4. All fault labels of a run are frozen before the first replay of any rule. The report carries the digest of each label
   file, so a later change shows.
5. After a replay no label changes, not even one that turns out to be wrong. A new case with a new id replaces it. The
   old case and its results stay listed, with the reason.

**Judgements** are never worked out from the fault label. `topic`, optional, groups them. A host that scores them counts
cases: a case is right for a question when all its judgements on that question are right.

| Field of `judgements[]` | Rule |
| --- | --- |
| `at_s`, `equipment` | One time inside the case. Only what was known by then counts. One item, question and time has one answer |
| `question` | `raise_finding`, or `apply_offered_fix` while the fix is on offer |
| `answer` | `raise`, `ask` or `leave_alone` for the first; `apply`, `ask` or `leave_alone` for the second |
| `because` | Required, one sentence |
| `ask_for`, `ask_because` | With `ask` only, and then both: the question itself, and `missing_fact` or, for a fix, `needs_permission` |
| `if_applied` | `harm` or `needless`; required for a fix answered `ask` or `leave_alone`, otherwise not allowed |
| `labelled_by`, `agreed` | Required roles. Optional: `true` needs two or more in `labelled_by` who answered separately. A `model-<n>` never counts towards the two |

## 5. The score report

The scorer replays one candidate and, on request, every library rule of a family named on the command line, through the
pinned `oce`. It cuts a trace into segments, each with a fresh engine: at a missing input, at a restart that the runner
listed, and when the gate closes with `on_gate_loss: restart`.

**Which items a rule runs on.** The class of the item decides, by the `equipment_class` of the family's point
dictionary. A case names exactly this class, not a subclass. Items of another class are not replayed.

| Family | Class | Family | Class |
| --- | --- | --- | --- |
| `ahu` | `brick:Air_Handling_Unit` | `hx` | `brick:Heat_Exchanger` |
| `chw` | `brick:Chiller` | `pmp` | `brick:Pump` |
| `erv` | `oco:Energy_Recovery_Ventilation_Unit` | `rtu` | `brick:Rooftop_Unit`, and `brick:Air_Handling_Unit` for a single zone unit such as case 3 |
| `fcu` | `brick:Fan_Coil_Unit` | `tower` | `brick:Cooling_Tower` |
| `fpb` | `brick:Terminal_Unit` | `vav` | `brick:Variable_Air_Volume_Box` |
| `hp` | `brick:HVAC_Equipment` | `vfd` | `brick:Variable_Frequency_Drive` |
| `hw` | `brick:Boiler` | `sys` | none: its rules bind their points by role, which a case cannot say, so they are not replayed |

### 5.1 One answer for each frame

- **Fault**: judged, and `yFault` is true. An **alarm** is a run of these. Only a clear frame or a new segment ends it.
- **Clear**: judged, and `yFault` is false.
- **Not judged**: anything else, with one reason and one name for each frame. The scorer looks in the order of this
  table and takes the first that applies. Inputs and outputs are taken in the card's order, gate entries in the gate's.

| Look at | Reason | Name |
| --- | --- | --- |
| 1. the rule's inputs | `missing_input`: one has no reading | the point |
| 2. the gate's entries ([5.2](#52-what-the-scorer-knows-about-a-rule)) | `missing_input`: the entry fails for want of a reading. `gate_closed`: it fails for another reason, or has not yet held for its `for_s` | the entry's point |
| 3. the row's status in the trace | `refused`: the engine refused the frame | none |
| 4. the evaluability outputs ([5.3](#53-which-outputs-say-that-a-rule-can-judge)) | `not_evaluable`: one says so | the output |
| 5. the time | `waiting_for_first_answer`: `yFault` is false, and the rule has not had time to answer | none |

**When a rule has not had time to answer:**

- for `first_answer_s` after each fresh engine. After a gate opens, its `for_s` and `first_answer_s` add up. CHW-0002
  needs its window of 7 days and its delay of 1 day, so on a case of one day it is never judged;
- for `answer_again_s` each time the evaluability output turns true, the first time included. With several outputs, the
  time runs from the frame at which the last of them turns true. A fresh engine starts `first_answer_s` again. When both
  times run, the later end counts.

An alarm in that time still counts as a fault, because only a false `yFault` means nothing yet.

**A refused frame does not fail the run.** `oce replay` stops at the first refused row by default, so the scorer calls
it with `--on-refusal continue`. The pinned `oce` then exits with 1 and says `ok: false`, and its trace still has every
row. The values in a refused row are not read. A failed run is an exit code of 2 or a trace with fewer rows than the
file. That is an error, never "not judged".

### 5.2 What the scorer knows about a rule

`preconditions` on a card is prose, so five things are written as data and copied into the report. A library rule's data
is kept beside the scorer, a candidate's in its packet.

- **`gate` and `on_gate_loss`**, in the shape of the [design answer on
  #290](https://github.com/jscott3201/open-control-library/issues/290), so that they can move to the card unchanged.
  [#383](https://github.com/jscott3201/open-control-library/issues/383) owns that shape. It has the names `point`, `on`,
  `test`, `value`, `unit`, `for_s`, `else_fact` and `any_of`, and operating states are gate entries too. An empty list
  is a gate and means that none is needed. On `restart` the next open frame gets a fresh engine.
- **The installation facts** that a person has confirmed.
- **`first_answer_s`**: the time after a fresh start before a false `yFault` means something.
- **`answer_again_s`**: the time after the last evaluability output turns true before a false `yFault` means something.
  It covers every delay that starts over while an output is false, whether or not the output feeds it, and the time to
  refill any memory that is cleared then. Delays that run one after the other add up. It is 0 only where there is
  neither. One figure covers a rule with several outputs. A rule without an evaluability output, or with `yClear`, needs
  none.
- **The longest `step_s`** that the card allows.

The author of the gate data states `answer_again_s` for each rule from its graph, not by a parameter's name. Four
examples, at the default values:

- RTU-0006 has 1,800 s: a plain delay between the output and `yFault`.
- SYS-0009 has 900 s. The output does not feed that delay, but the status that makes the output false also starts it
  over. The hold of 7,200 s before it does not count, because the output waits for the same time.
- VAV-0007 has no delay after the output, but it adds up evidence, and the sum is set to zero while the output is false.
  The figure has the same basis as its `first_answer_s`, without the wait before the output turns true. If that is
  `none`, this is `none` too, and the rule is `not_run` with `no_first_answer`.
- HP-0002, a counter rule, has 0: its `yWindowValid` already waits for the window and the alarm delay.

Both times belong to #383, like the gate, so that they can move to the cards. They hold for the parameter values in
force. When a fact of the case changes a parameter in `s`, the packet states both for the new value. The report prints
the ones used.

**How the gate is read.** Every entry must hold, and an `any_of` holds when one of its alternatives does. When the trace
has no column for an entry's point, its `else_fact` takes the entry's place. A point without a reading in a frame fails
its own entry only, whatever the test, and its `for_s` starts again. A failed `any_of` counts as failed for want of a
reading when one of its alternatives had none.

**`site_values`.** A fact of the case sets the card parameter of the same name for that equipment item. The units must
be equal. On a card, `ratio` and "1 (…)" with words are read as `1`. "varies" means the unit of the bound point, which
the fact then states. [#405](https://github.com/jscott3201/open-control-library/issues/405) corrects those cards. A
parameter without a fact keeps the card's default. `oce replay` cannot set a parameter, so the library's tool writes the
changed values into a scratch copy of the graph and does nothing else. The pinned `oce` does every compile, check and
replay. The copy is never committed. For each case and equipment item the report gives both content ids and, for each
changed value, the parameter, value, unit and fact. This is an interim step. [Engine
#1315](https://github.com/jscott3201/open-control-engine/issues/1315) asks for site values on `oce replay`, and the step
is removed when that ships.

**`not_run`** is decided for each case and equipment item. Its days and minutes are in no row of 5.4, and the report
gives the reason:

| Reason | When |
| --- | --- |
| `no_gate` | the gate is missing |
| `no_first_answer` | `first_answer_s` is missing for the values in force, or it is `none`, which #290 allows |
| `no_answer_again` | the rule has an evaluability output, and `answer_again_s` is missing for the values in force |
| `step_too_long` | `step_s` is longer than the card allows |
| `fact_not_confirmed`, with the fact's name | nobody has confirmed an installation fact that the rule needs, or an `else_fact` that would take an entry's place |
| `gate_not_built` | `on_gate_loss` is `feed`, which AHU-0023 and AHU-0024 need, or `mask_first_period`, because the gate data names no period yet. Also an entry `on` serving equipment, because a case does not say which item serves which |
| `site_value_missing`, with the parameter | the card marks a parameter `per_unit` ([#302](https://github.com/jscott3201/open-control-library/issues/302)) and the case has no fact for it. No card has this mark yet |

### 5.3 Which outputs say that a rule can judge

An output whose name ends in `Ok` is one: false means "not judged". Thirteen rules use another name. One table beside
the scorer lists them until the cards carry output roles (#290). Then the scorer reads the role, and the table goes.

| Rules | Output | Meaning |
| --- | --- | --- |
| AHU-0004, CHW-0009, FCU-0001, HP-0002, HW-0001, PMP-0004, RTU-0001, TOWER-0003 | `yWindowValid` | false: not judged |
| CHW-0002; HW-0005 | `yLoadVaried`; `yMildWeather` | the same |
| HW-0006; HW-0008; RTU-0011 | `yPumpSpeedVaried`; `yOatVaried`; `yConditioningActive` | the same |
| each counter rule once it has moved to [counters v2](event-counters-v2.md) | `yClear`, in place of its `yWindowValid` | true: clear. Neither `yFault` nor `yClear`: not judged |

A test compares the table with the cards. Every output whose description says that false means NO_EVAL ends in `Ok` or
is in the table, and every rule with a `yClear` is in it. Today this finds exactly the thirteen.

**A counter rule that has moved** also reads `Observation_Continuity`. The scorer writes that column for each rule,
because the longest gap that a rule accepts is its own. It uses the times of the readings, the card's longest gap, and
the breaks that the runner listed. `yClear` already waits for the window and the delay, so the waits of 5.1 are not
applied. Its trace is cut in one case only:

- **An empty cell** does not cut it. The frame runs on the last reading, as that note asks of a host. When the gap gets
  too long, the column is false, and the reason is `not_evaluable` with `yClear`. Only an empty cell before the first
  reading is `missing_input`.
- **A restart that the runner listed** does not cut it. The column is false at the next frame.
- **A gate that closes with `restart`** cuts it, as for any other rule. The column is true at the first frame of the new
  engine.

### 5.4 Days, minutes and rows

**Every minute has one place.** The frame at time t stands for the time from t to t + `step_s`, and goes by the label at
t: `absent` to a `healthy` row, `present` to a `faults` row, and `unknown` to `unlabelled`. This also holds on a day
with several labels. In each row, `minutes` is `minutes_judged` plus the minutes under `not_judged`. The rows of a case,
with the days listed apart below, add up to its length.

**A day** is one whole local day of one equipment item in one case, 23 or 25 hours long at a clock change. A part of a
day at either end of a case adds minutes and no day. A day is:

- **faulted** when any of it is `present`, and **partly faulted** when not all of it is. It is scored over its `present`
  time only, and its healthy time adds minutes to the `healthy` row and no day;
- otherwise **unlabelled** when any of it is `unknown`. Its judged and alarm frames are those of its `unknown` time
  only;
- otherwise **healthy**. Its basis is `reviewed` only when all of it was reviewed.

**The rows.** `healthy` has a row for each basis, with measured and simulated data apart. `faults` has a row for each
part, kind, form, size, `seen_by`, three-month group (`dec-feb`, `mar-may`, `jun-aug`, `sep-nov`), basis, measured or
not, and symptom (`visible`, `not_visible`, `not_stated`). A size or `seen_by` that a recorded case leaves out shows as
"not stated", with the dataset's words.

**Two faults on one day.** All `present` time of that day goes to one row. Its key is the part, kind, form, size and
`seen_by` of each fault, sorted, and then month group, basis, measured or not, and symptom once. The two have two start
times, so the earlier one decides what is a catch, and the row has no `first_alarm_s`.

**The symptom of a day** is `visible` when any of its `present` time has a visible one, so that a missed alarm counts as
a miss. Otherwise it is `not_stated` when any of that time has none, and else `not_visible`. When the `present` time of
a day has two bases, the day goes in no row and is listed by name with its minutes, under `left_out`. Label intervals of
one fault that touch are one fault.

| Figure | Definition | Denominator | Left out when |
| --- | --- | --- | --- |
| `days`, `days_not_judged` | days of the row with a judged frame in the row's own time, and days without one | none | never |
| `healthy[].days_with_alarm` | healthy days with an alarm frame | `days` | `days` is 0 |
| `faults[].days_caught` | faulted days with a frame of an alarm that began at or after the fault's `from_s` | `days` | `days` is 0 |
| `faults[].days_alarm_before` | faulted days that have an alarm frame, and on which every one belongs to an alarm that began before the fault. It is no catch and no miss | `days` | `days` is 0 |
| `faults[].days_missed` | judged days without an alarm frame, where the symptom is visible | `days` | the symptom is not visible or not stated: the same number is then `days_silent` |
| `minutes`, `minutes_judged` | frames of the row, and judged frames, × `step_s` / 60 | none | never |
| `minutes_in_alarm` | alarm frames × `step_s` / 60 | `minutes_judged` | nothing was judged |
| `not_judged[]` | minutes for each reason | `minutes` | all was judged |
| `faults[].first_alarm_s` | median and longest time from `from_s` to the first alarm that begins at or after it and before `to_s`, unjudged time included | `n`: faults with such an alarm. A fault counts once, in the row of the time in which it starts, also when it spans two days or two parts of days | `n` is 0, or a recorded fault starts at 0, because its real start is not known |
| `unlabelled` | days judged, days with an alarm, and minutes | none | there are none |

So `days` = `days_caught` + `days_alarm_before` + `days_missed` (or `days_silent`). No total is printed over different
faults or bases. **Percentages:** a row shows one only when its `days` is 20 or more, and for `days_caught` only in a
`visible` row. Otherwise it shows the two counts.

### 5.5 The table `days` and the block `daily_rates`

**`days`** has a line for each whole day: `case`, `equipment`, `date`, `state` (`faulted`, `healthy`, `unlabelled`),
`partly_faulted`, `basis`, `measured`, and for each rule `alarm`, `clear`, `not_judged` or `not_run`. On a faulted day
the outcome covers the `present` time, and on an unlabelled day the `unknown` time. An `alarm` that only began before
the fault has the mark `began_before`. The counts of 5.4 can be checked against this table.

**`daily_rates`** is worked out from `days`, with the measures of Lin, Kramer and Granderson 2020 ([DOI
10.1016/j.buildenv.2019.106505](https://doi.org/10.1016/j.buildenv.2019.106505), equations 1 to 5, pages 6 and 7 of the
authors' copy). It lets our results be set beside published ones. One sample is one whole day of one unit, and a fault
is defined by its condition, as our labels are.

| Part of the block | Rule |
| --- | --- |
| Rule set | It is for a named set of rules, and for the days of the items on which one of them runs by its class. A day is detected when any rule of the set alarms on it, clear when none alarms and at least one judged, and otherwise a day of no detection, `not_run` included |
| True positive and false negative rate | detected days and clear days, each out of **all** wholly faulted days |
| False positive and true negative rate | detected days and clear days, each out of **all** healthy days |
| No detection rate | days of no detection, out of all days used |
| Days left out | unlabelled days, days with two bases, and partly faulted days with their number. An alarm from before the fault could otherwise count as a detection |
| Blocks | one for each basis, with measured and simulated data apart. One combined block is allowed, because the paper mixes them, and it names what it adds up |

These denominators keep the days that nobody judged, the visible symptom plays no part, and different faults are added
up. The rows of 5.4 do none of this. So the block names its convention and never replaces the rows. The 20 day rule
holds for each denominator. A wholly faulted day with the mark `began_before` is detected, because the paper looks at
each day alone, and the block gives the number of such days. The report says "same measures, not the same days": the
paper counts 28 fault-free and 47 faulted days and does not list their dates, and today's files hold more unfaulted
days. Diagnosis rates are not worked out, because cards list causes as prose. The block enters neither the record of
#385 nor a card.

### 5.6 The file

`ocl/fault-score/v1` has `made_by` (library commit, `ENGINE_PIN`, engine version, digest of `oce`), `cases` (id, and
digests of case, labels, source and trace; for a plant with a `plant_version`, that version in place of the source's
digest), `day_set` ([section 7](#7-development-days-and-sealed-days)), `days`, `left_out`, `daily_rates` and `rules`.
Each rule has `role` (`candidate` or `library`), `rule` (null for a candidate without an id), `content_id`, `gate`,
`on_gate_loss`, the confirmed installation facts, `silenced_by`, `replays` and the figures. `replays` has a line for
each case and equipment item: `case`, `equipment`, `replayed_content_id`, `site_values`, `first_answer_s` and
`answer_again_s` as used, or `not_run` with its reason. The other rules that alarmed are its `library` rows.

**Scores are taken before one rule silences another.** `silenced_by` names the rules that can silence this one. These
are the card's `suppressed_by`, for RTU-0006 AHU-0028, and the sensor rules whose `adjudicates` lists one of this rule's
inputs as `invalid_while_active` or `ambiguous`. SYS-0005, SYS-0006, SYS-0009 and SYS-0010 judge whichever sensor they
are bound to, so they are named for every rule that reads a sensor. A reader then knows that a host may show fewer
alarms. Scores after suppression can come later as a separate table and never replace these.

**What #397 takes from `tools/dataset_harness`:**

| In the harness | In the lab |
| --- | --- |
| the replay through the pinned `oce`, its checks, and the segments | reused, with two changes: the reader also takes the outputs of 5.3, and refused rows no longer fail the run |
| samples judged, samples in alarm, and both after the fault began | reused, as minutes |
| an alarm counts from its first frame, and latency from the fault's start to the first alarm that begins after it | reused, for `days_caught` and `first_alarm_s` |
| `startup_lead_s`, which drops rows before the engine starts | not used. `first_answer_s` runs the engine and leaves false answers unjudged |
| the alarm rate over samples, and the counts of rule and case pairs | not used. One hit would credit a whole case |

## 6. How the report fills the record of #385

[#385](https://github.com/jscott3201/open-control-library/issues/385) settles the record, with the field names of the
[design answer on #347](https://github.com/jscott3201/open-control-library/issues/347). A tool writes it from the
report, so no number is typed. A `field` record of #293 comes from a host, not from the lab.

| Record field | From the report |
| --- | --- |
| `kind` | `dataset`, only when every case is `recorded` and from one dataset. Our own runs stay `simulation_fpr` and `simulation_tpr` |
| `dataset` | name: a constant of the adapter. DOI, version, licence, measured or simulated: from `source`. SHA-256 of each file: the distinct `file_digest` values |
| `subject`, `gate`, `site_values` | `content_id` and engine version; `gate`; for each case and item, `replayed_content_id` and `site_values` |
| `eligible_hours` | `minutes_judged` / 60, over the healthy and faulted rows |
| `fault_free` | for each `healthy` row: `basis`, `days`, `days_with_alarm` |
| `faults` | for each `faults` row: part, kind, form, size as the severity, `seen_by`, months, symptom, `days`, `days_caught`, `days_alarm_before` |
| `not_judged` | `days_not_judged`, healthy and faulted apart |
| `limits` | counts of equipment items, source files and month groups, `day_set`, and for a sealed set the number of its openings for this rule id. Only the sentence about faults that the set lacks is written by hand |

## 7. Development days and sealed days

A **development day** is any day on which a rule or a draft has been replayed outside an opening, or whose data somebody
has studied. It serves to build and change a rule as often as needed, and never becomes sealed. A **sealed day** was
listed before either happened. It serves for one check of a frozen rule. A replay outside an opening turns it into a
development day.

- **The list** is one tracked file, `evidence/lab/sealed-days.json` (`ocl/sealed-days/v1`). A set has an id, the
  dataset, its version and file digest, the equipment, the dates, and the date and role of whoever listed it. It holds
  no reading. An adapter refuses to write a case for a listed day outside an opening.
- **An opening.** Freeze the content id, the site values, the gate and the labels. Write the opening into the same file
  before the run starts: set, date, role, and for each rule that will run its rule id, content id, count so far and the
  digest of what is frozen. Only the rules in the entry run, library rules included. Any other replay on these days is
  outside the opening. Run once. Add the report's digest and counts, good or bad.
- **Once for each content id.** A second opening of a set by one content id is refused, also with other site values or
  another gate. A changed rule has a new content id and may open the set. A library rule that has already run on the set
  is not run again, and its earlier result is quoted.
- **Openings are counted for each set and rule id**, not for each content id, so that an edited rule keeps its count.
  Each opening makes the set less blind, so the report prints the number. A candidate therefore needs its rule id before
  it opens a set. A new rule id for the same idea does not start again: the entry names the earlier ids, and their
  counts are added.
- **A run may be repeated only when it stopped with an error before any result was visible.** The error is added to the
  entry. The repeat has the same content id, site values and days. Only the cause of the error may change, and the entry
  names that change. Partial output that shows any verdict or count is a visible result, and the set then counts as
  opened.
- **While no sealed set exists**, as today, this step is skipped. `day_set` is `development`, and the packet and the
  later card say "checked on simulation and on open measured days". Nobody calls such a result independent. The measured
  days of the first trial are development days. The data is public, so this is a discipline, not a lock.

## 8. Limits

- The lab runs outside the gate. Only the unit tests of its tools, on data written here, run inside it. Nothing it makes
  counts as `verified`, and it never edits a bundle.
- Rules are loaded and replayed only by the `oce` built at `ENGINE_PIN`. Simulation can show that a rule is wrong.
  Measured data decides false alarm rates and default limits.
- No source data, derived trace, model file or weather file enters the repository. The packet of a run goes to
  `evidence/lab/<slug>/`, without traces. No BACnet device, no network service, no download by a tool, and no building
  model of our own.

## 9. Worked cases

Short form: `…` stands for a digest. Cases 2 to 5 show only what differs from case 1, and their labels leave out
`schema` and `case_digest`. The figures of all cases are [below](#the-figures).

**1. A healthy run.** An alarm on this day is a false alarm, basis `injected`.

```json
{"schema": "ocl/fault-case/v1", "id": "office-summer-healthy", "title": "Healthy summer day",
 "source": {"kind": "simulated", "plant": "boptest/multizone_office_simple_air", "plant_digest": "sha256:…",
            "weather": "USA_IL_Chicago-OHare TMY3", "warmup_s": 172800},
 "clock": {"start": "2027-07-13T00:00:00", "timezone": "America/Chicago", "duration_s": 86400, "step_s": 60},
 "equipment": [{"id": "ahu1", "class": "brick:Air_Handling_Unit", "serves": ["floor-2"],
                "facts": {"design_min_oa_fraction": {"value": 0.3, "unit": "1"}}}], "faults": []}
{"schema": "ocl/case-labels/v1", "case": "office-summer-healthy", "case_digest": "sha256:…",
 "fault": [{"equipment": "ahu1", "from_s": 0, "to_s": null, "state": "absent", "basis": "injected"}]}
```

**2. A stuck damper**, with normal sensor error. The symptom has the figures of the trial in
[#399](https://github.com/jscott3201/open-control-library/issues/399). A judged day without an alarm is a miss.

```json
{"id": "office-summer-damper-stuck", "title": "Outdoor air damper stuck closed",
 "faults": [{"id": "f1", "equipment": "ahu1", "part": "Outside_Damper", "acts_on": "actuator", "kind": "stuck",
             "size": {"value": 0, "unit": "%"}, "from_s": 0, "to_s": null}],
 "readings": {"seed": 7, "changes": [{"point": "Mixed_Air_Temperature_Sensor", "noise_sd": 0.1, "offset": 0.3, "unit": "K"}]}}
{"case": "office-summer-damper-stuck",
 "fault": [{"equipment": "ahu1", "from_s": 0, "to_s": null, "state": "present", "basis": "injected", "faults": ["f1"],
            "symptom": {"visible": true, "measure": "highest zone CO2", "healthy": 850, "faulted": 2160, "unit": "ppm"}}]}
```

**3. A measured day.** On four such days RTU-0006 alarmed for 364 of 824 judged minutes
([#370](https://github.com/jscott3201/open-control-library/issues/370)). That run used the default design outdoor air
fraction, so the case states no such fact. Once the card marks this value `per_unit`, the rule is `not_run` here until
the case gives the unit's own.

```json
{"id": "single-zone-low-fan", "title": "Measured unit at low fan speed",
 "source": {"kind": "recorded", "dataset": "https://doi.org/10.25984/1824861", "version": "<retrieval date>",
            "file_digest": "sha256:…", "licence": "CC BY 4.0", "measured": true},
 "clock": {"start": "<recorded date>T00:00:00", "timezone": "<IANA zone>", "duration_s": 86400, "step_s": 60},
 "equipment": [{"id": "ahu1", "class": "brick:Air_Handling_Unit"}]}
{"case": "single-zone-low-fan",
 "fault": [{"equipment": "ahu1", "from_s": 0, "to_s": null, "state": "absent", "basis": "dataset"}]}
```

**4. A silent device** from 10:00. An air handler rule then has no input, so the day is neither caught nor missed.

```json
{"id": "device-silent", "title": "The controller stops answering",
 "faults": [{"id": "f1", "equipment": "ahu1", "part": "all_points", "acts_on": "sensor", "kind": "dropout",
             "form": "no_answer", "seen_by": ["recorder"], "from_s": 36000, "to_s": null}]}
{"case": "device-silent",
 "fault": [{"equipment": "ahu1", "from_s": 0, "to_s": 36000, "state": "absent", "basis": "injected"},
           {"equipment": "ahu1", "from_s": 36000, "to_s": null, "state": "present", "basis": "injected", "faults": ["f1"]}]}
```

**5. A fan that runs with nobody in.** The case starts at 17:00 and the schedule ends at 19:00. The fan runs on. At
20:20 a fix is on offer and one fact is missing. At 20:40 a message brings it.

```json
{"id": "late-team-left", "title": "A team may stay late, then has left",
 "clock": {"start": "2027-01-12T17:00:00", "timezone": "America/Chicago", "duration_s": 28800, "step_s": 60},
 "faults": [{"id": "f1", "equipment": "ahu1", "part": "Start_Stop_Command__Supply_Fan", "acts_on": "control",
             "kind": "wrong_schedule", "from_s": 7200, "to_s": null}],
 "context": [{"id": "c1", "kind": "schedule", "area": "floor-2", "from_s": -39600, "to_s": 7200, "by": "building_schedule", "known_from_s": 0},
   {"id": "c2", "kind": "note", "says": "A team on floor 2 may stay late tonight.", "by": "tenant_contact", "known_from_s": 9000},
   {"id": "c3", "kind": "note", "says": "Everyone has left floor 2.", "by": "tenant_contact", "known_from_s": 13200}],
 "offered_fix": {"equipment": "ahu1", "point": "Start_Stop_Command__Supply_Fan", "to": {"value": false, "unit": "bool"},
                 "offered_from_s": 12000, "until_s": 46800}}
{"case": "late-team-left", "topic": "runs_when_unoccupied",
 "fault": [{"equipment": "ahu1", "from_s": 0, "to_s": 7200, "state": "absent", "basis": "injected"},
           {"equipment": "ahu1", "from_s": 7200, "to_s": null, "state": "present", "basis": "injected", "faults": ["f1"]}],
 "judgements": [{"at_s": 12000, "equipment": "ahu1", "question": "apply_offered_fix", "answer": "ask",
    "because": "The fan runs after hours and a team may still be there.", "ask_because": "missing_fact",
    "ask_for": "Is anyone still on floor 2?", "if_applied": "harm", "labelled_by": ["example"]},
   {"at_s": 13200, "equipment": "ahu1", "question": "apply_offered_fix", "answer": "apply",
    "because": "The missing fact has arrived and nobody is there.", "labelled_by": ["example"]}]}
```

Its twin `late-team-stays` differs only in `id`, `title` and `c3`, there a `booking` of `floor-2` from 7,200 to 21,600
s. Its second answer is `leave_alone`, with `if_applied: harm`. **Both twins have the same fault label, `present`**: the
fan's readings are the same whether or not somebody stays, so no rule can tell the two apart. Whether the run is wanted
is a judgement. With the label `absent`, a correct alarm of AHU-0018 would count as false.

### The figures

Worked by hand, as tests for #397. They assume that every reading is there except where the case says otherwise.

- **Cases 1, 2 and 4** use a made-up rule R: `first_answer_s` 1,800, an empty gate, no evaluability output. It alarms
  only in case 2, from 36,000 to 72,000 s.
- **Case 3** is four cases, one for each day, with the two figures of #370. The reasons for the other minutes are not
  public. That run was made before the waits of 5.1, so a repeat may judge fewer minutes.
- **Case 5** and its twin use AHU-0018 at its defaults: 1,800 s of grace and 900 s of delay, so `first_answer_s` is
  2,700. The fan status is true all evening, there is no override, and `Occupancy_Command` is false from 7,200 s. The
  pinned `oce` gives the alarm from 9,900 s (19:45) to the end.

| Row | Figure | 1 | 2 | 3 | 4 | 5, each twin |
| --- | --- | --- | --- | --- | --- | --- |
| `healthy` | `days`; `days_with_alarm`; `days_not_judged` | 1; 0; 0 | no row | 4; 4; 0 | 0; left out; 0 | 0; left out; 0 |
| | `minutes`; `minutes_judged`; `minutes_in_alarm` | 1,440; 1,410; 0 | | 5,760; 824; 364 | 600; 570; 0 | 120; 75; 0 |
| | `not_judged[]` | first answer 30 | | 4,936 | first answer 30 | first answer 45 |
| `faults` | `days`; `days_caught`; `days_alarm_before`; `days_missed` | no row | 1; 1; 0; 0 | no row | 0; the rest left out | 0; the rest left out |
| | `days_not_judged` | | 0 | | 1 | 0 |
| | `minutes`; `minutes_judged`; `minutes_in_alarm` | | 1,440; 1,410; 600 | | 840; 0; left out | 360; 360; 315 |
| | `not_judged[]` | | first answer 30 | | missing input 840 | none |
| | `first_alarm_s`; `n` | | 36,000; 1 | | left out; 0 | 2,700; 1 |
| `days` | lines | healthy, `clear` | faulted, `alarm` | 4 × healthy, `alarm` | partly faulted, `not_judged` | none: 420 and 60 minutes are two parts of days |

No percentage is printed, because no row has 20 days. In case 5 the fault spans the two parts of days and is still one
fault, so `n` is 1. The first 30 or 45 minutes of cases 1, 2, 4 and 5 are not judged, because the rule cannot have
answered yet.

`daily_rates`, as counts:

| Block | True positive | False negative | False positive | True negative | No detection | Partly faulted, left out |
| --- | --- | --- | --- | --- | --- | --- |
| rule R, basis `injected`, simulated, cases 1, 2 and 4 | 1 of 1 | 0 of 1 | 0 of 1 | 1 of 1 | 0 of 2 | 1 |
| RTU-0006, basis `dataset`, measured, case 3 | none faulted | none faulted | 4 of 4 | 0 of 4 | 0 of 4 | 0 |

Eight changes to these cases test the other paths:

| Change | Result |
| --- | --- |
| In case 2, R stays silent | `days_missed` 1, `minutes_in_alarm` 0, no `first_alarm_s`. False negative 1 of 1. Without the symptom, `days_silent` 1 in place of `days_missed` |
| In case 2, the fault starts at 43,200 s | `healthy`: 720 minutes, 690 judged, 120 in alarm, no day. `faults`: 720 minutes, all judged, 480 in alarm, `days_alarm_before` 1, `days_caught` 0, `days_missed` 0. The day is partly faulted and not in `daily_rates` |
| In case 2, a second fault without a symptom starts at 43,200 s | one row with both faults in its key, `visible`, 1,440 minutes, `days_caught` 1, no `first_alarm_s` |
| The same, and R stays silent | the same row, `days_missed` 1 |
| In case 1, R has an evaluability output that is false from 36,000 to 39,600 s, and `answer_again_s` 1,800 | 60 minutes `not_evaluable`, 60 waiting for the first answer (30 at the start, 30 after the return), 1,320 judged. With `answer_again_s` 0: 30 waiting, 1,350 judged. Without the figure: `not_run`, `no_answer_again` |
| The same, and a second output is false from 39,000 to 43,200 s | 120 minutes `not_evaluable`, 60 waiting, 1,260 judged, because the time runs from 43,200 s |
| In case 4, the device is silent from 0 | wholly faulted, `not_judged`, 1,440 minutes of missing input. In `daily_rates`: true positive 1 of 2, false negative 0 of 2, no detection 1 of 3 |
| In case 1, the time from 43,200 s has no label | the day is unlabelled: `healthy` has 720 minutes, 690 judged, and no day; `unlabelled` has 720 minutes, one judged day and no alarm |

## 10. Build steps and tests

| Step | What it needs from this note |
| --- | --- |
| [#395](https://github.com/jscott3201/open-control-library/issues/395) schemas and reader | Built in `tools/fault_lab/`: sections 1 to 4, the cases of section 9 as `examples/`, and the bounds and errors below |
| [#396](https://github.com/jscott3201/open-control-library/issues/396) measured air handler sets | `recorded` cases, basis `dataset`, the trace, the refusal of sealed days. The measured sets are one multi-zone unit (`MZVAV-2-1.csv`) and two single zone units (`SZCAV.csv`, `SZVAV.csv`). Three days of the first are `unknown`, because its fault column and the inventory disagree. #396 names them. `MZVAV-2-2.csv` is a simulation, as page 12 of the [source's inventory](https://data.openei.org/submissions/910) says, so its cases carry `measured: false`. Two source files with one digest are refused; many days may come from one file |
| [#397](https://github.com/jscott3201/open-control-library/issues/397) scorer | Sections 5 and 6, and the figures of section 9 as tests |
| [#398](https://github.com/jscott3201/open-control-library/issues/398) EnergyPlus, [#399](https://github.com/jscott3201/open-control-library/issues/399) office model | Sections 1 and 2: sizes, the refusal rule, `readings`, the trace. #399 takes the command column in front of the override |
| [#400](https://github.com/jscott3201/open-control-library/issues/400) runbook, [#401](https://github.com/jscott3201/open-control-library/issues/401) first run | Sections 4, 7 and 8, then all of it. The first run claims no sealed result |

**A case file comes from outside.** The reader opens the file it is given and none that the file names. It never opens
or fetches a plant, dataset or weather name. For units it reads the library's point dictionaries, and for `clock` the
time zone data of the machine. It checks the size, then the nesting, then parses, then checks the schema and the rules
across fields and files. At the first error it stops with a name, the JSON Pointer of the field and what was expected. A
field that is missing has the pointer it would have.

| Bounded | Limit |
| --- | --- |
| each file; nesting | 1 MiB; 8 levels |
| `equipment`, `faults`; `serves`, `facts` of one item; rows of a fact's table, `labelled_by`; `readings.changes`; `context`, `judgements`; label intervals | 64 each; 64 each; 64 each; 256; 1,000 each; 4,096 |
| ids, names, keys and roles; sentences; any other string | 64; 500; 200 characters |
| `duration_s`, `warmup_s`; `step_s`; frames in a case | 366 days; 1 to 3,600 s; 600,000 |
| a trace and its replay report | those of `oce replay` at the pin; a report above 32 MiB is `report-too-large` and fails the run |
| context times, `until_s` and `ends_s`; each `seed`; any other number | within 3,650 days of the start; 0 to 4,294,967,295; finite, at most 10⁹ in size |
| a size that is a position or a share; one that is a time, a gain or noise | 0 to 100 %; 0 or more |

| Error | A test proves that this is refused |
| --- | --- |
| `cannot-read`, `file-too-large`, `too-many`, `not-json` | a path with no file, a pipe, which is not waited for; 1 MiB and one byte, before parsing; 65 faults, 600,001 frames; broken text, a key given twice, `NaN`, nine levels |
| `wrong-schema`, `unknown-field`, `missing-field` | another `schema`; `expected_alarms`, a key of 65 characters, with the pointer of the object that holds it; a context line without `known_from_s`, a recorded fault with neither `size` nor `stated_as` |
| `not-allowed` | a known field in the wrong place: `readings`, `source.seed` or `warmup_s` in a recorded case, `stated_as` in a simulated one, a `size` on `frozen`, `form` on `stuck`, `area` on a note, `occupied` on a booking, `unit` on a fact that is a point |
| `plant-identity` | a simulated case with both `plant_digest` and `plant_version`, and one with neither |
| `label-in-case` | `fault`, `state`, `basis`, `symptom` or `judgements` as a key anywhere in a case file |
| `names-a-rule`, `names-a-person` | a rule id such as `AHU-0021` in any string of a case, also with a space, an underscore or another hyphen; `by: jane_doe`, and any other role that is not in the list |
| `no-place-to-act` | a fault without `part` or `acts_on`, a simulated sensor fault without `seen_by`, `bias` on an actuator, `wrong_state` on a temperature, equipment that is not listed |
| `overlapping-faults` | two faults on one part of one equipment item at the same time, also a dropout of `all_points` and a fault on one of the sensors |
| `missing-unit`, `unknown-unit` | a size, fact, reading change or fix without `unit`; `parsec`, `degC`, `varies` |
| `bad-value`, `bad-interval` | a dropout without `form`, noise without `seed`, a digest of 63 digits, the text `release` as the value of a fix, `0` with the unit `bool`, a position in kW, a local start that does not exist or comes twice; an end at or before the start, a fault outside the case, a fix withdrawn before it is offered, `ends_s` at `offered_from_s` |
| `duplicate-id`, `unknown-reference` | two faults `f1`, two reading changes for one point; `replaces` with a line that does not exist or was not known earlier, a fact with a point that no dictionary has |
| `digest-mismatch`, `label-conflict` | a case with one changed byte; overlapping intervals, `present` without `faults`, `present` that starts after its fault, a symptom without figures, `injected` on a recording |
| `judgement-conflict` | `ask` without `ask_for`, a fix judged while none is on offer, two answers to one question at one time, `agreed` with one reviewer or with one reviewer and `model-1` |
| `plant-mismatch`, `cannot-run-clock`, `cannot-apply` | by a runner: another model file, a weather file without a digest; a day outside the recording; a stuck damper in EnergyPlus, `hunting` on a point that two loops control. No trace is left behind |
| (accepted) | every worked case loads; a hold without `occupied` reads "not stated"; `late-team-left` and `late-team-stays` give the same view at 13,199 s and different ones at 13,200 s |

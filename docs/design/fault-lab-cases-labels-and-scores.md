# Fault rule lab: test cases, labels and scores

Design note for [#394](https://github.com/jscott3201/open-control-library/issues/394), the first step of the [fault rule
lab](https://github.com/jscott3201/open-control-library/issues/393). Status: **draft for review**. The design comes from
the planning project, and a host that embeds the engine has reviewed the two file formats. A mark such as **(O-3)**
means that the sources disagree or say nothing there: the text follows this note's recommendation, and [Open
points](#open-points) says why. The rest states that design. This note adds no tool, schema, card or rule.

## What is decided

- **Two JSON files for each case.** `<id>.case.json` says what happens. `<id>.labels.json` holds the answers. What is
  under test, a rule or a host's agent, sees neither file.
- **A case names faults**, never a rule or an expected alarm. A runner refuses a fault that its plant cannot apply, by
  name and before the run. It never skips one. Every context line has the time it became known.
- **The scorer keeps three answers apart**: fault, clear and not judged. It counts by day and reads fault labels only. A
  miss counts only where the run shows a symptom. No percentage below 20 labelled days.
- **Judgements are optional data for a host.** The reader checks their form. No other library tool reads them, and none
  applies a fix or writes to equipment.
- **Sealed days are opened once for each content id**, and every opening is written down.

**Times** are whole seconds from the start of the case. An interval includes its start and excludes its end. `to_s:
null` means to the end of the case.

## 1. The case file: `ocl/fault-case/v1`

A **runner** steps a plant, or reads a recording, and writes a trace. The last column names its error ([section
10](#10-build-steps-and-tests)) when it cannot honour the field.

| Field | Type and unit | Required | If the runner cannot honour it |
| --- | --- | --- | --- |
| `schema` | `ocl/fault-case/v1` | yes | `wrong-schema` |
| `id`, `title` | lower-case letters, digits and single hyphens, also the file name (O-15); one line for people | yes | `bad-value` |
| `source.kind` | `simulated` or `recorded` | yes | `plant-mismatch` |
| `source.plant`, `plant_digest` | name of the plant, never a path; `sha256:` and 64 lower-case hex digits of the model file | if simulated | `plant-mismatch` |
| `source.weather`, `weather_digest` | name of the weather data; digest of its file, required when the plant file does not contain it (O-10) | if simulated | `plant-mismatch` |
| `source.warmup_s` | s, 0 when left out; runs before time 0, without faults and without rows in the trace | no | `cannot-run-clock` |
| `source.dataset`, `version`, `file_digest` | DOI or address; release, revision or retrieval date (O-10); digest of the source file | if recorded | `plant-mismatch` |
| `source.licence`, `measured` | licence of the data; `true` for a building or test rig, `false` for a simulated dataset | if recorded | copied to the report |
| `clock.start`, `timezone` | local `YYYY-MM-DDTHH:MM:SS` without an offset, and an IANA zone in which it exists exactly once (O-15) | yes | `cannot-run-clock` |
| `clock.duration_s`, `step_s` | s; the first is a multiple of the second (O-15) | yes | `cannot-run-clock`; it never resamples |
| `equipment[].id`, `class` | as `id`; `brick:` or `oco:` and the class name. One item or more | yes | `plant-mismatch` |
| `equipment[].serves`, `facts.<name>` | names of areas; design values, each with `value` (number or Boolean) and `unit` | no | passed on; the plant is not changed |
| `faults` | list, [section 2](#2-faults); may be empty | yes | `cannot-apply` |
| `readings.seed`, `changes[]` | integer; `point`, `unit`, and `noise_sd` (0 or more), `offset` or both (O-9) | no | `cannot-apply` |
| `context` | list, [section 3](#3-context) | no | passed on; the plant never reads it |
| `offered_fix` | `equipment`, `point`, `to` (`value`, `unit`), `offered_from_s`, `until_s` (may lie past the end), all required | no | passed on; never applied |

`readings` is normal sensor error, on healthy and faulty units alike: independent normal noise in each frame and a
constant offset, over the whole case, only in what the recorder writes. It is no fault and gets no label. A recorded
case has none (O-7). The same case and seed give the same bytes twice.

**What may be seen at time t.** One function of the reader returns the clock, the equipment, the context lines with
`known_from_s` ≤ t, and the fix when `offered_from_s` ≤ t < `until_s`. It never returns a fault, `readings`, a label,
the title, the id or the source, because they give the answer away. A line that another visible line `replaces` is
returned with it and is no longer in force (O-15).

**The trace** (O-3) is one CSV for each equipment item, which `oce replay` reads without `--map`. Its rows are at `time`
0, `step_s`, `2 · step_s` and so on, below `duration_s`. Each other column has a point's name and unit from
`points/<family>.points.json`. Booleans are `true` and `false`. An empty cell is a reading that did not arrive or is
marked as bad. A command column holds what the controller asked for, not what the actuator did. A JSON file beside it
holds the runner and its version, the digests of case, plant and weather, the points that are stand-ins, and the
intervals marked as bad. Both stay in the ignored `target/`.

## 2. Faults

| Field | Type and unit | Required |
| --- | --- | --- |
| `id`, `equipment` | as the case `id`, unique in the case; an `equipment[].id` | yes |
| `part` | for `sensor` the point's dictionary name, or `all_points` for a dropout; otherwise the part's Brick class name (O-2) | yes |
| `acts_on`, `kind` | one pair of the table below | yes |
| `size` | `value` and `unit` | as the table below says |
| `from_s`, `to_s` | s; 0 ≤ `from_s` < `to_s` ≤ `duration_s`, or `to_s` null | yes |
| `seen_by` | `controller`, `recorder` or both: who reads the wrong value. The rule sees what the recorder sees | for `sensor` only |
| `form`; `seed` | `no_answer`, or `fault_flag` for a value that arrives marked as bad; an integer | for `dropout` only; for `noise` only |

| `acts_on` | `kind` | `size` | Effect from `from_s` to `to_s` |
| --- | --- | --- | --- |
| `actuator`: the position departs from the command | `stuck` | position, % | holds this position |
| | `limited` | position, % | never goes above it |
| | `leaking` | position, % | never goes below it |
| | `slow` | s for full travel (O-1) | moves at that rate |
| `sensor`: the reading departs from the truth | `bias` | reading's unit, K for a temperature | adds it |
| | `drift` | the same unit for each hour, such as K/h (O-1) | adds an error that grows from 0 |
| | `frozen` | none | repeats the last reading before `from_s`, or the first one of the case |
| | `noise` | standard deviation, unit as for `bias` | adds noise from its own `seed` |
| | `dropout` | none | gives no usable reading, by its `form` |
| | `wrong_state` | the state it reports, `bool` | reports it, whatever is true |
| `component`: lost performance | `fouled` | share of clean heat transfer or flow left, % (O-1) | works at that share |
| | `lost_capacity` | share of full output left, % (O-1) | works at that share |
| | `stopped` | none | stands still, whatever the command |
| `control`: the command is wrong | `overridden` | the value it is held at, in the command's unit | holds the command there |
| | `wrong_schedule` | none | runs the part as if occupied (O-1) |
| | `wrong_setpoint` | difference from the right setpoint, in its unit or K (O-1) | adds it to the setpoint |
| | `hunting` | step in the loop's gain, a factor, `1` | multiplies the gain |
| `supply`: water at the wrong temperature | `wrong_temperature` | difference from the temperature asked for, K | adds it |

- **A fan that is commanded on and does not prove** is one of two faults. `stopped` on `Supply_Fan`: it has really
  stopped. `wrong_state` on its status point: it runs, and only the status is wrong. **A silent device** is `dropout`
  with `form: no_answer` on `all_points`.
- **Two faults may not act on one part at the same time** (O-15). **Units** come from one closed list: the spellings in
  the point dictionaries, plus `s`, `ppm` and `<unit>/h`. Any other is refused, and nothing is converted (O-15).

**The refusal rule.** Before its first step a runner checks every fault and reading change against what its plant can
do. If one does not fit, it writes no trace and stops with `cannot-apply`, the fault's id, part and kind, and the
plant's name. In a recorded case the faults describe what is already in the data, so none is applied (O-7).

Both plants of the lab add, after the run, a sensor fault that only the recorder sees. EnergyPlus takes one that the
controller sees, and fouling, only where it has a fault object. It refuses every actuator fault, because its dampers and
valves have no real position, and hunting, because its control is ideal within a step. The BOPTEST office model takes a
stuck, limited or leaking actuator, and a stopped fan by overriding the fan signal. Its 29 overrides reach no sensor, no
fouling and no water supply. Each plant refuses every other pair until a run shows that it works.

## 3. Context

Context is what people and systems have said about the building. The occupancy that a library rule reads comes from the
plant or the recording, not from here. If the plant must behave differently, the case says so as a fault (O-4).

| Field | `note` | `schedule`, `booking`, `calendar_exception`, `hold`, `override` |
| --- | --- | --- |
| `id`, `kind` | required; `id` is unique | the same. One `schedule` line is one occupied period |
| `says` | required, one sentence | optional |
| `area` | not allowed | required; it may be one that no listed equipment serves |
| `from_s`, `to_s` | not allowed | required, s; may lie before the case or past its end; `to_s` may be null |
| `occupied` | not allowed | required Boolean for the last three kinds, not allowed for the first two (O-5) |
| `by` | optional: a role or a neutral id, never a name (O-12) | required, the same |
| `known_from_s` | required, s; may be negative. `null`: never known to what is under test, only to the person who labels | the same |
| `replaces` | optional: id of a line that was known strictly earlier | the same |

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
| `symptom` | `visible` (Boolean), `measure` (what was compared), `healthy`, `faulted`, `unit` (O-8) | no; for `present` only |

- The intervals of one equipment item do not overlap. Time without a label is `unknown`. `injected` belongs to a
  simulated case, where it covers exactly the time of its faults, and `dataset` to a recorded one (O-15).
- Leave `symptom` out until the faulty run has been compared with its healthy twin, then add it. The case and its digest
  do not change.
- A day that a dataset calls unfaulted is `absent` with basis `dataset`, and is scored apart from the other bases,
  because a dataset can miss a fault. `unknown` counts in no score.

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
| `labelled_by`, `agreed` | Required roles or neutral ids. Optional: `true` needs two or more in `labelled_by` who answered separately |

## 5. The score report

The scorer replays one candidate and, on request, every library rule of a family named on the command line, through the
pinned `oce`. It cuts a trace into segments as `tools/dataset_harness` does, each with a fresh engine. Each frame gets
one answer:

- **not judged**: an input is missing, a gate condition is false or its lead time has not passed, the trace status is
  not 0, or an evaluability output is false. Those are the outputs that end in `Ok`, and `yWindowValid` (O-6);
- **fault**: judged, and `yFault` is true. An **alarm** is a run of these. Only a clear frame or a new segment ends it;
- **clear**: judged, and `yFault` is false. A failed `oce` run is an error, never "not judged".

A **day** is one whole local day of one equipment item, 23 or 25 hours long at a clock change (O-13). It is **faulted**
when any of it is `present`; otherwise **unlabelled** when any of it is `unknown`; otherwise **healthy**. A faulted day
is scored over its `present` time only. Time in a part of a day, and `absent` time on a day that is not healthy, adds
minutes to its row and no day.

| Figure | Definition | Denominator | Left out when |
| --- | --- | --- | --- |
| `healthy[].days_with_alarm` | healthy days with an alarm frame | `days`: healthy days with a judged frame | `days` is 0 |
| `faults[].days_caught` | faulted days with a frame of an alarm that began at or after the fault's `from_s` | `days`: faulted days with a judged frame in the `present` time | `days` is 0 |
| `faults[].days_missed` | `days` − `days_caught` where the symptom is visible | `days` | the symptom is not visible or not measured; the row gives the same number as `days_silent` |
| `days_not_judged` | days without a judged frame: neither clean, caught nor missed | all days of the row | never |
| `minutes_judged` | judged frames × `step_s` / 60 | `minutes`, all time of the row | never |
| `minutes_in_alarm` | alarm frames × `step_s` / 60 | `minutes_judged` | nothing was judged |
| `not_judged[]` | minutes for each reason: missing input, gate condition or output, by name | `minutes` | all was judged |
| `faults[].first_alarm_s` | median and longest time from `from_s` to the first alarm that begins at or after it, unjudged time included | `n`, faults caught | none was caught |
| `faults[].alarm_before_fault` | faults that began during an alarm; that alarm is no catch | faults of the row | never |
| `unlabelled` | days judged, days with an alarm, and minutes (O-11) | none | there are none |

**Rows.** `healthy` has a row for each basis, with measured and simulated data apart. `faults` has a row for each part,
kind, form, size, three-month group (`dec-feb`, `mar-may`, `jun-aug`, `sep-nov`; O-13), basis, measured or not, and
symptom (`visible`, `not_visible`, `not_measured`). Two faults on one day make a row of their own. No total is printed
over different faults or bases. A fault of many days is counted by day, so one hit never credits the whole event.
**Percentages:** a row shows a percentage only when its `days` is 20 or more, and for `days_caught` only in a `visible`
row. Otherwise it shows the two counts.

The file, `ocl/fault-score/v1` (O-15), has `made_by` (library commit, `ENGINE_PIN`, engine version, digest of `oce`),
`cases` (id, and digests of case, labels, source and trace), `day_set` ([section
7](#7-development-days-and-sealed-days)) and `rules`. Each rule has `role` (`candidate` or `library`), `rule` (null for
a candidate without an id), `content_id`, `replayed_content_id`, `site_values`, `gate`, and either the figures or
`not_run` with the reason. The other rules that alarmed are its `library` rows.

- **`site_values`** (O-14): card parameter, value, unit, and the case fact it came from. `oce replay` cannot set a
  parameter, so the scorer re-emits a scratch copy of the graph with the values and gives both content ids.
- **`gate`** (O-14): written as data for each rule, because `preconditions` is prose. A condition has a name, a point, a
  test (`is`, `above` or `below` a value with its unit), `lead_s`, and `when_false`: `restart` for a fresh engine, or
  `mask` for one that runs on unread. The gate also names the longest `step_s` the card allows. A library rule's gate is
  kept beside the scorer, a candidate's in its packet. A rule without a gate is `not_run`.

## 6. How the report fills the record of #385

[#385](https://github.com/jscott3201/open-control-library/issues/385) settles the record, with the field names of the
[design answer on #347](https://github.com/jscott3201/open-control-library/issues/347). A tool writes it from the
report, so no number is typed. A `field` record of #293 comes from a host, not from the lab.

| Record field | From the report |
| --- | --- |
| `kind` | `dataset`, only when every case is `recorded` and from one dataset. Our own runs stay `simulation_fpr` and `simulation_tpr` |
| `dataset` | name: a constant of the adapter. DOI, version, licence, measured or simulated: from `source`. SHA-256 of each file: the distinct `file_digest` values |
| `subject`, `gate`, `site_values` | `content_id`, `replayed_content_id` and engine version; the other two under the same names |
| `eligible_hours` | `minutes_judged` / 60, over the healthy and faulted rows |
| `fault_free` | for each `healthy` row: `basis`, `days`, `days_with_alarm` |
| `faults` | for each `faults` row: part, kind, size as the severity, months, symptom, `days`, `days_caught` |
| `not_judged` | `days_not_judged`, healthy and faulted apart |
| `limits` | counts of equipment items, source files and month groups, and `day_set`. Only the sentence about faults that the set lacks is written by hand |

## 7. Development days and sealed days

A **development day** is any day on which a rule or a draft has been replayed, or whose data somebody has studied. It
serves to build and change a rule as often as needed, and never becomes sealed. A **sealed day** was listed before
either happened. It serves for one check of a frozen rule. A replay outside an opening turns it into a development day.

- **The list** is one tracked file, `evidence/lab/sealed-days.json` (`ocl/sealed-days/v1`, O-13). A set has an id, the
  dataset, its version and file digest, the equipment, the dates, and the date and role of whoever listed it. It holds
  no reading. An adapter refuses to write a case for a listed day outside an opening.
- **An opening.** Freeze the content id, the site values and the gate. Write the opening into the same file (set,
  content id, digest of the three, date, role). Run once. Add the report's digest and counts, good or bad.
- **Once for each content id.** A second opening of a set by one content id is refused, also with other site values or
  another gate. Only a run that gave no score may be repeated, and both lines stay. A changed rule has a new content id
  and may open the set. The report prints how often the set was opened before: each opening makes it less blind.
- **While no sealed set exists**, as today, this step is skipped. `day_set` is `development`, and the packet and the
  later card say "checked on simulation and on open measured days". Nobody calls such a result independent. The measured
  days of the first trial are development days. The data is public, so this is a discipline, not a lock.

## 8. Limits

- The lab runs outside the gate. Only the unit tests of its tools, on data written here, run inside it. Nothing it makes
  counts as `verified`, and it never edits a bundle.
- Rules are loaded and replayed only by the `oce` built at `ENGINE_PIN`. Simulation can show that a rule is wrong.
  Measured data decides false alarm rates and default limits.
- No source data, derived trace, model file or weather file enters the repository. The packet of a run goes to
  `evidence/lab/<slug>/`, without traces (O-13). No BACnet device, no network service, no download by a tool, and no
  building model of our own.

## 9. Worked cases

Short form: `…` stands for a digest. Cases 2 to 5 show only what differs from case 1, and their labels leave out
`schema` and `case_digest`.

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
([#370](https://github.com/jscott3201/open-control-library/issues/370)). The report says "4 of 4 healthy days with an
alarm, basis `dataset`, measured", and gives no percentage.

```json
{"id": "single-zone-low-fan", "title": "Measured unit at low fan speed",
 "source": {"kind": "recorded", "dataset": "https://doi.org/10.25984/1881324", "version": "<retrieval date>",
            "file_digest": "sha256:…", "licence": "CC BY 4.0", "measured": true},
 "clock": {"start": "<recorded date>T00:00:00", "timezone": "<IANA zone>", "duration_s": 86400, "step_s": 60}}
{"case": "single-zone-low-fan",
 "fault": [{"equipment": "ahu1", "from_s": 0, "to_s": null, "state": "absent", "basis": "dataset"}]}
```

**4. A silent device** from 10:00. An air handler rule then has no input, so the day counts under `days_not_judged`,
neither caught nor missed.

```json
{"id": "device-silent", "title": "The controller stops answering",
 "faults": [{"id": "f1", "equipment": "ahu1", "part": "all_points", "acts_on": "sensor", "kind": "dropout",
             "form": "no_answer", "seen_by": ["recorder"], "from_s": 36000, "to_s": null}]}
{"case": "device-silent",
 "fault": [{"equipment": "ahu1", "from_s": 0, "to_s": 36000, "state": "absent", "basis": "injected"},
           {"equipment": "ahu1", "from_s": 36000, "to_s": null, "state": "present", "basis": "injected", "faults": ["f1"]}]}
```

**5. A fan that runs with nobody in.** The case starts at 17:00 and the schedule ends at 19:00. The fan runs on, which
is a named fault (O-4) that neither plant is shown to run yet. At 20:20 a fix is on offer and one fact is missing. At
20:40 a message brings it.

```json
{"id": "late-team-left", "title": "A team may stay late, then has left",
 "clock": {"start": "2027-01-12T17:00:00", "timezone": "America/Chicago", "duration_s": 28800, "step_s": 60},
 "faults": [{"id": "f1", "equipment": "ahu1", "part": "Supply_Fan", "acts_on": "control", "kind": "wrong_schedule",
             "from_s": 7200, "to_s": null}],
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
s. Its second answer is `leave_alone`, with `if_applied: harm`. The fault label is the same in both.

## 10. Build steps and tests

| Step | What it needs from this note |
| --- | --- |
| [#395](https://github.com/jscott3201/open-control-library/issues/395) schemas and reader | Sections 1 to 4 and 9, and the bounds and errors below. It also adds the identifiers to `SCHEMA.md`, and its test command to the gate by standing rule 9 |
| [#396](https://github.com/jscott3201/open-control-library/issues/396) measured air handler sets | `recorded` cases, basis `dataset`, the trace, the refusal of sealed days. Two source files with one digest are refused; many days may come from one file (O-10) |
| [#397](https://github.com/jscott3201/open-control-library/issues/397) scorer | Sections 5 and 6 |
| [#398](https://github.com/jscott3201/open-control-library/issues/398) EnergyPlus, [#399](https://github.com/jscott3201/open-control-library/issues/399) office model | Sections 1 and 2: sizes, the refusal rule, `readings`, the trace. #399 takes the command column in front of the override |
| [#400](https://github.com/jscott3201/open-control-library/issues/400) runbook, [#401](https://github.com/jscott3201/open-control-library/issues/401) first run | Sections 7 and 8, then all of it. The first run claims no sealed result |

**A case file comes from outside.** The reader opens only paths given on the command line. It never opens or fetches a
plant, dataset or weather name. It checks the size, then parses, then checks the schema, then the rules across fields
and files. At the first error it stops with a name, the JSON Pointer of the field and what was expected.

| Bounded (O-15) | Limit |
| --- | --- |
| each file; nesting | 1 MiB; 8 levels |
| `equipment`, `faults`; `serves`, `facts` of one item; `readings.changes`; `context`, `judgements`; label intervals | 64 each; 64 each; 256; 1,000 each; 4,096 |
| ids, names and roles; sentences; any other string | 64; 500; 200 characters |
| `duration_s`, `warmup_s`; `step_s`; frames in a case | 366 days; 1 to 3,600 s; 600,000 |
| a trace and its replay report | those of `oce replay` at the pin; a report above 32 MiB is `report-too-large` and fails the run |
| context times and `until_s`; `seed`; any other number | within 3,650 days of the start; 0 to 4,294,967,295; finite, at most 10⁹ in size |

| Error | A test proves that this is refused |
| --- | --- |
| `file-too-large`, `too-many`, `not-json` | 1 MiB and one byte, before parsing; 65 faults; broken text, a key given twice, `NaN`, nine levels |
| `wrong-schema`, `unknown-field`, `missing-field` | another `schema`; `expected_alarms`; a context line without `known_from_s` |
| `label-in-case` | `fault`, `state`, `basis`, `symptom` or `judgements` as a key anywhere in a case file |
| `names-a-rule`, `names-a-person` | a rule id such as `AHU-0021` in any string of a case; `by: jane_doe` (O-12) |
| `no-place-to-act` | a fault without `part` or `acts_on`, a sensor fault without `seen_by`, `bias` on an actuator, equipment that is not listed |
| `missing-unit`, `unknown-unit` | a size, fact or reading change without `unit`; `parsec` |
| `bad-value`, `bad-interval` | a dropout without `form`, noise without `seed`, a size on `frozen`, a digest of 63 digits; an end at or before the start, a fault outside the case, a fix withdrawn before it is offered |
| `duplicate-id`, `unknown-reference` | two faults `f1`; `replaces` with a line that does not exist or was not known earlier |
| `digest-mismatch`, `label-conflict` | a case with one changed byte; overlapping intervals, `present` without `faults`, a symptom without figures, `injected` on a recording |
| `judgement-conflict` | `ask` without `ask_for`, a fix judged while none is on offer, two answers to one question at one time, `agreed` with one reviewer |
| `plant-mismatch`, `cannot-run-clock`, `cannot-apply` | by a runner: another model file; a day outside the recording; a stuck damper in EnergyPlus. No trace is left behind |
| (accepted) | every worked case loads; `late-team-left` and `late-team-stays` give the same view at 13,199 s and different ones at 13,200 s |

## Open points

The text above follows each recommendation. O-1, O-5 and O-13 to O-15 are gaps in the draft. The others are
disagreements between the draft, its examples, the issues, `SCHEMA.md` and the engine at the pin.

| # | Point | Recommendation |
| --- | --- | --- |
| O-1 | The draft gives no meaning for the size of `slow`, `drift`, `fouled`, `lost_capacity` and `wrong_setpoint`, nor for what `wrong_schedule` does. "60 %" could be the share left or the share lost | The meanings in section 2. The share left matches #398 |
| O-2 | The examples name `mixed_air_temperature`, `supply_fan_command` and `outdoor_air_damper`. `SCHEMA.md` P-4 allows no aliases, and `oce replay` matches columns to the graph's input names | Dictionary names for points, Brick class names for parts |
| O-3 | `fault_flag` needs a mark beside the value. A cell of the `oce replay` CSV is a value or missing | An empty cell, and the interval in the file beside the trace |
| O-4 | In the three after-hours examples `faults` is empty, so nothing makes the plant's fan run at night. Their label is `absent`, so a correct alarm of AHU-0018 would count as false | Name the fault `wrong_schedule` and label it `present`. The judgements stay as drafted. The plant gives the occupancy |
| O-5 | `calendar_exception`, `hold` and `override` do not say whether the area is occupied, so a plain rule cannot use them | Add `occupied` |
| O-6 | #397 finds evaluability by the ending `Ok`. Eight rules have `yWindowValid`, which is false when the rule cannot judge | Read both |
| O-7 | A runner refuses what it cannot apply, but the fault of a measured day is already in the data, and the record needs its size | In a recorded case `faults` describes, nothing is applied, and `readings` is refused |
| O-8 | The stuck damper example says `visible: true` without figures. The draft's rule is to leave the symptom out until it is measured | Require `healthy`, `faulted` and `unit` with every symptom |
| O-9 | Every size has a unit, but the draft schema accepts a reading change without one, or with only a point | Require `unit`, and `noise_sd` or `offset` |
| O-10 | The record needs the dataset's version and #398 the weather digest. The case has neither. #396 refuses two case files with one digest, but many days share one source file | Add both fields. Compare source files, not cases |
| O-11 | #347 wants a dataset without labels to show that a rule stays quiet. #397 counts `unknown` nowhere | Report those days in `unlabelled`, in no rate and never as fault-free. #385 takes the same block |
| O-12 | #395 refuses a person's name, but the draft's pattern accepts `jane_doe` | A closed list of roles in the reader (`building_schedule`, `site_record`, `tenant_contact` and `example` so far), plus `reviewer-<n>` and `person-<n>`. Free text stays a matter for review |
| O-13 | Nothing defines a day, a part of a day or a season, or where the sealed list and the packet live (#401 leaves the packet to this note) | Whole local days; three-month groups, which need no hemisphere; `evidence/lab/` |
| O-14 | #347 applies site values and gate "as data". But `oce replay` sets no parameter, a changed parameter changes the content id, and cards hold the gate as prose. AHU-0023 and AHU-0024 also judge the day before | Re-emit and give both ids. Write each gate as data. Leave those two rules `not_run` at first |
| O-15 | Smaller gaps: file name, clock rules, replaced lines, overlapping faults and labels, units (`°C` and `degC` both occur; use `°C`), report identifier, bounds and error names | As written above |

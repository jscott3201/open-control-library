# Results from public fault datasets: the record on a fault card

Design note for jscott3201/open-control-library#385, the first step of jscott3201/open-control-library#347. Status:
**decided**. The planning project approved the 13 choices below, P6 with conditions, in its design answers of
2026-12-25. They are worked in. This note adds no tool, schema, card or check.

It builds on the merged note [Fault rule lab: test cases, labels and
scores](fault-lab-cases-labels-and-scores.md), called "the lab note" here. That note says what a judged day, a caught day
and a gate are, and its section 6 says which figure of the score report goes where. Where an issue differs from it, it
rules. Words such as `days` and `basis` mean what they mean there.

## Decided choices

Source: two design answers, planning project, 2026-12-25. The second settles what section 1 says on P2 (the list of
units) and on P6 (the three forms, the margin, `fact_missing`). It is recorded on
[jscott3201/open-control-library#385](https://github.com/jscott3201/open-control-library/issues/385#issuecomment-8073107890)
and [jscott3201/open-control-library#383](https://github.com/jscott3201/open-control-library/issues/383#issuecomment-8071834381).
jscott3201/open-control-library#383 settles the names. The rest comes from the issues or the lab note.

| # | Decided | Alternative, and why it is not taken |
| --- | --- | --- |
| P1 | **Two places.** The whole record is a file under `evidence/<ID>/datasets/`. The card holds a generated entry of about ten lines | The whole record on the card. One rule on one dataset is already 8.5 kB, on a card of 19.3 kB |
| P2 | **Rows are kept for each group of units** that share a setup and site values | One row over all units, as in the report. The run below would read "4 of 5" and hide that all four are one setup and the fifth is another |
| P3 | **Minutes judged and in alarm** stand beside the days in each row | Days only. A fault-free day with 71 judged minutes would look like one with 549 |
| P4 | **`unlabelled` and `left_out`** are parts of the record | Leave them out, as section 6 of the lab note does today. A dataset without fault labels would then give an empty record with 0 eligible hours |
| P5 | **One record is measured or simulated**, never both | A mark on each row. A reader could then add the two up |
| P6 | **A gate entry may take its value from a fact of the unit**, such as its minimum damper position. The fact is the unit's real value: a point, a short table or one number. An allowance is a margin of the entry itself. A unit without the fact fails the gate and is listed as not judged. It never gets a default | A number in each gate. The gate would then differ from unit to unit. jscott3201/open-control-library#383 takes both conditions |
| P7 | **The mark "earlier revision" is worked out when it is shown** and is never written down | A field `stale: true`. Somebody has to set it, and setting it changes the card |
| P8 | **Only a record without a content id may be replaced.** One that names its graph stays, whatever its kind | Replace every simulation record by the next one. Bad results would disappear |
| P9 | **The card entry gives no sum over faults**, only the number of fault rows | "6 of 15 caught". It would add up faults that the rule does not look for |
| P10 | **Files with one digest are one file with several names.** If their labels state different sizes, `size` is left out and `stated_as` holds all of them | Refuse the group. The day exists and may be scored once |
| P11 | **A `field` record leaves out the replayed content id and the site values**, and counts checked alarms, not caught days. This settles only the shape. Whether any `field` record is published is still the owner's decision | Round the values. A content id worked out from them would still tell whose they are |
| P12 | **The report is not tracked.** The record has its digest and the command that makes it again | Track each report. It grows with the days, and nobody checks it against the run |
| P13 | **The tracked list of datasets says whether a set has fault labels** | Let each record say it. The check would then trust what it checks |

## 1. The record

One JSON file for each rule, dataset and run. The record tool writes it from the score report. No number is typed.

| Field | Type and unit | Required | Allowed | Source |
| --- | --- | --- | --- | --- |
| `schema`, `kind` | text | yes | `ocl/dataset-record/v1`; `dataset` | constant. Only when every case is `recorded` and from one dataset |
| `date` | date of the run | yes | `YYYY-MM-DD` | the run |
| `subject.rule` | text | yes | a live or retired rule id | report `rule`. A candidate without an id gets no record |
| `subject.content_id` | text | yes | `oce:canon1:` and 64 hex digits | report `content_id`: the graph as shipped |
| `subject.engine_version` | text | yes | a release version | report `made_by` |
| `made_by` | `library_commit`, `engine_pin`, `oce_sha256`, `report_sha256`, `command` | yes, all | 40 or 64 hex digits; text without a local path | report `made_by`; the record tool |
| `dataset.id`, `short_name`, `name`, `credit` | text | yes | `id`: lower-case letters, digits and single hyphens | the tracked list of jscott3201/open-control-library#396 |
| `dataset.doi` or `address` | text | one of them | | report `cases`, from `source.dataset` |
| `dataset.version`, `licence` | text | yes | release, revision or date of publication; the licence as the publisher names it. The retrieval date stays in the tracked list | `source` |
| `dataset.measured` | Boolean | yes | one value for the record | `source.measured` |
| `dataset.files[]` | `names` (list), `sha256` | yes, one or more | no digest twice | the distinct `file_digest` values |
| `day_set`, `openings` | text; count | yes; for `sealed` only | `development`, `sealed`; 1 or more | report `day_set`; the list of sealed days |
| `gate`, `on_gate_loss` | list; text | yes | the shape of jscott3201/open-control-library#383, where a `value` may name a fact and a margin, see below. `[]` means that none is needed | report `gate`, `on_gate_loss` |
| `groups[].name`, `units` | text; count | yes | unique; 1 or more | the tracked list, see "Groups and units" |
| `groups[].facts` | name to a point, a table or one number, see below | each one that the gate or a parameter names, if the units have it | the real value, without an allowance | `replays[].facts`, new |
| `groups[].site_values[]` | `parameter`, `value`, `unit`, `fact` | yes | `[]`: every parameter had the card's default | `replays[].site_values` |
| `groups[].replayed_content_id` | text | if `site_values` is not empty | differs from `subject.content_id` | `replays[]` |
| `groups[].first_answer_s`, `answer_again_s` | s | yes; if the rule has an evaluability output | 0 or more | `replays[]` |
| `eligible_hours` | h, one decimal | if a day is labelled | 0 or more | `minutes_judged` / 60 over `fault_free` and `faults` |
| `fault_free[]` | a row, see below | yes, may be `[]` | | `healthy` rows, by group |
| `faults[]` | a row, see below | yes, may be `[]` | | `faults` rows, by group |
| `unlabelled[]` | a row, see below | yes, may be `[]` | | `unlabelled` rows, by group |
| `not_judged.fault_free`, `.faults`, `.unlabelled` | `days`; `minutes` for each reason | each one that has rows | the reasons of section 5.1 of the lab note, and `fact_missing`, see below | `days_not_judged`; `not_judged[]` |
| `left_out[]` | `equipment`, `days`, `reason`; `name` | yes, may be `[]`; if the reason has one | the `not_run` reasons of section 5.2 of the lab note, or `two_bases`. `name`: the fact, the parameter or the date | `replays[].not_run`; `left_out` |
| `limits.buildings`, `units` | counts | yes | `units` counts physical machines: one that stands in two groups counts once | the tracked list, for the units with a row |
| `limits.months`, `climate_zone`, `not_in_set` | list; text; one sentence | yes; no; yes | the four month groups | the dates in `days`; the tracked list; **by hand** |
| `silenced_by` | list of rule ids | yes | | report `silenced_by`. The figures are from before any silencing |

`not_in_set` names the faults that the set lacks. It is the one sentence that a person writes.

**The rows.** Counts are whole numbers, 0 or more. `days` counts judged days only.

| Column | `fault_free` | `faults` | `unlabelled` |
| --- | --- | --- | --- |
| `group`, `days`, `days_not_judged`, `minutes_judged` | yes | yes | yes |
| `minutes_in_alarm` | when `minutes_judged` is not 0 | the same | the same |
| `basis` | `dataset` or `reviewed` | the same | no |
| `days_with_alarm` | when `days` is not 0 | no | the same |
| `part`, `acts_on`, `kind`, `form` | no | as section 2 of the lab note | no |
| `size`, or `stated_as` in the dataset's own words | no | the severity: one of them, if the kind has a size | no |
| `seen_by`, `months`, `symptom` | no | the row's key in the lab note | no |
| `days_caught`, `days_alarm_before` | no | when `days` is not 0 | no |
| `days_missed`, or `days_silent` | no | the same; the first only when `symptom` is `visible` | no |
| `dates` | no | no | when other days of the set have labels |

**Fault-free days carry the basis of their label.** `dataset` means that the source says so and that we have not
reviewed the day. The book prints it as "called unfaulted by the dataset".

**Groups and units.** Units are in one group when they have the same setup, facts and site values. The tracked list names
each unit of a set once: `equipment` (the id that all its cases use), `group`, `machine` and `building`. The lab's report
has no groups today, so build step 3 adds them. The scorer reads the list, `group` joins the key of the `healthy`,
`faults` and `unlabelled` rows, `unlabelled` gets the same figures as `healthy`, and each line of `replays` gets the
`facts` of its case.

**A gate entry with a fact.** Its `value` is `{"fact": <name>, "margin": <number>}`, the same for every unit. The fact of a
unit has the first of these forms that is possible:

1. **A point**, when the controller publishes the value, here its present minimum position: `{"point": <name>}`. The unit is
   the dictionary's.
2. **A table**, when the value moves: its size at two or more readings of a named point, such as
   `{"by": <point>, "by_unit": "%", "table": [[10, 15], [50, 10]], "unit": "%"}`. Between them it is a straight line, and
   outside them the end value. Without a reading of that point the entry has no reading either (`missing_input`).
3. **One number**, only where the value stays the same within the margin: `{"value": 15, "unit": "%"}`.

The margin is **added** to the fact, whatever the test. It is in the entry's `unit`, which is also the fact's. It may be
negative, and it is 0 when left out. In such an entry `above` is strict and `below` includes the value itself, so a
command exactly on fact plus margin counts as "at minimum". With two strict tests it would fail both and close the gate.

**A unit without the fact** fails the whole gate, also when the fact stands inside an `any_of`. So does a unit whose value
moves and that has neither a point nor a table: it does not get the highest or the lowest value instead. It is judged on
no day, and its days and minutes stand in `not_judged`. No reason in the lab note fits: `gate_closed` would hide the
cause, and `fact_not_confirmed` is for a statement that a person confirms, and takes the unit out of the rows. So build
step 3 adds **`fact_missing`**, with the fact's name, to the table in section 5.1 of the lab note, after the rule's inputs
and before the gate's entries. It is decided once for the unit, so that an earlier entry cannot hide it.

**Installation facts** that a person has confirmed, and that an `else_fact` names, are not in the record. A unit that lacks
one it needs is `not_run`, so every judged unit has them.

## 2. What a `field` record shares

jscott3201/open-control-library#293 asks for one shape for all evidence from data. A host that embeds the engine exports
one coarse record. It stays with the host: raw records do not enter this repository.

| Field | In a `field` record |
| --- | --- |
| `schema`, `subject`, `gate`, `on_gate_loss`, `silenced_by` | the same |
| `fault_free` | the same columns without `group`; `basis` is always `reviewed`, and only days that a person checked whole count |
| `unlabelled` | the days that nobody checked: the same columns without `group` and `dates` |
| `not_judged` | the same reasons, minutes as a share in steps of 10 % |
| `groups` | dropped. In its place `equipment_class`, and `changed`: the names of the parameters that are not at their default |
| `facts`, `site_values`, `replayed_content_id` | dropped. A design value or a table can identify a unit, and so can a content id worked out from it |
| `date` | the year |
| `eligible_hours`, `minutes_judged`, `minutes_in_alarm` | to the nearest 100 hours |
| `limits` | only `climate_zone` and `months`, the season by the same four month groups. Both required |
| `faults` | `part`, `acts_on`, `kind` of the confirmed cause, and `alarms`. No size, no days caught: a host seldom knows what a rule missed |
| new: `alarms_checked` | `real_fault`, `false_alarm`, `cannot_tell`. All three are shown |
| `dataset`, `made_by`, `day_set`, `left_out` | dropped: file digests, commands and unit names lead back to a building |
| never | a site or building name, an address, an owner, a time zone, an exact date |

A card shows only a sum over three sites or more, with `sites` as the count. A zone, year or season that fewer than
three of them share is left out. Until the owner has decided (P11), the lint refuses `kind: field` on a card.

## 3. A record about an earlier revision

The lint compares two fields of the record with the card's stamp, and prints one of four marks. The book prints the same
words. None of them fails the lint, and no tool deletes a record.

| Content id | Engine version | Mark |
| --- | --- | --- |
| equal | equal | this revision |
| equal | differs | this graph, on engine 0.13.0 |
| differs | any | earlier revision |
| the record has none | any | revision not stated |

"Earlier revision" does not say that the verdicts differ. A new input name changes a content id too. A record of AHU-0014
from v0.3.1 would read "earlier revision" too, and there the verdicts do differ, as section 9 shows.

**Both kinds on one card.** The 36 simulation records of today, on 29 cards, name no content id. They read "revision not
stated", and their `notes` say what is known. jscott3201/open-control-library#401 repeats the ones whose graph has
changed. Its new records name the content id, and `SCHEMA.md` gets that field for the two simulation kinds. There the
new record replaces the old one, because the old one cannot say which graph it measured. From then on a record that
names its graph is never replaced (P8). On AHU-0014 the book would show:

| Kind | Made with | What it says |
| --- | --- | --- |
| dataset, measured | this revision | 4 of 5 days called unfaulted had an alarm |
| `simulation_fpr` | revision not stated | 0 of 33 scenarios failed. "This run measured the rule at its earlier threshold of 4.1623 °C …" |

## 4. Where the record lives

| | On the card, whole | A file in the bundle's folder | A file under `evidence/` only | **Both (P1)** |
| --- | --- | --- | --- | --- |
| Added to the card, each run | 8.5 kB and more | nothing | nothing | about 0.5 kB |
| Bundle contract (B-1) | unchanged | changes: the folder holds named files only | unchanged | unchanged |
| `registry.json` | the card's digest moves | a new row in `files` | unchanged | the card's digest moves |
| Frozen binding evidence | re-pin | the registry's digest moves | unchanged | re-pin |
| Published package | ships all of it | needs a new pattern and function | does not ship it | ships the entry |
| Read from the card alone | all | nothing | nothing | every run, with its false alarms |

**Recommendation: both.** A card shows every run made on its rule, and the package ships `card.md`, so a bad result
travels with the rule. The entry has a fixed size. The file holds the rest and touches no digest.

The price is the re-pin: a binding request cites the digest of its card. A re-pin touches seven files beside the cards
and adds a changelog fragment, but it serves any number of cards. So the records of one dataset and one equipment family
come in one pull request. The marks of section 3 cost nothing, because they are never written.

**The file** is `evidence/<ID>/datasets/<n>-<dataset.id>.json`. `n` counts the runs on that rule from 1 without a gap.

**The entry** is generated from the file. `dataset` is the short name, the DOI or address, and "measured" or "simulated".
A record with `unlabelled` rows also gives `unlabelled`, with the counts of `fault_free` and no `basis`. A set without
fault labels has only that, and so its alarms show on the card too.

```yaml
validation:
  - kind: dataset
    date: 2026-12-25
    record: evidence/AHU-0014/datasets/1-lbnl-fdd-2019.json
    record_sha256: "…"
    content_id: "oce:canon1:2524307b…"
    engine_version: "0.13.0"
    dataset: "LBNL fault detection data sets, DOI 10.25984/1824861, measured"
    fault_free: [{ basis: dataset, groups: 2, groups_with_alarm: 1, days: 5, days_with_alarm: 4 }]
    fault_rows: 21
```

**The book.** Today it shows no `validation` record at all. A new section of each rule's page, "Results on data", shows
from the file: the dataset with its licence and credit, the mark, the gate and the site values, the rows of `fault_free`,
`faults` and `unlabelled`, the days not judged, and the limits. Measured, simulated and our own simulation records are
separate tables. It says that one sample is one day. When a group had alarms on fault-free days, a sentence under its
fault rows says: "On this group the rule also alarmed on 4 of 4 days called unfaulted. A day caught here may be the same
alarm." The daily rates that jscott3201/open-control-library#347 asks for are not in the record, by the lab note, and
need a place of their own.

## 5. What the program prints

A reader must be able to repeat the run from the dataset's own address and one commit of this repository.

| Printed | In the run of section 9 |
| --- | --- |
| Library commit, and whether the tree was clean | `124dd78f`, clean |
| `ENGINE_PIN`, engine version, SHA-256 of `oce` | `00ee4ddd`; 0.13.0; `27e5bbbc…`. A reader's own build has another digest, so the content id and the counts are what to compare |
| Each source file with its digest, checked before use | `SZCAV.csv` `6bb116a7…`, `SZVAV.csv` `51299215…` |
| Rule, content id, gate, `on_gate_loss`, both waiting times | AHU-0014, `2524307b…`, the gate below, `restart`, 1,800 s, none |
| For each group: units, facts, site values with their source, replayed content id | one unit each; `damper_minimum` as one number and as a table, see below; every parameter at its default |
| Every day: label, basis, outcome, minutes judged and in alarm | 26 lines |
| Days whose label is `unknown`, by name; units not run, with the reason | none; `mzvav-2-1`, `no_gate` |
| The command, with `<dataset>` for the folder | a one-off script, see below |
| Digests of the report and of the record | none yet |

The same command on the same files writes the same record, except for `date`, the digest of `oce`, and `report_sha256`,
because the report holds that digest.

## 6. Rules

- **No percentage below 20 days.** A row shows one only from 20 **judged** days on, and for days caught only where the
  symptom is visible. This is the lab note's rule. It is stricter than "20 labelled days" on the issue.
- **A day not judged** is neither caught nor missed nor clear. It is shown with its reason.
- **Files with one digest count once.** They are one entry in `files` with all their names. An adapter refuses to make a
  second case from such a file. The simulated single duct set on jscott3201/open-control-library#347 has four identical
  files for outdoor sensor bias. They count as one, and `stated_as` lists all four names.
- **Bad results stay.** Every run on a shipped rule gives a record, also one with no judged day. A later good run does
  not replace it. No threshold changes to improve a result.
- **A dataset without fault labels** fills `unlabelled` only. `fault_free` and `faults` are empty and `eligible_hours` is
  left out. Nothing about it says "caught", and its days are never called fault-free.
- **A record is not part of `verified`** and changes neither the bar nor the stamp.

## 7. Checks

The lint reads records and cards. It runs no rule. Each check has a test with the record that it refuses.

| # | Check | A record that is refused |
| --- | --- | --- |
| DR-1 | Closed keys for each kind, types, 1 MiB, 8 levels, 4,096 rows | one with a field `detection_rate`; a number given as text |
| DR-2 | The file lies in the folder of its own rule, its name has its own `dataset.id`, and the numbers have no gap | a record of AHU-0015 under `evidence/AHU-0014/`; numbers 1 and 3 |
| DR-3 | Each file of a live rule has one card entry, and each entry equals what the file gives. A retired rule has no card: its files stay, without entry or mark | a bad run whose file is there and whose entry is not; an entry with 3 days in alarm where the file has 4 |
| DR-4 | Everything under `dataset` is as the tracked list has it, each digest included | no licence; a digest of 63 digits; a file that the list does not hold |
| DR-5 | No digest twice, and `measured` is that of each file in the list | two entries for one digest; `MZVAV-2-2.csv`, a simulation, in a record with `measured: true` |
| DR-6 | The sums hold: caught, alarm before, and missed or silent make `days`; no more alarm than judged minutes; `not_judged.days`; `eligible_hours` | a day not judged that is counted as silent; 5 days with 6 in alarm |
| DR-7 | `days_missed` only with a visible symptom | `days_missed: 1` with `not_stated` |
| DR-8 | A set without fault labels has only `unlabelled` rows | a `fault_free` row from a set that the list marks as unlabelled |
| DR-9 | A basis on every labelled row | a `fault_free` row without `basis`; the basis `injected`, which belongs to our own runs |
| DR-10 | Changed site values and a replayed content id come together | a changed threshold with the shipped content id |
| DR-11 | A `sealed` record has an entry in the list of sealed days, with the same count | `sealed` without `openings` |
| DR-12 | No `kind: field` on a card. Once it is allowed, `sites` is 3 or more | a `field` entry; later, one with 2 sites or with `site_values` |
| DR-13 | The content id has the right form. **Then the mark is printed, and nothing fails** | a `dataset` record without a content id |
| DR-14 | A group has each fact that a gate `value` names, in one of the three forms and in the entry's unit, or it has no judged day. A point is in the dictionary, which gives its unit. A table has two rows or more, by ascending reading | a group without `damper_minimum` and with 4 judged days; a fact in °C for an entry in %; a table with one row |

A test of the book checks that a row with 19 judged days shows no percentage. The lint cannot see that the newest record
was deleted, that a run was made and not recorded, that a fact holds an allowance, or that one number stands for a value
that moves. These are for the reviewer.

## 8. Build steps

One pull request each. All steps use the words of the lab note, and a step also changes the documents that it makes wrong.

| # | Step | Needs |
| --- | --- | --- |
| 1 | The record's schema, the entry in `SCHEMA.md`, `content_id` on the simulation kinds, checks DR-1 to DR-14 with records written here. `SCHEMA.md` says that nothing rests on other files under `evidence/<ID>/`, and gets the exception | nothing; the tracked list with its label mark comes from jscott3201/open-control-library#396 or is started here |
| 2 | The adapter for the measured sets, with facts and the tracked list: `id`, `short_name`, label mark, climate zone, units, and `measured` for each file. jscott3201/open-control-library#396 and section 10 of the lab note refuse two files with one digest, and get P10 | jscott3201/open-control-library#395 for the case files. Their facts, in section 1 of the lab note, get the point and the table; jscott3201/open-control-library#396 is this step |
| 3 | The score report with its `days` table, groups, `facts` and `fact_missing`. The lab note changes in sections 5.1, 5.2, 5.4, 5.6 and 6. Its section 5.2 says that an `any_of` holds when one alternative does, and knows neither a fact as `value` nor the rule for a command exactly on the limit | step 2, jscott3201/open-control-library#397, and gate data for the first rules |
| 4 | The record tool: report in, file and card entry out | steps 1 and 3 |
| 5 | The section "Results on data" in the book, for all kinds | step 1 |
| 6 | The first records: the air handler rules on the measured sets, in one pull request with one re-pin | steps 2, 4 and 5 |
| 7 | The `field` export schema and its checks | step 1, and the owner's decision on publishing |

## 9. A worked record: AHU-0014 on the measured single zone sets

**The rule** looks for cooling by a coil that is commanded off: mixed air more than 2.1623 °C above supply air for 30
minutes. It was chosen before any replay: the set has its two inputs, and faults of the cooling coil valve.

**The data.** `SZCAV.csv` and `SZVAV.csv` of [DOI 10.25984/1824861](https://doi.org/10.25984/1824861) by Lin and Mitchell.
The [publisher's page](https://data.openei.org/submissions/910) names the licence [CC BY
4.0](https://creativecommons.org/licenses/by/4.0/); the DOI's metadata gives no licence and no version. The digests equal
those in jscott3201/open-control-library#396. Both files are one air handler in a test facility: with a constant fan at
50 % in March 2017, and with a variable fan of 10 to 50 % in September 2017. On all 26 days the fault column agrees with
tables 3-3 and 3-4 of the source's inventory. The third measured set, `MZVAV-2-1.csv`, was not run. That unit has a return
fan, so the card goes by the return air damper, and no point dictionary row holds that command.

**The run.** A one-off script, not kept, converted °F to °C, applied the gate and called the pinned `oce replay` on the
bundle's own graph, by section 5 of the lab note, one case for each day. The program of steps 2 to 4 repeats it, and its
record replaces this example. A second calculation from the card's equation agrees on every frame. Cells with `#VALUE!`
and the missing last row of 2017-09-24 are missing readings.

**The gate** is this note's reading of the card's `preconditions`. Every entry has `for_s: 1800`, and in an `any_of` each
alternative has it for itself.

```json
[{"point": "Fan_On_Off_Status__Supply_Fan", "test": "equals", "value": true}, {"point": "Occupancy_Command", "test": "unchanged"},
 {"point": "Valve_Position_Command__Cooling_Valve", "test": "equals", "value": 0, "unit": "%"},
 {"any_of": [{"point": "Valve_Position_Command__Heating_Valve", "test": "above", "value": 0, "unit": "%"},
             {"point": "Damper_Position_Command__Outside_Damper", "test": "above", "value": {"fact": "damper_minimum", "margin": 0.5}, "unit": "%"}]},
 {"any_of": [{"point": "Valve_Position_Command__Heating_Valve", "test": "equals", "value": 0, "unit": "%"},
             {"point": "Damper_Position_Command__Outside_Damper", "test": "below", "value": {"fact": "damper_minimum", "margin": 0.5}, "unit": "%"}]},
 {"point": "Damper_Position_Command__Outside_Damper", "test": "below", "value": 100, "unit": "%"}]
```

The entries were written before the first replay, with two later changes. The one on occupancy was forgotten and then added
because the card asks for it: fewer minutes were judged on 13 days, and no day's outcome changed. The table and the rule
for a command exactly on the limit came with the second design answer. They changed no figure.

**The fact.** With the constant fan `damper_minimum` is one number, 15 %, from the source's inventory. With the variable fan
it moves. The inventory gives 10 to 15 %, by fan speed, and the file shows which end is which: 15 % at 10 % fan speed and
10 % at 50 %. So that unit has a table, read from the same file that is scored. The file has the speed command, which
stands in for the speed reading of the dictionary. The margin of 0.5 % is for rounding.

**The fact must be right.** One outcome depends on it, that of the day with the cooling valve stuck at 100 %:

| `damper_minimum` of the variable fan unit | Minutes in alarm / judged on that day |
| --- | --- |
| the table, as in the record; a fixed 15 % gives the same figures on all 26 days | 507 / 1,163 |
| the table, if a command exactly on fact plus margin failed both tests | 281 / 937 |
| a fixed 10 % | 0 / 600: silent, so five faults are caught and not six |

With a fixed 10 % the four unfaulted days still alarm, for 296 minutes and not 248. On 22 minutes of the day in the table
the command is exactly on fact plus margin. The unit heats then, with the return air damper fully open and the outdoor air
damper commanded to its minimum, and the file has whole percents, such as 14 for 13.5. So 507 / 1,163 is the right
reading. The run rounds to nine decimals before it compares. Without that, turning 0 to 1 into % puts 11 of the 22 above
by 2 × 10⁻¹⁵, and the day has 415 / 1,071. How equality is tested is asked on
[jscott3201/open-control-library#383](https://github.com/jscott3201/open-control-library/issues/383#issuecomment-8073108126).

**The record**, without `made_by`, `gate` and `silenced_by`, with two of 21 `faults` rows, and with digests cut at `…`.

```json
{"schema": "ocl/dataset-record/v1", "kind": "dataset", "date": "2026-12-25",
 "subject": {"rule": "AHU-0014", "content_id": "oce:canon1:2524307b…", "engine_version": "0.13.0"},
 "dataset": {"id": "lbnl-fdd-2019", "short_name": "LBNL fault detection data sets",
   "name": "Data Sets for Evaluation of Building Fault Detection and Diagnostics Algorithms",
   "credit": "Lin, G., & Mitchell, R. (2019). Lawrence Berkeley National Laboratory",
   "doi": "10.25984/1824861", "version": "published 2019-02-26", "licence": "CC BY 4.0", "measured": true,
   "files": [{"names": ["SZCAV.csv"], "sha256": "6bb116a7…"}, {"names": ["SZVAV.csv"], "sha256": "51299215…"}]},
 "day_set": "development", "on_gate_loss": "restart", "groups": [
  {"name": "constant fan", "units": 1, "facts": {"damper_minimum": {"value": 15, "unit": "%"}}, "site_values": [], "first_answer_s": 1800},
  {"name": "variable fan", "units": 1, "facts": {"damper_minimum": {"by": "Speed_Sensor__Supply_Fan", "by_unit": "%", "table": [[10, 15], [50, 10]], "unit": "%"}},
   "site_values": [], "first_answer_s": 1800}],
 "eligible_hours": 163.8, "unlabelled": [], "fault_free": [
  {"group": "constant fan", "basis": "dataset", "days": 1, "days_with_alarm": 0, "days_not_judged": 0, "minutes_judged": 71, "minutes_in_alarm": 0},
  {"group": "variable fan", "basis": "dataset", "days": 4, "days_with_alarm": 4, "days_not_judged": 0, "minutes_judged": 1979, "minutes_in_alarm": 248}], "faults": [
  {"group": "constant fan", "part": "Cooling_Valve", "acts_on": "actuator", "kind": "leaking", "stated_as": "leaking, 5% of max coil valve flow",
   "months": "mar-may", "basis": "dataset", "symptom": "not_stated", "days": 1, "days_caught": 0, "days_alarm_before": 0, "days_silent": 1,
   "days_not_judged": 0, "minutes_judged": 169, "minutes_in_alarm": 0},
  {"group": "constant fan", "part": "Cooling_Valve", "acts_on": "actuator", "kind": "stuck", "size": {"value": 0, "unit": "%"},
   "months": "mar-may", "basis": "dataset", "symptom": "not_stated", "days": 0, "days_not_judged": 1, "minutes_judged": 0}],
 "not_judged": {"fault_free": {"days": 0, "minutes": {"gate_closed": 4684, "waiting_for_first_answer": 450, "missing_input": 16}},
  "faults": {"days": 6, "minutes": {"gate_closed": 21171, "waiting_for_first_answer": 1215, "missing_input": 75}}},
 "left_out": [{"equipment": "mzvav-2-1", "days": 15, "reason": "no_gate"}],
 "limits": {"buildings": 1, "units": 1, "months": ["mar-may", "sep-nov"], "climate_zone": "3C",
   "not_in_set": "No temperature sensor error and no DX cooling, so three of the four diagnoses on the card are missing."}}
```

**All rows of the run.** One day each, except the two fault-free rows. Minutes are in alarm / judged.

| Fault | Constant fan, March | Variable fan, September |
| --- | --- | --- |
| **none imposed** | 1 day, no alarm, 0 / 71 | **4 days, 4 with an alarm, 248 / 1,979** |
| cooling valve stuck at 100 % | caught, 400 / 1,142 | caught, 507 / 1,163 |
| cooling valve leaking, 50 % of flow | caught, 120 / 1,055 | caught, 499 / 499 |
| cooling valve stuck at 0 %; 50 %; leaking, 5 % | not judged; **silent**, 0 / 154; **silent**, 0 / 169 | not in the set |
| outdoor damper stuck at 100 % | silent, 0 / 426 | **caught**, 110 / 471 |
| outdoor damper stuck at minimum | not in the set | **caught**, 70 / 241 |
| outdoor damper stuck at 50 %; leaking, 20 %; 50 % | silent, 0 / 639; 0 / 660; 0 / 175 | not in the set |
| heating valve stuck at 0 %; 50 %; 100 % | silent, 0 / 602; not judged; silent, 0 / 354 | not in the set; not judged; not judged |
| heating valve leaking, 5 %; 40 % | silent, 0 / 29; not judged | not in the set; not judged |

**The bad result.** With the variable fan the rule alarmed on every day called unfaulted, always in the evening after the
occupied hours. **The cause is not confirmed.** Two things were measured on these four days:

- Mixed air read warmer than both outdoor and return air, which mixing cannot do, in 221 of the 248 alarm minutes, but
  also in 1,695 of the 1,731 quiet ones. The reading is doubtful in the whole set and does not tell an alarm from silence.
- Supply air was more than 2.1623 °C below return air in 120 of the alarm minutes and in 48 of the quiet ones. There the
  drop would be too large even if mixed air read the same as return air. Leftover cooling and heat lost from the duct at
  low flow would both look like this.

The card already warns of low fan speed, of a mixed air reading that is too high and of duct loss, so this points to no
defect of the graph. AHU-0028, which would silence this rule, stayed silent on all ten days with an alarm. That is no
contradiction: in their judged minutes mixed air was at most 1.59 °C above both, and its tolerance is 2.0 °C.

**The same days at the limit of v0.3.1.** That graph differs from today's only in its limit. It ran with the same tool and
gate, so the judged minutes are the same. The table has the minutes in alarm.

| Day | Judged | v0.3.1, 4.1623 °C | Now, 2.1623 °C |
| --- | --- | --- | --- |
| called unfaulted, variable fan, 4 days | 1,979 | 0, 4, 0, 0: **1 day** | 46, 93, 90, 19: **4 days** |
| cooling valve leaking, 50 %: constant; variable fan | 1,055; 499 | **0**; 8 | **120**; 499 |
| cooling valve stuck at 100 %: constant; variable fan | 1,142; 1,163 | 282; 507 | 400; 507 |
| cooling valve leaking, 5 %; stuck at 50 % | 169; 154 | 0; 0 | 0; 0 |

With the constant fan the new limit catches the 50 % leak, on which the old one stayed silent. With the variable fan it
alarms on more healthy days. It does **not** follow that it is too sharp in general: every judged minute of those four
days is at 10 % fan speed, so the set cannot tell a limit that is too sharp from one that fails only at very low airflow.
A condition on fan speed would remove these alarms, and also every judged minute of the 50 % leak on that unit.

**A caught day proves little there.** The two damper days alarmed in the evening at 10 % fan speed, as the healthy days
did, and were silent at the old limit. Only the minutes and the group's fault-free row show it (P2 and P3).

**The cooling valve stuck at 50 %** gave a mean drop of 4 to 5 °C in each hour from 11:00 to 16:00, but the heating
command kept going to zero and back. Each change closed the gate again, and only 154 minutes were judged.

**What the run does not show**

- How often the rule alarms falsely in buildings. This is one machine in one test facility, on 26 days of 2017.
- That the rule is quiet with a constant fan (71 judged fault-free minutes), or that the five days called unfaulted are
  free of faults. The dataset says so, and nobody here has reviewed them.
- A miss. No symptom was named before the data was read, so nine judged days are "silent", not "missed".
- The rule with the unit's own limit, 2.6623 °C on the card. This run used the defaults of two shipped revisions only.
  jscott3201/open-control-library#208 compares four limits, and a day called unfaulted alarms at each of them.
- What a host would show after silencing, a reviewed gate, or a sealed result. All 26 days are development days now.
- Local time. The source states no zone, and 2017-03-12 has 24 hours although the clocks changed.

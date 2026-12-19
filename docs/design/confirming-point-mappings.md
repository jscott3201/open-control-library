# Confirming point mappings and re-freezing the binding answers

Design note for [#287](https://github.com/jscott3201/open-control-library/issues/287).
Status: **draft for review**. This note changes no flag, dictionary, bundle, vector or fixture.
The family pull requests it describes do. **Settled** marks an owner decision. **Proposed** marks
what this note asks reviewers to accept. **Checked** says what was counted or read, at Library
`15707e3b` unless it says otherwise.

## Terms

- A **use** is one fault input of one bundle, counted once per bundle, as in the
  [binding exchange](binding-exchange.md#freeze-the-evidence-first).
- A **row** is one point record in `points/<family>.points.json`. A use takes its claims from its
  defining row (P-5). The row keys below are the decimal keys of the binding fixture's
  [`terms.txt`](../../tools/lint/tests/fixtures/binding/terms.txt).
- The **flag** is the row's `provisional` field. A row is **confirmed** only by
  `"provisional": false`. A use is **tentative** when its row has `true` or no flag.
- A **request** is a frozen `oce/bind/v1` request. An **answer** is its private
  `ocl/binding-answers/v1` result. A **lock** is a frozen digest over requests, answers or sources.
- A **re-pin** moves requests and leaves every answer byte-identical
  ([fixture README, "Re-pins"](../../tools/lint/tests/fixtures/binding/README.md#re-pins)). A
  **re-freeze** moves answers on purpose. No re-freeze procedure exists today; this note proposes
  one.
- A **family PR** confirms, corrects or keeps the tentative rows of one dictionary.

## 1. What is settled

- **Only explicit false confirms.** SCHEMA P-2 makes `provisional` an optional Boolean. The binder
  treats `true` and an absent flag alike as tentative, with the reasons `provisional` and
  `unspecified` ([reasons](binding-exchange.md#reasons-and-precedence)).
- **Open223 checks the 223 part**
  ([decision of 2026-12-18 on #287](https://github.com/jscott3201/open-control-library/issues/287#issuecomment-7860129474)).
  Until the project holds the formal standard text, a reviewer checks the 223 part of a mapping
  against Open223: the pinned public-review artifact and the public reference models. A mapping is
  not kept provisional only because the formal text is unavailable. This note cites Open223 files.
  It does not describe the standard.
- **A re-pin keeps every answer**
  ([decision of 2026-12-18 on #266](https://github.com/jscott3201/open-control-library/issues/266#issuecomment-7844554060)).
  A bundle change that an issue calls for re-pins by recorded steps. A change that moves an answer
  is not a re-pin and needs a new decision on its issue.
- **An aggregate returns no value when a member is missing**
  ([decision of 2026-12-18 on ontology #35](https://github.com/jscott3201/open-control-ontology/issues/35#issuecomment-7860528845)).
  For the seven aggregate derivation functions, a member of the declared population whose value
  is missing or stale makes the function return no value. The extension's definitions are to be
  reworded to say so, with vectors.
- **The scope of #287.** Rule logic, vectors and content ids do not change. A mapping change that
  would change a content id needs its own issue. No mapping is confirmed to make a test pass.

## 2. The starting point

**Checked.** Recounted from each card's `points` list and its defining row: 367 uses in 137
bundles, taken from 179 rows. The table matches the
[review on #287](https://github.com/jscott3201/open-control-library/issues/287#issuecomment-7860129301).

| Family | Rules | All inputs confirmed | Confirmed uses | Provisional | No flag |
| --- | ---: | ---: | ---: | ---: | ---: |
| ahu | 39 | 7 | 53 | 45 | 4 |
| chw | 9 | 2 | 15 | 10 | 0 |
| erv | 5 | 1 | 10 | 5 | 0 |
| fcu | 7 | 1 | 10 | 7 | 0 |
| fpb | 6 | 2 | 11 | 7 | 0 |
| hp | 8 | 0 | 5 | 19 | 0 |
| hw | 12 | 5 | 19 | 10 | 0 |
| hx | 3 | 0 | 0 | 7 | 0 |
| pmp | 6 | 4 | 12 | 2 | 0 |
| rtu | 11 | 1 | 16 | 20 | 0 |
| sys | 10 | 0 | 0 | 7 | 15 |
| tower | 6 | 2 | 9 | 8 | 0 |
| vav | 10 | 5 | 21 | 2 | 4 |
| vfd | 5 | 0 | 1 | 13 | 0 |
| **Total** | **137** | **30** | **182** | **162** | **23** |

The 185 tentative uses come from 108 rows: 90 with `true` and 18 with no flag.

The frozen answers ([`private/answers.txt`](../../tools/lint/tests/fixtures/binding/private/answers.txt))
decide 164 uses (`C+`) and refuse 203:

| Answer form | Uses | Meaning |
| --- | ---: | --- |
| `T?` | 125 | provisional |
| `T*` | 37 | provisional, and no recipe for its derivation |
| `U?` | 10 | no flag |
| `U*` | 13 | no flag, and no recipe for its derivation |
| `C-` | 18 | confirmed, but a Real use with no cited quantity |

22 plans are eligible, against 30 rules whose every use is confirmed. The other eight (ERV-0005,
FPB-0002, PMP-0001, PMP-0005, VAV-0001, VAV-0004, VAV-0005 and VAV-0006) are blocked only by `C-`
uses. A confirmed row is necessary for a determinate answer, not sufficient: a Real use also needs
a cited quantity, and a derived use also needs a host recipe.

## 3. What a confirmation moves

**Checked.** The flag is copied from the defining row into the use's `OCE-Point` record in
`graph.oce` and in the emitted `graph.cxf.jsonld` (G-9 and the
[source mapping](semantic-source-mapping.md#fault-inputs)). So are the class, equipment, selector,
unit, `s223` and derivation. The `description` and `notes` are not.

| Moves | Why |
| --- | --- |
| `points/<family>.points.json` | The flag, the notes and any correction. |
| `graph.oce` and `graph.cxf.jsonld` of every bundle that uses a changed row | The record carries the flag and any corrected claim. |
| `registry.json` | The length and SHA-256 of those two files. |
| `tools/lint/tests/fixtures/semantic-subjects.tsv` | Its expected payloads include the flag. |
| Every request of the family | Each cites its defining dictionary (`d`, or `z` for an imported zone row) and its CXF (`g`) by digest, and carries `cxf_sha256`. A changed dictionary moves every request of the family, not only those of the changed rows. |
| The site controls on the family's bundles | They copy their bundle's request: 14 on AHU-0031, 2 on AHU-0039, 4 on HW-0003 and 2 on VAV-0005. |
| The answers of the changed uses | Claim tuples carry the flag; reasons, decisions and eligibility follow. |
| Locks and counts | The six locks [`binding_locks.py`](../../tools/lint/tests/binding_locks.py) measures; in `test_binding_evidence.py` the registry digest, the dictionary listing digest, the AHU-0031 request digest and the site digests; the flag and outcome counts asserted in `test_semantic_expectations.py`, `test_binding_evidence.py`, `semantic_candidate.py` and `binding_qualification.py`; the fixture listing digest in `binding_qualification.py` and in the [exchange note](binding-exchange.md#qualification-against-engine-2fc24871). |

| Must not move | How a family PR shows it |
| --- | --- |
| Each bundle's content id and spec id | Content ids exclude semantic records (SCHEMA, "The content id"). The gate checks `oce id graph.cxf.jsonld` against each card's stamp and regenerates every receipt byte for byte at the unchanged pin (V-4, V-6). `semantic_candidate` compares each annotated subject's id with the id of its plain text. The PR shows that the `registry.json` diff changes only the `bytes` and `sha256` of `graph.oce` and `graph.cxf.jsonld` entries, and no `content_id`. |
| `card.md`, `vectors.json`, `receipt.json`, `mutants/*` | `git diff --stat` names none of them. When #254 added the records, all 139 receipts stayed byte-identical ([results](semantic-source-mapping.md#results-for-7be709bc)). |
| `ENGINE_PIN`, the ontology pins and the equipment index | A family PR advances no pin. |
| Requests and answers of other families, the nine routine uses, the 88 detached controls | `binding_locks.py` lists every request, envelope and answer that moved. |

## 4. The evidence checklist

**Proposed.** A reviewer checks each tentative row, and each confirmed row the family PR touches.
Each check holds for every use of the row.

| # | Check | Against | Blocks confirmation when |
| --- | --- | --- | --- |
| E-1 | Class | Brick 1.5.0 `Brick.ttl` (SHA-256 `f665c93e…`) or OCO 0.1.0 `brick-extension.nt` (`7a210a0d…`), as `routines/ontology/ontology-pins.json` pins them. | The class is absent, deprecated or an alias, or a more specific true class exists (N-B1 to N-B5). Its `skos:definition` does not describe the row's `description` and each consuming card's use. |
| E-2 | Unit of the class | The class's `brick:hasQuantity` and that quantity's `qudt:applicableUnit`. | The row's `qudt_unit` is not applicable. |
| E-3 | Equipment and selector | The family anchor ([§4.1](rule-inputs-named-by-brick-class.md#41-family-anchors-and-affected-rules)), the `component` class and relation, `belonging` and `role` (N-B6 to N-B10). | A relation is not true for every consuming rule. A role's `binds` cannot be one `role` or `pair` constraint. A role template relies on point subclasses, which the binder never traverses. |
| E-4 | Native kind | The graph primitive of each use; `tools/semantic_records.py` refuses a mismatch when it writes the record. | An Integer row does not state its encoding. |
| E-5 | Quantity and scale of a Real | The row's `description` (fixture README, "Quantity review"). | The description does not state the quantity: absolute or difference for temperature and pressure, volume or mass for flow, and for `%` or `1` what it is a fraction of, such as travel from closed to fully open. The unit, `s223`, the class name and the label never stand in for it. |
| E-6 | Derivation | The function individual and its `oco:inputClass` set, or the computation prose. | The function is under rework ([§8](#8-derived-rows)). The prose names more than one method, or a method whose inputs the row does not list. |
| E-7 | 223 part | The pinned Open223 artifact `223p-1.0.0-ppr2.1.ttl` (SHA-256 `1f156f99…`, in `ontology-pins.json`) and the Open223 reference models (`open223/models.open223.info`), cited at a 40-hex commit with file and instance. | A term in `property_class`, `aspects`, `enumerationkind` or `medium` is not in the artifact. The pattern has neither a G36-extension shape in the artifact nor an instance in a reference model ([D4](#12-decisions-requested) says what follows). A null `s223` on a physical point does not give its reason in `notes`. |

**In scope and out of scope.** A family PR may correct `description`, `notes`, `s223`, `unit`,
`qudt_unit`, `relation` and the computation prose. None of them enters the content id: records are
outside it, and no fault graph declares `@unit` on an input (checked). A change to `name`, the
class, the component qualifier or the role name renames the input and changes the content id. It
leaves the family PR for its own issue, and the row stays provisional meanwhile.

**The record of the evidence (D2).** Proposed: the row's `notes` open with one sentence in a fixed
form, and the worksheet with every check goes into the family PR's description.

```text
Confirmed (#287): Brick 1.5.0 Mixed_Air_Temperature_Sensor; 223 per Open223 models.open223.info
<40-hex commit> models/compiled/guideline36-2021-A-9.ttl MultipleZoneAhu-ma-temp-sensor.
Provisional (#287): <the reason, and the issue that would resolve it>.
```

`notes` are outside the records, so the sentence moves no bundle byte. The dictionaries ship in
the data package, so the record travels with the data. The dictionary-level `notes` of
`points/ahu.points.json` say every 223 entry awaits the formal text; the ahu PR rewrites them to
cite the Open223 decision.

## 5. The re-freeze procedure

**Proposed.** One family per PR, in this order.

### 5.1 Before the data changes

1. The author fills the family's worksheet: every tentative row, its uses, its outcome (confirm,
   correct, keep) and the evidence for each check. [§10](#10-worksheet-the-ahu-family) is the form.
2. An independent reviewer clears the worksheet against the pinned sources. The worksheet is then
   the reference for every later step.

### 5.2 The steps, one commit each

1. **Dictionary.** Edit only the rows on the worksheet. Set `"provisional": false` on confirmed
   rows, apply corrections, rewrite `notes`. Corrections land even when a row stays provisional.
2. **Records.** Rewrite each consuming `graph.oce` with the record derivation in
   `tools/semantic_records.py` (its `annotate` over `plain_source`; the tool has no write mode, and
   adding one is a tool change with its own fragment). Emit `graph.cxf.jsonld` with the pinned
   `oce` as SCHEMA's "Files" table says, and regenerate `registry.json` with
   `python3 tools/generate_registry.py --write`. These bytes are generated; the gate checks them.
3. **Expected answers, by hand.** Written from the worksheet, never from `oce bind` output:
   - `requests.txt`: a newly cited quantity turns its letter to upper case, and the README's
     "Quantity review" adds the row's key.
   - `private/answers.txt`: each changed use takes its new form. `C+` when confirmed with every
     requirement cited. `C-` when a Real quantity is still uncited. `C*` when confirmed with a
     derivation and no recipe. The eligibility column turns `yes` only when every use is `C+` and
     the request commissions its constraints.
   - `terms.txt`, `private/methods.txt` and `private/prose.txt`, only where a correction changes a
     class, scale, method or prose.
   - `semantic-subjects.tsv`: the changed payloads.
   - The fixture README: the baseline table, the breakdown of the refusals, and a new
     "Re-freezes" section. It has one row per moved answer: issue, pull request, bundle, key, old
     form and new form.
4. **Locks and counts.** Run `python3 tools/lint/tests/binding_locks.py BASE BRANCH` and update
   what [§3](#3-what-a-confirmation-moves) lists. Cite each moved source at the branch commit in
   `REPINS`, and add one row per request to the README's "Re-pins" table, as the re-pin steps do;
   `test_binding_repins.py` checks that the two agree. For ahu that is 39 baseline requests and the
   16 site requests on AHU-0031 and AHU-0039.

Steps 1 to 3 are pushed together, so the first CI run that compares the pinned `oce bind` compares
it with hand-written answers.

The first family PR also adds what the fixture lacks today:

- the `C*` form, in the README's macro table and in `binding_private.py`: candidates `[hit]`, no
  leads, insufficient, `missing-derivation(hit)`. It is the confirmed counterpart of `T*`. A use
  in a component that another use blocks also gets `missing-assignment(null)`
  ([whole assignments](binding-exchange.md#whole-assignments));
- `REPINS` in `binding_literals.py` citing a moved `d` or `z` source (today it cites `c` and `g`
  only);
- the "Re-freezes" section of the fixture README, which points here.

### 5.3 What the PR shows

- The worksheet and the reviewer's clearance.
- Per family: the uses confirmed, corrected and left provisional, with the reason for each one
  left (the acceptance of #287).
- The `binding_locks.py` output. The moved answers are exactly those of the worksheet's uses and
  the site controls on their bundles; every other answer is byte-identical.
- The hand-written counts beside the observed ones: answer forms, decisions and eligible plans,
  before and after, and the qualification totals from the gate.
- That no content id moved ([§3](#3-what-a-confirmation-moves)).
- The tail of `bash .agents/gate.sh full` on the final head.
- One changelog fragment per family with the **Dictionary:** marker, naming the rows and the number
  of bundles whose records changed.

### 5.4 Keeping a family PR reviewable

- One family per PR. The zone dictionary goes with the vav PR: seven of its eight uses are in vav.
- One exception: a row whose confirmation rewrites the worked example. The AHU-0031 rows (keys 11
  and 12) land in a second ahu PR. It also rewrites the
  [worked baseline](binding-exchange.md#worked-baseline-ahu-0031) and the 14 fan site controls
  built on it.
- Reviewers read commits 1 and 3 against the worksheet. Commits 2 and 4 are generated, and the gate
  checks them.
- A row with the same name in a later family (the mixed air sensor in rtu, the coil valve commands
  in fcu, `Occupancy_Command` in rtu) may cite the ahu evidence, and is still checked as its own
  row.
- A family PR touches no other family, no pin, no rule logic and no tool beyond the additions of
  §5.2.

### 5.5 When CI disagrees

If the pinned `oce bind` disagrees with a hand-written answer, that is a finding (AGENTS rule 1).
Do not copy the binder's output. A wrong hand answer is corrected with its reason in the PR, and
the reviewer traces it again. A binder that departs from the exchange contract is an Engine issue,
and the family PR waits for it. `ENGINE_PIN` never advances inside a family PR.

## 6. The rows with no flag

**Checked.** 18 rows carry no flag: 4 in ahu, 11 in sys, 2 in vav and 1 in zone. They serve 23 uses
in 13 bundles: AHU-0035, AHU-0036, AHU-0038, SYS-0001, SYS-0002, SYS-0003, SYS-0004, SYS-0007,
SYS-0008, VAV-0007, VAV-0008, VAV-0009 and VAV-0010. P-2 allows the omission.

**Proposed (D3).** Make the flag required. This is a format change in place at revision 1, in one
PR under a sibling issue, before the ahu PR. It costs:

- SCHEMA P-2: `provisional` becomes a required Boolean. `tools/lint/point_semantics.py` moves it
  out of `POINT_OPTIONAL_KEYS`, with a refused fixture for a row without it.
- The 18 rows get `"provisional": true`. Their 23 records gain the flag, so 13 bundles' graphs and
  `registry.json` move. No content id moves.
- A re-freeze by §5 with no decision change: the 23 answers move from `U?` and `U*` to `T?` and
  `T*`, and the reason `unspecified` becomes `provisional`. Every request of ahu, sys and vav moves.
- The flag counts asserted in `test_semantic_expectations.py`, `test_binding_evidence.py` and
  `semantic_candidate.py` change: 162 provisional becomes 185, and 23 fewer subjects have no flag.
- A **Breaking (format):** fragment and its migration fragment: a dictionary writer must set the
  flag on every row.
- No Engine change. The exchange keeps `unspecified` for other producers, and the synthetic
  `mixed-tentative` control keeps exercising it.

## 7. Confirmed uses without a cited quantity

**Checked.** 18 confirmed uses on 12 rows are `C-`. The README's quantity review leaves them
uncited because the descriptions do not state the quantity, and the unit may not choose it.

| Rows (keys) | Uses | Bundles | What the description must state | Requirement |
| --- | ---: | --- | --- | --- |
| 37 chw `Chilled_Water_Differential_Pressure_Setpoint`; 94 hw `Hot_Water_Differential_Pressure_Setpoint` | 2 | CHW-0003, HW-0006 | a pressure difference across the loop | `PressureDifference`: a new upper-case letter in `QUANTITIES` (`binding_requests.py`) |
| 49 erv `Supply_Air_Flow_Sensor`; 50 erv `Exhaust_Air_Flow_Sensor`; 61 fpb `Supply_Air_Flow_Sensor`; 62 fpb `Supply_Air_Flow_Setpoint`; 66 fpb `Air_Flow_Sensor__Fan`; 113 pmp `Water_Flow_Sensor`; 163 vav `Supply_Air_Flow_Sensor`; 164 vav `Supply_Air_Flow_Setpoint`; 165 vav `Min_Air_Flow_Setpoint_Limit` | 14 | ERV-0005, FPB-0002, FPB-0004, FPB-0005, PMP-0001, PMP-0002, PMP-0005, VAV-0001, VAV-0004, VAV-0007 | a volume flow rate | `V` |
| 166 vav `Damper_Position_Sensor__Damper` | 2 | VAV-0005, VAV-0006 | travel as a fraction from closed (0) to fully open (100) | `D` |

The two pressure rows already say "differential pressure setpoint", but the notation has no
pressure-difference requirement. A description edit moves no bundle byte: only the dictionary
digest, the request letters and the answers move. Closing all 18 gives 18 more determinate uses
and makes the eight rules of [§2](#2-the-starting-point) eligible, so every rule whose inputs are
all confirmed becomes eligible.

**Proposed (D5).** Close them in their family PRs, as a commit of their own. A family PR already
moves every request of its family, so the requests move once. The first PR that needs the
pressure-difference letter adds it.

## 8. Derived rows

**Checked.** OCO 0.1.0 defines `MaximumValue` as "Returns the greatest eligible input value, or no
value if none are eligible." "Eligible" is undefined there, and the
[decision on ontology #35](https://github.com/jscott3201/open-control-ontology/issues/35#issuecomment-7860528845)
reads it as membership of the declared population. A reviewer cannot confirm a row against a
definition that is being reworded. Ontology #35 also asks which of the nine other functions a host
can compute from points alone.

**Proposed (D6).** Every row whose derivation names an `oco:` function stays provisional, with the
reason "awaits ontology #35". A family PR may still correct its other fields. The row becomes
confirmable after this chain:

1. Ontology #35 lands in an ontology release.
2. The Library advances its `oco` pin under its own issue. The new `brick-extension.nt` changes
   `oco_sha256`, so the equipment index and every request's `index_sha256` change.
3. The Engine ships the index digest and both source hashes
   ([decision on #255](https://github.com/jscott3201/open-control-library/issues/255#issuecomment-7785349753)),
   so it needs a reviewed producer update. The Library then advances `ENGINE_PIN`, re-verifies and
   re-stamps, and re-pins all 161 requests. The answers stay byte-identical if the extension's
   subclass edges do not change.
4. A second pass of the family PRs confirms the derived rows whose evidence then holds.

A row with prose instead of a function (`function` null) is outside #35 and is checked now under
E-6.

## 9. Engine follow-up

**Checked at Engine `a6f44d6f`.**

- No Engine fixture quotes these counts. The `oce-bind` tests use their own synthetic subject.
- Three Engine documents quote them, each dated by a Library commit:
  `docs/design/brick-binding.md` (367 uses, 182/162/23, 185 tentative, the selector and derivation
  counts, and the AHU-0031 table with three provisional inputs, at Library `5ce3e70e`),
  `docs/cxf-round-trip.md` (367 inputs, at Library `04a41c35`) and
  `docs/design/semantic-records.md` (182/162/23, at Library `ebeca1a8`). They stay true as dated
  records.
- A family PR owes the Engine nothing: no `ENGINE_PIN` advance and no Engine edit. The pinned
  `oce bind` already decides from the records, and the Library's qualification compares it with
  the re-frozen answers.
- After the second ahu PR the Engine's AHU-0031 table no longer describes the current Library.
  **Proposed:** one Engine docs issue then, to label the table and counts "at Library `5ce3e70e`"
  and point to the Library's fixture README for current counts. It is not owed per family.
- The derived rows owe the Engine a producer update for the new index digest
  ([§8](#8-derived-rows)), under its own issue.
- An `ENGINE_PIN` advance during this work is its own PR, before or after a family PR. It re-pins
  by the existing steps.

## 10. Worksheet: the ahu family

**Checked.** 39 rules and 102 uses on 27 rows. 53 uses are confirmed. 49 uses are tentative, on 20
rows: 45 provisional on 16 rows and 4 with no flag on 4 rows. Sources read:

- Brick 1.5.0 `Brick.ttl` and OCO 0.1.0 `brick-extension.nt`, both matching their pinned SHA-256.
- The pinned Open223 artifact `223p-1.0.0-ppr2.1.ttl` from `open223/open223.info`, matching its
  pinned SHA-256.
- The Open223 reference models at `open223/models.open223.info`
  `3a47c5eb980eb6d87728eb10cefb38ad6bc83f13`, the head on 2026-12-18, in `models/compiled/`. "The
  A-9 model" below is `guideline36-2021-A-9.ttl`; its instances are in the `mysystem:` namespace.
  The Library pins no commit of that repository, so each record cites one.
- Modelica Buildings at the Library's release pin `55abf579598ca81cae0a82f337350375958e6722`, for
  the G36 multi-zone controller `Buildings.Controls.OBC.ASHRAE.G36.AHUs.MultiZone.VAV.Controller`.

Every outcome below is a proposal for the ahu PR's reviewer. No flag was changed.

### 10.1 Confirmable now: 3 rows, 24 uses

**3 `Mixed_Air_Temperature_Sensor`.** 12 uses: AHU-0002, AHU-0003, AHU-0005, AHU-0006, AHU-0008,
AHU-0010, AHU-0012, AHU-0014, AHU-0015, AHU-0021, AHU-0028, AHU-0030.

- Class: Brick `Mixed_Air_Temperature_Sensor`, unqualified, a subclass of
  `Air_Temperature_Sensor`, defined as "Measures the temperature of mixed air", quantity
  `Temperature`.
- Quantity: the description, "Mixed air temperature (after OA and RA mix)", states an air
  temperature at a place. Cite `ThermodynamicTemperature`, as for the other air temperatures.
- 223: the A-9 model's `MultipleZoneAhu-ma-temp-sensor` observes `MultipleZoneAhu-ma-temp`
  (`QuantifiableObservableProperty`, `Temperature`, `DEG_C`) through `hasObservationLocation`. The
  artifact's role enumeration has 21 members and no mixed-air member, so `aspects: []` is right.
- Not found: nothing.

**6 `Valve_Position_Command__Heating_Valve`.** 5 uses: AHU-0007, AHU-0016, AHU-0025, AHU-0029,
AHU-0030.

- Class: Brick `Valve_Position_Command`, "Controls the position (the degree of openness) of a
  valve", quantity `Position`, whose applicable unit is `PERCENT`. Component Brick
  `Heating_Valve`, an equipment class, relation `part`.
- Quantity: "(0 = closed, 100 = full open)" states relative travel. Cite `D`, as for key 8.
- 223: the artifact's `g36:HotWaterValveOrShape1` requires an analog command
  `QuantifiableActuatableProperty` with aspect `Binary-Position` and `DimensionlessRatio`. The A-9
  model's `MultipleZoneAhu-htg-coil-valve-command` has exactly that, in `PERCENT`.
- Not found: no ambiguity in what the rules need. The notes' alternative, Brick `Heating_Command`,
  is heating demand, a different point. A site that exposes only demand has no candidate for this
  input, which is the correct refusal. The rewritten notes say so.

**7 `Valve_Position_Command__Cooling_Valve`.** 7 uses: AHU-0013, AHU-0016, AHU-0017, AHU-0025,
AHU-0029, AHU-0034, AHU-0038.

- As key 6, with component Brick `Cooling_Valve`, the artifact's `g36:ChilledWaterValveOrShape1`
  and the A-9 model's `MultipleZoneAhu-clg-coil-valve-command`.
- Not found: nothing beyond the same demand alternative.

### 10.2 Needs correction: 3 rows, 6 uses

**11 `Supply_Air_Static_Pressure_Sensor`.** 2 uses: AHU-0001, AHU-0031.

- Class: Brick `Supply_Air_Static_Pressure_Sensor`, "The static pressure of air within supply
  regions of an HVAC system", quantities `Pressure` and `StaticPressure`.
  `Discharge_Air_Static_Pressure_Sensor` is its alias.
- 223: the A-9 model's `MultipleZoneAhu-supply-duct-static-pressure`
  (`QuantifiableObservableProperty`, `Role-Supply`, `Pressure`) observed by
  `MultipleZoneAhu-supply-duct-static-pressure-sensor`. Under the Open223 decision this settles the
  notes' question between `Pressure` and the artifact's `GaugePressureSensor` shape.
- Not found: a quantity in the description. "Duct static pressure (measured in supply duct)" does
  not say absolute or difference. The pinned Modelica Buildings controller declares its measured
  duct static pressure input `dpDuc` with quantity `PressureDifference`.
- Correction: the description states that the reading is a pressure difference between the
  supply duct and its surroundings. Then cite `PressureDifference` (the new letter of
  [§7](#7-confirmed-uses-without-a-cited-quantity)) and confirm, in the second ahu PR.

**12 `Supply_Air_Static_Pressure_Setpoint`.** 3 uses: AHU-0001, AHU-0024, AHU-0031.

- Class: Brick `Supply_Air_Static_Pressure_Setpoint`, "Sets static pressure of supply air",
  quantity `StaticPressure`. `Discharge_Air_Static_Pressure_Setpoint` is its alias. The
  alternative `Duct_Air_Static_Pressure_Setpoint` has no definition in Brick 1.5.0, so the
  defined class is the better-evidenced choice.
- 223: the A-9 model's `MultipleZoneAhu-supply-duct-static-pressure-setpoint`
  (`QuantifiableActuatableProperty`, `Pressure`). The artifact infers `Aspect-Setpoint` for a
  property that `hasSetpoint` refers to, as for the confirmed supply air temperature setpoint. The
  A-9 model itself does not use `hasSetpoint`.
- Not found: a quantity in the description, as for key 11.
- Correction: the same description edit, then confirm in the second ahu PR.

**22 `Operating_Mode_Status`.** 1 use: AHU-0004.

- Class: Brick `Operating_Mode_Status`, "Indicates the current operating mode of a system, device
  or control loop". Integer; any stable encoding serves a transition count, and the description
  says so. `s223` is null.
- Not found: one exact method. The computation reads "Read the BAS mode/state enumeration directly
  or derive it per G36 Section 5.16.14", and lists no inputs for the second method. A host recipe
  must match the computation text exactly.
- Correction: the computation keeps the direct reading of the state the sequence reports, with
  `inputs: []`; the row stays in the lint's no-input set. Then confirm in the first ahu PR. The
  answer becomes `C*`: still insufficient, because the frozen request has no recipe. The fcu row of
  the same name gets the same check.

### 10.3 Stays provisional: 14 rows, 19 uses

| Key and row | Uses | Reason |
| --- | --- | --- |
| 10 `Speed_Sensor__Supply_Fan` | AHU-0001 | Brick 1.5.0's `Speed` quantity lists 25 applicable units and not `PERCENT`. Brick's deprecation note on `Speed_Status` sends an analog fan speed to `Speed_Sensor`, and neither Brick nor OCO has a class for speed as a fraction. The A-9 model's `MultipleZoneAhu-sa-fan-speed-status` (`DimensionlessRatio`, `PERCENT`) attests the 223 part. The description does not say what the percentage is of. A class change renames the input: its own issue. |
| 13 `Occupancy_Command` | AHU-0018, AHU-0026 | The Brick class fits: "Controls whether or not a device or controller is operating in Occupied mode". The 223 part is not attested: the artifact has no schedule term, and its `Occupancy-Occupied` enumeration is defined as the detection of human occupancy in a space. No reference model has a scheduled-occupancy instance. Confirmable under D4 (b), which also amends P-7. |
| 14 `Max_Zone_Damper_Position` | AHU-0031 | `oco:MaximumValue`, an aggregate under ontology #35 ([§8](#8-derived-rows)). |
| 15 `Overridden_Status` | AHU-0018, AHU-0027 | The Brick class fits. The artifact has no override term. One reference model, `nrel-example.ttl`, declares its own override enumeration in its model file, outside the pinned vocabulary. The row's pattern, `Binary-Logical` with `Aspect-OperatingMode`, is assembled from artifact terms and attested nowhere. Confirmable under D4 (b). |
| 16 `Position_Command__subject` | AHU-0020 | A role template meant to bind each device's own `Damper_Position_Command` or `Valve_Position_Command`. The binder matches exact point classes and never traverses point subclasses, so a point typed only with the subclass has no candidate, or is `wrong-class` when proposed. Needs a design decision in its own issue. |
| 17 `Position_Sensor__subject` | AHU-0020 | As key 16, for the feedback. |
| 18 `Zone_Reheat_Fraction` | AHU-0019, AHU-0035 | `oco:FractionAboveThreshold`, an aggregate under ontology #35. |
| 19 `SoftwareSignal__local_day` | AHU-0023, AHU-0024 | Its own evidence is complete: OCO `SoftwareSignal`, one prose method with `inputs: []`, Integer, `s223` null. It is held for its role partner, key 20, so the pair's answers are re-frozen once. |
| 20 `SoftwareSignal__sample_ok` | AHU-0023, AHU-0024 | Its fallback reads "measured speed above 20%" from `Speed_Sensor`, the class and unit of key 10. Held with key 10. |
| 21 `Expected_Operating_Mode` | AHU-0029 | `oco:ExpectedOperatingMode`, one of the nine functions ontology #35 still has to classify. The codes 1 to 3 are a Library convention with no enumeration identity in the claims. |
| 23 `Zone_Damper_Open_Fraction` | AHU-0035 | `oco:FractionAboveThreshold`, under ontology #35. No flag. Correction in the ahu PR: `s223.aspects` holds `derived`, which is not an artifact term; set `s223` to null, as on keys 14 and 18. |
| 24 `Zone_Damper_Command_Top_Half_Average` | AHU-0036 | `oco:TopHalfAverage`, under ontology #35, whose odd-count split is also open. No flag. Same `s223` correction. |
| 25 `Zone_Damper_Command_Bottom_Half_Average` | AHU-0036 | `oco:BottomHalfAverage`, as key 24. |
| 26 `Cooling_Coil_Valve_Command_Baseline` | AHU-0038 | `oco:SiteFittedBaseline`, one of the nine functions ontology #35 still has to classify. No flag. Same `s223` correction. |

### 10.4 Effect on the answers

**Projected** from the worksheet. These are not frozen answers; the family PR's hand-written
answers are the evidence.

| Step | Uses that change form | Determinate | Eligible plans |
| --- | --- | ---: | ---: |
| Today | | 164 | 22 |
| First ahu PR: keys 3, 6 and 7 confirmed; key 22 corrected and confirmed | 24 `T?` to `C+`; 1 `T*` to `C*` | 188 | 40 |
| Second ahu PR: keys 11 and 12 corrected and confirmed | 5 `T?` to `C+` | 193 | 40 |
| D4 (b) for keys 13 and 15 | 4 `T?` to `C+` | 197 | 43 |
| The 18 `C-` uses of [§7](#7-confirmed-uses-without-a-cited-quantity), in their families | 18 `C-` to `C+` | 215 | 51 |

The 18 ahu rules the first PR would make eligible: AHU-0002, AHU-0003, AHU-0005, AHU-0006,
AHU-0007, AHU-0008, AHU-0010, AHU-0012, AHU-0013, AHU-0014, AHU-0015, AHU-0016, AHU-0017,
AHU-0021, AHU-0025, AHU-0028, AHU-0030 and AHU-0034. D4 (b) adds AHU-0018, AHU-0026 and AHU-0027.
AHU-0031 keeps one refusal (key 14), so it stays ineligible after the second PR.

### 10.5 Found outside ahu

- pmp `Water_Flow_Sensor` is confirmed, and its `s223.medium` is `Water`. The artifact defines
  `Fluid-Water` and no `Water`. The pmp PR corrects it.
- Twelve `s223` terms on ten rows are not in the artifact: `derived` on five rows (keys 23 to 26
  and vav `Median_Neighbor_Zone_Air_Temperature`), `aggregate-max` on sys
  `Max_Cooling_Valve_Commanded_Position` and `Max_Heating_Valve_Commanded_Position`, `Water` on
  the two pmp water rows, `differential` on pmp `Water_Differential_Pressure_Sensor`, `Air` on the
  vav median row, and `Binary-OccupiedUnoccupied` on zone `Occupancy_Sensor`.
- A lint that checks each `s223` term against the artifact would catch these. The gate does not
  fetch the artifact today, and rule 8 puts a new fetched source under its own issue. **Proposed**
  as a follow-up issue.

## 11. Order of work

**Proposed.**

1. Review of this note and the decisions in [§12](#12-decisions-requested).
2. The sibling issue that makes the flag required (D3), in one PR.
3. The first ahu PR, with the additions of §5.2.
4. The second ahu PR: keys 11 and 12, the pressure-difference letter, the AHU-0031 worked baseline
   and its site controls.
5. vav with zone, chw, hw, rtu, then the rest, as #287 orders them. Each closes its own `C-` rows
   (D5).
6. Follow-up issues: an ontology issue for a fan speed fraction class, or an owner ruling on
   `Speed_Sensor` in percent (key 10); role templates and exact point classes (keys 16 and 17); the
   `s223` term lint; and the chain of [§8](#8-derived-rows) for the derived rows.

## 12. Decisions requested

- **D1. Authority to re-freeze.** The fixture README says a change that moves an answer needs a
  new decision on its issue.
  (a) Approving this note is that decision for every family PR under #287 that follows §5.
  (b) One decision comment per family PR.
  (c) Each family PR repeats the original freeze: two independent reviewers clear the answers
  before any comparison.
  **Recommended: (a).** The answer edits follow mechanically from a reviewed worksheet, and §5.5
  keeps a disagreement a finding.
- **D2. Where the evidence lives.**
  (a) A fixed-form sentence at the start of each row's `notes`, with the worksheet in the family
  PR's description.
  (b) A structured evidence file per family with a lint: a new format at revision 1, a lint and
  its fixtures.
  (c) The PR description only.
  **Recommended: (a).** No format change, and the record ships with the dictionary.
- **D3. The 23 uses with no flag.**
  (a) Require the flag: P-2 in place, a lint, 18 rows set to `true`, in one PR before the ahu PR
  ([§6](#6-the-rows-with-no-flag)).
  (b) Set the flags family by family, with no schema rule.
  (c) Leave P-2 as it is.
  **Recommended: (a).** One meaning for "tentative", checked by a lint.
- **D4. A Brick-exact row whose 223 pattern Open223 does not attest.**
  (a) It stays provisional, with the reason in `notes`.
  (b) Set `s223` to null, keep the candidate pattern in `notes`, and confirm the Brick claims. For
  `Occupancy_Command` this amends P-7, which requires the enumerated schedule pattern.
  **Recommended: (b).** The binder reads no `s223`. The Library then publishes no 223 claim that
  Open223 does not support, and a Brick-exact mapping does not wait on a term Open223 lacks.
- **D5. The 18 confirmed uses without a cited quantity.**
  (a) In their family PRs, as a commit of their own.
  (b) One PR across six families first, which moves those families' requests twice.
  (c) A later issue.
  **Recommended: (a).**
- **D6. Derived rows.**
  (a) Every row with an `oco:` function waits for the chain of [§8](#8-derived-rows).
  (b) Rows whose function is one of the seven aggregates are confirmed now, against OCO 0.1.0
  and the decision on ontology #35; the others wait.
  (c) All derived rows are confirmed now.
  **Recommended: (a).** The vectors ontology #35 adds are what a host checks its aggregate against.

## 13. Not verified

- No re-freeze was rehearsed. The counts in [§10.4](#104-effect-on-the-answers) are worksheet
  arithmetic, not binder output.
- The Open223 reference models are cited at their head on 2026-12-18. The Library pins no commit
  of them.
- The Brick SHACL shapes were not run. Unit applicability was read from `qudt:applicableUnit`.
- Rows outside ahu were reviewed only for the term scan of [§10.5](#105-found-outside-ahu) and the
  descriptions of the 18 `C-` uses.
- That a flag change leaves every receipt byte-identical rests on the #254 evidence for added
  records. Each family PR's gate run shows it again.

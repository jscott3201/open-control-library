# Confirming point mappings and re-freezing the binding answers

Design note for [#287](https://github.com/jscott3201/open-control-library/issues/287).
Status: **decided**. The owner's decisions of 2026-12-18 and 2026-12-19 on #287 settle every
question this note raised ([§1](#1-what-is-settled)). The second approves the note once its text
records them, which this revision does. This note changes no flag, dictionary, bundle, vector
or fixture. The family pull requests it describes do. **Settled** marks an owner decision.
**Checked** says what was counted or read, at Library `15707e3b` unless it says otherwise.

## Terms

- A **use** is one fault input of one bundle, counted once per bundle, as in the
  [binding exchange](binding-exchange.md#freeze-the-evidence-first).
- A **row** is one point record in `points/<family>.points.json`. A use takes its claims from its
  defining row (P-5). The row keys below are the decimal keys of the binding fixture's
  [`terms.txt`](../../tools/lint/tests/fixtures/binding/terms.txt).
- The **flag** is the row's `provisional` field. A row is **confirmed** only by
  `"provisional": false`. A use is **tentative** when its row has `true` or no flag.
- A **request** is a frozen `oce/bind/v1` request. An **answer body** is the `result` of its
  private `ocl/binding-answers/v1` envelope. A **lock** is a frozen digest over requests, answer
  envelopes, answer bodies or sources.
- A **re-pin** moves requests and leaves every answer body byte-identical
  ([fixture README, "Re-pins"](../../tools/lint/tests/fixtures/binding/README.md#re-pins)). A
  **re-freeze** moves answer bodies on purpose.
- A **family PR** confirms, corrects or keeps the tentative rows of one dictionary.
- A **clearance** is an independent reviewer's record that the worksheet and the hand-written
  answers of a family PR are right, with their digests, made before anyone runs the binder on
  them ([§5.3](#53-the-review-gate)).

## 1. What is settled

- **Only explicit false confirms.** The binder treats `true` and an absent flag alike as
  tentative, with the reasons `provisional` and `unspecified`
  ([reasons](binding-exchange.md#reasons-and-precedence)).
- **Open223 checks the 223 part**
  ([decision of 2026-12-18 on #287](https://github.com/jscott3201/open-control-library/issues/287#issuecomment-7860129474)).
  Until the project holds the formal standard text, a reviewer checks the 223 part against
  Open223: the pinned public-review artifact and the public reference models. A mapping is not
  kept provisional only because the formal text is unavailable. This note cites Open223 files.
  It does not describe the standard.
- **A re-pin keeps every answer body**
  ([decision of 2026-12-18 on #266](https://github.com/jscott3201/open-control-library/issues/266#issuecomment-7844554060)).
  A change that moves an answer body is not a re-pin and needs a decision on its issue.
- **An aggregate returns no value when a member is missing**
  ([decision of 2026-12-18 on ontology #35](https://github.com/jscott3201/open-control-ontology/issues/35#issuecomment-7860528845)).
  The extension's definitions are to be reworded to say so, with vectors.
- **The questions of the first draft**
  ([decision of 2026-12-18 on #287, second](https://github.com/jscott3201/open-control-library/issues/287#issuecomment-7861113147)):
  1. *Authority to re-freeze.* Approval of this note authorises each family PR, on one
     condition. An independent reviewer clears the worksheet and the hand-written answers, and
     records their digests, before the PR opens and before anyone runs the binder on them. An
     answer corrected after a mismatch is re-derived by the reviewer from the exchange contract,
     never copied from binder output.
  2. *The AHU occupancy input* of AHU-0018 and AHU-0026 is the schedule a host evaluates, not
     the building system's effective occupied command. The `Occupancy_Command` row stays
     provisional. A new issue finds or defines the right class, or a host-provided input
     ([§9](#9-the-occupancy-input)).
  3. *A Brick-exact row whose 223 pattern Open223 does not attest* may be confirmed with its 223
     part null and the candidate pattern kept in `notes`, only when its Brick side has no open
     question. This replaces the lead's earlier reading in the
     [review on #287](https://github.com/jscott3201/open-control-library/issues/287#issuecomment-7860129301)
     that such rows stay provisional.
  4. *`provisional` becomes required*, landed inside the ahu family PR with an allowlist of rows
     in other families that shrinks as each family is done, so no frozen request moves twice for
     it ([§6](#6-the-required-flag)).
  5. *Adopted from the review without a decision*, because it only narrows scope: a family PR
     does not edit `unit` or `qudt_unit`.
- **The questions of the second draft**
  ([decision of 2026-12-19 on #287](https://github.com/jscott3201/open-control-library/issues/287#issuecomment-7861476408)):
  6. *Confirmed uses without a cited quantity* (D5) are closed in their own family PRs, as a
     separate commit under the same checklist. Key 166, the VAV damper travel reference, is carved
     out to its own issue ([§7](#7-confirmed-uses-without-a-cited-quantity)).
  7. *Derived rows* (D6), whose value an `oco:` derivation function computes, stay provisional
     until the reworded definitions are released in the ontology and pinned through the Library
     and the Engine ([§8](#8-derived-rows)).
  8. *Duct static pressure and its setpoint* (D7, keys 11 and 12) carry a pressure difference,
     following the artifact's gauge-pressure shape. The synthetic deliveries and fan controls that
     change with it move in a second ahu PR
     ([§11.2](#112-corrected-and-confirmed-in-the-second-ahu-pr-2-rows-5-uses)).
  9. *A direct reading carries no derivation* (D8). The derivation comes off rows that are direct
     readings, key 22 and the fcu row of the same name, so they can be confirmed and bound like any
     other point ([§11.1](#111-confirmed-in-the-first-ahu-pr-5-rows-27-uses)).
- **The evidence record** of [§4](#4-the-evidence-checklist), a fixed sentence in `notes` and
  the worksheet posted on #287 and copied to the PR, is adopted with the note as the procedure.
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

## 3. What a family PR moves

**Checked.** The flag is copied from the defining row into the use's `OCE-Point` record in
`graph.oce` and in the emitted `graph.cxf.jsonld` (G-9 and the
[source mapping](semantic-source-mapping.md#fault-inputs)). So are the class, equipment, selector,
unit, `s223` and derivation. The `description` and `notes` are not. A null `s223` is left out of
the record.

| Moves | Why |
| --- | --- |
| `points/<family>.points.json` | The flag, the notes and any correction. |
| `graph.oce` and `graph.cxf.jsonld` of every bundle that uses a changed row | The record carries the flag and any corrected claim. |
| `registry.json` | The length and SHA-256 of those two files, and of any card that changes. |
| The cards whose prose says an input is provisional: HP-0008, PMP-0002, VFD-0002 and VFD-0005 | When the row is confirmed, the sentence is rewritten. Only that prose changes, never the `verified` block. PMP-0002's `vectors.json` says the same in a scenario description; vectors do not move, so that row stays provisional or the sentence gets its own issue. |
| `faults/<family>/README.md` where it says a row is provisional (tower) | Same reason. |
| Every request of the family | Each cites its defining dictionary (`d`, or `z` for an imported zone row) and its CXF (`g`) by digest, and carries `cxf_sha256`. A changed dictionary moves every request of the family, not only those of the changed rows. |
| A request of another family that imports the changed dictionary | `sys` and `vav` import `zone`. A change to the zone dictionary moves SYS-0003 (it cites `z` for `Occupancy_Sensor`) as well as VAV-0003, VAV-0008 and VAV-0010. |
| The site controls on the family's bundles | They copy their bundle's request: 14 on AHU-0031, 2 on AHU-0040, 4 on HW-0003 and 2 on VAV-0005. Their answer bodies move with the rows they share, and so do the site-control totals. |
| The answer bodies of the changed uses | Claim tuples carry the flag; reasons, decisions and eligibility follow. |
| Locks | The locks [`binding_locks.py`](../../tools/lint/tests/binding_locks.py) measures. `python3 tools/update_digests.py --write` writes them, except the digests of the answers alone (`baseline_answers` and `site_answers`), which a person enters. They stand in `binding_sites.py`, `binding_private_sites.py`, `test_binding_evidence.py` (also the dictionary listing digest, the AHU-0031 request digest and the site digests), `binding_qualification.py` and the [exchange note](binding-exchange.md#qualification-against-the-pinned-engine). |
| Counts | `TOTALS` in `binding_qualification.py`, which the gate checks after the binder runs; the flag and outcome counts in `test_binding_evidence.py`; in `test_semantic_expectations.py` the flag counts (182/162/23) and the claim-key counts (`s223` is 331 today and falls when a row's `s223` becomes null); the projection counts in `semantic_candidate.py`. |
| Hand transcriptions | `tools/lint/tests/fixtures/semantic-subjects.tsv` (its expected payloads carry the flag) and, in `test_semantic_expectations.py`, the transcribed record of zone `Occupancy_Sensor` in SYS-0003 and the test that deletes its flag. |
| Prose that states a flag or a count | The [bindings guide](../../book/guides/bindings.md) says keys 6 and 7 are provisional. The [exchange note](binding-exchange.md) has the qualification table, the fixture listing digest, the worked baseline AHU-0031 and the example of the CHW-0003 and HW-0006 pressure setpoints. Its freeze statements ("Freeze the evidence first") are dated records and stay; the fixture README's "Re-freezes" table carries what changed after them. |

| Must not move | How a family PR shows it |
| --- | --- |
| Each bundle's content id and spec id | Content ids exclude semantic records (SCHEMA, "The content id"). The gate checks `oce id graph.cxf.jsonld` against each card's stamp and regenerates every receipt byte for byte at the unchanged pin (V-4, V-6). `semantic_candidate` compares each annotated subject's id with the id of its plain text. The PR shows that the `registry.json` diff changes only the `bytes` and `sha256` of file entries, and no `content_id`. |
| `vectors.json`, `receipt.json`, `mutants/*`, and each card's `verified` block | `git diff --stat` names no vector, receipt or mutant file, and no card hunk touches a `verified` block. When #254 added the records, all 139 receipts stayed byte-identical ([results](semantic-source-mapping.md#results-for-7be709bc)). |
| `ENGINE_PIN`, the ontology pins and the equipment index | A family PR advances no pin. |
| Answer bodies of other families, the nine routine uses, the 88 detached controls | `binding_locks.py` lists every request, envelope and answer body that moved. |

## 4. The evidence checklist

A reviewer checks each tentative row, and each confirmed row the family PR touches. Each check
holds for every use of the row.

| # | Check | Against | Blocks confirmation when |
| --- | --- | --- | --- |
| E-1 | Class | Brick 1.5.0 `Brick.ttl` (SHA-256 `f665c93e…`) or OCO 0.1.0 `brick-extension.nt` (`7a210a0d…`), as `routines/ontology/ontology-pins.json` pins them. | The class is absent, deprecated or an alias, or a more specific true class exists (N-B1 to N-B5). Its `skos:definition` does not describe the signal each consuming card expects, which is not always the signal the class name suggests ([§9](#9-the-occupancy-input)). |
| E-2 | Unit of the class | The class's `brick:hasQuantity` and that quantity's `qudt:applicableUnit`. | The row's `qudt_unit` is not applicable. A family PR does not edit the unit, so the row stays provisional and the unit gets its own issue. |
| E-3 | Equipment and selector | The family anchor ([§4.1](rule-inputs-named-by-brick-class.md#41-family-anchors-and-affected-rules)), the `component` class and relation, `belonging` and `role` (N-B6 to N-B10). | A relation is not true for every consuming rule. A role's `binds` cannot be one `role` or `pair` constraint. A role template relies on point subclasses, which the binder never traverses. The notes must also say where a site's typing gets no candidate or an ambiguous refusal. |
| E-4 | Native kind | The graph primitive of each use; `tools/semantic_records.py` refuses a mismatch when it writes the record. | An Integer row does not state its encoding. |
| E-5 | Quantity and scale of a Real | The row's `description` (fixture README, "Quantity review"). | The description does not state the quantity: absolute or difference for temperature and pressure, volume or mass for flow, and for `%` or `1` what it is a fraction of. The unit, `s223`, the class name and the label never stand in for it. |
| E-6 | Derivation | The function individual and its `oco:inputClass` set, or the computation prose. | The function is under rework ([§8](#8-derived-rows)). The prose names more than one method, or a method whose inputs the row does not list. |
| E-7 | 223 part | First, the pinned Open223 artifact `223p-1.0.0-ppr2.1.ttl` (SHA-256 `1f156f99…`, in `ontology-pins.json`): its core class shapes and its G36 extension shapes. Second, and only where the artifact has no shape for the point, the Open223 reference models (`open223/models.open223.info`), cited at a 40-hex commit with file and instance. | A term in `property_class`, `aspects`, `enumerationkind` or `medium` is not in the artifact. The pattern contradicts an artifact shape. The pattern rests only on a model instance that an artifact shape contradicts: a model instance never overrides a shape. A null `s223` on a physical point does not give its reason in `notes`. |

**Why the artifact ranks first.** The reference models are examples, and they are not always
consistent. The A-9 model types both of its coil valves as both `g36:ChilledWaterValve` and
`g36:HotWaterValve`, so it cannot tell a heating valve from a cooling valve.

**A 223 pattern Open223 does not attest** (settled, decision 3). The row is confirmed with
`s223: null` and the candidate pattern kept in `notes`, only when E-1 to E-6 raise no question.
The lint pins `s223` for some rows. `_direction` in `tools/lint/point_semantics.py` and P-7 pin
ahu and rtu `Occupancy_Command` to an enumerated observable property, and
`REVIEWED_MAPPING_EXPECTATIONS` pins the reviewed sys, vav and zone mappings. A null mapping on
any other row passes the lint. So decision 3 costs a lint change and a P-7 amendment only for a
pinned row:

- In ahu it applies to no row: no lint change and no P-7 amendment. Key 15 is the one ahu row
  whose pattern Open223 does not attest, and its Brick side has an open question
  ([§11.3](#113-stays-provisional-14-rows-19-uses)). Key 13 stays provisional by decision 2, so
  P-7's `Occupancy_Command` sentence stays.
- In the vav and zone PR, zone `Occupancy_Sensor` uses `Binary-OccupiedUnoccupied`, which is not
  an artifact term. The artifact's `g36:Zone` shape requires a binary zone occupancy property
  whose kind is an `EnumerationKind-Occupancy`, such as `Occupancy-Occupied`, so the row can be
  corrected to that instead of nulled. Either way its entry
  in `REVIEWED_MAPPING_EXPECTATIONS` changes in the same commit as the dictionary.
  P-7 already names "reviewed VAV, SYS and zone mappings", so its text does not change.
- rtu `Occupancy_Command` waits for the occupancy issue ([§9](#9-the-occupancy-input)).

**In scope and out of scope.** A family PR may correct `description`, `notes`, `s223`, `relation`
and the computation prose. None of them enters the content id: records are outside it. It does
not edit `unit` or `qudt_unit` (settled, decision 5): a unit edit changes what a rule reads, the
card's thresholds and vectors stay in the old unit, and no content id or gate step would catch
it. A change to `name`, the class, the component qualifier or the role name renames the input
and changes the content id. Both leave the family PR for their own issue, and the row stays
provisional meanwhile.

**The record of the evidence.** The row's `notes` open with one sentence in a fixed form. The
worksheet, with every check, is posted on #287 before the PR opens and is copied into the PR's
description.

```text
Confirmed (#287): Brick 1.5.0 Mixed_Air_Temperature_Sensor; 223 per the Open223 artifact
TemperatureSensor shape and models.open223.info <40-hex commit>
models/compiled/guideline36-2021-A-9.ttl MultipleZoneAhu-ma-temp-sensor.
Provisional (#287): <the reason, and the issue that would resolve it>.
```

`notes` are outside the records, so the sentence moves no bundle byte. The dictionaries ship in
the data package, so the record travels with the data. The dictionary-level `notes` of
`points/ahu.points.json` say every 223 entry awaits the formal text; the ahu PR rewrites them to
cite the Open223 decision.

## 5. The re-freeze procedure

One family per PR, in this order, under decision 1.

### 5.1 The worksheet

The author fills the family's worksheet: every tentative row, its uses, its outcome (confirm,
correct, keep) and the evidence for each check. [§11](#11-worksheet-the-ahu-family) is the form.
The author posts it on #287.

### 5.2 The commits

0. **Tool additions, no data.** In the first PR, the re-pin shape of
   [§5.8](#58-the-re-pin-shape). In any PR, a request letter or answer form its worksheet needs
   and the fixture lacks: the pressure-difference letter (second ahu PR), or a `C*` form for a
   confirmed derived use with no recipe, if one ever arises. Measured with
   `binding_locks.py`, this commit moves no request, envelope or answer body.
1. **Dictionary.** Edit only the rows on the worksheet: the flag, corrections and `notes`. In the
   ahu PR this commit also makes the flag required ([§6](#6-the-required-flag)). If the lint
   pins a corrected row's `s223`, the pin changes here too, and P-7 where it names the row.
2. **Records, generated.** Rewrite each consuming `graph.oce` with the record derivation in
   `tools/semantic_records.py` (its `annotate` over `plain_source`; the tool has no write mode, and
   adding one is a tool change with its own fragment). Emit `graph.cxf.jsonld` with the pinned
   `oce`, write `registry.json` and move the locks of the requests: one command does all three,
   `python3 tools/update_digests.py --write`. It does not bind.
3. **Expected answers and locks, by hand.** Written from the worksheet and the exchange contract:
   - `requests.txt`: a newly cited quantity turns its letter to upper case; the README's
     "Quantity review" adds the row's key.
   - `private/answers.txt`: each changed use takes its new form. `C+` when confirmed with every
     requirement cited. `C-` when a Real quantity is still uncited. `C*` when confirmed with a
     derivation and no recipe; no family PR produces one before the chain of
     [§8](#8-derived-rows). The eligibility column turns `yes` only when every use is `C+` and
     the request commissions its constraints.
   - The site answers of the family's site controls (`private/fan.txt` for AHU-0031, and the
     answers in `binding_private_sites.py`).
   - `terms.txt`, `private/methods.txt` and `private/prose.txt`, only where a correction changes a
     class, scale, method or prose.
   - The hand transcriptions and counts of [§3](#3-what-a-family-pr-moves), `TOTALS` included.
   - The cards, the family README, the bindings guide and the exchange note where §3 names them.
   - The fixture README: the baseline table, the breakdown of the refusals, the "Re-pins" rows of
     §5.8, and one row per moved answer body in a new "Re-freezes" table: issue, pull request,
     bundle, key, old form and new form.
   - The locks. `python3 tools/lint/tests/binding_locks.py BASE BRANCH` builds the requests and
     answer envelopes from the fixture files and the dictionaries and prints every lock and
     every moved request, envelope and answer body. It never calls the binder. Enter the digests
     of the answers alone by hand (the fixture README, "Re-freezes", lists them). Then
     `python3 tools/update_digests.py --write` writes the other locks into the files §3 lists.

The author may run the Library's unit tests (`python3 -m unittest discover -s tools/lint/tests`),
which call no binder. The author runs nothing that calls `oce bind`: not
`python3 -m tools.lint.tests.binding_qualification`, and so not `.agents/gate.sh`, whose step
"offline binding reports against independent evidence" runs it.

### 5.3 The review gate

The author pushes the branch and opens no PR. An independent reviewer:

1. clears the worksheet against the pinned sources;
2. re-derives each moved answer body from the worksheet and the exchange contract, and checks the
   `binding_locks.py` output: the moved answer bodies are exactly those of the worksheet's uses
   and of the site controls on their bundles;
3. posts the clearance on #287, naming the branch commit, the SHA-256 of the worksheet as posted,
   and the fixture listing digest. That digest covers every file under
   `tools/lint/tests/fixtures/binding/`, the private answers included, and
   `binding_qualification.py` checks it before anything else.

Any later change to a fixture file changes the listing digest, so it needs a new clearance.
`python3 tools/update_digests.py --write` writes a new listing digest after any change to a fixture
file, so the digest in the tree must be compared with the one that the clearance names.

### 5.4 The first binder run

Only after the clearance does the author run `bash .agents/gate.sh full`. Its qualification step
(`binding_qualification.prove`) runs in this order:

1. It checks the fixture listing digest; a stale digest stops it here.
2. It builds the pinned equipment index, then the frozen requests (the `requests` lock) and
   answer envelopes (the `envelopes` lock); a stale lock stops it here.
3. It checks that the baseline requests cover the registry.
4. For each baseline and site request it sends the subject, the request and the index to the
   pinned `oce bind`, twice (the second time with the request permuted), and compares each result
   with its cleared answer body. The first mismatch stops the run.
5. It runs the 88 detached controls, through the CLI or the Engine's private test seam.
6. It compares the observed totals with `TOTALS`.

The author then opens the PR, with the gate tail and the clearance.

### 5.5 When the binder disagrees

A mismatch is a finding (AGENTS rule 1). Nobody copies the binder's output. The reviewer
re-derives the disputed answer from the exchange contract. If the hand answer was wrong, the
reviewer corrects it, says why, and records a new clearance with the new listing digest. If the
binder departs from the contract, that is an Engine issue, and the family PR waits for it.
`ENGINE_PIN` never advances inside a family PR.

### 5.6 What the PR shows

- The worksheet, the clearance and the digests it records.
- Per family: the uses confirmed, corrected and left provisional, with the reason for each one
  left (the acceptance of #287).
- The `binding_locks.py` output.
- The hand-written counts beside the observed ones, before and after: answer forms, decisions,
  eligible plans, and the qualification totals of each group, site controls included.
- That no content id moved ([§3](#3-what-a-family-pr-moves)).
- The tail of `bash .agents/gate.sh full` on the final head.
- One changelog fragment per family with the **Dictionary:** marker, naming the rows and the number
  of bundles whose records changed. The ahu PR adds the format fragments of
  [§6](#6-the-required-flag).

### 5.7 Keeping a family PR reviewable

- One family per PR. The zone dictionary goes with the vav PR. Its one tentative row is used only
  by SYS-0003, so the vav PR moves that sys request and the sys PR moves it again. That is the one
  request moved twice; putting zone with the sys PR instead would move three vav requests twice.
- The AHU-0031 rows (keys 11 and 12) land in a second ahu PR. It also rewrites the
  [worked baseline](binding-exchange.md#worked-baseline-ahu-0031) and the 14 fan site controls
  built on it.
- Reviewers read commits 0, 1 and 3 against the worksheet. Commit 2 is generated, and the gate
  checks it.
- A row with the same name in a later family (the mixed air sensor in rtu, the coil valve commands
  in fcu) may cite the ahu evidence, and is still checked as its own row.
- A family PR touches no other family's dictionary, no pin and no rule logic. Its tool changes
  are the ones this note names: commit 0, the flag lint and its allowlist, the lint pins of
  decision 3, and the derivation lists a direct reading leaves (decision 9).

### 5.8 The re-pin shape

**Checked.** `REPINS` in `tools/lint/tests/binding_literals.py` maps a bundle to one pair, its
source ids and one commit, and `source()` in `binding_requests.py` gives every listed source that
commit. `test_binding_repins.py` reads the README's "Re-pins" table and refuses two rows for one
bundle. A re-freeze cannot be written in that shape. AHU-0004 already cites `c` and `g` at
`76388feb`; the ahu PR moves its `d` and `g` to a new commit and leaves its `c`. FCU-0001,
CHW-0009, PMP-0004, RTU-0001, TOWER-0003, HP-0002, HW-0001 and HW-0012 meet the same wall in
their families.

The shape, built in commit 0 of the first ahu PR:

- `REPINS` maps a bundle to a map from source id to commit, for example
  `"AHU-0004": {"c": "76388feb…", "g": "76388feb…"}`. `source()` reads
  `REPINS.get(bundle, {}).get(code, BASE)`. Rewriting today's nine entries in that shape moves no
  request.
- The "Re-pins" table keeps its columns and becomes a log in merge order. A bundle may have
  several rows. For each bundle and source, the last row that names it wins.
- `recorded()` in `test_binding_repins.py` folds the rows that way instead of refusing a second
  row. It refuses a source id outside `cgdzi` and a row that repeats an earlier row's bundle,
  source and commit. Both existing comparisons then use the folded table: it equals `REPINS`, and
  each request cites a commit other than the freeze commit for exactly the folded sources.
- A new test shows a later row overriding an earlier one, with AHU-0004's two rows.
- A family PR adds one row per bundle of the family: its `Requests` cell lists `base` and the
  site scenarios on that bundle, its `Sources` cell `d` (and `g` where records changed, `c` where
  a card changed). For ahu that is 39 rows, covering 39 baseline and 16 site requests.

*Erratum (2026-12-20, #284).* From Engine 0.13.0 a request names each source by path and digest
alone, so `REPINS`, the README's cited-commit table and `test_binding_repins.py` are gone. A
re-pin is recorded as an entry under the README's "Re-pins", after its three steps.

## 6. The required flag

**Checked.** 18 rows carry no flag: 4 in ahu, 11 in sys, 2 in vav and 1 in zone. They serve 23 uses
in 13 bundles: AHU-0035, AHU-0036, AHU-0038, SYS-0001, SYS-0002, SYS-0003, SYS-0004, SYS-0007,
SYS-0008, VAV-0007, VAV-0008, VAV-0009 and VAV-0010. P-2 allows the omission.

**Settled (decision 4).** The ahu PR:

- changes SCHEMA P-2: `provisional` becomes a required Boolean;
- moves it out of `POINT_OPTIONAL_KEYS` in `tools/lint/point_semantics.py`, which then refuses a
  row without it unless the row is on an allowlist. The allowlist names the 14 rows of other
  families without a flag (11 in sys, 2 in vav, 1 in zone). A test refuses an allowlisted row
  that has a flag, so the list can only shrink, and a fixture shows a refused row;
- sets `"provisional": true` on ahu's 4 rows (keys 23 to 26). Their 4 uses move from `U*` to `T*`
  in requests the ahu PR moves anyway; no decision changes;
- carries a **Breaking (format):** fragment and a migration fragment: a dictionary writer sets
  the flag on every row.

Each later family PR sets its own rows' flags and deletes them from the allowlist. The PR that
empties it deletes the allowlist. The zone row's flag changes the transcribed `Occupancy_Sensor`
record and the flag-deleting test in `test_semantic_expectations.py`. No Engine change: the
exchange keeps `unspecified` for other producers, and the synthetic `mixed-tentative` control
keeps exercising it.

## 7. Confirmed uses without a cited quantity

**Checked.** 18 confirmed uses on 12 rows are `C-`. The README's quantity review leaves them
uncited because the descriptions do not state the quantity, and the unit may not choose it.

| Rows (keys) | Uses | Bundles | What the description must state | Requirement |
| --- | ---: | --- | --- | --- |
| 37 chw `Chilled_Water_Differential_Pressure_Setpoint`; 94 hw `Hot_Water_Differential_Pressure_Setpoint` | 2 | CHW-0003, HW-0006 | a pressure difference across the loop | `PressureDifference`, the letter `X` that the second ahu PR adds to `QUANTITIES` (`binding_requests.py`) |
| 49 erv `Supply_Air_Flow_Sensor`; 50 erv `Exhaust_Air_Flow_Sensor`; 61 fpb `Supply_Air_Flow_Sensor`; 62 fpb `Supply_Air_Flow_Setpoint`; 66 fpb `Air_Flow_Sensor__Fan`; 113 pmp `Water_Flow_Sensor`; 163 vav `Supply_Air_Flow_Sensor`; 164 vav `Supply_Air_Flow_Setpoint`; 165 vav `Min_Air_Flow_Setpoint_Limit` | 14 | ERV-0005, FPB-0002, FPB-0004, FPB-0005, PMP-0001, PMP-0002, PMP-0005, VAV-0001, VAV-0004, VAV-0007 | a volume flow rate | `V` |
| 166 vav `Damper_Position_Sensor__Damper` | 2 | VAV-0005, VAV-0006 | carved out, below | none |

An upper-case letter gives a requirement and a same-valued synthetic delivery. Where the delivery
already has a quantity, as `P` (`Pressure`) on keys 37 and 94 and on keys 11 and 12, the delivery
changes with the requirement. A `PressureDifference` requirement against a `Pressure` delivery is
`wrong-quantity` in the exchange. A description edit moves no bundle byte: only the dictionary
digest, the requests and the answer bodies move. The exchange note's example of the CHW-0003 and
HW-0006 setpoints changes in the PR that closes them.

**Key 166 is carved out.** The fixture README leaves its quantity open because VAV-0005's
oscillation amplitude does not define the travel reference. VAV-0005's site controls
`zone-damper` and `fan-damper` exist to show the opposite: only when a site adds `stroke` does
the quantity become known. Citing `D` on the row would rewrite both controls so that they show
nothing. Its two uses stay `C-`; a change needs its own issue.

**Settled (decision 6).** The other 16 uses are closed in their own family PRs, as a commit of
their own under the same checklist. The pressure-difference letter they need for keys 37 and 94
comes from the second ahu PR. Closing them gives 16 more determinate uses and makes six of the
eight rules of [§2](#2-the-starting-point) eligible; VAV-0005 and VAV-0006 stay blocked by key
166.

## 8. Derived rows

**Checked.** OCO 0.1.0 defines `MaximumValue` as "Returns the greatest eligible input value, or no
value if none are eligible." "Eligible" is undefined there, and the
[decision on ontology #35](https://github.com/jscott3201/open-control-ontology/issues/35#issuecomment-7860528845)
reads it as membership of the declared population. A reviewer cannot confirm a row against a
definition that is being reworded. Ontology #35 also asks which of the nine other functions a host
can compute from points alone.

**Settled (decision 7).** Every row whose derivation names an `oco:` function stays provisional,
with the reason "awaits ontology #35". A family PR may still correct its other fields. The row
becomes confirmable after this chain:

1. Ontology #35 lands in an ontology release.
2. The Library advances its `oco` pin under its own issue. The new `brick-extension.nt` changes
   `oco_sha256`, so the equipment index and every request's `index_sha256` change. P-6 makes each
   dictionary's `namespaces` repeat the pinned ontology version, so a new version also rewrites
   every dictionary, and the `d` and `z` sources of every fault request move with it.
3. The Engine ships the index digest and both source hashes
   ([decision on #255](https://github.com/jscott3201/open-control-library/issues/255#issuecomment-7785349753)),
   so it needs a reviewed producer update. The Library then advances `ENGINE_PIN`, re-verifies and
   re-stamps, and re-pins all 161 requests by §5.8. The answer bodies stay byte-identical if the
   extension's subclass edges do not change.
4. A second pass of the family PRs confirms the derived rows whose evidence then holds.

A row with prose instead of a function (`function` null) is outside #35 and is checked now under
E-6.

## 9. The occupancy input

**Settled (decision 2).** AHU-0018 (unoccupied operation) and AHU-0026 read key 13. Their rules
expect the schedule a host evaluates: "true = scheduled occupied". Brick `Occupancy_Command`
"controls whether or not a device or controller is operating in Occupied mode", the building
system's effective occupied command, which already includes overrides. Bound that way, a command
stuck at occupied reads as occupied and AHU-0018 never trips. Key 13 stays provisional for that
reason, whatever its 223 part.

**Follow-up issue** (to be filed): find or define the class, or a host-provided input, for the
schedule a host evaluates. It covers:

- ahu and rtu `Occupancy_Command` (AHU-0018, AHU-0026, RTU-0006);
- sys and vav `Occupied_Mode_Status`, which map "TRUE while current time falls inside the occupied
  schedule" to Brick `Occupied_Mode_Status`, with no flag;
- the input list of ahu `Expected_Operating_Mode` (`oco:ExpectedOperatingMode`), which names
  `Occupancy_Command`;
- P-7's `Occupancy_Command` sentence and the lint pin of [§4](#4-the-evidence-checklist).

A new class renames the input and changes content ids, so it is that issue's change, not a family
PR's.

## 10. Engine follow-up

**Checked at Engine `7dc66d0a`.**

- Three Engine documents quote these counts, each dated by a Library commit:
  `docs/design/brick-binding.md` (367 uses, 182/162/23, 185 tentative, the selector and derivation
  counts, and the AHU-0031 table with three provisional inputs, at Library `5ce3e70e`),
  `docs/cxf-round-trip.md` (367 inputs, at Library `04a41c35`) and
  `docs/design/semantic-records.md` (182/162/23, at Library `ebeca1a8`). They stay true as dated
  records.
- `crates/oce-api/tests/semantic_dictionary.rs` copies three ahu rows (keys 14, 19 and 20, all
  `"provisional":true`) as "dictionary excerpts from library ebeca1a8", and
  `crates/leverage/oce-author/tests/semantic_seam.rs` carries the same three payloads. This note
  keeps all three provisional, so neither test becomes wrong. If a later pass confirms them, the
  excerpts stay true as dated copies, and an Engine issue should refresh or caption them.
- The `oce-bind` tests use their own synthetic subjects.
- A family PR owes the Engine nothing: no `ENGINE_PIN` advance and no Engine edit. The pinned
  `oce bind` already decides from the records, and the Library's qualification compares it with
  the cleared answers.
- After the second ahu PR the Engine's AHU-0031 table no longer describes the current Library.
  A follow-up Engine docs issue then labels the table and counts "at Library `5ce3e70e`" and
  points to the Library's fixture README for current counts. It is not owed per family.
- The derived rows owe the Engine a producer update for the new index digest
  ([§8](#8-derived-rows)), under its own issue.
- An `ENGINE_PIN` advance during this work is its own PR, before or after a family PR. It re-pins
  by the existing steps.

## 11. Worksheet: the ahu family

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

Every outcome below is the starting worksheet for the ahu PRs' reviewer, who clears it. No flag
was changed. Under the decisions of [§1](#1-what-is-settled) the 20 tentative rows (49 uses) fall
into three groups: 4 rows (25 uses) confirmed in the first ahu PR, 2 rows (5 uses) corrected and
confirmed in the second, and 14 rows (19 uses) that stay provisional.

<a id="111-confirmed-in-the-first-ahu-pr-5-rows-27-uses"></a>

### 11.1 Confirmed in the first ahu PR: 4 rows, 25 uses

Keys 3, 6 and 7 are confirmable as they stand. Key 22 is confirmable once its derivation comes
off, by decision 9.

**Corrected on 2026-12-19**, while the first ahu PR checked this worksheet again. The first version
confirmed key 15 as well, for 5 rows and 27 uses; it now stays provisional
([§11.3](#113-stays-provisional-14-rows-19-uses)). Its sentences on how the binder refuses a
heating demand point (key 6), a `Chilled_Water_Valve` (key 7) and an override flag on a part
(key 15) were wrong or incomplete against the
[exchange contract](binding-exchange.md#which-points-enter-the-search). The counts below follow.

**3 `Mixed_Air_Temperature_Sensor`.** 12 uses: AHU-0002, AHU-0003, AHU-0005, AHU-0006, AHU-0008,
AHU-0010, AHU-0012, AHU-0014, AHU-0015, AHU-0021, AHU-0028, AHU-0030.

- Class: Brick `Mixed_Air_Temperature_Sensor`, unqualified, a subclass of
  `Air_Temperature_Sensor`, defined as "Measures the temperature of mixed air", quantity
  `Temperature`.
- Quantity: the description, "Mixed air temperature (after OA and RA mix)", states an air
  temperature at a place. Cite `ThermodynamicTemperature`, as for the other air temperatures.
- 223: the artifact's `TemperatureSensor` shape requires an observed property of quantity kind
  `Temperature`, which the row has. The artifact has no mixed-air role (its role enumeration has
  21 members), so `aspects: []` is right. Where the artifact is silent, the A-9 model's
  `MultipleZoneAhu-ma-temp-sensor` tells mixed air by its observation location.
- Not found: nothing.

**6 `Valve_Position_Command__Heating_Valve`.** 5 uses: AHU-0007, AHU-0016, AHU-0025, AHU-0029,
AHU-0030.

- Class: Brick `Valve_Position_Command`, "Controls the position (the degree of openness) of a
  valve", quantity `Position`, whose applicable unit is `PERCENT`. Component Brick
  `Heating_Valve`, relation `part`.
- Quantity: "(0 = closed, 100 = full open)" states relative travel. Cite `D`, as for key 8.
- 223: the artifact's `g36:HotWaterValveOrShape1` requires an analog command
  `QuantifiableActuatableProperty` with aspect `Binary-Position` and `DimensionlessRatio`, which
  the row has.
- Rewritten notes: `Hot_Water_Valve` and `Preheat_Hot_Water_Valve` are subclasses of
  `Heating_Valve` in Brick 1.5.0. An AHU with both a preheat coil and a heating coil has two
  candidates, and the binder refuses as ambiguous. That refusal is safe. Brick `Heating_Command`
  is heating demand, a different point. Discovery never finds it: a site with no valve command has
  no candidate, `insufficient`. The command of another valve on the AHU, such as the
  cooling valve, is a candidate that fails the component test: `wrong-equipment`, `incompatible`.
  A demand point that the site proposes is `wrong-class`, `incompatible`.

**7 `Valve_Position_Command__Cooling_Valve`.** 7 uses: AHU-0013, AHU-0016, AHU-0017, AHU-0025,
AHU-0029, AHU-0034, AHU-0038.

- As key 6, with component Brick `Cooling_Valve` and the artifact's
  `g36:ChilledWaterValveOrShape1`.
- Rewritten notes: Brick 1.5.0's `Chilled_Water_Valve` is a subclass of `Water_Valve` and
  `HVAC_Valve`, not of `Cooling_Valve`. The command of a valve typed only `Chilled_Water_Valve` is
  a candidate, because the binder finds candidates by point class alone. The valve then fails the
  component test: `wrong-equipment`, `incompatible`, until the site also types it
  `Cooling_Valve`. That refusal is safe. Brick `Cooling_Command` is cooling demand, as for key 6.

**22 `Operating_Mode_Status`.** 1 use: AHU-0004.

- Class: Brick `Operating_Mode_Status`, "Indicates the current operating mode of a system, device
  or control loop". Integer; any stable encoding serves a transition count, and the description
  says so. `s223` is null.
- Derivation, by decision 9: the row carries a derivation today, with no inputs and the
  computation "Read the BAS mode/state enumeration directly or derive it per G36 Section 5.16.14".
  A host recipe must match the computation text exactly, and a derivation with no recipe is never
  determinate. The PR removes the derivation and keeps the G36 method in `notes` as a host option.
  The answer moves `T*` to `C+` and AHU-0004 becomes eligible.
- Tool and text changes it brings: the ahu entry leaves `NO_INPUTS` and `HOST` in
  `tools/lint/brick_inputs.py`, and SCHEMA's derivation counts change ("39 computed entries",
  "eight computed Brick entries", and the sentence naming the entries with no point inputs). The
  fcu row of the same name gets the same change in the fcu PR.

### 11.2 Corrected and confirmed in the second ahu PR: 2 rows, 5 uses

By decision 8 both rows carry a pressure difference. They move in a PR of their own because the
request letter, the synthetic delivery, the AHU-0031 worked baseline and its fan site controls move
with them.

**Corrected on 2026-12-19**, while the second ahu PR checked this worksheet again. Both outcomes
stand. The first version left out three facts about the 223 part: the gauge shape also needs a
reference location, its parent shape names another quantity kind, and the record has no field for
either the location or the difference. It also gave no evidence for what the reference is, and
none for the setpoint's quantity. All five are added below.

**11 `Supply_Air_Static_Pressure_Sensor`.** 2 uses: AHU-0001, AHU-0031.

- Class: Brick `Supply_Air_Static_Pressure_Sensor`, "The static pressure of air within supply
  regions of an HVAC system", quantities `Pressure` and `StaticPressure`.
  `Discharge_Air_Static_Pressure_Sensor` is its alias.
- Quantity: "Duct static pressure (measured in supply duct)" does not say absolute or difference.
  The pinned Modelica Buildings controller declares its measured duct static pressure input
  `dpDuc` with quantity `PressureDifference`. The Library's own rule agrees: AHU-0031 tests
  whether the pressure is above 95% of its setpoint. For two absolute pressures near 101 kPa that
  is true in almost any state, so the rule needs a pressure measured from the surroundings.
- Reference: the atmospheric pressure around the duct. In the same Modelica Buildings release,
  `Buildings.Examples.VAVReheat.BaseClasses.PartialHVAC` measures `dpDisSupFan` between the supply
  duct and the ambient conditions `amb`, and `Guideline36` in that package connects it to `dpDuc`.
- 223, by the ranking of E-7: the artifact's `PressureSensor` shape requires quantity kind
  `Pressure`. Its `GaugePressureSensor` shape, a pressure "relative to atmospheric pressure",
  requires quantity kind `GaugePressure` and `qudt:isDeltaQuantity` true. The A-9 model's
  `MultipleZoneAhu-supply-duct-static-pressure` asserts plain `Pressure`. The first draft let that
  instance decide. By the ranking it does not: the artifact's gauge shape matches the G36
  quantity. QUDT 3.3.0 defines `GaugePressure` with `PA` applicable.
- 223, the reference: the artifact's `Sensor` shape requires `hasReferenceLocation` as soon as the
  observed property has `qudt:isDeltaQuantity` true. The A-9 model's duct static pressure has
  neither. A Library `s223` record has no field for either one, so the row's `pattern` states both.
- 223, the parent shape: `GaugePressureSensor` is a subclass of `PressureSensor`, whose text asks
  for quantity kind `Pressure`, and a property has exactly one quantity kind. The two texts cannot
  both be met. The row takes the narrower shape and its kind, which decision 8 chose; in QUDT
  `GaugePressure` is a narrower kind of `Pressure`. The artifact states both kinds with `sh:value`,
  which is not a SHACL constraint, so a validator reports neither.
- What changes: the description names the pressure difference and its reference; `s223`
  follows the gauge shape; request `11ap` becomes `11aX`, with `X` the pressure-difference letter.
  That letter changes the synthetic delivery from `Pressure` to `PressureDifference`, not only the
  letter case. The AHU-0031 request, its 14 fan site controls and their hand answers change, and
  so do the site-control totals in `TOTALS`.

**12 `Supply_Air_Static_Pressure_Setpoint`.** 3 uses: AHU-0001, AHU-0024, AHU-0031.

- Class: Brick `Supply_Air_Static_Pressure_Setpoint`, "Sets static pressure of supply air",
  quantity `StaticPressure`. `Discharge_Air_Static_Pressure_Setpoint` is its alias. The
  alternative `Duct_Air_Static_Pressure_Setpoint` has no definition in Brick 1.5.0, so the
  defined class is the better-evidenced choice.
- 223: the artifact has no shape for a pressure setpoint. It infers `Aspect-Setpoint` for a
  property that `hasSetpoint` refers to, as for the confirmed supply air temperature setpoint.
  The setpoint takes the quantity kind of key 11, and the A-9 instance ranks below that.
- Quantity: as key 11, because the two are compared. In the pinned Modelica Buildings release the
  G36 `SupplyFan` block, which resets this setpoint, declares its initial, minimum and maximum
  setpoints with quantity `PressureDifference`.
- What changes: as key 11. The reference is that of key 11, and the description says so.

### 11.3 Stays provisional: 14 rows, 19 uses

| Key and row | Uses | Reason |
| --- | --- | --- |
| 10 `Speed_Sensor__Supply_Fan` | AHU-0001 | Brick 1.5.0's `Speed` quantity lists 25 applicable units and not `PERCENT`, the row's unit. Neither Brick nor OCO has a class for speed as a fraction. A unit or class change is outside a family PR. The description does not say what the percentage is of. |
| 13 `Occupancy_Command` | AHU-0018, AHU-0026 | Decision 2: the rules expect the host-evaluated schedule, not the effective occupied command ([§9](#9-the-occupancy-input)). |
| 14 `Max_Zone_Damper_Position` | AHU-0031 | `oco:MaximumValue`, an aggregate under ontology #35 ([§8](#8-derived-rows)). |
| 15 `Overridden_Status` | AHU-0018, AHU-0027 | One row serves two meanings, so E-1 fails for at least one rule ([#309](https://github.com/jscott3201/open-control-library/issues/309)). AHU-0018 takes the flag as one exception for the whole air handler. AHU-0027 needs one flag for each monitored point, and its card says a combined flag for the unit cannot be commissioned. Both cards wait for a role split that GitHub #123 closed without. Decision 3 needs a Brick side with no open question, so the null 223 part does not apply. The artifact has no override term; `nrel-example.ttl` declares its own override enumeration outside the pinned vocabulary; the row's pattern, `Binary-Logical` with `Aspect-OperatingMode`, is assembled from artifact terms and attested nowhere. It stays in `s223` unchanged. A flag kept on a part of the AHU is a candidate that fails the owner test: `wrong-scope`, `incompatible`. Two or more flags on the AHU itself are ambiguous. |
| 16 `Position_Command__subject` | AHU-0020 | A role template meant to bind each device's own `Damper_Position_Command` or `Valve_Position_Command`. The binder matches exact point classes and never traverses point subclasses, so a point typed only with the subclass has no candidate, or is `wrong-class` when proposed. Needs a design decision in its own issue. |
| 17 `Position_Sensor__subject` | AHU-0020 | As key 16, for the feedback. |
| 18 `Zone_Reheat_Fraction` | AHU-0019, AHU-0035 | `oco:FractionAboveThreshold`, an aggregate under ontology #35. |
| 19 `SoftwareSignal__local_day` | AHU-0023, AHU-0024 | Its own evidence is complete: OCO `SoftwareSignal`, one prose method with `inputs: []`, Integer, `s223` null. It is held for its role partner, key 20, so the pair's answers are re-frozen once. |
| 20 `SoftwareSignal__sample_ok` | AHU-0023, AHU-0024 | Its fallback reads "measured speed above 20%" from `Speed_Sensor`, the class and unit of key 10. Held with key 10. |
| 21 `Expected_Operating_Mode` | AHU-0029 | `oco:ExpectedOperatingMode`, one of the nine functions ontology #35 still has to classify; its inputs name `Occupancy_Command` ([§9](#9-the-occupancy-input)). The codes 1, 2 and 4 are Guideline 36 state numbers ([#206](https://github.com/jscott3201/open-control-library/issues/206)) with no enumeration identity in the claims. |
| 23 `Zone_Damper_Open_Fraction` | AHU-0035 | `oco:FractionAboveThreshold`, under ontology #35. Corrections in the ahu PR: the flag set to `true` ([§6](#6-the-required-flag)); `s223.aspects` holds `derived`, which is not an artifact term, so `s223` becomes null, as on keys 14 and 18. |
| 24 `Zone_Damper_Command_Top_Half_Average` | AHU-0036 | `oco:TopHalfAverage`, under ontology #35, which also leaves an odd member count open. Same corrections. |
| 25 `Zone_Damper_Command_Bottom_Half_Average` | AHU-0036 | `oco:BottomHalfAverage`, as key 24. |
| 26 `Cooling_Coil_Valve_Command_Baseline` | AHU-0038 | `oco:SiteFittedBaseline`, one of the nine functions ontology #35 still has to classify. Same corrections. |

### 11.4 Effect on the answers

**Projected** by arithmetic on the frozen answers file. These are not cleared answers, and they
assume each confirmed use becomes determinate. The family PR's cleared answers are the evidence.

| Step | Uses that change form | Determinate | Eligible plans |
| --- | --- | ---: | ---: |
| Today | | 164 | 22 |
| First ahu PR: keys 3, 6, 7 and 22 confirmed | 24 `T?` and 1 `T*` to `C+`; 4 `U*` to `T*` | 189 | 41 |
| Second ahu PR: keys 11 and 12 | 5 `T?` to `C+` | 194 | 41 |
| Decision 6: 16 `C-` uses, in their family PRs | 16 `C-` to `C+` | 210 | 47 |

The four `U*` uses are keys 23 to 26, which stay tentative after their corrections
([§11.3](#113-stays-provisional-14-rows-19-uses)). The review's 213/49 closed all 18 `C-` uses;
key 166 is now carved out, and with it VAV-0005 and VAV-0006.

The site-control totals also move with keys 11 and 12. The first version did not project them. The
14 fan site controls on AHU-0031 each copy both rows, and no control changes a fact about either
point, so 28 of the 74 decisions move from insufficient to determinate: 11 and 54 become 39 and 26.
The 7 incompatible and 2 ambiguous decisions and the 2 eligible plans stay. Every fan control still
has key 14, so none becomes eligible.

The 19 ahu rules the first PR makes eligible: AHU-0002, AHU-0003, AHU-0004, AHU-0005, AHU-0006,
AHU-0007, AHU-0008, AHU-0010, AHU-0012, AHU-0013, AHU-0014, AHU-0015, AHU-0016, AHU-0017,
AHU-0021, AHU-0025, AHU-0028, AHU-0030 and AHU-0034. The second makes none: AHU-0001 keeps key 10,
AHU-0024 keeps keys 19 and 20, and AHU-0031 keeps key 14. AHU-0018 keeps keys 13 and 15, AHU-0026
keeps key 13 and AHU-0027 keeps key 15. The six rules decision 6 makes eligible are ERV-0005,
FPB-0002, PMP-0001, PMP-0005, VAV-0001 and VAV-0004.

### 11.5 Found outside ahu

- pmp `Water_Flow_Sensor` is confirmed, and its `s223.medium` is `Water`. The artifact defines
  `Fluid-Water` and no `Water`. The pmp PR corrects it.
- Twelve `s223` terms on ten rows are not in the artifact: `derived` on five rows (keys 23 to 26
  and vav `Median_Neighbor_Zone_Air_Temperature`), `aggregate-max` on sys
  `Max_Cooling_Valve_Commanded_Position` and `Max_Heating_Valve_Commanded_Position`, `Water` on
  the two pmp water rows, `differential` on pmp `Water_Differential_Pressure_Sensor`, `Air` on the
  vav median row, and `Binary-OccupiedUnoccupied` on zone `Occupancy_Sensor`.
- A lint that checks each `s223` term against the artifact would catch these. The gate does not
  fetch the artifact today, and rule 8 puts a new fetched source under its own issue, so the lint
  is a follow-up issue.

## 12. Order of work

1. The first ahu PR: commit 0 (the re-pin shape), the required flag with its allowlist, keys 3,
   6 and 7, key 22 with its derivation removed (decision 9), and the corrections of keys 23 to 26.
2. The second ahu PR (decision 8): keys 11 and 12, the pressure-difference letter, the AHU-0031
   worked baseline and its site controls.
3. vav with zone, chw, hw, rtu, then the rest, as #287 orders them. Each sets its flags, shrinks
   the allowlist and closes its own `C-` rows in a commit of their own (decision 6). The fcu PR
   removes the derivation from its `Operating_Mode_Status` row (decision 9).
4. Follow-up issues, to be filed:
   - the occupancy input ([§9](#9-the-occupancy-input));
   - the two meanings of the override flag (key 15),
     [#309](https://github.com/jscott3201/open-control-library/issues/309);
   - a fan speed fraction class, or a ruling on `Speed_Sensor` in percent (key 10);
   - role templates and exact point classes (keys 16 and 17);
   - key 166's travel reference and the VAV-0005 controls ([§7](#7-confirmed-uses-without-a-cited-quantity));
   - the `s223` term lint ([§11.5](#115-found-outside-ahu));
   - the chain of [§8](#8-derived-rows) for the derived rows;
   - after the second ahu PR, the Engine docs issue of [§10](#10-engine-follow-up).

## 13. Decisions

Every question this note raised is settled ([§1](#1-what-is-settled)). None is open.

| Decision | Question in the drafts | Outcome | Where |
| --- | --- | --- | --- |
| 1 | D1, authority to re-freeze | Note approval authorises each family PR; an independent reviewer clears the worksheet and hand answers first | [§5.3](#53-the-review-gate) |
| 2 | Occupancy input of AHU-0018 and AHU-0026 | The host-evaluated schedule; key 13 stays provisional | [§9](#9-the-occupancy-input) |
| 3 | D4, a 223 pattern Open223 does not attest | A null 223 part when the Brick side is clean | [§4](#4-the-evidence-checklist) |
| 4 | D3, the flag optional under P-2 | Required, inside the ahu PR, with a shrinking allowlist | [§6](#6-the-required-flag) |
| 5 | Unit edits | None in a family PR | [§4](#4-the-evidence-checklist) |
| 6 | D5, confirmed uses without a cited quantity | In their family PRs, a commit of their own; key 166 to its own issue | [§7](#7-confirmed-uses-without-a-cited-quantity) |
| 7 | D6, derived rows | Wait for the ontology, Library pin, Engine update and Engine pin chain | [§8](#8-derived-rows) |
| 8 | D7, keys 11 and 12 | A pressure difference, after the gauge-pressure shape, in a second ahu PR | [§11.2](#112-corrected-and-confirmed-in-the-second-ahu-pr-2-rows-5-uses) |
| 9 | D8, a direct reading with a derivation | No derivation; key 22 and the fcu row of the same name | [§11.1](#111-confirmed-in-the-first-ahu-pr-5-rows-27-uses) |
| - | The evidence record | A fixed sentence in `notes`; the worksheet on #287 and in the PR | [§4](#4-the-evidence-checklist) |

## 14. Not verified

- No re-freeze was rehearsed: no hand answer was written and no binder was run on one. The counts
  in [§11.4](#114-effect-on-the-answers) are arithmetic on the frozen answers file, and they assume
  each confirmed use becomes determinate.
- The re-pin shape of §5.8 and the allowlist of §6 are designs, not code.
- The Open223 reference models are cited at their head on 2026-12-18. The Library pins no commit
  of them.
- The Brick SHACL shapes were not run. Unit applicability was read from `qudt:applicableUnit`.
- Rows outside ahu were reviewed only for the term scan of [§11.5](#115-found-outside-ahu), the
  descriptions of the 18 `C-` uses and the occupancy rows of §9.
- That a flag change leaves every receipt byte-identical rests on the #254 evidence for added
  records. Each family PR's gate run shows it again.

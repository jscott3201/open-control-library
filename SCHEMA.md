# open-control-library bundle contract

This file is the normative contract for every file format in this repository. A statement it makes
about a file is a requirement on that file. Where a tool enforces a requirement, the tool is named
beside it; where no tool does yet, that is said beside it.

**Conversion at L3 (#108).** All 137 registered faults shipped `verified` at engine `v0.8.0`.
At L3 completion, their receipts covered 1,835 passing scenarios and showed that every mutant
was caught. The receipts for the two G36 reference routines covered another 21 passing
scenarios and their mutants at that milestone. Both routines retain `reference` status.
No registered bundle uses the inherited format. The coverage check accounts for every registered
directory exactly once.

The library holds **bundles**. A bundle is one directory that holds one piece of control logic, the
scenarios that pin its behaviour, deliberately broken copies of the logic that those scenarios must
reject, the engine's record of running all of it, and a card that tells a person what the logic is
for. Three things are true of every converted bundle:

- The source of truth for its logic is the **authoring text form**, `graph.oce`, written by a
  person or an agent.
- Its CXF document, `graph.cxf.jsonld`, is emitted from that text by the pinned `oce` tool and is
  never edited by hand. CXF is the exchange format of the Control Description Language (OBC §8;
  ANSI/ASHRAE Standard 231-2026 §6).
- It is **verified** when the pinned `oce` tool has replayed its vectors and every scenario passed,
  and has replayed them against each of its mutants and every mutant failed.

The **pinned `oce` tool** is the `oce` binary of the
[Open Control Engine](https://github.com/jscott3201/open-control-engine), built from the one engine
commit that `ENGINE_PIN` names. Code that loads, replays, compiles or authors a control graph
belongs to the engine. The library checks its own contracts in Python.

## How to read this contract

**Revision rule.** Every format and schema this repository defines is at revision 1 and stays at
revision 1 until release 1.0.0. A format changes in place: the pull request that changes it edits
this file and rewrites every file of that format in the same change. No reader of an earlier
shape is added. The point resolver requires the single dictionary shape.

**The check column.** Rules are numbered and each carries its check:

| Check entry | Meaning |
|---|---|
| a script or tool name | The gate runs the check. `tools/lint/fault_bundle.py` and `tools/lint/routine_bundle.py` check the library contract, and `tools/lint/verification_coverage.py` runs pinned `oce`, as `tools/lint/witnesses.py --oce` does for the [witnesses](#witnesses). |
| `not yet checked (L<n>)` | No tool enforces the rule yet. The library-track step named adds the check, and what follows the colon is the check it adds. L2 is issue #107 (five bundles), L3 is #108 (every bundle), L4 is #109 (the library's own lints), L5 is #110 (the index). Until that step merges, the rule is also not yet true of every file in the tree: the corpus is brought to this contract once, in L2 and L3. |
| `reader` | No tool can enforce the rule. A reviewer does. |

**The bundle lint** reads front matter, JSON and file names. It reads the graph boundary from
emitted CXF, held byte-equal to a fresh emit, and matches the `derived_from` line and
declaration suffixes of canonical text. It does not evaluate blocks. A check under this contract applies to converted bundles;
a `reader` rule applies wherever the files it speaks of exist.

A check that names an `oce` command gives the command and, where the engine refuses with a code,
the code. The codes are the engine's and are stable; its messages are not.

**Engine documents this contract cites.** The engine defines these formats and this contract does
not restate them. Each is a path in the engine repository, and the copy that binds a bundle is the
one at the commit in `ENGINE_PIN` (see [Open dependencies](#open-dependencies) for what that commit
holds today).

| Engine document | What it defines for a bundle |
|---|---|
| `docs/design/authoring-layer.md` | The authoring model, the text form's grammar and canonical printer, the validator's finding codes, the emitter, and `oce fmt`, `oce validate` and `oce emit`. |
| `docs/design/vectors.md` | The one vector format `oce/vectors/v1`, how a set is bound to a graph and replayed, the receipt `oce/receipt/v1`, mutant mode, every refusal code, and `oce verify`. |
| `docs/design/content-id.md` | The canonical content id, `oce:canon1:`, and exactly what it covers. |
| `docs/design/commissioning.md` | The named tolerances (`atoly`, `rtoly`, `ltoly`, `atolx`, `rtolx`, `ltolx`). |
| `docs/design/vocabulary.md` | The block vocabulary that `oce catalog` prints: what each class, port and parameter means. |
| `docs/cdl-coverage.md` | The standard's name, the citation convention used here, the block classes the engine executes, and the rule that port names are the engine's. |
| `crates/leverage/oce-cli/README.md` | Every `oce` command, its output and the exit rule: 0 yes, 1 no, 2 error. |

**Citations.** The Control Description Language is published as ANSI/ASHRAE Standard 231-2026.
A section of the OpenBuildingControl specification is written "OBC §N", and a clause of the
standard is written beside it where the engine's documents name one.

## Identifiers

Every identifier is at revision 1.

| Identifier | Where it is written |
|---|---|
| `ocl/card/v1` | `card.md` front matter, in every bundle |
| `ocl/points/v1` | `points/<family>.points.json` |
| `oce/registry/v1` | `registry.json` |
| `ocl/retired-ids/v1` | `retired-ids.json` |
| `ocl/clusters/v1` | `clusters/clusters.json` |
| `ocl/parameter-limits/v1` | `evidence/parameter-limits.json` |
| `ocl/generated-routine-registry/v1` | `routines/generated-registry.json` |
| `ocl/routine-class-manifest/v1` | `class-manifest.json` in a routine bundle |
| `ocl/routine-interface/v1` | `interface.json` in a routine bundle |
| `ocl/routine-specialization/v1` | `specialization.json` in a routine bundle |
| `ocl/routine-semantic-profile/v1` | semantic profile fixtures |
| `ocl/routine-derivation-manifest/v1` | derivation manifest fixtures |
| `ocl/ontology-pins/v1` | `routines/ontology/ontology-pins.json` |
| `ocl/g36-source-inventory/v1` | `routines/g36/source-inventory.json` |
| `ocl/g36-scope/v1` | `routines/g36/scope.json` |
| `ocl/g36-coverage/v1` | `routines/g36/coverage.json` |
| `ocl/fault-case/v1` | `<id>.case.json`, a test day of the fault rule lab |
| `ocl/case-labels/v1` | `<id>.labels.json`, the answers to that day |

The engine defines three more that appear in a bundle, and this repository never defines a second
form of any of them: `oce/vectors/v1` (`vectors.json`), `oce/receipt/v1` (`receipt.json`) and the
content id tag `oce:canon1:`.

The offline dataset harness defines its result in `tools/dataset_harness/result.schema.json`.
Its `pinned` verifier mode records the gate build's source revision and binary digest.
An `explicit-untrusted` producer supplies no engine revision; `not-run` means no evaluable segment.

The [fault rule lab](https://github.com/jscott3201/open-control-library/blob/development/docs/design/fault-lab-cases-labels-and-scores.md)
defines its case and label files. Their shapes are `fault-case.schema.json` and `case-labels.schema.json` in
`tools/fault_lab/`, and `tools/fault_lab/reader.py` enforces them, with the rules between fields and
between the two files. `tools/fault_lab/examples/` holds the worked cases of that note. They hold no
source data. Every digest of a plant or a source file in them is made up, as 64 zeros, and so is the
date of the recorded case.

Both bundle lints require `ocl/card/v1`. For formats still awaiting conversion, use the
identifier the lint accepts today. Some routine files still carry `cxf-library/` in place of
`ocl/`, and the routine interface and coverage manifest are above revision 1.

| # | Rule | Check |
|---|---|---|
| N-1 | An identifier in the table above is spelled exactly as the table spells it, in every file that carries one. | not yet checked (L3): each lint compares the `schema` value of the files it reads |
| N-2 | No tracked data file carries an identifier of this family with a revision other than 1. | not yet checked (L3): a tracked-file pattern in the lint step |
| N-3 | The six JSON Schema resources under `routines/schemas/` have the `$id` values listed under [Routine class contracts](#routine-class-contracts), each ending in `-v1.json`. | not yet checked (L3): `tools/lint/routine_schemas.py` |

## Layout

```
open-control-library/
├── SCHEMA.md                         # this contract
├── ENGINE_PIN                        # the one engine commit the oce tool is built from
├── Cargo.toml, build.rs, src/        # the data package: the fault bundles for a Cargo host
├── registry.json                     # one generated row per fault or routine bundle
├── retired-ids.json                  # fault ids no longer in use, and the rules that replace them
├── faults/<family>/README.md         # chapter index for one equipment family
├── faults/<family>/<ID>/             # one bundle of kind fault
├── evidence/<ID>/witnesses/          # a fault rule's witnesses and the mutants they kill
├── evidence/witness-deferrals.json   # rules whose witnesses an issue owes
├── evidence/parameter-limits.json    # a scenario per rule whose card states a `min`
├── routines/generated-registry.json  # deployment inventory, empty
├── routines/g36/<directory>/         # one bundle of kind routine
├── routines/g36/                     # source pins, source inventory, scope, coverage
├── routines/schemas/                 # six JSON Schema resources for routine class contracts
├── routines/ontology/                # ontology pin record, Brick extension, local vocabulary, SHACL shapes
├── points/<family>.points.json       # point dictionary per equipment family
├── playbooks/<slug>.md               # remediation playbooks
└── clusters/clusters.json            # fault clusters
```

Equipment family keys are `ahu`, `vav`, `fpb`, `rtu`, `hp`, `fcu`, `chw`, `hw`, `hx`, `erv`, `pmp`,
`vfd`, `sys` and `tower`. Each has a fault directory and a point dictionary. `zone` is a dictionary
key with no fault directory.

## A bundle

### Files

A converted bundle directory holds these files and no others.

```
<bundle>/
├── card.md                     # authored; its verified block is copied from receipt.json
├── graph.oce                   # authored logic with derived boundary records
├── graph.cxf.jsonld            # generated from graph.oce
├── vectors.json                # authored: scenarios and expected outputs
├── mutants/<name>.oce          # authored: the logic with one deliberate mistake
├── mutants/<name>.cxf.jsonld   # generated from mutants/<name>.oce
├── receipt.json                # generated: the engine's record of the run
└── diagram.svg                 # authored: the block graph, drawn
```

| File | Origin | How it is made | What checks it | What a reader may rely on |
|---|---|---|---|---|
| `card.md` | Authored. Its `verified` block is generated. | A person writes it. The `verified` block is copied field for field from `receipt.json`. | The card rules (C). The stamp: V-5 and V-6. | The engine does not read the card. Fault output names and descriptions travel as boundary evidence, not executable logic. |
| `graph.oce` | Authored logic; derived `@record` suffixes. | Written in the engine's text form. `oce fmt --write graph.oce` makes it canonical. | G-1, G-2, G-9 and G-11. | Every other form of the logic in the bundle is derived from it. |
| `graph.cxf.jsonld` | Generated. | `oce emit graph.oce --namespace urn:open-control-library:bundle: -o graph.cxf.jsonld` | Byte equality with a fresh emit (G-3). `oce id` of it equals the stamp (V-6). | It is the document a host loads, and it loads with no warning on the pinned engine. Its bytes are reproducible at `ENGINE_PIN`. They change when the pin moves to another engine version, because the document names the tool version that wrote it; the content id does not change for that reason. |
| `vectors.json` | Authored. | Written in `oce/vectors/v1`. | `oce verify` reads it strictly and refuses anything the format does not define (T rules). | The scenarios, and the outputs the logic must produce in them, compared exactly. |
| `mutants/<name>.oce` | Authored. | Written as `graph.oce` is, with one mistake put in on purpose. | `oce fmt --check`, `oce validate` (M-2). | What mistake the vectors are known to catch. |
| `mutants/<name>.cxf.jsonld` | Generated. | `oce emit mutants/<name>.oce --namespace urn:open-control-library:bundle: -o mutants/<name>.cxf.jsonld` | Byte equality with a fresh emit (M-3). `oce verify` validates it as a mutant (M-5). | It is the document the engine ran as the mutant; `receipt.json` holds its digest. |
| `receipt.json` | Generated. | `oce verify vectors.json --subject graph.cxf.jsonld --require-mutants-caught --out <directory>` writes `<directory>/receipt.json`. | Byte equality with a fresh run (V-4). Its content: V-5. | The engine's own record: which graph, which vectors, which engine version, every scenario's result, every mutant's result. |
| `diagram.svg` | Authored. | Drawn by hand. | `tools/lint/svg_fitment.py`; the card links it (D rules). | A picture for a person. No tool compares it with the graph. |

A bundle of kind `routine` also holds the files under [Routine bundles](#routine-bundles).

The table states what each file is made from. `.agents/gate.sh` is the runnable gate.

### Kinds

| `kind` | What the bundle is | Where it lives | Bundle id |
|---|---|---|---|
| `fault` | A fault detection rule: canonical points in, Boolean fault outputs out. | `faults/<family>/<ID>/` | `{FAMILY}-{NNNN}`: the family key in upper case, a hyphen, four digits |
| `routine` | A reference part of a control sequence. It is not a deployable controller. | The directory its row in `registry.json` names, under `routines/g36/` | `G36-05-(01..22)-<UPPERCASE-HYPHENATED-SLUG>` |
| `sequence` | A complete control sequence for one piece of equipment. | No bundle of this kind exists. Its directory and id grammar are fixed, in this file, by the pull request that adds the first one. | not defined |

A sequence, a routine or a fault lives in this library and never in the engine repository, which
keeps only a minimal conformance corpus.

| # | Rule | Check |
|---|---|---|
| B-1 | A bundle directory holds exactly the files of [Files](#files), plus, for kind `routine`, the files of [Routine bundles](#routine-bundles). A file this contract does not name is refused. | the bundle lint, on converted bundles |
| B-2 | A bundle with no mutant does not meet [the bar](#the-bar): its status is `draft`, it has no `receipt.json`, and its card has no `verified` block. A bundle of any other status holds every file of [Files](#files) and at least one mutant. Kind `routine` has no `draft` status, so a routine bundle always holds a mutant. | the bundle lint |
| B-3 | The card's `kind` is the kind its location gives: `fault` under `faults/`, `routine` under `routines/`. | the bundle lint |
| B-4 | No bundle holds a `reference/` directory. The name is reserved for file-backed reference series, which the vector format does not have. | B-1 refuses it |
| B-5 | Each bundle has exactly one row in `registry.json` and each row names one bundle. | `tools/lint/registry.py` (faults); `tools/routines/reference.py` and `tools/lint/routine_schemas.py` (routines) |
| B-6 | No bundle of kind `sequence` exists. | the two registry kinds and B-3; absence of any other kind outside registered locations is `reader` |
| B-7 | A `draft` bundle holds `card.md`, `graph.oce`, `graph.cxf.jsonld`, `vectors.json` and `diagram.svg`. It may hold mutants, listed as T-5 requires, that are not all caught yet. It holds no `receipt.json`. V-1, V-2 and the T rules apply to it, and `oce verify vectors.json --subject graph.cxf.jsonld`, without `--require-mutants-caught`, exits 0 on it: a draft's scenarios pass on its own graph. | the bundle lint for the files; X-1 for the commands |

## Identity

A bundle has four identities. Each answers a different question, and none stands in for another.

| Identity | Question it answers | Who mints it | Where it is written |
|---|---|---|---|
| Bundle id | Which rule or routine is this? | The author, once. | The card's `id`, the folder name of a fault, the registry row. |
| Content id | Which graph, exactly? | The engine: `oce id graph.cxf.jsonld`. | The stamp and `receipt.json`. |
| Vector set id (`spec_id`) | Which vectors, and which mutants were listed? | The engine, over the canonical form of `vectors.json`. | The stamp and `receipt.json`. |
| Receipt id | Which run? | The engine, over the receipt. | `receipt.json`. |

### The bundle id

A fault id is `{FAMILY}-{NNNN}`, numbered from `0001` within its family in the order the rules were
authored. The number carries no meaning; provenance is in the card's `source` list. A routine id
names a parameterized engineering class and is independent of source paths, revisions, fixed
parameter values, ordering and hashes.

A planned bundle that a family chapter or a card already names may hold a reserved id. A reserved
id appears in prose and in index tables marked planned, never in a registry, and the next bundle
authored in that family takes the next free number after any reservation.

### The sequence name and the namespace

The text form opens with `sequence <name>`. The name is the bundle id in lower case with every
hyphen written as an underscore: `ahu_0016` for `AHU-0016`, `g36_05_03_zone_state` for
`G36-05-03-ZONE-STATE`. A mutant has the same sequence name as its bundle.

Every bundle is emitted under one namespace, `urn:open-control-library:bundle:`. The engine writes
each instance as `{namespace}{sequence}.{local}`, so the boundary input `Valve_Position_Command__Heating_Valve` of `AHU-0016`
is `urn:open-control-library:bundle:ahu_0016.Valve_Position_Command__Heating_Valve`, and that is the name a host binds.

### The content id

The content id is the engine's `oce:canon1:` id: the tag and 64 lower-case hexadecimal digits.
`docs/design/content-id.md` defines it. What a reader of this library needs from that note:

- **It covers** the loaded graph: every block's name, class, class signature and bound parameter
  values, bit for bit; every connection; every boundary input and output with its name, type,
  `quantity`, `unit` and `displayUnit`; and each input's effective acceptance domain. An explicit binding to a
  class default hashes differently from omitting it; output ranges do not affect the id.
- **The sequence name is inside every name it hashes.** Renaming a bundle therefore changes its
  content id.
- **It does not cover** the namespace, the order in which the text form lists things, comments,
  the `derived_from` statement, semantic records, the card, the vectors, the mutants or the diagram.
- **It is not an engine identity.** The same content id on two engine versions does not promise
  the same behaviour, which is why the stamp carries the engine version beside it. A new engine
  build that changes the signature of a class the graph uses changes the content id with no edit
  in this repository.

A content id that changes is a rule change. Name the bundle id in a new `**Breaking (identity):**`
fragment (`changelog.d/README.md`, "Content IDs") and include a migration fragment. For bulk
changes, split the ids by equipment family across fragments. When the cause is an `ENGINE_PIN`
advance and not an edit, one entry can cover them all. `tools/lint/content_id_moves.py` checks that
every id that moved or was removed is named. That the move is right is `reader`.

### The stamp

The stamp is the `verified` block of the card. It states which graph was verified, against which
vectors, by which engine version, and how many mutants the vectors caught. Every field is copied
from `receipt.json`, and the names of the receipt fields are those of `docs/design/vectors.md`,
"The receipt". `python3 tools/update_digests.py --write` emits every graph and mutant, verifies
every bundle, writes the receipts, copies the stamps and brings every digest below up to date. It
stops when it would write another content id than the last commit states (or, where that states
none, the merge base with `origin/development`), unless an option names the bundle.

```yaml
verified:
  content_id: "oce:canon1:<64 hex digits>"
  engine_version: "0.14.0"
  spec_id: "spec:fnv1a128:<32 hex digits>"
  mutants: { caught: 2, total: 2 }
```

| Stamp field | Field in the pinned engine's receipt |
|---|---|
| `content_id` | header `content_id`; also printed by `oce id graph.cxf.jsonld` |
| `engine_version` | header `engine_version` |
| `spec_id` | header `spec_id` |
| `mutants.caught`, `mutants.total` | `body.mutants.caught`, `body.mutants.total` |

The stamp carries no date and no engine commit. The date of a run is not part of what was
verified, and a stamp that held one could not be reproduced. `engine_version` is the engine's
release version and, in the engine's own words, not a build identity: the build is the commit in
`ENGINE_PIN` at the same commit of this repository, and the gate regenerates every receipt with
the tool built from it (V-4).

| # | Rule | Check |
|---|---|---|
| I-1 | A fault id matches `{FAMILY}-{NNNN}`, equals its folder name and its card's `id`, its family is the directory the folder is in, and the numbers of a family, those of its rules and those of its [retired ids](#retired-ids) together, are contiguous from `0001`. | `tools/lint/registry.py` checks the format, the folder name, the card's `id`, the contiguous numbers across live and retired ids, and that the registry row's `equipment` is the id's prefix in lower case. It also checks the family directory. |
| I-2 | A routine id matches the routine grammar of [Kinds](#kinds), is unique, and equals its card's `id`. | `tools/routines/reference.py` |
| I-3 | A bundle id is never reused, and a bundle is not renamed without an issue that says so. A fault id that leaves the library gets an entry in `retired-ids.json` in the same pull request. Every fault id in a release's content id table is live or retired. A retired id is never live again, each entry names at least one live rule of its own family as a successor, and no card relation names a retired id. | `tools/lint/registry.py` for the list; reader for the issue |
| I-4 | The `sequence` statement of `graph.oce` names the bundle id in lower case with hyphens as underscores. | the bundle lint reads the root `@id` of `graph.cxf.jsonld`, which is the namespace followed by that name |
| I-5 | `graph.cxf.jsonld` and every mutant's CXF are emitted under `urn:open-control-library:bundle:`. | G-3 and M-3 emit with that namespace and compare bytes |
| I-6 | Each authored name is at most 128 bytes. Each qualified identity, including namespace, root prefix, sequence, separators, local name and any port or parameter suffix, is at most 512 bytes. | `oce validate` and `oce emit` with the bundle namespace, `invalid-name` |

## The verified bar

### What verified claims

A bundle is verified when its card carries a stamp and the gate reproduces that stamp from the
bundle's own files. The claim is exactly this:

1. `graph.cxf.jsonld` is, byte for byte, what the pinned `oce` tool emits from `graph.oce`.
2. Loaded by the engine at `ENGINE_PIN`, that document has the content id in the stamp.
3. On that engine, every scenario in `vectors.json` passed: at every tick inside every window, the
   output named had exactly the value written. A Boolean and an Integer are compared for equality
   and a Real is compared bit for bit. In Checked execution, the default on a host, the engine
   accepted every frame of the same scenarios.
4. On that engine, each mutant under `mutants/` loaded, had the same inputs and outputs as the
   graph, and failed at least one scenario.
5. `receipt.json` is, byte for byte, the receipt the pinned tool writes for that run, and the stamp
   repeats its fields.

### What verified does not claim

- **It is not deployment qualification.** A verified bundle has not been commissioned, bound to a
  building's points, or run against a live controller. A routine's status stays `reference` and
  `routines/generated-registry.json` stays empty whether or not the routine is verified.
- **It is not a conformance claim to ANSI/ASHRAE Standard 231-2026.** The engine claims no
  conformance to the standard (`docs/cdl-coverage.md`), and this library adds none.
- **It is not a conformance claim to ASHRAE Guideline 36.** A card's `g36` and `standard` fields
  cite the clause an author read. No tool compares the graph with the guideline.
- **It does not say the logic is right.** It says the logic does what its vectors say, and that
  the vectors reject the mutants listed. Whether those are the mistakes worth listing is a
  reviewer's judgement, and a mistake that no scenario and no mutant exercises is not found.
- **It does not cover the host.** Data quality, operating-state gating, suppression, unit
  conversion and point binding are the host's, declared on the card and enforced by no tool here.
- **It holds for one engine version.** The stamp names it. Another version is another claim, made
  by advancing `ENGINE_PIN` and regenerating every stamp.
- **It is not field evidence.** The optional `validation` block of a fault card records simulation
  sweeps; it is a separate record and no part of the bar.

### The bar

| # | Rule | Check |
|---|---|---|
| V-1 | `oce fmt --check graph.oce` exits 0, and so does `oce validate graph.oce`. | the two commands (G-1, G-2) |
| V-2 | The bytes `oce emit graph.oce --namespace urn:open-control-library:bundle:` writes equal `graph.cxf.jsonld`. | the emit and a byte comparison (G-3) |
| V-3 | For a status of `verified` or `reference`: `oce verify vectors.json --subject graph.cxf.jsonld --require-mutants-caught` exits 0. Exit 1 means a scenario failed, the set compared nothing, or a mutant survived. Exit 2 means there is no verdict: the engine refused a file, a name or a mutant, and wrote no receipt. | the command |
| V-4 | The receipt that run writes equals `receipt.json`, byte for byte. | `--out` into a scratch directory and a byte comparison |
| V-5 | `receipt.json` is one UTF-8 JSON object of at most 64 MiB, without a byte order mark. It nests at most 128 levels deep, repeats no key, and holds no half of a surrogate pair and no number past binary64's finite range (`NaN`, `Infinity`, `1e999` and an integer past that range are refused). Each count that a rule reads is an integer from 0 to 2⁶⁴ − 1: `false` and `0.0` are not 0. In it: `schema` is `oce/receipt/v1`, `kind` is `vectors`, `comparison.mode` is `exact`, `passed` is true, `body.status` is `pass`, `body.load_warnings_total` is 0, `body.mutants.status` is `scored`, `body.mutants.total` is at least 1 and `body.mutants.survived` is 0. `execution_modes` is `["reference", "checked"]`. `body.clock` is the clock of `vectors.json`, and `body.scenarios` holds the same scenarios as `vectors.json` in the same order, and no others. Each scenario has a Reference run and a Checked run, and each run is complete and passed: its `frames` count one executed frame for each tick of the clock and none refused or substituted, and its verdict, `reference_status` for Reference and `status` for Checked, is `pass`. | the bundle lint reads the receipt |
| V-6 | The stamp equals the receipt fields it copies, and `oce id graph.cxf.jsonld` prints the stamp's `content_id`. | the bundle lint and `oce id` |
| V-7 | The `oce` binary is built from the engine checkout at the commit in `ENGINE_PIN`, with no tracked file of that checkout modified, and with the Rust toolchain that checkout names. | `bash .github/scripts/pinned-sources.sh check` and the pinned-source `oce` build in the gate |
| V-8 | A status of `verified` or `reference` requires a stamp, and a status of `draft` forbids one. A bundle is never stamped on the strength of scenarios alone: a set that lists no mutant produces no mutant score to copy. | the bundle lint (inherited fault cards use the earlier stamp shape) |
| V-9 | No expectation, vector or mutant is edited to make a failing run pass. A failing scenario is a finding and is reported. A new scenario may be added and is named in the pull request. Where a rule averages sampled readings, an expectation is the verdict of the continuous signal, and a scenario closer to a limit than the averaging error on its card states its continuous value and the limit in its description. | reader |

A warning-only `oce validate` can exit 0. In particular, `stage-zero-hold` is advisory at the
pin; `oce emit` can still write the graph. V-5 enforces zero **load** warnings in the receipt.
Run-time warnings are reported in `body.totals.warnings` and do not fail the library bar.
`oce verify --deny-warnings` would fail on either kind; it is stricter than V-5.

### Why a vacuous PASS cannot meet the bar

A vacuous PASS is a green result that compared nothing, or nothing that could have failed.

| What would make a PASS vacuous | The rule that refuses it | Check |
|---|---|---|
| A set with no scenario, or a scenario with no expectation. | The set's verdict is `no_data` and `oce verify` exits 1. | V-3 |
| A window that contains no tick, runs backwards, or lies outside the clock. | The engine refuses the file. | V-3, codes `window-uncovered`, `invalid-window`, `window-outside-clock` |
| An input step placed after the horizon, where it could never take effect, or a horizon the clock never reaches. | T-9; the engine refuses the file. | V-3, codes `step-after-horizon`, `horizon-off-cadence` |
| Two scenarios with one name, so that one hides the other in a report. | The engine refuses the file. | V-3, code `duplicate-scenario` |
| A field the format does not define, such as `tolerance`, silently ignored. | The format is closed at every level. | V-3, code `unknown-key` |
| A scenario that leaves an input without a value, so the graph runs on a default. | The engine refuses the set. | V-3, code `input-not-supplied` |
| A boundary output that no scenario asserts. | T-4. | the bundle lint |
| Vectors that cannot reject a graph with one of the listed mistakes. | V-3, V-5 and M-6: every listed mutant fails an expectation. The bar rejects the mutants that are listed; whether the list is a good one is M-7 and M-8. | V-3 and V-5 for the listed mutants; `reader` for the list |
| A mutant counted as caught because the engine refused one of its frames, with no expectation failing. | M-6: the recorded failure is `value-mismatch` or `diagnostic-missing`. | the bundle lint |
| No mutant at all. | V-5: `body.mutants.total` is at least 1. | `tools/lint/verification_coverage.py` and the bundle lint |
| A mutant that is the graph under another name, or that could never have run. | The engine refuses a mutant that does not load, whose inputs or outputs differ from the graph's, or whose content id equals the graph's. A mutant that only renames a block runs, passes every scenario and survives. | V-3, codes `mutant-load-failed`, `mutant-boundary-differs`, `mutant-identical` |

### Why a wrong PASS cannot meet the bar

A wrong PASS is a green result that belongs to something other than the bundle's files.

| What would make a PASS wrong | The rule that refuses it | Check |
|---|---|---|
| The CXF was edited by hand and no longer matches the text form. | V-2. | `tools/lint/verification_coverage.py` and the bundle lint |
| The receipt is for another graph. | V-6: the receipt's `content_id` equals `oce id` of the committed CXF. | `tools/lint/verification_coverage.py` and the bundle lint |
| The receipt is for other vectors, or for a list of mutants that changed since. | V-4: the regenerated receipt carries the `spec_id` of the committed `vectors.json`, which covers the mutant paths, and the digest of each mutant's bytes. | `tools/lint/verification_coverage.py` and the bundle lint |
| The receipt is stale: the files changed after it was written. | V-4 regenerates it on every pull request. | `tools/lint/verification_coverage.py` and the bundle lint |
| The run used another engine. | V-7, and the receipt's `engine_version` is inside the bytes V-4 compares. | `tools/lint/verification_coverage.py` and the bundle lint |
| A scenario passed under edited parameters, on a graph that is not the stamped one. | T-3: a bundle's vectors carry no `params`. | the bundle lint |
| A Real output passed inside a band nobody wrote down. | A Real `equals` is exact; a named band is explicit and V-5 rejects a banded receipt. | V-5 |
| An expectation was loosened until the run went green. | V-9. | reader |

### `ENGINE_PIN`

`ENGINE_PIN` holds one lower-case 40-digit hexadecimal engine commit and a line feed. It is the
only pin of the engine. The `oce` tool is built from that commit; nothing is downloaded as a built
artifact. An advance of the pin regenerates every `graph.cxf.jsonld`, every mutant's CXF and every
`receipt.json` and re-stamps every card. In addition to the `**Engine pin:**` entry, record
any changed content ids in separate `**Breaking (identity):**` fragments (`changelog.d/README.md`)
as described under [The content id](#the-content-id). The pin advances only under an issue that says so.

| # | Rule | Check |
|---|---|---|
| E-1 | `ENGINE_PIN` holds exactly one lower-case 40-digit hexadecimal commit and a line feed. | `bash .github/scripts/pinned-sources.sh check` checks the hexadecimal commit after removing whitespace; the exact trailing line feed is `reader` |
| E-2 | Every stamp's `engine_version` is the version of the engine at `ENGINE_PIN`. | V-4 implies it |
| E-3 | A pull request that changes `ENGINE_PIN` leaves no generated file stale. | V-2 and V-4 on every bundle the gate covers |
| E-4 | In a release, `ENGINE_PIN` is the commit that a released engine tag (`vMAJOR.MINOR.PATCH`) points to. Between releases it may be any engine commit. | `python3 .github/scripts/release_engine_pin.py --release`, in `release-pin.yml` and the release steps, not in the per-PR gate or the release gate |

## The graph: `graph.oce` and `graph.cxf.jsonld`

### Design stance

- **A fault rule is one flat composite block.** Canonical point inputs feed elementary comparison,
  logic and timing blocks, which drive Boolean fault outputs. The text form writes exactly this
  shape: one root, leaf blocks, connections.
- **The graph computes the fault condition given valid data, and only that.** Data quality,
  operating-state gating, suppression and energy accumulation are the host's, declared in the card
  and never encoded in the graph. The engine does not read status; a host enforces `preconditions`
  and `operating_states` before it trusts `yFault`.
- **Boundary records copy source evidence.** The defining point dictionary, card outputs and
  routine interface remain authoritative. Only verified fault and reference routine subjects
  carry the ordered [source mapping](https://github.com/jscott3201/open-control-library/blob/development/docs/design/semantic-source-mapping.md). A record is
  neither a host binding nor a conversion. Only explicit `provisional: false` confirms a claim.

### Rules

| # | Rule | Check |
|---|---|---|
| G-1 | `graph.oce` is canonical text: `oce fmt --check graph.oce` exits 0. | the command |
| G-2 | `graph.oce` is valid on both validator stages: `oce validate graph.oce` exits 0. This covers every name, class, parameter, port and connection, single assignment and algebraic loops; warning-only validation can exit 0 (see V-5). | the command |
| G-3 | `graph.cxf.jsonld` equals, byte for byte, what `oce emit graph.oce --namespace urn:open-control-library:bundle:` writes. It is never edited. | the emit and a byte comparison |
| G-4 | The `derived_from` statement of `graph.oce` equals the card's `derived_from`: `derived_from none` where the card has `null`, otherwise the same id. | the bundle lint |
| G-5 | A block port is named as `oce catalog <class>` prints it at `ENGINE_PIN`. This contract fixes no port spelling. | G-2, `unknown-port` |
| G-6 | Every block class is one the engine's catalog lists as authorable. | G-2, `class-not-found`, `class-not-authorable` |
| G-7 | Kind `fault`: the boundary inputs of the graph are exactly the card's `points`, with the same bare names, and the boundary outputs are exactly the names in the card's `outputs`. | `tools/lint/fault_bundle.py` |
| G-8 | Kind `fault`: every boundary output is Boolean, and one of them is named `yFault`. | not yet checked (L3): the bundle lint |
| G-9 | Verified fault: each input carries exactly one `OCE-Point/1` record derived from its defining dictionary. Each output carries its `OCE-Point/1` name followed by its opaque `OCL-Output/1` description. The host supplies dictionary units; the graph converts none. | `tools/semantic_records.py` and the independent source table |
| G-10 | Kind `fault`: an instance of a catalog class assigns a parameter only when its value differs from the class default or a card `params` entry names it. Sequence-level parameter declarations have no class default. When converting an inherited explicit assignment equal to the default, preserve the binding and name it in `params`; the binding contributes to the content id. | `tools/lint/verification_coverage.py` checks literal defaults from pinned `oce catalog --json`, including enum members qualified with their enumeration type as in `oce emit`; `reader` for derived defaults (none assigned in the corpus; [#178](https://github.com/jscott3201/open-control-library/issues/178)) |
| G-11 | Only exact derived `@record` suffixes on root inputs and outputs are allowed (G-9; reference routines: one `OCE-Point/1` name and source unit where declared). No records on mutants or internal ports. No legacy `@brick`, `@s223`, `@qudt` or `@haystack` tags. | `tools/semantic_records.py`, `tools/lint/tests/semantic_exchange.py`, G-2 and G-3 |
| G-12 | No graph has a conditional component, a nested composite or an array connector. The text form writes no nested composite or array connector; it writes a conditional component as an `@if` guard on a block or a boundary. | a conditional component: `tools/lint/fault_bundle.py` and `tools/lint/routine_bundle.py` refuse a line of `graph.oce` or of a mutant's source that carries ` @if "`, a comment line aside, and `tools/lint/witnesses.py` the same in a witness mutant's source; the rest: G-2 refuses what the grammar does not have |

For example, `HW-0012` binds `negativeLoad.t = 0.0`, the class default of
`CDL.Reals.LessThreshold`. Its card names the binding as `params.minimum_valid_load_fraction`,
the lower bound of a valid load fraction, which a site may retune, so the binding stays and
contributes to the content id.

`yFault` is true while the fault condition persists. A fault graph may have further Boolean
outputs, each listed in the card's `outputs`, and they are of two kinds that the card's
description of each output states:

- **An evaluability flag** (`y…Ok`). When the reference semantics include a test that can be
  computed from the rule's own inputs and that decides whether the rule can be evaluated at all,
  the graph exposes it as an output. False means the rule cannot be evaluated, and the host
  consults it before it reads `yFault`. An output that explains a true `yFault` never ends in `Ok`.
- **A sub-condition or direction flag.** Diagnostic detail only. False never means the rule cannot
  be evaluated.

A host does not treat every output other than `yFault` as an evaluability gate. Which kind an
output is, and whether a rule needs an evaluability flag, is a `reader` rule: no tool decides it.

The library sets `delayOnInit = true` on every `CDL.Logical.TrueDelay`, against the class default,
so that a condition already true at start-up still persists for the full delay. The emitter never
fills a value the author did not write; the text form writes this one. The exception is the strict
guard's no-skip delays that `tools/sampled_counter.py` writes, `guardNoSkip` and, where P > 0,
`guardNoSkipHeld`, which keep the class default `false`. Their input is the absence of a skip. A
start at t = 0 has it from its first frame, and a start at any other time reads as a skip at its
first sample, so neither delay mistakes a start for a quiet window. With `true` they would hold
each lane's high back for the first W and keep `yWindowValid` false for W + P after start-up.
Guard mutants that shorten or remove the held delay, or take the guard off `yWindowValid`, would
then die at the bundle's own clock, which W-12 refuses for a witness mutant, W-18's
`guard_persistence_dropped` among them, and a window gate such as FCU-0001's would become
redundant (measured on AHU-0004 and FCU-0001,
[#266](https://github.com/jscott3201/open-control-library/issues/266)). The guard's window-full
delay, `guardFull`, keeps `true`. This is a `reader` rule, and the engine's vocabulary records it
as a convention note on the class; amending that note for the exception is
[Engine #1228](https://github.com/jscott3201/open-control-engine/issues/1228).

Where a fault card says "restart", it means a fresh start: the engine starts without saved state,
and every delay with `delayOnInit = true` serves its full time again. At every fresh start, the very
first one included, the first frame comes when every input of the rule has a reading made since the
rule was started, unless the card says what the host gives for an input without a reading. Until
then the verdict is NO_EVAL. A host may instead restore the saved state of the same rule, with the
same parameters and the same engine version, and the delay goes on from where it was. It may do so
only when no frame was missed, no input was silent for longer than the host allows for it, and every
input was read again before the first frame. In model time that frame follows the last one by one
ordinary frame period, so the stop counts as no more than that. In every other case the host starts
fresh. A host that goes on from a saved engine state restores with it everything that it measures
itself for the rule (hold times, run clocks, waits and earlier readings), saved at the same moment.
If any of it is missing, comes from another moment, or the interruption was longer than the rule's
limit for a gap, the host starts the rule fresh. The counter rules that look for a gap in model time
always start fresh after a stop.

Where a card or a playbook says that the host suspends a rule, its evaluation, its verdict or one of
its outputs, the verdict is NO_EVAL for that time, and the rule starts fresh afterwards unless the
card says that it runs on. If only one output is suspended, only that output is NO_EVAL. "Suspend"
never means to stop feeding the rule and then to go on with the same state: the engine would count
the pause into the delays, and a healthy unit could alarm. A stop of the plant on CHW-0002,
CHW-0003, HW-0006 and HW-0008 is no such pause, but for the end of the heating season on HW-0008:
their graphs run on, the time counts on purpose, and the frames on the sample instants carry the
last settled values.

An alarm that was active when the host stopped judging is not repaired: the host shows it as "not
judged since", with the time of the last verdict. It counts as cleared only when the rule was judged
again and stayed quiet in one stretch for the time that it needs from a fresh start to an alarm, its
windows and its delays together. Where the graph runs on while the verdict is hidden, only time with
a shown verdict counts. If the host has to hide the verdict before that time is over, the time
starts again: several short stretches prove nothing, because a faulty unit can read quiet in each of
them. A card that needs another measure, such as days, states it. A new alarm in that time continues
the old one and is not a second one. A person may close the alarm by hand, and the host records it
as closed by hand, not as cleared. On a rule that is rarely judged that can be the only way.

These three paragraphs are about fault rules and not about routines. They are `reader` rules: no
tool sees how a host restarts or what it feeds.

## Vectors: `vectors.json`

`vectors.json` is one document in the engine's vector format, `oce/vectors/v1`. The format, its
clock, its inputs, its windows, how names resolve, how values are typed and compared, its bounds
and every refusal code are defined in `docs/design/vectors.md` and nowhere in this repository.
Scenario names compare byte for byte after JSON string decoding. The table below lists the
rules this library adds for its own bundles.

| # | Rule | Check |
|---|---|---|
| T-1 | `vectors.json` loads as `oce/vectors/v1` and binds to `graph.cxf.jsonld`. | `oce verify` exits 0 or 1, never 2 |
| T-2 | An input and an output are named bare, as `graph.oce` declares them, and never by a full path. Fault inputs use the canonical name, never the label. | `tools/lint/fault_bundle.py` for faults; `oce verify` for execution |
| T-3 | `vectors.json` has no `params` map, at the set level or in a scenario. Every scenario runs the stamped graph with the parameter values `graph.oce` writes. | the bundle lint |
| T-4 | Every boundary output of the graph is asserted by at least one window of at least one scenario. | the bundle lint |
| T-5 | The `mutants` list names exactly the files `mutants/<name>.cxf.jsonld` that the bundle holds: no listed path is missing and no file is unlisted. | the bundle lint; a missing file is `oce verify` exit 2 |
| T-6 | A stamped bundle uses exact `equals` for Real expectations. The pinned vector format also supports `within`/`of` and `when` (engine #741); the library bar still requires `comparison.mode: exact`. | V-5; `tools/lint/routine_bundle.py` also checks the authored routine windows |
| T-7 | The scenarios of a fault bundle include the published test vectors of the reference its card cites, at least one case at a threshold edge, and, where the graph has timing state, at least one transient that exercises the delay and its reset. | reader; M-7 with M-6 is the mechanical half |
| T-8 | By default a window leaves at least one step of margin on each side of the tick at which a delay expires. A window may assert the expiry tick itself, which is what catches a delay that is a step too long or too short, and the card then says so in one sentence. | reader. Not yet true of every card: L3 adds the sentence to the cards whose vectors assert an expiry tick and that lack it |
| T-9 | No step of an input's step list lies after the horizon. Such a step never takes effect, so a file that has one says less than it appears to, and it is refused. | `oce verify`, `step-after-horizon` |

## Mutants

A mutant is the bundle's graph with one mistake put in on purpose. It exists to show that the
vectors can fail. `docs/design/vectors.md`, "Mutant mode", defines how the engine validates a
mutant, runs it and scores it.

**What makes a good mutant.** One plausible authoring mistake, of the kind a person or an agent
makes when writing the graph: a comparison flipped or made inclusive, a threshold moved by the
margin the vectors leave around it, a delay dropped or shortened, two inputs wired the wrong way
round. The mutant keeps every input and output of the graph, and the accepted range of every input,
and loads cleanly. A mutant that does not load, that changes an input or an output, or that differs
from the graph only in a name proves nothing: the engine refuses the first two, and the third
survives and fails the bar.

A gap the vectors are known to leave is written in the card's `## Deviations`. It is not shipped
as a mutant that survives. A mistake that only another clock shows, such as a bypassed `Sampler`
or a guard removed, is shipped with the [witness](#witnesses) that kills it.

| # | Rule | Check |
|---|---|---|
| M-1 | A mutant's name matches `[a-z][a-z0-9_]*`. Its two files are `mutants/<name>.oce` and `mutants/<name>.cxf.jsonld`. | the bundle lint |
| M-2 | `mutants/<name>.oce` is canonical and valid, as G-1 and G-2 require of the graph, and has the graph's sequence name. | `oce fmt --check`, `oce validate`, the bundle lint |
| M-3 | `mutants/<name>.cxf.jsonld` equals, byte for byte, what `oce emit mutants/<name>.oce --namespace urn:open-control-library:bundle:` writes. | the emit and a byte comparison |
| M-4 | Each entry of the `mutants` list in `vectors.json` has a `description` that states the mistake in one sentence. | the bundle lint requires a non-empty string; what it says is `reader` |
| M-5 | Every mutant is valid: it loads, its inputs and outputs equal the graph's in path and type, and its content id differs from the graph's. | V-3, exit 2 with `mutant-load-failed`, `mutant-boundary-differs` or `mutant-identical` |
| M-6 | Every mutant is caught, and by an expectation: at least one scenario fails on it, and the failure the receipt records for it (`body.mutants.entries[].failure.code`) is `value-mismatch` or `diagnostic-missing`. A mutant whose only failure is a refused frame (`frame-refused`), such as one that narrows an input's accepted range, does not count: no expectation rejected it. | V-3 for caught; the bundle lint reads the failure codes in `receipt.json` |
| M-7 | A bundle whose graph compares a signal with a threshold ships a mutant that changes the strictness of one such comparison or moves its threshold. A bundle whose graph has a delay ships a mutant that removes or shortens one. | reader |
| M-8 | A mutant is one mistake. It is not a rewrite of the graph. | reader |

## The card: `card.md`

A card is YAML front matter followed by Markdown prose. The front matter is closed: a key this
section does not name for the card's kind is refused.

### Front matter of every kind

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `ocl/card/v1` |
| `kind` | enum | `fault` \| `routine` \| `sequence` |
| `id` | string | The bundle id |
| `name` | string | A short name for a person |
| `equipment` | string | An equipment family key: the stem of one file `points/<equipment>.points.json` |
| `status` | enum | Kind `fault`: `draft` \| `verified`. Kind `routine`: `reference`. |
| `g36` | string or null | The clause of ASHRAE Guideline 36 the bundle implements, or null. Never null for kind `routine`. |
| `derived_from` | string or null | The id of the bundle this one is derived from, or null. It equals the `derived_from` statement of `graph.oce`. Use `ocl:<bundle-id>` for a stamped base in this index; use `none` in graph text for null. |
| `verified` | map | [The stamp](#the-stamp). Absent while the status is `draft`. |

`status` has three values and each has a check. `draft` makes no claim: the bundle has no stamp.
`verified` means a fault bundle meets [the bar](#the-bar). `reference` is the one status of a
routine: the routine meets the bar and is not a deployable controller. There is no other value. A
status is added to this table, with the check that gives it a meaning, by the pull request that
first needs it.

### Front matter of kind `fault`

| Field | Type | Req | Meaning |
|---|---|---|---|
| `phase` | int | ✓ | Rollout phase, 1 to 4 |
| `method` | enum | ✓ | `rule` \| `statistical` \| `ml` \| `meta` |
| `severity` | int | ✓ | 1 critical, 2 high, 3 warning, 4 info |
| `category` | enum | ✓ | `CRITICAL_WASTE` \| `EFFICIENCY_LOSS` \| `EXCESS_CONSUMPTION` \| `COMFORT_ENERGY` \| `PROTECTIVE` |
| `confidence` | enum | ✓ | `HIGH` \| `MEDIUM` \| `LOW`; see below |
| `estimation_method` | enum | ✓ | `DIRECT_MEASUREMENT` \| `BASELINE_COMPARISON` \| `PROXY_ESTIMATION` \| `QUALITATIVE_ONLY`; see below |
| `source` | list | ✓ | Provenance references: a reference section, a report, a guideline clause |
| `playbooks` | list | ✓ | Playbook slugs under `playbooks/` |
| `operating_states` | string | ✓ | The states the rule applies in: `all`, or a list in prose |
| `preconditions` | string | ✓ | The gate a host enforces before it evaluates the rule, in prose |
| `points` | list | ✓ | The bare names of the points the rule consumes |
| `outputs` | list | ✓ | `{name, description}` for each boundary output |
| `params` | map | ✓ | name → `{default, unit, description, cxf}`, and optionally `min`, `max` and `range_basis` |
| `energy_impact` | map | ✓ | `{affected_subsystem, savings_range, climate_sensitivity, runtime_estimation}` |
| `emissions` | map | ✓ | `{scope, method}`; see below |
| `clusters` | list | | Ids of the clusters the rule belongs to |
| `suppresses` | list | | Ids of rules silenced while this fault is active |
| `suppressed_by` | list | | Ids of rules that silence this one while active |
| `related` | list | | Rules that tend to occur with this one; informational |
| `adjudicates` | map | | Sensor-health rules only: `{points: [...], verdict: invalid_while_active \| ambiguous}` |
| `validation` | list | | Records of simulation sweeps; see below |

- **`confidence`** says how sure a sustained alarm is, with every gate met.
  - `HIGH`: no healthy state and no other fault is known that gives it. A sensor that has failed
    outright, or two sensors in error at once, does not count here; an error of ordinary size does
    (below).
  - `MEDIUM`: the card names a healthy state or another fault that can still give it. A cause of the
    card's own finding is not a reason, however the finding came about.

    An error of the rule's own sensors is a reason for `MEDIUM` where an error of ordinary size, the
    drift or tolerance that the card names, can give the alarm on a healthy unit. Where the card
    names no drift or tolerance, take the usual tolerance of that kind of sensor. It is no reason
    where the alarm needs a sensor that has failed outright, or two at once; the card then says so in
    its reason.

    A site value that was entered wrongly is no reason for `MEDIUM`; a healthy plant that departs from
    a rightly entered value is.
  - `LOW`: a hint that needs a check on site.

  It does not speak about the energy figure; `estimation_method` does, and the two move
  independently. `LOW` goes before `MEDIUM`: a card is `LOW` where it says that the alarm is only a
  hint and that no repair should be ordered on it before a check on site, whatever else it names.

  Many cards have a line in the body such as "PROXY_EMISSIONS, MEDIUM confidence". Such a line
  repeats the field. New or edited cards leave the confidence out of it. A sentence that gives the
  reason for the value stays, and the reason is about the alarm.
- **`estimation_method`** says where the energy figure of the card comes from.
  - `DIRECT_MEASUREMENT` only when one of the rule's own points measures the wasted power or heat. A
    heat rate that the host calculates from measured flows and measured temperatures counts as
    measured; one that uses a rated, assumed or estimated flow does not. The rule's other points,
    such as a command that opens its gate, do not change this. Where the figure comes only from a
    status, a command, a temperature or a rated value, it is `PROXY_ESTIMATION`, even if a host may
    have a meter.
  - `BASELINE_COMPARISON`: the figure is the gap between what the equipment does and a baseline for
    it, such as a fitted line, a commissioned value or a comparable clean period.
  - `PROXY_ESTIMATION`: another quantity stands in for the waste, and the figure is an estimate.
  - `QUALITATIVE_ONLY`: the card takes no figure for the waste from what the rule reads or computes.
    It may say how a host can size one from other data.
- **`emissions.method`** is one name in capitals. `DIRECT_EMISSIONS` stands only beside the
  `estimation_method` `DIRECT_MEASUREMENT`. The lint accepts any other name of that form, a misspelt
  one too. This section lists no other values, because the field goes when the structured estimate of
  [issue #292](https://github.com/jscott3201/open-control-library/issues/292) replaces it.
- **`points`.** Each entry is a bare name that resolves in `points/<equipment>.points.json`, as a
  concrete point of that dictionary or one of its explicit imports. The graph's boundary input keeps that
  exact bare name. Record evidence comes from the defining dictionary, including for imports.
- **`outputs`.** Preserve the exact name and description separately in declaration order
  within each output's record list. A verdict and its evaluation gate are distinct subjects.
- **`params.<name>.cxf`** is the path of the block parameter the card parameter sets, written
  `<block>.<parameter>` with the block name and the parameter name `graph.oce` uses
  (`persist.delayTime`). A host retunes a loaded rule by setting that path. It is a list of paths
  when one card parameter sets several block parameters, and a host then sets every path in the
  list together. `default` is the value `graph.oce` assigns at that path.
- **`params.<name>.min`** and **`params.<name>.max`** are the smallest and the largest value a host
  may set. Both are optional, both are finite numbers in the parameter's `unit`, and both ends are
  allowed values. `range_basis` is one sentence that names the source or the rule of thumb behind
  them, and it is required when either is present. This is the one shape for every parameter limit.
  A host that sets a site value reads them from `card.md` and refuses a value outside them. The
  engine does not read the card, so nothing else checks them. A parameter without a limit has none
  stated: that is not a statement that every value is safe.
- A parameter that the graph divides by, or that guards a divisor, states a `min` above zero. It is a
  value at which the result still means something, not the smallest number that avoids a refused
  frame. The parameter's `default` may equal it. There are two exceptions. RTU-0002's four stage
  baselines state none, because zero is a setting there, which leaves the stage unmapped. A window or
  a sample period (`MovingAverage.delta`, `Sampler.samplePeriod`, `UnitDelay.samplePeriod`) needs
  none, because the engine refuses zero there when it loads the graph.
- **`g36`** is set on a fault only when the rule implements a fault condition that Guideline 36
  itself numbers. A rule that draws on the guideline in another way cites it in `source` and has
  `g36: null`.
- **`adjudicates`** names the canonical points whose validity a sensor-health rule judges. With
  `invalid_while_active`, a host treats each point as invalid for every consumer while the fault
  asserts. `ambiguous` marks a rule that cannot say which sensor drifted, or whether one did; its
  card says what a host does with the rules that read the points. A host
  derives the set of affected rules from the `points` lists of the other cards, so the set stays
  complete as rules are added.
- **`validation`** is a list of records of empirical runs against the rule. Each entry has `kind`
  (`simulation_fpr` or `simulation_tpr`; for the second, `failures` counts missed detections),
  `harness`, `date`, `fleet` (one line: buildings, climates, period), `scenarios` and `failures`
  (counts), and an optional one-line `notes`. A result is a fact about one fleet and one gating
  configuration. A card without the block has not been swept.

### Front matter of kind `routine`

| Field | Type | Req | Meaning |
|---|---|---|---|
| `standard` | string | ✓ | The edition the author read, written in full: `ASHRAE Guideline 36-2018`. No addendum is applied unless the string names it. |
| `scope` | string | ✓ | What part of a sequence the routine is, in a few words |
| `deployment` | string | ✓ | Exactly `not qualified; not in generated deployment inventory` |
| `integer_codes` | map | | input name → `{symbol: integer}`: the integers an Integer input accepts, and what each means |
| `ordered_inputs` | list | | Pairs `[low, high]` of Real inputs with one unit, where the first may not exceed the second |

`integer_codes` and `ordered_inputs` state what a host must supply. The graph does not enforce
them and the engine does not read the card. The codes of one input are consecutive from 1. They
are this library's own encoding for the routine, distinct from the symbolic members of the
routine's interface and from the integer encoding of any other library, and a host translates
symbols to them explicitly.

### Rules

| # | Rule | Check |
|---|---|---|
| C-1 | `schema` is `ocl/card/v1`, and the front matter has exactly the keys this section names for the card's kind, with every required key present. | both bundle lints check the identifier; closed key sets are not yet checked. |
| C-2 | `id` equals the bundle id, and for a fault the folder name. `equipment` is a dictionary key, and for a fault the family folder. | the bundle lint |
| C-3 | `status`, `method`, `category`, `severity`, `confidence` and `estimation_method` hold one of the values listed. | `tools/lint/fault_bundle.py` |
| C-4 | `points` and `outputs` are not empty. Every bare input resolves uniquely in the family or its imports. | `tools/lint/fault_bundle.py`, using `tools/point_resolution.py` |
| C-5 | Every entry of `clusters` is an id in `clusters/clusters.json`, and every entry of `playbooks` names a file `playbooks/<slug>.md`. | `tools/lint/fault_bundle.py` |
| C-6 | `adjudicates.verdict` is one of its two values, `adjudicates.points` is not empty, and each of its points is among the card's own `points`. | `tools/lint/fault_bundle.py` |
| C-7 | Every path in `params.<name>.cxf` names a parameter that `graph.oce` assigns on that block. | `tools/lint/fault_bundle.py` |
| C-8 | `params.<name>.default` equals the value `graph.oce` assigns at each path of that parameter. | `tools/lint/fault_bundle.py` against emitted parameter values; G-3 checks the emission |
| C-9 | `derived_from` is null or `ocl:<bundle-id>`; chains resolve without cycles in at most 32 edges. | `oce validate`, `invalid-provenance-id`, through G-4; `tools/generate_registry.py` |
| C-10 | Kind `routine`: `deployment` is the exact string above, `g36` names the included clauses, and `standard` names their edition. | the bundle lint checks nonempty clause text and the two references' 2018 baseline; the citation against `source.md` is `reader` |
| C-11 | Kind `routine`: each key of `integer_codes` names an Integer input of the graph, and its codes are consecutive from 1. Each pair of `ordered_inputs` names two Real inputs of the graph that declare one unit. | the bundle lint |
| C-12 | The name, the method and the status in the bundle's registry row equal the card's. | `tools/lint/registry.py` (faults); `tools/routines/reference.py` (routines: id, name and status) |
| C-13 | `params.<name>` holds no key but the seven the table names. Where it has a `min` or a `max`, each is a finite number, `default` is a finite number, `min <= default <= max`, and `range_basis` is a string that is not empty. Without either limit there is no `range_basis`. | `tools/lint/fault_bundle.py`; that `range_basis` is one sentence and names a source: `reader` |
| C-14 | A parameter that sets or guards a divisor of the graph states a `min` above zero, with the two exceptions named above. | X-4 for each `min` a card states; that no divisor is missed: `reader` |
| C-15 | A text that several cards share is, on each of them, the text of its source in `tools/shared-text/` with the values of that card. | `tools/lint/shared_text.py`, through `tools/lint/registry.py` |
| C-16 | Each reference to a step of a playbook names the playbook, the number and the title of the step, and an item with its first words, in the form below. The playbook has that step under that number and title, and an item under that number that begins with those words. An item number stands once in a step, and none is left out. A section that is no step is cited by its title. The other forms listed below are refused. | `tools/lint/playbook_steps.py`, through `tools/lint/registry.py`, for every Markdown file under `faults/`, `routines/` and `playbooks/`, and for the short forms of `vectors.json`; that the step is about what the card says: `reader` |
| C-17 | `emissions.method` is one name in capitals, its words joined by `_`. It is `DIRECT_EMISSIONS` only where `estimation_method` is `DIRECT_MEASUREMENT`. | `tools/lint/fault_bundle.py` |

### Prose

The prose sections of a fault card, in order: `## Description`, `## Detection Logic`,
`## Possible Diagnoses`, `## Energy Impact`, `## Emissions Impact`, `## Deviations` and an optional
`## Notes`. `## Deviations` lists every difference from the source reference and why; it is
required and may say "None". `## Detection Logic` holds the equation in a fenced block and the
diagram as `![…](diagram.svg)`.

A card is a specification, not a design journal. Description runs to about ten lines. Detection
Logic runs to about fifteen lines beyond the equation and the diagram, and covers timing,
strictness and what a deployer must know, without narrating the diagram block by block. Energy and
Emissions run to about eight lines each. Deviations keeps every engineering decision, each as one
bullet of two to five lines: the decision, one sentence of why, the citation. A card does not
narrate its scenarios, which `vectors.json` records, except for one sentence that names an engine
behaviour a scenario pins on purpose. `faults/ahu/AHU-0016/card.md` is the exemplar. The section
order and the lengths are `reader` rules.

**Shared text.** Some conditions hold for several cards, word for word apart from a name or a
figure. Each card holds them in full, because a host reads the card alone. They are written once, in
a file `tools/shared-text/<topic>.yaml`: `texts` holds each text with `{name}` in place of a value
and with pieces that only some groups of cards carry, and `cards` holds the values and the groups of
each card. Change the file, not the card, then run `python3 tools/lint/shared_text.py --write` and
`python3 tools/update_digests.py --write`. To add a card, enter its values and put the first and the
last words of each text (`from` and `to`) where the text belongs. A card holds every text of its
file, or those that it names in the list `texts`, from any of the files, so no two files have a text
of the same name. `counting-rules.yaml` holds the conditions of the eight rules that count starts or
changes. The gate step `tools/lint/tests/counting_rules_replay.py` replays them with the pinned
`oce`: two hosts that make the frames of the cards from the same readings and with the same zero of
time never differ in a verdict. A host that leaves out the frames on the sample instants does, and
one that repeats its last reading in more frames, or has another zero of time, can.
`sampled-rules.yaml` says which frames the nine other rules with a sampled block need, and
`first-frame.yaml` when the first frame comes on the nine of the 17 that have more than one input.
`tools/lint/tests/sampled_rules_replay.py` replays both. AHU-0023 and AHU-0024 do not say it yet.

**Steps of a playbook.** A number alone goes stale without a sign, because the step that has it now
may be about something else. So a card quotes the title too (C-16):

```markdown
the `low-delta-t` playbook, Step 2 "Remote fix", item 4 "Check CHW differential pressure reset"
Step 2D "Performance degradation" of the [cooling-tower-performance](…) playbook
```

- The title is the whole heading after the number, without the rule ids at its end.
- An item is quoted from its first word, with enough words that no other item of the step begins with
  them: three or more, or all of the words in bold with which it begins. Backticks, bold
  and italic marks may be left out. `item 2.1` is entry 1 of the
  list below item 2, and `item 2.1.3` entry 3 of the list below that. More items follow with a comma or
  "and", each with the word "item", its number and its words.
- The playbook is the one named right after the reference with "of", "in" or "from", or else the last
  one named before it in the same paragraph or list entry: by a link, by its path, by its slug in
  backticks, or by its slug before the word "playbook". Only "the" may stand between "of" and the
  playbook. When the rest of the sentence names another playbook, and not right before a reference of
  its own, the reference is refused: name its playbook right after it. A sentence ends with ".", "!" or
  "?", and the closing marks after it (`)`, `]`, a double quotation mark, `*` or `_`), before a space and
  anything but a small letter, or at the end of the block; "e.g.", "i.e.",
  "vs." and "cf." do not end one. After another abbreviation, such as "approx. 5 K", the rest of the
  sentence is not read.
- The playbook has to be named in the same block. A block ends at a blank line and before a line that
  begins with "- ", "* ", "+ ", "1. " or "1) ", with "# " to "###### ", or with the ">" of a new quote.
  It also ends before a table row, which is a line that begins and ends with "|", and before a key of
  the front matter. Another number, such as "2. ", begins a block in a list, but not in the middle of a
  paragraph. So do not wrap a text where the next line would begin with one of these.
- A step of another document stands right after its section, in the same sentence (`§2.6.3 step 3`), or
  after the word "original" (`original Step 1.3`, for the numbers of the reference's own playbooks). The
  check counts these and does not look them up.
- A section of a playbook that is no step is cited by its whole title, without the rule ids at its end,
  right after the playbook and a comma: `economizer-failure`, "Too much outdoor air". Any quotation in
  that place is read as such a title.

**Inside a playbook** the form is the same, and a reference that names no playbook means the playbook it
stands in. Another playbook is a link (`[low-delta-t](low-delta-t.md)`) right before the reference, or
right after it with "of", "in" or "from". When the paragraph names another playbook in any other place
before the reference, or in the rest of its sentence, write "of this playbook" or "of this guide" after
the reference. The same holds when it names one in words ("the Missing Reset playbook"), also after "this
guide" earlier in the paragraph, and for a paragraph that says "playbook" or "guide" in another sense. A
reference to another playbook is refused only when the rest of its sentence names one in words.

**In `vectors.json`** the receipt covers the whole text of the file (`spec_id`, V-4), so a description keeps a
short form: `playbook step 2.1`, or `playbook Step 3, COP item 1` for entry 1 below the item of Step 3
whose words in bold begin with "COP". It means the one playbook that the card binds. `VECTOR_WORDS` in
`tools/lint/playbook_steps.py` holds the title of the step and the first words of the item for each of
them, and the check looks up the number and compares both. A new reference needs its entry there, and an
entry without its reference or its file is refused. So are these: another number after "step", "item" or
"entry"; a second number joined to the first ("2.1 and 2.9", "2.1-9", "2.1(b)"); a number up to ten in words
after "step" or "item"; "step", "item" or "entry" after "playbook" or "guide" in a sentence, and before "of"
or "in" and the playbook ("the last entry of the playbook").

The check refuses these other forms of a reference:

- "step" or "item" with a number and no title or words (`Step 2`, `step 2.1`, `Step No 2`, `items 2–3`,
  `step number two`, `2nd step`, `step two`), also where the number begins the next line;
- a second number joined to a reference without the word "item" or "Step" (`item 2 "…" and 9`, `to 9`,
  `or 9`), unless it has a unit;
- a reference or one of these forms in the text of a link to a playbook (`[Step 9](missing-reset.md)`):
  write it beside the link;
- a playbook with a dotted number (`missing-reset 2.1`, with the slug in backticks);
- the steps of a playbook without a number ("the playbook's on-site steps", "a step of that guide");
- after a reference in the same paragraph, a step, item or entry in words ("its second entry",
  "entry 3", "entry no. 3", "the next step").

So some prose that means no step of a playbook is refused too. Write it another way:

- "step" before a number without a unit ("then step 15 times"): put the number elsewhere or in
  parentheses. A number with its unit passes ("a trim step -12 Pa", "each step 2 K", "the
  `low-delta-t` playbook, 5.5–7.8 °C being typical"). The units are °C, °F, K, %, Pa, kPa, psi,
  in. w.g., in. w.c., W, kW, s, min, h, L/s, m³/s, cfm, gpm, Hz and rpm;
- "step" up to three words after a playbook ("the playbook raises each step"): begin a new sentence;
- after a reference, "the next step is to call the vendor": write "after that, call the vendor".

It does not see everything. These pass, and a reader has to check them:

- a change of the rest of an item after the words quoted, and of any item of a step cited whole;
- a pointer in other words ("branch E", "section D", "the playbook's remote fix"), a number in
  parentheses (`step (2.3)`), and "its second entry" before the first reference of a
  paragraph or in a paragraph without one;
- a step called "original" or placed after a section (`§2.6.3 step 3`) that is a playbook's after all;
- the title of a section that does not stand right after its playbook and a comma;
- a number with a unit that means a step after all ("Step 2 K");
- in `vectors.json`, "steps" with a number and no playbook in its sentence, because a signal "steps
  20% to 80%", and a pointer without a number ("the playbook's multi-story warning");
- a reference in another file, such as the text of a mutant or a witness.

The lint prints how many references it checked: in the cards and other texts, inside the playbooks and in
`vectors.json`. Compare the count when a text gains one.

## Diagrams: `diagram.svg`

`diagram.svg` is drawn by hand. No tool generates it, and no tool compares it with the graph: that
it shows what `graph.oce` says is a reviewer's check (D-3).

Boundary inputs are blue pills on the left and fault outputs red pills on the right. Each block is
a rounded rectangle labelled with its instance name over `Class · key parameters`, and signals flow
left to right. The file stands alone, because a forge renders a linked SVG and strips an inline
one.

| # | Rule | Check |
|---|---|---|
| D-1 | `diagram.svg` exists, and the body of the card links it. | the bundle lint |
| D-2 | Every label of `diagram.svg` fits inside the rectangle that encloses it. | `tools/lint/svg_fitment.py`, for fault and routine diagrams |
| D-3 | The diagram shows the blocks and connections of `graph.oce` and displays each fault input’s dictionary `label`. | `tools/lint/fault_bundle.py` checks label presence; reader checks wiring and placement |

## Routine bundles

A routine bundle is a reference part of a sequence. It is a real graph that the engine replays; it
is not a controller, and nothing in it grants permission to deploy. Beside the files of
[Files](#files), it holds:

| File | Origin | What checks it | What a reader may rely on |
|---|---|---|---|
| `source.md` | Authored. | `tools/routines/reference.py` checks that it exists; what it says is `reader`. | Which clauses, pages and figures the author read, and which choices are the library's own and not the guideline's. |
| `overview.svg` | Authored. | `tools/routines/reference.py` checks that it exists. Its labels are not yet checked (L3): `tools/lint/svg_fitment.py`, whose scope is `diagram.svg` and `assets/*.svg` today. | A one-screen picture of what the routine does. |
| `class-manifest.json` | Authored. | `tools/lint/routine_schemas.py`; `tools/routines/reference.py` | The class the routine belongs to, and where its class files are. |
| `interface.json` | Authored. | `tools/lint/routine_schemas.py`; `tools/routines/reference.py` | The typed interface of the class. |
| `specialization.json`, `specialization.schema.json` | Authored. | `tools/lint/routine_schemas.py`; `tools/routines/reference.py` | The one specialization of the class that `graph.oce` realizes. |

The formats of the four class files are under [Routine class contracts](#routine-class-contracts).

| # | Rule | Check |
|---|---|---|
| RB-1 | A Real boundary input or output of a routine graph declares its unit with `@unit`. An input declares its accepted range with `@min` and `@max` where the routine has one, and the engine then refuses a frame that carries a value outside it. | the bundle lint requires a unit on every Real boundary; the range is `reader` |
| RB-2 | The connectors of `interface.json` are the boundary of the graph: the same names, the same directions, the same primitive types, and for a Real the same unit. An input with `integer_codes` is typed in the interface by an enum whose member ids are the symbols of its codes, in the same order. | `tools/lint/routine_bundle.py`, against emitted CXF and the card |
| RB-3 | A Real boundary uses the unit `1`, `m3/s` or `K`. A fraction is 0 to 1, never 0 to 100. | `tools/lint/routine_bundle.py` for graph units; the named `fraction` type must have unit `1` and range `[0, 1]` |
| RB-4 | A Real comparison block with a hysteresis parameter `h` writes it as zero. A routine adds no hysteresis the guideline does not state. | `tools/lint/routine_bundle.py` on the Real comparisons of the two references |
| RB-5 | `status` is `reference`. No routine bundle is promoted, and no graph is renamed to suggest deployment. | `tools/routines/reference.py` checks the status; the rest is `reader` |
| RB-6 | No file named `routine.cxf.jsonld` exists under `routines/g36/`. | `tools/lint/routines.py` |
| RB-7 | The class manifest's identity and revision agree with `interface.json` and `specialization.json`, and its artifact paths resolve to the bundle's own directory. | `tools/lint/routine_schemas.py`; `tools/routines/reference.py` |
| RB-8 | In `vectors.json`, every value given to an input that has `integer_codes` is one of its codes, and every scenario keeps each declared pair of `ordered_inputs` in order at every tick. | `tools/lint/routine_bundle.py` validates the initial values and all updates, including held values at every tick |

Both G36 graphs were transcribed from the block lists at `bc2798b5`; `graph.oce` is now their authoring source. Input range tags now
participate in engine frame admission. Mode codes and ordered flow limits remain host contracts;
the library checks them against the input schedule rather than expecting the engine to read YAML.
Of the 45 airflow Real windows, 42 literals remain bit-exact; the three midpoint windows use the
binary64 result of the graph's subtract, multiply and add, `0.6000000000000001` (GitHub #107).

The two converted vector sets keep exactly one assertion per output per tick: 8 zone-state and
13 airflow scenarios. Separately the gate runs 16 and 324 one-tick matrix cases. The airflow
matrix retains its independent interpolation with an explicit aligned-grid `atoly: 1e-9`;
these cases do not enter the stamp. Whether full per-tick coverage becomes a rule for **all**
routine bundles is an owner decision before admitting another profile. T-4 is the general minimum.

## Point dictionaries: `points/<family>.points.json`

```json
{
  "schema": "ocl/points/v1",
  "equipment": "vav",
  "equipment_class": {
    "ontology": "brick",
    "name": "Variable_Air_Volume_Box"
  },
  "namespaces": {
    "brick": {
      "iri": "https://brickschema.org/schema/Brick#",
      "verified_version": "1.5.0"
    },
    "s223": {
      "iri": "http://data.ashrae.org/standard223#",
      "verified_version": "1.0.0-ppr.2.1"
    },
    "s223_g36": {
      "iri": "http://data.ashrae.org/standard223/1.0/extensions/g36#",
      "verified_version": "1.0.0-ppr.2.1"
    },
    "quantitykind": {
      "iri": "http://qudt.org/vocab/quantitykind/",
      "verified_version": "QUDT 3.3.0"
    },
    "unit": {
      "iri": "http://qudt.org/vocab/unit/",
      "verified_version": "QUDT 3.3.0"
    },
    "oco": {
      "iri": "https://w3id.org/open-control/brick#",
      "verified_version": "0.1.0"
    }
  },
  "imports": [
    "points/zone.points.json"
  ],
  "points": [
    {
      "name": "Supply_Air_Flow_Sensor",
      "label": "zone_airflow",
      "class": {
        "ontology": "brick",
        "name": "Supply_Air_Flow_Sensor"
      },
      "component": null,
      "belonging": null,
      "description": "VAV box measured supply airflow",
      "kind": "real",
      "unit": "L/s",
      "qudt_unit": "L-PER-SEC",
      "s223": {
        "pattern": "Sensor observes QuantifiableObservableProperty at the VAV box discharge via hasProperty",
        "property_class": "QuantifiableObservableProperty",
        "quantitykind": "VolumeFlowRate",
        "unit": "L-PER-SEC",
        "medium": "Fluid-Air",
        "aspects": []
      },
      "provisional": false
    }
  ]
}
```

| # | Rule | Check |
|---|---|---|
| P-1 | Required: `schema` (`ocl/points/v1`), `equipment` (family stem), `equipment_class`, `namespaces`, `imports`, `points`. Only `notes` is optional. Require a nonempty dictionary for every listed family. Family anchors follow [§4.1](https://github.com/jscott3201/open-control-library/blob/development/docs/design/rule-inputs-named-by-brick-class.md#41-family-anchors-and-affected-rules); only sys and zone have null anchors. | `tools/point_resolution.py`, `tools/lint/brick_inputs.py` |
| P-2 | Identity is `points/<family>.points.json#<name>`. Each record requires `name`, `label`, `class`, `component`, `belonging`, `description`, `kind` (real, int or bool), `unit`, nullable `qudt_unit`, nullable `s223` and Boolean `provisional`. Only `role`, `derivation` and `notes` are optional. Until their family's step of [#287](https://github.com/jscott3201/open-control-library/issues/287), the rows in the lint's `UNFLAGGED_POINTS` may omit `provisional`; a row that has the flag must leave that list. | `tools/lint/point_semantics.py` |
| P-3 | `imports` lists unique root-relative `points/<family>.points.json` paths. Missing files, self-imports and cycles are invalid. | `tools/point_resolution.py` |
| P-4 | No aliases. Both names and nonempty labels must be unique within the family including direct imports. Labels are for diagrams, equations, playbooks and prose only. | `tools/point_resolution.py`; reader for prose |
| P-5 | Resolve a bare name to exactly one concrete entry across the family and its direct imports, regardless of order. Return the defining dictionary’s identity. Refuse malformed, ambiguous or absent names. | `tools/point_resolution.py`, `tools/lint/fault_bundle.py` |
| P-6 | Namespace IRI and version pairs equal `routines/ontology/ontology-pins.json` for brick, oco, s223, quantitykind, unit and optional s223_g36. Verify graph bytes before lookup. | `tools/lint/point_semantics.py`, `tools/lint/ontology.py` |
| P-7 | `s223` has pattern, property_class, quantitykind, unit, medium, aspects and optional enumerationkind. Mapped physical Command and Setpoint descendants (including self) require actuatable properties: enumerated for bool, quantifiable with matching unit and quantity kind otherwise. AHU and RTU Occupancy_Command are enumerated observable schedule state; HP Mode_Command requires null; VAV Min_Air_Flow_Setpoint_Limit is quantifiable actuatable. Review each Limit individually. | `tools/lint/point_semantics.py` including reviewed VAV, SYS and zone mappings |
| P-8 | Review 223 terms, derivation prose and actual site bindings. Explain ambiguity in `notes` for provisional mappings. | reader; `tools/lint/ontology.py` checks non-null QUDT units and quantity kinds |

### Fault input names and binding

Use [the assignments in §§3–4](https://github.com/jscott3201/open-control-library/blob/development/docs/design/rule-inputs-named-by-brick-class.md#3-the-input-name).
`tools/lint/brick_inputs.py` checks references against the verified graph. Class references
are closed `{ontology, name}` objects with ontology `brick` or `oco` and the exact local name.

- **N-B1–N-B5.** Use the most specific true Point class. Prefer entering/leaving for water
  and supply for air. Capitalize new extension class words, never shadow Brick, and reserve
  measurement suffixes for measured points (reader). Reject aliases, deprecated or unknown
  classes and wrong ancestry. Extension classes require a direct Brick or extension parent.
- **N-B6, N-B6a, N-B7, N-B8.** `name` equals the class name optionally followed by `__`
  and exactly one qualifier. For equipment qualifiers `component` is an Equipment reference
  plus `relation`: `part`, `own equipment` or `serving equipment` per §4.1; otherwise null.
  Match the qualifying class or a subclass; a reader checks actual service and ownership.
  `belonging` is `space` for zone, `site` for unqualified outside temperature in ahu, erv,
  hw, sys, tower and vav plus tower outside wet bulb (seven site entries), otherwise null.
  RTU and HP outdoor temperatures use the unit sensor (`null`); a shared reading must
  represent the coil inlet. Non-null
  belonging forbids components and roles.
- **N-B9–N-B10.** A lower-case snake-case qualifier requires `role: {name, binds}` with
  matching name, null component and nonempty pairing prose. Apply once per subject. A
  reader checks §3.4 pairing and the host records the binding used for adjudication.
- **N-B11.** Count the whole UTF-8 name including qualifier. In the verify job the live
  semantic lint probes the recorded pinned `oce` directly and passes its observed limit
  to the validator. Unexpected probe outcomes fail the lint.

`derivation` is required exactly for the 38 computed entries. For the 28 extension
computations, `function` references the declared `oco:derivationFunction` individual,
`inputs` matches the `oco:inputClass` set exactly and `computation` is null. For the seven
computed Brick entries and three host-computed roles, `function` is null and `computation`
describes the host calculation. `inputs` lists distinct Point class references, not dictionary
keys. Only the AHU local date, the FCU sequence state enumeration and the SYS hours of use
have no point inputs. The site enters those hours, and the schedule that drives the equipment
is not a source for them. The host selects features and supplies the entry’s unit. Input
records preserve the active derivation branch and ordered input class IRIs, including an
empty list. The graph does not execute that derivation. `tools/lint/brick_inputs.py` checks structure and ontology agreement; a reader
checks host input selection against the prose.

## Offline binding evidence

`tools/lint/tests/fixtures/binding/` is test data only. The revision-1
[exchange](https://github.com/jscott3201/open-control-library/blob/development/docs/design/binding-exchange.md) defines `oce/bind/v1`,
`oce/equipment/v1` and `ocl/binding-answers/v1`; the
[fixture key](https://github.com/jscott3201/open-control-library/blob/development/tools/lint/tests/fixtures/binding/README.md) defines the
literal abbreviations used here. Baselines count inputs once per bundle,
including unlisted inputs; controls count separately. The private answers
are never producer inputs. The [frozen byte locks](https://github.com/jscott3201/open-control-library/blob/development/tools/lint/tests/fixtures/binding/README.md#reproduce-the-freeze)
cover the independently reproduced equipment index, 143 baseline and 22
site requests and all 165 private envelopes, each bound by `request_sha256`
to its exact request. Every request has the exchange's `provided` table, for
inputs that the host computes and that have no building point. `tools/lint/tests/test_binding_evidence.py` checks
these hashes, source identity, coverage, claim transcriptions, witness
references, counts and sensitivity. `tools/lint/tests/test_binding_synthetic.py` checks
the detached synthetic declaration and decision fixtures. Independent review covers
quantity citations, site facts, each decision and joint eligibility.

`tools/lint/tests/binding_qualification.py` compares all 253 results (573 inputs)
and plans to the frozen answers. It checks 250 CLI cases including permutations,
plus three native Enum cases through the pinned Engine's private test seam.
It also compares 42 controls whose `provided` table has rows: 28 results and 14 refused
requests. `tools/lint/tests/test_binding_provided.py` checks their requests and references.
`tools/lint/tests/binding_inputs.py` checks required paths and the 23 test-only
subjects against their public declarations, fresh Engine emission and committed
bytes. See [qualification and counts](https://github.com/jscott3201/open-control-library/blob/development/docs/design/binding-exchange.md#qualification-against-the-pinned-engine).
This is synthetic offline evidence only. Neither reference routine is deployable.

## Registries

`registry.json` is generated by `python3 tools/update_digests.py --write` from the cards
and files of the same checkout (`tools/generate_registry.py` is the writer it calls). Never edit it. The engine owns the closed schema at
`crates/leverage/oce-registry/schema/registry.schema.json` at `ENGINE_PIN`. The root keys are
`schema` (`oce/registry/v1`), `engine_version` (from that pin) and `bundles` (ASCII id order).
Canonical JSON uses UTF-8, sorted keys, two-space indentation, LF and a final newline.

Each row carries the card's `id`, `kind`, `name`, `status`, `equipment`, `g36`, `derived_from`
and, only for faults, `method`. `verified` copies the entire card stamp and `content_id` repeats
its content id; both are null for drafts. `path` is the repository-relative bundle directory:
`faults/<equipment>/<id>` or a unique nested directory under `routines/g36/`. A scope anchor
is never a row. `files` lists every file in ASCII order of bundle-relative `path`, with its
length in `bytes` and lowercase hex `sha256` of the exact bytes. Consumers read the index and
files at one commit. Only the book uses `tools/book/fault-aliases.json` for legacy redirects.

A family chapter, `faults/<family>/README.md`, is authored prose with an index table of the
family's bundles: id, name, severity, method and status. That the table agrees with the cards is
`not yet checked (L3)`: `tools/lint/registry.py`.

### Retired ids

`retired-ids.json` (`ocl/retired-ids/v1`) lists every fault id that a release published and that is
no longer in use. It is authored, and it is the one place that maps an old id to the rules that
replace it. The root keys are `schema` and `retired`. Each entry of `retired`, in ascending order of
id, holds exactly:

| Field | What it is |
|---|---|
| `id` | The retired fault id. |
| `retired_in` | The first release without the rule, as `X.Y.Z`. |
| `successors` | One or more ids of live rules of the same family that together replace the retired one. |

When a successor is itself retired, the entries that name it change to its successors in the same
pull request, so a host never follows a chain. The list is separate from `registry.json` because
the engine owns that file's closed schema, in which each row is a bundle with files. A host that
finds a stored id that the index does not hold looks for it here. The migration note of the release
says what a host does with alarms, suppressions and settings under the old id.

The lint reads which ids were published from the tables `docs/releases/vX.Y.Z-content-ids.md`. An id
in one of them can leave the registry only for this list, and an id in none of them cannot enter it.
A release that publishes a new fault id therefore needs such a table; without it, the highest number
of a family can leave without an entry, which the check for gaps does not see.

`routines/generated-registry.json` (`ocl/generated-routine-registry/v1`) is an object with exactly
`schema` and `deployments`. `deployments` is an empty list. It is the only inventory that may ever
drive routine execution, and an entry in any other file is not a deployment and grants no
permission to deploy. An empty inventory means that no deployment scenario was tested.

| # | Rule | Check |
|---|---|---|
| R-1 | Rows and bundle directories correspond one to one. | `tools/generate_registry.py --check`, B-5 and `tools/lint/verification_coverage.py` |
| R-2 | The index satisfies the pinned schema and regenerates byte for byte, including every stamp and manifest. | `tools/generate_registry.py --check`; X-1 checks the stamps against pinned `oce` |
| R-3 | Each routine row identifies a complete reference bundle. | `tools/routines/reference.py` |
| R-4 | `routines/generated-registry.json` has the shape above and `deployments` is empty. | `tools/lint/routines.py` |
| R-5 | `retired-ids.json` has the shape above: closed keys, valid ids and release numbers with the digits 0 to 9, each id once and in ascending order, and each successor once. | `tools/lint/registry.py`; I-1 and I-3 hold the rest |

## Routine catalog

The routine catalog is the set of files under `routines/` that are not bundles: the source pins and
the source inventory, the scope and coverage manifests, the class contract schemas, and the
ontology pins. None of them changes a fault bundle.

Three pins have three purposes. `ENGINE_PIN`, at the repository root, names the engine.
`routines/g36/SOURCE_RELEASE_PIN` names the stable Modelica Buildings release baseline.
`routines/g36/SOURCE_DEVELOPMENT_PIN` names the reviewed development baseline for material the
release lacks. Each source pin file holds one lower-case 40-digit hexadecimal Git commit and a
line feed, and the two commits differ. No other pin file exists under `routines/g36/`.
**Check:** `tools/lint/routines.py` checks the two files' bytes and that the commits differ. Of
other pin files it refuses exactly two names, `DONOR_PIN` and `SOURCE_PIN`; any other name is
`reader`.

### Routine class contracts

Six JSON Schema resources, each declaring `https://json-schema.org/draft/2020-12/schema`:

| Path | `$id` |
|---|---|
| `routines/schemas/common.schema.json` | `https://open-control-library.example/schemas/routine-common-v1.json` |
| `routines/schemas/class-manifest.schema.json` | `https://open-control-library.example/schemas/routine-class-manifest-v1.json` |
| `routines/schemas/interface.schema.json` | `https://open-control-library.example/schemas/routine-interface-v1.json` |
| `routines/schemas/specialization.schema.json` | `https://open-control-library.example/schemas/routine-specialization-v1.json` |
| `routines/schemas/routine-semantic-profile.schema.json` | `https://open-control-library.example/schemas/routine-semantic-profile-v1.json` |
| `routines/schemas/routine-derivation-manifest.schema.json` | `https://open-control-library.example/schemas/routine-derivation-manifest-v1.json` |

The interface resource carries another revision in its `$id` today; N-3 says when that changes.

A reference uses a fragment of the same resource or one of the six absolute ids, and resolves from
an in-memory registry. Validation fetches nothing from a network or a file system. Objects are
closed unless a contract says otherwise.

A canonical class id has the form `G36-05-(01..22)-<UPPERCASE-HYPHENATED-CLASS-SLUG>`. A scope id
is not a canonical id. A canonical id names a parameterized engineering class and never encodes a
fixed parameter value. The integer `revision` of a class is 1: until release 1.0.0 a class
contract changes in place, as every format does. Parameter, connector, type and dimension ids are
bounded lower-case snake case, and are unique within their lists. A stable repeated-member id is
bounded lower-case hyphenated text that begins with a letter; a dense numeric index is not a member
id. Enum member ids and symbols are unique within their enum.

**Check:** `tools/lint/routine_schemas.py` checks all six resources with
`Draft202012Validator.check_schema`, refuses duplicate JSON keys and non-finite numbers before
schema validation, and adds the cross-document checks named in each subsection below. It runs them
on the synthetic fixture set and, through `tools/routines/reference.py`, on the class files of
every registered routine bundle. It accepts any positive `revision` today; that the value is 1 is
`not yet checked (L3)`. That a canonical id is never reused is a `reader` rule: the checker holds
no history.

#### Class manifests (`ocl/routine-class-manifest/v1`)

A class manifest has exactly `schema`, `id`, `revision`, `section`, `source` and `artifacts`.
`section` is `5.1` through `5.22`, and its number agrees with the section in `id`.

`source` is a closed union selected by `kind`:

- `upstream` records `snapshot` (`release` or `development`), a lower-case 40-digit Git revision,
  a Modelica class path, and one or more file locators. Each locator holds a safe path below
  `Buildings/Controls/OBC/ASHRAE/G36/` and a Git blob id `sha1:<40 lower-case hex digits>`.
- `independent` records one or more safe paths relative to the repository root.

A duplicate source path, an absolute path, a backslash, a control character, and an empty, `.` or
`..` segment are each refused. `artifacts` has exactly `interface`, `specialization_schema` and
`specialization_config`. Their paths share one class directory and end in `interface.json`,
`specialization.schema.json` and `specialization.json`. **Check:** `tools/lint/routine_schemas.py`;
for a registered bundle `tools/routines/reference.py` also checks that the paths are in the
bundle's own directory.

#### Interfaces (`ocl/routine-interface/v1`)

An interface has exactly `schema`, `canonical_id`, `revision`, `types`, `dimensions`, `parameters`
and `connectors`. Types and enums are local to the interface; there is no global type catalog.

The primitive symbols are exactly `real`, `integer` and `boolean`. A named alias selects one
primitive and may record non-empty trimmed `quantity`, `unit` and `display_unit` strings, which
assert no QUDT, Brick or ASHRAE 223 meaning. An enum declares a non-empty ordered list of unique
stable member ids and unique symbols. An enum value is a member id; the interface assigns no
integer code.

A type use is a primitive or a reference to a local named type. A shape is scalar, or an array
with an ordered list of one or two dimension ids. A fixed dimension declares a positive integer
extent and a non-empty ordered `members` list of that length. A parameter-driven dimension names a
scalar Integer parameter and declares no members; the specialization owns its member list. A
member is an authored identity, not an array ordinal, and the authored order is the contract
order. Within one interface and its specialization, member ids are unique across every dimension.
A rank above two, a zero extent, a ragged matrix and an arithmetic dimension expression are each
refused.

A parameter has a unique id, a type use, a shape, `fixed` or `configurable` configurability, an
optional typed default, and optional numeric minimum and maximum. A fixed parameter has a default
and cannot be assigned by a specialization. A configurable parameter without a default is assigned
by the specialization.

A connector has a unique id, an `input` or `output` direction, a type use, a shape and an explicit
presence. Presence is `always`, or `when` with a closed guard expression. A guard supports `and`,
`or`, `not`, and the comparisons `eq`, `ne`, `lt`, `lte`, `gt` and `gte`. An operand is a scalar
parameter reference or a typed scalar literal; an ordering comparison takes numeric operands, and
Integer and Real operands are compatible. A runtime signal, a connector, time, a point id, an
operating state and host or fault logic cannot appear in a guard.

**Check:** `tools/lint/routine_schemas.py` validates guard structure, references and operand
compatibility. It does not evaluate a guard. `tools/routines/reference.py` requires every
connector of a routine bundle to be a scalar whose presence is `always`.

#### Specialization inputs (`ocl/routine-specialization/v1`)

A specialization has exactly `schema`, `canonical_id`, `revision`, `parameters` and `members`.
`parameters` is an ordered list of unique parameter ids and JSON values. `members` binds each
parameter-driven dimension id to a non-empty ordered list of stable member ids, unique across the
specialization and against the members of every fixed dimension of the interface. A fixed
dimension is not a valid target.

The canonical id and revision of the interface and the specialization agree with the class
manifest. A specialization is input only: it holds no connector binding, point id, resolved
connector set, source map, generated CXF, runtime state, engine identity or deployment identity.

**Check:** `tools/lint/routine_schemas.py` checks that each parameter exists, that a fixed
parameter is not overridden, that every required assignment is present, that values fit their
primitive or enum and their numeric bounds, that dimensions resolve to positive extents with the
right member counts, that arrays are rectangular, and that every number is finite.

#### Ontology identities and local vocabulary

`routines/ontology/ontology-pins.json` (`ocl/ontology-pins/v1`) is the one record of the ontology
identities this library was checked against. It is the authority for the releases, commits, blob
ids and hashes, and this file does not repeat them.

| Authority | Namespace | Version |
|---|---|---|
| Brick | `https://brickschema.org/schema/Brick#` | 1.5.0 |
| ASHRAE 223 compatibility | `http://data.ashrae.org/standard223#`, with the Guideline 36 extension `http://data.ashrae.org/standard223/1.0/extensions/g36#` | `1.0.0-ppr.2.1` |
| QUDT | `http://qudt.org/vocab/quantitykind/` and `http://qudt.org/vocab/unit/` | 3.3.0 |
| Open Control Ontology (`oco`) | `https://w3id.org/open-control/brick#` | `0.1.0`, the file `routines/ontology/brick-extension.nt` |
| OCL (this library) | `urn:open-control-library:ontology:` | `0.1.0-draft`, the file `routines/ontology/ocl-vocabulary.ttl` |

The ASHRAE 223 artifact is a public-review compatibility baseline, not the published standard. It
imports an earlier QUDT than the one pinned here; the pin record keeps that as an observation and it
does not replace the library's QUDT authority.

The gate fetches only Brick (BSD-3-Clause) and the unit and quantity-kind graphs from
[QUDT.org](https://qudt.org/) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/))
into `target/ontology/`. The `oco` record identifies the tagged commit, upstream artifact,
SHA-256, namespace, `owl:versionInfo` and digest of `pins/upstream.json`. The tracked
N-Triples file is that release artifact byte for byte. The point lint verifies all four
digests before parsing, follows no imports and never dereferences namespace IRIs.

`ocl-vocabulary.ttl` holds the library's own profile, connector-binding, manifest and policy
terms. `SoftwareSignal`, `DerivedSignal`, `DerivedAggregate` and `DerivationFunction` belong to
`oco:` in `brick-extension.nt`. The range of `ocl:signalId` is `oco:SoftwareSignal`.
The library vocabulary imports nothing. Its SHA-256 is in the
pin record, and a change to its bytes updates that hash in the same pull request.

`routines/ontology/shacl/open-control-routine-shapes.ttl` is the SHACL Core graph for the two
synthetic semantic fixtures. Its shape identifiers use `urn:open-control-library:shacl:routine:`,
and every `ocl:` or `oco:` term it uses is declared by the corresponding vocabulary.
It defines no SPARQL constraint,
no SHACL-AF rule and no SHACL-JS.

**Check:** `tools/lint/routine_semantics.py` checks the closed pin record, recomputes the
hashes of both tracked vocabularies, parses the Turtle and verified N-Triples, and checks shape
terms and fixture classes against their own namespaces without imports or inference.

#### Routine semantic profiles (`ocl/routine-semantic-profile/v1`)

A semantic profile has a stable JSON-LD `@id`, the type `ocl:RoutineSemanticProfile`, a canonical
class id and revision, the exact reference `routines/ontology/ontology-pins.json`, and one or more
connector roles. Its context is one closed embedded object; a string, list, nested, remote or
imported context is refused.

A connector role id uses the connector id syntax and is unique. Each role has a bounded non-empty
`semantic_role`, a `mapping_status` of `verified` or `provisional`, and a closed list of bounded
topology requirements. Here `verified` means that the author reviewed the mapping against the
pinned evidence and `provisional` that it still needs review; neither certifies a building, and
neither is the verified bar of a bundle. A physical role has at least one location, topology or
ownership requirement; a software or derived role may have none.

Direction is connector dataflow, `input` or `output`, and does not decide the ASHRAE 223 property
class: an active setpoint may be an input while its property is actuatable. Requirement is `R`,
`A`, `O`, `N`, `S`, `D` or `P`. Cardinality records integer `minimum` and `maximum`, the first not
above the second. A binding is a closed union:

- `physical-or-bms-point` carries one reference `points/<family>.points.json#<point_key>` and
  closed Brick and ASHRAE 223 mappings;
- `software-signal` carries an `oco:` class and no physical mapping;
- `derived-signal` carries an `oco:` class, an output id and a reference to a local derivation
  manifest.

A physical mapping allows only `s223:QuantifiableObservableProperty`,
`s223:QuantifiableActuatableProperty`, `s223:EnumeratedObservableProperty` and
`s223:EnumeratedActuatableProperty`. A quantifiable mapping has a QUDT quantity kind and unit. An
enumerated mapping has an enumeration kind. Both record the medium as a CURIE or an explicit
`null`. The allowed aspects are `s223:Aspect-Setpoint`, `s223:Aspect-Delta` and
`s223:Aspect-Maximum`. A topology string is an authoring requirement, not a topology instance.

#### Derivation manifests (`ocl/routine-derivation-manifest/v1`)

A derivation manifest identifies one `oco:DerivedSignal` or `oco:DerivedAggregate` output
and an `oco:DerivationFunction`. In both documents `local_class` (including on a software
source) matches `^oco:[A-Z][A-Za-z0-9_]*$` and names a declared OWL class in the extension.
Following `rdfs:subClassOf` transitively in the verified extension, a `derived-signal`
binding accepts `oco:DerivedSignal` itself or any subclass, including `oco:DerivedAggregate`
and its subclasses. A `software-signal` binding or manifest source accepts
`oco:SoftwareSignal` itself or any subclass **except** `oco:DerivedSignal` and its subclasses.
Only a derived binding carries the output id and manifest reference for a computed signal.
The binding and manifest types remain `ocl:`. The manifest
records the canonical class revision, the exact reference `routines/ontology/ontology-pins.json`,
a function id and version, ordered typed inputs with stable source ids, stable members,
exclusions, data-quality handling, freshness and alignment limits in seconds, the readiness and
in-domain policy, the output unit and conversion policy, the output scope and the reset behaviour.

Member-linked inputs, exclusions, member output scopes and source-triggered resets resolve inside
the manifest. Ids are unique. The data-quality and readiness minimums do not exceed the member
population and agree with each other. A profile's derived output id and manifest fragment equal the
manifest's output id, and a manifest output is referenced by exactly one derived connector role.

**Check, for profiles and manifests:** `tools/lint/routine_semantics.py` applies the six-resource
schema registry, refuses unsafe JSON-LD before parsing, and passes each fixture's graph to
pySHACL 0.31.0 with imports, inference, advanced features, JavaScript and in-place mutation off.
The two fixtures under `tools/lint/tests/fixtures/routine_semantics/` are synthetic; their point
references are examples of syntax and are not resolved against the dictionaries. In these
routine fixtures a Brick, ASHRAE 223 or QUDT CURIE is checked for syntax and for
the class and aspect policy above, not for existence in its ontology.

#### Fixtures

`tools/lint/tests/fixtures/routine_schemas/` holds one coherent synthetic fixture set that the
schema linter validates. Those documents are test evidence for the contracts. They do not appear
under `routines/g36/`, in a registry, a coverage claim, the source inventory, the book or any
production catalog. A class file under `routines/g36/` belongs to a registered routine bundle.
**Check:** `tools/lint/routine_schemas.py` refuses a class file under `routines/g36/` that no
registry row owns. The other placements are `reader`.

### `routines/g36/source-inventory.json` (`ocl/g36-source-inventory/v1`)

The source inventory records two independent Git-tree snapshots of
`https://github.com/lbl-srg/modelica-buildings.git`. Its top-level object has exactly these keys,
in this order: `schema`, `repository`, `source_root`, `inventory_scope`, `dependency_closure`,
`license` and `snapshots`.

- `repository` is `https://github.com/lbl-srg/modelica-buildings.git`;
- `source_root` is `Buildings/Controls/OBC/ASHRAE/G36`;
- `inventory_scope` is `source-root-regular-files`;
- `dependency_closure` is `not-inventoried`.

`license` has exactly `upstream_path`, `retained_path`, `git_blob_sha1` and `sha256`, in that
order. `upstream_path` is `Buildings/legal.html` and `retained_path` is
`routines/g36/LICENSE-BUILDINGS.html`. The retained file equals the Git blob bytes at both pins.
`git_blob_sha1` is `sha1:<40 lower-case hex digits>` and `sha256` is
`sha256:<64 lower-case hex digits>`.

`snapshots` has exactly two rows, `release` then `development`. Each row has exactly these keys in
order: `role`, `revision`, `root_tree_sha1`, `file_count`, `total_bytes`, `modelica_file_count`,
`package_order_count` and `files`. `revision` equals the matching pin file. `root_tree_sha1` is the
Git tree id of `source_root`.

Each `files` row has exactly `path`, `mode`, `bytes`, `git_blob_sha1` and `sha256`, in that order.
A path is the full upstream POSIX path below `source_root`; paths are sorted and unique. An empty,
`.` or `..` segment, an absolute path, a backslash and a control character are each refused. Only
regular `100644` Git blobs are supported. `bytes` and both hashes are computed from Git object
bytes, not from working-tree files. `file_count` is the number of rows, `total_bytes` the sum of
their `bytes`, `modelica_file_count` the number of paths ending in `.mo`, and `package_order_count`
the number ending in `/package.order`.

The two snapshots stay separate: neither is a fallback for the other. The inventory covers nothing
outside `source_root` and makes no claim about Modelica declarations, classes, package members,
references, inheritance or executable coverage. The file uses two-space indentation, the key order
above and one final line feed, and holds no timestamp, branch name, checkout path or moving
identity.

**Check:** `tools/lint/g36_source.py --check` verifies each checkout's origin and exact `HEAD`,
derives every record through Git object commands, and compares the inventory and the retained
notice byte for byte. `--write` regenerates both from two supplied checkouts. A change to a source
pin regenerates both snapshots.

### `routines/g36/scope.json` (`ocl/g36-scope/v1`)

The scope manifest makes the Section 5 planning boundary discoverable without claiming a class.
Its top-level object has exactly `schema`, `profile`, `status` and `sections`. `profile` is
`ASHRAE Guideline 36-2021 Section 5`, `status` is `planned`, and `sections` has exactly 22 rows,
`5.1` through `5.22` in order.

Each row has exactly `id`, `section`, `name`, `status`, `source_disposition` and `destination`.
Ids, sections and destinations are each unique. `name` is a non-empty display name written here,
and `status` is `planned`. A scope id is a planning anchor and is never a canonical class id.

| Section | Scope id | Destination | Source disposition |
|---|---|---|---|
| 5.1 | `G36-SCOPE-05-01` | `g36/shared/general` | `mixed` |
| 5.2 | `G36-SCOPE-05-02` | `g36/zones/ventilation` | `upstream-partial` |
| 5.3 | `G36-SCOPE-05-03` | `g36/zones/thermal` | `upstream-broad` |
| 5.4 | `G36-SCOPE-05-04` | `g36/zone-groups` | `upstream-broad` |
| 5.5 | `G36-SCOPE-05-05` | `g36/terminal-units/cooling-only` | `upstream-broad` |
| 5.6 | `G36-SCOPE-05-06` | `g36/terminal-units/reheat` | `upstream-broad` |
| 5.7 | `G36-SCOPE-05-07` | `g36/terminal-units/parallel-fan-cv` | `upstream-broad` |
| 5.8 | `G36-SCOPE-05-08` | `g36/terminal-units/parallel-fan-vv` | `upstream-broad` |
| 5.9 | `G36-SCOPE-05-09` | `g36/terminal-units/series-fan-cv` | `upstream-broad` |
| 5.10 | `G36-SCOPE-05-10` | `g36/terminal-units/series-fan-vv` | `upstream-broad` |
| 5.11 | `G36-SCOPE-05-11` | `g36/terminal-units/dual-duct-snap` | `upstream-broad` |
| 5.12 | `G36-SCOPE-05-12` | `g36/terminal-units/dual-duct-mix-inlet` | `upstream-broad` |
| 5.13 | `G36-SCOPE-05-13` | `g36/terminal-units/dual-duct-mix-discharge` | `upstream-broad` |
| 5.14 | `G36-SCOPE-05-14` | `g36/terminal-units/dual-duct-cold-min` | `upstream-broad` |
| 5.15 | `G36-SCOPE-05-15` | `g36/ahus/system-modes` | `upstream-embedded` |
| 5.16 | `G36-SCOPE-05-16` | `g36/ahus/multizone-vav` | `upstream-broad` |
| 5.17 | `G36-SCOPE-05-17` | `g36/ahus/dual-fan-dual-duct` | `independent-authoring` |
| 5.18 | `G36-SCOPE-05-18` | `g36/ahus/single-zone-vav` | `upstream-broad` |
| 5.19 | `G36-SCOPE-05-19` | `g36/exhaust-fans/constant-speed` | `independent-authoring` |
| 5.20 | `G36-SCOPE-05-20` | `g36/plants/chilled-water` | `development-source` |
| 5.21 | `G36-SCOPE-05-21` | `g36/plants/hot-water` | `independent-authoring` |
| 5.22 | `G36-SCOPE-05-22` | `g36/fan-coil-units` | `upstream-partial` |

A disposition classifies the source plan; it identifies no source class and proves no
implementation. A destination is a safe POSIX path below `g36/`, relative to `routines/`, and
reserves a place without requiring a directory. An absolute path, a backslash, and an empty, `.`
or `..` segment are each refused. **Check:** `tools/lint/routines.py`.

### `routines/g36/coverage.json` (`ocl/g36-coverage/v1`)

Coverage has exactly `schema`, `profile`, `status`, `scope` and `claims`. `profile` and `status`
equal those of `scope.json`, `scope` is `scope.json`, and `claims` is an empty list. Coverage
repeats no scope row and makes no claim of completeness, implementation or evidence. The two
routine bundles read the 2018 edition and add no claim about the 2021 profile. The path
`routines/g36/generic/air-economizer-high-limits` does not exist. **Check:**
`tools/lint/routines.py`, for the file's shape, the empty `claims` and the absent path; what the
routine bundles claim about an edition is `reader`.

### What the routine catalog does not hold

Deployable class bundles, production semantic profiles and derivation manifests, instances that
map a source to a class, a source specializer, connectors resolved against a building, generated
deployment rows, building-instance conformance and live execution are not defined by this
contract. The reference routines, their typed interfaces, their empty specializations, their
graphs and their vectors do not complete any of them.

## Clusters: `clusters/clusters.json` (`ocl/clusters/v1`)

An object with `schema`, `source` and `clusters`. Each cluster is
`{id, name, trigger, members, playbook, prevalence, energy_impact}` with an optional
`description` explaining the diagnostic relationship. `trigger` is the fault expected to
fire first; repairing the shared cause is expected to clear affected `members` within
24 to 48 hours. A trigger alarm alone does not establish that cause. A card's `clusters`
entries are exactly the clusters that list the card as trigger or member. The trigger
is not repeated among the members. `tools/lint/catalog.py` checks both directions.
Equipment faults that warrant investigating together without an expected common repair
can share a playbook without belonging to a cluster.

## Playbooks: `playbooks/<slug>.md`

Prose with a header block (Applies to, Fix complexity, Typical time, Typical cost, Energy impact)
and a four-step workflow: verify, remote fix, on-site service, confirm resolution. A fault card
names playbooks by slug (C-5). Each playbook has one `| **Applies to** | … |` row:
comma-separated individual IDs, optionally followed by a short parenthesized label
without commas. Fault IDs are exactly the cards that bind this guide; cluster IDs are
exactly the clusters that name it as their playbook. A cluster ID does not stand in
for its members. Related cases and source notes belong outside the row.
`tools/lint/catalog.py` checks both directions; the book links these IDs to their entries.

A step is a heading `## Step <number> — <title>`, and a branch of it a heading
`### <letter>. <title>`, which cards cite as `Step 2D`. Each number and letter stands once. An item is an entry of a
numbered list, written `1.` or `1)`, and its number stands once in its step or branch. The numbers run on
from 1 with none left out, because a page counts them so, and the second list of a step goes on with the
numbers of the first. A list that no text cites can stand below a bullet instead, with numbers of its own:
an entry below a bullet has no number that a text could cite. Code, fenced or indented, and quotations hold
no step and no item. Cards and playbooks quote
these titles and the first words of the items, so a change of either is made in the playbook and in
every text that cites it (C-16).

## The data package

The repository is also a Cargo package, `open-control-library`, so that a host written in Rust
takes the library as a git dependency at one pinned commit and its own lockfile covers the rule
files. The package carries data. It has no dependencies, parses no bundle file, and loads,
replays, compiles and compares no graph (X-3 holds for it). Nothing is published to crates.io.

| File | Origin | What it is |
|---|---|---|
| `Cargo.toml` | Authored. | The manifest: the licence, no `publish = false`, no dependencies, and the `include` list. |
| `Cargo.lock` | Generated by cargo. | Lists the package alone. |
| `src/lib.rs` | Authored. | The public API. |
| `src/bundles.rs` | Generated. | `python3 tools/update_digests.py --write` (through `tools/lint/package.py`) writes the fault and dictionary tables and the pin, registry, retired id and vocabulary constants. |
| `build.rs` | Authored. | Finds the commit the package is built from. It reads `.cargo_vcs_info.json` or else the checkout's `.git`, runs no program and reads no bundle. It asks cargo to watch only files that exist, so a copy with neither is not rebuilt on every run. |

What a consumer may rely on, at one commit of this repository:

- `bundles()` lists every bundle of kind `fault` that `registry.json` lists, in ascending
  byte order of id, and `bundle(id)` finds one by its exact id.
- For each bundle, `graph()`, `vectors()` and `card()` return the tracked file byte for byte:
  `graph.cxf.jsonld`, `vectors.json` in `oce/vectors/v1` and `card.md`, respectively.
- `dictionaries()` lists `(family, bytes)` pairs in ascending byte order of family.
  `dictionary(bundle.family())` finds the exact `points/<family>.points.json` bytes without
  reading a card. The host follows the dictionary's own `imports`, looking up each imported
  family (for example `zone` from `points/zone.points.json`). Unknown keys return `None`.
- `ONTOLOGY_PINS`, `LIBRARY_VOCABULARY` and `ONTOLOGY_EXTENSION` return the tracked bytes of
  `ontology-pins.json`, `ocl-vocabulary.ttl` and `brick-extension.nt` under `routines/ontology/`.
  Read namespaces and digests from the pin record (`local` and `oco`, respectively).
- `ENGINE_PIN` is the content of the `ENGINE_PIN` file. `LIBRARY_COMMIT` is the commit the package
  was built from when the sources came with a packaging record (`.cargo_vcs_info.json`) or a
  `.git`, and is absent otherwise: when the packaging record says the sources were modified, and
  for a vendored copy (`cargo vendor`), which keeps neither. A host may require it to equal the
  commit it pinned when it is present, and must not require it to be present.
  `REGISTRY` holds the complete root `registry.json`, including routine metadata.
- `RETIRED_IDS` holds the complete root `retired-ids.json`. `bundle(id)` does not find a retired id.
- Nothing is stable from one commit to the next: the bytes, the content ids and the pin are those
  of the commit. A replay result obtained through the package is a result about that commit, and
  is obtained again after the conversion (L2, L3) and after every advance of `ENGINE_PIN`.

The package holds no routine bundle, no diagram, no playbook and no cluster.
The pull request that first needs one of them adds it here.

| # | Rule | Check |
|---|---|---|
| K-1 | `src/bundles.rs` is exactly what the generator writes: every fault row of `registry.json` in id order, every `points/*.points.json` in family order, the ontology pins and both vocabularies, the registry, the list of retired ids and the engine pin. | `tools/lint/package.py` |
| K-2 | Every fault has its three files and a family dictionary, both vocabularies and their pin record exist, and no directory under `faults/<family>/` holds a card without a registry row. | `tools/lint/package.py` |
| K-3 | The manifest has a `license`, is not marked unpublished and has no dependencies of any kind. | `tools/lint/package.py` |
| K-4 | The `include` list ships root `registry.json` and `retired-ids.json` and covers every embedded file and every file of the package, and matches no `.svg` anywhere in the tree. Cargo reads the patterns as gitignore patterns, so a pattern that matches a directory takes every file under it. Each pattern is anchored and has no `**` and no negation, and holds only the characters `A-Z a-z 0-9 . _ / * -`, so that no bracket, brace, escape, `?` or whitespace is read differently by the check than by cargo. `cargo package --list` names exactly the files of the package, the embedded files and the files cargo writes itself (`Cargo.lock`, `Cargo.toml.orig` and, in a git checkout, `.cargo_vcs_info.json`). | `tools/lint/package.py`; `python3 tools/lint/package.py --cargo`, a gate step, for the listing |
| K-5 | The package builds with no sibling checkout: the listed ids equal the index's fault ids, each bundle is found by id and its dictionary by family, `ENGINE_PIN` and `RETIRED_IDS` equal their files, no retired id is found, and every dictionary, the pin record and both vocabularies match the tracked bytes. | `cargo test --locked`, a gate step |
| K-6 | The package embeds data through `include_bytes!` and `include_str!`, parses none of it and follows no imports. Hosts look up each imported dictionary by its filename stem using the same family lookup and apply P-5. | reader |
| K-7 | A change of bundle layout changes the file names in `tools/lint/package.py` and in the `include` list of `Cargo.toml`, and writes the table again, in the pull request that moves the files. The public functions keep their names. The generator selects `graph.cxf.jsonld` for a converted fault and `rule.cxf.jsonld` for an inherited fault. L3 brings the faults back to one layout. A host tells the two vector forms apart by the vector file's own `schema` value. | reader; K-1 fails until the table is written again, and K-2 and K-4 fail while a name or a pattern is missing |

## Verification

Verification is the gate running [the bar](#the-bar) on every bundle with the pinned `oce` tool.
`.agents/gate.sh` holds the commands in the form CI runs them, and `AGENTS.md` says what CI runs
when. The gate builds `oce` from the engine checkout that
`bash .github/scripts/pinned-sources.sh fetch` places beside this repository at the commit in
`ENGINE_PIN`, with the Rust toolchain that checkout names, so the pin selects the compiler too.

The coverage check requires exactly one verification per registered fault or routine directory.

There is no batch mode: `oce verify` takes one vector file and one graph, and the gate loops over
the bundles the index lists. A bundle that the loop does not reach is not verified, whatever
its card says.

| # | Rule | Check |
|---|---|---|
| X-1 | The gate replays every bundle a registry lists, whatever its status. On every one it runs V-1, V-2 and `oce verify`, which must exit 0. On every bundle whose status is `verified` or `reference` it runs `oce verify` with `--require-mutants-caught` and applies V-4 to V-6. | the gate loop, and a lint that fails unless every registry row is covered |
| X-2 | A scenario that fails, a mutant that survives and a file the engine refuses each fail the gate. | V-3 |
| X-3 | No tool in this repository loads, replays or compares a graph. | `tools/lint/package.py`: no `Cargo.toml`, `Cargo.lock` or `.rs` file is allowed, except the files of [the data package](#the-data-package): the root `Cargo.toml` and `Cargo.lock`, `build.rs`, `src/lib.rs` and `src/bundles.rs`. Graph-handling code in other languages: `reader`. |
| X-4 | Every rule whose card states a `min` has one entry in `evidence/parameter-limits.json`, and the pinned `oce` replays that entry's scenario in Checked execution as the next section says. | `tools/lint/parameter_limits.py`, run by the coverage check |
| X-5 | In Checked execution, the default on a host, the engine refuses no frame of any scenario of a registered bundle. `oce verify` replays each scenario in Reference execution, which carries on a result that is not finite, and again in Checked, and a scenario with a refused frame fails. The receipt names both modes and counts the Checked frames. Mutants and replay witnesses run in Reference only. | V-3, and V-5 for the receipt. The gate step `tools/lint/tests/pinned_checked_refusal.py` shows that `oce verify` exits 1 on a graph that passes in Reference and that only Checked refuses. |

### Divisors at their smallest value

The gate replays one scenario for each rule whose card states a `min`, with the parameter at that
value. A host uses Checked execution, which refuses a frame with a result that is not finite.
`oce verify` shows that for the shipped values (X-5), and this check for the smallest ones, with
`oce replay` in Checked. The replay takes no parameter values at the pin. The tool therefore writes a scratch copy of the rule's
`graph.cxf.jsonld` outside the tree, with the values of those parameters replaced and nothing else
(`AGENTS.md`, standing rule 5). A copy is another graph. Its content id appears nowhere, and what
the gate prints about it gives the content id of the original and the values that were replaced.

One scenario shows that the value does not break the arithmetic. It does not show that the rule still
judges well there: that is what `range_basis` answers. The scenario must reach the division, or the
check shows nothing. The check enforces that with two controls on the same frames:

1. With each parameter in turn at its `min`, and the others at their defaults, the engine executes
   every frame. In a rule with more than one, it does so again with all of them at their `min`. With
   all at their `min`, every output equals `expect`.
2. Control: with one parameter at 0 and the others at their `min`, the engine executes every frame
   before the time in `refused_at_zero` and refuses that frame, because a result is not finite. The
   scenario's numbers therefore reach the division, and only the `min` keeps them from breaking it.
3. Control: with one parameter raised to its default and the others at their `min`, the engine
   executes every frame and at least one output differs from `expect`. The frames therefore lie where
   only the smaller value lets the rule judge, or judge that way. Where the default equals the `min`,
   the parameter is raised to twice its `min` instead.

`evidence/parameter-limits.json` is authored and holds
`{"schema": "ocl/parameter-limits/v1", "rules": [...]}`, in id order. An entry has exactly these keys:

| Key | Meaning |
|---|---|
| `id` | The rule |
| `description` | What the frames show, in words: where the divisor stands, and which quotient decides |
| `inputs` | The rule's `points`, in the order of the columns of `frames` |
| `frames` | One row per frame: the time in seconds, then one value per input. Times increase from 0 |
| `expect` | Output name → its value at each frame, for every output of the card. Worked out from the card's equation by hand, never read from the copy |
| `refused_at_zero` | Parameter name → the time of the frame the engine refuses when that parameter is 0. Its keys are the card's parameters with a `min` |

Every `min` a card states today belongs to a divisor. The pull request that first states a `min` for
another parameter says here how this file treats it.

## Witnesses

A **witness** is gated evidence about a fault rule that the bundle's `vectors.json` cannot carry,
kept in `evidence/<ID>/witnesses/`. The vectors run at one clock, the tick the card is
commissioned at, with every frame present, and some mistakes cannot show there:

- At a clock equal to a register's sample period every frame is a sample instant, so a register
  whose `Sampler` is bypassed passes every scenario the bundle can hold. Only a faster clock, with
  events between sample instants, tells the two apart.
- With every frame present no frame skips a sample instant, so the strict guard never acts, and a
  mutant that removes the guard or its delay passes every scenario too. Only a slower clock, where
  frames skip sample instants and the host fails the card's clock condition, or a replay with a
  dropped frame, tells them apart.

A **clock witness** runs the rule's stamped graph at another clock, states `yFault` and
`yWindowValid` at every frame, and names the mutants it must kill. A **replay witness** runs the
graph on an explicit frame list, each frame a time and the inputs' values, so that it can hold
what no uniform clock holds: an isolated dropped frame, a long gap, a restart at a time other than
0, jittered instants or float noise. It states `yFault` and `yWindowValid` at every frame, and
names the mutants it must kill. The witnesses are decision 6 of the
[event-counter design](https://github.com/jscott3201/open-control-library/blob/development/docs/design/event-counters-under-cdl-event-semantics.md).

A witness is not part of the stamp. The receipt and the card's `verified` block cover
`vectors.json` alone, and the stamp's `mutants` count does not include a witness's mutants. The
gate runs every witness on every pull request and keeps no receipt of one.

```
evidence/
├── witness-deferrals.json      # authored: rules whose witnesses an issue owes (W-10, W-18)
└── <ID>/witnesses/
    ├── clock-<name>.json           # authored: a clock witness, in oce/vectors/v1
    ├── replay-<name>.json          # authored: a replay witness, in ocl/replay-witness/v1
    ├── mutants/<name>.oce          # authored: the rule's graph with one mistake a witness catches
    └── mutants/<name>.cxf.jsonld   # generated from mutants/<name>.oce
```

| File | Origin | How it is made | What checks it |
|---|---|---|---|
| `clock-<name>.json` | Authored. | Written in `oce/vectors/v1`, at the clock the witness runs at. | W-2 to W-7 and W-10; `oce verify` (W-9) |
| `replay-<name>.json` | Authored. | Written in `ocl/replay-witness/v1`, below. | W-2, W-7, W-13, W-14; `oce verify --commission` (W-15, W-16); W-17 |
| `mutants/<name>.oce` | Authored, or written by `tools/sampled_counter.py` (a lane's bypass, and with P > 0 the persistence term dropped). | Written as a bundle mutant is (M-2, M-8). | W-8, W-12; W-18 for `guard_persistence_dropped` |
| `mutants/<name>.cxf.jsonld` | Generated. | `oce emit mutants/<name>.oce --namespace urn:open-control-library:bundle: -o mutants/<name>.cxf.jsonld` | W-8 |
| `witness-deferrals.json` | Authored. | Written in `ocl/witness-deferrals/v1`, below. | W-10, W-18 |

**A clock witness, field by field.** It is one `oce/vectors/v1` document. The engine's format
defines every field; this table says how a witness uses them.

| Field | In a clock witness |
|---|---|
| `clock.step_s` | The host clock period, other than the bundle's (W-4). |
| `clock.horizon_s` | The last frame. The frames are every tick `k · step_s` from 0 to the horizon, all present, as the format generates them. A frame list with a dropped frame, a gap or jitter is a replay witness's, below. A witness that names a bypass or `guard_` mutant runs at least to the bundle's horizon (W-10). |
| `scenarios[].inputs` | Step lists, each value held to the next step. A step takes effect at the first tick at or after it, so an event between two sample instants is a step on a tick that is not a sample instant. |
| `scenarios[].expect` | `yFault` and `yWindowValid` at every tick, with exact `equals` (W-5, W-6). Other outputs may be stated as well. |
| `mutants` | The mutants the witness must kill, each as `mutants/<name>.cxf.jsonld`, at most 256, the engine's bound. The engine resolves a mutant path inside the vector file's folder and never outside it, so a witness's mutants live beside it (W-7). |
| `params`, `envelope` | Absent: a witness runs the stamped graph and is compared exactly (W-5). |

The subject is the bundle's committed `graph.cxf.jsonld`, which G-3 and V-6 already hold to the
stamp.

**A replay witness, field by field.** The engine's vector format runs only on a uniform grid, so a
replay witness is a library format, `ocl/replay-witness/v1`: one JSON object with exactly these
keys, read as strictly as a clock witness (W-13).

| Field | In a replay witness |
|---|---|
| `schema` | `ocl/replay-witness/v1`. |
| `description` | What the frame list shows and where the graph's outputs change, in sentences. |
| `inputs` | The inputs the frames drive, in column order, each `{"name": ..., "type": ...}`: the name of the graph's input as CDL names a connector, and `Boolean`, `Integer` or `Real`. Every input of the graph is listed; the engine refuses a replay that leaves one out (W-15). |
| `columns` | `["t", <each input's name>, "yFault", "yWindowValid"]`, the order of every frame's values. |
| `mutants` | As a clock witness's (W-7). |
| `frames` | From 2 to 65,536 rows, each `[t, <each input's value>, <yFault>, <yWindowValid>]`: the time in seconds, finite and strictly after the previous frame's as a binary64; each input's value of its type, a `Boolean` `true` or `false`, an `Integer` within 32 bits, a `Real` finite; and the two outputs the graph reads at that frame, each `true` or `false` (W-14). A frame left out is a dropped frame; times need not be on any grid, and may begin anywhere, below 0 included. |

The expected outputs are authored and committed, never computed by the lint. The gate writes the
frames into two CSV trend files, the inputs and the stated outputs, each time as its shortest
round trip so the engine reads back the same binary64, and an `oce/commissioning-spec/v1` document
whose one reference maps each point to itself with its type on both sides, has the window from the
first frame to the last, and has no `sampling`. It runs `oce verify --commission <spec> --data
synthetic` once with the bundle's `graph.cxf.jsonld` as the reference and once with each named
mutant. The commissioning verifier replays the frames at their recorded times (its receipt's time
base is `recorded`), loads the reference in Reference execution, and compares a Boolean output
exactly at every frame, by change of value, outside any envelope. A mutant is killed when a stated
output fails a frame; the receipt gives the first time it fails.
The spec, the trend files and copies of the CXFs are written into scratch, because the engine
resolves every path of a spec inside the spec's folder. The trend files and the spec are an
adapter between the library's format and the engine's: the vector format runs only on a uniform
grid. [Engine #1223](https://github.com/jscott3201/open-control-engine/issues/1223) asks for vector
files that carry frames at irregular recorded times, after which a replay witness can be one and
the lint writes nothing but scratch receipts (AGENTS rule 5).

**Which witnesses a rule owes** (W-10). A rule whose card lists the output `yWindowValid` has a
sampled counter and the strict guard, and owes two kinds of witness:

- **A faster clock**, a `step_s` below the bundle's, shows that the rule keeps evaluating at the
  tick's resolution, and kills each lane's bypassed `Sampler` with events off the sample grid. The
  rule's lanes are named by the register mutants `tools/sampled_counter.py` writes for each lane:
  `<lane>_one_stage_short` and `<lane>_one_stage_extra`, listed in `vectors.json`, and
  `<lane>_sampler_bypassed`, which it marks `caught_by: clock-witness`. A lane any of the three
  names must have all three. The bypass is shipped here and named by a faster witness, never listed
  in `vectors.json`, where it would survive (T-5, V-5).
- **A slower clock**, a `step_s` above the bundle's, shows the NO_EVAL: `yWindowValid` false at
  every tick of a scenario. It kills a guard mutant, a mutant whose name begins `guard_`, such as
  the guard removed from a lane's high or from `yWindowValid`. Guard mutants are equivalent at the
  bundle's clock, so they too are shipped here and never in `vectors.json`.

**The persistence term** (W-18). Where the counting lanes run behind a persistence P > 0, the
writer holds `yWindowValid` false for W + Ts + P after a skip, through a second no-skip delay,
`guardNoSkipHeld`, of W + P, which it declares only then. It also writes the mutant
`guard_persistence_dropped`, that delay at W, marked `caught_by: replay-witness`. None of the
witnesses W-10 requires kills it: a faster clock never skips, a slower clock at a multiple of Ts
skips on every frame so neither delay runs out, and at the 61 s clock W-11 recommends the frames
between two skips span less than W + P. Of the eight clocks measured only 60.5 s kills it, and a
60.5 s witness shows no NO_EVAL, so it cannot be W-10's slower witness. A replay with a dropped
frame or a restart kills it, W + Ts after the frame that reads the skip, so a replay witness is
the practical route. W-18 therefore gates it by name: a rule whose `graph.oce` declares
`guardNoSkipHeld` holds the writer's `guard_persistence_dropped`, W-7 requires a witness to name
it, and W-9 or W-16 to kill it. The lint reads the graph's text and the mutant's as lines, in
the forms the canonical printer writes at `ENGINE_PIN`: a blank line, a comment, a statement on
one line, and a block spread over several, whose closing line is `)` alone or `)` and the block's
`@if` guard. It refuses any other line, compares the two texts, and interprets neither. Because a
graph that names `guardNoSkipHeld` anywhere owes the mutant, a layout the lint cannot read is a
refusal, never a pass. A persistence the writer did not write leaves no `guardNoSkipHeld`, and
the lint cannot see it without interpreting the graph, so that case stays a reader rule (W-19).

Both kinds rest on mutants the bundle's vectors cannot kill, so W-12 runs the bundle's own
`vectors.json` with each bypass and guard mutant as its subject and requires every scenario to
pass. A clock witness that names one runs at least as long as the bundle's vectors, so that it can
fill a window: the floor is the horizon of the bundle's `vectors.json`, to which every one of its
scenarios runs, rather than W plus one tick, because the lint reads no window length; a card gives
W only as a parameter under a name of its own. W-10 asks nothing of replay witnesses, and their
frame lists have no such floor: a replay witness shows its mutants killed frame by frame.

**Replay witnesses** kill what no clock witness the rule carries kills. W-12 requires each mutant
a replay witness names to be equivalent at the bundle's clock, like a bypass or guard mutant.
W-17 requires each mutant that only replay witnesses name to survive every clock witness of the
folder: the gate runs each clock witness again with those mutants listed instead of its own, and
a clock witness that kills one must name it, which makes that kill gated by W-9. A mutant both
kinds kill is named by both.

**Deferrals.** `evidence/witness-deferrals.json` lets a rule that owes witnesses land without
them, when an issue owes them; the design lets the three hunting rules land before their
second-clock evidence. It holds `{"schema": "ocl/witness-deferrals/v1", "deferrals": [...]}`, each
entry `{"id": "<ID>", "issue": <N>, "rules": [...]}`: a registered fault rule, the issue in this
repository that owes its witnesses, and the rules the entry defers, `"W-10"`, `"W-18"` or both,
each once and in that order. An entry excuses only the rules it names, so a deferral of the clock
witnesses (W-10) does not excuse a missing persistence mutant (W-18). An entry is refused when its
rule is not a registered fault, is listed twice, or does not list `yWindowValid`, and for each
rule it names that the rule's witnesses already meet, so the list names only what a rule owes and
lacks. The lint prints every entry and its rules on every run. The list is empty while no rule is
deferred.

| # | Rule | Check |
|---|---|---|
| W-1 | `evidence/<ID>/witnesses/` exists only for an `<ID>` that `registry.json` lists as a fault, whose row gives the path `faults/<family>/<ID>`, holding `vectors.json` and `graph.cxf.jsonld`. No witness folder lies at another depth under `evidence/`, no entry named `witnesses` is anything but a folder, no folder under `evidence/` is a symbolic link, and no file named `clock-*.json` or `replay-*.json` lies outside a witness folder. | `tools/lint/witnesses.py` |
| W-2 | The folder holds only clock witnesses, `clock-<name>.json`, replay witnesses, `replay-<name>.json`, each `<name>` matching `[a-z0-9][a-z0-9_]*` and at most 64 characters, and a folder `mutants/` whose files are named as M-1 names a mutant's, the name at most 128 characters. It holds at least one witness of either kind, and no entry is a symbolic link. | `tools/lint/witnesses.py` |
| W-3 | A clock witness is one UTF-8 JSON object of at most 4 MiB, the engine's bound for a vector file, nested at most 128 levels deep, with no repeated key, no half of a surrogate pair and no number that is not a finite binary64 (`NaN`, `Infinity`, `1e999` and an integer past binary64's range are refused), and its `schema` is `oce/vectors/v1`. | `tools/lint/witnesses.py`; `oce verify` reads it strictly (W-9) |
| W-4 | Its `clock.step_s` differs from that of the bundle's `vectors.json`, and its horizon is a tick of its clock. | `tools/lint/witnesses.py` |
| W-5 | It has no `params`, at the set level or in a scenario, and no `envelope`. Every window has `equals`, and none has `within`, `of` or `when`. | `tools/lint/witnesses.py`; the receipt's `comparison.mode` is `exact` (W-9) |
| W-6 | It has at least one scenario. Every scenario states `yFault` and `yWindowValid`, each as a Boolean, at every tick from 0 to the horizon: the windows of each output together contain every tick, counted as the engine counts them (tick k is `k · step_s` in binary64). | `tools/lint/witnesses.py` |
| W-7 | The `mutants` list of a clock or replay witness names at least one mutant and at most 256, each once, as `mutants/<name>.cxf.jsonld`, with a one-sentence `description` (M-4). The mutants the folder's witnesses of both kinds list are exactly the pairs `mutants/<name>.oce` and `mutants/<name>.cxf.jsonld` it holds: none is listed and missing, and none is held and listed by no witness. | `tools/lint/witnesses.py` |
| W-8 | Each mutant is canonical and valid, its CXF equals what `oce emit mutants/<name>.oce --namespace urn:open-control-library:bundle:` writes, and its root is the bundle's sequence (M-2, M-3). | `tools/lint/witnesses.py --oce`: `oce fmt --check`, `oce validate`, `oce emit` and a byte comparison |
| W-9 | `oce verify clock-<name>.json --subject <bundle>/graph.cxf.jsonld --require-mutants-caught` exits 0. The receipt it writes into scratch, read as V-5 reads one, is an exact vector receipt that passed with no load warning, and every listed mutant in it was caught by an expectation, `value-mismatch` or `diagnostic-missing` (M-5, M-6). A scenario that fails, a mutant that survives and a file the engine refuses each fail the gate (X-2). | `tools/lint/witnesses.py --oce` |
| W-10 | A rule whose card lists the output `yWindowValid` has a witness folder, unless an entry of `evidence/witness-deferrals.json` defers W-10 for it. Its lanes are each `<lane>` named by a `mutants/<lane>_one_stage_short.cxf.jsonld` or `mutants/<lane>_one_stage_extra.cxf.jsonld` that the bundle's `vectors.json` lists, or by a `<lane>_sampler_bypassed` mutant in the folder; it has at least one, and the bundle's `vectors.json` lists both stage mutants of each. One witness whose `step_s` is below the bundle's names `mutants/<lane>_sampler_bypassed.cxf.jsonld` for every lane. One witness whose `step_s` is above the bundle's has a scenario that states `yWindowValid` false at every tick, and names a mutant whose name begins `guard_`. Any clock witness that names a `<lane>_sampler_bypassed` or `guard_` mutant runs to at least the `clock.horizon_s` of the bundle's `vectors.json`. Replay witnesses count toward none of this. W-9 then requires each named mutant killed, and W-12 each of those mutants equivalent at the bundle's clock. A deferral names a registered fault that lists `yWindowValid`, at most once, and the rules it defers, each of which the rule does not meet. | `tools/lint/witnesses.py` |
| W-11 | A rule's slower witnesses include, beside one at an integer multiple of the sample period Ts, one at a clock just above Ts, about 1.02 × Ts (61 s for a 60 s Ts). At an integer multiple every frame skips a sample instant, so the guard's delay never runs out and only a guard removed dies; just above Ts a skip comes once in many frames, and a guard whose delay is removed or halved reads valid in the frames between skips where the graph does not. Each scenario's `description` says what it shows. | reader |
| W-12 | Each mutant in the folder named `<lane>_sampler_bypassed` or `guard_…`, the mutants W-10 relies on, and each mutant a replay witness names, is equivalent at the bundle's clock: `oce verify <bundle>/vectors.json --subject mutants/<name>.cxf.jsonld` exits 0, every scenario of the bundle passing with the mutant as its subject. A mutant the bundle's own vectors kill belongs in `vectors.json` and is refused here. | `tools/lint/witnesses.py --oce` |
| W-13 | A replay witness is one UTF-8 JSON object of at most 4 MiB, read as W-3 reads a clock witness, with exactly the keys `schema`, `description`, `inputs`, `columns`, `mutants` and `frames`. Its `schema` is `ocl/replay-witness/v1` and its `description` is not blank. `inputs` lists from 1 to 256 inputs, each an object of exactly `name`, matching `[A-Za-z_][A-Za-z0-9_]*` and at most 128 characters, never `t`, `yFault` or `yWindowValid` and never repeated, and `type`, one of `Boolean`, `Integer` and `Real`. `columns` is `t`, the inputs' names in their order, `yFault` and `yWindowValid`. | `tools/lint/witnesses.py` |
| W-14 | `frames` holds from 2 to 65,536 rows, each a list of one value per column. Each `t` is a finite number, read as a binary64, strictly greater than the previous frame's. Each input's value is of its type: `true` or `false`; an integer from −2³¹ to 2³¹ − 1; a finite number. `yFault` and `yWindowValid` are each `true` or `false` at every frame. The frames are not the ticks `k · step_s` of the bundle's clock from 0 with none dropped: such a run is one the bundle's `vectors.json` can state as a scenario, as W-4 refuses a clock witness at the bundle's step. | `tools/lint/witnesses.py` |
| W-15 | `oce verify --commission` of the frames on the bundle's `graph.cxf.jsonld` exits 0. Its receipt is a commissioning receipt that passed, on the `recorded` time base, with no load or run warning; it executed every frame and refused and substituted none; and `yFault` and `yWindowValid` are each a `boolean` output that passed, compared at every frame, none masked or uncovered. A spec the engine refuses, such as an input of the wrong type or one the graph lacks, fails the gate. | `tools/lint/witnesses.py --oce` |
| W-16 | Each mutant a replay witness names is killed by it through an expectation: `oce verify --commission` with the mutant as the reference exits 1, every frame executed and none refused or substituted, and `yFault` or `yWindowValid` fails a frame. A mutant that matches every frame survives and fails the gate; a run the engine refuses, or one with a refused frame, kills nothing. | `tools/lint/witnesses.py --oce` |
| W-17 | Each mutant that replay witnesses name and no clock witness names survives every clock witness of the folder. `oce verify` runs a copy of each clock witness that names those mutants instead of its own, and its receipt is the judge, whether the run exits 0 or 1: it passed on the graph, it scores exactly those mutants, in their order, and it scores each of them `survived`. Any other exit is a refusal and fails the gate. A clock witness that kills one names it, and W-9 then gates that kill. | `tools/lint/witnesses.py --oce` |
| W-18 | A rule whose card lists `yWindowValid` and whose `graph.oce` declares the block `guardNoSkipHeld`, the held no-skip delay `tools/sampled_counter.py` writes only for a persistence P > 0, holds `mutants/guard_persistence_dropped.oce` and its CXF in its witness folder, unless an entry of `evidence/witness-deferrals.json` defers W-18 for it. A rule with no witness folder owes it too. The mutant's text is the graph's with only the `guardNoSkipHeld` statement changed, to the parameters of the `guardNoSkip` statement: the held delay runs W instead of W + P, the mutant the writer writes. Every other line is the graph's, in its order, comments and blank lines included; the boundary records are left out of both (G-11), and only the `guardNoSkipHeld` statement is compared on one line, whatever its layout. The lint fails closed: a `graph.oce` whose text names `guardNoSkipHeld` anywhere, in a comment or a record too, owes the mutant, and is refused unless the lint finds `guardNoSkipHeld` and `guardNoSkip` each declared exactly once; a line of the graph or the mutant it cannot classify is refused, and no deferral excuses either refusal. W-7 then requires a witness to name the mutant, and W-9 or W-16 to kill it. | `tools/lint/witnesses.py` |
| W-19 | A rule with a persistence on its counting lanes' path that `tools/sampled_counter.py` did not write, so that its graph declares no `guardNoSkipHeld`, has a witness that names and kills a mutant dropping only that persistence, as W-18 requires of a written one. The lint cannot tell such a persistence from the rest of the graph without interpreting it (AGENTS rule 5). | reader |

Every refusal is one line that names the file and the rule.

The gate step `tools/lint/tests/pinned_clock_witnesses.py` runs these rules on a fixture: the
sampled-counter writer's PMP-0004 graph (60 s × 60) with its two stage mutants, a `vectors.json`
holding the faster witness's two bursts on the 60 s grid, the three witnesses in
`tools/lint/tests/fixtures/clock_witnesses/PMP-0004/`, and three planted guard mutants. The
bundle's vectors pass on the bypass and on each guard mutant (W-12). The 30 s witness kills
`start_sampler_bypassed` through `yFault`, at 7830 s on a burst that spans exactly W off the sample
grid. The 300 s witness kills the two guards removed, and the 61 s witness the delay removed. A
planted mutant that survives, a mutant the bundle's vectors kill, a wrong expectation, a stale,
non-canonical or invalid mutant, a failed emit, a mutant of another sequence or with another
boundary, and a rule whose bypass mutant is swapped for another each fail the gate.

**Guard mutants at each clock.** The same gate step pins every cell of this table
(`test_guard_mutants_at_each_clock`): five guard mutants at eight clocks, on the slower witnesses'
starts (five 5 min starts, 1500 s apart) to the first tick at or after 14400 s. A cell gives the
output and first tick at which the mutant is caught. The last two mutants are planted for this
table only and shipped nowhere.

| Guard mutant | 30 s | 60 s, the bundle's | 60.5 s | 61 s | 90 s | 100 s | 120 s | 300 s |
|---|---|---|---|---|---|---|---|---|
| `guard_removed_from_start_high` | survives | survives | survives | survives | survives | survives | `yFault`, 7560 s | `yFault`, 7500 s |
| `guard_removed_from_valid` | survives | survives | `yWindowValid`, 7260 s | `yWindowValid`, 3660 s | 3600 s | 3600 s | 3600 s | 3600 s |
| `guard_delay_removed`: the `TrueDelay` at 0 s | survives | survives | `yWindowValid`, 7320.5 s | `yWindowValid`, 3721 s | 3690 s | 3700 s | survives | survives |
| the delay halved, 1800 s | survives | survives | `yWindowValid`, 9135.5 s | `yWindowValid`, 5551 s | survives | survives | survives | survives |
| the delay one Ts short, 3540 s | survives | survives | `yWindowValid`, 10890 s | survives | survives | survives | survives | survives |

The graph reads `yWindowValid` false at every tick at 61 s and slower. At 60.5 s one frame in 120
skips a sample instant, the frames between two skips span about 7200 s, more than W, and the graph
reads valid between skips, from 3630 s to 7199.5 s and from 10950.5 s. A witness there shows no
NO_EVAL, but it is the one clock in the table that kills a delay one Ts short.

**Replay witnesses on the fixtures.** The gate step `tools/lint/tests/pinned_replay_witnesses.py`
runs the replay rules on two trees. The first is the clock fixture above with the six replay
witnesses in `tools/lint/tests/fixtures/replay_witnesses/PMP-0004/` and three more planted guard
mutants: the delay one Ts short (3540 s) and one Ts long (3660 s), and the guard's index shifted
by exactly K + 0.5 cells, without its δ = 10⁻⁶ cell lead over the engine's lattice tolerance. The
second is PMP-0004's lane behind a 900 s persistence, written by `tools/sampled_counter.py`, with
the three clock and two replay witnesses in
`tools/lint/tests/fixtures/persistence_witnesses/PMP-0004/`. There the guard's flag reads a second
`TrueDelay` of W + P = 4500 s. The folder holds the writer's `guard_persistence_dropped`, the
flag's delay at W, which W-18 requires, and six planted mutants: the guard removed from the high
or from the flag, the flag's delay at 0 s, the high's delay at 0 s (`guard_gate_delay_removed`),
and the flag's delay at W + P − Ts and at W + P + Ts. Each cell gives the output and the first
frame at which the replay kills the mutant; a mutant not named by that replay has no cell.

| Replay (P = 0) | Frames | Graph's `yWindowValid` true | Kills |
|---|---|---|---|
| `replay-dropped_frame`: 0 s to 14400 s every 60 s, 6000 s dropped while an alarm stands | 240 | to 5940 s; from 9720 s | removed from the high, `yFault` 6060 s; removed from the flag 6060 s; delay removed 6120 s; delay one Ts short 9660 s; one Ts long 9720 s |
| `replay-long_gap`: no frame from 6060 s to 9540 s | 242 | to 6000 s; from 13260 s | removed from the high, `yFault` 9600 s; removed from the flag 9600 s; one Ts short 13200 s; one Ts long 13260 s |
| `replay-restart`: from 50000 s, without a snapshot | 241 | from 53720 s, W + 2 Ts after the restart | removed from the flag 53600 s; delay removed 53600 s; one Ts short 53660 s; one Ts long 53720 s |
| `replay-jitter_half_tick`: within 29 s of each half tick, from 59 s | 241 | from 3779 s, W + 2 Ts after the first frame | removed from the flag 3659 s; delay removed 3659 s |
| `replay-jitter_across_grid`: within 1 s of each sample instant | 241 | never | removed from the flag 3661 s |
| `replay-float_noise`: 1e-8 s around each sample instant | 241 | from 3599.99999999 s | index without its lead, 3599.99999999 s |

| Replay (P = 900 s) | Graph's `yWindowValid` true | Kills |
|---|---|---|
| `replay-dropped_frame` | to 5940 s; from 10620 s, W + Ts + P after the frame that reads the skip | high's delay removed, `yFault` 7020 s; persistence dropped 9720 s; W + P − Ts 10560 s; W + P + Ts 10620 s |
| `replay-restart` | from 54620 s | persistence dropped 53720 s; W + P − Ts 54560 s; W + P + Ts 54620 s |

Every kill but those marked `yFault` is through `yWindowValid`. Four mutants here survive every
clock the tables measure but one: the delay one Ts short and the persistence dropped or shifted a
Ts each die only at 60.5 s, where the frames between two skips span about 7200 s. The
persistence tree's mutants at each clock, on the slower witnesses' starts
(`test_persistence_term_at_each_clock`):

| Mutant (P = 900 s) | 30 s | 60 s | 60.5 s | 61 s | 90 s | 100 s | 120 s | 300 s |
|---|---|---|---|---|---|---|---|---|
| `guard_persistence_dropped`: the flag's delay W | survives | survives | `yWindowValid`, 10950.5 s | survives | survives | survives | survives | survives |
| the flag's delay W + P − Ts | survives | survives | `yWindowValid`, 11797.5 s | survives | survives | survives | survives | survives |
| the flag's delay W + P + Ts | survives | survives | `yWindowValid`, 11858 s | survives | survives | survives | survives | survives |
| `guard_gate_delay_removed`: the high's delay 0 s | survives | survives | survives | survives | survives | survives | survives | survives |

Two mutants die at none of the eight clocks measured, on those starts, and the gate pins both
rows: the guard's index without its lead (`test_tolerance_lead_at_each_clock`) dies only on float
noise, and the high's delay removed only once a skip lands while an alarm stands. The gate passes
both trees, and the persistence tree with `guard_persistence_dropped` named by the dropped-frame
replay alone. A mutant a replay does not kill, the persistence term dropped named only by the 61 s
witness, a wrong expectation, a replay or a mutant run the engine refuses, a replay-named mutant
the bundle's vectors kill, and a replay-only mutant a clock witness kills each fail it. A Real and
an Integer input replay as the gate writes them.

**Other files under `evidence/<ID>/`**, outside `witnesses/`, are supplemental records that a
person replays by hand, such as the commissioning replays in `evidence/RTU-0002/`. No gate runs
them, and no stamp rests on them; a card's `validation` record may.

## Supplemental verification

`tools/routines/reference.py` generates expectations for 16 zone-state and 324 airflow-setpoint
matrix cases and runs them with pinned `oce verify`. Only the two routines' 21 authored scenarios
count toward their stamps. The routine lint separately requires the deployment registry to be empty.

`tools/simharness/` generates `oce/vectors/v1` inputs and uses the same pinned tool.
The dataset harness requires per-tick outputs to compute alarm episodes and detection latency;
a verification receipt cannot supply them. The gate replays the synthetic FPU fixture with
`oce replay` once per independent segment. The harness accepts only the expected graph content
id, complete timestamps, observed frames (status 0) and one Boolean `.yFault` column.

## Open dependencies

At `ENGINE_PIN` (`3bb265e6`, engine version `0.14.0`) the authoring and vector formats, canonical content id, mutant
scoring, receipts, `oce verify`, `oce replay`, `oce id`, `oce import`, loaded CXF export,
`oce doc --json`, `oce bind`, the `S231#` vocabulary and the
`derived_from` spelling are implemented. The gate consumes those features from the pin;
no contract here relies on an unpinned engine branch. The routines were written by hand,
without importing `hasInstance`. Port spelling follows the pinned catalog (G-5).
`oce verify` replays the subject in Reference execution and again in Checked, the host default
(X-5). Its mutants run in Reference only, and so does the reference that
`oce verify --commission` replays.

| Dependency | Library boundary |
|---|---|
| Authoring features and enum ports (engine #487, #465) | The library uses scalar, unconditional routine boundaries. Modes use Integer codes as declared on the card. A broader profile needs a contract change. |
| Banded and conditional comparisons (engine #741), file-backed series (#685) | `within`/`of` and `when` are available at the pin. Stamped bundles still require exact comparison; the separate generated matrix can name a band. No bundle ships file-backed series or a `reference/` directory. |
| Registry index and `oce fetch` (engine #515, #990) | The pin supplies the registry schema, reader and `oce fetch` (engine #998). |
| Engine release-gate replay and vendored conformance cases (engine #516, #517) | These consume library evidence, not the other way around. |

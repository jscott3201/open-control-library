# Offline binding: what goes in, what comes back

**Offline qualification at the reviewed Engine pin.** [Library #255](https://github.com/jscott3201/open-control-library/issues/255)
under [#204](https://github.com/jscott3201/open-control-library/issues/204) and
[Engine #1113](https://github.com/jscott3201/open-control-engine/issues/1113) share
this contract. The [owner chose explicit triples](https://github.com/jscott3201/open-control-library/issues/255#issuecomment-7784966148).
The [reviewed plan](https://github.com/jscott3201/open-control-engine/blob/0462b0c5aef9fb006d9a84e55ffc19e9b2033040/docs/design/brick-binding.md)
asks one question per required input: **which point, if any, can we justify?**
AHU-0031 has four plausible points but only three justified matches. The fourth blocks a plan.

The Library describes a synthetic site. The pinned Engine checks the evidence and reports
its choices, including why it rejected alternatives. Only the Library sees the
independently written answers. Start with [the four-point example](#worked-baseline-ahu-0031);
the tables below specify the revision-1 exchange.

## Freeze the evidence first

At [Library 5ce3e70e](https://github.com/jscott3201/open-control-library/tree/5ce3e70e)
(`ENGINE_PIN` `7be709bc`), take one synthetic baseline per registered bundle.
Count `(bundle, expanded input IRI)` once, not sinks. Reconcile card points through
the family and direct imports only (defining dictionary supplies namespaces and
equipment), or routine interface inputs, with root CXF `S231:hasInput` and the
required keys of `oce doc --json`. Exclude children, outputs and mutants. All
376 uses are unlisted. The [source mapping](https://github.com/jscott3201/open-control-library/blob/5ce3e70e/docs/design/semantic-source-mapping.md)
accounts for 367 uses of 179 rows in 137 faults (182 confirmed, 162 provisional,
23 unspecified) and nine uses in two reference routines. This counts inputs, not matches.

An independent Library author wrote the answers by hand. Two reviewers cleared
the baselines and 110 controls at `376f320` **before Engine implementation or
comparison**. The [fixture key](../../tools/lint/tests/fixtures/binding/README.md)
records the freeze: exact bytes for 139 baseline and 22 site requests and
their private answer envelopes, plus 88 separately locked detached controls.
The latter need Engine subjects or private seams; they are not wire requests.
The 367 fault uses have 164 determinate and 203 insufficient decisions; all
nine routine uses are insufficient. Neither group has an ambiguous or
incompatible baseline decision. Only 22 fault plans are eligible.

Neither annotation round trips nor producer output supply answers.
Only Library tests open them.

## Qualification against the pinned Engine

The [independent freeze](https://github.com/jscott3201/open-control-library/tree/a33e7a54343699719ef4fc425517bcbcb21e6900)
precedes [Engine #1122](https://github.com/jscott3201/open-control-engine/pull/1122).
At that squash (`2fc24871`, still 0.12.0), all 376 unlisted required keys
reconcile by path to `oce doc --json`. Re-emitting 139 graphs and 501 mutants,
replaying all 1,885 scenarios and comparing fresh receipts and stamps left
the registered files and registry byte-identical. Only the engine commit in
`ENGINE_PIN` and the generated package constant changed among pin-dependent data.

At Engine `00ee4ddd` (0.13.0), pinned for #310, a request names each source by
path and digest alone (#284), and the engine's content id leaves out state
layout ([Engine #1234](https://github.com/jscott3201/open-control-engine/issues/1234)).
Re-emitting 139 graphs and 522 mutants and replaying all 1,912 scenarios moved
every content id and changed no verdict, output, scenario, mutant score or
warning. All 161 requests moved, every answer body is byte-identical, and the
counts did not change.

#209 and #241 replaced four fan rules with eight that read the same points. The table
holds the counts since then: four more fault cases, eight more inputs, all determinate,
and four more eligible plans.
#363 replaced RTU-0002's return air temperature, which is confirmed, by its mixed air
temperature, which is provisional. So one determinate decision became insufficient.

| Group | Cases | Inputs | Determinate | Insufficient | Incompatible | Ambiguous | Eligible plans |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Verified faults | 141 | 375 | 201 | 174 | 0 | 0 | 45 |
| Reference routines | 2 | 9 | 0 | 9 | 0 | 0 | 0 |
| Registered-subject controls | 22 | 74 | 39 | 26 | 7 | 2 | 2 |
| Detached controls | 88 | 115 | 27 | 41 | 47 | 0 | 20 |

The verified faults had 164 determinate and 203 insufficient decisions and 22
eligible plans at the freeze. The registered-subject controls had 11 determinate
and 54 insufficient decisions. The fixture's
[re-freezes](../../tools/lint/tests/fixtures/binding/README.md#re-freezes) list
each answer that a mapping review has changed since.

The [consumer](../../tools/lint/tests/binding_qualification.py) checks the
20 frozen files together (SHA-256 of sorted `sha256␠␠repo-path LF` lines:
`1a9c0cb204ae7a7cbe3b2a1ac809c5a2928f145c810f290f7775aedc27b0bf3d`).
It sends only subject, public request ([without its empty `provided` table](#the-provided-table-is-ahead-of-the-pin))
and pinned index to `oce bind`. It
compares the exact result, ordered refusal findings and exit twice for 250
cases: original, then reversed triples, host rows and proposal rows. It rejects
missing, extra, duplicate, reassigned or altered decisions, witnesses and plans.
An untrusted index even with a matching request hash, stale subject digest,
duplicate key and dangling method must fail atomically. For exits 0, 1 and 2,
the consumer checks JSON stdout byte for byte: literal UTF-8, sorted keys,
two-space indentation and exactly one final LF.

For 85 detached requests, [23 test-only subjects](../../tools/lint/tests/binding_subjects)
use the public declaration keys in input order as filenames. Each input drives
a block solely to make it required. The [input checks](../../tools/lint/tests/binding_inputs.py)
compare literal records, quantity, scale, kind and bounds to the public tables,
then check effective domains. Six fan variants have different bytes and one
computation identity. `fixture` cites `commissioning.txt` by path and digest.
The consumer independently verifies its raw SHA-256
`f0ae3d40d6ee2a3ead49449b59a37aa294f1a91f5cc427aa71c302557d033aef`
without fetching history, even if the aggregate listing changes.
`g` cites the subject's path and raw CXF digest. Fresh emission, the
checkout and `git show` at the checked-out commit must agree. These
ephemeral requests never replace frozen data.

The remaining three cases compare separate `detached_native_enum_reports`
results from the pinned `oce-bind` private test. The closed public catalog
has no synthetic Enum `Mode`; these are not wire cases. Engine equipment
tests exercise cycles and shared paths privately. The gate requires all three
named traversal controls to report a pass, including the visited-edge charge
test. No synthetic hierarchy enters the public index.
Eligibility here proves neither installed wiring
nor permission to run a controller.

### The `provided` table is ahead of the pin

Every frozen request has the [`provided`](#inputs-that-the-host-provides) table
([#345](https://github.com/jscott3201/open-control-library/issues/345)). The reader at
`ENGINE_PIN` (0.13.0) does not know it and refuses the whole request with `unknown`.
[Engine #1273](https://github.com/jscott3201/open-control-engine/issues/1273) adds it. Until the
pin reaches that change:

* **The Engine reads a projection.** One function,
  [`engine_request`](../../tools/lint/tests/binding_projection.py), removes the table from a
  frozen request, and only when the table is empty. The Engine's 250 answers are evidence about
  these projections. The 165 projected requests are byte for byte the requests that were frozen
  before the table existed.
* **There are two digests.** The frozen requests and the projected ones have a lock each, and the
  report of the consumer names both. An answer envelope binds the frozen request.
* **A table with rows is never projected.** The 42 [provided controls](#provided-controls) are
  **not yet qualified on an Engine**. Only this document stands behind their answers. A
  [separate check](../../tools/lint/tests/binding_provided_review.py) works each answer out
  again from the frozen request and the raw records of its subject.
* **Neither can outlive the pin.** The consumer also sends the pinned Engine one frozen request
  as it is, and every provided control. It fails unless the Engine answers each with exactly
  `invalid-request`, `unknown`. The [fixture key](../../tools/lint/tests/fixtures/binding/README.md#the-provided-table-and-the-pinned-engine)
  says what to do then.

## Three inputs to the producer

Supply one emitted CXF file, one UTF-8 JSON request and one verified index. No
paths inside the request are followed. Below, braces list exact object fields,
brackets within a row denote a tuple, and plural collections are arrays. Use
expanded absolute IRIs, byte-exact after JSON decoding; no prefixes, blank nodes,
literals in triples, imports, inference or general RDF reader in Engine.

1. Load the CXF and check its raw SHA-256 and expanded root against the request.
   Join `required_inputs()` by exact path to roles and declaration evidence, even
   when listing is off. A missing claim is a decision gap, not permission to drop
   a key. Computation identity alone does not protect records.
2. Request `{schema:"oce/bind/v1",scenario,bundle,root,cxf_sha256,index_sha256,
   sources,triples,host,proposals}`. Scenario and bundle are nonempty strings.
   Sources are `[id,path,sha256]` (64 lowercase hex; all hashes below are
   raw-byte SHA-256 in that spelling). Library verifies
   these files at freeze. Baseline sources resolve in this Library. Only the
   `zone-damper` and `fan-damper` controls add `stroke`, resolved at the
   [pinned Ontology release](https://github.com/jscott3201/open-control-ontology/blob/3fcde558b71e05a68a8fc29bbb829bd22198f3da/third_party/Brick.ttl#L13287-L13292)
   (`oco.repository` and `oco.commit` in `routines/ontology/ontology-pins.json`,
   path `third_party/Brick.ttl`, raw Brick hash below). The separately pinned
   commissioning text chooses relative opening from that definition. VAV-0005
   itself has no cited required quantity. Triples are `[id,subject,predicate,object]`; allow only
   RDF `type` (instance → class), Brick `hasPoint` (owner → point), `hasPart`
   (owner → part) and `feeds` (server → served). No inverse or transitive inference.
   Instance endpoints declare site nodes; type objects are class IRIs. Proposals
   are `[input,[point,…]]`, at most one list per required input; absent means
   discover, present means evaluate exactly that list, even `[]`. An input with a
   `provided` row has no list and is not discovered.
3. Index `{schema:"oce/equipment/v1",brick_sha256,oco_sha256,edges}`. Outside
   Engine, verify [the pins](https://github.com/jscott3201/open-control-library/blob/5ce3e70e/routines/ontology/ontology-pins.json)
   including Brick 1.5.0, [OCO 3fcde558 upstream manifest](https://github.com/jscott3201/open-control-ontology/blob/3fcde558/pins/upstream.json)
   and these raw files:

| Field | File | SHA-256 |
| --- | --- | --- |
| `brick_sha256` | Brick 1.5.0 `Brick.ttl` | `f665c93e5426a66257a8f34173ceb87a4674b9b15286e0390a5a61cfb905f8a9` |
| `oco_sha256` | OCO `dist/brick-extension.nt` = Library `routines/ontology/brick-extension.nt` | `7a210a0df063cc3592bd677dbee8e8ba16a061a5fd23c2e2b182d798b8933ee7` |

From their union keep each explicit IRI `rdfs:subClassOf` pair `[child,parent]`
once iff `parent` reaches Brick `Equipment` in zero or more such steps. Keep a pair
too if `parent` reaches `oco:SoftwareSignal` in the same way, unless `child` is
`oco:DerivedSignal` or reaches it by any path. The pinned files have no such pair: all 26
classes below `oco:SoftwareSignal` are `oco:DerivedSignal` or stand below it. Refuse to
build an index if a class reaches both `Equipment` and `oco:SoftwareSignal`, because the
equipment pair of a derived signal could then lead to `oco:SoftwareSignal`; no pinned class
does. No closure edges. Sort by child then parent in decoded UTF-8 byte order. Encode
keys `brick_sha256,edges,oco_sha256,schema` in that order, compact UTF-8 JSON
without BOM, literal Unicode, no optional escapes, one final LF.
Independent regeneration agreed on **49,390 bytes, 442 edges, 369 distinct
children**. The frozen `index_sha256` is
`4c862d90558179af2cd6eb06cd6d9bb59ea7885bc4aab7301ca918e74c1ab7b4`,
over the entire encoded index including the final LF. It is distinct from
both raw source hashes above. By [owner decision](https://github.com/jscott3201/open-control-library/issues/255#issuecomment-7785349753),
both embedded producer and CLI must ship that digest and both source hashes. Require
the supplied bytes' digest and request `index_sha256` to equal the shipped digest,
and both fields to match shipped hashes. No override or site subclass edges.
A pin change needs a reviewed producer update. Synthetic cycles enter only a
private traversal unit test, never either public entry point.

### Host facts, separate from triples

`host` has exactly these arrays, empty when unused; a missing one is `malformed`.
The canonical bytes sort the keys, so `provided` stands between `populations` and
`scope`. IDs are nonempty strings
unique across sources, triples and host rows; reserve the prefix `index:`.
Input means expanded required subject. A derivation row declares its output
IRI as a site node; it still needs explicit type and domain. References to
scope rows use their IDs. `yes` below is a JSON Boolean, never a default.

| Array | Row and meaning |
| --- | --- |
| `scope` | `[id,kind,node]` selects a `unit`, `site`, `space`, `device` or `loop` by instance IRI. |
| `uses` | `[id,input,context,anchor,served,required_fields,engineering,source_ids,quantity_refs,scale_refs]` — one per required path. The three scope IDs are independently nullable. |
| `domains` | `[id,point,domain,engineering]` describes delivered values. |
| `constraints` | `[id,relation,scope_id,inputs,source_ids]` requires `pair`, `role` or `distinct` over ordered uses, in a shared context. |
| `pairings` | `[id,constraint_id,points,yes]` affirms or denies that ordered tuple in the constraint scope. `distinct` instead tests different IRIs directly. |
| `service` | `[id,server,served_scope_id,yes]` affirms or denies service, including service to a space. |
| `populations` | `[id,scope_id,members]` declares the complete commissioned set of member IRIs. |
| `feedback` | `[id,population_id,member,yes]` says whether feedback is installed for that member. |
| `methods` | `[id,input,method,aggregate,alternatives,source_ids]` — at most one per input; method `["function",IRI]` or `["computation",text]`; Boolean `aggregate`; alternatives `[branch,fallback,classes]` unique by branch. |
| `derivations` | `[id,output,scope_id,method_id,population_id,groups,source_ids]` — one commissioned recipe per output, nullable population; groups `[member_or_null,branch,fallback,points]`. |
| `provided` | `[id,input,["computation",text],source_ids]` — at most one per input: the host computes it, and no building point stands behind it. See [below](#inputs-that-the-host-provides). |

`source_ids` cite the CXF, card and defining dictionary or interface on each use.
Constraints, methods and recipes cite their own obligations, including the
recipe's branch, population and fallback policy. Citations do not prove delivery.

### What the host must establish

Check `equipment` against the **context** type, never the point's owner by
default. No context is inherited from a consuming family on import. For context
and component types only, [N-B7](https://github.com/jscott3201/open-control-engine/issues/1092#issuecomment-7755755676)
allows equality or upward traversal in the verified index. Require an explicit
`owner hasPoint point` for direct inputs. Check these relations:

| Selector | Owner and scope |
| --- | --- |
| Absent | Owner is the stated anchor, even when that is a loop. Never default to context. |
| `site` / `space` | Owner is the anchor of that kind. |
| `own equipment` | Owner is the anchor and has the component type. |
| `part` | Anchor `hasPart` owner of the component type. |
| `serving equipment` | Owner has the component type and serves `served`; no part edge required. |
| `role` | Direct owner is the anchor; require a `role` constraint and reviewed tuple implementing the whole `binds` instruction, also for derived roles. |

For any non-null served scope check owner service (`part`: anchor service)
by `feeds` or positive `service`. A negative for that same relationship disproves
it; service elsewhere alone does not. For the use's selector, a different owner
or part parent with no match is `wrong-scope`; no link is `missing-ownership`.
Recipe **source** ownership is a separate test below.
Null where context, anchor or served scope is required gives `missing-scope`.
Constraint scope identifies the shared instance, not every point's owner.
For example, HW-0003's site OAT and loop-serving pump both have Boiler context;
the site owns OAT, the pump owns proof. CHW-0003's DP setpoint has Chiller
context and loop anchor. The imported zone reading uses its own space.

### Required versus delivered values

Use the [native domain shapes](https://github.com/jscott3201/open-control-engine/blob/2fc248710b028aa5656e33e05a996dbf603b7d40/crates/leverage/oce-cli/engineering.md#reading-the-reports).
Join `engine.io().required_inputs()` (`InputDefinition.value_type,min,max`)
by exact `path` to [`engine.topology().boundary_inputs`](https://github.com/jscott3201/open-control-engine/blob/2fc248710b028aa5656e33e05a996dbf603b7d40/crates/oce-api/src/topology.rs#L69-L119)
(`DeclaredInput.quantity,unit`). Use effective spellings, never a sink,
list position or [display unit](https://github.com/jscott3201/open-control-engine/blob/2fc248710b028aa5656e33e05a996dbf603b7d40/crates/oce-api/src/io.rs#L108-L122).
Require the same delivered kind and a contained range; null Real endpoints
mean unbounded. Native Enum requires identical class and ordinal range.
`engineering` on both sides is `[quantity,scale,qudt_unit,enum]`, nullable
entries; the last is `[identity,[[code,id,symbol],…]]` in declared order.
Real requires quantity and scale. Boolean, Integer and native Enum require
neither by default. For every kind check non-null use slots and confirmed
claims (thus `bool` scale but no fan quantity). Require QUDT only when stated
by the use or confirmed `unit`, and the enum tuple only for an explicit
interface enumeration, separate from native Enum class and bounds.
Interface/card requirements can narrow an Integer ABI: [airflow group_mode](https://github.com/jscott3201/open-control-library/blob/5ce3e70e/routines/g36/terminal-units/cooling-only/airflow-setpoint/card.md)
uses identity `G36-05-05-COOLING-AIRFLOW-SETPOINT.group_mode`, codes 1–6 for
occupied, cooldown, setup, warmup, setback, unoccupied (uppercase symbols).
The Integer graph alone cannot supply that identity, order or range. Require
equal identity and ordered triples, and delivered bounds within those codes.

By [owner decision](https://github.com/jscott3201/open-control-library/issues/255#issuecomment-7785803977),
every proven Real match requires explicit quantity and scale **independent
of delivery**, even without graph quantity. A valid request may describe
missing evidence, never waive the test. `quantity_refs` and `scale_refs` are subsets of
the use's `source_ids` citing each requirement; review their support at freeze.
The CXF itself may be cited for a present effective quantity or unit.
Use `[]` for no citation. A null or uncited Real requirement is a gap even if
delivery is also null. Never fill it from labels, units, `s223` or site facts.

Check exact agreement with any graph quantity/unit, confirmed `sourceUnit`
in scale and confirmed `unit` in the separate QUDT IRI slot. Contradictory
requirements give `fact-conflict`. Graph quantity normalization is separate.
With requirements established, missing delivery is unknown; unequal is wrong
(`scale` includes QUDT). `%` versus `1` is wrong scale; absolute versus difference
is wrong quantity even in K. No implicit conversion or offset for differences.

For example, CHW-0003 and HW-0006 differential setpoints carry `Pressure`
with `Aspect-Delta`; ERV-0001's confirmed outside-air inlet and exhaust sensors
have null `s223.quantitykind`. Neither pattern supplies the required quantity.

### Derived outputs

For a confirmed derivation, select the recipe ID, never the output as a direct
point. The recipe's scope node replaces only `owner hasPoint output` as proof
of owner. Apply the selector table to that owner, including anchor kind,
component type, part and service edges. Keep context, class, domain and all
commissioned constraints (use the output IRI in role and pairing tuples).
Direct uses select point IRIs; recipes cannot supply their ownership proof.

Join the unique method by input and the unique recipe by output; require
its `method_id` to reference that row. Match the confirmed function IRI or
exact computation text, then branch, fallback and ordered point types against
the selected alternative. Preserve claim order; alternatives select from the
claim's union of classes. Prose never runs. Scalars have one null-member group,
no population and sources owned by the anchor or its explicit parts. An
empty-input calendar still requires a recipe with `points:[]`.

Aggregates require a nonempty complete population in the recipe scope and one
group per member. Each member must own its nonempty selected sources via
`hasPoint`; each selected point must match its corresponding exact claim
class. `MaximumValue` requires an aggregate and one point per member.
Fallback is exactly `none` or `feedback-absent` in both method and group;
unknown tags are invalid requests. For a maximum whose **confirmed input
classes** include both `Valve_Position_Sensor` and `Valve_Position_Command`,
every command selection requires `feedback-absent` and a member-specific
`feedback:false`, regardless of branch name or omitted sensor alternatives.
All other selections use `none`. Test all three cases on confirmed controls:
[CHW](https://github.com/jscott3201/open-control-library/blob/5ce3e70e/points/chw.points.json)
mixed feedback/command, [SYS](https://github.com/jscott3201/open-control-library/blob/5ce3e70e/points/sys.points.json)
command-only maxima without absence proof, and AHU-0031 measured
`Damper_Position_Sensor` only.

Removing a method while a recipe still references it is `invalid-request`
(`dangling`, exit 2), not a decision. For the mandatory controls below keep
the output independently declared and otherwise uniquely valid. Test in table
order: recipe, population, alternative, source type, source ownership, feedback.
Stop dependent checks at the first failing stage; check all members at a
reached stage. For scalars and aggregates alike, target the **output IRI**.

| Change | Reason | Decision |
| --- | --- | --- |
| Remove recipe alone, or also its otherwise unreferenced method | `missing-derivation` | insufficient |
| Link to another use's existing method, or wrong function, text or aggregate mode | `wrong-derivation` | incompatible |
| Aggregate population ID null | `missing-population` | insufficient |
| Empty population, population scope mismatch, missing, repeated or extra group member | `wrong-population` | incompatible |
| Empty aggregate source list, wrong count, branch, alternative class list or fallback (even `none` on both sides for a mixed maximum's command) | `wrong-derivation` | incompatible |
| Selected source has no asserted type / only types disjoint from the required exact class | `missing-class` / `wrong-class` | insufficient / incompatible |
| No source owner / only owners outside the allowed set (scalar: anchor or explicit parts; aggregate: that member, not another member or a nonmember) | `missing-ownership` / `wrong-ownership` | insufficient / incompatible |
| Required feedback fact absent / true / contradictory | `missing-feedback` / `wrong-feedback` / `fact-conflict` | insufficient / incompatible / insufficient |

### Inputs that the host provides

Some inputs have no building point behind them, because the host computes them. A frame
continuity flag is one: it says whether the host missed a frame. A `provided` row binds such an
input explicitly.

The table is narrow, by [owner decision](https://github.com/jscott3201/open-control-engine/issues/1273#issuecomment-8042600364).
It is for `oco:SoftwareSignal` and [its named subclasses](#which-classes-pass), and only when all three hold:

* the input's derivation claim is a computation with no input classes;
* no record of the input names a role, confirmed or not;
* no `pair`, `role` or `distinct` constraint names it.

Every other input keeps the recipe path of [Derived outputs](#derived-outputs), even if the host
computes it. `local_day` does, because it carries a role.

A number that belongs to one unit, such as a design airflow, keeps the recipe path too, so that the
report says which unit it belongs to. The table cannot tell such a number from another computed
value. Its class keeps it out: the class of a design value must not stand below
`oco:SoftwareSignal`. [Ontology #72](https://github.com/jscott3201/open-control-ontology/issues/72)
decides those classes. An equipment claim is no reason to refuse a row, because continuity and gate
inputs carry one as well.

```json
"uses": [["ux", "urn:open-control-library:bundle:syn_provided.x", null, null, null,
          ["class", "sourceUnit", "derivation"], [null, "bool", null, null],
          ["fixture", "g"], [], ["fixture"]]],
"provided": [["px", "urn:open-control-library:bundle:syn_provided.x",
              ["computation", "<the claim's exact text>"], ["fixture", "g"]]]
```

**What the row does.** The `uses` row stays, so the claims and requirements are read, checked and
cited as for any other input. The `provided` row replaces discovery and all that depends on a
point. Candidates and leads are both empty, whatever the site holds. No type, domain, owner,
delivery, recipe or assignment is tested. An equipment claim, or a selector that is not a role,
is cited in `claims` and not tested, because it is about a point or its owner.

**What the row does not prove.** It records that the host declares the input as its own and names
the claim's computation. It proves nothing about how the host computes the value, or that the
value is right. The decision is therefore `provided` and never `determinate`. It counts as
resolved for `eligible`. The selection `{"provided":id}` tells the host which input to fill
from its own computation.

Decide in this order. Report every reason of a step, and stop at the first step that gives one.
Every reason targets null.

| Step | Condition | Reason | Decision |
| --- | --- | --- | --- |
| 1. Claims | As for any input: class absent, conflicting or unconfirmed claims, a required field missing. Here `derivation` is required, whether or not the use lists it. | `no-confirmed-mapping`, `claim-conflict`, `provisional`, `unspecified`, `missing-claim` | `insufficient` |
| 2. Requirements | As for any input: a Real without a cited quantity or scale, contradictory requirements. | `missing-quantity-requirement`, `missing-scale-requirement`, `fact-conflict` | `insufficient` |
| 3. Class | The confirmed class is not one that [passes](#which-classes-pass). | `wrong-class` | `incompatible` |
| 4. Derivation | The claim is a function, or has input classes, or its text is not exactly the row's. | `wrong-derivation` | `incompatible` |
| 4. Role | Any record of the input names a role: confirmed, tentative or without a flag, and even if the confirmed selector is another one. | `has-role` | `incompatible` |
| 5. | None of these. | `host-declared` | `provided`, selected `{"provided":id}` |

So a row whose class passes can be `wrong-derivation` and `has-role` at once. `tentative-dissent`
stays a diagnostic: it stops nothing, changes no decision and stands beside the other reasons. A
record without a flag dissents as a tentative one does.

The reader refuses these requests whole, as `invalid-request`, with the usual priority of the
[details](#cli-and-hard-stops):

| Condition | Detail |
| --- | --- |
| The computation text is empty, the row cites no source, or a constraint of any relation names the input | `malformed` |
| Two rows name one input, or the input also has a proposal or a method. A recipe for the input needs that method, so it is refused too. | `duplicate` |
| As for any row: its ID is also the ID of another row, triple or source, or it cites a source twice | `duplicate` |
| The operation's tag is not `computation` | `unknown` |
| The input has no `uses` row | `dangling` |

A role-bearing input can thus be refused in two ways. With the role constraint that its claim asks
for, the request is `malformed`. Without the constraint, the row is `has-role`.

#### Which classes pass

`oco:SoftwareSignal` passes. So does a class from which a chain of
[reviewed index pairs](#three-inputs-to-the-producer) leads to it, however long the chain is. The
chain neither starts at `oco:DerivedSignal` nor passes it. A derived signal applies a function to
input values, so it keeps the recipe path. `SCHEMA.md` draws the
[same line](../../SCHEMA.md#derivation-manifests-oclroutine-derivation-manifestv1) for software
signals. The index makes sure of it: a class below `oco:DerivedSignal` has no pair there, even if
another chain leads from it to `oco:SoftwareSignal`.

A row that reaches step 3 cites index pairs as `equipment` does: the shortest chain, none for
`oco:SoftwareSignal` itself, and every pair reached if the class does not pass.

The pinned Ontology release has no named subclass outside `oco:DerivedSignal`, so only
`oco:SoftwareSignal` passes today. It has no class for frame continuity either, so the controls
below use `oco:SoftwareSignal`. A later release that adds a named subclass moves the index, and
needs a control whose class passes by a chain.

#### Provided controls

Synthetic, written by hand from this section and
[not yet qualified on an Engine](#the-provided-table-is-ahead-of-the-pin). Each has one input `x`
with one row `px`; `beside-point` adds the fan proof of the qualified `fan-proof` control.

| Case | What it changes | Answer |
| --- | --- | --- |
| `continuity` | A frame continuity input | `provided`, `host-declared`; eligible |
| `beside-point` | The same beside a fan proof | `provided` and `determinate`; eligible |
| `site-hits` | The site has a typed, owned and delivered point of the class | As `continuity`; the point is neither candidate nor fact |
| `class-dissent` | A tentative record names another class | `provided`, `host-declared` and `tentative-dissent`; eligible |
| `equipment-claim` | The input claims an air handling unit and `site`, and its use has no scopes | As `continuity`; `claims` cites both |
| `role` | `local_day`, which carries a role | `incompatible`, `has-role` |
| `tentative-role`, `unflagged-role` | A confirmed component, and a role in a tentative record; in a record without a flag | `incompatible`, `has-role` and `tentative-dissent` |
| `physical-class`, `parent-class` | A Brick status class; `brick:Point`, the parent of `oco:SoftwareSignal` | `incompatible`, `wrong-class` |
| `derived-class`, `derived-subclass` | `oco:DerivedSignal`; a class below it, on a Real with every requirement | `incompatible`, `wrong-class` |
| `function`, `input-classes`, `other-text` | A function; input classes; another text in the row | `incompatible`, `wrong-derivation` |
| `role-and-text` | `role` with another text | `incompatible`, `has-role` and `wrong-derivation` |
| `class-and-text` | `physical-class` with another text | `incompatible`, `wrong-class` only |
| `class-absent`, `class-conflict` | No class; two confirmed classes | `insufficient`, `no-confirmed-mapping`; `claim-conflict` |
| `provisional`, `provisional-and-text` | A tentative record; the same with another text | `insufficient`, `provisional` only |
| `unspecified` | A record without the `provisional` flag | `insufficient`, `unspecified` |
| `derivation-absent` | No derivation claim, and the use does not list it | `insufficient`, `missing-claim` |
| `quantity-uncited`, `scale-uncited` | A Real with no quantity in its use; one with no scale | `insufficient`, `missing-quantity-requirement`; `missing-scale-requirement` |
| `class-and-quantity`, `derivation-and-quantity` | `quantity-uncited` with a Brick class; with another text in the row | `insufficient`, `missing-quantity-requirement` only |
| `scale-conflict` | The use requires `%` and the claim says `bool` | `insufficient`, `fact-conflict` |
| `empty-text`, `uncited-row`, `in-pair`, `in-role`, `in-distinct` | The read-time conditions one by one | `malformed` |
| `uncited-and-proposed` | Two defects | `malformed`, before `duplicate` |
| `also-proposed`, `also-method`, `also-recipe`, `second-row` | The input is bound twice | `duplicate` |
| `shared-id`, `source-twice` | The row has the ID of the use; it cites `g` twice | `duplicate` |
| `function-row` | The row's tag is `function` | `unknown` |
| `undeclared-input` | The row names an input with no use | `dangling` |

## Decisions and the private answer

The Library-only file is `{schema:"ocl/binding-answers/v1",request_sha256,result}`.
`result` is also the complete producer payload: `{scenario,bundle,root,direction:"in",
rows,eligible}`. Each row is `{input,candidates,leads,decision,selected,reasons,
claims,facts,sources}`. Candidates and review leads are disjoint IRI sets before
site/domain filtering. Selection is null except for a determinate row,
`{"point":IRI}` or `{"derivation":fact_id}`, and a `provided` row,
`{"provided":fact_id}`. Reasons are `[code,point_or_null]`
(null for the use); facts and sources are the IDs supporting the row, including
rejections. Cite traversed index edges by zero-based sorted edge position as
`index:N` (reserved). Sort rows by input and sets by UTF-8 tuple order, null first;
preserve record, member, pairing and method order. Permuting triples cannot change
the report; the private digest binds the original request bytes only.

### Which points enter the search?

Emit six `claims` tuples in order: `class`, `equipment`, `selector`,
`sourceUnit`, `unit`, `derivation`. `required_fields` lists source obligations
from those six, always including class. Also require every present binding
field; the request cannot waive one. An absent optional field imposes nothing.
Each tuple is `[field,effective_source,effective_ordinal,origins]`, with origins
`[source_index,record_ordinal,provisional,value]` in evidence order. Copy
`value` as the [whole CLI claim object](https://github.com/jscott3201/open-control-engine/blob/2fc248710b028aa5656e33e05a996dbf603b7d40/crates/leverage/oce-cli/src/commands/inventory/evidence.rs#L29-L75),
including selector or derivation; never splice records. A missing flag is null.
`effective_source` indexes that field's sources; `effective_ordinal` indexes
**all** records including opaque ones, both zero-based. Both null if unresolved;
absent fields always have `null,null,[]`.

Only `OCE-Point`, `1`, `application/json` with explicit false confirms
([decision](https://github.com/jscott3201/open-control-engine/issues/1092#issuecomment-7755709262)).
Use proposals if present; otherwise discover all exact `type` hits for
the effective class, or the union of asserted class values if none is effective.
No point subclasses. Put that set entirely in candidates if class is confirmed,
otherwise entirely in leads. No class assertions and no proposal means both
empty. Dissent adds no hits. Never infer a mapping from a label, kind or `__`.

### Reasons and precedence

Collect all applicable reason pairs once. `x` means the candidate or lead IRI.
If class is absent, report only `no-confirmed-mapping` (keep all six evidence
tuples). Claim gaps block selection before site checks; retain hits and facts but
do not score them. One diagnostic exception: for an asserted derivation with no
recipe, report `missing-derivation` on each hit even across a claim or
requirement gap. This does not authorize the method. Missing requirements remain gaps on tentative
rows, but emit no requirement diagnostics until claims pass. Then check requirements
before candidate tests. A requirement gap gives `insufficient`; do not also
report missing delivery or `no-candidate` for that use.

| Condition | Reason | Target | Effect |
| --- | --- | --- | --- |
| Conflicting confirmations for a binding field | `claim-conflict` | null | gap |
| Class absent, including opaque-only | `no-confirmed-mapping` | null | gap |
| Other required field absent | `missing-claim` | null | gap |
| Tentative-only field with true / absent flag | `provisional` / `unspecified` (both if mixed) | null | gap |
| Confirmed field with tentative disagreement | `tentative-dissent` | null | diagnostic only |
| Real quantity / scale requirement null or uncited | `missing-quantity-requirement` / `missing-scale-requirement` | null | gap |
| Claims and requirements ready, empty candidates | `no-candidate` | null | gap |
| Required quantity / scale absent from an otherwise kind-matched delivery | `missing-quantity` / `missing-scale` | x | unknown |
| Contradictory requirements / contradictory facts for one test | `fact-conflict` | null / x | gap / unknown |
| Required host test X unproved / disproved | `missing-X` / `wrong-X` | x | unknown / reject |
| Otherwise viable use in a blocked component | `missing-assignment` | null | unknown |
| Locally possible but all combinations rejected in an unblocked component | `no-assignment` | x | reject |
| Final decision ambiguous / determinate only | `multiple` / `unique` | null / winner | final |
| An input with a `provided` row, after claims and requirements | [`wrong-class`, `wrong-derivation`, `has-role` / `host-declared`](#inputs-that-the-host-provides) | null | reject / final |

X is `class`, `equipment` (including component), `scope`, `ownership`, `service`,
`pair`, `role`, `distinct`, `kind`, `bounds`, `enum`, `quantity`, `scale`,
`derivation`, `population` or `feedback`. Use `missing-kind` for no domain.
No cascading: stop local checks at a failed or unknown point class; no owner
means no component test; no recipe means no branch or population checks;
wrong or unknown kind suppresses bounds, enum, quantity and scale. Otherwise
check independent obligations even on rejected choices. Multiple types or
paths are alternatives: one proof suffices, absent type is unknown, only
nonmatching types disprove. Opposing assertions for the same tuple, or
different deliveries for one point, produce conflict instead of choosing one.

### Whole assignments

Evaluate each connected component of uses linked by constraints independently.
Any claim gap, requirement gap or empty candidate set **blocks the component**.
Keep each blocker’s own reasons only. Run local checks on remaining uses;
add `missing-assignment(null)` once to each with at least one non-rejected
choice, leaving those choices unresolved. Locally rejected choices stay
rejected. Charge zero extensions, test no tuples and never add `no-assignment`.

Control: start with a proven pair of single choices. On the first use alone
remove required selector, propose `[]`, or omit the Real quantity requirement.
Expect respectively `missing-claim(null)`, `no-candidate(null)` or
`missing-quantity-requirement(null)` there and only `missing-assignment(null)`
on the second. Both insufficient, null selections, ineligible. If both have
their own gaps neither gets a partner reason. For a direct pair with an
`own equipment` selector (exact type) on the first use, constraint `r`, scope `A` and
pairing `yes1`, both rows keep `r,A` and lose `yes1` in all three variants.
Only `[]` also removes the first point's exclusive facts from both rows.

In an unblocked component, prune locally rejected choices.
For every complete tuple check **all** constraints in declared input order.
For `pair` and `role`, true proves, false rejects, neither leaves unknown;
both conflict. Tuple arity must equal constraint arity. Attribute
each failed constraint to each participant at its own point. A missing role
constraint is `missing-role`. Any rejection defeats unknown for that tuple.
Project complete tuples onto each use:
a choice is proven if any tuple proves it, unresolved if none proves it but
one remains unknown, rejected otherwise. Retain rejection and uncertainty
diagnostics even when another tuple proves the choice.

| First applicable condition for this use | Decision |
| --- | --- |
| Claim or requirement gap, or no candidates | `insufficient` |
| At least two proven choices, even with more unresolved | `ambiguous` |
| Any unresolved choice | `insufficient` |
| One proven choice (even with dissent or rejected alternatives) | `determinate` |
| Nonempty set, all rejected | `incompatible` |

No constraint names an input with a `provided` row. It is in no component and costs
no extension, and [its own steps](#inputs-that-the-host-provides) decide it.
`eligible` requires every required row to be `provided`, or determinate in one
consistent assignment. An unrelated refusal cannot erase a local match.

### Witnesses

`facts` is the sorted union of IDs, never invented absence markers. Include:

* The use, its referenced scopes and all context types. For every hit, even
  on a gap or rejection, include all types, domains and incoming `hasPoint`
  IDs. Include types of every such owner and linked recipe scope node. Include
  their incoming `hasPart` IDs iff **any** selector origin says `part`, even
  tentative or disputed; absent selector adds none. For a served scope include
  all `service` and `feeds` facts from the indicated server to that scope.
  Empty discovery adds no point facts.
* Include linked method, recipe, population, feedback and selected input type
  and ownership IDs, including linking part edges. For equipment include the shortest proof per matching
  asserted type (tie: smallest IRI sequence); equality needs no edge. On failure
  include all reachable edge IDs. Retain all direct witnesses, not a first hit.
* For an input with a `provided` row: the use, its referenced scopes, the types
  of its context and the row, on every decision, and the
  [index pairs of its class](#which-classes-pass). No point facts.
* Every row, even in a blocked component, gets the union of local facts
  plus constraint IDs and the scope IDs referenced by uses and constraints.
  Do not transitively include a scope just because a population names it.
  In `other-population`, `recipe` and `pop` witness `L` versus `B`;
  include use scopes `A,L` but not the separate `B` scope row.
  Add pairing IDs only for tested tuples,
  positive and negative; blocked components therefore include none.
  `sources` is exactly the union of `source_ids` on included rows. Missing facts
  contribute no IDs; the requirement and reason witness the gap.

## Worked baseline: AHU-0031

Use scenario `base`, bundle `AHU-0031`, root `urn:open-control-library:bundle:ahu_0031`.
Append `.` and the exact suffix below for each input. Sources `c`, `g` and
`d` are `faults/ahu/AHU-0031/card.md`, `faults/ahu/AHU-0031/graph.cxf.jsonld`
and `points/ahu.points.json`, each named by that path and the SHA-256 below
(#284). [#305](https://github.com/jscott3201/open-control-library/issues/305)
confirmed `p` and `t` as a pressure difference, and the fixture records their
[new answers](../../tools/lint/tests/fixtures/binding/README.md#re-freezes).
The claims of `s` and `m` are those of the freeze.

| Source | SHA-256 |
| --- | --- |
| `g` = `cxf_sha256` | `ac633d6b81d3d5143ee50c4829ffa062b5656d745980a02e098b7ab3fdf93f5c` |
| `c` | `8c8abdd23ee3b08848a4d0d891a286f6d0f57211ce3b92a162b2c8ce8a97ed53` |
| `d` | `3387e0403bac94bb548450fde7962033985feb4719dc848ad9ccad92d8c52317` |

Here only, instances expand under `urn:example:`, `type` under
`http://www.w3.org/1999/02/22-rdf-syntax-ns#`, other terms under
`https://brickschema.org/schema/Brick#`, except `oco:` under `https://w3id.org/open-control/brick#`.

```text
ta a type Air_Handling_Unit       tf f type Supply_Fan
af a hasPart f                    fs f hasPoint s
ts s type Fan_On_Off_Status       ap a hasPoint p
tp p type Supply_Air_Static_Pressure_Sensor
at a hasPoint t                   tt t type Supply_Air_Static_Pressure_Setpoint
am a hasPoint m                   tm m type oco:Max_Zone_Damper_Position
```

Scope `["A","unit",a]`; for each point `x` below use
`["uX",input,"A","A",null,fields,R,["c","d","g"],Q,S]` and `["dX",x,domain,D]`
(replace `X` by the lowercase point). `fields` lists non-absent fields in
claim order. `R` records requirements; `D` describes synthetic delivery.
For `s`, `Q=[]`, `S=["d"]`, domain `{"kind":"Boolean"}`, both `[null,"bool",null,null]`.
For `p,t,m`, `S=["d"]`, domain `{"kind":"Real","min":null,"max":null}`.
For `p,t`, `Q=["d"]`, because the dictionary's descriptions state a pressure
difference, and both `R` and `D` are
`["PressureDifference","Pa","http://qudt.org/vocab/unit/PA",null]`. With
`Pressure` in `D`, each would be `wrong-quantity`, `incompatible`.
For `m`, `Q=[]` and `R=[null,"%","http://qudt.org/vocab/unit/PERCENT",null]`.
`D` has the same slots except synthetic quantity `dimensionless`. Leave the
required quantity of `m` uncited and null: provisional claims stop the row
before requirement checks. Hypothetically confirming its claims alone with
`Q=[]` still gives `insufficient`, with both `missing-derivation(m)` and
`missing-quantity-requirement(null)`, because its recipe is absent.
Other arrays empty.
The shorthand describes synthetic facts, not installed wiring.

| Suffix | Candidates / leads | Decision, reason codes | Facts (also `A`, `uX`, `dX`, `ta`) |
| --- | --- | --- | --- |
| `Fan_On_Off_Status__Supply_Fan` | `[s] / []` | determinate, `unique` | `af fs tf ts` |
| `Max_Zone_Damper_Position` | `[] / [m]` | insufficient, `provisional`, `missing-derivation` | `am tm` |
| `Supply_Air_Static_Pressure_Sensor` | `[p] / []` | determinate, `unique` | `ap tp` |
| `Supply_Air_Static_Pressure_Setpoint` | `[t] / []` | determinate, `unique` | `at tt` |

All rows cite `c,d,g`. `unique` refers to the row's own point,
`missing-derivation` to `m`, `provisional` to null. Select
`{"point":"urn:example:s"}`, and likewise `p` and `t`; `m` selects null.
Exact tuples below use `C(v)` = `[field,0,0,[[0,0,false,v]]]`, `T(v)` =
`[field,null,null,[[0,0,true,v]]]`, `–` = `[field,null,null,[]]`.
Wrap scalar values as `{"kind":"text","value":v}` after expansion.

| Field | `s` | `p`, `t` | `m` |
| --- | --- | --- | --- |
| `class` | `C(Fan_On_Off_Status)` | `C(v)` with the respective Brick class above | `T(oco:Max_Zone_Damper_Position)` |
| `equipment` | `C(Air_Handling_Unit)` | `C(Air_Handling_Unit)` | `T(Air_Handling_Unit)` |
| `selector` | `C({"component":Supply_Fan,"kind":"component","relation":"part"})` | – | – |
| `sourceUnit` | `C("bool")` | `C("Pa")` | `T("%")` |
| `unit` | – | `C("http://qudt.org/vocab/unit/PA")` | `T("http://qudt.org/vocab/unit/PERCENT")` |
| `derivation` | – | – | `T({"function":oco:MaximumValue,"inputs":[Damper_Position_Sensor],"kind":"function"})` |

No evidence proves `oco:MaximumValue` over measured `Damper_Position_Sensor`
for **all** served zones. Even adding that evidence cannot confirm the
mapping. **3 determinate, 1 insufficient, 0 incompatible, 0 ambiguous;
`eligible:false`.**

### Mandatory independent controls

Reset to baseline each time. Other three decisions stand: `p` and `t` are
determinate, and `m` is insufficient, so eligibility stays false.

| One change to the fan case | Candidates → decision / reason |
| --- | --- |
| Add `ts2 s2 type Fan_On_Off_Status`, `fs2 f hasPoint s2`, `ds2` copying `ds` for `s2` | `[s,s2]` → ambiguous / `multiple` |
| Replace `ds` domain with the Real domain above | `[s]` → incompatible / `wrong-kind` only |
| Remove `af` | `[s]` → insufficient / `missing-ownership` |
| Omit `s` and its facts | `[]` → insufficient / `no-candidate` |
| Retype Boolean `s` solely as `Start_Stop_Command` | proposal `[s]` → incompatible / `wrong-class`; discovery `[]` → insufficient / `no-candidate` |
| Retype solely as a synthetic strict subclass of `Fan_On_Off_Status` | same two outcomes; never traverse point ancestry |

All refusal selections are null. Candidate failures target `s`, set reasons
target null. Facts add `ds2,fs2,ts2` for the tie, lose `af` for missing part,
and reduce to `A,ta,us` for empty discovery (remove `ds,fs,ts` when omitting
`s`). Retyping in place keeps IDs under proposal. For a different AHU add
the `s2` facts but with owner `f2`, `tf2 f2 type Supply_Fan`, `bf2 b hasPart f2`,
`tb b type Air_Handling_Unit`. Include `tf2,bf2` but not unrelated `tb`;
`[s,s2]` leaves `s` unique (`wrong-scope` for `s2`). A foreign fan never
resolves a tie.
For `Damper`, accept
`Zone_Damper`, reject `Supply_Fan`; a synthetic index cycle in an isolated test
with a visited set terminates and proves nothing by itself. Test leading opaque
records, missing evidence, conflicting confirmations, tentative dissent, missing
versus contradictory domains and changed evidence at equal content ID.
For example, opaque record 0 then confirmed class 1 and dissenting tentative
class 2 gives `(effective_source,effective_ordinal)=(0,1)`, `unique(s)` plus
`tentative-dissent(null)`; two conflicting confirmations instead give null
indices, leads only and `claim-conflict(null)` (same facts in both cases).
Remove the required selector claim only: `[s]`, `missing-claim(null)`, drop
`af` but retain `tf`. Remove `ds` only: `missing-kind(s)`, drop `ds`.
Add conflicting delivery `dsBad`: `fact-conflict(s)`, add `dsBad`.
Add `fs2,ts2` without `ds2`: insufficient, only `missing-kind(s2)`, no
`unique`. Add `fs3,ts3` analogously to the proven tie: ambiguous,
`missing-kind(s3)` and `multiple(null)`. Each adds just the named facts.

* Confirmed Real control: cite the CXF for effective `ThermodynamicTemperature`
  and `K`, with matching use, delivery and `sourceUnit` (`K`) and separately
  matched QUDT IRI: determinate. Disagree with either graph slot in the use:
  `fact-conflict(null)`. Omit either Real requirement or its citation even
  with graph evidence: `missing-quantity-requirement(null)` or
  `missing-scale-requirement(null)`. Omit delivery quantity or scale instead:
  `missing-quantity(x)` or `missing-scale(x)`. Each is insufficient. With
  graph slots absent, matching independently cited requirements still suffice.

* HW-0003: the pump serves the commissioned plant loop, not necessarily a boiler.
  SYS-0008: exhaust fan owns its proof; pair the supply fan's AHU to the exhausted
  space and that space's hours of use. Reject a different space; correct pairing still leaves
  three unspecified mappings. AHU-0020 needs one actuator; VFD-0002 one process
  loop and matching units. Test valid, crossed, missing and disjoint assignments.
  Illustrative tuples: `["r","role","actuator",[cmd,pos],["c"]]` with
  `["yes1","r",[command,feedback],true]` and `["no1","r",[command,other],false]`.
  Use a loop-scoped tuple with the same required scale on both VFD uses
  and a space-scoped `pair` for SYS plus
  `[id,ahu,space,true]` or `[id,ahu,space,false]` service. Omission is unknown.
  Exercise those outcomes on confirmed synthetic counterparts; the actual
  tentative leads still stop at the claim gap.
  Require a joint negative where every pair has a solution but no complete
  tuple survives; all locally viable points get `no-assignment`.
* HP-0004: refrigerant-specific pressure lookup **or** commissioned coil proxy,
  never mix or switch on loss (four provisional). CHW-0003: all modulating
  two-way coil valves on the setpoint loop, feedback preferred, command only
  where absence and fallback are documented. Only the maximum is provisional.
  AHU-0023: pair the `sample_ok` quality/fan gate with `local_day` civil calendar;
  `inputs:[]` needs calendar evidence, no invented sensor.
* None of the 185 dictionary entries confirms a role or derivation. Require
  **synthetic confirmed successes** for same-device roles, named maximum
  (including per-member feedback absence), alternative methods and prose
  with and without inputs. Also test wrong branch, partial population, absent
  versus contradicted fallback, enum order, inclusive bounds, percent versus
  fraction, and temperature quantity. Never promote a baseline to make a control.
* Each routine input row: `[] / []`, null selection, `insufficient/no-confirmed-mapping`,
  both plans ineligible. Zone state: `heating_loop`, `cooling_loop`. Cooling
  airflow setpoint: `group_mode`, `cooling`, `cooling_loop`, `occupied_min_flow`,
  `cooling_max_flow`, `supply_temperature`, `zone_temperature`. Keep interface
  order and units: both cooling loops are fractions (`1`); six ordered mode
  members travel as Integer. Seven Reals have name and source unit, the others
  only name. No class or provisional flag. Neither routine is deployable.

## CLI and hard stops

The [oce-report/1 envelope](https://github.com/jscott3201/open-control-engine/blob/2fc248710b028aa5656e33e05a996dbf603b7d40/crates/leverage/oce-cli/README.md#the-json-report-schema-oce-report1)
uses `command:"bind"`. JSON stdout has `tool:"oce"`, `schema:"oce-report/1"`,
`input` exactly the request path, `command`, `ok`, `findings`, `errors` and,
only on completion, `result` above. Sorted keys, two spaces, final LF.
Examples use a synthetic confirmed fan-only case and the four-use case above:

```text
oce bind fan.json --subject fan.jsonld --index eq.json --json
oce bind base.json --subject graph.cxf.jsonld --index eq.json --json
oce bind bad.json --subject graph.cxf.jsonld --index eq.json --json
oce bind huge.json --subject graph.cxf.jsonld --index eq.json --json
oce bind base.json --json
```

1. Exit 0: `ok:true`, `findings:[]`, `errors:[]`, fan row only, `eligible:true`.
2. Exit 1: `ok:false`, `errors:[]`, complete result, one finding per refused input
   in row order: `{"code":"binding-refused","detail":"insufficient","origin":"engine","severity":"error","span":null,"subject":IRI}`
   (detail is the decision; subject is the expanded input string). A `provided`
   row is not refused and gives no finding.
3. Exit 2, duplicate member: `ok:false`, `findings:[]`,
   `errors:[{"code":"invalid-request","detail":"duplicate","span":null}]`.
4. Exit 2, request one byte over: same envelope,
   `errors:[{"code":"binding-limit","detail":"request-bytes","span":null}]`.
5. Exit 2, missing required options: usage on stderr only, empty stdout.

Inclusive limits per invocation, in check order:

| `binding-limit` detail | Count |
| --- | --- |
| `request-bytes`, `subject-bytes`, `index-bytes` | Raw 4 MiB, [8 MiB `oce_api::MAX_CXF_BYTES`](https://github.com/jscott3201/open-control-engine/blob/2fc248710b028aa5656e33e05a996dbf603b7d40/crates/oce-api/src/admission.rs#L22), 4 MiB respectively; read at most one extra byte each. |
| `term-bytes`, `terms` | 1,024 UTF-8 bytes per decoded IRI; 65,536 distinct across request and index together. Count every IRI slot including predicates, root, inputs, points, function, class and QUDT IRIs once by exact bytes; exclude IDs, text, paths and CXF internals. |
| `triples`, `edges` | 16,384 site rows, 32,768 index pairs before deduplication. |
| `traversal` | 262,144 edge examinations. For each distinct asserted type needing a non-equal equipment test, in byte order, exhaust upward FIFO breadth-first once; mark visited on enqueue, parents sorted. Charge before each edge, even to visited nodes. Cache by start type across uses. Equality and cache hits cost zero. |
| `assignments` | 1,048,576 extensions. Skip components blocked by claims, requirements or empty search. Components by first input, inputs then candidates in byte order. Depth-first, charge before appending each candidate to each surviving prefix, including the first and locally rejected attempts. Prune only local rejection; keep unknowns. Check joint constraints only at full depth; no early winner. |
| Separate code `report-too-large` | 32 MiB encoded stdout including escapes and final LF. |

Mandatory controls isolate each counter at its limit (normal 0/1 completion)
and one beyond (atomic exit 2, named code, no `result`). Use private counter
tests where valid pinned bytes cannot hit a boundary. Permute triples and
fact rows, including cyclic and shared-path traversal tests; require identical
charges, witnesses and outcomes. Test untrusted index replacement even with
a matching request digest.

After raw bounds, check JSON and structural limits before matching. Reject
malformed JSON/shape, duplicate keys, IDs, triples, use/proposal/method/`provided` keys,
recipe outputs, alternative branches,
edges or set entries, unknown fields/tags/predicates, dangling references,
then identity/index mismatch before matching. Use `invalid-request` with detail
`malformed`, `duplicate`, `unknown`, `dangling` or `mismatch` in that priority.
Resolve references against declared IDs, required paths and site nodes
(including scope nodes and host outputs); class IRIs are not node references.
A valid empty site yields decisions,
not a parse error. Preserve contradictory evidence under distinct IDs. Never
truncate or return a partial result on error.

Eligibility is offline only. The [live-plan ruling](https://github.com/jscott3201/open-control-engine/issues/1092#issuecomment-7781706676)
requires host revalidation and original frame slots. Commissioning and host
verdicts over time belong to [Library #169](https://github.com/jscott3201/open-control-library/issues/169).

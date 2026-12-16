# Offline binding: what goes in, what comes back

**Draft for review, not shipped.** [Library #255](https://github.com/jscott3201/open-control-library/issues/255)
under [#204](https://github.com/jscott3201/open-control-library/issues/204) and
[Engine #1113](https://github.com/jscott3201/open-control-engine/issues/1113) share
this proposal. The [owner chose explicit triples](https://github.com/jscott3201/open-control-library/issues/255#issuecomment-7784966148).
The [reviewed plan](https://github.com/jscott3201/open-control-engine/blob/0462b0c5aef9fb006d9a84e55ffc19e9b2033040/docs/design/brick-binding.md)
asks one question per required input: **which point, if any, can we justify?**
AHU-0031 has four plausible points but only one justified match. That blocks a plan.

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

Review this exchange before bulk work. A Library author independent of both the
annotation generator and binder implementer writes the answers by hand. A second
reader traces **every** key, candidate, reason and plan to sources and facts.
Freeze baselines and separately counted controls at a reviewed commit **before
Engine implementation or comparison**. Neither annotation round trips nor producer
output supply answers. Only Library tests open them. Later, qualify a reviewed
producer in a separate pin change, recount and explain drift, compare exact rows
and eligibility, and run the full gate. Fail duplicate, missing, extra, reassigned
or changed results. Reconcile all four outcomes separately to 367 and nine.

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
   Sources are `[id,commit,path,sha256]` (40 and 64 lowercase hex respectively;
   all hashes below are raw-byte SHA-256 in that spelling). Library verifies
   these files at freeze. Triples are `[id,subject,predicate,object]`; allow only
   RDF `type`, Brick `hasPoint`, `hasPart` and `feeds` in the stated direction.
   Instance endpoints declare site nodes; type objects are class IRIs. Proposals
   are `[input,[point,…]]`, at most one list per required input; absent means
   discover, present means evaluate exactly that list, even `[]`.
3. Index `{schema:"oce/equipment/v1",brick_sha256,oco_sha256,edges}`. Outside
   Engine, verify [the pins](https://github.com/jscott3201/open-control-library/blob/5ce3e70e/routines/ontology/ontology-pins.json)
   including Brick 1.5.0, [OCO 3fcde558 upstream manifest](https://github.com/jscott3201/open-control-ontology/blob/3fcde558/pins/upstream.json)
   and extension bytes. Extract distinct explicit IRI `rdfs:subClassOf`
   `[child,parent]` edges on paths to Brick `Equipment`, no inferred edges.
   Sort pairs by UTF-8 bytes; compact sorted-key UTF-8 JSON, literal Unicode,
   final LF. Independently regenerate and verify the whole edge set and freeze
   the file digest with its source hashes. **Proposed trust anchor:** ship the
   reviewed digest and source hashes with the producer, independent of requests.
   Check actual bytes against that allowlist and the request before use. A digest
   supplied by the site alone proves nothing. No site subclass predicate. The
   index digest is to be measured at freeze, not the hash of either ontology.

### Host facts, separate from triples

`host` has these arrays. IDs are nonempty strings unique across sources, triples
and host rows. Input means expanded required subject; point includes a host
output IRI. Source references cite the obligation, not a preferred candidate.

| Array | Row and meaning |
| --- | --- |
| `scope` | `[id,kind,node]` selects a `unit`, `site`, `space` or `loop` by instance IRI. |
| `uses` | `[id,input,scope_id,quantity,scale,source_ids]` gives the card/interface anchor and required engineering meaning. Null means unspecified. |
| `domains` | `[id,point,domain,quantity,scale,members]` gives the delivered range in the [engineering domain shape](https://github.com/jscott3201/open-control-engine/blob/7be709bc/crates/leverage/oce-cli/engineering.md#reading-the-reports); members are ordered `[id,symbol]` pairs for an interface enum, otherwise null. |
| `constraints` | `[id,relation,scope_id,inputs,source_ids]` requires `service`, `pair`, `role` or `distinct` over ordered uses, in a shared context. |
| `pairings` | `[id,constraint_id,points]` records a commissioned point tuple in that order, independent of proposals. `distinct` just tests different IRIs. |
| `populations` | `[id,scope_id,members]` declares the complete commissioned set of member IRIs. |
| `derivations` | `[id,output,scope_id,method,branch,population_id,inputs,fallback,source_ids]` records the function IRI or exact computation text, commissioned alternative, nullable population, `[member_or_null,point]` inputs and explicit fallback policy. |
| `methods` | `[id,input,alternatives,source_ids]` lists allowed `[branch,fallback,input_classes]` tuples for a use with alternatives. |

One use per required path; a null scope ID there means missing scope. Use
source IDs on every use (CXF, card and defining dictionary or interface);
cite additional obligations on constraints and methods. Commissioned branch and
fallback are reviewed policy strings, not executable prose. Preserve class
order per alternative. Check selected source types against that branch and the
whole claim. OCO `inputClass` is a union, not a requirement to use every option.
For aggregates check every declared member once, with explicit source ownership
and scope. Missing population evidence differs from a proven partial set.

## Decisions and the private answer

The Library-only file is `{schema:"ocl/binding-answers/v1",request_sha256,result}`.
`result` is also the complete producer payload: `{scenario,bundle,root,direction:"in",
rows,eligible}`. Each row is `{input,candidates,leads,decision,selected,reasons,
claims,facts,sources}`. Candidates and review leads are disjoint IRI sets before
site/domain filtering. Selection is null except for a determinate row:
`{"point":IRI}` or `{"derivation":fact_id}`. Reasons are `[code,point_or_null]`
(null for the use); facts and sources are the IDs supporting the row, including
rejections. Cite traversed index edges by zero-based sorted edge position as
`index:N` (reserved). Sort rows by input and sets by UTF-8 tuple order, null first;
preserve record, member, pairing and method order. Permuting triples cannot change
the report; the private digest binds the original request bytes only.

For each binding field (`class`, `equipment`, `selector`, `sourceUnit`, `unit`,
`derivation` when present or required), `claims` records
`[field,effective_source,effective_ordinal,origins]`, origins in evidence order
`[source_index,record_ordinal,provisional]`. Indices start at zero. Missing flag
is null; missing required field has `null,null,[]`. `effective_source` indexes
that field's sources; its ordinal indexes **all** records, including opaque ones.
Only `OCE-Point`, `1`, `application/json` with explicit false confirms. Keep
selector and derivation whole. Apply the [confirmed-claim rule](https://github.com/jscott3201/open-control-engine/issues/1092#issuecomment-7755709262):

1. Conflicting confirmations → `insufficient` (`claim-conflict`); absent class
   → `no-confirmed-mapping`; tentative-only → `provisional` or `unspecified`.
   Other required gaps → `missing-claim`. Report `tentative-dissent` without
   displacing confirmation. With no confirmed class, exact tentative hits or
   proposed points are leads only. With confirmation discover exact point types
   or retain explicit proposals, even wrong ones. No candidates after confirmed
   discovery → `insufficient/no-candidate`. No guessing from labels, kinds or `__`.
2. Check `hasPoint` on the selected anchor for unqualified, own-equipment,
   site and space uses; `part` requires the anchor's `hasPart` edge to the owner.
   Serving equipment needs `feeds` to the selected scope or commissioned
   `service` evidence for that scope. Check declared
   equipment and component types; [N-B7](https://github.com/jscott3201/open-control-engine/issues/1092#issuecomment-7755755676)
   allows equality or upward index traversal **only for equipment qualifiers**.
   Require reviewed tuples for `role.binds` and card pairings even without roles.
   Check native kind, delivered range contained in inclusive frame admission
   bounds (not one sink), enum class/order, quantity and scale. Respect graph
   units and confirmed evidence; never convert implicitly, equate percent with
   fraction or offset a temperature difference. Absent optional metadata is
   not a requirement. Missing required facts are `missing-X`, explicit failures
   `wrong-X` for `class`, `equipment`, `scope`, `ownership`, `service`, `pair`,
   `role`, `distinct`, `kind`, `bounds`, `enum`, `quantity`, `scale`, `derivation`
   or `population`. Contradictory facts → `fact-conflict`. Retain all applicable
   reasons; do not cascade checks whose prerequisites are absent.
3. Evaluate complete assignments over each connected set of constrained uses;
   independent uses stand alone. Join all applicable tuples, not separate
   pairwise winners. An absent tuple is unknown unless explicit evidence rules
   it out. Project surviving assignments back to each use. An unresolved
   alternative that could change the selection → `insufficient`; a nonempty
   candidate set with every choice disproved → `incompatible`. Otherwise multiple
   valid choices → `ambiguous/multiple`, one → `determinate/unique`. Use
   `no-assignment` for a jointly impossible combination. A missing partner
   leaves the dependent use insufficient, not incompatible. Never choose first.
   `eligible` requires every required use determinate in a consistent assignment.

## Worked baseline: AHU-0031

Use scenario `base`, bundle `AHU-0031`, root `urn:open-control-library:bundle:ahu_0031`.
Append `.` and the exact suffix below for each input. Sources at
`5ce3e70ef562035edfbd274a1d06609708a92802` are `g` and `c` for
[graph.cxf.jsonld and card.md](https://github.com/jscott3201/open-control-library/tree/5ce3e70e/faults/ahu/AHU-0031)
and `d` for [points/ahu.points.json](https://github.com/jscott3201/open-control-library/blob/5ce3e70e/points/ahu.points.json).
Use their file hashes (`cxf_sha256` = `g` =
`e521706828fadb07f596bd390a8533f032f905f9df5a15e3d379deda5f7b00a6`).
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

Scope `["A","unit",a]`; for each point `x` below use `["uX",input,"A",q,k,["c","d","g"]]`
and `["dX",x,domain,q,k,null]` (replace `X` by the lowercase point).
`s`: `{"kind":"Boolean"}`, null, `bool`; `p,t`: `{"kind":"Real","min":null,"max":null}`,
`Pressure`, `Pa`; `m`: same Real, `dimensionless`, `%`. All other arrays empty.
The shorthand describes synthetic facts, not installed wiring.

| Suffix | Candidates / leads | Decision, reason codes | Facts (also `A`, `uX`, `dX`, `ta`) |
| --- | --- | --- | --- |
| `Fan_On_Off_Status__Supply_Fan` | `[s] / []` | determinate, `unique` | `af fs tf ts` |
| `Max_Zone_Damper_Position` | `[] / [m]` | insufficient, `provisional`, `missing-derivation` | `am tm` |
| `Supply_Air_Static_Pressure_Sensor` | `[] / [p]` | insufficient, `provisional` | `ap tp` |
| `Supply_Air_Static_Pressure_Setpoint` | `[] / [t]` | insufficient, `provisional` | `at tt` |

All rows cite `c,d,g`. `unique` refers to `s`, `missing-derivation` to `m`,
other reasons to null. Select only `{"point":"urn:example:s"}`. Fan `class`,
`equipment`, `selector` (`part`, `Supply_Fan`) and `sourceUnit` each have
`0,0,[[0,0,false]]`. Real `class`, `equipment`, `sourceUnit`, `unit` and,
for `m`, `derivation`, each have `null,null,[[0,0,true]]`. No evidence proves
`oco:MaximumValue` over measured `Damper_Position_Sensor` for **all** served
zones. Even adding that evidence cannot confirm the mapping. **1 determinate,
3 insufficient, 0 incompatible, 0 ambiguous; `eligible:false`.**

### Independent controls

Reset to baseline each time. Other three decisions stand; eligibility stays false.

| One change to the fan case | Candidates → decision / reason |
| --- | --- |
| Add a second identical Boolean status `s2` on `f` | `[s,s2]` → ambiguous / `multiple` |
| Deliver `s` as Real | `[s]` → incompatible / `wrong-kind` |
| Remove `af` | `[s]` → insufficient / `missing-ownership` |
| Omit `s` and its facts | `[]` → insufficient / `no-candidate` |
| Retype Boolean `s` solely as `Start_Stop_Command` | proposal `[s]` → incompatible / `wrong-class`; discovery `[]` → insufficient / `no-candidate` |
| Retype solely as a synthetic strict subclass of `Fan_On_Off_Status` | same two outcomes; never traverse point ancestry |

A proven different AHU's fan cannot resolve a tie: adding its status to the
base discovery set leaves `s` unique (`wrong-scope` for the other status).
For `Damper`, accept
`Zone_Damper`, reject `Supply_Fan`; a synthetic index cycle in an isolated test
with a visited set terminates and proves nothing by itself. Test leading opaque
records, missing evidence, conflicting confirmations, tentative dissent, missing
versus contradictory domains and changed evidence at equal content ID.

* HW-0003: the pump serves the commissioned plant loop, not necessarily a boiler.
  SYS-0008: exhaust fan owns its proof; pair the supply fan's AHU to the exhausted
  space and its schedule. Reject a different space; correct pairing still leaves
  three unspecified mappings. AHU-0020 needs one actuator; VFD-0002 one process
  loop and matching units. Test valid, crossed, missing and disjoint assignments.
* HP-0004: refrigerant-specific pressure lookup **or** commissioned coil proxy,
  never mix or switch on loss (four provisional). CHW-0003: all modulating
  two-way coil valves on the setpoint loop, feedback preferred, command only
  where absence and fallback are documented. Only the maximum is provisional.
  AHU-0023: pair the `sample_ok` quality/fan gate with `local_day` civil calendar;
  `inputs:[]` needs calendar evidence, no invented sensor.
* Each routine row: `[] / []`, null selection, `insufficient/no-confirmed-mapping`,
  both plans ineligible. Zone state: `heating_loop`, `cooling_loop`. Cooling
  airflow setpoint: `group_mode`, `cooling`, `cooling_loop`, `occupied_min_flow`,
  `cooling_max_flow`, `supply_temperature`, `zone_temperature`. Keep interface
  order and units: both cooling loops are fractions (`1`); six ordered mode
  members travel as Integer. Seven Reals have name and source unit, the others
  only name. No class or provisional flag. Neither routine is deployable.

## Proposed CLI and hard stops

Extend [oce-report/1](https://github.com/jscott3201/open-control-engine/blob/7be709bc/crates/leverage/oce-cli/README.md#the-json-report-schema-oce-report1)
with `command:"bind"`. JSON stdout has `tool:"oce"`, `schema:"oce-report/1"`,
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
   (detail is the decision; subject is the expanded input string).
3. Exit 2, duplicate member: `ok:false`, `findings:[]`,
   `errors:[{"code":"invalid-request","detail":"duplicate","span":null}]`.
4. Exit 2, request one byte over: same envelope,
   `errors:[{"code":"binding-limit","detail":"request-bytes","span":null}]`.
5. Exit 2, missing required options: usage on stderr only, empty stdout.

Inclusive limits per invocation, in check order: request 4 MiB, CXF 16 MiB,
index 4 MiB (raw, read at most one extra byte each); 1,024 UTF-8 bytes per
decoded IRI, 65,536 distinct request/index IRIs combined, 16,384 site triples,
32,768 index edges, 262,144 subclass edge examinations, 1,048,576 assignment
extensions attempted (including rejected prefixes), 32 MiB encoded stdout
including escapes and LF. Traverse breadth-first in sorted order, visited once
per start class, cache ancestors; extend in input then candidate order per
connected group. Test exactly at and one past each limit. Limit details in order:
`request-bytes`, `subject-bytes`, `index-bytes`, `term-bytes`, `terms`, `triples`,
`edges`, `traversal`, `assignments`; output uses `report-too-large`.

After raw bounds, check JSON and structural limits before matching. Reject
malformed JSON/shape, duplicate keys, IDs, triples,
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

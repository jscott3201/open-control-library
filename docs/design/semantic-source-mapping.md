# Semantic records for library boundaries

**Draft for review · [GitHub #251](https://github.com/jscott3201/open-control-library/issues/251)
under [GitHub #204](https://github.com/jscott3201/open-control-library/issues/204).**
Review the source choices and independent oracle below before annotation. The
[engine design](https://github.com/jscott3201/open-control-engine/blob/2fe104f3/docs/design/semantic-records.md)
defines exchange, not what this library can assert. `2fe104f3` is the implementation
examined here; `ENGINE_PIN` is still `ae0c91e4`.

## What we can say

At `ebeca1a8`, matching registry paths and card status to `graph.oce` declarations,
root CXF `hasInput`/`hasOutput` references and typed nodes gives **650 scalar subjects
in 139 bundles**, with no change from the issue. Count uses, not sinks or unique names.
Exclude mutants, internal ports and unused dictionary rows.

| Source | Inputs | Outputs | Proposed evidence |
| --- | ---: | ---: | --- |
| 137 verified faults: card `points` → dictionary | 367 | — | 182 explicit false, 162 true, 23 absent `provisional` |
| Same faults: card `outputs` | — | 266 | Boolean; name and opaque description, status absent |
| Reference zone state | 2 | 4 | Two Real units, four Boolean names only |
| Reference cooling airflow setpoint | 7 | 4 | Eight Real units, two Boolean names and one enum name only |

Write one `@record` per tuple in order. The first is always `OCE-Point`, `1`,
`application/json`. Use compact UTF-8 JSON, recursively sorted keys, literal Unicode,
no normalization or trailing newline; preserve array order. The
[closed projector](https://github.com/jscott3201/open-control-engine/blob/2fe104f3/crates/oce-semantics/src/records/point.rs)
accepts neither arbitrary source fields nor top-level nulls. Only explicit false
confirms a claim. Bundle verification, ontology membership and reference status
never supply that flag.

### Fault inputs

Resolve the exact bare name once in the family plus **direct** imports (P-5).
Of 185 rows in 15 dictionaries, 179 are used; seven VAV uses and one SYS use
resolve to `zone`. Use the **defining** dictionary for namespaces and equipment;
do not fill a missing zone anchor from the consumer. Check namespace versions
against the ontology pins. All 367 `kind` values agree with graph primitives.

| Dictionary evidence (uses) | Typed payload |
| --- | --- |
| `name`, `label`, `class`, `unit` (367 each) | Copy name and label; expand `{ontology,name}` to an absolute class IRI; copy unit literally to `sourceUnit`, even `bool` or `1`. |
| `equipment_class` (338), `qudt_unit` (268) | Expand to `equipment` and QUDT `unit` IRIs respectively. Omit missing anchors and units. |
| Non-null `s223` (331) | Copy the complete pattern, including nested nulls, ordered aspects and optional `enumerationkind` presence. Source terms, not expanded IRIs or published-standard validation. |
| At most one selector | Expand `component` to its IRI and lift `relation` (`part` 78, `own equipment` 5, `serving equipment` 7); else copy `role` with exact `name` and `binds` (19), or `belonging` (`site` 22, `space` 8). Omit for 228. |
| `derivation` (50) | Expand ordered input **class** IRIs. Keep only the active branch: expanded `function` (33), or exact `computation` with inputs (13) or `[]` (4). |
| `provisional` | Copy only when present, including false. |

For AHU-0031, `Max_Zone_Damper_Position` retains OCO `MaximumValue` over
Brick `Damper_Position_Sensor`, `%`, QUDT `PERCENT` and true; the supply fan
status retains Brick `Supply_Fan` / `part` and false. For AHU-0023 and AHU-0024,
keep the pairing instructions on both software roles. `SoftwareSignal__local_day`
has calendar prose and `[]`; `SoftwareSignal__sample_ok` has four input classes.
Do not split `__`, invent tags or convert host obligations into graph operations.
Dictionary descriptions, notes, schema, versions and provenance stay at source;
`kind` is a check, not a claim. No new connector attributes.

### Fault outputs and routine connectors

**Choice for review:** pair `{"name":"yDayOk"}` with a second, opaque
`OCL-Output`, `1`, `text/plain` tuple carrying the exact decoded card description:
“True for the close tick of a sufficiently sampled previous day; otherwise there is no daily verdict.”
AHU-0023's `yFault` instead reports the flat range on an evaluable close. Retain
each description this way for all 266 outputs (137 verdicts); review gate versus
diagnostic meaning from the card, never infer it from spelling. Descriptions are
not labels (longest 327 bytes; typed label limit 256). No class, selector or
typed verdict policy follows. This adds 266 opaque records, **916 tuples** total.

Join `interface.json` by connector id and direction, checking scalar, always
present and primitive after local type resolution. Both files actually declare
`cxf-library/routine-interface/v3`; use the current files, not the target identifier
in SCHEMA's table or synthetic profiles. Copy id to `name`, and alias unit to
`sourceUnit` for ten Reals (`1` × 3, `m3/s` × 5, `K` × 2), e.g.
`{"name":"airflow_setpoint","sourceUnit":"m3/s"}`. Check against `@unit`.
The six Booleans and Integer `group_mode` have identity only: no unit or point
mapping is declared. Quantity, bounds, enum members and local codes stay in
their native contracts; no QUDT inference. All 17 lack status. Both routines
remain references with an empty deployment registry.

## Independent evidence before bulk writing

1. Freeze a reviewed table outside bundles keyed by `(bundle id, direction,
   expanded subject IRI)`, retaining root, primitive, source path and row key,
   ordered literal four-string tuples, expected field values/status and omissions.
   Derive keys from cards/interfaces and the bundle id (lowercase, hyphens to
   underscores), e.g. `urn:open-control-library:bundle:ahu_0023.yDayOk`.
   Independently enumerate dictionary rows and direct imports from raw files.
   Cross-check declarations and root references one to one. Review source-to-table
   diffs and hand-transcribed edge cases before generating annotations.
2. Keep the oracle independent of the production resolver, mapping code, serializer,
   emitter and generated annotations. No automatic re-bless. The writer consumes
   source, never expected tuples. Recount and review any inventory drift. Reject
   duplicate keys before indexing. On both routes compare root, direction, full
   IRI, count and every ordinal's four decoded UTF-8 strings from the literal
   `urn:oce:semantic-records` string. Never parse and reserialize payloads for
   byte comparison. Fail missing, extra, repeated unexpectedly, swapped, moved,
   reordered or byte-changed evidence, including whitespace and namespace changes.
3. **Author:** fresh library-namespace emit → CXF import → formatted text →
   wire → emit preserving origins, no rebase. **Loaded:** independently load
   that fresh CXF, inspect `semantic_interface()`, require `export_cxf()` and
   `complete()`, reload and recheck declarations and original endpoints. Repeat
   each route to byte stability in its own canonical form; do not require the two
   writers' layouts to match. Exercise fan-out, distinct aliases, stale origins,
   malformed known payloads, opaque repetitions and escaped Unicode.
4. Report transport separately from typed sources, ordinals, effective values and
   conflicts per field. Expect 182 subjects with confirmed claims, 162 provisional
   and 306 unspecified. Test both orders: false A plus true/absent B keeps A with
   disagreement; false A plus false B resolves neither; tentative agreement alone
   resolves nothing. No binding credit: the independent Brick/OCO compatibility
   table belongs to [engine #1012](https://github.com/jscott3201/open-control-engine/issues/1012).

## Conditions for a consumer pin

The [engine test](https://github.com/jscott3201/open-control-engine/blob/2fe104f3/crates/leverage/oce-author/tests/semantic_seam.rs)
uses Rust APIs. The [CLI](https://github.com/jscott3201/open-control-engine/blob/2fe104f3/crates/leverage/oce-cli/src/lib.rs)
has import (including wire) and emit, but no loaded export or projection report.
Require an engine-owned runnable proof surface for the corpus before pinning;
neither DTO rewriting nor a library graph loader satisfies X-3. Qualify a clean
commit containing both routes **and** [engine #1087](https://github.com/jscott3201/open-control-engine/issues/1087):
require refusal with no bytes on lost endpoints, including an unannotated loss
and one lost fan-out target. A surviving subject or a partial export is insufficient.

Follow [GitHub #250](https://github.com/jscott3201/open-control-library/pull/250).
Compare old pin/plain, candidate/plain and same candidate/annotated on identical
vectors, expectations and mutants. For every bundle compare content and spec IDs,
receipt bytes and IDs, warnings, replay frames and assertions, mutant IDs, catches
and first failures. Attribute version labels, receipt version and mutant byte
digests separately; isolate connector propagation with before/after engine
controls, including units and input domains. Record-only changes must preserve
execution IDs, receipts and results. Stop on unexplained drift or failed scenarios.

Only after review, revise SCHEMA's graph stance, G-9/G-11, card and derivation
wording and lints together: allow derived records, not legacy tags. Keep graph
logic authored and CXF engine-emitted. Advance the sole pin, repeat name-limit
probes, regenerate subject and mutant CXF, receipts, stamps, registry and package
table, record pin and any approved identity breaks with migration, and run the
full gate on the final head. No research or behavior changes are part of this work.

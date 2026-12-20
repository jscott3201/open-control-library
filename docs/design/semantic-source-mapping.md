# Semantic records for library boundaries

**Pinned boundary exchange · [GitHub #251](https://github.com/jscott3201/open-control-library/issues/251)
under [GitHub #204](https://github.com/jscott3201/open-control-library/issues/204).**
[Justin approved the 916-tuple plan and proof routes](https://github.com/jscott3201/open-control-library/issues/251#issuecomment-7776603926):
650 typed records plus 266 opaque descriptions. The independent oracle landed in
[GitHub #253](https://github.com/jscott3201/open-control-library/pull/253). The
[engine design](https://github.com/jscott3201/open-control-engine/blob/2fe104f3/docs/design/semantic-records.md)
defines exchange, not what this library can assert. The original qualification used
[Engine PR #1109](https://github.com/jscott3201/open-control-engine/pull/1109)
commit `7be709bcf7049dc3c9b9870656b8c7c8a231f2af` (0.12.0).
The [binding qualification](binding-exchange.md#qualification-against-the-pinned-engine)
advanced the pin without changing the source mapping.

## What we can say

At `ebeca1a8`, matching registry paths and card status to `graph.oce` declarations,
root CXF `hasInput`/`hasOutput` references and typed nodes gives **650 scalar subjects
in 139 bundles**, with no change from the issue. Count uses, not sinks or unique names.
Exclude mutants, internal ports and unused dictionary rows.

| Source | Inputs | Outputs | Approved evidence |
| --- | ---: | ---: | --- |
| 137 verified faults: card `points` → dictionary | 367 | — | 182 explicit false, 162 true, 23 absent `provisional` |
| Same faults: card `outputs` | — | 266 | Boolean; name and opaque description, no `provisional` flag |
| Reference zone state | 2 | 4 | Two Real units, four Boolean names only; no `provisional` flag |
| Reference cooling airflow setpoint | 7 | 4 | Eight Real units, two Boolean names and one enum name only; no `provisional` flag |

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

Pair `{"name":"yDayOk"}` with a second, opaque
`OCL-Output`, `1`, `text/plain` tuple carrying the exact decoded card description:
“True for the close tick of a sufficiently sampled previous day; otherwise there is no daily verdict.”
AHU-0023's `yFault` instead reports the flat range on an evaluable close. Retain
each description this way for all 266 outputs (137 verdicts); review gate versus
diagnostic meaning from the card, never infer it from spelling. Descriptions are
not labels (longest 327 bytes; typed label limit 256). No class, selector or
typed verdict policy follows. This adds 266 opaque records, **916 tuples** total.

Join `interface.json` by connector id and direction, checking scalar, always
present and type after local resolution. Direct `boolean` maps to Boolean;
`fraction`, `volume_flow` and `temperature` resolve through their alias
`primitive` to Real. For the local `group_mode` enum, match ordered member ids
to the card's `integer_codes.group_mode` (occupied 1 through unoccupied 6)
and check the Integer boundary. Both files actually declare
`cxf-library/routine-interface/v3`; use the current files, not the target identifier
in SCHEMA's table or synthetic profiles. Copy id to `name`, and alias unit to
`sourceUnit` for ten Reals (`1` × 3, `m3/s` × 5, `K` × 2), e.g.
`{"name":"airflow_setpoint","sourceUnit":"m3/s"}`. Check against `@unit`.
For the six Booleans and Integer `group_mode`, the connector id is the only
supported claim: no unit or point mapping is declared. These seven name-only
records preserve exact source identity without asserting a mapping or confirmation.
Quantity, bounds, enum members and local codes stay in their native contracts;
no QUDT inference. All 17 omit `provisional`. Both routines
remain references with an empty deployment registry.

## Independent evidence before bulk writing

### Frozen source table

The [test fixture](../../tools/lint/tests/fixtures/semantic-subjects.tsv) freezes the
`d25ec445` inventory. Each LF-terminated UTF-8 line is one use. Read the first five
tab-separated fields as bundle id, `in`/`out`, expanded subject IRI, primitive
and `path#row` (point name, card output name or connector id). The final dot of
the IRI separates the expanded root from the local name. Each following group of
four fields is one literal language, version, format and payload, in ordinal order.
There is no header, quoting layer or trimming. Tabs and line breaks do not occur
in these fields; review the fixture representation before accepting one. Rows
are sorted for review; tuple order within a row is evidence.

The first payload spells the complete expected claim set, including nested nulls.
Missing keys mean omitted, not inferred. Only fault outputs have a second tuple.
For example, read the two AHU-0023 output lines side by side to see why yesterday's
evaluation gate and verdict cannot exchange descriptions. Review source changes
against every affected use, including imported points. Change expected rows by
reviewed edits only. The table is test data, never input to production tools.

The [source check](../../tools/lint/tests/semantic_expectations.py) derives the
other side directly from raw cards, dictionaries, ontology pins and interfaces.
It cross-checks registered paths, declaration lines and flat CXF boundary references.
The [tests](../../tools/lint/tests/test_semantic_expectations.py) include separate
hand transcriptions, source-drift cases and synthetic comparator failures.
Run `python3 -m unittest tools.lint.tests.test_semantic_expectations -v` in the
gate's Python environment. This proves **source agreement only**. The author and
loaded round trips, endpoint/link and execution controls, canonical re-emission
and `oce doc --json` projection checks below run with the pinned producer.

### Reproduce the pinned exchange

[`tools/semantic_records.py`](../../tools/semantic_records.py) uses the library
resolver, defining dictionary namespaces checked against the pins, raw card
descriptions and routine interface types checked by RB-2. Even for a single
bundle, the path must match the registry and the card must agree on ID, kind,
equipment, status and verification stamp. Only stamped verified faults and
reference routines qualify. The generator rejects duplicate YAML keys at every
level independently of the test oracle. It removes declaration suffixes in memory,
derives them again from source evidence and requires the result to equal the
tracked bytes. Missing or stale records, annotated mutants, legacy tags and
unsupported declarations fail the check. There is no write-back or fixture input. The
[source tests](../../tools/lint/tests/test_semantic_records.py) compare every
suffix to the frozen rows. They run in normal lint test discovery.

Run from a fresh Library checkout with a dedicated sibling directory for
pinned sources. The [gate](../../.agents/gate.sh) checks `../open-control`
against `ENGINE_PIN`, selects its Rust toolchain and builds both `oce-cli`'s
`oce` and `oce-author`'s repository-only `loaded_exchange` in release mode.
Use the landed commit, not the PR ref. To reproduce the complete check:

```bash
set -e
bash .github/scripts/pinned-sources.sh fetch
bash .agents/gate.sh full
```

To repeat just the proof after that build, run
`target/gate-venv/bin/python3 -m tools.lint.tests.semantic_candidate`.
It uses `target/gate/oce-tools/bin/oce` and
`target/oce-build/release/examples/loaded_exchange`. Both checks are read-only
with respect to shipped artifacts.

The [exchange check](../../tools/lint/tests/semantic_exchange.py) requires
canonical annotated text and a fresh namespaced emit. Since `oce import --wire`
takes CXF, bridge formatted imported text to wire with an engine emit, then
require wire formatting to reproduce the text. Both the text and wire author
emits must match the fresh CXF byte for byte, including non-record data.
Require literal record placement on root declarations alone. The loaded writer
can spell a singleton reference as an object and omit connector `@type`; check
direction from the root reference and primitive from `S231:isOfDataType` on
both routes. Only the engine verifies links and graph identity.

The [projection check](../../tools/lint/tests/semantic_projection.py) compares
fresh, author and loaded products with the same source table and compares their
reported IDs with the same build's unannotated ID. Separate scratch controls on
AHU-0023 exercise repeated opaque future versions, ordered conflicting and mixed
claims and a refused typed description added alongside a valid `name`. That
refusal occurs during author text
admission, before the output namespace is applied. Controls do not count toward
corpus coverage. This rehearsal supplies neither replay evidence nor a site binding.

### Acceptance across stages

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
   byte comparison. Require an independent negative fixture per comparator failure:
   remove or add a subject or record, duplicate a key, change root or namespace,
   reverse direction, assign evidence to the wrong subject, swap lists, or alter
   each header and the payload (including whitespace only). From a hand-written
   passing `[A,B,A]` list, separately drop, add and reorder repeated records.
   Run each through the comparator with one change at a time and require the
   intended mismatch, not a parse failure. Likewise inject a lost link, changed
   endpoint or execution ID, unstable canonical bytes and incorrect projection
   fields, source ordinals, flags, effective values or conflict diagnostics.
3. **Author:** fresh library-namespace emit → CXF import → formatted text →
   wire → emit preserving origins, no rebase. **Loaded:** independently load
   that fresh CXF, require `export_cxf()` and `complete()`, reload and recheck
   declarations, execution IDs and original endpoint identities and links
   (including pass-throughs), never arena indices. Repeat
   each route to byte stability in its own canonical form; do not require the two
   writers' layouts to match. Exercise fan-out, distinct aliases, stale origins,
   malformed known payloads, opaque repetitions and escaped Unicode.
4. Compare `oce doc --json` on original and re-emitted CXF against the library
   oracle. Report transport separately from typed sources, ordinals, effective values and
   conflicts per field. Expect 182 subjects with confirmed claims, 162 provisional
   and 306 unspecified. Test both orders: false A plus true/absent B keeps A with
   disagreement; false A plus false B resolves neither; tentative agreement alone
   resolves nothing. No binding credit: the independent Brick/OCO compatibility
   table belongs to [engine #1012](https://github.com/jscott3201/open-control-engine/issues/1012).

## Producer qualification

The [engine test](https://github.com/jscott3201/open-control-engine/blob/2fe104f3/crates/leverage/oce-author/tests/semantic_seam.rs)
uses Rust APIs. The [CLI](https://github.com/jscott3201/open-control-engine/blob/2fe104f3/crates/leverage/oce-cli/src/lib.rs)
at `2fe104f3` has import (including wire) and emit, but no loaded export or
projection report. DTO rewriting is not a loaded round trip. A library graph
loader violates X-3. Qualify **one clean producer commit** containing both routes
([engine #1104](https://github.com/jscott3201/open-control-engine/pull/1104),
[engine #1105](https://github.com/jscott3201/open-control-engine/pull/1105)) and all three prerequisites:

- [Engine #1087](https://github.com/jscott3201/open-control-engine/issues/1087):
  refuse lost endpoints with no bytes, including unannotated loss and one lost fan-out target.
- [Engine #1106](https://github.com/jscott3201/open-control-engine/issues/1106):
  build the engine-owned repository-only loaded proof runner from that commit.
  Account for all 139 outcomes; require complete export, reload and stable
  re-export. A refusal or partial result blocks qualification.
- [Engine #1091](https://github.com/jscott3201/open-control-engine/issues/1091):
  build `oce doc --json` from the same commit for separate projection evidence.
  The library owns the expectations for both routes and the projection.

Follow [GitHub #250](https://github.com/jscott3201/open-control-library/pull/250).
Compare old pin/plain, candidate/plain and same candidate/annotated on identical
vectors, expectations and mutants. For every bundle compare content and spec IDs,
receipt bytes and IDs, warnings, replay frames and assertions, mutant IDs, catches
and first failures. Attribute version labels, receipt version and mutant byte
digests separately; isolate connector propagation with before/after engine
controls, including units and input domains. Record-only changes must preserve
execution IDs, receipts and results. Stop on unexplained drift or failed scenarios.

### Results for `7be709bc`

The plain baseline is Library `04a41c35` at `ae0c91e4` (0.11.0).
Re-emitting the same 139 subjects and 501 mutants with `7be709bc` changed
only `S231:translationSoftwareVersion`. All 139 receipt IDs changed; the only
other receipt differences were the engine version and 501 mutant byte digests.
For connector propagation, `oce check` on the same 640 plain CXF files gave
identical reports at the old pin, immediately before and after
[Engine #1098](https://github.com/jscott3201/open-control-engine/pull/1098)
(`9947a0e5` and `b712d769`), and at the landed pin. This includes units,
input bounds and execution IDs.

Adding only the reviewed subject records at the landed pin preserved all
139 receipts byte for byte, including all 501 catches and first failures.
Across all three legs the vectors, content and spec IDs, 1,885 passing
scenarios, 277,357 executed frames and 500,268 passed instants agreed.
There were no load or replay warnings. No identity migration is needed.
Both exchange routes preserved the 916 tuples. Projection matched 182
confirmed, 162 provisional and 306 unspecified subjects. The nine mixed
controls are separate from those counts.

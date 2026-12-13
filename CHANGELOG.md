# Changelog

All notable changes to open-control-library are recorded here. The format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and releases
follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html). Releases are
git tags (`vX.Y.Z`); each pins one open-control engine revision through
`ENGINE_PIN`, and every rule marked `verified` in that release passed its
vectors against that revision.

A rule's identity is its `verified.content_id`, the engine's canonical
`oce:canon1:` id at `v0.9.0`. A change to a rule's logic, thresholds or vectors
is a rule change and is listed by rule ID here or in a linked table for bulk changes.

Entries assembled from fragments, from the release after v0.2.0, cite issues
as `(#N)`. Earlier releases distinguish
`(GitHub #N)` from `(Forgejo #N)` because the retired forge's numbers overlap
GitHub's.

## [Unreleased]

Entries for the next release are fragments in [`changelog.d/`](changelog.d/).
See the [fragment format](changelog.d/README.md) or run
`python3 scripts/changelog.py preview` to read the pending changes.

## [0.3.0] - 2026-12-13

### Release highlights

Every fault input now takes its name from a Brick 1.5 or `oco` class. The new
input paths change the content IDs of [all 137 faults](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7677052115).
The [rename proof](https://github.com/jscott3201/open-control-library/pull/199#issuecomment-7677419896)
matched all 584,008 replayed output values, recovered 910 files byte for byte
after reversing the rename and accounting for prose and stamps, and independently
regenerated the emitted graphs and receipts.

- Point dictionaries now use `class`, `component`, `belonging` and, where needed, `role` and `derivation`.
- The data package now includes family dictionaries, ontology pins, the library
  vocabulary and the Brick extension. The pins are Brick 1.5.0, QUDT 3.3.0 and
  open-control-ontology `v0.1.0`.
- Routine signal and derivation function classes move from `ocl:` to `oco:`.

See the migration notes below before rebinding inputs or refreshing cached IDs.
`ENGINE_PIN` stays at `df80f1f7` (engine 0.9.0). Support for
[128-byte input names](https://github.com/jscott3201/open-control-library/issues/200) comes in a later release.

### Migration notes

- Add `oco` (`https://w3id.org/open-control/brick#`) to routine JSON-LD contexts.
  Replace `ocl:` with `oco:` for `SoftwareSignal`, `DerivedSignal`, `DerivedAggregate`
  and `DerivationFunction`. Keep profile, binding, manifest and property terms under
  `ocl:` (#128). ([c1fd584](https://github.com/jscott3201/open-control-library/commit/c1fd5848a01d86194ac1b10f3f41f6676570f2ee))

- Rebind each host input by family: match its old key to the new `label` once, then store `name`. Follow direct zone imports. Rename dataset manifest `mappings` keys to the new names; keep source `column` values. Use the entry unit and check ownership and role pairing before replay.
  [137 rules](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7677052115): AHU 39, CHW 9, ERV 5, FCU 7, FPB 6, HP 8, HW 12, HX 3, PMP 6, RTU 11, SYS 10, TOWER 6, VAV 10, VFD 5, ZONE 0 (#198). ([a5ff9ff](https://github.com/jscott3201/open-control-library/commit/a5ff9ff249274b8b5ae47933d88a2618e3613a32))

- Read `equipment_class`, `namespaces.oco`, `class`, `component`, `belonging`, `label` and optional `role` and `derivation`. Resolve names uniquely across local records and direct imports. Accept qualified class names in routine point references. Never resolve display labels.
  [137 rules](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7677052115): AHU 39, CHW 9, ERV 5, FCU 7, FPB 6, HP 8, HW 12, HX 3, PMP 6, RTU 11, SYS 10, TOWER 6, VAV 10, VFD 5, ZONE 0 (#198). ([a5ff9ff](https://github.com/jscott3201/open-control-library/commit/a5ff9ff249274b8b5ae47933d88a2618e3613a32))

- Replace cached fault IDs from [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json) and refresh receipts and bindings together. Input paths changed; outputs and both G36 IDs are unchanged.
  [137 rules](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7677052115): AHU 39, CHW 9, ERV 5, FCU 7, FPB 6, HP 8, HW 12, HX 3, PMP 6, RTU 11, SYS 10, TOWER 6, VAV 10, VFD 5, ZONE 0 (#198). ([a5ff9ff](https://github.com/jscott3201/open-control-library/commit/a5ff9ff249274b8b5ae47933d88a2618e3613a32))

### Added

- Look up point dictionaries by bundle family and read the ontology pins,
  library vocabulary and Brick extension as tracked bytes from the data package (#128). ([c1fd584](https://github.com/jscott3201/open-control-library/commit/c1fd5848a01d86194ac1b10f3f41f6676570f2ee))

### Changed

- **Breaking (format):** Routine profiles and derivation manifests now use
  the pinned Brick extension for signal and derivation function classes (#128). ([c1fd584](https://github.com/jscott3201/open-control-library/commit/c1fd5848a01d86194ac1b10f3f41f6676570f2ee))

- Preview pending changes with `python3 scripts/changelog.py preview`.
  GitHub Releases now use the same notes as the changelog, with links to
  the commits behind each entry (#193). ([c0bfc4e](https://github.com/jscott3201/open-control-library/commit/c0bfc4ec59434c433771c8327b2a05eb8b8bc5f9))

- **Dictionary:** Pin Brick 1.5.0, QUDT 3.3.0 and Open Control Ontology 0.1.0.
  Literal metadata matches may break: check both SYS water flows, both zone
  temperature setpoints and `vav_dat` for new Brick classes, and `dp_sp` and
  `pump_dp` for QUDT `Pressure` (#195). ([ae141c7](https://github.com/jscott3201/open-control-library/commit/ae141c75e20a89bb7c4b033d3cdb294c86ab9e01))

- **Breaking (dictionary):** Rename fault inputs to Brick and extension classes with component or role qualifiers.
  [137 rules](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7677052115): AHU 39, CHW 9, ERV 5, FCU 7, FPB 6, HP 8, HW 12, HX 3, PMP 6, RTU 11, SYS 10, TOWER 6, VAV 10, VFD 5, ZONE 0 (#198). ([a5ff9ff](https://github.com/jscott3201/open-control-library/commit/a5ff9ff249274b8b5ae47933d88a2618e3613a32))

- **Breaking (format):** Replace `brick` and `derived`; remove aliases in `points/*.points.json` at revision 1.
  [137 rules](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7677052115): AHU 39, CHW 9, ERV 5, FCU 7, FPB 6, HP 8, HW 12, HX 3, PMP 6, RTU 11, SYS 10, TOWER 6, VAV 10, VFD 5, ZONE 0 (#198). ([a5ff9ff](https://github.com/jscott3201/open-control-library/commit/a5ff9ff249274b8b5ae47933d88a2618e3613a32))

- **Breaking (identity):** Change fault content IDs and input bindings; outputs are unchanged. See [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json) for new IDs.
  [137 rules](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7677052115): AHU 39, CHW 9, ERV 5, FCU 7, FPB 6, HP 8, HW 12, HX 3, PMP 6, RTU 11, SYS 10, TOWER 6, VAV 10, VFD 5, ZONE 0 (#198). ([a5ff9ff](https://github.com/jscott3201/open-control-library/commit/a5ff9ff249274b8b5ae47933d88a2618e3613a32))

### Removed

- **Breaking (dictionary):** Removed `SoftwareSignal`, `DerivedSignal`,
  `DerivedAggregate` and `DerivationFunction` from `routines/ontology/ocl-vocabulary.ttl`.
  This release's migration notes give their `oco:` replacements (#128). ([c1fd584](https://github.com/jscott3201/open-control-library/commit/c1fd5848a01d86194ac1b10f3f41f6676570f2ee))

## [0.2.0] — 2026-12-12

### Pin the engine with `oce fetch` (GitHub #185)

Advance `ENGINE_PIN` from `e45a6190` to `df80f1f7` for `oce fetch` (engine #998).
The engine version stays `0.9.0`. Re-verification leaves all bundles, stamps,
receipts and `registry.json` byte-identical.

### Unify the card identifier (GitHub #186)

All 139 cards use `ocl/card/v1`. Both lints reject the former fault identifier.
The schema line changed in 137 fault cards; graph identities and stamps are unchanged.

### Generate the bundle index (GitHub #110)

Replace the two hand-maintained registries with root `registry.json` (`oce/registry/v1`).
Check every file hash, card stamp and path by regeneration against the engine schema at
`e45a6190` (advanced from `605c8000`, still 0.9.0). The Cargo package exposes the full
index as `REGISTRY` and embeds only faults. The book owns the 95 legacy redirects.
The SYS-0005 card now points to the book's alias file.

### Pin the engine with observed replay

Advance `ENGINE_PIN` from `69b30d0` to engine development commit `605c8000`
for `oce replay`. The engine version stays `0.9.0`; re-verification changes
no bundle, content id, CXF, receipt or card stamp. (GitHub #176)

### Restore the synthetic FPU dataset replay

Run each evaluable segment through pinned `oce replay` and score observed
Boolean `yFault` values after checking graph identity, timestamps and frame
status. The PR and local gates again check the fixture's fault-free alarms
and target detection. (GitHub #176)

### Licence notices and pull-request batching

Both licence files now carry a filled copyright notice naming Justin Scott
<jscott3201@gmail.com> and the year 2026. The Apache file's unfilled appendix
template is replaced by that notice; the licence terms are unchanged. `AGENTS.md` now lets
one pull request close several related issues, as the engine does. (GitHub #182)

### Re-verify every bundle at engine v0.9.0

Advance `ENGINE_PIN` to `v0.9.0` (`69b30d0`). All 1,885 scenarios pass in
Reference mode and all 501 mutants are caught. For each bundle below, the
emitter version changes in the graph and mutant CXF. The new mutant digests
and `engine_version` change the receipt and its `receipt_id`; the card copies
the new engine version. All graph and mutant content ids and vector set ids
stay the same. (GitHub #180)

- `AHU-0001`, `AHU-0002`, `AHU-0003`, `AHU-0004`, `AHU-0005`, `AHU-0006`,
  `AHU-0007`, `AHU-0008`, `AHU-0009`, `AHU-0010`, `AHU-0011`, `AHU-0012`,
  `AHU-0013`, `AHU-0014`, `AHU-0015`, `AHU-0016`, `AHU-0017`, `AHU-0018`,
  `AHU-0019`, `AHU-0020`, `AHU-0021`, `AHU-0022`, `AHU-0023`, `AHU-0024`,
  `AHU-0025`, `AHU-0026`, `AHU-0027`, `AHU-0028`, `AHU-0029`, `AHU-0030`,
  `AHU-0031`, `AHU-0032`, `AHU-0033`, `AHU-0034`, `AHU-0035`, `AHU-0036`,
  `AHU-0037`, `AHU-0038`, `AHU-0039`
- `CHW-0001`, `CHW-0002`, `CHW-0003`, `CHW-0004`, `CHW-0005`, `CHW-0006`,
  `CHW-0007`, `CHW-0008`, `CHW-0009`
- `ERV-0001`, `ERV-0002`, `ERV-0003`, `ERV-0004`, `ERV-0005`
- `FCU-0001`, `FCU-0002`, `FCU-0003`, `FCU-0004`, `FCU-0005`, `FCU-0006`,
  `FCU-0007`
- `FPB-0001`, `FPB-0002`, `FPB-0003`, `FPB-0004`, `FPB-0005`, `FPB-0006`
- `HP-0001`, `HP-0002`, `HP-0003`, `HP-0004`, `HP-0005`, `HP-0006`, `HP-0007`,
  `HP-0008`
- `HW-0001`, `HW-0002`, `HW-0003`, `HW-0004`, `HW-0005`, `HW-0006`, `HW-0007`,
  `HW-0008`, `HW-0009`, `HW-0010`, `HW-0011`, `HW-0012`
- `HX-0001`, `HX-0002`, `HX-0003`
- `PMP-0001`, `PMP-0002`, `PMP-0003`, `PMP-0004`, `PMP-0005`, `PMP-0006`
- `RTU-0001`, `RTU-0002`, `RTU-0003`, `RTU-0004`, `RTU-0005`, `RTU-0006`,
  `RTU-0007`, `RTU-0008`, `RTU-0009`, `RTU-0010`, `RTU-0011`
- `SYS-0001`, `SYS-0002`, `SYS-0003`, `SYS-0004`, `SYS-0005`, `SYS-0006`,
  `SYS-0007`, `SYS-0008`, `SYS-0009`, `SYS-0010`
- `TOWER-0001`, `TOWER-0002`, `TOWER-0003`, `TOWER-0004`, `TOWER-0005`,
  `TOWER-0006`
- `VAV-0001`, `VAV-0002`, `VAV-0003`, `VAV-0004`, `VAV-0005`, `VAV-0006`,
  `VAV-0007`, `VAV-0008`, `VAV-0009`, `VAV-0010`
- `VFD-0001`, `VFD-0002`, `VFD-0003`, `VFD-0004`, `VFD-0005`
- `G36-05-03-ZONE-STATE`, `G36-05-05-COOLING-AIRFLOW-SETPOINT`

### Retire the library replay and graph-authoring tools

- Use pinned `oce` for simulated fault scenarios and both routine matrices. Remove the
  Rust tools and declaration CI steps; keep the five data-package files. Check card
  defaults against emitted values and block parameter bindings against the pinned catalog,
  including fully qualified enumeration members.
  Link authoring sources and show stamp and mutant scores in the book. Gate both
  harness test suites; dataset fixture replay awaits a pinned trace verb (#176). (GitHub #109)

### Verify registered bundles independently of inherited replay

- Check fault cards, parameter paths, vector references and point dictionaries in
  the Python registry lint; reject duplicate keys in the registries.
  Verify both bundle registries with pinned `oce`, compare the emitted CXF, stamp
  and receipt, and report passing scenarios and caught mutants only when every
  bundle passes. A failed run names all failing bundles. (GitHub #109)

### Evaluate commissioned compressor stages and completed local-day reset ranges

- **RTU-0002:** Match the exact compressor stage against four baseline rows
  (shipped 8/12/0/0 K). Nonpositive or missing rows are NO_EVAL. A stage
  switch preserves the hour of persistence only while the new row is also
  degraded. Verify 25 shipped scenarios and catch 6/6 mutants; document the
  separate positive- and negative-row commissioning replays. (GitHub #168)
- **AHU-0023:** Replace the weekly sampled reference, weather gate and alarm
  delay with the completed local day's accepted SAT setpoint range. Ten samples
  qualify; a span **≤ 10/9 K** is flat. Remove the previous subject's simulation
  stamp. Verify 16 scenarios and catch 9/9 mutants. (GitHub #168)
- **AHU-0024:** Replace the three-day sampled reference, damper gate and alarm
  delay with the completed local day's accepted pressure setpoint range. Ten
  samples qualify; a span **< 62.2722275 Pa** is flat. Verify 15 scenarios
  and catch 9/9 mutants. (GitHub #168)

Update point bindings, service guides and sibling cards that cited the
replaced AHU inputs and sampled-reference graphs. The diagrams show the RTU
persistence path and both AHUs' day-change and valid-close signals. The
README and schema date the 1,835-scenario count to L3 completion. (GitHub #168)

### Correct energy, emissions and prevalence claims (catalog only)

`AHU-0006`, `AHU-0014`, `AHU-0015`, `AHU-0017`, `AHU-0021`, `AHU-0025`,
`AHU-0030`, `AHU-0034` and `AHU-0037`: temperature-inferred mixing fractions, net
sensible coil heat and actuator commands were classified as `DIRECT_MEASUREMENT`.
Emissions were already `PROXY_EMISSIONS` on AHU-0006/0014/0015 and were
`DIRECT_EMISSIONS` on the other six. All nine now use
`PROXY_ESTIMATION`/`PROXY_EMISSIONS` at MEDIUM confidence (AHU-0006 and AHU-0025
retain MEDIUM); each card states its actual inputs and the quantities a host needs with
units (airflow m³/s measured or design-stated, density, specific heat, capacities),
preserves the estimate's sign, and claims no generic percentage or annual
emissions figure. `AHU-0026` is instead QUALITATIVE_ONLY/QUALITATIVE_EMISSIONS:
its former absolute-temperature term falsely claimed a sign and counted
beneficial economizing as waste, and its command/schedule/status inputs
attribute nothing without separate metered site loads establishing mode and
purpose. The unsourced "15% of buildings" (AHU-0021/AHU-0025/AHU-0030)
and "about 10%" (AHU-0026) prevalence sentences are deleted; AHU-0017's Cowan
figure is retained only scoped to the packaged-RTU economizer population surveyed.
`AHU-0024`, `AHU-0031` and `HW-0006`: for a reset/setpoint change the estimate
is matched measured kW only (metered fan/pump power before/after at
comparable airflow/flow, damper/valve demand and staging); the former
pressure-ratio/pressure-reduction cubes are deleted, and any speed cube
survives only as a separate illustration along an unchanged system curve at
homologous operating points under a site-calibrated fan/pump model — never
as an estimate across the reset, which changes resistance/dampers/staging.
Annual kg ranges removed; AHU-0024 and AHU-0031 to MEDIUM. `HW-0006`, `HW-0007`, `HW-0008`: the combined 1–3% of site
energy reset figure (source and attribution unconfirmed; the AHU EEM-12 figure
prices fan DSP reset) is removed everywhere, with all annual ranges; HW-0008
confidence to MEDIUM. `HW-0003` and the HW index: the >25% lockout-prevalence
figure is deleted (unsupported: no primary page or denominator supplied for
the attribution, so labelling it a study result would still be unsupported);
the 100%-while-active statement is conditioned on no legitimate
heating/DHW/freeze/process load, the waste formula corrected to per-unit sums
over firing boilers and running pumps, the annual range removed, and the
metadata made contingent — the rule has no meter input, so classification is
PROXY_ESTIMATION/PROXY_EMISSIONS at MEDIUM confidence, quantified only where
the host independently meters both sums.
`RTU-0007`, `RTU-0008`, `RTU-0009`: generic compressor-energy percentages and
annual ranges removed; NIST SP 1087 and BEE figures retained only with their
laboratory populations and thumb-rule status stated, metered power preferred.
The RTU index's "most common system / dominate" ranking and the "most packaged
units lack this sensor" point note (now: not assumed present, no fleet rate
claimed) are corrected, as are the conflicting energy headers in the
`economizer-failure`, `missing-reset`, `rtu-compressor-refrigerant`,
`stuck-actuator`, `simultaneous-hc` and `after-hours-operation` playbooks.
`points/ahu.points.json`: the stale "VAV dictionary pending" notes now point to
`zone_dmpr_pos` and `rht_vlv_cmd` in `points/vav.points.json`. Independent-review
corrections in the same entry: `RTU-0008`'s `d/(1 − d)` basis is corrected
(valid only on baseline power; against current faulted power the extra draw
is `P × d`, and the fault pattern does not establish `d` — matched metering
preferred, assessment only otherwise; RTU-0009 states the same basis and
RTU-0007 offers matched metering only, its ambiguous single-`compressor_kw`
multiplier removed); `AHU-0037`'s quoted PNNL term
sign is corrected (its `(mat − oat)` term is differently signed from
`(oat − rat)` and is no longer equated with it); the legacy index-copy energy
notes on `AHU-0006`, `AHU-0014` and `AHU-0015` are reconciled with their
frontmatter; `after-hours-operation` (generic thermal multiplier and unscoped
EEM-16 saving) and `economizer-failure` (unscoped failure-mode ranking) playbook
lines are fixed; and `AHU-0023` receives energy/prevalence-only corrections
(its invented climate-factor annual formula and annual kg range removed, HIGH
to MEDIUM, EEM-05 and the combined-problem 74% retained only scoped to their
study populations; no behavior change). No graph, vector, receipt, parameter,
point identity or `ENGINE_PIN` change. (GitHub #165)

### Verify the final twelve air-handler drafts

`AHU-0028`, `AHU-0029`, `AHU-0030`, `AHU-0031`, `AHU-0032`, `AHU-0033`,
`AHU-0034`, `AHU-0035`, `AHU-0036`, `AHU-0037`, `AHU-0038` and `AHU-0039`
catch all 49 mutants at engine `v0.8.0`. Six new properties grow the slice
from 126 to 132 scenarios: the upper mixing bound, two mode-specific actuator
violations, outdoor-air temperature separation and the exact temperature
allowances for cooling and setpoint tracking. Document the unreachable fixed
high-limit branches at the stamped defaults on AHU-0034 and AHU-0037. Correct
the cards, AHU index and scenario descriptions. All 137 faults across fourteen
families now ship verified, with 1,835 passing fault scenarios. (GitHub #163)

### Reconcile cluster membership and remediation guides

`CHW-0001` triggers CLU-06. Its members are `CHW-0004`, `CHW-0005` and
`CHW-0006` where a distribution or heat-transfer fault explains the loss of
efficiency. Restoring chiller efficiency does not restore the missing reset
sequences detected by `CHW-0002` and `CHW-0003`. `HW-0005` through `HW-0008`
share an investigation guide without a common clearing claim. `AHU-0039`
remains indexed by its proof guide without a cluster.

Add guides for coil capacity (`AHU-0007`, `AHU-0013`, with sensor checks for
`AHU-0012` and `AHU-0013`), SAT tracking (`AHU-0033`), coil/valve baseline
maintenance (`AHU-0038`) and commissioned hydronic reset (`HW-0006`,
`HW-0008`). Reconcile the playbook indexes for `AHU-0035`, `AHU-0036`,
`AHU-0037`, `FPB-0005`, `HW-0009`, `SYS-0001`, `SYS-0002`, `SYS-0007`,
`VAV-0007` and `VAV-0010`. The catalog lint checks both directions of each
binding; the book links cards, clusters and guides in both directions. No
detector or verification evidence changed. (GitHub #164)

### Verify the second twelve air-handler drafts

`AHU-0014`, `AHU-0015`, `AHU-0017`, `AHU-0018`, `AHU-0019`, `AHU-0020`,
`AHU-0021`, `AHU-0023`, `AHU-0024`, `AHU-0025`, `AHU-0026` and `AHU-0027`
catch all 54 mutants at engine `v0.8.0`. Eight new scenarios cover outdoor-air
evaluability, reset sampling and dwell boundaries, and cooling-command equality.
The twelve bundles grow from 90 to 98 scenarios. Document AHU-0017's unreachable
fixed high-limit path at its stamped defaults and correct the cards and scenario
descriptions on timing, units, host inputs and diagnostic limits. (GitHub #162)

### Verify the first twelve air-handler drafts

`AHU-0001`, `AHU-0002`, `AHU-0003`, `AHU-0005`, `AHU-0006`, `AHU-0007`,
`AHU-0008`, `AHU-0009`, `AHU-0010`, `AHU-0011`, `AHU-0012` and `AHU-0013`
catch all 40 mutants at engine `v0.8.0`. Four new scenarios pin when full fan
speed, air-temperature separation, and full heating or cooling command start
the alarm delay. The twelve bundles grow from 119 to 123 scenarios. Correct
sensor and playbook references, rounded thresholds, and descriptions of the
oscillating inputs. (GitHub #161)

### Differential economizer changeover and rolling-history evidence

The three economizer rules drop their inactive fixed-limit selectors and tunables.
Their differential paths produced the same outputs as before at every tick of all
31 scenarios. The rolling-history rule keeps its graph and parameters. Its receipt
includes the new aging-at-maturity case at the existing 300 s cadence. A separate
test at 30 s exercises 121 endpoints in one window, beyond the 64-checkpoint limit
the card previously claimed. (GitHub #167)

| Rule | Old content ID (prefix) | New content ID (prefix) | Receipt scenarios passed | Mutants caught |
|---|---|---|---:|---:|
| `AHU-0017` | `b54344396ec0` | `2f7d94574dc8` | 9/9 | 5/5 |
| `AHU-0034` | `c096abe0be12` | `d50366122d30` | 11/11 | 5/5 |
| `AHU-0037` | `ca0f6c9e497b` | `06a5a7b06d89` | 11/11 | 4/4 |
| `AHU-0004` | `2c57b4fd222a` | `2c57b4fd222a` (unchanged) | 10/10 | 2/2 |

### Verify the hot-water plant fault bundles

`HW-0001`, `HW-0002`, `HW-0003`, `HW-0004`, `HW-0005`, `HW-0006`, `HW-0007`,
`HW-0008`, `HW-0009`, `HW-0010`, `HW-0011` and `HW-0012` catch all 55 mutants
at engine `v0.8.0`. Nine new scenarios cover the reset rules' reference samples
and downward driver changes, and the hunting rule's crossing counts, rolling
means and materiality windows. HW grows from 177 to 186 scenarios. Correct
the cards, scenario descriptions and family index on cadence, timing,
evaluability and source references. (GitHub #160)

### Verify the packaged rooftop unit fault bundles

`RTU-0001`, `RTU-0002`, `RTU-0003`, `RTU-0004`, `RTU-0005`, `RTU-0006`,
`RTU-0007`, `RTU-0008`, `RTU-0009`, `RTU-0010` and `RTU-0011` catch all
38 mutants at engine `v0.8.0`. A new RTU-0004 scenario pins the full
economizer delay from the compressor start, taking the family from 155 to
156 scenarios. Correct card, scenario and index descriptions. (GitHub #159)

### Verify the VAV terminal unit fault bundles

`VAV-0001`, `VAV-0002`, `VAV-0003`, `VAV-0004`, `VAV-0005`, `VAV-0006`,
`VAV-0007`, `VAV-0008`, `VAV-0009` and `VAV-0010` catch all 43 mutants at
engine `v0.8.0`. Nine new scenarios pin when reheat starts the delay, the
damper hunting window and dwell, the strict minimum-damper margin, and
equality in both directions of the airflow and discharge-temperature CUSUMs.
VAV grows from 100 to 109 scenarios. Correct timing, statistical and
cross-reference descriptions in the cards, vectors and family index. (GitHub #158)

### Verify the system-level fault bundles

`SYS-0001`, `SYS-0002`, `SYS-0003`, `SYS-0004`, `SYS-0005`, `SYS-0006`,
`SYS-0007`, `SYS-0008`, `SYS-0009` and `SYS-0010` catch all 35 mutants at
engine `v0.8.0`. Three new scenarios pin when no-demand flow starts aging
the alarm, which sample sets the flatline reference, and how downward motion
restarts the stillness window. SYS grows from 123 to 126 scenarios. Correct
card, scenario and family-index prose, including the valve equality cases,
persistence at maturity, sensor history, and catalog references. (GitHub #157)

### Verify the chilled-water plant fault bundles

`CHW-0001`, `CHW-0002`, `CHW-0003`, `CHW-0004`, `CHW-0005`, `CHW-0006`,
`CHW-0007`, `CHW-0008` and `CHW-0009` catch all 35 mutants at engine
`v0.8.0`. Ten new scenarios pin when sampled references refresh, which dwell
controls reset detection, when tonnage and load permit the alarm timer to
run, and why a negative evaporator approach stays clear. CHW grows from 129
to 139 scenarios. Correct card descriptions of diagnostic timing, operating
limits and the related plant rules and playbooks. (GitHub #156)

### Verify the heat pump fault bundles

`HP-0001`, `HP-0002`, `HP-0003`, `HP-0004`, `HP-0005`, `HP-0006`, `HP-0007`
and `HP-0008` catch all 25 mutants at engine `v0.8.0`. Five new scenarios
distinguish evaluable COP time, defrost starts versus completions, signed
subcooling, time inside the TXV control range, and auxiliary heat overlap
above lockout. HP grows from 120 to 125 scenarios. Correct card and scenario
prose, including the reversing-valve discharge limits and the two defrost
timers, and repair heat-pump playbook citations. (GitHub #155)

### Verify the fan coil unit fault bundles

`FCU-0001`, `FCU-0002`, `FCU-0003`, `FCU-0004`, `FCU-0005`, `FCU-0006`
and `FCU-0007` catch all 22 mutants at engine `v0.8.0`. Four new scenarios
distinguish heating shortfall from overshoot, cooling drop from warming, and
time spent at part load or with a valve open from time eligible for an alarm.
FCU grows from 100 to 104 scenarios. Correct the cycling arithmetic, valve
and timer descriptions, oscillating-coil examples, and relationship and
playbook references in `FCU-0001` through `FCU-0005` and the family index.
(GitHub #154)

### Verify the cooling tower fault bundles

`TOWER-0001`, `TOWER-0002`, `TOWER-0003`, `TOWER-0004`, `TOWER-0005` and
`TOWER-0006` catch all 17 mutants at engine `v0.8.0`. Four new scenarios pin
signed approach, loaded-fan time before a range alarm, signed setpoint error,
and exposed cold-basin time. TOWER grows from 103 to 107 scenarios. Correct
the transient and fan-floor descriptions, cluster membership, and the
fan-start counting examples in `TOWER-0001` through `TOWER-0003`. (GitHub #153)

### Verify the hydronic pump fault bundles

`PMP-0001`, `PMP-0002`, `PMP-0003`, `PMP-0004`, `PMP-0005` and `PMP-0006`
catch all 17 mutants at engine `v0.8.0`. Three new scenarios show that a command
without proof does not settle the flow check, time stopped does not count toward
deadheading, and a failed start does not shorten the unexpected-run proof time.
PMP grows from 96 to 99 scenarios. Clarify the command/proof and no-flow
descriptions, the raw start count during warm-up and the stopped-flow delay;
correct the delivery-rule identifiers in the family index. (GitHub #152)

### Verify the fan-powered terminal fault bundles

`FPB-0001`, `FPB-0002`, `FPB-0003`, `FPB-0004`, `FPB-0005` and `FPB-0006`
catch all 17 mutants at engine `v0.8.0`. Four scenarios distinguish fan-off time
from proven operation (`FPB-0003`), excess delivery from low airflow (`FPB-0004`),
invalid-reference time from sustained disagreement (`FPB-0005`), and a coil
temperature drop from a useful rise (`FPB-0006`). FPB grows from 106 to 110
scenarios. Clarify the setpoint in `FPB-0002`'s just-above-minimum scenario.
(GitHub #151)

### Verify the variable frequency drive fault bundles

`VFD-0001`, `VFD-0002`, `VFD-0003`, `VFD-0004` and `VFD-0005` catch all 15 mutants
at engine `v0.8.0`. A new `VFD-0004` scenario shows that six process crossings per
window do not trigger the process diagnostic even while speed hunts. VFD grows from
79 to 80 scenarios. Correct the descriptions of the serial delays (`VFD-0001`),
the strict minimum-speed boundary (`VFD-0002`) and the settling trace (`VFD-0004`).
(GitHub #150)

### Verify the energy recovery ventilator fault bundles

`ERV-0001`, `ERV-0002`, `ERV-0003`, `ERV-0004` and `ERV-0005` catch all 15
mutants at engine `v0.8.0`. Two scenarios distinguish protected cold time from
unprotected operation (`ERV-0002`) and exercise the exhaust side of the exact
airflow imbalance limit (`ERV-0005`). ERV grows from 67 to 69 scenarios.
(GitHub #149)

### Verify the hydronic heat-exchanger fault bundles

`HX-0001`, `HX-0002` and `HX-0003` each catch three mutants at engine `v0.8.0`.
Two new scenarios check that above-expected effectiveness is healthy (`HX-0001`)
and that time spent disabled does not count toward the secondary missing-flow
alarm (`HX-0002`). HX grows from 47 to 49 scenarios. The gate now labels the
empty inherited fault sweep explicitly. (GitHub #148)

### Convert the final two inherited faults

`HP-0002` and `HW-0001` now ship authored graphs and exact vectors as drafts.
One final defrost reset and four final boiler resets were each 300 s beyond
their horizon; removing them leaves every sampled input and expectation unchanged.
All 24 scenarios pass pinned `oce` replay. All 139 registered bundles are now
converted; the inherited fault sweep discovers none. (GitHub #133)

### Convert 132 fault bundles to draft at engine 0.8.0

The following faults ship authored `graph.oce`, emitted CXF and exact vectors. Their
1,713 scenarios pass; no mutant, `receipt.json` or `verified` stamp ships yet.
Each range below includes both endpoints. (GitHub #132)

- `AHU-0001`–`AHU-0003`, `AHU-0005`–`AHU-0015`, `AHU-0017`–`AHU-0021`, `AHU-0023`–`AHU-0039`.
- `CHW-0001`–`CHW-0009`.
- `ERV-0001`–`ERV-0005`.
- `FCU-0001`–`FCU-0007`.
- `FPB-0001`–`FPB-0006`.
- `HP-0001`, `HP-0003`–`HP-0008`.
- `HW-0002`–`HW-0012`.
- `HX-0001`–`HX-0003`.
- `PMP-0001`–`PMP-0006`.
- `RTU-0001`–`RTU-0011`.
- `SYS-0001`–`SYS-0010`.
- `TOWER-0001`–`TOWER-0006`.
- `VAV-0001`–`VAV-0010`.
- `VFD-0001`–`VFD-0005`.

HP-0002 and HW-0001 retain their inherited graphs, vectors and stamps pending #120:
five falling edges lie one tick beyond the horizon. Their 24 scenarios still run in
`tools/verify`. Every point dictionary now uses `ocl/points/v1`, with explicit imports
and aliases. The FPU dataset trace checks its identity against the emitted FPB graph.

### Converted G36 reference routines

- `G36-05-03-ZONE-STATE`: 8 exact scenarios;
  `oce:canon1:8d2077c5182bfb95f94d9cc0a30011cbe3840fe90ba959e6121b5fcbf8c8331a`,
  `spec:fnv1a128:42c89b93a44cb142ca90dc45b696b963`; `tiny-heat` catches `heating_threshold_high` (1/1).
- `G36-05-05-COOLING-AIRFLOW-SETPOINT`: 13 exact scenarios;
  `oce:canon1:f3b8aebd0f8e8975a3c17d0d0a6b3eb5ad3e770f593676cd853937042dc26965`,
  `spec:fnv1a128:584753666b11e1fa987b6798be5ca519`; `temperature-equality` catches `warm_at_equality` (1/1).

Both cards copy their stamps from the engine `0.8.0` receipts and keep `status: reference`.
Three `airflow_setpoint` windows change `0.6` to `0.6000000000000001`: the correctly rounded
binary64 result of the graph's own `0.2 + 0.5 × (1.0 − 0.2)` in subtract → multiply → add order.
The other 42 Real windows keep their literals. The 16 and 324 independent matrix cases still
run separately. The routine lint checks graph/interface agreement and card admission at every
tick; `SCHEMA.md` records the converted/inherited lint handoff. (GitHub #131)

### Converted fault bundles

- `AHU-0016`, `AHU-0004` and `AHU-0022` now ship their authored text, emitted
  CXF, mutants and exact replay receipts. Their content ids change with the
  new sequence names. No clock, scenario, expectation or rule logic changed.
  The `verified` stamp now copies `content_id`, `engine_version` (`0.8.0`),
  `spec_id` and `mutants: {caught, total}` from each receipt:
  - `AHU-0016`: `oce:canon1:bfe1a653a424236fc8b67497677359c845e1237564b0c1fe0c293d9c012260a9`,
    `spec:fnv1a128:e297c2233b179506b8fd12d3c4dd00b8`, 3/3 caught. `both_open` catches `heating_threshold_high`, `cooling_threshold_high` and `no_persistence`.
  - `AHU-0004`: `oce:canon1:2c57b4fd222a41d0d1e7ba2dbe1b2cef850af7655acfbda98a00e62c391a006a`,
    `spec:fnv1a128:b6f9f49809abb0d556cdc3f8c04e1b26`, 2/2 caught. `seven_per_hour_stays_clear` catches `count_threshold_low`; `sustained_thrash` catches `no_persistence`.
  - `AHU-0022`: `oce:canon1:41929ad6002ca4fd71b8fd8363a1a5fdb9339e5706a1f5e3afe17b51f4951e53`,
    `spec:fnv1a128:13e60abb94aac9703e2a5100ece2e53d`, 3/3 caught. `marginal_oscillation` catches `absolute_threshold_high`; `hunting_onset` catches `ratio_threshold_high` and `no_persistence`.
  The converted fault lint checks card metadata, cluster and playbook references,
  adjudications, parameter paths in the emitted graph, and the diagram link.
  `AHU-0004` documents why `initial_state` names an explicit but inert default.
  The gate compares regenerated graph and mutant CXF, receipts, and card stamps;
  the other 134 faults and two reference routines retain their inherited replay
  (GitHub #130).

### Engine pin

- Advance `ENGINE_PIN` to engine `v0.8.0` (`603641e`). The inherited verifier
  passed all 1,760 fault scenarios and 361 reference routine scenarios at that pin.
  All 140 CXF files change only the `S231` binding. All 137 verified cards now
  record their measured canonical id, revision and date: `AHU-0001..0039`,
  `CHW-0001..0009`, `ERV-0001..0005`, `FCU-0001..0007`, `FPB-0001..0006`,
  `HP-0001..0008`, `HW-0001..0012`, `HX-0001..0003`, `PMP-0001..0006`,
  `RTU-0001..0011`, `SYS-0001..0010`, `TOWER-0001..0006`, `VAV-0001..0010`
  and `VFD-0001..0005`. The gate builds `oce` at the same pin and checks that
  each fault and routine registry row has exactly one verifier. No bundle is
  converted; no logic, vector or expectation changed (GitHub #129).

- `ENGINE_PIN` is `07f5c2ff6cd76cce6e01400ddc84dfbae70084ad`, the commit the
  open-control-engine tag `v0.4.0` points at (GitHub #103). It replaces
  `41e997f`, which was 146 commits behind that tag. All 137 verified cards were
  re-verified and re-recorded (`verified.engine_rev: 07f5c2f`,
  `verified.date: 2026-11-09`). No rule, vector or content id changed: every
  recorded `verified.content_id` equals the `cxf:fnv1a128:` tag the engine
  exports at `v0.4.0`, all 1,760 fault scenarios and both routine reference
  replays (21 authored scenarios and the generated matrix) pass, and across the
  1,781 authored scenarios every boundary output at every tick has the value it
  had at the old pin.

### Added

- The repository is a Cargo package, `open-control-library`, that carries the
  fault bundles as data (GitHub #126, issue #125). A host takes it as a git
  dependency at one pinned commit: `bundles()` lists the 137 fault bundles the registry lists,
  `bundle(id)` finds one, and each returns its CXF graph, its vector file and its
  card byte for byte as tracked. `ENGINE_PIN` is a constant, and `LIBRARY_COMMIT`
  is the commit the package was built from when the checkout or a clean
  packaging record says so; it is `None` for a vendored copy, so a host must
  not require it. The package has a licence (`MIT OR Apache-2.0`), is not
  marked unpublished, has no dependencies and ships no diagram; nothing is
  published to crates.io. It loads, replays and compares no graph.
  `src/bundles.rs` is generated by `python3 tools/lint/package.py --write`, and
  three gate steps are added: `python3 tools/lint/package.py` (the table matches
  the tree, the include list covers the embedded files and matches no `.svg`,
  read with gitignore's rule that a pattern matching a directory takes all of
  it), `cargo test --locked`, and `python3 tools/lint/package.py --cargo`
  (`cargo package --list` names exactly the expected files).
  `SCHEMA.md` gains "The data package" (rules K-1 to K-7), and the check planned
  for X-3 now excepts the package's five files. No rule, vector, card, content
  id or pin changed. The package is cut against the present layout at the
  present pin, so a replay through it is repeated after the conversion (#107,
  #108).

### Changed

- `SCHEMA.md` is replaced, in place, by the bundle contract (GitHub #121, issue
  #106). One contract covers every bundle kind (`fault`, `routine`, and
  `sequence`, of which none exists yet). The source of truth of a bundle is its
  authoring text form, `graph.oce`; its CXF, `graph.cxf.jsonld`, is emitted
  from that text by the `oce` tool built from the engine commit in
  `ENGINE_PIN`; and a bundle is verified when that tool has replayed its
  vectors green and each of its mutants has failed at least one scenario, with
  the receipt committed and the card's stamp copied from it (content id,
  engine version, vector set id, mutants caught). The contract states what
  verified does not claim: deployment qualification, or conformance to
  ANSI/ASHRAE Standard 231-2026 or to Guideline 36. Every rule in it names the
  check that enforces it or says `not yet checked (L<n>)`. Decided with it, by
  the owner on 2026-11-10: every identifier is at revision 1 under the prefix
  `ocl/`; the sequence name inside a graph is the bundle id in lower case with
  underscores; every bundle is emitted under the namespace
  `urn:open-control-library:bundle:`; a routine bundle keeps its four class
  files and loses `reference.json`, whose integer codes and input ordering
  move to the card; `faults/registry.json` loses `legacy_id`; a bundle's
  vectors set no parameters and assert every output. The contract also removes
  two status values that no card used and no check defined (`adopted`,
  `deprecated`), and the vector format it cites is the engine's
  `oce/vectors/v1`, in which a Real is compared bit for bit. **No file other
  than documents changed.** No bundle, dictionary, registry, lint or workflow
  is converted here: the contract is ahead of the tree until L2 (issue #107)
  and L3 (issue #108) merge, the lints still require the identifiers the files
  carry today, and every `verified` on a card still means what it meant before
  this entry. `README.md`, `routines/README.md` and `AGENTS.md` say the same.
- `tools/verify` drives the engine through complete frames (GitHub #103). The
  engine removed per-input staging and `tick` when complete frames became its
  only execution surface, so the verifier did not compile against any engine
  from `v0.2.0` on. Each tick now builds one frame in which every boundary
  input carries its latest staged value, executes it with `prepare_frame` and
  `execute_frame`, and reads expectations and traces from the boundary outputs
  that frame committed. The tick schedule is unchanged. A scenario that leaves
  a boundary input of its graph without a value at any tick now fails and names
  the input; the old driver ran it on the engine's zero or `false` seed. No
  scenario in the library relied on a seed. A `--trace-json` refusal names the
  scenario it stopped on.
- CI follows the engine repository's gate model (GitHub #104). `pr-gate.yml` runs
  on every pull request into the new `development` branch and ends in `CI OK`,
  which now requires success from every job and counts a skipped job as a
  failure. `release-gate.yml` executes the gate script after every merge into
  `development`, on release pull requests into `main`, on pushes to `main` and
  daily. `book-pages.yml` builds the book on pull requests that touch its inputs
  and publishes it from `main`. They replace `.github/workflows/ci.yml` and
  `.github/workflows/book.yml`. No rule, vector, tool source or pin changed, and
  the gate reports the same totals: 137 fault bundles, 1,760 scenarios and both
  routine reference replays.
- The verification commands run with `--locked`, on the Rust toolchain named in
  the pinned engine checkout's `rust-toolchain.toml` instead of the floating
  `stable`, so `ENGINE_PIN` selects the compiler as well as the engine.
- mdBook is installed by `tools/book/install-mdbook.sh`, which verifies the
  release archive and binary against pinned SHA-256 digests.
- The workflow-rules check pins the gate commands (GitHub #112). Every job of
  `pr-gate.yml` and `release-gate.yml` must run exactly the pinned command
  lines, in order, so a command can no longer leave a gate workflow, lose a
  flag or gain `|| true` while `CI OK` stays green. The lines are compared,
  not what surrounds them: a workflow or job `env`, a `working-directory` or an
  added action step can still change what a pinned line does. Of
  `.agents/gate.sh` the check proves that its first command is
  `set -euo pipefail` and no later line changes the shell options; that every
  `step` and `engine_step` line holds one command and no control operator; that
  each of those commands is a gate command `pr-gate.yml` runs or a call of a
  pinned function; that each pinned function matches its pin line for line and
  operator for operator; and that between them they run every gate command
  `pr-gate.yml` runs. It does not prove that a step is reached or that its
  result counts: the check reads the script and does not follow its control
  flow, so a final `exit 0`, a redefined `step` or `record`, an `if false`
  around a step, a `trap`, a heredoc that swallows a step, and a function
  written in another form that shadows a command all pass. No gate command
  changed.
- The workflow-rules check also requires, in every workflow, a plain
  SHA-pinned `uses:` line for every action, the hosted `ubuntu-latest` runner
  with no container and no services, the `bash` default shell, a timeout of at
  most 60 minutes, no job or step that is allowed to fail, no `${{ }}`
  expression in a `run:` block, and the Pages deploy job's exact condition and
  token; and in the gate workflows, the exact trigger sets and the exact inputs
  of every checkout, so that every job of `pr-gate.yml` checks out the pull
  request itself (GitHub #112).
- `release-gate.yml` checks out `github.sha` for dispatched and pull-request
  runs as it already did for pushes, instead of a ref that can move while the
  run waits (GitHub #112). Both jobs read the commit resolved when the event
  fired; the scheduled run still checks out `development` by name.
- `cxf-library/vectors/v1` has no per-vector `tolerance` any more, and the
  format is closed (GitHub #119, issue #116). `tools/verify` put no upper bound
  on an expectation's optional `tolerance`, so a large one (`1e308`, or `1e6`
  against a setpoint of 0.6) made a Real comparison that could not fail. No
  vector, routine or fixture in the repository set the field, so it is removed
  instead of bounded: a Real output matches within a fixed 1e-9 of `equals`,
  and a vector that carries `tolerance` is refused as an unknown field, by
  `tools/verify` and by `tools/routines/reference.py` (which accepted values up
  to 1e-6). Named tolerances belong to the bundle contract (GitHub #106). A
  field `SCHEMA.md` does not name is now refused instead of ignored, in the
  file, its clock, a scenario, an expectation (the bundle is reported `ERROR`)
  and a step of an input's step list (the scenario is reported `FAIL`), and
  two scenarios of one file may not share a name (`ERROR`). `--trace-json`
  refuses the same files with status 2. No bundle, vector or card changed: no
  file in the library carried an unknown field or a repeated scenario name,
  and all 137 fault bundles (1,760 scenarios) and both routine reference
  replays pass as before.

### Added

- `.agents/gate.sh`, the single local source of the gate commands
  (`bash .agents/gate.sh` mirrors the per-PR gate, `bash .agents/gate.sh full`
  is what the release gate executes), and `.github/scripts/pinned-sources.sh`,
  which fetches and checks the three pinned sibling checkouts (GitHub #104).
- A workflow-rules check with one refused fixture per rule, a tracked-file scan
  for absolute home paths, UUID-shaped strings and secret shapes, and fixtures
  for the `CI OK` result check, the pinned-sources check and the mdBook
  installer (GitHub #104).
- `AGENTS.md` (the issue-to-merge process, the standing rules, CI and the
  gate), a pull-request template and a work-item issue template (GitHub #104).

### Fixed

- The tracked-file scan fails when `git grep` cannot search (GitHub #112). An
  exit status above 1 was read as "no match" and its message discarded, so a
  scan that never ran reported the tree clean. It now exits 2, names the
  pattern and leaves git's message on stderr.
- `tools/verify` refuses vectors that compare nothing instead of reporting them
  as passed (GitHub #114). A scenario with an empty `expect` list, or with an
  expectation whose window holds no tick (it ends before it starts, ends before
  the first tick, starts after the last tick or falls between two ticks), is
  reported `FAIL`. A vectors file with no scenario, or whose `clock.step_s` or
  `clock.horizon_s` is not a finite number greater than zero, is reported
  `ERROR` for the bundle; a zero `step_s` used to run without end. Each refusal
  names the bundle, the scenario and the reason, and the run exits with status
  1. `--trace-json` now refuses a vectors file with no scenario (status 2); it
  still accepts an empty `expect` list and a zero horizon, because a trace
  compares nothing itself. `SCHEMA.md` ("Verification") states the rules and
  the exit statuses. No bundle, vector or card changed: all 137 fault bundles
  (1,760 scenarios) and both routine reference replays (21 authored scenarios
  and the generated matrix) pass as before.
- `tools/verify` refuses a clock that schedules more than 1,000,000 ticks
  (`floor(horizon_s / step_s)` of 1,000,000 or more), the limit `--trace-json`
  already had (GitHub #119, issue #116). `step_s: 1e-300` against a horizon of
  one second, or a 60 s step against `horizon_s: 1e300`, ran without end: the
  replay had no limit, and for a window with no tick inside it the coverage
  check walked the whole schedule before it could refuse the window. The clock
  is now checked first and the bundle is reported `ERROR` before any tick runs.
  The largest bundle in the library schedules 2,593 ticks.
- `tools/simharness/harness.py` refuses a run that ends inside the 3600 s lead
  margin of an ungated plant rule, and says why (GitHub #119, issue #116). It
  used to emit the window from 3600 s to the last sample, which ends before it
  starts for a run shorter than an hour (a one-sample run included); the
  verifier once passed such a window without comparing anything and now
  refuses it. A run whose last sample is at 3600 s or later is unchanged.

### Specify host evaluation requirements on the fault cards

`AHU-0002`, `AHU-0003`, `AHU-0005`, `AHU-0006`, `AHU-0007`, `AHU-0008`,
`AHU-0009`, `AHU-0010`, `AHU-0011`, `AHU-0012`, `AHU-0013`, `AHU-0014`,
`AHU-0015`, `AHU-0017`, `AHU-0018`, `AHU-0019`, `AHU-0020`, `AHU-0021`,
`AHU-0023`, `AHU-0024`, `AHU-0025`, `AHU-0026`, `AHU-0027`, `AHU-0028`,
`AHU-0029`, `AHU-0030`, `AHU-0031`, `AHU-0032`, `AHU-0033`, `AHU-0035`,
`AHU-0036`, `AHU-0037`, `AHU-0038`, `AHU-0039`, `RTU-0005`, `RTU-0006`,
`RTU-0009`, `RTU-0011`, `HW-0001`, `HW-0003`, `HW-0008`, `HW-0009`, `HW-0010`,
`HW-0011`, `VAV-0002`, `VAV-0010`, `SYS-0005`, `AHU-0034`, `FCU-0002` and
`FCU-0003` each gain a `### Host requirements` subsection under `## Notes`
stating, per card, the commissioned input evidence, the
eligibility source and its unknowns, whether loss of eligibility masks,
restarts, or restores accumulated state (including checkpoint-versus-reprime
for the windowed rules and settling-versus-persistence on RTU-0009), the
outward verdict, and the AHU-0028 suppressor states on its thirteen target
edges. Site-specific values (TMIN, minimum damper and outdoor-air fractions,
setpoint roles, sensor identities, zone populations, proof devices and
baseline provenance) are named as commissioning inputs with NO_EVAL when
uncommissioned; no default is published on their behalf. AHU-0023, AHU-0024
and HW-0008 specify commissioned run-time coverage: valid inputs during a
brief known stop still drive the sampled graph behind NO_EVAL; loss of
qualified history requires re-priming. Only the replacement AHU range tests
(GitHub #168) admit eligible samples to a completed local day's range.
AHU-0024 and AHU-0031 require fresh feedback from every served damper.
AHU-0019, AHU-0035, AHU-0036 and VAV-0002 retain persistence across eligible
scans while the same predicate holds. Documentation only: no
graph, vector, frontmatter binding, stamp, or content id changed. Conformance
cases are specified for a consuming host under GitHub #169; none is claimed
implemented by these cards. (GitHub #166)

## [0.1.0] - 2026-10-05

First tagged release (GitHub #102). The date is the preparation date; use the tag date if
they differ.

### Engine pin

- `ENGINE_PIN` is `41e997fd130c5e454446b40bcc3ba576429876b4`, open-control-engine
  `development` commit 41e997f (open-control-engine Forgejo #308). It replaces `e2ff2f8`, the tip of that
  PR's branch, which no engine branch contains. The two commits have the same
  tree, so the verified engine source is unchanged. All 137 verified cards were
  re-verified and re-recorded (`verified.engine_rev: 41e997f`,
  `verified.date: 2026-10-05`); every recorded `content_id` is unchanged.

### Added

- **137 verified fault rules** across fourteen equipment families (AHU, VAV,
  fan-powered boxes, rooftop units, heat pumps, chillers, cooling towers,
  hot-water plants, heat exchangers, fan coils, energy recovery ventilators,
  pumps, VFDs, and cross-equipment sensor health). Each rule is a card, a CXF
  graph, executable vectors and a diagram; `faults/registry.json` lists them.
  Together the vectors hold 1,760 scenarios.
- Canonical point dictionaries for fifteen equipment and zone classes, grounded
  in Brick 1.4.4 and ASHRAE 223P.
- 22 remediation playbooks and 10 fault clusters.
- Two independently authored G36-2018 reference subsequences in the routine
  catalog (thermal-zone state classification and cooling-only VAV airflow
  setpoints). They are engine-replayed reference parts, not deployable
  controllers; the generated deployment registry is empty.
- Tooling: `tools/verify` (engine-pinned rule verifier and linter),
  `tools/routine-compiler` (G36 declaration pipeline), `tools/simharness`,
  `tools/dataset_harness` (offline dataset replay), lints, and the book
  generator.
- The published book of every rule, playbook and point dictionary.
- CI on GitHub Actions (`.github/workflows/ci.yml`): lints, G36 source and
  declaration checks, routine replay, full rule verification against
  `ENGINE_PIN`, the dataset-harness fixture replay and the book build, summarized
  by a single `CI OK` status. The Forgejo workflow is removed; GitHub is the
  primary forge.

[Unreleased]: https://github.com/jscott3201/open-control-library/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/jscott3201/open-control-library/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/jscott3201/open-control-library/releases/tag/v0.2.0
[0.1.0]: https://github.com/jscott3201/open-control-library/releases/tag/v0.1.0

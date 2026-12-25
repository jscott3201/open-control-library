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

## [0.4.0] - 2026-12-25

### Release highlights

Corrected rules at the same engine pin (`00ee4ddd`, engine 0.13.0). 125 of the 139 bundles in v0.3.1
keep their content id. The
[content id table](https://github.com/jscott3201/open-control-library/blob/v0.4.0/docs/releases/v0.4.0-content-ids.md)
maps the others. A rule that keeps its id can still ask something new of a host, so read this list to
the end.

**Rules**

- **Ten rules change logic:** AHU-0014, AHU-0017, AHU-0022, AHU-0029, AHU-0034, HW-0011, RTU-0007,
  VAV-0003, VAV-0005 and VFD-0004. AHU-0017 and AHU-0034 judge only when outdoor and return air
  differ enough, and a new output says so.
- **AHU-0014 finds smaller leaks, and its alarms need a second look.** On one measured unit it also
  alarmed on 4 of 4 days called unfaulted, all judged at 10 % fan speed. The card gives the figures.
- **Fan proof is split by direction.** Eight new rules replace AHU-0039, FCU-0006, FPB-0001 and
  TOWER-0004. A fan that does not start is severity 1 and stays `PROTECTIVE`. A fan that runs without
  a command is severity 3 and is now `EXCESS_CONSUMPTION`. `retired-ids.json` is new and names the
  successors.

**What else a host changes**

- **Economizer high limits: check them again** if you took one from the card of AHU-0017 or RTU-0004
  or from the economizer playbook. Their values by climate zone were the wrong way round.
- **When to judge:**
  - RTU-0004 is NO_EVAL until the site has entered the unit's own economizer high limit. At or below
    `econ_relock_temp` it is also NO_EVAL while a second lockout is active or cannot be read.
  - VAV-0009 needs air moving through the box.
  - HX-0001 needs heat that flows the right way and an effectiveness of at most 1.
  - VFD-0001 is NO_EVAL while the drive is in bypass or local control.
  - AHU-0017 applies only where the economizer compares outdoor with return air.
  - On a unit with a return fan, AHU-0006 and AHU-0008 to AHU-0015 go by the return air damper, not by
    the outdoor air damper.
- **Fresh start:** start RTU-0004, VAV-0009 and VFD-0001 from their initial state when they can be
  judged again. Otherwise a held `yFault` can stay after its cause has gone, on VAV-0009 for hours.
- **Suppression:** AHU-0028 no longer silences AHU-0002 and AHU-0003, RTU-0003 no longer silences
  RTU-0004, and VAV-0010 no longer stops VAV-0003 and VAV-0008. Do not hide VAV-0003 behind VAV-0006.
  VFD-0005 now also silences VFD-0001.
- **Inputs:** clean short dropouts from the status that HP-0002 and TOWER-0003 read and from the mode
  that FCU-0001 reads. Give VFD-0004 one reading every 60 s, not an average of faster ones. Never
  derive the expected operating mode of AHU-0029 from the valve and damper commands.
- **Site values:** set `econ_damper_threshold` of AHU-0017 and AHU-0029 above each unit's highest
  minimum damper position. Set `zone_deadband` of VAV-0003 to at least one step of the reading: 0.6 °C
  for whole °F, 1.0 °C for whole °C.
- **Smallest values:** most parameters that keep a divisor safe now state one. Check your site values
  against it, the stored ones too. RTU-0002's stage baselines state none: keep each mapped baseline at
  1.2 K or more.

**Binding exchange**

- A reader of `oce/bind/v1` must accept a new table, `provided`, for inputs that the host computes.
  Engine 0.13.0 does not read it yet, so do not send it to that version.

Read the migration notes and the entries marked **Rule behaviour** or **Dictionary** before you load
the rules.

### Migration notes

- **AHU-0029:** load the new graph ([ids](https://github.com/jscott3201/open-control-library/blob/main/registry.json)).
  A host that still sends 3 for mechanical cooling at minimum outdoor air gets silence, not an error:
  send 4, or set `kMech.k` to 3 and never send 3 for economizing with mechanical cooling. A host
  already sending 4 is newly judged there: first set `dmprEcon.t` above each unit's minimum damper.
  Report NO_EVAL for economizing with mechanical cooling. A code you set stays. Points and outputs
  are the same (#206). ([c5a4b7d](https://github.com/jscott3201/open-control-library/commit/c5a4b7d711c710a7fda158b76f6843ef63261da9))

- **AHU-0014:** load the new graph; points and outputs are the same, and the ID is in
  [`registry.json`](https://github.com/jscott3201/open-control-library/blob/main/registry.json). A
  site's own `coil_drop_threshold` becomes the root sum of squares of its two sensor errors minus its
  smallest fan rise; without a fan between the two sensors, leave the fan rise out. A site that took
  the old card's retune of 2.1623 already has it. Expect new alarms and check MAT and SAT first
  (#208). ([321e603](https://github.com/jscott3201/open-control-library/commit/321e60350ad28d44e7d00c5cddd715ccbd123362))

- **Fan proof rules:** bind both successors to the same two points. The old `yFault` was true for
  either direction, so read `yFault` of both new rules: AHU-0040, FCU-0008 or FPB-0007 for
  `yFailToStart`, and AHU-0041, FCU-0009 or FPB-0008 for `yUnexpectedRun`. As before, the rules that
  need a running fan are NO_EVAL while either AHU rule, FCU-0008 or FPB-0007 alarms, and stay judged
  while FCU-0009 or FPB-0008 alarms. IDs:
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json)
  (#209). ([124dd78](https://github.com/jscott3201/open-control-library/commit/124dd78f6bb22654352bcd4ff5b4922469937a15))

- **Times and severity of the fan proof rules:** a failed start alarmed after 15 s (AHU), 60 s (FCU,
  FPB) or 120 s (TOWER), and now after 15 s at severity 1. Set `start_proof_time` above the slowest
  healthy start. A stop took the same times, and now 60 s at severity 3. Set `command_off_time`
  above the slowest healthy stop. Add the interval at which the host refreshes the status to both
  (#209, #241). ([124dd78](https://github.com/jscott3201/open-control-library/commit/124dd78f6bb22654352bcd4ff5b4922469937a15))

- **Alarms and settings under AHU-0039, FCU-0006, FPB-0001 or TOWER-0004:** close an open alarm; the
  new rule raises it again if the mismatch lasts. Copy a suppression to the rule of the direction it
  was meant for, or to both. Copy only times that the site chose, not old defaults:
  `start_proof_time` to the start rule's `start_proof_time`, `stop_proof_time` to the stop rule's
  `command_off_time`. Leave `stop_mismatch_time` at 15 s (#209, #241). ([124dd78](https://github.com/jscott3201/open-control-library/commit/124dd78f6bb22654352bcd4ff5b4922469937a15))

- **Tower fan proof:** bind TOWER-0007 and TOWER-0008 to the two points of TOWER-0004. The old
  `yFault` was true for either direction, so read `yFault` of both new rules: TOWER-0007 for
  `yFailToStart` and TOWER-0008 for `yUnexpectedRun`. As before, the rules that need a running fan
  are NO_EVAL while TOWER-0007 alarms, and stay judged while TOWER-0008 alarms. IDs:
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json)
  (#241). ([124dd78](https://github.com/jscott3201/open-control-library/commit/124dd78f6bb22654352bcd4ff5b4922469937a15))

- **AHU-0017, AHU-0034:** new output `yTempDeltaOk`, new parameter `delta_min` (`deltaOk.t`, 6.0 °C)
  and new IDs in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json).
  Inputs are the same. Move a commissioned site value of your own difference gate into `delta_min`,
  then drop that gate and keep feeding samples. Report NO_EVAL while `yTempDeltaOk` is false;
  `yFault` is then false. Lower `delta_min` only above the two sensors' combined error (#323). ([ce1247e](https://github.com/jscott3201/open-control-library/commit/ce1247eaca7c4db3b09c72ffd8927f56c18367ed))

- **VAV-0003:** new ID in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json); points
  and parameter paths are the same. If you bind one setpoint to both inputs, the rule now never
  alarms: bind the effective heating and cooling setpoints. If you changed `zone_deadband`, up or
  down, the band now starts that far above the heating setpoint, not below; a negative value now
  brings the old alarms back. If you set `aboveHtg.t` alone, reverse its sign to keep your edge.
  Otherwise set nothing, unless the reading comes in whole degrees: `zone_deadband` must then be at
  least one step, 0.6 °C for whole °F and 1.0 °C for whole °C (#324). ([da0781f](https://github.com/jscott3201/open-control-library/commit/da0781fd73c0ef0fec8dc7df7899f90a20739dec))

- **AHU-0022:** new ID in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json).
  Drop `long_window` and `k`, add `smoothing_window` (`smooth.delta`), and set `window` at
  `mu.delta`, `mad.delta` and `drift.delta`. Send a frame every 30 s or faster (60 s supported).
  While the rule may not judge, drop its state. Report NO_EVAL for 62 min after every fresh start
  (`smoothing_window` + 2 × `window` + `alarm_delay`). Expect new alarms on units that always
  hunt (#327). ([7dc89eb](https://github.com/jscott3201/open-control-library/commit/7dc89eb1adbca950a732f5a4bd443544f16aee9e))

- **RTU-0007:** new output `yBaselineInvalid`, new parameter `min_baseline` and new IDs in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json).
  Every baseline below 0.1 K now alarms once the compressor has run long enough: 0.05 K
  with no split was silent. No real fit is that small. Publish at least 0.1 K. When `yFault` and `yBaselineInvalid` are both true, fix the
  baseline, not the coil; the flag alone is no alarm. At 0.1 K and above verdicts are
  unchanged (#329). ([f2190f4](https://github.com/jscott3201/open-control-library/commit/f2190f462d0a1dc955ad58972bf7528a124ee1c3))

- **Binding requests:** a reader of `oce/bind/v1` must require the array `host.provided` and accept the
  decision `provided`, the selection `{"provided": id}` and the reasons `host-declared` and `has-role`.
  The host fills that slot of the plan itself. It writes the array, empty if unused, only once its
  engine reads it: 0.13.0 refuses it as `unknown`. See the
  [exchange](https://github.com/jscott3201/open-control-library/blob/main/docs/design/binding-exchange.md) (#345). ([0843963](https://github.com/jscott3201/open-control-library/commit/084396372c15530871d23556949ee09ed79869c2))

- HW-0011, VAV-0005 and VFD-0004: load the new graphs; points and outputs are the same, and the
  ids are in [`registry.json`](https://github.com/jscott3201/open-control-library/blob/main/registry.json).
  The new parameter `startup_wait` is twice the averaging window: re-set it with the window. Report
  NO_EVAL for two windows, not one, after every return to a valid state. The graph covers engine start
  only (#412). ([e1f82e0](https://github.com/jscott3201/open-control-library/commit/e1f82e004245390b165b93b24c13ea554f1751ce))

### Added

- `retired-ids.json` lists each fault ID that is no longer in use, the release that retired it and
  the rules that replace it. The data package has it as `RETIRED_IDS`. The lint keeps an ID from
  being reused and refuses a gap in a family's numbers (#209). ([124dd78](https://github.com/jscott3201/open-control-library/commit/124dd78f6bb22654352bcd4ff5b4922469937a15))

- Record the [event counters v2 design](https://github.com/jscott3201/open-control-library/blob/development/docs/design/event-counters-v2.md): a ring of age timers, a host continuity input and the longest gap each rule accepts, with measurements and a build plan (#285). ([78ed5fe](https://github.com/jscott3201/open-control-library/commit/78ed5feb49eaec9c5fee1f21941624e1db5a0d0e))

- The gate replays one scenario for each rule whose card states a `min`, with the parameter at that
  value, in Checked execution. It also shows that the engine refuses the same scenario at 0 and that
  a larger value gives other outputs. The scenarios are in `evidence/parameter-limits.json` (#330). ([98473a7](https://github.com/jscott3201/open-control-library/commit/98473a7e8f1ab1e88fa4d4ee316ccf0ec0519aab))

- A card parameter can state `min`, `max` and `range_basis`: the smallest and largest value a host may
  set, and why. They are in the front matter of `card.md` and on each rule's book page. The engine
  does not read them, so a host checks its site values itself (#330). ([98473a7](https://github.com/jscott3201/open-control-library/commit/98473a7e8f1ab1e88fa4d4ee316ccf0ec0519aab))

- RTU-0007: one scenario shows that a baseline at the 0.1 K floor is itself the divisor, and two
  mutants that divide by something larger there are caught. The verdicts do not change (#330). ([98473a7](https://github.com/jscott3201/open-control-library/commit/98473a7e8f1ab1e88fa4d4ee316ccf0ec0519aab))

- The gate replays every scenario of every fault rule in Checked execution, the default on a host,
  and fails on a refused frame. `oce verify` replays in Reference execution, so a rule that divides
  by zero could pass it (#331). ([940fe44](https://github.com/jscott3201/open-control-library/commit/940fe4434ff45d8b9cf682f0210519d17813cec4))

- Freeze 42 binding controls for the `provided` table, not yet qualified on an engine, and re-freeze all
  165 requests with the empty table. No answer moves. The gate names the digest of what is frozen and of
  what the pinned engine reads, and fails when the pinned engine reads the table (#345). ([0843963](https://github.com/jscott3201/open-control-library/commit/084396372c15530871d23556949ee09ed79869c2))

- Add a [design note](https://github.com/jscott3201/open-control-library/blob/development/docs/design/fault-lab-cases-labels-and-scores.md)
  for the fault rule lab: the test case and label files, the score report and how it fills a
  dataset record, sealed days, and five worked cases with their figures (#394). ([86b8191](https://github.com/jscott3201/open-control-library/commit/86b8191e17b58a3f15e6befe76f421802dfe1509))

### Changed

- Re-pin the binding evidence of the hx family to the new dictionary text, and of 22 rules to their
  new cards. All 161 answers and all content ids are unchanged (#173, #192, #205). ([1b0bd34](https://github.com/jscott3201/open-control-library/commit/1b0bd34401c1378e6c5aed9f69ddef070a795eae))

- **Rule behaviour:** If a unit also locks free cooling out on enthalpy or on the difference to return
  air, RTU-0004 is NO_EVAL while that applies (or if you cannot tell) and outdoor air is not above
  `econ_relock_temp`; start it fresh after that. Above it, an open damper is still a fault (#205). ([1b0bd34](https://github.com/jscott3201/open-control-library/commit/1b0bd34401c1378e6c5aed9f69ddef070a795eae))

- **Rule behaviour:** Report NO_EVAL for RTU-0004 until the site has entered the unit's own fixed
  dry-bulb limit in `econ_lockout_temp` and that value plus 1 °C in `econ_relock_temp`. The defaults
  never count as entered: they alarm on healthy units. The rule does not apply without such a limit (#205). ([1b0bd34](https://github.com/jscott3201/open-control-library/commit/1b0bd34401c1378e6c5aed9f69ddef070a795eae))

- Re-pin the binding evidence of the ahu family to the new dictionary text, and of AHU-0029 to its
  new graph and card. All 161 answers are unchanged (#206). ([c5a4b7d](https://github.com/jscott3201/open-control-library/commit/c5a4b7d711c710a7fda158b76f6843ef63261da9))

- AHU-0029's card: set `econ_damper_threshold` for each unit, above its highest minimum position. A
  healthy unit in heating with a 35% minimum alarms at the default of 30%. The rule reads commands,
  so an alarm can point at a loop that makes up for a stuck or leaking valve (#206). ([c5a4b7d](https://github.com/jscott3201/open-control-library/commit/c5a4b7d711c710a7fda158b76f6843ef63261da9))

- **Dictionary:** ahu `Expected_Operating_Mode` uses the state numbers of Guideline 36, 5.16.14: 1
  heating, 2 economizer, 4 mechanical cooling at minimum outdoor air (was 3). Never derive the point
  from the valve and damper commands (#206). ([c5a4b7d](https://github.com/jscott3201/open-control-library/commit/c5a4b7d711c710a7fda158b76f6843ef63261da9))

- Re-pin the binding evidence of AHU-0014 to its new card and CXF, and of AHU-0015 and FCU-0004 to
  cards that no longer describe its old threshold. All 161 answers are unchanged (#208). ([321e603](https://github.com/jscott3201/open-control-library/commit/321e60350ad28d44e7d00c5cddd715ccbd123362))

- The AHU-0014 card states its first result on measured data. On one test unit the rule alarmed on 4
  of 4 days called unfaulted. The fan was at 10 % speed in every judged minute, so the data cannot
  show whether that is the cause. Look at the sensor trends before anyone is sent (#208). ([04c0016](https://github.com/jscott3201/open-control-library/commit/04c0016b13284581d9ac2601c21ebd875bebdca2))

- Re-pin the binding evidence of AHU-0014, TOWER-0007 and TOWER-0008 to their new cards. All 165
  answers and all content ids are unchanged (#208, #429). ([04c0016](https://github.com/jscott3201/open-control-library/commit/04c0016b13284581d9ac2601c21ebd875bebdca2))

- The binding evidence holds the eight new fan rules in place of the four retired ones: 165 answers.
  Re-pin the ahu and tower families to their new dictionary notes, and 15 rules to their new cards.
  The answers of all other rules are unchanged (#209, #241). ([124dd78](https://github.com/jscott3201/open-control-library/commit/124dd78f6bb22654352bcd4ff5b4922469937a15))

- The dataset harness judges FPB-0002 to FPB-0008. A manifest that names FPB-0001 is refused: name
  FPB-0007 and FPB-0008, and give both the `occupied`, `enabled` and `point_valid` gates (#209). ([124dd78](https://github.com/jscott3201/open-control-library/commit/124dd78f6bb22654352bcd4ff5b4922469937a15))

- **Breaking (identity):** AHU-0039, FCU-0006 and FPB-0001 retire. AHU-0040, FCU-0008 and FPB-0007
  report a fan that does not start, after 15 s, severity 1. AHU-0041, FCU-0009 and FPB-0008 report
  one that runs without a command, severity 3: 60 s after a stop, or 15 s after it starts by itself
  (#209). ([124dd78](https://github.com/jscott3201/open-control-library/commit/124dd78f6bb22654352bcd4ff5b4922469937a15))

- **Breaking (identity):** TOWER-0004 retires. TOWER-0007 reports a tower fan that does not start,
  after 15 s, at severity 1. TOWER-0008 reports a tower fan that runs without a command, at severity
  3: 60 s after a stop, or 15 s after it starts by itself (#241). ([124dd78](https://github.com/jscott3201/open-control-library/commit/124dd78f6bb22654352bcd4ff5b4922469937a15))

- Re-pin the binding evidence of AHU-0017, AHU-0034 and AHU-0037 to their new graphs and cards.
  All 161 answers are unchanged (#323). ([ce1247e](https://github.com/jscott3201/open-control-library/commit/ce1247eaca7c4db3b09c72ffd8927f56c18367ed))

- **Breaking (identity):** AHU-0017 and AHU-0034 judge only while outdoor and return air are more
  than 6.0 °C apart, and publish that as `yTempDeltaOk`. Both alarmed at 1.5 °C, which the error of
  two sensors can make alone. The alarm delay starts over when the difference returns (#323). ([ce1247e](https://github.com/jscott3201/open-control-library/commit/ce1247eaca7c4db3b09c72ffd8927f56c18367ed))

- Re-pin the binding evidence of VAV-0001, VAV-0002, VAV-0003, VAV-0006, VAV-0008, VAV-0009 and
  VAV-0010 to their new cards, and of VAV-0003 to its new graph. All 161 answers are unchanged (#324). ([da0781f](https://github.com/jscott3201/open-control-library/commit/da0781fd73c0ef0fec8dc7df7899f90a20739dec))

- VAV-0003 leaves cluster CLU-05, and `clusters` on its card is empty. An oversized minimum airflow or
  too cold supply air no longer causes its alarm, so do not expect it to clear, or hide it, behind
  VAV-0006. It keeps the `vav-min-flow-reheat` playbook (#324). ([da0781f](https://github.com/jscott3201/open-control-library/commit/da0781fd73c0ef0fec8dc7df7899f90a20739dec))

- **Breaking (identity):** VAV-0003 counts a zone as satisfied from its heating setpoint plus
  `zone_deadband` (21.5 °C at a setpoint of 21 °C), not minus. It no longer alarms on a zone that a
  working loop holds at its heating setpoint, during warm-up or for hours in cold weather (#324). ([da0781f](https://github.com/jscott3201/open-control-library/commit/da0781fd73c0ef0fec8dc7df7899f90a20739dec))

- **Breaking (identity):** AHU-0022 goes on reporting hunting while it lasts, also when it was
  there from the start. It no longer uses the unit's own 2 h baseline. A 120 s average keeps out
  noise, and only swings both ways start the alarm. The card gives the limits for a setpoint that
  moves (#327). ([7dc89eb](https://github.com/jscott3201/open-control-library/commit/7dc89eb1adbca950a732f5a4bd443544f16aee9e))

- Re-pin the binding evidence of AHU-0022 to its new card and CXF, and of AHU-0033, SYS-0006,
  VAV-0005 and VFD-0004 to cards that no longer describe its old baseline test. All 161 answers
  are unchanged (#327). ([7dc89eb](https://github.com/jscott3201/open-control-library/commit/7dc89eb1adbca950a732f5a4bd443544f16aee9e))

- Re-pin the binding evidence of the eleven rtu rules to the new dictionary bytes, and
  RTU-0007's to its new card and CXF; all 161 answers are unchanged (#329). ([f2190f4](https://github.com/jscott3201/open-control-library/commit/f2190f462d0a1dc955ad58972bf7528a124ee1c3))

- **Dictionary:** The rtu `cond_split_baseline` note asks the host for a value at or above
  RTU-0007's `min_baseline` instead of a strictly positive one. Name, class and unit are
  unchanged (#329). ([f2190f4](https://github.com/jscott3201/open-control-library/commit/f2190f462d0a1dc955ad58972bf7528a124ee1c3))

- **Breaking (identity):** RTU-0007 guards its baseline before the division, so no finite
  baseline makes Checked execution refuse a frame. One below the new `min_baseline` (0.1 K)
  raises `yFault` on purpose, and the new output `yBaselineInvalid` is true (#329). ([f2190f4](https://github.com/jscott3201/open-control-library/commit/f2190f462d0a1dc955ad58972bf7528a124ee1c3))

- `SCHEMA.md` states that an output that explains a true `yFault` never ends in `Ok`, the
  suffix of evaluability flags. All 44 outputs that end in `Ok` already comply (#329). ([f2190f4](https://github.com/jscott3201/open-control-library/commit/f2190f462d0a1dc955ad58972bf7528a124ee1c3))

- Binding evidence: re-pin the requests of the 14 rules with a divisor limit, and of RTU-0002, to
  their new cards. All 161 answers are byte-identical (#330). ([98473a7](https://github.com/jscott3201/open-control-library/commit/98473a7e8f1ab1e88fa4d4ee316ccf0ec0519aab))

- **Rule behaviour:** a host may no longer set a divisor below the `min` on the card of AHU-0006,
  AHU-0021, AHU-0030, CHW-0001, ERV-0001, HP-0001, HW-0002, RTU-0005, RTU-0006, RTU-0007, VAV-0004,
  VAV-0007, VAV-0008 and VAV-0009. Defaults, graphs and content ids are unchanged (#330). ([98473a7](https://github.com/jscott3201/open-control-library/commit/98473a7e8f1ab1e88fa4d4ee316ccf0ec0519aab))

- **Breaking (format):** The binding exchange `oce/bind/v1` gains the host table `provided`, with the
  decision `provided`, for an input that the host computes and that has no building point. It holds only
  `oco:SoftwareSignal` and its named subclasses outside `oco:DerivedSignal`, without a role (#345). ([0843963](https://github.com/jscott3201/open-control-library/commit/084396372c15530871d23556949ee09ed79869c2))

- Re-pin the binding evidence of RTU-0003, RTU-0004, VAV-0003, VAV-0008, VAV-0010, VFD-0001 and
  VFD-0005 to their new card bytes; all 161 answers are unchanged (#359). ([41f2d91](https://github.com/jscott3201/open-control-library/commit/41f2d910558b570f9ea3c6aa6b4dd738864e13ec))

- `SCHEMA.md` says that an `ambiguous` verdict marks a rule that cannot say which sensor drifted,
  or whether one did, and that its card says what a host does with the rules that read the
  points (#359). ([41f2d91](https://github.com/jscott3201/open-control-library/commit/41f2d910558b570f9ea3c6aa6b4dd738864e13ec))

- Re-pin the binding evidence of AHU-0002, AHU-0003, AHU-0028, AHU-0032, SYS-0005 and SYS-0010 to
  their new card bytes; all 161 answers are unchanged (#360). ([edb58f3](https://github.com/jscott3201/open-control-library/commit/edb58f3347f1d844a2c9c47f89ac6121085a01a6))

- **Rule behaviour:** VAV-0009 is NO_EVAL without airflow, when a warming box read as a leak. Go by box
  airflow and proven air handler fan; with the fan alone, a closed damper is not seen. Start fresh when
  air returns: the one-hour wait begins again, so a box that often stops is rarely judged (#371). ([1b0bd34](https://github.com/jscott3201/open-control-library/commit/1b0bd34401c1378e6c5aed9f69ddef070a795eae))

- Binding evidence: re-pin the requests of HW-0011, VAV-0005 and VFD-0004 to their new graphs and
  cards. All 161 answers are byte-identical (#412). ([e1f82e0](https://github.com/jscott3201/open-control-library/commit/e1f82e004245390b165b93b24c13ea554f1751ce))

- `SCHEMA.md`, V-9: an expectation of a rule that averages sampled readings is the verdict of the
  continuous signal, and a scenario near a limit states its continuous value and the limit (#412). ([e1f82e0](https://github.com/jscott3201/open-control-library/commit/e1f82e004245390b165b93b24c13ea554f1751ce))

- TOWER-0007 and TOWER-0008 also name the `proof-of-operation` playbook, which now lists them (#429). ([04c0016](https://github.com/jscott3201/open-control-library/commit/04c0016b13284581d9ac2601c21ebd875bebdca2))

### Fixed

- **Rule behaviour:** Clean the status that HP-0002, TOWER-0003 and FCU-0001 read: each dropout that
  lands on a frame counts as an event, and a slower frame only samples fewer of them. The 57 s lower
  limit on the tick, which two of the cards mentioned, does not exist. IDs are unchanged (#173). ([1b0bd34](https://github.com/jscott3201/open-control-library/commit/1b0bd34401c1378e6c5aed9f69ddef070a795eae))

- **Rule behaviour:** Give VFD-0004 one frame every 60 s, and from faster data take one reading a
  minute, not an average. A slower tick misses fast hunting; at a few seconds sensor noise counts as
  crossings. The 14.3 s limit on the card and in the pump playbook was wrong. IDs are unchanged (#173). ([1b0bd34](https://github.com/jscott3201/open-control-library/commit/1b0bd34401c1378e6c5aed9f69ddef070a795eae))

- **Rule behaviour:** Publish no hx effectiveness above 1: it is impossible, and read as healthy. Exactly
  1 is still judged. Above 1, HX-0001 is NO_EVAL; if that lasts, show a sensor or data problem and
  check for entering and leaving sensors swapped on both sides. IDs are unchanged (#192). ([1b0bd34](https://github.com/jscott3201/open-control-library/commit/1b0bd34401c1378e6c5aed9f69ddef070a795eae))

- **Dictionary:** hx `Heat_Exchanger_Effectiveness` is no longer called sign-independent. Check
  the direction before you use the magnitude: give no value if heat does not clearly flow from the
  warmer inlet to the cooler one, or if the inlets are equal or closer than the commissioned
  separation (#192). ([1b0bd34](https://github.com/jscott3201/open-control-library/commit/1b0bd34401c1378e6c5aed9f69ddef070a795eae))

- **Rule behaviour:** HX-0001 is NO_EVAL, not healthy, while heat seems to flow from the cooler
  inlet to the warmer one or its direction is unknown. An exchanger that moves no measurable heat
  is NO_EVAL too: show that state. IDs are unchanged (#192). ([1b0bd34](https://github.com/jscott3201/open-control-library/commit/1b0bd34401c1378e6c5aed9f69ddef070a795eae))

- AHU-0017, RTU-0004 and the economizer playbook no longer give high limits by climate zone; the
  values were the wrong way round. If you entered a limit from that table, check it again: the energy
  code and edition that apply to the site say what the unit's limit should be (#205). ([1b0bd34](https://github.com/jscott3201/open-control-library/commit/1b0bd34401c1378e6c5aed9f69ddef070a795eae))

- AHU-0006 and AHU-0008 to AHU-0015 cite addendum p to Guideline 36-2021 and name its table of
  operating states for each damper arrangement. On a unit with a return fan the return air damper
  decides, not the outdoor air damper: check how you tell the states apart. No limit changes (#205). ([1b0bd34](https://github.com/jscott3201/open-control-library/commit/1b0bd34401c1378e6c5aed9f69ddef070a795eae))

- The missing-reset playbook gives Guideline 36's present starting values: both resets step every 2
  minutes, the SAT responds 0.3 °F per request (was 0.5), and duct pressure trims 0.05 in. w.g. (was
  0.03) down to 0.1 (was 0.2). Respond need no longer exceed trim (#205). ([1b0bd34](https://github.com/jscott3201/open-control-library/commit/1b0bd34401c1378e6c5aed9f69ddef070a795eae))

- AHU-0023 and AHU-0024 say when a working reset still gives a flat day: a supply air setpoint at its
  lowest on a hot day or at its highest on a cold one, or a duct pressure setpoint resting at one end.
  Compare the day's weather and requests with the reset's limits before you change it (#205). ([1b0bd34](https://github.com/jscott3201/open-control-library/commit/1b0bd34401c1378e6c5aed9f69ddef070a795eae))

- FPB-0003 and VAV-0009 say how they differ from Guideline 36's leaking-valve alarm. PMP-0003 and
  HW-0009 cite the addenda that were read. PMP-0003 reports a pump switched on by hand after 60 s,
  where the guideline takes 15 s (#205). ([1b0bd34](https://github.com/jscott3201/open-control-library/commit/1b0bd34401c1378e6c5aed9f69ddef070a795eae))

- **Breaking (identity):** AHU-0029 tests state 4, mechanical cooling at minimum outdoor air. It
  tested 3, which Guideline 36 gives to economizing with mechanical cooling. A host that sends those
  numbers had an alarm on a healthy unit in state 3 and none on an open damper in state 4 (#206). ([c5a4b7d](https://github.com/jscott3201/open-control-library/commit/c5a4b7d711c710a7fda158b76f6843ef63261da9))

- **Breaking (identity):** AHU-0014 subtracts the fan heat from its threshold, which is now 2.1623 °C
  and not 4.1623 °C, as Addendum p to Guideline 36-2021 does. It reports cooling valve leaks it
  missed before. Sensor errors within the guideline's allowances can now raise it on a healthy unit
  (#208). ([321e603](https://github.com/jscott3201/open-control-library/commit/321e60350ad28d44e7d00c5cddd715ccbd123362))

- The fan proof cards cite the clauses that publish their times: Guideline 36-2021 addendum u for air
  handlers, terminal units and fan coil units, 36-2018 addendum x for tower fans. The FCU, FPB and
  tower cards had said that no source gives them (#209, #241). ([124dd78](https://github.com/jscott3201/open-control-library/commit/124dd78f6bb22654352bcd4ff5b4922469937a15))

- **Rule behaviour:** Bind AHU-0017 only where the economizer compares outdoor with return air, and
  set its damper limit for each unit. AHU-0034's card had the sensor error the wrong way round: an
  outdoor sensor that reads high makes the alarm, one that reads low hides it (#323). ([ce1247e](https://github.com/jscott3201/open-control-library/commit/ce1247eaca7c4db3b09c72ffd8927f56c18367ed))

- The cards of AHU-0034 and AHU-0037 no longer list a freeze-protection or low-limit loop as a
  cause. Such a loop closes the outdoor air damper, so it hides both faults while it acts (#323). ([ce1247e](https://github.com/jscott3201/open-control-library/commit/ce1247eaca7c4db3b09c72ffd8927f56c18367ed))

- VAV-0003's card puts the control sequence first and no longer lists a leaking, stuck or
  miscalibrated valve as a cause: the rule reads the valve command. The cards of VAV-0008 and
  VAV-0009 and the reheat playbook follow, and send a leaking valve to VAV-0009 (#324). ([da0781f](https://github.com/jscott3201/open-control-library/commit/da0781fd73c0ef0fec8dc7df7899f90a20739dec))

- The cards of VAV-0001, VAV-0002, VAV-0006 and VAV-0010 describe VAV-0003 with its new band. In cold
  weather, the only zone rule that still reports reheat holding a zone at its heating setpoint is
  VAV-0001, on a box with an oversized minimum airflow (#324). ([da0781f](https://github.com/jscott3201/open-control-library/commit/da0781fd73c0ef0fec8dc7df7899f90a20739dec))

- **Rule behaviour:** RTU-0003 no longer suppresses RTU-0004, which reads neither supply nor
  mixed air, so a drifting mixed air sensor cannot hide a valid economizer alarm. No rtu rule
  checks the outdoor air sensor that RTU-0004 reads. IDs are unchanged (#359). ([41f2d91](https://github.com/jscott3201/open-control-library/commit/41f2d910558b570f9ea3c6aa6b4dd738864e13ec))

- RTU-0004 diagnosis 4 had the outdoor air sensor the wrong way round. A wrong reading that the
  unit controller shares keeps the rule silent; only one that the rule alone reads raises a false
  alarm. The card also names what cover other families give (#359). ([41f2d91](https://github.com/jscott3201/open-control-library/commit/41f2d910558b570f9ea3c6aa6b4dd738864e13ec))

- **Rule behaviour:** VAV-0010 marks the zone temperature `ambiguous`, not `invalid_while_active`.
  Keep evaluating VAV-0003 and VAV-0008 meanwhile: a zone kept at another setpoint than its neighbors,
  or a box out of capacity, trips it as easily as a drifting sensor. IDs are unchanged (#359). ([41f2d91](https://github.com/jscott3201/open-control-library/commit/41f2d910558b570f9ea3c6aa6b4dd738864e13ec))

- **Rule behaviour:** VFD-0005 also suppresses VFD-0001 on the same drive: in bypass or local
  control a drive does not follow its command. Start VFD-0001 fresh when the drive returns, or its
  held `yFault` outlasts VFD-0005 until the speed catches up. IDs are unchanged (#359). ([41f2d91](https://github.com/jscott3201/open-control-library/commit/41f2d910558b570f9ea3c6aa6b4dd738864e13ec))

- **Rule behaviour:** AHU-0028 no longer suppresses AHU-0002 and AHU-0003, so the side of the
  outdoor and return envelope that failed can be shown. Show them beside AHU-0028: the three
  describe one event and a host may group them. IDs are unchanged (#360). ([edb58f3](https://github.com/jscott3201/open-control-library/commit/edb58f3347f1d844a2c9c47f89ac6121085a01a6))

- **Breaking (identity):** HW-0011, VAV-0005 and VFD-0004 stay silent for two averaging windows
  after engine start: half-full averages no longer report hunting. The earliest alarm comes after
  65, 75 and 35 min. The cards say when a load or setpoint step ends an alarm although the hunt
  goes on (#412). ([e1f82e0](https://github.com/jscott3201/open-control-library/commit/e1f82e004245390b165b93b24c13ea554f1751ce))

## [0.3.1] - 2026-12-20

### Release highlights

A pin-only release, so a host can follow engine 0.13.0. `ENGINE_PIN` moves to `00ee4ddd`
(engine 0.13.0), and every bundle is re-emitted and re-verified at it. Engine 0.13.0 leaves state
layout out of the content id, so every `verified.content_id` moves once; no bundle id moves. The
[content id table](https://github.com/jscott3201/open-control-library/blob/v0.3.1/docs/releases/v0.3.1-content-ids.md)
maps each old id to its new one and gives the cause.

- 18 rules change logic since v0.3.0. The eight event counter rules move to sampled counters
  with `yWindowValid` ([#278](https://github.com/jscott3201/open-control-library/pull/278), [#280](https://github.com/jscott3201/open-control-library/pull/280), [#281](https://github.com/jscott3201/open-control-library/pull/281)), and
  change again with [counters v2](https://github.com/jscott3201/open-control-library/issues/285). The ten divisor guards
  ([#322](https://github.com/jscott3201/open-control-library/issues/322)) mean a host in Checked execution never has a frame refused in normal
  operation.
- Binding requests name each source by path and digest, not by commit ([#284](https://github.com/jscott3201/open-control-library/issues/284)).
- Point dictionary rows must carry the Boolean `provisional`; 14 sys, vav and zone rows may omit
  it until their family is reviewed. Six ahu rows are confirmed ([#313](https://github.com/jscott3201/open-control-library/pull/313),
  [#318](https://github.com/jscott3201/open-control-library/pull/318)).

The other 121 bundles keep v0.3.0's logic, outputs and parameters. See the migration notes below
before refreshing stored content ids or rebinding the 18 changed rules.

### Migration notes

- **AHU-0004, FCU-0001:** `os_max` is now an Integer threshold (default `7`, was Real `7.0`).
  Pass a whole number: `oce validate` reports a Real value, `7.0` included, as
  `parameter-kind-mismatch`. A site that set a fractional value passes its floor, which alarms
  on the same counts because the count is whole and the comparison strict (`count > 7.5` is
  `count > 7`) (#266). ([307f050](https://github.com/jscott3201/open-control-library/commit/307f0503fe0d78fbe177e58b03e144638c276237))

- **AHU-0004, FCU-0001:** Bind `yWindowValid` and report NO_EVAL while it is false; on
  FCU-0001 it replaces `yWindowFull`. Stop setting `initial_state`, `initial_operating_state`,
  `count_window`, `count_scale` and `alarm_delay`. Deliver a frame at every 300 s (AHU-0004)
  or 180 s (FCU-0001) sample instant or more often. A site that retuned `alarm_delay` asks
  for a variant ([Engine #1228](https://github.com/jscott3201/open-control-engine/issues/1228)).
  New IDs are in [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json) (#266). ([307f050](https://github.com/jscott3201/open-control-library/commit/307f0503fe0d78fbe177e58b03e144638c276237))

- **HP-0002, HW-0001:** Bind `yWindowValid` and report NO_EVAL while it is false, for HP-0002
  on every branch. Stop setting `count_window`, `count_scale` and `alarm_delay`; to retune a
  delay, ask for a variant ([Engine #1228](https://github.com/jscott3201/open-control-engine/issues/1228)). Frame at every 300 s sample instant or faster: a regular
  tick above 300 s, valid before up to 360 s (HW-0001) or 450 s (HP-0002), now reads NO_EVAL
  mostly, and from 325 s always. New IDs are in [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json) (#267). ([15707e3](https://github.com/jscott3201/open-control-library/commit/15707e3bf031f35143b5d7a7598d5a6e431909b8))

- **CHW-0009, PMP-0004, RTU-0001, TOWER-0003:** Bind `yWindowValid` and report NO_EVAL while it
  is false. Stop setting `initial_running_status`, `count_scale`, `evaluation_window` (CHW-0009,
  PMP-0004), `count_window` and `alarm_delay` (RTU-0001, TOWER-0003); to retune those, ask for a
  variant ([Engine #1228](https://github.com/jscott3201/open-control-engine/issues/1228)). Frame
  at every 60 s sample instant or faster: a regular tick above 60 s, valid before up to 300 to
  600 s, now reads NO_EVAL for good. New IDs are in [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json) (#267). ([885a71a](https://github.com/jscott3201/open-control-library/commit/885a71ae5bf712ed3314d44d5cf994259cddb6d0))

- **HP-0002, HW-0001:** `max_defrost_frequency` and `max_starts_per_hour` are now Integer
  thresholds (default `4`, was Real). Pass a whole number, `4` and not `4.0`: `oce validate`
  reports a Real value as `parameter-kind-mismatch`. A site that set a fractional value passes
  its floor, which alarms on the same counts because the count is whole and the comparison
  strict (#267). ([15707e3](https://github.com/jscott3201/open-control-library/commit/15707e3bf031f35143b5d7a7598d5a6e431909b8))

- **CHW-0009, PMP-0004, RTU-0001, TOWER-0003:** `max_starts` and `max_starts_per_hour` are now
  Integer thresholds (defaults `3`, `4`, `6` and `5`, were Real). Pass a whole number, `3` and
  not `3.0`: `oce validate` reports a Real value as `parameter-kind-mismatch`. A site that set a
  fractional value passes its floor, which alarms on the same counts because the count is whole
  and the comparison strict (#267). ([885a71a](https://github.com/jscott3201/open-control-library/commit/885a71ae5bf712ed3314d44d5cf994259cddb6d0))

- Write `provisional` on every row of a point dictionary you maintain: `false`
  only for a mapping you have reviewed, `true` for any other. Readers keep
  treating a missing flag as not confirmed, because 14 sys, vav and zone rows
  omit it until their family is reviewed (#304). ([06e0bab](https://github.com/jscott3201/open-control-library/commit/06e0bab8cf7f0499fb161305bc305bb86bd168ca))

- **All 139 bundles:** Replace each stored `verified.content_id` and `engine_version` with the
  new ones in [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json);
  receipt ids move too. The [table](https://github.com/jscott3201/open-control-library/blob/main/docs/releases/v0.3.1-content-ids.md)
  maps each old id to its new one. For the 121 moved by the engine alone, logic, outputs and
  parameters are unchanged. The 18 with new logic follow their own notes; the eight counters
  change again with #285. Point-mapping changes since v0.3.0 have their own entries (#310). ([1f71d35](https://github.com/jscott3201/open-control-library/commit/1f71d350688cdff33c1fceac8e458c1ed0bea8a0))

- **AHU-0006, AHU-0021, AHU-0030:** `verified.content_id`, `verified.spec_id` and
  `verified.mutants` change (each gains a `denominator_branches_swapped` mutant), as do
  their file digests in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json),
  which has the new IDs. AHU-0006's scenario `zero_denominator_infinite_fraction_silent` is
  now `zero_denominator_divide_guard`. Point bindings, parameters and outputs are unchanged,
  except that frames a host in Checked execution saw refused are now accepted: that is the
  fix (#322). ([31d4abe](https://github.com/jscott3201/open-control-library/commit/31d4abed65c7e24ada293067414453d82a9aa546))

- **CHW-0001:** `verified.content_id`, `verified.spec_id` and `verified.mutants` change (it
  gains a `denominator_branches_swapped` mutant), as do its file digests in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json),
  which has the new IDs. Point bindings, parameters and outputs are unchanged, except that
  frames a host in Checked execution saw refused are now accepted: that is the fix (#322). ([31d4abe](https://github.com/jscott3201/open-control-library/commit/31d4abed65c7e24ada293067414453d82a9aa546))

- **ERV-0001:** `verified.content_id`, `verified.spec_id` and `verified.mutants` change (it
  gains a `denominator_branches_swapped` mutant), as do its file digests in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json),
  which has the new IDs. Point bindings, parameters and outputs are unchanged, except that
  frames a host in Checked execution saw refused are now accepted: that is the fix (#322). ([31d4abe](https://github.com/jscott3201/open-control-library/commit/31d4abed65c7e24ada293067414453d82a9aa546))

- **HP-0001:** `verified.content_id`, `verified.spec_id` and `verified.mutants` change (it
  gains a `denominator_branches_swapped` mutant), as do its file digests in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json),
  which has the new IDs. Point bindings, parameters and outputs are unchanged, except that
  frames a host in Checked execution saw refused are now accepted: that is the fix (#322). ([31d4abe](https://github.com/jscott3201/open-control-library/commit/31d4abed65c7e24ada293067414453d82a9aa546))

- **HW-0002:** `verified.content_id`, `verified.spec_id` and `verified.mutants` change (it
  gains a `denominator_branches_swapped` mutant), as do its file digests in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json),
  which has the new IDs. Point bindings, parameters and outputs are unchanged, except that
  frames a host in Checked execution saw refused are now accepted: that is the fix (#322). ([31d4abe](https://github.com/jscott3201/open-control-library/commit/31d4abed65c7e24ada293067414453d82a9aa546))

- **RTU-0005, RTU-0006:** `verified.content_id`, `verified.spec_id` and `verified.mutants`
  change (each gains a `denominator_branches_swapped` mutant), as do their file digests in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json),
  which has the new IDs. Point bindings, parameters and outputs are unchanged, except that
  frames a host in Checked execution saw refused are now accepted: that is the fix (#322). ([31d4abe](https://github.com/jscott3201/open-control-library/commit/31d4abed65c7e24ada293067414453d82a9aa546))

- **VAV-0004:** `verified.content_id`, `verified.spec_id` and `verified.mutants` change (it
  gains a `denominator_branches_swapped` mutant), as do its file digests in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json),
  which has the new IDs. Point bindings, parameters and outputs are unchanged, except that
  frames a host in Checked execution saw refused are now accepted: that is the fix (#322). ([31d4abe](https://github.com/jscott3201/open-control-library/commit/31d4abed65c7e24ada293067414453d82a9aa546))

### Added

- Follow worked book examples to bind valve commands, interpret AHU-0016, check SYS-0005 sensor roles, replay mutants and calculate a cooling-only VAV setpoint (#248). ([c2bf331](https://github.com/jscott3201/open-control-library/commit/c2bf33182b57f0e8cfbb968da670085b017ba30c))

- Carry 916 ordered semantic records on 650 boundary declarations across 139 bundles.
  Check both author and loaded exchange and projected claims against independent
  source evidence. Records do not establish site bindings (#251). ([5ce3e70](https://github.com/jscott3201/open-control-library/commit/5ce3e70ef562035edfbd274a1d06609708a92802))

- Freeze independent expectations for 916 semantic records on 650 boundary declarations. Tests check the source evidence, including tentative mappings and fault output descriptions, before annotation (#251). ([04a41c3](https://github.com/jscott3201/open-control-library/commit/04a41c350314a5c442db32c44ea5ffa1ef48fe1a))

- Propose a [semantic source map](https://github.com/jscott3201/open-control-library/blob/development/docs/design/semantic-source-mapping.md) and independent round-trip checks for 650 fault and reference routine boundary declarations (#251). ([d25ec44](https://github.com/jscott3201/open-control-library/commit/d25ec445ea1db67f27c11f4cc6785dba9f095fa8))

- Add independent offline binding fixtures for all 376 required inputs, with
  separate synthetic controls and private expected decisions. These are
  review evidence, not commissioning or producer results (#255). ([a33e7a5](https://github.com/jscott3201/open-control-library/commit/a33e7a54343699719ef4fc425517bcbcb21e6900))

- Propose an offline binding exchange with a worked AHU-0031 example.
  The draft distinguishes confirmed matches from review leads and explains
  why the example cannot supply an executable plan (#255). ([a783d84](https://github.com/jscott3201/open-control-library/commit/a783d847ff11ba1016271c4e52ffb98ee1be37ff))

- Compare 565 offline input decisions and 249 plan verdicts with independent
  Library evidence, including all 137 faults and both reference routines.
  Synthetic matches do not establish site readiness (#255). ([d660aa3](https://github.com/jscott3201/open-control-library/commit/d660aa337ed784a5001d821b86db4b6e6847fa55))

- Record the decided [event counter design](https://github.com/jscott3201/open-control-library/blob/development/docs/design/event-counters-under-cdl-event-semantics.md)
  for the 11 rules that average a one-frame pulse: a sampled sliding count at each card's
  commissioned tick, a host clock condition, a strict guard with a new `yWindowValid` output, the
  retirement of the tick bands, and a build plan in PR-sized steps (#260). ([9a8d4b6](https://github.com/jscott3201/open-control-library/commit/9a8d4b625c41c60ad83eea7aad27121bb67cea49))

- Add `tools/sampled_counter.py`, which writes a rule's sampled event counters, the
  strict guard with `yWindowValid` and three register mutants per lane. A gate step
  replays its PMP-0004 output with the pinned engine. No shipped rule changes (#263). ([169c0de](https://github.com/jscott3201/open-control-library/commit/169c0dec1da3b6f5873d8379e15e664b3200bc51))

- Add clock witnesses in `evidence/<ID>/witnesses/`: the rule's graph at another host clock,
  `yFault` and `yWindowValid` stated at every tick, and the mutants it kills, each equivalent at
  the bundle's clock. A rule that declares `yWindowValid` owes two, unless deferred to an issue
  (#264). ([67889a6](https://github.com/jscott3201/open-control-library/commit/67889a6ea1e873122c04806ea23a9dd591ca0736))

- The bundle and witness lints now refuse an `@if` guard in `graph.oce` or a mutant's source,
  which SCHEMA G-12 forbids as a conditional component. No committed graph carries one (#265). ([48bc61c](https://github.com/jscott3201/open-control-library/commit/48bc61c112ee0a5dce28d7001727e3bc7f875735))

- `tools/sampled_counter.py` also writes `guard_persistence_dropped` for a rule with a
  persistence, and the witness lint requires that mutant in the rule's witness folder, named and
  killed by a witness, in practice a replay with a dropped frame (#265). ([48bc61c](https://github.com/jscott3201/open-control-library/commit/48bc61c112ee0a5dce28d7001727e3bc7f875735))

- Add replay witnesses, `replay-<name>.json` beside clock witnesses: an explicit frame list with
  `yFault` and `yWindowValid` stated at every frame, run through `oce verify --commission`, and
  the mutants it kills, which the rule's clock witnesses must not kill. No shipped rule changes
  (#265). ([48bc61c](https://github.com/jscott3201/open-control-library/commit/48bc61c112ee0a5dce28d7001727e3bc7f875735))

- Each entry of `evidence/witness-deferrals.json` names the rules it defers, `W-10`, `W-18` or
  both, so a deferral of a rule's clock witnesses no longer excuses its missing persistence
  mutant. No rule is deferred today (#265). ([48bc61c](https://github.com/jscott3201/open-control-library/commit/48bc61c112ee0a5dce28d7001727e3bc7f875735))

- Add clock and replay witnesses for AHU-0004 and FCU-0001: three clock witnesses and eight
  replays each, which together kill all nine witness mutants, `guard_persistence_dropped`
  among them (#266). ([307f050](https://github.com/jscott3201/open-control-library/commit/307f0503fe0d78fbe177e58b03e144638c276237))

- Add clock and replay witnesses for CHW-0009, PMP-0004, RTU-0001 and TOWER-0003: three clock
  witnesses and eight replays each, which kill all 7 (CHW-0009, PMP-0004) or 9 (RTU-0001,
  TOWER-0003) witness mutants, `guard_persistence_dropped` among them (#267). ([885a71a](https://github.com/jscott3201/open-control-library/commit/885a71ae5bf712ed3314d44d5cf994259cddb6d0))

- Add clock and replay witnesses for HP-0002 and HW-0001: three clock witnesses and eight
  replays each, which kill all 10 witness mutants, `guard_persistence_dropped` and a start
  sampler one second slow among them (#267). ([15707e3](https://github.com/jscott3201/open-control-library/commit/15707e3bf031f35143b5d7a7598d5a6e431909b8))

- Record the decided [design note](https://github.com/jscott3201/open-control-library/blob/development/docs/design/confirming-point-mappings.md)
  on confirming fault input mappings family by family: an evidence checklist with the 223 part
  checked against Open223, a re-freeze of the binding answers from cleared hand answers, and an
  ahu worksheet (#287). ([86cc2ac](https://github.com/jscott3201/open-control-library/commit/86cc2ac70026b9238ac1c1bc148e842393d8ab84))

### Changed

- **Engine pin:** Advance `ENGINE_PIN` to `ae0c91e4` (v0.11.0). Authored names
  can now use 128 bytes; qualified identities are limited to 512 bytes.
  All 139 bundles retain their content and vector set IDs. Re-emission
  changes CXF bytes, mutant digests and receipt IDs (#200). ([ebeca1a](https://github.com/jscott3201/open-control-library/commit/ebeca1a8c693a6ed525a7ae1832e41829f19a72c))

- **Engine pin:** Advance `ENGINE_PIN` to `7be709bc` (0.12.0). Refresh CXF,
  mutant byte digests, receipts and stamps. Use the pinned reader for annotated
  subjects and refresh cached receipt IDs. All subject, mutant and vector set
  identities are unchanged (#251). ([5ce3e70](https://github.com/jscott3201/open-control-library/commit/5ce3e70ef562035edfbd274a1d06609708a92802))

- **Engine pin:** Advance `ENGINE_PIN` to `2fc24871` for offline binding.
  All 139 bundle identities, receipts and stamps stay unchanged (#255). ([d660aa3](https://github.com/jscott3201/open-control-library/commit/d660aa337ed784a5001d821b86db4b6e6847fa55))

- Re-pin the binding evidence for AHU-0004 and FCU-0001 to their new card and CXF bytes; all
  161 answers are unchanged. A bundle change an issue calls for, with every answer unchanged,
  now re-pins by the fixture README's recorded steps, which a test checks (#266). ([307f050](https://github.com/jscott3201/open-control-library/commit/307f0503fe0d78fbe177e58b03e144638c276237))

- State in SCHEMA.md that the strict guard's no-skip delays keep `delayOnInit = false`, an
  exception to the library's `true`, and replace the G-10 example with HW-0012's
  `negativeLoad.t` (#266). ([307f050](https://github.com/jscott3201/open-control-library/commit/307f0503fe0d78fbe177e58b03e144638c276237))

- **Breaking (identity):** Move AHU-0004 and FCU-0001 to sampled state-change counters with
  the strict guard. Each gains `yWindowValid`, which replaces FCU-0001's `yWindowFull`, and
  keeps only `os_max`; inputs are unchanged. AHU-0004 alarms 35 min later on a thrash from
  start (#266). ([307f050](https://github.com/jscott3201/open-control-library/commit/307f0503fe0d78fbe177e58b03e144638c276237))

- Carry 918 semantic records on 651 boundary declarations: AHU-0004 gains `yWindowValid`,
  and FCU-0001's `yWindowValid` replaces `yWindowFull` (#266). ([307f050](https://github.com/jscott3201/open-control-library/commit/307f0503fe0d78fbe177e58b03e144638c276237))

- Re-pin the binding evidence for CHW-0009, PMP-0004, RTU-0001 and TOWER-0003 to their new
  card and CXF bytes; all 161 answers are unchanged (#267). ([885a71a](https://github.com/jscott3201/open-control-library/commit/885a71ae5bf712ed3314d44d5cf994259cddb6d0))

- Re-pin the binding evidence for HP-0002 and HW-0001 to their new card and CXF bytes, and for
  HW-0012 to its corrected card; all 161 answers are unchanged (#267). ([15707e3](https://github.com/jscott3201/open-control-library/commit/15707e3bf031f35143b5d7a7598d5a6e431909b8))

- The event-counter design note records the start-up and skip NO_EVAL figures measured on
  HP-0002 and HW-0001, and that their mutant mapping is run and caught (#267). ([15707e3](https://github.com/jscott3201/open-control-library/commit/15707e3bf031f35143b5d7a7598d5a6e431909b8))

- **Breaking (identity):** Move CHW-0009, PMP-0004, RTU-0001 and TOWER-0003 to sampled start
  counters (60 s × 60) with the strict guard. Each gains `yWindowValid` and keeps only its
  start limit. One first-hour scenario per rule now stays clear (#267). ([885a71a](https://github.com/jscott3201/open-control-library/commit/885a71ae5bf712ed3314d44d5cf994259cddb6d0))

- **Breaking (identity):** Move HP-0002 and HW-0001 to sampled start counters (300 s × 12)
  with the strict guard. Each gains `yWindowValid`; `count_window`, `count_scale` and
  `alarm_delay` leave the cards. HW-0001's two-start first-hour scenario now stays clear (#267). ([15707e3](https://github.com/jscott3201/open-control-library/commit/15707e3bf031f35143b5d7a7598d5a6e431909b8))

- Carry 930 semantic records on 657 boundary declarations: CHW-0009, HP-0002, HW-0001,
  PMP-0004, RTU-0001 and TOWER-0003 gain `yWindowValid` (#267). ([885a71a](https://github.com/jscott3201/open-control-library/commit/885a71ae5bf712ed3314d44d5cf994259cddb6d0))

- The simulation harness no longer overrides `count.k` for CHW-0009 and PMP-0004, and their
  replay notes say a step slower than 60 s reads NO_EVAL throughout (#267). ([885a71a](https://github.com/jscott3201/open-control-library/commit/885a71ae5bf712ed3314d44d5cf994259cddb6d0))

- Re-pin all 161 binding requests for engine 0.13.0: a source row is `[id, path, sha256]`, with
  no commit, and the `c` and `g` digests follow the new stamps and CXF. All 161 answers are
  unchanged. `REPINS`, the cited-commit table and its test are gone (#284). ([1f71d35](https://github.com/jscott3201/open-control-library/commit/1f71d350688cdff33c1fceac8e458c1ed0bea8a0))

- **Dictionary:** Confirm ahu `Mixed_Air_Temperature_Sensor`,
  `Valve_Position_Command__Heating_Valve`, `Valve_Position_Command__Cooling_Valve`
  and `Operating_Mode_Status`. Semantic records change in 23 bundles; no content
  ID moves (#304). ([06e0bab](https://github.com/jscott3201/open-control-library/commit/06e0bab8cf7f0499fb161305bc305bb86bd168ca))

- **Dictionary:** Drop the derivation from ahu `Operating_Mode_Status`: it is a
  direct reading, so bind the point and remove any recipe. Set `s223` to null on
  `Zone_Damper_Open_Fraction`, the two `Zone_Damper_Command` averages and
  `Cooling_Coil_Valve_Command_Baseline` (#304). ([06e0bab](https://github.com/jscott3201/open-control-library/commit/06e0bab8cf7f0499fb161305bc305bb86bd168ca))

- Re-freeze 23 offline binding answers by hand for the confirmed ahu rows: 189
  of 367 fault inputs are determinate and 41 plans eligible, from 164 and 22.
  Re-pin the 55 ahu requests; the re-pin log now folds per bundle and source
  (#304). ([06e0bab](https://github.com/jscott3201/open-control-library/commit/06e0bab8cf7f0499fb161305bc305bb86bd168ca))

- **Breaking (format):** Every point dictionary row must carry the Boolean
  `provisional`. The four ahu rows without it now say `true`. Until their
  family is reviewed, 14 rows may still omit it: 11 in sys, 2 in vav and 1 in
  zone (#304). ([06e0bab](https://github.com/jscott3201/open-control-library/commit/06e0bab8cf7f0499fb161305bc305bb86bd168ca))

- **Dictionary:** Confirm ahu `Supply_Air_Static_Pressure_Sensor` and
  `Supply_Air_Static_Pressure_Setpoint` as a difference from the pressure around
  the duct. Bind both as `PressureDifference`; `s223.quantitykind` is now
  `GaugePressure`. The records of 3 bundles change and no content ID moves (#305). ([37b6f1f](https://github.com/jscott3201/open-control-library/commit/37b6f1f4e8a5abed9663b9b3bf420d37a3fc4500))

- Re-freeze 5 offline binding answers by hand for the ahu duct pressure rows:
  194 of 367 fault inputs are determinate, from 189, and 41 plans stay eligible.
  The 14 AHU-0031 fan site answers move with them. Re-pin the 55 ahu requests
  (#305). ([37b6f1f](https://github.com/jscott3201/open-control-library/commit/37b6f1f4e8a5abed9663b9b3bf420d37a3fc4500))

- **Breaking (identity):** Every bundle's `verified.content_id` moves, because engine 0.13.0
  leaves state layout out of the id; bundle ids do not. 18 rules also changed logic since
  v0.3.0. The [content id table](https://github.com/jscott3201/open-control-library/blob/main/docs/releases/v0.3.1-content-ids.md) gives each cause (#310). ([1f71d35](https://github.com/jscott3201/open-control-library/commit/1f71d350688cdff33c1fceac8e458c1ed0bea8a0))

- **Engine pin:** Advance `ENGINE_PIN` to `00ee4ddd` (0.13.0). Every bundle is re-emitted,
  re-verified and restamped; no verdict, output, scenario, mutant score or warning changes.
  Receipts move only in content ids, engine version, receipt ids and mutant digests (#310). ([1f71d35](https://github.com/jscott3201/open-control-library/commit/1f71d350688cdff33c1fceac8e458c1ed0bea8a0))

- Re-pin the binding evidence for VAV-0004, AHU-0006, AHU-0021, AHU-0030, RTU-0005,
  RTU-0006, ERV-0001, HP-0001, HW-0002 and CHW-0001 to their new card and CXF bytes; all
  161 answers are unchanged (#322). ([31d4abe](https://github.com/jscott3201/open-control-library/commit/31d4abed65c7e24ada293067414453d82a9aa546))

- **Breaking (identity):** Guard the AHU-0006, AHU-0021 and AHU-0030 divisor on
  `yTempDeltaOk` before the division, so Checked execution accepts frames where outdoor and
  return air match. AHU-0006's `zero_denominator_infinite_fraction_silent` scenario is now
  `zero_denominator_divide_guard` (#322). ([31d4abe](https://github.com/jscott3201/open-control-library/commit/31d4abed65c7e24ada293067414453d82a9aa546))

- **Breaking (identity):** Guard CHW-0001's divisor before the division, on `yTonsOk`, so a
  host in Checked execution no longer has a frame refused at zero tons. Outputs are
  otherwise unchanged (#322). ([31d4abe](https://github.com/jscott3201/open-control-library/commit/31d4abed65c7e24ada293067414453d82a9aa546))

- **Breaking (identity):** Guard ERV-0001's divisor before the division, on `yTempDeltaOk`,
  so a host in Checked execution no longer has a frame refused when exhaust and entering
  outdoor air read the same. Outputs are otherwise unchanged (#322). ([31d4abe](https://github.com/jscott3201/open-control-library/commit/31d4abed65c7e24ada293067414453d82a9aa546))

- **Breaking (identity):** Guard HP-0001's divisor before the division, on `yPowerOk`, so a
  host in Checked execution no longer has a frame refused while the compressor is off.
  Outputs are otherwise unchanged (#322). ([31d4abe](https://github.com/jscott3201/open-control-library/commit/31d4abed65c7e24ada293067414453d82a9aa546))

- **Breaking (identity):** Guard HW-0002's divisor before the division, on `yFuelOk`, so a
  host in Checked execution no longer has a frame refused while the burner is off. Outputs
  are otherwise unchanged (#322). ([31d4abe](https://github.com/jscott3201/open-control-library/commit/31d4abed65c7e24ada293067414453d82a9aa546))

- **Breaking (identity):** Guard the divisor of RTU-0005 and RTU-0006 before the division,
  on `yTempDeltaOk`, so a host in Checked execution no longer has a frame refused when
  outdoor and return air read the same. Outputs are otherwise unchanged (#322). ([31d4abe](https://github.com/jscott3201/open-control-library/commit/31d4abed65c7e24ada293067414453d82a9aa546))

- **Breaking (identity):** Guard VAV-0004's divisor before the division, on `ySetpointOk`,
  so a host in Checked execution no longer has a frame refused at a zero airflow setpoint.
  Outputs are otherwise unchanged (#322). ([31d4abe](https://github.com/jscott3201/open-control-library/commit/31d4abed65c7e24ada293067414453d82a9aa546))

### Removed

- Remove `evidence/AHU-0004/history-30s.json`, the 30 s moving-average retention witness,
  and the AHU-0004 card claim it backed. The rule no longer uses a moving average (#266). ([307f050](https://github.com/jscott3201/open-control-library/commit/307f0503fe0d78fbe177e58b03e144638c276237))

### Fixed

- Correct the event-counter design note: guard mutants are equivalent at the bundle's clock and
  ship with the witnesses; a slower clock witness kills most of them, and one just above the tick
  also kills a removed or halved guard delay (#264). ([67889a6](https://github.com/jscott3201/open-control-library/commit/67889a6ea1e873122c04806ea23a9dd591ca0736))

- Correct the event-counter design note: replay witnesses run through the engine's
  commissioning verifier, not a compared `oce replay` trace. A mutant that drops only the
  persistence term, now measured, dies at 60.5 s but not 61 s on a 60 s tick, and on a dropped
  frame or a restart (#265). ([48bc61c](https://github.com/jscott3201/open-control-library/commit/48bc61c112ee0a5dce28d7001727e3bc7f875735))

- Correct the event-counter design note: the guard's no-skip delays keep `delayOnInit = false`,
  FCU-0001's `oldest_interval_omitted` is the one-stage-short mutant, and the AHU-0004 and
  FCU-0001 alarm delay is fixed, not a card parameter (#266). ([307f050](https://github.com/jscott3201/open-control-library/commit/307f0503fe0d78fbe177e58b03e144638c276237))

- Correct the event-counter design note: W + 2·Ts bounds start-up NO_EVAL only on a host at
  Ts, a faster host can add up to two frames, a start inside the first sample period is a start
  at another time, and PMP-0004's `SampleTrigger` mutant is now run and caught (#267). ([885a71a](https://github.com/jscott3201/open-control-library/commit/885a71ae5bf712ed3314d44d5cf994259cddb6d0))

- HW-0012's source note now says RTU-0001 and TOWER-0003 compare sampled window counts as
  Integers, not Real values (#267). ([15707e3](https://github.com/jscott3201/open-control-library/commit/15707e3bf031f35143b5d7a7598d5a6e431909b8))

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

[Unreleased]: https://github.com/jscott3201/open-control-library/compare/v0.4.0...HEAD
[0.4.0]: https://github.com/jscott3201/open-control-library/compare/v0.3.1...v0.4.0
[0.3.1]: https://github.com/jscott3201/open-control-library/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/jscott3201/open-control-library/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/jscott3201/open-control-library/releases/tag/v0.2.0
[0.1.0]: https://github.com/jscott3201/open-control-library/releases/tag/v0.1.0

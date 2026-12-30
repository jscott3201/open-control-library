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

## [0.5.0] - 2026-12-30

### Release highlights

This release is for engine 0.14.0, like 0.4.1, and changes the logic of no rule. The work lies with the
host: the cards now say more exactly which frames (rounds of readings) it makes, and when it may show
a verdict. From 0.4.0 or older, read the
[0.4.1 highlights](https://github.com/jscott3201/open-control-library/releases/tag/v0.4.1) and
[host duties](https://github.com/jscott3201/open-control-library/blob/v0.5.0/docs/releases/v0.4.1-host-duties.md)
too.

**No content id moved.** All 143 bundles keep the id that they had in 0.4.1
([registry.json](https://github.com/jscott3201/open-control-library/blob/v0.5.0/registry.json)), so
there is no table of ids, and a comparison of ids does not show the new duties. `ENGINE_PIN` is now
the commit of the released engine tag `v0.14.0`. The engine's crates are the same as at the old pin.

**What a host does differently from 0.4.1**

The migration notes have the exact steps, and the card decides. "The eight rules that count" are
HW-0001, HP-0002, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009 and PMP-0004.

- **Frames, 17 rules:** make a frame on every whole multiple of the rule's sample period, with the
  last reading of every input. The eight rules that count, CHW-0002, CHW-0003, HW-0006, HW-0008 and
  SYS-0009 also get one for each reading, and no other. SYS-0010, VAV-0007, VAV-0008 and VAV-0009
  get none in between. A common zero of time matters only for hosts that are compared with each other
  or with a replay (jscott3201/open-control-library#513, jscott3201/open-control-library#534).
- **Start, every rule with more than one input:** the verdict is NO_EVAL ("not judged") until every
  input has a reading made since the start, unless the card names a value to give until then. On
  CHW-0002, CHW-0003, HW-0006 and HW-0008 these readings come from a plant that runs and has settled
  (jscott3201/open-control-library#534).
- **Stop of the plant, 4 rules (CHW-0002, CHW-0003, HW-0006, HW-0008):** until the plant has settled
  again, make frames on the sample instants only, with the last settled values. Then read every input
  again. The verdict is NO_EVAL until all were read (jscott3201/open-control-library#534).
- **Gaps between readings, the eight rules that count:** enter the shortest time on and off, or in one
  state. A quiet result is NO_EVAL until then, and after a longer gap for the time that the card gives.
  An alarm is too after a gap above the alarm delay on HW-0001, RTU-0001 and TOWER-0003. CHW-0009 and
  PMP-0004 give no verdict at all with readings more than 60 s apart, so poll every 30 s, for example.
  HP-0002 gives none after a gap of more than 300 s, or of more than its shortest time between two
  defrosts, and no quiet result after one of more than its shortest defrost
  (jscott3201/open-control-library#367, jscott3201/open-control-library#495,
  jscott3201/open-control-library#500).
- **Delivery delay, the same eight:** enter the longest time from a reading to its arrival. Every frame
  goes out that much later, plus the set time on the four rules with cleaning, and carries the time of
  its reading or sample instant. A reading that arrives more than the delivery delay after
  its own time is not used and counts as missing. For a value sent on a change the delay is not 0 just
  because the host stamps on arrival: it has to cover how much later than the time of an answer the
  notification of the same change can come and, where answers have no time, the round trip of a read
  (jscott3201/open-control-library#509,
  jscott3201/open-control-library#513, jscott3201/open-control-library#533).
- **Values sent only on a change, the same eight:** read the value again at least as often as the gap
  limit that the verdict needs. The delay of an answer without a time runs from the question. An answer
  that shows a change before its notification comes is no lost change if that one follows within the
  delivery delay and neither a notification nor a newer read with the old value lies between the two
  (the card has one exception for the read). After an answer that differs, let that delay pass before
  you renew the subscription (jscott3201/open-control-library#509, jscott3201/open-control-library#533,
  jscott3201/open-control-library#541).
- **Cleaning, 4 rules:** on HP-0002 and TOWER-0003 take only a short drop out of the status flag,
  never a short on; on TOWER-0003 clean nothing until the site enters a set time. Show the card's notice
  while the count before the cleaning is above the limit and the count after it is not, but not where an
  alarm would be NO_EVAL. On AHU-0004 and FCU-0001 take a mode out only when the mode before returns
  within the set time. On all four show how many you took out (jscott3201/open-control-library#500,
  jscott3201/open-control-library#509, jscott3201/open-control-library#513).
- **Site values and gates, 13 rules:** the table below (jscott3201/open-control-library#243,
  jscott3201/open-control-library#367, jscott3201/open-control-library#523,
  jscott3201/open-control-library#529, jscott3201/open-control-library#539).
- **`confidence`, 25 cards:** 22 go from HIGH to MEDIUM, because a healthy unit or another fault can
  give the alarm. AHU-0009, AHU-0011 and AHU-0027 go from LOW to MEDIUM
  (jscott3201/open-control-library#367, jscott3201/open-control-library#493,
  jscott3201/open-control-library#514, jscott3201/open-control-library#523,
  jscott3201/open-control-library#539).
- **`estimation_method`, 17 cards:** no point of these rules measures the waste. 16 say
  `PROXY_ESTIMATION` now, and HX-0002 says `QUALITATIVE_ONLY`. `emissions.method` changes with them,
  and on ERV-0002 (jscott3201/open-control-library#504, jscott3201/open-control-library#515).
- **Simulation records, 3 cards:** HW-0004, HW-0005 and PMP-0005 no longer quote a run with 0
  failures, because the rule could not alarm in it (jscott3201/open-control-library#555).

| Rule | Enter or check for each unit |
|---|---|
| CHW-0002 | The load is the cooling output, or the signal that the reset follows. Otherwise NO_EVAL. A part load from the controller that you have not checked is not the cooling output |
| CHW-0004 | Load of the whole loop; its lowest flow as a share of design flow (1 if it is constant, also between pump stages, or not known), which sets `min_load_for_eval`. With motor current, or a part load from the controller that you have not checked, NO_EVAL until you have entered how far it reads too high (the highest value over the condenser water temperatures at which the chiller runs), and while more than one chiller runs. With one chiller's load, NO_EVAL while another runs |
| CHW-0005, CHW-0006 | `chiller_load` is this machine's own load, not the plant's or another machine's |
| CHW-0007 | Lowest output of the machine; `minimum_load` lies above it, and never below 20%. Until it is known, `yFault` is NO_EVAL while `yTooCold` is true. With motor current, or a part load from the controller that you have not checked, the whole rule is NO_EVAL until `minimum_load` lies above the highest value of that signal at the lowest output, over all condenser water temperatures at which the machine runs |
| HW-0004 | NO_EVAL unless the flow falls with the load by design and the pumps slow down with it, and until `min_pump_speed_for_eval` is set to the highest pump speed at the minimum flow plus the error of the speed feedback (2 points if not known), never below 35 |
| TOWER-0001 | The lowest wet-bulb at which the clean tower, with the fan at `fan_capacity_threshold`, design water flow and its highest load, stays below `approach_high_band` by at least the error of the measured approach. Take it from the tower's performance data or a measurement, not from the design point. NO_EVAL until it is entered, and while the wet-bulb is below it. `yWetBulbOk` does not cover this |
| TOWER-0006 | `minimum_basin_temp` lies below the temperature at which the basin heater switches on, by more than the water still cools after that plus the difference between the monitored sensor and the heater's thermostat |
| VFD-0002, VFD-0003, VFD-0004 | Report NO_EVAL yourself while the drive is in an approved bypass, and start fresh afterwards |
| VFD-0003 | `max_speed`, where the output of the loop is limited to 97% or less for good, or by a maximum set only in the drive, no more than 5 points below that output |
| FCU-0005 | Remove it from units that take ducted outdoor air upstream of the coils |
| FCU-0007 | Leave out a commissioning test where it is logged. Do not report NO_EVAL only because there is no log |

**Tools**

- **Simulation harness:** exit code 1 now means only an alarm, 2 an error, and 3 that a part was not
  replayed. `--leave-out-loop NAME` accepts a loop that the harness does not read. Scripts that read
  the exit code need a change, see the migration notes (jscott3201/open-control-library#531).
- **Book:** the gate fails when a build loses an address of the last release that is not listed as
  removed (jscott3201/open-control-library#562). `python3 tools/book/generate.py --site` writes the pages for
  the common documentation site (jscott3201/open-control-library#563).
- **Release checks:** a release pull request reports `Release OK` for the full gate and
  `Release pin OK` for the engine pin, which must be a released engine tag
  (jscott3201/open-control-library#526, jscott3201/open-control-library#558).

The designs for Guideline 36 zone requests and trim and respond, first planned for this release, are now planned for 0.6.0.

### Known limits

The known limits of 0.4.1 still stand
([list](https://github.com/jscott3201/open-control-library/releases/tag/v0.4.1)). Of those below, the
one on the share of outdoor air is measured in 0.6.0, and the one on an alarm over a stop has no
release yet. The others are planned for 0.5.1.

- **SYS-0010:** a sound ramp of just above half the set limit per minute (5 K with the shipped 10 K)
  can alarm where readings come every 60 s and one is lost, or where they jitter around the sample
  instants. Readings every 30 s or less did not show it (jscott3201/open-control-library#548).
- **CHW-0002, CHW-0003, HW-0006, HW-0008, SYS-0009, SYS-0010, VAV-0007, VAV-0008, VAV-0009:** the
  cards do not say yet what a host does with a reading that arrives after the frame of its sample
  instant went out. A live host and a replay can then differ (jscott3201/open-control-library#549).
- **AHU-0023, AHU-0024:** samples can be lost where two readings fall into one slot of 300 s, and a
  day can then stay without a verdict (jscott3201/open-control-library#552).
- **Closed gates:** there is no general rule yet for what a host does with a rule while a gate is
  closed. Each card decides, and where a card says nothing, nothing else does
  (jscott3201/open-control-library#459).
- **AHU-0006, AHU-0021** check the share of outdoor air. A healthy variable-airflow unit that brings
  in a constant amount of outdoor air, without demand control, can alarm when its supply airflow is
  low. The run that measures it is planned (jscott3201/open-control-library#551).
- **AHU-0019, AHU-0035:** boxes without a reheat coil count as boxes that do not reheat. Where half of
  the boxes or more have none, AHU-0019 cannot alarm. On AHU-0035 reheat holds an alarm back less often
  with each such box, and not at all where more than three quarters have none. The fix is planned for
  0.5.1 (jscott3201/open-control-library#483).
- **CHW-0002, HW-0006, HW-0008:** an alarm that stands can go out over a stop of the plant, and one that
  has not shown yet can fail to show, when the other input (load, pump speed or outdoor temperature)
  has stayed within its tolerance of the reference for a window, the time in the stop included. If the
  fault lasts, the alarm comes back, or shows, about one alarm delay after that input has moved away
  from the reference by its tolerance or more. Until then an alarm shown before the stop stays "not
  judged since" (jscott3201/open-control-library#534).

### Migration notes

- **CHW-0002:** Check what `chiller_load` is. If it is motor current, or a part load that you have
  not checked, feed the cooling output. If you cannot, report NO_EVAL, unless the reset follows
  that signal (#367).

- **CHW-0004:** Enter f, the lowest flow of the loop as a share of its design flow (1 if it is
  constant or not known). Set `min_load_for_eval` to f × (50% + 0.5 K / `design_delta_t`), with at
  least 60% in the brackets and at least 40% as the result. Feed `chiller_load` with the cooling
  output of the whole loop, not of the lead chiller. If you have only one chiller's load, or only
  motor current, follow the card's Host requirements (#367). ([7f55793](https://github.com/jscott3201/open-control-library/commit/7f557934e6c5424db2a4e9d79bb4f48720d553c5))

- **CHW-0004:** With only motor current, or a part load that you have not checked, enter how far
  it reads above the output at a load of f × (50% + margin): the highest value over the condenser
  water temperatures in use. `min_load_for_eval` is that load plus this excess, at least 40%. No
  verdict until then, nor while more than one chiller runs. Why: at the shipped 40% a healthy loop
  alarms if the signal reads 1 point too high at f = 0.67, or 5 at 0.6 (5.6 K design, 0.5 K sensor
  error) (#367).

- **CHW-0007:** Enter the lowest output of the machine from the maker's data. If it is above 20%,
  set `minimum_load` above it. Until you know it, `yFault` is NO_EVAL while `yTooCold` is true,
  and a chiller that really runs too cold is not reported. With motor current, or a part load that
  you have not checked, the whole rule is NO_EVAL until `minimum_load` lies above the highest
  value of that signal at the lowest output over all condenser water temperatures in use, and at
  least at 20% (#367).

- **VFD-0002, VFD-0003, VFD-0004:** Report NO_EVAL yourself while the drive is in an approved
  bypass, as for VFD-0001, and start the rule fresh when the drive is back in remote automatic
  control. VFD-0005 does not suppress them there. Without this, a drive in bypass whose enable
  stays on alarms on VFD-0002 after 15 min if its speed reads 0%, and on VFD-0003 if it reads
  100%, when the loop is off its setpoint (#367).

- **HW-0001:** Enter each burner's shortest time on and off. If two readings that the rule really
  used lie further apart than the shorter one, a quiet result is NO_EVAL until 4800 s after the
  last such gap; without the times it always is. After a pause longer than the alarm delay (900 s
  as shipped) an alarm is NO_EVAL too, for the same time (#367).

- **HW-0004:** State from the design whether the flow of the loop falls with the load and its
  pumps slow down with it. If not, or not known, report NO_EVAL. If so, set
  `min_pump_speed_for_eval` to the highest pump speed at the minimum flow, read with the most
  boilers that run then, plus the error of the speed feedback (2 points if not known), and never
  below 35%. Until that speed is known, report NO_EVAL (#367).

- **TOWER-0001:** Enter the lowest wet-bulb temperature at which the clean tower, with the fan at
  `fan_capacity_threshold`, design water flow and its highest load, stays below
  `approach_high_band` by at least the error of the measured approach. Take it from the tower's
  performance data or a measurement, not from the design point. Report NO_EVAL until then, and while
  `oa_wetbulb` is below that value (#367). ([7f55793](https://github.com/jscott3201/open-control-library/commit/7f557934e6c5424db2a4e9d79bb4f48720d553c5))

- **VFD-0003:** Where the highest output of the loop is limited to 97% or less for good, set
  `max_speed` to that limit. Do the same for a maximum that is set only in the drive if it lies no
  more than 5 points below that output (`speed_error_threshold` of VFD-0001), so at 95 to 97% for
  a loop that goes to 100%. Without it no drive rule reports these cases. Do not enter a maximum
  further below: VFD-0001 reports it (#367).

- **HP-0002, AHU-0004, FCU-0001, RTU-0001, TOWER-0003, CHW-0009, PMP-0004:** Enter each unit's
  shortest time on and off, or in one state. A quiet result is NO_EVAL until then, and for 61 to 125
  min (see the card) after two readings further apart than that. An alarm is too after a gap above
  the alarm delay (RTU-0001, TOWER-0003) or above 60 s (CHW-0009, PMP-0004: no verdict at all). HP-0002
  has a limit of its own, for a quiet result too: see its next entry (#495, #500). ([507bf5b](https://github.com/jscott3201/open-control-library/commit/507bf5bc387640da4d7f028206ec8540b2d52737))

- **HP-0002:** Read every 60 s, and enter the shortest defrost and the shortest time between two. After
  two readings further apart than the smaller of 300 s and the time between, show NO_EVAL for 5700 s,
  for an alarm and a quiet result. A quiet result also needs both times entered and, in those 5700 s, no
  gap longer than the shortest defrost (#500). ([e52ba7a](https://github.com/jscott3201/open-control-library/commit/e52ba7a8dd491b913c6a9149f765d191d5610365))

- **AHU-0004, FCU-0001:** Clean the mode by the rule on the card, not by a debounce, and show the count.
  Deliver each reading late by the set time (30 s) plus the delivery delay, in a frame with the
  reading's own time; frames for the clock condition follow that time line. A dropout is sure to go only
  if its length plus twice the longest gap between readings is at most the set time. Nothing goes where
  every gap is over half of it (15 s): an alarm can be flicker. In between, it depends (#500). ([e52ba7a](https://github.com/jscott3201/open-control-library/commit/e52ba7a8dd491b913c6a9149f765d191d5610365))

- **AHU-0016, AHU-0018, FCU-0004, FCU-0005, HX-0002, PMP-0001, PMP-0002, RTU-0004, RTU-0005,
  SYS-0001, SYS-0002, SYS-0003, SYS-0004, SYS-0007, SYS-0008, VAV-0003, VAV-0006:** Read
  `estimation_method` and `emissions.method` again. Show the energy and emissions figures of these
  rules as estimates, and give none for HX-0002. Verdicts and bindings stay the same (#504). ([3d8d7c7](https://github.com/jscott3201/open-control-library/commit/3d8d7c7e23d905a7b84d8661fe112849b4e17f38))

- **HP-0002, HW-0001, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009, PMP-0004:** If the status
  comes by change of value, report every change and read it again at least as often as the card's limit
  on gaps: the one for an alarm, or for a quiet result if you use that. If a re-read differs, the time
  since the last confirmed reading is a gap, unless the notification of that change follows within the
  delivery delay and explains it (the card says when, #533). A re-read without an answer confirms
  nothing. If a change can be swallowed, count each notification and re-read as one polled reading (#509). ([1e271bc](https://github.com/jscott3201/open-control-library/commit/1e271bcd767c892c21ee2b827f2e7ca8d7c3fc2d))

- **HP-0002, TOWER-0003, AHU-0004, FCU-0001:** Enter the longest delivery delay (0 if you stamp on
  receipt, except for values sent on a change, #533). Send each frame the set time plus this delay after the time it carries. Do not use a
  reading that takes longer than this delay to arrive; count and show such readings. Of two readings
  with one time, use the one that arrived later; of a read and a notification, take the read first, so
  the notification stands. Apply host gates and other inputs by the time a frame carries (#509). ([1e271bc](https://github.com/jscott3201/open-control-library/commit/1e271bcd767c892c21ee2b827f2e7ca8d7c3fc2d))

- **HP-0002, TOWER-0003, AHU-0004, FCU-0001:** On a change-of-value point, subscribe first, then read:
  that read is the first reading. After a notification that comes too late, read again at once. After
  such a notification, or a re-read without an answer, count the gap from the last confirmed reading.
  Count and show the notifications that repeat the held value. Count the readings replaced by a later
  one with the same time (#509). ([1e271bc](https://github.com/jscott3201/open-control-library/commit/1e271bcd767c892c21ee2b827f2e7ca8d7c3fc2d))

- **HP-0002:** Clean the flag by the card's rule, with a set time of 30 s to start with, shorter than
  the shortest time between two defrosts. Where cleaning matters, read at most 10 s apart or on a
  change. **TOWER-0003:** Clean nothing (set time 0) unless the site states that no stop, a trip
  included, lets the fan start again within the set time; where it does, clean by the card's rule
  (drops only). **Both:** Count the dropouts taken out, one per span; show the number and the notice
  (#509). ([1e271bc](https://github.com/jscott3201/open-control-library/commit/1e271bcd767c892c21ee2b827f2e7ca8d7c3fc2d))

- **HP-0002, TOWER-0003:** Hide the cleaning notice while `yWindowValid` is false, while a host gate
  is closed, and after a gap between readings that makes an alarm NO_EVAL. Elsewhere show it while its
  count condition holds, also while only a quiet result is NO_EVAL (#513). ([95076e1](https://github.com/jscott3201/open-control-library/commit/95076e1a255bed59ed66f43e863127b75e57a991))

- **HW-0001, HP-0002, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009, PMP-0004:** A host that sent
  a frame only for each reading must add one on every sample instant, with the last reading at or
  before it. A host that framed only on a timer replaces those frames: one on every sample instant and
  one for each reading. A frame made only for the instant is not a new reading: do not count it in the
  test for gaps. A verdict near the limit can differ from before (#513). ([95076e1](https://github.com/jscott3201/open-control-library/commit/95076e1a255bed59ed66f43e863127b75e57a991))

- **HW-0001, RTU-0001, CHW-0009, PMP-0004:** Enter the longest delivery delay (0 if you stamp on
  receipt, except for values sent on a change, #533) and send each frame that much later than the time it carries. Do not use a reading that
  arrives later than that. On a change-of-value point, subscribe first, then read (#513). ([95076e1](https://github.com/jscott3201/open-control-library/commit/95076e1a255bed59ed66f43e863127b75e57a991))

- **HW-0001, RTU-0001, CHW-0009, PMP-0004:** After a notification that comes too late, read again at
  once. After such a notification, or a re-read without an answer, count the gap from the last
  confirmed reading. Of two readings with one time, use the one that arrived later; of a read and a
  notification, take the read first, so the notification stands. Count and show the late readings, the
  replaced ones and the notifications that repeat the held value (#513). ([95076e1](https://github.com/jscott3201/open-control-library/commit/95076e1a255bed59ed66f43e863127b75e57a991))

- **The eight rules that count:** Drop a notification earlier than the first answered read; count one
  with the same or a later time after it. A re-read answered more than the delivery delay after the
  time the answer carries counts as unanswered. A read that shows what a notification of its time
  reports is no lost change (#513). ([95076e1](https://github.com/jscott3201/open-control-library/commit/95076e1a255bed59ed66f43e863127b75e57a991))

- **The eight rules that count:** If the answer of a read has no time and a notification arrived after
  you asked, the notification stands. If your stamp for the answer is not earlier than such
  notifications, give the answer the time of the first one with the same value, or else of the first
  of all. Take the answer first, so the notification stands (#513). ([95076e1](https://github.com/jscott3201/open-control-library/commit/95076e1a255bed59ed66f43e863127b75e57a991))

- **HW-0002:** Read `confidence` again; it is MEDIUM now. On a condensing boiler, compare the return
  water temperature with that of the baseline period before you act on the alarm. The verdict and the
  bindings stay the same (#514). ([3b1ed7a](https://github.com/jscott3201/open-control-library/commit/3b1ed7a3797a0d4a32bf8487ec1e3e568636a178))

- **SYS-0003:** Read `confidence` again; it is MEDIUM now. Before you act on the alarm, check that the
  space is empty and that the sensor sees a person who sits still. The verdict and the bindings stay
  the same (#514). ([3b1ed7a](https://github.com/jscott3201/open-control-library/commit/3b1ed7a3797a0d4a32bf8487ec1e3e568636a178))

- **ERV-0002:** Read `emissions.method` again; it is `QUALITATIVE_EMISSIONS` now. Show no emissions
  figure for this rule. The verdict and the bindings stay the same (#515). ([3b1ed7a](https://github.com/jscott3201/open-control-library/commit/3b1ed7a3797a0d4a32bf8487ec1e3e568636a178))

- **AHU-0009:** Read `confidence` again; it is MEDIUM now. Before you act on the alarm, compare the
  outdoor sensor of the rule with a reference reading: one that reads high gives it on a healthy
  unit. The verdict and the bindings stay the same (#523).

- **AHU-0011:** Read `confidence` again; it is MEDIUM now. Before you act on the alarm, compare the
  outdoor sensor of the rule with a reference reading: one that reads low gives it on a healthy
  unit. The verdict and the bindings stay the same (#523).

- **AHU-0018:** Read `confidence` again; it is MEDIUM now. Where the proof is airflow or pressure,
  check that wind or stack pressure does not hold it on while the fan stands. The verdict and the
  bindings stay the same (#523).

- **AHU-0019:** Read `confidence` again; it is MEDIUM now. Before you raise the supply setpoint, ask
  whether it is low on purpose to dry the air. The verdict and the bindings stay the same (#523).

- **AHU-0027:** Read `confidence` again; it is MEDIUM now. Before you release the override, ask
  whether it is meant to last longer than 25 h. The verdict and the bindings stay the same (#523).

- **AHU-0041:** Read `confidence` again; it is MEDIUM now. Where the proof is a differential
  pressure switch, check that wind or stack pressure does not hold it on. The verdict and the
  bindings stay the same (#523).

- **CHW-0001:** Read `confidence` again; it is MEDIUM now. Before you act on the alarm, compare the
  chilled water supply sensor with a reference: 0.3 K high gives it on a healthy machine. The
  verdict and the bindings stay the same (#523).

- **FCU-0005:** Remove the rule from fan coil units that take ducted outdoor air upstream of the
  coils. Other units need no change; the graph and the bindings stay the same (#523).

- **FCU-0009:** Read `confidence` again; it is MEDIUM now. Where the proof is airflow, speed or
  rotation, check that ducted ventilation air does not hold it on while the fan stands. The verdict
  and the bindings stay the same (#523).

- **FPB-0008:** Read `confidence` again; it is MEDIUM now. Where the proof is airflow or rotation,
  check that primary air does not hold it on while the fan stands. The verdict and the bindings stay
  the same (#523).

- **PMP-0003:** Read `confidence` again; it is MEDIUM now. Where the proof is a
  differential-pressure switch, check on an unexpected run that another pump and a check valve that
  does not close do not hold it on. The verdict and the bindings stay the same (#523).

- **RTU-0004:** Read `confidence` again; it is MEDIUM now. Before you act on the alarm, compare the
  outdoor sensor of the rule with the one of the unit. The verdict and the bindings stay the same
  (#523).

- **RTU-0005:** Read `confidence` again; it is MEDIUM now. Before you act on the alarm, compare the
  mixed air sensor with a reference reading. The verdict and the bindings stay the same (#523).

- **RTU-0010:** Read `confidence` again; it is MEDIUM now. Where the proof is airflow, speed or
  rotation, check on an unexpected run that wind or stack pressure does not hold it on while the fan
  stands. The verdict and the bindings stay the same (#523).

- **SYS-0004:** Read `confidence` again; it is MEDIUM now. Where the proof is airflow or pressure,
  check that wind or stack pressure does not hold it on while the fan stands. The verdict and the
  bindings stay the same (#523).

- **SYS-0007:** Read `confidence` again; it is MEDIUM now. Where many zones alarm at once, check the
  outdoor sensor first: one that reads high gives the alarm. The verdict and the bindings stay the
  same (#523).

- **SYS-0008:** Read `confidence` again; it is MEDIUM now. Before you act on the alarm, ask whether
  a flush, a purge or a run-on of the exhaust fan is planned at that time. The verdict and the
  bindings stay the same (#523).

- **TOWER-0008:** Read `confidence` again; it is MEDIUM now. Where the proof is rotation or airflow,
  check that wind does not hold it on while the fan stands. The verdict and the bindings stay the
  same (#523).

- **VAV-0006:** Read `confidence` again; it is MEDIUM now. On a box without damper position
  feedback, check that the blade is not stuck open. The verdict and the bindings stay the same
  (#523).

- **Simulation harness:** A script that reads the exit code must take 3 as "a part of the rules was not
  replayed", and 1 only as an alarm: a refused input is 3 now, and a missing `ENERGYPLUS_PATH` or an
  EnergyPlus without a CSV is 2. Where 0 or 1 was accepted, keep that and fail on 2 and 3. If a plant
  has a loop that the harness does not read and that is accepted, name it with `--leave-out-loop` (#531). ([a47103d](https://github.com/jscott3201/open-control-library/commit/a47103d9fe16c2ddb3186024c566f82c2caa37c8))

- **HW-0001, HP-0002, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009, PMP-0004:**
  Keep the time that the device gives an answer, also when it is before your question, and do not
  replace it by your stamp. A notification explains such an answer when it is later than that time,
  also when it arrived before you asked (#533). ([66da24e](https://github.com/jscott3201/open-control-library/commit/66da24ebc1811c838f888d28ebad12b0bff5039c))

- **HW-0001, HP-0002, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009, PMP-0004:**
  When a re-read differs from the held value, wait the delivery delay after the time of the answer. If a
  later notification reports the same value by then, count the old value as read up to the answer and
  use both readings. For an answer without a time, it must have arrived after you asked. If none does,
  a change was lost (#533). ([66da24e](https://github.com/jscott3201/open-control-library/commit/66da24ebc1811c838f888d28ebad12b0bff5039c))

- **HW-0001, HP-0002, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009, PMP-0004:**
  If a newer re-read shows the old value again before the notification, do not let that notification
  explain the answer. Newer means that its own time is later than that of the answer, or that you asked
  it after the answer arrived. The exception is a notification of the old value that follows, no later
  than the delivery delay after that re-read. Decide when that delay is over (#533). ([66da24e](https://github.com/jscott3201/open-control-library/commit/66da24ebc1811c838f888d28ebad12b0bff5039c))

- **HW-0001, HP-0002, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009, PMP-0004:**
  Let a notification explain an answer only if none that reports the value held before the answer lies
  between the two, also one that arrived too late to be used. A real stop can still go as a dropout,
  and an alarm be missed, where its notification is lost and another one with the same value comes
  within the delivery delay after the answer. Keep that delay as short as the site allows (#533). ([66da24e](https://github.com/jscott3201/open-control-library/commit/66da24ebc1811c838f888d28ebad12b0bff5039c))

- **HW-0001, HP-0002, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009, PMP-0004:**
  If the status comes on a change, the delivery delay must cover how much later than the time of an
  answer its notification can come. Where answers have no time, it must also cover the round trip of
  a read. Measure the delay of such an answer from your question, not from your stamp: with 0 each
  one is late and the verdict stays NO_EVAL. A host that only polls changes nothing. Alarms come
  later by this delay (#533). ([66da24e](https://github.com/jscott3201/open-control-library/commit/66da24ebc1811c838f888d28ebad12b0bff5039c))

- **All rules with more than one input:** At a start, give 0, false or another stand-in only where the
  card says it (AHU-0023, AHU-0024, SYS-0008). Else make the first frame when every input has a
  reading made since the start, with NO_EVAL until then. On CHW-0002, CHW-0003, HW-0006 and HW-0008
  these first readings come from a settled plant. A 0 for the load gave CHW-0002 a false alarm for six
  days (#534). ([b53f0e1](https://github.com/jscott3201/open-control-library/commit/b53f0e1828778cdae353006bdff31a49bc8384c7))

- **CHW-0002, CHW-0003, HW-0006, HW-0008:** In a stop and until the plant has settled, make a frame on
  the sample instants only, with the last settled values, and never use a reading of that time. Then
  read every input again, also one sent only on a change. The first frame for a reading comes when all
  were read, with the last reading of each; until then the verdict is NO_EVAL and a new stop goes on
  with the one before. The cards say when an alarm shows late, fails to show or goes out (#534). ([b53f0e1](https://github.com/jscott3201/open-control-library/commit/b53f0e1828778cdae353006bdff31a49bc8384c7))

- **SYS-0010, VAV-0007, VAV-0008, VAV-0009:** Frame on the whole multiples of the sample period (60,
  60, 300 and 60 s as shipped) and nowhere else, with the last reading of every input at or before
  each. A host that framed each reading drops those in between; one whose timer is off the multiples
  moves it. With one set of frames for all rules, give these four only the frames on their instants
  (#534). ([b53f0e1](https://github.com/jscott3201/open-control-library/commit/b53f0e1828778cdae353006bdff31a49bc8384c7))

- **The eight rules that count, CHW-0002, CHW-0003, HW-0006, HW-0008, SYS-0009:** Drop frames that
  only repeat the last reading. Keep one on each sample instant and one for each reading of any input
  of the rule, but none for a reading in a stop where the card says so. With one set of frames for all
  rules, give each rule only its own: the instants of another only repeat a reading. For closer
  frames, read again. Do not add two frame intervals to the waits (#534). ([b53f0e1](https://github.com/jscott3201/open-control-library/commit/b53f0e1828778cdae353006bdff31a49bc8384c7))

- **CHW-0002, CHW-0003, HW-0006, HW-0008, SYS-0009:** A host that sent a frame only for each reading
  adds one on every whole multiple of the window (604800, 259200, 259200, 604800 and 7200 s as
  shipped) with the last reading at or before it. A host that framed only on a timer replaces those
  frames: one on every sample instant and one for each reading. In a stop the first four have only the
  instants, with the last settled values; SYS-0009 has `equip_active` (#534). ([b53f0e1](https://github.com/jscott3201/open-control-library/commit/b53f0e1828778cdae353006bdff31a49bc8384c7))

- **AHU-0016:** Read `confidence` again; it is MEDIUM now. Before you order a repair, ask whether a
  commissioning test was running. The verdict and the bindings stay the same (#539). ([81c989c](https://github.com/jscott3201/open-control-library/commit/81c989c2d2f77083f8ab545cb7eb58ae63f6d756))

- **FCU-0007:** Read `confidence` again; it is MEDIUM now. Do not report NO_EVAL only because no log
  of commissioning tests exists; leave out the tests that are logged. Before you order a repair, ask
  whether a test was running. The bindings stay the same (#539). ([81c989c](https://github.com/jscott3201/open-control-library/commit/81c989c2d2f77083f8ab545cb7eb58ae63f6d756))

- **VAV-0001:** Read `confidence` again; it is MEDIUM now. Before you lower the minimum, check a
  required air-change rate or room pressure, the lowest airflow the box can measure, the heating load
  and the make-up air. Do not change the minimum of a room with a required air-change rate or
  pressure relation without the person responsible for it. The verdict and the bindings stay the
  same (#539). ([81c989c](https://github.com/jscott3201/open-control-library/commit/81c989c2d2f77083f8ab545cb7eb58ae63f6d756))

- **HW-0001, HP-0002, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009, PMP-0004:**
  Nothing changes until the site confirms how far device times can differ. A notification that can
  report a change, also for a renewal, has the time of the change. The time of an answer has to be the
  time at which the device read the value. If it can be earlier, or if a time is cut or rounded, that is
  added to the difference. A notification later by more explains nothing. Your own stamp is never
  such a time (#541). ([4190b33](https://github.com/jscott3201/open-control-library/commit/4190b335af585881eedc892964b3d8c0187fb0c5))

- **HW-0001, HP-0002, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009, PMP-0004:**
  If your host renews a change-of-value subscription, do not do it at once when a re-read differs from
  the held value. Wait until the delivery delay after the arrival of that answer is over. The device
  answers a renewal with a notification of its value, which could explain the answer and hide a
  lost change (#541). ([4190b33](https://github.com/jscott3201/open-control-library/commit/4190b335af585881eedc892964b3d8c0187fb0c5))

### Added

- `python3 tools/update_digests.py --write` brings every digest up to date after an edit and lists
  each old and new value; `--check` only reports. It stops when a content id moves that
  `--allow-content-id-change` does not name, and never freezes a moved binding answer again (#470). ([46a167d](https://github.com/jscott3201/open-control-library/commit/46a167d0349c0061fa3744551873612e6f7cb1ec))

- The gate fails when a content id moves or is removed and no new `**Breaking (identity):**` entry
  names it. One entry can cover an engine pin, but a count with a link no longer does.
  `python3 tools/lint/content_id_moves.py` also lists every move since the last release (#480). ([3725db8](https://github.com/jscott3201/open-control-library/commit/3725db8f3b31194e6af527871756320e06e69c57))

- The registry lint checks each reference from a card to a step of a playbook. A reference quotes the
  title of the step and the first words of the item (`SCHEMA.md`, C-16). The text of
  [64 cards](https://github.com/jscott3201/open-control-library/pull/507) changed to this form (#489). ([3fc11e7](https://github.com/jscott3201/open-control-library/commit/3fc11e793d421d73f2be47a7d37a9ab5fc6681cc))

- The eight counting rules hold one text on slow readings, each with its own figures. It is written
  once, in `tools/shared-text/`, and the registry lint refuses a card that differs
  (`SCHEMA.md`, C-15) (#495). ([507bf5b](https://github.com/jscott3201/open-control-library/commit/507bf5bc387640da4d7f028206ec8540b2d52737))

- The registry lint also checks step references inside the playbooks and in `vectors.json`, and a section
  cited by its title. It refuses an item number that stands twice in a step or is left out (`SCHEMA.md`, C-16) (#511). ([e5a523b](https://github.com/jscott3201/open-control-library/commit/e5a523be8b6481fe300464df4459c55ec3733f2e))

- The gate replays two hosts of the eight rules that count on the pinned `oce`: with the frames of the
  card and the same zero of time they agree on every run, and without the frames on the sample
  instants they do not (#513). ([95076e1](https://github.com/jscott3201/open-control-library/commit/95076e1a255bed59ed66f43e863127b75e57a991))

- The fault lint checks `confidence` and `estimation_method` against the lists in `SCHEMA.md`. It
  refuses an `emissions.method` that is not one name in capitals, and `DIRECT_EMISSIONS` on a card
  without `DIRECT_MEASUREMENT` (#515). ([3b1ed7a](https://github.com/jscott3201/open-control-library/commit/3b1ed7a3797a0d4a32bf8487ec1e3e568636a178))

- A release fails when its `ENGINE_PIN` is not the commit of a released engine tag, and the check
  names the nearest tags. Between releases the pin may be any engine commit. Releases up to 0.4.1
  predate the rule: each pinned a commit with no tag (#526). ([6967288](https://github.com/jscott3201/open-control-library/commit/6967288ded7a8b0d637a13edb3cd9b328ee69c70))

- `--leave-out-loop NAME` of the simulation harness accepts one `PlantLoop` whose chillers or boilers
  the harness does not read. The report says so, and the loop no longer ends the run with 3 (#531). ([a47103d](https://github.com/jscott3201/open-control-library/commit/a47103d9fe16c2ddb3186024c566f82c2caa37c8))

- The gate replays two hosts of the nine other sampled rules on the pinned `oce`, with hosts that
  break the text, stops of the plant, and a start with one input unread. It also replays five ways to
  set `sample_ok` on AHU-0023 and AHU-0024, whose cards stay as they are (#534). ([b53f0e1](https://github.com/jscott3201/open-control-library/commit/b53f0e1828778cdae353006bdff31a49bc8384c7))

- A card can name its shared texts, from any file of `tools/shared-text`, in the list `texts`. The
  lint refuses a wrong list, a name that is unknown or given twice, and a text name in two files
  (#534). ([b53f0e1](https://github.com/jscott3201/open-control-library/commit/b53f0e1828778cdae353006bdff31a49bc8384c7))

- `tools/book/published-addresses.json` lists every page, heading link and file of the
  v0.4.1 book. The gate fails when a build has lost one that `removed-addresses.json` does
  not name, and a release needs the list of the release before it (#562). ([f8d0216](https://github.com/jscott3201/open-control-library/commit/f8d02162dd2a53bf798295be1c44b68e919bd474))

- `python3 tools/book/generate.py --site` writes the documentation as plain Markdown pages for the
  common documentation site. The book stays the same. Its generator now refuses linked or unreadable
  sources, stops after 60 seconds, and refuses a second run at the same time (#563). ([c237ad8](https://github.com/jscott3201/open-control-library/commit/c237ad8598e3217faf0e96697727b6f2b385eb0b))

### Changed

- CHW-0005, CHW-0006, TOWER-0001 and TOWER-0006 say how they differ from the alarms of ASHRAE
  Guideline 36-2018 addendum x. A quiet result of one says nothing about the other (#243). ([7f55793](https://github.com/jscott3201/open-control-library/commit/7f557934e6c5424db2a4e9d79bb4f48720d553c5))

- PMP-0005 says how it differs from the flow alarms of ASHRAE Guideline 36-2018 addenda x and y,
  which read the meter of the whole loop while all its pumps are off. A quiet result of one says
  nothing about the other (#243).

- **Rule behaviour:** `minimum_basin_temp` of TOWER-0006 must lie below the temperature at which
  the basin heater switches on, by more than the water still cools after that plus the difference
  between its thermostat and the monitored sensor, or a healthy basin can alarm. Check the value that your site has entered (#243). ([7f55793](https://github.com/jscott3201/open-control-library/commit/7f557934e6c5424db2a4e9d79bb4f48720d553c5))

- **Rule behaviour:** With motor current as `chiller_load`, or a part load that is not checked,
  CHW-0002 is NO_EVAL unless the reset follows that signal. A healthy reset alarmed when the
  condenser water changed. CHW-0005 and CHW-0006 may use it as it is, and say why (#367).

- **Rule behaviour:** CHW-0004 needs the lowest flow of the loop, as a share of its design flow.
  With constant flow a healthy plant alarmed between 40% and 50% load, so `min_load_for_eval` is
  at least 60% there, and also where the flow is not known (#367). ([7f55793](https://github.com/jscott3201/open-control-library/commit/7f557934e6c5424db2a4e9d79bb4f48720d553c5))

- **Rule behaviour:** `chiller_load` of CHW-0004 is the load of the whole loop, no longer that of
  the lead chiller. One of two equal chillers at 50% is a loop at 25%, where a healthy plant can
  alarm. With only one chiller's load, the verdict is NO_EVAL while another runs (#367). ([7f55793](https://github.com/jscott3201/open-control-library/commit/7f557934e6c5424db2a4e9d79bb4f48720d553c5))

- **Rule behaviour:** CHW-0004 with only motor current is NO_EVAL at every flow until the site has
  entered how far it reads too high, and while more than one chiller runs. A controller's part
  load counts as current until it is checked. A healthy loop alarmed when the current read high
  (#367).

- **Rule behaviour:** `minimum_load` of CHW-0007 must lie above what `chiller_load` shows at the
  machine's lowest output, where a healthy chiller alarmed. While that output is not known, an
  alarm with `yTooCold` is NO_EVAL, `yFault` included; with motor current the whole rule is
  (#367).

- **Rule behaviour:** VFD-0005 suppresses VFD-0002, VFD-0003 and VFD-0004 only while it is active.
  In an approved bypass it is NO_EVAL, so the host reports NO_EVAL for them itself, as for
  VFD-0001. After a suppression and after every other gate they start fresh (#367).

- **Rule behaviour:** HW-0001 needs readings no further apart than the burner's shortest time on
  or off, which the site enters. Slow readings miss starts. A quiet result is NO_EVAL without
  these times and for 80 min after a longer gap; an alarm too after a pause longer than the alarm
  delay (#367).

- **Rule behaviour:** HW-0004 judges only a loop whose flow falls with the load by design, and
  only above the pump speed at its minimum flow. A healthy loop with constant flow alarmed below
  half load. It is NO_EVAL with a constant-speed pump, and where the site does not know its flow
  (#367).

- **Rule behaviour:** TOWER-0001 is NO_EVAL while the wet-bulb is below the lowest value that the
  site has entered, and until a value is entered. A clean tower at full fan alarmed in cool
  weather. A degraded tower is now found later in the year (#367). ([7f55793](https://github.com/jscott3201/open-control-library/commit/7f557934e6c5424db2a4e9d79bb4f48720d553c5))

- **Rule behaviour:** `max_speed` of VFD-0003 is the highest output of the loop, or a maximum in
  the drive that VFD-0001 is too coarse to see (up to 5 points below that output). One further
  below is VFD-0001's. At 97% or less the rule finds nothing until `max_speed` is set (#367).

- The gate refuses a bundle whose receipt does not show a complete, passed run of every scenario in
  Reference and in Checked execution (V-5), and names the run that is missing or failed. A new step
  shows that `oce verify` fails a graph that only Checked refuses. No content id changes (#469). ([c5318eb](https://github.com/jscott3201/open-control-library/commit/c5318eb172354e9cfdfc523eaeaaa3a1553381d4))

- The checks V-5, W-9 and W-17 read a vector receipt through one reader. Each now refuses a receipt
  that lacks a member the reader requires. The members of the two execution modes stay with V-5
  alone. No committed receipt, content id or rule changes (#491). ([96c9e34](https://github.com/jscott3201/open-control-library/commit/96c9e3486b6560bc005ceee42c5290d5aa5de050))

- **Rule behaviour:** AHU-0004 and FCU-0001 need readings no further apart than the shortest time
  in one state, which the site enters. Without it, or after a longer gap, a quiet result is NO_EVAL.
  An alarm stays valid while the alarm delay is as long as the window (#495). ([507bf5b](https://github.com/jscott3201/open-control-library/commit/507bf5bc387640da4d7f028206ec8540b2d52737))

- **Rule behaviour:** CHW-0009 and PMP-0004 have no alarm delay, so with readings further apart than
  60 s the verdict is NO_EVAL altogether. A quiet result also needs readings no further apart than
  the shortest times on and off, which the site enters: the smaller of the two holds (#495). ([507bf5b](https://github.com/jscott3201/open-control-library/commit/507bf5bc387640da4d7f028206ec8540b2d52737))

- **Rule behaviour:** Readings that miss the time between two defrosts make them look like one long
  defrost, and HP-0002 alarmed on a sound unit. An alarm is now NO_EVAL after readings further apart
  than that time, which the site enters, or 300 s, whichever is smaller (#495, #500). ([507bf5b](https://github.com/jscott3201/open-control-library/commit/507bf5bc387640da4d7f028206ec8540b2d52737))

- **Rule behaviour:** HP-0002, RTU-0001 and TOWER-0003 need readings no further apart than the
  shortest time on or off, which the site enters, and on HP-0002 no further apart than 300 s either.
  Without that time, or after a longer gap, a quiet result is NO_EVAL. On RTU-0001 and TOWER-0003 an alarm is too after a pause longer than the alarm delay
  (#495, #500). ([507bf5b](https://github.com/jscott3201/open-control-library/commit/507bf5bc387640da4d7f028206ec8540b2d52737))

- **Rule behaviour:** Slow readings could make HP-0002 alarm on a sound unit. An alarm now counts only
  while no two readings are further apart than the smaller of 300 s and the shortest time between two
  defrosts (300 s until entered). After a longer gap the rule is NO_EVAL for 5700 s (#500). ([e52ba7a](https://github.com/jscott3201/open-control-library/commit/e52ba7a8dd491b913c6a9149f765d191d5610365))

- **Rule behaviour:** On AHU-0004 and FCU-0001 the host takes a mode out only when the mode before
  returns within a set time, counted between readings (30 s to start with). It shows how many it took
  out. AHU-0004 did not ask for cleaning before (#500). ([e52ba7a](https://github.com/jscott3201/open-control-library/commit/e52ba7a8dd491b913c6a9149f765d191d5610365))

- `SCHEMA.md` defines `DIRECT_MEASUREMENT`: one of the rule's own points measures the wasted power or
  heat. Only HX-0003 has it now (#504). ([3d8d7c7](https://github.com/jscott3201/open-control-library/commit/3d8d7c7e23d905a7b84d8661fe112849b4e17f38))

- Every tool that reads a receipt decodes it in one place, and gives a reason when it refuses one.
  Very deep nesting ended V-5 and the simulation harness in a traceback before. No committed receipt
  is newly refused (#506). ([1463d6c](https://github.com/jscott3201/open-control-library/commit/1463d6cf4891538e851eee09a0ce939dbd500882))

- V-5 and the simulation harness refuse what they accepted before: a receipt over 64 MiB or past 128
  levels, a repeated key, `NaN`, `Infinity` and half of a surrogate pair. V-5 also refuses UTF-16,
  UTF-32 and a byte order mark, which it accepted (#506). ([1463d6c](https://github.com/jscott3201/open-control-library/commit/1463d6cf4891538e851eee09a0ce939dbd500882))

- The witness lint refuses a file that nests past 128 levels or holds half of a surrogate pair, such
  as `"\ud800"`. It accepted both in a clock witness before (#506). ([1463d6c](https://github.com/jscott3201/open-control-library/commit/1463d6cf4891538e851eee09a0ce939dbd500882))

- **Rule behaviour:** On the eight rules that count, a value sent only on a change counts as read until
  the next notification, while the host confirms it by re-reads no further apart than the limit on
  gaps that the verdict needs. A re-read that differs marks a gap, unless the notification of that
  change follows within the delivery delay and explains it, as the card says (#509, #533). ([1e271bc](https://github.com/jscott3201/open-control-library/commit/1e271bcd767c892c21ee2b827f2e7ca8d7c3fc2d))

- **Rule behaviour:** On HP-0002 and TOWER-0003 the host shows a notice while the changes in the hour
  that the rule counts are above the limit before the cleaning and not after it. The notice does not
  change the verdict (#509). ([1e271bc](https://github.com/jscott3201/open-control-library/commit/1e271bcd767c892c21ee2b827f2e7ca8d7c3fc2d))

- **Rule behaviour:** HP-0002, TOWER-0003, AHU-0004, FCU-0001 run the set time plus the longest
  delivery delay behind. A reading that takes longer than this delay is not used. Of two with one time
  the later to arrive stands. Take a read before a notification, so the notification stands (#509). ([1e271bc](https://github.com/jscott3201/open-control-library/commit/1e271bcd767c892c21ee2b827f2e7ca8d7c3fc2d))

- **Rule behaviour:** HP-0002, TOWER-0003, AHU-0004, FCU-0001: for a value on a change the host
  subscribes, then reads, and is NO_EVAL until the answer. After a late notification or a re-read
  without an answer, the held value counts as read only to the last confirmed reading (#509). ([1e271bc](https://github.com/jscott3201/open-control-library/commit/1e271bcd767c892c21ee2b827f2e7ca8d7c3fc2d))

- **Rule behaviour:** On HP-0002 and TOWER-0003 the host takes out only a drop of the flag (on, off,
  on) within a set time, never a short on. The time starts at 30 s on HP-0002 and at 0 on TOWER-0003,
  where nothing is cleaned until the site enters one. HP-0002 names two more false alarms (#509). ([1e271bc](https://github.com/jscott3201/open-control-library/commit/1e271bcd767c892c21ee2b827f2e7ca8d7c3fc2d))

- In `hot-water-plant-faults`, Steps 2 to 4 number their items in one run each. In `missing-reset`, the
  first list of Step 1, for AHU-0031, stands below a bullet and keeps its numbers. No instruction changed (#511). ([e5a523b](https://github.com/jscott3201/open-control-library/commit/e5a523be8b6481fe300464df4459c55ec3733f2e))

- A playbook that sends the reader to a step quotes the title of the step and the first words of the item,
  as the cards do. No reference was wrong (#511). ([e5a523b](https://github.com/jscott3201/open-control-library/commit/e5a523be8b6481fe300464df4459c55ec3733f2e))

- **Rule behaviour:** On HP-0002 and TOWER-0003 the cleaning notice shows wherever an alarm of the rule
  would count, and is hidden where an alarm would be NO_EVAL (#513). ([95076e1](https://github.com/jscott3201/open-control-library/commit/95076e1a255bed59ed66f43e863127b75e57a991))

- **Rule behaviour:** On HW-0001, HP-0002, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009 and
  PMP-0004 the host makes a frame on every sample instant and one for each reading. Two hosts with the
  same readings and the same zero of time then reach the same verdict. Planned end: 0.8.0 (#513). ([95076e1](https://github.com/jscott3201/open-control-library/commit/95076e1a255bed59ed66f43e863127b75e57a991))

- **Rule behaviour:** The rules for late readings, for two readings with one time and for values sent
  only on a change now hold for HW-0001, RTU-0001, CHW-0009 and PMP-0004 too. The frame for a time
  goes out the longest delivery delay after it (#513). ([95076e1](https://github.com/jscott3201/open-control-library/commit/95076e1a255bed59ed66f43e863127b75e57a991))

- **Rule behaviour:** On the eight rules that count, a read and a notification with the same time count
  in that order, whichever arrived first. A read answered after the delivery delay is a re-read
  without an answer. A frame that has gone out stays (#513). ([95076e1](https://github.com/jscott3201/open-control-library/commit/95076e1a255bed59ed66f43e863127b75e57a991))

- `SCHEMA.md` says what `confidence` rates: how sure a sustained alarm is, with every gate met. It does
  not speak about the energy figure. The schema gives each value of `confidence` and
  `estimation_method` a line of meaning (#514). ([3b1ed7a](https://github.com/jscott3201/open-control-library/commit/3b1ed7a3797a0d4a32bf8487ec1e3e568636a178))

- In `SCHEMA.md`, `DIRECT_MEASUREMENT` covers a heat rate that the host calculates from measured flows
  and measured temperatures. One that uses a rated, assumed or estimated flow does not count (#514). ([3b1ed7a](https://github.com/jscott3201/open-control-library/commit/3b1ed7a3797a0d4a32bf8487ec1e3e568636a178))

- HW-0002 has MEDIUM confidence instead of HIGH. A sound condensing boiler can give the alarm, because
  its efficiency also follows the return water temperature, which the rule does not read (#514). ([3b1ed7a](https://github.com/jscott3201/open-control-library/commit/3b1ed7a3797a0d4a32bf8487ec1e3e568636a178))

- SYS-0003 has MEDIUM confidence instead of HIGH. An occupancy sensor that drops a person who sits still
  gives the alarm after hours (#514). ([3b1ed7a](https://github.com/jscott3201/open-control-library/commit/3b1ed7a3797a0d4a32bf8487ec1e3e568636a178))

- 15 cards have MEDIUM confidence instead of HIGH, because a healthy unit or another fault can give
  the alarm: AHU-0018, 0019, 0041, CHW-0001, FCU-0009, FPB-0008, PMP-0003, RTU-0004, 0005, 0010,
  SYS-0004, 0007, 0008, TOWER-0008 and VAV-0006 (#523).

- AHU-0009, AHU-0011 and AHU-0027 have MEDIUM confidence instead of LOW: the alarm is more than a hint,
  but a healthy unit can give it (#523).

- `SCHEMA.md`: `HIGH` now also means that no other fault gives the alarm. A sensor error of ordinary
  size that can give it on a healthy unit is a reason for `MEDIUM`; an outright failure, two errors
  at once or a wrongly entered site value is none (#523).

- **Rule behaviour:** FCU-0005 is not bound to a unit that takes ducted outdoor air upstream of the
  coils. Its return sensor does not read the air that enters the coil there. The graph and its
  content ID stay the same (#523).

- **Rule behaviour:** CHW-0004 needs a `min_load_for_eval` of at least 60% where
  constant-speed pumps start in stages and the flow is constant between the stages. A healthy loop
  can alarm below that while more pumps run than the load needs (#529). ([3313738](https://github.com/jscott3201/open-control-library/commit/331373811f2120eae34208c36ed0d06507ad5196))

- The simulation harness refuses a heating loop with a common pipe or a heat exchanger on its demand
  side. HW-0004 asks for the secondary headers there, and the harness reads only the loop of the
  boilers (#529). ([3313738](https://github.com/jscott3201/open-control-library/commit/331373811f2120eae34208c36ed0d06507ad5196))

- The simulation harness refuses `--bias` and `--faultmodel` outside `--mode airloop`, with exit code 2.
  It ignored them there without a word (#531). ([a47103d](https://github.com/jscott3201/open-control-library/commit/a47103d9fe16c2ddb3186024c566f82c2caa37c8))

- The simulation harness ends with 2 for an error, 1 for an alarm and 3 when it refused a loop or did
  not read one with a chiller or a boiler, in that order. No `ENERGYPLUS_PATH`, and an EnergyPlus that
  fails or leaves no CSV, are now 2 (#531). ([a47103d](https://github.com/jscott3201/open-control-library/commit/a47103d9fe16c2ddb3186024c566f82c2caa37c8))

- The simulation harness counts a boiler as firing from a part-load ratio of 0.0005 on, a named floor
  in place of a rounding. No result changes. The README says that the quoted HW-0004 week has 419
  minutes of lower fire that it reads as off (#531). ([a47103d](https://github.com/jscott3201/open-control-library/commit/a47103d9fe16c2ddb3186024c566f82c2caa37c8))

- The simulation harness names the periods of an EnergyPlus output that holds more than one, such as
  design days beside the run period. It still refuses such an output (#531). ([a47103d](https://github.com/jscott3201/open-control-library/commit/a47103d9fe16c2ddb3186024c566f82c2caa37c8))

- The simulation harness refuses a loop and not the whole run: it still replays each rule that reads
  only accepted loops. It ends with a report of the rules that it did not replay at a loop that it
  refused or does not read, with the reasons and their number (#531). ([a47103d](https://github.com/jscott3201/open-control-library/commit/a47103d9fe16c2ddb3186024c566f82c2caa37c8))

- **Rule behaviour:** On the eight rules that count, an answer that shows a change before its
  notification comes is no lost change, if that notification comes within the delivery delay after the
  answer. A sound unit could alarm on TOWER-0003 and HP-0002 (#533). ([66da24e](https://github.com/jscott3201/open-control-library/commit/66da24ebc1811c838f888d28ebad12b0bff5039c))

- On the eight rules that count, the cards name what stays open: an answer that overtakes two changes
  (AHU-0004 and FCU-0001), a notification from before the question that arrives after it, and a lost
  notification with another one of the same value soon after, which can hide a real stop (#533). ([66da24e](https://github.com/jscott3201/open-control-library/commit/66da24ebc1811c838f888d28ebad12b0bff5039c))

- **Rule behaviour:** On the eight rules that count, for a value sent on a change, the delivery delay of
  an answer without a time of its own runs from the question. Such an answer goes before the first
  notification that reports its value (#533). ([66da24e](https://github.com/jscott3201/open-control-library/commit/66da24ebc1811c838f888d28ebad12b0bff5039c))

- The 17 cards with sample instants say when a common zero of time matters: only for hosts compared
  with each other or with a replay. Zeros whole sample periods apart are enough, unless, on the eight
  rules that count, one puts the first frame at exactly 0: that start is judged earlier (#534). ([b53f0e1](https://github.com/jscott3201/open-control-library/commit/b53f0e1828778cdae353006bdff31a49bc8384c7))

- **Rule behaviour:** On HP-0002, CHW-0002, CHW-0003, HW-0006, HW-0008, SYS-0009, VAV-0007, VAV-0008
  and VAV-0009 the first frame comes when every input has a reading made since the start, with NO_EVAL
  until then. `SCHEMA.md` says so for every rule whose card names no other way (#534). ([b53f0e1](https://github.com/jscott3201/open-control-library/commit/b53f0e1828778cdae353006bdff31a49bc8384c7))

- **Rule behaviour:** On CHW-0002, CHW-0003, HW-0006 and HW-0008 the host makes a frame on the sample
  instants only from a stop until every input was read again, with the last settled values. It never
  uses a reading of the stop: one could raise a false alarm or hide a fault for good (#534). ([b53f0e1](https://github.com/jscott3201/open-control-library/commit/b53f0e1828778cdae353006bdff31a49bc8384c7))

- **Rule behaviour:** On SYS-0010, VAV-0007, VAV-0008 and VAV-0009 the host makes one frame on every
  whole multiple of the sample period, with the last reading of every input, and none in between. The
  cards said only that the tick equals the period. A reading in between can raise an alarm (#534). ([b53f0e1](https://github.com/jscott3201/open-control-library/commit/b53f0e1828778cdae353006bdff31a49bc8384c7))

- **Rule behaviour:** On the eight rules that count and on CHW-0002, CHW-0003, HW-0006, HW-0008 and
  SYS-0009 the host makes no frame that only repeats the last reading. Such a frame can end a delay
  between two readings and raise an alarm, or hide one for a day (#534). ([b53f0e1](https://github.com/jscott3201/open-control-library/commit/b53f0e1828778cdae353006bdff31a49bc8384c7))

- **Rule behaviour:** On CHW-0002, CHW-0003, HW-0006, HW-0008 and SYS-0009 the host makes a frame on
  every sample instant and, outside a stop, one for each reading. Without the first, the reference is
  a later reading, and an alarm can come or stay away for a whole window (#534). ([b53f0e1](https://github.com/jscott3201/open-control-library/commit/b53f0e1828778cdae353006bdff31a49bc8384c7))

- VAV-0001, AHU-0016 and FCU-0007 have MEDIUM confidence instead of HIGH, because a healthy unit can
  give the alarm: a minimum airflow that is rightly above the ventilation figure, or a commissioning
  test that nobody logged (#539). ([81c989c](https://github.com/jscott3201/open-control-library/commit/81c989c2d2f77083f8ab545cb7eb58ae63f6d756))

- **Rule behaviour:** FCU-0007 leaves out a commissioning test only where it is logged, as AHU-0016
  does. A missing log does not block the rule. The graph and its content ID stay the same (#539). ([81c989c](https://github.com/jscott3201/open-control-library/commit/81c989c2d2f77083f8ab545cb7eb58ae63f6d756))

- **Rule behaviour:** On the eight rules that count, a host waits before it renews a subscription after a
  re-read that differs. A notification with a later device time explains nothing where the site has
  confirmed the clocks. One lost message could hide a real stop or a change of mode (#541). ([4190b33](https://github.com/jscott3201/open-control-library/commit/4190b335af585881eedc892964b3d8c0187fb0c5))

- On the eight rules that count, the cards name where a lost change can stay hidden, and how long a real
  stop or state must be to be surely counted where the host stamps what arrives: longer than the
  delivery delay plus, on the four rules with a cleaning, the set time (#541). ([4190b33](https://github.com/jscott3201/open-control-library/commit/4190b335af585881eedc892964b3d8c0187fb0c5))

- **Engine pin:** Advance `ENGINE_PIN` to `3bb265e6`, the commit of the released engine tag `v0.14.0`.
  The engine's crates are the same as at the old pin `e0f3815f`. No content id, graph, vector, receipt
  or binding answer moves (#553). ([e2d3e83](https://github.com/jscott3201/open-control-library/commit/e2d3e833addcd44687243718d9f327c88fc57e25))

- A release pull request into `main` reports `Release OK` for the full gate and `Release pin OK` for
  the engine pin check, now in a workflow of its own, `release-pin.yml`. `CI OK` is the status of
  pull requests into `development` only (#558). ([b13e994](https://github.com/jscott3201/open-control-library/commit/b13e99439b020e66075629d66c5483ae9938ca45))

- **HP-0002, TOWER-0003, AHU-0004, FCU-0001:** The cards no longer say without exception that a state
  longer than the set time stays. The limits that they name on lost, stamped and cut times apply (#572). ([89854e5](https://github.com/jscott3201/open-control-library/commit/89854e587dfd72f14f28bf0a677f80f4631273e5))

- **AHU-0004, FCU-0001:** The cards now say that with a set time above 0 the count of changes can also be
  high, not only low, where an answer to a read overtakes two changes of the mode and more changes follow
  within the set time. A sound unit can then alarm (#572). ([89854e5](https://github.com/jscott3201/open-control-library/commit/89854e587dfd72f14f28bf0a677f80f4631273e5))

- On the eight rules that count, the cards say that each answer that differs starts the wait before a
  renewal again, so it can go out later than one delivery delay after it was planned, and that a host
  renews no more often than the subscription needs (#572). ([89854e5](https://github.com/jscott3201/open-control-library/commit/89854e587dfd72f14f28bf0a677f80f4631273e5))

- On the eight rules that count, the cards name times that no confirmed difference covers: notifications
  that run behind or are cut or rounded down, and answers with a later or cut time. A sound unit can then
  alarm, and a real change can stay hidden. A periodic renewal can also cross an answer (#572). ([89854e5](https://github.com/jscott3201/open-control-library/commit/89854e587dfd72f14f28bf0a677f80f4631273e5))

### Fixed

- **Rule behaviour:** CHW-0005 and CHW-0006 say, as the host duties of 0.4.1 do, that the verdict
  is NO_EVAL until the site has entered `clean_approach`. Low water flow is now the last cause: the
  temperature change of the water shows it first (#367). ([7f55793](https://github.com/jscott3201/open-control-library/commit/7f557934e6c5424db2a4e9d79bb4f48720d553c5))

- **Dictionary:** The note of `Chiller_Load_Sensor` says what motor current is: not the output,
  high at low load, and changing with the condenser water. Each card decides whether it may stand
  in. For the hot water pump speed, a card can require the feedback. No name, unit or class
  changes (#367).

- CHW-0003 no longer estimates a saving from the cube of the pressure, nor a yearly CO₂e range
  that rests on it. It asks for the pump power measured before and after, as HW-0006 does, and its
  confidence is MEDIUM, not HIGH (#367). ([7f55793](https://github.com/jscott3201/open-control-library/commit/7f557934e6c5424db2a4e9d79bb4f48720d553c5))

- CHW-0004 and HW-0004 no longer name an oversized system as a cause. It mostly runs at a low
  load, where neither rule judges. A wrong `design_delta_t` is a cause instead (#367).

- **Dictionary:** The note of `Max_Chilled_Water_Coil_Valve_Position` agrees with CHW-0003 on
  which valve signal to use. No name, unit or class changes (#367). ([7f55793](https://github.com/jscott3201/open-control-library/commit/7f557934e6c5424db2a4e9d79bb4f48720d553c5))

- VFD-0002 on a loop that is short names faults of the control: loop off or in manual, clamped
  output, reversed action, other points. An obstruction and an undersized machine belong to
  VFD-0003, a current limit to VFD-0001. VFD-0001 also names a maximum that is set too low in the
  drive (#367).

- HW-0003 says which outdoor sensor does what: the rule's sensor in the sun makes a false alarm,
  and one that reads low hides the fault. The plant's own sensor reading low is the only cause of
  this alarm among the sensors (#367).

- The playbooks for cooling towers, low delta-T, chillers and missing resets follow the corrected
  cards. A low refrigerant charge is now checked at a high evaporator approach. Air that only holds
  back the flow is no longer a cause of low delta-T; air inside a coil still is (#367). ([7f55793](https://github.com/jscott3201/open-control-library/commit/7f557934e6c5424db2a4e9d79bb4f48720d553c5))

- PMP-0006 names drag, losses and more flow first. A worn impeller or a blocked strainer lowers
  the power at a given speed, so neither shows with a model that reads the speed. The card has a
  table of what each kind of model can show, and the pump playbook follows it (#367).

- HW-0005, HW-0006, VFD-0002 and the pump playbook no longer size a saving from the cube of speed
  across a changed setpoint or minimum. They ask for measured power before and after. PMP-0001 to
  PMP-0003 use the cube only without a meter, and call it an estimate (#367).

- TOWER-0002 no longer names a bypass, worn fill or an idle cell as causes: they raise the
  approach and do not lower the range of the loop. TOWER-0001 and TOWER-0003 no longer name a
  setpoint that the tower cannot reach (#367). ([7f55793](https://github.com/jscott3201/open-control-library/commit/7f557934e6c5424db2a4e9d79bb4f48720d553c5))

- **Rule behaviour:** The CHW-0003 card now says what the host duties of 0.4.1 say: if the host
  cannot see the valve signal that the reset or its requests read, or does not know which one it
  is, the verdict is NO_EVAL (#463). ([7f55793](https://github.com/jscott3201/open-control-library/commit/7f557934e6c5424db2a4e9d79bb4f48720d553c5))

- Scenario descriptions of CHW-0004, CHW-0005, CHW-0006, HW-0004, PMP-0002, TOWER-0001, TOWER-0002
  and VFD-0002 no longer name causes that their cards rule out or do not have. No input, window or
  expectation changes (#487). ([6dd9033](https://github.com/jscott3201/open-control-library/commit/6dd903332789745c4b96932503b1dab7c7a8bbd5))

- CHW-0001, CHW-0005 and CHW-0006 gave `chiller-efficiency` as the reference's own text, or quoted
  figures and a formula that it no longer holds. CHW-0002 and CHW-0003 called the programming steps of
  `missing-reset` its worked examples (#489). ([3fc11e7](https://github.com/jscott3201/open-control-library/commit/3fc11e793d421d73f2be47a7d37a9ab5fc6681cc))

- PMP-0002 said that `vfd-pump-faults` lists the pump family as future work, PMP-0003 that it does not
  name the rule, and VFD-0002 that it marks the rule as an addition. The playbook names all three
  (#489). ([3fc11e7](https://github.com/jscott3201/open-control-library/commit/3fc11e793d421d73f2be47a7d37a9ab5fc6681cc))

- AHU-0004, AHU-0029, PMP-0001, PMP-0002 and PMP-0003 sent the reader to a wrong step of their
  playbook. CHW-0006 gave the step numbers of the original playbook as those of the library's (#489). ([3fc11e7](https://github.com/jscott3201/open-control-library/commit/3fc11e793d421d73f2be47a7d37a9ab5fc6681cc))

- AHU-0035 no longer sizes a saving from the cube of an airflow. It asks for measured fan power
  before and after the setpoint is lowered, and states no yearly CO₂e range (#493). ([6dd9033](https://github.com/jscott3201/open-control-library/commit/6dd903332789745c4b96932503b1dab7c7a8bbd5))

- CHW-0002 has MEDIUM confidence instead of HIGH. It also says that its savings estimate usually reads
  high: it takes the chiller's design power and leaves out the extra pump power with warmer water (#493). ([6dd9033](https://github.com/jscott3201/open-control-library/commit/6dd903332789745c4b96932503b1dab7c7a8bbd5))

- AHU-0018, AHU-0041, SYS-0004, SYS-0008 and `exhaust-fan-schedule-misalignment` ask for metered
  fan power; the cube of speed is an estimate along a fixed system curve. `proof-of-operation` drops
  the cube for measured power. VAV-0002 no longer cubes a pressure (#493). ([6dd9033](https://github.com/jscott3201/open-control-library/commit/6dd903332789745c4b96932503b1dab7c7a8bbd5))

- **Dictionary:** The notes of the eight statuses that a rule counts say that slow readings can miss
  a start or a change, and point to the card. No name, unit or class changes (#495). ([507bf5b](https://github.com/jscott3201/open-control-library/commit/507bf5bc387640da4d7f028206ec8540b2d52737))

- AHU-0002 and AHU-0003 said that one combined band gives fewer false alarms than Guideline 36. At the
  default of 2.0 °C it is narrower than the guideline's allowances together (4 °C, or 6 °C with a global
  outdoor air sensor), so it gives more (#500). ([e52ba7a](https://github.com/jscott3201/open-control-library/commit/e52ba7a8dd491b913c6a9149f765d191d5610365))

- HX-0002 says `QUALITATIVE_ONLY` and `QUALITATIVE_EMISSIONS`, because its flows and command cannot
  size the loss (#504). ([3d8d7c7](https://github.com/jscott3201/open-control-library/commit/3d8d7c7e23d905a7b84d8661fe112849b4e17f38))

- AHU-0016, AHU-0018, FCU-0004, FCU-0005, PMP-0001, PMP-0002, RTU-0004, RTU-0005, SYS-0001,
  SYS-0002, SYS-0003, SYS-0004, SYS-0007, SYS-0008, VAV-0003 and VAV-0006 say `PROXY_ESTIMATION`
  and `PROXY_EMISSIONS`. None of their points measures power or heat (#504). ([3d8d7c7](https://github.com/jscott3201/open-control-library/commit/3d8d7c7e23d905a7b84d8661fe112849b4e17f38))

- PMP-0003 and AHU-0011 no longer say that PMP-0001, PMP-0002 and AHU-0017 measure the waste directly
  (#504). ([3d8d7c7](https://github.com/jscott3201/open-control-library/commit/3d8d7c7e23d905a7b84d8661fe112849b4e17f38))

- CHW-0004 quotes a simulation run that is gated on the load of the whole loop: no alarm in 11
  windows with 2,315 minutes. The card names the model, the weather file and the script (#505). ([6dd9033](https://github.com/jscott3201/open-control-library/commit/6dd903332789745c4b96932503b1dab7c7a8bbd5))

- The simulation harness gates CHW-0004 on the cooling output of the loop in percent of its design
  load, not on the highest part-load ratio. It refuses a chilled water loop that is cooled by
  other equipment beside the chillers that it reads, and says why (#505). ([7b6126e](https://github.com/jscott3201/open-control-library/commit/7b6126ee86da271d061d48c65732798078187c4b))

- V-5 and W-9 refuse a receipt whose count is `false` or `0.0`, which they took as 0. A count is an
  integer from 0 to 2^64 - 1 (#506). ([1463d6c](https://github.com/jscott3201/open-control-library/commit/1463d6cf4891538e851eee09a0ce939dbd500882))

- 39 fault cards give the reason for their `confidence` from the alarm. That alone changes the
  value only on HW-0002 and SYS-0003; CHW-0002 and CHW-0003 have entries of their own. The
  [old and new text of each card](https://github.com/jscott3201/open-control-library/pull/521) is
  listed (#514). ([3b1ed7a](https://github.com/jscott3201/open-control-library/commit/3b1ed7a3797a0d4a32bf8487ec1e3e568636a178))

- ERV-0002 says `QUALITATIVE_EMISSIONS` instead of `DIRECT_EMISSIONS`. Its rule can meter neither the
  damaged core nor the energy lost while it is out of service (#515). ([3b1ed7a](https://github.com/jscott3201/open-control-library/commit/3b1ed7a3797a0d4a32bf8487ec1e3e568636a178))

- 16 fault cards give the reason for their `confidence` from the alarm, and keep the value:
  AHU-0002, 0003, 0008, 0010, 0028, ERV-0004, FCU-0004, 0005, HP-0001, PMP-0002, RTU-0003,
  VAV-0007 to 0010 and VFD-0002 (#523).

- ERV-0002 says when an outdoor sensor that reads too warm gives the alarm: only where the frost
  sequence has a sensor of its own. Where both share one sensor, the rule stays silent (#523).

- CHW-0004 quotes a simulation run at the secondary headers with the loop's own design delta-T of
  8.33 K: no alarm, and at most 9 minutes below the line (#529). ([3313738](https://github.com/jscott3201/open-control-library/commit/331373811f2120eae34208c36ed0d06507ad5196))

- The simulation harness replays CHW-0004 and HW-0004 with the design delta-T from the sizing
  results of the model, not with the shipped value. It reads CHW-0004 at the secondary headers, checks
  that the rule judges there, and prints whether each rule could alarm in the run at all (#529). ([3313738](https://github.com/jscott3201/open-control-library/commit/331373811f2120eae34208c36ed0d06507ad5196))

- The simulation harness reads each chiller with the loop whose branches hold it, so it replays a
  plant with two chilled water loops. A refusal names only the equipment that is no chiller it reads
  (#531). ([a47103d](https://github.com/jscott3201/open-control-library/commit/a47103d9fe16c2ddb3186024c566f82c2caa37c8))

- The simulation harness finds each EnergyPlus column by its whole header, and refuses a duplicate, a
  value outside a plausible range, a file cut in its last row and a design temperature in °F that is
  labelled `[C]`. No quoted result changes (#531). ([a47103d](https://github.com/jscott3201/open-control-library/commit/a47103d9fe16c2ddb3186024c566f82c2caa37c8))

- The simulation harness works out the equipment of each plant loop once, so a model with hundreds of
  loops takes less than a second and no longer up to a minute. It refuses more than 100,000 branches
  and components (#531). ([a47103d](https://github.com/jscott3201/open-control-library/commit/a47103d9fe16c2ddb3186024c566f82c2caa37c8))

- The simulation harness refuses a plant model that lacks a node name, or holds something else in its
  place, with a short message in place of a traceback (#531). ([a47103d](https://github.com/jscott3201/open-control-library/commit/a47103d9fe16c2ddb3186024c566f82c2caa37c8))

- The simulation harness names each `PlantLoop` with a chiller or a boiler that it does not read. It
  reads chillers of the types `Chiller:Electric:ReformulatedEIR` and `Chiller:Electric:EIR`, and
  heating loops with a name from `HeatSys` or `HW` (#531). ([a47103d](https://github.com/jscott3201/open-control-library/commit/a47103d9fe16c2ddb3186024c566f82c2caa37c8))

- Before the minimum is lowered, `vav-min-flow-reheat` checks air changes and room pressure, the
  lowest measurable airflow, the heating load and the make-up air, not ventilation alone. VAV-0006
  quotes it so. `simultaneous-hc` no longer calls a mode transition NO_EVAL for FCU-0007 (#539). ([81c989c](https://github.com/jscott3201/open-control-library/commit/81c989c2d2f77083f8ab545cb7eb58ae63f6d756))

- VAV-0001 and `vav-min-flow-reheat` no longer give 20% of design airflow as Guideline 36's minimum;
  energy codes have it as an upper limit. `zone-heating-warm-weather` names what to check before a
  minimum is lowered (#542). ([b10add2](https://github.com/jscott3201/open-control-library/commit/b10add2a8d17d7b8ee3f48c9e680a819733b7867))

- `vav-min-flow-reheat` no longer says that a dual-maximum box has very low airflow during heating:
  the airflow starts at the minimum and rises to the heating maximum with more demand (#545). ([b10add2](https://github.com/jscott3201/open-control-library/commit/b10add2a8d17d7b8ee3f48c9e680a819733b7867))

- **HW-0004, HW-0005, PMP-0005:** the cards no longer quote a simulation run with 0 failures, because
  the rule could not alarm in it. AHU-0006 and AHU-0021 say where the 31 failures on each come
  from (#555). ([b2dd045](https://github.com/jscott3201/open-control-library/commit/b2dd045ae51a5d170c2125aa10c700a8c304bccd))

- The book shows the whole text of 28 table rows on 15 fault pages again. A `|` in a value, as in
  `|sat − mat|`, ended the row there, so RTU-0003 said "Maximum" and not what the threshold means.
  The cards were right. A row that does not fit its header now fails the build (#576). ([85aad86](https://github.com/jscott3201/open-control-library/commit/85aad86f6aebb0ff276d49f23e45417be67c24d0))

## [0.4.1] - 2026-12-26

### Release highlights

This release, for engine 0.14.0, corrects 50 rules that alarmed on healthy equipment or stayed quiet
on a fault. From 0.3.1 or older, read the 0.4.0 highlights too.

**Before you load the rules, read the
[host duties](https://github.com/jscott3201/open-control-library/blob/v0.4.1/docs/releases/v0.4.1-host-duties.md).**
Only RTU-0002 has new logic and a new
[content id](https://github.com/jscott3201/open-control-library/blob/v0.4.1/docs/releases/v0.4.1-content-ids.md).
For the other 49 the work lies with the host, which feeds the rules and shows verdicts.

**Move the engine and the library in one step**

Never pair either with an older partner. Only `oce fetch` refuses a wrong pair.

1. Wait for engine 0.14.0, which follows directly. Collect the site values below.
2. Before the new rules start, change the host and its point mappings as the duties page says.
3. Stop the host. Discard saved states and compiled programs.
4. Install engine 0.14.0, fetch every rule again and compile.
5. Replace stored `engine_version` and receipt ids, and the content id of RTU-0002.
6. Add `"provided": []` to `host` in stored `oce/bind/v1` requests, and bind again.
7. Optional: declare the normal time between readings.
8. Enter the site values and start fresh. Apply each card's start-up wait; the four reset
   rules take no reading before the plant has run and settled. Open alarms stay "not judged since"
   until the rule was judged and quiet in one stretch for as long as it needs to alarm. The four
   reset rules count days (duties page).

**What the engine changed**

A moving average counts a reading one frame (round of readings) later, in five rules. The other
138 bundles gave the same output in every test case.

- **AHU-0022:** Alarms start or clear 1 to 3 frames of 30 s later. One alarm starts 7 minutes
  earlier, within the first hour after a start.
- **HW-0011, SYS-0006, VAV-0005, VFD-0004:** 1 frame of 60 s later, in one case each
  2 on VFD-0004, 4 on HW-0011. On HW-0011,
  `yTemperatureUnstable` can stay on where it dropped out before.

**What the corrections changed**

- **RTU-0002:** reads mixed air, not return air, and reports low cooling capacity
  (jscott3201/open-control-library#363).
- **SYS-0003, SYS-0004, SYS-0008, VAV-0001, VAV-0002, AHU-0019, AHU-0035, CHW-0001:** an input or a
  site value has a corrected meaning (jscott3201/open-control-library#364).
- **AHU-0016, AHU-0018, AHU-0025, AHU-0026, AHU-0031, AHU-0034, AHU-0037:** not judged while the unit
  does on purpose what the rule looks for (jscott3201/open-control-library#365,
  jscott3201/open-control-library#446).
- **RTU-0003 to RTU-0006, RTU-0011, HP-0001, HP-0003, ERV-0001, ERV-0002, ERV-0005:** the same, and a
  quiet result that proves nothing is not healthy (jscott3201/open-control-library#366,
  jscott3201/open-control-library#446).
- **CHW-0002, CHW-0003, HW-0006, HW-0008:** not judged where a healthy reset rests
  (jscott3201/open-control-library#460).
- **25 rules (duties page):** run on while their verdict is hidden. **VFD-0001,
  RTU-0002:** start fresh after a suppression (jscott3201/open-control-library#459).
- **All fault rules:** "Restart" on a card means a fresh start
  (jscott3201/open-control-library#392). "Suspend" means NO_EVAL and then a fresh start, unless the
  card says that the rule runs on; never stop feeding and go on with the same state. Restore a
  saved engine state only with everything the host measured itself at that moment. If any is
  missing, or the gap exceeded the rule's limit, start fresh.

**No verdict until the site has entered its own values**

Until then these rules report NO_EVAL ("not judged", never "healthy"), and RTU-0003, HP-0003 and
SYS-0008 give only some verdicts (duties page). Shipped defaults do not count. These 20 rules are
new here; those of 0.4.0 still ask too.

| Rule | Enter for each unit |
|---|---|
| RTU-0002 | Baseline of each stage, measured on this unit from mixed air |
| RTU-0004 | Limit for the minimum damper position; what the economizer and compressor do together |
| RTU-0005 | Design outdoor air fraction; the highest where supply airflow changes |
| RTU-0006 | The same, but the lowest; demand ventilation |
| ERV-0001 | Frost protection; free cooling |
| ERV-0002 | Kind of frost control and its switch-on temperature |
| AHU-0016 | Freeze protection, reheat to dry the air, valve exercise |
| AHU-0025 | The same; economizer in service |
| AHU-0018 | Planned runs after hours, with longest times |
| AHU-0026 | Planned runs that open the damper; tenant overrides |
| AHU-0031 | Pressure reset: lowest setpoint, design trim, minimum fan speed |
| AHU-0034 | Kind of economizer changeover |
| AHU-0037 | The same; whether the minimum damper position moves |
| SYS-0003 | Hours of use, with end date and holidays |
| SYS-0004 | The same; longest planned start and run-on |
| VAV-0001 | Lowest primary airflow for ventilation |
| CHW-0002, HW-0006, HW-0008 | Design limits of the reset; what it follows, with its value: slope and end point of the line, valve position, or ignored requests |
| CHW-0003 | Lowest design pressure; valve position where the reset stops lowering it or a coil withdraws its request; which valve signal the reset or request reads (if the host cannot see it: NO_EVAL) |

Fourteen rules (duties page) need a settling time. Nine give no verdict without it.

**No longer found (more on the cards)**

- An economizer switched off for good (AHU-0025; RTU-0004 in mild weather on some units).
- A damper open while outdoor air is up to 2 °C above return air (AHU-0037).
- A damper shut while demand ventilation runs below design, or a CO2 sensor stuck low (RTU-0006).
- A reset setpoint stuck at its energy-saving end (CHW-0002, CHW-0003, HW-0006, HW-0008). While one
  coil keeps asking for more, also one at the other end or, with a reset by valves, anywhere (the
  same without CHW-0003).
- A missing reset of chilled water by outdoor temperature (CHW-0002: no verdict).

**Known limits**

- No tool checks that a host follows its duties (jscott3201/open-control-library#383).
- AHU-0018, AHU-0026 and RTU-0006 cannot see a wrong equipment schedule.
- Units that cycle quickly are rarely judged (duties page).
- A healthy reset that leaves its energy-saving end can alarm for a short time: in replays up to 1.5%
  of the time shown on CHW-0002, less on HW-0006 and HW-0008 (jscott3201/open-control-library#462).
- An open valve whose request is ignored hides the fault from CHW-0003.
- Auxiliary heat can make HP-0001 alarm on a healthy unit or miss a fault
  (jscott3201/open-control-library#448).
- "Verified" means tested on recorded cases, not in a building.

### Migration notes

- **Do not change engine or library alone:** stop the host, replace both (engine 0.14.0 and this
  release), fetch every bundle again and start fresh. Only `oce fetch` refuses a wrong pair. A host
  that loads graphs itself gets no refusal and the same content id: compare `engine_version` in
  `registry.json` with your engine. No snapshot is carried over; apply each card's start-up wait. Add
  `"provided": []` to `host` in stored `oce/bind/v1` requests (#346). ([8957579](https://github.com/jscott3201/open-control-library/commit/89575790893791eedfe9c9b15651352b5e258610))

- **RTU-0002:** new ID in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json); outputs
  and parameter paths are the same. Map a measured `Mixed_Air_Temperature_Sensor` instead of return
  air. A unit without one is not judged: map neither return air nor a computed value. Measure each
  stage baseline again as mixed minus supply air, because outdoor air shifted the old ones. Below
  1.2 K a stage is now unmapped (`yStageOk` false). An alarm means low cooling capacity, not a
  fouled coil (#363). ([54af169](https://github.com/jscott3201/open-control-library/commit/54af169592b7832ad8a3e0c49d8aee63e15fc2eb))

- **RTU-0002:** report NO_EVAL for a stage until its baseline has been measured on the unit. The
  shipped 8 K and 12 K do not count, but `yStageOk` is true with them, so record it for each stage.
  Report NO_EVAL too at another fan speed than the baseline's, and while reheat or heating runs with
  cooling. For 15 minutes after a start, a change of stage or fan speed, or the end of reheat or
  heating, hide the verdict and keep feeding the rule. If you do nothing, a healthy unit can alarm
  (#363). ([675eabc](https://github.com/jscott3201/open-control-library/commit/675eabcf06874c0fd59fdce92176ee2c54f9a08f))

- **CHW-0001:** compute the load as a percentage, 100 times cooling output over rated tons, and fit
  all four coefficients again. A fraction stays under the 30% load floor and silences the rule.
  Without such a load report NO_EVAL, also with one meter on a common header while a second machine
  runs. Feed the water that leaves the condenser, not the colder water from the tower. If you do
  nothing, a load from motor current keeps hiding a worn chiller (#364). ([2646554](https://github.com/jscott3201/open-control-library/commit/2646554c9eab23d355aaac13e4aaf43bbe8a6a5e))

- **SYS-0003, SYS-0004, SYS-0008:** enter the hours of use, their end date and this year's holidays
  (an empty list if there are none). Without valid hours report NO_EVAL; SYS-0008 still judges
  condition 1, so feed it FALSE. Lights have no input for planned time, so cleaning must be inside
  the hours. A timed tenant override counts as use. If you do nothing, a fan on a 24-hour schedule
  stays silent. All IDs stay; each `graph.oce` has a new hash (#364). ([2646554](https://github.com/jscott3201/open-control-library/commit/2646554c9eab23d355aaac13e4aaf43bbe8a6a5e))

- **SYS-0004:** put an exhaust fan's planned start, purge and run-on in `Demand_Override_Status`,
  and enter a longest time for the planned start and for the run-on. Otherwise a fan that runs 07:00
  to 19:00 for hours of 08:00 to 18:00 alarms at 07:15 and 18:15 every day. Leave out manual holds
  and the controller's general override flag. If you do nothing, a forgotten hold that you feed
  today keeps hiding its fan (#364). ([2646554](https://github.com/jscott3201/open-control-library/commit/2646554c9eab23d355aaac13e4aaf43bbe8a6a5e))

- **AHU-0019, AHU-0035:** count a zone as reheating above a 10% command, over all served zones that
  report, boxes without a reheat coil included. Electric heaters count by their command, staged ones
  while any stage is on. If you do nothing, a count above 5% makes AHU-0019 alarm more easily and
  AHU-0035 less, one above 50% the reverse (#364). ([2646554](https://github.com/jscott3201/open-control-library/commit/2646554c9eab23d355aaac13e4aaf43bbe8a6a5e))

- **VAV-0001, VAV-0002:** set `ventReq.k` to the lowest primary airflow that the zone needs for
  ventilation, in L/s. The box's own minimum setting there silences VAV-0001. Compute
  `Satisfied_Zone_Fraction` over the other occupied zones on the loop. With fewer than three other
  occupied zones report NO_EVAL, or a loop of three alarms. If you do nothing, boxes with a right
  minimum still alarm and a rogue zone among five stays silent (#364). ([2646554](https://github.com/jscott3201/open-control-library/commit/2646554c9eab23d355aaac13e4aaf43bbe8a6a5e))

- **AHU-0016:** enter whether each unit has freeze protection, reheat to dry air and valve exercise,
  and the point or schedule for each. Freeze protection without a point needs a limit, a hold time
  and an outdoor reading (new); one that latches with the fan running needs a point. Without these,
  or with unreadable reheat or exercise, always report NO_EVAL. A missing test log blocks nothing.
  Prove the fan. Unbind units with hot and cold decks. If you do nothing, healthy units keep
  alarming (#365).

- **AHU-0025:** enter the facts of AHU-0016, and whether the unit has an airside economizer in
  service or takes in outdoor air only. Without one of these, report NO_EVAL: below
  `cooling_lockout_temp` for freeze protection and the economizer, always for the others. Raise
  `heating_lockout_temp` on a unit that heats to neutral supply air. If you do nothing, units
  without an economizer keep alarming whenever they cool in cold weather (#365).

- **AHU-0034:** enter whether the unit changes over on dry-bulb temperature or on enthalpy. Unbind
  the rule from one that uses enthalpy, and report NO_EVAL if you do not know. If you do nothing,
  such a unit keeps alarming in dry, warm weather while its damper is open on purpose (#365).

- **AHU-0037:** unbind it unless the unit changes over on the difference of dry-bulb temperatures.
  Report NO_EVAL while that is 2 °C or less, or up to the sum of sensor errors and controller
  deadband if more. If the minimum position moves above the rule's limit, read it from a point or a
  table, or enter the highest design minimum, and report NO_EVAL up to 0.5% above. With none of
  these report NO_EVAL throughout. If you do nothing, demand ventilation keeps alarming (#365, #446).

- **AHU-0026:** enter which runs open the damper on purpose, with the facts and the NO_EVAL rule of
  AHU-0018, and read the end of a tenant override from the override. Report NO_EVAL if you cannot
  tell whether one is active. Limit its length, because an end days from now silences the rule. Keep
  judging plain warm-up and setback: the damper belongs shut. If you do nothing, each purge keeps
  alarming after 15 minutes (#365).

- **AHU-0018:** enter which planned runs each unit has, the longest that each can take, including
  the first start after a weekend or holiday (3 hours on a Guideline 36 sequence), and the point or
  hours that show it. A mode that only says "unoccupied" does not count. Report NO_EVAL if a fact is
  missing; for a run before occupancy without a point, only in that time before it. If you do
  nothing, every early start keeps alarming. A time as long as the night hides a run that does not
  end (#365).

- **AHU-0031:** enter whether the duct pressure setpoint is reset, its lowest value, and the trim
  step and interval that the design intends, never read from the controller. Bind fan speed
  feedback, never the command, and enter its minimum, or a drive in hand is not found at the lowest
  value. If that value is the controller's limit, run AHU-0024 too: it finds a limit left at the old
  setpoint, unless one sample of the day differs by 62 Pa or more (#365, #446).

- **RTU-0004: report NO_EVAL on any unit until you have entered its `min_oa_margin`, also where 25%
  happened to be right.** Take a few points above the unit's lowest minimum. Also enter whether the
  minimum moves, and the point or table for it; whether the economizer stays open while a compressor
  runs; and whether a compressor also heats, defrosts or dries the air, and the points that show it.
  What you leave out is NO_EVAL where it matters. If you do nothing, healthy units keep alarming
  (#366).

- **ERV-0005:** check `minimum_evaluable_flow` on every unit against half of the lowest flow that
  one fan moves alone, and lower it where it is not below that. If the sensors do not allow it,
  expect NO_EVAL for a dead fan at low flow. If you do nothing, a dead fan can read as NO_EVAL
  (#366).

- **ERV-0002: report NO_EVAL on any unit until you have entered the kind of frost control and the
  temperature at which it turns on, also where -10 °C happened to be right.** Enter that temperature
  less the sensor error as `frost_threshold`. Unbind the rule from a control that reads the leaving
  exhaust air or a pressure drop. For a timed defrost, set `alarm_delay` above the longest pause. If
  you do nothing, healthy units keep alarming in the cold (#366).

- **HP-0001 and HP-0003:** report a quiet HP-0001 as NO_EVAL until the run was judged for the
  whole `alarm_delay`. For HP-0003, enter whether the unit has auxiliary heat and read its status.
  In heating, while it runs, for `alarm_delay` after it, or if it cannot be read, report a quiet
  result as NO_EVAL and go on feeding the rule. If you do nothing, both rules read as healthy
  where they cannot see the fault (#366).

- **RTU-0005 and RTU-0006: report NO_EVAL until you have entered the unit's design fraction, also
  where 0.15 was right.** Where supply airflow changes, RTU-0005 takes the highest healthy fraction
  and misses a moderate excess at full flow; RTU-0006 the lowest, and is NO_EVAL if you enter 0.05
  or less. For RTU-0006, enter whether it has demand ventilation, and its present and design minimum
  in one unit or a status that shows it below design. If you do nothing, healthy units keep alarming
  (#366).

- **ERV-0001:** enter whether the unit cuts its recovery, by wheel or bypass, for free cooling or
  for the supply air, from which outdoor temperature on, what it changes over on, and the mode or
  command that shows it, not a rotation proof. Enter the same for frost protection: the flag, or a
  limit and a hold time. Report a quiet result as NO_EVAL until it was judged for 30 minutes without
  a break. With none of these, report NO_EVAL throughout. If you do nothing, free cooling keeps
  alarming (#366).

- **RTU-0003, RTU-0004 and RTU-0011:** bind `comp_status` to all compressors and, for RTU-0003 and
  RTU-0011, `htg_status` to all heat stages. For RTU-0003, enter whether the unit has reheat and
  whether it is a heat pump, and the points that show reheat, mode and defrost. If one is missing,
  report NO_EVAL while a compressor runs. If you do nothing, healthy units with two compressors,
  with reheat or with a heat pump keep alarming (#366).

- **All fault rules:** a host that goes on from a saved engine state restores with it everything
  that it measures itself for the rule (hold times, run clocks, waits and earlier readings), saved
  at the same moment. If any of it is missing, comes from another moment, or the interruption was
  longer than the rule's limit for a gap, the host starts the rule fresh. If you do nothing, a
  healthy unit can alarm after a restart (#392). ([675eabc](https://github.com/jscott3201/open-control-library/commit/675eabcf06874c0fd59fdce92176ee2c54f9a08f))

- **AHU-0031:** expect NO_EVAL in two states of a reset: while the setpoint falls at the design
  rate, and at the lowest value, unless the measured speed shows a fan that does not follow. Compare
  the setpoint only with readings since the last fan start, fresh start of the host or gap. If you
  do nothing, a healthy reset keeps alarming (#365, #446). ([165ba0b](https://github.com/jscott3201/open-control-library/commit/165ba0bbd6417e41d46214bcfbde9b0b978acd24))

- **HW-0004, TOWER-0002:** judge while a boiler or chiller runs and for 30 minutes after the last
  one stops, then report NO_EVAL and start fresh at the next run. The end of a cycle no longer
  starts the rule fresh, except after a run of less than 15 minutes. Enter a longer limit if your
  loop recovers more slowly. If both times would reach 60 minutes, report NO_EVAL. If you do
  nothing, a plant that cycles is never judged (#459). ([675eabc](https://github.com/jscott3201/open-control-library/commit/675eabcf06874c0fd59fdce92176ee2c54f9a08f))

- **RTU-0001, HP-0002, VAV-0003:** keep feeding these rules when a call, a compressor run or the
  deadband mode ends. Start fresh only when the unit was switched off, the controller left heating
  mode, or the air handler stopped. If you do nothing, they can miss their faults for good (#459). ([675eabc](https://github.com/jscott3201/open-control-library/commit/675eabcf06874c0fd59fdce92176ee2c54f9a08f))

- **RTU-0011:** keep feeding this rule the real readings while the compressor is off, and report
  NO_EVAL in that time. The delay starts again with each run, and only a run that is judged for
  longer than the delay clears an alarm. If you stop feeding and go on with the same state, the
  pause counts: 10 minutes on and 10 off alarm after 20 minutes (#459). ([675eabc](https://github.com/jscott3201/open-control-library/commit/675eabcf06874c0fd59fdce92176ee2c54f9a08f))

- **VFD-0001, RTU-0002:** start the rule fresh when a suppression ends: VFD-0001 after VFD-0005 and
  whenever the drive returns to remote automatic control, RTU-0002 after RTU-0003. Meanwhile show
  "suppressed by" and the name of that rule, not "cleared". If you do nothing, readings from the
  suppressed time count into the delay, and a healthy unit can alarm (#459). ([675eabc](https://github.com/jscott3201/open-control-library/commit/675eabcf06874c0fd59fdce92176ee2c54f9a08f))

- **CHW-0001, CHW-0005, CHW-0006, HP-0004, HP-0005, HP-0006, HW-0002, HW-0012, HX-0001, RTU-0003,
  RTU-0008, RTU-0009:** keep feeding these rules while the machine settles after a start or a
  change, and hide only the verdict. **FPB-0004, FPB-0005, PMP-0006, RTU-0007:** the same after a
  change, but a start is a fresh start. Enter the settling time where the card gives none; without
  it the verdict is NO_EVAL. If you start them fresh each time, they can miss their faults for good
  (#459). ([675eabc](https://github.com/jscott3201/open-control-library/commit/675eabcf06874c0fd59fdce92176ee2c54f9a08f))

- **All fault rules:** where a card says "suspend", report NO_EVAL and start the rule fresh
  afterwards, unless the card says that it runs on. If you stop feeding a rule and then go on with
  the same state, the pause counts into the delays, and a healthy unit can alarm (#459). ([675eabc](https://github.com/jscott3201/open-control-library/commit/675eabcf06874c0fd59fdce92176ee2c54f9a08f))

- **All fault rules:** an alarm that was active when the verdict was hidden stays "not judged since"
  until the rule has been judged without an alarm, in one stretch, for as long as it needs from a
  fresh start to an alarm. Cards that count otherwise say so. A person may close it by hand. If you
  do nothing, a fault can look repaired after the first quiet minutes (#459). ([675eabc](https://github.com/jscott3201/open-control-library/commit/675eabcf06874c0fd59fdce92176ee2c54f9a08f))

- **CHW-0002, CHW-0003, HW-0006, HW-0008:** after a fresh start, this update included, feed the
  first reading only when the plant has run and settled. It is the reference for the whole window.
  If you do nothing, a first reading from a stopped plant can make a healthy plant alarm (#459,
  #460). ([675eabc](https://github.com/jscott3201/open-control-library/commit/675eabcf06874c0fd59fdce92176ee2c54f9a08f))

- **CHW-0002, CHW-0003, HW-0006, HW-0008:** feed these rules through each stop with the last settled
  values, and judge only after the days of running that the card asks for. Enter the design limits
  of the reset and what it follows. Until then the verdict is NO_EVAL, and near the limits as the
  card says. On CHW-0003, set `high_valve_threshold` no higher than where the reset stops
  lowering, or where a coil withdraws its request. If you do nothing, a healthy reset can alarm
  (#459, #460). ([675eabc](https://github.com/jscott3201/open-control-library/commit/675eabcf06874c0fd59fdce92176ee2c54f9a08f))

- **CHW-0003:** bind the valve signal that the reset reads, even if that is the command; with a
  reset by requests, the signal that the request is formed from. If the host cannot see it, or does
  not know which one it is, report NO_EVAL. If the design has no reset, the feedback stays
  preferred. If you do nothing, a healthy reset can alarm (#460).

- **CHW-0002, HW-0006, HW-0008:** where the reset moves its setpoint on a line, enter its design
  slope and set the variation tolerance of the second signal to at least `sp_flat_tolerance` divided
  by it, never below the default. Without the slope, report NO_EVAL. That includes chilled water
  reset by the outdoor temperature (CHW-0002). If you do nothing, a healthy reset with a weak slope
  alarms. In mild weather the rule now finds a fault less often, or not at all (#460). ([675eabc](https://github.com/jscott3201/open-control-library/commit/675eabcf06874c0fd59fdce92176ee2c54f9a08f))

### Added

- The economizer-failure playbook has a branch for too much outdoor air, for AHU-0021, AHU-0030,
  AHU-0034 and AHU-0037. It starts with the damper command: above minimum the fix is at a desk, at
  minimum it is on site. It says which causes these rules cannot show (#365).

- **Rule behaviour:** RTU-0004 takes the highest design minimum as an optional value. In warm
  weather a command over the margin and over 0.5% above this value alarms, also if the minimum is
  raised at source, held high by a stuck CO2 sensor, or unknown. A higher published one is a finding
  (#366, #446).

- Add a [design note](https://github.com/jscott3201/open-control-library/blob/development/docs/design/results-from-public-fault-datasets.md)
  for the record of a result from a public fault dataset, with one measured example: AHU-0014 alarmed on four of five
  days called unfaulted (#385). ([90b826f](https://github.com/jscott3201/open-control-library/commit/90b826f302fedfb439dbb01f5b53783182a748a7))

- Add the case and label files of the fault rule lab: two schemas, a strict reader in `tools/fault_lab/`
  that refuses a wrong file by error name and field, the view of what is known at a given time, and six
  worked cases (#395). ([4c82a4e](https://github.com/jscott3201/open-control-library/commit/4c82a4ed2940a98cb5a4ebf79658390ca83e40cb))

- The missing-reset playbook first checks for AHU-0031 that the fan follows its setpoint. A drive in
  hand, a bypass or a loop in manual raises the alarm too, and a lower setpoint does not help. It
  also treats a lower limit left at the old setpoint as a fault, not as a working reset (#446). ([165ba0b](https://github.com/jscott3201/open-control-library/commit/165ba0bbd6417e41d46214bcfbde9b0b978acd24))

- **Rule behaviour:** For AHU-0037 a site may enter the highest damper minimum the design needs,
  from balancing records at lowest fan speed. A command over the rule's line and over 0.5% above
  this value alarms. Not for a damper that holds a measured airflow. Else a raised minimum stays
  hidden (#446). ([165ba0b](https://github.com/jscott3201/open-control-library/commit/165ba0bbd6417e41d46214bcfbde9b0b978acd24))

### Changed

- **Rule behaviour:** HW-0011's `yTemperatureUnstable` can now stay true through a steady swing that
  made it drop out for single frames before. In one test case 0.13.0 dropped it for one 60 s frame
  every 8 minutes (#346). ([8957579](https://github.com/jscott3201/open-control-library/commit/89575790893791eedfe9c9b15651352b5e258610))

- **Engine pin:** Advance `ENGINE_PIN` to `e0f3815f` (0.14.0). Every bundle is emitted, verified and
  stamped again. The engine step moves no `verified.content_id`. It changes results of the five
  rules with a moving average: AHU-0022, HW-0011, SYS-0006, VAV-0005 and VFD-0004 (#346). ([8957579](https://github.com/jscott3201/open-control-library/commit/89575790893791eedfe9c9b15651352b5e258610))

- **Rule behaviour:** On engine 0.14.0 a reading counts in a moving average from the next frame on.
  AHU-0022, HW-0011, VAV-0005 and VFD-0004 can start or end an alarm a few frames earlier or later.
  No expected result changed (#346, #276). ([8957579](https://github.com/jscott3201/open-control-library/commit/89575790893791eedfe9c9b15651352b5e258610))

- The pinned engine now reads the `provided` table of a binding request and decides all 42 controls
  as they were written. All 165 requests are pinned again; every answer is the same (#346). ([8957579](https://github.com/jscott3201/open-control-library/commit/89575790893791eedfe9c9b15651352b5e258610))

- **Breaking (format):** Every receipt now records a second run of each scenario in Checked
  execution, which refuses a division by zero. Its receipt id and `engine_version` move. Engine
  0.13.0 cannot read it, and 0.14.0 refuses an older one (#346). ([8957579](https://github.com/jscott3201/open-control-library/commit/89575790893791eedfe9c9b15651352b5e258610))

- **Rule behaviour:** On engine 0.14.0 SYS-0006 can report, and clear, one 60 s frame later than
  before. Five scenarios state the new frame, computed from the continuous signal and not from the
  engine. The graph is unchanged (#346). ([8957579](https://github.com/jscott3201/open-control-library/commit/89575790893791eedfe9c9b15651352b5e258610))

- **Rule behaviour:** Right after a start AHU-0022's raw `yFault` can come much earlier or later
  than on 0.13.0: 7 minutes earlier in one test case, up to 20 earlier or 14 later in replays. All
  of it lies in the 62 minutes without a verdict (#346). ([8957579](https://github.com/jscott3201/open-control-library/commit/89575790893791eedfe9c9b15651352b5e258610))

- Re-pin the binding evidence of the 11 rooftop rules and HP-0001. One answer changes: RTU-0002 now needs
  mixed air, whose mapping is provisional, instead of return air, whose mapping is confirmed. The
  other 164 answers are unchanged (#363). ([54af169](https://github.com/jscott3201/open-control-library/commit/54af169592b7832ad8a3e0c49d8aee63e15fc2eb))

- **Breaking (identity):** RTU-0002 reports low cooling capacity, not a fouled coil. It reads mixed air
  instead of return air, so a healthy unit no longer alarms in hot weather and a weak one no longer
  hides in cool weather. A stage counts as mapped from a baseline of 1.2 K, not any above 0 (#363). ([54af169](https://github.com/jscott3201/open-control-library/commit/54af169592b7832ad8a3e0c49d8aee63e15fc2eb))

- Re-pin the binding evidence of the ahu, rtu, sys, vav and chw rules, because the text of their
  dictionaries and of ten cards changed. Three of the 165 answers move, for SYS-0003, SYS-0004 and
  SYS-0008: they copy the corrected derivation. No decision changes (#364). ([2646554](https://github.com/jscott3201/open-control-library/commit/2646554c9eab23d355aaac13e4aaf43bbe8a6a5e))

- **Rule behaviour:** SYS-0003, SYS-0004 and SYS-0008 read `Occupied_Mode_Status` as the hours when
  the space is meant to be in use, which the site enters, not the schedule that drives the fan or the
  lights. A fan or lights left on a 24-hour schedule can now alarm (#364). ([2646554](https://github.com/jscott3201/open-control-library/commit/2646554c9eab23d355aaac13e4aaf43bbe8a6a5e))

- **Dictionary:** The input record of `Occupied_Mode_Status` in the graphs of SYS-0003, SYS-0004 and
  SYS-0008 no longer names `Occupancy_Command`, the schedule that drives the equipment. Content IDs
  and verdicts stay; the hashes of the three graph files change (#364). ([2646554](https://github.com/jscott3201/open-control-library/commit/2646554c9eab23d355aaac13e4aaf43bbe8a6a5e))

- **Rule behaviour:** CHW-0001 needs the chiller load from cooling output (tons over rated tons), not
  from motor current, which rises with the fault and hides it. Its condenser water temperature is
  described as the water leaving the condenser (#364). ([2646554](https://github.com/jscott3201/open-control-library/commit/2646554c9eab23d355aaac13e4aaf43bbe8a6a5e))

- **Rule behaviour:** SYS-0004 reads `Demand_Override_Status` as every legitimate hold on the fan:
  demand, purge, planned start and run-on, the last two with a longest time that the site enters. A
  manual hold in the controller does not belong in it (#364). ([2646554](https://github.com/jscott3201/open-control-library/commit/2646554c9eab23d355aaac13e4aaf43bbe8a6a5e))

- **Rule behaviour:** VAV-0001 reads `ventilation_requirement` as the lowest primary airflow a zone
  needs for ventilation, not its outdoor air. By the simplified procedure of ASHRAE 62.1 that is 1.5
  times as much, so a box set just above it no longer alarms (#364). ([2646554](https://github.com/jscott3201/open-control-library/commit/2646554c9eab23d355aaac13e4aaf43bbe8a6a5e))

- **Rule behaviour:** AHU-0019 and AHU-0035 count a zone as reheating above a 10% valve command, a
  number now fixed in `Zone_Reheat_Fraction`. The dictionary said about 5%, the cards 10% and two
  playbooks 50% (#364). ([2646554](https://github.com/jscott3201/open-control-library/commit/2646554c9eab23d355aaac13e4aaf43bbe8a6a5e))

- **Rule behaviour:** VAV-0002 reads `Satisfied_Zone_Fraction` as the share of the other zones in
  the occupied mode, with the judged zone in neither count. It can now alarm in a loop of four or
  five zones, where the share of all zones cannot pass its 0.8 threshold (#364). ([2646554](https://github.com/jscott3201/open-control-library/commit/2646554c9eab23d355aaac13e4aaf43bbe8a6a5e))

- **Dictionary:** The two `Occupancy_Command` rows and the cards of AHU-0018 and AHU-0026 say that this
  input is the schedule itself, so the rules that read it, RTU-0006 included, cannot see that the
  schedule is wrong (#364). ([2646554](https://github.com/jscott3201/open-control-library/commit/2646554c9eab23d355aaac13e4aaf43bbe8a6a5e))

- Re-pin the binding evidence of the 17 air handler rules whose cards changed. All 165 answers are
  the same (#365, #446).

- **Rule behaviour:** Judge AHU-0016 only while the supply fan is proven running. Occupied mode
  alone was enough before, so a freeze protection that stops the fan and opens both valves alarmed
  after 15 minutes. Two valves open with the fan off are no longer found (#365).

- **Rule behaviour:** AHU-0034 also judges a unit that changes over at a fixed outdoor temperature,
  but misses an open damper between that limit and 6 °C above return air. An alarm there means that
  the limit is over 6 °C above return air at that moment, or that the damper does not follow it
  (#365). ([675eabc](https://github.com/jscott3201/open-control-library/commit/675eabcf06874c0fd59fdce92176ee2c54f9a08f))

- **Rule behaviour:** Not found while a failed humidity sensor holds a drying mode on: AHU-0016 and
  AHU-0025. While freeze protection stays on with the fan running: AHU-0016 and the cooling half of
  AHU-0025. While an outdoor sensor has failed low and freeze protection cannot be read: AHU-0016
  (#365).

- **Rule behaviour:** Report NO_EVAL for AHU-0016 and AHU-0025 during valve exercise, logged tests
  and cooling with reheat to dry the air, and during freeze protection for AHU-0016 and only the
  cooling half of AHU-0025. Reheat raised them on healthy units after 15 and 30 minutes (#365).

- **Rule behaviour:** AHU-0025 judges its cooling half only on a unit with an airside economizer in
  service or with outdoor air only. Without one, a core zone cooled at 5 °C outdoors alarmed after
  30 minutes. An economizer switched off and never put back is no longer found (#365).

- **Rule behaviour:** Bind AHU-0037 only to a unit that changes over on the difference of dry-bulb
  temperatures, and AHU-0034 only to a dry-bulb changeover. A healthy enthalpy changeover raised
  both after 30 minutes in dry air at 31 °C, against 23 °C return air (#365).

- **Rule behaviour:** Where freeze protection cannot be read, AHU-0016 and the cooling half of
  AHU-0025 report NO_EVAL at or below an outdoor limit that the site enters, and for a hold time
  after it. In milder weather they are judged. The heating half of AHU-0025 is judged throughout
  (#365).

- **Rule behaviour:** After a host restart or a gap in the outdoor readings, the hold time of
  AHU-0016 and AHU-0025 for freeze protection that cannot be read starts again. A gap under 15
  minutes after a reading at least 3 °C above the limit changes nothing (#365).

- **Rule behaviour:** A planned run of AHU-0018 goes on until the fan is proven off for 5 minutes,
  one of AHU-0026 until the damper is shut as long, and both end when occupancy begins. A flag that
  drops or one false status does not restart the longest time, so a fan on all night is found
  (#365).

- **Rule behaviour:** Report NO_EVAL for AHU-0037 while the damper is at its active minimum, where
  that moves above the rule's limit. A minimum of 45% alarmed in 32 °C weather. A published minimum
  that is itself too high is found only if the site enters its highest design minimum (#365, #446).

- **Rule behaviour:** Report NO_EVAL for AHU-0037 while outdoor and return air are at most 2 °C
  apart, or the site's larger margin. A damper open 0.5 K inside the changeover alarmed after 30
  minutes. A changeover limit or controller sensor wrong by up to that is no longer found (#365,
  #446).

- **Rule behaviour:** Report NO_EVAL for AHU-0026 during a warm-up purge, a pre-occupancy flush, a
  night purge and economizer cooling, each up to its longest time, and during a timed tenant
  override. Do not bind it to a unit without a return-air path (#365).

- **Rule behaviour:** Report NO_EVAL for AHU-0018 during warm-up, cool-down, setback or setup and
  purge, up to a longest time that the site enters. A warm-up two hours before occupancy alarmed
  after 15 minutes. A run that goes on too long is still found, 45 minutes after that time (#365).

- **Rule behaviour:** A warm-up or purge before occupancy that cannot be read makes AHU-0018 and
  AHU-0026 NO_EVAL only for its longest time before the next occupied period. A fault that starts in
  that window is not found. A setback or night purge that cannot be read is NO_EVAL throughout
  (#365).

- **Rule behaviour:** Report NO_EVAL for AHU-0031 at the lowest setpoint of a reset, where it
  alarmed after 30 minutes at low load. A fan that keeps the pressure high there, such as a drive in
  hand, is still judged if its speed feedback shows it above minimum speed (#365, #446).

- **Rule behaviour:** `comp_status` of RTU-0003, RTU-0004 and RTU-0011 means any compressor of the
  unit, and `htg_status` of RTU-0003 and RTU-0011 any heat stage. With one of two compressors bound,
  RTU-0003 alarmed on a healthy unit after 30 minutes. It does not find one dead compressor of two
  (#366).

- **Rule behaviour:** A quiet HP-0003 in heating is NO_EVAL, not healthy, while auxiliary heat
  runs, for 15 minutes after it, and where it cannot be read. Supply air lifted to 30 °C hid a
  valve stuck in cooling. An alarm stays an alarm, and cooling is judged as before (#366).

- Re-pin the binding evidence of the 17 rules whose cards changed. All 165 answers are the same
  (#366, #392).

- **Rule behaviour:** In mild weather, RTU-0004 is NO_EVAL while a compressor heats, defrosts or
  dries the air, or where that cannot be read. A healthy heat pump at 5 °C alarmed after 30
  minutes. With a drying status stuck on, an economizer switched off is not found (#366).

- **Rule behaviour:** Judge RTU-0004 only with the unit's own `min_oa_margin`; a healthy unit with
  a 30% minimum alarmed after 30 minutes. Where the minimum moves, it is NO_EVAL at the present
  minimum. In mild weather, an economizer switched off is not found there (#366).

- **Rule behaviour:** RTU-0006 is NO_EVAL while demand ventilation runs below the design minimum,
  and throughout where the host cannot tell. A status that says only enabled does not count. A
  damper shut during that time, or a CO2 sensor stuck low, is no longer found (#366).

- **Rule behaviour:** RTU-0005 and RTU-0006 are NO_EVAL until the site has entered the unit's own
  design outdoor air fraction. With the default 0.15, healthy units designed for 0.35 raised
  RTU-0005 and for 0.08 RTU-0006, each after 30 minutes (#366).

- **Rule behaviour:** In mild weather, judge RTU-0004 only on a unit whose economizer stays open
  while a compressor runs. One that closes the damper by design alarmed after 30 minutes. On such
  a unit, an economizer switched off is no longer found (#366).

- **Rule behaviour:** Set the flow floor of ERV-0005 below half of the lowest flow that one fan
  moves alone. A dead fan halves the mean, so at 2000 L/s a floor of 1000 L/s hides it. Half of
  the design flow is too high on a unit that turns down (#366).

- **Rule behaviour:** ERV-0001 is NO_EVAL while the unit cuts its recovery for free cooling or for
  the supply air, by wheel or bypass, in weather that allows it. Both alarmed on healthy units after
  30 minutes. A dead wheel is not found then if the mode is left on or cannot be read (#366).

- **Rule behaviour:** Where frost protection cannot be read, ERV-0001 is NO_EVAL at or below an
  outdoor limit that the site enters and for a hold time after it, and throughout without them. In
  milder weather it is judged (#366).

- **Rule behaviour:** A quiet ERV-0001 is NO_EVAL, not healthy, until it was judged for 30 minutes
  without a break. Where a frost control comes on more often than that, or its status is stuck on,
  a dead wheel is not found; it used to read healthy (#366).

- **Rule behaviour:** In each run, a quiet HP-0001 is NO_EVAL, not healthy, until the run was
  judged for the whole 60 minutes, which takes a run of more than 75. A unit that cycles or
  defrosts more often never gets a verdict, however low its COP (#366).

- **Rule behaviour:** RTU-0003 is NO_EVAL while a compressor runs during reheat, or while a heat
  pump heats or defrosts. Both alarmed on healthy units after 30 minutes. With a reheat or defrost
  status stuck on, a wrong sensor is found only while no compressor runs (#366).

- **Rule behaviour:** Bind ERV-0002 only to a frost control that turns on at an outdoor
  temperature and stays on, or to a timed defrost with a longer `alarm_delay`. A healthy defrost
  of 5 minutes in every 30 alarmed after 10 minutes. NO_EVAL until the kind of control is known
  (#366).

- **Rule behaviour:** On every fault card, a restart means a fresh start, and every delay runs in
  full again. A host that restores the saved state without a missed frame may go on from where it
  was. `SCHEMA.md` gives the conditions, and five cards no longer say otherwise (#392).

- **Rule behaviour:** Report NO_EVAL for AHU-0031 while its setpoint falls at half of the design
  trim or faster. A healthy fall from 450 to 125 Pa alarmed after 30 minutes. Enter the trim step
  and interval that the design intends, or a trim that is too small is not found (#446). ([165ba0b](https://github.com/jscott3201/open-control-library/commit/165ba0bbd6417e41d46214bcfbde9b0b978acd24))

- Re-pin the binding evidence of the 37 rules whose cards changed. All 165 answers are the same
  (#346, #459, #460). ([675eabc](https://github.com/jscott3201/open-control-library/commit/675eabcf06874c0fd59fdce92176ee2c54f9a08f))

- **Rule behaviour:** CHW-0002, CHW-0003, HW-0006 and HW-0008 are not judged where a healthy reset
  rests. No longer found: a setpoint stuck at the energy-saving end and, while a coil or zone asks
  for more all the time, one at the other end or, with a reset by valves, anywhere (#460). ([675eabc](https://github.com/jscott3201/open-control-library/commit/675eabcf06874c0fd59fdce92176ee2c54f9a08f))

### Removed

- Remove the gate's own Checked replay of all scenarios. `oce verify` of engine 0.14.0 runs each
  scenario in Checked execution itself, and finds the division by zero that the tool was tested
  with (#346). ([8957579](https://github.com/jscott3201/open-control-library/commit/89575790893791eedfe9c9b15651352b5e258610))

### Fixed

- The cards of RTU-0001, RTU-0009 and HP-0001 and the rooftop playbook no longer send a fouled coil
  or a loaded filter to RTU-0002, which cannot see them: low airflow raises the drop it watches.
  RTU-0003 still suppresses it, now because it reads both of its sensors (#363). ([54af169](https://github.com/jscott3201/open-control-library/commit/54af169592b7832ad8a3e0c49d8aee63e15fc2eb))

- A stuck valve or damper does not raise AHU-0016, AHU-0017 or AHU-0025, which read commands. The
  cards and the stuck-actuator playbook name the rules that see it: AHU-0014 and AHU-0015 while the
  other coil is idle, AHU-0021, AHU-0030 while heating, and AHU-0010 for a damper stuck shut (#365).

- The card of AHU-0034 sends a damper stuck open to AHU-0020, AHU-0021 and, while the unit heats,
  AHU-0030, not to AHU-0028. The energy estimate of AHU-0037 counts from the minimum position in
  force, not from a fixed one (#365).

- The cards of AHU-0009, AHU-0011 and AHU-0037 say what an outdoor sensor error does. On a sensor
  shared with the controller it hides the fault, on separate ones it shows it, and an error in the
  rule's own sensor can make a false alarm (#365).

- The cards of AHU-0002 and AHU-0028 no longer blame unmixed or stratified air. Each part of it
  still lies between outdoor and return air, so it cannot raise these alarms. They point to the
  sensors (#365).

- Three cards say where a rule is silent. AHU-0030 with a mixed air sensor 3 °C low alarms from
  about 19% outdoor air, not 15%. AHU-0038 cannot alarm at a baseline of 90% or more. AHU-0019 never
  alarms at a setpoint fixed at 12.8 or 13 °C, but AHU-0023 does (#365).

- The card of RTU-0009 says that a blocked condenser lowers subcooling, so it can hide an
  overcharge. Its card and that of HP-0005 say that the undercharge and overcharge rules cannot
  alarm together on one circuit. The compressor playbook agrees (#366).

- The card of RTU-0004 no longer blames a stuck damper, which the rule cannot see because it reads
  the command. The card of RTU-0003 no longer blames a heater without heat, and a compressor
  without refrigerant only where fan heat exceeds 1 K; RTU-0011 sees both (#366).

- The vector `heating_inconsistent` of RTU-0003 is described as a sensor fault, not as a burner
  without heat. The `spec_id` of the rule changes with the text. Its graph, content id, inputs and
  expectations stay the same (#366).

- The card of HP-0002 says that a defrost alarms on its length alone only after 45 unbroken
  minutes, not 15. One of 40 minutes is silent, and a status that drops for one frame starts the
  time again (#366).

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

[Unreleased]: https://github.com/jscott3201/open-control-library/compare/v0.5.0...HEAD
[0.5.0]: https://github.com/jscott3201/open-control-library/compare/v0.4.1...v0.5.0
[0.4.1]: https://github.com/jscott3201/open-control-library/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/jscott3201/open-control-library/compare/v0.3.1...v0.4.0
[0.3.1]: https://github.com/jscott3201/open-control-library/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/jscott3201/open-control-library/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/jscott3201/open-control-library/releases/tag/v0.2.0
[0.1.0]: https://github.com/jscott3201/open-control-library/releases/tag/v0.1.0

# simharness — EnergyPlus → vectors.json FPR harness

Replays a building's simulated week through the library's rules and counts
false positives. The building runs under its own schedule-based baseline
control (no RL, no external controller); the gate-built `oce verify` runs
generated `oce/vectors/v1` scenarios whose only
expectation is `yFault == false` inside host-gated windows. Every FAIL is a
false positive to explain: a rule-robustness finding, a mapping-proxy
artifact, or a fault genuinely present in the model.

## Usage

```
export ENERGYPLUS_PATH=/path/to/EnergyPlus-25.1.0   # native install
python3 tools/simharness/harness.py run --building <dir> [--step-s 300]
```

`<dir>` holds `building.epjson` + a `*.epw` (the Building2Building dataset's
per-building layout; DOE prototype IDFs convert via `ConvertInputFormat`).
The harness patches the run period (default one July week) and
`Output:Variable` requests, runs EnergyPlus, extracts per-air-loop point
series, emits one replay dir per (rule × loop), and prints a per-rule
clean/FP table.

The harness selects exactly one `RunPeriod`, writes the requested EnergyPlus
`Timestep`, and validates the CSV's first timestamp, last timestamp, sample
count, and every interval against `--begin`, `--end`, and `--step-s` before
replay. A source without a `RunPeriod` receives one. The harness fails on
environment/date resets, cadence mismatch, a different requested period, or a
failed verifier—including `--reuse` against an older CSV. This is load-bearing
for timer rules: neither a July CSV relabeled as January nor the source model's
four timesteps/hour (900 s) relabeled as a 300 s replay is valid evidence. Use
60 s for TOWER-0005's 600 s persistence; 300 s remains the default for legacy
sweeps.

An output that holds more than one period is refused, and the message names each period by
its first and last row. EnergyPlus runs a design day as a period of its own when the
`SimulationControl` of the model asks for the sizing periods. Two periods with no day between
them read as one, and are refused because the output is longer than the requested period.

### What the harness reads

A column of the EnergyPlus output is found by its whole header,
`<name>:<variable> [<unit>](TimeStep)`, in upper or lower case. A model can ask for
the same variable at another frequency, and that column is not taken for it. A column
that is missing or there twice is refused.

Each variable has a range of values that a building or a plant can have (`VARIABLES` in
`harness.py`), such as -60 to 150 °C for water and air and -1 W to 1 GW for a heat rate, where
a rounding can be just below 0. A value outside it, or one that is no finite number in plain
digits, is refused with its row. So is a file that ends inside its last row, because what is left of a
number is a number too, a line above 16 million characters, an output above 1 GiB and a
model above 64 MiB.

Each generated directory holds the emitted subject and one scenario. The harness runs
`target/gate/oce-tools/bin/oce` built by the gate at `ENGINE_PIN`, records each receipt
or refusal in `verify.log`, and prints which rules it did not replay.

### Exit codes

A run can have more than one of these. The first that holds, in the order of the table, is
the exit code.

| Code | Meaning |
| --- | --- |
| 2 | An error: a wrong argument, a missing file, no `ENERGYPLUS_PATH`, an EnergyPlus that fails or leaves no CSV, a replay that the engine refuses or that has no data, no window to judge and nothing refused or unread, or a fault of the harness itself, such as a missing Python module. |
| 1 | A replayed rule has an alarm that counts: a false positive, or in air loop mode a detection with `--bias` or `--faultmodel`. |
| 3 | The harness refused a loop, or the whole model or output, or it left a loop with a chiller or a boiler unread that the caller did not name, and no rule that it did replay has an alarm that counts. The last lines name the rules that were not replayed, or the last line gives the reason for the whole. |
| 0 | The harness refused nothing and left no such loop unread, and no rule that it replayed has an alarm that counts. |

An alarm that does not count is one of CHW-0004 at the primary loop of a decoupled plant, which
is replayed to show a wrong binding ([below](#the-design-delta-t-and-where-a-delta-t-rule-is-read)).
It is printed with `(not counted)`.

So 1 does not say that all was replayed: read the report at the end. Three more kinds of rules
are in that report and do not change the exit code as long as another rule was replayed: rules
that the harness leaves out by design, rules whose operating state does not occur in the period,
and the rules of a loop that the caller leaves out ([below](#a-loop-that-is-not-read)). So 0 does
not say that every rule was replayed at every loop.

## Point mapping (packaged VAV)

Per air loop, derived from the epJSON topology (see `harness.py` docstring
for the exact node→point table). Two mappings are **proxies** and any
conclusion drawn from them carries that caveat: `Valve_Position_Command__Cooling_Valve` ← DX cooling
runtime fraction × 100 (packaged units have no CHW valve), and
`Damper_Position_Command__Outside_Damper` ← realized OA flow fraction × 100 (not the damper command
signal).

## Host gating

The graphs compute fault-given-valid-data; NO_EVAL gating is the host's
job, so the harness implements it as expect-window construction:

- **Fan gate**: windows only inside contiguous fan-on intervals
  (fan power > 50 W), with a 3600 s lead margin so delay state accumulated
  while ungated clears — a real host suspends evaluation entirely.
- **Operating-state gate**: each card's `operating_states` frontmatter is
  parsed into a set of operating states (`parse_operating_states`); a card
  that it cannot parse ends the run and needs an entry in `OS_OVERRIDE`.
  Per-tick OS is derived APAR-style from actuator signatures: the burner
  heating rate, the DX runtime fraction and the E+ economizer status.
  Heating and DX cooling each count at a tick when they were on for more
  than half of the samples of the 30 min up to it, so that the cycling of a
  compressor does not change the state. Windows intersect the rule's set with
  an 1800 s lead after each state entry. Vent-only operation (no heating, no
  cooling, no economizing) maps to no OS and is never evaluated.

Ungated replay is meaningless: the first run without OS gating produced
wall-to-wall "false positives" from OS#2-scoped rules correctly detecting
mechanical cooling at night — the gating is part of the deployment
contract, not a fudge.

## Fleet results (sweep v3, 2026-08-18)

**B2B OfficeMedium × 8 ASHRAE climate zones (1–8), one July + one January
week, 3 VAV loops each — 787 host-gated scenario-replays. 17 of 20
auto-eligible AHU rules fully clean.** Recorded on each swept card as a
`validation:` frontmatter block (SCHEMA.md contract). Remaining failures
are two explained findings, not noise:

1. **AHU-0006/AHU-0021 (31 events each, winter-dominant, all buildings)** —
   DCV-driven excess outdoor air: `Controller:MechanicalVentilation` holds
   ventilation flow while VAV turndown shrinks total flow, so OA fraction
   legitimately exceeds any fixed minimum (~86% observed at −7.8 °C OAT —
   freeze-stat territory in a real building). Conclusion: OA-fraction
   rules need a DCV-aware host precondition.
2. **AHU-0033 (8 events, winter only)** — the fleet publishes one
   constant cooling-oriented SAT setpoint, so heating-season tracking
   error is real per the rule's letter while the setpoint no longer means
   the active mode's target. Per-mode setpoint binding is a deployment
   requirement.

Sweep-methodology lessons baked into the harness: a state counts when it held
for most of the smoothing window, because one short compressor run would
otherwise change the state of half an hour; heating takes outright precedence
in OS derivation; and the operating states of a rule come from its card,
because a list kept by hand was incomplete and produced two spurious FP
clusters.

The B2B baseline also runs its fans 24/7 (no setback) — an after-hours
fault by construction; excluded from FPR claims, useful as a
known-positive. Reset-family rules are likewise excluded (constant-setpoint
baselines read "reset absent" by construction).

## TPR: sensor-bias campaigns (`--bias point=delta`, `--reuse`)

Both this option and `--faultmodel` apply to `--mode airloop` only; another mode refuses them
with exit code 2.

Injects a bias into the replayed inputs of an already-simulated healthy run
(the faulted-sensor-as-seen-by-FDD case; zero EnergyPlus time). FAILs are
DETECTIONS; attribution requires differencing against the healthy baseline
(rules that fail on the healthy run — the DCV pair — are confounded and
excluded). First campaign, +/-3 degC OAT bias (OfficeMedium-4004, July):
the envelope family and the direction-appropriate economizer rule catch the
bias in both directions — +3: AHU-0028 (3/3), 002 (3/3), 068 (3/3,
~2.3 h); -3: 051 (3/3, ~40 min), 003 (2/3), 062 (2/3) — while a dozen
non-OAT rules stay correctly silent. Empirical demonstration of the CLU-09
biased-OAT cascade; recorded as `simulation_tpr` validation blocks
(failures = missed detections). AHU-0017 and AHU-0034 ran with their earlier
graphs in this campaign; see the note at the end of the FaultModel section.

## Tower groundwork (condenser-loop stats)

Plant mode also maps the condenser loop (tower-leaving/entering water
temperatures, per-tower fan power, EnergyPlus's native outdoor wet-bulb)
and emits `tower_stats.json` per run: approach (= leaving − wet-bulb) and
range percentiles over tower-on ticks. Four-climate OfficeLarge result —
healthy-operation approach p50/p95 by run: Miami Jul 1.6/2.3, Atlanta Jul
2.5/3.2, Tucson Jul 4.6/7.7, Buffalo Jul 4.8/8.5, Miami Jan 3.6/6.9,
Tucson Jan 11.5/13.3 °C. **Design consequence for the future TOWER
family: a fixed approach-high threshold is indefensible** — variable-speed
fans legitimately let approach ride high at part load — so the rule form
must gate on fan at/near full speed (approach high DESPITE maximum fan =
capability degradation: fouling, scale, airflow blockage). At design-like
conditions (Miami July, fans loaded) healthy p95 is ~2.3 °C, so a
fan-gated threshold of roughly 2× design approach is the starting band;
per-site commissioning still required.

## TPR: physics-level FaultModel campaigns (`--faultmodel kind=delta`)

Patches EnergyPlus `FaultModel:*` objects into the epJSON before
simulation, so the CONTROLLER acts on the faulted sensor while FDD replays
true node values — the complement of the `--bias` campaign (where FDD's
own input lies). First campaign, OAT sensor offset +/-4 degC on all OA
controllers (OfficeMedium-4004, July): +4 (economizer locks out early) is
caught by AHU-0017 (3/3 loops); -4 (economizes past true changeover) by
AHU-0034 (3/3, one loop in ~5 min); each direction's mirror rule and the
entire envelope family stay correctly silent, since every replayed sensor
is physically consistent. Where FDD and the controller share a sensor,
real deployments see BOTH signatures — the input-bias envelope detections
and the behavioral detections — which is what the cluster grouping is for.

Both campaigns ran AHU-0017 and AHU-0034 before they judged only above
`delta_min` (6.0 °C between outdoor and return air,
[#323](https://github.com/jscott3201/open-control-library/issues/323)). The gate
can only remove alarms, so their healthy-run results stand. Their detections do
not carry over: the campaigns have to run again on the present graphs.

## Plant mode (DOE prototypes)

`--mode plant` maps CHW/HW plant loops instead of air loops: loop
supply/return node temperatures and setpoints from `PlantLoop`, the cooling
output of the chilled water loop in percent of its design load (next section),
boiler part-load ratios for firing status, same-loop pump mass flow for
`Pump_On_Off_Status__Hot_Water_Pump`, and `Motor_Speed_Sensor__Hot_Water_Pump` as a pump mass-flow fraction
(affinity-law proxy). Boiler and pump fleet membership is traversed from each
`PlantLoop` supply-side `BranchList`; name matching is not accepted because it
can silently include equipment on another loop. DOE prototype IDFs enter via the E+ transition chain
(`PreProcess/IDFVersionUpdater`, e.g. 22.1 → 25.1 in six steps) +
`ConvertInputFormat`. Rules replay per family with rule-specific gates
(`PLANT_GATE`: CHW-0004 needs a loop load above 40%; boiler rules need both a
firing-status proxy and same-loop circulation; HW-0010 additionally splits
windows on active-setpoint changes and applies an 1800 s settling margin;
unnecessary-operation rules replay ungated — gating on the
equipment they accuse would mask them). An ungated rule is asserted from the
end of the 3600 s lead margin to the last sample; a run that ends inside that
margin is refused with the reason, because its window would hold no tick and
the verifier refuses a window that compares nothing. `PLANT_EXCLUDE` names the
baseline-fitted, reset-class, and by-construction rules with reasons.

Historical multi-climate plant outputs made before the cadence/timeline guard
remain useful exploratory statistics but are no longer card validation claims.
The validation blocks of 2026-08-20 use a rerun of the Denver OfficeLarge model at a
real 60 s cadence and one RunPeriod: HW-0003/HW-0005 are clean in
their actual gated windows. CHW-0004 and HW-0004 were run again on 2026-12-29 as the next
two sections say. CHW-0004 is clean in July, and January has no window above the floor.
HW-0004 has no alarm in January, but it could not alarm there; July has no boiler-active
window.

### Which rules a refused loop leaves out

The harness accepts or refuses each loop of the plant on its own. A rule is replayed when
every loop that it reads is accepted.

| What is refused | The rules that are not replayed |
| --- | --- |
| a chilled water loop: its nodes, chillers and sizing results | every chilled water rule |
| the loop of its coils: the secondary headers of a decoupled plant | CHW-0004 |
| a heating loop: its nodes, boilers, pump flows and sizing results | every hot water rule |
| the pumps of a heating loop | PMP-0004 and PMP-0005 |
| the condenser loop, with its towers | TOWER-0005 |

A chiller belongs to the loop whose supply branches hold it. A loop is a chilled water loop when
it holds a chiller of one of the two types that the harness reads,
`Chiller:Electric:ReformulatedEIR` and `Chiller:Electric:EIR`, or when its name begins with
`CoolSys` or `CHW`. A heating loop is known only by a name that begins with `HeatSys` or `HW` and
does not hold `SWH`. Where the plant has two loops of a kind, each is replayed, and
the name of the loop is at the end of the name of its replay, such as `CHW-0004__coolsys1`.

#### A loop that is not read

A loop that holds a chiller of another type, or a boiler under another name, is not read. The
report names each such `PlantLoop` with its chillers or boilers, and the rules that were therefore
not replayed there: the chilled water rules for a chiller, and the hot water and pump rules for a
boiler. A loop whose heating or cooling comes from other equipment only, such as purchased heat or a heat
pump, is not named, unless its name makes it one of the loops above.

Such a loop makes a run without an error or an alarm end with exit code 3. Where that is known and accepted, name the loop:

```
python3 tools/simharness/harness.py run --building <dir> --mode plant --leave-out-loop "Single Water Plant Loop"
```

The option is given once for each loop, with the name exactly as the model has it. The report then
says `left out by the caller` for the loop, and it no longer changes the exit code. The option takes
away nothing else:

- a name that is no `PlantLoop` of the model, or that of a loop with nothing unread, is an error
  (exit code 2). So a typing error does not pass, and neither does a loop that the harness reads
  one day;
- a loop that is read for its chiller and holds a boiler that is not read, or the other way round,
  keeps its replays, alarms and refusals;
- a refused loop stays refused, and a model in which the harness reads no loop at all still ends
  with 3.

#### Condenser loops, air loops and the report

The harness reads one condenser loop, the last one of the model, and assigns every tower of the
model to it. In a plant with two condenser loops, a tower of the other one is therefore compared
with a setpoint that is not its own, and the report does not say so.

An air loop is accepted or refused in the same way, for every rule. Its fan, coils and outdoor air
controller are found by the name that begins with the name of the loop, and where two loops fit,
such as `VAV 1` and `VAV 10`, by the longer one.

The run ends with a report. It has a line for the rules that were not replayed at a place, with
the reason, and its last line gives the number of rules. A reason that begins with `refused` is an
input that the harness could not judge, one that begins with `not read` is a loop as above, and
`left out by the caller` is such a loop that the command names.
The others are a rule that had no window to judge, and a rule that the harness leaves out by
design (`PLANT_EXCLUDE`). What concerns the whole run, such
as an output for another period, refuses the whole run.

### The load of the chilled water loop

CHW-0004 is gated on, and replays, the summed `Chiller Evaporator Cooling Rate` of
the chillers in percent of the loop's design load. The design load is the `Design
Capacity [W]` of the `PlantLoop` in `eplusout.eio`, from the sizing calculation of the
same run. It is not the installed capacity, which can be larger or smaller.
`Chiller Part Load Ratio` is no substitute: EnergyPlus divides the output of one
chiller by the capacity available at the present temperatures.

The load is never estimated: where the output of a chiller is not known, the harness
refuses the loop. It does so when

- the sizing results have no design load from 100 W to 1 GW for the loop, have two, or end
  inside that line;
- a cooling rate is missing or not a number from -1 W up (below 0 W counts as 0);
- a row of the output ends before a column that the harness reads. A shorter row alone is no fault: EnergyPlus leaves off the columns at the end
  that have no value, such as those of an hourly variable between the hours;
- the load is above 300% of the design load, which only a wrong rate or a wrong design
  load gives: a full set of spare chillers at 120% of their capacity makes 240%;
- the supply branches of the loop hold other equipment beside chillers of the two types that
  the harness reads, such as purchased cooling. The message names that equipment.

A row that is longer than the header refuses the whole output.

### The design delta-T, and where a delta-T rule is read

CHW-0004 and HW-0004 are replayed with the `design_delta_t` of the simulated loop, not
with the value that the rule ships with. The harness takes it from the sizing results of
the same run: in `eplusout.eio`, the `Design Supply Temperature [C]` minus the `Design
Return Temperature [C]` of the `PlantLoop`. EnergyPlus 25.1 writes that return
temperature as supply minus delta-T for a cooling loop too, so a loop of 8.33 K has 6.67
and -1.66. The value goes into the scratch copy of the graph, and nothing else in the copy
changes. The loop is refused when one of the two is missing, there with two different
values, cut off, in another unit or not a number. The same value twice is accepted.

The loop is also refused when

- the design supply temperature is not from -10 to 25 °C for chilled water, or not from 20 to
  100 °C for a heating loop. This finds a value in °F that is labelled `[C]`: water that does
  not freeze has 32 °F or more, and a heating loop above 37.8 °C has more than 100 °F. It does
  not find one for a cooler heating loop, or for brine below -3.9 °C;
- the design delta-T is not from 1 to 50 K.

The card of CHW-0004 asks for the temperatures where the coils are. The harness finds
these headers in the model:

- where a second loop hangs on the loop of the chillers by heat exchangers, the supply
  side nodes of the second loop;
- where the loop has a common pipe, its demand side nodes;
- where the loop of the chillers serves the coils itself, its supply side nodes.

In a decoupled plant of another shape, for example one with coils on both loops, the loop of
the coils is not known. Then CHW-0004 is refused, and the other chilled water rules are not.
On a decoupled plant the primary loop is replayed too, as `CHW-0004__primary_loop`. It
shows what a wrong binding does with the floor left at 40%, where a primary loop with
constant-speed pumps that start in stages needs 60%. An alarm there is printed with
`(not counted)` and does not change the exit code; a refused or unevaluated replay does.

HW-0004 is read at the loop of the boilers. Its card asks for the secondary headers of a
decoupled plant too, but the harness does not read those of a heating plant. So a heating
loop with a common pipe, or with a heat exchanger on its demand side, is refused.

Inside its windows CHW-0004 must also have `yLoadOk` true. This catches a rule whose own
gate is closed where the windows say that it judges: a higher floor in its graph, or an
input below the load that made the windows. **It does not catch a load that the harness
itself works out wrong:** the windows and the input come from the same values, so both
move and the run passes. The unit tests of the load catch that, and so do the numbers of
windows and ticks that `evidence/CHW-0004/simulation-fpr.sh` holds.

For each place the harness prints the design value and the alarm line, the windows and
evaluated ticks, in how many ticks the gate of the rule was open and in how many it could
alarm, the lowest delta-T in the windows, and the longest time without a break below the
line with the gate open, over the whole run. **A pass with `0 where it could alarm` says
nothing about false alarms:** the gate of the rule never stayed open for `alarm_delay`.
For HW-0004 a count above 0 is no proof either. The pump speed is a stand-in, the flow in
percent of the highest flow of the run and not of the design flow. In a week with little
flow it opens the gate where the speed of a real pump would stay below the floor.

`evidence/CHW-0004/simulation-fpr.sh` and `evidence/HW-0004/simulation-fpr.sh` work out
the results that the two cards quote.

### When a boiler fires

A heating loop is firing at a sample when the part-load ratio of one of its boilers is 0.0005
or above (`MIN_FIRING_RATIO`). EnergyPlus also gives ratios between 0 and that floor, and the
harness reads them as off: in the quoted January week of HW-0004 these are 419 minutes of
very low fire. So do not quote the operating hours of a boiler from the harness.

### Rules per machine

PR 04 adds a separate **per-chiller adapter** for CHW-0007/CHW-0009 instead
of reusing the load of the loop and the mixed-header temperature. Each chiller
keeps its own part-load ratio, electricity rate, and direct evaporator outlet
temperature. `Run_Status` is disclosed as strictly positive machine
electricity; PLR × 100 is the per-machine load proxy. CHW-0007 compares the
individual outlet with the prototype's common supply setpoint only because its
parallel constant-flow chillers share that EnergyPlus plant target, and its FPR
windows begin 1800 s after the same machine is both running and above 20% load.
The harness replays CHW-0007 for every chiller that it reads, also where that argument was
not made: on a loop whose chillers have targets of their own, stand in series or vary their
flow. An alarm there is unproven, and neither a false positive of the rule nor a fault of
the plant. The `Heat Recovery Chiller` of the hospital prototype of EnergyPlus gives such an alarm.
CHW-0009 counts starts at 60 s sample instants and takes no cadence override; it needs a
frame at every sample instant, so only a 60 s run evaluates it (a slower `--step-s` reads
NO_EVAL throughout), and that run can still miss cycles completed inside 120 seconds.
CHW-0008 is not replayed: EnergyPlus exposes operating outputs but no
independent final BAS per-chiller stage command, and deriving command from
status would make proof-of-operation tautological. In the Denver OfficeLarge
campaign, CHW-0007 is clean for both chillers in July's evaluable loaded
windows; January has no evaluable loaded windows. CHW-0009 is clear for both
machines in January and one in July; the other July status series contains
repeated sampled starts and raises the raw finding. It is classified as real
prototype cycling, not hidden as unexplained FPR or tuned away.

PR 03 adds a separate **per-pump adapter** for PMP-0004/PMP-0005 instead of
reusing those aggregate HW proxies. Each `Pump:VariableSpeed` instance keeps its
own series: `Pump_On_Off_Status` is disclosed as strictly positive pump active power
(the prototype's variable-speed pump legitimately draws single-digit watts),
`Water_Flow_Sensor` is native branch mass-flow magnitude converted to L/s at 997 kg/m³,
and `Active_Power_Sensor` is W/1000. PMP-0004 counts starts at 60 s sample instants and
takes no cadence override; at the 60 s replay step its run checks healthy FPR for starts that
survive sampling, but cycles completed inside 120 seconds remain invisible. EnergyPlus pump flow is
nonnegative, so PMP-0005 replay checks `yFault` healthy behavior only—it cannot
validate signed direction or reverse leakage. PMP-0006 remains excluded until a
frozen expected-power model can be trained on known-good per-pump data and
scored on a disjoint period; aggregate power or fitting the evaluation week
would not be a valid baseline comparison.

PR 05 adds a **per-tower-object TOWER-0005 adapter** for legacy
`CoolingTower:VariableSpeed`: native `Cooling Tower Outlet Temperature`, the
condenser-loop outlet `System Node Setpoint Temperature`, strictly positive fan
electricity as run proof, and native `Cooling Tower Air Flow Rate Ratio × 100`
as an explicitly effective-airflow proxy—not mechanical VFD feedback. Host-valid
expectations require positive mass flow and heat rejection, continuous fan PLR,
stable cell count/setpoint, speed above the graph's 30% placeholder, and an
1800 s lead after state changes. The Denver July 60 s campaign is clean for two
tower objects over 7,610 evaluated loaded/settled ticks across 16 windows;
January has no evaluable tower window and is excluded. Each EnergyPlus object
contains two internal cells, so this is aggregate object-level FPR only, not
per-cell proof and not an induced-fault TPR.

## First results (single building, superseded by the fleet sweep above) (B2B OfficeMedium-4004, Albuquerque, July week, 3 loops)

**16 of 18 auto-eligible AHU rules replayed clean across all three loops
for the full week** — the envelope pair (002/003), SAT families
(011/012/013/015/056/057/066/067), economizer directions (051/068), staging
(010), and plausibility (062) among them.

Two findings:

1. **AHU-0006 and AHU-0021 fire together during hot afternoons** (e.g.
   day 2 ~11:20, implied OA fraction (mat−rat)/(oat−rat) ≈ 66% at
   OAT 30.6 °C, economizer locked out). Root cause is real, not an
   artifact: `Controller:MechanicalVentilation` holds ventilation *flow*
   while VAV turndown shrinks total flow, so OA *fraction* balloons.
   Field-relevant conclusion: **OA-fraction rules need a DCV-aware host
   precondition** (suspend evaluation while ventilation demand overrides
   the minimum-OA state) — a documented noise source in the FDD
   literature, reproduced here with ground truth. Candidate card edit
   pending the owner's decision on recording validation results.
2. **The B2B baseline runs its fans 24/7** (no night setback): the fleet
   carries an after-hours fault by construction. Useful as a
   known-positive for schedule rules; excluded from FPR claims.

Reset-family rules (AHU-0023/AHU-0024-style) read "reset absent" against
constant-setpoint baselines by construction and are excluded from FPR
claims, per the validation plan.

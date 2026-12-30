#!/usr/bin/env bash
# Works out the simulation result that the card of CHW-0004 quotes under `validation`.
#
#   export ENERGYPLUS_PATH=<folder of EnergyPlus 25.1.0>
#   bash .github/scripts/pinned-sources.sh fetch && bash .agents/gate.sh   # builds the pinned oce
#   bash evidence/CHW-0004/simulation-fpr.sh [output folder]
#
# tools/simharness/quoted_run.sh names the model, the weather file and the engine.
# Runs: 6 to 12 July and 6 to 12 January, one RunPeriod each, at 60 s.
#
# It takes less than a minute and is not part of the gate, which has no EnergyPlus. It fails when a
# figure below differs from the run: then the card is out of date. After an engine advance, run it
# again.
#
# The card asks for the secondary headers, and quotes the result there. The primary loop is replayed
# beside it to show what the wrong binding gives. An alarm there is no false alarm of the rule.
#
# Keep the numbers of windows and ticks in the lines below. They notice a load that the harness works
# out wrong; the result does not, because the windows move with the load.

set -euo pipefail

july=(
  "CoolSys1_Supply: design cooling load 2102261 W from the sizing results"
  "  CHW-0004 at the secondary headers (CoolSys1_Demand): design delta-T 8.33 K, alarm below 4.165 K; 11 window(s), 2315 evaluated tick(s), 2315 with the gate of the rule open, 1985 where it could alarm; lowest delta-T 3.53 K; longest time below the line with the gate open 9 min"
  "CHW-0004: PASS"
  "  CHW-0004 at the primary loop (CoolSys1_Supply), not counted: design delta-T 8.33 K, alarm below 4.165 K; 11 window(s), 2315 evaluated tick(s), 2315 with the gate of the rule open, 1985 where it could alarm; lowest delta-T 3.97 K; longest time below the line with the gate open 43 min"
  "CHW-0004__primary_loop: PASS (not counted)"
)
january=(
  "CoolSys1_Supply: design cooling load 2102261 W from the sizing results"
  "  CHW-0004 at the secondary headers (CoolSys1_Demand): no gated windows this period"
  "  CHW-0004 at the primary loop (CoolSys1_Supply), not counted: no gated windows this period"
)

source "$(dirname "${BASH_SOURCE[0]}")/../../tools/simharness/quoted_run.sh"
run_both_weeks CHW-0004

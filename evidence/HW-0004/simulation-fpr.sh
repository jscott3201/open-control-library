#!/usr/bin/env bash
# Works out the simulation result that the card of HW-0004 quotes under `validation`.
#
#   export ENERGYPLUS_PATH=<folder of EnergyPlus 25.1.0>
#   bash .github/scripts/pinned-sources.sh fetch && bash .agents/gate.sh   # builds the pinned oce
#   bash evidence/HW-0004/simulation-fpr.sh [output folder]
#
# tools/simharness/quoted_run.sh names the model, the weather file and the engine.
# Runs: 6 to 12 January and 6 to 12 July, one RunPeriod each, at 60 s.
#
# It takes less than a minute and is not part of the gate, which has no EnergyPlus. It fails when a
# figure below differs from the run: then the card is out of date. After an engine advance, run it
# again.
#
# "0 where it could alarm" is a result: the pump speed that the harness makes from the flow passes
# the 35% of the card in only 6 minutes of the windows, so the PASS says nothing about false alarms.
# In percent of the design flow of the loop it would pass the 35% in none.

set -euo pipefail

january=(
  "  HW-0004 at the loop of the boilers (HeatSys1): design delta-T 11 K, alarm below 5.5 K; 10 window(s), 3897 evaluated tick(s), 6 with the gate of the rule open, 0 where it could alarm; lowest delta-T 18.66 K; longest time below the line with the gate open 0 min"
  "HW-0004: PASS"
)
july=(
  "  HW-0004 at the loop of the boilers (HeatSys1): no gated windows this period"
)

source "$(dirname "${BASH_SOURCE[0]}")/../../tools/simharness/quoted_run.sh"
run_both_weeks HW-0004

#!/usr/bin/env bash
# Works out the simulation result that the card of CHW-0004 quotes under `validation`.
#
#   export ENERGYPLUS_PATH=<folder of EnergyPlus 25.1.0>
#   bash .github/scripts/pinned-sources.sh fetch && bash .agents/gate.sh   # builds the pinned oce
#   bash evidence/CHW-0004/simulation-fpr.sh [output folder]
#
# Inputs, both as shipped with EnergyPlus 25.1.0 and checked by digest below. The weather is
# Golden, Colorado, not Denver:
#   ExampleFiles/ASHRAE901_OfficeLarge_STD2019_Denver.idf
#   WeatherData/USA_CO_Golden-NREL.724666_TMY3.epw
# Engine: `oce` from the commit in ENGINE_PIN, built by the gate.
# Runs: 6 to 12 July and 6 to 12 January, one RunPeriod each, at 60 s.
#
# It takes about a minute and is not part of the gate, which has no EnergyPlus. It fails when a
# figure below differs from the run: then the card is out of date. After an engine advance, run it
# again. Exit code 1 of the harness is expected for July: CHW-0009 finds real cycling of a chiller
# in that week (see its card). Only the lines of CHW-0004 are read here.

set -euo pipefail

july=(
  "CoolSys1_Supply: design cooling load 2102261 W from the sizing results"
  "  CHW-0004: 11 loaded window(s), 2315 evaluated tick(s), lowest delta-T 3.97 K"
  "CHW-0004: PASS"
  "longest time below 4.165 K (half of the loop's 8.33 K) at a load above 40%: 43 min"
)
january=(
  "CoolSys1_Supply: design cooling load 2102261 W from the sizing results"
  "  CHW-0004: no gated windows this period"
)

: "${ENERGYPLUS_PATH:?set it to the folder of EnergyPlus 25.1.0}"
energyplus=$(cd "$ENERGYPLUS_PATH" && pwd)
if [ $# -gt 0 ]; then
  mkdir -p "$1"
  out=$(cd "$1" && pwd)
else
  out=$(mktemp -d)
fi
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
bash .github/scripts/pinned-sources.sh check

model=$energyplus/ExampleFiles/ASHRAE901_OfficeLarge_STD2019_Denver.idf
weather=$energyplus/WeatherData/USA_CO_Golden-NREL.724666_TMY3.epw
sha256sum --check - <<SUMS
fff95a5d1eef2d2135a3aff5f11ce7e489ee5c2522fbd2efac7b8c3ac7d8a85b  $model
65041e11615dac66cfac8b2e3f83ea0297f42f20fc90ef3723a8241153a62e0b  $weather
SUMS

building=$out/office_large_denver
mkdir -p "$building"
cp "$model" "$building/building.idf"
cp "$weather" "$building/"
"$energyplus/ConvertInputFormat" "$building/building.idf"

simulate() { # <name> <first day> <last day>
  ENERGYPLUS_PATH=$energyplus python3 tools/simharness/harness.py run --mode plant --step-s 60 \
    --building "$building" --begin "$2" --end "$3" --out "$out/$1" > "$out/$1.log" 2>&1 ||
    [ $? -eq 1 ]
}

# How long the replayed delta-T stays, without a break, below the line that the design value of the
# loop would give. The rule needs 60 minutes. One sample of the replay stands for one minute.
longest_low_delta_t() { # <name>
  python3 - "$building/building.epJSON" "$out/$1/replay/CHW-0004/vectors.json" <<'PY'
import json
import sys
from pathlib import Path

model, vectors = (json.loads(Path(path).read_text()) for path in sys.argv[1:])
loop = "CoolSys1_Supply"
design = next(sizing["loop_design_temperature_difference"]
              for sizing in model["Sizing:Plant"].values()
              if sizing["plant_or_condenser_loop_name"].upper() == loop.upper())
assert vectors["clock"]["step_s"] == 60


def samples(signal):
    steps = signal if isinstance(signal, list) else [{"t": 0, "value": signal}]
    changes = {step["t"]: step["value"] for step in steps}
    value = None
    for t in range(0, vectors["clock"]["horizon_s"] + 1, 60):
        value = changes.get(t, value)
        yield value


inputs = vectors["scenarios"][0]["inputs"]
longest = low = 0
for entering, leaving, load in zip(*(samples(inputs[point]) for point in (
        "Entering_Chilled_Water_Temperature_Sensor", "Leaving_Chilled_Water_Temperature_Sensor",
        "Chiller_Load_Sensor")), strict=True):
    low = low + 1 if entering - leaving < design / 2 and load > 40.0 else 0
    longest = max(longest, low)
print(f"longest time below {design / 2:.3f} K (half of the loop's {design:g} K) "
      f"at a load above 40%: {longest} min")
PY
}

expect() { # <name> <line>...
  local log=$out/$1.log line failed=0
  shift
  for line in "$@"; do
    if grep -qxF -- "$line" "$log"; then
      printf 'ok       %s\n' "$line"
    else
      printf 'DIFFERS  expected: %s\n' "$line"
      failed=1
    fi
  done
  if [ "$failed" -ne 0 ]; then
    echo "the run says ($log):"
    grep -E 'CHW-0004|design cooling load|longest time|simharness:' "$log" || tail -n 5 "$log"
  fi
  return "$failed"
}

simulate july 7-6 7-12 & july_run=$!
simulate january 1-6 1-12 & january_run=$!
status=0
wait "$july_run" || status=1
wait "$january_run" || status=1
longest_low_delta_t july >> "$out/july.log" 2>&1 || status=1
echo "6 to 12 July:"
expect july "${july[@]}" || status=1
echo "6 to 12 January:"
expect january "${january[@]}" || status=1
echo "outputs: $out"
exit "$status"

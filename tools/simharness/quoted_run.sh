# shellcheck shell=bash
# Shared by the scripts that work out a simulation result a card quotes
# (evidence/CHW-0004/simulation-fpr.sh and evidence/HW-0004/simulation-fpr.sh). Source it with the
# arguments of the script; it is not run on its own.
#
# Inputs, both as shipped with EnergyPlus 25.1.0 and checked by digest below. The weather is
# Golden, Colorado, not Denver:
#   ExampleFiles/ASHRAE901_OfficeLarge_STD2019_Denver.idf
#   WeatherData/USA_CO_Golden-NREL.724666_TMY3.epw
# Engine: `oce` from the commit in ENGINE_PIN, built by the gate.
#
# It leaves the output folder in `out`, and the working directory at the root of the repository.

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

# One RunPeriod in plant mode at 60 s. The harness ends with 1 when a rule has an alarm. That is
# expected for July, where CHW-0009 finds real cycling of a chiller (see its card). Any other code
# fails this script: 2 is an error, and 3 says that a loop was refused or not read, so a part of the
# rules was not replayed (README.md, "Exit codes"). The office has one loop that is left out on purpose:
# the condenser water of the heat pumps of its data centers, with a boiler that is called a dummy.
simulate() { # <name> <first day> <last day>
  local code=0
  ENERGYPLUS_PATH=$energyplus python3 tools/simharness/harness.py run --mode plant --step-s 60 \
    --leave-out-loop "Single Water Plant Loop" \
    --building "$building" --begin "$2" --end "$3" --out "$out/$1" > "$out/$1.log" 2>&1 || code=$?
  case $code in
    0 | 1) ;;
    *)
      echo "the $1 run of the harness ended with exit code $code ($out/$1.log)" >&2
      return 1
      ;;
  esac
}

# Fails when one of the lines is not in the log of the run, and then prints what the run says.
expect() { # <name> <rule> <line>...
  local log=$out/$1.log rule=$2 line failed=0
  shift 2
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
    grep -E "$rule|design cooling load|simharness:" "$log" || tail -n 5 "$log"
  fi
  return "$failed"
}

# Both weeks at the same time, then the lines of each in the arrays `july` and `january`.
run_both_weeks() { # <rule>
  local july_run january_run status=0
  simulate july 7-6 7-12 & july_run=$!
  simulate january 1-6 1-12 & january_run=$!
  wait "$july_run" || status=1
  wait "$january_run" || status=1
  echo "6 to 12 July:"
  expect july "$1" "${july[@]}" || status=1
  echo "6 to 12 January:"
  expect january "$1" "${january[@]}" || status=1
  echo "outputs: $out"
  return "$status"
}

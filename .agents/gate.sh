#!/usr/bin/env bash
#
# The gate. This file is the single runnable source of what must pass before a change lands. Every
# other document points here instead of restating commands, because prose copies of a command list
# drift, and a copy that is weaker than CI reads as a green light.
#
#   bash .agents/gate.sh          # light — mirrors the per-PR gate (.github/workflows/pr-gate.yml)
#   bash .agents/gate.sh full     # full  — what release-gate.yml executes: the same steps, from a
#                                 #         clean build and a fresh Python environment
#
# Today the per-PR gate is the whole gate, so `full` adds no check. It removes what an earlier run
# left behind (the Rust build directories, the Python environment, the installed mdBook), which
# is the state a CI runner starts in. A check that outgrows the per-PR budget is added under
# `full` here, to release-gate.yml and removed from pr-gate.yml in one change.
#
# Neither mode checks that ENGINE_PIN is on a released engine tag: that holds for a release only.
# release-pin.yml checks it for a release, and the release steps in AGENTS.md give the command.
#
# Commands are kept in CI's exact form, flags included: `--locked`, the pinned Python
# requirements, the checksum-pinned mdBook. Change a command by changing pr-gate.yml first, then
# this file, then the pinned list in .github/scripts/check_workflow_gates.py: the workflow rules
# step holds pr-gate.yml and the steps below to that one list and fails until all three agree. It
# reads a step as `step '<label>' <command>` (or `engine_step`): one command, with no `&&`, `||`,
# `|` or `;` on the line. A step that needs more calls a function, and the check pins that
# function's body line for line. The `set -euo pipefail` below must stay the first command and the
# only line that sets shell options. A failing gate is fixed at its cause, never by editing this
# file.
#
# What the script needs and does not install:
#   * three sibling checkouts at their pins (the engine at ENGINE_PIN, Modelica Buildings at
#     routines/g36/SOURCE_RELEASE_PIN and SOURCE_DEVELOPMENT_PIN). It checks them and fails,
#     naming each one that is missing or off its pin. `bash .github/scripts/pinned-sources.sh
#     fetch` creates them.
#   * the Rust toolchain named in the engine checkout's rust-toolchain.toml, through rustup. The
#     pin selects the compiler: the script exports RUSTUP_TOOLCHAIN for every cargo command.
#   * python3 with the venv module (CI uses 3.12; set OCL_GATE_PYTHON to choose an interpreter).
# What it installs, into the untracked target/ directory only: a Python environment holding the
# pinned requirements (target/gate-venv) and the checksum-pinned mdBook (target/mdbook-bin).
#
# Every step runs even after a failure, so one run reports every problem. The closing report
# lists each step's result and names what this script cannot cover locally.

set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

MODE="${1:-light}"
case "$MODE" in
  light | full) ;;
  *)
    echo "usage: bash .agents/gate.sh [light|full]" >&2
    exit 2
    ;;
esac

failures=0
declare -a results=()
declare -a failed_steps=()
gate_start=$SECONDS

record() {
  local status="$1" label="$2" seconds="$3"
  results+=("$(printf '%-4s %4ss  %s' "$status" "$seconds" "$label")")
  if [ "$status" = FAIL ]; then
    failures=$((failures + 1))
    failed_steps+=("$label")
  fi
}

# Run one gate step, echoing the command first. A step never aborts the run.
step() {
  local label="$1" started=$SECONDS
  shift
  printf '\n\033[1m── %s\033[0m\n$ %s\n' "$label" "$*"
  # A step that is a function of this script prints its body, so the log shows the real commands.
  if declare -F "$1" > /dev/null; then
    declare -f "$1" | sed 's/^/    /'
  fi
  if "$@"; then
    printf '\033[32mok\033[0m — %s\n' "$label"
    record ok "$label" "$((SECONDS - started))"
  else
    printf '\033[31mFAIL\033[0m — %s\n' "$label"
    record FAIL "$label" "$((SECONDS - started))"
  fi
}

# A step that reads the pinned sibling checkouts. When they are missing or off their pins the step
# is reported as failed without being run: its own error would only obscure the cause.
sources_ok=0
engine_step() {
  if [ "$sources_ok" -eq 1 ]; then
    step "$@"
  else
    printf '\n\033[1m── %s\033[0m\n\033[31mFAIL\033[0m — not run: the pinned sources check failed\n' "$1"
    record FAIL "$1 (not run: pinned sources)" 0
  fi
}

printf '\033[1mopen-control-library gate — mode: %s\033[0m\n' "$MODE"

# ── Environment ──────────────────────────────────────────────────────────────
VENV=target/gate-venv
MDBOOK_DIR=target/mdbook-bin
GATE_PYTHON="${OCL_GATE_PYTHON:-python3}"

clean_build_outputs() {
  rm -rf "$VENV" "$MDBOOK_DIR" target/debug target/oce-build
}

python_environment() {
  if [ ! -x "$VENV/bin/python3" ]; then
    "$GATE_PYTHON" -m venv "$VENV" || return 1
  fi
  "$VENV/bin/python3" -m pip install --quiet --disable-pip-version-check \
    --requirement tools/lint/requirements-routine-schemas.txt PyYAML==6.0.3
}

# Reports from an earlier run must not satisfy this one.
rm -f target/g36-reference-results.json
rm -rf target/gate
mkdir -p target/gate

if [ "$MODE" = full ]; then
  step 'clean build outputs, Python environment and mdBook (full)' clean_build_outputs
fi
step 'Python environment with the pinned requirements' python_environment
# Every `python3` below is the environment's, as it is the runner's interpreter in CI.
PATH="$PWD/$VENV/bin:$PATH"
export PATH

# ── pr-gate.yml job `workflow-rules` ─────────────────────────────────────────
step 'workflow rules' python3 .github/scripts/check_workflow_gates.py
step 'gate-script fixtures' python3 -m unittest discover -s .github/scripts -p 'test_*.py' -v

# ── pr-gate.yml job `no-secret-scan` ─────────────────────────────────────────
step 'tracked-file scan (home paths, UUID shapes, secrets)' bash .github/scripts/check-no-secrets.sh

# ── pr-gate.yml job `lint` ───────────────────────────────────────────────────
step 'changelog fragments' python3 scripts/changelog.py check
step 'every content id that moves is named in a new changelog entry' python3 tools/lint/content_id_moves.py
step 'changelog assembly and commit pins' python3 -m unittest discover -s scripts -p 'test_changelog.py' -v
step 'release notes' python3 -m unittest discover -s scripts/release -p 'test_changelog_notes.py' -v
step 'svg fitment lint' python3 tools/lint/svg_fitment.py
step 'fault registry, cards, CXF, vectors and point references' python3 tools/lint/registry.py
step 'evidence witness lint' python3 tools/lint/witnesses.py
step 'catalog relationship lint' python3 tools/lint/catalog.py
step 'data package matches the tree' python3 tools/lint/package.py
step 'fetch and verify pinned Brick and QUDT' bash .github/scripts/pinned-sources.sh ontology
step 'routine catalog lint: unit tests' python3 -m unittest discover -s tools/lint/tests -v
step 'routine catalog lint: schemas' python3 tools/lint/routine_schemas.py
step 'routine catalog lint: semantics' python3 tools/lint/routine_semantics.py
step 'routine catalog lint: catalog' python3 tools/lint/routines.py
step 'reference routine tests' python3 -m unittest discover -s tools/routines/tests -v
step 'book generator tests' python3 -m unittest discover -s tools/book/tests -v
step 'simulation harness tests' python3 -m unittest discover -s tools/simharness -v
step 'dataset harness tests' python3 -m unittest discover -s tools/dataset_harness/tests -v
step 'fault lab reader tests' python3 -m unittest discover -s tools/fault_lab/tests -v

# ── pr-gate.yml job `verify` ─────────────────────────────────────────────────
select_engine_toolchain() {
  local channel
  channel="$(bash .github/scripts/pinned-sources.sh toolchain)" || return 1
  if ! rustup run "$channel" rustc --version; then
    echo "the toolchain the pinned engine names is not installed: rustup toolchain install $channel" >&2
    return 1
  fi
  export RUSTUP_TOOLCHAIN="$channel"
}

pinned_sources() {
  bash .github/scripts/pinned-sources.sh check && select_engine_toolchain && sources_ok=1
}

install_oce() {
  (cd ../open-control && CARGO_TARGET_DIR="$OLDPWD/target/oce-build" cargo install --locked --path crates/leverage/oce-cli --root "$OLDPWD/target/gate/oce-tools")
}

# `step` calls the function in this shell, so the toolchain it exports reaches every cargo command
# below, and `sources_ok` tells `engine_step` whether to run.
step 'pinned sources at their pins, and the toolchain the pinned engine names' pinned_sources
engine_step 'install oce from the pinned source' install_oce
engine_step 'record pinned oce build identity' python3 tools/dataset_harness/record_build.py
engine_step 'build the pinned loaded exchange runner' cargo build --locked --release --manifest-path ../open-control/Cargo.toml --target-dir target/oce-build -p oce-author --example loaded_exchange
engine_step 'point semantic lint at the probed engine limit' python3 tools/lint/point_semantics.py
engine_step 'probe pinned oce input identifier limit' python3 -m unittest tools.lint.tests.pinned_input_limit -v
engine_step 'bundle index matches pinned schema, cards and files' python3 tools/generate_registry.py --check
engine_step 'every registered bundle verified with pinned oce' python3 tools/lint/verification_coverage.py
engine_step 'every evidence witness run with pinned oce' python3 tools/lint/witnesses.py --oce target/gate/oce-tools/bin/oce
engine_step 'boundary records, author and loaded exchanges and projection' python3 -m tools.lint.tests.semantic_candidate
engine_step 'equipment traversal including cycles and shared paths' python3 -m tools.lint.tests.binding_traversal
engine_step 'offline binding reports against independent evidence' python3 -m tools.lint.tests.binding_qualification

engine_step 'G36 source inventory' \
  python3 tools/lint/g36_source.py --check \
  --release-root ../modelica-buildings-release \
  --development-root ../modelica-buildings-development
engine_step 'G36 reference matrices replayed (not deployment qualification)' \
  python3 tools/routines/reference.py \
  --oce target/gate/oce-tools/bin/oce \
  --report target/g36-reference-results.json
engine_step 'synthetic FPU dataset fixture replayed with pinned oce' python3 -m unittest tools.dataset_harness.tests.fixture_replay -v
engine_step 'sampled-counter writer output replayed with pinned oce' python3 -m unittest tools.lint.tests.sampled_counter_replay -v
engine_step 'clock witness fixture run with pinned oce' python3 -m unittest tools.lint.tests.pinned_clock_witnesses -v
engine_step 'replay witness fixtures run with pinned oce' python3 -m unittest tools.lint.tests.pinned_replay_witnesses -v
engine_step 'oce verify fails a bundle that only Checked execution refuses' python3 -m unittest tools.lint.tests.pinned_checked_refusal -v
engine_step 'two hosts of the counting rules replayed with pinned oce' python3 -m unittest tools.lint.tests.counting_rules_replay -v
engine_step 'two hosts of the other sampled rules replayed with pinned oce' python3 -m unittest tools.lint.tests.sampled_rules_replay -v
engine_step 'data package tests' cargo test --locked
engine_step 'data package ships exactly its files (cargo package --list)' \
  python3 tools/lint/package.py --cargo

# ── pr-gate.yml job `book` ───────────────────────────────────────────────────
step 'checksum-pinned mdBook' bash tools/book/install-mdbook.sh "$MDBOOK_DIR"
step 'book source generated from the repository' python3 tools/book/generate.py
step 'book build' "$MDBOOK_DIR/mdbook" build book
step 'the built book has every address of the last release' python3 tools/book/addresses.py check

# ── Report ───────────────────────────────────────────────────────────────────
observed_totals() {
  if [ -s target/gate/dataset.json ]; then
    python3 - <<'PY' || echo '  dataset replay: report unreadable'
import json
s = json.load(open("target/gate/dataset.json"))["summary"]
print(f"  synthetic FPU: {s['results']} results, {s['evaluable_samples']} evaluable samples, "
      f"{s['fault_free_alarm_samples']} fault-free alarm samples, "
      f"{s['target_detected_rule_case_pairs']}/{s['target_declared_rule_case_pairs']} targets detected, "
      f"median latency {s['median_detection_latency_s']} s")
PY
  else
    echo '  dataset replay: not run'
  fi
  if [ -s target/g36-reference-results.json ]; then
    python3 - <<'PY' || echo '  reference replay: report unreadable'
import json
for matrix in json.load(open("target/g36-reference-results.json"))["matrices"]:
    print(f"  supplemental matrix: {matrix['id']}: {matrix['totals']['scenarios']['pass']} passed")
PY
  else
    echo '  reference replay: not run'
  fi
  if [ -s target/gate/verification-coverage.txt ]; then
    sed 's/^/  /' target/gate/verification-coverage.txt
  else
    echo '  verifier coverage: no completed report'
  fi
  if [ -s target/gate/evidence-witnesses.txt ]; then
    sed 's/^/  /' target/gate/evidence-witnesses.txt
  else
    echo '  evidence witnesses: no completed report'
  fi
  if [ -s target/gate/binding-qualification.txt ]; then
    sed 's/^/  /' target/gate/binding-qualification.txt
  fi
}

echo
echo '────────────────────────────────────────────────────────────────────────────'
echo "STEPS — mode $MODE, $((SECONDS - gate_start))s, at $(git rev-parse HEAD 2> /dev/null || echo 'no commit')$([ -z "$(git status --porcelain 2> /dev/null)" ] || echo ' with uncommitted changes')"
printf '  %s\n' "${results[@]}"
echo
echo 'OBSERVED TOTALS — reported, not asserted (compare them with the pull request):'
observed_totals
echo
cat <<COVERAGE
NOT COVERED BY THIS SCRIPT — a green run here does not prove these pass:
  · the CI platform. CI runs on ubuntu-latest (x86_64) with Python 3.12. This
    run used $(uname -sm) with $(python3 --version 2>&1 || echo 'no python3'). The Rust toolchain is the
    same in both: the channel the pinned engine names.
  · this script's control flow, and this script as CI executes it. The
    workflow rules step proves that the first command is set -euo pipefail and
    no later line changes the shell options; that every step line holds one
    command and no control operator; that each of those commands is a gate
    command pr-gate.yml runs or a call of a pinned function; that each
    pinned function matches its pin line for line and operator for operator;
    and that between them they run every gate command pr-gate.yml runs. It
    does not prove that a step is reached or that its result counts: it
    reads the script and does not follow its control flow, so a final
    exit 0, a redefined step or record, an if false around a step, a trap,
    a heredoc that swallows a step, and a function written in another form
    that shadows a command all pass. CI executes this script only in
    release-gate.yml, after a merge and daily: for a pull request that
    changes this script, a script under .github/scripts or a workflow, this
    run is the only one before the merge.
  · the workflows themselves: triggers, concurrency, the required
    statuses and branch protection are GitHub's to evaluate. The workflow
    rules step reads the files; it does not run them.
  · a release's engine pin. A release needs ENGINE_PIN on the commit of a
    released engine tag. release-pin.yml checks that; this run did not:
    python3 .github/scripts/release_engine_pin.py --release
  · the list of the book's addresses against the last release, which
    release-pin.yml checks for a release too:
    python3 .github/scripts/release_book_addresses.py
  · content ids against the newest development. This run compared them with
    origin/development as this clone last fetched it; CI fetches it first.
  · publication of the book to GitHub Pages (book-pages.yml, on main).
  · field datasets beyond the synthetic FPU fixture, or a full EnergyPlus simulation.
COVERAGE

if [ "$MODE" != full ]; then
  cat <<'LIGHT'
  · a build from nothing. This was not a `full` run: it reused whatever
    build output, Python environment and mdBook an earlier run left.
    Run `bash .agents/gate.sh full` on the final head before a pull request.
LIGHT
fi

echo '────────────────────────────────────────────────────────────────────────────'

if [ "$failures" -gt 0 ]; then
  printf '\n\033[31mGATE FAILED\033[0m (%s) — %d step(s):\n' "$MODE" "$failures"
  printf '  · %s\n' "${failed_steps[@]}"
  echo
  echo 'Fix the cause. Never weaken a gate to reach green.'
  exit 1
fi

printf '\n\033[32mGATE PASSED\033[0m (%s) — all %d steps green.\n' "$MODE" "${#results[@]}"

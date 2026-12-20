# Replay a fault and its mutants

Can a brief overlap trigger [AHU-0016](../../faults/ahu/AHU-0016/card.md)?
Open `faults/ahu/AHU-0016/vectors.json` or expand **Test Vectors** on the
book's card. The scenarios supply commands directly, bypassing the
[building checks](bindings.md).

| Scenario | Heating and cooling commands | Expected `yFault` |
| --- | --- | --- |
| `normal_heating` | 45%, 0% | False throughout |
| `transient_overlap` | 20%, 30%; cooling drops to zero at 600 s | False throughout |
| `both_open` | 20%, 30% throughout | False through 840 s, true from 960 through 1800 s |

The clock advances in 60-second steps. **The tests skip one assertion.**
The 900-second tick is executed but neither `both_open` window checks it.
A 930-second delay would also pass. Read the card's deviations alongside
the receipt, especially before tuning `alarm_delay` (`persist.delayTime`).

## Build the pinned tool once

From the library checkout root, use Bash, Git, Python with `venv` (CI uses
3.12) and Rust via rustup. Allow network access for dependencies. Use a
fresh parent directory: the fetch step places `open-control`,
`modelica-buildings-release` and `modelica-buildings-development` beside
the library and can move clean checkouts to the required revisions.

```sh
bash .github/scripts/pinned-sources.sh fetch
bash .github/scripts/pinned-sources.sh toolchain
```

Have the printed toolchain installed before continuing. The gate builds the
[engine CLI](https://github.com/jscott3201/open-control-engine/tree/main/crates/leverage/oce-cli)
at `ENGINE_PIN` and verifies the whole library. After it passes you can
repeat just this rule:

```sh
bash .agents/gate.sh
```

```sh
bundle=faults/ahu/AHU-0016
out=$(mktemp -d)
target/gate/oce-tools/bin/oce verify "$bundle/vectors.json" \
  --subject "$bundle/graph.cxf.jsonld" --require-mutants-caught --out "$out"
cmp "$out/receipt.json" "$bundle/receipt.json"
```

## Read the evidence

Expect exit 0 and a silent `cmp`: the new receipt matches byte for byte.
In `body.totals`, **7 scenarios** pass, **217 frames** execute and
**216 instants** are checked. `body.mutants` records **3 caught**, none
surviving. A mutant is a deliberately incorrect graph. Raising the heating
threshold to 25% or cooling to 35% misses `both_open`. Look for
`mutants/no_persistence.cxf.jsonld` in `body.mutants.entries`: its first
failure is in `both_open` at **0 seconds**. It returns `true` immediately
when the expectation is `false`.

If `verify` exits 1, inspect failed comparisons, missing comparisons or a
surviving mutant. Exit 2 means no verdict: check the paths and input files.
If `cmp` differs, check the library revision and `ENGINE_PIN` together
before comparing graph `content_id`, vector `spec_id` and engine version.
Keep the failing evidence. See [the verified bar](../../SCHEMA.md#the-verified-bar)
for the full checks, including re-emitting CXF from `graph.oce`.

Next: [Use a zone state to interpret an airflow setpoint](routines.md).

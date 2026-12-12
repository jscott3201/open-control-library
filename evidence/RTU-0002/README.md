# RTU-0002 commissioning replays

The bundle receipt covers the shipped rows **8/12/0/0 K** only. The two
fixtures here use **different subjects**: 16 and 20 K are deliberately
distinct test values, not recommended settings; −4 K tests an invalid row.
Neither fixture sets scenario parameters. Rebinding a constant and re-emitting
changes the subject's content ID; neither replay contributes to the bundle stamp.

From the repository root, using the `oce` installed by the pinned gate:

```sh
set -eu
bash .github/scripts/pinned-sources.sh check
oce=target/gate/oce-tools/bin/oce
bundle=faults/rtu/RTU-0002
fixtures=evidence/RTU-0002
namespace=urn:open-control-library:bundle:
scratch=$(mktemp -d)
mkdir "$scratch/positive" "$scratch/negative"

# Change only the upper-row literals in temporary copies of the shipped source.
sed -e '/^block base3 = /s/k = 0\.0)/k = 16.0)/' \
    -e '/^block base4 = /s/k = 0\.0)/k = 20.0)/' \
    "$bundle/graph.oce" > "$scratch/positive/graph.oce"
sed '/^block base3 = /s/k = 0\.0)/k = -4.0)/' \
    "$bundle/graph.oce" > "$scratch/negative/graph.oce"

emit() {
    "$oce" emit "$1/graph.oce" --namespace "$namespace" -o "$1/graph.cxf.jsonld"
}
emit "$scratch/positive"
emit "$scratch/negative"
"$oce" verify "$fixtures/commissioned-stages.json" \
    --subject "$scratch/positive/graph.cxf.jsonld" --out "$scratch/positive"
"$oce" verify "$fixtures/negative-row.json" \
    --subject "$scratch/negative/graph.cxf.jsonld" --out "$scratch/negative"
```

| Subject | Expected `oce:canon1:` digest | Result |
|---|---|---|
| Shipped | `4726f5405fa3746e6fbbe8b3a191a799f60a711ae68acc64c1e2693710cd3e27` | Stages 3 and 4: NO_EVAL |
| Positive | `6c7cf7082d933ad2700bcafa834b44d91685beb8bea97b7410cfd9d817bf4dec` | 5/5 pass; a 13 K split clears on stage 3 and faults after 60 min on stage 4 |
| Negative | `3039a9780945a0d3bb0d62e3a850fc90b6a78b25f3b8ce20e70f8d9977e3dd86` | 1/1 passes; stage 3 is NO_EVAL despite having an in-range stage code |

## Challenge the positive fixture

Swapping the two positive rows must fail three cases; capping eligibility at
stage 2 must fail all five. Neither mistake can be distinguished on the two
shipped zero rows. Replay these supplemental mutants in the same shell:

```sh
for challenge in swap_higher_stage_rows eligibility_limited_to_two; do
    dir="$scratch/$challenge"
    mkdir "$dir"
    cp "$scratch/positive/graph.oce" "$dir/graph.oce"
    patch "$dir/graph.oce" < "$fixtures/$challenge.patch"
    emit "$dir"
    rc=0
    "$oce" verify "$fixtures/commissioned-stages.json" \
        --subject "$dir/graph.cxf.jsonld" --out "$dir" || rc=$?
    test "$rc" -eq 1
    case "$challenge" in
        swap_higher_stage_rows) failed=3 ;;
        eligibility_limited_to_two) failed=5 ;;
    esac
    jq -e --argjson failed "$failed" \
        '.passed == false and .body.totals.scenarios.fail == $failed' "$dir/receipt.json"
done
```

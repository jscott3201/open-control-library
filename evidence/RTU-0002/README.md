# RTU-0002 commissioning replays

The bundle receipt covers the shipped rows **8/12/0/0 K** only. A bundle's own
vectors cannot set a parameter (`SCHEMA.md`, T-3), so a row that a site would
commission is replayed here. The three fixtures use **different subjects**, and
none of the values is a recommended setting: 16 and 20 K are deliberately
distinct test values, −4 K tests an invalid row, and 0, 0.5, 1.1999999999999997
and 1.2 K stand on both sides of the least baseline of 1.2 K, the third one binary64
step below it. No fixture sets scenario parameters. Rebinding a constant
and re-emitting changes the subject's content ID; no replay here contributes to
the bundle stamp.

**The least baseline of 1.2 K rests on `least-baseline.json` alone.** The shipped
rows of 8, 12, 0 and 0 K give the same results with any limit above 0 and up to
8 K, so no bundle vector or mutant can hold the value. No gate runs these replays: run them by
hand after any change to `baselineLow`, `mapped` or the rows.

From the repository root, using the `oce` installed by the pinned gate:

```sh
set -eu
bash .github/scripts/pinned-sources.sh check
oce=target/gate/oce-tools/bin/oce
bundle=faults/rtu/RTU-0002
fixtures=evidence/RTU-0002
namespace=urn:open-control-library:bundle:
scratch=$(mktemp -d)
mkdir "$scratch/positive" "$scratch/negative" "$scratch/limits"

# Change only the baseline literals in temporary copies of the shipped source.
sed -e '/^block base3 = /s/k = 0\.0)/k = 16.0)/' \
    -e '/^block base4 = /s/k = 0\.0)/k = 20.0)/' \
    "$bundle/graph.oce" > "$scratch/positive/graph.oce"
sed '/^block base3 = /s/k = 0\.0)/k = -4.0)/' \
    "$bundle/graph.oce" > "$scratch/negative/graph.oce"
sed -e '/^block base1 = /s/k = 8\.0)/k = 0.0)/' \
    -e '/^block base2 = /s/k = 12\.0)/k = 0.5)/' \
    -e '/^block base3 = /s/k = 0\.0)/k = 1.2)/' \
    -e '/^block base4 = /s/k = 0\.0)/k = 1.1999999999999997)/' \
    "$bundle/graph.oce" > "$scratch/limits/graph.oce"

emit() {
    "$oce" emit "$1/graph.oce" --namespace "$namespace" -o "$1/graph.cxf.jsonld"
}
emit "$scratch/positive"
emit "$scratch/negative"
emit "$scratch/limits"
"$oce" verify "$fixtures/commissioned-stages.json" \
    --subject "$scratch/positive/graph.cxf.jsonld" --out "$scratch/positive"
"$oce" verify "$fixtures/negative-row.json" \
    --subject "$scratch/negative/graph.cxf.jsonld" --out "$scratch/negative"
"$oce" verify "$fixtures/least-baseline.json" \
    --subject "$scratch/limits/graph.cxf.jsonld" --out "$scratch/limits"
```

| Subject | Expected `oce:canon1:` digest | Result |
|---|---|---|
| Shipped | `c554ea04094ead971bb35cbd72e861516982d6c0b775132a82f5d8cbd1640a57` | Stages 3 and 4: NO_EVAL |
| Positive | `3c96e0ca86ff9bf232ff5b63469bad5df638a8bd0b269372248096b66bd391b1` | 5/5 pass; a 13 K split clears on stage 3 and faults after 60 min on stage 4 |
| Negative | `aa2301ccc9093525d7d0c5f27b466fb7e884aba4798768856e37d991b1d7b131` | 1/1 passes; stage 3 is NO_EVAL despite having an in-range stage code |
| Limits | `99e7567a5c15f6eeac1303bb2030bcaac7cae158d3980c75979ea563075649c7` | 5/5 pass; the 1.2 K row is judged on both sides of its 25% threshold, and the rows of 0, 0.5 K and one step below 1.2 K are NO_EVAL |

## Challenge the fixtures

Swapping the two positive rows must fail three cases; capping eligibility at
stage 2 must fail all five. Neither mistake can be distinguished on the two
shipped zero rows. On the limits subject, a stage mapped from any baseline above
zero, the limit before
[#363](https://github.com/jscott3201/open-control-library/issues/363), must fail
the 0.5 K row and the row one step below 1.2 K. A stage mapped only *above* 1.2 K must
fail both cases of the 1.2 K row. Neither mistake shows on the shipped rows
either. Replay these supplemental mutants in the same shell:

```sh
for challenge in swap_higher_stage_rows eligibility_limited_to_two \
    mapped_above_zero mapped_only_above_the_least; do
    case "$challenge" in
        swap_higher_stage_rows) subject=positive cases=commissioned-stages failed=3 ;;
        eligibility_limited_to_two) subject=positive cases=commissioned-stages failed=5 ;;
        mapped_above_zero) subject=limits cases=least-baseline failed=2 ;;
        mapped_only_above_the_least) subject=limits cases=least-baseline failed=2 ;;
    esac
    dir="$scratch/$challenge"
    mkdir "$dir"
    cp "$scratch/$subject/graph.oce" "$dir/graph.oce"
    patch "$dir/graph.oce" < "$fixtures/$challenge.patch"
    emit "$dir"
    rc=0
    "$oce" verify "$fixtures/$cases.json" \
        --subject "$dir/graph.cxf.jsonld" --out "$dir" || rc=$?
    test "$rc" -eq 1
    jq -e --argjson failed "$failed" \
        '.passed == false and .body.totals.scenarios.fail == $failed' "$dir/receipt.json"
done
```

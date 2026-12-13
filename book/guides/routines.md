# Work out a cooling airflow setpoint

What should a cooling-only variable air volume (VAV) box request halfway
through its cooling range? Start with the zone state, then look at the
available airflow. These two independently authored Guideline 36-2018
references have separate tests. The examples don't run a controller.

## Is the zone cooling?

In the [zone-state card](../../routines/g36/zones/thermal/zone-state/card.md),
`cooling` is a Boolean, not a loop percentage. The `cooling` scenario supplies
heating and cooling fractions of 0 and 1: only `cooling` is true. In
`both-active`, the fractions are 0.2 and 0.8. Neither heating nor cooling
wins: `deadband` and `loop_conflict` are both true. The second is a library
diagnostic, not a Guideline 36 alarm.

## Calculate the occupied midpoint

The [airflow card](../../routines/g36/terminal-units/cooling-only/airflow-setpoint/card.md)
accepts that kind of Boolean separately from the loop fraction and group mode.
In its own `occupied-midpoint` scenario:

1. Translate occupied to this card's local `group_mode = 1`. Supply `cooling = true`
   and `cooling_loop = 0.5`. Do not copy another system's numeric mode codes.
2. Supply the already calculated occupied minimum of 0.2 and cooling maximum
   of 1.0 m³/s. Check that both are finite, nonnegative and in order.
3. At 285 K supply and 295 K zone temperature, `warm_supply_air` is false.
   The active limits remain 0.2 and 1.0. Interpolate:
   `0.2 + 0.5 × (1.0 − 0.2)` gives approximately **0.6 m³/s**.
   The exact floating-point expectation is `0.6000000000000001`.

Change only the supply temperature. At **295 K** (`temperature-equality`),
the midpoint still applies. At **295.001 K** (`warm-supply`), the warm flag
turns true and the setpoint falls to **0.2 m³/s**. The equality case catches
the mutant that uses `>=` instead of `>`.

## Check both examples

After [building the pinned tool](replay.md), run from the library root:

```sh
(
  for bundle in routines/g36/zones/thermal/zone-state \
    routines/g36/terminal-units/cooling-only/airflow-setpoint
  do
    target/gate/oce-tools/bin/oce verify "$bundle/vectors.json" \
      --subject "$bundle/graph.cxf.jsonld" --require-mutants-caught || exit $?
  done
)
```

The loop stops on the first failure. On success it exits 0 and prints two
receipts, each with `passed: true` and `body.status: "pass"`. Look at
`body.totals.scenarios.pass` for **8** zone scenarios and **13** airflow
scenarios, in that order. Each receipt shows `body.mutants.caught` and
`body.mutants.total` both equal to 1.

The host still needs coherent, valid inputs and
upstream ventilation logic. A missing limit is not a zero. Neither routine
provides damper control or safety interlocks. Both remain `reference` with
no deployment entry. The [catalog](../../routines/README.md) separates
these examples from planned coverage; later editions and open research
are not evidence for these results.

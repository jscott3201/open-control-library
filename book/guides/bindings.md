# Match building signals to a fault card

You see overlapping heating and cooling on AHU-7. Is that what the controller
**asked for**, or what the valves **did**? [AHU-0016](../../faults/ahu/AHU-0016/card.md)
answers the first question. If you have only position feedback, stop here:
it cannot establish what was commanded.

## Bind one air handler

Find AHU-0016 in the [fault index](https://jscott3201.github.io/open-control-library/registry.html). Read the card's
preconditions, inputs and deviations before using its severity. This is a
library rule (`g36: null`), not a numbered Guideline 36 fault.

Look up both inputs in the [AHU dictionary](../../points/ahu.points.json).
These illustrative building tags reproduce the `both_open` scenario:

| Site trend, scaled 0–1 | Dictionary name and graph input | Value to send |
| --- | --- | --- |
| `AHU7.HWV_CMD` = 0.20 | `Valve_Position_Command__Heating_Valve` | 20.0 percent |
| `AHU7.CHWV_CMD` = 0.30 | `Valve_Position_Command__Cooling_Valve` | 30.0 percent |

Both use the Brick class `Valve_Position_Command`. The suffix identifies
which valve is **part of this AHU**. Both entries are confirmed: the mapping is
reviewed, not your binding. Check the point list and sequence. A generic heating
or cooling demand is a different point and may never reach that valve. Neither
the trend name nor a class match proves the binding.
Record the actual point IDs and scale. **The host converts units before
sending values to the graph.** Multiply these fractions by 100; leave an
existing percent unchanged. The engine does not infer the trend's scale.
Use the full input names above, not the shorter labels `htg_vlv_cmd` and
`clg_vlv_cmd`. For an engine host, see [how names are qualified](../../SCHEMA.md#the-sequence-name-and-the-namespace).

## Decide whether to report a result

The host is the application supplying samples and interpreting the graph.
It must know the unit is occupied **or** the supply fan is running. Those
signals establish eligibility; they are not additional valve inputs.

| Situation | What to report |
| --- | --- |
| Unoccupied and fan stopped, or eligibility unknown | `NO_EVAL`. The card's `operating_states: all` does not waive its precondition. |
| Missing, stale, suspect or misaligned command | `NO_EVAL`. Zero would invent a closed valve; carrying a sample forward could invent overlap. |
| Both commands valid, heating at exactly 5% | The strict `> 5%` test fails. The overlap timer resets. |
| Both above 5% continuously for 900 seconds while eligible | `yFault` is true at the configured delay. Investigate the overlap. |

After a gap, don't credit unobserved minutes. One conservative host policy is
to begin a fresh run with valid samples and withhold a verdict until the needed
history is available. Even when both commands start high, the graph waits the
full delay. Keep a suppressed notification distinct from a negative result.

On an alarm, follow the [overlap playbook](../../playbooks/simultaneous-hc.md):
plot both commands together for 24 hours, check for intentional reheat and
compare feedback where available. Command overlap alone proves neither a
stuck valve nor energy savings.

## When the suffix names a role

[SYS-0005](../../faults/sys/SYS-0005/card.md) asks whether two sensors disagree.
In the [system dictionary](../../points/sys.points.json), `Sensor__primary`
and `Sensor__redundant` are roles. For example, record two distinct probes
in the same air stream and when they see the same conditions. A reading of
68 °F on one and 20 °C on the other is **zero** difference after conversion.
If they disagree, the alarm cannot identify the bad probe.

Tune for the pair: `drift_threshold` maps to `driftHigh.t`. The shipped 2.0
is for temperature differences in °C; the card specifies 5.0 percentage points
for a percent pair. Record the override and test the new boundary separately.
The original receipt covers only the original graph. For computed signals,
check the dictionary's derivation and [Open Control Ontology](https://github.com/jscott3201/open-control-ontology)
for extension terms; the host supplies the calculation.

Next: [Replay the valve example](replay.md).

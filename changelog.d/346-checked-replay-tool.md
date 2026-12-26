---
section: Removed
---
- Remove the gate's own Checked replay of all scenarios. `oce verify` of engine 0.14.0 runs each
  scenario in Checked execution itself, and finds the division by zero that the tool was tested
  with (#346).

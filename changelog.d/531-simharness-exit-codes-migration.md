---
section: Migration notes
---
- **Simulation harness:** A script that reads the exit code must take 3 as "a part of the rules was not
  replayed", and 1 only as an alarm: a refused input is 3 now, and a missing `ENERGYPLUS_PATH` or an
  EnergyPlus without a CSV is 2. Where 0 or 1 was accepted, keep that and fail on 2 and 3. If a plant
  has a loop that the harness does not read and that is accepted, name it with `--leave-out-loop` (#531).

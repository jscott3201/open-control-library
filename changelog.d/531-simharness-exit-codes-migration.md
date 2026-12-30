---
section: Migration notes
---
- **Simulation harness:** A script that reads the exit code must take 3 as "a part of the rules was not
  replayed", and must no longer take 1 for a refused input, a missing `ENERGYPLUS_PATH` or an
  EnergyPlus without a CSV. 1 is only an alarm now. Where 0 or 1 was accepted, keep that and fail on 2
  and 3; the end of the output says what was not replayed (#531).

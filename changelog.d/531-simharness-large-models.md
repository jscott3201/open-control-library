---
section: Fixed
---
- The simulation harness works out the equipment of each plant loop once, so a model with hundreds of
  loops takes less than a second and no longer up to a minute. It refuses more than 100,000 branches
  and components (#531).

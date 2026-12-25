---
section: Changed
---
- **Rule behaviour:** SYS-0004 reads `Demand_Override_Status` as every legitimate hold on the fan:
  demand, purge, planned start and run-on, the last two with a longest time that the site enters. A
  manual hold in the controller does not belong in it (#364).

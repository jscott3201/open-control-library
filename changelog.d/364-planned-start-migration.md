---
section: Migration notes
---
- **SYS-0004:** put an exhaust fan's planned start, purge and run-on in `Demand_Override_Status`,
  and enter a longest time for the planned start and for the run-on. Otherwise a fan that runs 07:00
  to 19:00 for hours of 08:00 to 18:00 alarms at 07:15 and 18:15 every day. Leave out manual holds
  and the controller's general override flag. If you do nothing, a forgotten hold that you feed
  today keeps hiding its fan (#364).

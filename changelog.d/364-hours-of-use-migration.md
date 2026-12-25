---
section: Migration notes
---
- **SYS-0003, SYS-0004, SYS-0008:** enter the hours of use; without them report NO_EVAL. Put an
  exhaust fan's planned start, purge and run-on in `Demand_Override_Status`, or a fan that runs
  07:00 to 19:00 for hours of 08:00 to 18:00 alarms at 07:15 and 18:15 every day. Leave manual holds
  out. If you do nothing, a fan on a 24-hour schedule stays silent. All IDs stay, but the three
  graph files have a new hash (#364).

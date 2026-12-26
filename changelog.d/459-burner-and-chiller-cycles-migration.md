---
section: Migration notes
---
- **HW-0004, TOWER-0002:** judge while a boiler or chiller runs and for 30 minutes after the last
  one stops, then report NO_EVAL and start fresh at the next run. The end of a cycle no longer
  starts the rule fresh, except after a run of less than 15 minutes. Enter a longer limit if your
  loop recovers more slowly. If both times would reach 60 minutes, report NO_EVAL. If you do
  nothing, a plant that cycles is never judged (#459).

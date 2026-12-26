---
section: Migration notes
---
- **HP-0001 and HP-0003:** report a quiet HP-0001 as NO_EVAL until the run was judged for the
  whole `alarm_delay`. For HP-0003, enter whether the unit has auxiliary heat and read its status.
  In heating, while it runs, for `alarm_delay` after it, or if it cannot be read, report a quiet
  result as NO_EVAL and go on feeding the rule. If you do nothing, both rules read as healthy
  where they cannot see the fault (#366).

---
section: Changed
---
- **Rule behaviour:** Readings that miss the time between two defrosts make them look like one long
  defrost, and HP-0002 alarmed on a sound unit. An alarm is now NO_EVAL after readings further apart
  than that time, or than 300 s while it is not entered (#495).

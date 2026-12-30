---
section: Migration notes
---
- **CHW-0002, CHW-0003, HW-0006, HW-0008:** From the stop command until the plant has settled, make a
  frame on the sample instants only, with the last settled values, and never use a reading of that
  time. Then the host reads every input again, also one that it otherwise receives only on a change.
  The first frame for a reading comes with the last of them, and the verdict is NO_EVAL until that
  frame. The cards say when an alarm shows late, goes out over a stop and comes back (#534).

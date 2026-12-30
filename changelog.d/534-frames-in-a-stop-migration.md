---
section: Migration notes
---
- **CHW-0002, CHW-0003, HW-0006, HW-0008:** From the stop command until the plant has settled, make a
  frame on the sample instants only, with the last settled values, and never use a reading of that
  time. When that time ends, the host reads every input again, also one that it otherwise receives
  only on a change, and the first frame for a reading waits for all of them. If the flat window ends
  in that time, the alarm can come a day after the stop. The cards say when an alarm can go out
  (#534).

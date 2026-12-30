---
section: Migration notes
---
- **CHW-0002, CHW-0003, HW-0006, HW-0008:** In a stop and until the plant has settled, make a frame on
  the sample instants only, with the last settled values, and never use a reading of that time. Then
  read every input again, also one sent only on a change. The first frame for a reading comes with the
  last of them; until then the verdict is NO_EVAL and a new stop goes on with the one before. The cards
  say when an alarm shows late or not at all, goes out and comes back (#534).

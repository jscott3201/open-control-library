---
section: Migration notes
---
- **CHW-0002, CHW-0003, HW-0006, HW-0008:** In a stop and until the plant has settled, make a frame on
  the sample instants only, with the last settled values, and never use a reading of that time. Then
  read every input again, also one sent only on a change. The first frame for a reading comes when all
  were read, with the last reading of each; until then the verdict is NO_EVAL and a new stop goes on
  with the one before. The cards say when an alarm shows late, fails to show or goes out (#534).

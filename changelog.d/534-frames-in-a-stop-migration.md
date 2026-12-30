---
section: Migration notes
---
- **CHW-0002, CHW-0003, HW-0006, HW-0008:** From the stop command until the plant has settled, make a
  frame on the sample instants only, with the last settled value of each input. Never use a reading of
  that time, also not after it. An alarm that falls due in it shows at the first reading after it, but
  if the flat window ends in it, the alarm delay starts only at the next frame, and the alarm can come
  a day after the stop (#534).

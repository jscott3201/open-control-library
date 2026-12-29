---
section: Migration notes
---
- **HP-0002, TOWER-0003, AHU-0004, FCU-0001:** Enter the longest delivery delay (0 if you stamp on
  receipt, but see #533). Send each frame the set time plus this delay after the time it carries. Do not use a
  reading that takes longer than this delay to arrive; count and show such readings. Of two readings
  with one time, use the one that arrived later; of a read and a notification, take the read first, so
  the notification stands. Apply host gates and other inputs by the time a frame carries (#509).

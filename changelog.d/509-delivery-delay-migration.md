---
section: Migration notes
---
- **HP-0002, TOWER-0003, AHU-0004, FCU-0001:** Enter the longest delivery delay (0 if you stamp on
  receipt). Send each frame the set time plus this delay after the time it carries. Do not use a reading
  that arrives longer than this delay after its own time; count such readings and show the number. Of
  two readings with one time, use the one that arrived later, except a read and a notification: the
  read counts first. Apply host gates and other inputs by the time that a frame carries (#509).

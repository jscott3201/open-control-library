---
section: Migration notes
---
- **HW-0001, HP-0002, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009, PMP-0004:**
  Nothing changes until the site confirms three things: answers and notifications carry the time of a
  device clock, a notification has the time at which the value changed, and the most that these clocks
  can differ. Then a notification that is later than the answer by more than that explains nothing.
  Your own stamp is never such a time (#541).

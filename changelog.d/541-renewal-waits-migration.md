---
section: Migration notes
---
- **HW-0001, HP-0002, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009, PMP-0004:**
  If your host renews a change-of-value subscription, do not do it at once when a re-read differs from
  the held value. Wait until the delivery delay after the arrival of that answer is over. The device
  answers a renewal with a notification of its value, which could explain the answer and hide a
  lost change (#541).

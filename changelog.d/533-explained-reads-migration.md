---
section: Migration notes
---
- **HW-0001, HP-0002, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009, PMP-0004:**
  When a re-read differs from the held value, wait the delivery delay after the time of the answer. If a
  notification with that time or a later one, that arrived after you asked, reports the same value by
  then, count the old value as read up to the answer and use both readings. If none does, a change was
  lost (#533).

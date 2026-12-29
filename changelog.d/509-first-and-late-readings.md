---
section: Changed
---
- **Rule behaviour:** HP-0002, TOWER-0003, AHU-0004, FCU-0001: for a value on a change the host
  subscribes, then reads, and is NO_EVAL until the answer. After a late notification or a re-read
  without an answer, the held value counts as read only to the last confirmed reading (#509).

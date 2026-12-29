---
section: Changed
---
- **Rule behaviour:** Where HP-0002, TOWER-0003, AHU-0004 or FCU-0001 gets its value on a change, the
  host subscribes, then reads, and is NO_EVAL until the answer. A late notification is a lost change.
  After it, or a re-read without an answer, the held value is not read (#509).

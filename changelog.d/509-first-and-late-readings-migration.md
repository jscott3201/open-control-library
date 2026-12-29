---
section: Migration notes
---
- **HP-0002, TOWER-0003, AHU-0004, FCU-0001:** On a change-of-value point, subscribe first, then read:
  that read is the first reading. After a notification that comes too late, read again at once. After
  such a notification, or a re-read without an answer, count the gap from the last confirmed reading.
  Count and show the notifications that repeat the held value. Count the readings replaced by a later
  one with the same time (#509).

---
section: Migration notes
---
- **HP-0002, HW-0001, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009, PMP-0004:** If the status
  comes by change of value, report every change and read it again at least as often as the card's limit
  on gaps: the one for an alarm, or for a quiet result if you use that. If a re-read differs, the time
  since the last confirmed reading is a gap (but see #533). A re-read without an answer confirms
  nothing. If a change can be swallowed, count each notification and re-read as one polled reading (#509).

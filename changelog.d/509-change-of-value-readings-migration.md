---
section: Migration notes
---
- **HP-0002, HW-0001, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009, PMP-0004:** If the status
  comes by change of value, report every change and read it again at least as often as the card's limit
  on gaps. If a re-read differs or fails, count the time since the last confirmed reading as a gap.
  Otherwise treat each notification as one polled reading (#509).

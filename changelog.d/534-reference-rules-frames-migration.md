---
section: Migration notes
---
- **CHW-0002, CHW-0003, HW-0006, HW-0008, SYS-0009:** A host that sent a frame only for each reading
  adds one on every whole multiple of the window (604800, 259200, 259200, 604800 and 7200 s as
  shipped) with the last reading at or before it. In a stop of the plant that frame carries the last
  settled values on the first four; SYS-0009 has `equip_active`. A host that framed only on a timer
  replaces those frames: one on every sample instant and one for each reading (#534).

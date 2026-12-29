---
section: Migration notes
---
- **CHW-0002, CHW-0003, HW-0006, HW-0008, SYS-0009:** A host that sent a frame only for each reading
  adds one on every whole multiple of the window (604800, 259200, 259200, 604800 and 7200 s as shipped)
  with the last reading at or before it, and in a stop of the plant with the last settled values. A
  host that framed only on a timer adds one for each reading (#534).

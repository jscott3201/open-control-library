---
section: Migration notes
---
- **HW-0001, HP-0002, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009, PMP-0004:** A host that sent
  a frame only for each reading must add one on every sample instant, with the last reading at or
  before it. A host that framed only on a timer replaces those frames: one on every sample instant and
  one for each reading. A frame made only for the instant is not a new reading: do not count it in the
  test for gaps. A verdict near the limit can differ from before (#513).

---
section: Migration notes
---
- **RTU-0003, RTU-0004 and RTU-0011:** bind `comp_status` to all compressors and, for RTU-0003 and
  RTU-0011, `htg_status` to all heat stages. For RTU-0003, enter whether the unit has reheat and
  whether it is a heat pump, and the points that show reheat, mode and defrost. If one is missing,
  report NO_EVAL while a compressor runs. If you do nothing, healthy units with two compressors,
  with reheat or with a heat pump keep alarming (#366).

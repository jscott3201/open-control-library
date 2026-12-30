---
section: Migration notes
---
- **All rules with more than one input:** At a start, give 0, false or another stand-in only where the
  card says it (AHU-0023, AHU-0024, SYS-0008). Else make the first frame when every input has a
  reading made since the start, with NO_EVAL until then. On CHW-0002, CHW-0003, HW-0006 and HW-0008
  these first readings come from a settled plant. A 0 for the load gave CHW-0002 a false alarm for six
  days (#534).

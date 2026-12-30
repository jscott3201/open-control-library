---
section: Migration notes
---
- **All rules with more than one input:** A host that gave the rule 0, false or another stand-in for
  an input without a reading at a start does so only where the card says it (AHU-0023, AHU-0024,
  SYS-0008). Else it makes the first frame when every input has a reading and shows NO_EVAL until
  then. A 0 for the load gave a false alarm for six days on CHW-0002 (#534).

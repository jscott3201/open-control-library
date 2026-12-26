---
section: Migration notes
---
- **CHW-0001, CHW-0005, CHW-0006, HP-0004, HP-0005, HP-0006, HW-0002, HW-0012, HX-0001, RTU-0003,
  RTU-0008, RTU-0009:** keep feeding these rules while the machine settles after a start or a
  change, and hide only the verdict. **FPB-0004, FPB-0005, PMP-0006, RTU-0007:** the same after a
  change, but a start is a fresh start. Enter the settling time where the card gives none; without
  it the verdict is NO_EVAL. If you start them fresh each time, they can miss their faults for good
  (#459).

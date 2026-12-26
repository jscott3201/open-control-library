---
section: Changed
---
- **Rule behaviour:** HW-0011's `yTemperatureUnstable` can now stay true through a steady swing that
  made it drop out for single frames before. In one test case 0.13.0 dropped it for one 60 s frame
  every 8 minutes (#346).

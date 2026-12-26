---
section: Changed
---
- **Rule behaviour:** Report NO_EVAL for AHU-0031 at the lowest setpoint of a reset, where it
  alarmed after 30 minutes at low load. A fan that keeps the pressure high there, such as a drive in
  hand, is still judged if its speed feedback shows it above minimum speed (#365, #446).

---
section: Changed
---
- **Rule behaviour:** SYS-0003, SYS-0004 and SYS-0008 read `Occupied_Mode_Status` as the hours when
  the space is meant to be in use, which the site enters, not the schedule that drives the fan or the
  lights. A fan or lights left on a 24-hour schedule can now alarm (#364).

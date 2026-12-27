---
section: Migration notes
---
- **VFD-0002, VFD-0003, VFD-0004:** Report NO_EVAL yourself while the drive is in an approved
  bypass, as for VFD-0001, and start the rule fresh when the drive is back in remote automatic
  control. VFD-0005 does not suppress them there. Without this, a drive in bypass whose enable
  stays on alarms on VFD-0002 after 15 min if its speed reads 0%, and on VFD-0003 if it reads
  100%, when the loop is off its setpoint (#367).

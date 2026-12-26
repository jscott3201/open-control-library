---
section: Migration notes
---
- **VFD-0001, RTU-0002:** start the rule fresh when a suppression ends: VFD-0001 after VFD-0005 and
  whenever the drive returns to remote automatic control, RTU-0002 after RTU-0003. Meanwhile show
  "suppressed by" and the name of that rule, not "cleared". If you do nothing, readings from the
  suppressed time count into the delay, and a healthy unit can alarm (#459).

---
section: Fixed
---
- HW-0005, HW-0006, VFD-0002 and the pump playbook no longer size a saving from the cube of speed
  across a changed setpoint or minimum. They ask for measured power before and after. PMP-0001 to
  PMP-0003 use the cube only without a meter, and call it an estimate (#367).

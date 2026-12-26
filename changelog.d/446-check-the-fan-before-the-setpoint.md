---
section: Added
---
- The missing-reset playbook first checks for AHU-0031 that the fan follows its setpoint. A drive in
  hand, a bypass or a loop in manual raises the alarm too, and a lower setpoint does not help. It
  also treats a lower limit left at the old setpoint as a fault, not as a working reset (#446).

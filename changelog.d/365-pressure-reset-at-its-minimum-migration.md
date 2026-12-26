---
section: Migration notes
---
- **AHU-0031:** enter whether the duct pressure setpoint is reset and its lowest value, from
  commissioning or else the controller's lower limit. Then run AHU-0024 too: only it finds a limit
  left at the old fixed setpoint. Read fan speed feedback, never the command, and enter its minimum,
  or a drive in hand is not found there. Without a lowest value report NO_EVAL. If you do nothing, a
  reset at rest keeps alarming (#365, #446).

---
section: Migration notes
---
- **AHU-0031:** enter whether the duct pressure setpoint is reset, its lowest value, and the trim
  step and interval that the design intends, never read from the controller. Bind fan speed
  feedback, never the command, and enter its minimum, or a drive in hand is not found at the lowest
  value. If that value is the controller's limit, run AHU-0024 too: it finds a limit left at the old
  setpoint, unless one sample of the day differs by 62 Pa or more (#365, #446).

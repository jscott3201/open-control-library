---
section: Changed
---
- **Rule behaviour:** CHW-0004 with only the motor current of the chiller is NO_EVAL at every flow
  until the site has entered how far it reads too high. A controller's part load counts as current
  until it is checked. A healthy loop alarmed when the current read high (#367).

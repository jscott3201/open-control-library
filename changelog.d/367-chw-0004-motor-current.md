---
section: Changed
---
- **Rule behaviour:** CHW-0004 with only motor current is NO_EVAL at every flow until the site has
  entered how far it reads too high, and while more than one chiller runs. A controller's part
  load counts as current until it is checked. A healthy loop alarmed when the current read high
  (#367).

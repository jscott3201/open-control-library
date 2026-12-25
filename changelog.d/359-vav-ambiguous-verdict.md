---
section: Fixed
---
- **Rule behaviour:** VAV-0010 marks the zone temperature `ambiguous`, not `invalid_while_active`.
  Keep evaluating VAV-0003 and VAV-0008 meanwhile: a zone kept at another setpoint than its neighbors,
  or a box out of capacity, trips it as easily as a drifting sensor. IDs are unchanged (#359).

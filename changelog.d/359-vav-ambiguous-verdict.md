---
section: Fixed
---
- **Rule behaviour:** VAV-0010 marks the zone temperature `ambiguous` instead of
  `invalid_while_active`. Keep evaluating VAV-0003 and VAV-0008 while it is active: a box out of
  capacity trips it as easily as a drifting sensor. IDs are unchanged (#359).

---
section: Fixed
---
- **Rule behaviour:** RTU-0003 no longer suppresses RTU-0004, which reads neither supply nor
  mixed air, so a drifting mixed air sensor cannot hide a valid economizer alarm. No rtu rule
  checks the outdoor air sensor that RTU-0004 reads. IDs are unchanged (#359).

---
section: Migration notes
---
- **Alarms and settings under AHU-0039, FCU-0006, FPB-0001 or TOWER-0004:** close an open alarm; the
  new rule raises it again if the mismatch lasts. Copy a suppression to the rule of the direction it
  was meant for, or to both. Copy only times that the site chose, not old defaults:
  `start_proof_time` to the start rule's `start_proof_time`, `stop_proof_time` to the stop rule's
  `command_off_time`. Leave `stop_mismatch_time` at 15 s (#209, #241).

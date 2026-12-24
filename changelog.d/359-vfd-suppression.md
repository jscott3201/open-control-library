---
section: Fixed
---
- **Rule behaviour:** VFD-0005 also suppresses VFD-0001 on the same drive: in bypass or local
  control a drive does not follow its command. Start VFD-0001 fresh when the drive returns, or its
  held `yFault` outlasts VFD-0005 until the speed catches up. IDs are unchanged (#359).

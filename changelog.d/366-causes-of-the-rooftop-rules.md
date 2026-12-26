---
section: Fixed
---
- The card of RTU-0004 no longer blames a stuck damper, which the rule cannot see because it reads
  the command. The card of RTU-0003 no longer blames a heater without heat, and a compressor
  without refrigerant only where fan heat exceeds 1 K; RTU-0011 sees both (#366).

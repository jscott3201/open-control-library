---
section: Changed
---
- **Rule behaviour:** RTU-0004 on a unit that also locks free cooling out on enthalpy or on the
  difference to return air is NO_EVAL while that condition forbids free cooling, and always if you
  cannot read it. Start the rule fresh when it ends. Such healthy units alarmed. IDs are unchanged (#205).

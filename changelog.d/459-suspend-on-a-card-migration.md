---
section: Migration notes
---
- **All fault rules:** where a card says "suspend", report NO_EVAL and start the rule fresh
  afterwards, unless the card says that it runs on. If you stop feeding a rule and then go on with
  the same state, the pause counts into the delays, and a healthy unit can alarm (#459).

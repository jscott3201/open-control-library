---
section: Migration notes
---
- **HW-0001:** Enter the shortest times that each burner stays on and off. No two readings that
  the rule really used may be further apart than the shorter one; polls and frames on separate
  timers can add up. Show a quiet result as NO_EVAL until the times are entered, while readings
  are slower, and for 4800 s after the last long gap, plus two frame intervals if you frame faster
  than every 300 s. Keep the alarms (#367).

---
section: Migration notes
---
- **AHU-0004, FCU-0001:** Clean the mode by the cleaning rule on the card, not by a debounce, and show the count.
  Give the rule each reading the set time (30 s) late. A dropout is sure to go only if its length plus
  twice the longest gap between readings is at most the set time: 10 s needs readings within 10 s. With
  readings more than half the set time apart (15 s) nothing goes, and an alarm can be flicker (#500).

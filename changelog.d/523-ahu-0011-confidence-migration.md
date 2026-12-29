---
section: Migration notes
---
- **AHU-0011:** Read `confidence` again; it is MEDIUM now. Before you act on the alarm, compare the
  outdoor sensor of the rule with a reference reading: one that reads low gives it on a healthy
  unit. The verdict and the bindings stay the same (#523).

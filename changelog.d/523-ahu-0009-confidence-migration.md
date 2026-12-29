---
section: Migration notes
---
- **AHU-0009:** Read `confidence` again; it is MEDIUM now. Before you act on the alarm, compare the
  outdoor sensor of the rule with a reference reading: one that reads high gives it on a healthy
  unit. The verdict and the bindings stay the same (#523).

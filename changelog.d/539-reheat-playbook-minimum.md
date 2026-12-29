---
section: Fixed
---
- Before the minimum is lowered, `vav-min-flow-reheat` checks air changes and room pressure, the
  lowest measurable airflow, the heating load and the make-up air, not ventilation alone. VAV-0006
  quotes it so. `simultaneous-hc` no longer calls a mode transition NO_EVAL for FCU-0007 (#539).

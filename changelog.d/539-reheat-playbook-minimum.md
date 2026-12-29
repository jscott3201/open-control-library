---
section: Fixed
---
- The `vav-min-flow-reheat` playbook checks the lowest measurable airflow, the heating load and the
  make-up air first. Before, it lowered the minimum to the ventilation figure alone, and VAV-0006
  quoted that. `simultaneous-hc` no longer calls a mode transition NO_EVAL for FCU-0007 (#539).

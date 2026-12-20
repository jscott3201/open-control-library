---
section: Changed
---
- **Breaking (identity):** Guard VAV-0004's divisor before the division, on `ySetpointOk`,
  so a host in Checked execution no longer has a frame refused at a zero airflow setpoint.
  Outputs are otherwise unchanged (#322).

---
section: Changed
---
- **Breaking (identity):** Guard VAV-0004's divisor before the division, on `ySetpointOk`, so
  a host in Checked execution no longer has a frame refused at a zero airflow setpoint. Every
  output is unchanged for every input (#322).

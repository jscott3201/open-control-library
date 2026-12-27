---
section: Changed
---
- **Rule behaviour:** `chiller_load` of CHW-0004 is the load of the whole loop, no longer that of
  the lead chiller. One of two equal chillers at 50% is a loop at 25%, where a healthy plant can
  alarm. With only one chiller's load, the verdict is NO_EVAL while another runs (#367).

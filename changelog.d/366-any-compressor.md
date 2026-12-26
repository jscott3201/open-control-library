---
section: Changed
---
- **Rule behaviour:** `comp_status` of RTU-0003, RTU-0004 and RTU-0011 means any compressor of the
  unit, and `htg_status` of RTU-0003 and RTU-0011 any heat stage. With one of two compressors bound,
  RTU-0003 alarmed on a healthy unit after 30 minutes. It does not find one dead compressor of two
  (#366).

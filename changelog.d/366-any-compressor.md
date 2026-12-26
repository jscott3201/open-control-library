---
section: Changed
---
- **Rule behaviour:** For RTU-0003, RTU-0004 and RTU-0011, `comp_status` means any compressor of
  the unit and `htg_status` any heat stage. With one of two compressors bound, RTU-0003 alarmed on
  a healthy unit after 30 minutes. RTU-0003 does not find one dead compressor of two (#366).

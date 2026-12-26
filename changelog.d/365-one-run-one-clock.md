---
section: Changed
---
- **Rule behaviour:** A planned run of AHU-0018 goes on until the fan is proven off for 5 minutes,
  one of AHU-0026 until the damper is shut as long, and both end when occupancy begins. A flag that
  drops or one false status does not restart the longest time, so a fan on all night is found
  (#365).

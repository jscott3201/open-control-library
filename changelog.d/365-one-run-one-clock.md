---
section: Changed
---
- **Rule behaviour:** A planned run of AHU-0018 goes on until the fan is proven off, one of AHU-0026
  until the damper is shut, and both end when occupancy begins. A mode flag that drops or changes
  does not restart the longest time, so a fan that is on all night is found (#365).

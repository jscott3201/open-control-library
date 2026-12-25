---
section: Changed
---
- **Rule behaviour:** VAV-0002 reads `Satisfied_Zone_Fraction` as the share of the other zones in
  the occupied mode, with the judged zone in neither count. It can now alarm in a loop of four or
  five zones, where the share of all zones cannot pass its 0.8 threshold (#364).

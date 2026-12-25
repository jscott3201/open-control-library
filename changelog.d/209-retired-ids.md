---
section: Added
---
- `retired-ids.json` lists each fault ID that is no longer in use, the release that retired it and
  the rules that replace it. The data package has it as `RETIRED_IDS`. The lint keeps an ID from
  being reused and refuses a gap in a family's numbers (#209).

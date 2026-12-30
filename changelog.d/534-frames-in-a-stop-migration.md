---
section: Migration notes
---
- **CHW-0002, CHW-0003, HW-0006, HW-0008:** A host that made a frame for each reading in a stop of the
  plant makes none for them until the plant has settled again. Keep the frame on each sample instant,
  with the last settled values of both inputs. The first reading after that gets its frame. An alarm
  that falls due in the stop shows there (#534).

---
section: Migration notes
---
- **Do not change engine or library alone:** stop the host, replace both (engine 0.14.0 and this
  release), fetch every bundle again and start fresh. Only `oce fetch` refuses a wrong pair. A host
  that loads graphs itself gets no refusal and the same content id: compare `engine_version` in
  `registry.json` with your engine. No snapshot is carried over; apply each card's start-up wait. Add
  `"provided": []` to `host` in stored `oce/bind/v1` requests (#346).

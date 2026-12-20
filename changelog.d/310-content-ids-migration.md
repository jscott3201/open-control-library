---
section: Migration notes
---
- **All 139 bundles:** Replace each stored `verified.content_id` and `engine_version` with the
  new ones in [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json);
  receipt ids move too. The [table](https://github.com/jscott3201/open-control-library/blob/main/docs/releases/v0.3.1-content-ids.md)
  maps each old id to its new one. For the 121 moved by the engine alone, logic, outputs and
  parameters are unchanged. The 18 with new logic follow their own notes; the eight counters
  change again with #285. Point-mapping changes since v0.3.0 have their own entries (#310).

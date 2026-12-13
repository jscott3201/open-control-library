---
section: Migration notes
---
- Rebind each host input by family: match its old key to the new `label` once, then store `name`. Follow direct zone imports. Rename dataset manifest `mappings` keys to the new names; keep source `column` values. Use the entry unit and check ownership and role pairing before replay.
  [137 rules](https://github.com/jscott3201/open-control-library/issues/123#issuecomment-7677052115): AHU 39, CHW 9, ERV 5, FCU 7, FPB 6, HP 8, HW 12, HX 3, PMP 6, RTU 11, SYS 10, TOWER 6, VAV 10, VFD 5, ZONE 0 (#198).

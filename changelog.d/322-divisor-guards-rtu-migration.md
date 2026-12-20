---
section: Migration notes
---
- **RTU-0005, RTU-0006:** `verified.content_id`, `verified.spec_id` and `verified.mutants`
  change (each gains a `denominator_branches_swapped` mutant), as do their file digests in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json),
  which has the new IDs. Point bindings, parameters and outputs are unchanged, except that
  frames a host in Checked execution saw refused are now accepted: that is the fix (#322).

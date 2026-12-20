---
section: Migration notes
---
- **ERV-0001:** `verified.content_id`, `verified.spec_id` and `verified.mutants` change (it
  gains a `denominator_branches_swapped` mutant), as do its file digests in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json),
  which has the new IDs. Point bindings, parameters and outputs are unchanged, except that
  frames a host in Checked execution saw refused are now accepted: that is the fix (#322).

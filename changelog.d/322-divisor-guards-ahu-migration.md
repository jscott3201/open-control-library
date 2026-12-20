---
section: Migration notes
---
- **AHU-0006, AHU-0021, AHU-0030:** `verified.content_id`, `verified.spec_id` and
  `verified.mutants` change (each gains a `denominator_branches_swapped` mutant), as do
  their file digests in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json),
  which has the new IDs. AHU-0006's scenario `zero_denominator_infinite_fraction_silent` is
  now `zero_denominator_divide_guard`. Point bindings, parameters and outputs are unchanged,
  except that frames a host in Checked execution saw refused are now accepted: that is the
  fix (#322).

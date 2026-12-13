# Changelog fragments

For every change to a rule, a vector, a format, a tool or a published claim,
add `<issue>-<short-slug>.md` here instead of editing `[Unreleased]`.
Use lowercase letters, digits and hyphens. Give each change its own slug.
Every library fragment needs an issue. Name changed rules by ID and tell
consumers what changes for them. For bulk changes, split the list by
equipment family across fragments, or give the count and link directly to
the issue's table of rule IDs with an absolute URL.

```markdown
---
section: Changed
---
- **Engine pin:** Advance `ENGINE_PIN` to `df80f1f7` for `oce fetch`.
  All verified bundle identities stay the same (#185).
```

Choose one section, in release order: `Migration notes`, `Security`,
`Added`, `Changed`, `Deprecated`, `Removed`, `Fixed`. Within a section,
entries sort by issue number then slug.

Write one Markdown bullet starting with `- `, indent continuation lines
two spaces and end with one newline. Cite the issue as `(#N)`. Keep the
entry to 300 characters (500 for migration notes). A wrapped line break
and its indentation count as one space; links count by visible text.
Use absolute links (`https://github.com/...`): relative paths break in
GitHub Releases.

## Markers

Use one marker per change so readers know what to update. Separate distinct
changes in the same PR into their own fragments.

- **Breaking (identity):** a rule's `verified.content_id` changes (PR #172,
  daily reset graphs). This wins over **Rule behaviour:** for the same edit.
- **Breaking (format):** incompatible point dictionary, `registry.json`, card, vector or receipt
  schema changes (PR #188), or Cargo data package breaks (`Cargo.toml`,
  `src/lib.rs`; PR #179). Update readers.
- **Breaking (dictionary):** rename or remove a canonical point in
  `points/*.points.json` or a term in `routines/ontology/ocl-vocabulary.ttl`.
  Forgejo PR #75 removed `occ_sensor` as a canonical SYS entry (it kept
  an alias). The Brick rename (GitHub #198) requires remapping bindings.
- **Rule behaviour:** behaviour or host contracts change with unchanged IDs
  (PR #175, eligibility contracts), including semantic shifts at a pin advance.
- **Engine pin:** `ENGINE_PIN` advances (PR #181). If IDs move, add a separate
  **Breaking (identity):** fragment.
- **Dictionary:** additive points or terms (PR #172 added `local_day`), and
  metadata corrections that preserve canonical names, such as replacement
  classes or quantity kinds at a pin advance. Flag changes for consumers
  that match literal metadata.

Leave general entries and vector or mutant additions proving unchanged
behaviour unmarked (PRs #153–#163). Every breaking marker requires a matching
`<issue>-<slug>-migration.md` under `Migration notes` describing the action
to take. For identity changes, name the rules or families, say whether outputs
or point bindings changed or only `verified.content_id`, and link to
[`registry.json`](https://github.com/jscott3201/open-control-library/blob/main/registry.json)
for the new IDs instead of pasting digests.

## Check and preview

Run `python3 scripts/changelog.py check` and `python3 scripts/changelog.py preview`.
Review citations, markers and migration steps alongside the preview.
The [release procedure](../AGENTS.md#release) assembles the fragments.

Normally omit `commit:`. Assembly links to the first-parent commit that
introduced the fragment on `development`. For backfills, add `commit:`
after `section:` with the original merge SHA (7–40 lowercase hex digits;
prefer all 40). Pins take precedence and are checked against mainline
history in a full clone. On a branch cut from `development`, run
`python3 scripts/changelog_pin_commits.py --dry-run` to find unambiguous
issue matches; omit `--dry-run` to write them. Library squash titles usually
carry only the PR number, which the script ignores. Matches are rare, so
set backfill pins by hand after checking the history.

The changelog scripts and tests under `scripts/` are adapted from
[rusty-bacnet](https://github.com/jscott3201/rusty-bacnet/tree/dev/scripts)
via [open-control-ontology](https://github.com/jscott3201/open-control-ontology/pull/24).
Copyright (c) 2026 Justin Scott <jscott3201@gmail.com>.
See [LICENSE-MIT](../LICENSE-MIT) for the permission notice and disclaimer.

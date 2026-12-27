# Changelog fragments

For every change to a rule, a vector, a format, a tool or a published claim,
add `<issue>-<short-slug>.md` here instead of editing `[Unreleased]`.
Use lowercase letters, digits and hyphens. Give each change its own slug.
Every library fragment needs an issue. Name changed rules by ID and tell
consumers what changes for them. For bulk changes, split the list by
equipment family across fragments, or give the count and link directly to
the issue's table of rule IDs with an absolute URL. A count does not do for
content IDs that move: see [Content IDs](#content-ids).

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

- **Breaking (identity):** a rule's or routine's `verified.content_id` changes
  (PR #172, daily reset graphs), or the rule is removed. This wins over
  **Rule behaviour:** for the same edit. The gate checks these entries: see
  [Content IDs](#content-ids).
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

## Content IDs

The gate fails when a pull request moves or removes a content ID, of a fault
rule or a routine, that no new `**Breaking (identity):**` entry names. It
compares the merge base with the result, so an ID that moved and moved back
needs no entry. An added ID is only listed. These two forms count:

```markdown
- **Breaking (identity):** AHU-0017, AHU-0022 and HW-0003 judge only while the
  fan runs (#N).
- **Breaking (identity):** Engine pin `0123abcd` to `4567cdef` moves 143 content
  ids. No rule changes its logic (#N).
```

- **Start with the IDs,** each one in full, joined by commas and "and". The
  marker says that content IDs move, and the entry counts for the IDs that it
  starts with. Nothing after them is read: an ID later in the text does not
  count, and no wording takes back an ID of the list. So leave out a rule whose
  ID stays. A range ("AHU-0017 to AHU-0022") and a family do not count. Use more
  fragments for a long list.
- **For an engine pin, one entry covers every ID that moves with the engine
  alone.** It gives the old pin, the new pin and the number of IDs that moved,
  without those that were added or removed. When it is missing or wrong, the gate
  prints the right line. A rule whose own graph or parameters changed too needs
  an entry of its own: the gate compares the text of `graph.oce`, without records
  and comments.
- **The entry is new in the same pull request.** One that was there before does
  not count for a second move, so leave it and add a fragment. When it is gone, an
  entry in the same fragment, or else one that cites the same issue, is taken for
  the old one after an edit. That counts only for the IDs that the edit adds.
- **The release notes will have it.** An entry in a comment, in a code block, in a
  fragment that `scripts/changelog.py` refuses or leaves out, or in the section
  of a version that is released does not count.

`python3 tools/lint/content_id_moves.py` lists what moved, in the gate's
environment (`target/gate-venv/bin/python3`). Its second part compares with the
last release tag, and the release notes take their table of content IDs from it.
Every ID in that table needs an entry since the tag, in a fragment or in
`CHANGELOG.md`:

- Correct an entry that the second part lists because the ID did not move since
  the tag.
- Each pull request that moved IDs with the engine pin alone needs its own entry
  for the pin, so do not merge two of them into one.
- An edit of a graph can move no ID, such as another order of its lines. If the
  engine pin moves that ID too, before or after the edit, the rule needs an entry
  of its own. The gate asks for it in the later of the two pull requests.

The gate proves that a move was named, not that it was right. The review judges
the change.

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

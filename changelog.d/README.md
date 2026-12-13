# Changelog fragments

For every change to a rule, a vector, a format, a tool or a published claim,
add `<issue>-<short-slug>.md` here instead of editing `[Unreleased]`.
Use lowercase letters, digits and hyphens. Give each change its own slug.
Name changed rules by ID. Tell consumers what changes for them.

```markdown
---
section: Changed
---
- **Engine pin:** Advance `ENGINE_PIN` to `df80f1f7` for `oce fetch`.
  All verified bundle identities stay the same (#185).
```

Choose one section, in release order: `Migration notes`, `Security`,
`Added`, `Changed`, `Deprecated`, `Removed`, `Fixed`. Within a section,
entries sort by issue number then slug, with issue-less entries last.

Write one Markdown bullet starting with `- `, indent continuation lines
two spaces and end with one newline. Cite the issue as `(#N)`. Keep the
entry to 300 characters (500 for migration notes). A wrapped line break
and its indentation count as one space; links count by visible text.
Use absolute links (`https://github.com/...`): relative paths break in
GitHub Releases.

## Markers

Start the bullet with the relevant marker so readers can decide what to
update or recheck:

- **Breaking (identity):** a rule's `verified.content_id` or another pinned
  identity changes. Consumers must review and update their pins.
- **Rule behaviour:** logic, thresholds or vectors change. Recheck expected
  results even when the identity stays the same.
- **Engine pin:** `ENGINE_PIN` advances. Use that revision to replay bundles.
- **Dictionary:** points or vocabulary change. Review point mappings.

Leave general entries unmarked. For every breaking change also add
`<issue>-<slug>-migration.md` under `Migration notes`, explaining who is
affected and what to replace or revalidate.

## Check and preview

Run `python3.12 scripts/changelog.py check` and `python3.12 scripts/changelog.py preview`.
Review citations, markers and migration steps alongside the preview.
The [release procedure](../AGENTS.md#release) assembles the fragments.

Normally omit `commit:`. Assembly links to the first-parent commit that
introduced the fragment on `development`. For backfills, add `commit:`
after `section:` with the original merge SHA (7–40 lowercase hex digits;
prefer all 40). Pins take precedence and are checked against mainline
history in a full clone. On a branch cut from `development`, run
`python3.12 scripts/changelog_pin_commits.py --dry-run` to find unambiguous
issue matches; omit `--dry-run` to write them. Pin ambiguous cases by hand.

The changelog scripts and tests under `scripts/` are adapted from
[rusty-bacnet](https://github.com/jscott3201/rusty-bacnet/tree/dev/scripts)
via [open-control-ontology](https://github.com/jscott3201/open-control-ontology/pull/24).
Copyright (c) 2026 Justin Scott <jscott3201@gmail.com>.
See [LICENSE-MIT](../LICENSE-MIT) for the permission notice and disclaimer.

# Contributing to open-control-library

Start from `development` and follow the [pull request and gate instructions](AGENTS.md).
Use Python 3.12 as in CI. Set `OCL_GATE_PYTHON` to its path for the local gate.

For every change to a rule, a vector, a format, a tool or a published claim,
add a [`changelog.d/<issue>-<slug>.md` fragment](changelog.d/README.md) in
the same pull request instead of editing `CHANGELOG.md`. Cite `(#N)` and name
each changed rule by ID. For bulk changes, split IDs by equipment family across
fragments or give the count and an absolute link to the issue's rule table.
The gate fails when a content ID moves or is removed and
[no new entry names it](changelog.d/README.md#content-ids).
Breaking changes also need a `-migration.md` fragment.
Run `python3 scripts/changelog.py check` and review the preview.

<!-- Title: type(scope): what it does — imperative. One pull request may close several related issues; fix rounds push to this branch. -->

Closes #
<!-- One `Closes #N` line per issue this pull request closes. -->

## What and why

<!-- Two paragraphs at most. Link the design note if one exists. -->

## Gate

```text
<!-- Paste the TAIL of `bash .agents/gate.sh full`, run first-hand on the head being merged:
     the STEPS list, the OBSERVED TOTALS and the closing GATE line. Not a summary. -->
```

## Changelog

- [ ] Each change to a rule, a vector, a format, a tool or a published claim has a [fragment](https://github.com/jscott3201/open-control-library/blob/development/changelog.d/README.md) citing `(#N)`. Breaking changes include migration notes. `python3 scripts/changelog.py check` passes.

## Checklist

- [ ] No expectation, tolerance or vector was edited to make a scenario pass; a failing scenario is reported above
- [ ] Rule logic is unchanged — or the issue says to change it and the changelog fragment lists the rule IDs (for bulk changes, split by family or count and link the issue's rule table)
- [ ] Routine `status` stays `reference`; `routines/generated-registry.json` stays empty; `ENGINE_PIN` is unchanged — or the issue says otherwise
- [ ] No new format revision; no code that loads, replays, compiles or authors control graphs
- [ ] No absolute paths or UUID-shaped strings; documents that named what changed are updated here
- [ ] `CI OK` (for a pull request into `main`: `Release OK` and `Release pin OK`) reported green on this head (not merely nothing red), and `book-pages` too if it ran

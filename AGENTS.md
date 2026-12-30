# open-control-library — Agent Guide

**open-control-library** (repo `github.com/jscott3201/open-control-library`) is a library of
control content that runs on the
[Open Control Engine](https://github.com/jscott3201/open-control-engine): fault detection rules,
Guideline 36 routine reference bundles, point dictionaries, remediation playbooks and fault
clusters. Every rule is a CDL block graph shipped as CXF JSON-LD with executable vectors, and a
rule is `verified` only when the engine at the commit in `ENGINE_PIN` replays every vector green.
`SCHEMA.md` defines the bundle contract: the authoring text form is the source,
the CXF is emitted by the pinned `oce` tool, and `verified` also requires that every mutant is caught.

What it is not: it is not the engine, and it does not grow engine-shaped tooling. Code that loads,
replays, compiles or authors control graphs belongs in the engine repository. The gate builds `oce`
at `ENGINE_PIN`. Nothing here is a deployable controller: the routine bundles are reference parts
of a sequence.

`CLAUDE.md` is a symlink to this file.

---

## Start here

Read in this order, every session, before the first change:

1. This file.
2. [`SCHEMA.md`](SCHEMA.md): the bundle contract and every other file format in the tree. Each
   rule in it names the check that enforces it, or says `not yet checked (L<n>)`, or says `reader`
   where only a reviewer can enforce it.
3. [`Handoff.md`](Handoff.md), "Boundaries to preserve": what the routine bundles are and are not.
4. The issue you are assigned (Linear team `OCL`, mirrored to GitHub Issues), then its project and
   milestone; see "Planning and tracking" below.
5. [Changelog fragments](changelog.d/README.md), for how changes are recorded and cited.

Decisions recorded in an issue or the tracking issue are settled. Do not re-litigate one inside a
pull request: comment on the issue and keep building.

---

## Planning and tracking

Since 2026-12-17 the tracker is **Linear** (workspace `aionforgelabs`), team **`OCL`**, which this
repository shares with `open-control-ontology`. GitHub Issues stay public and sync both ways; GitHub
Milestones are no longer kept.

- Issues, status, priority and estimates live in Linear. A workstream is a Linear project, and a
  release is a milestone of the release's name inside the project.
- `#N` always means the GitHub issue or pull request; a Linear issue is `OCL-N`. Issues open on
  2026-12-17 kept their number (`OCL-204` is `#204`); later ones differ, and the Linear issue links
  its GitHub twin. Changelog fragments keep citing the GitHub number.
- Statuses are Triage, Backlog, **Ready**, In Progress, In Review and Done. Ready means shaped and
  unblocked, and replaces the `agent-ready` label. Blocked is a "blocked by" relation.
- An issue labelled `Needs decision` is not started. The answer is a comment that begins
  "Decision (owner, date)".
- Only the lead session writes to Linear. Other agents get the issue text in their brief.
- An `OCL` issue or comment appears on public GitHub: keep absolute paths and private detail out.
The lead session keeps the rules below. An implementer works from the issue text in its brief and
does not need Linear.

- The document "Library and ontology roadmap and queue" on the initiative `Open Control Library and
  Ontology` has the release order and names the current release. **Ready is the ordered queue** for
  this repository's issues: the highest priority goes first, and the roadmap document breaks ties.
  Outside Ready, an issue with no milestone is not scheduled. Reserve Urgent and High for issues
  that have a milestone or are Ready or further along.
- A parent states the outcome and its children are PR-sized steps; only children are made Ready.
  When a parent needs a design note, the note is its first child, labelled `design-note-first`. An
  estimate is set when an issue is made Ready.
- Work that waits on the engine is "blocked by" its `OCE` issue, as a relation. The relation clears
  only when `ENGINE_PIN` contains the engine change; the pin advance is its own issue (rule 6). The
  lead names any open blocker in the brief.
- The cross-team project `Host readiness` holds what a host that embeds the engine and binds library
  content needs. It sits outside the release themes and is taken before a release issue of equal
  priority (owner decision of 2026-12-18).
- An issue that arrives from GitHub, from another session or from another design effort is triaged
  by the lead: project, Kind, priority, milestone and "blocked by" relations, with one comment that
  confirms or corrects its scope. Arrivals during a session are triaged before the session ends and
  the rest at the next session start, so Triage is empty when a session ends.

The Linear team document "How agents work in Open Control" has the full conventions.

---

## Milestone work: issue → branch → pull request → merge

Work is executed by agents starting cold, so the process is the same for every work item.

**Pick up.** Work only from an issue in status **Ready**. The lead hands it to you with its text and
any open blocker in the brief. A Ready issue names its entry points, acceptance checks and a "do not
touch" list: those are the contract. An issue with a "blocked by" relation waits on it. An issue labelled
`design-note-first` gets a short design note as a **draft pull request** first, and the build waits
for a review comment.

**Branch.** From `development`: `<area>/<what-it-does>` (`ci/github-gate-model`,
`tools/check-card-parameters`). Never a milestone, step or issue number as the name.

**Build.** One pull request may close several issues when they are related, or grouped around the
same feature or the same files: the body says `Closes #A`, `Closes #B`, with one changelog
fragment per change. Keep the diff to the scope of the issues it closes; a fix you notice elsewhere is
a new issue, not a drive-by.

**Prove.** Fetch the pinned sources once (`bash .github/scripts/pinned-sources.sh fetch`), then
run `bash .agents/gate.sh full` first-hand on the final head and **paste the tail of the real
output** into the pull request: the step list, the observed totals and the closing line. A summary
of a gate is a claim about a gate. A fix round re-runs it; the tail in the description always
names the head commit that is being merged. After an edit of a card, a graph or a dictionary, run
`python3 tools/update_digests.py --write` and paste its table into the pull request.

**Pull request.** Title `type(scope): what it does` in the imperative (`fix(verify): …`, `ci: …`,
`docs(schema): …`). Body: `Closes #N` for each issue it closes, what changed and why in two
paragraphs, the gate tail, the fragment you added, and the documents you updated.
Every change to a rule, a vector, a format, a tool or a published claim gets a
`changelog.d/<issue>-<slug>.md` fragment **in the same pull request**, citing `(#N)`.
Name changed rules by ID. For bulk changes split the IDs by equipment family across
fragments, or give the count and an absolute link to the issue's rule table. A
content id that moves is always named by ID, or by the form for an engine pin. Every
breaking marker needs a `-migration.md` fragment. Leave `CHANGELOG.md` to release
preparation. A fix round pushes to the **same branch**; never a second pull request
for the same work.

**Merge.** `CI OK` is the one required status. Confirm that it **reported** green, not merely that
nothing is red: a pull request with no checks looks like one with no failing checks. Also check
`book-pages` on the same head commit when it ran; it is path-filtered and is not under `CI OK`.
Squash-merge into `development` once `CI OK` is green on a branch that is up to date with
`development`. The merge starts `release-gate.yml` on the merge commit; a red run there is fixed
forward or reverted before the next change merges.

### Release

A release is cut only with `ENGINE_PIN` on the commit of a released engine tag
(`vMAJOR.MINOR.PATCH`), so that a host can reproduce with a released engine every result that the
release states. Between releases the pin may be any engine commit. Check it before anything else:

```bash
python3 .github/scripts/release_engine_pin.py --release
```

It names the engine tag, or fails and names the tags nearest to the pin. When the engine change
that the library wants is in no released engine yet, there are two ways: release the engine first
and move the pin to the commit of its new tag, or release the library with the pin on the commit of
the last engine tag, without that change. Either move of the pin is a pull request of its own under
its own issue (rule 6), merged before the preparation starts. `release-pin.yml` runs the same check
on the release pull request and on the push to `main`, and with it a second one: that the list of
the book's addresses is of the last release (the last step below).

On a preparation branch from current `development` with full history, set `version=X.Y.Z`
without the `v`. Review `python3 scripts/changelog.py preview` and the commit links.
Run `python3 tools/lint/content_id_moves.py`: take the table of content ids for the release
notes from its second part, and correct every entry that it lists there.
Run `python3 scripts/changelog.py assemble --version "$version"` (add `--output FILE`
for a rehearsal). Write `### Release highlights` by hand immediately below the new
`## [X.Y.Z] - YYYY-MM-DD` heading, before the generated sections. Stage `CHANGELOG.md`
and the fragment deletions, run the full gate and merge the preparation PR into `development`.

A release is a pull request from `development` into `main` through `release-gate.yml` and
`release-pin.yml`, tagged `vX.Y.Z` on `main`; the book publishes from `main`. Merge a release pull
request with a merge commit, not a squash: after a squash, the run on `main` can fail over the
entries for the engine pin. `main` requires `Release OK` and `Release pin OK` on a branch that is up
to date with it, so a release pull request can
merge only while `main` is an ancestor of `development`. Check before opening one: `git merge-base
--is-ancestor origin/main origin/development`. It fails after any release that was merged through a
pull request, because the merge leaves a commit on `main` that `development` does not contain (the
merge commit itself). When it fails, bring `main` back into `development` first: branch from
`development`, `git merge origin/main`, open a pull request into `development`, and merge it with a
**merge commit, not a squash**. A squash copies the content and leaves `main`'s commit outside
`development`'s history, so the check keeps failing. It is the one pull request into `development`
that is not squash-merged.

Before merging the release pull request, check that `Release OK` and `Release pin OK` are both there
and green, and that both come from the run of that pull request (event `pull_request`):

```bash
gh pr checks <number> --json name,state,event,workflow
```

On the release commit, check the engine pin and look for remaining fragments before tagging. Use
the generated title (`open-control-library vX.Y.Z`) and notes verbatim for the GitHub Release:

```bash
python3 .github/scripts/release_engine_pin.py --release
python3 scripts/changelog.py check --no-fragments
python3 scripts/release/changelog_notes.py --version "$version" --title
python3 scripts/release/changelog_notes.py --version "$version" --max-chars 120000 \
  --full-url "https://github.com/jscott3201/open-control-library/blob/v$version/CHANGELOG.md"
```

Right after the tag, record the addresses of the book that the release published. This is a pull
request of its own into `development`, because the command needs the tag. Merge it before the next
change to the book; no check enforces that order. Fetch the tag first. The command also reads a
checkout of the engine and one of `open-control-docs`, each at whatever `HEAD` it is on, and writes
those commits into the list. Put the engine on its newest release tag and `open-control-docs` on the
tip of `main`;
`book/README.md`, "After a release", does it with fresh clones:

```bash
git fetch origin --tags
bash tools/book/install-mdbook.sh
# needs PyYAML, as the book generator does
python3 tools/book/addresses.py record "v$version" \
  --texts <engine at its newest release tag> --texts <open-control-docs at the tip of main>
```

Until it is merged the gate still holds the book to the release before, so an address that is new
in this release can be lost with a green gate. On the commit of the tag,
`python3 .github/scripts/release_book_addresses.py` passes and says that the list of that tag is
still to be recorded. On any later commit it fails until the list is merged, and so
`release-pin.yml` fails on the next release pull request.

---

## Standing rules for every pull request

1. **A failing scenario is a finding.** Report it. Never edit an expectation, a tolerance or a
   vector to make it pass. A new scenario may be added, and is named in the pull request.
2. **Rule logic changes only under an issue that says so.** Blocks, classes, parameters, wiring and
   thresholds of a fault rule or a routine graph are behaviour. A content id that changes is a
   rule change. Use `**Breaking (identity):**` instead of `**Rule behaviour:**` for
   that edit, separately from any `**Engine pin:**` advance. Use `**Rule behaviour:**`
   only for behaviour or host-contract changes with unchanged IDs. Vector or mutant
   additions proving unchanged behaviour need no marker. The gate fails when a content id moves or
   is removed and no new entry names it. That proves that the move was named, not that it was
   right: the review of the change itself stays. See the [marker rules](changelog.d/README.md#markers).
3. **Routine `status` stays `reference`, and `routines/generated-registry.json` stays empty.** Do
   not promote a reference bundle, rename a graph to imply deployment, or treat the empty
   deployment check as an execution test.
4. **Formats and schemas stay at revision 1 until 1.0.0 and change in place.** No backwards
   compatibility: no new revision number, no reader for an older shape, no migration table. A
   change to a format edits `SCHEMA.md` and converts the corpus in the same pull request. The
   exception is pull request #121 alone and ends when L3 (#108) merges. An amendment to
   `SCHEMA.md` before then converts, in the same pull request, every bundle already converted.
   Until L3 merges, the data files and the lints still carry the identifiers the tree had before;
   `SCHEMA.md`, "Identifiers", says what to write in the meantime.
5. **No engine-shaped code.** Nothing that loads, replays, compiles or authors control graphs is
   added here. A build-time generator that writes authoring text for the library's own bundles is
   allowed when it loads, validates, emits and replays nothing and leaves every check to the pinned
   `oce`. A tool may also write a scratch copy of one of the library's own graphs with parameter
   values replaced and nothing else, for the pinned `oce` to check and replay. The copy stays outside
   the tree, and no content id, stamp or committed expected result is taken from it. This exception
   ends when `ENGINE_PIN` reaches an engine whose `oce replay` takes parameter values itself
   (open-control-engine#1315). Anything that loads, compiles or replays a control graph still belongs
   to the engine.
   What the library needs from the engine is asked for in an engine issue and consumed at
   `ENGINE_PIN`.
6. **`ENGINE_PIN` is the only pin of the engine**: one file, one 40-hex commit. It advances only
   under an issue that says so, and every advance re-verifies and re-stamps. Never change the
   engine selection to get a test green.
7. **No absolute paths (a home directory) and no UUID-shaped strings** in any tracked file. The
   tracked-file scan rejects them, and history then has to be scrubbed.
8. **Nothing depends on an archived or external prototype, and nothing new is imported without an
   issue.** Of what the gate fetches, these are pinned: the engine commit in `ENGINE_PIN`, the two
   Modelica Buildings commits, the Python requirements the gate names, by version, the crates in
   each `Cargo.lock`, mdBook by checksum and every action by commit. These are not: the Python
   packages those requirements pull in, the Python patch release (CI asks for `3.12`) and the
   runner image (`ubuntu-latest`). The retained dataset harness fixture,
   `tools/dataset_harness/tests/fixtures/lbl_fpu_tiny`, is synthetic data written here in the
   shape of the public LBNL fan-powered-unit dataset; it holds no source records. A new outside
   spec, harness, fixture or dataset comes in only under an issue that names its source, its
   licence and how it is pinned.
9. **Change a gate command in `.github/workflows/pr-gate.yml` first, then in `.agents/gate.sh`,
   then in the pinned list in `.github/scripts/check_workflow_gates.py`.** The workflow-rules check
   holds the workflow and the script to that list and fails until all three agree. Do not restate
   the command list in any other document: point at the script. A failing gate is fixed at its
   cause, never by weakening the gate.
10. **Do not commit licensed source documents** (the ASHRAE guideline, upstream PDFs). Cite the
    clause.

---

## CI and the gate

CI is GitHub Actions on hosted Linux runners, from four workflows in `.github/workflows/`.

| Workflow | Runs on | What it does |
| --- | --- | --- |
| `pr-gate.yml` | every pull request into `development`; manual dispatch | The per-PR gate: workflow rules and their fixtures, the tracked-file scan, lints and unit tests, engine verification, the book build. Ends in `CI OK`, the required status on `development`. Never runs on a push. |
| `release-gate.yml` | every push to `development` and `main`; release pull requests into `main`; daily on the `development` tip; manual dispatch | Executes `bash .agents/gate.sh full` from a fresh checkout with no restored cache. Ends in `Release OK`, a required status on `main`. A push run in progress is never cancelled. |
| `release-pin.yml` | release pull requests into `main`; every push to `main`; nothing else | Checks that `ENGINE_PIN` is on a released engine tag, and that the list of the book's addresses is of the last release. Ends in `Release pin OK`, a required status on `main`. |
| `book-pages.yml` | pull requests into `development` that touch the book's inputs; every push to `main`; manual dispatch | Builds the book; on `main` it also publishes it to GitHub Pages. Path-filtered, so it is not a required status. |

Today the per-PR gate is the whole gate (seven to ten minutes) but for two checks that hold for a
release only, so a green `CI OK` on a pull request does mean every other check ran. The release
gate's value is the re-run: on the merged tree, and daily,
which is where a changed runner image or toolchain shows up under an unchanged tree. A check that
outgrows the per-PR budget moves to the release gate by editing both workflows and the gate script
together. `CI OK`, `Release OK` and `Release pin OK` each require `success` from every job in their
workflow: a skipped or cancelled job is a failure.

**The engine pin of a release.** Only `release-pin.yml` runs `.github/scripts/release_engine_pin.py`,
and for a release only, so a green `Release pin OK` always means that the pin was checked. The per-PR
gate and `.agents/gate.sh` run only the tests of that script, in both modes.

**The local gate.** `bash .agents/gate.sh` mirrors `pr-gate.yml`. `bash .agents/gate.sh full` is
what `release-gate.yml` executes: the same steps from a clean build and a fresh Python
environment. The script is the single runnable source of the gate commands, and the workflow-rules
check holds it and `pr-gate.yml` to one pinned list. It runs every step even after a failure and
ends with each step's result, the totals it observed and a list of what it cannot cover locally. A
green local run is not a green CI.

**Where the engine comes from.** `ENGINE_PIN` names one engine commit.
`bash .github/scripts/pinned-sources.sh fetch` fetches that exact commit into the sibling
directory `../open-control`, and the Modelica Buildings commits named in
`routines/g36/SOURCE_RELEASE_PIN` and `SOURCE_DEVELOPMENT_PIN` into `../modelica-buildings-release`
and `../modelica-buildings-development`. CI runs the same script, checks the pins and tracked
worktree state, then builds `oce` from the pinned engine source. The Rust toolchain is the channel named
in that checkout's `rust-toolchain.toml`, in CI and in the gate script, so the pin selects the
compiler too. Nothing is downloaded as a built artifact: the engine publishes no release objects
and nothing to crates.io.

**Workflow rules.** `.github/scripts/check_workflow_gates.py` fails the gate when a workflow or
the gate script breaks one of these, and `test_check_workflow_gates.py` holds at least one refused
fixture for each. In every workflow: each action pinned to a full commit SHA on a plain `uses:`
line with its tag in a trailing comment; each checkout without the job token; a timeout of at most
an hour on every job; the hosted `ubuntu-latest` runner, with no container and no services; the
`bash` default shell for every `run:` block; no job and no step allowed to fail without failing
its workflow; no `${{ }}` expression inside a `run:` block; a read-only token, widened only by the
Pages deploy job, which runs only for a push or a dispatch on `main`; exactly these four workflow
files. In the gate workflows: exactly the triggers in the table above; no job or step condition
except the `always()` of its status job (`CI OK`, `Release OK` or `Release pin OK`, a name that no
other job takes, in any case or spacing or through an expression); every job listed in that job,
which runs exactly the result check;
every checkout with exactly its pinned inputs, which in `pr-gate.yml` and `release-pin.yml` name no
`ref` and no `repository`, so each job checks out the pull request itself (or the commit pushed to
`main`), and in the release gate name the one commit resolved for the run (`github.sha`;
`development` for the scheduled run); no cache in the release gate.

**The gate commands are pinned** in the check. Each job of `pr-gate.yml`, `release-gate.yml` and
`release-pin.yml` must run exactly the pinned command lines, in order, so a command cannot leave a
gate workflow, lose a flag or gain `|| true` under a green status. The lines are compared, not what surrounds
them: a workflow or job `env`, a `working-directory` or an added action step can still change what
a pinned line does. Of `.agents/gate.sh` the check proves this: its first command is
`set -euo pipefail`, and no later line changes the shell options; every `step` and `engine_step`
line holds one command and no control operator; each of those commands is a gate command
`pr-gate.yml` runs or a call of a pinned function; each pinned function matches its pin line for
line and operator for operator; between them they run every gate command `pr-gate.yml` runs; no
other function is defined in the `name() {` form. It does not prove that a step is reached or that
its result counts. The check reads the script; it does not run it or follow its control flow, so a
final `exit 0`, a redefined `step` or `record`, an `if false` around a step, a `trap`, a heredoc
that swallows a step, and a function written in another form (`function name {`, or on one line)
that shadows a command all pass.

---

## Repository layout

| Path | Purpose |
| --- | --- |
| `SCHEMA.md` | The bundle contract and every other file format. |
| `faults/<family>/<ID>/` | One fault bundle per folder, with authoring source, emitted CXF, card, vectors, mutants, receipt and diagram. The generated root `registry.json` maps faults and routines. |
| `evidence/` | Evidence about fault rules beyond their vectors. `evidence/<ID>/witnesses/` holds a rule's gated clock and replay witnesses and the mutants they kill, and `evidence/witness-deferrals.json` the rules whose witnesses an issue owes (`SCHEMA.md`, "Witnesses"). `evidence/parameter-limits.json` holds one gated scenario for each rule whose card states a `min` (`SCHEMA.md`, "Divisors at their smallest value"). Other files there are supplemental records, replayed by hand and not gated. |
| `routines/` | The routine catalog: two Guideline 36 reference bundles, schemas, the source inventory and its pins. |
| `points/`, `playbooks/`, `clusters/` | Point dictionaries, remediation playbooks, fault clusters. |
| `tools/` | The lints, verification loop, offline harnesses, book generator and the authoring-text generator rule 5 allows (`sampled_counter.py`). |
| `book/` | mdBook configuration and tracked worked examples in `book/guides/`; `book/src/`, `book/book/` and `book/site/` are generated and untracked. |
| `ENGINE_PIN` | The engine commit every `verified` stamp refers to. |
| `Cargo.toml`, `build.rs`, `src/` | The data package: the fault bundles as a Cargo package for a host to pin (`SCHEMA.md`, "The data package"). `src/bundles.rs` is generated by `python3 tools/update_digests.py --write`, which brings every digest up to date after an edit. It is data only and is not engine-shaped code. |
| `.agents/gate.sh` | The gate. |
| `.github/scripts/` | The workflow rules check, the result check of the required statuses, the tracked-file scan, the pinned-sources script and their fixtures. |

GitHub is the host: branches, pull requests and CI live there, and its Issues mirror Linear; use `gh`. Pull
requests merged on the retired Forgejo host share numbers with GitHub's, so cite a pull request or
issue on GitHub as `(GitHub #N)` outside changelog fragments. Fragments use `(#N)`.
Released `CHANGELOG.md` sections stay as written.

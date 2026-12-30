# Documentation book

An [mdBook](https://rust-lang.github.io/mdBook/) site generated from the
repository's canonical files. Nothing here is authored twice: fault cards,
playbooks, clusters, point dictionaries, and SCHEMA.md are the source of
truth, and `tools/book/generate.py` derives `book/src/` from them at build
time (`book/src/` and `book/book/` are gitignored).

Edit worked examples in `book/guides/`. Use repository-relative links from
each page; `build_guides` maps them to the generated chapters. Register new
guides there in reading order. Each opening heading supplies its sidebar title.
A new guide or other single page also needs one sentence in `DESCRIPTIONS` of
`tools/book/site_pages.py`, for the common site.

## Local preview

```sh
bash tools/book/install-mdbook.sh           # the pinned release, into target/mdbook-bin
python3 tools/book/generate.py              # needs PyYAML
target/mdbook-bin/mdbook serve book --open
```

`tools/book/install-mdbook.sh` installs the mdBook release named in
`tools/book/mdbook-version` and verifies the archive and the binary against the
SHA-256 digests in `tools/book/mdbook-checksums.txt`. CI and the gate script use
the same installer, so a local preview is built by the binary CI uses.

## CI and publishing posture

The per-PR gate (`.github/workflows/pr-gate.yml`, job "Book build") generates and
builds the book on every pull request into `development`, under the required
`CI OK` status, and `bash .agents/gate.sh` runs the same steps locally. The
build commands are not restated here; the gate script is their source.

`.github/workflows/book-pages.yml` builds the book again on pull requests that
touch its inputs, and **publishes it from `main`**: on every push to `main` (a
release) and on a manual dispatch from `main`. A dispatch from any other branch
builds and publishes nothing. The published book is therefore the released
tree, not the `development` tip.

Pages is configured to build from a workflow (Settings → Pages → Source:
"GitHub Actions"). The site lands at
`https://jscott3201.github.io/open-control-library/` (matching `site-url` in
`book.toml`).

## Pages for the common site

The documentation of the engine, the library and the ontology is moving into one site,
[open-control-docs](https://github.com/jscott3201/open-control-docs). Its build runs

```sh
python3 tools/book/generate.py --site       # needs PyYAML
```

at a pinned commit and takes `book/site/` (gitignored): plain Markdown pages and their
list, `site.json`, in the form that the site calls
[what a project hands over](https://github.com/jscott3201/open-control-docs/blob/main/docs/how-the-site-is-built.md#what-a-project-hands-over).
The content is that of the book, page by page, and a test compares the two. Only this page
is on the site and not in the book. A part of it between `<!-- repository-only -->` and
`<!-- /repository-only -->` is not handed over.

**Go by the exit code.** A run that ends with a line `FAIL:` leaves the output of the run before
as it was, or names the folder that has it. So a build that uses these pages has to stop when
the command fails, and not look whether `book/site/` exists.

**One run at a time** writes into `book/`, for the book or for the site. A second one does not
wait. It says so and ends with exit code 1, because its caller would find the output changed
again by the other run.

The command uses no network and no other program, and no clock but for its time limit. It
gives the same bytes for the same commit, and these bounds hold for each run. The first five
hold for the mdBook output too:

- It reads files of the repository only. A source that is a symbolic link, or stands behind
  one, is refused, and so are a Markdown file over 200,000 bytes, any other source over
  1,000,000, a file that is not UTF-8 or not JSON, and front matter with an anchor, an alias
  or a tag.
- It stops after 60 seconds and names the file or page that it was at. Today it takes 3. As a last
  resort, for a step that does not hear the alarm, the process ends without such a message:
  Python prints where it was.
- It writes a new output beside the old one, as `book/site.new/`, and then puts it in its place
  with two renames. So a stop while it writes leaves the old output. A process that is killed
  between the two leaves no `book/site/`: the old output is then `book/site.old/`, whole, and
  the next run first puts it back. If a folder cannot be removed or renamed, a line says which
  one is left.
- It says each mistake in a line of its own that begins with `FAIL:`. What a source could use
  to change that line or to write another one, such as a line break, is shown as `\u{a}`.
- A page of the book's source has at most 1 MB and all of them 30 MB, counted while they are
  made.
- It writes at most 1,000 files with 10 MB, and only after every check has passed. Today it is
  358 files with 5 MB. A page shows at most 100 of its mistakes and says how many more it has.

### Addresses

A page keeps its address in the book, in small letters and as a folder. `site.json` fixes
these addresses, below the start of the section. They do not change: the pages that forward
the old ones rely on them.

| Page | In the book | In the section |
|---|---|---|
| Introduction | `index.html` | `/` |
| A rule | `faults/ahu/AHU-0001.html` | `/faults/ahu/ahu-0001/` |
| A family of rules | `faults/ahu/index.html` | `/faults/ahu/` |
| A routine | `routines/G36-05-03-ZONE-STATE/index.html` | `/routines/g36-05-03-zone-state/` |
| Its source interpretation | `routines/G36-05-03-ZONE-STATE/source.html` | `/routines/g36-05-03-zone-state/source/` |
| A playbook | `playbooks/simultaneous-hc.html` | `/playbooks/simultaneous-hc/` |
| A point dictionary | `points/ahu.html` | `/points/ahu/` |
| Every other page | `registry.html` | `/registry/` |
| This page | not there | `/documentation/` |

- **`print.html`, `toc.html` and `404.html`** have no new address. A reader who follows a
  link to one of them gets the start of the section, `/`, also from one of the 1,853
  headings of `print.html`. The step that forwards the old addresses builds that.
- **A drawing** gets its address from the site, not from here. Today that is the path of
  the file in this repository behind the address of the section, as in
  `/library/book/site/faults/ahu/AHU-0001.svg`. The step that adds the section to the site
  fixes it.
- **Other files** are on GitHub at the pinned commit. The site takes no `.oce` and no
  `.jsonld`.
- **An old ID or a retired one** has no page. The Fault Code Map names its successor.
- **A heading** has the name that the site makes of its text. It differs from the name in
  the book for points, `#supply_air_flow_sensor` instead of `#Supply_Air_Flow_Sensor`. A
  title has none. A cluster keeps `#clu-01`.

### Which rules of the site are checked

The command refuses a page or a list that breaks one of these. It names the page, the line
and the first words of the line, which are there to search for: the line counts in the made
page, not in its source.

- the list: its fields, addresses, paths and texts, and that every page is on it once;
- the title, the headings and their names, the size of a page, the number of cells in its
  tables;
- links, their headings, the files that a page names, and a web address that leads into the
  documentation;
- HTML, images, drawings, directives, code languages and characters that cannot be seen.

It reads Markdown line by line and not with the parser of the site. What it cannot read for
certain it refuses too, although the site could take it:

- a heading, a block of code, a table, a directive or a line of `***` in a list or a quote, or
  more than three spaces from the start of the line;
- a link in another form than `[text](address)`: with a title, a space, `<>` or a backslash
  in the address, or with its address in another place;
- a backtick without a partner, unless a backslash stands before it;
- code that only its indent marks, a tab at the start of a line, and a block of code without
  an end;
- a table row that does not begin with `|`, and text on the line behind a table;
- HTML and Markdown without an empty line between them, and a comment that does not stand
  alone on one line;
- a web address that a backtick, a bracket, a backslash or `>` follows without a space,
  or with a character reference such as `&amp;` in it.

Only the build of the site reads a page as its reader will get it. So only there is checked:

- how deep lists and quotes stand in each other, and how many elements a page has;
- HTML that a browser would move or repair, such as a link in the text of a link, and an
  element that begins in one paragraph and ends in another;
- the name of a heading with a mark that this reader does not know, such as `~~`, or with
  runs of `*` or `_` that have different lengths;
- the finished page with the parts that the site adds.

This command accepts these too, and the site refuses each with a message:

- in a text, a character reference for a character that cannot be seen, such as `&#x202e;`;
- in code, a few rare characters that cannot be seen, such as U+17B4 and U+180B;
- an address that begins with `WWW.` in capitals, without `https://`;
- a link to a port above 65535, or to a host that is no valid name or a number in brackets;
- a file under `.git/`, or one that Git does not track, in a link.

Neither of the two refuses a row with more cells than its header in a table that somebody wrote
by hand. The cells beyond the header are not shown, here and in the book, so write a `|` in a cell
as `\|`. In the tables that the generator makes, it does so itself, and it refuses such a row.

The site takes 50,000 bytes for a page. The schema and a few rules are larger, up to
162,000 bytes. The command names them and allows 200,000; the site has to allow that
before it can build the section.

<!-- repository-only -->
## Open-source readiness checklist

Work through this before flipping the repo public or enabling deployment:

- [ ] **License**: choose and add a LICENSE file (none exists today). Note
      the CXF rules themselves are data-like artifacts; a permissive license
      (MIT/Apache-2.0/BSD) or an open-data license both fit — decide
      deliberately.
- [ ] **Third-party text audit**: cards transcribe equations, defaults, and
      diagnosis lists adapted from ASHRAE Guideline 36 §5.16.14 and quote the
      HVAC FDD Reference v1.0. Equations and facts are fine; review verbatim
      prose passages against ASHRAE's copyright before publishing (the
      addendum PDFs carry an explicit reproduction notice).
- [ ] **Provenance statement**: the HVAC FDD Reference v1.0 is cited
      throughout as grounding — confirm its own redistribution terms and add
      an attribution section to the book introduction.
- [x] **Repo hygiene**: `_research/` is local-only (untracked, gitignored 2026-08-18) — decided
      whether they ship, move, or are excluded from the book (the generator
      currently ignores them).
- [ ] **README framing**: the introduction currently says "Private library";
      reword for a public audience.
- [ ] **Engine cross-link**: cards pin open-control engine revisions; if that
      repo stays private, the book should say so where it links out.
<!-- /repository-only -->

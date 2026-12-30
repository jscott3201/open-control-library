# Documentation book

An [mdBook](https://rust-lang.github.io/mdBook/) site generated from the
repository's canonical files. Nothing here is authored twice: fault cards,
playbooks, clusters, point dictionaries, and SCHEMA.md are the source of
truth, and `tools/book/generate.py` derives `book/src/` from them at build
time (`book/src/` and `book/book/` are gitignored).

Edit worked examples in `book/guides/`. Use repository-relative links from
each page; `build_guides` maps them to the generated chapters. Register new
guides there in reading order. Each opening heading supplies its sidebar title.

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

## The addresses of the published book

`tools/book/published-addresses.json` lists what a reader can link to in the book of
the last release: every page, every heading link and other name on it, and every file
of ours, whether a page links to it or not. A page that only forwards has the places it
leads to. The list also names the addresses that texts outside the book give, by
repository and file. It leaves out what no page is about: the styles, scripts, fonts and
icons of mdBook, most of them with a checksum in the name, the licence texts of its
fonts, and the library's own `custom.css`.

The gate compares the list with the built book. It fails when an address is gone, when a
page forwards to something that is not there, and when a heading link leads to another
heading than before:

```sh
python3 tools/book/addresses.py check
```

- **A page or a file** keeps its name.
- **A heading with a new text** keeps its old link when `<a id="old-name"></a>` stands
  before it. When a later heading has the old text, its own link is taken then. Put an
  `<a id="…"></a>` before that one too, with the link that it had. In three places this does
  not work:
  - The title of a rule comes from `name:` in its card, and no link can stand at it. Add an
    [entry](#when-an-address-goes-on-purpose) that sends the readers to the page.
  - The title of a guide has to be the first line of its file. Put the
    `<a id="old-name"></a>` on a line below it, with text after it.
  - Of two headings with the same text, the first one on the page takes `#rules`, also when
    they change places. Give each its old link with `### Rules {#rules}` and
    `### Rules {#rules-1}`.
- **The title of a page** with a new text counts as the same heading, so the sections below
  it need no change. Its own link has to be kept like any other.
- **Every heading needs a link**, or the check stops: it could not see which headings stand
  below it. A heading without a letter or a digit has none, nor has `<h2>` in HTML without an
  `id`, nor one whose link is taken by an `<a id="…"></a>` or by mdBook's frame. Put
  `<a id="a-new-name"></a>` on a line before it, or `{#a-new-name}` behind its text.
- **The first heading of a page** has to be its title, `#` and its text. mdBook gives any
  other page a second title on `print.html`, and the check stops at that too.
- **Every heading link** has to lead to the same words below the same heading as before.
  mdBook numbers the headings of one text on a page in their order: a new `### Rules`
  before two others takes `#rules` and moves both. Give the new heading another text. A
  link that a person put there, with `<a id="…"></a>` or `{#…}`, is not compared.
- **A definition list** is refused. mdBook gives its terms a name too, and a term takes the
  name of a heading below it. Write a table or a list.
- **On `print.html`** mdBook numbers a name that it had before, so `#test-vectors-47`
  moves to another rule with each new heading. The list says which heading of which
  page such a name led to, and the check looks for that one.

The check cannot see that one section took the place of another with the same heading text
below the same heading.

### When an address goes on purpose

A retired rule leaves a page that forwards, and loses its headings and its two files. Do
not edit the list for that. Say in `tools/book/removed-addresses.json` what went and where
its readers are sent; the check then accepts it, and the forwarding of the old addresses
can use it:

```json
{
  "removed": [
    {
      "last_in": "v0.4.1",
      "gone": ["faults/vfd/VFD-0005.html", "faults/vfd/VFD-0005.oce", "faults/vfd/VFD-0005.svg"],
      "readers_go_to": "faults/vfd/VFD-0005.html"
    }
  ]
}
```

- **`last_in`** is the release of the list, the last one that had the addresses.
- **`gone`** has pages, files, and names on a page as `page.html#name`: a heading, an
  `<a id="name"></a>` or a footnote. A page stands for its names too, and only a page that is
  gone or only forwards now can stand there. A heading that `print.html` loses with them
  needs no entry. A footnote has a name of its own there, such as
  `print.html#footnote-1-1`, and that one belongs in `gone` too.
- **`readers_go_to`** is one address that is in the book: the page that forwards, the
  successor, or another heading.

The failing check prints the entry to add, with an empty `readers_go_to`. It refuses an
entry for an address that is not gone. A removed section can hand its names on: without the
first of two `### Rules`, `#rules` leads to the second one. The check prints such a name
too, and it belongs in `gone`.

**A section that moves below another heading** needs an entry too, because the check cannot
know that it is the same one. Its readers go to its own address: `gone` has
`schema.html#design-stance`, and `readers_go_to` is `schema.html#design-stance`. The headings
in it may stand in the same entry.

**Where several headings have the same text,** its own address can now be that of another
section, and the check cannot know. Write one entry for each name then, each to the new name
of its section: when two `### Rules` change places, `#rules` goes to `#rules-1`, and
`#rules-1` goes to `#rules`. With `{#rules}` and `{#rules-1}` no entry is needed.

Entries stay after the next release, for the readers of the older one. A page or a file of
such an entry cannot come back. A heading can, because mdBook gives a free name to the next
heading with that text, so the check does not look for the headings of an older entry.

**When a successor is retired in a later release,** the page of the first rule stays and
forwards to the new successor (`SCHEMA.md`). The check prints an entry with both pages. Add
it as it is and leave the older entry alone: a page can stand in one entry for each release.
When the place that an older entry sends its readers to is gone, change that `readers_go_to`.

**A removal that merges between a tag and the pull request that records it** has the release
before as its `last_in`, and the book of the new release still had the address. The check
fails in the pull request that records the list. Change `last_in` to the new release there,
by hand.

**An update of mdBook** can rename a control of its frame, which is on every page. The check
prints these names. Add them behind `removed`, as `"frame_gone": ["mdbook-old-name"]`.

### After a release

Record the list again after each release, from its tag. The release after it cannot merge
before that: `release-pin.yml` compares the list with the last release tag. `record` needs
no network, so fetch the tag first. It builds the book of the tag with the generator of that
release, and `--texts` names a checkout of another project whose texts may link into the
book. Each path is the top of a checkout, which needs its GitHub address as `origin`, and
every project that the list has already has to be given again. The generator needs PyYAML.

`record` leaves out an address that a text gives and the book of the release does not have,
and prints it as `left out: …`. Such a link leads nowhere: correct the text. It says so too
when a text with a link is not UTF-8, and reads it with `�` in the place of what is wrong.

`record` reads a checkout at its `HEAD`, whatever that is, and writes the commit into the
list. Put the engine on its newest release tag and `open-control-docs` on the tip of `main`.
A fresh clone of each does that and leaves your own checkouts alone (`vA.B.C` is the newest
release of the engine):

```sh
texts="$(mktemp -d)"
git clone --depth 1 --branch vA.B.C \
  https://github.com/jscott3201/open-control-engine.git "$texts/engine"
git clone --depth 1 https://github.com/jscott3201/open-control-docs.git "$texts/docs"
git fetch origin --tags
bash tools/book/install-mdbook.sh
python3 tools/book/addresses.py record vX.Y.Z --texts "$texts/engine" --texts "$texts/docs"
```

### For the step that forwards the old addresses

- The names of mdBook's frame, such as `#mdbook-sidebar`, are its controls. Do not ask
  the new site for them.
- GitHub Pages also answers `faults/ahu/AHU-0001`, `registry` and `faults/ahu/`, without
  `.html`. The list has only the full names, so the new site needs a test of these forms.
- `record` finds an address in a text only when it is written out in full.
- The homepage field of the repository on GitHub leads to the book, and no text shows it.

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

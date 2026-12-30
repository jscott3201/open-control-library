"""Generate the documentation from the repository's canonical files.

Single source of truth stays in faults/, routines/, playbooks/, clusters/, points/ and
SCHEMA.md — this script derives book/src/ from them at build time and is run
by CI before `mdbook build`. Nothing under book/src/ is ever edited by hand.

With --site it writes the same content for the common documentation site instead, into
book/site/: plain Markdown pages and one list of them (tools/book/site_pages.py).

Both are made in memory first (class Book), and only from files of the repository: a source that is
a symbolic link is refused. The old output stays until a new one is complete, also after a failure, so
go by the exit code. One run at a time writes into book/, and a second one is refused.

Usage: python3 tools/book/generate.py [--site]   (from the repo root or anywhere)
"""

import argparse
import json
import re
import shutil
import sys
import traceback
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.book import site_pages
from tools.lint.catalog import applies_to
from tools.lint.registry import read_retired
from tools.point_resolution import load_point_corpus, read_json_object

SRC = REPO / "book" / "src"
SITE = REPO / "book" / "site"
ROOT = REPO                 # of this code, also when a test has another folder for the sources


class Book:
    """The source of the book: each path with its text, or with the file that it is a copy of."""

    def __init__(self):
        self.files: dict[str, str | Path] = {}
        self.bytes = 0

    def write(self, path: str, content: str):
        size = len(content.encode())
        if size > site_pages.MAX_BOOK_PAGE_BYTES:
            raise too_large(path)
        self.bytes += size
        if self.bytes > site_pages.MAX_BOOK_BYTES:
            raise site_pages.SiteError(f"{path}: the book has more than {site_pages.MAX_BOOK_BYTES} bytes with this page")
        self.files[path] = content

    def copy(self, path: str, source: Path):
        self.files[path] = source

    def copy_folder(self, path: str, source: Path):
        for file in sorted(source.rglob("*")):
            if file.is_file() and not any(map(site_pages.no_source, file.relative_to(source).parts)):
                to = f"{path}/{file.relative_to(source).as_posix()}"
                if file.suffix == ".svg" and path == "assets":
                    self.write(to, sized_svg(file))
                else:
                    self.copy(to, file)

    def pages(self) -> dict[str, str]:
        """Every page, as text."""
        return {path: content if isinstance(content, str) else content.read_text(encoding="utf-8")
                for path, content in self.files.items() if path.endswith(".md")}

    def save(self, folder: Path):
        for path, content in self.files.items():
            target = folder / path
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, str):
                target.write_text(content, encoding="utf-8")
            else:
                shutil.copyfile(content, target)


def too_large(path: str) -> site_pages.SiteError:
    return site_pages.SiteError(f"{path}: the page has more than {site_pages.MAX_BOOK_PAGE_BYTES} bytes. "
                                f"The last file that was read for it is {site_pages.Now.at}")


class Page:
    """The parts of one page, counted while they are made and not when they are together.

    A card can name one long label many hundred times, so a few files can stand for gigabytes.
    """

    def __init__(self, path: str, lines=(), between: int = 1):
        self.path, self.between, self.size = path, between, 0
        self.lines: list[str] = []
        self += lines

    def append(self, line: str):
        self.size += len(line) + self.between
        if self.size > site_pages.MAX_BOOK_PAGE_BYTES:
            raise too_large(self.path)
        self.lines.append(line)

    def __iadd__(self, lines):
        for line in lines:
            self.append(line)
        return self


def text_of(path: Path) -> str:
    """The text of a source. A message can then name the file that the run was at."""
    site_pages.Now.at = path.relative_to(REPO).as_posix() if path.is_relative_to(REPO) else path.name
    return path.read_text(encoding="utf-8")


FRONTMATTER_RE = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)


class CardLoader(yaml.SafeLoader):
    """YAML without anchors, aliases and tags. A few lines of aliases can stand for gigabytes."""

    def compose_node(self, parent, index):
        event = self.peek_event()
        if event.anchor is not None or getattr(event, "tag", None) is not None:
            raise yaml.composer.ComposerError(
                None, None, "a card cannot have an anchor, an alias or a tag", event.start_mark)
        return super().compose_node(parent, index)


def read_card(card_path: Path):
    text = text_of(card_path)
    where = site_pages.Now.at
    m = FRONTMATTER_RE.match(text)
    if not m:
        raise site_pages.SiteError(f"{where}: no YAML frontmatter")
    try:
        fm = yaml.load(m.group(1), Loader=CardLoader)
        repr(fm)    # Refuses a number that has too many digits to be written.
    except yaml.MarkedYAMLError as error:
        # The front matter begins in the second line of the card.
        line = f":{error.problem_mark.line + 2}" if error.problem_mark else ""
        raise site_pages.SiteError(f"{where}{line}: {error.problem}") from error
    except RecursionError as error:
        raise site_pages.SiteError(f"{where}: the front matter has too many values in each other") from error
    except (yaml.YAMLError, ValueError, OverflowError) as error:
        raise site_pages.SiteError(f"{where}: the front matter cannot be read: {error}") from error
    if not isinstance(fm, dict):
        raise site_pages.SiteError(f"{where}: the front matter is not a map")
    if site_pages.half_character(fm):
        raise site_pages.SiteError(f"{where}: the front matter has half of a character, such as \\ud800")
    return fm, text[m.end():]


# An attribute cannot have a <, so a tag that does not end is left at the next one.
SVG_ROOT_RE = re.compile(r"<svg\b[^<>]*>")
SVG_VIEWBOX_RE = re.compile(
    r'viewBox="\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)\s*"'
)


def sized_svg(src: Path) -> str:
    """The text of an SVG, with width/height from the viewBox when absent.

    An <svg> with only a viewBox has no intrinsic size inside an <img>
    element. The book wraps diagrams in shrink-to-fit self-links, and the
    max-width:100% / shrink-to-fit circularity collapses intrinsic-size-less
    images to 0x0 — they load but render invisible. Explicit pixel
    attributes restore the intrinsic size; book/custom.css scales them back
    down responsively.
    """
    text = text_of(src)
    m = SVG_ROOT_RE.search(text)
    if m and not re.search(r'(?<![-\w])(width|height)\s*=', m.group(0)):
        vb = SVG_VIEWBOX_RE.search(m.group(0))
        if vb:
            w, h = vb.group(1), vb.group(2)
            text = (text[: m.end() - 1]
                    + f' width="{w}" height="{h}">'
                    + text[m.end():])
    return text


def sources_in(folder: Path, pattern: str = "*") -> list[Path]:
    """What stands in a folder of the sources, in order, without what `check_sources` leaves out."""
    return sorted(path for path in folder.glob(pattern) if not site_pages.no_source(path.name))


def fault_link(fid: str, from_depth: int, known: set) -> str:
    """Markdown link to a fault page if it exists in this build, else plain text."""
    if fid in known:
        prefix = "../" * from_depth
        family = fid.split("-")[0].lower()
        return f"[{fid}]({prefix}faults/{family}/{fid}.md)"
    return fid


def yaml_list(v):
    return v if isinstance(v, list) else ([] if v is None else [v])


# What ends a cell: a `|` with no backslash before it, or an even number of them.
BAR = re.compile(r"(?<!\\)((?:\\\\)*)\|")


def table_cell(value) -> str:
    """A value as the text of one table cell, which a `|` or the end of its line would cut.

    mdBook and the parser of the documentation site both show `\\|` as `|`, in code too. A value that
    has it already stays as it is. After two backslashes the two read a `|` differently, so a `|`
    with an even number before it gets one more.
    """
    lines = re.split(r"[\r\n]+", str(value))
    text = lines[0] if len(lines) == 1 else " ".join(filter(None, map(str.strip, lines)))
    return BAR.sub(r"\1\\|", text)


def cells_in(line: str) -> int:
    """How many cells a reader finds in a row that starts and ends with `|`."""
    return len(BAR.findall(line)) - 1


def table_row(values, columns: int, page: str) -> str:
    """One row. A reader would never see a cell beyond the header, so such a row is refused."""
    line = "| " + " | ".join(map(table_cell, values)) + " |"
    if (found := cells_in(line)) != columns:
        raise site_pages.SiteError(f"{page}: a table row has {found} cells, and its header has {columns}: {line[:200]}")
    if re.search(r"[\r\n]", line):
        raise site_pages.SiteError(f"{page}: a table row has a line break: {line[:200]}")
    return line


def table(header: str, rows, page: str) -> list[str]:
    """The lines of a table. Every table that this script makes is written here."""
    columns = cells_in(header)
    return [header, "|" + "---|" * columns, *(table_row(row, columns, page) for row in rows)]


def stamp_text(stamp: dict) -> str:
    score = stamp["mutants"]
    return (
        f"engine `{stamp['engine_version']}`, `{stamp['content_id']}`, "
        f"vectors `{stamp['spec_id']}`, {score['caught']}/{score['total']} mutants caught"
    )


def render_fault_page(
    fid: str, fdir: Path, fm: dict, body: str, known: set, point_corpus
) -> str:
    path = f"faults/{fdir.parent.name}/{fid}.md"
    out = Page(path, [f"# {fid} — {fm.get('name', '')}\n"])

    status = fm.get("status", "")
    verified = fm.get("verified") or {}
    rows = [
        ("Status", f"**{status}** — {stamp_text(verified)}" if verified else status),
        ("Authoring source", f"[graph.oce]({fid}.oce)"),
        ("Severity", str(fm.get("severity", ""))),
        ("Method", fm.get("method", "")),
        ("Phase", str(fm.get("phase", ""))),
        ("Category", fm.get("category", "")),
        ("Confidence", fm.get("confidence", "")),
        ("Estimation", fm.get("estimation_method", "")),
        ("G36", fm.get("g36") or "—"),
        ("Clusters", ", ".join(f"[{c}](../../clusters.md#{c.lower()})" for c in yaml_list(fm.get("clusters"))) or "—"),
        ("Suppresses", ", ".join(fault_link(x, 2, known) for x in yaml_list(fm.get("suppresses"))) or "—"),
        ("Suppressed by", ", ".join(fault_link(x, 2, known) for x in yaml_list(fm.get("suppressed_by"))) or "—"),
        ("Related", ", ".join(fault_link(x, 2, known) for x in yaml_list(fm.get("related"))) or "—"),
        ("Playbooks", ", ".join(f"[{p}](../../playbooks/{p}.md)" for p in yaml_list(fm.get("playbooks"))) or "—"),
        ("Source", "; ".join(yaml_list(fm.get("source")))),
        ("Operating states", fm.get("operating_states", "")),
    ]
    out += table("| | |", ((f"**{k}**", v) for k, v in rows), path)
    out.append("")

    if fm.get("preconditions"):
        out.append(f"> **Preconditions (host-enforced):** {fm['preconditions']}\n")

    pts = yaml_list(fm.get("points"))
    if pts:
        family = fid.split("-")[0].lower()
        dictionary_path = f"points/{family}.points.json"
        links = Page(path, between=2)
        for point in pts:
            resolved = point_corpus.resolve_bare(dictionary_path, point)
            canonical_family = Path(resolved.path).name.removesuffix(".points.json")
            links.append(
                f"[`{point}`](../../points/{canonical_family}.md#{resolved.name})"
                f" (`{resolved.record['label']}`)"
            )
        linked = ", ".join(links.lines)
        out.append(f"**Points:** {linked}\n")

    outs = yaml_list(fm.get("outputs"))
    if outs:
        out.append("**Outputs:**\n")
        for o in outs:
            out.append(f"- `{o.get('name')}` — {o.get('description', '')}")
        out.append("")

    params = fm.get("params") or {}
    if params:
        out.append("**Parameters:**\n")
        rows = []
        for name, spec in params.items():
            cxf = spec.get("cxf")
            cxf = ", ".join(f"`{c}`" for c in (cxf if isinstance(cxf, list) else [cxf]))
            rows.append((f"`{name}`", spec.get("default"), spec.get("unit", ""), cxf, spec.get("description", "")))
        out += table("| Name | Default | Unit | CXF path | Description |", rows, path)
        out.append("")
        limited = {n: s for n, s in params.items() if "min" in s or "max" in s}
        if limited:
            out.append("**Values a host may set:**\n")
            for name, spec in limited.items():
                unit = "" if spec.get("unit") in (None, "1") else f" {spec['unit']}"
                ends = [f"{word} {spec[key]}{unit}" for key, word in
                        (("min", "at least"), ("max", "at most")) if key in spec]
                out.append(f"- `{name}`: {' and '.join(ends)}. {spec['range_basis']}")
            out.append("")

    # Body: fix diagram and playbook links for the book layout. Diagram
    # images become links to themselves so wide graphs open full-size.
    body = re.sub(r"!\[([^\[\]]*)\]\(diagram\.svg\)",
                  rf"[![\1]({fid}.svg)]({fid}.svg)", body)
    body = body.replace("](diagram.svg)", f"]({fid}.svg)")
    body = body.replace("](../../../playbooks/", "](../../playbooks/")
    out.append(body.rstrip() + "\n")

    vectors_path = fdir / "vectors.json"
    if vectors_path.is_file():
        vec = json.loads(text_of(vectors_path))
        if site_pages.deeper_than(vec, site_pages.MAX_DEPTH):     # Each level is written further to the right.
            raise site_pages.SiteError(f"{site_pages.Now.at}: more than {site_pages.MAX_DEPTH} values "
                                       "stand in each other")
        scenarios = vec.get("scenarios", [])
        clock = vec.get("clock", {})
        out.append(
            f"\n## Test Vectors\n\n{len(scenarios)} scenarios, "
            f"clock step {clock.get('step_s')} s over {clock.get('horizon_s')} s.\n"
        )
        out += table("| Scenario | Description |",
                     ((f"`{s.get('name')}`", s.get("description", "")) for s in scenarios), path)
        out.append("\n<details><summary>vectors.json</summary>\n")
        out.append("```json")
        out.append("".join(Page(path, json.JSONEncoder(indent=2).iterencode(vec), between=0).lines))
        out.append("```\n</details>")

    return "\n".join(out.lines) + "\n"


def build_family(family_dir: Path, known: set, point_corpus, book: Book):
    family = family_dir.name
    dest = f"faults/{family}"

    entries = []
    for fdir in sources_in(family_dir):
        if not (fdir / "card.md").is_file():
            continue
        fid = fdir.name
        fm, body = read_card(fdir / "card.md")
        book.write(f"{dest}/{fid}.md", render_fault_page(fid, fdir, fm, body, known, point_corpus))
        book.copy(f"{dest}/{fid}.oce", fdir / "graph.oce")
        svg = fdir / "diagram.svg"
        if svg.is_file():
            book.write(f"{dest}/{fid}.svg", sized_svg(svg))
        entries.append((fid, fm.get("name", "")))

    # Family index: the README with fault IDs linked to their pages.
    readme = family_dir / "README.md"
    if readme.is_file():
        text = text_of(readme)
        for fid, _ in entries:
            text = text.replace(f"| {fid} |", f"| [{fid}]({fid}.md) |")
        text = text.replace("](../../points/", "](../../points/").replace(
            f"](../../points/{family}.points.json)", f"](../../points/{family}.md)"
        )
        text = text.replace("](../../retired-ids.json)", "](../../registry.md#retired-ids)")
        book.write(f"{dest}/index.md", text)
    return entries


def build_points(point_corpus, book: Book):
    pages = []
    for dictionary_path in point_corpus.paths:
        dictionary = point_corpus.dictionaries[dictionary_path]
        site_pages.Now.at = str(dictionary_path)
        family = Path(dictionary_path).name.removesuffix(".points.json")
        d = dictionary.document
        pts = d.get("points", [])
        out = [f"# Point Dictionary: {family.upper()}\n"]
        if d.get("notes"):
            out.append(f"{d['notes']}\n")
        out += table("| Point | Kind | Unit | Class | Derived | Provisional |", (
            (f"[`{p['name']}`](#{p['name']})", p.get("kind"), p.get("unit"),
             f"`{p['class']['ontology']}:{p['class']['name']}`", "✓" if p.get("derivation") else "",
             "✓" if p.get("provisional") else "") for p in pts), f"points/{family}.md")
        out.append("")
        for p in pts:
            out.append(f'\n## {p["name"]} {{#{p["name"]}}}\n')
            out.append(p.get("description", "") + "\n")
            out.append(f"- **Diagram label:** `{p['label']}`")
            if p.get("role"):
                out.append(f"- **Binding:** {p['role']['binds']}")
            if p.get("component"):
                out.append(f"- **Relation:** {p['component']['relation']}")
            if p.get("belonging"):
                out.append(f"- **Belongs to:** {p['belonging']}")
            if dfn := p.get("derivation"):
                function = dfn["function"]
                computation = f"`oco:{function['name']}`" if function else dfn["computation"]
                out.append(f"- **Computation:** {computation}")
                if dfn['inputs']:
                    out.append("- **Input classes:** " + ", ".join(
                        f"`{i['ontology']}:{i['name']}`" for i in dfn["inputs"]
                    ))
            s223 = p.get("s223")
            if s223 and s223.get("pattern"):
                out.append(f"- **223P:** {s223['pattern']}")
            if p.get("qudt_unit"):
                out.append(f"- **QUDT unit:** `{p['qudt_unit']}`")
            if p.get("notes"):
                out.append(f"\n{p['notes']}")
        if dictionary.imports:
            out.append("\n## Imported points\n")
            for name in sorted(name for path in dictionary.imports for name in point_corpus.dictionaries[path].points):
                resolved = point_corpus.resolve_bare(dictionary_path, name)
                canonical_family = Path(resolved.path).name.removesuffix(
                    ".points.json"
                )
                out.append(
                    f"- [`{name}`]({canonical_family}.md#{resolved.name}) → "
                    f"`{resolved.ref}`"
                )
        book.write(f"points/{family}.md", "\n".join(out) + "\n")
        pages.append(family)
    return pages


def build_clusters(known: set, book: Book):
    d = json.loads(text_of(REPO / "clusters" / "clusters.json"))
    clusters = d.get("clusters", d if isinstance(d, list) else [])
    out = ["# Fault Clusters\n"]
    out.append(
        "Clusters group faults that share a root cause. The **trigger** is the "
        "fault that usually fires first; members refine the diagnosis.\n"
    )
    for c in clusters:
        cid = c["id"]
        out.append(f"\n## {cid} — {c['name']} {{#{cid.lower()}}}\n")
        members = ", ".join(fault_link(m, 0, known) for m in c.get("members", []))
        rows = [("**Trigger**", fault_link(c.get("trigger", ""), 0, known)), ("**Members**", members)]
        if c.get("playbook"):
            pb = c["playbook"]
            if (REPO / "playbooks" / f"{pb}.md").is_file():
                rows.append(("**Playbook**", f"[{pb}](playbooks/{pb}.md)"))
            else:
                rows.append(("**Playbook**", f"{pb} *(planned)*"))
        if c.get("prevalence"):
            rows.append(("**Prevalence**", c["prevalence"]))
        if c.get("energy_impact"):
            rows.append(("**Energy impact**", c["energy_impact"]))
        out += table("| | |", rows, "clusters.md")
        if c.get("description"):
            out.append(f"\n{c['description']}")
    book.write("clusters.md", "\n".join(out) + "\n")


def build_playbooks(known: set, book: Book):
    names = []
    for pfile in sources_in(REPO / "playbooks", "*.md"):
        lines = text_of(pfile).splitlines()
        number, entries = applies_to(pfile, lines)
        links = []
        for identifier, label in entries.items():
            if identifier.startswith("CLU-"):
                link = f"[{identifier}](../clusters.md#{identifier.lower()})"
            else:
                link = fault_link(identifier, 1, known)
            links.append(link + label)
        lines[number - 1] = table_row(("**Applies to**", ", ".join(links)), 2, f"playbooks/{pfile.name}")
        book.write(f"playbooks/{pfile.name}", "\n".join(lines) + "\n")
        title = lines[0].lstrip("# ")
        names.append((pfile.stem, title))
    index = ["# Remediation Playbooks\n"]
    for stem, title in names:
        index.append(f"- [{title}]({stem}.md)")
    book.write("playbooks/index.md", "\n".join(index) + "\n")
    return names


def build_routines(book: Book):
    """Use the existing card/book idiom without treating references as deployments."""
    from tools.lint.routine_bundle import boundary
    from tools.routines.reference import ARTIFACTS, catalog_rows, read_json, safe_path
    site_pages.Now.at = "registry.json"
    rows = catalog_rows(REPO)
    index = ["# Control routines\n",
             ("> **Reference subsequences, not qualified deployments.** These cards expose "
             "independently authored G36-2018 logic for software review. The separate "
             "generated deployment inventory remains empty.\n"),
             ("The 2021 Section 5 planning inventory is unchanged. These 2018 references "
             "do not establish 2021 coverage, a complete terminal controller, field "
             "commissioning, or permission to write to equipment.\n")]
    pages, listed = [], []
    for row in rows:
        directory = safe_path(REPO, row["path"])
        target = f"routines/{row['id']}"
        fm, body = read_card(directory / "card.md")
        if any(fm.get(key) != row[key] for key in ("id", "name", "status")):
            raise ValueError(f"{row['id']}: catalog/card mismatch")
        site_pages.Now.at = f"{row['path']}/interface.json"
        ref = boundary(directory, fm, read_json(directory / "interface.json"))
        out = [f"# {row['id']} — {row['name']}\n",
               ("> **Reference only. No deployment qualification.** Engine replay is "
               "software evidence, not commissioning or safe actuation evidence.\n"),
               *table("| | |", [
                   ("**Status**", row["status"]),
                   ("**Verification**", stamp_text(fm["verified"])),
                   ("**Authoring source**", "[graph.oce](graph.oce)"),
                   ("**Source baseline**", fm["standard"]),
                   ("**Included clauses**", fm["g36"]),
                   ("**Execution profile**", "Algebraic, scalar, Open Control Engine reference replay"),
                   ("**Deployment inventory**", "Not listed"),
               ], f"{target}/index.md"), "",
               "## Typed boundary\n"]
        ports = []
        for direction in ("inputs", "outputs"):
            for name, spec in ref[direction].items():
                detail = spec["type"] + (f" / {spec['unit']}" if "unit" in spec else "")
                if "enum" in spec:
                    detail += "; " + ", ".join(f"{code} {member}" for member, code in spec["enum"].items())
                ports.append((f"`{name}`", direction[:-1], detail))
        out += table("| Port | Direction | Type / unit |", ports, f"{target}/index.md")
        out.append("")
        out.append(re.sub(r"!\[([^\[\]]*)\]\(overview\.svg\)", r"[![\1](overview.svg)](overview.svg)", body))
        # Keep canonical relative links valid by preserving each bundle as a directory.
        book.copy_folder(f"{target}/mutants", directory / "mutants")
        for artifact in ARTIFACTS:
            if artifact == "card.md":
                continue
            source = directory / artifact
            if artifact.endswith(".svg"):
                book.write(f"{target}/{artifact}", sized_svg(source))
            else:
                book.copy(f"{target}/{artifact}", source)
        book.write(f"{target}/index.md", "\n".join(out) + "\n")
        listed.append((f"[{row['name']}]({row['id']}/index.md)", fm["standard"], fm["g36"], "reference"))
        pages.append((row["id"], row["name"]))
    index += table("| Routine | Source | Included behavior | Status |", listed, "routines/index.md")
    guide = text_of(REPO / "routines/README.md")
    index.append("## Reference replay\n" + guide.split("## Reference replay\n", 1)[1].replace("../Handoff.md", "../handoff.md"))
    book.write("routines/index.md", "\n".join(index) + "\n")
    return pages


def read_fault_aliases(root: Path) -> dict:
    errors = []
    site_pages.Now.at = "tools/book/fault-aliases.json"
    aliases = read_json_object(root, site_pages.Now.at, errors)
    if aliases is None:
        raise ValueError("\n".join(errors))
    return aliases


def build_retired(entries, book: Book) -> list[str]:
    """Write a page at each retired id's old address and return the table for the code map."""
    rows = []
    for entry in entries:
        old, since = entry["id"], entry["retired_in"]
        family = old.split("-")[0].lower()
        pages = {new: f"{new.split('-')[0].lower()}/{new}" for new in entry["successors"]}
        html = ", ".join(f'<a href="../{page}.html">{new}</a>' for new, page in pages.items())
        book.write(
            f"faults/{family}/{old}.html",
            f'<!DOCTYPE html><html><head><meta charset="utf-8">\n<title>{old} is retired</title></head>\n'
            f"<body>{old} is retired since release {since}. It is replaced by {html}.</body></html>\n",
        )
        links = ", ".join(f"[{new}](faults/{page}.md)" for new, page in pages.items())
        rows.append((old, since, links))
    return ["\n## Retired ids\n", *table("| Retired ID | Since release | Replaced by |", rows, "registry.md")]


RELEASED_REGISTRY = "https://jscott3201.github.io/open-control-library/registry.html"


def build_guides(registry, playbooks, source: Path, book: Book):
    """Keep links browsable in Git and resolve them to the book's generated pages."""
    targets = {
        "SCHEMA.md": "schema.md",
        **{f"playbooks/{stem}.md": f"playbooks/{stem}.md" for stem, _ in playbooks},
        "routines/README.md": "routines/index.md",
    }
    for row in registry["bundles"]:
        if row["kind"] == "fault":
            targets[f"{row['path']}/card.md"] = f"{row['path']}.md"
        else:
            targets[f"{row['path']}/card.md"] = f"routines/{row['id']}/index.md"
    for dictionary in sources_in(REPO / "points", "*.points.json"):
        targets[f"points/{dictionary.name}"] = (
            f"points/{dictionary.name.removesuffix('.points.json')}.md"
        )

    chapters = []
    for name in ("bindings.md", "replay.md", "routines.md"):
        text = text_of(source / name)
        heading = text.partition("\n")[0]
        if not heading.startswith("# ") or not heading[2:].strip():
            raise ValueError(f"{name}: expected a nonempty H1 on the first line")

        def resolve(match, guide=name):
            path = match[1]
            if path not in targets:
                raise ValueError(f"{guide}: unmapped guide link ../../{path}")
            return "](../" + targets[path]

        text = re.sub(r"\]\(\.\./\.\./([^#)\s]*)", resolve, text)
        text = text.replace(f"]({RELEASED_REGISTRY})", "](../registry.md)")
        book.write(f"guides/{name}", text)
        chapters.append(f"- [{heading[2:].strip()}](guides/{name})")
    return chapters


def make_book() -> tuple[Book, str]:
    """The source of the book, and what is in it."""
    site_pages.check_sources(REPO)
    site_pages.Now.at = "points"
    point_corpus = load_point_corpus(REPO)
    if point_corpus.errors:
        raise site_pages.SiteError(*point_corpus.errors)
    book = Book()

    # Every fault directory that exists in this build gets a page; links to
    # faults outside this set stay plain text.
    known = {
        fdir.name
        for fam in sources_in(REPO / "faults")
        if fam.is_dir()
        for fdir in sources_in(fam)
        if (fdir / "card.md").is_file()
    }

    # Introduction and schema, links rewritten for the book layout.
    if (REPO / "assets").is_dir():
        book.copy_folder("assets", REPO / "assets")
    intro = text_of(REPO / "README.md")
    intro = intro.replace("](book/guides/", "](guides/")
    intro = site_pages.for_readers(intro)
    intro = intro.replace(f"]({RELEASED_REGISTRY})", "](registry.md)")
    intro = intro.replace("](SCHEMA.md", "](schema.md")
    intro = intro.replace("](routines/README.md", "](routines/index.md")
    handoff = text_of(REPO / "Handoff.md")
    handoff = handoff.replace("](routines/README.md)", "](routines/index.md)")
    handoff = handoff.replace("](routines/g36/PASS1-REVIEW.md)", "](routine-review.md)")
    book.write("handoff.md", handoff)
    book.copy("routine-review.md", REPO / "routines/g36/PASS1-REVIEW.md")
    # Contributor and license files live in the repository, not the book.
    for path in ("AGENTS.md", "book/README.md", "LICENSE-APACHE", "LICENSE-MIT"):
        intro = intro.replace(
            f"]({path}",
            f"](https://github.com/jscott3201/open-control-library/blob/main/{path}",
        )
    intro += (
        "\n---\n\n*This book is generated from the repository by "
        "`tools/book/generate.py`; the files above are the source of truth.*\n"
    )
    book.write("index.md", intro)
    book.copy("schema.md", REPO / "SCHEMA.md")

    families = {}
    for fam in sources_in(REPO / "faults"):
        if fam.is_dir():
            entries = build_family(fam, known, point_corpus, book)
            if entries:
                families[fam.name] = entries

    # Fault code map: the registry rendered as one library-wide table.
    registry = json.loads(text_of(REPO / "registry.json"))
    faults = [row for row in registry["bundles"] if row["kind"] == "fault"]
    ids = {row["id"] for row in faults}

    # Legacy-URL redirect stubs: pre-renumbering pages redirect to the new
    # ids so external links keep working (mdBook copies non-md files from
    # src into the output verbatim).
    redirect_html = (
        '<!DOCTYPE html><html><head><meta charset="utf-8">\n'
        '<meta http-equiv="refresh" content="0; url={new}.html">\n'
        '<link rel="canonical" href="{new}.html">\n'
        '<title>{old} moved to {new}</title></head>\n'
        '<body>This rule is now <a href="{new}.html">{new}</a>.</body></html>\n'
    )
    aliases = read_fault_aliases(REPO)
    legacy = {}
    for old, new in aliases.items():
        if not re.fullmatch(r"[A-Z]+-FC-[0-9]{3}", old) or new not in ids:
            raise ValueError(f"invalid fault redirect: {old} -> {new}")
        legacy.setdefault(new, []).append(old)
        fam = new.split("-")[0].lower()
        if fam in families:
            book.write(f"faults/{fam}/{old}.html", redirect_html.format(old=old, new=new))
    site_pages.Now.at = "registry.json"
    reg = ["# Fault Code Map\n",
           ("One row per rule, from [`registry.json`](https://github.com/"
           "jscott3201/open-control-library/blob/main/registry.json). "
           "`Legacy ID` is the rule's pre-renumbering code.\n")]
    reg += table("| ID | Name | Family | Method | Status | Legacy ID |", (
        (f"[{r['id']}](faults/{r['equipment']}/{r['id']}.md)", r["name"], r["equipment"].upper(),
         r["method"], r["status"], ", ".join(legacy.get(r["id"], [])) or "—") for r in faults), "registry.md")
    site_pages.Now.at = "retired-ids.json"
    reg += build_retired(read_retired(REPO), book)
    book.write("registry.md", "\n".join(reg) + "\n")

    build_clusters(known, book)
    playbooks = build_playbooks(known, book)
    point_pages = build_points(point_corpus, book)

    routine_pages = build_routines(book)
    summary = [
        "# Summary\n",
        "[Introduction](index.md)\n",
        "# Worked examples\n",
        *build_guides(registry, playbooks, REPO / "book/guides", book),
        "\n# Control Routines\n",
        "- [Reference catalog](routines/index.md)",
    ]
    for rid, name in routine_pages:
        summary.append(f"  - [{name}](routines/{rid}/index.md)")
        summary.append(f"    - [Source interpretation](routines/{rid}/source.md)")
    summary.append("\n# Fault Rules\n")
    for fam, entries in families.items():
        summary.append(f"- [{fam.upper()}](faults/{fam}/index.md)")
        for fid, name in entries:
            summary.append(f"  - [{fid} — {name}](faults/{fam}/{fid}.md)")
    summary.append("\n# Reference\n")
    summary.append("- [Schema](schema.md)")
    summary.append("- [G36 first-pass review](routine-review.md)")
    summary.append("- [G36 agent handoff](handoff.md)")
    summary.append("- [Fault Code Map](registry.md)")
    summary.append("- [Fault Clusters](clusters.md)")
    summary.append("- [Playbooks](playbooks/index.md)")
    for stem, title in playbooks:
        summary.append(f"  - [{title}](playbooks/{stem}.md)")
    for fam in point_pages:
        summary.append(f"- [Point Dictionary: {fam.upper()}](points/{fam}.md)")
    book.write("SUMMARY.md", "\n".join(summary) + "\n")

    site_pages.Now.at = ""
    n_pages = sum(len(e) for e in families.values())
    return book, (f"{n_pages} fault pages, {len(playbooks)} playbooks, "
                  f"{len(point_pages)} point dictionaries, {len(routine_pages)} reference routines")


def write_book(folder: Path) -> list[str]:
    """Write the source tree of the book and say what is in it."""
    def make():
        book, said = make_book()
        return book.save, [f"generated book/src: {said}"]

    return site_pages.replace_output(REPO, folder, make)


def book_pages() -> tuple[dict[str, str], str]:
    """The pages of the book for the common site, without the files beside them."""
    book, said = make_book()
    return book.pages(), said


def unexpected(error: Exception) -> str:
    """One line for what no check has foreseen, most often a source of another shape.

    It names the file that the run was at and the last line of this repository's code.
    """
    places = [frame for frame in traceback.extract_tb(error.__traceback__)
              if Path(frame.filename).is_relative_to(ROOT)]
    place = f" ({Path(places[-1].filename).relative_to(ROOT)}:{places[-1].lineno})" if places else ""
    at = f"{site_pages.Now.at}: " if site_pages.Now.at else ""
    said = str(error).replace(f"{REPO}/", "")
    return f"{at}{type(error).__name__}: {said}{place}"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Generate the documentation from the repository.")
    parser.add_argument("--site", action="store_true",
                        help="write the pages and the list for the common documentation site")
    site = parser.parse_args(argv).site
    site_pages.Now.at = ""
    try:
        said = site_pages.write_site(REPO, SITE, book_pages) if site else write_book(SRC)
    except site_pages.SiteError as error:
        mistakes = [*error.args, *getattr(error, "__notes__", [])]
    except Exception as error:      # The command promises a line, also for what nobody has foreseen.
        mistakes = [unexpected(error), *getattr(error, "__notes__", [])]
    else:
        for line in said:
            print(site_pages.one_line(line))
        return 0
    for mistake in mistakes:
        print("FAIL: " + site_pages.one_line(mistake), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())

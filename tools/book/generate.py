"""Generate the mdBook source tree from the repository's canonical files.

Single source of truth stays in faults/, routines/, playbooks/, clusters/, points/ and
SCHEMA.md — this script derives book/src/ from them at build time and is run
by CI before `mdbook build`. Nothing under book/src/ is ever edited by hand.

Usage: python3 tools/book/generate.py   (from the repo root or anywhere)
"""

import json
import re
import shutil
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.lint.catalog import applies_to
from tools.lint.registry import read_retired
from tools.point_resolution import load_point_corpus, read_json_object

SRC = REPO / "book" / "src"

FRONTMATTER_RE = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)


def read_card(card_path: Path):
    text = card_path.read_text(encoding="utf-8")
    m = FRONTMATTER_RE.match(text)
    if not m:
        sys.exit(f"{card_path}: no YAML frontmatter")
    fm = yaml.safe_load(m.group(1))
    body = text[m.end():]
    return fm, body


SVG_ROOT_RE = re.compile(r"<svg\b[^>]*>")
SVG_VIEWBOX_RE = re.compile(
    r'viewBox="\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)\s*"'
)


def copy_svg(src: Path, dst: Path):
    """Copy an SVG, injecting width/height from the viewBox when absent.

    An <svg> with only a viewBox has no intrinsic size inside an <img>
    element. The book wraps diagrams in shrink-to-fit self-links, and the
    max-width:100% / shrink-to-fit circularity collapses intrinsic-size-less
    images to 0x0 — they load but render invisible. Explicit pixel
    attributes restore the intrinsic size; book/custom.css scales them back
    down responsively.
    """
    text = src.read_text(encoding="utf-8")
    m = SVG_ROOT_RE.search(text)
    if m and not re.search(r'(?<![-\w])(width|height)\s*=', m.group(0)):
        vb = SVG_VIEWBOX_RE.search(m.group(0))
        if vb:
            w, h = vb.group(1), vb.group(2)
            text = (text[: m.end() - 1]
                    + f' width="{w}" height="{h}">'
                    + text[m.end():])
    dst.write_text(text, encoding="utf-8")


def fault_link(fid: str, from_depth: int, known: set) -> str:
    """Markdown link to a fault page if it exists in this build, else plain text."""
    if fid in known:
        prefix = "../" * from_depth
        family = fid.split("-")[0].lower()
        return f"[{fid}]({prefix}faults/{family}/{fid}.md)"
    return fid


def yaml_list(v):
    return v if isinstance(v, list) else ([] if v is None else [v])


def table_cell(value) -> str:
    """A value as the text of one table cell, which a `|` or the end of its line would cut.

    mdBook and the parser of the documentation site both show `\\|` as `|`, in code too. A value that
    has it already stays as it is. After two backslashes the two read a `|` differently, so a `|`
    with an even number before it gets one more.
    """
    lines = re.split(r"[\r\n]+", str(value))
    text = lines[0] if len(lines) == 1 else " ".join(filter(None, map(str.strip, lines)))
    return re.sub(r"(?<!\\)((?:\\\\)*)\|", r"\1\\|", text)


def cells_in(line: str) -> int:
    """How many cells a reader finds in a row that starts and ends with `|`."""
    return len(re.findall(r"(?<!\\)(?:\\\\)*\|", line)) - 1


def table_row(values, columns: int) -> str:
    """One row. A reader would never see a cell beyond the header, so such a row is refused."""
    line = "| " + " | ".join(map(table_cell, values)) + " |"
    if (found := cells_in(line)) != columns:
        raise ValueError(f"a table row has {found} cells, and its header has {columns}: {line[:200]}")
    return line


def table(header: str, rows) -> list[str]:
    """The lines of a table. Every table that this script makes is written here."""
    columns = cells_in(header)
    return [header, "|" + "---|" * columns, *(table_row(row, columns) for row in rows)]


def stamp_text(stamp: dict) -> str:
    score = stamp["mutants"]
    return (
        f"engine `{stamp['engine_version']}`, `{stamp['content_id']}`, "
        f"vectors `{stamp['spec_id']}`, {score['caught']}/{score['total']} mutants caught"
    )


def render_fault_page(
    fid: str, fdir: Path, fm: dict, body: str, known: set, point_corpus
) -> str:
    out = [f"# {fid} — {fm.get('name', '')}\n"]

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
    out += table("| | |", ((f"**{k}**", v) for k, v in rows))
    out.append("")

    if fm.get("preconditions"):
        out.append(f"> **Preconditions (host-enforced):** {fm['preconditions']}\n")

    pts = yaml_list(fm.get("points"))
    if pts:
        family = fid.split("-")[0].lower()
        dictionary_path = f"points/{family}.points.json"
        links = []
        for point in pts:
            resolved = point_corpus.resolve_bare(dictionary_path, point)
            canonical_family = Path(resolved.path).name.removesuffix(".points.json")
            links.append(
                f"[`{point}`](../../points/{canonical_family}.md#{resolved.name})"
                f" (`{resolved.record['label']}`)"
            )
        linked = ", ".join(links)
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
        out += table("| Name | Default | Unit | CXF path | Description |", rows)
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
    body = re.sub(r"!\[([^\]]*)\]\(diagram\.svg\)",
                  rf"[![\1]({fid}.svg)]({fid}.svg)", body)
    body = body.replace("](diagram.svg)", f"]({fid}.svg)")
    body = body.replace("](../../../playbooks/", "](../../playbooks/")
    out.append(body.rstrip() + "\n")

    vectors_path = fdir / "vectors.json"
    if vectors_path.is_file():
        vec = json.loads(vectors_path.read_text(encoding="utf-8"))
        scenarios = vec.get("scenarios", [])
        clock = vec.get("clock", {})
        out.append(
            f"\n## Test Vectors\n\n{len(scenarios)} scenarios, "
            f"clock step {clock.get('step_s')} s over {clock.get('horizon_s')} s.\n"
        )
        out += table("| Scenario | Description |",
                     ((f"`{s.get('name')}`", s.get("description", "")) for s in scenarios))
        out.append("\n<details><summary>vectors.json</summary>\n")
        out.append("```json")
        out.append(json.dumps(vec, indent=2))
        out.append("```\n</details>")

    return "\n".join(out) + "\n"


def build_family(family_dir: Path, known: set, point_corpus):
    family = family_dir.name
    dest = SRC / "faults" / family
    dest.mkdir(parents=True, exist_ok=True)

    entries = []
    for fdir in sorted(family_dir.iterdir()):
        if not (fdir / "card.md").is_file():
            continue
        fid = fdir.name
        fm, body = read_card(fdir / "card.md")
        (dest / f"{fid}.md").write_text(
            render_fault_page(fid, fdir, fm, body, known, point_corpus),
            encoding="utf-8",
        )
        shutil.copyfile(fdir / "graph.oce", dest / f"{fid}.oce")
        svg = fdir / "diagram.svg"
        if svg.is_file():
            copy_svg(svg, dest / f"{fid}.svg")
        entries.append((fid, fm.get("name", "")))

    # Family index: the README with fault IDs linked to their pages.
    readme = family_dir / "README.md"
    if readme.is_file():
        text = readme.read_text(encoding="utf-8")
        for fid, _ in entries:
            text = text.replace(f"| {fid} |", f"| [{fid}]({fid}.md) |")
        text = text.replace("](../../points/", "](../../points/").replace(
            f"](../../points/{family}.points.json)", f"](../../points/{family}.md)"
        )
        text = text.replace("](../../retired-ids.json)", "](../../registry.md#retired-ids)")
        (dest / "index.md").write_text(text, encoding="utf-8")
    return entries


def build_points(point_corpus, dest=None):
    dest = SRC / "points" if dest is None else Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    pages = []
    for dictionary_path in point_corpus.paths:
        dictionary = point_corpus.dictionaries[dictionary_path]
        family = Path(dictionary_path).name.removesuffix(".points.json")
        d = dictionary.document
        pts = d.get("points", [])
        out = [f"# Point Dictionary: {family.upper()}\n"]
        if d.get("notes"):
            out.append(f"{d['notes']}\n")
        out += table("| Point | Kind | Unit | Class | Derived | Provisional |", (
            (f"[`{p['name']}`](#{p['name']})", p.get("kind"), p.get("unit"),
             f"`{p['class']['ontology']}:{p['class']['name']}`", "✓" if p.get("derivation") else "",
             "✓" if p.get("provisional") else "") for p in pts))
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
        (dest / f"{family}.md").write_text("\n".join(out) + "\n", encoding="utf-8")
        pages.append(family)
    return pages


def build_clusters(known: set):
    d = json.loads((REPO / "clusters" / "clusters.json").read_text(encoding="utf-8"))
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
        out += table("| | |", rows)
        if c.get("description"):
            out.append(f"\n{c['description']}")
    (SRC / "clusters.md").write_text("\n".join(out) + "\n", encoding="utf-8")


def build_playbooks(known: set):
    dest = SRC / "playbooks"
    dest.mkdir(parents=True, exist_ok=True)
    names = []
    for pfile in sorted((REPO / "playbooks").glob("*.md")):
        lines = pfile.read_text(encoding="utf-8").splitlines()
        number, entries = applies_to(pfile, lines)
        links = []
        for identifier, label in entries.items():
            if identifier.startswith("CLU-"):
                link = f"[{identifier}](../clusters.md#{identifier.lower()})"
            else:
                link = fault_link(identifier, 1, known)
            links.append(link + label)
        lines[number - 1] = table_row(("**Applies to**", ", ".join(links)), 2)
        (dest / pfile.name).write_text("\n".join(lines) + "\n", encoding="utf-8")
        title = lines[0].lstrip("# ")
        names.append((pfile.stem, title))
    index = ["# Remediation Playbooks\n"]
    for stem, title in names:
        index.append(f"- [{title}]({stem}.md)")
    (dest / "index.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    return names


def build_routines(destination=None):
    """Use the existing card/book idiom without treating references as deployments."""
    from tools.lint.routine_bundle import boundary
    from tools.routines.reference import ARTIFACTS, catalog_rows, read_json, safe_path
    destination = destination or SRC / "routines"
    destination.mkdir(parents=True, exist_ok=True)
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
        target = destination / row["id"]
        target.mkdir()
        fm, body = read_card(directory / "card.md")
        if any(fm.get(key) != row[key] for key in ("id", "name", "status")):
            raise ValueError(f"{row['id']}: catalog/card mismatch")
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
               ]), "",
               "## Typed boundary\n"]
        ports = []
        for direction in ("inputs", "outputs"):
            for name, spec in ref[direction].items():
                detail = spec["type"] + (f" / {spec['unit']}" if "unit" in spec else "")
                if "enum" in spec:
                    detail += "; " + ", ".join(f"{code} {member}" for member, code in spec["enum"].items())
                ports.append((f"`{name}`", direction[:-1], detail))
        out += table("| Port | Direction | Type / unit |", ports)
        out.append("")
        out.append(re.sub(r"!\[([^\]]*)\]\(overview\.svg\)", r"[![\1](overview.svg)](overview.svg)", body))
        # Keep canonical relative links valid by preserving each bundle as a directory.
        shutil.copytree(directory / "mutants", target / "mutants")
        for artifact in ARTIFACTS:
            if artifact == "card.md":
                continue
            source = directory / artifact
            if artifact.endswith(".svg"):
                copy_svg(source, target / artifact)
            else:
                shutil.copyfile(source, target / artifact)
        (target / "index.md").write_text("\n".join(out) + "\n", encoding="utf-8")
        listed.append((f"[{row['name']}]({row['id']}/index.md)", fm["standard"], fm["g36"], "reference"))
        pages.append((row["id"], row["name"]))
    index += table("| Routine | Source | Included behavior | Status |", listed)
    guide = (REPO / "routines/README.md").read_text(encoding="utf-8")
    index.append("## Reference replay\n" + guide.split("## Reference replay\n", 1)[1].replace("../Handoff.md", "../handoff.md"))
    (destination / "index.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    return pages


def read_fault_aliases(root: Path) -> dict:
    errors = []
    aliases = read_json_object(root, "tools/book/fault-aliases.json", errors)
    if aliases is None:
        raise ValueError("\n".join(errors))
    return aliases


def build_retired(entries, source: Path) -> list[str]:
    """Write a page at each retired id's old address and return the table for the code map."""
    rows = []
    for entry in entries:
        old, since = entry["id"], entry["retired_in"]
        family = old.split("-")[0].lower()
        pages = {new: f"{new.split('-')[0].lower()}/{new}" for new in entry["successors"]}
        html = ", ".join(f'<a href="../{page}.html">{new}</a>' for new, page in pages.items())
        (source / "faults" / family / f"{old}.html").write_text(
            f'<!DOCTYPE html><html><head><meta charset="utf-8">\n<title>{old} is retired</title></head>\n'
            f"<body>{old} is retired since release {since}. It is replaced by {html}.</body></html>\n",
            encoding="utf-8",
        )
        links = ", ".join(f"[{new}](faults/{page}.md)" for new, page in pages.items())
        rows.append((old, since, links))
    return ["\n## Retired ids\n", *table("| Retired ID | Since release | Replaced by |", rows)]


RELEASED_REGISTRY = "https://jscott3201.github.io/open-control-library/registry.html"


def build_guides(registry, playbooks, source: Path, destination: Path):
    """Keep links browsable in Git and resolve them to the book's generated pages."""
    destination.mkdir()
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
    for dictionary in (REPO / "points").glob("*.points.json"):
        targets[f"points/{dictionary.name}"] = (
            f"points/{dictionary.name.removesuffix('.points.json')}.md"
        )

    chapters = []
    for name in ("bindings.md", "replay.md", "routines.md"):
        text = (source / name).read_text(encoding="utf-8")
        heading = text.partition("\n")[0]
        if not heading.startswith("# ") or not heading[2:].strip():
            raise ValueError(f"{name}: expected a nonempty H1 on the first line")

        def resolve(match, guide=name):
            path = match[1]
            if path not in targets:
                raise ValueError(f"{guide}: unmapped guide link ../../{path}")
            return "](../" + targets[path]

        text = re.sub(r"\]\(\.\./\.\./([^#)]*)", resolve, text)
        text = text.replace(f"]({RELEASED_REGISTRY})", "](../registry.md)")
        (destination / name).write_text(text, encoding="utf-8")
        chapters.append(f"- [{heading[2:].strip()}](guides/{name})")
    return chapters


def main():
    point_corpus = load_point_corpus(REPO).require_valid()
    if SRC.exists():
        shutil.rmtree(SRC)
    SRC.mkdir(parents=True)

    # Every fault directory that exists in this build gets a page; links to
    # faults outside this set stay plain text.
    known = {
        fdir.name
        for fam in sorted((REPO / "faults").iterdir())
        if fam.is_dir()
        for fdir in fam.iterdir()
        if (fdir / "card.md").is_file()
    }

    # Introduction and schema, links rewritten for the book layout.
    if (REPO / "assets").is_dir():
        shutil.copytree(REPO / "assets", SRC / "assets")
        for asset_svg in (SRC / "assets").rglob("*.svg"):
            copy_svg(asset_svg, asset_svg)
    intro = (REPO / "README.md").read_text(encoding="utf-8")
    intro = intro.replace("](book/guides/", "](guides/")
    intro = re.sub(
        r"<!-- repository-only -->.*?<!-- /repository-only -->\n",
        "",
        intro,
        flags=re.DOTALL,
    )
    intro = intro.replace(f"]({RELEASED_REGISTRY})", "](registry.md)")
    intro = intro.replace("](SCHEMA.md", "](schema.md")
    intro = intro.replace("](routines/README.md", "](routines/index.md")
    handoff = (REPO / "Handoff.md").read_text(encoding="utf-8")
    handoff = handoff.replace("](routines/README.md)", "](routines/index.md)")
    handoff = handoff.replace("](routines/g36/PASS1-REVIEW.md)", "](routine-review.md)")
    (SRC / "handoff.md").write_text(handoff, encoding="utf-8")
    shutil.copyfile(REPO / "routines/g36/PASS1-REVIEW.md", SRC / "routine-review.md")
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
    (SRC / "index.md").write_text(intro, encoding="utf-8")
    shutil.copy(REPO / "SCHEMA.md", SRC / "schema.md")

    families = {}
    for fam in sorted((REPO / "faults").iterdir()):
        if fam.is_dir():
            entries = build_family(fam, known, point_corpus)
            if entries:
                families[fam.name] = entries

    # Fault code map: the registry rendered as one library-wide table.
    registry = json.loads((REPO / "registry.json").read_bytes())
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
        stub_dir = SRC / "faults" / fam
        if stub_dir.is_dir():
            (stub_dir / f"{old}.html").write_text(
                redirect_html.format(old=old, new=new), encoding="utf-8"
            )
    reg = ["# Fault Code Map\n",
           ("One row per rule, from [`registry.json`](https://github.com/"
           "jscott3201/open-control-library/blob/main/registry.json). "
           "`Legacy ID` is the rule's pre-renumbering code.\n")]
    reg += table("| ID | Name | Family | Method | Status | Legacy ID |", (
        (f"[{r['id']}](faults/{r['equipment']}/{r['id']}.md)", r["name"], r["equipment"].upper(),
         r["method"], r["status"], ", ".join(legacy.get(r["id"], [])) or "—") for r in faults))
    reg += build_retired(read_retired(REPO), SRC)
    (SRC / "registry.md").write_text("\n".join(reg) + "\n", encoding="utf-8")

    build_clusters(known)
    playbooks = build_playbooks(known)
    point_pages = build_points(point_corpus)

    routine_pages = build_routines()
    summary = [
        "# Summary\n",
        "[Introduction](index.md)\n",
        "# Worked examples\n",
        *build_guides(registry, playbooks, REPO / "book/guides", SRC / "guides"),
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
    (SRC / "SUMMARY.md").write_text("\n".join(summary) + "\n", encoding="utf-8")

    n_pages = sum(len(e) for e in families.values())
    print(f"generated book/src: {n_pages} fault pages, {len(playbooks)} playbooks, "
          f"{len(point_pages)} point dictionaries, {len(routine_pages)} reference routines")


if __name__ == "__main__":
    main()

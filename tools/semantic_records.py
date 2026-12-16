"""Check derived scalar boundary records without loading graphs or writing files."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from tools.lint import point_semantics, routine_bundle
from tools.lint.fault_bundle import CARD_SCHEMA
from tools.lint.registry import read_rows
from tools.point_resolution import PointCorpus, load_point_corpus, read_json_object

Record = tuple[str, str, str, str]
ROOT = Path(__file__).resolve().parents[1]


class EvidenceLoader(yaml.SafeLoader):
    """Refuse shadowed evidence without altering any other card reader."""

    def construct_mapping(self, node, deep=False):
        self.flatten_mapping(node)
        result = {}
        for key, value in self.construct_pairs(node, deep=deep):
            if key in result:
                raise ValueError(f"duplicate card key: {key}")
            result[key] = value
        return result


def registered_card(directory: Path, repo: Path, row: dict) -> dict:
    relative = directory.relative_to(repo).as_posix()
    if row["path"] != relative or directory.resolve() != repo.resolve() / relative:
        raise ValueError(f"{relative}: registry path mismatch")
    opening, front, _ = (directory / "card.md").read_text().split("---\n", 2)
    card = yaml.load(front, Loader=EvidenceLoader)
    if opening or not isinstance(card, dict):
        raise ValueError(f"{relative}: invalid card front matter")
    for field in ("id", "kind", "status", "equipment", "verified"):
        if card.get(field) != row.get(field):
            raise ValueError(f"{relative}: registry/card {field} mismatch")
    if card["kind"] == "fault":
        expected = f"faults/{card['equipment']}/{card['id']}"
        if relative != expected:
            raise ValueError(f"{relative}: wrong fault location")
    elif not relative.startswith("routines/g36/"):
        raise ValueError(f"{relative}: wrong routine location")
    return card


@dataclass(frozen=True)
class Annotation:
    primitive: str
    unit: str | None
    records: tuple[Record, ...]


def checked_points(repo: Path) -> PointCorpus:
    """Resolve only explicit imports and check namespace versions before expansion."""
    corpus = load_point_corpus(repo).require_valid()
    errors: list[str] = []
    pins = read_json_object(repo, point_semantics.PINS_PATH, errors)
    expected = point_semantics._load_namespace_expectations(pins, errors)
    for path in corpus.paths:
        point_semantics._validate_namespaces(
            corpus.documents[path]["namespaces"], path, expected, errors
        )
    if errors:
        raise ValueError("\n".join(errors))
    return corpus


def point_record(claims: dict) -> Record:
    payload = json.dumps(
        claims,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )
    return ("OCE-Point", "1", "application/json", payload)


def fault_input(corpus: PointCorpus, family: str, name: str) -> Annotation:
    resolved = corpus.resolve_bare(f"points/{family}.points.json", name)
    document = corpus.documents[resolved.path]
    namespaces = document["namespaces"]
    point = resolved.record

    def iri(term):
        if term["ontology"] not in ("oco", "brick"):
            raise ValueError(f"{resolved.ref}: unsupported class namespace")
        return namespaces[term["ontology"]]["iri"] + term["name"]

    claims = {
        "name": name,
        "label": point["label"],
        "class": iri(point["class"]),
        "sourceUnit": point["unit"],
    }
    if "provisional" in point and type(point["provisional"]) is not bool:
        raise ValueError(f"{resolved.ref}: invalid provisional flag")
    for field in ("s223", "provisional", "belonging", "role"):
        if point.get(field) is not None:
            claims[field] = point[field]
    if document["equipment_class"] is not None:
        claims["equipment"] = iri(document["equipment_class"])
    if point["qudt_unit"] is not None:
        claims["unit"] = namespaces["unit"]["iri"] + point["qudt_unit"]
    if point["component"] is not None:
        claims.update(
            component=iri(point["component"]), relation=point["component"]["relation"]
        )
    if len({"role", "component", "belonging"} & claims.keys()) > 1:
        raise ValueError(f"{resolved.ref}: conflicting selectors")
    if "derivation" in point:
        d = point["derivation"]
        if (d["computation"] is None) == (d["function"] is None):
            raise ValueError(f"{resolved.ref}: ambiguous derivation")
        values = [iri(item) for item in d["inputs"]]
        if d["function"] is None:
            claims["derivation"] = {"inputs": values, "computation": d["computation"]}
        else:
            claims["derivation"] = {"inputs": values, "function": iri(d["function"])}
    kind = {"bool": "Boolean", "real": "Real", "int": "Integer"}[point["kind"]]
    return Annotation(kind, None, (point_record(claims),))


def annotations(
    directory: Path, card: dict, corpus: PointCorpus
) -> dict[tuple[str, str], Annotation]:
    """Produce one ordered list per source use, keyed by direction and bare name."""
    result = {}

    def add(side, name, annotation):
        if (side, name) in result:
            raise ValueError(f"duplicate {side} declaration {name}")
        result[side, name] = annotation

    if card["schema"] != CARD_SCHEMA:
        raise ValueError("unsupported card schema")
    if (card["kind"], card["status"]) not in {
        ("fault", "verified"),
        ("routine", "reference"),
    } or not card.get("verified"):
        raise ValueError("expected a stamped verified fault or reference routine")
    if card["kind"] == "fault":
        for name in card["points"]:
            add("in", name, fault_input(corpus, card["equipment"], name))
        for output in card["outputs"]:
            name, description = output["name"], output["description"]
            if not isinstance(description, str) or not description.strip():
                raise ValueError(f"{name}: missing output description")
            records = (
                point_record({"name": name}),
                ("OCL-Output", "1", "text/plain", description),
            )
            add("out", name, Annotation("Boolean", None, records))
    elif card["kind"] == "routine":
        errors: list[str] = []
        interface = read_json_object(directory, "interface.json", errors)
        if interface is None:
            raise ValueError("\n".join(errors))
        if (
            interface.get("schema") != "cxf-library/routine-interface/v3"
            or interface["canonical_id"] != card["id"]
        ):
            raise ValueError("unsupported routine interface")
        # RB-2 checks scalar presence, alias units and the card's local enum codes.
        contract = routine_bundle.boundary(directory, card, interface)
        types = {t["id"]: t for t in interface["types"]}
        if len(types) != len(interface["types"]):
            raise ValueError("duplicate interface type")
        for connector in interface["connectors"]:
            direction, name = connector["direction"], connector["id"]
            side = {"input": "in", "output": "out"}[direction]
            spec = contract[direction + "s"][name]
            use = connector["type"]
            definition = types[use["type"]] if use["kind"] == "named" else use
            unit = definition.get("unit")
            if unit != spec.get("unit"):
                raise ValueError(f"{name}: unsupported interface unit")
            claims = {"name": name}
            if unit is not None:
                claims["sourceUnit"] = unit
            add(
                side,
                name,
                Annotation(spec["type"].title(), unit, (point_record(claims),)),
            )
    else:
        raise ValueError("unsupported bundle kind")
    return result


def record_suffix(records: tuple[Record, ...]) -> str:
    """Quote only the @record fields; oce fmt owns canonical author spelling."""

    def quote(value: str) -> str:
        # The author prescan refuses raw C1/bidi controls. Apart from LF the
        # printer spells controls as lowercase Unicode escapes, not \r or \t.
        spelling = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        escaped = re.sub(
            r"[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]",
            lambda m: f"\\u{ord(m[0]):04x}",
            spelling,
        )
        return f'"{escaped}"'

    return "".join(
        " @record(" + ",".join(quote(value) for value in record) + ")"
        for record in records
    )


def annotate(
    text: str, bundle: str, evidence: dict[tuple[str, str], Annotation]
) -> str:
    """Append metadata to the current Library's flat, unannotated declaration lines."""
    if not text.startswith(f"sequence {bundle.lower().replace('-', '_')}\n"):
        raise ValueError(f"{bundle}: wrong sequence")
    if "@record" in text:
        raise ValueError(f"{bundle}: expected unannotated source")
    pending = evidence.copy()
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if not re.match(r"^\s*(in|out)\b", line):
            continue
        match = re.fullmatch(
            r"(in|out) (\w+) : (Boolean|Integer|Real)(?: @unit (\S+))?(?: @min \S+)?(?: @max \S+)?",
            line,
        )
        if not match:
            raise ValueError(f"{bundle}: unsupported declaration: {line}")
        side, name, primitive, unit = match.groups()
        item = pending.pop((side, name), None)
        if item is None or (item.primitive, item.unit) != (primitive, unit):
            raise ValueError(f"{bundle}: unexpected or mismatched {side} {name}")
        lines[i] += record_suffix(item.records)
    if pending:
        raise ValueError(f"{bundle}: missing declarations {sorted(pending)}")
    return "\n".join(lines)


def plain_source(text: bytes) -> bytes:
    """Remove declaration suffixes in memory for the independent plain-ID control."""
    return b"\n".join(
        line.partition(b" @record(")[0] if line.startswith((b"in ", b"out ")) else line
        for line in text.split(b"\n")
    )


def annotated_source(
    directory: Path, corpus: PointCorpus, *, repo: Path = ROOT, row: dict | None = None
) -> bytes:
    """Check one registered source, with an optional pre-read row for corpus runs."""
    if row is None:
        matches = [r for r in read_rows(repo) if repo / r["path"] == directory]
        if len(matches) != 1:
            raise ValueError(f"{directory.name}: expected exactly one registry path")
        row = matches[0]
    card = registered_card(directory, repo, row)
    evidence = annotations(directory, card, corpus)
    tracked = (directory / "graph.oce").read_bytes()
    expected = annotate(plain_source(tracked).decode(), card["id"], evidence)
    if tracked != expected.encode():
        raise ValueError(f"{card['id']}: missing or stale boundary records (G-9/G-11)")
    for mutant in (directory / "mutants").glob("*.oce"):
        if re.search(rb"@(?:record|brick|s223|qudt|haystack)\b", mutant.read_bytes()):
            raise ValueError(f"{mutant.name}: annotated mutant (G-11)")
    return tracked

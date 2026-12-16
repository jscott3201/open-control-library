"""Test-only source oracle. Never import a library resolver, writer or engine here."""

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
TABLE = Path(__file__).with_name("fixtures") / "semantic-subjects.tsv"
NS = "urn:open-control-library:bundle:"
Record = tuple[str, str, str, str]
Key = tuple[str, str, str]


@dataclass(frozen=True)
class Subject:
    bundle: str
    direction: str
    iri: str
    primitive: str
    source: str
    records: tuple[Record, ...]

    @property
    def key(self) -> Key:
        return self.bundle, self.direction, self.iri

    @property
    def root(self) -> str:
        return self.iri.rsplit(".", 1)[0]


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key: {key}")
        result[key] = value
    return result


def read(path: Path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


class CardLoader(yaml.SafeLoader):
    """Do not let a repeated field shadow the original source evidence."""

    def construct_mapping(self, node, deep=False):
        return unique(self.construct_pairs(node, deep=deep))


def front_matter(text: str):
    return yaml.load(text.split("---\n", 2)[1], Loader=CardLoader)


def frozen() -> list[Subject]:
    """Read literal fields, without stripping or reserializing any payload."""
    lines = TABLE.read_bytes().decode("utf-8").split("\n")
    if lines.pop() != "" or lines != sorted(lines):
        raise ValueError("expected sorted rows with final LF")
    rows = []
    for number, line in enumerate(lines, 1):
        fields = line.split("\t")
        if len(fields) not in (9, 13) or "" in fields or "\r" in line:
            raise ValueError(f"invalid subject row {number}")
        bundle, side, iri, primitive, ref, *rest = fields
        records = tuple(
            (rest[i], rest[i + 1], rest[i + 2], rest[i + 3])
            for i in range(0, len(rest), 4)
        )
        rows.append(Subject(bundle, side, iri, primitive, ref, records))
    return rows


def index(rows: Iterable[Subject]) -> dict[Key, Subject]:
    return unique((row.key, row) for row in rows)


def compare(expected: Iterable[Subject], actual: Iterable[Subject]) -> None:
    """Compare keyed observations without interpreting the four UTF-8 strings."""
    left, right = index(expected), index(actual)
    missing, extra = left.keys() - right.keys(), right.keys() - left.keys()
    if missing or extra:
        raise ValueError(f"missing={sorted(missing)} surplus={sorted(extra)}")
    for key, want in left.items():
        got = right[key]
        for attr in ("primitive", "source"):
            if getattr(want, attr) != getattr(got, attr):
                raise ValueError(f"{key}: {attr} mismatch")
        if len(want.records) != len(got.records):
            raise ValueError(
                f"{key}: record count {len(got.records)} != {len(want.records)}"
            )
        for ordinal, (a, b) in enumerate(zip(want.records, got.records, strict=True)):
            for field, x, y in zip(
                ("language", "version", "format", "payload"), a, b, strict=True
            ):
                if x != y:
                    raise ValueError(
                        f"{key}: record {ordinal} {field} mismatch: {x!r} != {y!r}"
                    )


def namespaces():
    pins = read(ROOT / "routines/ontology/ontology-pins.json")
    s, q = pins["s223_compatibility"], pins["qudt"]
    return {
        "brick": (
            pins["brick"]["namespace"],
            pins["brick"]["release"].removeprefix("v"),
        ),
        "oco": (pins["oco"]["namespace"], pins["oco"]["version"]),
        "s223": (s["core_namespace"], s["version"]),
        "s223_g36": (s["g36_extension_namespace"], s["version"]),
        "unit": (q["unit_namespace"], "QUDT " + q["release"].removeprefix("v")),
        "quantitykind": (
            q["quantitykind_namespace"],
            "QUDT " + q["release"].removeprefix("v"),
        ),
    }


def point_claims(point, dictionary, pins):
    """Checkable source subset; leave graph attributes and dictionary prose alone."""

    def expand(term):
        return pins[term["ontology"]][0] + term["name"]

    claims = {
        "name": point["name"],
        "label": point["label"],
        "sourceUnit": point["unit"],
        "class": expand(point["class"]),
    }
    if "provisional" in point:
        if type(point["provisional"]) is not bool:
            raise ValueError("non-Boolean provisional")
        claims["provisional"] = point["provisional"]
    if dictionary["equipment_class"] is not None:
        claims["equipment"] = expand(dictionary["equipment_class"])
    if point["qudt_unit"] is not None:
        claims["unit"] = pins["unit"][0] + point["qudt_unit"]
    if point["s223"] is not None:
        claims["s223"] = point["s223"]
    if sum(point.get(k) is not None for k in ("role", "component", "belonging")) > 1:
        raise ValueError("multiple selectors")
    if point["component"] is not None:
        claims["component"] = expand(point["component"])
        claims["relation"] = point["component"]["relation"]
    for field in ("role", "belonging"):
        if point.get(field) is not None:
            claims[field] = point[field]
    if "derivation" in point:
        d = point["derivation"]
        if (d["function"] is None) == (d["computation"] is None):
            raise ValueError("expected exactly one derivation branch")
        branch = {"inputs": [expand(item) for item in d["inputs"]]}
        if d["computation"] is not None:
            branch["computation"] = d["computation"]
        else:
            branch["function"] = expand(d["function"])
        claims["derivation"] = branch
    return claims


def resolve(dictionaries, family, name):
    local = f"points/{family}.points.json"
    matches = [
        (path, p)
        for path in [local, *dictionaries[local]["imports"]]
        for p in dictionaries[path]["points"]
        if p["name"] == name
    ]
    if len(matches) != 1:
        raise ValueError(f"{local}#{name}: {len(matches)} definitions")
    return matches[0]


def interface_type(connector, types, card):
    if connector["shape"] != {"kind": "scalar"} or connector["presence"] != {
        "kind": "always"
    }:
        raise ValueError("expected an unconditional scalar")
    use = connector["type"]
    if use == {"kind": "primitive", "primitive": "boolean"}:
        return "Boolean", None
    if use["kind"] != "named":
        raise ValueError("unexpected primitive")
    definition = types[use["type"]]
    if definition["kind"] == "enum":
        codes = card["integer_codes"][connector["id"]]
        symbols = [m["id"] for m in definition["members"]]
        if (
            symbols
            != ["occupied", "cooldown", "setup", "warmup", "setback", "unoccupied"]
            or any(type(n) is not int for n in codes.values())
            or codes != dict(zip(symbols, range(1, 7), strict=True))
        ):
            raise ValueError("local mode codes disagree")
        return "Integer", None
    if definition["kind"] != "alias" or definition["primitive"] != "real":
        raise ValueError("expected a Real alias")
    return "Real", definition["unit"]


def source_rows(directory: Path, card, dictionaries, pins):
    """Derive subjects from cards/interfaces, never emitted names or fixture rows."""
    bundle = card["id"]
    root = NS + bundle.lower().replace("-", "_")

    def subject(side, name, primitive, path, claims, description=None):
        text = json.dumps(
            claims, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        records: list[Record] = [("OCE-Point", "1", "application/json", text)]
        if description is not None:
            records.append(("OCL-Output", "1", "text/plain", description))
        return Subject(
            bundle, side, f"{root}.{name}", primitive, f"{path}#{name}", tuple(records)
        )

    if card["kind"] == "fault":
        for name in card["points"]:
            path, p = resolve(dictionaries, card["equipment"], name)
            primitive = {"bool": "Boolean", "int": "Integer", "real": "Real"}[p["kind"]]
            yield subject(
                "in", name, primitive, path, point_claims(p, dictionaries[path], pins)
            )
        for output in card["outputs"]:
            name = output["name"]
            yield subject(
                "out",
                name,
                "Boolean",
                directory / "card.md",
                {"name": name},
                output["description"],
            )
    else:
        path = directory / "interface.json"
        interface = read(ROOT / path)
        if interface.get("schema") != "cxf-library/routine-interface/v3":
            raise ValueError(f"{path}: unsupported routine interface schema")
        if interface["canonical_id"] != bundle:
            raise ValueError("wrong routine class")
        types = unique((t["id"], t) for t in interface["types"])
        for connector in interface["connectors"]:
            primitive, unit = interface_type(connector, types, card)
            name = connector["id"]
            claims = {"name": name}
            if unit is not None:
                claims["sourceUnit"] = unit
            side = {"input": "in", "output": "out"}[connector["direction"]]
            yield subject(side, name, primitive, path, claims)


def check_boundary(directory: Path, rows: list[Subject]):
    """Compare only declaration lines and flat CXF root references, never graph logic."""
    lines = (directory / "graph.oce").read_text().splitlines()
    root = rows[0].root
    if lines[0] != "sequence " + root.removeprefix(NS):
        raise ValueError(f"{root}: wrong sequence")
    declarations = []
    for line in lines:
        if re.match(r"^\s*(in|out)\b", line):
            match = re.fullmatch(r"(in|out) (\w+) : (\w+)(?: @.*)?", line)
            if not match:
                raise ValueError(f"{root}: malformed declaration {line}")
            side, name, primitive = match.groups()
            # Read attributes only before the first record, never from payload text.
            units = re.findall(r" @unit (\S+)", line.partition(" @record(")[0])
            if len(units) > 1:
                raise ValueError(f"{root}: duplicate unit for {name}")
            unit = units[0] if units else None
            declarations.append(((side, name), (primitive, unit)))
    authored = unique(declarations)
    document = read(directory / "graph.cxf.jsonld")
    if document["@context"]["S231"] != "http://data.ashrae.org/S231#":
        raise ValueError("wrong S231 namespace")
    nodes = unique((n["@id"], n) for n in document["@graph"])
    if [iri for iri, n in nodes.items() if n["@type"] == "S231:Block"] != [root]:
        raise ValueError(f"{root}: wrong CXF root")
    if len(authored) != len(rows):
        raise ValueError(f"{root}: declaration count")
    for side, suffix in (("in", "Input"), ("out", "Output")):
        refs = nodes[root]["S231:has" + suffix]
        subjects = [r for r in rows if r.direction == side]
        if sorted(ref["@id"] for ref in refs) != sorted(r.iri for r in subjects):
            raise ValueError(f"{root}: {side} references differ")
        for r in subjects:
            node = nodes[r.iri]
            name = r.iri.removeprefix(root + ".")
            if (
                node["@type"] != "S231:" + r.primitive + suffix
                or node["S231:isOfDataType"]["@id"] != "S231:" + r.primitive
                or authored[side, name] != (r.primitive, node.get("S231:unit"))
            ):
                raise ValueError(f"{r.key}: primitive or unit differs")
            expected_unit = None
            if "interface.json#" in r.source:
                expected_unit = json.loads(r.records[0][3]).get("sourceUnit")
            if expected_unit != node.get("S231:unit"):
                raise ValueError(f"{r.key}: source unit differs")


def catalog() -> list[Subject]:
    pins = namespaces()
    dictionaries = {}
    for file in ROOT.glob("points/*.points.json"):
        d = read(file)
        if file.name != d["equipment"] + ".points.json":
            raise ValueError(f"{file.name}: wrong equipment")
        for key, ns in d["namespaces"].items():
            if pins[key] != (ns["iri"], ns["verified_version"]):
                raise ValueError(f"{file.name}: namespace drift {key}")
        if not (pins.keys() - {"s223_g36"}) <= d["namespaces"].keys():
            raise ValueError(f"{file.name}: incomplete namespaces")
        dictionaries[str(file.relative_to(ROOT))] = d
    if (
        len(dictionaries) != 15
        or sum(len(d["points"]) for d in dictionaries.values()) != 185
    ):
        raise ValueError("dictionary inventory changed")
    registry = read(ROOT / "registry.json")["bundles"]
    paths = unique((r["path"], r) for r in registry)
    for filename in ("card.md", "graph.oce", "graph.cxf.jsonld"):
        found = {
            str(p.parent.relative_to(ROOT))
            for base in ("faults", "routines/g36")
            for p in (ROOT / base).rglob(filename)
        }
        if found != paths.keys():
            raise ValueError(f"{filename}: registry coverage mismatch")
    unique((r["id"], r) for r in registry)
    rows = []
    for path, entry in paths.items():
        directory = ROOT / path
        card = front_matter((directory / "card.md").read_text())
        if any(card[k] != entry[k] for k in ("id", "kind", "equipment", "status")):
            raise ValueError(f"{path}: registry/card mismatch")
        kind, status = (
            ("fault", "verified")
            if path.startswith("faults/")
            else ("routine", "reference")
        )
        if (card["kind"], card["status"]) != (kind, status):
            raise ValueError(f"{path}: wrong kind or status")
        group = list(source_rows(Path(path), card, dictionaries, pins))
        check_boundary(directory, group)
        rows.extend(group)
    return rows

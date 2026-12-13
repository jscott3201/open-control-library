"""Closed ontology releases shared by the gate fetch and both offline lints."""

import hashlib
import subprocess
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS

EXPECTED_PINS = {
    "schema": "cxf-library/ontology-pins/v1",
    "brick": {
        "namespace": "https://brickschema.org/schema/Brick#",
        "repository": "BrickSchema/Brick",
        "release": "v1.5.0",
        "commit": "3fdb57060a520d333910eb3902eb02ac25c5cf86",
        "artifact_url": "https://github.com/BrickSchema/Brick/releases/download/v1.5.0/Brick.ttl",
        "sha256": "f665c93e5426a66257a8f34173ceb87a4674b9b15286e0390a5a61cfb905f8a9",
    },
    "s223_compatibility": {
        "core_namespace": "http://data.ashrae.org/standard223#",
        "g36_extension_namespace": "http://data.ashrae.org/standard223/1.0/extensions/g36#",
        "version": "1.0.0-ppr.2.1",
        "repository": "open223/open223.info",
        "commit": "97656845cab16183e64e9611c94f40a6fad95226",
        "path": "223p-1.0.0-ppr2.1.ttl",
        "git_blob_sha1": "c2ee998a1e0f5cc3e496ff9c20c30e01019ff250",
        "artifact_url": "https://open223.info/223p-1.0.0-ppr2.1.ttl",
        "sha256": "1f156f9938c0be430d2216e01e31bb183c438ba318d8d4a23d2f074ebcd6f573",
        "qudt_import_observation": "http://qudt.org/3.1.8/shacl/qudt-all",
        "status": "compatibility-baseline-not-final-standard",
    },
    "qudt": {
        "quantitykind_namespace": "http://qudt.org/vocab/quantitykind/",
        "unit_namespace": "http://qudt.org/vocab/unit/",
        "repository": "qudt/qudt-public-repo",
        "release": "v3.3.0",
        "annotated_tag": "ca2b16ae9f2d68fab94fa95488c8ce459fdf0f83",
        "commit": "19ef29236698271b5cc0e86d3f3845d2b9280c04",
        "quantity_kinds": {
            "artifact_url": "https://qudt.org/3.3.0/vocab/quantitykind.ttl",
            "sha256": "a68c368aedfc7aa963ff8d9ec4f34070f770498a833de026411dc8d600ce3566",
        },
        "units": {
            "artifact_url": "https://qudt.org/3.3.0/vocab/unit.ttl",
            "sha256": "d5a0d340fb73c2f465ced458f436b90e2fae91ce26ac07f5d4e249bf36dbb0e0",
        },
    },
    "local": {
        "namespace": "urn:open-control-library:ontology:",
        "version": "0.1.0-draft",
        "path": "routines/ontology/ocl-vocabulary.ttl",
        "sha256": "85d21a1cb0243c384aaac3addca26f0c9c5964b0bbe38a4d0612526754e2c367",
    },
    "oco": {
        "namespace": "https://w3id.org/open-control/brick#",
        "repository": "jscott3201/open-control-ontology",
        "release": "v0.1.0",
        "commit": "3fcde558b71e05a68a8fc29bbb829bd22198f3da",
        "artifact": "dist/brick-extension.nt",
        "path": "routines/ontology/brick-extension.nt",
        "sha256": "7a210a0df063cc3592bd677dbee8e8ba16a061a5fd23c2e2b182d798b8933ee7",
        "version": "0.1.0",
        "upstream_manifest_sha256": "dfb1581137c848adb44279575894de342746dbd76ecd87c9a37f189a56634af6",
    },
}

EXTENSION = Path(EXPECTED_PINS["oco"]["path"])
CACHE = Path("target/ontology")
SOURCES = {
    CACHE / "Brick.ttl": EXPECTED_PINS["brick"],
    CACHE / "quantitykind.ttl": EXPECTED_PINS["qudt"]["quantity_kinds"],
    CACHE / "unit.ttl": EXPECTED_PINS["qudt"]["units"],
}
BRICK = Namespace(EXPECTED_PINS["brick"]["namespace"])
OCO = Namespace(EXPECTED_PINS["oco"]["namespace"])
QUDT = Namespace("http://qudt.org/schema/qudt/")
QUANTITY = Namespace(EXPECTED_PINS["qudt"]["quantitykind_namespace"])
UNIT = Namespace(EXPECTED_PINS["qudt"]["unit_namespace"])


def verified_bytes(path, record, errors):
    """Verify the very bytes the parser will see, including on cache hits."""
    try:
        raw = path.read_bytes()
    except OSError as exc:
        errors.append(f"{path.name}: {exc.strerror}")
        return None
    actual = hashlib.sha256(raw).hexdigest()
    if actual != record["sha256"]:
        errors.append(
            f"{path.name}: SHA-256 must be {record['sha256']}, found {actual}"
        )
        return None
    return raw


def compare_pins(actual, expected, label, errors, location="$"):
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            errors.append(f"{label}: {location} must be an object")
            return
        actual_keys = set(actual)
        expected_keys = set(expected)
        for key in sorted(expected_keys - actual_keys):
            errors.append(
                f"{label}: {location}.{key} is required by the pinned contract"
            )
        for key in sorted(actual_keys - expected_keys):
            errors.append(
                f"{label}: {location}.{key} is not allowed by the pinned contract"
            )
        for key in sorted(actual_keys & expected_keys):
            compare_pins(actual[key], expected[key], label, errors, f"{location}.{key}")
        return
    if actual != expected:
        errors.append(f"{label}: {location} must be {expected!r}, found {actual!r}")


def fetch():
    """Fetch only the three release files. Never replace a corrupt cache silently."""
    from tools.point_resolution import read_json_object

    errors = []
    pins = read_json_object(
        Path.cwd(), EXTENSION.with_name("ontology-pins.json"), errors
    )
    compare_pins(pins, EXPECTED_PINS, "ontology-pins.json", errors)
    if errors:
        raise SystemExit("\n".join(errors))
    CACHE.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=CACHE) as directory:
        for path, record in SOURCES.items():
            if path.exists():
                verified_bytes(path, record, errors)
                continue
            temp = Path(directory) / path.name
            subprocess.run(
                [
                    "curl",
                    "-fsSL",
                    "--retry",
                    "3",
                    "--max-time",
                    "90",
                    "--output",
                    str(temp),
                    record["artifact_url"],
                ],
                check=True,
            )
            if verified_bytes(temp, record, errors) is not None:
                temp.replace(path)
    if errors:
        raise SystemExit("\n".join(errors))
    print("Brick and QUDT release digests OK")


@lru_cache(maxsize=1)
def _parse(brick, quantity, unit, extension):
    """Cache by verified contents, never by path. No import resolution or inference."""
    classes = Graph().parse(data=brick, format="turtle")
    classes.parse(data=extension, format="nt")
    qudt = Graph().parse(data=quantity, format="turtle")
    qudt.parse(data=unit, format="turtle")
    return classes, qudt


def load(root, pins, errors):
    """Refuse pin drift before using the closed list of paths and digests."""
    if pins != EXPECTED_PINS:
        compare_pins(pins, EXPECTED_PINS, "ontology-pins.json", errors)
        return None
    data = [
        verified_bytes(root / path, record, errors) for path, record in SOURCES.items()
    ]
    data.append(verified_bytes(root / EXTENSION, pins["oco"], errors))
    if None in data:
        return None
    return _parse(*data)


def term_error(graph, term, kind, parent=None):
    """Shared declaration, retirement, alias and class hierarchy checks."""
    if (term, RDF.type, kind) not in graph:
        return "unknown"
    if any(
        (term, prop, value) in graph
        for prop in (OWL.deprecated, QUDT.deprecated)
        for value in (Literal(True), Literal("true"))
    ) or any(
        (term, prop, None) in graph
        for prop in (
            BRICK.deprecation,
            BRICK.deprecatedInVersion,
            QUDT.deprecatedInVersion,
        )
    ):
        return "deprecated"
    if kind == OWL.Class and (term, BRICK.aliasOf, None) in graph:
        return "aliased"
    if parent is not None and parent not in graph.transitive_objects(
        term, RDFS.subClassOf
    ):
        return f"not a brick:{str(parent).split('#')[-1]} class"
    return None


def check_terms(graphs, point, label, errors):
    classes, qudt = graphs
    mapping = point.get("s223")
    if not isinstance(mapping, dict):
        mapping = {}
    for field, name, graph, namespace, kind in (
        ("brick", point.get("brick"), classes, BRICK, OWL.Class),
        ("qudt_unit", point.get("qudt_unit"), qudt, UNIT, QUDT.Unit),
        ("s223.unit", mapping.get("unit"), qudt, UNIT, QUDT.Unit),
        (
            "s223.quantitykind",
            mapping.get("quantitykind"),
            qudt,
            QUANTITY,
            QUDT.QuantityKind,
        ),
    ):
        if not isinstance(name, str):
            continue
        term = URIRef(str(namespace) + name)
        reason = term_error(
            graph, term, kind, BRICK.Point if namespace == BRICK else None
        )
        if reason:
            errors.append(f"{label}.{field}: {reason} term {name!r}")


if __name__ == "__main__":
    fetch()

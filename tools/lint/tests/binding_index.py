"""Reproduce public equipment bytes, never a decision or a traversal witness."""

import json
import sys
from pathlib import Path

from rdflib import Graph, URIRef
from rdflib.namespace import RDFS

from tools.lint.tests.binding_literals import BRICK, ROOT, digest, encoded

PIN_FILE = ROOT / "routines/ontology/ontology-pins.json"
PIN_HASH = "c2f6afca520ad334649962bad7fd865de6d1b48609d0e3d744f17e0c9e9b564a"


def checked(path, expected):
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError(f"source digest mismatch: {path.name}")
    return data


def equipment(brick_path, upstream_path):
    pins = json.loads(checked(PIN_FILE, PIN_HASH))
    brick, oco = pins["brick"], pins["oco"]
    upstream = json.loads(checked(upstream_path, oco["upstream_manifest_sha256"]))
    if (
        upstream["brick"]["sha256"] != brick["sha256"]
        or upstream["brick"]["version"] != "1.5.0"
        or upstream["brick"]["path"] != "third_party/Brick.ttl"
        or oco["repository"] != "jscott3201/open-control-ontology"
        or oco["commit"] != "3fcde558b71e05a68a8fc29bbb829bd22198f3da"
    ):
        raise ValueError("ontology release mismatch")
    raw = checked(brick_path, brick["sha256"])
    extension = checked(ROOT / oco["path"], oco["sha256"])
    graph = Graph().parse(data=raw, format="turtle")
    graph.parse(data=extension, format="nt")
    pairs = {
        (str(c), str(p))
        for c, pred, p in graph
        if pred == RDFS.subClassOf and isinstance(c, URIRef) and isinstance(p, URIRef)
    }
    reachable = {BRICK + "Equipment"}
    while new := {c for c, p in pairs if p in reachable} - reachable:
        reachable.update(new)
    return encoded(
        {
            "schema": "oce/equipment/v1",
            "brick_sha256": brick["sha256"],
            "oco_sha256": oco["sha256"],
            "edges": sorted((c, p) for c, p in pairs if p in reachable),
        }
    )


if __name__ == "__main__":
    _, brick_file, upstream_file = sys.argv
    sys.stdout.buffer.write(equipment(Path(brick_file), Path(upstream_file)))

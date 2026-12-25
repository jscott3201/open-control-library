"""Reproduce public equipment bytes, never a decision or a traversal witness."""

import json
import sys
from pathlib import Path

from rdflib import Graph, URIRef
from rdflib.namespace import RDFS

from tools.lint.tests.binding_literals import BRICK, OCO, ROOT, digest, encoded

PIN_FILE = ROOT / "routines/ontology/ontology-pins.json"
PIN_HASH = "c2f6afca520ad334649962bad7fd865de6d1b48609d0e3d744f17e0c9e9b564a"
BRICK_SHA256 = "f665c93e5426a66257a8f34173ceb87a4674b9b15286e0390a5a61cfb905f8a9"
OCO_SHA256 = "7a210a0df063cc3592bd677dbee8e8ba16a061a5fd23c2e2b182d798b8933ee7"
INDEX_SHA256 = "4c862d90558179af2cd6eb06cd6d9bb59ea7885bc4aab7301ca918e74c1ab7b4"


def checked(path, expected):
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError(f"source digest mismatch: {path.name}")
    return data


def verify_index(data):
    if digest(data) != INDEX_SHA256:
        raise ValueError("equipment index digest mismatch")
    return data


def equipment(brick_path, upstream_path):
    """Full offline reproduction also verifies the Ontology upstream manifest."""
    pins = json.loads(checked(PIN_FILE, PIN_HASH))
    brick, oco = pins["brick"], pins["oco"]
    upstream = json.loads(checked(upstream_path, oco["upstream_manifest_sha256"]))
    if (
        upstream["brick"]["sha256"] != BRICK_SHA256
        or brick["sha256"] != BRICK_SHA256
        or oco["sha256"] != OCO_SHA256
        or upstream["brick"]["version"] != "1.5.0"
        or upstream["brick"]["path"] != "third_party/Brick.ttl"
        or oco["repository"] != "jscott3201/open-control-ontology"
        or oco["commit"] != "3fcde558b71e05a68a8fc29bbb829bd22198f3da"
    ):
        raise ValueError("ontology release mismatch")
    return pinned_equipment(brick_path)


def index_pairs(pairs):
    """Keep the pairs below Equipment, and below SoftwareSignal without DerivedSignal's branch.

    A class that stands below DerivedSignal has no pair, even if another chain leads from it to
    SoftwareSignal. A class that reaches both Equipment and SoftwareSignal is refused, because
    its equipment pairs would open such a chain.
    """

    def at_or_below(top):
        reachable = {top}
        while new := {c for c, p in pairs if p in reachable} - reachable:
            reachable.update(new)
        return reachable

    equipment = at_or_below(BRICK + "Equipment")
    software = at_or_below(OCO + "SoftwareSignal")
    derived = at_or_below(OCO + "DerivedSignal")
    if both := sorted(equipment & software):
        raise ValueError(f"both equipment and a software signal: {both}")
    return sorted(
        (c, p)
        for c, p in pairs
        if p in equipment or (p in software and c not in derived)
    )


def ontology_pairs(brick_path=ROOT / "target/ontology/Brick.ttl"):
    """Read every explicit subclass pair of the two frozen raw files."""
    raw = checked(brick_path, BRICK_SHA256)
    extension = checked(ROOT / "routines/ontology/brick-extension.nt", OCO_SHA256)
    graph = Graph().parse(data=raw, format="turtle")
    graph.parse(data=extension, format="nt")
    return {
        (str(c), str(p))
        for c, pred, p in graph
        if pred == RDFS.subClassOf and isinstance(c, URIRef) and isinstance(p, URIRef)
    }


def pinned_equipment(brick_path=ROOT / "target/ontology/Brick.ttl"):
    """Recheck the two frozen raw files using only the ordinary gate inputs."""
    data = encoded(
        {
            "schema": "oce/equipment/v1",
            "brick_sha256": BRICK_SHA256,
            "oco_sha256": OCO_SHA256,
            "edges": index_pairs(ontology_pairs(brick_path)),
        }
    )
    return verify_index(data)


if __name__ == "__main__":
    _, brick_file, upstream_file = sys.argv
    sys.stdout.buffer.write(equipment(Path(brick_file), Path(upstream_file)))

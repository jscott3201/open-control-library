"""Exercise tracked boundaries with both writers and the pinned documentation CLI."""

import subprocess
from collections import Counter
from dataclasses import replace
from pathlib import Path

from tools.lint.tests.semantic_exchange import bundles, decode, exchange, run
from tools.lint.tests.semantic_expectations import NS, ROOT, Record, Subject
from tools.lint.tests.semantic_projection import projection
from tools.semantic_records import plain_source, record_suffix


def mixed_cases():
    """Hand-chosen controls; do not add them to the source table or ship them."""
    a: Record = (
        "OCE-Point",
        "1",
        "application/json",
        '{"label":"A","provisional":false}',
    )
    b: Record = (
        "OCE-Point",
        "1",
        "application/json",
        '{"label":"B","provisional":false}',
    )
    provisional: Record = (*b[:3], '{"label":"B","provisional":true}')
    unspecified: Record = (*b[:3], '{"label":"B"}')
    opaque: Record = (
        "OCE-Point",
        "2",
        "application/json",
        'not JSON\r\n"é"\t\\n\u0085\u202e',
    )
    for pair, status, effective, disagreement in [
        ((a, a), "confirmed", 1, False),
        ((a, provisional), "confirmed", 1, True),
        ((a, unspecified), "confirmed", 1, True),
        ((a, b), "disputed", None, False),
        ((provisional, unspecified), "tentative", None, False),
    ]:
        yield (opaque, *pair, opaque), status, effective, disagreement
        if pair[0] != pair[1]:
            yield (
                (opaque, *reversed(pair), opaque),
                status,
                (2 if effective else None),
                disagreement,
            )


def controls(text: bytes, rows: list[Subject]):
    """Replace evidence on a scratch copy only, leaving the authored logic untouched."""
    target = next(s for s in rows if s.iri.endswith(".yDayOk"))
    for records, _, _, _ in mixed_cases():
        expected = [replace(s, records=records) if s == target else s for s in rows]
        source = text.replace(
            record_suffix(target.records).encode(), record_suffix(records).encode()
        )
        if source == text:
            raise ValueError("missing yDayOk control")
        yield source, expected


def check_products(oce: Path, products, expected, plain_id: str):
    for data in products:
        if projection(oce, data, expected) != plain_id:
            raise ValueError(f"{expected[0].bundle}: record-only content ID drift")


def rejected_description(oce: Path, text: bytes) -> None:
    """A card description is not an OCE-Point field, even next to a valid name."""
    original = b'{\\"name\\":\\"yDayOk\\"}'
    if text.count(original) != 1:
        raise ValueError("expected exactly one yDayOk name for refusal control")
    invalid = text.replace(
        original, b'{\\"name\\":\\"yDayOk\\",\\"description\\":\\"x\\"}'
    )
    result = subprocess.run(
        [oce, "emit", "--from", "text", "--namespace", NS, "-"],
        check=False,
        input=invalid,
        capture_output=True,
        timeout=30,
    )
    report = decode(result.stdout)
    if result.returncode != 2 or report.get("ok") is not False:
        raise ValueError("unsupported typed description did not refuse")
    (error,) = report["errors"]
    if error["code"] != "semantic-record" or error["record"] != {
        "field": "payload",
        "kind": "projection",
        "ordinal": 0,
        # This refuses during text admission, before emit applies --namespace.
        "subject": "urn:oce:author:ahu_0023.yDayOk",
    }:
        raise ValueError(f"wrong typed refusal: {error}")


def prove(oce: Path, runner: Path) -> None:
    counts = Counter()
    for bundle, directory, text, rows in bundles():
        original = plain_source(text)
        try:
            plain_id = (
                run(oce, original, "id", "--from", "text", "--namespace", NS, "-")
                .decode()
                .strip()
            )
            products = exchange(oce, runner, text, rows)
            if products[0] != (directory / "graph.cxf.jsonld").read_bytes():
                raise ValueError("fresh annotated emit differs from tracked CXF")
            check_products(oce, products, rows, plain_id)
            if bundle == "AHU-0023":
                rejected_description(oce, text)
                for control, expected in controls(text, rows):
                    check_products(
                        oce,
                        exchange(oce, runner, control, expected),
                        expected,
                        plain_id,
                    )
                    counts["mixed"] += 1
        except (TypeError, ValueError) as error:
            raise ValueError(f"{bundle}: {error}") from error
        counts["bundles"] += 1
        for row in rows:
            counts["subjects"] += 1
            counts["tuples"] += len(row.records)
            counts[decode(row.records[0][3]).get("provisional")] += 1
    if counts != {
        "bundles": 139,
        "subjects": 650,
        "tuples": 916,
        "mixed": 9,
        False: 182,
        True: 162,
        None: 306,
    }:
        raise ValueError(f"unexpected coverage: {counts}")
    print(
        "transport: 139 bundles, 650 subjects, 916 tuples through author and loaded export"
    )
    print(
        "projection: 182 confirmed, 162 provisional, 306 unspecified; 9 mixed controls"
    )


if __name__ == "__main__":
    prove(
        ROOT / "target/gate/oce-tools/bin/oce",
        ROOT / "target/oce-build/release/examples/loaded_exchange",
    )

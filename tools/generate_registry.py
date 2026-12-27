"""Generate or byte-check the root bundle index against the pinned engine schema."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator, ValidationError

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.lint.fault_bundle import (
    CARD_SCHEMA,
    check_bundle_files,
    check_provenance,
    check_stamp,
    read_card,
)
from tools.lint.routine_bundle import CLASS_FILES

SCHEMA = "crates/leverage/oce-registry/schema/registry.schema.json"
FIELDS = ("id", "kind", "name", "status", "equipment", "g36", "derived_from")


def pinned_contract(root: Path) -> tuple[str, dict]:
    pin = (root / "ENGINE_PIN").read_text().strip()
    if not re.fullmatch("[0-9a-f]{40}", pin):
        raise ValueError("invalid ENGINE_PIN")

    def source(path: str) -> bytes:
        return subprocess.check_output(
            ["git", "-C", root.parent / "open-control", "show", f"{pin}:{path}"]
        )

    package = tomllib.loads(source("Cargo.toml").decode())["workspace"]["package"]
    schema = json.loads(source(SCHEMA))
    Draft202012Validator.check_schema(schema)
    return package["version"].split("-")[0], schema


def component(name: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9_.-]*[A-Za-z0-9_-]", name) or re.fullmatch(
        r"CON|PRN|AUX|NUL|COM\d|LPT\d", name.partition(".")[0].upper()
    ):
        raise ValueError(f"unsafe path component: {name!r}")


def manifest(directory: Path) -> list[dict]:
    files = []
    names = set()
    total = 0
    for path in sorted(directory.rglob("*"), key=lambda p: p.as_posix()):
        if path.is_dir():
            continue
        name = path.relative_to(directory).as_posix()
        if name.lower() in names:
            raise ValueError(f"{name}: case-insensitive file collision")
        names.add(name.lower())
        component(path.name)
        if len(name) > 256 or path.stat().st_size > 16 << 20:
            raise ValueError(f"{name}: file limit exceeded")
        data = path.read_bytes()
        total += len(data)
        if total > 64 << 20:
            raise ValueError("bundle exceeds 64 MiB")
        files.append(
            {
                "path": name,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        )
    return files


def bundle(root: Path, directory: Path, version: str) -> dict:
    path = directory.relative_to(root).as_posix()
    card, _ = read_card(directory)
    row = {key: card[key] for key in FIELDS}
    if card["schema"] != CARD_SCHEMA:
        raise ValueError(f"expected {CARD_SCHEMA}")
    component(row["equipment"])
    component(row["id"])
    fault = row["kind"] == "fault"
    if fault:
        row["method"] = card["method"]
        if path != f"faults/{row['equipment']}/{row['id']}":
            raise ValueError("fault location disagrees with card")
    elif not path.startswith("routines/g36/") or "method" in card:
        raise ValueError("invalid routine location or method")
    stamped = row["status"] != "draft"
    if stamped != ("verified" in card):
        raise ValueError("status disagrees with stamp presence")
    vectors = json.loads((directory / "vectors.json").read_bytes())
    mutants = check_bundle_files(
        directory, vectors, stamped, set() if fault else CLASS_FILES
    )
    check_provenance(directory, card)
    stamp = card.get("verified")
    if stamped:
        check_stamp(directory, card["verified"], mutants)
        if card["verified"]["engine_version"] != version:
            raise ValueError("stamp disagrees with pinned engine version")
    row.update(
        path=path,
        verified=stamp,
        content_id=stamp["content_id"] if stamp else None,
        files=manifest(directory),
    )
    return row


def check_chains(rows: dict[str, dict]) -> None:
    for key, row in rows.items():
        seen = {key}
        while row["derived_from"] is not None:
            ref = row["derived_from"]
            base = ref.removeprefix("ocl:")
            if (
                not ref.startswith("ocl:")
                or base not in rows
                or not rows[base]["verified"]
            ):
                raise ValueError(f"{key}: invalid or unstamped base {ref!r}")
            if base in seen or len(seen) > 32:
                raise ValueError(f"{key}: cyclic or overlong provenance chain")
            seen.add(base)
            row = rows[base]


def generate(root: Path, version: str) -> dict:
    rows = {}
    ids = set()
    spellings = {}
    for folder in ("faults", "routines"):
        tree = root / folder
        cards = set(tree.rglob("card.md"))
        graphs = {p.with_name("card.md") for p in tree.rglob("graph.oce")}
        if cards != graphs:
            raise ValueError(f"unpaired card or graph: {min(cards ^ graphs).parent}")
        for card in sorted(cards):
            directory = card.parent
            relative = directory.relative_to(root)
            parent = root
            for part in relative.parts:
                component(part)
                parent /= part
                if (
                    parent.is_symlink()
                    or spellings.setdefault(str(parent).lower(), parent) != parent
                ):
                    raise ValueError(
                        f"{relative}: symlink or conflicting path spelling"
                    )
            if card.is_symlink():
                raise ValueError(f"{relative}: symlink card")
            try:
                row = bundle(root, directory, version)
            except (KeyError, TypeError, ValueError, yaml.YAMLError) as error:
                raise ValueError(f"{relative.as_posix()}: {error}") from error
            key = row["id"]
            if key.lower() in ids:
                raise ValueError(f"duplicate bundle id: {key}")
            ids.add(key.lower())
            rows[key] = row
    check_chains(rows)
    return {
        "schema": "oce/registry/v1",
        "engine_version": version,
        "bundles": [rows[key] for key in sorted(rows)],
    }


def render(index: dict) -> bytes:
    for row in index["bundles"]:
        for field in ("name", "g36", "equipment"):
            text = row[field]
            if text is not None and (len(text.encode()) > 1024 or "\n" in text):
                raise ValueError(f"{row['id']}: invalid {field}")
    data = (
        json.dumps(index, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode()
    if len(data) > 8 << 20:
        raise ValueError("registry exceeds 8 MiB")
    return data


def index_bytes(root: Path, version: str, schema: dict) -> tuple[int, bytes]:
    """The number of bundles and the bytes of the index that the tree calls for."""
    index = generate(root, version)
    Draft202012Validator(schema).validate(index)
    return len(index["bundles"]), render(index)


def update(root: Path, data: bytes, write: bool) -> None:
    path = root / "registry.json"
    if write:
        path.write_bytes(data)
    elif path.read_bytes() != data:
        raise ValueError(
            "registry.json differs; run python3 tools/update_digests.py --write"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        version, schema = pinned_contract(ROOT)
        count, data = index_bytes(ROOT, version, schema)
        update(ROOT, data, args.write)
    except (
        KeyError,
        TypeError,
        ValueError,
        OSError,
        subprocess.CalledProcessError,
        yaml.YAMLError,
        ValidationError,
    ) as error:
        sys.exit(f"registry: {error}")
    print(f"registry.json: {count} bundles, pinned schema OK ({version})")

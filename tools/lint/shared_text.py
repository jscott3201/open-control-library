#!/usr/bin/env python3
"""Hold the text that several cards share to its one source (SCHEMA.md, "Shared text").

    python3 tools/lint/shared_text.py            # report the cards that differ from their source
    python3 tools/lint/shared_text.py --write    # fill the cards from the source

Each `tools/shared-text/*.yaml` holds texts with `{name}` in place of a value, and the values of every
card that carries them. A card holds the texts of its file, or those that it names in `texts`, from any
of the files. It holds the full text, because a host reads the card alone. After `--write`, bring the
digests up to date with `python3 tools/update_digests.py --write`.
"""

import re
import sys
import textwrap
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]


def render(text: dict, values: dict) -> str:
    """One text of the source as the card with these values holds it."""
    result = ""
    for pieces in text["paragraphs"]:
        chosen = []
        for piece in pieces:
            [(group, words)] = piece.items() if isinstance(piece, dict) else [(None, piece)]
            if group is None or group in values["groups"]:
                chosen.append(words.format(**values))
        if not chosen:
            continue
        # A piece that begins with a stop, a comma or a colon goes on where the one before it ended.
        paragraph = re.sub(r"\s+([.,:])", r"\1", " ".join(" ".join(chosen).split()))
        bullet = paragraph.startswith("- ")
        if "width" in text:
            # A line that began with the "+" of a sum would open a list, and a unit stays at its number.
            paragraph = textwrap.fill(
                re.sub(r" (?=[+=] )|(?<=[+=]) |(?<=\d) (?=s\b)", "\0", paragraph),
                text["width"],
                subsequent_indent="  " if bullet else "",
                break_long_words=False,
                break_on_hyphens=False,
            ).replace("\0", " ")
        if result:
            result += "\n" if bullet and last_bullet else "\n\n"
        result, last_bullet = result + paragraph, bullet
    return result


def findings(repo: Path, write: bool = False) -> list[str]:
    failures = []
    sources = {
        source: yaml.safe_load(source.read_text(encoding="utf-8"))
        for source in sorted(repo.glob("tools/shared-text/*.yaml"))
    }
    texts = {name: text for shared in sources.values() for name, text in shared["texts"].items()}
    for source, shared in sources.items():
        for fid, values in shared["cards"].items():
            path = repo / "faults" / fid.split("-")[0].lower() / fid / "card.md"
            if not path.is_file():
                failures.append(f"{source.name}: {fid} has no card")
                continue
            before = card = path.read_text(encoding="utf-8")
            for name in values.get("texts", shared["texts"]):
                text = texts[name]
                want = render(text, values)
                first, last = (re.escape(text[end]).replace(r"\ ", r"\s+") for end in ("from", "to"))
                held = re.findall(f"{first}.*?{last}", card, re.DOTALL)
                if len(held) != 1:
                    failures.append(f"{fid}: {len(held)} texts {name!r} of {source.name}, expected one")
                elif held != [want]:
                    if write:
                        card = card.replace(held[0], want)
                    else:
                        failures.append(f"{fid}: text {name!r} differs from {source.name}")
            if card != before:
                path.write_text(card, encoding="utf-8")
    return failures


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--write"]):
        sys.exit(__doc__)
    problems = findings(REPO, write=bool(sys.argv[1:]))
    print("\n".join(problems) or "shared text: every card holds the text of its source")
    sys.exit(bool(problems))

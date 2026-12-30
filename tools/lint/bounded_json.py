"""The one bounded decoder of a JSON object: a receipt, and a file the witness lint reads.

The size is known before the bytes are read, and the nesting before they are decoded. Every refusal
is an `UnreadableJson` whose text is the reason alone: the caller puts the name of the file before
it. The document is strict UTF-8 without a byte order mark. No object repeats a key, no number is
past binary64's finite range and every string is text that UTF-8 can hold.
"""

import json
import math
import re
from pathlib import Path

# Objects and arrays nest at most this deep. The engine refuses a vector set deeper than 8 levels,
# and a receipt nests 6.
MAX_DEPTH = 128
# An integer of more digits than this is past binary64's finite range (about 1.8e308); it is
# refused before Python converts it.
MAX_INTEGER_DIGITS = 309
# A string, closed or not, or one bracket. The possessive repeats never step back, so a scan takes
# linear time and no memory of its own.
TOKEN = re.compile(rb'"[^"\\]*+(?:\\.[^"\\]*+)*+"?|[\[\]{}]', re.DOTALL)
SURROGATE = re.compile(rb"\\u[dD][89a-fA-F]")


class UnreadableJson(ValueError):
    """The file or its bytes are refused. The text says why, to follow the name of the file."""


class Refused(Exception):
    """A refusal raised inside the decoder's hooks. It is not a ValueError, so it reaches
    `decode_object` as itself."""


def read_bounded(path: Path, limit: int) -> bytes:
    """The bytes of a regular file of at most `limit` bytes; never follows a symbolic link."""
    try:
        if path.is_symlink() or not path.is_file():
            raise UnreadableJson("not a regular file")
        if path.stat().st_size > limit:
            raise UnreadableJson(f"larger than {limit} bytes")
        with path.open("rb") as handle:
            data = handle.read(limit + 1)
    except OSError as error:
        raise UnreadableJson(f"cannot be read: {error.strerror or error}") from None
    check_size(data, limit)
    return data


def check_size(data: bytes, limit: int) -> None:
    if len(data) > limit:
        raise UnreadableJson(f"larger than {limit} bytes")


def check_depth(data: bytes) -> None:
    """Refuse objects and arrays nested past MAX_DEPTH, in one pass that does not recurse. Up to
    the first syntax error, where the decoder stops, it counts exactly what the decoder enters."""
    depth = 0
    for token in TOKEN.finditer(data):
        first = data[token.start()]
        if first in b"[{":
            depth += 1
            if depth > MAX_DEPTH:
                raise UnreadableJson(f"nested too deeply, past {MAX_DEPTH} levels")
        elif first in b"]}":
            depth -= 1


def object_without_duplicates(pairs: list) -> dict:
    seen = set()
    for key, _ in pairs:
        if key in seen:
            raise Refused(f"repeated key {key[:64]!r}")
        seen.add(key)
    return dict(pairs)


def non_finite(token: str):
    raise Refused(f"non-finite number {token}")


def finite_float(token: str) -> float:
    value = float(token)
    if not math.isfinite(value):
        raise Refused(f"the number {token[:32]} is beyond binary64's finite range")
    return value


def finite_int(token: str) -> int:
    if len(token.lstrip("-")) > MAX_INTEGER_DIGITS:
        raise Refused(f"the number {token[:32]}... is beyond binary64's finite range")
    value = int(token)
    try:
        float(value)
    except OverflowError:
        raise Refused(f"the number {token[:32]}... is beyond binary64's finite range") from None
    return value


def check_text(value: dict) -> None:
    """Refuse half of a surrogate pair, which an escape can write and no finding could print."""
    try:
        json.dumps(value, ensure_ascii=False).encode("utf-8")
    except UnicodeEncodeError:
        raise UnreadableJson("a string holds half of a surrogate pair") from None


def decode_object(data: bytes, limit: int) -> dict:
    """The JSON object that `data` holds, at most `limit` bytes of it."""
    check_size(data, limit)
    check_depth(data)
    try:
        value = json.loads(
            data.decode("utf-8"),
            object_pairs_hook=object_without_duplicates,
            parse_constant=non_finite,
            parse_float=finite_float,
            parse_int=finite_int,
        )
    except UnicodeDecodeError:
        raise UnreadableJson("not UTF-8") from None
    except Refused as error:
        raise UnreadableJson(str(error)) from None
    except ValueError as error:
        raise UnreadableJson(f"not JSON: {error}") from None
    if not isinstance(value, dict):
        raise UnreadableJson("not a JSON object")
    if SURROGATE.search(data):
        check_text(value)
    return value


def load_object(path: Path, limit: int) -> dict:
    """The JSON object in a regular file of at most `limit` bytes."""
    return decode_object(read_bounded(path, limit), limit)

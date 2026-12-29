"""The bounded decoder of a JSON object: each refusal, and the nearest value that passes."""

import io
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from tools.lint import bounded_json
from tools.lint.bounded_json import (
    MAX_DEPTH,
    MAX_INTEGER_DIGITS,
    UnreadableJson,
    decode_object,
    load_object,
)

LIMIT = 4096


def nested(depth: int, opening: str = "[", closing: str = "]", inside: str = "") -> bytes:
    """An object whose arrays or objects nest `depth` deep, the outer object counted."""
    return ('{"a": ' + opening * (depth - 1) + inside + closing * (depth - 1) + "}").encode()


class Refusals(unittest.TestCase):
    def refused(self, data: bytes, limit: int = 1 << 24) -> str:
        with self.assertRaises(UnreadableJson) as caught:
            decode_object(data, limit)
        return str(caught.exception)

    def test_bytes_that_are_no_json_object_are_refused_with_a_reason(self):
        for data, reason in (
            (b"", "not JSON: Expecting value: line 1 column 1 (char 0)"),
            (b" \n", "not JSON: Expecting value: line 2 column 1 (char 2)"),
            (b'{"a": ', "not JSON: Expecting value: line 1 column 7 (char 6)"),
            (b'{"a": 1} {}', "not JSON: Extra data: line 1 column 10 (char 9)"),
            (b'{"a": "b', "not JSON: Unterminated string starting at: line 1 column 7 (char 6)"),
            (b'{"a": "\n"}', "not JSON: Invalid control character at: line 1 column 8 (char 7)"),
            (b"\xff{}", "not UTF-8"),
            ('{"a": "é"}'.encode("latin-1"), "not UTF-8"),
            ("{}".encode("utf-16"), "not UTF-8"),
            # Half of a surrogate pair as raw bytes, not as an escape.
            (b'{"a": "\xed\xa0\x80"}', "not UTF-8"),
            (b"[]", "not a JSON object"),
            (b"null", "not a JSON object"),
            (b'"text"', "not a JSON object"),
            (b"7", "not a JSON object"),
        ):
            with self.subTest(data):
                self.assertEqual(self.refused(data), reason)

    def test_a_byte_order_mark_is_refused(self):
        self.assertIn("BOM", self.refused(b"\xef\xbb\xbf{}"))

    def test_a_repeated_key_is_refused_at_any_depth(self):
        for data in (b'{"k": 1, "k": 1}', b'{"a": [{"b": {"k": 1, "c": 2, "k": 1}}]}'):
            with self.subTest(data):
                self.assertEqual(self.refused(data), "repeated key 'k'")
        # Two spellings of one key are one key.
        self.assertEqual(self.refused(rb'{"k": 1, "\u006b": 1}'), "repeated key 'k'")
        self.assertEqual(decode_object(b'[{"k": 1}, {"k": 1}]'.join((b'{"a": ', b"}")), LIMIT),
                         {"a": [{"k": 1}, {"k": 1}]})

    def test_a_number_that_is_no_finite_binary64_is_refused(self):
        past = "is beyond binary64's finite range"
        for number, reason in (
            (b"NaN", "non-finite number NaN"),
            (b"Infinity", "non-finite number Infinity"),
            (b"-Infinity", "non-finite number -Infinity"),
            (b"1e999", f"the number 1e999 {past}"),
            (b"9" * (MAX_INTEGER_DIGITS + 1), f"the number {'9' * 32}... {past}"),
            (b"9" * MAX_INTEGER_DIGITS, f"the number {'9' * 32}... {past}"),
            (b"-" + b"9" * 5000, f"the number -{'9' * 31}... {past}"),
        ):
            with self.subTest(number[:12], digits=len(number)):
                self.assertEqual(self.refused(b'{"a": ' + number + b"}"), reason)
        largest = b"1" + b"0" * (MAX_INTEGER_DIGITS - 1)
        for sign, value in ((b"", 10**308), (b"-", -(10**308))):
            self.assertEqual(decode_object(b'{"a": ' + sign + largest + b"}", LIMIT), {"a": value})

    def test_a_number_of_a_million_digits_is_read_or_refused_at_once(self):
        started = time.monotonic()
        self.assertIn("beyond binary64", self.refused(b'{"a": ' + b"9" * 1_000_000 + b"}"))
        third = decode_object(b'{"a": 0.' + b"3" * 1_000_000 + b"}", 1 << 24)
        self.assertEqual(third, {"a": 1 / 3})
        self.assertLess(time.monotonic() - started, 20)

    def test_half_of_a_surrogate_pair_is_refused(self):
        for data in (rb'{"a": "\ud800"}', rb'{"\uDC00": 1}', rb'{"a": [{"b": "x\udfffy"}]}'):
            with self.subTest(data):
                self.assertEqual(
                    self.refused(data), "a string holds half of a surrogate pair"
                )
        for data, text in ((rb'{"a": "\ud83d\ude00"}', "\U0001f600"), (rb'{"a": "\\ud800"}', "\\ud800")):
            with self.subTest(data):
                self.assertEqual(decode_object(data, LIMIT), {"a": text})


class Depth(unittest.TestCase):
    def test_the_limit_is_128_levels(self):
        self.assertEqual(MAX_DEPTH, 128)

    def test_nesting_at_the_limit_passes_and_one_level_more_is_refused(self):
        for opening, closing, inside in (("[", "]", ""), ('{"a": ', "}", "1")):
            with self.subTest(opening):
                decode_object(nested(MAX_DEPTH, opening, closing, inside), LIMIT)
                with self.assertRaises(UnreadableJson) as caught:
                    decode_object(nested(MAX_DEPTH + 1, opening, closing, inside), LIMIT)
                self.assertEqual(
                    str(caught.exception), "nested too deeply, past 128 levels"
                )

    def test_the_depth_is_refused_before_anything_is_decoded(self):
        with mock.patch.object(bounded_json.json, "loads") as loads:
            for data in (b"[" * 1_000_000, nested(1_000_000), nested(1_000_000, '{"a":', "}", "1")):
                with self.assertRaisesRegex(UnreadableJson, "^nested too deeply"):
                    decode_object(data, 1 << 24)
        loads.assert_not_called()

    def test_only_what_is_open_counts(self):
        many = [[] for _ in range(MAX_DEPTH * 2)]
        brackets = '[{"' * MAX_DEPTH + "\\" + "[" * MAX_DEPTH
        for value in ({"a": many}, {"a": brackets, brackets: 1}, {"a": "\\", "b": "[" * 999}):
            with self.subTest(str(value)[:30]):
                self.assertEqual(decode_object(json.dumps(value).encode(), LIMIT), value)

    def test_a_string_that_is_not_closed_is_no_nesting(self):
        for end in (b"", b"\\"):
            with self.assertRaisesRegex(UnreadableJson, "^not JSON"):
                decode_object(b'{"a": "' + b"[" * 999 + end, LIMIT)


class Size(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "document.json"

    def test_the_limit_passes_and_one_byte_more_is_refused(self):
        for size in (LIMIT - 1, LIMIT):
            data = b"{}".ljust(size)
            self.path.write_bytes(data)
            self.assertEqual(load_object(self.path, LIMIT), {})
            self.assertEqual(decode_object(data, LIMIT), {})
        self.path.write_bytes(b"{}".ljust(LIMIT + 1))
        with self.assertRaisesRegex(UnreadableJson, "^larger than 4096 bytes$"):
            load_object(self.path, LIMIT)
        with self.assertRaisesRegex(UnreadableJson, "^larger than 4096 bytes$"):
            decode_object(b"{}".ljust(LIMIT + 1), LIMIT)

    def test_a_file_that_is_too_large_is_not_opened(self):
        with self.path.open("wb") as file:
            file.truncate(LIMIT + 1)
        with (
            mock.patch.object(Path, "open") as opened,
            self.assertRaisesRegex(UnreadableJson, "^larger than 4096 bytes$"),
        ):
            load_object(self.path, LIMIT)
        opened.assert_not_called()

    def test_a_file_that_grows_after_the_look_at_its_size_is_read_only_past_the_limit(self):
        taken = []

        class Grown(io.BytesIO):
            def read(self, size=-1):
                data = super().read(size)
                taken.append(len(data))
                return data

        self.path.write_bytes(b"{}")
        with (
            mock.patch.object(Path, "open", return_value=Grown(b"{}".ljust(LIMIT * 100))),
            self.assertRaisesRegex(UnreadableJson, "^larger than 4096 bytes$"),
        ):
            load_object(self.path, LIMIT)
        self.assertEqual(sum(taken), LIMIT + 1)

    def test_a_file_that_cannot_be_opened_or_read_is_refused_in_words(self):
        self.path.write_bytes(b"{}")
        handle = mock.MagicMock()
        handle.__enter__.return_value.read.side_effect = OSError(5, "Input/output error")
        for opened, reason in (
            ({"side_effect": PermissionError(13, "Permission denied")}, "Permission denied"),
            ({"return_value": handle}, "Input/output error"),
        ):
            with (
                self.subTest(reason),
                mock.patch.object(Path, "open", **opened),
                self.assertRaisesRegex(UnreadableJson, f"^cannot be read: {reason}$"),
            ):
                load_object(self.path, LIMIT)

    def test_a_name_that_is_too_long_is_refused_in_words(self):
        with self.assertRaisesRegex(UnreadableJson, "^cannot be read: File name too long$"):
            load_object(self.path.with_name("n" * 300), LIMIT)

    @unittest.skipIf(os.geteuid() == 0, "root enters every folder")
    def test_a_file_in_a_folder_that_cannot_be_entered_is_refused_in_words(self):
        folder = self.path.with_name("closed")
        folder.mkdir()
        (folder / "document.json").write_bytes(b"{}")
        self.addCleanup(folder.chmod, 0o700)
        folder.chmod(0o600)
        with self.assertRaisesRegex(UnreadableJson, "^cannot be read: Permission denied$"):
            load_object(folder / "document.json", LIMIT)

    def test_only_a_regular_file_is_read(self):
        self.path.write_bytes(b"{}")
        link = self.path.with_name("link.json")
        link.symlink_to(self.path)
        for path in (link, self.path.parent, self.path.with_name("absent.json")):
            with self.subTest(path.name):
                with self.assertRaisesRegex(UnreadableJson, "^not a regular file$"):
                    load_object(path, LIMIT)


if __name__ == "__main__":
    unittest.main()

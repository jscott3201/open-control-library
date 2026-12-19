"""The quantity letters of the request notation (fixture README, "Quantity review")."""

import unittest
from unittest import mock

from tools.lint.tests.binding_requests import QUANTITIES, REQUESTS, request, unpack


def engineering(*tokens):
    """Return each point's required and delivered quantity, and the citation of the former."""
    with mock.patch.dict(REQUESTS, {"AHU-0001": tokens}):
        host = request("AHU-0001")["host"]
    delivered = {domain[0][1:]: domain[3][0] for domain in host["domains"]}
    return {
        use[0][1:]: (use[6][0], delivered[use[0][1:]], use[8]) for use in host["uses"]
    }


class QuantityLetters(unittest.TestCase):
    def test_each_letter_names_one_quantity(self):
        self.assertEqual(len(set(QUANTITIES.values())), len(QUANTITIES))
        for letter in QUANTITIES:
            self.assertTrue(letter == "-" or letter.isupper(), letter)

    def test_a_pressure_difference_is_cited_by_the_upper_case_letter_only(self):
        self.assertEqual(
            engineering("11aX", "12ax"),
            {
                "11": ("PressureDifference", "PressureDifference", ["d"]),
                "12": (None, "PressureDifference", []),
            },
        )

    def test_a_pressure_difference_is_not_the_pressure_letter(self):
        self.assertEqual(
            engineering("11:p:a:X/P", "12ap"),
            {
                "p": ("PressureDifference", "Pressure", ["d"]),
                "12": (None, "Pressure", []),
            },
        )

    def test_an_unknown_letter_is_refused(self):
        self.assertEqual(unpack("11aG"), ("11", "11", "a", "G", "G"))
        with self.assertRaises(KeyError):
            engineering("11aG")


if __name__ == "__main__":
    unittest.main()

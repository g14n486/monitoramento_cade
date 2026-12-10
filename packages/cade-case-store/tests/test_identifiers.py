import unittest

from cade_case_store.identifiers import format_process_number, normalize_process_number


class IdentifiersTests(unittest.TestCase):
    def test_process_number_normalizes_and_formats_round_trip(self) -> None:
        self.assertEqual(normalize_process_number("08700.002228/2024-34"), "08700002228202434")
        self.assertEqual(format_process_number("08700002228202434"), "08700.002228/2024-34")
        with self.assertRaises(ValueError):
            normalize_process_number("invalid-case")


if __name__ == "__main__":
    unittest.main()

import unittest

from cade_case_store.identifiers import format_process_number, normalize_process_number, try_parse_process_number


class IdentifiersTests(unittest.TestCase):
    def test_process_number_normalizes_and_formats_round_trip(self) -> None:
        self.assertEqual(normalize_process_number("08700.002228/2024-34"), "08700002228202434")
        self.assertEqual(format_process_number("08700002228202434"), "08700.002228/2024-34")
        self.assertEqual(try_parse_process_number("08000.012345/1998-11"), ("08000012345199811", "08000.012345/1998-11"))
        self.assertEqual(try_parse_process_number("0800.012345/98-11"), ("08000123459811", "0800.012345/98-11"))
        self.assertIsNone(try_parse_process_number("not-a-process-number"))
        with self.assertRaises(ValueError):
            normalize_process_number("invalid-case")


if __name__ == "__main__":
    unittest.main()

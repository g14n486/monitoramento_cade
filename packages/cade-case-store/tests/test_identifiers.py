import unittest

from cade_case_store.identifiers import format_process_number, has_valid_check_digits, normalize_process_number, process_check_digits


class IdentifiersTests(unittest.TestCase):
    def test_process_number_normalizes_and_formats_round_trip(self) -> None:
        self.assertEqual(normalize_process_number("08700.002228/2024-34"), "08700002228202434")
        self.assertEqual(format_process_number("08700002228202434"), "08700.002228/2024-34")
        with self.assertRaises(ValueError):
            normalize_process_number("invalid-case")


    def test_the_check_digits_follow_the_nup_rule(self) -> None:
        self.assertEqual(process_check_digits("08700.002228/2024"), "34")
        self.assertTrue(has_valid_check_digits("08700.002228/2024-34"))

    def test_a_number_with_a_wrong_check_digit_is_not_valid(self) -> None:
        self.assertFalse(has_valid_check_digits("08700.002228/2024-35"))
        self.assertFalse(has_valid_check_digits("08700.002228/2024-43"))


if __name__ == "__main__":
    unittest.main()

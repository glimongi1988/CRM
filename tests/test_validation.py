import unittest

from nexo.errors import ApiError
from nexo.modules.identity.validation import normalize_rif, validate_phone_status


class RifValidationTests(unittest.TestCase):
    def test_normalizes_company_rif_with_optional_check_digit_separator(self):
        self.assertEqual(normalize_rif("J-503931205"), "J-503931205")
        self.assertEqual(normalize_rif("j-50393120-5"), "J-503931205")

    def test_rejects_malformed_rif(self):
        with self.assertRaises(ApiError):
            normalize_rif("J-1234")


class ProviderPhoneValidationTests(unittest.TestCase):
    def test_active_phone_requires_a_number(self):
        with self.assertRaises(ApiError):
            validate_phone_status("", "active")

    def test_empty_phone_defaults_to_inactive(self):
        self.assertEqual(validate_phone_status("", None), "inactive")


if __name__ == "__main__":
    unittest.main()

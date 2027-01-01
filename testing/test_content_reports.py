
import unittest

from app.models.content_report import ContentReportModel


class TestContentReportValidation(unittest.TestCase):

    def test_valid_provider_report(self):
        result = ContentReportModel.validate(
            "provider", 1, "Spam"
        )
        self.assertEqual(
            result,
            ("provider", 1, "Spam", "")
        )

    def test_valid_review_report(self):
        result = ContentReportModel.validate(
            "review", 2, "Other", "Suspicious review"
        )
        self.assertEqual(
            result,
            ("review", 2, "Other", "Suspicious review")
        )

    def test_target_type_is_case_insensitive(self):
        result = ContentReportModel.validate(
            "PROVIDER", 1, "Spam"
        )
        self.assertEqual(result[0], "provider")

    def test_invalid_target_type(self):
        with self.assertRaises(ValueError):
            ContentReportModel.validate(
                "user", 1, "Spam"
            )

    def test_invalid_target_id(self):
        with self.assertRaises(ValueError):
            ContentReportModel.validate(
                "provider", "abc", "Spam"
            )

    def test_zero_target_id(self):
        with self.assertRaises(ValueError):
            ContentReportModel.validate(
                "review", 0, "Spam"
            )

    def test_invalid_reason(self):
        with self.assertRaises(ValueError):
            ContentReportModel.validate(
                "provider", 1, "Invalid reason"
            )

    def test_details_over_1000_characters(self):
        with self.assertRaises(ValueError):
            ContentReportModel.validate(
                "provider", 1, "Other", "A" * 1001
            )

    def test_details_at_1000_characters(self):
        result = ContentReportModel.validate(
            "provider", 1, "Other", "A" * 1000
        )
        self.assertEqual(len(result[3]), 1000)

    def test_details_are_trimmed(self):
        result = ContentReportModel.validate(
            "provider", 1, "Spam", "  Suspicious  "
        )
        self.assertEqual(result[3], "Suspicious")


if __name__ == "__main__":
    unittest.main()

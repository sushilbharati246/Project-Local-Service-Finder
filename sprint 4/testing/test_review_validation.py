
import unittest
from unittest.mock import patch

from app.models.provider import ProfileModel


class FakeDatabase:
    def __init__(self):
        self.query = None
        self.params = None

    def execute(self, query, params):
        self.query = query
        self.params = params
        return 1


class ReviewValidationTests(unittest.TestCase):
    def setUp(self):
        self.model = ProfileModel.__new__(ProfileModel)
        self.fake_db = FakeDatabase()

        self.db_patcher = patch(
            "app.models.base_model.get_db",
            return_value=self.fake_db
        )
        self.db_patcher.start()

    def tearDown(self):
        self.db_patcher.stop()

    def test_accepts_valid_ratings(self):
        for rating in range(1, 6):
            with self.subTest(rating=rating):
                self.model.add_review(1, 2, rating, "Good service")
                self.assertEqual(self.fake_db.params[2], rating)

    def test_accepts_numeric_string_rating(self):
        self.model.add_review(1, 2, "4", "Good service")
        self.assertEqual(self.fake_db.params[2], 4)

    def test_rejects_rating_below_one(self):
        with self.assertRaises(ValueError):
            self.model.add_review(1, 2, 0, "Bad rating")

    def test_rejects_rating_above_five(self):
        with self.assertRaises(ValueError):
            self.model.add_review(1, 2, 6, "Bad rating")

    def test_rejects_negative_rating(self):
        with self.assertRaises(ValueError):
            self.model.add_review(1, 2, -1, "Bad rating")

    def test_rejects_decimal_rating(self):
        with self.assertRaises(ValueError):
            self.model.add_review(1, 2, 3.5, "Bad rating")

    def test_rejects_decimal_string_rating(self):
        with self.assertRaises(ValueError):
            self.model.add_review(1, 2, "3.5", "Bad rating")

    def test_rejects_non_numeric_rating(self):
        with self.assertRaises(ValueError):
            self.model.add_review(1, 2, "excellent", "Bad rating")

    def test_rejects_boolean_rating(self):
        with self.assertRaises(ValueError):
            self.model.add_review(1, 2, True, "Bad rating")

    def test_accepts_empty_comment(self):
        self.model.add_review(1, 2, 5, "")
        self.assertEqual(self.fake_db.params[3], "")

    def test_trims_comment_whitespace(self):
        self.model.add_review(1, 2, 5, "  Excellent service  ")
        self.assertEqual(self.fake_db.params[3], "Excellent service")

    def test_rejects_comment_over_500_characters(self):
        with self.assertRaises(ValueError):
            self.model.add_review(1, 2, 5, "A" * 501)

    def test_accepts_comment_of_exactly_500_characters(self):
        comment = "A" * 500
        self.model.add_review(1, 2, 5, comment)
        self.assertEqual(self.fake_db.params[3], comment)


if __name__ == "__main__":
    unittest.main()

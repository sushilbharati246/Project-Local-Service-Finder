
import unittest
from werkzeug.datastructures import MultiDict

from app.controllers.provider_registration_controller import ProviderRegistrationController


class ProviderProfileValidationTests(unittest.TestCase):
    def setUp(self):
        self.controller = ProviderRegistrationController()

    # Profile validation tests
    def test_profile_values_accept_valid_details(self):
        values = self.controller._profile_values(MultiDict({
            "full_name": "Sushil Bharati",
            "email": "SUSHIL@example.com",
            "password": "password123",
            "category": "Electrician",
            "experience_years": "3",
            "location": "Kathmandu",
            "phone": "9800000000",
        }))

        self.assertEqual(values[1], "sushil@example.com")
        self.assertEqual(values[4], 3)

    def test_profile_values_reject_missing_required_field(self):
        with self.assertRaises(ValueError):
            self.controller._profile_values(MultiDict({
                "full_name": "Sushil",
                "email": "s@example.com",
                "category": "Electrician",
                "experience_years": "2",
                "location": "Kathmandu",
                "phone": "9800000000",
            }))

    def test_profile_values_reject_long_name(self):
        with self.assertRaises(ValueError):
            self.controller._profile_values(MultiDict({
                "full_name": "A" * 121,
                "email": "s@example.com",
                "password": "password123",
                "category": "Electrician",
                "experience_years": "2",
                "location": "Kathmandu",
                "phone": "9800000000",
            }))

    def test_profile_values_reject_long_category(self):
        with self.assertRaises(ValueError):
            self.controller._profile_values(MultiDict({
                "full_name": "Sushil",
                "email": "s@example.com",
                "password": "password123",
                "category": "A" * 81,
                "experience_years": "2",
                "location": "Kathmandu",
                "phone": "9800000000",
            }))

    # Service validation tests
    def test_service_parser_accepts_multiple_services(self):
        services = self.controller._services_from_form(MultiDict([
            ("service_name[]", "Wiring"),
            ("service_description[]", "House wiring"),
            ("service_price[]", "1500"),
            ("service_id[]", ""),
            ("service_name[]", "Repair"),
            ("service_description[]", "Small electrical repairs"),
            ("service_price[]", "500"),
            ("service_id[]", ""),
        ]))

        self.assertEqual(len(services), 2)
        self.assertEqual(services[0]["price"], 1500)

    def test_service_parser_requires_at_least_one_service(self):
        with self.assertRaises(ValueError):
            self.controller._services_from_form(MultiDict())

    def test_service_parser_rejects_negative_price(self):
        with self.assertRaises(ValueError):
            self.controller._services_from_form(MultiDict([
                ("service_name[]", "Repair"),
                ("service_description[]", ""),
                ("service_price[]", "-1"),
                ("service_id[]", ""),
            ]))

    def test_service_parser_rejects_long_service_name(self):
        with self.assertRaises(ValueError):
            self.controller._services_from_form(MultiDict([
                ("service_name[]", "A" * 121),
                ("service_description[]", "Repair"),
                ("service_price[]", "500"),
                ("service_id[]", ""),
            ]))

    def test_service_parser_rejects_long_description(self):
        with self.assertRaises(ValueError):
            self.controller._services_from_form(MultiDict([
                ("service_name[]", "Repair"),
                ("service_description[]", "A" * 301),
                ("service_price[]", "500"),
                ("service_id[]", ""),
            ]))


if __name__ == "__main__":
    unittest.main()

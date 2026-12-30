
import unittest

from app import create_app


class RouteTests(unittest.TestCase):

    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.app.config["SECRET_KEY"] = "test-secret-key"

        self.client = self.app.test_client()

    def test_home_redirects_without_login(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.location)

    def test_location_redirects_without_login(self):
        response = self.client.get("/location")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.location)

    def test_provider_profile_redirects_without_login(self):
        response = self.client.get("/provider/profile")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.location)

    def test_messages_redirect_without_login(self):
        response = self.client.get("/messages/1")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.location)


if __name__ == "__main__":
    unittest.main()

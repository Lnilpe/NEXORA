import logging
import unittest

from nexora.web import create_app


class ApiTests(unittest.TestCase):
    def setUp(self):
        settings = {"max_message_chars": 8000}
        self.app = create_app(settings, "test-token-that-is-long-enough-123", logging.getLogger("test"))
        self.client = self.app.test_client()
        self.headers = {"Authorization": "Bearer test-token-that-is-long-enough-123"}

    def test_health_endpoint(self):
        response = self.client.get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "ok")

    def test_api_rejects_wrong_token(self):
        response = self.client.post("/api", json={"action": "status"},
                                    headers={"Authorization": "Bearer wrong"})
        self.assertEqual(response.status_code, 401)

    def test_api_rejects_unknown_action(self):
        response = self.client.post("/api", json={"action": "unknown"},
                                    headers=self.headers)
        self.assertEqual(response.status_code, 400)

    def test_chat_rejects_empty_message(self):
        response = self.client.post("/api", json={"action": "chat", "message": " "},
                                    headers=self.headers)
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()

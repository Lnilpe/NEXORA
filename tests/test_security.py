"""Tests for persistent local access-token handling."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nexora.security import load_access_token


class AccessTokenTests(unittest.TestCase):
    def test_token_is_created_once_and_reused(self):
        with tempfile.TemporaryDirectory() as directory:
            token_path = Path(directory) / "access_token.txt"
            with patch.dict(os.environ, {}, clear=True):
                first_token, created = load_access_token(token_path)
                second_token, created_again = load_access_token(token_path)

            self.assertTrue(created)
            self.assertFalse(created_again)
            self.assertEqual(first_token, second_token)
            self.assertGreaterEqual(len(first_token), 24)

    def test_environment_token_takes_precedence(self):
        with tempfile.TemporaryDirectory() as directory:
            token_path = Path(directory) / "access_token.txt"
            supplied_token = "environment-token-with-more-than-24-chars"
            with patch.dict(os.environ, {"NEXORA_ACCESS_TOKEN": supplied_token}):
                token, created = load_access_token(token_path)

            self.assertEqual(token, supplied_token)
            self.assertFalse(created)
            self.assertFalse(token_path.exists())

    def test_short_environment_token_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            token_path = Path(directory) / "access_token.txt"
            with patch.dict(os.environ, {"NEXORA_ACCESS_TOKEN": "too-short"}):
                with self.assertRaises(ValueError):
                    load_access_token(token_path)


if __name__ == "__main__":
    unittest.main()

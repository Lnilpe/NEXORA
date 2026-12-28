"""Tests for deterministic conversation recall."""

import unittest

from nexora.recall import search_history


class RecallTests(unittest.TestCase):
    def test_case_insensitive_search(self):
        history = [
            {"role": "user", "content": "Мой проект NEXORA"},
            {"role": "assistant", "content": "Привет"},
        ]
        self.assertEqual(search_history(history, "nexora"), history[:1])

    def test_excludes_system_messages(self):
        history = [{"role": "system", "content": "NEXORA"}]
        self.assertEqual(search_history(history, "NEXORA"), [])

    def test_no_match(self):
        self.assertEqual(search_history(
            [{"role": "user", "content": "Привет"}], "Python"
        ), [])

    def test_limit_and_recency(self):
        history = [
            {"role": "user", "content": "Python первый"},
            {"role": "user", "content": "Python второй"},
        ]
        self.assertEqual(search_history(history, "Python", limit=1), history[1:])

    def test_rare_terms_rank_higher(self):
        history = [
            {"role": "user", "content": "Python SQLite"},
            {"role": "assistant", "content": "Python Flask"},
            {"role": "user", "content": "Python тесты"},
        ]
        self.assertEqual(search_history(history, "Python SQLite", limit=1), history[:1])

    def test_invalid_arguments(self):
        with self.assertRaises(ValueError):
            search_history([], "")
        with self.assertRaises(ValueError):
            search_history([], "Python", limit=True)


"""Tests for the SQLite database layer."""

import tempfile
import unittest
from pathlib import Path

from nexora.database import Database


class DatabaseTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"
        self.database = Database(self.db_path)
        self.database.initialize()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_database_file_is_created(self):
        self.assertTrue(self.db_path.exists())

    def test_required_tables_are_created(self):
        with self.database.connection() as conn:
            rows = conn.execute(
                """
                SELECT name FROM sqlite_master
                WHERE type = 'table'
                """
            ).fetchall()

        tables = {row["name"] for row in rows}

        self.assertTrue({
            "conversations",
            "messages",
            "memories",
        }.issubset(tables))

    def test_database_can_be_initialized_twice(self):
        self.database.initialize()
        self.assertTrue(self.db_path.exists())

    def test_message_requires_existing_conversation(self):
        with self.assertRaises(Exception):
            with self.database.connection() as conn:
                conn.execute(
                    """
                    INSERT INTO messages
                    (id, conversation_id, role, content, created_at)
                    VALUES ('msg1', 'missing', 'user', 'Hello', '2026-01-01')
                    """
                )

    def test_invalid_message_role_is_rejected(self):
        with self.assertRaises(Exception):
            with self.database.connection() as conn:
                conn.execute(
                    """
                    INSERT INTO conversations
                    (id, title, created_at, updated_at)
                    VALUES ('conv1', 'Test', '2026-01-01', '2026-01-01')
                    """
                )
                conn.execute(
                    """
                    INSERT INTO messages
                    (id, conversation_id, role, content, created_at)
                    VALUES ('msg1', 'conv1', 'invalid', 'Hello', '2026-01-01')
                    """
                )


if __name__ == "__main__":
    unittest.main()

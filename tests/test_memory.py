
"""Tests for NEXORA conversation memory."""

import tempfile
import unittest
from pathlib import Path

from nexora.database import Database
from nexora.memory import MemoryStore


class MemoryStoreTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        db_path = Path(self.temp_dir.name) / "memory_test.db"
        self.memory = MemoryStore(Database(db_path))

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_create_conversation(self):
        conversation = self.memory.create_conversation()

        self.assertTrue(conversation["id"])
        self.assertEqual(conversation["title"], "Новый разговор")
        self.assertEqual(conversation["archived"], 0)

    def test_save_and_load_messages(self):
        conversation = self.memory.create_conversation()

        self.memory.add_message(
            conversation["id"], "user", "Привет!"
        )
        self.memory.add_message(
            conversation["id"], "assistant", "Здравствуй!"
        )

        messages = self.memory.get_messages(conversation["id"])

        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["role"], "user")
        self.assertEqual(messages[1]["role"], "assistant")

    def test_conversations_are_isolated(self):
        first = self.memory.create_conversation()
        second = self.memory.create_conversation()

        self.memory.add_message(first["id"], "user", "Первый разговор")
        self.memory.add_message(second["id"], "user", "Второй разговор")

        first_messages = self.memory.get_messages(first["id"])
        second_messages = self.memory.get_messages(second["id"])

        self.assertEqual(len(first_messages), 1)
        self.assertEqual(len(second_messages), 1)
        self.assertEqual(first_messages[0]["content"], "Первый разговор")
        self.assertEqual(second_messages[0]["content"], "Второй разговор")

    def test_first_user_message_sets_title(self):
        conversation = self.memory.create_conversation()

        self.memory.add_message(
            conversation["id"], "user", "Как дела, NEXORA?"
        )

        updated = self.memory.get_conversation(conversation["id"])
        self.assertEqual(updated["title"], "Как дела, NEXORA?")

    def test_message_limit(self):
        conversation = self.memory.create_conversation()

        for number in range(5):
            self.memory.add_message(
                conversation["id"], "user", f"Сообщение {number}"
            )

        messages = self.memory.get_messages(conversation["id"], limit=2)

        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["content"], "Сообщение 3")
        self.assertEqual(messages[1]["content"], "Сообщение 4")

    def test_invalid_role_is_rejected(self):
        conversation = self.memory.create_conversation()

        with self.assertRaises(ValueError):
            self.memory.add_message(
                conversation["id"], "invalid", "Тест"
            )

    def test_empty_message_is_rejected(self):
        conversation = self.memory.create_conversation()

        with self.assertRaises(ValueError):
            self.memory.add_message(
                conversation["id"], "user", "   "
            )

    def test_conversation_can_be_renamed_and_archived(self):
        conversation = self.memory.create_conversation()

        renamed = self.memory.rename_conversation(
            conversation["id"], "Мой разговор"
        )
        self.assertEqual(renamed["title"], "Мой разговор")

        archived = self.memory.archive_conversation(conversation["id"])
        self.assertEqual(archived["archived"], 1)

        self.assertEqual(self.memory.list_conversations(), [])
        self.assertEqual(
            len(self.memory.list_conversations(include_archived=True)), 1
        )

    def test_missing_conversation_is_rejected(self):
        with self.assertRaises(ValueError):
            self.memory.get_messages("missing-conversation")

    def test_long_term_memories_can_be_saved_listed_and_deleted(self):
        saved = self.memory.save_memory("Пользователь изучает Python", "profile")
        self.assertEqual(saved["content"], "Пользователь изучает Python")
        self.assertEqual(saved["category"], "profile")

        memories = self.memory.list_memories()
        self.assertEqual(len(memories), 1)
        self.assertEqual(memories[0]["id"], saved["id"])

        self.assertTrue(self.memory.delete_memory(saved["id"]))
        self.assertFalse(self.memory.delete_memory(saved["id"]))
        self.assertEqual(self.memory.list_memories(), [])

    def test_long_term_memory_can_be_updated_without_duplicate(self):
        saved = self.memory.save_memory("Изучаю Python", "profile")
        updated = self.memory.update_memory(saved["id"], "Теперь изучаю C++")
        self.assertEqual(updated["id"], saved["id"])
        self.assertEqual(updated["content"], "Теперь изучаю C++")
        self.assertEqual(updated["category"], "profile")
        self.assertEqual(len(self.memory.list_memories()), 1)

    def test_memory_update_keeps_previous_version_in_history(self):
        saved = self.memory.save_memory("Изучаю Python", "profile")
        self.memory.update_memory(saved["id"], "Изучаю Flask")
        revisions = self.memory.list_memory_revisions(saved["id"])
        self.assertEqual(len(revisions), 1)
        self.assertEqual(revisions[0]["content"], "Изучаю Python")
        self.assertEqual(revisions[0]["category"], "profile")

    def test_memory_revision_can_be_restored_and_current_version_is_preserved(self):
        saved = self.memory.save_memory("Старый факт", "profile")
        self.memory.update_memory(saved["id"], "Новый факт")
        revision = self.memory.list_memory_revisions(saved["id"])[0]
        restored = self.memory.restore_memory_revision(saved["id"], revision["id"])
        self.assertEqual(restored["content"], "Старый факт")
        self.assertEqual(restored["category"], "profile")
        history = self.memory.list_memory_revisions(saved["id"])
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["content"], "Новый факт")
        self.assertEqual(history[1]["content"], "Старый факт")

    def test_memory_revision_rejects_wrong_memory_and_deleted_memory(self):
        first = self.memory.save_memory("Первый факт")
        second = self.memory.save_memory("Второй факт")
        self.memory.update_memory(first["id"], "Изменённый факт")
        revision = self.memory.list_memory_revisions(first["id"])[0]
        self.assertIs(self.memory.restore_memory_revision(second["id"], revision["id"]), False)
        self.assertTrue(self.memory.delete_memory(first["id"]))
        self.assertIsNone(self.memory.list_memory_revisions(first["id"]))
        self.assertEqual(self.memory.list_memory_revisions(second["id"]), [])

    def test_update_memory_rejects_missing_id_and_invalid_content(self):
        self.assertIsNone(self.memory.update_memory("missing", "Новый факт"))
        saved = self.memory.save_memory("Старый факт")
        with self.assertRaises(ValueError):
            self.memory.update_memory(saved["id"], " ")
        with self.assertRaises(ValueError):
            self.memory.update_memory(saved["id"], "x" * 2001)

    def test_long_term_memory_rejects_invalid_values(self):
        with self.assertRaises(ValueError):
            self.memory.save_memory(" ")
        with self.assertRaises(ValueError):
            self.memory.save_memory("x" * 2001)
        with self.assertRaises(ValueError):
            self.memory.list_memories(True)


if __name__ == "__main__":
    unittest.main()

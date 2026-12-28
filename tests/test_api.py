import logging
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

from nexora.web import create_app


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        database_file = Path(self.temp_dir.name) / "test.db"
        self.database_file = database_file

        settings = {
        "max_message_chars": 8000,
        "database_file": str(database_file),
        }

        self.app = create_app(
        settings,
        "test-token-that-is-long-enough-123",
        logging.getLogger("test"),
        )

        self.client = self.app.test_client()
        self.headers = {
        "Authorization": "Bearer test-token-that-is-long-enough-123"
        }

    def tearDown(self):
        self.temp_dir.cleanup()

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

    @patch("nexora.web.ask_ollama", return_value="Привет! Я NEXORA.")
    def test_chat_creates_and_saves_conversation(self, mock_ollama):
        response = self.client.post(
            "/api",
            json={"action": "chat", "message": "Привет"},
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 200)

        data = response.get_json()
        self.assertIn("conversation_id", data)

        from nexora.database import Database
        from nexora.memory import MemoryStore

        memory = MemoryStore(Database(self.database_file))
        messages = memory.get_messages(data["conversation_id"])

        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["content"], "Привет")
        self.assertEqual(messages[1]["content"], "Привет! Я NEXORA.")

    @patch("nexora.web.ask_ollama", side_effect=["Первый ответ", "Второй ответ"])
    def test_chat_continues_existing_conversation(self, mock_ollama):
        first = self.client.post(
            "/api",
            json={"action": "chat", "message": "Первое сообщение"},
            headers=self.headers,
        )

        conversation_id = first.get_json()["conversation_id"]

        second = self.client.post(
            "/api",
            json={
                "action": "chat",
                "message": "Продолжим",
                "conversation_id": conversation_id,
            },
            headers=self.headers,
        )

        self.assertEqual(second.status_code, 200)
        self.assertEqual(
            second.get_json()["conversation_id"],
            conversation_id,
        )

        second_history = mock_ollama.call_args_list[1].args[0]

        self.assertEqual(len(second_history), 3)
        self.assertEqual(second_history[0]["content"], "Первое сообщение")
        self.assertEqual(second_history[1]["content"], "Первый ответ")
        self.assertEqual(second_history[2]["content"], "Продолжим")

    @patch("nexora.web.ask_ollama", return_value="Ответ")
    def test_chat_rejects_unknown_conversation(self, mock_ollama):
        response = self.client.post(
            "/api",
            json={
                "action": "chat",
                "message": "Привет",
                "conversation_id": "unknown-id",
            },
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 404)
        mock_ollama.assert_not_called()

    @patch("nexora.web.ask_ollama")
    def test_recall_reads_saved_messages_without_model(self, mock_ollama):
        from nexora.database import Database
        from nexora.memory import MemoryStore

        memory = MemoryStore(Database(self.database_file))
        conversation_id = memory.create_conversation()["id"]
        other_id = memory.create_conversation()["id"]
        memory.add_message(conversation_id, "user", "Изучаю SQLite")
        memory.add_message(other_id, "user", "SQLite другой разговор")
        memory.add_message(conversation_id, "system", "SQLite инструкция")
        response = self.client.post(
            "/api",
            json={"action": "recall", "message": "sqlite",
                  "conversation_id": conversation_id},
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200)
        matches = response.get_json()["matches"]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["content"], "Изучаю SQLite")
        self.assertEqual(len(memory.get_messages(conversation_id)), 2)
        mock_ollama.assert_not_called()

    def test_recall_requires_existing_conversation(self):
        response = self.client.post(
            "/api",
            json={"action": "recall", "message": "SQLite",
                  "conversation_id": "missing"},
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 404)

    @patch("nexora.web.ask_ollama", return_value="Ответ")
    def test_chat_recalls_older_matching_message(self, mock_ollama):
        from nexora.database import Database
        from nexora.memory import MemoryStore

        memory = MemoryStore(Database(self.database_file))
        cid = memory.create_conversation()["id"]
        memory.add_message(cid, "user", "Мой проект называется Альтаир")
        for _ in range(20):
            memory.add_message(cid, "assistant", "Другая тема")
        question = "Расскажи про Альтаир"
        response = self.client.post(
            "/api",
            json={"action": "chat", "message": question,
                  "conversation_id": cid},
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200)
        context = mock_ollama.call_args.args[0]
        self.assertIn("Мой проект называется Альтаир", context[-1]["content"])
        self.assertTrue(context[-1]["content"].endswith(question))
        self.assertEqual(memory.get_messages(cid)[-2]["content"], question)

    def test_explicit_remember_command_saves_memory(self):
        response = self.client.post(
            "/api",
            json={"action": "chat", "message": "Запомни: я изучаю Python"},
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("Сохранила", response.get_json()["reply"])

        listed = self.client.post(
            "/api", json={"action": "memory_list"}, headers=self.headers
        )
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.get_json()["memories"]), 1)
        self.assertEqual(
            listed.get_json()["memories"][0]["content"],
            "я изучаю Python",
        )

    @patch("nexora.web.ask_ollama", return_value="Помню.")
    def test_long_term_memory_is_retrieved_in_another_conversation(self, mock_ollama):
        from nexora.database import Database
        from nexora.memory import MemoryStore

        memory = MemoryStore(Database(self.database_file))
        memory.save_memory("Пользователь изучает Python и пишет на Flask", "profile")
        response = self.client.post(
            "/api",
            json={"action": "chat", "message": "Расскажи про Python"},
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200)
        context = mock_ollama.call_args.args[0]
        self.assertIn("Пользователь изучает Python и пишет на Flask",
                      context[-1]["content"])

    def test_memory_conflict_check_suggests_matches_without_replacing(self):
        from nexora.database import Database
        from nexora.memory import MemoryStore

        store = MemoryStore(Database(self.database_file))
        saved = store.save_memory("Пользователь изучает Python", "profile")
        response = self.client.post(
            "/api",
            json={
                "action": "memory_conflicts",
                "message": "Теперь изучаю Python и Flask",
            },
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200)
        matches = response.get_json()["matches"]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["id"], saved["id"])
        self.assertIn("не доказывает", response.get_json()["note"])
        unchanged = store.list_memories()
        self.assertEqual(unchanged[0]["content"], "Пользователь изучает Python")

    def test_memory_conflict_check_rejects_empty_fact(self):
        response = self.client.post(
            "/api",
            json={"action": "memory_conflicts", "message": " "},
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 400)

    def test_memory_search_returns_related_facts_without_changing_memory(self):
        from nexora.database import Database
        from nexora.memory import MemoryStore

        store = MemoryStore(Database(self.database_file))
        store.save_memory("Пользователь изучает Python и Flask", "profile")
        store.save_memory("Пользователь любит настольные игры", "interests")
        response = self.client.post(
            "/api",
            json={"action": "memory_search", "message": "Python Flask"},
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200)
        matches = response.get_json()["matches"]
        self.assertEqual(len(matches), 1)
        self.assertIn("Python", matches[0]["content"])
        self.assertEqual(len(store.list_memories()), 2)

    def test_memory_search_rejects_empty_query(self):
        response = self.client.post(
            "/api",
            json={"action": "memory_search", "message": " "},
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 400)

    def test_memory_update_api_edits_existing_memory(self):
        from nexora.database import Database
        from nexora.memory import MemoryStore

        store = MemoryStore(Database(self.database_file))
        saved = store.save_memory("Изучаю Python", "profile")
        response = self.client.post(
            "/api",
            json={
                "action": "memory_update",
                "memory_id": saved["id"],
                "content": "Теперь изучаю C++",
            },
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["memory"]["content"], "Теперь изучаю C++")
        self.assertEqual(len(store.list_memories()), 1)

    def test_memory_revision_history_api_returns_previous_versions(self):
        from nexora.database import Database
        from nexora.memory import MemoryStore

        store = MemoryStore(Database(self.database_file))
        saved = store.save_memory("Изучаю Python")
        store.update_memory(saved["id"], "Изучаю Flask")
        response = self.client.post(
            "/api",
            json={"action": "memory_revisions", "memory_id": saved["id"]},
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["revisions"][0]["content"], "Изучаю Python")

    def test_memory_restore_api_restores_selected_revision(self):
        from nexora.database import Database
        from nexora.memory import MemoryStore

        store = MemoryStore(Database(self.database_file))
        saved = store.save_memory("Исходный факт")
        store.update_memory(saved["id"], "Изменённый факт")
        revision = store.list_memory_revisions(saved["id"])[0]
        response = self.client.post(
            "/api",
            json={"action": "memory_restore", "memory_id": saved["id"],
                  "revision_id": revision["id"]},
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["memory"]["content"], "Исходный факт")
        self.assertEqual(len(store.list_memory_revisions(saved["id"])), 2)

    def test_memory_restore_rejects_revision_from_another_memory(self):
        from nexora.database import Database
        from nexora.memory import MemoryStore

        store = MemoryStore(Database(self.database_file))
        first = store.save_memory("Первый факт")
        second = store.save_memory("Второй факт")
        store.update_memory(first["id"], "Новая версия")
        revision = store.list_memory_revisions(first["id"])[0]
        response = self.client.post(
            "/api",
            json={"action": "memory_restore", "memory_id": second["id"],
                  "revision_id": revision["id"]},
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 404)
        remaining = {item["id"]: item for item in store.list_memories()}
        self.assertEqual(remaining[first["id"]]["content"], "Новая версия")
        self.assertEqual(remaining[second["id"]]["content"], "Второй факт")

    def test_memory_delete_requires_existing_id(self):
        response = self.client.post(
            "/api",
            json={"action": "memory_delete", "memory_id": "missing"},
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()

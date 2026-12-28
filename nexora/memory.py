
"""Conversation and message memory for NEXORA."""

from uuid import uuid4

from nexora.database import Database, utc_now


class MemoryStore:
    """Manage conversations and their message history."""

    VALID_ROLES = {"system", "user", "assistant"}

    def __init__(self, database: Database):
        self.database = database
        self.database.initialize()

    def create_conversation(self, title="Новый разговор"):
        """Create a new conversation and return it."""
        if not isinstance(title, str) or not title.strip():
            raise ValueError("Название разговора не может быть пустым.")

        now = utc_now()
        conversation_id = str(uuid4())

        with self.database.connection() as conn:
            conn.execute(
                """
                INSERT INTO conversations
                (id, title, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                """,
                (conversation_id, title.strip(), now, now),
            )

            row = conn.execute(
                "SELECT * FROM conversations WHERE id = ?",
                (conversation_id,),
            ).fetchone()

        return dict(row)

    def add_message(self, conversation_id, role, content):
        """Save a message and update its conversation timestamp."""
        if not isinstance(role, str) or role not in self.VALID_ROLES:
            raise ValueError("Недопустимая роль сообщения.")

        if not isinstance(content, str) or not content.strip():
            raise ValueError("Сообщение не может быть пустым.")

        now = utc_now()
        message_id = str(uuid4())

        with self.database.connection() as conn:
            conversation = conn.execute(
                "SELECT id, title FROM conversations WHERE id = ?",
                (conversation_id,),
            ).fetchone()

            if conversation is None:
                raise ValueError("Разговор не найден.")

            conn.execute(
                """
                INSERT INTO messages
                (id, conversation_id, role, content, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (message_id, conversation_id, role, content.strip(), now),
            )

            conn.execute(
                """
                UPDATE conversations
                SET updated_at = ?
                WHERE id = ?
                """,
                (now, conversation_id),
            )

            # Use the first user message as the conversation title.
            if role == "user" and conversation["title"] == "Новый разговор":
                title = content.strip().replace("\n", " ")[:60]
                conn.execute(
                    """
                    UPDATE conversations
                    SET title = ?
                    WHERE id = ?
                    """,
                    (title, conversation_id),
                )

            row = conn.execute(
                "SELECT * FROM messages WHERE id = ?",
                (message_id,),
            ).fetchone()

        return dict(row)

    def get_messages(self, conversation_id, limit=30):
        """Return the latest messages in chronological order."""
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("Лимит сообщений должен быть положительным числом.")

        with self.database.connection() as conn:
            conversation = conn.execute(
                "SELECT id FROM conversations WHERE id = ?",
                (conversation_id,),
            ).fetchone()

            if conversation is None:
                raise ValueError("Разговор не найден.")

            rows = conn.execute(
                """
                SELECT id, conversation_id, role, content, created_at
                FROM (
                    SELECT rowid AS sequence_id, *
                    FROM messages
                    WHERE conversation_id = ?
                    ORDER BY created_at DESC, rowid DESC
                    LIMIT ?
                )
                ORDER BY created_at ASC, sequence_id ASC
                """,
                (conversation_id, limit),
            ).fetchall()

        return [dict(row) for row in rows]

    def get_conversation(self, conversation_id):
        """Return a conversation or None if it does not exist."""
        with self.database.connection() as conn:
            row = conn.execute(
                "SELECT * FROM conversations WHERE id = ?",
                (conversation_id,),
            ).fetchone()

        return dict(row) if row else None

    def list_conversations(self, limit=50, include_archived=False):
        """Return recent conversations, newest first."""
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("Лимит разговоров должен быть положительным числом.")

        query = "SELECT * FROM conversations"
        params = []

        if not include_archived:
            query += " WHERE archived = 0"

        query += " ORDER BY updated_at DESC, rowid DESC LIMIT ?"
        params.append(limit)

        with self.database.connection() as conn:
            rows = conn.execute(query, params).fetchall()

        return [dict(row) for row in rows]

    def rename_conversation(self, conversation_id, title):
        """Rename an existing conversation."""
        if not isinstance(title, str) or not title.strip():
            raise ValueError("Название разговора не может быть пустым.")

        with self.database.connection() as conn:
            cursor = conn.execute(
                """
                UPDATE conversations
                SET title = ?, updated_at = ?
                WHERE id = ?
                """,
                (title.strip(), utc_now(), conversation_id),
            )

            if cursor.rowcount == 0:
                raise ValueError("Разговор не найден.")

        return self.get_conversation(conversation_id)

    def archive_conversation(self, conversation_id):
        """Archive an existing conversation."""
        with self.database.connection() as conn:
            cursor = conn.execute(
                """
                UPDATE conversations
                SET archived = 1, updated_at = ?
                WHERE id = ?
                """,
                (utc_now(), conversation_id),
            )

            if cursor.rowcount == 0:
                raise ValueError("Разговор не найден.")

        return self.get_conversation(conversation_id)

    def save_memory(self, content, category="general"):
        """Save an explicit, user-approved long-term memory."""
        if not isinstance(content, str) or not content.strip():
            raise ValueError("Содержание воспоминания не может быть пустым.")
        if len(content.strip()) > 2000:
            raise ValueError("Воспоминание слишком длинное (максимум 2000 символов).")
        if not isinstance(category, str) or not category.strip() or len(category.strip()) > 40:
            raise ValueError("Некорректная категория воспоминания.")

        now = utc_now()
        memory_id = str(uuid4())
        with self.database.connection() as conn:
            conn.execute(
                """
                INSERT INTO memories (id, content, category, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (memory_id, content.strip(), category.strip().casefold(), now, now),
            )
            row = conn.execute(
                "SELECT * FROM memories WHERE id = ?", (memory_id,)
            ).fetchone()
        return dict(row)

    def list_memories(self, limit=100):
        """Return saved long-term memories, newest updated first."""
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("Лимит воспоминаний должен быть положительным числом.")
        with self.database.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM memories ORDER BY updated_at DESC, rowid DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]


    def update_memory(self, memory_id, content, category=None):
        """Archive the previous version, then update an existing memory."""
        if not isinstance(memory_id, str) or not memory_id.strip():
            raise ValueError("Некорректный ID воспоминания.")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("Содержание воспоминания не может быть пустым.")
        if len(content.strip()) > 2000:
            raise ValueError("Воспоминание слишком длинное (максимум 2000 символов).")
        if category is not None and (
            not isinstance(category, str)
            or not category.strip()
            or len(category.strip()) > 40
        ):
            raise ValueError("Некорректная категория воспоминания.")

        with self.database.connection() as conn:
            current = conn.execute(
                "SELECT * FROM memories WHERE id = ?", (memory_id,)
            ).fetchone()
            if current is None:
                return None

            now = utc_now()
            conn.execute(
                """INSERT INTO memory_revisions
                   (id, memory_id, content, category, changed_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (str(uuid4()), memory_id, current["content"],
                 current["category"], now),
            )
            next_category = (
                category.strip().casefold()
                if category is not None else current["category"]
            )
            conn.execute(
                """UPDATE memories
                   SET content = ?, category = ?, updated_at = ?
                   WHERE id = ?""",
                (content.strip(), next_category, now, memory_id),
            )
            row = conn.execute(
                "SELECT * FROM memories WHERE id = ?", (memory_id,)
            ).fetchone()
        return dict(row)

    def list_memory_revisions(self, memory_id, limit=50):
        """Return previous versions of one memory, newest first."""
        if not isinstance(memory_id, str) or not memory_id.strip():
            raise ValueError("Некорректный ID воспоминания.")
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("Лимит версий должен быть положительным числом.")
        with self.database.connection() as conn:
            if conn.execute(
                "SELECT 1 FROM memories WHERE id = ?", (memory_id,)
            ).fetchone() is None:
                return None
            rows = conn.execute(
                """SELECT id, memory_id, content, category, changed_at
                   FROM memory_revisions
                   WHERE memory_id = ?
                   ORDER BY changed_at DESC, rowid DESC
                   LIMIT ?""",
                (memory_id, limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def restore_memory_revision(self, memory_id, revision_id):
        """Restore a prior version while preserving the current version."""
        if not isinstance(memory_id, str) or not memory_id.strip():
            raise ValueError("Некорректный ID воспоминания.")
        if not isinstance(revision_id, str) or not revision_id.strip():
            raise ValueError("Некорректный ID версии.")
        with self.database.connection() as conn:
            current = conn.execute(
                "SELECT * FROM memories WHERE id = ?", (memory_id,)
            ).fetchone()
            if current is None:
                return None
            revision = conn.execute(
                """SELECT * FROM memory_revisions
                   WHERE id = ? AND memory_id = ?""",
                (revision_id, memory_id),
            ).fetchone()
            if revision is None:
                return False

            now = utc_now()
            conn.execute(
                """INSERT INTO memory_revisions
                   (id, memory_id, content, category, changed_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (str(uuid4()), memory_id, current["content"],
                 current["category"], now),
            )
            conn.execute(
                """UPDATE memories
                   SET content = ?, category = ?, updated_at = ?
                   WHERE id = ?""",
                (revision["content"], revision["category"], now, memory_id),
            )
            row = conn.execute(
                "SELECT * FROM memories WHERE id = ?", (memory_id,)
            ).fetchone()
        return dict(row)

    def delete_memory(self, memory_id):
        """Delete one saved memory by its ID."""
        if not isinstance(memory_id, str) or not memory_id.strip():
            raise ValueError("Некорректный ID воспоминания.")
        with self.database.connection() as conn:
            cursor = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        return cursor.rowcount == 1

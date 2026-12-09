"""Conversation management - CRUD for conversations and messages"""

import uuid
import json
import sqlite3
from datetime import datetime
from typing import List, Optional, Dict
from .models import Conversation, Message
from core.database import Database
from core.exceptions import ConversationNotFoundError, DatabaseError


class ConversationManager:
    """Manage conversations and messages in database"""

    def __init__(self, database: Database):
        """
        Initialize conversation manager

        Args:
            database: Database instance
        """
        self.db = database

    def create_conversation(
        self,
        persona_id: str,
        model_name: str,
        title: Optional[str] = None,
        options: Optional[Dict] = None
    ) -> Conversation:
        """
        Create a new conversation

        Args:
            persona_id: ID of the persona
            model_name: Name of the model to use
            title: Optional conversation title
            options: Optional inference options (temperature, top_p, etc.)

        Returns:
            Created Conversation object

        Raises:
            DatabaseError: If creation fails
        """
        conv_id = str(uuid.uuid4())
        now = datetime.now()

        if title is None:
            title = f"Conversation {now.strftime('%Y-%m-%d %H:%M')}"

        if options is None:
            options = {}

        try:
            self.db.execute("""
                INSERT INTO conversations (id, persona_id, model_name, title, options_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                conv_id,
                persona_id,
                model_name,
                title,
                json.dumps(options),
                now.isoformat(),
                now.isoformat()
            ))
            self.db.commit()

            return Conversation(
                id=conv_id,
                persona_id=persona_id,
                model_name=model_name,
                title=title,
                options=options,
                created_at=now,
                updated_at=now,
                archived=False
            )

        except Exception as e:
            self.db.rollback()
            raise DatabaseError(f"Failed to create conversation: {e}") from e

    def get_conversation(self, conversation_id: str) -> Conversation:
        """
        Get a conversation by ID

        Args:
            conversation_id: Conversation ID

        Returns:
            Conversation object

        Raises:
            ConversationNotFoundError: If conversation not found
        """
        cursor = self.db.execute("""
            SELECT id, persona_id, model_name, title, options_json,
                   created_at, updated_at, archived
            FROM conversations
            WHERE id = ?
        """, (conversation_id,))

        row = cursor.fetchone()

        if row is None:
            raise ConversationNotFoundError(f"Conversation '{conversation_id}' not found")

        return self._row_to_conversation(row)

    def list_conversations(
        self,
        persona_id: Optional[str] = None,
        archived: bool = False,
        limit: Optional[int] = None
    ) -> List[Conversation]:
        """
        List conversations

        Args:
            persona_id: Optional filter by persona ID
            archived: If True, include archived; if False, only active
            limit: Optional limit number of results

        Returns:
            List of Conversation objects, sorted by updated_at DESC
        """
        query = """
            SELECT id, persona_id, model_name, title, options_json,
                   created_at, updated_at, archived
            FROM conversations
            WHERE archived = ?
        """
        params = [1 if archived else 0]

        if persona_id:
            query += " AND persona_id = ?"
            params.append(persona_id)

        query += " ORDER BY updated_at DESC"

        if limit:
            query += f" LIMIT {limit}"

        cursor = self.db.execute(query, tuple(params))
        rows = cursor.fetchall()

        return [self._row_to_conversation(row) for row in rows]

    def update_conversation(
        self,
        conversation_id: str,
        title: Optional[str] = None,
        archived: Optional[bool] = None,
        model_name: Optional[str] = None,
        options: Optional[Dict] = None,
    ) -> None:
        """
        Update conversation metadata

        Args:
            conversation_id: Conversation ID
            title: Optional new title
            archived: Optional archive status
            model_name: Optional new model name
            options: Optional updated options dict (including compressed memory state)

        Raises:
            ConversationNotFoundError: If conversation not found
        """
        # Check exists
        self.get_conversation(conversation_id)

        updates = []
        params = []

        if title is not None:
            updates.append("title = ?")
            params.append(title)

        if archived is not None:
            updates.append("archived = ?")
            params.append(1 if archived else 0)

        if model_name is not None:
            updates.append("model_name = ?")
            params.append(model_name)

        if options is not None:
            updates.append("options_json = ?")
            params.append(json.dumps(options))

        if not updates:
            return  # Nothing to update

        # Always update updated_at
        updates.append("updated_at = ?")
        params.append(datetime.now().isoformat())

        params.append(conversation_id)

        query = f"UPDATE conversations SET {', '.join(updates)} WHERE id = ?"

        try:
            self.db.execute(query, tuple(params))
            self.db.commit()
        except Exception as e:
            self.db.rollback()
            raise DatabaseError(f"Failed to update conversation: {e}") from e

    def delete_conversation(self, conversation_id: str) -> None:
        """
        Delete a conversation and all its messages

        Args:
            conversation_id: Conversation ID

        Raises:
            ConversationNotFoundError: If conversation not found
        """
        # Check exists
        self.get_conversation(conversation_id)

        try:
            # Delete messages (CASCADE should handle this, but explicit is safer)
            self.db.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))

            # Delete conversation
            self.db.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))

            self.db.commit()

            # Clean up persisted media attachments (images/audio) for this conversation
            try:
                from core.media_manager import delete_conversation_media
                delete_conversation_media(conversation_id)
            except Exception:
                pass
        except Exception as e:
            self.db.rollback()
            raise DatabaseError(f"Failed to delete conversation: {e}") from e

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict] = None
    ) -> Message:
        """
        Add a message to a conversation

        Args:
            conversation_id: Conversation ID
            role: Message role ("system", "user", "assistant")
            content: Message content
            metadata: Optional metadata dict

        Returns:
            Created Message object

        Raises:
            ConversationNotFoundError: If conversation not found
        """
        # Check conversation exists
        self.get_conversation(conversation_id)

        # Get next turn number
        cursor = self.db.execute("""
            SELECT MAX(turn_number) FROM messages WHERE conversation_id = ?
        """, (conversation_id,))
        max_turn = cursor.fetchone()[0]
        turn_number = (max_turn or 0) + 1

        now = datetime.now()

        try:
            cursor = self.db.execute("""
                INSERT INTO messages (conversation_id, role, content, metadata_json, created_at, turn_number)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                conversation_id,
                role,
                content,
                json.dumps(metadata) if metadata else None,
                now.isoformat(),
                turn_number
            ))

            message_id = cursor.lastrowid

            # Update conversation updated_at
            self.db.execute("""
                UPDATE conversations SET updated_at = ? WHERE id = ?
            """, (now.isoformat(), conversation_id))

            self.db.commit()

            return Message(
                id=message_id,
                conversation_id=conversation_id,
                role=role,
                content=content,
                metadata=metadata or {},
                turn_number=turn_number,
                created_at=now
            )

        except Exception as e:
            self.db.rollback()
            raise DatabaseError(f"Failed to add message: {e}") from e

    def update_message_metadata(self, message_id: int, metadata: Dict) -> None:
        """Merge/update ``metadata_json`` for an existing message."""
        try:
            cursor = self.db.execute(
                "SELECT metadata_json FROM messages WHERE id = ?",
                (message_id,),
            )
            row = cursor.fetchone()
            if row is None:
                return
            current = json.loads(row["metadata_json"]) if row["metadata_json"] else {}
            current.update(metadata)
            self.db.execute(
                "UPDATE messages SET metadata_json = ? WHERE id = ?",
                (json.dumps(current), message_id),
            )
            self.db.commit()
        except Exception as e:
            self.db.rollback()
            raise DatabaseError(f"Failed to update message metadata: {e}") from e

    def get_messages(
        self,
        conversation_id: str,
        limit: Optional[int] = None,
        offset: int = 0
    ) -> List[Message]:
        """
        Get messages from a conversation

        Args:
            conversation_id: Conversation ID
            limit: Optional limit number of messages
            offset: Optional offset for pagination

        Returns:
            List of Message objects, ordered by turn_number ASC
        """
        query = """
            SELECT id, conversation_id, role, content, metadata_json, created_at, turn_number
            FROM messages
            WHERE conversation_id = ?
            ORDER BY turn_number ASC
        """

        params = [conversation_id]

        if limit:
            query += f" LIMIT {limit}"

        if offset:
            query += f" OFFSET {offset}"

        cursor = self.db.execute(query, tuple(params))
        rows = cursor.fetchall()

        return [self._row_to_message(row) for row in rows]

    def get_message_count(self, conversation_id: str) -> int:
        """
        Get total number of messages in a conversation

        Args:
            conversation_id: Conversation ID

        Returns:
            Number of messages
        """
        cursor = self.db.execute("""
            SELECT COUNT(*) FROM messages WHERE conversation_id = ?
        """, (conversation_id,))
        return cursor.fetchone()[0]

    def clear_messages(self, conversation_id: str) -> None:
        """
        Delete all messages from a conversation (but keep conversation)

        Args:
            conversation_id: Conversation ID
        """
        try:
            self.db.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
            self.db.commit()
        except Exception as e:
            self.db.rollback()
            raise DatabaseError(f"Failed to clear messages: {e}") from e

    def search_conversations(self, query: str, persona_id: Optional[str] = None) -> List[Conversation]:
        """
        Search conversations by title or content

        Args:
            query: Search query string
            persona_id: Optional filter by persona

        Returns:
            List of matching conversations
        """
        sql = """
            SELECT DISTINCT c.id, c.persona_id, c.model_name, c.title, c.options_json,
                   c.created_at, c.updated_at, c.archived
            FROM conversations c
            LEFT JOIN messages m ON c.id = m.conversation_id
            WHERE c.archived = 0
            AND (c.title LIKE ? OR m.content LIKE ?)
        """
        params = [f"%{query}%", f"%{query}%"]

        if persona_id:
            sql += " AND c.persona_id = ?"
            params.append(persona_id)

        sql += " ORDER BY c.updated_at DESC LIMIT 50"

        cursor = self.db.execute(sql, tuple(params))
        rows = cursor.fetchall()

        return [self._row_to_conversation(row) for row in rows]

    def _row_to_conversation(self, row: sqlite3.Row) -> Conversation:
        """Convert database row to Conversation object"""
        return Conversation(
            id=row['id'],
            persona_id=row['persona_id'],
            model_name=row['model_name'],
            title=row['title'],
            options=json.loads(row['options_json']) if row['options_json'] else {},
            created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else None,
            updated_at=datetime.fromisoformat(row['updated_at']) if row['updated_at'] else None,
            archived=bool(row['archived'])
        )

    def _row_to_message(self, row: sqlite3.Row) -> Message:
        """Convert database row to Message object"""
        return Message(
            id=row['id'],
            conversation_id=row['conversation_id'],
            role=row['role'],
            content=row['content'],
            metadata=json.loads(row['metadata_json']) if row['metadata_json'] else {},
            turn_number=row['turn_number'],
            created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else None
        )

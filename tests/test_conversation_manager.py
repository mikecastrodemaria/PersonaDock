"""Tests for conversation manager"""

import pytest
import tempfile
from pathlib import Path
from datetime import datetime
from src.core.database import Database
from src.conversation.manager import ConversationManager
from src.core.exceptions import ConversationNotFoundError


class TestConversationManager:
    """Test suite for ConversationManager"""

    @pytest.fixture
    def manager(self):
        """Create a conversation manager with temp database"""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            db = Database(db_path)
            db.connect()
            manager = ConversationManager(db)
            yield manager
            db.close()

    def test_create_conversation(self, manager):
        """Test creating a conversation"""
        conv = manager.create_conversation(
            persona_id="test_persona",
            model_name="llama2:7b",
            title="Test Conversation",
            options={"temperature": 0.9}
        )

        assert conv.id is not None
        assert conv.persona_id == "test_persona"
        assert conv.model_name == "llama2:7b"
        assert conv.title == "Test Conversation"
        assert conv.options["temperature"] == 0.9
        assert conv.archived is False

    def test_create_conversation_default_title(self, manager):
        """Test creating conversation with auto-generated title"""
        conv = manager.create_conversation(
            persona_id="test_persona",
            model_name="llama2:7b"
        )

        assert "Conversation" in conv.title
        assert conv.created_at is not None

    def test_get_conversation(self, manager):
        """Test getting a conversation by ID"""
        # Create
        created = manager.create_conversation(
            persona_id="test_persona",
            model_name="llama2:7b",
            title="Test"
        )

        # Get
        retrieved = manager.get_conversation(created.id)

        assert retrieved.id == created.id
        assert retrieved.title == "Test"
        assert retrieved.persona_id == "test_persona"

    def test_get_conversation_not_found(self, manager):
        """Test getting non-existent conversation"""
        with pytest.raises(ConversationNotFoundError):
            manager.get_conversation("nonexistent_id")

    def test_list_conversations_empty(self, manager):
        """Test listing conversations when none exist"""
        conversations = manager.list_conversations()
        assert len(conversations) == 0

    def test_list_conversations(self, manager):
        """Test listing conversations"""
        # Create multiple conversations
        manager.create_conversation("persona1", "model1", "Conv 1")
        manager.create_conversation("persona1", "model1", "Conv 2")
        manager.create_conversation("persona2", "model2", "Conv 3")

        # List all
        all_convs = manager.list_conversations()
        assert len(all_convs) == 3

        # List by persona
        persona1_convs = manager.list_conversations(persona_id="persona1")
        assert len(persona1_convs) == 2

    def test_list_conversations_archived(self, manager):
        """Test filtering by archived status"""
        conv1 = manager.create_conversation("persona1", "model1", "Active")
        conv2 = manager.create_conversation("persona1", "model1", "Archived")

        # Archive one
        manager.update_conversation(conv2.id, archived=True)

        # List active only
        active = manager.list_conversations(archived=False)
        assert len(active) == 1
        assert active[0].id == conv1.id

        # List archived
        archived = manager.list_conversations(archived=True)
        assert len(archived) == 1
        assert archived[0].id == conv2.id

    def test_update_conversation_title(self, manager):
        """Test updating conversation title"""
        conv = manager.create_conversation("persona1", "model1", "Old Title")

        manager.update_conversation(conv.id, title="New Title")

        updated = manager.get_conversation(conv.id)
        assert updated.title == "New Title"

    def test_update_conversation_archived(self, manager):
        """Test archiving a conversation"""
        conv = manager.create_conversation("persona1", "model1", "Test")

        manager.update_conversation(conv.id, archived=True)

        updated = manager.get_conversation(conv.id)
        assert updated.archived is True

    def test_delete_conversation(self, manager):
        """Test deleting a conversation"""
        conv = manager.create_conversation("persona1", "model1", "Test")

        manager.delete_conversation(conv.id)

        # Should raise not found
        with pytest.raises(ConversationNotFoundError):
            manager.get_conversation(conv.id)

    def test_delete_conversation_deletes_messages(self, manager):
        """Test that deleting conversation also deletes messages"""
        conv = manager.create_conversation("persona1", "model1", "Test")

        # Add messages
        manager.add_message(conv.id, "user", "Hello")
        manager.add_message(conv.id, "assistant", "Hi there")

        # Verify messages exist
        messages = manager.get_messages(conv.id)
        assert len(messages) == 2

        # Delete conversation
        manager.delete_conversation(conv.id)

        # Messages should be gone too
        # (can't call get_messages on deleted conv, but we can check DB)
        cursor = manager.db.execute(
            "SELECT COUNT(*) FROM messages WHERE conversation_id = ?",
            (conv.id,)
        )
        count = cursor.fetchone()[0]
        assert count == 0

    def test_add_message(self, manager):
        """Test adding a message"""
        conv = manager.create_conversation("persona1", "model1", "Test")

        msg = manager.add_message(
            conversation_id=conv.id,
            role="user",
            content="Hello, world!",
            metadata={"test": "value"}
        )

        assert msg.id is not None
        assert msg.conversation_id == conv.id
        assert msg.role == "user"
        assert msg.content == "Hello, world!"
        assert msg.metadata["test"] == "value"
        assert msg.turn_number == 1

    def test_add_message_turn_numbers(self, manager):
        """Test that turn numbers increment correctly"""
        conv = manager.create_conversation("persona1", "model1", "Test")

        msg1 = manager.add_message(conv.id, "user", "Message 1")
        msg2 = manager.add_message(conv.id, "assistant", "Message 2")
        msg3 = manager.add_message(conv.id, "user", "Message 3")

        assert msg1.turn_number == 1
        assert msg2.turn_number == 2
        assert msg3.turn_number == 3

    def test_add_message_updates_conversation_timestamp(self, manager):
        """Test that adding message updates conversation updated_at"""
        import time

        conv = manager.create_conversation("persona1", "model1", "Test")
        original_updated = conv.updated_at

        # Wait a bit
        time.sleep(0.1)

        # Add message
        manager.add_message(conv.id, "user", "Hello")

        # Get updated conversation
        updated_conv = manager.get_conversation(conv.id)

        assert updated_conv.updated_at > original_updated

    def test_get_messages(self, manager):
        """Test getting messages from a conversation"""
        conv = manager.create_conversation("persona1", "model1", "Test")

        manager.add_message(conv.id, "user", "Message 1")
        manager.add_message(conv.id, "assistant", "Response 1")
        manager.add_message(conv.id, "user", "Message 2")

        messages = manager.get_messages(conv.id)

        assert len(messages) == 3
        assert messages[0].content == "Message 1"
        assert messages[1].content == "Response 1"
        assert messages[2].content == "Message 2"

    def test_get_messages_with_limit(self, manager):
        """Test getting messages with limit"""
        conv = manager.create_conversation("persona1", "model1", "Test")

        for i in range(10):
            manager.add_message(conv.id, "user", f"Message {i}")

        # Get only last 5
        messages = manager.get_messages(conv.id, limit=5)

        assert len(messages) == 5
        # Should get first 5 (ordered by turn_number ASC)
        assert messages[0].content == "Message 0"

    def test_get_message_count(self, manager):
        """Test getting message count"""
        conv = manager.create_conversation("persona1", "model1", "Test")

        assert manager.get_message_count(conv.id) == 0

        manager.add_message(conv.id, "user", "Hello")
        assert manager.get_message_count(conv.id) == 1

        manager.add_message(conv.id, "assistant", "Hi")
        assert manager.get_message_count(conv.id) == 2

    def test_clear_messages(self, manager):
        """Test clearing all messages from a conversation"""
        conv = manager.create_conversation("persona1", "model1", "Test")

        manager.add_message(conv.id, "user", "Message 1")
        manager.add_message(conv.id, "user", "Message 2")

        assert manager.get_message_count(conv.id) == 2

        manager.clear_messages(conv.id)

        assert manager.get_message_count(conv.id) == 0

    def test_search_conversations_by_title(self, manager):
        """Test searching conversations by title"""
        manager.create_conversation("persona1", "model1", "Python Tutorial")
        manager.create_conversation("persona1", "model1", "JavaScript Guide")
        manager.create_conversation("persona1", "model1", "Python Advanced")

        results = manager.search_conversations("Python")

        assert len(results) == 2
        assert all("Python" in conv.title for conv in results)

    def test_search_conversations_by_content(self, manager):
        """Test searching conversations by message content"""
        conv1 = manager.create_conversation("persona1", "model1", "Conv 1")
        conv2 = manager.create_conversation("persona1", "model1", "Conv 2")

        manager.add_message(conv1.id, "user", "Tell me about Python")
        manager.add_message(conv2.id, "user", "Tell me about JavaScript")

        results = manager.search_conversations("Python")

        assert len(results) == 1
        assert results[0].id == conv1.id

    def test_conversations_sorted_by_updated(self, manager):
        """Test that conversations are sorted by updated_at DESC"""
        import time

        conv1 = manager.create_conversation("persona1", "model1", "Old")
        time.sleep(0.1)
        conv2 = manager.create_conversation("persona1", "model1", "Middle")
        time.sleep(0.1)
        conv3 = manager.create_conversation("persona1", "model1", "New")

        conversations = manager.list_conversations()

        # Should be in reverse chronological order
        assert conversations[0].id == conv3.id
        assert conversations[1].id == conv2.id
        assert conversations[2].id == conv1.id

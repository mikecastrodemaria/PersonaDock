"""Tests for database management"""

import pytest
import tempfile
from pathlib import Path
from src.core.database import Database
from src.core.exceptions import DatabaseError


class TestDatabase:
    """Test suite for Database"""

    @pytest.fixture
    def temp_db(self):
        """Create a temporary database for testing"""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            db = Database(db_path)
            db.connect()
            yield db
            db.close()

    def test_connect_creates_file(self, tmp_path):
        """Test that connecting creates database file"""
        db_path = tmp_path / "test.db"
        assert not db_path.exists()

        db = Database(db_path)
        db.connect()

        assert db_path.exists()
        db.close()

    def test_schema_creation(self, temp_db):
        """Test that schema is created properly"""
        # Check schema_version table
        cursor = temp_db.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]

        assert 'schema_version' in tables
        assert 'personas' in tables
        assert 'conversations' in tables
        assert 'messages' in tables

    def test_get_version(self, temp_db):
        """Test getting schema version"""
        version = temp_db.get_version()
        assert version == 1

    def test_execute_query(self, temp_db):
        """Test executing a query"""
        cursor = temp_db.execute("SELECT 1 as test")
        result = cursor.fetchone()
        assert result[0] == 1

    def test_execute_with_parameters(self, temp_db):
        """Test executing query with parameters"""
        temp_db.execute("""
            INSERT INTO personas (id, name, file_path)
            VALUES (?, ?, ?)
        """, ("test_id", "Test Persona", "/path/to/file.md"))
        temp_db.commit()

        cursor = temp_db.execute("SELECT name FROM personas WHERE id = ?", ("test_id",))
        result = cursor.fetchone()
        assert result['name'] == "Test Persona"

    def test_execute_many(self, temp_db):
        """Test executing multiple queries at once"""
        personas = [
            ("id1", "Persona 1", "/path1.md"),
            ("id2", "Persona 2", "/path2.md"),
            ("id3", "Persona 3", "/path3.md")
        ]

        temp_db.execute_many("""
            INSERT INTO personas (id, name, file_path) VALUES (?, ?, ?)
        """, personas)
        temp_db.commit()

        cursor = temp_db.execute("SELECT COUNT(*) FROM personas")
        count = cursor.fetchone()[0]
        assert count == 3

    def test_commit_rollback(self, temp_db):
        """Test commit and rollback"""
        # Insert and commit
        temp_db.execute("INSERT INTO personas (id, name, file_path) VALUES (?, ?, ?)",
                       ("id1", "Test", "/path.md"))
        temp_db.commit()

        # Insert but rollback
        temp_db.execute("INSERT INTO personas (id, name, file_path) VALUES (?, ?, ?)",
                       ("id2", "Test 2", "/path2.md"))
        temp_db.rollback()

        # Should only have first one
        cursor = temp_db.execute("SELECT COUNT(*) FROM personas")
        count = cursor.fetchone()[0]
        assert count == 1

    def test_get_stats(self, temp_db):
        """Test getting database statistics"""
        # Add some data
        temp_db.execute("""
            INSERT INTO conversations (id, persona_id, model_name, title)
            VALUES ('conv1', 'persona1', 'model1', 'Test Conversation')
        """)
        temp_db.execute("""
            INSERT INTO messages (conversation_id, role, content, turn_number)
            VALUES ('conv1', 'user', 'Hello', 1)
        """)
        temp_db.commit()

        stats = temp_db.get_stats()

        assert stats['conversations'] == 1
        assert stats['archived_conversations'] == 0
        assert stats['messages'] == 1
        assert stats['size_bytes'] > 0
        assert stats['size_mb'] > 0

    def test_context_manager(self, tmp_path):
        """Test using database as context manager"""
        db_path = tmp_path / "context_test.db"

        with Database(db_path) as db:
            db.execute("INSERT INTO personas (id, name, file_path) VALUES (?, ?, ?)",
                      ("test", "Test", "/path.md"))
            # Commit happens automatically

        # Reopen and verify
        with Database(db_path) as db:
            cursor = db.execute("SELECT name FROM personas WHERE id = ?", ("test",))
            result = cursor.fetchone()
            assert result['name'] == "Test"

    def test_indexes_created(self, temp_db):
        """Test that indexes are created"""
        cursor = temp_db.execute("""
            SELECT name FROM sqlite_master
            WHERE type='index' AND name LIKE 'idx_%'
        """)
        indexes = [row[0] for row in cursor.fetchall()]

        assert 'idx_messages_conversation' in indexes
        assert 'idx_messages_created' in indexes
        assert 'idx_conversations_persona' in indexes
        assert 'idx_conversations_updated' in indexes

    def test_foreign_key_cascade(self, temp_db):
        """Test that CASCADE delete works"""
        # Insert conversation
        temp_db.execute("""
            INSERT INTO conversations (id, persona_id, model_name, title)
            VALUES ('conv1', 'persona1', 'model1', 'Test')
        """)

        # Insert messages
        temp_db.execute("""
            INSERT INTO messages (conversation_id, role, content, turn_number)
            VALUES ('conv1', 'user', 'Message 1', 1)
        """)
        temp_db.execute("""
            INSERT INTO messages (conversation_id, role, content, turn_number)
            VALUES ('conv1', 'user', 'Message 2', 2)
        """)
        temp_db.commit()

        # Verify messages exist
        cursor = temp_db.execute("SELECT COUNT(*) FROM messages WHERE conversation_id = 'conv1'")
        assert cursor.fetchone()[0] == 2

        # Delete conversation
        temp_db.execute("DELETE FROM conversations WHERE id = 'conv1'")
        temp_db.commit()

        # Messages should be deleted too (CASCADE)
        cursor = temp_db.execute("SELECT COUNT(*) FROM messages WHERE conversation_id = 'conv1'")
        assert cursor.fetchone()[0] == 0

    def test_vacuum(self, temp_db):
        """Test vacuum operation"""
        # Add and delete data to create fragmentation
        for i in range(100):
            temp_db.execute("""
                INSERT INTO personas (id, name, file_path)
                VALUES (?, ?, ?)
            """, (f"id{i}", f"Persona {i}", f"/path{i}.md"))
        temp_db.commit()

        temp_db.execute("DELETE FROM personas")
        temp_db.commit()

        # Vacuum should run without error
        temp_db.vacuum()

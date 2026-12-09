"""SQLite database management for PersonaDock"""

import sqlite3
import json
from pathlib import Path
from typing import Optional
from datetime import datetime
from .exceptions import DatabaseError


class Database:
    """SQLite database wrapper for conversations and messages"""

    def __init__(self, db_path: Optional[Path]):
        """
        Initialize database connection

        Args:
            db_path: Path to SQLite database file, or None for a private
                in-memory database (one per visitor on the public deployment)
        """
        self.db_path = db_path
        self.connection: Optional[sqlite3.Connection] = None

    def connect(self) -> None:
        """Open database connection and create schema if needed"""
        try:
            # Ensure parent directory exists
            if self.db_path is not None:
                self.db_path.parent.mkdir(parents=True, exist_ok=True)

            # Connect to database
            self.connection = sqlite3.connect(
                str(self.db_path) if self.db_path is not None else ":memory:",
                check_same_thread=False  # Allow multi-threaded access (Streamlit)
            )
            self.connection.row_factory = sqlite3.Row  # Enable column access by name

            # Create schema
            self._create_schema()

        except sqlite3.Error as e:
            raise DatabaseError(f"Failed to connect to database: {e}") from e

    def close(self) -> None:
        """Close database connection"""
        if self.connection:
            self.connection.close()
            self.connection = None

    def _create_schema(self) -> None:
        """Create database schema if it doesn't exist"""
        cursor = self.connection.cursor()

        try:
            # Schema version table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS schema_version (
                    version INTEGER PRIMARY KEY,
                    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Check current version
            cursor.execute("SELECT MAX(version) FROM schema_version")
            result = cursor.fetchone()
            current_version = result[0] if result[0] is not None else 0

            if current_version == 0:
                # Initial schema (version 1)
                self._create_schema_v1(cursor)
                cursor.execute("INSERT INTO schema_version (version) VALUES (1)")

            self.connection.commit()

        except sqlite3.Error as e:
            self.connection.rollback()
            raise DatabaseError(f"Failed to create schema: {e}") from e

    def _create_schema_v1(self, cursor: sqlite3.Cursor) -> None:
        """Create initial schema (version 1)"""

        # Personas table (cache for quick listing)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS personas (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                file_path TEXT NOT NULL,
                last_modified TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Conversations table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                persona_id TEXT NOT NULL,
                model_name TEXT NOT NULL,
                title TEXT,
                options_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                archived INTEGER DEFAULT 0,
                FOREIGN KEY (persona_id) REFERENCES personas(id)
            )
        """)

        # Messages table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                metadata_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                turn_number INTEGER,
                FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
            )
        """)

        # Indexes for performance
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_messages_conversation
            ON messages(conversation_id)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_messages_created
            ON messages(created_at)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_conversations_persona
            ON conversations(persona_id)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_conversations_updated
            ON conversations(updated_at DESC)
        """)

    def execute(self, query: str, parameters: tuple = ()) -> sqlite3.Cursor:
        """
        Execute a SQL query

        Args:
            query: SQL query string
            parameters: Query parameters

        Returns:
            Cursor with results

        Raises:
            DatabaseError: If query fails
        """
        if not self.connection:
            raise DatabaseError("Database not connected")

        try:
            cursor = self.connection.cursor()
            cursor.execute(query, parameters)
            return cursor
        except sqlite3.Error as e:
            raise DatabaseError(f"Query failed: {e}") from e

    def execute_many(self, query: str, parameters_list: list) -> None:
        """
        Execute a query multiple times with different parameters

        Args:
            query: SQL query string
            parameters_list: List of parameter tuples

        Raises:
            DatabaseError: If query fails
        """
        if not self.connection:
            raise DatabaseError("Database not connected")

        try:
            cursor = self.connection.cursor()
            cursor.executemany(query, parameters_list)
        except sqlite3.Error as e:
            raise DatabaseError(f"Batch query failed: {e}") from e

    def commit(self) -> None:
        """Commit current transaction"""
        if self.connection:
            self.connection.commit()

    def rollback(self) -> None:
        """Rollback current transaction"""
        if self.connection:
            self.connection.rollback()

    def get_version(self) -> int:
        """
        Get current schema version

        Returns:
            Schema version number
        """
        cursor = self.execute("SELECT MAX(version) FROM schema_version")
        result = cursor.fetchone()
        return result[0] if result[0] is not None else 0

    def vacuum(self) -> None:
        """Optimize database (reclaim space, defragment)"""
        if self.connection:
            self.connection.execute("VACUUM")

    def get_stats(self) -> dict:
        """
        Get database statistics

        Returns:
            Dict with counts of conversations, messages, etc.
        """
        stats = {}

        # Count conversations
        cursor = self.execute("SELECT COUNT(*) FROM conversations WHERE archived = 0")
        stats['conversations'] = cursor.fetchone()[0]

        # Count archived
        cursor = self.execute("SELECT COUNT(*) FROM conversations WHERE archived = 1")
        stats['archived_conversations'] = cursor.fetchone()[0]

        # Count messages
        cursor = self.execute("SELECT COUNT(*) FROM messages")
        stats['messages'] = cursor.fetchone()[0]

        # Database size
        stats['size_bytes'] = (
            self.db_path.stat().st_size
            if self.db_path is not None and self.db_path.exists() else 0
        )
        stats['size_mb'] = stats['size_bytes'] / (1024 * 1024)

        return stats

    def __enter__(self):
        """Context manager entry"""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        if exc_type is not None:
            self.rollback()
        else:
            self.commit()
        self.close()

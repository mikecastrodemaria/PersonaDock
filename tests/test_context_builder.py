"""Tests for context builder"""

import pytest
from src.conversation.context_builder import ContextBuilder
from src.persona.models import Persona, LoreEntry


class TestContextBuilder:
    """Test suite for ContextBuilder"""

    @pytest.fixture
    def sample_persona(self):
        """Create a sample persona for testing"""
        return Persona(
            id="test_001",
            name="Test Character",
            system_prompt="You are a test character. Be helpful and friendly.",
            authors_note="Keep responses concise.",
            scenario="You are in a test environment.",
            temperature=0.9
        )

    def test_build_messages_basic(self, sample_persona):
        """Test basic message building"""
        messages = ContextBuilder.build_messages(
            persona=sample_persona,
            conversation_history=[],
            user_message="Hello"
        )

        # Should have: system prompt + author's note + scenario + user message
        assert len(messages) == 4
        assert messages[0]["role"] == "system"
        assert "test character" in messages[0]["content"]
        assert messages[-1]["role"] == "user"
        assert messages[-1]["content"] == "Hello"

    def test_build_messages_with_history(self, sample_persona):
        """Test message building with conversation history"""
        history = [
            {"role": "user", "content": "First message"},
            {"role": "assistant", "content": "First response"}
        ]

        messages = ContextBuilder.build_messages(
            persona=sample_persona,
            conversation_history=history,
            user_message="Second message"
        )

        # Should include history
        user_messages = [m for m in messages if m["role"] == "user"]
        assert len(user_messages) == 2
        assert user_messages[0]["content"] == "First message"
        assert user_messages[1]["content"] == "Second message"

    def test_build_messages_scenario_only_first_turn(self, sample_persona):
        """Test that scenario is only included on first message"""
        # First turn
        messages_first = ContextBuilder.build_messages(
            persona=sample_persona,
            conversation_history=[],
            user_message="First"
        )

        scenario_count_first = sum(
            1 for m in messages_first
            if m["role"] == "system" and "[Scenario]" in m["content"]
        )
        assert scenario_count_first == 1

        # Second turn (with history)
        history = [
            {"role": "user", "content": "First"},
            {"role": "assistant", "content": "Response"}
        ]
        messages_second = ContextBuilder.build_messages(
            persona=sample_persona,
            conversation_history=history,
            user_message="Second"
        )

        scenario_count_second = sum(
            1 for m in messages_second
            if m["role"] == "system" and "[Scenario]" in m["content"]
        )
        assert scenario_count_second == 0

    def test_build_messages_no_system_prompt(self):
        """Test building messages when persona has no system prompt"""
        persona = Persona(
            id="test",
            name="Test",
            system_prompt="",  # Empty
            temperature=0.9
        )

        messages = ContextBuilder.build_messages(
            persona=persona,
            conversation_history=[],
            user_message="Hello"
        )

        # Should only have user message (no system prompt)
        assert len(messages) == 1
        assert messages[0]["role"] == "user"

    def test_build_messages_max_history(self, sample_persona):
        """Test that history is truncated to max_history"""
        # Create 30 messages of history
        history = []
        for i in range(30):
            history.append({"role": "user", "content": f"Message {i}"})
            history.append({"role": "assistant", "content": f"Response {i}"})

        messages = ContextBuilder.build_messages(
            persona=sample_persona,
            conversation_history=history,
            user_message="Final message",
            max_history=10  # Only last 10
        )

        # Count user/assistant messages (excluding system)
        conversation_messages = [m for m in messages if m["role"] in ["user", "assistant"]]

        # Should have 10 history + 1 new user message = 11 total
        assert len(conversation_messages) == 11

    def test_estimate_token_count(self):
        """Test token estimation"""
        messages = [
            {"role": "system", "content": "This is a test."},  # ~15 chars = ~4 tokens
            {"role": "user", "content": "Hello"}  # ~5 chars = ~1 token
        ]

        tokens = ContextBuilder.estimate_token_count(messages)

        # ~20 chars / 4 = 5 tokens (rough estimate)
        assert tokens >= 4
        assert tokens <= 10

    def test_truncate_history_keeps_system(self):
        """Test that truncation keeps system messages"""
        messages = [
            {"role": "system", "content": "System message 1"},
            {"role": "system", "content": "System message 2"},
            {"role": "user", "content": "User 1"},
            {"role": "assistant", "content": "Assistant 1"},
            {"role": "user", "content": "User 2"},
            {"role": "assistant", "content": "Assistant 2"}
        ]

        truncated = ContextBuilder.truncate_history(messages, max_tokens=10)

        # System messages should be kept
        system_messages = [m for m in truncated if m["role"] == "system"]
        assert len(system_messages) == 2

    def test_truncate_history_removes_oldest_first(self):
        """Test that truncation removes oldest messages first"""
        messages = [
            {"role": "system", "content": "System"},
            {"role": "user", "content": "Old message"},
            {"role": "assistant", "content": "Old response"},
            {"role": "user", "content": "New message"},
            {"role": "assistant", "content": "New response"}
        ]

        # Very small budget to force truncation
        truncated = ContextBuilder.truncate_history(messages, max_tokens=20)

        # Should keep system + newest messages
        assert truncated[0]["role"] == "system"

        # Should have newer messages, not old ones
        user_contents = [m["content"] for m in truncated if m["role"] == "user"]
        if user_contents:  # If any user messages fit
            assert "New message" in user_contents

    def test_build_messages_with_lore_placeholder(self, sample_persona):
        """Test build_messages_with_lore (Milestone 4 placeholder)"""
        messages, injected_lore = ContextBuilder.build_messages_with_lore(
            persona=sample_persona,
            conversation_history=[],
            user_message="Test"
        )

        # For Milestone 2, should return empty lore
        assert isinstance(messages, list)
        assert isinstance(injected_lore, list)
        assert len(injected_lore) == 0  # No lore injection yet

    def test_build_messages_strips_whitespace(self, sample_persona):
        """Test that whitespace is stripped from prompts"""
        persona = Persona(
            id="test",
            name="Test",
            system_prompt="  \n  Test prompt  \n\n  ",
            temperature=0.9
        )

        messages = ContextBuilder.build_messages(
            persona=persona,
            conversation_history=[],
            user_message="Hello"
        )

        system_msg = messages[0]
        assert system_msg["content"] == "Test prompt"
        assert not system_msg["content"].startswith(" ")
        assert not system_msg["content"].endswith(" ")

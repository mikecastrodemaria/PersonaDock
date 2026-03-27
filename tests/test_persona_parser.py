"""Tests for persona parser"""

import pytest
from pathlib import Path
import tempfile
import frontmatter
from src.persona.parser import PersonaParser
from src.persona.models import Persona, LoreEntry
from src.core.exceptions import PersonaValidationError


class TestPersonaParser:
    """Test suite for PersonaParser"""

    @pytest.fixture
    def sample_persona_md(self, tmp_path):
        """Create a sample persona markdown file"""
        content = """---
id: test_persona_001
name: Test Character
type: roleplay
temperature: 0.9
top_p: 0.95
created_at: 2024-02-12T10:00:00Z
version: 1.0
avatar:
  default: null
  moods: {}
---

# Identity

**Name:** Test Character
**Age:** 25

## Background

A test character for unit testing.

---

# System Prompt

You are Test Character, a helpful test persona.

**Rules:**
- Be helpful
- Stay in character

---

# Lorebook

## Entry: Test Location
**Keywords:** location, place, test
**Priority:** 5
**Content:**
This is a test location used for testing.

## Entry: Test Item
**Keywords:** item, object, test
**Priority:** 3
**Content:**
A test item description.

---

# Author's Note

Keep responses concise for testing.

---

# Scenario

Welcome to the test scenario!
"""
        file_path = tmp_path / "test_persona.md"
        file_path.write_text(content, encoding='utf-8')
        return file_path

    def test_parse_file_success(self, sample_persona_md):
        """Test successful persona file parsing"""
        persona = PersonaParser.parse_file(sample_persona_md)

        assert persona.id == "test_persona_001"
        assert persona.name == "Test Character"
        assert persona.type == "roleplay"
        assert persona.temperature == 0.9
        assert persona.top_p == 0.95

        # Check sections
        assert "Test Character" in persona.identity
        assert "helpful test persona" in persona.system_prompt
        assert len(persona.lorebook) == 2
        assert "concise" in persona.authors_note
        assert "Welcome" in persona.scenario

    def test_parse_file_not_found(self, tmp_path):
        """Test parsing non-existent file"""
        fake_path = tmp_path / "nonexistent.md"

        with pytest.raises(FileNotFoundError):
            PersonaParser.parse_file(fake_path)

    def test_parse_sections(self):
        """Test Markdown section parsing"""
        content = """
# Section One

Content for section one.
More content.

# Section Two

Content for section two.

## Subsection

This is a subsection.
"""
        sections = PersonaParser._parse_sections(content)

        assert "Section One" in sections
        assert "Section Two" in sections
        assert "Content for section one" in sections["Section One"]
        assert "## Subsection" in sections["Section Two"]

    def test_parse_lorebook_multiple_entries(self):
        """Test lorebook parsing with multiple entries"""
        lorebook_text = """
## Entry: First Entry
**Keywords:** one, first, test
**Priority:** 5
**Content:**
First entry content.

## Entry: Second Entry
**Keywords:** two, second
**Priority:** 3
**Content:**
Second entry content.
Multiple lines.
"""
        entries = PersonaParser._parse_lorebook(lorebook_text)

        assert len(entries) == 2
        assert entries[0].title == "First Entry"
        assert entries[0].priority == 5
        assert "one" in entries[0].keywords
        assert entries[1].title == "Second Entry"
        assert entries[1].priority == 3

    def test_parse_lorebook_empty(self):
        """Test lorebook parsing with empty content"""
        entries = PersonaParser._parse_lorebook("")
        assert len(entries) == 0

    def test_parse_lorebook_invalid_format(self):
        """Test lorebook with invalid entry (should skip)"""
        lorebook_text = """
## Entry: Invalid Entry
**Keywords:**
**Priority:** 5
**Content:**
This entry has no keywords.
"""
        # Should not raise, but log warning
        entries = PersonaParser._parse_lorebook(lorebook_text)
        # Invalid entry should be skipped
        assert len(entries) == 0

    def test_save_file(self, tmp_path):
        """Test saving persona to file"""
        persona = Persona(
            id="test_save",
            name="Test Save",
            type="assistant",
            system_prompt="Test prompt",
            identity="Test identity",
            temperature=0.8,
            lorebook=[
                LoreEntry(
                    title="Test Entry",
                    keywords=["test", "save"],
                    priority=5,
                    content="Test content"
                )
            ]
        )

        save_path = tmp_path / "saved_persona.md"
        PersonaParser.save_file(persona, save_path)

        # Verify file exists
        assert save_path.exists()

        # Parse it back
        loaded = PersonaParser.parse_file(save_path)

        assert loaded.id == persona.id
        assert loaded.name == persona.name
        assert loaded.system_prompt == persona.system_prompt
        assert len(loaded.lorebook) == 1
        assert loaded.lorebook[0].title == "Test Entry"

    def test_round_trip(self, sample_persona_md):
        """Test parse -> save -> parse cycle"""
        # Parse original
        original = PersonaParser.parse_file(sample_persona_md)

        # Save to new file
        tmp_path = sample_persona_md.parent / "roundtrip.md"
        PersonaParser.save_file(original, tmp_path)

        # Parse again
        reloaded = PersonaParser.parse_file(tmp_path)

        # Compare key fields
        assert reloaded.id == original.id
        assert reloaded.name == original.name
        assert reloaded.system_prompt == original.system_prompt
        assert len(reloaded.lorebook) == len(original.lorebook)

    def test_parse_minimal_persona(self, tmp_path):
        """Test parsing persona with minimal required fields"""
        content = """---
id: minimal
name: Minimal Persona
---

# System Prompt

Just a system prompt.
"""
        file_path = tmp_path / "minimal.md"
        file_path.write_text(content, encoding='utf-8')

        persona = PersonaParser.parse_file(file_path)

        assert persona.id == "minimal"
        assert persona.name == "Minimal Persona"
        assert persona.system_prompt == "Just a system prompt."
        assert len(persona.lorebook) == 0

    def test_parse_persona_with_mood_detection(self, tmp_path):
        """Test parsing persona with mood detection config"""
        content = """---
id: mood_test
name: Mood Test
mood_detection:
  enabled: true
  sensitivity: 0.8
  update_frequency: 100
---

# System Prompt

Test prompt.
"""
        file_path = tmp_path / "mood_test.md"
        file_path.write_text(content, encoding='utf-8')

        persona = PersonaParser.parse_file(file_path)

        assert persona.mood_detection['enabled'] is True
        assert persona.mood_detection['sensitivity'] == 0.8
        assert persona.mood_detection['update_frequency'] == 100

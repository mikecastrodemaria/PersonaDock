"""Tests for lorebook keyword matching"""

import pytest
from src.persona.models import LoreEntry
from src.lorebook.matcher import LoreBookMatcher


@pytest.fixture
def sample_lore_entries():
    """Create sample lorebook entries for testing"""
    return [
        LoreEntry(
            title="Waterdeep",
            keywords=["waterdeep", "city", "lords"],
            priority=5,
            content="Waterdeep is a bustling port city ruled by masked Lords. The City Watch patrols openly."
        ),
        LoreEntry(
            title="Shadow Dancer",
            keywords=["shadow", "dancer", "powers"],
            priority=4,
            content="Shadow Dancers blend arcane magic with stealth, able to manipulate darkness itself."
        ),
        LoreEntry(
            title="Weapons",
            keywords=["daggers", "whisper", "echo"],
            priority=3,
            content="Twin daggers named Whisper and Echo, forged from Shadowfell steel."
        ),
        LoreEntry(
            title="Low Priority Entry",
            keywords=["test", "low"],
            priority=1,
            content="This is a low priority entry that should appear last."
        ),
        LoreEntry(
            title="Disabled Entry",
            keywords=["disabled", "ignored"],
            priority=5,
            content="This entry is disabled and should never match.",
            enabled=False
        )
    ]


def test_match_single_keyword(sample_lore_entries):
    """Test matching a single keyword"""
    matched = LoreBookMatcher.get_relevant_entries(
        lore_entries=sample_lore_entries,
        user_message="Tell me about Waterdeep"
    )

    assert len(matched) == 1
    assert matched[0].title == "Waterdeep"


def test_match_multiple_keywords(sample_lore_entries):
    """Test matching multiple keywords"""
    matched = LoreBookMatcher.get_relevant_entries(
        lore_entries=sample_lore_entries,
        user_message="Tell me about Waterdeep and shadow dancer powers"
    )

    assert len(matched) == 2
    assert matched[0].title == "Waterdeep"  # Priority 5 first
    assert matched[1].title == "Shadow Dancer"  # Priority 4 second


def test_case_insensitive_matching(sample_lore_entries):
    """Test that keyword matching is case-insensitive"""
    matched = LoreBookMatcher.get_relevant_entries(
        lore_entries=sample_lore_entries,
        user_message="WATERDEEP is great"
    )

    assert len(matched) == 1
    assert matched[0].title == "Waterdeep"


def test_priority_sorting(sample_lore_entries):
    """Test that matched entries are sorted by priority descending"""
    matched = LoreBookMatcher.get_relevant_entries(
        lore_entries=sample_lore_entries,
        user_message="test waterdeep shadow daggers low",  # Triggers all enabled entries
        max_entries=10  # Allow all to match
    )

    # Should be ordered by priority: 5, 4, 3, 1
    assert matched[0].priority == 5  # Waterdeep
    assert matched[1].priority == 4  # Shadow Dancer
    assert matched[2].priority == 3  # Weapons
    assert matched[3].priority == 1  # Low Priority


def test_token_budget_limit(sample_lore_entries):
    """Test that token budget is enforced"""
    # Create entry with large content
    large_entry = LoreEntry(
        title="Large Entry",
        keywords=["large"],
        priority=2,
        content="A" * 2000  # ~500 tokens
    )

    entries = [large_entry] + sample_lore_entries

    # Should only match one entry due to token budget
    matched = LoreBookMatcher.get_relevant_entries(
        lore_entries=entries,
        user_message="large waterdeep shadow",  # Triggers 3 entries
        max_tokens=500  # Only large_entry will fit
    )

    assert len(matched) <= 2  # Large entry + maybe one small one, or just Waterdeep (higher priority)


def test_max_entries_limit(sample_lore_entries):
    """Test that max_entries limit is respected"""
    matched = LoreBookMatcher.get_relevant_entries(
        lore_entries=sample_lore_entries,
        user_message="waterdeep shadow daggers test",  # Triggers 4 entries
        max_entries=2
    )

    assert len(matched) == 2
    # Should be top 2 by priority
    assert matched[0].priority == 5
    assert matched[1].priority == 4


def test_no_matches(sample_lore_entries):
    """Test with no keyword matches"""
    matched = LoreBookMatcher.get_relevant_entries(
        lore_entries=sample_lore_entries,
        user_message="random unrelated message"
    )

    assert len(matched) == 0


def test_disabled_entries_ignored(sample_lore_entries):
    """Test that disabled entries are not matched"""
    matched = LoreBookMatcher.get_relevant_entries(
        lore_entries=sample_lore_entries,
        user_message="disabled ignored",  # Should trigger disabled entry
        max_entries=10
    )

    assert len(matched) == 0  # Disabled entry should not match


def test_last_assistant_message_context(sample_lore_entries):
    """Test matching against assistant message context"""
    matched = LoreBookMatcher.get_relevant_entries(
        lore_entries=sample_lore_entries,
        user_message="What else?",  # No keywords
        last_assistant_message="I was trained in shadow dancer techniques"  # Has keyword
    )

    assert len(matched) == 1
    assert matched[0].title == "Shadow Dancer"


def test_empty_lore_entries():
    """Test with empty lorebook"""
    matched = LoreBookMatcher.get_relevant_entries(
        lore_entries=[],
        user_message="test message"
    )

    assert len(matched) == 0


def test_estimate_entry_tokens():
    """Test token estimation for entries"""
    entry = LoreEntry(
        title="Test",
        keywords=["test"],
        priority=3,
        content="A" * 400  # Should be ~100 tokens
    )

    tokens = LoreBookMatcher.estimate_entry_tokens(entry)
    assert tokens == 100


def test_multiple_keyword_variants(sample_lore_entries):
    """Test that any keyword in list triggers match"""
    # "city" is keyword for Waterdeep
    matched = LoreBookMatcher.get_relevant_entries(
        lore_entries=sample_lore_entries,
        user_message="Tell me about the city"
    )

    assert len(matched) == 1
    assert matched[0].title == "Waterdeep"

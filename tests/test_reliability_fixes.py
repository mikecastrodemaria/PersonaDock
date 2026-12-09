"""Tests for the reliability fixes: whole-word matching, num_ctx, wrapper language."""

from mood_detector import detect_mood
from lorebook.matcher import LoreBookMatcher
from persona.models import Persona, LoreEntry
from conversation.context_builder import (
    ContextBuilder,
    build_behavior_wrapper,
    compute_num_ctx,
)
from utils.text_match import contains_keyword, count_keyword


def _entry(title, keywords, content="x" * 40, priority=5):
    return LoreEntry(title=title, keywords=keywords, content=content, priority=priority)


class TestTextMatch:
    def test_no_match_inside_other_word(self):
        assert not contains_keyword("garde", "elle regarde son téléphone")
        assert not contains_keyword("las", "c'est classique, hélas")
        assert not contains_keyword("précis", "précisément")

    def test_plural_and_feminine_endings(self):
        assert contains_keyword("larme", "des larmes coulent")
        assert contains_keyword("studio", "Mes studios")
        assert contains_keyword("fatigué", "elle est fatiguée")

    def test_stem_keyword(self):
        assert contains_keyword("innov*", "une innovation")
        assert not contains_keyword("innov*", "rénovation")

    def test_multi_word_and_apostrophe(self):
        assert contains_keyword("chez moi", "viens chez  moi ce soir")
        assert contains_keyword("clin d'œil", "avec un clin d'œil")
        assert count_keyword("calme", "Calme, très calme.") == 2


class TestMoodDetection:
    def test_former_false_positives(self):
        assert detect_mood('*Elle regarde son téléphone.* "D\'accord, c\'est classique."') is None
        assert detect_mood('"Hélas, pas le temps."') is None

    def test_real_moods_still_detected(self):
        assert detect_mood("*Elle fronce les sourcils, agacée.*") == "irrite"
        assert detect_mood("*Un sourire en coin, taquine.*") == "taquin"

    def test_respects_available_moods(self):
        assert detect_mood("*agacée*", available_moods=["calme"]) is None


class TestLorebookMatcher:
    def test_whole_word_only(self):
        entries = [_entry("Achat", ["achat"])]
        assert LoreBookMatcher.get_relevant_entries(entries, "un rachat de crédit") == []
        assert len(LoreBookMatcher.get_relevant_entries(entries, "mes achats récents")) == 1

    def test_oversized_entry_does_not_block_smaller_ones(self):
        entries = [
            _entry("Big", ["studio"], content="x" * 4000, priority=9),
            _entry("Small", ["studio"], content="x" * 40, priority=1),
        ]
        selected = LoreBookMatcher.get_relevant_entries(entries, "mon studio", max_tokens=500)
        assert [e.title for e in selected] == ["Small"]


class TestContextWindow:
    def test_num_ctx_covers_budget_and_response(self):
        assert compute_num_ctx(3000, 600) >= 3000 + 600
        assert compute_num_ctx(12288, 1024) >= 12288 + 1024
        assert compute_num_ctx(1024, 128) == 4096  # floor
        assert compute_num_ctx(3000, 600) % 1024 == 0


class TestBehaviorWrapper:
    def test_french_default_keeps_concision(self):
        w = build_behavior_wrapper("fr", None)
        assert "PERSONNAGE" in w and "1 à 3 phrases" in w

    def test_english_wrapper(self):
        w = build_behavior_wrapper("en", 256)
        assert "CHARACTER" in w and "1 to 3 sentences" in w and "PERSONNAGE" not in w

    def test_long_persona_has_no_generic_concision(self):
        w = build_behavior_wrapper("fr", 1024)
        assert "1 à 3 phrases" not in w

    def test_user_language_override_drives_wrapper(self):
        persona = Persona(id="t", name="T", system_prompt="You are T.", language="fr")
        msgs, _ = ContextBuilder.build_messages_with_lore(
            persona, [], "Hi", user_language_preference="en"
        )
        assert "--- CHARACTER ---" in msgs[0]["content"]

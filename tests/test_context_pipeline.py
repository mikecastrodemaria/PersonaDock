"""Tests for turn-context assembly: scenario persistence and budget overflow."""

from conversation.context_builder import ContextBuilder
from conversation.context_pipeline import prepare_turn_context
from persona.models import Persona

EMPTY_MEM = {"summary": "", "summarized_count": 0, "updated_at": None}


def _persona(**kw):
    return Persona(id="p", name="Camille", system_prompt="Tu es Camille.",
                   scenario="Un mardi matin dans un café du 11ème.", **kw)


def _history(n, reply_chars):
    return [
        {"role": "user" if i % 2 == 0 else "assistant",
         "content": f"[m{i}] " + ("blabla " * 400)[: (120 if i % 2 == 0 else reply_chars)]}
        for i in range(n)
    ]


def test_scenario_stays_after_first_turn():
    first, _ = ContextBuilder.build_messages_with_lore(_persona(), [], "Bonjour", True)
    later, _ = ContextBuilder.build_messages_with_lore(
        _persona(), _history(2, 50), "Ça va ?", False)
    assert "café du 11ème" in first[0]["content"] and "déjà jouée" not in first[0]["content"]
    assert "café du 11ème" in later[0]["content"] and "déjà jouée" in later[0]["content"]
    en, _ = ContextBuilder.build_messages_with_lore(
        _persona(language="en"), _history(2, 50), "Hi", False)
    assert "already played out" in en[0]["content"]


def _covered(messages, memory, history):
    """Every history message is sent verbatim or counted in the summary."""
    sent = [m["content"] for m in messages if m["role"] != "system"][:-1]
    return memory["summarized_count"] + len(sent) == len(history) and \
        sent == [m["content"] for m in history[memory["summarized_count"]:]]


def test_no_overflow_leaves_memory_untouched():
    hist = _history(8, 200)
    msgs, _, mem, changed = prepare_turn_context(
        _persona(), hist, "Suite ?", dict(EMPTY_MEM), max_context_tokens=3000, recent_keep=12)
    assert not changed and mem["summarized_count"] == 0 and _covered(msgs, mem, hist)


def test_overflow_is_folded_into_summary_not_dropped():
    hist = _history(12, 2400)  # ~7.5k tokens of history for a 3k budget
    msgs, _, mem, changed = prepare_turn_context(
        _persona(), hist, "Suite ?", dict(EMPTY_MEM), max_context_tokens=3000, recent_keep=12)
    assert changed and mem["summarized_count"] > 0 and mem["summary"]
    assert _covered(msgs, mem, hist)
    assert "[m0]" in mem["summary"]                       # oldest message is in memory
    assert any("MÉMOIRE" in m["content"] for m in msgs if m["role"] == "system")
    assert ContextBuilder.estimate_token_count(msgs) <= 3000 + 300


def test_regular_compression_still_runs():
    hist = _history(20, 100)
    msgs, _, mem, changed = prepare_turn_context(
        _persona(), hist, "Suite ?", dict(EMPTY_MEM), max_context_tokens=6000, recent_keep=12)
    assert changed and mem["summarized_count"] == 8 and _covered(msgs, mem, hist)


def test_compression_disabled_keeps_plain_truncation():
    hist = _history(12, 2400)
    msgs, _, mem, changed = prepare_turn_context(
        _persona(), hist, "Suite ?", dict(EMPTY_MEM), max_context_tokens=3000,
        recent_keep=12, compression_enabled=False)
    assert not changed and mem["summarized_count"] == 0

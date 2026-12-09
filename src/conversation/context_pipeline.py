"""Assemble the context of one chat turn: memory compression + prompt building.

Guarantee: every past message reaches the model either verbatim (recent
window) or through the rolling summary. When the token budget cannot hold the
whole recent window, the overflow is folded into the summary instead of being
silently dropped.
"""

from typing import Dict, List, Optional, Tuple

from core.logger import get_logger
from conversation.context_builder import ContextBuilder
from conversation.memory_manager import compress_history, select_recent_window
from persona.models import Persona

_log = get_logger(__name__)

MAX_OVERFLOW_PASSES = 2  # the summary grows when it absorbs overflow; re-check once


def prepare_turn_context(
    persona: Persona,
    history: List[Dict],
    user_message: str,
    memory_state: Dict,
    *,
    max_context_tokens: int,
    recent_keep: int,
    compression_enabled: bool = True,
    user_language: str = "auto",
    ollama_client=None,
    model_name: Optional[str] = None,
    user_label: str = "Utilisateur",
) -> Tuple[List[Dict], List[Dict], Dict, bool]:
    """Build the messages for Ollama for this turn.

    Args:
        history: Messages before the current user message.
        memory_state: Current ``_memory`` state of the conversation.
        recent_keep: Number of recent messages kept verbatim (not exchanges).
        ollama_client / model_name: Used for LLM summaries; None = extractive fallback.

    Returns:
        ``(messages, injected_lore, memory_state, memory_changed)`` — persist
        ``memory_state`` when ``memory_changed`` is True.
    """
    is_first = len(history) == 0
    changed = False

    def _compress(keep: int, force: bool) -> bool:
        nonlocal memory_state
        new_state, did = compress_history(
            history,
            memory_state,
            recent_keep=keep,
            ollama_client=ollama_client,
            model_name=model_name,
            user_label=user_label,
            persona_label=persona.name,
            force=force,
        )
        if did:
            memory_state = new_state
        return did

    def _build():
        recent = (
            select_recent_window(history, memory_state["summarized_count"], recent_keep)
            if compression_enabled
            else history
        )
        messages, lore = ContextBuilder.build_messages_with_lore(
            persona=persona,
            conversation_history=recent,
            user_message=user_message,
            is_first_message=is_first,
            max_history_tokens=max_context_tokens,
            user_language_preference=user_lang,
            conversation_summary=memory_state["summary"] if compression_enabled else None,
        )
        # Non-system messages actually sent, minus the current user message
        sent = sum(1 for m in messages if m["role"] != "system") - 1
        wanted = sum(1 for m in recent if m.get("role") in ("user", "assistant"))
        return messages, lore, sent, wanted

    user_lang = user_language

    # Regular rolling compression (messages aged past the verbatim window)
    if compression_enabled and len(history) > recent_keep:
        changed |= _compress(recent_keep, force=False)

    messages, lore, sent, wanted = _build()

    # Budget overflow: fold what would be cut into the summary, then rebuild
    passes = 0
    while compression_enabled and sent < wanted and passes < MAX_OVERFLOW_PASSES:
        passes += 1
        keep = max(2, sent - (sent % 2))  # keep whole exchanges
        if not _compress(keep, force=True):
            break
        changed = True
        _log.info(
            f"Context budget overflow: {wanted - sent} recent message(s) folded into memory "
            f"(verbatim window now {keep})"
        )
        messages, lore, sent, wanted = _build()

    return messages, lore, memory_state, changed

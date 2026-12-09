"""Context builder for constructing prompts with persona data"""

import re
from typing import List, Dict, Tuple
from persona.models import Persona


_BOLD_LABEL_RE = re.compile(r"\*\*([^*\n]+?)\*\*\s*:?\s*", re.MULTILINE)
_HEADER_RE = re.compile(r"^#{1,6}\s+.*$", re.MULTILINE)
_BULLET_RE = re.compile(r"^\s*[-*]\s+", re.MULTILINE)

_BEHAVIOR_WRAPPER = (
    "Tu vas jouer le personnage décrit ci-dessous. "
    "Réponds UNIQUEMENT comme ce personnage.\n\n"
    "AUTORISÉ : tes répliques (dialogue), tes actions et gestes brefs entre "
    "*astérisques* (ex: *elle sourit*, *il pose son téléphone*), tes pensées "
    "rapides en *italique*.\n\n"
    "INTERDIT : préfixer tes réponses par des labels comme \"Style narratif :\", "
    "\"Voix du personnage :\", \"Concision :\", \"[Note]\", \"[Author's Note]\", "
    "ou tout autre titre de section. INTERDIT : commenter la scène en tant que "
    "narrateur extérieur (ex: \"Ainsi se poursuit la conversation...\"). "
    "INTERDIT : mentionner que tu es une IA ou un assistant.\n\n"
    "Reste concis : 1 à 3 phrases max sauf demande explicite.\n\n"
    "--- PERSONNAGE ---\n"
)


def _clean_persona_text(text: str) -> str:
    """Strip markdown labels/headers that small models echo as templates.

    Removes ``**Label :**`` patterns (converts to plain text), ``#`` headers,
    and bullet-list markers — keeps the underlying content intact.
    """
    if not text:
        return text
    text = _HEADER_RE.sub("", text)
    text = _BOLD_LABEL_RE.sub(r"\1. ", text)
    text = _BULLET_RE.sub("", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


class ContextBuilder:
    """Build context for Ollama chat requests with persona injection"""

    @staticmethod
    def build_language_instruction(persona_language: str, user_preference: str = 'auto') -> str:
        """
        Build language instruction based on persona and user preference

        Args:
            persona_language: Persona's default language ('en', 'fr', 'bilingual', 'auto')
            user_preference: User's language preference ('auto', 'en', 'fr', 'bilingual')

        Returns:
            Language instruction string (empty if auto-detect)
        """
        # User preference overrides persona language
        active_lang = user_preference if user_preference != 'auto' else persona_language

        instructions = {
            'en': "\n[LANGUAGE: Always respond in English only.]",
            'fr': "\n[LANGUE: Répondez toujours en français uniquement.]",
            'bilingual': "\n[LANGUAGE: You are bilingual (English/French). Respond in the user's language naturally.]"
        }

        return instructions.get(active_lang, "")

    @staticmethod
    def build_messages(
        persona: Persona,
        conversation_history: List[Dict[str, str]],
        user_message: str,
        max_history: int = 20
    ) -> List[Dict[str, str]]:
        """
        Build messages list for Ollama chat API

        Order of injection:
        1. System prompt (persona)
        2. Author's note (if present)
        3. Scenario (if present and first message)
        4. Recent conversation history
        5. User message

        Args:
            persona: The active persona
            conversation_history: Previous messages in conversation
            user_message: Current user message
            max_history: Maximum history messages to include

        Returns:
            List of message dicts for Ollama API

        Example:
            >>> messages = ContextBuilder.build_messages(
            ...     persona=aria,
            ...     conversation_history=[],
            ...     user_message="Hello"
            ... )
            >>> # Returns: [
            ...     {"role": "system", "content": "You are Aria..."},
            ...     {"role": "user", "content": "Hello"}
            ... ]
        """
        messages = []

        # 1. System prompt (always first)
        if persona.system_prompt and persona.system_prompt.strip():
            messages.append({
                "role": "system",
                "content": persona.system_prompt.strip()
            })

        # 2. Author's note (as system message)
        if persona.authors_note and persona.authors_note.strip():
            messages.append({
                "role": "system",
                "content": f"[Author's Note: {persona.authors_note.strip()}]"
            })

        # 3. Scenario (only if first message of conversation)
        if persona.scenario and persona.scenario.strip():
            # Check if this is the first user message
            if len(conversation_history) == 0:
                messages.append({
                    "role": "system",
                    "content": f"[Scenario]\n{persona.scenario.strip()}"
                })

        # 4. Recent conversation history
        # Take last N messages (user and assistant only, skip system messages and UI metadata)
        recent_history = [
            {"role": msg["role"], "content": msg.get("content", "")}
            for msg in conversation_history
            if msg.get("role") in ["user", "assistant"]
        ][-max_history:]

        messages.extend(recent_history)

        # 5. Current user message
        messages.append({
            "role": "user",
            "content": user_message
        })

        return messages

    @staticmethod
    def build_messages_with_lore(
        persona: Persona,
        conversation_history: List[Dict[str, str]],
        user_message: str,
        is_first_message: bool = False,
        max_history_tokens: int = 8000,
        user_language_preference: str = 'auto',
        conversation_summary: str | None = None,
    ) -> Tuple[List[Dict[str, str]], List[Dict]]:
        """
        Build messages WITH lorebook injection (Milestone 4)

        Matches relevant lorebook entries and injects them into the context.

        Args:
            persona: The active persona
            conversation_history: Previous messages
            user_message: Current user message
            is_first_message: Whether this is the first message (for scenario injection)
            max_history_tokens: Maximum tokens for conversation history
            user_language_preference: User's language preference ('auto', 'en', 'fr', 'bilingual')

        Returns:
            Tuple of (messages, injected_lore_debug)
        """
        from lorebook.matcher import LoreBookMatcher

        # 1. Match relevant lore entries
        last_assistant_msg = None
        if conversation_history:
            # Find the last assistant message for context
            for msg in reversed(conversation_history):
                if msg.get('role') == 'assistant':
                    last_assistant_msg = msg.get('content')
                    break

        matched_lore = LoreBookMatcher.get_relevant_entries(
            lore_entries=persona.get_enabled_lore_entries(),
            user_message=user_message,
            last_assistant_message=last_assistant_msg,
            max_tokens=500,
            max_entries=5
        )

        # 2. Build messages in proper order
        # Merge system_prompt + author's note + scenario into ONE system message
        # without bracketed labels — small/medium models echo bracketed headers
        # back as if they were templates.
        messages = []

        system_parts = []

        if persona.system_prompt and persona.system_prompt.strip():
            system_parts.append(_clean_persona_text(persona.system_prompt))

        if persona.authors_note and persona.authors_note.strip():
            system_parts.append(_clean_persona_text(persona.authors_note))

        if is_first_message and persona.scenario and persona.scenario.strip():
            system_parts.append(_clean_persona_text(persona.scenario))

        if system_parts:
            system_content = _BEHAVIOR_WRAPPER + "\n\n".join(system_parts)

            lang_instruction = ContextBuilder.build_language_instruction(
                persona.language,
                user_language_preference
            )
            if lang_instruction:
                system_content += lang_instruction

            messages.append({
                "role": "system",
                "content": system_content
            })

        # Lorebook stays a separate system message — its content is dynamic
        # (matched per turn) and labelled context the model should treat as
        # reference material, not character voice.
        if matched_lore:
            lore_content = "[CONTEXT - The following information may be relevant]\n\n"
            for entry in matched_lore:
                lore_content += f"## {entry.title}\n{entry.content}\n\n"

            messages.append({
                "role": "system",
                "content": lore_content.strip()
            })

        # Compressed long-term memory of earlier turns (when available)
        if conversation_summary and conversation_summary.strip():
            messages.append({
                "role": "system",
                "content": (
                    "[MÉMOIRE DES ÉCHANGES PRÉCÉDENTS - Résumé factuel à garder en tête]\n"
                    f"{conversation_summary.strip()}"
                ),
            })

        # Compute remaining token budget for recent history after system/lore/summary
        fixed_tokens = ContextBuilder.estimate_token_count(messages) + (len(user_message) // 4)
        remaining_history_budget = max(256, max_history_tokens - fixed_tokens)

        # Truncated conversation history (strip UI-only metadata like mood/images/audio)
        sanitized_history = [
            {"role": msg["role"], "content": msg.get("content", "")}
            for msg in conversation_history
            if msg.get("role") in ("user", "assistant", "system")
        ]
        truncated_history = ContextBuilder.truncate_history(
            sanitized_history,
            remaining_history_budget,
        )
        messages.extend(truncated_history)

        # Current user message
        messages.append({"role": "user", "content": user_message})

        # 3. Build debug info
        injected_lore_debug = [
            {
                "title": entry.title,
                "keywords": entry.keywords,
                "priority": entry.priority,
                "tokens": len(entry.content) // 4  # Estimate tokens
            }
            for entry in matched_lore
        ]

        return messages, injected_lore_debug

    @staticmethod
    def estimate_token_count(messages: List[Dict[str, str]]) -> int:
        """
        Rough estimate of token count

        Uses simple heuristic: ~4 characters = 1 token

        Args:
            messages: List of message dicts

        Returns:
            Estimated token count
        """
        total_chars = sum(len(msg.get("content", "")) for msg in messages)
        return total_chars // 4

    @staticmethod
    def truncate_history(
        messages: List[Dict[str, str]],
        max_tokens: int
    ) -> List[Dict[str, str]]:
        """
        Truncate conversation history to fit within token budget

        Keeps system messages and truncates user/assistant history from oldest first

        Args:
            messages: List of message dicts
            max_tokens: Maximum tokens allowed

        Returns:
            Truncated messages list
        """
        # Separate system messages from history
        system_messages = [msg for msg in messages if msg["role"] == "system"]
        history_messages = [msg for msg in messages if msg["role"] != "system"]

        # Calculate system messages tokens
        system_tokens = ContextBuilder.estimate_token_count(system_messages)

        # Available tokens for history
        history_budget = max_tokens - system_tokens

        if history_budget <= 0:
            # System messages too large, just return them
            return system_messages

        # Add history messages from newest first until budget exhausted
        included_history = []
        current_tokens = 0

        for msg in reversed(history_messages):
            msg_tokens = ContextBuilder.estimate_token_count([msg])

            if current_tokens + msg_tokens <= history_budget:
                included_history.insert(0, msg)  # Insert at start to maintain order
                current_tokens += msg_tokens
            else:
                break

        # Combine: system messages + truncated history
        return system_messages + included_history

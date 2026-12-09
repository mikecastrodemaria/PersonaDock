"""Context builder for constructing prompts with persona data"""

import re
from typing import List, Dict, Tuple
from persona.models import Persona


_BOLD_LABEL_RE = re.compile(r"\*\*([^*\n]+?)\*\*\s*:?\s*", re.MULTILINE)
_HEADER_RE = re.compile(r"^#{1,6}\s+.*$", re.MULTILINE)
_BULLET_RE = re.compile(r"^\s*[-*]\s+", re.MULTILINE)

_BEHAVIOR_WRAPPER_FR = (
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
    "{concision}"
    "--- PERSONNAGE ---\n"
)

_BEHAVIOR_WRAPPER_EN = (
    "You are going to play the character described below. "
    "Reply ONLY as this character.\n\n"
    "ALLOWED: your spoken lines (dialogue), brief actions and gestures between "
    "*asterisks* (e.g. *she smiles*, *he puts his phone down*), quick thoughts "
    "in *italics*.\n\n"
    "FORBIDDEN: prefixing your replies with labels such as \"Narrative style:\", "
    "\"Character voice:\", \"Concision:\", \"[Note]\", \"[Author's Note]\", "
    "or any other section title. FORBIDDEN: commenting on the scene as an "
    "outside narrator (e.g. \"And so the conversation went on...\"). "
    "FORBIDDEN: mentioning that you are an AI or an assistant.\n\n"
    "{concision}"
    "--- CHARACTER ---\n"
)

_CONCISION_FR = "Reste concis : 1 à 3 phrases max sauf demande explicite.\n\n"
_CONCISION_EN = "Stay concise: 1 to 3 sentences max unless explicitly asked for more.\n\n"

# Above this response budget the persona asked for long answers: the generic
# "1 to 3 sentences" rule would contradict it, so the persona's own prompt decides.
CONCISION_RULE_MAX_NUM_PREDICT = 600


def build_behavior_wrapper(language: str = "auto", num_predict: int | None = None) -> str:
    """Return the roleplay framing, in the persona's language.

    Args:
        language: Effective language ('en' -> English wrapper, anything else -> French)
        num_predict: Persona response budget in tokens (None = global default).
            The generic concision rule is only added for short budgets.
    """
    is_en = language == "en"
    concision = ""
    if num_predict is None or num_predict <= CONCISION_RULE_MAX_NUM_PREDICT:
        concision = _CONCISION_EN if is_en else _CONCISION_FR
    template = _BEHAVIOR_WRAPPER_EN if is_en else _BEHAVIOR_WRAPPER_FR
    return template.format(concision=concision)


# Kept for backward compatibility (default French wrapper with concision rule)
_BEHAVIOR_WRAPPER = build_behavior_wrapper()


def compute_num_ctx(max_context_tokens: int, num_predict: int) -> int:
    """Context window to request from Ollama so the prompt is never cut silently.

    Without ``num_ctx`` Ollama uses the model default and drops the START of the
    prompt (the persona sheet) when it overflows. The token estimate used for
    the budget (4 chars/token) runs low for French, hence the 25% margin.
    The response budget is added on top; result is rounded up to 1024.
    """
    needed = int(max_context_tokens * 1.25) + max(0, int(num_predict or 0))
    rounded = -(-needed // 1024) * 1024
    return max(4096, rounded)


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

        if persona.scenario and persona.scenario.strip():
            scenario_text = _clean_persona_text(persona.scenario)
            if is_first_message:
                system_parts.append(scenario_text)
            else:
                # Keep the scene (place, time, situation) for the whole
                # conversation, but tell the model it has already been played
                # so it does not replay the opening lines.
                is_en_scene = (
                    user_language_preference if user_language_preference != 'auto'
                    else persona.language
                ) == 'en'
                intro = (
                    "Starting situation of this conversation (already played out — "
                    "do not replay or repeat it, just stay consistent with it):"
                    if is_en_scene else
                    "Situation de départ de cette conversation (déjà jouée — ne la "
                    "rejoue pas et ne la répète pas, reste simplement cohérent avec elle) :"
                )
                system_parts.append(f"{intro}\n{scenario_text}")

        if system_parts:
            active_lang = (
                user_language_preference
                if user_language_preference != 'auto'
                else persona.language
            )
            system_content = (
                build_behavior_wrapper(active_lang, persona.num_predict)
                + "\n\n".join(system_parts)
            )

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

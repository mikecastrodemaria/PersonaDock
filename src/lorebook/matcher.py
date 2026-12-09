"""Lorebook keyword matching - matches relevant lore entries to conversation context"""

from typing import List, Optional
from persona.models import LoreEntry
from utils.text_match import contains_keyword


class LoreBookMatcher:
    """Matches lorebook entries based on keyword detection"""

    @staticmethod
    def get_relevant_entries(
        lore_entries: List[LoreEntry],
        user_message: str,
        last_assistant_message: Optional[str] = None,
        max_tokens: int = 500,
        max_entries: int = 5
    ) -> List[LoreEntry]:
        """
        Match and return relevant lorebook entries based on keyword detection

        Algorithm:
        1. Filter to enabled entries only
        2. Check for keyword matches (case-insensitive whole-word search)
        3. Sort matched entries by priority (high to low)
        4. Apply token budget and max entries limit
        5. Return matched entries in priority order

        Args:
            lore_entries: List of all lorebook entries from persona
            user_message: Current user message to match against
            last_assistant_message: Previous assistant message (optional context)
            max_tokens: Maximum token budget for injected lore (default 500)
            max_entries: Maximum number of entries to return (default 5)

        Returns:
            List of matched LoreEntry objects, sorted by priority descending
        """
        if not lore_entries:
            return []

        # 1. Filter to enabled entries only
        enabled_entries = [entry for entry in lore_entries if entry.enabled]

        if not enabled_entries:
            return []

        # 2. Build search context (combine user message + last assistant message)
        search_context = user_message.lower()
        if last_assistant_message:
            search_context += " " + last_assistant_message.lower()

        # 3. Match entries by keywords (ANY keyword match = entry is relevant)
        matched_entries = []
        for entry in enabled_entries:
            for keyword in entry.keywords:
                # Case-insensitive whole-word match (tolerates plural/feminine endings)
                if contains_keyword(keyword, search_context):
                    matched_entries.append(entry)
                    break  # Entry matched, no need to check other keywords

        if not matched_entries:
            return []

        # 4. Sort by priority descending (5 → 4 → 3 → 2 → 1)
        matched_entries.sort(key=lambda e: e.priority, reverse=True)

        # 5. Apply token budget and max entries limit
        selected_entries = []
        total_tokens = 0

        for entry in matched_entries:
            # Estimate tokens (4 chars ≈ 1 token)
            entry_tokens = len(entry.content) // 4

            # Check if we've hit max entries limit
            if len(selected_entries) >= max_entries:
                break

            # Skip an entry that does not fit, but keep trying smaller ones
            if total_tokens + entry_tokens > max_tokens:
                continue

            # Add entry to selection
            selected_entries.append(entry)
            total_tokens += entry_tokens

        return selected_entries

    @staticmethod
    def estimate_entry_tokens(entry: LoreEntry) -> int:
        """
        Estimate token count for a lorebook entry

        Args:
            entry: LoreEntry to estimate

        Returns:
            Estimated token count (using 4 chars ≈ 1 token heuristic)
        """
        return len(entry.content) // 4

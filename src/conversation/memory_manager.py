"""Evolutionary conversation memory with automatic compression & simplification.

Keeps recent turns verbatim for maximum conversational fidelity while folding
older turns into a compact rolling summary so context stays bounded and fast
even on long discussions and small local models.
"""

import re
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from core.logger import get_logger

_log = get_logger(__name__)

MEMORY_KEY = "_memory"
DEFAULT_SUMMARY_MAX_CHARS = 1200
COMPRESSION_TIMEOUT = 90  # seconds — the default 30s made big models fall back to extractive


def get_memory_state(conv_options: Optional[Dict]) -> Dict:
    """Extract normalized memory state from ``conv.options``."""
    raw = (conv_options or {}).get(MEMORY_KEY)
    if not isinstance(raw, dict):
        return {"summary": "", "summarized_count": 0, "updated_at": None}
    return {
        "summary": str(raw.get("summary") or "").strip(),
        "summarized_count": max(0, int(raw.get("summarized_count") or 0)),
        "updated_at": raw.get("updated_at"),
    }


def set_memory_state(conv_options: Optional[Dict], state: Dict) -> Dict:
    """Return a copy of ``conv_options`` with updated ``_memory`` state."""
    updated = dict(conv_options or {})
    updated[MEMORY_KEY] = {
        "summary": str(state.get("summary") or "").strip(),
        "summarized_count": max(0, int(state.get("summarized_count") or 0)),
        "updated_at": state.get("updated_at") or datetime.now().isoformat(),
    }
    return updated


def get_inference_only_options(conv_options: Optional[Dict]) -> Dict:
    """Strip internal keys (prefixed with ``_``) before sending options to Ollama."""
    if not conv_options:
        return {}
    return {k: v for k, v in conv_options.items() if not str(k).startswith("_")}


def _strip_actions_and_noise(text: str) -> str:
    """Simplify a single message by removing *italic actions* and extra whitespace."""
    if not text:
        return ""
    cleaned = re.sub(r"\*?\[(?:Génération interrompue|Répétition détectée[^\]]*)\]\*?", "", text)
    cleaned = re.sub(r"\*\*([^*]+?)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"(?<!\*)\*(?!\*)([^*\n]+?)(?<!\*)\*(?!\*)", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def simplify_messages_extractive(
    messages: List[Dict],
    existing_summary: str = "",
    max_chars: int = DEFAULT_SUMMARY_MAX_CHARS,
    user_label: str = "Utilisateur",
    persona_label: str = "Personnage",
) -> str:
    """Fast, zero-LLM fallback that distills older messages into compact bullet points."""
    lines: List[str] = []
    if existing_summary:
        lines.append(existing_summary.strip())

    for msg in messages:
        role = msg.get("role")
        if role not in ("user", "assistant"):
            continue
        simplified = _strip_actions_and_noise(msg.get("content", ""))
        if not simplified:
            continue
        if len(simplified) > 140:
            simplified = simplified[:137].rstrip() + "…"
        speaker = user_label if role == "user" else persona_label
        lines.append(f"- {speaker} : {simplified}")

    combined = "\n".join(lines).strip()
    if len(combined) > max_chars:
        # Keep the newest condensed bullets within budget
        kept: List[str] = []
        total = 0
        for line in reversed(lines):
            if total + len(line) + 1 > max_chars and kept:
                break
            kept.insert(0, line)
            total += len(line) + 1
        combined = "\n".join(kept).strip()
    return combined


def select_recent_window(
    messages: List[Dict],
    summarized_count: int,
    recent_keep: int,
) -> List[Dict]:
    """Return the verbatim recent messages not yet folded into the summary.

    Always keeps at least the last ``recent_keep`` non-system messages if
    ``summarized_count`` is smaller than ``len(non_system) - recent_keep``.
    """
    non_system = [m for m in messages if m.get("role") in ("user", "assistant")]
    if summarized_count <= 0:
        return non_system
    if summarized_count >= len(non_system):
        return non_system[-max(2, recent_keep):] if non_system else []
    return non_system[summarized_count:]


def compress_history(
    messages: List[Dict],
    existing_state: Dict,
    recent_keep: int = 12,
    ollama_client=None,
    model_name: Optional[str] = None,
    user_label: str = "Utilisateur",
    persona_label: str = "Personnage",
    min_chunk: int = 4,
    force: bool = False,
) -> Tuple[Dict, bool]:
    """Fold older conversation messages into an evolving compact memory summary.

    Only triggers when at least ``min_chunk`` unsummarized messages have moved
    older than the ``recent_keep`` verbatim window (unless ``force=True``).

    Returns:
        Tuple of ``(new_memory_state, did_compress)``.
    """
    non_system = [m for m in messages if m.get("role") in ("user", "assistant")]
    total_msgs = len(non_system)
    prev_summary = existing_state.get("summary", "")
    prev_count = min(int(existing_state.get("summarized_count", 0)), total_msgs)

    # Target index up to which messages can be folded into long-term memory
    target_cutoff = max(0, total_msgs - max(2, recent_keep))
    chunk_len = target_cutoff - prev_count

    if chunk_len <= 0:
        return existing_state, False
    if not force and chunk_len < min_chunk:
        return existing_state, False

    chunk = non_system[prev_count:target_cutoff]
    new_summary = ""

    # Try concise LLM summarization first when Ollama is available
    if ollama_client is not None and model_name and model_name != "demo":
        dialogue_lines = []
        for m in chunk:
            speaker = user_label if m["role"] == "user" else persona_label
            clean_txt = _strip_actions_and_noise(m.get("content", ""))
            if clean_txt:
                dialogue_lines.append(f"{speaker}: {clean_txt}")

        if dialogue_lines:
            prompt_parts = [
                "Résume et mets à jour la mémoire factuelle de cette conversation en français "
                "(ou dans la langue de l'échange) en 4 à 7 puces ultra-concises (max 180 mots). "
                "Conserve uniquement : faits importants, noms, sujets abordés, décisions, "
                "préférences et évolution de la relation. Aucun commentaire méta."
            ]
            if prev_summary:
                prompt_parts.append(f"\nMÉMOIRE EXISTANTE :\n{prev_summary}")
            prompt_parts.append("\nNOUVEAUX ÉCHANGES À INTÉGRER :\n" + "\n".join(dialogue_lines))

            try:
                llm_summary = ollama_client.chat(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": "Tu es un compresseur de mémoire factuel, bref et précis."},
                        {"role": "user", "content": "\n".join(prompt_parts)},
                    ],
                    options={"temperature": 0.2, "num_predict": 260},
                    stream=False,
                    timeout=COMPRESSION_TIMEOUT,
                )
                if isinstance(llm_summary, str) and llm_summary.strip():
                    new_summary = llm_summary.strip()[:DEFAULT_SUMMARY_MAX_CHARS]
                    _log.info(
                        f"Memory compressed via LLM ({chunk_len} msgs -> {len(new_summary)} chars)"
                    )
            except Exception as e:
                _log.warning(f"LLM memory compression failed, falling back to extractive: {e}")

    # Fast extractive fallback (Demo mode or if LLM summary failed/empty)
    if not new_summary:
        new_summary = simplify_messages_extractive(
            chunk,
            existing_summary=prev_summary,
            max_chars=DEFAULT_SUMMARY_MAX_CHARS,
            user_label=user_label,
            persona_label=persona_label,
        )
        _log.info(
            f"Memory compressed via extractive fallback ({chunk_len} msgs -> {len(new_summary)} chars)"
        )

    new_state = {
        "summary": new_summary,
        "summarized_count": target_cutoff,
        "updated_at": datetime.now().isoformat(),
    }
    return new_state, True

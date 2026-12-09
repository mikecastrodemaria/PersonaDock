"""Panel runner: send the same message sequence to several personas.

Each persona gets its own regular conversation (visible in the chat, with
moods and generation settings), then an out-of-character debrief, so the
reactions can be compared side by side.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Dict, List, Optional

from core.logger import get_logger
from conversation.context_builder import ContextBuilder
from conversation.debrief import run_debrief, set_debrief
from conversation.generation import build_chat_options, detect_repetition
from mood_detector import detect_mood
from persona.models import Persona

_log = get_logger(__name__)

PANEL_KEY = "_panel"


@dataclass
class PanelResult:
    """Outcome of the panel for one persona."""
    persona_id: str
    persona_name: str
    conversation_id: Optional[str] = None
    replies: List[str] = field(default_factory=list)
    moods: List[Optional[str]] = field(default_factory=list)
    debrief: Optional[Dict] = None
    error: Optional[str] = None          # generation failed (no usable result)
    debrief_error: Optional[str] = None  # replies OK but analysis failed


def parse_stimulus(text: str) -> List[str]:
    """Split the stimulus into successive messages (separated by a ``---`` line)."""
    parts, current = [], []
    for line in (text or "").splitlines():
        if line.strip() == "---":
            parts.append("\n".join(current).strip())
            current = []
        else:
            current.append(line)
    parts.append("\n".join(current).strip())
    return [p for p in parts if p]


def persona_sheet(persona: Persona) -> str:
    """Identity + enabled lorebook facts, used as reference for the debrief."""
    parts = [persona.identity or ""]
    parts += [f"{e.title} : {e.content}" for e in persona.get_enabled_lore_entries()]
    return "\n\n".join(p for p in parts if p.strip())


def run_panel_for_persona(
    persona: Persona,
    user_messages: List[str],
    *,
    ollama_client,
    conversation_manager,
    model_name: str,
    panel_label: str,
    panel_id: str,
    max_context_tokens: int = 3000,
    user_name: Optional[str] = None,
    user_language: str = "auto",
    seed: Optional[int] = None,
    available_moods: Optional[List[str]] = None,
    with_debrief: bool = True,
    debrief_model: Optional[str] = None,
    on_token: Optional[Callable[[str], None]] = None,
    on_stage: Optional[Callable[[str], None]] = None,
) -> PanelResult:
    """Play ``user_messages`` to one persona in a fresh conversation, then debrief.

    Never raises: failures are reported in ``PanelResult.error`` /
    ``debrief_error`` so one persona cannot abort the whole panel.
    """
    result = PanelResult(persona_id=persona.id, persona_name=persona.name)
    user_label = user_name or "Interlocuteur"
    try:
        conv = conversation_manager.create_conversation(
            persona_id=persona.id,
            model_name=model_name,
            title=f"Panel · {panel_label}",
            options={**persona.get_inference_options(),
                     PANEL_KEY: {"id": panel_id, "label": panel_label}},
        )
        result.conversation_id = conv.id
        history: List[Dict] = []

        for turn, user_message in enumerate(user_messages):
            if on_stage:
                on_stage(f"message {turn + 1}/{len(user_messages)}")
            messages, _lore = ContextBuilder.build_messages_with_lore(
                persona=persona,
                conversation_history=history,
                user_message=user_message,
                is_first_message=(turn == 0),
                max_history_tokens=max_context_tokens,
                user_language_preference=user_language,
            )
            conversation_manager.add_message(conv.id, "user", user_message)
            chat_options, trace = build_chat_options(
                conv.options, model_name, max_context_tokens, user_name=user_name, seed=seed
            )

            reply = ""
            for token in ollama_client.chat(
                model=model_name, messages=messages, options=chat_options, stream=True
            ):
                reply += token
                if on_token:
                    on_token(reply)
                if detect_repetition(reply):
                    reply += "\n\n*[Répétition détectée — génération arrêtée]*"
                    break
            reply = reply.strip()
            if not reply:
                raise ValueError("réponse vide du modèle")

            mood = detect_mood(reply, available_moods=available_moods) if available_moods else None
            metadata = {"gen": trace}
            if mood:
                metadata["mood"] = mood
            conversation_manager.add_message(conv.id, "assistant", reply, metadata=metadata)
            history += [
                {"role": "user", "content": user_message},
                {"role": "assistant", "content": reply},
            ]
            result.replies.append(reply)
            result.moods.append(mood)
    except Exception as e:  # noqa: BLE001 — isolate each persona
        _log.warning(f"Panel generation failed for {persona.id}: {e}")
        result.error = str(e)
        return result

    if with_debrief:
        if on_stage:
            on_stage("débrief")
        try:
            result.debrief = run_debrief(
                ollama_client,
                debrief_model or model_name,
                persona.name,
                persona_sheet(persona),
                history,
                user_label=user_label,
            )
            conv.options = set_debrief(conv.options, result.debrief)
            conversation_manager.update_conversation(conv.id, options=conv.options)
        except Exception as e:  # noqa: BLE001
            _log.warning(f"Panel debrief failed for {persona.id}: {e}")
            result.debrief_error = str(e)
    return result


def new_panel_id() -> str:
    return datetime.now().strftime("panel_%Y%m%d_%H%M%S")

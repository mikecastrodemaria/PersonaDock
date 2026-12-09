"""PersonaDock - Main Streamlit application

MVP v1.0 - Complete with Lorebook & Streaming
"""

import streamlit as st
import base64
from pathlib import Path
import sys
from PIL import Image

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from config import (
    APP_TITLE,
    APP_VERSION,
    PAGE_ICON,
    DEFAULT_PERSONA_ID,
    OLLAMA_BASE_URL,
    PERSONAS_DIR,
    DB_PATH,
    DATA_DIR,
    SETTINGS_PATH,
    AVATAR_ALLOWED_EXTENSIONS,
    CHAT_IMAGE_ALLOWED_EXTENSIONS,
    DEFAULT_NUM_PREDICT,
    DEFAULT_REPEAT_PENALTY,
    DEFAULT_REPEAT_LAST_N,
    DEFAULT_STOP_TOKENS,
    REPETITION_WINDOW,
    REPETITION_THRESHOLD,
    MOOD_DETECTION_ENABLED,
    LOGS_DIR,
    LOG_LEVEL,
    CLOUD_MODE,
    ensure_data_dirs
)
from core.logger import setup_logging, get_logger

# Init logging once (safe on Streamlit reruns)
setup_logging(LOGS_DIR, LOG_LEVEL)
_log = get_logger(__name__)
from mood_detector import detect_mood
from core.ollama_client import OllamaClient
from core.database import Database
from core.settings import SettingsManager
from core.url_guard import validate_public_url
from core.fr_normalizer import clean_lexicon, format_lexicon_text, parse_lexicon_text
from core.tts_client import (
    ENGINE_EXTERNAL,
    ENGINE_OLLAMA,
    DEFAULT_TTS_SERVER_MODEL,
    audio_mime_for_path,
    detect_audio_format,
    normalize_tts_url,
)
from utils.speech_format import emphasize_speech, speech_to_html
from core.media_manager import save_chat_image, save_chat_audio, resolve_media_path
from core.demo_responder import DemoResponder, get_welcome_message
from core.exceptions import (
    OllamaConnectionError,
    OllamaAPIError,
    PersonaNotFoundError,
    ConversationNotFoundError
)
from persona.manager import PersonaManager
from persona.models import Persona
from conversation.manager import ConversationManager
from conversation.context_builder import ContextBuilder, compute_num_ctx
from conversation.memory_manager import (
    get_memory_state,
    set_memory_state,
    get_inference_only_options,
    compress_history,
    select_recent_window,
)
from conversation.generation import build_chat_options
from conversation.context_pipeline import prepare_turn_context
from conversation.debrief import get_debrief, set_debrief, run_debrief
from conversation.exporter import export_markdown, export_csv, safe_filename
from ui.persona_editor import render_persona_editor
from ui.panel import render_panel
from ui.emotion_manager import get_avatar_path
from ui import tts_helpers

# Page config
st.set_page_config(
    page_title=APP_TITLE,
    page_icon=PAGE_ICON,
    layout="wide"
)

# Custom CSS: chat input pinned to bottom + responsive + 4-line height
st.markdown("""
<style>
/* Pin chat input to bottom, aligned with main content column */
[data-testid="stChatInput"] {
    position: fixed !important;
    bottom: 0 !important;
    z-index: 999 !important;
    left: auto !important;
    right: 0 !important;
    width: calc(100% - 22rem) !important;
    min-width: 400px !important;
    background: var(--background-color, #0e1117) !important;
    padding: 8px 2rem 12px 2rem !important;
    box-sizing: border-box !important;
}
/* Textarea: 4-line min height, resizable */
[data-testid="stChatInput"] textarea {
    min-height: 96px !important;
    max-height: 300px !important;
    resize: vertical !important;
    overflow-y: auto !important;
    width: 100% !important;
    box-sizing: border-box !important;
}
/* Add bottom padding so messages aren't hidden behind input */
[data-testid="stMainBlockContainer"] {
    padding-bottom: 185px !important;
    padding-top: 0.5rem !important;
}
/* Slim the header bar, keep sidebar toggle accessible */
header[data-testid="stHeader"] {
    background: transparent !important;
    box-shadow: none !important;
    border-bottom: none !important;
    height: 2.5rem !important;
    min-height: 0 !important;
}
/* Hide decorative top line only */
[data-testid="stDecoration"] {
    display: none !important;
}
/* Always keep sidebar reopen button visible and clickable */
[data-testid="collapsedControl"] {
    display: flex !important;
    visibility: visible !important;
    pointer-events: auto !important;
    z-index: 9999 !important;
}

/* Reduce gap above tabs */
[data-testid="stTabs"] {
    margin-top: 0 !important;
}
[data-testid="stTabsContainer"] {
    margin-top: 0 !important;
    padding-top: 0 !important;
}

/* Fix tab labels visibility */
[data-testid="stTabs"] button[role="tab"] {
    color: rgba(255,255,255,0.6) !important;
}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
    color: #ffffff !important;
}
[data-testid="stTabs"] button[role="tab"]:hover {
    color: #ffffff !important;
}

/* Disable native Streamlit image zoom + fullscreen on avatars */
[data-testid="stImage"] button,
[data-testid="StyledFullScreenButton"],
button[title="View fullscreen"],
button[aria-label="Fullscreen"] {
    display: none !important;
}
[data-testid="stImage"] img {
    cursor: default !important;
    pointer-events: none !important;
}
/* Mood avatar load + living idle/contextual animations */
@keyframes moodReveal {
    0%   { opacity: 0; transform: scale(0.88); filter: blur(4px); }
    60%  { opacity: 1; filter: blur(0px); }
    100% { opacity: 1; transform: scale(1); filter: blur(0px); }
}
@keyframes avatarBreathe {
    0%, 100% { transform: scale(1) translateY(0px); }
    50%      { transform: scale(1.018) translateY(-1.5px); }
}
@keyframes avatarPulse {
    0%, 100% { transform: scale(1); }
    50%      { transform: scale(1.028); }
}
[data-testid="stImage"] img {
    animation: moodReveal 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
    border-radius: 10px;
}
/* Contextualized persona avatars: mood-tinted ambient aura on all, living motion on active */
[class*="st-key-persona_av_"] [data-testid="stImage"] img {
    transition: box-shadow 0.45s ease;
}
[class*="st-key-persona_av_live_"] [data-testid="stImage"] img {
    animation:
        moodReveal 0.45s cubic-bezier(0.22, 1, 0.36, 1) both,
        avatarBreathe 4.8s ease-in-out 0.5s infinite;
}
[class*="st-key-persona_av_"][class*="_warm_"] [data-testid="stImage"] img {
    box-shadow: 0 0 18px rgba(255, 184, 77, 0.32);
}
[class*="st-key-persona_av_"][class*="_cool_"] [data-testid="stImage"] img {
    box-shadow: 0 0 18px rgba(74, 158, 255, 0.35);
}
[class*="st-key-persona_av_"][class*="_intense_"] [data-testid="stImage"] img {
    box-shadow: 0 0 20px rgba(255, 92, 92, 0.42);
}
[class*="st-key-persona_av_live_"][class*="_intense_"] [data-testid="stImage"] img {
    animation:
        moodReveal 0.35s cubic-bezier(0.22, 1, 0.36, 1) both,
        avatarPulse 2.4s ease-in-out 0.4s infinite;
}
[class*="st-key-persona_av_"][class*="_calm_"] [data-testid="stImage"] img {
    box-shadow: 0 0 16px rgba(140, 160, 220, 0.25);
}
[class*="st-key-persona_av_"][class*="_speaking"] [data-testid="stImage"] img {
    box-shadow: 0 0 24px rgba(74, 195, 255, 0.65);
    animation:
        moodReveal 0.35s cubic-bezier(0.22, 1, 0.36, 1) both,
        avatarPulse 1.6s ease-in-out 0.35s infinite;
}
/* Re-enable fullscreen zoom and clean rendering on shared chat photos */
[class*="st-key-chat_photos"] [data-testid="stImage"] button,
[class*="st-key-chat_photos"] [data-testid="StyledFullScreenButton"],
[class*="st-key-chat_photos"] button[title="View fullscreen"],
[class*="st-key-chat_photos"] button[aria-label="Fullscreen"] {
    display: flex !important;
}
[class*="st-key-chat_photos"] [data-testid="stImage"] img {
    cursor: zoom-in !important;
    pointer-events: auto !important;
    animation: none !important;
    box-shadow: none !important;
    border-radius: 8px;
}
</style>
""", unsafe_allow_html=True)

# Ensure data directories exist
ensure_data_dirs()


def get_user_profile():
    """Get the user's display name and avatar path.

    Returns:
        Tuple of (name: str or None, avatar_path: str or None)
    """
    settings = st.session_state.get("settings_manager")
    if not settings:
        return None, None

    name = settings.get('user_name') or None
    avatar_rel = settings.get('user_avatar')
    avatar_path = None
    if avatar_rel:
        abs_path = DATA_DIR / avatar_rel
        if abs_path.exists():
            avatar_path = str(abs_path)

    return name, avatar_path


def get_assistant_avatar(mood: str = None) -> str | None:
    """Return the avatar path for the current persona, using the given mood.

    Falls back to 'neutre' then 'default' if no image exists for that mood.
    """
    persona = st.session_state.get("selected_persona")
    if not persona:
        return None

    for candidate in filter(None, [mood, "neutre", "default"]):
        path = get_avatar_path(persona, candidate)
        if path:
            return str(path)

    return None


# 1x1 transparent pixel — used as invisible chat bubble icon
_BLANK_AVATAR = Image.new("RGBA", (1, 1), (0, 0, 0, 0))


def _find_model_dict(model_name: str | None) -> dict | None:
    """Return the Ollama `/api/tags` dict for ``model_name`` if loaded."""
    if not model_name:
        return None
    for m in st.session_state.get("available_models", []):
        if m.get("name") == model_name:
            return m
    return None


def _get_model_capabilities(model_name: str | None) -> list[str]:
    """Return cached/detected Ollama capabilities for ``model_name``."""
    if not model_name:
        return []
    client = st.session_state.get("ollama_client")
    if not client:
        return []
    return client.get_model_capabilities(
        model_name, model_dict=_find_model_dict(model_name)
    )


def _get_effective_tts_model() -> str | None:
    """Resolve the model that will speak: the external TTS server's model when
    that engine is selected, else an Ollama speech model (explicit override,
    active model if speech-capable, or first installed)."""
    return tts_helpers.effective_tts_model()


def _get_effective_stt_model() -> str | None:
    """Resolve the active STT model (explicit override, active model if audio-capable, or first installed)."""
    client = st.session_state.get("ollama_client")
    models = st.session_state.get("available_models", [])
    if not client or not models:
        return None

    audio_models = client.find_audio_models(models)
    if not audio_models:
        return None

    settings = st.session_state.get("settings_manager")
    saved = settings.get("stt_model") if settings else None
    if saved and saved in audio_models:
        return saved

    active = st.session_state.get("selected_model")
    if active and active in audio_models:
        return active

    return audio_models[0]


def _resolve_tts_voice(persona: Persona | None) -> str:
    """Pick the voice for the active engine: global override if set, else the
    persona's voice for that engine, else the engine default."""
    return tts_helpers.resolve_tts_voice(persona)


def _resolve_tts_skip_actions(persona: Persona | None) -> bool:
    """Determine whether *italic actions* should be omitted from speech synthesis."""
    settings = st.session_state.get("settings_manager")
    if settings and settings.get("tts_skip_actions") is not None:
        return bool(settings.get("tts_skip_actions"))
    if persona and isinstance(persona.voice, dict):
        return bool(persona.voice.get("skip_actions", True))
    return True


def _synthesize_and_save_audio(
    conversation_id: str,
    text: str,
    persona: Persona | None,
    message_id: int | None = None,
) -> str | None:
    """Generate TTS audio (Ollama or external TTS server), persist the clip on
    disk, and update DB metadata."""
    tts_model = _get_effective_tts_model()
    if not tts_model:
        return None

    skip_actions = _resolve_tts_skip_actions(persona)
    spoken_text = tts_helpers.spoken_text(text, persona, skip_actions=skip_actions)
    if not spoken_text:
        return None

    voice = _resolve_tts_voice(persona)
    audio_bytes = tts_helpers.synthesize(spoken_text, voice=voice, model=tts_model)
    if not audio_bytes:
        return None

    # External servers may answer in MP3/Opus whatever was requested
    ext, _mime = detect_audio_format(audio_bytes)
    rel_path = save_chat_audio(conversation_id, audio_bytes, ext=ext, prefix="aud")
    if message_id is not None:
        try:
            st.session_state.conversation_manager.update_message_metadata(
                message_id, {"audio": rel_path}
            )
        except Exception as e:
            _log.warning(f"Failed to persist audio metadata for message {message_id}: {e}")
    return rel_path


def _mood_aura_group(mood: str | None) -> str:
    """Map a detected mood to a subtle visual aura group for contextual avatar life."""
    if mood in ("enthousiaste", "chaleureux", "amical", "taquin", "creatif"):
        return "warm"
    if mood in ("analytique", "concentre", "curieux", "determine", "assertif", "protecteur"):
        return "cool"
    if mood in ("en_colere", "irrite", "anxieux", "mefiant"):
        return "intense"
    return "calm"


def _render_living_avatar(
    avatar_path: str | None,
    mood: str | None,
    key_suffix: str,
    width: int = 150,
    speaking: bool = False,
    living: bool = True,
) -> None:
    """Render a persona avatar with contextualized mood aura and optional living motion."""
    if not avatar_path:
        return
    group = _mood_aura_group(mood)
    mode_tag = "live" if living else "static"
    state = "_speaking" if speaking else ""
    with st.container(key=f"persona_av_{mode_tag}_{group}_{key_suffix}{state}"):
        st.image(avatar_path, width=width)


def _on_fluid_toggle_change(source_key: str) -> None:
    """Sync both Fluid Voice Mode toggles and auto-enable TTS/STT safely via callback."""
    enabled = bool(st.session_state.get(source_key, False))
    settings_mgr = st.session_state.settings_manager
    settings_mgr.set("fluid_voice_mode", enabled)
    st.session_state["sidebar_fluid_voice_mode"] = enabled
    st.session_state["settings_fluid_voice_mode"] = enabled
    if enabled:
        settings_mgr.set("tts_enabled", True)
        settings_mgr.set("tts_autoplay", True)
        settings_mgr.set("stt_enabled", True)
        st.session_state["sidebar_tts_enabled"] = True
        st.session_state["sidebar_tts_autoplay"] = True
        st.session_state["sidebar_stt_enabled"] = True
    settings_mgr.save()


def _save_setting(key: str, value) -> None:
    settings_mgr = st.session_state.settings_manager
    settings_mgr.set(key, value)
    settings_mgr.save()


def _render_tts_settings(settings_mgr, speech_models: list[str]) -> None:
    """Sidebar controls for the voice engine, voice and French pronunciation."""
    persona = st.session_state.get("selected_persona")
    persona_voice_cfg = persona.voice if persona and isinstance(persona.voice, dict) else {}

    engine_saved = settings_mgr.get("tts_engine", ENGINE_OLLAMA)
    if engine_saved not in (ENGINE_OLLAMA, ENGINE_EXTERNAL):
        engine_saved = ENGINE_OLLAMA
    engine_choice = st.radio(
        "Moteur vocal",
        options=[ENGINE_OLLAMA, ENGINE_EXTERNAL],
        index=[ENGINE_OLLAMA, ENGINE_EXTERNAL].index(engine_saved),
        format_func=lambda e: "Ollama" if e == ENGINE_OLLAMA else "Serveur TTS",
        key="sidebar_tts_engine",
        horizontal=True,
        help=(
            "**Ollama** : modèle vocal Omni (ex. lfm3-omni).\n\n"
            "**Serveur TTS** : n'importe quel serveur local compatible OpenAI "
            "(`POST /v1/audio/speech`), ex. Kokoro-FastAPI. Le modèle de chat reste libre."
        ),
    )
    if engine_choice != engine_saved:
        _save_setting("tts_engine", engine_choice)

    if engine_choice == ENGINE_EXTERNAL:
        current_url = tts_helpers.tts_server_url()
        new_url = normalize_tts_url(st.text_input(
            "URL du serveur TTS",
            value=current_url,
            key="sidebar_tts_server_url",
            placeholder="https://mon-tunnel.example" if CLOUD_MODE else "http://127.0.0.1:8880",
            help="Racine du serveur, sans `/v1`. Il doit exposer `POST /v1/audio/speech`.",
        ))
        if new_url != current_url and (new_url or settings_mgr.get("tts_server_url")):
            # Public deployment: the server only talks to public https hosts
            url_ok, url_reason = tts_helpers.check_tts_url(new_url) if new_url else (True, "")
            if url_ok:
                _save_setting("tts_server_url", new_url or None)
            else:
                st.error(url_reason)

        saved_model = settings_mgr.get("tts_server_model") or DEFAULT_TTS_SERVER_MODEL
        new_model = st.text_input(
            "Modèle",
            value=saved_model,
            key="sidebar_tts_server_model",
            help="Nom de modèle attendu par le serveur (ex. `kokoro`, `tts-1`). "
                 "« Tester » affiche ceux qu'il annonce.",
        ).strip()
        if new_model and new_model != saved_model:
            _save_setting("tts_server_model", new_model)

        saved_manual = settings_mgr.get("tts_server_voices", "") or ""
        new_manual = st.text_input(
            "Voix disponibles (saisie manuelle)",
            value=saved_manual,
            key="sidebar_tts_server_voices",
            placeholder="ff_siwis, autre_voix",
            help="Séparées par des virgules. À remplir si le serveur n'annonce pas ses voix.",
        ).strip()
        if new_manual != saved_manual:
            _save_setting("tts_server_voices", new_manual)

        if not tts_helpers.tts_server_url():
            st.info("Indique l'URL de ton serveur TTS pour activer ce moteur.")
        else:
            voices = tts_helpers.server_voices()
            current_voice = settings_mgr.get("tts_server_voice", "auto") or "auto"
            voice_choices = ["auto"] + [v for v in voices if v != "auto"]
            if current_voice not in voice_choices:
                voice_choices.append(current_voice)
            persona_v = (
                persona_voice_cfg.get("server_voice")
                or tts_helpers.persona_default_server_voice(persona)
                or "défaut du serveur"
            )
            new_voice = st.selectbox(
                "Voix",
                options=voice_choices,
                index=voice_choices.index(current_voice),
                format_func=lambda v, _pv=persona_v: f"🎭 Persona ({_pv})" if v == "auto" else v,
                key="sidebar_tts_server_voice",
                help="« Persona » utilise la voix serveur réglée dans l'éditeur de persona.",
            )
            if new_voice != current_voice:
                _save_setting("tts_server_voice", new_voice)
            if not voices:
                st.caption(
                    "Aucune voix annoncée par le serveur : saisis-les ci-dessus, "
                    "sinon il utilisera sa voix par défaut."
                )

            if st.button("🔌 Tester le serveur TTS", key="sidebar_tts_server_test", use_container_width=True):
                _run_tts_server_test(persona)
    else:
        if not speech_models:
            st.info(
                "Aucun modèle vocal Ollama détecté (ex. `lfm3-omni`). "
                "Choisis **Serveur TTS** pour utiliser un serveur vocal local dédié."
            )
        else:
            saved_tts_model = settings_mgr.get("tts_model")
            auto_tts = (
                st.session_state.selected_model
                if st.session_state.selected_model in speech_models
                else speech_models[0]
            )
            tts_model_choices = [None] + speech_models
            tts_idx = (
                tts_model_choices.index(saved_tts_model)
                if saved_tts_model in tts_model_choices
                else 0
            )
            new_tts_model = st.selectbox(
                "Modèle vocal",
                options=tts_model_choices,
                index=tts_idx,
                format_func=lambda m: f"✨ Auto ({auto_tts})" if m is None else m,
                key="sidebar_tts_model",
                help="Utilise le modèle actif s'il gère la voix, ou délègue à un modèle Omni/TTS dédié.",
            )
            if new_tts_model != saved_tts_model:
                _save_setting("tts_model", new_tts_model)

            eff_tts_model = new_tts_model or auto_tts
            voices = st.session_state.ollama_client.get_model_voices(eff_tts_model)
            current_voice = settings_mgr.get("tts_voice", "auto")
            voice_choices = ["auto"] + [v for v in voices if v != "auto"]
            if current_voice not in voice_choices:
                voice_choices.append(current_voice)
            persona_v = persona_voice_cfg.get("voice", "default")
            voice_labels = {
                v: (f"🎭 Persona ({persona_v})" if v == "auto" else v)
                for v in voice_choices
            }
            new_voice = st.selectbox(
                "Voix",
                options=voice_choices,
                index=voice_choices.index(current_voice),
                format_func=lambda v, _vl=voice_labels: _vl.get(v, v),
                key="sidebar_tts_voice",
            )
            if new_voice != current_voice:
                _save_setting("tts_voice", new_voice)

    curr_autoplay = bool(settings_mgr.get("tts_autoplay", True))
    if "sidebar_tts_autoplay" not in st.session_state:
        st.session_state["sidebar_tts_autoplay"] = curr_autoplay
    new_autoplay = st.toggle(
        "Lecture automatique",
        key="sidebar_tts_autoplay",
    )
    if new_autoplay != curr_autoplay:
        _save_setting("tts_autoplay", new_autoplay)

    curr_skip = bool(settings_mgr.get("tts_skip_actions", True))
    new_skip = st.toggle(
        "Ignorer les *actions*",
        value=curr_skip,
        key="sidebar_tts_skip_actions",
        help="Ne lit que les dialogues, sans les didascalies entre astérisques.",
    )
    if new_skip != curr_skip:
        _save_setting("tts_skip_actions", new_skip)

    curr_norm = bool(settings_mgr.get("tts_normalize_fr", True))
    new_norm = st.toggle(
        "Prononciation française",
        value=curr_norm,
        key="sidebar_tts_normalize_fr",
        help=(
            "Avant la synthèse, écrit en toutes lettres les nombres, montants "
            "(49 € → quarante-neuf euros), pourcentages, heures, abréviations et sigles. "
            "Ignoré pour les échanges en anglais."
        ),
    )
    if new_norm != curr_norm:
        _save_setting("tts_normalize_fr", new_norm)

    with st.popover("📖 Lexique & aperçu", use_container_width=True):
        st.caption(
            "Une entrée par ligne : `mot = prononciation`. Ce lexique vaut pour tous les "
            "personas ; celui d'un persona (éditeur) est prioritaire."
        )
        saved_lexicon = clean_lexicon(settings_mgr.get("tts_lexicon", {}))
        lexicon_text = st.text_area(
            "Lexique global",
            value=format_lexicon_text(saved_lexicon),
            key="sidebar_tts_lexicon",
            height=120,
            placeholder="iPhone = aïe-fone\nSaaS = sasse",
        )
        new_lexicon = parse_lexicon_text(lexicon_text)
        if new_lexicon != saved_lexicon:
            _save_setting("tts_lexicon", new_lexicon)
        preview = st.text_input(
            "Aperçu de la prononciation",
            value="Offre à 49 € HT, soit -20 % jusqu'à 18h30.",
            key="sidebar_tts_preview",
        )
        st.caption("Texte envoyé à la voix :")
        st.code(
            tts_helpers.spoken_text(preview, persona, skip_actions=new_skip) or "—",
            language=None,
            wrap_lines=True,
        )


def _run_tts_server_test(persona: Persona | None) -> None:
    """Query the external TTS server and play a short French sample."""
    url = tts_helpers.tts_server_url()
    url_ok, url_reason = tts_helpers.check_tts_url(url)
    if not url_ok:
        st.error(url_reason)
        return
    with st.spinner("Test du serveur TTS..."):
        client = tts_helpers.get_tts_client()
        voices = tts_helpers.discover_server_voices(force=True)
        server_models = client.list_models()
        sample = tts_helpers.spoken_text(
            "Bonjour ! Ceci est un test : l'offre est à 49 € par mois jusqu'à 18h30.",
            persona,
        )
        try:
            audio = tts_helpers.synthesize(sample, voice=_resolve_tts_voice(persona))
        except Exception as e:
            st.error(f"Échec de la synthèse : {e}")
            audio = b""
    if audio:
        _ext, mime = detect_audio_format(audio)
        st.success("Serveur TTS opérationnel.")
        st.audio(audio, format=mime, autoplay=True)
    if voices:
        st.caption(f"**{len(voices)} voix annoncées :** {', '.join(voices[:40])}"
                   + (" …" if len(voices) > 40 else ""))
    else:
        st.caption("Le serveur n'annonce aucune voix (pas de route de liste).")
    if server_models:
        st.caption(f"**Modèles annoncés :** {', '.join(server_models[:20])}")


def _on_tts_toggle_change() -> None:
    """Persist TTS toggle cleanly via callback."""
    enabled = bool(st.session_state.get("sidebar_tts_enabled", False))
    settings_mgr = st.session_state.settings_manager
    settings_mgr.set("tts_enabled", enabled)
    if not enabled and settings_mgr.get("fluid_voice_mode", False):
        settings_mgr.set("fluid_voice_mode", False)
        st.session_state["sidebar_fluid_voice_mode"] = False
        st.session_state["settings_fluid_voice_mode"] = False
    settings_mgr.save()


def _on_stt_toggle_change() -> None:
    """Persist STT toggle cleanly via callback."""
    enabled = bool(st.session_state.get("sidebar_stt_enabled", True))
    settings_mgr = st.session_state.settings_manager
    settings_mgr.set("stt_enabled", enabled)
    if not enabled and settings_mgr.get("fluid_voice_mode", False):
        settings_mgr.set("fluid_voice_mode", False)
        st.session_state["sidebar_fluid_voice_mode"] = False
        st.session_state["settings_fluid_voice_mode"] = False
    settings_mgr.save()


def _on_fluid_audio_captured(mic_key: str) -> None:
    """Capture recorded bytes from st.audio_input and reset widget key for next turn."""
    rec = st.session_state.get(mic_key)
    if rec is None:
        return
    try:
        if hasattr(rec, "seek"):
            rec.seek(0)
        raw = rec.read()
        if raw:
            st.session_state["_pending_fluid_audio"] = {
                "bytes": raw,
                "name": getattr(rec, "name", "recording.wav") or "recording.wav",
            }
            st.session_state.fluid_mic_counter = st.session_state.get("fluid_mic_counter", 0) + 1
    except Exception as e:
        _log.warning(f"Failed to capture fluid audio: {e}")


def _render_message_audio(audio_rel_path: str | None, autoplay: bool = False) -> None:
    """Render an audio player if a persisted audio file exists."""
    if not audio_rel_path:
        return
    abs_path = resolve_media_path(audio_rel_path)
    if abs_path:
        st.audio(str(abs_path), format=audio_mime_for_path(abs_path), autoplay=autoplay)


def _render_message_images(images: list[str] | None, key_suffix: str) -> None:
    """Render attached chat images (persisted media paths or legacy data URLs)."""
    if not images:
        return

    resolved = []
    for item in images:
        if not item:
            continue
        if isinstance(item, str) and item.startswith("data:image"):
            resolved.append(item)
        else:
            abs_path = resolve_media_path(item)
            if abs_path:
                resolved.append(str(abs_path))

    if not resolved:
        return

    with st.container(key=f"chat_photos_{key_suffix}"):
        if len(resolved) == 1:
            st.image(resolved[0], width=320)
        else:
            cols_per_row = min(3, len(resolved))
            for i in range(0, len(resolved), cols_per_row):
                cols = st.columns(cols_per_row)
                for j, col in enumerate(cols):
                    idx = i + j
                    if idx < len(resolved):
                        with col:
                            st.image(resolved[idx], width="stretch")


def init_session_state():
    """Initialize Streamlit session state"""
    # Initialize settings manager first so saved Ollama endpoint is available
    if "settings_manager" not in st.session_state:
        st.session_state.settings_manager = SettingsManager(None if CLOUD_MODE else SETTINGS_PATH)

    if "ollama_client" not in st.session_state:
        saved_url = st.session_state.settings_manager.get("ollama_base_url") or OLLAMA_BASE_URL
        st.session_state.ollama_client = OllamaClient(saved_url)
        if CLOUD_MODE:
            st.session_state.ollama_client._request_kwargs = {"allow_redirects": False}

    if "persona_manager" not in st.session_state:
        st.session_state.persona_manager = PersonaManager(PERSONAS_DIR)

    if "database" not in st.session_state:
        # Public deployment: private in-memory database per visitor
        db = Database(None if CLOUD_MODE else DB_PATH)
        db.connect()
        st.session_state.database = db

    if "conversation_manager" not in st.session_state:
        st.session_state.conversation_manager = ConversationManager(st.session_state.database)

    if "messages" not in st.session_state:
        st.session_state.messages = []

    if "selected_model" not in st.session_state:
        st.session_state.selected_model = None

    if "selected_persona" not in st.session_state:
        st.session_state.selected_persona = None

    if "current_conversation" not in st.session_state:
        st.session_state.current_conversation = None

    if "ollama_connected" not in st.session_state:
        st.session_state.ollama_connected = False

    if "available_models" not in st.session_state:
        st.session_state.available_models = []

    if "available_personas" not in st.session_state:
        st.session_state.available_personas = []

    if "available_conversations" not in st.session_state:
        st.session_state.available_conversations = []

    # Editor state
    if "editor_persona" not in st.session_state:
        st.session_state.editor_persona = None

    if "editor_mode" not in st.session_state:
        st.session_state.editor_mode = None

    # Stop streaming state (Feature #4)
    if "streaming_active" not in st.session_state:
        st.session_state.streaming_active = False

    if "partial_response" not in st.session_state:
        st.session_state.partial_response = None

    # Current detected mood for avatar display
    if "current_mood" not in st.session_state:
        st.session_state.current_mood = None

    # Conversation mode: index of currently viewed exchange (0 = latest)
    if "conv_mode_index" not in st.session_state:
        st.session_state.conv_mode_index = 0

    # Fluid voice dialogue counter (resets st.audio_input after each voice turn)
    if "fluid_mic_counter" not in st.session_state:
        st.session_state.fluid_mic_counter = 0

    # Load saved settings on first run
    if "settings_loaded" not in st.session_state:
        load_saved_settings()
        st.session_state.settings_loaded = True


def _ensure_starter_conversation(persona: Persona) -> None:
    """Create (or load) a starter conversation for first-time / Demo Mode visits."""
    convs = st.session_state.available_conversations
    if convs:
        if not st.session_state.current_conversation:
            conv = convs[0]
            st.session_state.current_conversation = conv
            messages = st.session_state.conversation_manager.get_messages(conv.id)
            st.session_state.messages = []
            for msg in messages:
                entry = {"id": msg.id, "role": msg.role, "content": msg.content}
                meta = (msg.metadata or {}) if hasattr(msg, "metadata") else {}
                for k in ("mood", "images", "audio"):
                    if meta.get(k):
                        entry[k] = meta[k]
                st.session_state.messages.append(entry)
        return

    model_name = st.session_state.selected_model or "demo"
    conv = st.session_state.conversation_manager.create_conversation(
        persona_id=persona.id,
        model_name=model_name,
        title=f"Découverte — {persona.name}",
        options=persona.get_inference_options(),
    )
    mood, welcome_text = get_welcome_message(persona)
    saved_msg = st.session_state.conversation_manager.add_message(
        conversation_id=conv.id,
        role="assistant",
        content=welcome_text,
        metadata={"mood": mood} if mood else None,
    )
    st.session_state.current_conversation = conv
    st.session_state.messages = [{
        "id": saved_msg.id,
        "role": "assistant",
        "content": welcome_text,
        "mood": mood,
    }]
    load_conversations_for_persona(persona.id)


def load_saved_settings():
    """Load and apply saved user settings"""
    settings = st.session_state.settings_manager

    # Auto-test Ollama connection if enabled
    if settings.get('auto_test_connection', True) and not CLOUD_MODE:
        connected = st.session_state.ollama_client.test_connection()
        st.session_state.ollama_connected = connected

        # Auto-load models if connected
        if connected:
            try:
                models = st.session_state.ollama_client.list_models()
                st.session_state.available_models = models
            except Exception:
                pass  # Silent fail, user can manually refresh

    # Load saved model (fallback to first available model if connected)
    saved_model = settings.get('selected_model')
    installed_names = [m["name"] for m in st.session_state.available_models]
    if saved_model and (not installed_names or saved_model in installed_names):
        st.session_state.selected_model = saved_model
    elif installed_names:
        st.session_state.selected_model = installed_names[0]

    # Load personas (auto-select DEFAULT_PERSONA_ID on fresh start / Streamlit Cloud)
    try:
        personas = st.session_state.persona_manager.list_personas(include_cache=False)
        st.session_state.available_personas = personas

        if personas:
            saved_persona_id = settings.get('selected_persona_id')
            target_persona = None
            for candidate_id in (saved_persona_id, DEFAULT_PERSONA_ID):
                if not candidate_id:
                    continue
                for persona in personas:
                    if persona.id == candidate_id:
                        target_persona = persona
                        break
                if target_persona:
                    break
            if target_persona is None:
                target_persona = personas[0]

            st.session_state.selected_persona = target_persona
            load_conversations_for_persona(target_persona.id)

            # On fresh start or Demo Mode, open directly into a ready conversation
            if not st.session_state.available_conversations or not st.session_state.ollama_connected:
                _ensure_starter_conversation(target_persona)
    except Exception:
        pass  # Silent fail, user can manually refresh


def save_settings():
    """Save current settings to file"""
    settings = st.session_state.settings_manager

    # Save selected model
    if st.session_state.selected_model:
        settings.set('selected_model', st.session_state.selected_model)

    # Save selected persona ID
    if st.session_state.selected_persona:
        settings.set('selected_persona_id', st.session_state.selected_persona.id)

    # Save to file
    settings.save()


def render_sidebar():
    """Render sidebar with personas, conversations, connection, and model selection"""
    with st.sidebar:
        # Header
        st.title(f"{PAGE_ICON} {APP_TITLE}")
        st.caption(f"v{APP_VERSION}")
        if CLOUD_MODE:
            st.caption("☁️ Démo en ligne — session privée, non conservée")

        st.divider()

        # === PERSONAS SECTION ===
        st.header("🎭 Persona")

        # Load personas button
        if st.button("🔄 Refresh Personas", use_container_width=True):
            try:
                personas = st.session_state.persona_manager.list_personas(include_cache=False)
                st.session_state.available_personas = personas
                if personas:
                    st.success(f"Loaded {len(personas)} persona(s)")
                else:
                    st.info("No personas found. Use templates in data/personas/templates/")
            except Exception as e:
                st.error(f"Error loading personas: {e}")

        # Persona selection
        if st.session_state.available_personas:
            personas = st.session_state.available_personas

            # Create dropdown
            persona_options = {p.get_display_name(): p for p in personas}
            persona_names = list(persona_options.keys())

            # Get current index
            current_index = 0
            if st.session_state.selected_persona:
                current_display = st.session_state.selected_persona.get_display_name()
                if current_display in persona_names:
                    current_index = persona_names.index(current_display)

            selected_name = st.selectbox(
                "Select Persona",
                persona_names,
                index=current_index,
                key="persona_selector"
            )

            # Update selected persona
            new_persona = persona_options[selected_name]

            # If persona changed, reload conversations and save
            if st.session_state.selected_persona != new_persona:
                st.session_state.selected_persona = new_persona
                st.session_state.current_mood = None
                st.session_state.current_conversation = None
                st.session_state.messages = []
                load_conversations_for_persona(new_persona.id)
                if not st.session_state.ollama_connected:
                    _ensure_starter_conversation(new_persona)
                _log.info(f"Persona selected: {new_persona.id}")
                save_settings()  # Save selected persona

            # Show persona info
            persona = st.session_state.selected_persona
            with st.expander("📋 Persona Details", expanded=False):
                st.write(f"**ID:** `{persona.id}`")
                st.write(f"**Type:** {persona.type}")
                if persona.model_preference:
                    st.write(f"**Preferred Model:** {persona.model_preference}")
                    installed_names = [m["name"] for m in st.session_state.get("available_models", [])]
                    if (
                        persona.model_preference in installed_names
                        and persona.model_preference != st.session_state.selected_model
                    ):
                        if st.button(
                            f"✨ Utiliser `{persona.model_preference}`",
                            key=f"use_pref_model_{persona.id}",
                            use_container_width=True,
                        ):
                            st.session_state.selected_model = persona.model_preference
                            save_settings()
                            conv = st.session_state.get("current_conversation")
                            if conv and conv.model_name != persona.model_preference:
                                st.session_state.conversation_manager.update_conversation(
                                    conv.id, model_name=persona.model_preference
                                )
                                conv.model_name = persona.model_preference
                                st.session_state.loaded_model = None
                            st.rerun()
                st.write(f"**Temperature:** {persona.temperature}")

                if persona.lorebook:
                    st.write(f"**Lorebook:** {len(persona.lorebook)} entries")

        else:
            st.info("👆 Click 'Refresh Personas' to load")

        st.divider()

        # === CONVERSATIONS SECTION ===
        st.header("💬 Conversations")

        # New conversation button
        if st.button("➕ New Conversation", use_container_width=True):
            if st.session_state.selected_persona and (
                st.session_state.selected_model or not st.session_state.ollama_connected
            ):
                create_new_conversation()
            else:
                st.error("Select persona and model first!")

        # Search input (Feature #3)
        search_query = st.text_input("🔍 Rechercher", key="conv_search", placeholder="Titre ou contenu...")

        # Archive toggle (Feature #2)
        show_archived = st.checkbox("📦 Voir les archives", key="show_archived")

        # Build conversation list based on search and archive filters
        if search_query:
            # Search conversations
            convs = st.session_state.conversation_manager.search_conversations(
                query=search_query,
                persona_id=st.session_state.selected_persona.id if st.session_state.selected_persona else None
            )
        elif show_archived:
            # Show archived conversations
            convs = st.session_state.conversation_manager.list_conversations(
                persona_id=st.session_state.selected_persona.id if st.session_state.selected_persona else None,
                archived=True,
                limit=50
            )
        else:
            # Default: show active conversations
            convs = st.session_state.available_conversations

        # List conversations
        if convs:
            st.caption(f"{len(convs)} conversation(s)")

            for conv in convs[:10]:  # Limit to 10 most recent
                # Highlight current conversation
                is_current = (
                    st.session_state.current_conversation and
                    st.session_state.current_conversation.id == conv.id
                )

                button_label = f"{'▶️ ' if is_current else ''}{conv.title}"

                # Use columns for conversation button + action buttons
                is_archived = show_archived or (search_query and getattr(conv, 'archived', False))
                if is_archived:
                    col_conv, col_action1, col_action2 = st.columns([5, 1, 1])
                else:
                    col_conv, col_action1 = st.columns([5, 1])
                    col_action2 = None

                with col_conv:
                    if st.button(button_label, key=f"conv_{conv.id}", use_container_width=True):
                        load_conversation(conv.id)
                with col_action1:
                    if is_archived:
                        if st.button("📤", key=f"unarchive_{conv.id}", help="Désarchiver"):
                            st.session_state.conversation_manager.update_conversation(conv.id, archived=False)
                            load_conversations_for_persona(
                                st.session_state.selected_persona.id if st.session_state.selected_persona else None
                            )
                            st.rerun()
                    else:
                        if st.button("📦", key=f"archive_{conv.id}", help="Archiver"):
                            st.session_state.conversation_manager.update_conversation(conv.id, archived=True)
                            load_conversations_for_persona(
                                st.session_state.selected_persona.id if st.session_state.selected_persona else None
                            )
                            st.rerun()
                if col_action2 is not None:
                    with col_action2:
                        if st.button("🗑️", key=f"delete_arch_{conv.id}", help="Supprimer définitivement"):
                            st.session_state.conversation_manager.delete_conversation(conv.id)
                            if (st.session_state.current_conversation and
                                    st.session_state.current_conversation.id == conv.id):
                                st.session_state.current_conversation = None
                                st.session_state.messages = []
                            load_conversations_for_persona(
                                st.session_state.selected_persona.id if st.session_state.selected_persona else None
                            )
                            st.rerun()

            # Show more options
            if len(convs) > 10:
                st.caption(f"+ {len(convs) - 10} more...")

        else:
            if st.session_state.selected_persona:
                if search_query:
                    st.info("Aucun résultat pour cette recherche.")
                elif show_archived:
                    st.info("Aucune conversation archivée.")
                else:
                    st.info("No conversations yet.\nClick '➕ New Conversation'")

        st.divider()

        # === OLLAMA CONNECTION ===
        st.header("🔌 Ollama")

        current_endpoint = st.session_state.ollama_client.base_url
        new_endpoint = st.text_input(
            "URL Ollama",
            value=current_endpoint,
            key="sidebar_ollama_url",
            placeholder="http://127.0.0.1:11434",
            help="Adresse de ton serveur Ollama local (ou tunnel distant ex. Cloudflare / ngrok).",
        ).strip().rstrip("/")

        if new_endpoint and new_endpoint != current_endpoint:
            # Public deployment: the server only talks to public https hosts
            url_ok, url_reason = validate_public_url(new_endpoint) if CLOUD_MODE else (True, "")
            if url_ok:
                st.session_state.ollama_client.base_url = new_endpoint
                st.session_state.ollama_client.clear_capabilities_cache()
                st.session_state.settings_manager.set("ollama_base_url", new_endpoint)
                st.session_state.settings_manager.save()
            else:
                st.error(url_reason)

        connect_clicked = st.button("🔌 Connecter / Tester", use_container_width=True)
        if connect_clicked and CLOUD_MODE:
            url_ok, url_reason = validate_public_url(st.session_state.ollama_client.base_url)
            if not url_ok:
                st.error(url_reason)
                connect_clicked = False
        if connect_clicked:
            with st.spinner("Connexion à Ollama..."):
                st.session_state.ollama_client.clear_capabilities_cache()
                connected = st.session_state.ollama_client.test_connection()
                st.session_state.ollama_connected = connected

                if connected:
                    try:
                        models = st.session_state.ollama_client.list_models()
                        st.session_state.available_models = models
                        if models and not st.session_state.selected_model:
                            st.session_state.selected_model = models[0]["name"]
                    except Exception:
                        pass
                    st.success("✅ Connected")
                    _log.info("Ollama connection successful")
                    st.rerun()
                else:
                    st.warning("Ollama inaccessible — Mode Démo actif")
                    _log.warning("Ollama connection failed")

        # Connection status
        if st.session_state.ollama_connected:
            st.success("● Connected")
        else:
            st.info("🎭 Mode Démo (Ollama hors-ligne)")
            with st.expander("💡 Utiliser ton Ollama local", expanded=False):
                st.caption(
                    "**Démo en ligne :** le serveur ne voit pas l'Ollama de ton ordinateur. "
                    "Expose-le via un tunnel https (ex. "
                    "`cloudflared tunnel --url http://localhost:11434`) et colle l'URL "
                    "ci-dessus. Tes messages transitent alors par ce tunnel."
                    if CLOUD_MODE else
                    "**En local :** lance `ollama serve` puis `./start.sh`.\n\n"
                    "**Depuis Streamlit Cloud :** expose ton Ollama local via "
                    "Cloudflare Tunnel (`cloudflared tunnel --url http://localhost:11434`) "
                    "et colle l'URL ci-dessus."
                )

        st.divider()

        # === MODEL SELECTION ===
        st.header("🤖 Model")

        if st.button("🔄 Refresh Models", use_container_width=True):
            try:
                st.session_state.ollama_client.clear_capabilities_cache()
                models = st.session_state.ollama_client.list_models()
                st.session_state.available_models = models
                st.session_state.ollama_connected = True
                st.success(f"Found {len(models)} model(s)")
            except OllamaConnectionError as e:
                st.error(f"Error: {e}")
                st.session_state.ollama_connected = False

        # Model selection
        if st.session_state.available_models:
            models = st.session_state.available_models
            model_names = [m["name"] for m in models]

            current_index = 0
            if st.session_state.selected_model in model_names:
                current_index = model_names.index(st.session_state.selected_model)

            model_labels = {
                name: OllamaClient.format_model_label(name, _get_model_capabilities(name))
                for name in model_names
            }

            new_model = st.selectbox(
                "Select Model",
                model_names,
                index=current_index,
                format_func=lambda name, _labels=model_labels: _labels.get(name, name),
            )

            # Save if model changed
            if new_model != st.session_state.selected_model:
                st.session_state.selected_model = new_model
                save_settings()  # Save selected model
                # Also update the current conversation's model so the switch
                # takes effect immediately (otherwise the conv keeps its original model)
                conv = st.session_state.get("current_conversation")
                if conv and conv.model_name != new_model:
                    st.session_state.conversation_manager.update_conversation(
                        conv.id, model_name=new_model
                    )
                    conv.model_name = new_model
                    st.session_state.loaded_model = None  # Trigger "loading" indicator on next turn
                    st.toast(f"Modèle changé pour cette conversation : {new_model}")

            # Display active model capability badges
            active_caps = _get_model_capabilities(st.session_state.selected_model)
            badges = OllamaClient.get_capability_badges(active_caps)
            if badges:
                st.caption(" • ".join(badges))
            if "vision" in active_caps:
                st.caption("📷 Envoi de photos activé dans la barre de chat")

            # === VOICE & AUDIO (OMNI / TTS / STT) ===
            speech_models = st.session_state.ollama_client.find_speech_models(models)
            audio_models = st.session_state.ollama_client.find_audio_models(models)
            # Always shown: voice can come from an external TTS server even
            # when no Ollama model can speak
            if True:
                settings_mgr = st.session_state.settings_manager
                tts_enabled = bool(settings_mgr.get("tts_enabled", False))
                with st.expander("🎙️ Voix & Audio", expanded=tts_enabled):
                    if "sidebar_tts_enabled" not in st.session_state:
                        st.session_state["sidebar_tts_enabled"] = tts_enabled
                    new_tts_enabled = st.toggle(
                        "🔊 Synthèse vocale (TTS)",
                        key="sidebar_tts_enabled",
                        on_change=_on_tts_toggle_change,
                        help=(
                            "Fait parler le persona via un modèle Ollama vocal (ex. lfm3-omni) "
                            "ou un serveur TTS local dédié (compatible OpenAI)."
                        ),
                    )
                    if new_tts_enabled:
                        _render_tts_settings(settings_mgr, speech_models)

                    if audio_models:
                        st.divider()
                        curr_stt = bool(settings_mgr.get("stt_enabled", True))
                        if "sidebar_stt_enabled" not in st.session_state:
                            st.session_state["sidebar_stt_enabled"] = curr_stt
                        new_stt = st.toggle(
                            "🎙️ Micro dans le chat",
                            key="sidebar_stt_enabled",
                            on_change=_on_stt_toggle_change,
                            help="Active le bouton micro dans la barre de saisie (transcription locale via Ollama).",
                        )

                        if new_stt and len(audio_models) > 1:
                            saved_stt_model = settings_mgr.get("stt_model")
                            auto_stt = (
                                st.session_state.selected_model
                                if st.session_state.selected_model in audio_models
                                else audio_models[0]
                            )
                            stt_choices = [None] + audio_models
                            stt_idx = (
                                stt_choices.index(saved_stt_model)
                                if saved_stt_model in stt_choices
                                else 0
                            )
                            new_stt_model = st.selectbox(
                                "Modèle micro (STT)",
                                options=stt_choices,
                                index=stt_idx,
                                format_func=lambda m: f"✨ Auto ({auto_stt})" if m is None else m,
                                key="sidebar_stt_model",
                            )
                            if new_stt_model != saved_stt_model:
                                settings_mgr.set("stt_model", new_stt_model)
                                settings_mgr.save()

                        # Fluid voice dialogue toggle (auto-send on stop, no Send button)
                        if (speech_models or tts_helpers.tts_engine() == ENGINE_EXTERNAL) and audio_models:
                            st.divider()
                            curr_fluid = bool(settings_mgr.get("fluid_voice_mode", False))
                            if "sidebar_fluid_voice_mode" not in st.session_state:
                                st.session_state["sidebar_fluid_voice_mode"] = curr_fluid
                            st.toggle(
                                "🗣️ Mode Dialogue Fluide",
                                key="sidebar_fluid_voice_mode",
                                on_change=_on_fluid_toggle_change,
                                args=("sidebar_fluid_voice_mode",),
                                help="Parle et arrête l'enregistrement : envoi, réponse et voix automatiques sans cliquer sur Envoyer.",
                            )

        st.divider()

        # === DATABASE STATS ===
        with st.expander("📊 Database", expanded=False):
            if st.button("Refresh Stats"):
                pass  # Will trigger recomputation

            stats = st.session_state.database.get_stats()
            st.metric("Conversations", stats['conversations'])
            st.metric("Messages", stats['messages'])
            st.caption(f"DB Size: {stats['size_mb']:.2f} MB")

        # === USER PROFILE ===
        with st.expander("👤 Mon Profil", expanded=False):
            # User display name
            current_user_name = st.session_state.settings_manager.get('user_name', '')
            new_user_name = st.text_input(
                "Nom affiché",
                value=current_user_name,
                placeholder="Votre nom...",
                key="user_name_input",
            )
            if new_user_name != current_user_name:
                st.session_state.settings_manager.set('user_name', new_user_name)
                st.session_state.settings_manager.save()

            if not CLOUD_MODE:  # writes to shared disk
                # User avatar upload
                user_avatar_rel = st.session_state.settings_manager.get('user_avatar', None)
                if user_avatar_rel:
                    user_avatar_abs = DATA_DIR / user_avatar_rel
                    if user_avatar_abs.exists():
                        st.image(str(user_avatar_abs), width=120, caption="Avatar actuel")

                user_avatar_file = st.file_uploader(
                    "Changer mon avatar",
                    type=AVATAR_ALLOWED_EXTENSIONS,
                    key="user_avatar_upload",
                )
                if user_avatar_file:
                    try:
                        from ui.emotion_manager import save_avatar_image
                        rel_path = save_avatar_image("_user_profile", "default", user_avatar_file)
                        st.session_state.settings_manager.set('user_avatar', rel_path)
                        st.session_state.settings_manager.save()
                        st.success("Avatar mis à jour !")
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))

                if user_avatar_rel:
                    if st.button("🗑️ Supprimer mon avatar", key="remove_user_avatar"):
                        from ui.emotion_manager import remove_avatar_image
                        remove_avatar_image("_user_profile", "default")
                        st.session_state.settings_manager.set('user_avatar', None)
                        st.session_state.settings_manager.save()
                        st.rerun()

        # === SETTINGS ===
        with st.expander("⚙️ Settings", expanded=False):
            st.subheader("Communication Language")

            # Show current persona language if one is selected
            if st.session_state.selected_persona:
                persona_lang = st.session_state.selected_persona.language
                lang_labels = {
                    'auto': 'Auto-detect',
                    'en': 'English',
                    'fr': 'Français',
                    'bilingual': 'Bilingual (EN/FR)'
                }
                st.caption(f"Persona default: **{lang_labels.get(persona_lang, persona_lang)}**")

            # Language preference selector
            current_lang = st.session_state.settings_manager.get('communication_language', 'auto')
            lang_options = {
                'auto': '🌐 Auto (Use persona default)',
                'en': '🇬🇧 English only',
                'fr': '🇫🇷 Français seulement',
                'bilingual': '🌍 Bilingual (EN/FR)'
            }

            lang_index = list(lang_options.keys()).index(current_lang)

            new_lang = st.selectbox(
                "Override Language",
                options=list(lang_options.keys()),
                format_func=lambda x: lang_options[x],
                index=lang_index,
                help="Override the persona's default language"
            )

            # Save if changed
            if new_lang != current_lang:
                st.session_state.settings_manager.set('communication_language', new_lang)
                st.session_state.settings_manager.save()
                st.success(f"Language set to: {lang_options[new_lang]}")

            st.divider()
            st.subheader("Position des avatars")
            current_pos = st.session_state.settings_manager.get('avatar_position', 'left')
            pos_options = {
                'left':        '⬅️ Gauche (persona à gauche)',
                'right':       '➡️ Droite (persona à droite)',
                'alternating': '↔️ Quinconce (alternance)',
            }
            new_pos = st.selectbox(
                "Position",
                options=list(pos_options.keys()),
                format_func=lambda x: pos_options[x],
                index=list(pos_options.keys()).index(current_pos),
            )
            if new_pos != current_pos:
                st.session_state.settings_manager.set('avatar_position', new_pos)
                st.session_state.settings_manager.save()
                st.rerun()

            st.divider()
            conv_mode = st.session_state.settings_manager.get('conversation_mode', False)
            new_conv_mode = st.toggle(
                "💬 Mode Conversation",
                value=conv_mode,
                help="Affiche un seul échange à la fois, face-à-face",
            )
            if new_conv_mode != conv_mode:
                st.session_state.settings_manager.set('conversation_mode', new_conv_mode)
                st.session_state.settings_manager.save()
                st.rerun()

            fluid_mode = bool(st.session_state.settings_manager.get('fluid_voice_mode', False))
            if "settings_fluid_voice_mode" not in st.session_state:
                st.session_state["settings_fluid_voice_mode"] = fluid_mode
            st.toggle(
                "🗣️ Mode Dialogue Fluide (vocal auto)",
                key="settings_fluid_voice_mode",
                on_change=_on_fluid_toggle_change,
                args=("settings_fluid_voice_mode",),
                help="Dialogue vocal mains-libres à la ChatGPT : parle puis arrête le micro, envoi + réponse vocale automatiques (nécessite un modèle Omni/Audio Ollama).",
            )

            st.divider()
            st.subheader("🧠 Mémoire & Contexte")

            mem_comp = bool(st.session_state.settings_manager.get('memory_compression_enabled', True))
            new_mem_comp = st.toggle(
                "🗜️ Compression auto de l'historique",
                value=mem_comp,
                key="settings_memory_compression",
                help="Condense automatiquement les anciens échanges en un résumé évolutif pour garder un contexte léger et rapide.",
            )
            if new_mem_comp != mem_comp:
                st.session_state.settings_manager.set('memory_compression_enabled', new_mem_comp)
                st.session_state.settings_manager.save()

            curr_budget = int(st.session_state.settings_manager.get('max_context_tokens', 3000))
            new_budget = st.slider(
                "Budget contexte (tokens)",
                min_value=1024,
                max_value=12288,
                value=min(max(curr_budget, 1024), 12288),
                step=256,
                key="settings_max_context_tokens",
                help="Limite de tokens envoyés à Ollama (prompt + mémoire + historique récent). 2048–4096 idéal pour petits modèles rapides.",
            )
            if new_budget != curr_budget:
                st.session_state.settings_manager.set('max_context_tokens', new_budget)
                st.session_state.settings_manager.save()

            curr_keep = int(st.session_state.settings_manager.get('recent_exchanges_keep', 6))
            new_keep = st.slider(
                "Échanges récents gardés intacts",
                min_value=3,
                max_value=15,
                value=min(max(curr_keep, 3), 15),
                step=1,
                key="settings_recent_exchanges_keep",
                help="Nombre de derniers échanges conservés mot pour mot avant compression dans la mémoire.",
            )
            if new_keep != curr_keep:
                st.session_state.settings_manager.set('recent_exchanges_keep', new_keep)
                st.session_state.settings_manager.save()

            curr_seed = int(st.session_state.settings_manager.get('generation_seed') or 0)
            new_seed = st.number_input(
                "🎲 Seed de génération (0 = aléatoire)",
                min_value=0,
                max_value=2_147_483_647,
                value=curr_seed,
                step=1,
                key="settings_generation_seed",
                help="Fixe le tirage aléatoire du modèle : même seed + même contexte + mêmes paramètres = même réponse. Utile pour comparer deux variantes d'un message sur un persona.",
            )
            if new_seed != curr_seed:
                st.session_state.settings_manager.set('generation_seed', int(new_seed) or None)
                st.session_state.settings_manager.save()

        # === LOREBOOK DEBUG ===
        if st.session_state.get('injected_lore_debug'):
            with st.expander("📚 Injected Lorebook", expanded=False):
                lore_entries = st.session_state.injected_lore_debug
                if lore_entries:
                    st.caption(f"✅ Matched {len(lore_entries)} entries")
                    for entry in lore_entries:
                        st.markdown(f"**{entry['title']}**")
                        st.caption(f"Priority: {entry['priority']} • ~{entry['tokens']} tokens")
                        st.caption(f"Keywords: {', '.join(entry['keywords'])}")
                        st.divider()
                else:
                    st.caption("ℹ️ No lorebook entries matched")

        # === DEBUG PANEL === (local only: the log file is shared by all visitors)
        if not CLOUD_MODE:
            with st.expander("🐛 Debug", expanded=False):
                st.caption(f"**Log level:** {LOG_LEVEL}")
                log_file = LOGS_DIR / "personadock.log"
                if log_file.exists():
                    st.caption(f"**Log file:** `{log_file}`")
                    col_log1, col_log2 = st.columns(2)
                    with col_log1:
                        if st.button("📋 Voir les logs", key="debug_view_logs", use_container_width=True):
                            try:
                                lines = log_file.read_text(encoding="utf-8").splitlines()
                                st.session_state["_debug_logs"] = "\n".join(lines[-50:])
                            except Exception:
                                st.session_state["_debug_logs"] = "Impossible de lire le fichier log."
                    with col_log2:
                        if st.button("🗑️ Vider les logs", key="debug_clear_logs", use_container_width=True):
                            try:
                                log_file.write_text("", encoding="utf-8")
                                st.session_state.pop("_debug_logs", None)
                                st.success("Logs vidés.")
                            except Exception as e:
                                st.error(str(e))
                    if st.session_state.get("_debug_logs"):
                        st.code(st.session_state["_debug_logs"], language=None)
                else:
                    st.caption("Aucun fichier log pour l'instant.")

                # Current prompt debug
                if st.session_state.get("injected_lore_debug") is not None:
                    st.divider()
                    st.caption(f"**Lore injecté :** {len(st.session_state.injected_lore_debug)} entrée(s)")
                if st.session_state.get("selected_model"):
                    caps_dbg = _get_model_capabilities(st.session_state.selected_model)
                    st.caption(f"**Capacités modèle :** {', '.join(caps_dbg) if caps_dbg else 'aucune'}")
                if st.session_state.get("current_mood"):
                    st.caption(f"**Humeur courante :** {st.session_state.current_mood}")
                if st.session_state.get("messages"):
                    tc_raw = ContextBuilder.estimate_token_count(st.session_state.messages)
                    tc_sent = st.session_state.get("last_context_tokens")
                    max_ctx_dbg = int(st.session_state.settings_manager.get("max_context_tokens", 3000))
                    if tc_sent is not None:
                        st.caption(f"**Contexte envoyé :** ~{tc_sent} / {max_ctx_dbg} tok (brut : ~{tc_raw})")
                    else:
                        st.caption(f"**Tokens historique brut :** ~{tc_raw} (budget : {max_ctx_dbg})")
                    if st.session_state.get("current_conversation"):
                        m_dbg = get_memory_state(st.session_state.current_conversation.options)
                        if m_dbg["summary"]:
                            st.caption(
                                f"**Mémoire compressée :** {m_dbg['summarized_count']} msgs → "
                                f"~{len(m_dbg['summary']) // 4} tok"
                            )

        # === ACTIVE CONVERSATION CONFIG ===
        if st.session_state.current_conversation:
            with st.expander("🎯 Active Configuration", expanded=False):
                conv = st.session_state.current_conversation

                # Rename conversation
                new_title = st.text_input("Rename Conversation", value=conv.title, key="rename_input")
                if st.button("🏷️ Rename"):
                    try:
                        st.session_state.conversation_manager.update_conversation(
                            conversation_id=conv.id,
                            title=new_title
                        )
                        st.session_state.current_conversation.title = new_title
                        load_conversations_for_persona(conv.persona_id)
                        st.success("Renamed!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error: {e}")

                # Delete conversation
                if st.button("🗑️ Delete Conversation", type="secondary"):
                    try:
                        st.session_state.conversation_manager.delete_conversation(conv.id)
                        st.session_state.current_conversation = None
                        st.session_state.messages = []
                        load_conversations_for_persona(conv.persona_id)
                        st.success("Deleted!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error: {e}")


def load_conversations_for_persona(persona_id: str):
    """Load conversations for selected persona"""
    try:
        conversations = st.session_state.conversation_manager.list_conversations(
            persona_id=persona_id,
            archived=False,
            limit=50
        )
        st.session_state.available_conversations = conversations
    except Exception as e:
        st.error(f"Error loading conversations: {e}")
        st.session_state.available_conversations = []


def create_new_conversation():
    """Create a new conversation"""
    try:
        persona = st.session_state.selected_persona
        model = st.session_state.selected_model or "demo"

        # Create conversation
        conv = st.session_state.conversation_manager.create_conversation(
            persona_id=persona.id,
            model_name=model,
            options=persona.get_inference_options()
        )

        # Set as current
        st.session_state.current_conversation = conv
        st.session_state.messages = []

        # Reload conversations list
        load_conversations_for_persona(persona.id)

        st.rerun()

    except Exception as e:
        st.error(f"Error creating conversation: {e}")


def load_conversation(conversation_id: str):
    """Load a conversation and its messages"""
    try:
        # Load conversation
        conv = st.session_state.conversation_manager.get_conversation(conversation_id)
        st.session_state.current_conversation = conv

        # Load messages
        messages = st.session_state.conversation_manager.get_messages(conversation_id)

        # Convert to dict format for display (preserve id, mood, images, audio from metadata)
        st.session_state.messages = []
        for msg in messages:
            entry = {"id": msg.id, "role": msg.role, "content": msg.content}
            meta = (msg.metadata or {}) if hasattr(msg, "metadata") else {}
            if meta.get("mood"):
                entry["mood"] = meta["mood"]
            if meta.get("images"):
                entry["images"] = meta["images"]
            if meta.get("audio"):
                entry["audio"] = meta["audio"]
            st.session_state.messages.append(entry)

        # Reset mood and conversation mode index on conversation change
        st.session_state.current_mood = None
        st.session_state.conv_mode_index = 0

        st.rerun()

    except ConversationNotFoundError as e:
        st.error(f"Conversation not found: {e}")
    except Exception as e:
        st.error(f"Error loading conversation: {e}")


def render_chat():
    """Render main chat interface"""
    # Handle interrupted streaming (partial response saved before rerun)
    if st.session_state.get("partial_response") and st.session_state.current_conversation:
        partial = st.session_state.partial_response
        st.session_state.partial_response = None
        st.session_state.streaming_active = False
        if partial.strip():
            st.session_state.conversation_manager.add_message(
                conversation_id=st.session_state.current_conversation.id,
                role="assistant",
                content=partial + "\n\n*[Génération interrompue]*"
            )
            st.session_state.messages.append({
                "role": "assistant",
                "content": partial + "\n\n*[Génération interrompue]*"
            })

    # Title — compact 2-column header
    col1, col2 = st.columns([4, 1])
    with col1:
        if st.session_state.current_conversation:
            st.markdown(f"<p style='margin:0;padding:0;font-size:0.9rem;opacity:0.75;'>💬 {st.session_state.current_conversation.title}</p>", unsafe_allow_html=True)
        else:
            st.markdown("<p style='margin:0;padding:0;font-size:0.9rem;opacity:0.75;'>💬 Chat</p>", unsafe_allow_html=True)
    with col2:
        if st.session_state.messages:
            max_ctx = int(st.session_state.settings_manager.get("max_context_tokens", 3000))
            mem_state_hdr = (
                get_memory_state(st.session_state.current_conversation.options)
                if st.session_state.current_conversation
                else {"summary": "", "summarized_count": 0}
            )
            recent_keep_hdr = int(st.session_state.settings_manager.get("recent_exchanges_keep", 6)) * 2
            recent_slice = select_recent_window(
                st.session_state.messages,
                mem_state_hdr["summarized_count"],
                recent_keep_hdr,
            )
            active_tokens = (
                ContextBuilder.estimate_token_count(recent_slice)
                + (len(mem_state_hdr["summary"]) // 4)
            )
            mem_badge = " 🧠" if mem_state_hdr["summary"] else ""
            st.caption(f"~{active_tokens} / {max_ctx} tok{mem_badge}")

    # Check prerequisites (allow interactive Demo Mode when Ollama is offline)
    is_demo_mode = not st.session_state.ollama_connected

    if is_demo_mode:
        if CLOUD_MODE:
            st.info(
                "🎭 **Démo en ligne** — Les réponses sont scénarisées : teste Camille Moreau ou NEXUS-7 "
                "(24 avatars d'humeur, lorebook, mode Conversation). Tes échanges restent dans ta session "
                "et disparaissent quand tu la fermes. Le chat réel, le débrief et le panel demandent "
                "un modèle Ollama (installation locale, ou tunnel https dans la sidebar)."
            )
        else:
            st.info(
                "🎭 **Mode Démo interactif** (Ollama non détecté) — Teste Camille Moreau ou NEXUS-7 "
                "(24 avatars d'humeur, lorebook, mode Conversation, éditeur). "
                "Pour tes vrais modèles Vision & Omni, lance Ollama en local ou renseigne son URL dans la sidebar."
            )
    elif not st.session_state.selected_model:
        st.warning("⚠️ **Select a model first** (sidebar →)")
        return

    if not st.session_state.selected_persona:
        st.warning("⚠️ **Select a persona first** (sidebar →)")
        return

    if not st.session_state.current_conversation:
        st.info("📝 **Create or select a conversation** (sidebar →)\n\nClick '➕ New Conversation' to start chatting!")
        if st.button("▶️ Démarrer une conversation", type="primary", key="quick_start_conv"):
            create_new_conversation()
        return

    # Show active configuration
    with st.expander("🎯 Active Configuration", expanded=False):
        conv = st.session_state.current_conversation
        mem_state_cfg = get_memory_state(conv.options)
        raw_tokens = ContextBuilder.estimate_token_count(st.session_state.messages)
        max_ctx_cfg = int(st.session_state.settings_manager.get("max_context_tokens", 3000))
        recent_keep_cfg = int(st.session_state.settings_manager.get("recent_exchanges_keep", 6)) * 2

        st.write(f"**Conversation:** {conv.title}")
        st.write(f"**Persona:** {st.session_state.selected_persona.name}")
        st.write(f"**Model:** {conv.model_name}")
        st.write(
            f"**Messages:** {st.session_state.conversation_manager.get_message_count(conv.id)} "
            f"(~{raw_tokens} tok bruts • budget {max_ctx_cfg} tok)"
        )

        # Evolutionary compressed memory section
        st.divider()
        st.markdown("**🧠 Mémoire évolutive (compression d'historique)**")
        if mem_state_cfg["summary"]:
            st.caption(
                f"{mem_state_cfg['summarized_count']} ancien(s) message(s) condensés en "
                f"~{len(mem_state_cfg['summary']) // 4} tokens :"
            )
            st.info(mem_state_cfg["summary"])
        else:
            st.caption(
                f"Aucune compression encore nécessaire (fenêtre récente : {recent_keep_cfg} messages)."
            )

        mem_col1, mem_col2 = st.columns(2)
        with mem_col1:
            if st.button("🗜️ Compresser maintenant", key="cfg_compress_now", use_container_width=True):
                with st.spinner("Compression de la mémoire en cours..."):
                    new_mem, did_comp = compress_history(
                        st.session_state.messages,
                        mem_state_cfg,
                        recent_keep=recent_keep_cfg,
                        ollama_client=None if is_demo_mode else st.session_state.ollama_client,
                        model_name=None if is_demo_mode else (st.session_state.selected_model or conv.model_name),
                        user_label=st.session_state.settings_manager.get("user_name") or "Utilisateur",
                        persona_label=st.session_state.selected_persona.name,
                        force=True,
                    )
                    if did_comp:
                        conv.options = set_memory_state(conv.options, new_mem)
                        st.session_state.conversation_manager.update_conversation(
                            conv.id, options=conv.options
                        )
                        st.success("Mémoire compressée !")
                        st.rerun()
                    else:
                        st.info("Pas assez d'anciens messages hors fenêtre récente à compresser.")
        with mem_col2:
            if mem_state_cfg["summary"]:
                if st.button("🧹 Vider le résumé", key="cfg_clear_mem", use_container_width=True):
                    conv.options = set_memory_state(
                        conv.options, {"summary": "", "summarized_count": 0}
                    )
                    st.session_state.conversation_manager.update_conversation(
                        conv.id, options=conv.options
                    )
                    st.rerun()

        st.divider()
        # Actions
        col1, col2, col3 = st.columns(3)
        with col1:
            if st.button("🏷️ Rename"):
                st.session_state.show_rename_dialog = True
        with col2:
            if st.button("🔄 Reset contexte", help="Repart d'un contexte vide sans supprimer l'historique"):
                st.session_state.messages = []
                conv.options = set_memory_state(
                    conv.options, {"summary": "", "summarized_count": 0}
                )
                st.session_state.conversation_manager.update_conversation(
                    conv.id, options=conv.options
                )
                st.success("Contexte réinitialisé ! L'historique DB est préservé.")
                st.rerun()
        with col3:
            if st.button("🗑️ Delete"):
                st.session_state.show_delete_dialog = True

    # Out-of-character debrief + conversation export.
    # The slot sits here in the layout but is filled at the END of render_chat,
    # once this run's reply is saved, so the debrief and exports are never stale.
    dbf_slot = st.container()

    def _render_debrief_export():
        with st.expander("📊 Débrief & Export", expanded=False):
            conv = st.session_state.current_conversation
            dbf_persona = st.session_state.selected_persona
            dbf_user_label = st.session_state.settings_manager.get("user_name") or "Interlocuteur"
            # Full history from DB (includes turns hidden by "Reset contexte")
            try:
                db_messages = st.session_state.conversation_manager.get_messages(conv.id)
            except Exception as e:
                db_messages = []
                st.error(f"Lecture de l'historique impossible : {e}")
            dbf_exchanged = [m for m in db_messages if m.role in ("user", "assistant")]
            debrief = get_debrief(conv.options)

            st.caption(
                "Analyse hors personnage de l'échange : compréhension du message, objections, "
                "déclencheurs, scores d'intérêt / confiance / intention et verbatims."
            )
            dbf_col1, dbf_col2 = st.columns(2)
            with dbf_col1:
                dbf_label = "🔁 Régénérer le débrief" if debrief else "🧭 Générer le débrief"
                dbf_disabled = is_demo_mode or len(dbf_exchanged) < 2
                if st.button(dbf_label, key="dbf_generate", disabled=dbf_disabled, use_container_width=True):
                    dbf_model = st.session_state.selected_model or conv.model_name
                    sheet_parts = [dbf_persona.identity or ""]
                    sheet_parts += [
                        f"{e.title} : {e.content}" for e in dbf_persona.get_enabled_lore_entries()
                    ]
                    with st.spinner(f"Analyse de l'échange par `{dbf_model}`…"):
                        try:
                            new_debrief = run_debrief(
                                st.session_state.ollama_client,
                                dbf_model,
                                dbf_persona.name,
                                "\n\n".join(p for p in sheet_parts if p.strip()),
                                [{"role": m.role, "content": m.content} for m in dbf_exchanged],
                                user_label=dbf_user_label,
                            )
                            conv.options = set_debrief(conv.options, new_debrief)
                            st.session_state.conversation_manager.update_conversation(
                                conv.id, options=conv.options
                            )
                            st.rerun()
                        except (ValueError, OllamaConnectionError, OllamaAPIError) as e:
                            st.error(f"Débrief impossible : {e}")
                if is_demo_mode:
                    st.caption("Le débrief nécessite un modèle Ollama connecté.")
                elif len(dbf_exchanged) < 2:
                    st.caption("Il faut au moins un échange complet.")
            with dbf_col2:
                if debrief and st.button("🧹 Effacer le débrief", key="dbf_clear", use_container_width=True):
                    conv.options = set_debrief(conv.options, None)
                    st.session_state.conversation_manager.update_conversation(
                        conv.id, options=conv.options
                    )
                    st.rerun()

            if debrief:
                if debrief.get("message_count") and debrief["message_count"] != len(dbf_exchanged):
                    st.warning(
                        f"Débrief calculé sur {debrief['message_count']} messages ; "
                        f"la conversation en compte {len(dbf_exchanged)}. Régénère-le pour l'actualiser."
                    )
                m1, m2, m3 = st.columns(3)
                for col, key, label in (
                    (m1, "interet", "Intérêt"), (m2, "confiance", "Confiance"), (m3, "intention", "Intention"),
                ):
                    val = debrief.get(key)
                    col.metric(label, f"{val}/10" if val is not None else "n/d")
                if debrief.get("resume"):
                    st.write(debrief["resume"])
                if debrief.get("comprehension"):
                    st.markdown(f"**Compréhension du message :** {debrief['comprehension']}")
                for key, label in (
                    ("objections", "🚧 Objections et freins"),
                    ("declencheurs", "✨ Déclencheurs"),
                    ("recommandations", "🛠️ Recommandations"),
                ):
                    if debrief.get(key):
                        st.markdown(f"**{label}**")
                        st.markdown("\n".join(f"- {x}" for x in debrief[key]))
                if debrief.get("verbatims"):
                    st.markdown("**💬 Verbatims**")
                    for quote in debrief["verbatims"]:
                        st.markdown(f"> {quote}")
                if debrief.get("verbatims_non_verifies"):
                    st.caption(
                        "Citations écartées car introuvables mot pour mot dans l'échange : "
                        + " · ".join(debrief["verbatims_non_verifies"])
                    )
                st.caption(
                    f"Analyse par `{debrief.get('model', '?')}` — persona simulé, "
                    "à recouper avec de vrais retours clients."
                )

            st.divider()
            if dbf_exchanged:
                exp_col1, exp_col2 = st.columns(2)
                with exp_col1:
                    st.download_button(
                        "📥 Exporter en Markdown",
                        data=export_markdown(
                            conv.title, dbf_persona.name, conv.model_name, db_messages,
                            debrief=debrief, user_label=dbf_user_label, created_at=conv.created_at,
                        ),
                        file_name=safe_filename(conv.title, "md"),
                        mime="text/markdown",
                        key="dbf_export_md",
                        use_container_width=True,
                    )
                with exp_col2:
                    st.download_button(
                        "📥 Exporter en CSV",
                        data=export_csv(db_messages, dbf_persona.name, dbf_user_label),
                        file_name=safe_filename(conv.title, "csv"),
                        mime="text/csv",
                        key="dbf_export_csv",
                        use_container_width=True,
                    )
            else:
                st.caption("Rien à exporter pour l'instant.")

    # Rename dialog
    if st.session_state.get("show_rename_dialog"):
        with st.form("rename_form"):
            new_title = st.text_input(
                "New Title",
                value=st.session_state.current_conversation.title
            )
            col1, col2 = st.columns(2)
            with col1:
                if st.form_submit_button("Save"):
                    try:
                        st.session_state.conversation_manager.update_conversation(
                            st.session_state.current_conversation.id,
                            title=new_title
                        )
                        st.session_state.current_conversation.title = new_title
                        load_conversations_for_persona(st.session_state.selected_persona.id)
                        st.session_state.show_rename_dialog = False
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error: {e}")
            with col2:
                if st.form_submit_button("Cancel"):
                    st.session_state.show_rename_dialog = False
                    st.rerun()

    # Delete dialog
    if st.session_state.get("show_delete_dialog"):
        st.warning("⚠️ **Delete this conversation?** This cannot be undone.")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("🗑️ Yes, Delete"):
                try:
                    conv_id = st.session_state.current_conversation.id
                    st.session_state.conversation_manager.delete_conversation(conv_id)
                    st.session_state.current_conversation = None
                    st.session_state.messages = []
                    load_conversations_for_persona(st.session_state.selected_persona.id)
                    st.session_state.show_delete_dialog = False
                    st.rerun()
                except Exception as e:
                    st.error(f"Error: {e}")
        with col2:
            if st.button("Cancel"):
                st.session_state.show_delete_dialog = False
                st.rerun()

    # --- Capture chat input FIRST (before rendering messages) ---
    # This ensures Streamlit processes input, we add to messages, then render all in order
    # Default avatar (no mood) — used as fallback when a message has no mood stored
    default_assistant_avatar = get_assistant_avatar()
    persona_name = st.session_state.selected_persona.name if st.session_state.selected_persona else None
    user_name, user_avatar = get_user_profile()

    # Resolve active model & capabilities
    conv = st.session_state.current_conversation
    active_model = ("demo" if is_demo_mode else (st.session_state.selected_model or conv.model_name))
    if active_model and conv.model_name != active_model and not is_demo_mode:
        try:
            st.session_state.conversation_manager.update_conversation(
                conv.id, model_name=active_model
            )
            conv.model_name = active_model
        except Exception:
            pass
    model_caps = [] if is_demo_mode else _get_model_capabilities(active_model)
    is_vision = True if is_demo_mode else ("vision" in model_caps)
    effective_tts_model = None if is_demo_mode else _get_effective_tts_model()
    effective_stt_model = None if is_demo_mode else _get_effective_stt_model()
    is_stt_ready = bool(
        not is_demo_mode
        and st.session_state.settings_manager.get("stt_enabled", True)
        and effective_stt_model
    )
    fluid_voice_mode = bool(st.session_state.settings_manager.get("fluid_voice_mode", False))
    is_fluid_ready = bool(fluid_voice_mode and effective_stt_model and not is_demo_mode)

    # Check if Mode Dialogue Fluide just finished a voice recording (auto-send, no Send button)
    fluid_audio_payload = (
        st.session_state.pop("_pending_fluid_audio", None) if is_fluid_ready else None
    )

    # Dynamic placeholder reflecting active modalities
    if is_demo_mode:
        _placeholder = "Mode Démo : écris un message ou teste l'envoi d'une photo..."
    elif is_vision and is_stt_ready:
        _placeholder = "Écris un message, joins des photos ou parle au micro..."
    elif is_vision:
        _placeholder = "Écris un message ou joins des photos..."
    elif is_stt_ready:
        _placeholder = "Écris un message ou parle au micro..."
    else:
        _placeholder = "Type a message..."

    # Capture prompt (+ native photo attachment & microphone when supported)
    chat_input_kwargs = {
        "key": f"chat_input_v{int(is_vision)}_a{int(is_stt_ready)}_d{int(is_demo_mode)}",
    }
    if is_vision:
        chat_input_kwargs["accept_file"] = "multiple"
        chat_input_kwargs["file_type"] = CHAT_IMAGE_ALLOWED_EXTENSIONS
    if is_stt_ready:
        chat_input_kwargs["accept_audio"] = True

    chat_submission = st.chat_input(_placeholder, **chat_input_kwargs)

    # If user sent a prompt (and/or photos / voice recording / fluid mic), process BEFORE rendering
    pending_prompt = None
    image_data_list = []
    if chat_submission or fluid_audio_payload is not None:
        persona = st.session_state.selected_persona

        if chat_submission is None:
            prompt_text = ""
            attached_files = []
            attached_audio = None
        elif isinstance(chat_submission, str):
            prompt_text = chat_submission.strip()
            attached_files = []
            attached_audio = None
        else:
            prompt_text = (chat_submission.text or "").strip()
            attached_files = list(chat_submission.files or [])
            attached_audio = getattr(chat_submission, "audio", None)

        # Process voice input (STT via local Ollama audio model)
        user_audio_rel_path = None
        raw_audio = None
        audio_filename = "recording.wav"
        if fluid_audio_payload is not None:
            raw_audio = fluid_audio_payload.get("bytes")
            audio_filename = fluid_audio_payload.get("name", "recording.wav")
        elif attached_audio is not None:
            if hasattr(attached_audio, "seek"):
                attached_audio.seek(0)
            raw_audio = attached_audio.read()
            audio_filename = getattr(attached_audio, "name", "recording.wav") or "recording.wav"

        if raw_audio and effective_stt_model:
            try:
                user_audio_rel_path = save_chat_audio(
                    conv.id, raw_audio, ext="wav", prefix="usr"
                )
                with st.spinner("🎙️ Transcription vocale en cours..."):
                    transcript = st.session_state.ollama_client.transcribe_audio(
                        model=effective_stt_model,
                        audio_bytes=raw_audio,
                        filename=audio_filename,
                    )
                if transcript:
                    prompt_text = f"{prompt_text}\n{transcript}".strip() if prompt_text else transcript
                else:
                    st.warning("Aucune parole détectée dans l'enregistrement.")
            except Exception as e:
                st.error(f"Erreur transcription audio : {e}")

        # Process uploaded images (validate, orient, resize, persist to data/media)
        saved_rel_paths = []
        for uploaded_file in attached_files:
            try:
                saved = save_chat_image(conv.id, uploaded_file)
                saved_rel_paths.append(saved["rel_path"])
                image_data_list.append(saved["base64"])
            except Exception as e:
                st.error(f"Erreur image `{getattr(uploaded_file, 'name', '')}` : {e}")
                continue

        # Allow sending photo(s) without typing a caption
        if not prompt_text and saved_rel_paths:
            prompt_text = (
                "Que vois-tu sur cette image ?"
                if len(saved_rel_paths) == 1
                else "Que vois-tu sur ces images ?"
            )

        if prompt_text:
            user_metadata = {}
            if saved_rel_paths:
                user_metadata["images"] = saved_rel_paths
            if user_audio_rel_path:
                user_metadata["audio"] = user_audio_rel_path

            # Save user message to DB (with persisted image/audio paths in metadata)
            try:
                saved_user_msg = st.session_state.conversation_manager.add_message(
                    conversation_id=conv.id,
                    role="user",
                    content=prompt_text,
                    metadata=user_metadata or None,
                )
            except Exception as e:
                st.error(f"Error saving message: {e}")
                return

            # Add user message to history so it renders cleanly (normal + conv mode)
            user_msg = {"id": saved_user_msg.id, "role": "user", "content": prompt_text}
            if saved_rel_paths:
                user_msg["images"] = saved_rel_paths
            if user_audio_rel_path:
                user_msg["audio"] = user_audio_rel_path
            st.session_state.messages.append(user_msg)
            st.session_state.conv_mode_index = 0  # Jump to latest on new message
            pending_prompt = prompt_text  # Mark that we need to generate a response
            _log.info(
                f"User message sent (conv={conv.id}, len={len(prompt_text)}, "
                f"images={len(saved_rel_paths)}, voice={bool(user_audio_rel_path)})"
            )

    avatar_position = st.session_state.settings_manager.get('avatar_position', 'left')

    def _avatar_col(avatar, mood_label, name, mood=None, key_suffix="col", living=False):
        """Render avatar image (living on active message, mood-aura on all) + mood label + name."""
        if avatar:
            _render_living_avatar(avatar, mood, key_suffix=key_suffix, width=150, living=living)
        if mood_label:
            st.caption(f"_{mood_label}_")
        if name:
            st.caption(name)

    # One-shot autoplay path (used when clicking "🔊 Écouter" on an existing message)
    _autoplay_target = st.session_state.pop("_autoplay_audio", None)

    def _render_tts_control(msg_dict: dict, btn_key: str):
        """Render audio player for an assistant message, or an on-demand listen button."""
        audio_path = msg_dict.get("audio")
        if audio_path:
            _render_message_audio(audio_path, autoplay=(audio_path == _autoplay_target))
        elif effective_tts_model and msg_dict.get("content"):
            if st.button("🔊 Écouter", key=btn_key, help=f"Synthèse vocale via {tts_helpers.tts_engine_label()}"):
                with st.spinner("🔊 Synthèse vocale..."):
                    try:
                        rel_audio = _synthesize_and_save_audio(
                            conv.id,
                            msg_dict["content"],
                            st.session_state.selected_persona,
                            message_id=msg_dict.get("id"),
                        )
                        if rel_audio:
                            msg_dict["audio"] = rel_audio
                            st.session_state["_autoplay_audio"] = rel_audio
                            st.rerun()
                        else:
                            st.info("Aucun dialogue à prononcer dans ce message.")
                    except Exception as e:
                        st.error(f"Erreur TTS : {e}")

    def _render_message(role, content, images=None, assistant_idx=0, mood=None, msg_idx=0, msg_dict=None, is_latest_asst=False):
        """Render a chat message with per-message avatar (mood-aware) and media."""
        msg_obj = msg_dict or {"role": role, "content": content}
        if role == "assistant":
            msg_avatar = get_assistant_avatar(mood) or default_assistant_avatar
            mood_label = mood.replace("_", " ") if mood else None

            if avatar_position == 'right':
                _on_left = False
            elif avatar_position == 'alternating':
                _on_left = (assistant_idx % 2 == 0)
            else:
                _on_left = True

            with st.chat_message("assistant", avatar=_BLANK_AVATAR):
                if msg_avatar or persona_name:
                    if _on_left:
                        col_img, col_text = st.columns([1, 5])
                        with col_img:
                            _avatar_col(
                                msg_avatar, mood_label, persona_name,
                                mood=mood, key_suffix=f"norm_{msg_idx}", living=is_latest_asst,
                            )
                        with col_text:
                            st.markdown(emphasize_speech(content))
                            _render_message_images(images, f"asst_{msg_idx}")
                            _render_tts_control(msg_obj, f"tts_norm_{msg_idx}")
                    else:
                        col_text, col_img = st.columns([5, 1])
                        with col_text:
                            st.markdown(emphasize_speech(content))
                            _render_message_images(images, f"asst_{msg_idx}")
                            _render_tts_control(msg_obj, f"tts_norm_{msg_idx}")
                        with col_img:
                            _avatar_col(
                                msg_avatar, mood_label, persona_name,
                                mood=mood, key_suffix=f"norm_{msg_idx}", living=is_latest_asst,
                            )
                else:
                    st.markdown(emphasize_speech(content))
                    _render_message_images(images, f"asst_{msg_idx}")
                    _render_tts_control(msg_obj, f"tts_norm_{msg_idx}")

        elif role == "user":
            _user_on_right = (avatar_position != 'right')
            with st.chat_message("user", avatar=_BLANK_AVATAR):
                if user_avatar or user_name:
                    if _user_on_right:
                        col_text, col_img = st.columns([5, 1])
                        with col_text:
                            st.markdown(content)
                            _render_message_images(images, f"usr_{msg_idx}")
                            _render_message_audio(msg_obj.get("audio"), autoplay=False)
                        with col_img:
                            if user_avatar:
                                st.image(user_avatar, width=150)
                            if user_name:
                                st.caption(user_name)
                    else:
                        col_img, col_text = st.columns([1, 5])
                        with col_img:
                            if user_avatar:
                                st.image(user_avatar, width=150)
                            if user_name:
                                st.caption(user_name)
                        with col_text:
                            st.markdown(content)
                            _render_message_images(images, f"usr_{msg_idx}")
                            _render_message_audio(msg_obj.get("audio"), autoplay=False)
                else:
                    st.markdown(content)
                    _render_message_images(images, f"usr_{msg_idx}")
                    _render_message_audio(msg_obj.get("audio"), autoplay=False)
        else:
            with st.chat_message(role):
                st.markdown(content)

    # --- Build list of exchanges: [(user_msg_or_None, assistant_msg_or_None), ...] ---
    _exchanges = []
    _pending_user = None
    for _m in st.session_state.messages:
        if _m["role"] == "system":
            continue
        if _m["role"] == "user":
            if _pending_user is not None:
                _exchanges.append((_pending_user, None))
            _pending_user = _m
        elif _m["role"] == "assistant":
            if _pending_user is not None:
                _exchanges.append((_pending_user, _m))
                _pending_user = None
            else:
                # Standalone assistant greeting (e.g. starter demo welcome)
                _exchanges.append((None, _m))
    if _pending_user is not None:
        _exchanges.append((_pending_user, None))

    conv_mode = st.session_state.settings_manager.get('conversation_mode', False)

    # Initialise before branching so both paths can reference these safely
    _conv_stream_placeholder = None
    _conv_audio_placeholder = None
    _mood_placeholder = None
    _conv_avatar_placeholder = None
    _ai_render = 0

    if conv_mode and _exchanges:
        # Reset index to 0 (latest) when a new message arrives
        if st.session_state.conv_mode_index > len(_exchanges) - 1:
            st.session_state.conv_mode_index = 0

        total = len(_exchanges)
        # index 0 = latest exchange
        view_idx = total - 1 - st.session_state.conv_mode_index
        user_msg, asst_msg = _exchanges[view_idx]
        asst_mood = asst_msg.get("mood") if asst_msg else None
        msg_avatar = get_assistant_avatar(asst_mood) or default_assistant_avatar

        # Navigation bar
        nav_col1, nav_col2, nav_col3 = st.columns([1, 3, 1])
        with nav_col1:
            if st.button("◀", disabled=(st.session_state.conv_mode_index >= total - 1),
                         help="Échange précédent", use_container_width=True):
                st.session_state.conv_mode_index += 1
                st.rerun()
        with nav_col2:
            st.caption(f"Échange {total - st.session_state.conv_mode_index} / {total}")
        with nav_col3:
            if st.button("▶", disabled=(st.session_state.conv_mode_index <= 0),
                         help="Échange suivant", use_container_width=True):
                st.session_state.conv_mode_index -= 1
                st.rerun()

        # Layout: [user photo] | [dialogue centre] | [persona photo]
        col_left, col_mid, col_right = st.columns([1, 3, 1])

        with col_left:
            if user_avatar:
                st.image(user_avatar, width=150)
            st.caption(user_name or "Vous")

        with col_right:
            # Avatar gets a placeholder so it can be swapped after mood detection
            _avatar_placeholder = st.empty()
            if msg_avatar:
                with _avatar_placeholder.container():
                    _render_living_avatar(
                        msg_avatar,
                        asst_mood,
                        key_suffix=f"conv_{view_idx}",
                        width=150,
                        speaking=bool(pending_prompt),
                    )
            if persona_name:
                st.caption(persona_name)
            if asst_mood:
                st.caption(f"*{asst_mood.replace('_', ' ')}*")
            elif pending_prompt:
                # Will be filled after streaming completes
                _mood_placeholder = st.empty()
                _conv_avatar_placeholder = _avatar_placeholder

        with col_mid:
            # User message (optional when exchange is a standalone starter greeting)
            if user_msg is not None:
                st.markdown(
                    f"<div style='padding: 10px 14px; "
                    f"background: rgba(255,255,255,0.05); border-radius: 10px; "
                    f"border-left: 3px solid #666; margin-bottom: 12px;'>"
                    f"{speech_to_html(user_msg['content'], emphasize=False)}</div>",
                    unsafe_allow_html=True
                )
                _render_message_images(user_msg.get("images"), f"conv_usr_{view_idx}")
                _render_message_audio(user_msg.get("audio"), autoplay=False)
            # Assistant message or streaming placeholder
            if asst_msg:
                st.markdown(
                    f"<div style='padding: 10px 14px; "
                    f"background: rgba(255,255,255,0.05); border-radius: 10px; "
                    f"border-right: 3px solid #4a9eff; margin-top: 4px;'>"
                    f"{speech_to_html(asst_msg['content'])}</div>",
                    unsafe_allow_html=True
                )
                _render_message_images(asst_msg.get("images"), f"conv_asst_{view_idx}")
                _render_tts_control(asst_msg, f"tts_conv_{view_idx}")
            elif pending_prompt:
                # Streaming will write here, followed by live TTS player
                _conv_stream_placeholder = st.empty()
                _conv_audio_placeholder = st.empty()
            else:
                st.caption("_(en attente de réponse...)_")

    else:
        # --- Normal mode: display ALL messages (latest assistant avatar is living) ---
        _last_asst_idx = max(
            (i for i, m in enumerate(st.session_state.messages) if m.get("role") == "assistant"),
            default=-1,
        )
        for _msg_idx, message in enumerate(st.session_state.messages):
            role = message["role"]
            if role == "system":
                continue
            _render_message(
                role,
                message["content"],
                message.get("images"),
                assistant_idx=_ai_render,
                mood=message.get("mood"),
                msg_idx=_msg_idx,
                msg_dict=message,
                is_latest_asst=(_msg_idx == _last_asst_idx and not pending_prompt),
            )
            if role == "assistant":
                _ai_render += 1

    # --- Generate and stream assistant response if user just sent a prompt ---
    if pending_prompt:
        persona = st.session_state.selected_persona
        conv = st.session_state.current_conversation

        try:
            history_before_turn = st.session_state.messages[:-1]
            is_first = len(history_before_turn) == 0
            user_lang = st.session_state.settings_manager.get('communication_language', 'auto')
            max_context_tokens = int(st.session_state.settings_manager.get('max_context_tokens', 3000))
            recent_keep = int(st.session_state.settings_manager.get('recent_exchanges_keep', 6)) * 2
            mem_comp_enabled = bool(
                st.session_state.settings_manager.get('memory_compression_enabled', True)
            )

            # Memory compression + prompt assembly. Recent messages that do not fit
            # the token budget are folded into the rolling summary, never dropped.
            memory_state = get_memory_state(conv.options)
            messages_for_ollama, injected_lore, memory_state, memory_changed = prepare_turn_context(
                persona,
                history_before_turn,
                pending_prompt,
                memory_state,
                max_context_tokens=max_context_tokens,
                recent_keep=recent_keep,
                compression_enabled=mem_comp_enabled,
                user_language=user_lang,
                ollama_client=None if is_demo_mode else st.session_state.ollama_client,
                model_name=None if is_demo_mode else active_model,
                user_label=user_name or "Utilisateur",
            )
            if memory_changed:
                conv.options = set_memory_state(conv.options, memory_state)
                try:
                    st.session_state.conversation_manager.update_conversation(
                        conv.id, options=conv.options
                    )
                except Exception as e:
                    _log.warning(f"Failed to persist compressed memory: {e}")

            st.session_state.injected_lore_debug = injected_lore
            st.session_state.last_context_tokens = ContextBuilder.estimate_token_count(messages_for_ollama)

            from config import STREAMING_ENABLED

            # --- Resolve streaming container ---
            # Conv mode: stream directly into col_mid placeholder (no avatar block rendered)
            # Normal mode: wrap in st.chat_message with avatar columns
            def _detect_repetition(text: str) -> bool:
                if len(text) < REPETITION_WINDOW * 2:
                    return False
                window = text[-REPETITION_WINDOW:]
                search_zone = text[-(REPETITION_WINDOW * (REPETITION_THRESHOLD + 1)):]
                return search_zone.count(window) >= REPETITION_THRESHOLD

            generation_trace: dict = {}

            def _run_streaming(container):
                """Run the streaming generation inside the given container."""
                images_for_api = image_data_list if image_data_list else None
                chat_options, _trace = build_chat_options(
                    conv.options,
                    active_model,
                    max_context_tokens,
                    user_name=user_name,
                    seed=st.session_state.settings_manager.get("generation_seed"),
                )
                # Trace of what produced this reply (stored with the message)
                generation_trace.update(_trace)

                if is_demo_mode:
                    response_generator = DemoResponder.stream_response(
                        persona=persona,
                        user_message=pending_prompt,
                        matched_lore=injected_lore,
                        has_images=bool(images_for_api),
                    )
                else:
                    response_generator = st.session_state.ollama_client.chat(
                        model=active_model,
                        messages=messages_for_ollama,
                        options=chat_options,
                        stream=STREAMING_ENABLED,
                        images=images_for_api
                    )

                with container:
                    if STREAMING_ENABLED or is_demo_mode:
                        full_response = ""
                        response_placeholder = st.empty()
                        st.session_state.streaming_active = True
                        if not is_demo_mode:
                            st.caption("⏹️ Cliquez n'importe où pour arrêter la génération")
                            if st.session_state.get("loaded_model") != active_model:
                                response_placeholder.markdown(
                                    f"🔄 *Chargement du modèle `{active_model}` en mémoire…*"
                                )
                        try:
                            for token in response_generator:
                                if not full_response and not is_demo_mode:
                                    st.session_state.loaded_model = active_model
                                full_response += token
                                st.session_state.partial_response = full_response
                                response_placeholder.markdown(emphasize_speech(full_response) + "▌")
                                if _detect_repetition(full_response):
                                    full_response += "\n\n*[Répétition détectée — génération arrêtée]*"
                                    break
                            st.session_state.partial_response = None
                            st.session_state.streaming_active = False
                            response_placeholder.markdown(emphasize_speech(full_response))
                            return full_response
                        except Exception as e:
                            st.session_state.streaming_active = False
                            st.session_state.partial_response = None
                            st.error(f"Streaming interrupted: {str(e)}")
                            resp = full_response if full_response else "[Streaming error]"
                            response_placeholder.markdown(emphasize_speech(resp))
                            return resp
                    else:
                        st.markdown(emphasize_speech(response_generator))
                        return response_generator

            _live_audio_placeholder = None
            _live_avatar_placeholder = _conv_avatar_placeholder
            _live_mood_placeholder = _mood_placeholder
            if _conv_stream_placeholder is not None:
                # Conv mode: no chat_message wrapper, stream into col_mid
                response = _run_streaming(_conv_stream_placeholder)
                _live_audio_placeholder = _conv_audio_placeholder
            else:
                # Normal mode: chat_message wrapper with living avatar placeholders (swaps on mood!)
                if avatar_position == 'right':
                    _stream_on_left = False
                elif avatar_position == 'alternating':
                    _stream_on_left = (_ai_render % 2 == 0)
                else:
                    _stream_on_left = True

                with st.chat_message("assistant", avatar=_BLANK_AVATAR):
                    _stream_avatar = default_assistant_avatar
                    if _stream_avatar or persona_name:
                        if _stream_on_left:
                            col_img, col_text = st.columns([1, 5])
                        else:
                            col_text, col_img = st.columns([5, 1])

                        with col_img:
                            _live_avatar_placeholder = st.empty()
                            if _stream_avatar:
                                with _live_avatar_placeholder.container():
                                    _render_living_avatar(
                                        _stream_avatar,
                                        None,
                                        key_suffix=f"norm_stream_{len(st.session_state.messages)}",
                                        width=150,
                                        speaking=True,
                                        living=True,
                                    )
                            _live_mood_placeholder = st.empty()
                            if persona_name:
                                st.caption(persona_name)

                        response = _run_streaming(col_text)
                        with col_text:
                            _live_audio_placeholder = st.empty()
                    else:
                        response = _run_streaming(st.container())
                        _live_audio_placeholder = st.empty()

            # Detect mood from response — stored per message
            detected_mood = None
            if MOOD_DETECTION_ENABLED and response:
                from ui.emotion_manager import get_existing_moods
                available = get_existing_moods(persona)
                if available:
                    detected_mood = detect_mood(response, available_moods=available)

            # Update avatar & mood label in BOTH Conversation Mode and Normal Mode!
            tts_will_speak = bool(
                st.session_state.settings_manager.get("tts_enabled", False)
                and effective_tts_model
                and not is_demo_mode
            )
            if _live_mood_placeholder is not None and detected_mood:
                _live_mood_placeholder.caption(f"*{detected_mood.replace('_', ' ')}*")
            if _live_avatar_placeholder is not None:
                final_avatar = (
                    get_assistant_avatar(detected_mood)
                    if detected_mood
                    else default_assistant_avatar
                ) or default_assistant_avatar
                if final_avatar:
                    with _live_avatar_placeholder.container():
                        _render_living_avatar(
                            final_avatar,
                            detected_mood,
                            key_suffix=f"live_done_{len(st.session_state.messages)}",
                            width=150,
                            speaking=tts_will_speak,
                            living=True,
                        )

            # Synthesize voice (TTS) if enabled and a speech model is available
            audio_rel_path = None
            tts_enabled = bool(st.session_state.settings_manager.get("tts_enabled", False))
            if tts_enabled and effective_tts_model and response and response != "[Streaming error]":
                tts_autoplay = bool(st.session_state.settings_manager.get("tts_autoplay", True))
                if _live_audio_placeholder is not None:
                    _live_audio_placeholder.caption("🔊 *Synthèse vocale en cours…*")
                try:
                    audio_rel_path = _synthesize_and_save_audio(
                        conv.id,
                        response,
                        persona,
                    )
                    if audio_rel_path and _live_audio_placeholder is not None:
                        abs_audio = resolve_media_path(audio_rel_path)
                        if abs_audio:
                            with _live_audio_placeholder.container():
                                st.audio(
                                    str(abs_audio),
                                    format=audio_mime_for_path(abs_audio),
                                    autoplay=tts_autoplay,
                                )
                    elif _live_audio_placeholder is not None:
                        _live_audio_placeholder.empty()
                except Exception as e:
                    _log.warning(f"TTS generation failed: {e}")
                    if _live_audio_placeholder is not None:
                        _live_audio_placeholder.warning(f"Synthèse vocale indisponible : {e}")

            # Save response to DB (with mood + audio metadata for persistence)
            asst_metadata = {}
            if detected_mood:
                asst_metadata["mood"] = detected_mood
            if audio_rel_path:
                asst_metadata["audio"] = audio_rel_path
            if generation_trace:
                asst_metadata["gen"] = generation_trace

            saved_asst_msg = st.session_state.conversation_manager.add_message(
                conversation_id=conv.id,
                role="assistant",
                content=response,
                metadata=asst_metadata or None,
            )
            msg = {"id": saved_asst_msg.id, "role": "assistant", "content": response}
            if detected_mood:
                msg["mood"] = detected_mood
            if audio_rel_path:
                msg["audio"] = audio_rel_path
            st.session_state.messages.append(msg)
            _log.info(
                f"Assistant response saved (mood={detected_mood}, "
                f"audio={bool(audio_rel_path)}, len={len(response)})"
            )

        except OllamaConnectionError as e:
            _log.error(f"Ollama connection error: {e}")
            st.error(f"❌ **Connection Error**\n\n{e}")
        except OllamaAPIError as e:
            st.error(f"❌ **API Error**\n\n{e}")
        except Exception as e:
            st.error(f"❌ **Unexpected Error**\n\n{e}")

    # --- Mode Dialogue Fluide: auto-send microphone bar (no Send button) ---
    if is_fluid_ready:
        st.divider()
        f_col1, f_col2 = st.columns([2, 3])
        with f_col1:
            st.markdown("🗣️ **Mode Dialogue Fluide actif**")
            st.caption(
                f"Micro (`{effective_stt_model}`) → envoi & réponse vocale automatiques dès l'arrêt."
            )
        with f_col2:
            _active_mic_key = f"fluid_mic_{st.session_state.fluid_mic_counter}"
            st.audio_input(
                "🎙️ Parle au persona — envoi automatique à l'arrêt",
                sample_rate=16000,
                key=_active_mic_key,
                on_change=_on_fluid_audio_captured,
                args=(_active_mic_key,),
                label_visibility="collapsed",
            )
    elif fluid_voice_mode and is_demo_mode:
        st.caption("🗣️ Mode Dialogue Fluide disponible dès que ton Ollama local (`lfm3-omni`) est connecté.")

    with dbf_slot:
        _render_debrief_export()


def main():
    """Main application entry point"""
    init_session_state()

    # Layout: sidebar + main content with tabs
    render_sidebar()

    if CLOUD_MODE:
        # Public deployment: personas live on shared disk, so the editor is not exposed
        tab_chat, tab_panel, tab_about = st.tabs(["💬 Chat", "👥 Panel", "ℹ️ À propos"])
    else:
        tab_chat, tab_panel, tab_editor = st.tabs(["💬 Chat", "👥 Panel", "🎨 Persona Editor"])

    with tab_chat:
        render_chat()

    with tab_panel:
        render_panel()

    if CLOUD_MODE:
        with tab_about:
            st.subheader("ℹ️ À propos de cette démo")
            st.markdown(
                f"**PersonaDock v{APP_VERSION}** — personas dynamiques pour tester des dialogues "
                "et des messages marketing avec des modèles locaux (Ollama).\n\n"
                "- Cette démo en ligne tourne sans modèle : les réponses sont scénarisées.\n"
                "- Chaque visiteur a sa propre session ; rien n'est conservé à la fermeture.\n"
                "- L'éditeur de personas, les avatars personnalisés, la voix, le débrief et le panel "
                "sont disponibles dans la version installée en local."
            )
    else:
        with tab_editor:
            render_persona_editor()


if __name__ == "__main__":
    main()

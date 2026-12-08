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
from core.media_manager import save_chat_image, save_chat_audio, resolve_media_path
from core.exceptions import (
    OllamaConnectionError,
    OllamaAPIError,
    PersonaNotFoundError,
    ConversationNotFoundError
)
from persona.manager import PersonaManager
from persona.models import Persona
from conversation.manager import ConversationManager
from conversation.context_builder import ContextBuilder
from ui.persona_editor import render_persona_editor
from ui.emotion_manager import get_avatar_path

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
/* Mood avatar load animation */
@keyframes moodReveal {
    0%   { opacity: 0; transform: scale(0.88); filter: blur(4px); }
    60%  { opacity: 1; filter: blur(0px); }
    100% { opacity: 1; transform: scale(1); filter: blur(0px); }
}
[data-testid="stImage"] img {
    animation: moodReveal 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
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
    """Resolve the active TTS model (explicit override, active model if speech-capable, or first installed)."""
    client = st.session_state.get("ollama_client")
    models = st.session_state.get("available_models", [])
    if not client or not models:
        return None

    speech_models = client.find_speech_models(models)
    if not speech_models:
        return None

    settings = st.session_state.get("settings_manager")
    saved = settings.get("tts_model") if settings else None
    if saved and saved in speech_models:
        return saved

    active = st.session_state.get("selected_model")
    if active and active in speech_models:
        return active

    return speech_models[0]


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
    """Pick the voice name: global override if set, else persona voice, else 'default'."""
    settings = st.session_state.get("settings_manager")
    global_voice = settings.get("tts_voice", "auto") if settings else "auto"
    if global_voice and global_voice != "auto":
        return global_voice
    if persona and isinstance(persona.voice, dict):
        p_voice = persona.voice.get("voice")
        if p_voice:
            return p_voice
    return "default"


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
    """Generate TTS audio via Ollama, persist WAV on disk, and update DB metadata."""
    tts_model = _get_effective_tts_model()
    if not tts_model:
        return None

    skip_actions = _resolve_tts_skip_actions(persona)
    spoken_text = OllamaClient.prepare_text_for_tts(text, skip_actions=skip_actions)
    if not spoken_text:
        return None

    voice = _resolve_tts_voice(persona)
    wav_bytes = st.session_state.ollama_client.text_to_speech(
        model=tts_model,
        text=spoken_text,
        voice=voice,
    )
    if not wav_bytes:
        return None

    rel_path = save_chat_audio(conversation_id, wav_bytes, ext="wav", prefix="aud")
    if message_id is not None:
        try:
            st.session_state.conversation_manager.update_message_metadata(
                message_id, {"audio": rel_path}
            )
        except Exception as e:
            _log.warning(f"Failed to persist audio metadata for message {message_id}: {e}")
    return rel_path


def _render_message_audio(audio_rel_path: str | None, autoplay: bool = False) -> None:
    """Render an audio player if a persisted audio file exists."""
    if not audio_rel_path:
        return
    abs_path = resolve_media_path(audio_rel_path)
    if abs_path:
        st.audio(str(abs_path), format="audio/wav", autoplay=autoplay)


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
    if "ollama_client" not in st.session_state:
        st.session_state.ollama_client = OllamaClient(OLLAMA_BASE_URL)

    if "persona_manager" not in st.session_state:
        st.session_state.persona_manager = PersonaManager(PERSONAS_DIR)

    if "database" not in st.session_state:
        db = Database(DB_PATH)
        db.connect()
        st.session_state.database = db

    if "conversation_manager" not in st.session_state:
        st.session_state.conversation_manager = ConversationManager(st.session_state.database)

    # Initialize settings manager
    if "settings_manager" not in st.session_state:
        st.session_state.settings_manager = SettingsManager(SETTINGS_PATH)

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


    # Load saved settings on first run
    if "settings_loaded" not in st.session_state:
        load_saved_settings()
        st.session_state.settings_loaded = True


def load_saved_settings():
    """Load and apply saved user settings"""
    settings = st.session_state.settings_manager

    # Auto-test Ollama connection if enabled
    if settings.get('auto_test_connection', True):
        connected = st.session_state.ollama_client.test_connection()
        st.session_state.ollama_connected = connected

        # Auto-load models if connected
        if connected:
            try:
                models = st.session_state.ollama_client.list_models()
                st.session_state.available_models = models
            except Exception:
                pass  # Silent fail, user can manually refresh

    # Load saved model
    saved_model = settings.get('selected_model')
    if saved_model:
        st.session_state.selected_model = saved_model

    # Load personas
    try:
        personas = st.session_state.persona_manager.list_personas(include_cache=False)
        st.session_state.available_personas = personas

        # Load saved persona by ID
        saved_persona_id = settings.get('selected_persona_id')
        if saved_persona_id and personas:
            for persona in personas:
                if persona.id == saved_persona_id:
                    st.session_state.selected_persona = persona
                    # Load conversations for this persona
                    load_conversations_for_persona(persona.id)
                    break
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
                load_conversations_for_persona(new_persona.id)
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
            if st.session_state.selected_persona and st.session_state.selected_model:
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

        if st.button("Test Connection", use_container_width=True):
            with st.spinner("Testing..."):
                connected = st.session_state.ollama_client.test_connection()
                st.session_state.ollama_connected = connected

                if connected:
                    st.success("✅ Connected")
                    _log.info("Ollama connection successful")
                else:
                    st.error("❌ Not connected")
                    _log.warning("Ollama connection failed")

        # Connection status
        if st.session_state.ollama_connected:
            st.success("● Connected")
        else:
            st.warning("● Not connected")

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

            new_model = st.selectbox(
                "Select Model",
                model_names,
                index=current_index,
                format_func=lambda name: OllamaClient.format_model_label(
                    name, _get_model_capabilities(name)
                ),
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
            if speech_models or audio_models:
                settings_mgr = st.session_state.settings_manager
                tts_enabled = bool(settings_mgr.get("tts_enabled", False))
                with st.expander("🎙️ Voix & Audio", expanded=tts_enabled):
                    if speech_models:
                        new_tts_enabled = st.toggle(
                            "🔊 Synthèse vocale (TTS)",
                            value=tts_enabled,
                            key="sidebar_tts_enabled",
                            help="Fait parler le persona via un modèle Ollama vocal (ex. lfm3-omni).",
                        )
                        if new_tts_enabled != tts_enabled:
                            settings_mgr.set("tts_enabled", new_tts_enabled)
                            settings_mgr.save()
                            st.rerun()

                        if new_tts_enabled:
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
                                settings_mgr.set("tts_model", new_tts_model)
                                settings_mgr.save()

                            eff_tts_model = new_tts_model or auto_tts
                            voices = st.session_state.ollama_client.get_model_voices(eff_tts_model)
                            current_voice = settings_mgr.get("tts_voice", "auto")
                            voice_choices = ["auto"] + [v for v in voices if v != "auto"]
                            if current_voice not in voice_choices:
                                voice_choices.append(current_voice)
                            persona_v = (
                                st.session_state.selected_persona.voice.get("voice", "default")
                                if st.session_state.selected_persona
                                and isinstance(st.session_state.selected_persona.voice, dict)
                                else "default"
                            )
                            new_voice = st.selectbox(
                                "Voix",
                                options=voice_choices,
                                index=voice_choices.index(current_voice),
                                format_func=lambda v: f"🎭 Persona ({persona_v})" if v == "auto" else v,
                                key="sidebar_tts_voice",
                            )
                            if new_voice != current_voice:
                                settings_mgr.set("tts_voice", new_voice)
                                settings_mgr.save()

                            curr_autoplay = bool(settings_mgr.get("tts_autoplay", True))
                            new_autoplay = st.toggle(
                                "Lecture automatique",
                                value=curr_autoplay,
                                key="sidebar_tts_autoplay",
                            )
                            if new_autoplay != curr_autoplay:
                                settings_mgr.set("tts_autoplay", new_autoplay)
                                settings_mgr.save()

                            curr_skip = bool(settings_mgr.get("tts_skip_actions", True))
                            new_skip = st.toggle(
                                "Ignorer les *actions*",
                                value=curr_skip,
                                key="sidebar_tts_skip_actions",
                                help="Ne lit que les dialogues, sans les didascalies entre astérisques.",
                            )
                            if new_skip != curr_skip:
                                settings_mgr.set("tts_skip_actions", new_skip)
                                settings_mgr.save()

                    if audio_models:
                        if speech_models:
                            st.divider()
                        curr_stt = bool(settings_mgr.get("stt_enabled", True))
                        new_stt = st.toggle(
                            "🎙️ Micro dans le chat",
                            value=curr_stt,
                            key="sidebar_stt_enabled",
                            help="Active le bouton micro dans la barre de saisie (transcription locale via Ollama).",
                        )
                        if new_stt != curr_stt:
                            settings_mgr.set("stt_enabled", new_stt)
                            settings_mgr.save()
                            st.rerun()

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

        # === DEBUG PANEL ===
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
                from conversation.context_builder import ContextBuilder
                tc = ContextBuilder.estimate_token_count(st.session_state.messages)
                st.caption(f"**Tokens contexte :** ~{tc}")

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
        model = st.session_state.selected_model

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
            token_count = ContextBuilder.estimate_token_count(st.session_state.messages)
            st.caption(f"~{token_count} tokens")

    # Check prerequisites
    if not st.session_state.ollama_connected:
        st.warning("⚠️ **Connect to Ollama first** (sidebar →)")
        st.info("1. Make sure Ollama is running: `ollama serve`\n2. Click 'Test Connection'")
        return

    if not st.session_state.selected_model:
        st.warning("⚠️ **Select a model first** (sidebar →)")
        return

    if not st.session_state.selected_persona:
        st.warning("⚠️ **Select a persona first** (sidebar →)")
        return

    if not st.session_state.current_conversation:
        st.info("📝 **Create or select a conversation** (sidebar →)\n\nClick '➕ New Conversation' to start chatting!")
        return

    # Show active configuration
    with st.expander("🎯 Active Configuration", expanded=False):
        conv = st.session_state.current_conversation
        st.write(f"**Conversation:** {conv.title}")
        st.write(f"**Persona:** {st.session_state.selected_persona.name}")
        st.write(f"**Model:** {conv.model_name}")
        st.write(f"**Messages:** {st.session_state.conversation_manager.get_message_count(conv.id)}")

        # Actions
        col1, col2, col3 = st.columns(3)
        with col1:
            if st.button("🏷️ Rename"):
                st.session_state.show_rename_dialog = True
        with col2:
            if st.button("🔄 Reset contexte", help="Repart d'un contexte vide sans supprimer l'historique"):
                st.session_state.messages = []
                st.success("Contexte réinitialisé ! L'historique DB est préservé.")
                st.rerun()
        with col3:
            if st.button("🗑️ Delete"):
                st.session_state.show_delete_dialog = True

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
    active_model = st.session_state.selected_model or conv.model_name
    if active_model and conv.model_name != active_model:
        try:
            st.session_state.conversation_manager.update_conversation(
                conv.id, model_name=active_model
            )
            conv.model_name = active_model
        except Exception:
            pass
    model_caps = _get_model_capabilities(active_model)
    is_vision = "vision" in model_caps
    effective_tts_model = _get_effective_tts_model()
    effective_stt_model = _get_effective_stt_model()
    is_stt_ready = bool(
        st.session_state.settings_manager.get("stt_enabled", True) and effective_stt_model
    )

    # Dynamic placeholder reflecting active modalities
    if is_vision and is_stt_ready:
        _placeholder = "Écris un message, joins des photos ou parle au micro..."
    elif is_vision:
        _placeholder = "Écris un message ou joins des photos..."
    elif is_stt_ready:
        _placeholder = "Écris un message ou parle au micro..."
    else:
        _placeholder = "Type a message..."

    # Capture prompt (+ native photo attachment & microphone when supported)
    chat_input_kwargs = {
        "key": f"chat_input_v{int(is_vision)}_a{int(is_stt_ready)}",
    }
    if is_vision:
        chat_input_kwargs["accept_file"] = "multiple"
        chat_input_kwargs["file_type"] = CHAT_IMAGE_ALLOWED_EXTENSIONS
    if is_stt_ready:
        chat_input_kwargs["accept_audio"] = True

    chat_submission = st.chat_input(_placeholder, **chat_input_kwargs)

    # If user sent a prompt (and/or photos / voice recording), process BEFORE rendering
    pending_prompt = None
    image_data_list = []
    if chat_submission:
        persona = st.session_state.selected_persona

        if isinstance(chat_submission, str):
            prompt_text = chat_submission.strip()
            attached_files = []
            attached_audio = None
        else:
            prompt_text = (chat_submission.text or "").strip()
            attached_files = list(chat_submission.files or [])
            attached_audio = getattr(chat_submission, "audio", None)

        # Process voice input (STT via local Ollama audio model)
        user_audio_rel_path = None
        if attached_audio is not None and effective_stt_model:
            try:
                if hasattr(attached_audio, "seek"):
                    attached_audio.seek(0)
                raw_audio = attached_audio.read()
                if raw_audio:
                    user_audio_rel_path = save_chat_audio(
                        conv.id, raw_audio, ext="wav", prefix="usr"
                    )
                    with st.spinner("🎙️ Transcription vocale en cours..."):
                        transcript = st.session_state.ollama_client.transcribe_audio(
                            model=effective_stt_model,
                            audio_bytes=raw_audio,
                            filename=getattr(attached_audio, "name", "recording.wav") or "recording.wav",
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

    def _avatar_col(avatar, mood_label, name):
        """Render avatar image + mood label + persona name in a column."""
        if avatar:
            st.image(avatar, width=150)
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
            if st.button("🔊 Écouter", key=btn_key, help=f"Synthèse vocale via {effective_tts_model}"):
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

    def _render_message(role, content, images=None, assistant_idx=0, mood=None, msg_idx=0, msg_dict=None):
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
                            _avatar_col(msg_avatar, mood_label, persona_name)
                        with col_text:
                            st.markdown(content)
                            _render_message_images(images, f"asst_{msg_idx}")
                            _render_tts_control(msg_obj, f"tts_norm_{msg_idx}")
                    else:
                        col_text, col_img = st.columns([5, 1])
                        with col_text:
                            st.markdown(content)
                            _render_message_images(images, f"asst_{msg_idx}")
                            _render_tts_control(msg_obj, f"tts_norm_{msg_idx}")
                        with col_img:
                            _avatar_col(msg_avatar, mood_label, persona_name)
                else:
                    st.markdown(content)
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

    # --- Build list of exchanges: [(user_msg, assistant_msg_or_None), ...] ---
    _exchanges = []
    _pending_user = None
    for _m in st.session_state.messages:
        if _m["role"] == "system":
            continue
        if _m["role"] == "user":
            if _pending_user is not None:
                _exchanges.append((_pending_user, None))
            _pending_user = _m
        elif _m["role"] == "assistant" and _pending_user is not None:
            _exchanges.append((_pending_user, _m))
            _pending_user = None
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
                _avatar_placeholder.image(msg_avatar, width=150)
            if persona_name:
                st.caption(persona_name)
            if asst_mood:
                st.caption(f"*{asst_mood.replace('_', ' ')}*")
            elif pending_prompt:
                # Will be filled after streaming completes
                _mood_placeholder = st.empty()
                _conv_avatar_placeholder = _avatar_placeholder

        with col_mid:
            # User message
            st.markdown(
                f"<div style='padding: 10px 14px; "
                f"background: rgba(255,255,255,0.05); border-radius: 10px; "
                f"border-left: 3px solid #666; margin-bottom: 12px;'>"
                f"{user_msg['content']}</div>",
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
                    f"{asst_msg['content']}</div>",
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
        # --- Normal mode: display ALL messages ---
        for _msg_idx, message in enumerate(st.session_state.messages):
            role = message["role"]
            if role == "system":
                continue
            _render_message(role, message["content"], message.get("images"),
                            assistant_idx=_ai_render, mood=message.get("mood"),
                            msg_idx=_msg_idx, msg_dict=message)
            if role == "assistant":
                _ai_render += 1

    # --- Generate and stream assistant response if user just sent a prompt ---
    if pending_prompt:
        persona = st.session_state.selected_persona
        conv = st.session_state.current_conversation

        try:
            is_first = len(st.session_state.messages) == 1
            user_lang = st.session_state.settings_manager.get('communication_language', 'auto')

            messages_for_ollama, injected_lore = ContextBuilder.build_messages_with_lore(
                persona=persona,
                conversation_history=st.session_state.messages[:-1],
                user_message=pending_prompt,
                is_first_message=is_first,
                user_language_preference=user_lang
            )

            st.session_state.injected_lore_debug = injected_lore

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

            def _run_streaming(container):
                """Run the streaming generation inside the given container."""
                images_for_api = image_data_list if image_data_list else None
                chat_options = dict(conv.options) if conv.options else {}
                if "num_predict" not in chat_options:
                    chat_options["num_predict"] = DEFAULT_NUM_PREDICT
                if "repeat_penalty" not in chat_options:
                    chat_options["repeat_penalty"] = DEFAULT_REPEAT_PENALTY
                if "repeat_last_n" not in chat_options:
                    chat_options["repeat_last_n"] = DEFAULT_REPEAT_LAST_N
                if "stop" not in chat_options:
                    stop_tokens = list(DEFAULT_STOP_TOKENS)
                    if user_name:
                        user_stop = f"\n{user_name}:"
                        if user_stop not in stop_tokens:
                            stop_tokens.append(user_stop)
                    chat_options["stop"] = stop_tokens

                response_generator = st.session_state.ollama_client.chat(
                    model=active_model,
                    messages=messages_for_ollama,
                    options=chat_options,
                    stream=STREAMING_ENABLED,
                    images=images_for_api
                )

                with container:
                    if STREAMING_ENABLED:
                        full_response = ""
                        response_placeholder = st.empty()
                        st.session_state.streaming_active = True
                        st.caption("⏹️ Cliquez n'importe où pour arrêter la génération")
                        if st.session_state.get("loaded_model") != conv.model_name:
                            response_placeholder.markdown(
                                f"🔄 *Chargement du modèle `{conv.model_name}` en mémoire…*"
                            )
                        try:
                            for token in response_generator:
                                if not full_response:
                                    st.session_state.loaded_model = conv.model_name
                                full_response += token
                                st.session_state.partial_response = full_response
                                response_placeholder.markdown(full_response + "▌")
                                if _detect_repetition(full_response):
                                    full_response += "\n\n*[Répétition détectée — génération arrêtée]*"
                                    break
                            st.session_state.partial_response = None
                            st.session_state.streaming_active = False
                            response_placeholder.markdown(full_response)
                            return full_response
                        except Exception as e:
                            st.session_state.streaming_active = False
                            st.session_state.partial_response = None
                            st.error(f"Streaming interrupted: {str(e)}")
                            resp = full_response if full_response else "[Streaming error]"
                            response_placeholder.markdown(resp)
                            return resp
                    else:
                        st.markdown(response_generator)
                        return response_generator

            _live_audio_placeholder = None
            if _conv_stream_placeholder is not None:
                # Conv mode: no chat_message wrapper, stream into col_mid
                response = _run_streaming(_conv_stream_placeholder)
                _live_audio_placeholder = _conv_audio_placeholder
            else:
                # Normal mode: chat_message wrapper with avatar columns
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
                            with col_img:
                                if _stream_avatar:
                                    st.image(_stream_avatar, width=150)
                                if persona_name:
                                    st.caption(persona_name)
                        else:
                            col_text, col_img = st.columns([5, 1])
                            with col_img:
                                if _stream_avatar:
                                    st.image(_stream_avatar, width=150)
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

            # In conv mode: update avatar image + mood label under persona photo
            if detected_mood:
                if _mood_placeholder is not None:
                    _mood_placeholder.caption(f"*{detected_mood.replace('_', ' ')}*")
                if _conv_avatar_placeholder is not None:
                    new_avatar = get_assistant_avatar(detected_mood)
                    if new_avatar:
                        _conv_avatar_placeholder.image(new_avatar, width=150)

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
                                st.audio(str(abs_audio), format="audio/wav", autoplay=tts_autoplay)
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


def main():
    """Main application entry point"""
    init_session_state()

    # Layout: sidebar + main content with tabs
    render_sidebar()

    tab_chat, tab_editor = st.tabs(["💬 Chat", "🎨 Persona Editor"])

    with tab_chat:
        render_chat()

    with tab_editor:
        render_persona_editor()


if __name__ == "__main__":
    main()

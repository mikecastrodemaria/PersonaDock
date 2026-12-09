"""Voice synthesis helpers shared by the chat, the sidebar and the persona editor.

One place decides which engine speaks (Ollama Omni model or external
OpenAI-compatible TTS server), with which model, voice and pronunciation rules.
"""

from typing import Dict, List, Optional, Tuple

import streamlit as st

from config import CLOUD_MODE, TTS_BASE_URL, TTS_TIMEOUT
from core.fr_normalizer import merge_lexicons
from core.ollama_client import OllamaClient
from core.tts_client import (
    ENGINE_EXTERNAL,
    ENGINE_OLLAMA,
    DEFAULT_TTS_SERVER_MODEL,
    TTSClient,
    TTSServerError,
    default_server_voice,
    normalize_tts_url,
    parse_voice_list,
    resolve_voice,
)
from core.url_guard import validate_public_url

_VOICES_CACHE_KEY = "_tts_server_voices_cache"


def _settings():
    return st.session_state.get("settings_manager")


def _setting(key: str, default=None):
    settings = _settings()
    return settings.get(key, default) if settings else default


def tts_server_url() -> str:
    """External TTS server root URL (UI setting, else ``TTS_ENDPOINT`` from .env)."""
    saved = _setting("tts_server_url")
    # The .env default is the host's own server: never offered to cloud visitors
    return normalize_tts_url(saved or ("" if CLOUD_MODE else TTS_BASE_URL))


def tts_engine() -> str:
    """Active engine: ``external`` only when selected AND a server URL is set."""
    if _setting("tts_engine", ENGINE_OLLAMA) == ENGINE_EXTERNAL and tts_server_url():
        return ENGINE_EXTERNAL
    return ENGINE_OLLAMA


def check_tts_url(url: str) -> Tuple[bool, str]:
    """Public deployment: the server only talks to public https hosts."""
    if not CLOUD_MODE:
        return True, ""
    return validate_public_url(url)


def get_tts_client() -> Optional[TTSClient]:
    """Client for the configured external server, or ``None`` without a URL."""
    url = tts_server_url()
    if not url:
        return None
    return TTSClient(
        url,
        timeout=TTS_TIMEOUT,
        request_kwargs={"allow_redirects": False} if CLOUD_MODE else None,
    )


def discover_server_voices(force: bool = False) -> List[str]:
    """Voices advertised by the external server (cached per URL for the session)."""
    url = tts_server_url()
    if not url:
        return []
    cache: Dict[str, List[str]] = st.session_state.setdefault(_VOICES_CACHE_KEY, {})
    if force or url not in cache:
        ok, _reason = check_tts_url(url)
        client = get_tts_client() if ok else None
        cache[url] = client.list_voices() if client else []
    return list(cache[url])


def server_voices() -> List[str]:
    """Discovered voices plus the manual list from the settings."""
    manual = parse_voice_list(_setting("tts_server_voices", ""))
    return list(dict.fromkeys(discover_server_voices() + manual))


def ollama_speech_models() -> List[str]:
    client = st.session_state.get("ollama_client")
    models = st.session_state.get("available_models", [])
    if not client or not models:
        return []
    return client.find_speech_models(models)


def effective_tts_model() -> Optional[str]:
    """Model that will speak, or ``None`` when no engine is usable."""
    if tts_engine() == ENGINE_EXTERNAL:
        return str(_setting("tts_server_model") or DEFAULT_TTS_SERVER_MODEL).strip()

    speech_models = ollama_speech_models()
    if not speech_models:
        return None
    saved = _setting("tts_model")
    if saved and saved in speech_models:
        return saved
    active = st.session_state.get("selected_model")
    if active and active in speech_models:
        return active
    return speech_models[0]


def tts_engine_label() -> str:
    """Short label for tooltips, e.g. ``kokoro @ http://127.0.0.1:8880``."""
    model = effective_tts_model() or "?"
    if tts_engine() == ENGINE_EXTERNAL:
        return f"{model} @ {tts_server_url()}"
    return f"{model} (Ollama)"


def resolve_tts_voice(persona) -> str:
    """Voice for this persona on the active engine (global override wins)."""
    engine = tts_engine()
    persona_voice = getattr(persona, "voice", None) if persona else None
    if engine == ENGINE_EXTERNAL:
        return resolve_voice(
            engine, _setting("tts_server_voice", "auto"), persona_voice, server_voices(),
            prefer_french=_speaks_french(persona),
        )
    return resolve_voice(engine, _setting("tts_voice", "auto"), persona_voice)


def _speaks_french(persona) -> bool:
    """False only when the exchange is explicitly in English."""
    if _setting("communication_language", "auto") == "en":
        return False
    return getattr(persona, "language", "auto") != "en"


def persona_default_server_voice(persona) -> str:
    """Server voice a persona falls back to when it has none of its own."""
    return default_server_voice(server_voices(), prefer_french=_speaks_french(persona))


def should_normalize_french(persona) -> bool:
    """French normalization applies unless disabled or the exchange is in English."""
    return bool(_setting("tts_normalize_fr", True)) and _speaks_french(persona)


def pronunciation_lexicon(persona) -> Dict[str, str]:
    """Global lexicon merged with the persona's (the persona wins)."""
    persona_voice = getattr(persona, "voice", None) if persona else None
    persona_lexicon = persona_voice.get("lexicon") if isinstance(persona_voice, dict) else None
    return merge_lexicons(_setting("tts_lexicon", {}), persona_lexicon)


def spoken_text(text: str, persona, skip_actions: bool = True) -> str:
    """Exact text sent to the voice engine for ``text``."""
    return OllamaClient.prepare_text_for_tts(
        text,
        skip_actions=skip_actions,
        normalize_fr=should_normalize_french(persona),
        lexicon=pronunciation_lexicon(persona),
    )


def synthesize(text: str, voice: Optional[str] = None, model: Optional[str] = None) -> bytes:
    """Synthesize already-prepared ``text`` with the active engine.

    Raises a ``PersonaDockError`` subclass on failure; returns ``b""`` when no
    engine is available.
    """
    model = model or effective_tts_model()
    if not model:
        return b""

    if tts_engine() == ENGINE_EXTERNAL:
        url = tts_server_url()
        ok, reason = check_tts_url(url)
        if not ok:
            raise TTSServerError(reason)
        return get_tts_client().text_to_speech(model=model, text=text, voice=voice or None)

    return st.session_state.ollama_client.text_to_speech(
        model=model, text=text, voice=voice or "default"
    )

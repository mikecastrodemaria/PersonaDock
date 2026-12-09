"""Client for a standalone TTS server exposing the OpenAI-compatible
``POST /v1/audio/speech`` endpoint (Kokoro-FastAPI, speaches, LocalAI, …).

Decouples voice synthesis from Ollama: any LLM can be paired with a dedicated
local speech server. Voice discovery is best effort because the listing
endpoint is not standardized across servers.
"""

import re
from typing import Dict, List, Optional, Tuple

import requests

from .exceptions import PersonaDockError
from .logger import get_logger

_log = get_logger(__name__)

ENGINE_OLLAMA = "ollama"
ENGINE_EXTERNAL = "external"
DEFAULT_TTS_SERVER_MODEL = "kokoro"

# Voice listing routes seen in the wild, most common first
_VOICE_ROUTES = ("/v1/audio/voices", "/v1/voices", "/voices")
_ID_KEYS = ("id", "voice_id", "name", "voice")


class TTSServerError(PersonaDockError):
    """Raised when the external TTS server is unreachable or returns an error"""
    pass


def normalize_tts_url(url: Optional[str]) -> str:
    """Return the server root: trims spaces, trailing slashes and any pasted
    ``/v1`` or ``/v1/audio/speech`` suffix."""
    cleaned = (url or "").strip().rstrip("/")
    cleaned = re.sub(r"/v1(?:/audio(?:/speech)?)?$", "", cleaned, flags=re.IGNORECASE)
    return cleaned.rstrip("/")


def parse_voice_list(text) -> List[str]:
    """Parse a manual voice list (comma, semicolon or newline separated)."""
    if isinstance(text, (list, tuple)):
        items = [str(v) for v in text]
    else:
        items = re.split(r"[,;\n]+", str(text or ""))
    return list(dict.fromkeys(v.strip() for v in items if v and v.strip()))


def extract_names(payload) -> List[str]:
    """Extract identifiers from the JSON shapes servers return for voices/models.

    Handles ``["a", "b"]``, ``{"voices": [...]}``, ``{"data": [{"id": ...}]}``
    and lists of objects keyed by ``id`` / ``voice_id`` / ``name``.
    """
    if isinstance(payload, dict):
        for key in ("voices", "data", "models", "items"):
            if isinstance(payload.get(key), list):
                payload = payload[key]
                break
        else:
            return []
    if not isinstance(payload, list):
        return []

    names: List[str] = []
    for item in payload:
        if isinstance(item, str) and item.strip():
            names.append(item.strip())
        elif isinstance(item, dict):
            for key in _ID_KEYS:
                value = item.get(key)
                if isinstance(value, str) and value.strip():
                    names.append(value.strip())
                    break
    return list(dict.fromkeys(names))


def detect_audio_format(audio: bytes) -> Tuple[str, str]:
    """Guess ``(extension, mime)`` from magic bytes; some servers ignore
    ``response_format`` and answer in MP3. Defaults to WAV."""
    head = audio[:12] if audio else b""
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "wav", "audio/wav"
    if head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0
                              and (head[1] & 0x06) != 0):
        return "mp3", "audio/mpeg"
    if head[:4] == b"OggS":
        return "ogg", "audio/ogg"
    if head[:4] == b"fLaC":
        return "flac", "audio/flac"
    if len(head) > 1 and head[0] == 0xFF and (head[1] & 0xF6) == 0xF0:
        return "aac", "audio/aac"
    return "wav", "audio/wav"


_MIME_BY_EXT = {
    "wav": "audio/wav", "mp3": "audio/mpeg", "ogg": "audio/ogg", "opus": "audio/ogg",
    "flac": "audio/flac", "aac": "audio/aac", "webm": "audio/webm", "m4a": "audio/mp4",
}


def audio_mime_for_path(path) -> str:
    """MIME type for a stored clip, from its extension (WAV by default)."""
    ext = str(path).rsplit(".", 1)[-1].lower() if "." in str(path) else ""
    return _MIME_BY_EXT.get(ext, "audio/wav")


def fix_wav_header(raw: bytes) -> bytes:
    """Repair streaming WAV headers (chunk sizes ``0xFFFFFFFF``); see
    :meth:`OllamaClient.fix_wav_header`."""
    from .ollama_client import OllamaClient
    return OllamaClient.fix_wav_header(raw)


class TTSClient:
    """Minimal client for an OpenAI-compatible speech server."""

    def __init__(self, base_url: str, timeout: int = 90, request_kwargs: Optional[Dict] = None):
        self.base_url = normalize_tts_url(base_url)
        self.timeout = timeout
        # e.g. {"allow_redirects": False} on the public deployment
        self._request_kwargs: Dict = dict(request_kwargs or {})

    # -- discovery -----------------------------------------------------

    def _get_json(self, route: str, timeout: int = 5):
        response = requests.get(f"{self.base_url}{route}", **self._request_kwargs, timeout=timeout)
        response.raise_for_status()
        return response.json()

    def list_voices(self) -> List[str]:
        """Return the voices the server advertises, or ``[]`` when it has no
        listing endpoint (the user then types voice names by hand)."""
        for route in _VOICE_ROUTES:
            try:
                names = extract_names(self._get_json(route))
            except (requests.exceptions.RequestException, ValueError) as e:
                _log.debug(f"TTS voice listing failed on {route}: {e}")
                continue
            if names:
                return names
        return []

    def list_models(self) -> List[str]:
        """Return model ids from ``GET /v1/models`` (``[]`` if unavailable)."""
        try:
            return extract_names(self._get_json("/v1/models"))
        except (requests.exceptions.RequestException, ValueError) as e:
            _log.debug(f"TTS model listing failed: {e}")
            return []

    # -- synthesis -----------------------------------------------------

    def text_to_speech(
        self,
        model: str,
        text: str,
        voice: Optional[str] = None,
        speed: float = 1.0,
        response_format: str = "wav",
    ) -> bytes:
        """Synthesize ``text`` via ``POST /v1/audio/speech`` and return audio bytes."""
        if not text or not text.strip():
            return b""
        if not self.base_url:
            raise TTSServerError("Aucune URL de serveur TTS configurée.")

        payload: Dict[str, object] = {
            "model": model or DEFAULT_TTS_SERVER_MODEL,
            "input": text.strip(),
            "response_format": response_format,
        }
        if voice:
            payload["voice"] = voice
        if speed and speed != 1.0:
            payload["speed"] = float(speed)

        _log.debug(
            f"External TTS request → {self.base_url}, model={payload['model']}, "
            f"voice={voice}, len={len(text.strip())}"
        )
        try:
            response = requests.post(
                f"{self.base_url}/v1/audio/speech",
                **self._request_kwargs,
                json=payload,
                timeout=self.timeout,
            )
        except requests.exceptions.ConnectionError as e:
            raise TTSServerError(f"Serveur TTS injoignable à {self.base_url}.") from e
        except requests.exceptions.Timeout as e:
            raise TTSServerError("Le serveur TTS n'a pas répondu à temps.") from e
        except requests.exceptions.RequestException as e:
            raise TTSServerError(f"Requête TTS impossible : {e}") from e

        if response.status_code >= 400:
            detail = (response.text or "").strip().replace("\n", " ")[:300]
            raise TTSServerError(
                f"Le serveur TTS a répondu {response.status_code}"
                + (f" : {detail}" if detail else ".")
            )
        if 300 <= response.status_code < 400:
            raise TTSServerError("Le serveur TTS a renvoyé une redirection, non suivie.")

        audio = response.content or b""
        content_type = (response.headers.get("Content-Type") or "").lower()
        if not audio or content_type.startswith(("application/json", "text/")):
            raise TTSServerError("Le serveur TTS n'a pas renvoyé d'audio.")
        if detect_audio_format(audio)[0] == "wav":
            audio = fix_wav_header(audio)
        return audio


# Voice names that announce French: Kokoro (``ff_siwis``: f = français, then
# gender), Piper (``fr_FR-siwis-medium``), or an explicit "french"/"francais".
_FRENCH_VOICE_RE = re.compile(r"^(?:f[fm]_|fr[_-])|fran[cç]ais|french", re.IGNORECASE)


def default_server_voice(server_voices: Optional[List[str]], prefer_french: bool = True) -> str:
    """Voice used when nothing is chosen: the first French-looking voice if
    any (a server's first voice is often English), else the first one."""
    voices = list(server_voices or [])
    if prefer_french:
        for name in voices:
            if _FRENCH_VOICE_RE.search(name):
                return name
    return voices[0] if voices else ""


def resolve_voice(
    engine: str,
    global_voice: Optional[str],
    persona_voice: Optional[Dict],
    server_voices: Optional[List[str]] = None,
    prefer_french: bool = True,
) -> str:
    """Pick the voice for one synthesis.

    Order: global override (unless ``auto``) → persona voice for the active
    engine → default server voice, French first (external) or ``default`` (Ollama).
    Ollama and external servers use different voice names, so each persona
    keeps one voice per engine (``voice`` / ``server_voice``).
    """
    if global_voice and global_voice != "auto":
        return global_voice
    cfg = persona_voice if isinstance(persona_voice, dict) else {}
    if engine == ENGINE_EXTERNAL:
        chosen = str(cfg.get("server_voice") or "").strip()
        if chosen:
            return chosen
        return default_server_voice(server_voices, prefer_french)
    return cfg.get("voice") or "default"

"""Ollama HTTP client for LLM interactions"""

import json
import base64
import re
import struct
import requests
from pathlib import Path
from typing import Dict, List, Optional, Generator, Union
from .exceptions import OllamaConnectionError, OllamaAPIError
from .fr_normalizer import normalize_french, apply_lexicon
from .logger import get_logger

_log = get_logger(__name__)


class OllamaClient:
    """Client for interacting with Ollama API"""

    # Fallback heuristics used only when Ollama doesn't return explicit `capabilities`
    _VISION_NAME_HINTS = (
        'llava', 'bakllava', 'vision', 'minicpm-v', 'moondream',
        'qwen2.5vl', 'qwen2-vl', 'qwen3-vl', 'qwen3.8', 'vl',
        'pixtral', 'gemma3', 'gemma4', 'omni', 'internvl',
        'deepseek-vl', 'granite3.2-vision', 'mistral-small3',
    )
    _AUDIO_NAME_HINTS = ('omni', 'audio')
    _SPEECH_NAME_HINTS = ('omni', 'audio', 'tts', 'speech', 'phonon')

    CAPABILITY_BADGES = {
        "vision": "👁️ Vision",
        "audio": "🎙️ Audio",
        "speech": "🔊 Voix",
        "thinking": "🧠 Thinking",
        "tools": "🛠️ Tools",
    }

    CAPABILITY_ICONS = {
        "vision": "👁️",
        "audio": "🎙️",
        "speech": "🔊",
        "thinking": "🧠",
    }

    def __init__(self, base_url: str = "http://127.0.0.1:11434", timeout: int = 30):
        """
        Initialize Ollama client

        Args:
            base_url: Ollama API endpoint
            timeout: Request timeout in seconds
        """
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._capabilities_cache: Dict[str, List[str]] = {}
        self._voices_cache: Dict[str, List[str]] = {}
        # Extra kwargs for every HTTP call. The public deployment sets
        # {"allow_redirects": False} so a validated URL cannot bounce the
        # server to an internal address.
        self._request_kwargs: Dict = {}

    def test_connection(self) -> bool:
        """
        Test if Ollama is accessible

        Returns:
            True if connection successful, False otherwise
        """
        try:
            response = requests.get(
                f"{self.base_url}/api/tags",
                **self._request_kwargs,
                timeout=5
            )
            ok = response.status_code == 200
            _log.debug(f"Ollama connection test: {'OK' if ok else 'FAILED'}")
            return ok
        except requests.exceptions.RequestException as e:
            _log.warning(f"Ollama unreachable: {e}")
            return False

    def list_models(self) -> List[Dict]:
        """
        Retrieve list of installed models

        Returns:
            List of model dictionaries with name, size, etc.

        Raises:
            OllamaConnectionError: If cannot reach Ollama
            OllamaAPIError: If API returns error
        """
        try:
            response = requests.get(
                f"{self.base_url}/api/tags",
                **self._request_kwargs,
                timeout=self.timeout
            )
            response.raise_for_status()
            models = response.json().get("models", [])
            # Cache capabilities directly when Ollama /api/tags provides them
            for model in models:
                name = model.get("name")
                caps = model.get("capabilities")
                if name and isinstance(caps, list) and caps:
                    self._capabilities_cache[name] = [str(c).lower() for c in caps]
            return models
        except requests.exceptions.ConnectionError as e:
            raise OllamaConnectionError(
                f"Cannot reach Ollama at {self.base_url}. "
                f"Is Ollama running? Try: ollama serve"
            ) from e
        except requests.exceptions.Timeout as e:
            raise OllamaConnectionError(
                f"Ollama connection timeout after {self.timeout}s"
            ) from e
        except requests.exceptions.RequestException as e:
            raise OllamaAPIError(f"Error listing models: {e}") from e

    def show_model(self, model_name: str) -> Optional[Dict]:
        """Inspect a model via ``POST /api/show`` (capabilities, details, parameters)."""
        if not model_name:
            return None
        try:
            response = requests.post(
                f"{self.base_url}/api/show",
                **self._request_kwargs,
                json={"model": model_name},
                timeout=10,
            )
            response.raise_for_status()
            return response.json()
        except (requests.exceptions.RequestException, ValueError) as e:
            _log.debug(f"/api/show failed for {model_name}: {e}")
            return None

    def clear_capabilities_cache(self) -> None:
        """Clear cached model capabilities and voices."""
        self._capabilities_cache.clear()
        self._voices_cache.clear()

    def get_model_capabilities(
        self,
        model_name: str,
        model_dict: Optional[Dict] = None,
        force_refresh: bool = False,
    ) -> List[str]:
        """Return the list of lowercase capabilities for ``model_name``.

        Resolution order:
        1. ``model_dict["capabilities"]`` (from ``/api/tags``) if present
        2. In-memory cache (unless ``force_refresh=True``)
        3. ``POST /api/show`` ``capabilities`` field
        4. Fallback heuristic based on model name
        """
        if not model_name:
            return []

        if not force_refresh and model_dict:
            raw_caps = model_dict.get("capabilities")
            if isinstance(raw_caps, list) and raw_caps:
                caps = [str(c).lower() for c in raw_caps]
                self._capabilities_cache[model_name] = caps
                return caps

        if not force_refresh and model_name in self._capabilities_cache:
            return list(self._capabilities_cache[model_name])

        show_data = self.show_model(model_name)
        if show_data:
            raw_caps = show_data.get("capabilities")
            if isinstance(raw_caps, list) and raw_caps:
                caps = [str(c).lower() for c in raw_caps]
                self._capabilities_cache[model_name] = caps
                return caps
            # Older Ollama builds may expose projector_info for vision models
            if show_data.get("projector_info"):
                caps = ["completion", "vision"]
                self._capabilities_cache[model_name] = caps
                return caps

        # Fallback heuristic from model name
        caps = self._infer_capabilities_from_name(model_name)
        self._capabilities_cache[model_name] = caps
        return list(caps)

    @classmethod
    def _infer_capabilities_from_name(cls, model_name: str) -> List[str]:
        """Heuristic fallback when Ollama doesn't report capabilities."""
        caps = ["completion"]
        lower = model_name.lower()
        if any(hint in lower for hint in cls._VISION_NAME_HINTS):
            caps.append("vision")
        if any(hint in lower for hint in cls._AUDIO_NAME_HINTS):
            caps.append("audio")
        if any(hint in lower for hint in cls._SPEECH_NAME_HINTS):
            caps.append("speech")
        return caps

    def supports_vision(self, model_name: str, model_dict: Optional[Dict] = None) -> bool:
        """Check whether ``model_name`` supports vision/image inputs."""
        return "vision" in self.get_model_capabilities(model_name, model_dict=model_dict)

    def supports_audio(self, model_name: str, model_dict: Optional[Dict] = None) -> bool:
        """Check whether ``model_name`` supports native audio input/output."""
        return "audio" in self.get_model_capabilities(model_name, model_dict=model_dict)

    def supports_speech(self, model_name: str, model_dict: Optional[Dict] = None) -> bool:
        """Check whether ``model_name`` supports speech synthesis (TTS)."""
        caps = self.get_model_capabilities(model_name, model_dict=model_dict)
        return "speech" in caps or "audio" in caps

    def supports_thinking(self, model_name: str, model_dict: Optional[Dict] = None) -> bool:
        """Check whether ``model_name`` supports reasoning/thinking tokens."""
        return "thinking" in self.get_model_capabilities(model_name, model_dict=model_dict)

    @classmethod
    def get_capability_badges(cls, capabilities: List[str]) -> List[str]:
        """Format capabilities as human-readable UI badges."""
        return [
            cls.CAPABILITY_BADGES[cap]
            for cap in ("vision", "audio", "speech", "thinking", "tools")
            if cap in capabilities
        ]

    @classmethod
    def format_model_label(cls, model_name: str, capabilities: List[str]) -> str:
        """Format a model name with compact capability icons for dropdowns."""
        icons = "".join(
            cls.CAPABILITY_ICONS[cap]
            for cap in ("vision", "audio", "speech", "thinking")
            if cap in capabilities
        )
        return f"{model_name}  {icons}" if icons else model_name

    @staticmethod
    def is_vision_model(model_name: str) -> bool:
        """
        Backward-compatible heuristic check for vision models.

        Prefer ``client.supports_vision(model_name)`` which queries Ollama capabilities.
        """
        return "vision" in OllamaClient._infer_capabilities_from_name(model_name)

    @staticmethod
    def encode_image(image_path: Union[str, Path]) -> str:
        """
        Encode image to base64 for Ollama vision models

        Args:
            image_path: Path to image file

        Returns:
            Base64 encoded image string

        Raises:
            FileNotFoundError: If image file doesn't exist
            IOError: If cannot read image
        """
        path = Path(image_path)
        if not path.exists():
            raise FileNotFoundError(f"Image not found: {image_path}")

        try:
            with open(path, 'rb') as f:
                return base64.b64encode(f.read()).decode('utf-8')
        except IOError as e:
            raise IOError(f"Cannot read image {image_path}: {e}") from e

    def chat(
        self,
        model: str,
        messages: List[Dict],
        options: Optional[Dict] = None,
        stream: bool = False,
        images: Optional[List[str]] = None,
        response_format: Optional[Dict | str] = None,
        timeout: Optional[float] = None,
    ) -> Generator[str, None, None] | str:
        """
        Send a chat request to Ollama (with optional vision support)

        ``response_format`` is passed as Ollama's ``format`` ("json" or a JSON
        schema) to force structured output. ``timeout`` overrides the default
        timeout for non-streaming calls (long analyses).

        Args:
            model: Model name (e.g., "llama2:7b", "llava:latest")
            messages: List of message dicts with 'role' and 'content'
                     [{"role": "user", "content": "Hello"}]
            options: Inference options (temperature, top_p, etc.)
            stream: If True, returns generator; if False, returns full response
            images: List of base64 encoded images (for vision models)

        Returns:
            Generator yielding tokens (if stream=True)
            OR complete response string (if stream=False)

        Raises:
            OllamaConnectionError: If cannot reach Ollama
            OllamaAPIError: If API returns error

        Example:
            >>> client = OllamaClient()
            >>> messages = [{"role": "user", "content": "What's in this image?"}]
            >>> image_b64 = client.encode_image("photo.jpg")
            >>> response = client.chat("llava:latest", messages, images=[image_b64])
            >>> print(response)
        """
        # Copy message dicts so attaching images never mutates caller's history
        payload_messages = [dict(m) for m in messages]

        payload = {
            "model": model,
            "messages": payload_messages,
            "stream": stream
        }

        if options:
            payload["options"] = options

        if response_format:
            payload["format"] = response_format

        # Add images for vision models
        if images:
            # Attach images to the last user message
            for msg in reversed(payload_messages):
                if msg.get("role") == "user":
                    msg["images"] = list(images)
                    break

        _log.debug(
            f"Chat request → model={model}, stream={stream}, "
            f"messages={len(payload_messages)}, images={len(images) if images else 0}"
        )

        try:
            response = requests.post(
                f"{self.base_url}/api/chat",
                **self._request_kwargs,
                json=payload,
                timeout=None if stream else (timeout or self.timeout),  # No timeout for streaming
                stream=stream
            )
            response.raise_for_status()

            if stream:
                return self._stream_response(response)
            else:
                result = response.json()
                return result["message"]["content"]

        except requests.exceptions.ConnectionError as e:
            _log.error(f"Ollama connection error: {e}")
            raise OllamaConnectionError(
                f"Cannot reach Ollama at {self.base_url}. "
                f"Is Ollama running? Try: ollama serve"
            ) from e
        except requests.exceptions.Timeout as e:
            _log.error(f"Ollama timeout after {self.timeout}s")
            raise OllamaConnectionError(
                f"Ollama request timeout after {self.timeout}s"
            ) from e
        except requests.exceptions.RequestException as e:
            raise OllamaAPIError(f"Chat request failed: {e}") from e
        except (KeyError, json.JSONDecodeError) as e:
            raise OllamaAPIError(f"Invalid response format from Ollama: {e}") from e

    def _stream_response(self, response: requests.Response) -> Generator[str, None, None]:
        """
        Parse streaming response from Ollama

        Args:
            response: Streaming HTTP response

        Yields:
            Individual tokens from the response

        Raises:
            OllamaAPIError: If streaming response is malformed
        """
        try:
            for line in response.iter_lines():
                if line:
                    chunk = json.loads(line)

                    # Check if done
                    if chunk.get("done"):
                        # Last chunk contains metadata, no content
                        break

                    # Extract token
                    if "message" in chunk and "content" in chunk["message"]:
                        token = chunk["message"]["content"]
                        yield token

        except json.JSONDecodeError as e:
            raise OllamaAPIError(f"Invalid JSON in streaming response: {e}") from e
        except KeyError as e:
            raise OllamaAPIError(f"Unexpected response format: {e}") from e

    def get_model_info(self, model_name: str) -> Optional[Dict]:
        """
        Get information about a specific model

        Args:
            model_name: Name of the model

        Returns:
            Model information dict or None if not found
        """
        try:
            models = self.list_models()
            for model in models:
                if model.get("name") == model_name:
                    return model
            return None
        except (OllamaConnectionError, OllamaAPIError):
            return None

    # ------------------------------------------------------------------
    # Audio / Voice Synthesis (TTS) & Speech-to-Text (STT)
    # ------------------------------------------------------------------

    def get_model_voices(self, model_name: str, force_refresh: bool = False) -> List[str]:
        """Return available voice identifiers reported by ``/api/show`` for ``model_name``."""
        if not model_name:
            return []

        if not force_refresh and model_name in self._voices_cache:
            return list(self._voices_cache[model_name])

        show_data = self.show_model(model_name)
        voices: List[str] = []
        if show_data and isinstance(show_data.get("voices"), list):
            for v in show_data["voices"]:
                if isinstance(v, str) and v.strip():
                    voices.append(v.strip())
                elif isinstance(v, dict) and v.get("name"):
                    voices.append(str(v["name"]).strip())

        self._voices_cache[model_name] = voices
        return list(voices)

    def find_speech_models(self, models: List[Dict]) -> List[str]:
        """Return names of installed models that support speech synthesis (TTS)."""
        result = []
        for m in models:
            name = m.get("name")
            if name and self.supports_speech(name, model_dict=m):
                result.append(name)
        return result

    def find_audio_models(self, models: List[Dict]) -> List[str]:
        """Return names of installed models that support audio input (STT)."""
        result = []
        for m in models:
            name = m.get("name")
            if name and self.supports_audio(name, model_dict=m):
                result.append(name)
        return result

    @staticmethod
    def fix_wav_header(raw: bytes) -> bytes:
        """Repair streaming WAV headers where RIFF/data chunk sizes are ``0xFFFFFFFF``.

        Ollama's ``/v1/audio/speech`` returns a streaming WAV header whose chunk sizes
        are set to ``0xFFFFFFFF``. Rewriting the real byte lengths ensures every browser
        displays accurate duration and allows seeking on saved ``.wav`` clips.
        """
        if len(raw) < 44 or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
            return raw

        buf = bytearray(raw)
        struct.pack_into("<I", buf, 4, len(buf) - 8)
        pos = 12
        while pos + 8 <= len(buf):
            chunk_id = bytes(buf[pos:pos + 4])
            chunk_size = struct.unpack_from("<I", buf, pos + 4)[0]
            if chunk_id == b"data":
                struct.pack_into("<I", buf, pos + 4, len(buf) - (pos + 8))
                break
            if chunk_size == 0xFFFFFFFF:
                break
            pos += 8 + chunk_size + (chunk_size % 2)
        return bytes(buf)

    @staticmethod
    def prepare_text_for_tts(
        text: str,
        skip_actions: bool = True,
        normalize_fr: bool = False,
        lexicon: Optional[Dict[str, str]] = None,
    ) -> str:
        """Clean roleplay text before sending it to text-to-speech.

        ``normalize_fr`` rewrites numbers, amounts, times, abbreviations and
        acronyms the way they are spoken in French (see ``core.fr_normalizer``);
        ``lexicon`` maps words to the form to pronounce and applies either way.

        - Removes system notices like ``*[Génération interrompue]*``
        - Preserves ``**bold**`` spoken emphasis (removes only the markdown stars)
        - When ``skip_actions=True``, strips ``*italic roleplay actions*`` so the
          voice only speaks dialogue
        - Strips remaining markdown syntax and collapses whitespace
        """
        if not text:
            return ""

        cleaned = text
        # Strip PersonaDock interruption / repetition footers
        cleaned = re.sub(r"\*?\[(?:Génération interrompue|Répétition détectée[^\]]*)\]\*?", "", cleaned)
        # Convert **bold** to plain text first so it's never confused with *actions*
        cleaned = re.sub(r"\*\*([^*]+?)\*\*", r"\1", cleaned)

        if skip_actions:
            # Remove single-asterisk *action/thought* blocks
            cleaned = re.sub(r"(?<!\*)\*(?!\*)([^*\n]+?)(?<!\*)\*(?!\*)", " ", cleaned)
        else:
            cleaned = cleaned.replace("*", "")

        # Strip common markdown decorations
        cleaned = re.sub(r"^#{1,6}\s+", "", cleaned, flags=re.MULTILINE)
        cleaned = re.sub(r"`([^`]*)`", r"\1", cleaned)
        cleaned = cleaned.replace("__", "")
        # Remove surrounding dialogue quotes left alone after stripping actions
        cleaned = re.sub(r"[«»\"“”]", "", cleaned)
        # Collapse whitespace
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if normalize_fr:
            cleaned = normalize_french(cleaned, lexicon=lexicon)
        elif lexicon:
            cleaned = apply_lexicon(cleaned, lexicon)
        return cleaned

    def text_to_speech(
        self,
        model: str,
        text: str,
        voice: str = "default",
        speed: float = 1.0,
        response_format: str = "wav",
    ) -> bytes:
        """Synthesize speech audio via Ollama's ``POST /v1/audio/speech`` endpoint.

        Returns:
            Raw audio bytes (with repaired WAV header when ``response_format == 'wav'``).
        """
        if not text or not text.strip():
            return b""

        payload: Dict[str, object] = {
            "model": model,
            "input": text.strip(),
            "response_format": response_format,
        }
        if voice:
            payload["voice"] = voice
        if speed and speed != 1.0:
            payload["speed"] = float(speed)

        _log.debug(
            f"TTS request → model={model}, voice={voice}, len={len(text.strip())}"
        )

        try:
            response = requests.post(
                f"{self.base_url}/v1/audio/speech",
                **self._request_kwargs,
                json=payload,
                timeout=max(self.timeout, 90),
            )
            response.raise_for_status()
            audio_bytes = response.content
            if response_format == "wav":
                audio_bytes = self.fix_wav_header(audio_bytes)
            return audio_bytes
        except requests.exceptions.ConnectionError as e:
            _log.error(f"Ollama TTS connection error: {e}")
            raise OllamaConnectionError(
                f"Cannot reach Ollama at {self.base_url} for TTS."
            ) from e
        except requests.exceptions.Timeout as e:
            _log.error(f"Ollama TTS timeout: {e}")
            raise OllamaConnectionError("Ollama TTS request timed out.") from e
        except requests.exceptions.RequestException as e:
            raise OllamaAPIError(f"TTS request failed: {e}") from e

    def transcribe_audio(
        self,
        model: str,
        audio_bytes: bytes,
        filename: str = "recording.wav",
        mime_type: str = "audio/wav",
    ) -> str:
        """Transcribe recorded audio via Ollama's ``POST /v1/audio/transcriptions``."""
        if not audio_bytes:
            return ""

        _log.debug(f"STT request → model={model}, bytes={len(audio_bytes)}")

        try:
            response = requests.post(
                f"{self.base_url}/v1/audio/transcriptions",
                **self._request_kwargs,
                files={"file": (filename, audio_bytes, mime_type)},
                data={"model": model},
                timeout=max(self.timeout, 60),
            )
            response.raise_for_status()
            data = response.json()
            return str(data.get("text", "")).strip()
        except requests.exceptions.ConnectionError as e:
            _log.error(f"Ollama STT connection error: {e}")
            raise OllamaConnectionError(
                f"Cannot reach Ollama at {self.base_url} for audio transcription."
            ) from e
        except requests.exceptions.Timeout as e:
            _log.error(f"Ollama STT timeout: {e}")
            raise OllamaConnectionError("Ollama transcription timed out.") from e
        except (requests.exceptions.RequestException, ValueError) as e:
            raise OllamaAPIError(f"Transcription failed: {e}") from e

"""Ollama HTTP client for LLM interactions"""

import json
import base64
import requests
from pathlib import Path
from typing import Dict, List, Optional, Generator, Union
from .exceptions import OllamaConnectionError, OllamaAPIError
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

    def test_connection(self) -> bool:
        """
        Test if Ollama is accessible

        Returns:
            True if connection successful, False otherwise
        """
        try:
            response = requests.get(
                f"{self.base_url}/api/tags",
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
                json={"model": model_name},
                timeout=10,
            )
            response.raise_for_status()
            return response.json()
        except (requests.exceptions.RequestException, ValueError) as e:
            _log.debug(f"/api/show failed for {model_name}: {e}")
            return None

    def clear_capabilities_cache(self) -> None:
        """Clear cached model capabilities."""
        self._capabilities_cache.clear()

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
        images: Optional[List[str]] = None
    ) -> Generator[str, None, None] | str:
        """
        Send a chat request to Ollama (with optional vision support)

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
                json=payload,
                timeout=None if stream else self.timeout,  # No timeout for streaming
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

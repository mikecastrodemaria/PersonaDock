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

    def __init__(self, base_url: str = "http://127.0.0.1:11434", timeout: int = 30):
        """
        Initialize Ollama client

        Args:
            base_url: Ollama API endpoint
            timeout: Request timeout in seconds
        """
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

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
            return response.json().get("models", [])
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

    @staticmethod
    def is_vision_model(model_name: str) -> bool:
        """
        Check if a model supports vision/multimodal input

        Args:
            model_name: Name of the model

        Returns:
            True if model supports vision
        """
        vision_keywords = ['llava', 'bakllava', 'vision', 'minicpm-v', 'moondream']
        model_lower = model_name.lower()
        return any(keyword in model_lower for keyword in vision_keywords)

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
        payload = {
            "model": model,
            "messages": messages,
            "stream": stream
        }

        if options:
            payload["options"] = options

        # Add images for vision models
        if images:
            # Attach images to the last user message
            for msg in reversed(messages):
                if msg.get("role") == "user":
                    msg["images"] = images
                    break

        _log.debug(f"Chat request → model={model}, stream={stream}, messages={len(messages)}")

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

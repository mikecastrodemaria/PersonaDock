"""Tests for Ollama client"""

import pytest
from unittest.mock import Mock, patch
from src.core.ollama_client import OllamaClient
from src.core.exceptions import OllamaConnectionError, OllamaAPIError


class TestOllamaClient:
    """Test suite for OllamaClient"""

    def test_init_default(self):
        """Test client initialization with defaults"""
        client = OllamaClient()
        assert client.base_url == "http://127.0.0.1:11434"
        assert client.timeout == 30

    def test_init_custom(self):
        """Test client initialization with custom values"""
        client = OllamaClient(base_url="http://localhost:8080", timeout=60)
        assert client.base_url == "http://localhost:8080"
        assert client.timeout == 60

    @patch('src.core.ollama_client.requests.get')
    def test_connection_success(self, mock_get):
        """Test successful connection to Ollama"""
        mock_get.return_value = Mock(status_code=200)
        client = OllamaClient()

        assert client.test_connection() is True
        mock_get.assert_called_once()

    @patch('src.core.ollama_client.requests.get')
    def test_connection_failure(self, mock_get):
        """Test failed connection to Ollama"""
        mock_get.side_effect = Exception("Connection refused")
        client = OllamaClient()

        assert client.test_connection() is False

    @patch('src.core.ollama_client.requests.get')
    def test_list_models_success(self, mock_get, mock_models_response):
        """Test listing models successfully"""
        mock_get.return_value = mock_models_response
        client = OllamaClient()

        models = client.list_models()

        assert len(models) == 2
        assert models[0]["name"] == "llama2:7b"
        assert models[1]["name"] == "mistral:7b"

    @patch('src.core.ollama_client.requests.get')
    def test_list_models_connection_error(self, mock_get):
        """Test list models with connection error"""
        from requests.exceptions import ConnectionError as RequestsConnectionError
        mock_get.side_effect = RequestsConnectionError("Cannot connect")

        client = OllamaClient()

        with pytest.raises(OllamaConnectionError) as exc_info:
            client.list_models()

        assert "Cannot reach Ollama" in str(exc_info.value)

    @patch('src.core.ollama_client.requests.get')
    def test_list_models_timeout(self, mock_get):
        """Test list models with timeout"""
        from requests.exceptions import Timeout
        mock_get.side_effect = Timeout("Request timeout")

        client = OllamaClient()

        with pytest.raises(OllamaConnectionError) as exc_info:
            client.list_models()

        assert "timeout" in str(exc_info.value).lower()

    @patch('src.core.ollama_client.requests.post')
    def test_chat_non_streaming_success(self, mock_post, sample_messages):
        """Test chat without streaming"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "message": {"content": "Hello! I'm doing well."},
            "done": True
        }
        mock_post.return_value = mock_response

        client = OllamaClient()
        response = client.chat(
            model="llama2:7b",
            messages=sample_messages,
            stream=False
        )

        assert response == "Hello! I'm doing well."
        mock_post.assert_called_once()

    @patch('src.core.ollama_client.requests.post')
    def test_chat_with_options(self, mock_post, sample_messages):
        """Test chat with inference options"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "message": {"content": "Response"},
            "done": True
        }
        mock_post.return_value = mock_response

        client = OllamaClient()
        options = {"temperature": 0.7, "top_p": 0.9}

        client.chat(
            model="llama2:7b",
            messages=sample_messages,
            options=options,
            stream=False
        )

        # Verify options were passed in payload
        call_args = mock_post.call_args
        payload = call_args.kwargs["json"]
        assert payload["options"] == options

    @patch('src.core.ollama_client.requests.post')
    def test_chat_connection_error(self, mock_post, sample_messages):
        """Test chat with connection error"""
        from requests.exceptions import ConnectionError as RequestsConnectionError
        mock_post.side_effect = RequestsConnectionError("Cannot connect")

        client = OllamaClient()

        with pytest.raises(OllamaConnectionError):
            client.chat("llama2:7b", sample_messages, stream=False)

    @patch('src.core.ollama_client.requests.post')
    def test_chat_invalid_response(self, mock_post, sample_messages):
        """Test chat with invalid JSON response"""
        mock_response = Mock()
        mock_response.json.return_value = {"invalid": "format"}  # Missing 'message'

        mock_post.return_value = mock_response

        client = OllamaClient()

        with pytest.raises(OllamaAPIError) as exc_info:
            client.chat("llama2:7b", sample_messages, stream=False)

        assert "Invalid response format" in str(exc_info.value)

    @patch('src.core.ollama_client.requests.post')
    def test_chat_streaming(self, mock_post, sample_messages):
        """Test chat with streaming"""
        import json

        # Mock streaming response
        mock_response = Mock()
        streaming_chunks = [
            json.dumps({"message": {"content": "Hello"}, "done": False}),
            json.dumps({"message": {"content": " there"}, "done": False}),
            json.dumps({"message": {"content": "!"}, "done": False}),
            json.dumps({"done": True})
        ]
        mock_response.iter_lines.return_value = [chunk.encode() for chunk in streaming_chunks]
        mock_post.return_value = mock_response

        client = OllamaClient()
        stream = client.chat("llama2:7b", sample_messages, stream=True)

        # Collect all tokens
        tokens = list(stream)

        assert tokens == ["Hello", " there", "!"]

    @patch('src.core.ollama_client.requests.get')
    def test_get_model_info_found(self, mock_get, mock_models_response):
        """Test getting info for existing model"""
        mock_get.return_value = mock_models_response

        client = OllamaClient()
        info = client.get_model_info("llama2:7b")

        assert info is not None
        assert info["name"] == "llama2:7b"
        assert "size" in info

    @patch('src.core.ollama_client.requests.get')
    def test_get_model_info_not_found(self, mock_get, mock_models_response):
        """Test getting info for non-existent model"""
        mock_get.return_value = mock_models_response

        client = OllamaClient()
        info = client.get_model_info("nonexistent:1b")

        assert info is None

    @patch('src.core.ollama_client.requests.get')
    def test_get_model_info_connection_error(self, mock_get):
        """Test get_model_info when connection fails"""
        from requests.exceptions import ConnectionError as RequestsConnectionError
        mock_get.side_effect = RequestsConnectionError()

        client = OllamaClient()
        info = client.get_model_info("llama2:7b")

        # Should return None gracefully on error
        assert info is None

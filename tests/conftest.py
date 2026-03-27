"""Pytest configuration and shared fixtures"""

import sys
from pathlib import Path
import pytest
from unittest.mock import Mock

# Add src directory to Python path for imports
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))


@pytest.fixture
def mock_ollama_response():
    """Mock successful Ollama API response"""
    response = Mock()
    response.status_code = 200
    response.json.return_value = {
        "message": {"content": "Test response"},
        "done": True
    }
    return response


@pytest.fixture
def mock_models_response():
    """Mock Ollama models list response"""
    response = Mock()
    response.status_code = 200
    response.json.return_value = {
        "models": [
            {
                "name": "llama2:7b",
                "size": 3826793677,
                "modified_at": "2024-02-12T10:00:00Z"
            },
            {
                "name": "mistral:7b",
                "size": 4109865159,
                "modified_at": "2024-02-11T15:30:00Z"
            }
        ]
    }
    return response


@pytest.fixture
def sample_messages():
    """Sample chat messages"""
    return [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Hello, how are you?"}
    ]

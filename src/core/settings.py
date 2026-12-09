"""User settings management - persist preferences across sessions"""

import json
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime


class SettingsManager:
    """Manage user settings persistence"""

    def __init__(self, settings_file: Optional[Path]):
        """
        Initialize settings manager

        Args:
            settings_file: Path to settings JSON file, or None to keep the
                settings in memory only (one set per visitor, never written)
        """
        self.settings_file = settings_file
        self._settings: Dict[str, Any] = {}
        self._load()

    def _load(self):
        """Load settings from file"""
        if self.settings_file is not None and self.settings_file.exists():
            try:
                with open(self.settings_file, 'r', encoding='utf-8') as f:
                    self._settings = json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                print(f"Warning: Could not load settings: {e}")
                self._settings = {}
        else:
            self._settings = {}

    def save(self):
        """Save settings to file"""
        if self.settings_file is None:
            return
        try:
            # Ensure parent directory exists
            self.settings_file.parent.mkdir(parents=True, exist_ok=True)

            # Add metadata
            self._settings['last_updated'] = datetime.now().isoformat()

            # Write to file
            with open(self.settings_file, 'w', encoding='utf-8') as f:
                json.dump(self._settings, f, indent=2)

        except IOError as e:
            print(f"Warning: Could not save settings: {e}")

    def get(self, key: str, default: Any = None) -> Any:
        """
        Get a setting value

        Args:
            key: Setting key
            default: Default value if key not found

        Returns:
            Setting value or default
        """
        return self._settings.get(key, default)

    def set(self, key: str, value: Any):
        """
        Set a setting value

        Args:
            key: Setting key
            value: Setting value
        """
        self._settings[key] = value

    def update(self, settings: Dict[str, Any]):
        """
        Update multiple settings at once

        Args:
            settings: Dictionary of settings to update
        """
        self._settings.update(settings)

    def delete(self, key: str):
        """
        Delete a setting

        Args:
            key: Setting key to delete
        """
        if key in self._settings:
            del self._settings[key]

    def clear(self):
        """Clear all settings"""
        self._settings = {}

    def get_all(self) -> Dict[str, Any]:
        """Get all settings"""
        return self._settings.copy()


# Default settings
DEFAULT_SETTINGS = {
    'selected_persona_id': None,
    'selected_model': None,
    'ollama_base_url': None,  # None = use config.OLLAMA_BASE_URL (.env / localhost)
    'streaming_enabled': True,
    'auto_test_connection': True,  # Auto-test Ollama on startup
    'communication_language': 'auto',  # 'auto', 'en', 'fr', 'bilingual'
    'avatar_position': 'left',  # 'left', 'right', 'alternating'
    'tts_enabled': False,
    'tts_model': None,  # None = auto-pick active or first speech-capable model
    'tts_voice': 'auto',  # 'auto' = persona default, or explicit voice name
    'tts_autoplay': True,
    'tts_skip_actions': True,
    'tts_engine': 'ollama',  # 'ollama' (Omni model) or 'external' (OpenAI-compatible TTS server)
    'tts_server_url': None,  # None = config.TTS_BASE_URL (.env TTS_ENDPOINT)
    'tts_server_model': 'kokoro',  # model name sent to the external TTS server
    'tts_server_voices': '',  # manual voice list (comma separated) when the server lists none
    'tts_server_voice': 'auto',  # 'auto' = persona's server voice, or explicit voice name
    'tts_normalize_fr': True,  # spell out numbers, amounts, times, acronyms before synthesis
    'tts_lexicon': {},  # global pronunciation lexicon (word -> spoken form)
    'stt_enabled': True,
    'stt_model': None,  # None = auto-pick active or first audio-capable model
    'fluid_voice_mode': False,  # Auto-send voice dialogue (no Send button)
    'memory_compression_enabled': True,  # Compress older exchanges into rolling memory
    'max_context_tokens': 3000,  # Token budget for prompt + summary + recent history
    'recent_exchanges_keep': 6,  # Number of recent exchanges kept verbatim (x2 messages)
    'generation_seed': None,  # Fixed Ollama seed for reproducible tests (None = random)
    'last_updated': None
}

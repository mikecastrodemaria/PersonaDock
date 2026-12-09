"""Data models for personas and lorebook entries"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional


@dataclass
class LoreEntry:
    """A single lorebook entry"""
    title: str
    keywords: List[str]
    priority: int  # Higher = more important
    content: str
    enabled: bool = True
    scope: str = "global"  # "global", "persona", "conversation" (V2)

    def __post_init__(self):
        """Validate lore entry"""
        if self.priority < 0:
            raise ValueError("Priority must be non-negative")
        if not self.keywords:
            raise ValueError("At least one keyword required")
        if not self.content.strip():
            raise ValueError("Content cannot be empty")


@dataclass
class Persona:
    """A persona with identity, system prompt, and lorebook"""

    # Metadata (from frontmatter)
    id: str
    name: str
    type: str = "roleplay"  # "roleplay", "assistant", "narrator", "custom"
    model_preference: Optional[str] = None
    temperature: float = 0.9
    top_p: float = 0.95
    num_predict: Optional[int] = None  # Max tokens per response (None = use global default)
    language: str = "auto"  # "en", "fr", "bilingual", "auto" (detect from user)
    created_at: Optional[datetime] = None
    version: str = "1.0"

    # Avatar (V2 - prepared but not used in MVP)
    avatar: Dict = field(default_factory=lambda: {"default": None, "moods": {}})

    # Mood detection (V2)
    mood_detection: Dict = field(default_factory=lambda: {
        "enabled": False,
        "sensitivity": 0.7,
        "update_frequency": 50
    })

    # Voice synthesis: "voice" is the Ollama voice, "server_voice" the voice on
    # an external TTS server, "lexicon" maps words to the form to pronounce
    voice: Dict = field(default_factory=lambda: {
        "enabled": True,
        "voice": "default",
        "skip_actions": True,
        "server_voice": "",
        "lexicon": {},
    })

    # Content sections (from Markdown)
    identity: str = ""
    system_prompt: str = ""
    style_guidelines: str = ""
    lorebook: List[LoreEntry] = field(default_factory=list)
    authors_note: str = ""
    scenario: str = ""

    # File metadata
    file_path: Optional[Path] = None
    last_modified: Optional[datetime] = None

    def __post_init__(self):
        """Validate persona"""
        if not self.id:
            raise ValueError("Persona ID required")
        if not self.name:
            raise ValueError("Persona name required")
        if not 0.0 <= self.temperature <= 2.0:
            raise ValueError("Temperature must be between 0.0 and 2.0")
        if not 0.0 <= self.top_p <= 1.0:
            raise ValueError("top_p must be between 0.0 and 1.0")

    def get_inference_options(self) -> Dict:
        """Get options dict for Ollama inference"""
        options = {
            "temperature": self.temperature,
            "top_p": self.top_p
        }
        if self.num_predict is not None:
            options["num_predict"] = self.num_predict
        return options

    def get_enabled_lore_entries(self) -> List[LoreEntry]:
        """Get only enabled lore entries"""
        return [entry for entry in self.lorebook if entry.enabled]

    def get_display_name(self) -> str:
        """Get display name with type indicator"""
        type_emoji = {
            "roleplay": "🎭",
            "assistant": "🤖",
            "narrator": "📖",
            "custom": "⚙️"
        }
        emoji = type_emoji.get(self.type, "")
        return f"{emoji} {self.name}".strip()

    def __str__(self) -> str:
        return f"Persona({self.name}, type={self.type}, {len(self.lorebook)} lore entries)"

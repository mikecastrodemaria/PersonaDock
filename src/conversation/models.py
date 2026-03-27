"""Data models for conversations and messages"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Dict, Optional


@dataclass
class Message:
    """A single chat message"""
    id: Optional[int] = None
    conversation_id: Optional[str] = None
    role: str = "user"  # "system", "user", "assistant"
    content: str = ""
    metadata: Dict = field(default_factory=dict)
    turn_number: Optional[int] = None
    created_at: Optional[datetime] = None

    def to_dict(self) -> Dict:
        """Convert to dict for Ollama API"""
        return {
            "role": self.role,
            "content": self.content
        }


@dataclass
class Conversation:
    """A conversation with a persona"""
    id: str
    persona_id: str
    model_name: str
    title: Optional[str] = None
    options: Dict = field(default_factory=dict)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    archived: bool = False

    def __post_init__(self):
        if self.title is None:
            self.title = f"Conversation {datetime.now().strftime('%Y-%m-%d %H:%M')}"

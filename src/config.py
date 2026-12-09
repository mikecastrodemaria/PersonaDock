"""Configuration centralisée pour PersonaDock

Values can be overridden via a .env file at the project root.
Copy .env.example → .env and adjust as needed.
"""

import os
from pathlib import Path

# Load .env if present (no hard dependency on python-dotenv)
def _load_env():
    env_file = Path(__file__).parent.parent / ".env"
    if not env_file.exists():
        return
    try:
        with open(env_file, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                os.environ.setdefault(key.strip(), value.strip())
    except OSError:
        pass

_load_env()

def _env(key: str, default: str) -> str:
    return os.environ.get(key, default)

# Paths
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / _env("DATABASE_PATH", "data").rsplit("/", 1)[0] if "/" in _env("DATABASE_PATH", "data/personadock.db") else PROJECT_ROOT / "data"
DATA_DIR = PROJECT_ROOT / "data"  # Always relative to project root
PERSONAS_DIR = DATA_DIR / "personas"
TEMPLATES_DIR = PERSONAS_DIR / "templates"
EXPORTS_DIR = DATA_DIR / "exports"
AVATARS_DIR = DATA_DIR / "avatars"
MEDIA_DIR = DATA_DIR / "media"
DB_PATH = PROJECT_ROOT / _env("DATABASE_PATH", "data/personadock.db")
SETTINGS_PATH = DATA_DIR / "user_settings.json"
LOGS_DIR = PROJECT_ROOT / "logs"

# Cloud mode: public multi-visitor deployment (Streamlit Community Cloud).
# Each visitor then gets private in-memory conversations and settings, and
# everything that writes to shared disk (persona editor, logs, profile avatar)
# is hidden. Force with PERSONADOCK_CLOUD_MODE=1 / 0.
def _detect_cloud_mode() -> bool:
    flag = os.environ.get("PERSONADOCK_CLOUD_MODE")
    if flag is not None and flag.strip() != "":
        return flag.strip().lower() in ("1", "true", "yes", "on")
    return str(PROJECT_ROOT).startswith("/mount/src/") or os.environ.get("HOSTNAME") == "streamlit"

CLOUD_MODE = _detect_cloud_mode()

# Logging
LOG_LEVEL = _env("LOG_LEVEL", "INFO")

# Ollama
OLLAMA_BASE_URL = _env("OLLAMA_ENDPOINT", "http://127.0.0.1:11434")
OLLAMA_TIMEOUT = int(_env("OLLAMA_TIMEOUT", "30"))  # seconds

# External TTS server (OpenAI-compatible /v1/audio/speech), optional.
# Empty = voice synthesis goes through Ollama unless set in the UI.
TTS_BASE_URL = _env("TTS_ENDPOINT", "")
TTS_TIMEOUT = int(_env("TTS_TIMEOUT", "90"))  # seconds

# Chat
MAX_HISTORY_MESSAGES = 20
DEFAULT_TEMPERATURE = 0.7
DEFAULT_TOP_P = 0.85
STREAMING_ENABLED = True  # Enable real-time token streaming
DEFAULT_NUM_PREDICT = 600  # Max tokens per response (forces concision)
DEFAULT_REPEAT_PENALTY = 1.3  # Penalize repeated tokens (1.0 = no penalty, higher = more variety)
DEFAULT_REPEAT_LAST_N = 256  # How many tokens back to check for repetition
REPETITION_WINDOW = 200  # Characters to check for repetition
REPETITION_THRESHOLD = 3  # Stop if same block repeats N times
DEFAULT_STOP_TOKENS = [
    "[Author", "[Scenario", "[Note", "[Concision",
    "[Style", "[CONTEXT", "\nUser:",
]

# Lorebook
MAX_LORE_ENTRIES = 5
MAX_LORE_TOKENS = 500

# Avatars / Images
AVATAR_MAX_SIZE_MB = 5
AVATAR_TARGET_SIZE = (512, 512)  # Auto-resize uploaded avatars to this size
AVATAR_ALLOWED_EXTENSIONS = ["png", "jpg", "jpeg", "webp", "gif"]

# Chat Media (Vision images & Audio clips)
CHAT_IMAGE_MAX_DIM = 1024  # Max width/height in px before sending to Ollama Vision
CHAT_IMAGE_MAX_SIZE_MB = 15
CHAT_IMAGE_ALLOWED_EXTENSIONS = ["png", "jpg", "jpeg", "webp"]

# Mood System (V2)
MOOD_DETECTION_ENABLED = True  # Keyword-based mood detection
MOOD_UPDATE_FREQUENCY = 50  # Check every N tokens
MOOD_SENSITIVITY = 0.7  # 0.0-1.0

# 24 official moods (ASCII-safe identifiers for filesystem)
MOOD_LIST = [
    "neutre", "calme", "concentre", "enthousiaste", "curieux", "creatif",
    "determine", "amical", "chaleureux", "taquin", "protecteur", "formel",
    "distant", "mefiant", "fatigue", "analytique", "assertif", "conciliant",
    "irrite", "anxieux", "mysterieux", "en_colere", "triste", "melancolique"
]

MOOD_DISPLAY_NAMES = {
    "neutre": "😐 Neutre", "calme": "😌 Calme", "concentre": "🧐 Concentré",
    "enthousiaste": "🤩 Enthousiaste", "curieux": "🤔 Curieux", "creatif": "🎨 Créatif",
    "determine": "💪 Déterminé", "amical": "😊 Amical", "chaleureux": "🤗 Chaleureux",
    "taquin": "😏 Taquin", "protecteur": "🛡️ Protecteur", "formel": "🎩 Formel",
    "distant": "😶 Distant", "mefiant": "🤨 Méfiant", "fatigue": "😴 Fatigué",
    "analytique": "🔍 Analytique", "assertif": "✊ Assertif", "conciliant": "🤝 Conciliant",
    "irrite": "😤 Irrité", "anxieux": "😰 Anxieux", "mysterieux": "🌙 Mystérieux",
    "en_colere": "😡 En colère", "triste": "😢 Triste", "melancolique": "🥀 Mélancolique"
}

# App
APP_TITLE = "PersonaDock"
APP_VERSION = "1.6.0"
PAGE_ICON = "🎭"
DEFAULT_PERSONA_ID = "camille_moreau_001"

# Ensure directories exist
def ensure_data_dirs():
    """Create data directories if they don't exist"""
    DATA_DIR.mkdir(exist_ok=True)
    PERSONAS_DIR.mkdir(exist_ok=True)
    TEMPLATES_DIR.mkdir(exist_ok=True)
    EXPORTS_DIR.mkdir(exist_ok=True)
    AVATARS_DIR.mkdir(exist_ok=True)
    MEDIA_DIR.mkdir(exist_ok=True)
    LOGS_DIR.mkdir(exist_ok=True)

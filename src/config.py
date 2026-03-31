"""Configuration centralisée pour PersonaDock"""

from pathlib import Path

# Paths
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
PERSONAS_DIR = DATA_DIR / "personas"
TEMPLATES_DIR = PERSONAS_DIR / "templates"
EXPORTS_DIR = DATA_DIR / "exports"
AVATARS_DIR = DATA_DIR / "avatars"
DB_PATH = DATA_DIR / "personadock.db"
SETTINGS_PATH = DATA_DIR / "user_settings.json"
LOGS_DIR = PROJECT_ROOT / "logs"

# Ollama
OLLAMA_BASE_URL = "http://127.0.0.1:11434"
OLLAMA_TIMEOUT = 30  # seconds

# Chat
MAX_HISTORY_MESSAGES = 20
DEFAULT_TEMPERATURE = 0.9
DEFAULT_TOP_P = 0.95
STREAMING_ENABLED = True  # Enable real-time token streaming
DEFAULT_NUM_PREDICT = 4096  # Max tokens per response (anti-loop safety)
DEFAULT_REPEAT_PENALTY = 1.3  # Penalize repeated tokens (1.0 = no penalty, higher = more variety)
DEFAULT_REPEAT_LAST_N = 256  # How many tokens back to check for repetition
REPETITION_WINDOW = 200  # Characters to check for repetition
REPETITION_THRESHOLD = 3  # Stop if same block repeats N times

# Lorebook
MAX_LORE_ENTRIES = 5
MAX_LORE_TOKENS = 500

# Avatars / Images
AVATAR_MAX_SIZE_MB = 5
AVATAR_TARGET_SIZE = (512, 512)  # Auto-resize uploaded avatars to this size
AVATAR_ALLOWED_EXTENSIONS = ["png", "jpg", "jpeg", "webp", "gif"]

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
APP_VERSION = "1.2.1"
PAGE_ICON = "🎭"

# Ensure directories exist
def ensure_data_dirs():
    """Create data directories if they don't exist"""
    DATA_DIR.mkdir(exist_ok=True)
    PERSONAS_DIR.mkdir(exist_ok=True)
    TEMPLATES_DIR.mkdir(exist_ok=True)
    EXPORTS_DIR.mkdir(exist_ok=True)
    AVATARS_DIR.mkdir(exist_ok=True)
    LOGS_DIR.mkdir(exist_ok=True)

# 🚀 QuickStart — PersonaDock v1.3.1

---

## 📋 Prerequisites

1. **Python 3.11+**
   ```bash
   python --version  # Should show 3.11 or higher
   ```

2. **Ollama installed and running**
   - Download: https://ollama.ai
   - Start the server:
     ```bash
     ollama serve
     ```
   - In another terminal, download a model:
     ```bash
     ollama pull llama2:7b
     # or
     ollama pull mistral:7b
     ```

---

## ⚡ Installation

### Automatic (recommended)
```bash
cd PersonaDock

install.bat          # Windows CMD
.\install.ps1        # Windows PowerShell
bash install.sh      # Linux/Mac
```

The script creates the venv and installs all dependencies automatically.

### Manual
```bash
cd PersonaDock
python3 -m venv venv

# Activate the venv
source venv/bin/activate       # Linux/Mac
venv\Scripts\activate          # Windows CMD
.\venv\Scripts\Activate.ps1    # Windows PowerShell

# Install dependencies
pip install -r requirements.txt
```

---

## 🎮 Launch the App

### Via launch scripts (recommended)
```bash
start.bat            # Windows CMD
.\start.ps1          # Windows PowerShell
bash start.sh        # Linux/Mac
```

### Manually (venv activated)
```bash
streamlit run src/main.py
```

The app opens automatically at `http://localhost:8501`

---

## 📱 Usage

### 1. Connect to Ollama
In the **sidebar**: click **"Test Connection"** → ✅ Connected

### 2. Select a model
Click **"🔄 Refresh Models"** → choose from the dropdown

### 3. Choose a persona
Click **"🔄 Refresh Personas"** → 7 personas included:
- 🎭 **Éléna Morel** — Investigative journalist, 28
- 🎭 **Victor Beaumont** — Retired detective, 72
- 🎭 **Zoé Chen** — Student / Twitch streamer, 19
- 🎭 **Marcus Wade** — American chef in Paris, 34
- 🤖 **NEXUS-7** — 7th-gen AI with emergent consciousness
- 🎭 **Lukas Weber** — Economics student, Munich, 23
- 🎭 **Camille Moreau** — Brand Manager, Paris, 29

### 4. Create a conversation
Click **"➕ New Conversation"** → start chatting!

### 5. Key features

| Feature | How |
|---|---|
| **Archive a conversation** | 📦 button next to each conversation |
| **Delete an archive** | Check "📦 View archives" → 🗑️ button |
| **Search conversations** | 🔍 field in the sidebar |
| **Stop generation** | Click anywhere during streaming |
| **Reset context** | 🔄 button in Active Configuration |
| **Edit a persona** | "🎨 Persona Editor" tab |
| **Import a persona** | JSON/YAML file uploader in the editor |
| **Export a persona** | 📤 button in the editor |
| **Add emotion images** | "🖼️ Images" tab in the editor |
| **Batch upload emotions** | "🖼️ Images" → "📦 Batch Upload" (name files with the mood) |
| **Conversation Mode** | ⚙️ Settings → toggle "💬 Mode Conversation" |
| **Avatar position** | ⚙️ Settings → Avatar position (left/right/alternating) |
| **View logs** | Sidebar → 🐛 Debug → "📋 View logs" |

---

## ⚙️ Configuration (optional)

Copy `.env.example` to `.env` to override defaults:

```bash
cp .env.example .env
```

Available settings:
```env
OLLAMA_ENDPOINT=http://127.0.0.1:11434   # Change if Ollama is on another machine
OLLAMA_TIMEOUT=30                         # Request timeout in seconds
DATABASE_PATH=data/personadock.db         # Custom DB path
LOG_LEVEL=INFO                            # DEBUG | INFO | WARNING | ERROR
```

---

## 🧪 Run Tests (optional)

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

---

## 🐛 Common Issues

### "Virtual environment not found"
```bash
bash install.sh    # Creates venv + installs everything
```

### "Cannot reach Ollama"
```bash
ollama serve       # Start Ollama in a terminal
```
For network access, remote Ollama, or advanced configuration → see [OLLAMA_SETUP.md](OLLAMA_SETUP.md)

### "No models found"
```bash
ollama pull llama2:7b
```

### "Module not found"
```bash
source venv/bin/activate     # Make sure the venv is activated
pip install -r requirements.txt
```

### Enable remote Ollama (local network)
```bash
# In .env:
OLLAMA_ENDPOINT=http://192.168.1.x:11434
```

### Enable detailed debug logs
```bash
# In .env:
LOG_LEVEL=DEBUG
```
Logs are saved in `logs/personadock.log` and viewable in the sidebar under **🐛 Debug**.

---

## 📚 Documentation

- [OLLAMA_SETUP.md](OLLAMA_SETUP.md) — Full Ollama setup: install, network access, CORS, troubleshooting
- [CHANGELOG](CHANGELOG.md) — Full version history
- [.env.example](.env.example) — All configuration variables
- [LICENSE](LICENSE) — CC BY-NC 4.0

---

**PersonaDock v1.3.1** 🎭

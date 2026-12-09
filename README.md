# PersonaDock

> 🎭 Local Ollama chat interface for advanced roleplay with personas, lorebook and vision support

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.43+-red.svg)](https://streamlit.io)
[![Ollama](https://img.shields.io/badge/Ollama-Local-green.svg)](https://ollama.ai)
[![Version](https://img.shields.io/badge/Version-1.6.0-success.svg)](CHANGELOG.md)
[![License](https://img.shields.io/badge/License-CC%20BY--NC%204.0-lightgrey.svg)](LICENSE)
[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://personadock.streamlit.app)

**▶️ Live demo: [personadock.streamlit.app](https://personadock.streamlit.app)** — scripted demo mode, no install needed (real chat requires your own Ollama).

## 🎯 What is PersonaDock?

PersonaDock is a Streamlit-based chat application that connects to a local Ollama instance to chat with LLM models through structured personas. Inspired by Backyard AI, it offers a simple but powerful experience for roleplay, AI companionship and **testing marketing messages against target personas**:

- 🎭 **Persona management** — Structured Markdown with YAML frontmatter
- 📚 **Smart Lorebook** — Keyword matching with priorities
- 💬 **Multi-conversations** — Multiple conversations per persona with archive and search
- 💾 **Full persistence** — SQLite + auto-save settings
- 📤 **Import/Export** — Personas as JSON/YAML
- 🌍 **Multilingual** — French, English, Bilingual
- 📷 **Vision support** — Dynamic Ollama capability detection (`/api/tags` & `/api/show`) + native photo attachment in chat bar
- 🎙️ **Voice & Omni Audio** — Local TTS through Ollama (e.g. `lfm3-omni`) **or any local OpenAI-compatible TTS server** (`/v1/audio/speech`), French pronunciation normalization + per-persona lexicon, mic STT (`/v1/audio/transcriptions`), per-persona voices, and hands-free Fluid Voice Mode
- 🖼️ **Living emotional avatars** — 24 moods auto-detected, live swap + contextual breathing/aura animations in both Normal & Conversation modes, animated GIF ready
- 🧠 **Evolutionary memory compression** — Configurable token budget + sliding recent window + automatic rolling summary of older turns
- 🎭 **Streamlit Cloud Demo Mode** — Works out-of-the-box online with default example personas (Camille Moreau & NEXUS-7) + configurable Ollama URL
- 📊 **Out-of-character debrief** — Interest / trust / intent scores, objections, triggers and verified verbatims after any conversation
- 👥 **Persona panel** — One message, several personas, side-by-side comparison
- 📥 **Conversation & panel export** — Markdown reports and CSV
- 🎲 **Reproducible runs** — Fixed seed + inference settings stored with every reply
- 💬 **Conversation Mode** — Face-to-face view with exchange-by-exchange navigation
- 🌊 **Progressive streaming** — Token-by-token responses, stoppable
- 🐛 **Logging** — Daily rotation, debug panel in the UI
- ⚙️ **`.env` config** — Override OLLAMA_ENDPOINT, LOG_LEVEL without touching code
- 🔒 **100% offline and private** — No cloud, no telemetry

## 🚀 Quick Start

### Prerequisites

1. **Python 3.11+**
2. **Ollama** installed and running ([ollama.ai](https://ollama.ai))
   > See [OLLAMA_SETUP.md](OLLAMA_SETUP.md) for full setup instructions, network access, and troubleshooting on Windows / macOS / Linux.
3. At least one model downloaded:
   ```bash
   ollama pull llama3
   ```

### Installation

```bash
cd PersonaDock

# Automatic (recommended)
install.bat          # Windows CMD
.\install.ps1        # Windows PowerShell
./install.sh         # Linux/Mac
```

Or manually:
```bash
python -m venv venv
source venv/bin/activate       # Linux/Mac
venv\Scripts\activate          # Windows CMD
pip install -r requirements.txt
```

### Launch

```bash
# Via launch scripts (recommended)
start.bat            # Windows CMD
.\start.ps1          # Windows PowerShell
./start.sh           # Linux/Mac

# Or manually (venv activated)
streamlit run src/main.py
```

The app opens automatically at `http://localhost:8501`

## ✨ Features

### 🎨 Persona Editor
- **Full CRUD** in the UI: create, edit, duplicate, delete
- **Visual editor** for all fields (identity, prompts, parameters)
- **Lorebook editor**: add/edit/delete entries inline
- **Emotion image manager**: 24 moods with upload/replace/delete
- **Template creation**: assistant, roleplay, blank
- **Markdown preview** — toggle between rendered preview and raw edit

### 🎭 Markdown Personas
- Structured format: YAML frontmatter + Markdown sections
- Fields: identity, system_prompt, style_guidelines, lorebook, scenario, author's note
- **7 included personas**: Éléna (journalist), Victor (retired detective), Zoé (student/streamer), Marcus (chef), NEXUS-7 (AI), Lukas (student), Camille (Brand Manager)
- **3 templates**: blank, assistant, roleplay character
- **Meta-prompt** in `data/personas/templates/META_PROMPT_persona_creator.md` to generate new personas with any AI tool

### 📚 Smart Lorebook
- **Case-insensitive keyword matching** with context
- **Priorities** (1–10) for injection order
- **Automatic token budget** (max 500 tokens, 5 entries per turn)
- **Real-time debug view** of matched entries in sidebar

### 💬 Persistent Conversations
- **Multiple conversations** per persona with SQLite
- **Auto-save** all messages
- **Full history** reloaded each session
- **Rename / Delete / Archive** conversations
- **🔍 Search** by title or message content
- **📦 Archive** with toggle to view/restore/delete archived conversations

### 🎭 Automatic Mood Detection (V2)
- **Response analysis** — 24 moods detected from FR+EN keywords
- ***Italic* action text weighted 2×** — most reliable emotional signal
- **Per-message avatar** — each response stores its mood, image changes independently
- **Mood label** displayed under persona photo
- **Configurable position** — avatars left, right, or alternating

### 💬 Conversation Mode
- **Face-to-face view** — one exchange visible at a time
- **◀▶ Navigation** — browse history exchange by exchange
- **Layout** — user on left, persona on right, dialogues centered

### 🖼️ Avatars & Emotions
- **Avatar in chat** — persona image next to each assistant message
- **24 moods** with customizable images per persona
- **Batch upload** — bulk import with auto-detection of mood from filename
- **Auto-resize 512×512** — automatic optimization on upload
- **Multi-format** — JPG (85% quality), PNG, WebP, GIF (animation preserved)
- **Load animation** — fade + scale on mood change

### 🌍 Multilingual System
- **Per-persona language** — auto, en, fr, bilingual
- **Global user override** — force a language across all personas
- **Hierarchy** — User Setting > Persona Language > Auto

### 📷 Vision, Voice & Omni Audio (Ollama)
- **Dynamic capability detection** via Ollama `/api/tags` & `/api/show` (`vision`, `audio`, `speech`, `thinking`, `tools`) with sidebar badges
- **Native chat photo upload** inside `st.chat_input` (EXIF-corrected, auto-resized to 1024px, persisted per conversation, zoomable in Normal & Conversation Mode)
- **Local Text-to-Speech (TTS)** via `/v1/audio/speech` (e.g., `lfm3-omni`) with automatic voice discovery, optional `*action*` filtering, autoplay, on-demand listen, and decoupled mode (use any LLM + dedicated Ollama speech model)
- **Local Speech-to-Text (STT)** via `/v1/audio/transcriptions` + **Fluid Voice Mode** (hands-free auto-send when recording stops)

### 🗣️ External TTS Server & French Pronunciation

Voice synthesis is no longer tied to Ollama. Keep any chat model and send speech to a dedicated local server, as long as it exposes the OpenAI-compatible `POST /v1/audio/speech` endpoint. **Ollama stays the default**; nothing changes until you switch engines.

**Configure it** in the sidebar, **🎙️ Voix & Audio** → enable **Synthèse vocale** → **Moteur vocal: Serveur TTS**:

| Field | What to enter |
|---|---|
| **URL du serveur TTS** | Server root, without `/v1` (e.g. `http://127.0.0.1:8880`). Default can also come from `TTS_ENDPOINT` in `.env` |
| **Modèle** | The model name your server expects (default `kokoro`) |
| **Voix disponibles** | Optional comma-separated list, for servers that do not advertise their voices |
| **Voix** | A fixed voice for everyone, or **Persona** to use each persona's own server voice |
| **🔌 Tester le serveur TTS** | Lists the voices and models the server advertises, then plays a short French sample |

Voices are discovered on a best-effort basis (`/v1/audio/voices`, `/v1/voices`, `/voices`); there is no standard route, hence the manual list. Each persona stores one voice per engine (**Voix Ollama** and **Voix serveur TTS** in the Persona Editor), because voice names differ between servers. The audio format is detected from the response, so servers answering in MP3 work too. In cloud mode the TTS URL goes through the same public-https guard as the Ollama URL.

**Which server for French?** Checked against each project's repository or model card on 2026-12-09. Nothing here was evaluated by ear: test with your own scripts before committing to one.

| Server | French voices | Licence (model / server) | Notes |
|---|---|---|---|
| [Kokoro-FastAPI](https://github.com/remsky/Kokoro-FastAPI) + [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) | 1 (`ff_siwis`, female; graded B- by its authors) | Apache-2.0 / Apache-2.0 | Simplest start, runs on CPU, port 8880, lists voices and models, WAV supported. `docker run -p 8880:8880 ghcr.io/remsky/kokoro-fastapi-cpu:latest` |
| [speaches](https://github.com/speaches-ai/speaches) with Piper or Kokoro voices | Piper has several `fr_FR` voices (siwis, tom, upmc, gilles, mls) | per voice (siwis: CC BY 4.0) / MIT | CPU, port 8000, models downloaded on demand; no voice-listing route, so fill in the manual list |
| [Pocket TTS](https://github.com/kyutai-labs/pocket-tts) behind an OpenAI-compatible wrapper | 1 (`estelle`) + cloning from a WAV | CC BY 4.0 (gated download) / wrapper-dependent | CPU-only and fast; French support in third-party wrappers was not confirmed |
| [LocalAI](https://github.com/mudler/LocalAI) | depends on the backend (Piper, Pocket TTS, …) | per backend / MIT | Generic gateway, port 8080 |
| [Voxtral TTS](https://huggingface.co/mistralai/Voxtral-4B-TTS-2603) via vLLM-Omni | 9 languages incl. French, preset voices | **CC BY-NC 4.0 (non-commercial)** | Needs a ≥16 GB GPU |

**Kokoro-FastAPI without Docker (Apple Silicon)** — tested on 2026-12-09 on an M1 Max; needs [uv](https://docs.astral.sh/uv/):

```bash
git clone https://github.com/remsky/Kokoro-FastAPI.git && cd Kokoro-FastAPI
uv venv --python 3.12
# If the pyopenjtalk build stops on "ld: library 'c++' not found":
export SDKROOT=$(xcrun --show-sdk-path) LIBRARY_PATH="$(xcrun --show-sdk-path)/usr/lib"
./start-gpu_mac.sh   # installs, downloads the model (~330 MB), serves on port 8880
```

Then in PersonaDock: URL `http://127.0.0.1:8880`, model `kokoro`. A persona with no server voice of its own gets the first French voice the server lists (`ff_siwis` here). Kokoro-FastAPI applies no text normalization of its own for French, so keep **Prononciation française** on.

Also checked and **not** recommended as a default: XTTS-v2 (Coqui Public Model License, non-commercial only, no maintained OpenAI-compatible server found), Chatterbox Multilingual (announced as retired and unmaintained by its authors in August 2026), `openedai-speech` (archived January 2026), and the original `rhasspy/piper` repository (archived; development moved to the GPL-3.0 `OHF-Voice/piper1-gpl`, whose own HTTP server is not OpenAI-compatible).

**French pronunciation.** Before synthesis, with either engine, the text is rewritten the way it is spoken (toggle **Prononciation française**, on by default, skipped for English exchanges):

| Written | Sent to the voice |
|---|---|
| `49 €`, `49,90 €`, `1 200 € HT` | quarante-neuf euros · quarante-neuf euros quatre-vingt-dix · mille deux cents euros hors taxes |
| `-20 %`, `3,5 %` | moins vingt pour cent · trois virgule cinq pour cent |
| `14h30`, `24h/24`, `12/03/2025` | quatorze heures trente · vingt-quatre heures sur vingt-quatre · douze mars deux mille vingt-cinq |
| `1er`, `5 km`, `9/10`, `06 12 34 56 78` | premier · cinq kilomètres · neuf sur dix · zéro six, douze, … |
| `M. Dupont`, `etc.`, `RDV`, `TVA`, `SNCF` | monsieur Dupont · et cetera · rendez-vous · té vé a · esse enne cé effe |

For brands and English words, add a **pronunciation lexicon**, one `word = spoken form` per line (whole words, case-insensitive). The spoken form is sent to the voice exactly as typed:

```
iPhone = aïe-fone
SaaS = sasse
```

There is a global lexicon (**🎙️ Voix & Audio → 📖 Lexique & aperçu**) and one per persona (**Persona Editor → 📖 Lexique de prononciation**, stored under `voice.lexicon` in the persona file); the persona's entries win. Both places show a live preview of the exact text sent to the voice. The rules live in `src/core/fr_normalizer.py`, a pure module with no network access.

### ☁️ Streamlit Community Cloud Deployment
A public demo is live at **https://personadock.streamlit.app**. To deploy your own, PersonaDock runs out-of-the-box on [Streamlit Community Cloud](https://share.streamlit.io):
1. Point Streamlit Cloud to `mikecastrodemaria/PersonaDock` with main file **`src/main.py`**.
2. Visitors immediately land in **Interactive Demo Mode** with **Camille Moreau** (default) and **NEXUS-7** (both shipped with their 24 mood portraits).
3. Users can also connect their own Ollama instance from the sidebar **URL Ollama** field through a public **https** tunnel (e.g. `cloudflared tunnel --url http://localhost:11434`).

**Cloud mode** is detected automatically on Streamlit Community Cloud (or forced with the secret / env var `PERSONADOCK_CLOUD_MODE = "1"`). It makes the app safe to open to the public:
- each visitor gets private, in-memory conversations and settings — nothing is shared or kept after the session
- the Persona Editor, the debug log panel and the profile avatar upload (all backed by shared disk) are hidden
- the Ollama URL must be a public https host; private, loopback and link-local addresses are refused and redirects are not followed

### 🌊 Progressive Streaming
- **Token-by-token** display with cursor effect
- **⏹️ Stoppable** — click anywhere to interrupt generation
- **Partial save** — incomplete response saved to DB
- **🔄 Context reset** — start fresh without losing DB history
- **Anti-loop protection** — `repeat_penalty`, `repeat_last_n`, repetition detection

### 📊 Marketing Testing — Debrief, Export & Panel
- **Out-of-character debrief** — a separate analysis call scores interest / trust / purchase intent (0–10) and lists objections, triggers, recommendations and verbatims; quotes not found word for word in the transcript are discarded
- **Conversation export** — Markdown report (debrief, mood path, full transcript) or CSV (one row per message with mood and generation settings)
- **Panel tab** — send the same message (or a sequence separated by `---`) to several personas, each in a fresh conversation, then compare scores side by side; Markdown / CSV panel report
- **Reproducibility** — optional fixed generation seed; model and inference settings stored with every reply
- **Lossless context** — `num_ctx` sent to Ollama, scenario kept for the whole conversation, recent messages that exceed the token budget are folded into the rolling summary instead of being dropped

> Personas are simulated by a language model: results guide a message, they do not replace real customer feedback.

### ⚙️ Configuration & Logging
- **`.env` file** — override `OLLAMA_ENDPOINT`, `OLLAMA_TIMEOUT`, `TTS_ENDPOINT`, `TTS_TIMEOUT`, `DATABASE_PATH`, `LOG_LEVEL`
- **Rotating logs** — daily file in `logs/`, 7-day retention
- **Debug panel** — view last logs, context/mood/lore stats, clear logs
- **DEBUG mode** — set `LOG_LEVEL=DEBUG` in `.env` for full detail

### 🧪 Tests

```bash
# (venv activated)
pip install -r requirements-dev.txt
pytest tests/ -v

# With coverage
pytest tests/ --cov=src --cov-report=html
```

## 🏗️ Project Status

**Version**: v1.6.0 — 2026-12-09

**Implemented**:
- [x] Foundation — Ollama + basic chat
- [x] Personas — Markdown parsing + injection
- [x] Persistence — SQLite conversations
- [x] Lorebook — Keyword matching + injection
- [x] Streaming + Polish
- [x] Settings persistence — auto-save preferences
- [x] Language system — multilingual with override
- [x] Vision support — image upload and analysis
- [x] Persona Editor — full CRUD + markdown preview, per-persona widget keys
- [x] Lorebook Editor — add/edit/delete entries
- [x] Emotion Image Manager — 24 moods, auto-resize 512×512
- [x] Batch upload — multi-image import with auto mood detection from filename
- [x] Import/Export Personas — JSON/YAML with format versioning
- [x] Conversation archive — archive/restore/delete with toggle
- [x] Conversation search — by title and message content
- [x] Stop streaming — interrupt generation with partial save
- [x] Context reset — clear context without losing DB
- [x] 7 included personas — Éléna, Victor, Zoé, Marcus, NEXUS-7, Lukas, Camille
- [x] Automatic mood detection — 24 moods, FR+EN, per-message avatar
- [x] Conversation Mode — face-to-face view, exchange navigation
- [x] Avatar position — left / right / alternating
- [x] Rotating logs — daily file + debug panel in UI
- [x] `.env` config — override Ollama endpoint, log level without code changes
- [x] Vision, voice (TTS/STT) & fluid dialogue mode via Ollama Omni models
- [x] Evolutionary memory — rolling summary + verbatim recent window, budget-aware
- [x] Out-of-character debrief — scores, objections, triggers, verified verbatims
- [x] Conversation export — Markdown / CSV
- [x] Panel mode — one message, several personas, comparative report
- [x] Reproducible runs — generation seed + per-reply settings trace
- [x] Cloud mode — per-visitor isolation and locked-down UI for the public demo

**Upcoming**:
- [ ] SQL indexes (performance on large DB)
- [ ] History pagination
- [ ] A/B testing of message variants (repeated runs)
- [ ] Structured marketing persona sheet (frictions, decision criteria, budget)
- [ ] Usage statistics
- [ ] Backyard / CharacterHub import
- [ ] Keyboard shortcuts

## 🛠️ Tech Stack

| Component | Technology |
|---|---|
| UI Framework | Streamlit 1.30+ |
| Backend | Python 3.11+ |
| LLM | Ollama (local, offline) |
| Database | SQLite3 |
| Personas | Structured Markdown (YAML frontmatter) |
| Export/Import | YAML / JSON |
| Logging | Python `logging` + `TimedRotatingFileHandler` |
| Config | Native `.env` (no external dependency) |

## 📁 Project Structure

```
PersonaDock/
├── src/
│   ├── core/
│   │   ├── ollama_client.py    # Ollama HTTP client
│   │   ├── tts_client.py       # External OpenAI-compatible TTS server client
│   │   ├── fr_normalizer.py    # French text normalization + pronunciation lexicon
│   │   ├── database.py         # SQLite layer
│   │   ├── settings.py         # Settings persistence
│   │   ├── logger.py           # Centralized logging (daily rotation)
│   │   └── exceptions.py       # Custom exceptions
│   ├── persona/                # Parsing, validation, management, import/export
│   ├── conversation/
│   │   ├── manager.py          # Persistence, search
│   │   ├── context_builder.py  # Prompt building (persona, lorebook, language)
│   │   ├── context_pipeline.py # Turn context: memory compression + budget overflow
│   │   ├── memory_manager.py   # Rolling summary + verbatim recent window
│   │   ├── generation.py       # Shared inference options (num_ctx, seed, trace)
│   │   ├── debrief.py          # Out-of-character marketing debrief
│   │   ├── panel.py            # Panel runner (same message, several personas)
│   │   └── exporter.py         # Markdown / CSV exports
│   ├── lorebook/               # Keyword matching
│   ├── ui/
│   │   ├── persona_editor.py   # Editor UI + import/export + markdown preview
│   │   ├── emotion_manager.py  # Emotion image management (auto-resize 512×512)
│   │   ├── lorebook_editor.py  # Lorebook CRUD
│   │   ├── tts_helpers.py      # Voice engine, voice and pronunciation resolution
│   │   └── panel.py            # Panel tab
│   ├── utils/text_match.py     # Whole-word keyword matching
│   ├── mood_detector.py        # Automatic mood detection (24 moods, FR+EN)
│   ├── config.py               # Centralized config + .env reader
│   └── main.py                 # Streamlit entry point
├── data/
│   ├── personas/               # 7 included personas + templates
│   │   └── templates/          # blank, assistant, roleplay + META_PROMPT
│   ├── avatars/                # 512×512 images per persona
│   └── exports/                # Manual exports
├── logs/                       # Rotating logs (personadock.log, 7 days)
├── tests/                      # Unit tests (pytest)
├── .env.example                # Configuration template (copy → .env)
├── install.sh / .bat / .ps1    # Install scripts
├── start.sh / .bat / .ps1      # Launch scripts
├── CHANGELOG.md                # Detailed version history
└── requirements.txt            # Python dependencies
```

## 🤝 Contributing

Project in active development. Contributions welcome once the core is stable.

## 📄 License

[Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)](LICENSE)

✅ Free to use, modify and share
❌ Commercial use prohibited (selling, SaaS, paid products)

## 🙏 Inspirations

- [Backyard AI](https://backyard.ai) — UX and features
- [SillyTavern](https://github.com/SillyTavern/SillyTavern) — lorebook system
- [Kobold AI](https://koboldai.net) — local configuration approach

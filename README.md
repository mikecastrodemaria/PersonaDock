# PersonaDock

> 🎭 Interface de chat locale avec Ollama pour du roleplay avancé avec personas, lorebook et vision

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.30+-red.svg)](https://streamlit.io)
[![Ollama](https://img.shields.io/badge/Ollama-Local-green.svg)](https://ollama.ai)
[![Version](https://img.shields.io/badge/Version-1.1.0-success.svg)](CHANGELOG.md)

## 🎯 Objectif

PersonaDock est une application de chat basée sur Streamlit qui se connecte à Ollama pour dialoguer avec des modèles LLM locaux. Inspirée de Backyard AI, elle offre une expérience simple mais puissante pour le roleplay et l'assistance, avec :

- 🎭 **Gestion de personas** - Markdown structuré avec YAML frontmatter
- 📚 **Lorebook intelligent** - Matching keywords avec priorités
- 💬 **Multi-conversations** - Plusieurs conversations par persona
- 💾 **Persistence totale** - SQLite + settings auto-save
- 🌍 **Système multilingue** - Français, English, Bilingual
- 📷 **Vision support** - Upload d'images pour modèles compatibles
- 🌊 **Streaming progressif** - Réponses token par token
- 🔒 **100% offline et privé** - Aucune donnée cloud

## 🚀 Quick Start

### Prérequis

1. **Python 3.11+** installé
2. **Ollama** installé et lancé ([ollama.ai](https://ollama.ai))
3. Au moins un modèle téléchargé :
   ```bash
   ollama pull llama2:7b
   ```

### Installation

```bash
cd PersonaDock

# Installation automatique (recommandé)
install.bat          # Windows CMD
.\install.ps1        # Windows PowerShell
./install.sh         # Linux/Mac / Git Bash
```

Ou manuellement :
```bash
python -m venv venv
venv\Scripts\activate       # Windows CMD
# .\venv\Scripts\Activate.ps1  # PowerShell
# source venv/bin/activate     # Linux/Mac
pip install -r requirements.txt
```

### Lancement

```bash
# Via les scripts de démarrage (recommandé)
start.bat          # Windows CMD
.\start.ps1        # Windows PowerShell
./start.sh         # Linux/Mac / Git Bash

# Ou manuellement (venv activé)
streamlit run src/main.py
```

L'interface s'ouvrira automatiquement dans votre navigateur à `http://localhost:8501`

## ✨ Features Principales

### 🎨 Éditeur de Personas (NEW)
- **CRUD complet** dans l'interface : créer, éditer, dupliquer, supprimer
- **Éditeur visuel** pour tous les champs (identity, prompts, paramètres)
- **Lorebook editor** : ajout/modification/suppression d'entrées inline
- **Gestionnaire d'images émotionnelles** : 24 émotions avec upload/remplacement/suppression
- **Création depuis template** : assistant, roleplay, blank

### 🎭 Personas Markdown
- Format structuré avec frontmatter YAML + sections Markdown
- Parsing complet avec `python-frontmatter`
- Champs: identity, system_prompt, style_guidelines, lorebook, scenario
- Templates inclus: Sage (assistant), Luna Mystique (roleplay)

### 📚 Lorebook Intelligent
- **Keyword matching** case-insensitive avec contexte
- **Priorités** (1-5) pour ordre d'injection
- **Token budget** automatique (max 500 tokens, 5 entries)
- **Debug view** temps réel des entries matchées
- Format Markdown intégré aux personas

### 💬 Conversations Persistantes
- **Multi-conversations** par persona avec SQLite
- **Auto-save** automatique de tous les messages
- **Historique complet** rechargé à chaque session
- **Rename/Delete** conversations facilement
- **Database stats** (conversations, messages, taille DB)

### 🌍 Système Multilingue
- **Persona language** - Défini par persona (auto, en, fr, bilingual)
- **User override** - Forcer une langue globalement
- **Hierarchy** - User Setting > Persona Language > Auto
- **Language injection** - Instructions automatiques au system prompt
- Sage est bilingual, Luna parle anglais par défaut

### 📷 Vision/Multimodal
- **Auto-detection** des modèles vision (LLaVA, BakLLaVA, etc.)
- **Upload images** PNG/JPG/JPEG (multiples supportés)
- **Base64 encoding** automatique pour Ollama
- **Display intégré** images dans historique
- Compatible avec streaming responses

### 💾 Settings Persistence
- **Auto-save** model, persona, langue
- **Auto-load** au démarrage (connection test + preferences)
- Stocké dans `data/user_settings.json`
- Plus besoin de reconfigurer à chaque boot

### 🌊 Streaming Progressif
- **Token-by-token** display avec cursor effect
- **Compatible** avec lorebook et vision
- **Error handling** pour streams interrompus
- Configurable via `STREAMING_ENABLED`

### Tests

```bash
# (venv activé)
pip install -r requirements-dev.txt
pytest tests/ -v

# Avec coverage
pytest tests/ --cov=src --cov-report=html
```

## 📖 Documentation

**Planning & Architecture** :
- [Cahier des Charges](CAHIER_DES_CHARGES.md) - Spécifications initiales
- [Décisions d'Architecture](ARCHITECTURE_DECISIONS.md) - Choix techniques détaillés
- [Plan d'Implémentation](docs/IMPLEMENTATION_PLAN.md) - Roadmap milestones

**Features** :
- [Spécification Humeurs Dynamiques](docs/MOODS_FEATURE_SPEC.md) - Feature V2
- [Référence 24 Émotions](docs/MOODS_REFERENCE.md) - Liste complète + keywords

**Session Notes** :
- [Session Planning 2026-02-12](SESSION_2026-02-12_PLANNING.md)

## 🏗️ Statut du Projet

**Phase** : v1.1.0 - 2026-03-14

**Features implémentées** :
- [x] **Milestone 1** : Foundation - Ollama + chat basique
- [x] **Milestone 2** : Personas - Markdown parsing + injection
- [x] **Milestone 3** : Persistence - SQLite conversations
- [x] **Milestone 4** : Lorebook - Keyword matching + injection
- [x] **Milestone 5** : Streaming + Polish - UI finale
- [x] **Settings Persistence** - Auto-save preferences
- [x] **Language System** - Multilingual avec override
- [x] **Vision Support** - Upload + analyse d'images
- [x] **Persona Editor** - CRUD complet dans l'UI (créer, éditer, dupliquer, supprimer)
- [x] **Lorebook Editor** - Ajout/modification/suppression d'entrées lorebook
- [x] **Emotion Image Manager** - Gestion des 24 images d'émotions faciales

**V2 Features** (à venir) :
- [ ] Humeurs dynamiques (détection auto + changement avatar en temps réel)
- [ ] Système mémoire avancé (pinned facts, extraction auto, résumés)
- [ ] Export/Import personas JSON/YAML

## 🛠️ Stack Technique

- **UI Framework** : Streamlit 1.30+
- **Backend** : Python 3.11+
- **LLM** : Ollama (local, offline)
- **Database** : SQLite3
- **Personas** : Markdown structuré (frontmatter YAML)
- **Export/Import** : YAML/JSON

## 📁 Structure du Projet

```
PersonaDock/
├── src/
│   ├── core/              # Ollama client, database, config
│   ├── persona/           # Persona parsing et management
│   ├── conversation/      # Context building, persistence
│   ├── lorebook/          # Keyword matching
│   ├── ui/                # Streamlit UI components
│   │   ├── persona_editor.py  # Éditeur principal persona
│   │   ├── emotion_manager.py # Gestion images émotions
│   │   └── lorebook_editor.py # CRUD lorebook entries
│   └── main.py            # Point d'entrée
├── venv/                  # Environnement virtuel Python (gitignored)
├── data/
│   ├── personas/          # Fichiers .md des personas
│   ├── avatars/           # Images d'avatars/émotions par persona
│   └── personadock.db     # SQLite conversations
├── tests/                 # Tests unitaires (pytest)
├── docs/                  # Documentation complète
├── install.bat             # Installer Windows CMD
├── install.ps1             # Installer Windows PowerShell
├── install.sh              # Installer Linux/Mac/Git Bash
├── start.bat               # Launcher Windows CMD
├── start.ps1               # Launcher Windows PowerShell
├── start.sh                # Launcher Linux/Mac/Git Bash
├── ARCHITECTURE_DECISIONS.md
└── requirements.txt
```

## 🤝 Contribution

Projet en développement initial. Les contributions seront les bienvenues une fois le MVP stable.

## 📄 Licence

À définir

## 🙏 Inspirations

- Backyard AI (UX et features)
- SillyTavern (lorebook)
- Kobold AI (configuration locale)

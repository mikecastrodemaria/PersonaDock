# PersonaDock

> 🎭 Interface de chat locale avec Ollama pour du roleplay avancé avec personas, lorebook et vision

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.30+-red.svg)](https://streamlit.io)
[![Ollama](https://img.shields.io/badge/Ollama-Local-green.svg)](https://ollama.ai)
[![Version](https://img.shields.io/badge/Version-1.3.1-success.svg)](CHANGELOG.md)
[![License](https://img.shields.io/badge/License-CC%20BY--NC%204.0-lightgrey.svg)](LICENSE)

## 🎯 Objectif

PersonaDock est une application de chat basée sur Streamlit qui se connecte à Ollama pour dialoguer avec des modèles LLM locaux. Inspirée de Backyard AI, elle offre une expérience simple mais puissante pour le roleplay et l'assistance, avec :

- 🎭 **Gestion de personas** - Markdown structuré avec YAML frontmatter
- 📚 **Lorebook intelligent** - Matching keywords avec priorités
- 💬 **Multi-conversations** - Plusieurs conversations par persona avec archivage et recherche
- 💾 **Persistence totale** - SQLite + settings auto-save
- 📤 **Import/Export** - Personas en JSON/YAML
- 🌍 **Système multilingue** - Français, English, Bilingual
- 📷 **Vision support** - Upload d'images pour modèles compatibles
- 🖼️ **Avatars émotionnels** - 24 émotions détectées automatiquement, avatar change par message
- 💬 **Mode Conversation** - Vue face-à-face avec navigation échange par échange
- 🌊 **Streaming progressif** - Réponses token par token avec arrêt possible
- 🐛 **Logging** - Rotation journalière, panel debug dans l'UI
- ⚙️ **Config `.env`** - Surcharge OLLAMA_ENDPOINT, LOG_LEVEL sans toucher au code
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
- **5 personas inclus** : Éléna (journaliste), Victor (commissaire retraité), Zoé (étudiante/streameuse), Marcus (chef cuisinier), NEXUS-7 (IA)
- **3 templates** : blank, assistant, roleplay character
- **Aperçu rendu** dans l'éditeur (toggle ✏️ Éditer / 👁️ Aperçu)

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
- **Rename/Delete/Archive** conversations facilement
- **🔍 Recherche** par titre ou contenu des messages
- **📦 Archivage** avec toggle pour voir/restaurer les archives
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

### 📤 Import/Export Personas (NEW)
- **Export JSON** — Bouton download dans l'éditeur, tous les champs inclus
- **Import JSON/YAML** — File uploader avec gestion des conflits d'ID
- **Format versionné** — `_format_version` + `_exported_at` pour compatibilité future

### 🌊 Streaming Progressif
- **Token-by-token** display avec cursor effect
- **⏹️ Arrêt possible** — Cliquer n'importe où interrompt la génération
- **Sauvegarde partielle** — Réponse incomplète conservée en DB
- **🔄 Reset contexte** — Repartir d'un prompt propre sans perdre l'historique
- Configurable via `STREAMING_ENABLED`

### 🎭 Détection d'Humeur Automatique (V2)
- **Analyse des réponses** — 24 humeurs détectées depuis les mots-clés FR+EN
- **Texte en *italiques* pondéré 2×** — les actions du persona sont le signal le plus fiable
- **Avatar par message** — chaque réponse stocke son humeur, l'image change indépendamment
- **Label d'humeur** affiché sous la photo du persona
- **Position configurable** — avatars à gauche, droite, ou en quinconce

### 💬 Mode Conversation
- **Vue face-à-face** — un seul échange visible à la fois
- **Navigation ◀▶** — parcourir l'historique échange par échange
- **Layout** — utilisateur à gauche, persona à droite, dialogues centrés

### 🖼️ Avatars & Émotions
- **Avatar dans le chat** — L'image du persona s'affiche à côté de chaque message assistant
- **24 émotions** avec images personnalisables par persona
- **Batch upload** — Import multiple images, détection auto de l'émotion depuis le nom de fichier
- **Auto-resize 512×512** — Optimisation automatique à l'upload
- **Multi-format** — JPG (qualité 85%), PNG, WebP, GIF (animé préservé)
- **Animation** — fade + scale au changement d'humeur

### ⚙️ Configuration & Logging
- **Fichier `.env`** — surcharger `OLLAMA_ENDPOINT`, `OLLAMA_TIMEOUT`, `DATABASE_PATH`, `LOG_LEVEL`
- **Logs rotatifs** — fichier journalier dans `logs/`, 7 jours de rétention
- **Panel Debug** — voir les derniers logs, stats contexte/humeur/lore, vider les logs
- **Mode DEBUG** — `LOG_LEVEL=DEBUG` dans `.env` pour voir tous les détails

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

**Phase** : v1.3.1 - 2026-03-31

**Features implémentées** :
- [x] **Milestone 1** : Foundation - Ollama + chat basique
- [x] **Milestone 2** : Personas - Markdown parsing + injection
- [x] **Milestone 3** : Persistence - SQLite conversations
- [x] **Milestone 4** : Lorebook - Keyword matching + injection
- [x] **Milestone 5** : Streaming + Polish - UI finale
- [x] **Settings Persistence** - Auto-save preferences
- [x] **Language System** - Multilingual avec override
- [x] **Vision Support** - Upload + analyse d'images
- [x] **Persona Editor** - CRUD complet + aperçu markdown, clés widgets par persona (fix reload)
- [x] **Lorebook Editor** - Ajout/modification/suppression d'entrées lorebook
- [x] **Emotion Image Manager** - 24 émotions, auto-resize 512×512, JPG/PNG/WebP/GIF
- [x] **Batch Upload Émotions** - Import multiple avec détection auto depuis le nom de fichier
- [x] **Import/Export Personas** - JSON/YAML avec versioning format
- [x] **Archivage Conversations** - Archive/désarchive/suppression avec toggle
- [x] **Recherche Conversations** - Par titre et contenu
- [x] **Stop Streaming** - Arrêt de génération avec sauvegarde partielle
- [x] **Reset Contexte** - Remise à zéro sans perte DB
- [x] **7 Personas inclus** - Éléna, Victor, Zoé, Marcus, NEXUS-7, Lukas, Camille
- [x] **Détection humeur automatique** - 24 moods, FR+EN, avatar par message
- [x] **Mode Conversation** - Vue face-à-face, navigation échange par échange
- [x] **Position avatars** - Gauche / droite / quinconce
- [x] **Logging rotatif** - Fichier journalier + panel debug dans l'UI
- [x] **Config .env** - Surcharge OLLAMA_ENDPOINT, LOG_LEVEL sans modifier le code

**À venir** :
- [ ] Indexes SQL (performance sur grande DB)
- [ ] Pagination historique
- [ ] Résumé automatique de contexte
- [ ] Statistiques d'usage
- [ ] Import Backyard / CharacterHub
- [ ] Raccourcis clavier

## 🛠️ Stack Technique

- **UI Framework** : Streamlit 1.30+
- **Backend** : Python 3.11+
- **LLM** : Ollama (local, offline)
- **Database** : SQLite3
- **Personas** : Markdown structuré (frontmatter YAML)
- **Export/Import** : YAML/JSON
- **Logging** : Python `logging` + `TimedRotatingFileHandler`
- **Config** : `.env` natif (sans dépendance externe)

## 📁 Structure du Projet

```
PersonaDock/
├── src/
│   ├── core/                  # Ollama client, database, settings, exceptions
│   ├── persona/               # Persona parsing, validation, management, import/export
│   ├── conversation/          # Context building, persistence, search
│   ├── lorebook/              # Keyword matching
│   ├── ui/                    # Streamlit UI components
│   │   ├── persona_editor.py  # Éditeur principal + import/export + aperçu markdown
│   │   ├── emotion_manager.py # Gestion images émotions (auto-resize 512×512)
│   │   └── lorebook_editor.py # CRUD lorebook entries
│   ├── core/
│   │   ├── ollama_client.py   # Client HTTP Ollama
│   │   ├── database.py        # SQLite
│   │   ├── settings.py        # Persistence préférences
│   │   ├── logger.py          # Logging centralisé (rotation journalière)
│   │   └── exceptions.py      # Exceptions custom
│   ├── config.py              # Configuration centralisée + lecture .env
│   └── main.py                # Point d'entrée Streamlit
├── data/
│   ├── personas/              # 5 personas inclus + templates
│   │   ├── elena_morel_001.md
│   │   ├── victor_beaumont_001.md
│   │   ├── zoe_chen_001.md
│   │   ├── marcus_wade_001.md
│   │   ├── nexus_7_001.md
│   │   └── templates/         # blank, helpful_assistant, roleplay_character
│   ├── avatars/               # Images 512×512 par persona (JPG/PNG/WebP/GIF)
│   ├── exports/               # Exports manuels
│   └── personadock.db         # SQLite conversations
├── logs/                      # Logs rotatifs (personadock.log, 7 jours)
├── tests/                     # Tests unitaires (pytest)
├── .env.example               # Template configuration (copier → .env)
├── install.sh / .bat / .ps1   # Scripts d'installation
├── start.sh / .bat / .ps1     # Scripts de lancement
├── CHANGELOG.md               # Historique détaillé des versions
└── requirements.txt           # Dépendances Python
```

## 🤝 Contribution

Projet en développement initial. Les contributions seront les bienvenues une fois le MVP stable.

## 📄 Licence

[Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)](LICENSE)

✅ Libre d'utiliser, modifier et partager
❌ Interdit à des fins commerciales (vente, SaaS, produit payant)

## 🙏 Inspirations

- Backyard AI (UX et features)
- SillyTavern (lorebook)
- Kobold AI (configuration locale)

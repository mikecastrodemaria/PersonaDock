# Plan d'Implémentation Détaillé - PersonaDock MVP v1.0

> Roadmap technique avec étapes concrètes, tests, et estimations

**Dernière mise à jour** : 2026-02-12
**Statut** : Planning Phase
**Version cible** : MVP v1.0

---

## 🎯 Objectif MVP v1.0

Application Streamlit fonctionnelle permettant de :
- ✅ Se connecter à Ollama local
- ✅ Chatter avec des personas personnalisés (format Markdown)
- ✅ Gérer plusieurs conversations par persona
- ✅ Injecter automatiquement du lore basé sur keywords
- ✅ Streamer les réponses token par token
- ✅ Persister conversations dans SQLite

**Durée estimée** : 8-10 jours de développement effectif

---

## 📦 Stack Technique Finale

```python
# requirements.txt
streamlit>=1.30.0
requests>=2.31.0
python-frontmatter>=1.0.0
pyyaml>=6.0
python-dateutil>=2.8.2

# requirements-dev.txt
pytest>=7.4.0
pytest-mock>=3.12.0
black>=23.0.0
ruff>=0.1.0
```

---

## 🏗️ Structure du Projet

```
PersonaDock/
├── src/
│   ├── __init__.py
│   ├── main.py                      # Point d'entrée Streamlit
│   ├── config.py                    # Configuration centralisée
│   │
│   ├── core/
│   │   ├── __init__.py
│   │   ├── ollama_client.py         # Client HTTP Ollama
│   │   ├── database.py              # Gestion SQLite
│   │   └── exceptions.py            # Exceptions custom
│   │
│   ├── persona/
│   │   ├── __init__.py
│   │   ├── models.py                # Dataclasses Persona
│   │   ├── parser.py                # Parse Markdown
│   │   ├── manager.py               # CRUD personas
│   │   └── validator.py             # Validation format
│   │
│   ├── conversation/
│   │   ├── __init__.py
│   │   ├── models.py                # Dataclasses Conversation/Message
│   │   ├── manager.py               # CRUD conversations
│   │   └── context_builder.py      # Orchestration prompt
│   │
│   ├── lorebook/
│   │   ├── __init__.py
│   │   ├── models.py                # Dataclass LoreEntry
│   │   └── matcher.py               # Matching keywords
│   │
│   ├── ui/
│   │   ├── __init__.py
│   │   ├── app.py                   # Layout principal Streamlit
│   │   ├── chat.py                  # Zone chat
│   │   ├── sidebar.py               # Personas + conversations
│   │   └── inspector.py             # Panneau settings (optionnel MVP)
│   │
│   └── utils/
│       ├── __init__.py
│       ├── logger.py                # Logging configuré
│       └── file_utils.py            # Helpers fichiers
│
├── data/
│   ├── personas/
│   │   └── templates/
│   │       ├── blank.md
│   │       ├── roleplay_character.md
│   │       └── helpful_assistant.md
│   ├── personadock.db               # Créé au runtime
│   └── exports/                     # Exports manuels
│
├── tests/
│   ├── __init__.py
│   ├── conftest.py                  # Fixtures pytest
│   ├── test_ollama_client.py
│   ├── test_persona_parser.py
│   ├── test_context_builder.py
│   └── test_lorebook_matcher.py
│
├── docs/
│   ├── fr/
│   │   ├── README.md
│   │   ├── installation.md
│   │   └── quick-start.md
│   ├── en/
│   │   ├── README.md
│   │   ├── installation.md
│   │   └── quick-start.md
│   └── IMPLEMENTATION_PLAN.md       # Ce document
│
├── .gitignore
├── .env.example
├── requirements.txt
├── requirements-dev.txt
├── README.md
├── ARCHITECTURE_DECISIONS.md
└── CHANGELOG.md
```

---

## 🚀 Milestones de Développement

### Milestone 1 : Foundation (Jours 1-2)

**Objectif** : Connexion Ollama + chat basique sans persona

#### Tâches

**1.1 Setup Projet**
- [ ] Créer structure dossiers
- [ ] Initialiser Git
- [ ] Créer `requirements.txt` et `requirements-dev.txt`
- [ ] Setup `.gitignore` (venv, `.db`, `__pycache__`, etc.)
- [ ] Créer `config.py` avec constantes

**1.2 Client Ollama**
```python
# src/core/ollama_client.py

import requests
from typing import Dict, List, Optional, Generator
from .exceptions import OllamaConnectionError, OllamaAPIError

class OllamaClient:
    def __init__(self, base_url: str = "http://127.0.0.1:11434"):
        self.base_url = base_url
        self.timeout = 30

    def test_connection(self) -> bool:
        """Test si Ollama est accessible"""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            return response.status_code == 200
        except requests.exceptions.RequestException:
            return False

    def list_models(self) -> List[Dict]:
        """Récupère la liste des modèles installés"""
        try:
            response = requests.get(
                f"{self.base_url}/api/tags",
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json().get("models", [])
        except requests.exceptions.RequestException as e:
            raise OllamaConnectionError(f"Cannot reach Ollama: {e}")

    def chat(
        self,
        model: str,
        messages: List[Dict],
        options: Optional[Dict] = None,
        stream: bool = False
    ) -> Generator[str, None, None] | str:
        """
        Envoie une requête chat à Ollama

        Args:
            model: Nom du modèle (ex: "llama2:7b")
            messages: Liste de messages [{"role": "user", "content": "..."}]
            options: Options d'inférence {temperature, top_p, ...}
            stream: Si True, retourne generator, sinon string complète
        """
        payload = {
            "model": model,
            "messages": messages,
            "stream": stream
        }

        if options:
            payload["options"] = options

        try:
            response = requests.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=self.timeout if not stream else None,
                stream=stream
            )
            response.raise_for_status()

            if stream:
                return self._stream_response(response)
            else:
                return response.json()["message"]["content"]

        except requests.exceptions.RequestException as e:
            raise OllamaAPIError(f"Chat request failed: {e}")

    def _stream_response(self, response) -> Generator[str, None, None]:
        """Parse streaming response from Ollama"""
        import json

        for line in response.iter_lines():
            if line:
                chunk = json.loads(line)
                if not chunk.get("done"):
                    yield chunk["message"]["content"]
```

- [ ] Implémenter `OllamaClient`
- [ ] Créer `exceptions.py` avec `OllamaConnectionError`, `OllamaAPIError`
- [ ] Tester manuellement connexion

**1.3 UI Basique Streamlit**
```python
# src/main.py

import streamlit as st
from core.ollama_client import OllamaClient

st.set_page_config(page_title="PersonaDock", layout="wide")

# Init client
if "ollama_client" not in st.session_state:
    st.session_state.ollama_client = OllamaClient()

# Test connexion
st.title("PersonaDock")

with st.sidebar:
    st.header("Connection")

    if st.button("Test Ollama Connection"):
        if st.session_state.ollama_client.test_connection():
            st.success("✅ Ollama connected")

            # Liste modèles
            models = st.session_state.ollama_client.list_models()
            st.write(f"Found {len(models)} models")
            for model in models:
                st.write(f"- {model['name']}")
        else:
            st.error("❌ Cannot reach Ollama")
            st.info("Make sure Ollama is running: `ollama serve`")

# Chat basique
st.header("Chat")

if "messages" not in st.session_state:
    st.session_state.messages = []

# Afficher historique
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# Input utilisateur
if prompt := st.chat_input("Type a message..."):
    # Ajouter message user
    st.session_state.messages.append({"role": "user", "content": prompt})

    with st.chat_message("user"):
        st.markdown(prompt)

    # Réponse assistant (simplifié pour test)
    with st.chat_message("assistant"):
        response = st.session_state.ollama_client.chat(
            model="llama2:7b",  # Hardcodé pour test
            messages=st.session_state.messages,
            stream=False  # Pas de streaming encore
        )
        st.markdown(response)

    st.session_state.messages.append({"role": "assistant", "content": response})
```

- [ ] Créer interface Streamlit basique
- [ ] Tester chat bout-en-bout (hardcodé sans persona)

**Tests Milestone 1**
```python
# tests/test_ollama_client.py

import pytest
from unittest.mock import Mock, patch
from src.core.ollama_client import OllamaClient

def test_connection_success(mocker):
    mocker.patch('requests.get', return_value=Mock(status_code=200))
    client = OllamaClient()
    assert client.test_connection() is True

def test_connection_failure(mocker):
    mocker.patch('requests.get', side_effect=Exception())
    client = OllamaClient()
    assert client.test_connection() is False

def test_list_models(mocker):
    mock_response = Mock()
    mock_response.json.return_value = {
        "models": [{"name": "llama2:7b"}, {"name": "mistral:7b"}]
    }
    mocker.patch('requests.get', return_value=mock_response)

    client = OllamaClient()
    models = client.list_models()
    assert len(models) == 2
    assert models[0]["name"] == "llama2:7b"
```

- [ ] Écrire tests unitaires `OllamaClient`
- [ ] Lancer `pytest tests/`

**Validation Milestone 1** ✅
- Application lance sans erreur
- Connexion Ollama OK
- Liste modèles affichée
- Envoi message → réponse reçue

---

### Milestone 2 : Personas (Jours 3-5)

**Objectif** : Charger personas depuis Markdown, injecter system prompt

#### Tâches

**2.1 Format Markdown Personas**

Créer template :
```markdown
# data/personas/templates/roleplay_character.md

---
id: example_001
name: Example Character
type: roleplay
model_preference: llama2:7b
temperature: 0.9
top_p: 0.95
created_at: 2024-02-12T10:00:00Z
version: 1.0
avatar:
  default: null
  moods: {}
---

# Identity

**Name:** [Character Name]
**Age:** [Age]
**Appearance:** [Description]
**Personality:** [Traits]

## Background

[Character backstory and context]

---

# System Prompt

You are [Character Name], [brief description of role and personality].

**Rules:**
- Stay in character at all times
- Use descriptive narration for actions in *italics*
- Speak in first person
- Show emotions through actions, not statements

**Style:**
- Tone: [e.g., playful, serious, mysterious]
- Length: [e.g., 2-3 paragraphs per response]

---

# Lorebook

## Entry: Example Location
**Keywords:** location, place, city
**Priority:** 5
**Content:**
Description of an important location in the character's world.

## Entry: Example Relationship
**Keywords:** name, relationship, friend
**Priority:** 3
**Content:**
Description of a key relationship or person.

---

# Author's Note

[Optional: Brief instruction applied to every turn, e.g., "Keep tension high"]

---

# Scenario

[Optional: Opening scene or initial context]
```

- [ ] Créer 3 templates (roleplay_character, helpful_assistant, blank)
- [ ] Documenter format dans `docs/fr/format-markdown.md`

**2.2 Parser Markdown**
```python
# src/persona/parser.py

import frontmatter
import re
from pathlib import Path
from typing import Dict, List
from .models import Persona, LoreEntry
from .validator import validate_persona_frontmatter

class PersonaParser:
    @staticmethod
    def parse_markdown_file(file_path: Path) -> Persona:
        """Parse un fichier .md et retourne un objet Persona"""

        with open(file_path, 'r', encoding='utf-8') as f:
            post = frontmatter.load(f)

        # Valider frontmatter
        metadata = validate_persona_frontmatter(post.metadata)

        # Parser sections Markdown
        sections = PersonaParser._parse_sections(post.content)

        # Parser lorebook
        lore_entries = PersonaParser._parse_lorebook(
            sections.get('Lorebook', '')
        )

        return Persona(
            id=metadata['id'],
            name=metadata['name'],
            type=metadata.get('type', 'roleplay'),
            model_preference=metadata.get('model_preference'),
            temperature=metadata.get('temperature', 0.9),
            top_p=metadata.get('top_p', 0.95),
            avatar=metadata.get('avatar', {'default': None, 'moods': {}}),
            version=metadata.get('version', '1.0'),
            identity=sections.get('Identity', ''),
            system_prompt=sections.get('System Prompt', ''),
            lorebook=lore_entries,
            authors_note=sections.get("Author's Note", ''),
            scenario=sections.get('Scenario', ''),
            file_path=file_path
        )

    @staticmethod
    def _parse_sections(content: str) -> Dict[str, str]:
        """Découpe le contenu Markdown en sections"""
        sections = {}
        current_section = None
        current_content = []

        for line in content.split('\n'):
            # Détection titre de section (# Title)
            if line.startswith('# ') and not line.startswith('## '):
                if current_section:
                    sections[current_section] = '\n'.join(current_content).strip()
                current_section = line[2:].strip()
                current_content = []
            else:
                current_content.append(line)

        # Dernière section
        if current_section:
            sections[current_section] = '\n'.join(current_content).strip()

        return sections

    @staticmethod
    def _parse_lorebook(lorebook_text: str) -> List[LoreEntry]:
        """Parse les entrées de lorebook"""
        entries = []

        # Regex pour matcher les entrées
        # Format: ## Entry: Title
        entry_pattern = re.compile(
            r'## Entry: (.+?)\n\*\*Keywords:\*\* (.+?)\n\*\*Priority:\*\* (\d+)\n\*\*Content:\*\*\n(.+?)(?=\n## Entry:|\Z)',
            re.DOTALL
        )

        for match in entry_pattern.finditer(lorebook_text):
            title = match.group(1).strip()
            keywords_str = match.group(2).strip()
            priority = int(match.group(3))
            content = match.group(4).strip()

            keywords = [k.strip() for k in keywords_str.split(',')]

            entries.append(LoreEntry(
                title=title,
                keywords=keywords,
                priority=priority,
                content=content,
                enabled=True
            ))

        return entries
```

- [ ] Implémenter `PersonaParser`
- [ ] Créer `models.py` avec dataclasses `Persona`, `LoreEntry`
- [ ] Implémenter `validator.py` pour validation frontmatter

**2.3 Persona Manager**
```python
# src/persona/manager.py

from pathlib import Path
from typing import List, Optional
from .parser import PersonaParser
from .models import Persona

class PersonaManager:
    def __init__(self, personas_dir: Path):
        self.personas_dir = personas_dir
        self._cache: Dict[str, Persona] = {}

    def list_personas(self) -> List[Persona]:
        """Liste tous les personas disponibles"""
        personas = []

        for md_file in self.personas_dir.glob("*.md"):
            # Skip templates
            if md_file.parent.name == "templates":
                continue

            try:
                persona = PersonaParser.parse_markdown_file(md_file)
                personas.append(persona)
                self._cache[persona.id] = persona
            except Exception as e:
                print(f"Error parsing {md_file}: {e}")

        return sorted(personas, key=lambda p: p.name)

    def get_persona(self, persona_id: str) -> Optional[Persona]:
        """Récupère un persona par ID"""
        if persona_id in self._cache:
            return self._cache[persona_id]

        # Recherche dans fichiers
        for persona in self.list_personas():
            if persona.id == persona_id:
                return persona

        return None

    def create_persona_from_template(
        self,
        template_name: str,
        new_name: str
    ) -> Persona:
        """Crée un nouveau persona depuis un template"""
        template_path = self.personas_dir / "templates" / f"{template_name}.md"

        if not template_path.exists():
            raise FileNotFoundError(f"Template {template_name} not found")

        # Parse template
        persona = PersonaParser.parse_markdown_file(template_path)

        # Modifier et sauvegarder
        persona.name = new_name
        persona.id = self._generate_id(new_name)

        new_path = self.personas_dir / f"{persona.id}.md"
        self._save_persona(persona, new_path)

        return persona
```

- [ ] Implémenter `PersonaManager`
- [ ] Intégrer dans UI (dropdown personas)

**2.4 Injection System Prompt**
```python
# src/conversation/context_builder.py

from typing import List, Dict
from ..persona.models import Persona

class ContextBuilder:
    @staticmethod
    def build_messages(
        persona: Persona,
        conversation_history: List[Dict],
        user_message: str,
        max_history: int = 20
    ) -> List[Dict]:
        """
        Construit la liste de messages à envoyer à Ollama

        Returns: [
            {"role": "system", "content": "..."},
            {"role": "user", "content": "..."},
            {"role": "assistant", "content": "..."},
            ...
        ]
        """
        messages = []

        # 1. System prompt persona
        if persona.system_prompt:
            messages.append({
                "role": "system",
                "content": persona.system_prompt
            })

        # 2. Author's note (si présent)
        if persona.authors_note:
            messages.append({
                "role": "system",
                "content": f"[Author's Note: {persona.authors_note}]"
            })

        # 3. Scenario (si présent et conversation vide)
        if persona.scenario and len(conversation_history) == 0:
            messages.append({
                "role": "system",
                "content": f"[Scenario]\n{persona.scenario}"
            })

        # 4. Historique récent (last N messages)
        recent_history = conversation_history[-max_history:]
        messages.extend(recent_history)

        # 5. User message
        messages.append({
            "role": "user",
            "content": user_message
        })

        return messages
```

- [ ] Implémenter `ContextBuilder.build_messages()`
- [ ] Intégrer dans chat (remplacer prompt hardcodé)

**2.5 UI Personas**
```python
# Ajout dans src/main.py

# Sidebar
with st.sidebar:
    st.header("Personas")

    # Charger personas
    persona_manager = PersonaManager(Path("data/personas"))
    personas = persona_manager.list_personas()

    if personas:
        selected_persona = st.selectbox(
            "Select Persona",
            personas,
            format_func=lambda p: p.name
        )

        # Afficher info persona
        with st.expander("Persona Details"):
            st.write(f"**Type:** {selected_persona.type}")
            st.write(f"**Preferred Model:** {selected_persona.model_preference}")
            st.write(f"**Temperature:** {selected_persona.temperature}")
    else:
        st.warning("No personas found. Create one from templates!")
```

- [ ] Intégrer sélection persona dans UI
- [ ] Tester chat avec persona (system prompt appliqué)

**Tests Milestone 2**
```python
# tests/test_persona_parser.py

def test_parse_valid_persona():
    md_content = """---
id: test_001
name: Test Character
temperature: 0.9
---
# System Prompt
You are a test character.
"""
    # Test parsing...

def test_parse_lorebook():
    lorebook_text = """
## Entry: Test Location
**Keywords:** location, place
**Priority:** 5
**Content:**
A test location description.
"""
    entries = PersonaParser._parse_lorebook(lorebook_text)
    assert len(entries) == 1
    assert entries[0].title == "Test Location"
```

- [ ] Tests unitaires parser
- [ ] Tests validation frontmatter

**Validation Milestone 2** ✅
- Personas chargés depuis Markdown
- Dropdown personas fonctionne
- System prompt injecté correctement
- Chat reflète le ton du persona

---

### Milestone 3 : Persistance (Jours 6-7)

**Objectif** : SQLite conversations + messages, UI liste conversations

#### Tâches

**3.1 Schéma SQLite**
```python
# src/core/database.py

import sqlite3
from pathlib import Path
from typing import Optional

class Database:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.connection: Optional[sqlite3.Connection] = None

    def connect(self):
        """Ouvre connexion et crée schéma si nécessaire"""
        self.connection = sqlite3.connect(self.db_path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self._create_schema()

    def _create_schema(self):
        """Crée les tables si elles n'existent pas"""
        cursor = self.connection.cursor()

        # Table personas (cache)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS personas (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                file_path TEXT NOT NULL,
                last_modified TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Table conversations
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                persona_id TEXT NOT NULL,
                model_name TEXT NOT NULL,
                title TEXT,
                options_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                archived BOOLEAN DEFAULT 0,
                FOREIGN KEY (persona_id) REFERENCES personas(id)
            )
        """)

        # Table messages
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                metadata_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                turn_number INTEGER,
                FOREIGN KEY (conversation_id) REFERENCES conversations(id)
            )
        """)

        # Indexes
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_messages_conversation
            ON messages(conversation_id)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_conversations_persona
            ON conversations(persona_id)
        """)

        # Metadata système
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS schema_version (
                version INTEGER PRIMARY KEY,
                applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Version initiale
        cursor.execute("INSERT OR IGNORE INTO schema_version (version) VALUES (1)")

        self.connection.commit()
```

- [ ] Implémenter `Database`
- [ ] Tester création schéma

**3.2 Conversation Manager**
```python
# src/conversation/manager.py

import json
import uuid
from datetime import datetime
from typing import List, Optional
from .models import Conversation, Message

class ConversationManager:
    def __init__(self, db):
        self.db = db

    def create_conversation(
        self,
        persona_id: str,
        model_name: str,
        title: Optional[str] = None,
        options: Optional[dict] = None
    ) -> Conversation:
        """Crée une nouvelle conversation"""
        conv_id = str(uuid.uuid4())

        if not title:
            title = f"Conversation {datetime.now().strftime('%Y-%m-%d %H:%M')}"

        cursor = self.db.connection.cursor()
        cursor.execute("""
            INSERT INTO conversations (id, persona_id, model_name, title, options_json)
            VALUES (?, ?, ?, ?, ?)
        """, (
            conv_id,
            persona_id,
            model_name,
            title,
            json.dumps(options) if options else None
        ))
        self.db.connection.commit()

        return Conversation(
            id=conv_id,
            persona_id=persona_id,
            model_name=model_name,
            title=title,
            options=options or {},
            created_at=datetime.now(),
            updated_at=datetime.now()
        )

    def list_conversations(
        self,
        persona_id: Optional[str] = None,
        archived: bool = False
    ) -> List[Conversation]:
        """Liste les conversations (filtrées par persona si fourni)"""
        cursor = self.db.connection.cursor()

        query = "SELECT * FROM conversations WHERE archived = ?"
        params = [int(archived)]

        if persona_id:
            query += " AND persona_id = ?"
            params.append(persona_id)

        query += " ORDER BY updated_at DESC"

        cursor.execute(query, params)
        rows = cursor.fetchall()

        conversations = []
        for row in rows:
            conversations.append(Conversation(
                id=row['id'],
                persona_id=row['persona_id'],
                model_name=row['model_name'],
                title=row['title'],
                options=json.loads(row['options_json']) if row['options_json'] else {},
                created_at=datetime.fromisoformat(row['created_at']),
                updated_at=datetime.fromisoformat(row['updated_at']),
                archived=bool(row['archived'])
            ))

        return conversations

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        metadata: Optional[dict] = None
    ) -> Message:
        """Ajoute un message à une conversation"""
        cursor = self.db.connection.cursor()

        # Calculer turn_number
        cursor.execute(
            "SELECT MAX(turn_number) FROM messages WHERE conversation_id = ?",
            (conversation_id,)
        )
        max_turn = cursor.fetchone()[0]
        turn_number = (max_turn or 0) + 1

        cursor.execute("""
            INSERT INTO messages (conversation_id, role, content, metadata_json, turn_number)
            VALUES (?, ?, ?, ?, ?)
        """, (
            conversation_id,
            role,
            content,
            json.dumps(metadata) if metadata else None,
            turn_number
        ))

        # Update conversation updated_at
        cursor.execute("""
            UPDATE conversations
            SET updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (conversation_id,))

        self.db.connection.commit()

        message_id = cursor.lastrowid

        return Message(
            id=message_id,
            conversation_id=conversation_id,
            role=role,
            content=content,
            metadata=metadata or {},
            turn_number=turn_number,
            created_at=datetime.now()
        )

    def get_messages(
        self,
        conversation_id: str,
        limit: Optional[int] = None
    ) -> List[Message]:
        """Récupère les messages d'une conversation"""
        cursor = self.db.connection.cursor()

        query = "SELECT * FROM messages WHERE conversation_id = ? ORDER BY turn_number ASC"

        if limit:
            query += f" LIMIT {limit}"

        cursor.execute(query, (conversation_id,))
        rows = cursor.fetchall()

        messages = []
        for row in rows:
            messages.append(Message(
                id=row['id'],
                conversation_id=row['conversation_id'],
                role=row['role'],
                content=row['content'],
                metadata=json.loads(row['metadata_json']) if row['metadata_json'] else {},
                turn_number=row['turn_number'],
                created_at=datetime.fromisoformat(row['created_at'])
            ))

        return messages
```

- [ ] Implémenter `ConversationManager`
- [ ] Créer `models.py` avec dataclasses `Conversation`, `Message`

**3.3 Intégration UI**
```python
# Modification src/main.py pour persistance

# Init DB
if "db" not in st.session_state:
    db = Database(Path("data/personadock.db"))
    db.connect()
    st.session_state.db = db
    st.session_state.conv_manager = ConversationManager(db)

# Sidebar conversations
with st.sidebar:
    st.header("Conversations")

    if st.button("➕ New Conversation"):
        # Créer nouvelle conversation
        conv = st.session_state.conv_manager.create_conversation(
            persona_id=selected_persona.id,
            model_name=selected_model,
            options={
                "temperature": selected_persona.temperature,
                "top_p": selected_persona.top_p
            }
        )
        st.session_state.current_conversation = conv
        st.session_state.messages = []  # Reset chat
        st.rerun()

    # Liste conversations pour persona actif
    conversations = st.session_state.conv_manager.list_conversations(
        persona_id=selected_persona.id
    )

    for conv in conversations:
        if st.button(conv.title, key=conv.id):
            # Charger conversation
            st.session_state.current_conversation = conv
            messages = st.session_state.conv_manager.get_messages(conv.id)
            st.session_state.messages = [
                {"role": msg.role, "content": msg.content}
                for msg in messages
            ]
            st.rerun()

# Chat avec sauvegarde
if prompt := st.chat_input("Message..."):
    # Sauvegarder message user
    st.session_state.conv_manager.add_message(
        conversation_id=st.session_state.current_conversation.id,
        role="user",
        content=prompt
    )

    # ... (chat logic)

    # Sauvegarder réponse assistant
    st.session_state.conv_manager.add_message(
        conversation_id=st.session_state.current_conversation.id,
        role="assistant",
        content=response
    )
```

- [ ] Intégrer persistance dans UI
- [ ] Tester création/chargement conversations

**Tests Milestone 3**
```python
# tests/test_conversation_manager.py

def test_create_conversation(db):
    manager = ConversationManager(db)
    conv = manager.create_conversation(
        persona_id="test_001",
        model_name="llama2:7b"
    )
    assert conv.id is not None
    assert conv.persona_id == "test_001"

def test_add_and_get_messages(db):
    manager = ConversationManager(db)
    conv = manager.create_conversation("test_001", "llama2:7b")

    msg = manager.add_message(conv.id, "user", "Hello")
    assert msg.turn_number == 1

    messages = manager.get_messages(conv.id)
    assert len(messages) == 1
```

- [ ] Tests CRUD conversations/messages

**Validation Milestone 3** ✅
- Conversations créées et sauvegardées
- Messages persistés dans DB
- Chargement conversations fonctionne
- Historique conservé entre sessions

---

### Milestone 4 : Lorebook (Jours 7-8)

**Objectif** : Matching keywords + injection lore dans prompt

#### Tâches

**4.1 Lorebook Matcher**
```python
# src/lorebook/matcher.py

from typing import List, Dict
from .models import LoreEntry

class LoreBookMatcher:
    @staticmethod
    def get_relevant_entries(
        user_message: str,
        lore_entries: List[LoreEntry],
        conversation_history: List[Dict] = None,
        max_entries: int = 5,
        max_tokens: int = 500
    ) -> List[Dict]:
        """
        Trouve les entrées de lore pertinentes

        Returns: [
            {
                "entry": LoreEntry,
                "priority": int,
                "matched_keywords": List[str]
            },
            ...
        ]
        """
        matched_entries = []

        # Construire contexte (user message + dernier message assistant)
        context = user_message.lower()

        if conversation_history and len(conversation_history) > 0:
            last_msg = conversation_history[-1]
            if last_msg.get("role") == "assistant":
                context = f"{last_msg['content'].lower()} {context}"

        # Matching
        for entry in lore_entries:
            if not entry.enabled:
                continue

            matched_keywords = []
            for keyword in entry.keywords:
                if keyword.lower() in context:
                    matched_keywords.append(keyword)

            if matched_keywords:
                matched_entries.append({
                    "entry": entry,
                    "priority": entry.priority,
                    "matched_keywords": matched_keywords,
                    "match_count": len(matched_keywords)
                })

        # Tri par priorité desc, puis match_count desc
        matched_entries.sort(
            key=lambda x: (x["priority"], x["match_count"]),
            reverse=True
        )

        # Limiter par budget tokens (estimation simple)
        selected = []
        current_tokens = 0

        for match in matched_entries[:max_entries]:
            # Estimation : 4 chars = 1 token
            entry_tokens = len(match["entry"].content) // 4

            if current_tokens + entry_tokens <= max_tokens:
                selected.append(match)
                current_tokens += entry_tokens
            else:
                break

        return selected
```

- [ ] Implémenter `LoreBookMatcher`
- [ ] Créer `models.py` avec dataclass `LoreEntry`

**4.2 Injection Lore dans Context**
```python
# Modifier src/conversation/context_builder.py

class ContextBuilder:
    @staticmethod
    def build_messages_with_lore(
        persona: Persona,
        conversation_history: List[Dict],
        user_message: str,
        max_history: int = 20
    ) -> tuple[List[Dict], List[Dict]]:
        """
        Construit messages avec lore injecté

        Returns: (messages, injected_lore_debug)
        """
        messages = []

        # 1. System prompt
        if persona.system_prompt:
            messages.append({
                "role": "system",
                "content": persona.system_prompt
            })

        # 2. Author's note
        if persona.authors_note:
            messages.append({
                "role": "system",
                "content": f"[Author's Note: {persona.authors_note}]"
            })

        # 3. Lore pertinent
        from ..lorebook.matcher import LoreBookMatcher

        relevant_lore = LoreBookMatcher.get_relevant_entries(
            user_message,
            persona.lorebook,
            conversation_history
        )

        if relevant_lore:
            lore_text = "[CONTEXT - The following information may be relevant]\n\n"
            for match in relevant_lore:
                lore_text += f"## {match['entry'].title}\n"
                lore_text += f"{match['entry'].content}\n\n"

            messages.append({
                "role": "system",
                "content": lore_text
            })

        # 4. Scenario (si première conversation)
        if persona.scenario and len(conversation_history) == 0:
            messages.append({
                "role": "system",
                "content": f"[Scenario]\n{persona.scenario}"
            })

        # 5. Historique récent
        recent_history = conversation_history[-max_history:]
        messages.extend(recent_history)

        # 6. User message
        messages.append({
            "role": "user",
            "content": user_message
        })

        return messages, relevant_lore
```

- [ ] Modifier `ContextBuilder` pour intégrer lore
- [ ] Retourner `injected_lore` pour debug

**4.3 Debug View UI**
```python
# Dans src/main.py, sidebar

with st.sidebar:
    st.header("Debug")

    with st.expander("🔍 Injected Lore (Last Turn)"):
        if "last_injected_lore" in st.session_state:
            lore_debug = st.session_state.last_injected_lore

            if lore_debug:
                for match in lore_debug:
                    st.write(f"**{match['entry'].title}** (Priority: {match['priority']})")
                    st.caption(f"Matched keywords: {', '.join(match['matched_keywords'])}")
                    with st.expander("Content"):
                        st.markdown(match['entry'].content)
            else:
                st.info("No lore entries matched this turn")

# Dans le chat handler
messages, injected_lore = ContextBuilder.build_messages_with_lore(
    persona=selected_persona,
    conversation_history=st.session_state.messages,
    user_message=prompt
)

# Sauvegarder pour debug
st.session_state.last_injected_lore = injected_lore
```

- [ ] Ajouter debug view dans UI
- [ ] Tester injection lore avec keywords

**Tests Milestone 4**
```python
# tests/test_lorebook_matcher.py

def test_keyword_matching():
    entries = [
        LoreEntry(
            title="Waterdeep",
            keywords=["waterdeep", "city"],
            priority=5,
            content="Waterdeep is a city...",
            enabled=True
        )
    ]

    relevant = LoreBookMatcher.get_relevant_entries(
        "I need to go to Waterdeep",
        entries
    )

    assert len(relevant) == 1
    assert relevant[0]["entry"].title == "Waterdeep"
    assert "waterdeep" in relevant[0]["matched_keywords"]

def test_priority_sorting():
    # Test tri par priorité...
```

- [ ] Tests matcher lorebook

**Validation Milestone 4** ✅
- Keywords matchent correctement
- Lore injecté dans prompt
- Debug view affiche lore utilisé
- Réponses reflètent le lore injecté

---

### Milestone 5 : Streaming + Polish (Jours 9-10)

**Objectif** : Streaming Ollama, gestion erreurs, UI finitions

#### Tâches

**5.1 Streaming Ollama**
```python
# Modifier src/main.py pour streaming

with st.chat_message("assistant"):
    # Placeholder pour streaming
    message_placeholder = st.empty()
    full_response = ""

    # Stream depuis Ollama
    response_stream = st.session_state.ollama_client.chat(
        model=selected_model,
        messages=messages,
        options={
            "temperature": selected_persona.temperature,
            "top_p": selected_persona.top_p
        },
        stream=True
    )

    # Afficher token par token
    for token in response_stream:
        full_response += token
        message_placeholder.markdown(full_response + "▌")  # Curseur

    # Final (sans curseur)
    message_placeholder.markdown(full_response)
```

- [ ] Implémenter streaming dans UI
- [ ] Tester fluidité affichage

**5.2 Gestion Erreurs**
```python
# Wrapper try/catch dans chat handler

try:
    response_stream = st.session_state.ollama_client.chat(...)

    for token in response_stream:
        # ...

except OllamaConnectionError:
    st.error("❌ Cannot reach Ollama. Is it running?")
    st.info("Start Ollama: `ollama serve`")

except OllamaAPIError as e:
    st.error(f"❌ API Error: {e}")
    st.info("Check model name and try again")

except Exception as e:
    st.error(f"❌ Unexpected error: {e}")
    logging.exception("Chat error")
```

- [ ] Ajouter gestion erreurs complète
- [ ] Messages utilisateur clairs

**5.3 UI Polish**
- [ ] Loading states (spinners)
- [ ] Boutons disable pendant génération
- [ ] Toast notifications (conversation créée, etc.)
- [ ] Améliorer layout sidebar
- [ ] Ajouter icônes/emojis
- [ ] Dark mode (si supporté par Streamlit)

**5.4 Configuration**
```python
# src/config.py

from pathlib import Path

class Config:
    # Paths
    DATA_DIR = Path("data")
    PERSONAS_DIR = DATA_DIR / "personas"
    DB_PATH = DATA_DIR / "personadock.db"

    # Ollama
    OLLAMA_BASE_URL = "http://127.0.0.1:11434"
    OLLAMA_TIMEOUT = 30

    # Chat
    MAX_HISTORY_MESSAGES = 20
    DEFAULT_TEMPERATURE = 0.9
    DEFAULT_TOP_P = 0.95

    # Lorebook
    MAX_LORE_ENTRIES = 5
    MAX_LORE_TOKENS = 500
```

- [ ] Créer `config.py` centralisé
- [ ] Remplacer hardcoded values

**5.5 README Utilisateur**
```markdown
# README.md

# PersonaDock

> Local chat interface with Ollama for advanced roleplay

## 🚀 Quick Start

1. Install Ollama: https://ollama.ai
2. Start Ollama: `ollama serve`
3. Pull a model: `ollama pull llama2:7b`
4. Install dependencies: `pip install -r requirements.txt`
5. Run PersonaDock: `streamlit run src/main.py`
6. Open browser: http://localhost:8501

## 📖 Documentation

- [Installation Guide](docs/en/installation.md)
- [Creating Personas](docs/en/guide-personas.md)
- [Lorebook Guide](docs/en/guide-lorebook.md)

---

[Version française](docs/fr/README.md)
```

- [ ] Créer README principal
- [ ] Créer docs de base (FR + EN)

**Tests Milestone 5**
- [ ] Test end-to-end complet
- [ ] Test gestion erreurs
- [ ] Validation UI (manuelle)

**Validation Milestone 5** ✅
- Streaming fonctionne
- Erreurs gérées proprement
- UI polie et utilisable
- Documentation complète

---

## ✅ Checklist Finale MVP v1.0

### Fonctionnel
- [ ] Connexion Ollama OK
- [ ] Liste modèles dynamique
- [ ] Personas chargés depuis Markdown
- [ ] Chat fonctionnel avec system prompt
- [ ] Conversations persistées (SQLite)
- [ ] Lorebook injection automatique
- [ ] Streaming token-par-token
- [ ] Debug view lore

### Technique
- [ ] Tests unitaires (>70% coverage core)
- [ ] Gestion erreurs complète
- [ ] Logging configuré
- [ ] Config centralisée
- [ ] Code formatté (black)
- [ ] Linting OK (ruff)

### Documentation
- [ ] README principal (EN/FR)
- [ ] Guide installation
- [ ] Guide personas
- [ ] Format Markdown documenté
- [ ] Architecture documented
- [ ] CHANGELOG.md

### UX
- [ ] Layout 2/3 1/3 fonctionnel
- [ ] Messages erreur clairs
- [ ] Loading states
- [ ] Responsive (desktop)
- [ ] Templates personas fournis

---

## 🚀 Post-MVP (V2)

### Features Planifiées
- [ ] Humeurs dynamiques + avatars émotionnels
- [ ] Memory system (pinned facts + extraction auto)
- [ ] Export/Import avancé (Backyard, SillyTavern)
- [ ] Recherche conversations
- [ ] Regex support dans keywords
- [ ] Voice TTS (Coqui/Piper local)

---

*Plan d'implémentation v1.0 - PersonaDock*
*Dernière mise à jour : 2026-02-12*

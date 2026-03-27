# Décisions d'Architecture - PersonaDock

> Document de référence pour tous les choix techniques et stratégiques du projet

## 📅 Historique des Décisions

**Date** : 2026-02-12
**Version** : Pre-MVP (Planning Phase)

---

## 🎯 Philosophie du Projet

### Principes Directeurs

1. **Souplesse** : Architecture modulaire permettant extensions futures
2. **Simplicité** : Code clair, maintenable, sans over-engineering
3. **Excellente UX** : Interface intuitive, progressive disclosure
4. **Ressources minimales** : Léger, offline, performant
5. **Maximum pour Roleplay** : Features pensées pour l'immersion RP

### Inspiration

- **Backyard AI** : UX simple mais puissante
- **SillyTavern** : Lorebook et gestion personas
- **Obsidian** : Format Markdown portable et éditable

---

## 🛠️ Décisions Techniques Majeures

### 1. Framework UI : **Streamlit**

**Choix** : Streamlit au lieu de Gradio

**Raisons** :
- ✅ Chat natif (`st.chat_message`, `st.chat_input`)
- ✅ Layout 2/3 1/3 trivial avec `st.columns([2,1])`
- ✅ Session state clair et prévisible
- ✅ Écosystème mature pour apps LLM/chat
- ✅ Streaming intégré (`st.write_stream`)

**Implications** :
- Reruns du script à chaque interaction (mitigé par `@st.cache_data`)
- Nécessite Streamlit 1.30+ pour features chat

**Alternatives considérées** :
- ❌ Gradio 4.x : Layout complexe difficile, state management verbeux
- ❌ Flask/FastAPI + React : Over-engineering pour ce projet

---

### 2. Format Personas : **Markdown Structuré (Option C)**

**Choix** : Fichiers `.md` avec frontmatter YAML + sections Markdown

**Format** :
```markdown
---
# Frontmatter : metadata stricte validée (YAML)
id: persona_001
name: Character Name
type: roleplay
model_preference: llama2:7b
temperature: 0.9
avatar:
  default: avatar.png
  moods: {}  # Vide au MVP, rempli en V2+
created_at: 2024-02-12T10:00:00Z
version: 1.0
---

# Identity
[Description Markdown libre]

# System Prompt
[Texte injecté tel quel]

# Lorebook
## Entry: Entry Title
**Keywords:** keyword1, keyword2
**Priority:** 5
**Content:**
[Texte de l'entrée]
```

**Raisons** :
- ✅ Éditable humainement (VS Code, Obsidian)
- ✅ Versionnable (Git-friendly, diffs clairs)
- ✅ Portable (partager = partager un fichier)
- ✅ Pas de lock-in (format ouvert)
- ✅ Extensible (nouvelles sections sans casser le format)

**Librairie** : `python-frontmatter` pour parsing

**Implications** :
- Validation stricte nécessaire (bons messages d'erreur)
- Parser custom pour sections Markdown
- File watching optionnel (détecter éditions externes)

---

### 3. Architecture Stockage : **Hybride Markdown + SQLite**

**Choix** : Source of truth distribuée

**Structure** :
```
data/
├── personas/
│   ├── character_name.md          # SOURCE OF TRUTH personas
│   └── templates/
│       ├── blank.md
│       ├── roleplay_character.md
│       └── storyteller.md
├── personadock.db                  # SQLite pour conversations
└── exports/                        # Exports manuels
```

**Responsabilités** :

| Données | Stockage | Raison |
|---------|----------|--------|
| Personas (identity, system prompt, lore) | `.md` files | Éditabilité, portabilité |
| Conversations (metadata) | SQLite | Performance, requêtes |
| Messages (historique) | SQLite | Performance, pagination |
| Persona cache (list) | SQLite | Rapidité chargement liste |
| Settings app | SQLite | Configuration centralisée |

**Avantages** :
- ✅ Meilleur des deux mondes
- ✅ Personas éditables hors app
- ✅ Conversations performantes
- ✅ Backup simple (copier `data/`)

---

### 4. Lorebook Matching : **Keywords Simple**

**Choix** : Matching par mots-clés (contains), pas de sémantique

**Algorithme** (MVP) :
```python
def match_lore_entries(user_message, lore_entries):
    context = user_message.lower()
    matched = []

    for entry in lore_entries:
        if not entry.enabled:
            continue

        for keyword in entry.keywords:
            if keyword.lower() in context:
                matched.append({
                    "entry": entry,
                    "priority": entry.priority
                })
                break

    matched.sort(key=lambda x: x["priority"], reverse=True)
    return matched[:max_entries]
```

**Raisons** :
- ✅ Simple et prévisible
- ✅ Instantané (pas de latence)
- ✅ 100% offline
- ✅ Facile à débugger
- ✅ Utilisateurs RP mettent de bons keywords

**Évolutions V2** :
- Support **regex** dans keywords
- **Negative keywords** (ne pas injecter si...)
- **Scope conditions** (injecter si conversation > X messages)

**Alternative rejetée** :
- ❌ Semantic matching (embeddings) : Complexité injustifiée, latence, dépendances, peu de gain qualité

---

### 5. Streaming : **Inclus dans MVP v1.0**

**Choix** : Streaming token-par-token dès le MVP

**Implémentation** :
```python
# Ollama streaming
for line in response.iter_lines():
    chunk = json.loads(line)
    if not chunk.get("done"):
        yield chunk["message"]["content"]

# Streamlit rendering
with st.chat_message("assistant"):
    st.write_stream(stream_ollama_response(messages))
```

**Raisons** :
- ✅ Impact UX énorme (vivant vs figé)
- ✅ Simple avec Streamlit + Ollama
- ✅ Effort/bénéfice excellent

**Planning** :
- Milestone 5 du MVP (dernière phase)
- Développer d'abord version non-stream pour valider logique

---

### 6. Base de Données : **SQLite Simple**

**Choix** : SQLite natif, pas d'ORM

**Schéma** :
```sql
-- Personas (cache uniquement)
CREATE TABLE personas (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    file_path TEXT NOT NULL,
    last_modified TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Conversations
CREATE TABLE conversations (
    id TEXT PRIMARY KEY,
    persona_id TEXT NOT NULL,
    model_name TEXT NOT NULL,
    title TEXT,
    options_json TEXT,  -- JSON: {temperature, top_p, etc.}
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    archived BOOLEAN DEFAULT 0,
    FOREIGN KEY (persona_id) REFERENCES personas(id)
);

-- Messages
CREATE TABLE messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL,  -- 'system', 'user', 'assistant'
    content TEXT NOT NULL,
    metadata_json TEXT,  -- JSON: {injected_lore, mood, etc.}
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    turn_number INTEGER,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id)
);

-- Indexes
CREATE INDEX idx_messages_conversation ON messages(conversation_id);
CREATE INDEX idx_messages_created ON messages(created_at);
CREATE INDEX idx_conversations_persona ON conversations(persona_id);

-- Metadata système
CREATE TABLE schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

**Raisons** :
- ✅ Zero setup (inclus avec Python)
- ✅ Léger et rapide
- ✅ Fichier unique portable
- ✅ Pas besoin d'ORM (SQLAlchemy = overkill)

---

## 🚀 Features Post-MVP (Roadmap)

### Feature : **Humeurs Dynamiques + Avatars Émotionnels**

**Milestone** : V2 (Post-MVP)

**Concept** :
- Détection automatique de l'humeur dans les réponses du LLM
- Avatar du persona change selon l'émotion détectée
- 5-8 expressions par persona (neutre, joyeux, triste, en colère, surpris, pensif, flirtatious, intimidant)

**Architecture** :

```markdown
# Dans persona.md (extension du format)
---
avatar:
  default: aria_neutral.png
  moods:
    happy: aria_happy.png
    sad: aria_sad.png
    angry: aria_angry.png
    surprised: aria_surprised.png
    thoughtful: aria_thoughtful.png
    flirtatious: aria_flirt.png
    intimidating: aria_intimidating.png
mood_detection: true  # Toggle feature
mood_sensitivity: 0.7  # Threshold pour changer avatar
---
```

**Module dédié** :
```python
# src/mood/
├── __init__.py
├── detector.py          # Détection humeur dans texte
├── avatar_manager.py    # Sélection image selon humeur
└── config.py            # Mapping keywords/patterns → humeurs

# Exemple detector.py
def detect_mood(text: str) -> str:
    """
    Détecte l'humeur dominante dans un texte
    Returns: 'neutral' | 'happy' | 'sad' | 'angry' | 'surprised' | ...
    """
    # Approche simple : keyword-based
    mood_patterns = {
        'happy': ['sourit', 'rit', 'joyeux', 'heureux', 'grin'],
        'sad': ['soupire', 'triste', 'mélancolique', 'tears'],
        'angry': ['grogne', 'colère', 'furieux', 'mâchoire serrée'],
        'surprised': ['yeux écarquillés', 'surpris', 'choqué'],
        'thoughtful': ['réfléchit', 'pensif', 'songe'],
        # ...
    }

    text_lower = text.lower()
    mood_scores = {}

    for mood, patterns in mood_patterns.items():
        score = sum(1 for p in patterns if p in text_lower)
        if score > 0:
            mood_scores[mood] = score

    if mood_scores:
        return max(mood_scores, key=mood_scores.get)

    return 'neutral'
```

**Implémentation Streamlit** :
```python
# Dans le chat
response_text = ""
current_mood = "neutral"

for token in stream_ollama_response(messages):
    response_text += token

    # Détection humeur progressive (chaque 50 tokens)
    if len(response_text) % 50 == 0:
        new_mood = detect_mood(response_text)
        if new_mood != current_mood:
            current_mood = new_mood
            # Update avatar dans sidebar
            st.session_state.current_avatar = persona.avatar.moods.get(
                current_mood,
                persona.avatar.default
            )
```

**Pourquoi Post-MVP** :
- Nécessite artwork (5-8 images par persona)
- Complexité ajoutée (détection, transitions)
- Feature "nice-to-have" non critique
- Mais : **Architecture préparée dès le début** (champ `avatar.moods` dans format)

**Extensions possibles (V3+)** :
- Détection par mini-LLM local (phi-2, tinyllama) pour plus de précision
- Animations de transition entre humeurs
- Humeurs composées ('happy but worried')
- Export templates d'expressions (aider créa de personas)

---

## 📐 Modularité et Extensibilité

### Architecture en Couches

```
src/
├── core/              # ← Cœur stable, ne change pas
│   ├── ollama_client.py
│   ├── database.py
│   └── config.py
│
├── persona/           # ← Gestion personas
│   ├── parser.py           # Parse .md
│   ├── manager.py          # CRUD
│   └── validator.py        # Validation format
│
├── conversation/      # ← Gestion conversations
│   ├── manager.py
│   └── context_builder.py  # Orchestration prompt
│
├── lorebook/          # ← Système lore (extensible)
│   ├── matcher.py          # MVP : keywords
│   └── semantic.py         # V2+ : embeddings (optionnel)
│
├── mood/              # ← V2 : Humeurs (nouveau module)
│   ├── detector.py
│   └── avatar_manager.py
│
├── ui/                # ← Interface Streamlit
│   ├── app.py              # Layout principal
│   ├── chat.py             # Zone chat
│   ├── sidebar.py          # Personas + conversations
│   └── inspector.py        # Panneau settings
│
└── utils/             # ← Utilitaires
    ├── export.py
    ├── logger.py
    └── validators.py
```

### Plugins / Extensions Futures

**Design pour supporter** :
- **Custom prompt processors** (ex: traduction auto, style rewriter)
- **Export formats** (CharacterHub, Backyard, SillyTavern)
- **Memory systems** (V2 : pinned facts, auto-extraction)
- **Multi-modal** (V3+ : support images dans messages)
- **Voice** (V3+ : TTS avec Coqui/Piper local)

**Pattern à utiliser** :
```python
# Système de hooks extensible
# core/plugin_manager.py

class PluginManager:
    def __init__(self):
        self.hooks = {
            'before_prompt': [],
            'after_response': [],
            'on_message_save': []
        }

    def register_hook(self, event, callback):
        self.hooks[event].append(callback)

    def trigger(self, event, data):
        for callback in self.hooks[event]:
            data = callback(data)
        return data

# Exemple usage : mood detector comme plugin
def mood_detector_hook(response_data):
    mood = detect_mood(response_data['text'])
    response_data['metadata']['mood'] = mood
    return response_data

plugin_manager.register_hook('after_response', mood_detector_hook)
```

---

## 📊 Stratégie de Développement

### Milestones MVP v1.0

**Ordre de développement** (logique testable) :

```
Milestone 1 : Foundation (1-2 jours)
├─ Ollama client HTTP
├─ Test connexion + liste modèles
└─ Chat basique (prompt simple, pas de persona)
   → Testable : envoyer message, recevoir réponse

Milestone 2 : Personas (2-3 jours)
├─ Parser Markdown (frontmatter + sections)
├─ Validation format
├─ Charger/lister personas
└─ Injection system prompt dans chat
   → Testable : chat avec persona, ton correct

Milestone 3 : Persistance (2 jours)
├─ Schéma SQLite
├─ CRUD conversations
├─ Sauvegarder/charger messages
└─ UI liste conversations
   → Testable : créer conv, recharger, messages persistent

Milestone 4 : Lorebook (2 jours)
├─ Parser lore entries depuis .md
├─ Matching keywords
├─ Injection dans prompt
└─ Debug view (lore injecté)
   → Testable : keyword match → lore apparaît

Milestone 5 : Streaming + Polish (1-2 jours)
├─ Streaming Ollama → Streamlit
├─ Gestion erreurs (timeout, retry)
├─ UI finitions (loading states, messages erreurs)
└─ README utilisateur
   → Testable : MVP complet utilisable

Total : 8-10 jours dev effectif
```

### Tests Continus

**À chaque milestone** :
- Tests unitaires (pytest)
- Test manuel end-to-end
- Validation avec persona de test

**Fixtures réutilisables** :
```python
@pytest.fixture
def sample_persona_md():
    return """---
id: test_001
name: Test Character
temperature: 0.9
---
# System Prompt
You are a test character.
"""

@pytest.fixture
def mock_ollama():
    # Mock responses Ollama
    pass
```

---

## 📖 Documentation

### Structure Documentation GitHub

**Wiki bilingue** (FR + EN) :

```
docs/
├── fr/
│   ├── README.md                    # Accueil wiki FR
│   ├── installation.md              # Guide installation
│   ├── quick-start.md               # Démarrage rapide
│   ├── guide-personas.md            # Créer/éditer personas
│   ├── guide-lorebook.md            # Lorebook avancé
│   ├── guide-humeurs.md             # V2 : Humeurs dynamiques
│   ├── format-markdown.md           # Spec format .md personas
│   ├── faq.md                       # Questions fréquentes
│   └── troubleshooting.md           # Résolution problèmes
│
├── en/
│   ├── README.md
│   ├── installation.md
│   ├── quick-start.md
│   ├── guide-personas.md
│   ├── guide-lorebook.md
│   ├── guide-moods.md
│   ├── markdown-format.md
│   ├── faq.md
│   └── troubleshooting.md
│
└── dev/
    ├── ARCHITECTURE.md              # Ce document (EN)
    ├── ARCHITECTURE_DECISIONS.md    # Ce document (FR)
    ├── API.md                       # API interne modules
    ├── DATABASE_SCHEMA.md           # Schéma DB détaillé
    ├── CONTRIBUTING.md              # Guide contribution
    └── PLUGIN_DEVELOPMENT.md        # Créer plugins (V2+)
```

**README principal** :
- Bilingue (EN prioritaire, FR en section)
- Liens vers wiki pour docs détaillées
- Badges (license, version, tests status)

---

## 🎨 Ressources Minimales, Maximum Roleplay

### Optimisations Prévues

**Performance** :
- Pagination messages (charger 50 par 50)
- Cache modèles Ollama (refresh 5min)
- Lazy loading personas (pas tout en RAM)
- Indexes DB optimisés

**Mémoire** :
- Streamlit : state minimal (juste conversation active)
- Pas de chargement de tous les messages d'un coup
- Lore entries : chargées à la demande

**Fonctionnalités RP Prioritaires** :
1. ✅ System prompt flexible
2. ✅ Lorebook avec injection intelligente
3. ✅ Debug view (transparence totale)
4. ✅ Multi-conversations (explorer branches narratives)
5. ✅ Export/import facile (partage communauté)
6. 🔜 Humeurs dynamiques (immersion++)
7. 🔜 Memory system (V2)
8. 🔜 Scénarios/Openings (V2)

---

## 🔄 Versioning et Migrations

### Format Personas

**Version actuelle** : 1.0

**Champ version dans frontmatter** :
```yaml
version: 1.0
```

**Si format change** (ex: V2 ajoute humeurs) :
```python
def migrate_persona_1_0_to_1_1(persona_md):
    """Migre format 1.0 → 1.1 (ajout humeurs)"""
    # Parse
    post = frontmatter.load(persona_md)

    # Ajouter champs si absents
    if 'avatar' not in post.metadata:
        post.metadata['avatar'] = {
            'default': None,
            'moods': {}
        }

    post.metadata['version'] = 1.1

    # Save
    frontmatter.dump(post, persona_md)
```

### Base de Données

**Table `schema_version`** :
```sql
INSERT INTO schema_version (version) VALUES (1);
```

**Migrations** :
```python
# database/migrations.py
MIGRATIONS = {
    1: lambda db: create_initial_schema(db),
    2: lambda db: add_mood_support(db),  # V2
    # ...
}

def migrate_db(db, target_version):
    current = get_current_version(db)
    for v in range(current + 1, target_version + 1):
        MIGRATIONS[v](db)
```

---

## 📝 Résumé Décisions Clés

| Aspect | Décision | Raison |
|--------|----------|--------|
| **Framework** | Streamlit | Chat natif, layout facile |
| **Personas** | Markdown structuré | Éditable, portable, versionnable |
| **Stockage** | Hybrid .md + SQLite | Meilleur des deux mondes |
| **Lorebook** | Keywords simple | Simple, prévisible, suffisant |
| **Streaming** | Inclus MVP | Impact UX énorme, effort faible |
| **Humeurs** | Post-MVP (V2) | Excellent mais non critique |
| **Modularité** | Couches + plugins | Extensions futures faciles |
| **Documentation** | Wiki bilingue | FR + EN, accessible |

---

## 🧭 Références de Discussion

**Document vivant** : Ce fichier est mis à jour à chaque décision majeure.

**Discussion initiale** : 2026-02-12
- Validation stack technique
- Choix Streamlit vs Gradio
- Format Markdown personas
- Architecture hybride
- Feature humeurs dynamiques

**Principes à toujours garder en tête** :
1. Simple > Complexe
2. Modulaire > Monolithique
3. Testable > "Ça marche sur ma machine"
4. Documenté > "C'est évident"
5. UX RP > Features inutiles

---

*Dernière mise à jour : 2026-02-12*

# Analyse du Cahier des Charges - PersonaDock

## Points Forts de la Description

### ✅ Excellente Précision Technique

1. **Stack clairement définie**
   - Versions spécifiées (Python 3.11+, Gradio 4.x)
   - Technologies justifiées et cohérentes
   - Architecture simple et maintenable

2. **API Ollama bien documentée**
   - Endpoints identifiés avec méthodes HTTP
   - Usage clair pour chaque endpoint
   - Streaming prévu pour l'UX

3. **Structure de données solide**
   - Modèles de données détaillés
   - Relations claires entre entités
   - Formats d'export/import prévus

4. **UX réfléchie**
   - Layout en 3 zones logiques
   - Progressive disclosure (simple par défaut, avancé si besoin)
   - Inspiration Backyard bien adaptée

5. **Logique d'orchestration documentée**
   - Ordre d'injection du prompt clair
   - Debug/transparence prévus dès le départ

---

## Améliorations et Compléments Suggérés

### 🔧 1. Architecture et Structure du Code

**Manque actuel** : Aucune mention de l'organisation du code

**Proposition** :
```
PersonaDock/
├── src/
│   ├── __init__.py
│   ├── main.py                 # Point d'entrée Gradio
│   ├── config.py               # Configuration centralisée
│   ├── database/
│   │   ├── __init__.py
│   │   ├── models.py           # Modèles SQLAlchemy/SQLite
│   │   ├── repository.py       # Accès données
│   │   └── migrations.py       # Gestion versions DB
│   ├── ollama/
│   │   ├── __init__.py
│   │   ├── client.py           # Client HTTP Ollama
│   │   └── models.py           # DTOs Ollama
│   ├── persona/
│   │   ├── __init__.py
│   │   ├── manager.py          # CRUD personas
│   │   ├── lorebook.py         # Logique lorebook
│   │   └── memory.py           # Gestion mémoire
│   ├── conversation/
│   │   ├── __init__.py
│   │   ├── manager.py          # CRUD conversations
│   │   └── context_builder.py # Orchestration prompt
│   ├── ui/
│   │   ├── __init__.py
│   │   ├── app.py              # Layout Gradio principal
│   │   ├── sidebar.py          # Composants sidebar
│   │   ├── chat.py             # Zone chat
│   │   └── inspector.py        # Panneau réglages
│   └── utils/
│       ├── __init__.py
│       ├── export.py           # Import/Export YAML/JSON
│       ├── validators.py       # Validation données
│       └── logger.py           # Logging
├── data/
│   ├── personadock.db          # SQLite DB
│   ├── exports/                # Exports personas/conversations
│   └── templates/              # Templates personas par défaut
├── tests/
│   ├── __init__.py
│   ├── test_ollama_client.py
│   ├── test_persona_manager.py
│   ├── test_context_builder.py
│   └── test_database.py
├── requirements.txt
├── requirements-dev.txt
├── .env.example
├── .gitignore
├── README.md
└── CHANGELOG.md
```

---

### 🔧 2. Gestion des Erreurs et Cas Limites

**Manque actuel** : Peu de détails sur la gestion d'erreurs

**Ajouts nécessaires** :

#### A. Connexion Ollama
- Timeout configurable (défaut 30s)
- Retry automatique avec backoff exponentiel
- Mode dégradé si Ollama down (lecture seule des conversations)
- Notification user-friendly + logs techniques

#### B. Modèles manquants/supprimés
- Si un modèle utilisé dans une conversation n'existe plus :
  - Afficher warning + proposer modèle alternatif
  - Conserver trace du modèle original dans metadata

#### C. Corruption de données
- Validation schéma YAML/JSON à l'import
- Backup automatique DB avant migration
- Mode "Safe mode" si corruption détectée

#### D. Limites de contexte
- Détection dépassement context window du modèle
- Truncation intelligente ou erreur claire
- Suggestion d'activer résumé automatique

---

### 🔧 3. Performance et Scalabilité

**Manque actuel** : Rien sur l'optimisation

**Recommandations** :

#### A. Base de données
```sql
-- Indexes suggérés
CREATE INDEX idx_messages_conversation_id ON messages(conversation_id);
CREATE INDEX idx_messages_created_at ON messages(created_at);
CREATE INDEX idx_conversations_persona_id ON conversations(persona_id);
CREATE INDEX idx_lore_entries_persona_id ON lore_entries(persona_id);
```

#### B. Gestion mémoire
- Pagination de l'historique (charger par blocs de 50 messages)
- Lazy loading des personas (ne pas tout charger au démarrage)
- Cache pour modèles Ollama (refresh toutes les 5min au lieu de chaque action)

#### C. Streaming optimisé
- Generator Python pour streaming Ollama
- Buffer minimal pour éviter lag UI
- Annulation propre (cleanup ressources)

---

### 🔧 4. Sécurité et Robustesse

**Manque actuel** : "Offline" ne signifie pas "sans risques"

**Ajouts** :

#### A. Validation entrées
- Sanitisation des prompts (éviter injection de commandes systèmes si Ollama a des bugs)
- Limite taille messages (ex: 50000 caractères)
- Validation types/formats avant insertion DB

#### B. Secrets et configuration
- Fichier `.env` pour endpoint Ollama (si on veut supporter remote)
- Jamais de hardcoding chemins absolus
- Support chemins relatifs + variables environnement

#### C. Permissions fichiers
- DB en lecture/écriture user uniquement
- Exports avec permissions restrictives
- Validation chemins (éviter path traversal lors import)

---

### 🔧 5. Versioning et Migrations

**Manque actuel** : Aucune stratégie de migration

**Proposition** :

#### A. Schéma DB versionné
```python
# database/models.py
DB_VERSION = 1

# Table metadata
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

#### B. Migrations
- Script migration V1 → V2 (ajout colonnes)
- Backup automatique avant migration
- Rollback si échec

#### C. Format personas
```yaml
# Versioning dans export
version: 1.0
persona:
  id: "uuid-here"
  name: "Character Name"
  # ...
```

---

### 🔧 6. Tests et Qualité

**Manque actuel** : Aucune mention de tests

**Stratégie de test** :

#### A. Tests unitaires (pytest)
- `test_ollama_client.py` : Mock API Ollama
- `test_context_builder.py` : Vérifier ordre injection prompt
- `test_persona_manager.py` : CRUD personas
- `test_memory.py` : Extraction/injection mémoire

#### B. Tests d'intégration
- `test_full_conversation.py` : Cycle complet chat
- `test_import_export.py` : Round-trip personas

#### C. Fixtures
```python
@pytest.fixture
def sample_persona():
    return {
        "name": "Test Character",
        "system_prompt": "You are a helpful assistant",
        # ...
    }

@pytest.fixture
def mock_ollama():
    # Mock responses Ollama
    pass
```

#### D. Coverage
- Objectif : 70%+ coverage pour code critique
- CI/CD (GitHub Actions) : run tests sur push

---

### 🔧 7. Documentation Utilisateur

**Manque actuel** : Cahier des charges = doc dev, pas user

**Ajouts** :

#### A. README.md user-friendly
- Installation (1-2-3 étapes)
- Premier lancement
- FAQ :
  - "Ollama ne se connecte pas"
  - "Comment importer un personnage ?"
  - "Mes conversations sont lentes"

#### B. Guide Rapide (Quick Start)
```markdown
# Quick Start PersonaDock

1. Installer Ollama : https://ollama.ai
2. Lancer : `ollama serve`
3. Télécharger un modèle : `ollama pull llama2:7b`
4. Lancer PersonaDock : `python src/main.py`
5. Créer votre premier persona
6. Commencer à chatter !
```

#### C. Tutoriel Lorebook
- Exemple concret : créer lore pour univers fantasy
- Best practices triggers/keywords
- Debugging injection

#### D. Exemples de personas
- 3 personas pré-configurés dans `data/templates/`
- Import en un clic au premier lancement

---

### 🔧 8. Configuration et Flexibilité

**Manque actuel** : Endpoint Ollama hardcodé

**Amélioration : fichier `config.yaml` ou `.env`**

```yaml
# config.yaml
ollama:
  endpoint: "http://127.0.0.1:11434"
  timeout: 30
  retry_attempts: 3

database:
  path: "data/personadock.db"
  backup_on_start: true

ui:
  theme: "soft"  # Gradio theme
  default_stream: true

conversation:
  max_context_messages: 50
  auto_summary_threshold: 100  # messages

lorebook:
  max_entries_per_turn: 5
  max_lore_tokens: 500
```

---

### 🔧 9. Fonctionnalités "Nice to Have" (Post-MVP)

#### A. Export/Import complet
- Bouton "Export toute la DB" (backup complet)
- Import depuis Backyard (conversion format)
- Import depuis CharacterHub, Chub.ai (si formats compatibles)

#### B. Statistiques
- Tokens utilisés par conversation
- Temps réponse moyen par modèle
- Personas/conversations les plus utilisés

#### C. Thèmes UI
- Support dark/light mode
- Personnalisation couleurs persona

#### D. Raccourcis clavier
- `Ctrl+Enter` : envoyer message
- `Ctrl+K` : nouvelle conversation
- `Ctrl+P` : switch persona
- `Ctrl+/` : toggle OOC

#### E. Notifications
- Toast messages pour actions (persona créé, conversation sauvegardée)
- Indicateur progression streaming

---

### 🔧 10. Logging et Debugging

**Manque actuel** : "Debug prompt visible" mais pas de stratégie logging

**Proposition** :

#### A. Niveaux de log
```python
# utils/logger.py
import logging

# DEBUG : prompt complet, injection lore, etc.
# INFO : actions user (création persona, envoi message)
# WARNING : modèle changé, timeout
# ERROR : échec connexion Ollama, corruption DB
```

#### B. Fichier logs
- `logs/personadock.log` (rotation journalière)
- Option dans UI : "Export logs for support"

#### C. Debug panel (mode dev)
- Checkbox "Show debug info"
- Affiche :
  - Prompt final envoyé à Ollama
  - Tokens utilisés
  - Lore entries injectées
  - Temps réponse

---

## 🎯 Résumé des Priorités

### Indispensable avant MVP
1. ✅ Structure code propre (architecture proposée)
2. ✅ Gestion erreurs Ollama (connexion, timeout, retry)
3. ✅ Validation données (schéma, limites)
4. ✅ Tests unitaires core (context builder, persona manager)
5. ✅ README utilisateur (installation, quick start)

### Important mais post-MVP
6. Migrations DB (versioning schéma)
7. Performance (indexes, pagination)
8. Logging structuré
9. Config externalisée (YAML/ENV)
10. Exemples personas pre-built

### Nice to Have
11. Statistiques usage
12. Import/Export Backyard
13. Thèmes UI
14. Raccourcis clavier

---

## 🚀 Recommandations Finales

Votre cahier des charges est **excellent** pour un projet de cette envergure. Il est :
- ✅ Précis techniquement
- ✅ Bien structuré fonctionnellement
- ✅ Orienté UX (progressive disclosure)
- ✅ Réaliste en scope

**Seuls manques** :
- Architecture code (facilement ajouté)
- Stratégie tests (critique pour robustesse)
- Gestion erreurs détaillée (éviter frustration user)
- Documentation utilisateur (adoption)

**Suggestion workflow** :
1. Implémenter MVP (fonctionnalités 3.1 A-E)
2. Ajouter tests au fur et à mesure
3. Faire tester par 2-3 users
4. Itérer sur V2 (lorebook avancé, mémoire)

Le projet est **très bien pensé** et **réalisable**. La philosophie "simple mais puissant" est la bonne approche pour ce type d'outil.

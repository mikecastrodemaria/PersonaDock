# Guide de Test - Milestone 2 : Personas

> Comment tester toutes les fonctionnalités de Milestone 2

**Date** : 2026-02-12
**Statut** : ✅ MILESTONE 2 TERMINÉ

---

## ✅ Ce Qui a Été Créé

### 📂 Nouveaux Fichiers

**Templates Personas** :
- `data/personas/templates/blank.md` - Template vierge
- `data/personas/templates/helpful_assistant.md` - Assistant IA
- `data/personas/templates/roleplay_character.md` - Aria Shadowmeld (RP complet)

**Modules Python** :
- `src/persona/models.py` - Dataclasses Persona & LoreEntry
- `src/persona/parser.py` - Parser Markdown
- `src/persona/validator.py` - Validation frontmatter
- `src/persona/manager.py` - CRUD personas
- `src/conversation/models.py` - Dataclasses Message & Conversation
- `src/conversation/context_builder.py` - Construction prompt

**Tests** :
- `tests/test_persona_parser.py` - 15 tests
- `tests/test_context_builder.py` - 11 tests

**Documentation** :
- `docs/MOODS_REFERENCE.md` - 24 émotions pour V2

---

## 🧪 Tests Unitaires

### Lancer Tous les Tests

```bash
# Installer dépendances dev (si pas déjà fait)
pip install -r requirements-dev.txt

# Lancer tous les tests
pytest tests/ -v

# Avec coverage
pytest tests/ --cov=src --cov-report=html

# Tests spécifiques
pytest tests/test_persona_parser.py -v
pytest tests/test_context_builder.py -v
```

### Tests Attendus

```
tests/test_ollama_client.py::TestOllamaClient ................. (12 tests) ✅
tests/test_persona_parser.py::TestPersonaParser ............... (15 tests) ✅
tests/test_context_builder.py::TestContextBuilder ............ (11 tests) ✅

Total: 38 tests
```

---

## 🎮 Test Manuel - Application

### 1. Préparation

```bash
# S'assurer qu'Ollama tourne
ollama serve

# Lancer l'app
streamlit run src/main.py
```

### 2. Test Personas

#### Test 2.1 : Charger Templates

1. **Copier un template**
   ```bash
   # Windows
   copy data\personas\templates\helpful_assistant.md data\personas\

   # Linux/Mac
   cp data/personas/templates/helpful_assistant.md data/personas/
   ```

2. **Dans l'app**
   - Cliquer "🔄 Refresh Personas"
   - Devrait afficher : "Loaded 1 persona(s)" ✅
   - Voir "🤖 Helpful Assistant" dans le dropdown

3. **Vérifier détails**
   - Ouvrir "📋 Persona Details" (expander)
   - Voir : ID, Type: assistant, Temperature: 0.7, Top P: 0.9
   - Voir "Lorebook: 2 entries"

#### Test 2.2 : View Full Persona

1. Cliquer "📝 View Full"
2. Modal s'ouvre avec sections complètes :
   - Identity
   - System Prompt (code block)
   - Style Guidelines
   - Lorebook (2 entries : Capabilities, Limitations)
   - Author's Note
   - Scenario
3. Cliquer "❌ Close" pour fermer

#### Test 2.3 : Roleplay Character

1. **Copier le template RP**
   ```bash
   cp data/personas/templates/roleplay_character.md data/personas/aria.md
   ```

2. **Refresh Personas**
   - Devrait voir "🎭 Aria Shadowmeld"
   - Sélectionner dans dropdown

3. **Vérifier**
   - Type: roleplay
   - Temperature: 0.9 (plus élevé pour créativité)
   - Lorebook: 6 entries (Waterdeep, Silver Coin, Shadow Dancer, etc.)

### 3. Test Chat avec Persona

#### Test 3.1 : Assistant Persona

1. Sélectionner "Helpful Assistant"
2. Connect Ollama + Select Model
3. **Message test** : "What can you help me with?"
4. **Résultat attendu** :
   - Réponse professionnelle et structurée
   - Tone amical mais professionnel
   - Peut mentionner ses capacités (si lorebook injecté en M4)

#### Test 3.2 : Roleplay Persona

1. Sélectionner "Aria Shadowmeld"
2. **Premier message** : "Hello, I'm looking for information."
3. **Résultat attendu** :
   - Scenario injecté (tavern description)
   - Réponse en first person ("I...")
   - Actions en *italics*
   - Ton mystérieux/confiant comme défini
   - Peut mentionner "Silver Coin" (si lorebook actif)

4. **Message suivant** : "Tell me about the city."
5. **Résultat attendu** :
   - Plus de scenario (déjà passé)
   - Peut mentionner Waterdeep (lorebook)
   - Maintient le style RP

#### Test 3.3 : Clear Chat

1. Après quelques messages, cliquer "🗑️ Clear Chat"
2. Historique disparaît
3. Prochain message devrait réinjecter le scenario (premier tour)

#### Test 3.4 : Token Count

1. Envoyer plusieurs messages
2. Regarder en haut à droite : "~XXX tokens"
3. Le count devrait augmenter avec l'historique

### 4. Test System Prompt Injection

#### Test 4.1 : Vérifier Injection (Indirect)

1. Créer un persona custom avec system prompt explicite :
   ```bash
   cd data/personas
   cp templates/blank.md test_injection.md
   ```

2. Éditer `test_injection.md` :
   ```markdown
   ---
   id: test_injection
   name: Test Injection
   ---

   # System Prompt

   IMPORTANT: Always start your responses with "TEST_PREFIX:".
   ```

3. Refresh Personas, sélectionner "Test Injection"
4. Envoyer "Hello"
5. **Résultat attendu** : Réponse commence par "TEST_PREFIX:"

### 5. Test Multiple Personas

1. Copier les 3 templates dans `data/personas/`
2. Refresh Personas
3. **Vérifier** :
   - Dropdown montre 3 personas (+ test_injection si créé)
   - Tri alphabétique
   - Emojis corrects (🎭/🤖/⚙️)

4. **Switch entre personas**
   - Chat avec Assistant
   - Switch vers Aria
   - Chat avec Aria
   - Historique devrait être **séparé** (Clear Chat recommandé au switch)

### 6. Test Configuration Active

1. Ouvrir "🎯 Active Configuration" (expander)
2. Vérifier affichage :
   - Persona: [nom]
   - Model: [modèle sélectionné]
   - Temperature: [valeur du persona]
   - Messages: [compte]

### 7. Test Gestion Erreurs

#### Test 7.1 : Pas de Persona

1. Fraîchement lancé, sans "Refresh Personas"
2. **Résultat** : Warning "Select a persona first" + instructions

#### Test 7.2 : Ollama Down

1. Arrêter Ollama
2. Essayer Test Connection
3. **Résultat** : "❌ Not connected" + instructions

4. Essayer envoyer message
5. **Résultat** : Erreur claire "Connection Error" + instructions

#### Test 7.3 : Persona File Corrupt

1. Créer fichier invalide :
   ```bash
   echo "invalid yaml" > data/personas/bad.md
   ```

2. Refresh Personas
3. **Résultat** : Warning dans console, mais app continue (bad.md skippé)

---

## 🔍 Validation Features

### Checklist Milestone 2

- [x] **Templates Markdown** créés (3 templates complets)
- [x] **Parser Markdown** fonctionne (frontmatter + sections + lorebook)
- [x] **Validator** valide frontmatter (types, ranges, formats)
- [x] **PersonaManager** CRUD complet
- [x] **ContextBuilder** injecte system prompt correctement
- [x] **UI intégrée** avec sélection persona
- [x] **Chat applique persona** (tone, style, temperature)
- [x] **Tests unitaires** (26 tests personas)
- [x] **Lorebook parsé** (entries visibles dans UI)
- [x] **Scenario injecté** premier tour uniquement
- [x] **Author's note** injecté si présent
- [x] **Token count** estimé et affiché
- [x] **View Full persona** modal complet
- [x] **Gestion erreurs** messages clairs

---

## 🐛 Problèmes Potentiels

### Persona ne Charge Pas

**Symptôme** : "Loaded 0 personas" après Refresh

**Solutions** :
1. Vérifier que fichiers `.md` sont dans `data/personas/` (pas dans templates/)
2. Vérifier frontmatter YAML valide (tirets, indentation)
3. Check console pour warnings de parsing

### System Prompt ne S'Applique Pas

**Symptôme** : Réponses ne reflètent pas le persona

**Debug** :
1. Ouvrir "Active Configuration" : vérifier persona sélectionné
2. View Full persona : vérifier system prompt non vide
3. Test avec "Test Injection" (section 4.1) pour confirmer injection

### Temperature Ignorée

**Symptôme** : Réponses toujours similaires

**Vérification** :
- Active Configuration montre bien la temperature du persona
- Essayer temperature extrêmes : 0.1 (très déterministe) vs 1.5 (très créatif)

---

## 📊 Performance

### Token Estimation

- Heuristique : 4 caractères ≈ 1 token
- Précision ~80% (suffisant pour estimation)
- Permet de surveiller taille contexte

### Caching Personas

- Premier `list_personas()` : parse tous les .md
- `Refresh Personas` : clear cache, reparse
- Switch persona dans dropdown : utilise cache (rapide)

---

## 🎯 Critères de Succès

✅ **Milestone 2 est réussie si** :

1. On peut charger personas depuis Markdown
2. Dropdown montre tous les personas
3. System prompt est injecté dans le chat
4. Ton/style du persona est visible dans les réponses
5. Lorebook est parsé (même si pas encore utilisé - Milestone 4)
6. Tests unitaires passent
7. UI est claire et utilisable
8. Pas de crashes sur fichiers mal formatés

---

## 🚀 Prochaines Étapes

Une fois Milestone 2 validée, on passe à **Milestone 3 : Persistence**

Features Milestone 3 :
- SQLite database
- Sauvegarder conversations
- Sauvegarder messages
- Charger historique
- Multi-conversations par persona

---

**🎉 Milestone 2 COMPLETE !**

Si tous les tests passent, on peut démarrer Milestone 3.

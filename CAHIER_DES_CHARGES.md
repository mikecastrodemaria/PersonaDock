# PersonaDock - Cahier des Charges

## Cadre Technique

**Stack** : Python 3.11+, Gradio 4.x, Ollama local via HTTP API (127.0.0.1:11434), stockage SQLite + fichiers YAML/JSON

**Objectif** : Une application "Backyard-like" simple, légère, offline, pour du roleplay sérieux (personas + lore + mémoire + multi-chats), avec sélection dynamique d'un modèle parmi ceux installés dans Ollama.

---

## 1. But du Produit

Construire une interface de chat basée sur Gradio qui se connecte à Ollama pour dialoguer avec des modèles LLM locaux (petits modèles type LFM 2.5, mais pas uniquement), et qui permet de :

- Créer et gérer des personas (type "Character Card" + "Lorebook" façon Backyard)
- Créer plusieurs conversations par persona
- Sauvegarder / recharger l'historique
- Injecter de la mémoire et des règles de RP de manière contrôlée
- Offrir une UX très simple au premier usage, mais puissante quand on ouvre les réglages

---

## 2. Stack et Technologies

### 2.1 Backend (Python)

- **Gradio** : UI (single app)
- **Client HTTP Ollama** : requests/httpx
- **Base de données** : SQLite (fichier local) pour conversations/messages/mémoires
- **Fichiers** : YAML/JSON pour export/import personas et lorebooks
- **Optionnel** (plus tard) : vector store local (FAISS) si mémoire sémantique nécessaire

### 2.2 API Ollama (fonctions à utiliser)

- **Lister les modèles disponibles** : `GET /api/tags`
  - Utilisé pour peupler le sélecteur de modèle dans l'UI

- **Chat** : `POST /api/chat`
  - Envoi des messages "system/user/assistant"

- **Optionnel streaming** : `POST /api/chat` avec `stream=true`
  - Réponse token par token dans l'UI

- **(Optionnel) infos modèle** : selon versions Ollama, certaines routes existent, sinon tags suffit

### 2.3 Formats de Données (interne)

- **Persona** : structure JSON/YAML exportable (id, nom, description, system prompt, style, règles, book, paramètres d'inférence)
- **Lorebook** : ensemble d'entrées avec déclencheurs et priorités
- **Conversation** : liée à 1 persona + 1 modèle + options + timestamp + titre
- **Messages** : liste ordonnée, role, content, metadata (ex: "injected memory", "summary", "ooc")
- **Mémoire** : faits persistants (persona-level) + faits de conversation + résumés

---

## 3. Fonctionnalités (MVP + évolutions)

### 3.1 MVP Indispensable (Version 1)

#### A. Connexion à Ollama

- Champ "Ollama endpoint" (par défaut `http://127.0.0.1:11434`) avec bouton "Tester"
- En cas d'échec : message clair + suggestions (Ollama lancé ? port ?)

#### B. Sélection d'un Modèle Installé

- Dropdown "Model" alimenté automatiquement via `/api/tags`
- Bouton "Refresh models"
- Affichage d'infos utiles : nom, taille approximative si dispo, date si dispo (sinon juste nom)
- Le choix du modèle est enregistré par conversation (on peut changer en cours de route, mais c'est explicite)

#### C. Personas Façon Backyard (core)

- Liste de personas (création, duplication, suppression)
- Chaque persona contient :
  - **Identity card** : nom, alias, description courte
  - **System prompt** : "règles RP" + "rôle"
  - **Style guidelines** : ton, longueur, tabous, format (ex: narration, dialogues, actions)
  - **"Book" (lore minimal)** : facts, rules, world, relations, inventory (sections)
  - **Paramètres d'inférence par persona** : temperature, top_p, etc.
- Import/export d'un persona (JSON/YAML)

#### D. Multi-conversations

- Un persona peut avoir N conversations
- Une conversation :
  - titre (auto ou manuel)
  - persona_id
  - model_name
  - options (temp/top_p etc, snapshot au moment de la création)
  - historique messages
- Actions : créer / renommer / archiver / supprimer
- Recherche simple par titre/texte

#### E. Chat UX Simple et Agréable

- Zone centrale chat type messenger
- Enter pour envoyer
- Bouton Stop (si streaming)
- Indicateur "model en cours" + "persona active"
- Bouton "Reset context" (repartir d'un système propre sans perdre l'historique DB, optionnel)

### 3.2 Fonctionnalités "Backyard-like" à Intégrer (Version 2)

#### F. Lorebook Avancé (injection intelligente)

- **Lore entries** : titre, contenu, keywords/triggers, priorité, scope (global/persona/conversation), "enabled"
- **Matching simple** :
  - keyword match (contains) au MVP
  - plus tard : similarité sémantique
- **Injection contrôlée** :
  - "Max lore tokens" / "max entries per turn"
  - tri par priorité + pertinence
  - **Debug view** : "Ce qui a été injecté dans le prompt" (transparent, très important)

#### G. Mémoire (deux niveaux)

- **"Pinned facts" persona** : faits stables (ex: relations, objectifs, contraintes)
- **"Conversation memory"** : faits extraits automatiquement (ou validés par l'utilisateur)
- **Résumés automatiques** : quand la conversation devient longue, on résume et on remplace une partie du contexte par un résumé (avec option OFF)

#### H. Scène / Scénario

- Champ **"Scenario / Opening"** (comme Backyard) : texte initial optionnel
- **"Author's note"** : instruction courte qui s'applique à chaque tour (ex: "garde une tension dramatique")
- **"OOC box"** : message hors roleplay (pour donner des instructions sans casser la scène)

#### I. Contrôle de Contexte (puissance sans complexité)

- Curseur **"Context budget"** : combien de messages historiques on renvoie
- **Stratégie** : last N messages + pinned memory + selected lore + system prompt
- **Mode "Strict RP"** : refuse de sortir du rôle (sauf si explicitement demandé)

---

## 4. Design de l'Interface (UX) : Simple par Défaut, Puissante Quand on Déplie

### 4.1 Layout Général (recommandé)

- **Colonne gauche (Sidebar)** : Personas + Conversations
- **Zone centrale** : Chat
- **Panneau droit (Inspector)** : réglages et édition (repliable)

### 4.2 Détails UI par Zone

#### A. Top Bar (au-dessus du chat)

- Persona active (dropdown)
- Model (dropdown alimenté par `/api/tags`) + refresh
- Bouton "New chat"
- Statut : Ollama OK / KO
- (Optionnel) toggle "Stream"

#### B. Sidebar Gauche

**Section 1 : Personas**
- Liste personas (nom + icône/emoji optionnel)
- Bouton "+ New persona"
- Recherche persona
- Actions sur persona (menu ⋯)
  - Edit
  - Duplicate
  - Export
  - Delete

**Section 2 : Conversations** (filtrées par persona)
- Liste : titre + date + petit badge modèle
- Recherche conversation
- Actions : rename / archive / delete

#### C. Zone Chat Centrale

- Fil conversation (bubbles)
- Markdown rendu (code blocks, listes)
- Boutons rapides sous le champ de saisie :
  - "Continue"
  - "Summarize so far"
  - "Extract memory"
- Champ message + bouton send
- (Optionnel) zone OOC (toggle) séparée visuellement

#### D. Panneau Droit (Inspector / Studio)

**Tabs inspirés Backyard :**

1. **Character (Identity)**
   - Nom, description, tags

2. **System**
   - System prompt principal
   - Author's note (court)
   - Strict RP toggle

3. **Lorebook**
   - Liste entries (add/edit/enable/priority/triggers)
   - "Injected this turn" (debug)

4. **Memory**
   - Pinned facts (editable)
   - Extracted facts (suggestions à valider)
   - Summary (dernier résumé)

5. **Model & Sampling**
   - temperature, top_p, mirostat si tu veux, max_tokens
   - "Save as persona defaults"

6. **Advanced**
   - Context window strategy (last N messages)
   - Safety / content policy local (si besoin)
   - Export conversation

### 4.3 Expérience "Première Utilisation"

- Au lancement : si aucun persona, bouton **"Create your first persona"**
- **Persona template** (3 presets) :
  - "Assistant pro"
  - "Roleplay character"
  - "Narrator / Storyteller"
- Premier chat en 2 clics : choisir persona → choisir modèle → chat
- Et seulement ensuite tu proposes les options avancées (panneau droit replié par défaut)

---

## 5. Logique d'Orchestration du Prompt (important)

À chaque envoi utilisateur, on construit le prompt final dans cet ordre (façon Backyard, propre) :

1. System prompt persona
2. Author's note (si active)
3. Pinned memory (persona + conversation)
4. Lore entries pertinentes (dans un budget)
5. Historique recent (last N)
6. User message

Puis `POST /api/chat` vers Ollama.

On stocke aussi :
- la liste des éléments injectés (pour debug)
- le modèle choisi et options (trace)

---

## 6. Contraintes Non-Fonctionnelles

- **Offline-first** : rien ne sort de la machine
- **Fichier DB unique + dossiers export** (portable)
- **Robuste** : si l'UI perd l'état, on peut reconstruire depuis SQLite
- **Transparent** : debug prompt visible (sinon tu deviens fou en RP)

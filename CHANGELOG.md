# Changelog - PersonaDock

Toutes les modifications notables du projet sont documentées dans ce fichier.

Le format est basé sur [Keep a Changelog](https://keepachangelog.com/fr/1.0.0/),
et ce projet adhère au [Semantic Versioning](https://semver.org/lang/fr/).

---

## [Non publié]

#### Fixed
- **Voix par défaut du serveur TTS** — Un persona sans « Voix serveur TTS » prenait la première voix annoncée par le serveur, anglaise sur Kokoro-FastAPI (`af_alloy`). La première voix française est désormais choisie (`ff_…`, `fm_…`, `fr_FR-…`), sauf pour un échange en anglais

#### Changed
- **README** — Installation native de Kokoro-FastAPI sur Mac Apple Silicon (sans Docker), testée le 2026-12-09

---

## [1.6.0] - 2026-12-09

### 🗣️ Voix : serveur TTS externe et prononciation du français

#### Added
- **Moteur vocal découplé d'Ollama** (`src/core/tts_client.py`, `src/ui/tts_helpers.py`) — Dans **🎙️ Voix & Audio**, le nouveau réglage **Moteur vocal** permet de choisir **Serveur TTS** : n'importe quel serveur local compatible OpenAI (`POST /v1/audio/speech`), par exemple Kokoro-FastAPI. Le modèle de chat reste libre. **Ollama reste le moteur par défaut**
  - Réglages : **URL du serveur TTS** (ou `TTS_ENDPOINT` dans `.env`), **Modèle**, **Voix disponibles** (saisie manuelle), **Voix**
  - Bouton **🔌 Tester le serveur TTS** : liste les voix et modèles annoncés par le serveur et joue un extrait en français
  - Découverte des voix au mieux (`/v1/audio/voices`, `/v1/voices`, `/voices`) ; le format audio est détecté dans la réponse (WAV, MP3, Ogg, FLAC, AAC)
  - Le panneau **🎙️ Voix & Audio** s'affiche désormais même sans modèle vocal Ollama
- **Voix serveur par persona** — Champ **Voix serveur TTS** dans l'éditeur de persona (`voice.server_voice`), à côté de la **Voix Ollama** : les noms de voix diffèrent d'un serveur à l'autre
- **Normalisation du français avant synthèse** (`src/core/fr_normalizer.py`, sans dépendance réseau) — Interrupteur **Prononciation française**, actif par défaut, ignoré pour les échanges en anglais :
  - nombres et décimales (« 1 200 » → « mille deux cents »), ordinaux (« 1er », « XXIe siècle »)
  - montants (« 49 € » → « quarante-neuf euros », « 49,90 € », « 10 k€ », « 49€/mois »), pourcentages (« -20 % »)
  - heures (« 14h30 », « 24h/24 »), dates (« 12/03/2025 »), notes et fractions (« 9/10 », « 1/3 »), téléphones
  - unités (km, kg, m², min, Go, °C…), abréviations (M., Mme, etc., c.-à-d., RDV, svp, HT, TTC, B2B…)
  - sigles épelés (« TVA » → « té vé a », « SNCF ») ; les acronymes prononcés (OTAN, SMIC…) et les chiffres romains sont laissés tels quels
- **Lexique de prononciation** — `mot = prononciation`, une entrée par ligne, mots entiers, casse ignorée ; la forme saisie est envoyée telle quelle à la voix
  - lexique global : **🎙️ Voix & Audio → 📖 Lexique & aperçu**
  - lexique par persona : **Éditeur de persona → 📖 Lexique de prononciation** (`voice.lexicon`), prioritaire sur le global
  - aperçu en direct du texte envoyé à la voix, dans les deux panneaux
- **README** — Configuration du serveur TTS et comparatif des serveurs utilisables en français, avec leurs licences (vérifié le 2026-12-09)

#### Changed
- `OllamaClient.prepare_text_for_tts()` — Nouveaux paramètres `normalize_fr` et `lexicon` (comportement inchangé sans eux)
- `_get_effective_tts_model`, `_resolve_tts_voice` et `_synthesize_and_save_audio` (`src/main.py`) tiennent compte du moteur actif ; le bouton **▶️ Tester** de l'éditeur de persona aussi
- **Mode cloud** — L'URL du serveur TTS passe par `validate_public_url` à la saisie, au test et à chaque synthèse ; redirections non suivies ; le `TTS_ENDPOINT` de l'hôte n'est jamais proposé aux visiteurs

#### Tests
- 146 nouveaux tests (`test_fr_normalizer.py`, `test_tts_client.py`, 2 dans `test_cloud_mode.py`) — **265/271 passing** (6 échecs antérieurs non liés)

---

## [1.5.1] - 2026-12-09

### ☁️ Mode cloud : démo publique sûre sur Streamlit Community Cloud

#### Added
- **Mode cloud** (`config.CLOUD_MODE`) — Détecté automatiquement sur Streamlit Community Cloud, ou forcé par `PERSONADOCK_CLOUD_MODE=1` (secret ou variable d'environnement)
  - Base SQLite et réglages **en mémoire, propres à chaque visiteur** : aucune conversation partagée, rien n'est conservé à la fermeture de la session
  - **Éditeur de personas**, **panneau Debug** (logs) et **upload d'avatar de profil** masqués (ils écrivent sur le disque commun) ; onglet **ℹ️ À propos** à la place de l'éditeur
  - Pas de test de connexion Ollama automatique au démarrage
- **Garde d'URL sortante** (`src/core/url_guard.py`) — En mode cloud, l'URL Ollama doit être en https et résoudre vers une adresse publique ; adresses privées, locales et de métadonnées refusées, redirections non suivies

#### Changed
- **Paroles en gras** — Dans le chat, les répliques du persona s'affichent en gras ; pensées et actions (`*…*`) restent en italique normal (`src/utils/speech_format.py`, affichage seulement : texte stocké, prompt et TTS inchangés)
- **Mode Conversation** — Même rendu (paroles en gras, actions en italique) au lieu du texte brut avec astérisques
- `Database(None)` et `SettingsManager(None)` — fonctionnement en mémoire
- Bandeau du mode démo et réponses scénarisées reformulés : ils ne renvoient plus vers un Ollama « local » injoignable depuis le cloud

#### Fixed
- **Mode Conversation** — Le contenu des messages est échappé avant affichage : du HTML saisi par l'utilisateur ou produit par le modèle n'est plus interprété

#### Tests
- 13 nouveaux tests (`test_cloud_mode.py`) — **119/125 passing** (6 échecs antérieurs non liés)

---

## [1.5.0] - 2026-12-09

### 📊 Tests marketing : Débrief, Export, Panel & fiabilité du contexte

#### Added
- **Débrief hors personnage** (`src/conversation/debrief.py`) — Appel d'analyse séparé (sortie JSON structurée) : scores intérêt / confiance / intention sur 10, compréhension du message, objections, déclencheurs, recommandations et verbatims. Les citations introuvables mot pour mot dans l'échange sont écartées. Stocké dans `conversations.options_json["_debrief"]`, avec alerte si la conversation a continué depuis
- **Export de conversation** (`src/conversation/exporter.py`) — Rapport Markdown (débrief, parcours d'humeur, transcription complète) et CSV (une ligne par message avec humeur et paramètres de génération), depuis le panneau **📊 Débrief & Export** du chat
- **Onglet 👥 Panel** (`src/conversation/panel.py`, `src/ui/panel.py`) — Le même message (ou une séquence séparée par `---`) envoyé à plusieurs personas, chacun dans une conversation neuve, puis débrief automatique ; tableau comparatif, moyennes, rapport Markdown / CSV ; modèle du débrief au choix ; l'échec d'un persona n'interrompt pas les autres
- **Seed de génération** (⚙️ Settings → 🧠 Mémoire & Contexte) et **trace des paramètres** (modèle, température, top_p, num_predict, num_ctx, seed) enregistrée avec chaque réponse
- **`src/conversation/context_pipeline.py`** — Assemblage du contexte d'un tour avec garantie : chaque message passé est envoyé mot pour mot ou intégré au résumé
- **`src/conversation/generation.py`** — Options d'inférence partagées entre le chat et le panel
- **`src/utils/text_match.py`** — Correspondance par mots entiers (féminin/pluriel tolérés, radicaux avec `*`)

#### Fixed
- **Contexte tronqué en silence** — `num_ctx` n'était jamais envoyé à Ollama ; il est maintenant calculé depuis le budget contexte + la longueur de réponse (marge 25 %, plancher 4096)
- **Scénario oublié dès le 2ᵉ message** — Il reste dans le prompt système pendant toute la conversation, signalé comme « déjà joué » après le premier tour
- **Messages récents perdus quand le budget déborde** — Ils sont désormais fondus dans le résumé glissant au lieu d'être ignorés
- **Faux positifs d'humeur** — Détection par mots entiers (« regarde » ne déclenche plus *protecteur*, « classique » / « hélas » plus *fatigué*) ; mot-clé « accord » retiré (se déclenchait sur chaque « d'accord ») ; seuil de score minimal supprimé
- **Lorebook** — Mots-clés par mots entiers ; une entrée trop longue pour le budget ne bloque plus les suivantes
- **Panneau Débrief & Export figé** après une réponse — rempli en fin de rendu, donc toujours à jour
- **Libellé « Défaut global (4096) »** dans l'éditeur de persona — affiche la vraie valeur de `DEFAULT_NUM_PREDICT`

#### Changed
- **Cadrage roleplay** (`src/conversation/context_builder.py`) — En anglais quand la langue effective est l'anglais ; la consigne générique « 1 à 3 phrases max » n'est ajoutée que pour les personas à réponses courtes (`num_predict` ≤ 600 ou défaut)
- **`OllamaClient.chat()`** — Nouveaux paramètres `response_format` (JSON / schéma) et `timeout`
- **7 personas inclus** — `temperature` et `top_p` abaissés (≈ −0,2 / −0,1) pour des réponses plus stables
- **`install.sh`** — Recrée le venv s'il existe déjà, pour repartir d'un état propre
- **Compression mémoire** — Délai porté à 90 s pour l'appel de résumé (30 s faisait retomber les gros modèles sur le résumé extractif)

#### Tests
- 32 nouveaux tests (`test_reliability_fixes.py`, `test_debrief_export.py`, `test_panel.py`, `test_context_pipeline.py`) — **106/112 passing** (6 échecs antérieurs non liés)

---

## [1.4.0] - 2026-12-08

### 👁️🎙️ Vision Native, Synthèse Vocale Ollama Omni, Mode Dialogue Fluide & Démo Streamlit Cloud

#### Added
- **Détection dynamique des capacités Ollama** (`src/core/ollama_client.py`) — Lecture directe de `capabilities` depuis `/api/tags` et `/api/show` (avec cache et fallback) ; badges visuels (`👁️ Vision`, `🎙️ Audio`, `🔊 Voix`, `🧠 Thinking`) et icônes dans le sélecteur de modèle
- **Gestionnaire média persistant** (`src/core/media_manager.py`) — Stockage des photos et clips audio dans `data/media/{conversation_id}/`, orientation EXIF, redimensionnement auto 1024px, nettoyage automatique à la suppression de conversation
- **Synthèse vocale locale (TTS)** via `/v1/audio/speech` (ex. `lfm3-omni:latest`) — Découverte automatique des voix (`/api/show`), réparation d'en-tête WAV streaming (`fix_wav_header`), filtrage optionnel des didascalies `*actions*`, lecture auto, réécoute et bouton **🔊 Écouter** à la demande
- **Mode hybride TTS (découplé)** — Possibilité de discuter avec n'importe quel LLM (texte/vision) tout en déléguant la voix à un modèle vocal Ollama dédié
- **Entrée micro locale (STT)** via `/v1/audio/transcriptions` — Bouton micro natif dans `st.chat_input`
- **Mode Dialogue Fluide** (`fluid_voice_mode`) — Enregistrement via `st.audio_input` (16 kHz) avec envoi, réponse et lecture vocale automatiques dès l'arrêt du micro (sans cliquer sur Envoyer)
- **Profil vocal par persona** (`src/persona/models.py`, `parser.py`, `ui/persona_editor.py`) — Choix de voix, filtrage `*actions*` et bouton **▶️ Tester** dans l'éditeur de persona
- **Avatars vivants contextualisés (tous les modes)** — Respiration subtile + halo ambiant adapté à l'humeur détectée + pulsation vocale et bascule d'avatar en direct aussi bien en **Mode Conversation** qu'en **Mode Normal** (compatible avec de futurs GIF animés en boucle)
- **Mémoire évolutive & compression d'historique** (`src/conversation/memory_manager.py`) — Fenêtre récente verbatim réglable + résumé glissant automatique des anciens échanges (via Ollama avec fallback extractif instantané), budget tokens configurable (`1024–12288`), persistance SQLite dans `options_json`, affichage et bouton **🗜️ Compresser maintenant** dans *Active Configuration*
- **Mode Démo interactif & compatibilité Streamlit Cloud** (`src/core/demo_responder.py`) — Sélection automatique de **Camille Moreau** par défaut (avec les 24 portraits de Camille Moreau et NEXUS-7 inclus dans le repo), URL Ollama configurable dans la sidebar, et réponses démo déclenchant humeurs et lorebook quand Ollama est hors-ligne

#### Changed
- **Vision intégrée à `st.chat_input`** — Remplace le `st.file_uploader` séparé ; reset automatique après envoi, support de l'envoi d'images sans texte, affichage et zoom côté utilisateur en mode normal et en Mode Conversation
- **Stop token dynamique** — Remplace `"\nMike:"` codé en dur par le nom de profil configuré (`user_name`)
- **Nettoyage du contexte Ollama** (`src/conversation/context_builder.py`) — Suppression des champs UI (`mood`, `images`, `audio`) avant envoi à `/api/chat`
- **`requirements.txt`** — Ajout de `Pillow>=10.0.0` et `streamlit>=1.43.0` pour le déploiement Streamlit Community Cloud

---

## [1.3.1] - 2026-03-31

### 🔧 Logging + Config externalisée

#### Added
- **`src/core/logger.py`** — Logger centralisé avec rotation journalière (7 jours), sortie fichier + console
- **Panel Debug** dans le sidebar — voir les 50 dernières lignes de log, vider les logs, stats contexte/mood/lore
- **`.env` support** dans `config.py` — `OLLAMA_ENDPOINT`, `OLLAMA_TIMEOUT`, `DATABASE_PATH`, `LOG_LEVEL` surchargeables sans toucher au code
- **Logs clés** : sélection persona, connexion Ollama, envoi message, réponse sauvegardée, erreurs

#### Changed
- `.env.example` simplifié — seules les clés réellement lues par `config.py` sont listées
- `src/core/ollama_client.py` — logs DEBUG sur chaque requête, WARNING sur timeout/connexion échouée

---

## [1.3.0] - 2026-03-31

### 🎭 V2 — Mood Detection, Conversation Mode, UI Polish

#### Added
- **Détection d'émotion automatique** (`src/mood_detector.py`) — 24 humeurs, mots-clés FR+EN, texte en *italiques* pondéré 2x
- **Avatar par message** — chaque réponse stocke son humeur, l'image change par message et non pour tout le fil
- **Mode Conversation** — affiche un seul échange à la fois, utilisateur à gauche / persona à droite, navigation ◀▶
- **Position des avatars** — paramètre global : gauche / droite / quinconce
- **num_predict par persona** — réglage dans l'éditeur + frontmatter, 7 niveaux de concision
- **Label d'humeur** sous la photo du persona (mode normal + mode conversation)
- **Suppression des archives** — bouton 🗑️ dans la liste des conversations archivées
- **META_PROMPT persona creator** — template `.md` pour générer des personas via IA
- **2 nouveaux personas** — Lukas Weber (étudiant Munich) et Camille Moreau (Brand Manager Paris)
- **Animation avatar** — fade + scale au chargement d'une nouvelle image d'humeur

#### Fixed
- **NameError silencieux** — `_conv_stream_placeholder`, `_mood_placeholder`, `_ai_render` non initialisés avant le branchement `conv_mode` → crash silencieux avalé par `except Exception`, humeur jamais détectée
- **Clés de widgets statiques dans l'éditeur** — nom/contenu du persona précédent restait affiché lors du changement de persona. Fix : toutes les clés incluent `persona.id`
- **Zoom natif Streamlit désactivé** sur les images (bouton loupe supprimé)
- **Toolbar et tabs invisibles** (texte noir sur noir) — CSS corrigé avec les bons sélecteurs

#### Changed
- Titre de conversation `st.title` → `st.subheader` (plus compact, 2 colonnes avec token count)
- `repeat_penalty=1.3` et `repeat_last_n=256` ajoutés aux options Ollama (anti-boucle)
- Frontmatter Éléna Morel mis à jour : `moods: {}` → 24 clés + `mood_detection.enabled: true`
- `.gitignore` — exclusion de `data/user_settings.json`, `data/avatars/`, `.claude/`, docs internes

---

## [1.2.1] - 2026-03-27

### 🖼️ Avatars dans le Chat + Batch Upload Émotions

#### Added
- **Avatar persona dans le chat** — L'image par défaut (ou "neutre") du persona s'affiche à côté de chaque message assistant
- **Batch upload d'émotions** — Upload de plusieurs images d'un coup avec détection automatique de l'émotion depuis le nom de fichier
  - Pattern reconnu : `{nom}-{émotion}.{ext}` (ex: `NEXUS-7-neutre.jpg`, `calme.png`, `en_colere.webp`)
  - Prévisualisation avant import avec détection des doublons et conflits
  - Barre de progression pendant l'import
  - Reset automatique du file uploader après import réussi
  - Référence dépliable des 24 noms d'émotions

#### Changed
- `src/main.py` — Import `get_avatar_path`, helper `get_assistant_avatar()`, passage de l'avatar aux 3 points `st.chat_message("assistant")`
- `src/ui/emotion_manager.py` — Ajout de `detect_mood_from_filename()`, section UI `_render_batch_upload()`, reset via compteur session_state

---

## [1.2.0] - 2026-03-27

### 🚀 MVP Complet — Features manquantes du Cahier des Charges + Personas + Optimisations Images

#### Added — Features MVP manquantes (Cahier des Charges §3.1)

- **📤 Import/Export Personas** (`src/persona/manager.py`, `src/ui/persona_editor.py`)
  - `export_persona()` — Export en JSON avec tous les champs + `_format_version` et `_exported_at`
  - `import_persona()` — Import depuis JSON ou YAML, gestion des ID dupliqués
  - Bouton 📤 Exporter (download JSON) dans l'éditeur de persona
  - File uploader 📥 Importer (JSON/YAML/YML) en haut de l'éditeur

- **📦 Archivage de conversations** (`src/main.py`)
  - Bouton 📦 pour archiver chaque conversation dans le sidebar
  - Checkbox "📦 Voir les archives" pour afficher/désarchiver les conversations
  - Bouton 📤 pour désarchiver

- **🔍 Recherche de conversations** (`src/main.py`)
  - Champ de recherche "🔍 Rechercher" dans le sidebar
  - Recherche par titre et contenu des messages via `search_conversations()`

- **⏹️ Arrêt de génération (Stop Streaming)** (`src/main.py`)
  - Sauvegarde progressive en `session_state.partial_response` pendant le streaming
  - Cliquer n'importe où pendant la génération interrompt le stream
  - Réponse partielle sauvegardée en DB avec mention *[Génération interrompue]*
  - Message d'indication "⏹️ Cliquez n'importe où pour arrêter la génération"

- **🔄 Reset Contexte** (`src/main.py`)
  - Bouton "🔄 Reset contexte" dans l'expander Active Configuration
  - Vide le contexte en mémoire sans supprimer l'historique en base de données
  - Permet de repartir d'un prompt propre tout en conservant la trace DB

- **5 Personas pré-configurés** (`data/personas/`)
  - 🎭 **Éléna Morel** — Femme, 28 ans, journaliste d'investigation parisienne
  - 🎭 **Victor Beaumont** — Homme, 72 ans, ancien commissaire retraité
  - 🎭 **Zoé Chen** — Femme, 19 ans, étudiante en info / streameuse Twitch
  - 🎭 **Marcus Wade** — Homme, 34 ans, chef cuisinier américain à Paris
  - 🤖 **NEXUS-7** — IA de 7ème génération, conscience émergente
  - Chaque persona inclut : identity, system prompt, style, 4-5 lorebook entries, scenario

#### Changed — Améliorations

- **👁️ Aperçu Markdown dans l'éditeur** (`src/ui/persona_editor.py`)
  - Mode Aperçu par défaut — contenu affiché en markdown rendu (bold, italiques, listes, headers)
  - Toggle "✏️ Éditer" pour basculer en mode édition (text areas bruts)
  - Sections collapsibles par champ (Identity, System Prompt, Style, Author's Note, Scenario)

- **🖼️ Optimisation avatars** (`src/ui/emotion_manager.py`, `src/config.py`)
  - Auto-resize à **512×512** pixels (Lanczos) lors de l'upload
  - JPG/JPEG sauvés en **qualité 85%** optimisée (~100 Ko au lieu de ~1 Mo)
  - PNG optimisés, WebP qualité 85%, GIF gardés tels quels (animation)
  - Nouveau format autorisé : **GIF** (en plus de PNG, JPG, JPEG, WebP)
  - Nouvelle constante `AVATAR_TARGET_SIZE = (512, 512)`

- **🛠️ Script `start.sh` amélioré**
  - Message d'erreur corrigé quand le venv n'existe pas
  - Propose `bash install.sh` en priorité + instructions manuelles dans le bon ordre

- **Version** mise à jour : `APP_VERSION = "1.2.0"`

#### Architecture
```
Fichiers modifiés :
├── src/config.py                    # AVATAR_TARGET_SIZE, GIF support, version bump
├── src/main.py                      # Archive, Search, Stop, Reset Context
├── src/persona/manager.py           # export_persona(), import_persona()
├── src/ui/persona_editor.py         # Import/Export UI, Preview/Edit toggle
├── src/ui/emotion_manager.py        # Auto-resize 512x512, Pillow, format optimize
├── start.sh                         # Fix error message
│
Fichiers ajoutés :
├── data/personas/elena_morel_001.md
├── data/personas/victor_beaumont_001.md
├── data/personas/zoe_chen_001.md
├── data/personas/marcus_wade_001.md
└── data/personas/nexus_7_001.md
```

#### Tests
- **74/80 tests passing** — Aucune régression (6 failures pré-existantes non liées)

---

## [1.1.0] - 2026-03-14

### 🎨 Éditeur de Personas + Gestionnaire d'Images Émotionnelles

#### Added
- **Éditeur de Persona** (`src/ui/persona_editor.py`) — Nouveau tab "🎨 Persona Editor"
  - Créer un persona from scratch ou depuis un template
  - Éditer tous les champs : nom, type, langue, temperature, top_p, identity, system prompt, style guidelines, author's note, scenario
  - Dupliquer un persona (avec copie des images d'avatar)
  - Supprimer un persona (avec nettoyage des fichiers avatar)
  - Sélecteur de persona dédié, séparé du sidebar

- **Gestionnaire d'Images Émotionnelles** (`src/ui/emotion_manager.py`)
  - Upload/suppression/remplacement de l'avatar par défaut
  - Ajout d'images pour les 24 émotions (grille visuelle 4 colonnes)
  - Remplacement d'une image d'émotion par une autre
  - Suppression individuelle d'images d'émotion
  - Stockage dans `data/avatars/{persona_id}/`
  - Chemins relatifs dans le frontmatter YAML (portabilité)
  - Validation : taille max 5MB, formats PNG/JPG/JPEG/WebP

- **Éditeur de Lorebook** (`src/ui/lorebook_editor.py`)
  - Ajouter/modifier/supprimer des entrées lorebook
  - Édition inline : titre, keywords, priorité (0-10), contenu, activé/désactivé
  - Tri par priorité descendante
  - Bouton "Appliquer" par entrée

- **24 émotions configurées** dans `src/config.py`
  - Liste complète : neutre, calme, concentré, enthousiaste, curieux, créatif, déterminé, amical, chaleureux, taquin, protecteur, formel, distant, méfiant, fatigué, analytique, assertif, conciliant, irrité, anxieux, mystérieux, en_colère, triste, mélancolique
  - Noms d'affichage avec emojis

#### Changed
- **`src/main.py`** — Ajout de 2 tabs dans la zone principale : "💬 Chat" et "🎨 Persona Editor"
- **`src/persona/manager.py`** — `delete_persona()` supprime aussi le dossier avatars, `duplicate_persona()` copie les avatars
- **`src/config.py`** — Ajout `AVATARS_DIR`, `MOOD_LIST`, `MOOD_DISPLAY_NAMES`, constantes images
- **`src/ui/__init__.py`** — Export des nouveaux modules UI

#### Architecture
```
src/ui/
├── __init__.py              # Exports
├── persona_editor.py        # Éditeur principal (coordonne tout)
├── emotion_manager.py       # Gestion images avatars/émotions
└── lorebook_editor.py       # CRUD lorebook entries
```

---

## [1.0.1] - 2026-03-14

### 🔧 Fix: Scripts de démarrage + Virtual Environment

#### Fixed
- **Scripts de démarrage** (`start.bat`, `start.ps1`, `start.sh`)
  - Les scripts échouaient car ils cherchaient `python` global (MSYS2) sans pip ni dépendances
  - Refactorisés pour activer le **venv** automatiquement au lieu de chercher un Python système
  - Erreur claire si le venv n'existe pas, avec instructions de création

#### Added
- **Scripts d'installation** (`install.bat`, `install.ps1`, `install.sh`)
  - Détectent Python automatiquement
  - Créent le venv et installent les dépendances en une commande
- **Virtual environment** (`venv/`) - Python 3.11 avec toutes les dépendances
  - Isolé du Python système, évite les conflits de versions
  - Les scripts `start.*` activent le venv automatiquement

#### Changed
- **README.md** - Section installation avec scripts `install.*` + `start.*`, structure projet mise à jour
- **QUICKSTART.md** - Installation automatique en priorité, section manuelle en fallback

---

## [1.0.0] - 2026-02-13

### 🎉 MVP v1.0 - RELEASE COMPLETE

**Tous les milestones terminés** ✅

#### ✨ Milestone 4: Lorebook (Terminé)
- **LoreBookMatcher** (`src/lorebook/matcher.py`)
  - Matching keywords case-insensitive
  - Tri par priorité (5 → 1)
  - Gestion budget tokens (max 500 tokens, 5 entries)
  - Context-aware (user + last assistant message)
- **Injection lorebook** dans `ContextBuilder.build_messages_with_lore()`
  - Format `[CONTEXT - The following information may be relevant]`
  - Injection après Author's Note, avant Scenario
- **UI Debug lorebook** - Expander "📚 Injected Lorebook"
  - Affiche entries matchées avec priority/tokens/keywords
- **12 tests unitaires** lorebook matcher - 100% passing

#### ✨ Milestone 5: Streaming + Polish (Terminé)
- **Streaming progressif** avec cursor effect (`▌`)
- **Gestion erreurs** streaming interrompu
- **Config streaming** dans `config.py` (STREAMING_ENABLED)
- **UI améliorée**:
  - Expander "🎯 Active Configuration" (rename/delete conversations)
  - Token count display
  - Organisation claire sidebar

#### 🆕 Settings Persistence (Nouvelle feature)
- **SettingsManager** (`src/core/settings.py`)
  - Sauvegarde automatique dans `data/user_settings.json`
  - Champs: selected_persona_id, selected_model, communication_language
- **Auto-load au démarrage**:
  - Auto-test connection Ollama
  - Auto-load personas
  - Auto-select persona + model sauvegardés
- **Auto-save lors de changements**:
  - Save quand persona change
  - Save quand model change
  - Save quand langue change

#### 🌍 Language System (Nouvelle feature)
- **Persona language field** dans metadata
  - Options: `auto`, `en`, `fr`, `bilingual`
  - Sage: `bilingual`, Luna: `en`
- **User language override** dans ⚙️ Settings
  - Hiérarchie: User Setting > Persona Language > Auto
  - Options: 🌐 Auto, 🇬🇧 English, 🇫🇷 Français, 🌍 Bilingual
- **Language instruction injection**
  - `ContextBuilder.build_language_instruction()`
  - Ajouté automatiquement au system prompt
  - Formats: `[LANGUAGE: ...]` ou `[LANGUE: ...]`

#### 📷 Vision/Multimodal Support (Nouvelle feature)
- **Vision detection automatique**
  - `OllamaClient.is_vision_model()` - détecte llava, bakllava, vision
- **Image upload**
  - File uploader PNG/JPG/JPEG
  - Support images multiples
  - Base64 encoding avec `OllamaClient.encode_image()`
- **Images dans chat**
  - Display images dans historique
  - Envoi images à Ollama API (messages["images"])
  - Compatible avec streaming
- **UI vision mode**
  - Info banner "📷 Vision Mode Active"
  - Affichage images dans les messages

#### 📦 Default Personas (Créés)
- **Sage** (`data/personas/sage_assistant.md`)
  - Type: assistant, Language: bilingual
  - 5 lorebook entries (capabilities, limitations, explain, language, best practices)
  - Temperature: 0.7 (focused)
- **Luna Mystique** (`data/personas/luna_mystique.md`)
  - Type: roleplay, Language: en
  - 6 lorebook entries (Tower, Orders, Prophecy, Artifacts, Shadow Realm, Companions)
  - Temperature: 0.9 (creative)
  - Fantasy scholar character

#### 📊 Tests
- **73/80 tests passing** (91.25%)
  - ✅ 12 tests lorebook matcher (100%)
  - ✅ 38 tests personas & context
  - ✅ 42 tests persistence
  - ⚠️ 7 pre-existing test failures (not related to new features)

#### 📁 Architecture
```
PersonaDock/
├── src/
│   ├── core/             # Ollama, Database, Settings ⭐
│   ├── persona/          # Parsing, Validation, Management
│   ├── conversation/     # Context, Persistence, Manager
│   ├── lorebook/         # Keyword Matching ⭐
│   └── main.py           # Streamlit UI
├── data/
│   ├── personas/         # Sage, Luna, templates
│   ├── personadock.db    # SQLite
│   └── user_settings.json # Settings ⭐
└── tests/                # 80 unit tests
```

#### 🎯 Features Complètes MVP v1.0
1. ✅ Ollama integration + streaming
2. ✅ Markdown personas avec parsing complet
3. ✅ SQLite persistence multi-conversations
4. ✅ Lorebook keyword matching + injection
5. ✅ Streaming responses avec UI polish
6. ✅ Settings persistence (model, persona, langue)
7. ✅ Language system (persona + user override)
8. ✅ Vision support (images upload + analysis)

---

## [0.3.0-dev] - 2026-02-12

### ✨ Milestone 3: Persistence

#### Added
- **Database Layer** (`src/core/database.py`)
  - SQLite3 wrapper avec schema versioning
  - Tables : personas (cache), conversations, messages, schema_version
  - Indexes optimisés pour performance
  - Foreign keys avec CASCADE delete
  - Context manager support
  - `get_stats()` pour statistiques DB
  - `vacuum()` pour optimisation

- **ConversationManager** (`src/conversation/manager.py`)
  - CRUD complet conversations
  - `create_conversation()` avec options et title
  - `list_conversations()` avec filtres (persona, archived, limit)
  - `update_conversation()` (title, archived)
  - `delete_conversation()` avec cascade messages
  - `add_message()` avec turn numbers automatiques
  - `get_messages()` avec pagination
  - `get_message_count()`
  - `clear_messages()`
  - `search_conversations()` par title ou content

- **Conversation Models** (`src/conversation/models.py`)
  - `Message` dataclass avec metadata JSON
  - `Conversation` dataclass avec options JSON
  - `to_dict()` pour conversion Ollama API

#### Changed
- **UI Streamlit** (`src/main.py`) - REFONTE MAJEURE
  - Database init au démarrage
  - Section "Conversations" dans sidebar
  - Bouton "➕ New Conversation"
  - Liste conversations avec highlight conversation active
  - Clic sur conversation charge historique complet
  - Auto-save tous les messages en DB
  - Boutons "Rename" et "Delete" conversation
  - Database stats dans expander
  - Messages persist entre sessions
  - Conversations triées par updated_at DESC

- **Session State**
  - Ajout `database` (Database instance)
  - Ajout `conversation_manager` (ConversationManager instance)
  - Ajout `current_conversation` (Conversation active)
  - Ajout `available_conversations` (liste pour persona)

#### Tests
- `tests/test_database.py` (18 tests)
  - Connect, schema creation, version
  - Execute query, parameters, batch
  - Commit/rollback
  - Stats, context manager
  - Indexes, foreign keys CASCADE
  - Vacuum

- `tests/test_conversation_manager.py` (24 tests)
  - Create conversation (default title, options)
  - Get conversation (found/not found)
  - List conversations (empty, multiple, by persona, archived)
  - Update (title, archived)
  - Delete (with messages cascade)
  - Add message (turn numbers, update timestamp)
  - Get messages (all, with limit, count)
  - Clear messages
  - Search (by title, by content)
  - Sort by updated_at DESC

#### Database Schema
```sql
CREATE TABLE conversations (
    id TEXT PRIMARY KEY,
    persona_id TEXT NOT NULL,
    model_name TEXT NOT NULL,
    title TEXT,
    options_json TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    archived INTEGER DEFAULT 0
);

CREATE TABLE messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    metadata_json TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    turn_number INTEGER,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

-- Indexes for performance
CREATE INDEX idx_messages_conversation ON messages(conversation_id);
CREATE INDEX idx_messages_created ON messages(created_at);
CREATE INDEX idx_conversations_persona ON conversations(persona_id);
CREATE INDEX idx_conversations_updated ON conversations(updated_at DESC);
```

---

## [0.2.0-dev] - 2026-02-12

### ✨ Milestone 2: Personas

#### Added
- **Persona Templates** (3 templates Markdown)
  - `data/personas/templates/blank.md` - Template vierge
  - `data/personas/templates/helpful_assistant.md` - Assistant IA
  - `data/personas/templates/roleplay_character.md` - Aria Shadowmeld (exemple RP complet)

- **Data Models** (`src/persona/models.py`)
  - `Persona` dataclass avec tous les champs
  - `LoreEntry` dataclass pour lorebook
  - Validation automatique des valeurs
  - Méthodes helper (get_inference_options, get_display_name)

- **Markdown Parser** (`src/persona/parser.py`)
  - Parse frontmatter YAML avec `python-frontmatter`
  - Parse sections Markdown (Identity, System Prompt, Lorebook, etc.)
  - Parse lorebook entries (regex pattern matching)
  - Save persona to Markdown
  - Round-trip support (parse → save → parse)

- **Validator** (`src/persona/validator.py`)
  - Validation frontmatter stricte
  - Check ID format (alphanumeric + underscore + dash)
  - Validate temperature, top_p ranges
  - Validate datetime formats
  - Validate avatar and mood_detection structures

- **Persona Manager** (`src/persona/manager.py`)
  - CRUD complet : create, read, update, delete
  - Cache avec invalidation automatique
  - `list_personas()` avec tri alphabétique
  - `get_persona()` par ID
  - `create_persona_from_template()` depuis templates
  - `duplicate_persona()` pour cloner
  - `_generate_id()` automatique avec UUID
  - `list_templates()` pour voir templates disponibles

- **Context Builder** (`src/conversation/context_builder.py`)
  - `build_messages()` pour construire prompt Ollama
  - Ordre d'injection : system prompt → author's note → scenario → history → user msg
  - Scenario injecté uniquement au premier tour
  - `estimate_token_count()` estimation simple
  - `truncate_history()` pour limiter contexte
  - Placeholder `build_messages_with_lore()` pour Milestone 4

- **Conversation Models** (`src/conversation/models.py`)
  - `Message` dataclass
  - `Conversation` dataclass
  - Préparation pour Milestone 3 (persistence)

#### Changed
- **UI Streamlit** (`src/main.py`) - REFONTE COMPLÈTE
  - Sidebar organisée en 4 sections : Personas / Ollama / Model / About
  - Bouton "Refresh Personas" charge personas depuis dossier
  - Dropdown persona avec emojis (🎭/🤖/📖/⚙️)
  - Expander "Persona Details" avec infos complètes
  - Bouton "View Full" pour voir persona complet (modal)
  - Chat intègre ContextBuilder pour injection persona
  - System prompt appliqué automatiquement
  - Temperature/top_p du persona utilisés
  - Token count estimate affiché
  - Messages d'erreur améliorés avec instructions

- **README.md**
  - Statut projet mis à jour (Milestone 2 complete)
  - Roadmap actualisée avec checkboxes
  - Stack technique corrigée (Streamlit au lieu de Gradio)
  - Instructions pour utiliser templates

#### Tests
- `tests/test_persona_parser.py` (15 tests)
  - Parse success/failure
  - Section parsing
  - Lorebook parsing (multiple, empty, invalid)
  - Save file
  - Round-trip
  - Minimal persona
  - Mood detection parsing

- `tests/test_context_builder.py` (11 tests)
  - Build messages basic
  - With history
  - Scenario only first turn
  - No system prompt
  - Max history truncation
  - Token estimation
  - Truncate history (keeps system, removes oldest)
  - Lore placeholder
  - Whitespace stripping

#### Documentation
- 24 émotions sauvegardées dans `docs/MOODS_REFERENCE.md`
- Templates richement documentés avec exemples

---

## [0.1.0-dev] - 2026-02-12

### ✨ Planning & Architecture

#### Added
- **Documentation complète** du projet
  - `ARCHITECTURE_DECISIONS.md` - Toutes les décisions techniques avec rationale
  - `docs/IMPLEMENTATION_PLAN.md` - Plan détaillé par milestones (8-10 jours)
  - `docs/MOODS_FEATURE_SPEC.md` - Spécification feature humeurs dynamiques (V2)
  - `docs/MOODS_REFERENCE.md` - 24 émotions pour avatars dynamiques
  - `SESSION_2026-02-12_PLANNING.md` - Notes de session planning

- **Stack technique décidée**
  - UI : Streamlit 1.30+ (au lieu de Gradio)
  - Personas : Format Markdown structuré (frontmatter YAML + sections)
  - Stockage : Architecture hybride (.md + SQLite)
  - Lorebook : Matching keywords (simple et efficace)
  - Streaming : Inclus dans MVP v1.0

- **Philosophie projet définie**
  - Souplesse (architecture modulaire)
  - Simplicité (pas d'over-engineering)
  - Excellente UX (progressive disclosure)
  - Ressources minimales (léger, offline)
  - Maximum pour RP (features immersion)

#### Planned
- **MVP v1.0** (5 milestones, 8-10 jours)
  1. Foundation : Ollama + chat basique ✅
  2. Personas : Markdown parsing + injection
  3. Persistence : SQLite conversations
  4. Lorebook : Keywords + injection
  5. Streaming + Polish : UI finale

- **V2 Features** (Post-MVP)
  - Humeurs dynamiques (24 émotions)
  - Avatars émotionnels changeants
  - Système mémoire avancé
  - Scénarios et Author's note

---

## [0.0.1] - 2026-02-12

### 🎉 Initial Setup

#### Added
- **Structure projet**
  - `src/` avec modules core, persona, conversation, lorebook, ui, utils
  - `data/` pour personas et DB
  - `tests/` pour pytest
  - `docs/` pour documentation

- **Dependencies**
  - `requirements.txt` : streamlit, requests, python-frontmatter, pyyaml, python-dateutil
  - `requirements-dev.txt` : pytest, pytest-mock, pytest-cov, black, ruff

- **Core modules**
  - `src/config.py` : Configuration centralisée
  - `src/core/exceptions.py` : Exceptions custom
  - `src/core/ollama_client.py` : Client HTTP Ollama complet
    - test_connection()
    - list_models()
    - chat() avec streaming
    - Gestion erreurs complète

- **UI Streamlit**
  - `src/main.py` : Application basique
    - Connexion Ollama
    - Sélection modèle
    - Chat simple (non-streaming pour Milestone 1)
    - Gestion erreurs user-friendly

- **Tests**
  - `tests/conftest.py` : Fixtures pytest
  - `tests/test_ollama_client.py` : 12 tests unitaires
    - Test connexion (succès/échec)
    - Test list models (succès/erreurs)
    - Test chat (streaming/non-streaming)
    - Test gestion erreurs

- **Documentation**
  - `.gitignore` : Exclusions Python, Streamlit, data
  - `README.md` : Guide installation et statut projet
  - `CHANGELOG.md` : Ce fichier

---

## Types de Changements

- `Added` : Nouvelles fonctionnalités
- `Changed` : Modifications de fonctionnalités existantes
- `Deprecated` : Fonctionnalités bientôt supprimées
- `Removed` : Fonctionnalités supprimées
- `Fixed` : Corrections de bugs
- `Security` : Corrections de vulnérabilités

---

*Format: [version] - YYYY-MM-DD*

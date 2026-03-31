# 🚀 QuickStart - PersonaDock v1.3.1

Guide de démarrage rapide.

---

## 📋 Prérequis

1. **Python 3.11+**
   ```bash
   python --version  # Doit afficher 3.11 ou supérieur
   ```

2. **Ollama installé et lancé**
   - Télécharger : https://ollama.ai
   - Lancer le serveur :
     ```bash
     ollama serve
     ```
   - Dans un autre terminal, télécharger un modèle :
     ```bash
     ollama pull llama2:7b
     # ou
     ollama pull mistral:7b
     ```

---

## ⚡ Installation

### Automatique (recommandé)
```bash
cd PersonaDock

install.bat          # Windows CMD
.\install.ps1        # Windows PowerShell
bash install.sh      # Linux/Mac
```

Le script crée le venv et installe toutes les dépendances automatiquement.

### Manuelle
```bash
cd PersonaDock
python3 -m venv venv

# Activer le venv
source venv/bin/activate       # Linux/Mac
venv\Scripts\activate          # Windows CMD
.\venv\Scripts\Activate.ps1    # Windows PowerShell

# Installer les dépendances
pip install -r requirements.txt
```

---

## 🎮 Lancer l'Application

### Via les scripts de démarrage (recommandé)
```bash
start.bat            # Windows CMD
.\start.ps1          # Windows PowerShell
bash start.sh        # Linux/Mac
```

### Manuellement (venv activé)
```bash
streamlit run src/main.py
```

L'application s'ouvre automatiquement dans votre navigateur à `http://localhost:8501`

---

## 📱 Utilisation

### 1. Connecter à Ollama
Dans le **sidebar** : cliquer sur **"Test Connection"** → ✅ Connected

### 2. Sélectionner un modèle
Cliquer **"🔄 Refresh Models"** → choisir dans le dropdown

### 3. Choisir un persona
Cliquer **"🔄 Refresh Personas"** → 7 personas inclus :
- 🎭 **Éléna Morel** — Journaliste d'investigation, 28 ans
- 🎭 **Victor Beaumont** — Ancien commissaire, 72 ans
- 🎭 **Zoé Chen** — Étudiante/streameuse, 19 ans
- 🎭 **Marcus Wade** — Chef cuisinier, 34 ans
- 🤖 **NEXUS-7** — IA avec conscience émergente
- 🎭 **Lukas Weber** — Étudiant en économie, Munich, 23 ans
- 🎭 **Camille Moreau** — Brand Manager, Paris, 29 ans

### 4. Créer une conversation
Cliquer **"➕ New Conversation"** → commencer à chatter !

### 5. Fonctionnalités clés

| Feature | Comment |
|---------|---------|
| **Archiver** | Bouton 📦 à côté de chaque conversation |
| **Rechercher** | Champ 🔍 dans le sidebar |
| **Arrêter la génération** | Cliquer n'importe où pendant le streaming |
| **Reset contexte** | Bouton 🔄 dans Active Configuration |
| **Éditer un persona** | Tab "🎨 Persona Editor" |
| **Importer un persona** | File uploader JSON/YAML dans l'éditeur |
| **Exporter un persona** | Bouton 📤 dans l'éditeur |
| **Ajouter des émotions** | Tab "🖼️ Images" dans l'éditeur |
| **Batch upload émotions** | Tab "🖼️ Images" → section "📦 Batch Upload" (nommer fichiers avec l'émotion) |
| **Mode Conversation** | ⚙️ Settings → toggle "💬 Mode Conversation" |
| **Position avatars** | ⚙️ Settings → Position des avatars (gauche/droite/quinconce) |
| **Voir les logs** | Sidebar → 🐛 Debug → "📋 Voir les logs" |
| **Supprimer une archive** | Cocher "📦 Voir les archives" → bouton 🗑️ |

---

## 🧪 Tester (Optionnel)

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

---

## 🐛 Problèmes Courants

### "Virtual environment not found"
```bash
bash install.sh    # Crée le venv + installe tout
```

### "Cannot reach Ollama"
```bash
ollama serve       # Lancer Ollama dans un terminal
```

### "No models found"
```bash
ollama pull llama2:7b
```

### "Module not found"
```bash
source venv/bin/activate     # Vérifier que le venv est activé
pip install -r requirements.txt
```

### Changer l'URL Ollama (accès réseau local)
```bash
cp .env.example .env
# Éditer .env :
# OLLAMA_ENDPOINT=http://192.168.1.x:11434
```

### Activer les logs détaillés (debug)
```bash
cp .env.example .env
# Éditer .env :
# LOG_LEVEL=DEBUG
```
Les logs sont dans `logs/personadock.log`, accessibles aussi via **🐛 Debug** dans la sidebar.

---

## 📚 Documentation

- [CHANGELOG](CHANGELOG.md) — Historique complet des versions
- [.env.example](.env.example) — Toutes les variables de configuration

---

**PersonaDock v1.3.1** 🎭

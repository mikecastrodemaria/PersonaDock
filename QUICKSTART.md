# 🚀 QuickStart - PersonaDock

Guide de démarrage rapide pour lancer PersonaDock Milestone 1.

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
./install.sh         # Linux/Mac / Git Bash
```

Le script crée le venv et installe toutes les dépendances automatiquement.

### Manuelle
```bash
cd PersonaDock
python -m venv venv

# Windows (CMD)
venv\Scripts\activate
# Windows (PowerShell)
.\venv\Scripts\Activate.ps1
# Linux/Mac / Git Bash
source venv/bin/activate

pip install -r requirements.txt
```

---

## 🎮 Lancer l'Application

### Via les scripts de démarrage (recommandé)

Les scripts activent automatiquement le venv et vérifient les prérequis :

```bash
# Windows CMD
start.bat

# Windows PowerShell
.\start.ps1

# Linux/Mac / Git Bash
./start.sh
```

### Manuellement (venv activé)
```bash
streamlit run src/main.py
```

L'application s'ouvre automatiquement dans votre navigateur à :
```
http://localhost:8501
```

---

## 🧪 Tester (Optionnel)

```bash
# Installer dépendances dev
pip install -r requirements-dev.txt

# Lancer tests
pytest tests/ -v

# Avec coverage
pytest tests/ --cov=src
```

---

## 📱 Utilisation - Milestone 1

### 1. Connecter à Ollama

Dans la **sidebar** (panneau gauche) :
1. Cliquer sur **"Test Ollama Connection"**
2. Si ✅ "Ollama connected" apparaît, c'est bon !
3. Si ❌ erreur : vérifier qu'Ollama tourne (`ollama serve`)

### 2. Sélectionner un modèle

1. Cliquer sur **"Refresh Models"**
2. Choisir un modèle dans le dropdown (ex: llama2:7b)
3. Voir les infos du modèle (taille, date)

### 3. Chatter !

1. Taper un message dans le champ en bas
2. Appuyer sur Entrée ou cliquer le bouton
3. Le modèle répond (⏳ spinner pendant génération)

### 4. Fonctionnalités disponibles

✅ **Milestone 1** (actuel) :
- Connexion Ollama testée
- Liste des modèles disponibles
- Chat basique avec historique
- Sélection modèle dynamique
- Gestion erreurs claire
- Bouton "Clear Chat"

⏳ **À venir** (Milestone 2+) :
- Personas personnalisés (Markdown)
- Conversations multiples sauvegardées
- Lorebook avec injection automatique
- Streaming token-par-token
- Humeurs dynamiques (V2)

---

## 🐛 Problèmes Courants

### Erreur : "Cannot reach Ollama"

**Solution** :
```bash
# Vérifier si Ollama tourne
ollama list

# Si erreur, lancer Ollama
ollama serve

# Dans un autre terminal, tester
curl http://localhost:11434/api/tags
```

### Erreur : "No models found"

**Solution** :
```bash
# Télécharger un modèle
ollama pull llama2:7b

# Vérifier
ollama list
```

### Erreur : "Module not found"

**Solution** :
```bash
# Vérifier que le venv est activé (le prompt doit afficher "(venv)")
# Windows CMD
venv\Scripts\activate
# Linux/Mac
source venv/bin/activate

# Réinstaller dépendances
pip install -r requirements.txt

# Vérifier installation
pip list | grep streamlit
```

### L'app ne s'ouvre pas dans le navigateur

**Solution** :
```bash
# Ouvrir manuellement
http://localhost:8501

# Ou spécifier le port
streamlit run src/main.py --server.port 8502
```

---

## 📚 Prochaines Étapes

Une fois Milestone 1 validé, on passe à **Milestone 2: Personas** :
- Format Markdown pour personas
- Parser + validation
- Injection system prompt
- Templates (roleplay, assistant, etc.)

Voir [Plan d'Implémentation](docs/IMPLEMENTATION_PLAN.md) pour détails.

---

## 💬 Besoin d'Aide ?

- Consulter la [Documentation complète](docs/)
- Lire les [Décisions d'Architecture](ARCHITECTURE_DECISIONS.md)
- Vérifier le [CHANGELOG](CHANGELOG.md)

---

**Milestone 1 Complète !** 🎉

Prochaine étape : Milestone 2 (Personas)

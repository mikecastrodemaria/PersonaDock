# Session de Planning - 2026-02-12

## 🎯 Objectif de la Session

Reprendre le projet PersonaDock, affiner le cahier des charges, et créer un plan d'implémentation détaillé.

---

## 📋 Décisions Prises

### 1. Stack Technique Finale

| Composant | Choix | Raison |
|-----------|-------|--------|
| **UI Framework** | **Streamlit** | Chat natif, layout facile (2/3 1/3), session state clair |
| **Personas** | **Markdown structuré** (Option C) | Éditable, portable, versionnable, validation stricte |
| **Stockage** | **Hybride** (.md + SQLite) | Personas en .md (source of truth), conversations en DB |
| **Lorebook** | **Keywords simple** | Rapide, prévisible, suffisant (regex en V2) |
| **Streaming** | **Inclus MVP v1.0** | Impact UX énorme, effort faible avec Streamlit |

### 2. Format Personas

**Markdown avec frontmatter YAML + sections structurées :**

```markdown
---
id: persona_001
name: Character Name
type: roleplay
temperature: 0.9
avatar:
  default: avatar.png
  moods: {}  # Vide au MVP, rempli en V2
version: 1.0
---

# Identity
[Description Markdown]

# System Prompt
[Prompt text]

# Lorebook
## Entry: Title
**Keywords:** keyword1, keyword2
**Priority:** 5
**Content:**
[Entry content]

# Author's Note
[Optional instruction]

# Scenario
[Optional opening]
```

### 3. Architecture Hybride

```
data/
├── personas/
│   ├── character_name.md          # SOURCE OF TRUTH
│   └── templates/
│       ├── blank.md
│       ├── roleplay_character.md
│       └── helpful_assistant.md
├── personadock.db                  # Conversations + messages
└── exports/                        # Backups manuels
```

**Logique :**
- Personas = fichiers .md (éditables hors app)
- DB = cache personas + conversations/messages (performance)
- Export/Import = copie fichiers .md

### 4. Développement par Milestones

**Ordre validé :**

1. **Foundation** (1-2j) : Ollama client + chat basique
2. **Personas** (2-3j) : Parser Markdown + injection system prompt
3. **Persistance** (2j) : SQLite conversations + messages
4. **Lorebook** (2j) : Matching keywords + injection + debug view
5. **Streaming + Polish** (1-2j) : Streaming Ollama + gestion erreurs + UI

**Total estimé : 8-10 jours**

---

## 💡 Feature Innovante : Humeurs Dynamiques (V2)

### Concept

**Avatars émotionnels qui changent automatiquement selon le ton détecté dans les réponses du LLM.**

**Exemple :**
```
User: "Tu sembles contrariée..."

[Avatar passe de "neutral" à "sad"]

Persona: *Je détourne le regard* "C'est rien..."
```

### Implémentation

- **Détection :** Keyword-based (simple, rapide, offline)
- **8 humeurs :** neutral, happy, sad, angry, surprised, thoughtful, flirtatious, intimidating
- **Intégration :** Pendant le streaming, check humeur tous les N tokens
- **Format :** Champ `avatar.moods` dans Markdown persona (vide au MVP, rempli en V2)

### Pourquoi Post-MVP

- Nécessite artwork (8 images par persona)
- Complexité ajoutée (détection, transitions)
- Feature "wow" mais non critique
- **Mais : architecture préparée dès le MVP**

**Voir détails complets :** `docs/MOODS_FEATURE_SPEC.md`

---

## 📚 Documentation Créée

### Fichiers Principaux

1. **`ARCHITECTURE_DECISIONS.md`** (FR)
   - Toutes les décisions techniques avec rationale
   - Philosophie du projet (souplesse, simplicité, UX, RP)
   - Stack détaillée, format personas, lorebook, streaming
   - Feature humeurs expliquée
   - Architecture modulaire + extensibilité

2. **`docs/IMPLEMENTATION_PLAN.md`** (FR/EN)
   - Plan détaillé milestone par milestone
   - Code examples complets pour chaque module
   - Tests à chaque étape
   - Checklist finale MVP v1.0
   - Structure projet complète
   - Timeline 8-10 jours

3. **`docs/MOODS_FEATURE_SPEC.md`** (EN)
   - Spécification complète feature humeurs
   - Architecture technique (detector, avatar manager)
   - Intégration streaming
   - Requirements artwork (8 expressions)
   - Checklist implémentation
   - Tests + success metrics

4. **`MEMORY.md`** (Auto-memory)
   - Résumé décisions pour sessions futures
   - Patterns & conventions
   - Pitfalls à éviter
   - Quick reference commands

### Documentation Utilisateur Prévue

**Structure wiki bilingue :**
```
docs/
├── fr/
│   ├── README.md
│   ├── installation.md
│   ├── quick-start.md
│   ├── guide-personas.md
│   ├── guide-lorebook.md
│   ├── format-markdown.md
│   └── faq.md
├── en/
│   └── [same structure]
└── dev/
    ├── ARCHITECTURE.md
    ├── API.md
    └── CONTRIBUTING.md
```

---

## 🎯 Philosophie Confirmée

### Principes Directeurs

1. **Souplesse** : Architecture modulaire, extensions futures faciles
2. **Simplicité** : Code clair, pas d'over-engineering
3. **Excellente UX** : Interface intuitive, progressive disclosure
4. **Ressources minimales** : Léger, offline, performant
5. **Maximum pour Roleplay** : Features pensées pour immersion

### Stratégie Technique

- **Simple > Complexe**
- **Modulaire > Monolithique**
- **Testable > "Ça marche sur ma machine"**
- **Documenté > "C'est évident"**
- **UX RP > Features inutiles**

---

## 🚀 Prochaines Étapes

### Immédiat

1. **Valider** : User approuve les décisions et le plan
2. **Setup** : Créer structure projet + requirements.txt
3. **Milestone 1** : Commencer Foundation (Ollama client)

### Milestone 1 - Foundation (1-2 jours)

**Objectif :** Connexion Ollama + chat basique fonctionnel

**Tâches :**
- [ ] Créer structure dossiers
- [ ] Setup Git + .gitignore
- [ ] Créer requirements.txt
- [ ] Implémenter `OllamaClient` (connexion, liste modèles, chat)
- [ ] Interface Streamlit basique
- [ ] Tests unitaires client Ollama
- [ ] Validation : chat bout-en-bout fonctionne

**Voir détails :** `docs/IMPLEMENTATION_PLAN.md` > Milestone 1

---

## 📊 État du Projet

### Statut Actuel

- ✅ Cahier des charges analysé et affiné
- ✅ Stack technique décidée
- ✅ Architecture définie
- ✅ Format personas spécifié
- ✅ Plan d'implémentation créé (détaillé)
- ✅ Documentation projet complète
- ✅ Feature humeurs spécifiée (V2)
- ⏳ **Prêt à commencer le développement**

### Fichiers du Projet

```
PersonaDock/
├── CAHIER_DES_CHARGES.md          ✅ Existant
├── ANALYSE_ET_AMELIORATIONS.md    ✅ Existant
├── README.md                       ✅ Existant (à étoffer)
├── ARCHITECTURE_DECISIONS.md      ✅ Créé cette session
├── SESSION_2026-02-12_PLANNING.md ✅ Ce fichier
├── requirements.txt               ✅ Existant (basique)
├── requirements-dev.txt           ✅ Existant
├── docs/
│   ├── IMPLEMENTATION_PLAN.md     ✅ Créé cette session
│   ├── MOODS_FEATURE_SPEC.md      ✅ Créé cette session
│   ├── fr/                        ⏳ À créer lors dev
│   └── en/                        ⏳ À créer lors dev
├── src/                           ⏳ À créer (Milestone 1)
├── data/                          ⏳ À créer (Milestone 1)
└── tests/                         ⏳ À créer (Milestone 1)
```

---

## 💬 Extraits de Discussion Importants

### Sur le Markdown pour Personas

> **User :** "Pourquoi pas des templates markdown pour le persona avec une syntaxe structurée ?"
>
> **Claude :** "Excellente idée ! Format markdown avec frontmatter YAML + sections Markdown. Avantages : éditable humainement, versionnable Git, portable, pas de lock-in, communauté friendly (Obsidian, etc.)"

### Sur les Humeurs

> **User :** "Pense à ajouter sur le profil du caractère de chat la notion d'image de profil, voir une autre idée un ensemble d'images qui peuvent changer selon l'humeur des réponses. Donc il faut intégrer la notion de gestion des humeurs de discussion avec Ollama et le modèle sélectionné. T'en penses quoi ?"
>
> **Claude :** "EXCELLENT, mais Milestone 6 (Post-MVP). Pourquoi c'est génial : immersion totale, différenciation unique, technique faisable. Détection d'humeur = analyse texte simple. Mais post-MVP car nécessite artwork (5-8 expressions) et complexité ajoutée. Architecture préparée dès le début."

### Sur Streamlit vs Gradio

> **Claude :** "Streamlit 100%. Chat natif, layout 2/3 1/3 en 2 lignes, session state clair. Gradio tu vas galérer avec CSS custom et c'est fragile. Streamlit les yeux fermés pour ce projet."

### Sur le Streaming

> **Claude :** "Inclure streaming dès MVP v1.0. Impact UX énorme (vivant vs figé), simple avec Streamlit + Ollama, effort/bénéfice excellent. On peut le faire en dernier dans le MVP mais ne pas le skipper."

---

## 🎓 Leçons Apprises

### Bonnes Décisions

1. **Markdown pour personas** : Flexibilité + portabilité parfaites
2. **Architecture hybride** : Meilleur des deux mondes (.md + DB)
3. **Streaming dans MVP** : Critique pour UX, pas cher à implémenter
4. **Keyword matching** : Simple suffit, pas besoin de sémantique
5. **Milestones testables** : Évite big-bang, permet validation continue

### Pièges Évités

1. ❌ Gradio (mauvais choix pour layout complexe)
2. ❌ Sémantique lorebook (overkill MVP)
3. ❌ ORM SQLite (unnecessary complexity)
4. ❌ Humeurs dans MVP (bon concept, mauvais timing)
5. ❌ Big-bang development (recette du désastre)

---

## 📞 Contact Points pour Reprise

### Questions à Poser au Redémarrage

1. "Où en sommes-nous dans les milestones ?"
2. "Quel est le dernier fichier modifié ?"
3. "Les tests passent-ils ?"
4. "Y a-t-il des blocages techniques ?"

### Fichiers Clés à Lire

**Avant chaque session :**
1. Ce fichier (`SESSION_2026-02-12_PLANNING.md`)
2. `MEMORY.md` (contexte projet)
3. Section milestone courante dans `docs/IMPLEMENTATION_PLAN.md`

**En cas de doute sur décision :**
- `ARCHITECTURE_DECISIONS.md` (rationale complet)

---

## ✅ Validation Finale User

**Décisions à confirmer avant de commencer Milestone 1 :**

- ✅ Streamlit pour UI
- ✅ Markdown structuré pour personas
- ✅ Architecture hybride (.md + SQLite)
- ✅ Streaming dans MVP v1.0
- ✅ Keywords simple pour lorebook
- ✅ Humeurs en V2 (architecture préparée)
- ✅ Documentation bilingue FR/EN
- ✅ Développement par milestones

**User a validé :** "ok d'accord avec tes reco"

---

## 🚀 Ready to Start

**Projet :** PersonaDock
**Phase :** Planning → Development
**Prochaine action :** Milestone 1 - Foundation
**Durée estimée totale MVP :** 8-10 jours
**Date de début :** À déterminer avec user

**🎉 Tout est prêt pour commencer le développement !**

---

*Session Planning terminée - 2026-02-12*
*Durée session : ~2h*
*Documents créés : 4 fichiers majeurs + mémoire auto*

# Feature Specification: Dynamic Moods & Emotional Avatars

> **Status:** Planned for V2 (Post-MVP)
> **Priority:** High (Unique differentiator)
> **Complexity:** Medium
> **Estimated Dev Time:** 3-4 days

---

## 🎯 Concept

Automatically detect the emotional tone of the LLM's responses and dynamically change the persona's avatar to match the detected mood, creating a more immersive and visually expressive roleplay experience.

**Example Flow:**
```
User: "You seem upset. What's wrong?"

[Avatar changes from "neutral" to "sad"]

Aria: *I turn away, arms crossed tightly* "It's nothing...
just ghosts from the past haunting me again."

[Avatar remains "sad/troubled"]
```

---

## 💡 Why This is Brilliant

### User Experience
- **Immersion++**: The character feels "alive" and reactive
- **Visual feedback**: Emotions are shown, not just described
- **Accessibility**: Visual cues help understand tone even without reading carefully

### Differentiation
- **Unique**: No existing RP app does this (SillyTavern, Backyard = static avatars)
- **Low-hanging fruit**: Simple implementation, high perceived value
- **Extensible**: Can evolve to animations, complex expressions

### RP Enhancement
- Reinforces the character's emotional state
- Helps users gauge appropriate responses
- Makes the persona feel more consistent and believable

---

## 📐 Technical Architecture

### 1. Persona Format Extension

**Markdown frontmatter extension:**
```yaml
---
id: aria_001
name: Aria Shadowmeld
avatar:
  default: avatars/aria_neutral.png
  moods:
    happy: avatars/aria_happy.png
    sad: avatars/aria_sad.png
    angry: avatars/aria_angry.png
    surprised: avatars/aria_surprised.png
    thoughtful: avatars/aria_thoughtful.png
    flirtatious: avatars/aria_flirt.png
    intimidating: avatars/aria_intimidating.png
    scared: avatars/aria_scared.png
mood_detection:
  enabled: true
  sensitivity: 0.7          # Threshold to change avatar (0.0-1.0)
  update_frequency: 50      # Check every N tokens during streaming
---
```

**Backward compatibility:** If `moods` is empty or `enabled: false`, fallback to `default` avatar (MVP behavior).

---

### 2. Mood Detection Module

**File:** `src/mood/detector.py`

#### Approach 1: Keyword-Based (MVP V2)

Simple, fast, 100% offline, predictable.

```python
# src/mood/detector.py

from typing import Dict, List
from dataclasses import dataclass

@dataclass
class MoodPattern:
    mood: str
    keywords: List[str]
    weight: float = 1.0

class MoodDetector:
    """Détecte l'humeur dominante dans un texte"""

    MOOD_PATTERNS = [
        # Happy
        MoodPattern("happy", [
            "sourit", "rit", "joyeux", "heureux", "grin", "joyfully",
            "laughs", "smiles", "cheerful", "delighted"
        ]),

        # Sad
        MoodPattern("sad", [
            "soupire", "triste", "mélancolique", "tears", "sadly",
            "sighs", "downcast", "sorrowful", "crying"
        ]),

        # Angry
        MoodPattern("angry", [
            "grogne", "colère", "furieux", "mâchoire serrée", "enraged",
            "growls", "glares", "furious", "clenches", "snaps"
        ]),

        # Surprised
        MoodPattern("surprised", [
            "yeux écarquillés", "surpris", "choqué", "gasps", "stunned",
            "eyes widen", "shocked", "startled", "jaw drops"
        ]),

        # Thoughtful
        MoodPattern("thoughtful", [
            "réfléchit", "pensif", "songe", "ponders", "contemplates",
            "considers", "muses", "thinks carefully"
        ]),

        # Flirtatious
        MoodPattern("flirtatious", [
            "clin d'œil", "sourire espiègle", "winks", "playfully",
            "teases", "smirks", "sultry", "seductive"
        ]),

        # Intimidating
        MoodPattern("intimidating", [
            "menace", "regarde fixement", "looms", "towers", "glowers",
            "coldly", "threatens", "icy stare"
        ]),

        # Scared
        MoodPattern("scared", [
            "recule", "effrayé", "peur", "trembles", "frightened",
            "backs away", "fearful", "panicked", "terrified"
        ])
    ]

    @classmethod
    def detect(cls, text: str, previous_mood: str = "neutral") -> str:
        """
        Détecte l'humeur dominante dans un texte

        Args:
            text: Le texte à analyser
            previous_mood: L'humeur précédente (pour éviter spamming)

        Returns:
            Mood name ("neutral", "happy", "sad", etc.)
        """
        if not text:
            return previous_mood

        text_lower = text.lower()
        mood_scores: Dict[str, float] = {}

        # Scoring
        for pattern in cls.MOOD_PATTERNS:
            score = 0
            for keyword in pattern.keywords:
                if keyword in text_lower:
                    score += pattern.weight

            if score > 0:
                mood_scores[pattern.mood] = score

        # Pas de match → conserver humeur précédente
        if not mood_scores:
            return previous_mood

        # Humeur dominante
        detected_mood = max(mood_scores, key=mood_scores.get)

        return detected_mood

    @classmethod
    def should_update_avatar(
        cls,
        new_mood: str,
        current_mood: str,
        sensitivity: float = 0.7
    ) -> bool:
        """
        Détermine si l'avatar doit changer

        Args:
            new_mood: Nouvelle humeur détectée
            current_mood: Humeur actuelle affichée
            sensitivity: Seuil de changement (0.0-1.0)
                        1.0 = change toujours, 0.0 = jamais

        Returns:
            True si l'avatar doit changer
        """
        # Toujours changer si très différent
        if new_mood != current_mood:
            # TODO: Implémenter logique de stabilité
            # Pour MVP : changer immédiatement si différent
            return sensitivity > 0.5

        return False
```

#### Approach 2: LLM-Based (V3+, Optional)

Use a tiny local LLM (Phi-2, TinyLlama) to classify emotion. More accurate but adds latency.

```python
# Future enhancement
class LLMMoodDetector:
    def __init__(self, model_path: str):
        # Load tiny classifier model
        pass

    def detect(self, text: str) -> str:
        # Prompt: "Classify the emotion in this text: [text]"
        # Return: emotion label
        pass
```

**Decision:** Start with keyword-based (V2), consider LLM later if needed.

---

### 3. Avatar Manager

**File:** `src/mood/avatar_manager.py`

```python
# src/mood/avatar_manager.py

from pathlib import Path
from typing import Optional
from ..persona.models import Persona

class AvatarManager:
    """Gère la sélection d'avatar selon l'humeur"""

    @staticmethod
    def get_avatar_for_mood(
        persona: Persona,
        mood: str
    ) -> Optional[Path]:
        """
        Retourne le chemin de l'avatar correspondant à l'humeur

        Args:
            persona: Le persona
            mood: L'humeur ("happy", "sad", "neutral", etc.)

        Returns:
            Path de l'image ou None si non trouvée
        """
        # Check si mood detection activée
        if not persona.mood_detection.get("enabled", False):
            return persona.avatar.get("default")

        # Récupérer avatar pour humeur
        moods = persona.avatar.get("moods", {})
        mood_avatar = moods.get(mood)

        if mood_avatar and Path(mood_avatar).exists():
            return Path(mood_avatar)

        # Fallback sur default
        return persona.avatar.get("default")

    @staticmethod
    def get_available_moods(persona: Persona) -> list[str]:
        """Liste les humeurs disponibles pour un persona"""
        return list(persona.avatar.get("moods", {}).keys())
```

---

### 4. Integration with Streaming

**File:** `src/ui/chat.py` (modification)

```python
# Dans le streaming handler

from mood.detector import MoodDetector
from mood.avatar_manager import AvatarManager

# Init
current_mood = "neutral"
full_response = ""

# Avatar placeholder dans sidebar
avatar_placeholder = st.sidebar.empty()
avatar_placeholder.image(
    AvatarManager.get_avatar_for_mood(persona, current_mood)
)

# Streaming avec détection humeur
for token in response_stream:
    full_response += token

    # Check humeur tous les N tokens
    if len(full_response) % persona.mood_detection["update_frequency"] == 0:
        new_mood = MoodDetector.detect(full_response, current_mood)

        # Update avatar si humeur change
        if MoodDetector.should_update_avatar(
            new_mood,
            current_mood,
            persona.mood_detection["sensitivity"]
        ):
            current_mood = new_mood
            avatar_path = AvatarManager.get_avatar_for_mood(persona, current_mood)

            if avatar_path:
                avatar_placeholder.image(avatar_path)

    # Afficher texte
    message_placeholder.markdown(full_response + "▌")

# Final
message_placeholder.markdown(full_response)

# Sauvegarder humeur dans metadata
metadata = {
    "mood": current_mood,
    "mood_changes": [...]  # Optionnel : tracer les changements
}
```

---

## 🎨 Artwork Requirements

### Mood Set Standard

**📋 Official List: 24 Emotions**

See complete reference with keywords and implementation notes:
**[MOODS_REFERENCE.md](MOODS_REFERENCE.md)**

**Core Set (Priority 1) - 8 emotions:**
1. **Neutre** - Default state
2. **Calme** - Serene, composed
3. **Amical** - Friendly, open
4. **Curieux** - Curious, intrigued
5. **Triste** - Sad, downcast
6. **En colère** - Angry, furious
7. **Anxieux** - Anxious, worried
8. **Déterminé** - Determined, resolute

**Extended Set (Priority 2) - 16 emotions:**
Add to core: Enthousiaste, Chaleureux, Taquin, Distant, Irrité, Mélancolique, Concentré, Protecteur

**Full Set (Priority 3) - 24 emotions:**
Complete coverage including: Fatigué, Formel, Assertif, Conciliant, Méfiant, Analytique, Créatif, Mystérieux

**Note:** Personas can use any subset (minimum 1 = default avatar only)

### File Organization

```
data/
├── avatars/
│   ├── aria_shadowmeld/
│   │   ├── neutral.png
│   │   ├── happy.png
│   │   ├── sad.png
│   │   ├── angry.png
│   │   ├── surprised.png
│   │   ├── thoughtful.png
│   │   ├── flirtatious.png
│   │   └── intimidating.png
│   │
│   └── example_assistant/
│       └── neutral.png  # Persona avec 1 seul avatar
```

### Image Specs

- **Format:** PNG with transparency
- **Size:** 512x512px recommended (will be scaled in UI)
- **Style consistency:** All moods for a persona should match art style
- **Background:** Transparent or consistent across moods

### Providing Avatars

**Option 1: User provides**
- Users create/commission art for their personas
- Guide with templates and examples

**Option 2: Default set**
- Ship with 2-3 pre-made persona examples with full mood sets
- Community can share mood sets

**Option 3: AI-generated (V3+)**
- Integrate with local Stable Diffusion
- Generate mood variations from base image
- Requires setup complexity

**MVP V2 decision:** Option 1 + Option 2 (examples provided, users create their own)

---

## 🔧 Implementation Checklist

### Phase 1: Core (V2)
- [ ] Extend Persona format with `avatar.moods` and `mood_detection`
- [ ] Implement `MoodDetector` (keyword-based)
- [ ] Implement `AvatarManager`
- [ ] Integrate mood detection in streaming
- [ ] Update UI to display dynamic avatar
- [ ] Add toggle in persona settings (enable/disable feature)

### Phase 2: UX Polish
- [ ] Smooth transitions between avatars (fade effect)
- [ ] Mood indicator label (small badge "Thoughtful")
- [ ] Mood history timeline (show mood changes during conversation)
- [ ] Debug view: show detected mood + confidence

### Phase 3: Content
- [ ] Create 2 example personas with full mood sets
- [ ] Write guide: "Creating Mood Avatars"
- [ ] Provide PSD/Figma templates for artists
- [ ] Document keyword patterns (users can customize)

### Phase 4: Advanced (V3+, Optional)
- [ ] LLM-based mood detection (Phi-2 classifier)
- [ ] Animated avatars (GIF/APNG support)
- [ ] Composite moods ("happy but worried")
- [ ] User-trainable keyword patterns
- [ ] Community mood set repository

---

## 🧪 Testing Strategy

### Unit Tests
```python
# tests/test_mood_detector.py

def test_detect_happy():
    text = "She smiles brightly and laughs joyfully"
    mood = MoodDetector.detect(text)
    assert mood == "happy"

def test_detect_sad():
    text = "He sighs heavily, tears welling in his eyes"
    mood = MoodDetector.detect(text)
    assert mood == "sad"

def test_neutral_fallback():
    text = "The door opens."
    mood = MoodDetector.detect(text, previous_mood="thoughtful")
    assert mood == "thoughtful"  # No emotion → keep previous

def test_avatar_selection():
    persona = create_test_persona_with_moods()
    avatar = AvatarManager.get_avatar_for_mood(persona, "happy")
    assert avatar.name == "aria_happy.png"
```

### Integration Tests
- [ ] Test full conversation with mood changes
- [ ] Verify avatar updates in UI
- [ ] Test with persona without mood support (fallback)
- [ ] Test with missing mood avatar file (fallback to default)

### Manual Testing
- [ ] RP conversation with emotional variety
- [ ] Verify mood matches tone
- [ ] Check transition smoothness
- [ ] Test with different personas

---

## 📊 Success Metrics

### Quantitative
- **Adoption:** % of personas with mood avatars enabled
- **Usage:** Avg mood changes per conversation
- **Feedback:** User ratings for this feature

### Qualitative
- Users report increased immersion
- Community creates/shares mood sets
- Feature mentioned in reviews/feedback

---

## 🚧 Known Limitations & Future Work

### Limitations
- **Keyword-based detection:** Not 100% accurate
  - May miss subtle emotions
  - Language-dependent (English/French patterns)

- **Static images only:** No animations (for now)

- **Artwork required:** Users need to create/find 8 images per persona

### Future Enhancements
- **Micro-expressions:** Subtle variations within a mood
- **Body language:** Full-body avatars with pose changes
- **Voice tone:** Integrate with TTS (pitch/speed modulation)
- **Context awareness:** Mood influenced by conversation topic
- **Learning:** Persona "remembers" emotional reactions to recurring topics

---

## 💬 User Stories

**Story 1: The Immersion Seeker**
> "As a roleplayer, I want my character's avatar to reflect their emotions so that the conversation feels more alive and engaging."

**Story 2: The Visual Learner**
> "As a user who skims text, I want visual cues about the character's mood so I can quickly understand the emotional tone without reading every word."

**Story 3: The Content Creator**
> "As a persona creator, I want to provide multiple mood avatars so my character can fully express themselves and feel unique."

---

## 📚 Related Documentation

- [Persona Markdown Format](format-markdown.md)
- [Architecture Decisions](../ARCHITECTURE_DECISIONS.md)
- [Creating Personas Guide](fr/guide-personas.md)

---

*Feature Spec v1.0 - Dynamic Moods*
*Last Updated: 2026-02-12*
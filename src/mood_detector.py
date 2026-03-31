"""Mood detection from assistant response text.

Analyzes *italics* action text and dialogue cues to determine
the emotional state of a persona, mapped to the 24 available moods.
"""

import re
from typing import Optional, List


# Keyword mapping per mood (French + English for bilingual personas)
_MOOD_KEYWORDS: dict[str, list[str]] = {
    "enthousiaste": [
        "enthousiaste", "enthousiasme", "excité", "excitée", "vibrant", "rayonnant",
        "joy", "excited", "thrilled", "génial", "incroyable", "fantastique",
        "exalté", "exaltée", "jubile", "jubilant",
    ],
    "curieux": [
        "curieux", "curieuse", "curiosité", "fasciné", "fascinée", "fascination",
        "intrigué", "intriguée", "interroge", "explore", "enquête",
        "curious", "fascinated", "intrigued",
    ],
    "calme": [
        "calme", "serein", "sereine", "tranquille", "paisible", "apaisé",
        "posé", "posée", "détendu", "détendue", "relaxé",
        "calm", "serene", "peaceful", "relaxed",
    ],
    "triste": [
        "triste", "tristesse", "chagrin", "douleur", "larme", "pleure", "pleur",
        "désespoir", "mélancolie", "peine", "deuil", "souffle coupé",
        "sad", "sadness", "grief", "tears", "cry",
    ],
    "melancolique": [
        "mélancolique", "mélancolie", "nostalgie", "nostalgique", "souvenir",
        "passé", "regret", "regrette", "perdu dans", "pensif", "pensive",
        "melancholy", "nostalgic", "wistful",
    ],
    "en_colere": [
        "furieux", "furieuse", "colère", "rage", "rageur", "rageuse",
        "inacceptable", "indigné", "indignée", "révolté", "révoltée",
        "angry", "fury", "furious", "outraged", "rage",
    ],
    "irrite": [
        "irrité", "irritée", "irritation", "agacé", "agacée", "agacement",
        "exaspéré", "exaspérée", "exaspération", "énervé", "énervée",
        "annoyed", "irritated", "frustrated", "irritation",
    ],
    "anxieux": [
        "anxieux", "anxieuse", "anxiété", "inquiet", "inquiète", "inquiétude",
        "stress", "stressé", "stressée", "nerveux", "nerveuse", "nervosité",
        "crainte", "appréhension", "hésitation",
        "anxious", "worried", "nervous", "uneasy",
    ],
    "analytique": [
        "analyse", "analyser", "calculer", "calcul", "processus", "traitement",
        "données", "logique", "rationnel", "rationnelle", "évalue", "évaluation",
        "recalibr", "traite l'information", "traitement en cours",
        "analyze", "processing", "calculating", "logical",
    ],
    "concentre": [
        "concentré", "concentrée", "concentration", "focus", "focalisé", "focalisée",
        "attentif", "attentive", "précis", "précise", "minutieux", "minutieuse",
        "focused", "intent", "attentive",
    ],
    "determine": [
        "déterminé", "déterminée", "détermination", "résolu", "résolue",
        "décidé", "décidée", "ferme", "volonté", "tenace", "convaincu", "convaincue",
        "determined", "resolute", "firm",
    ],
    "chaleureux": [
        "chaleureux", "chaleureuse", "chaleur", "doux", "douce", "douceur",
        "affectueux", "affectueuse", "bienveillant", "bienveillante", "tendre",
        "warm", "gentle", "tender", "affectionate",
    ],
    "amical": [
        "amical", "amicale", "amitié", "souriant", "souriante", "accueillant",
        "accueillante", "ouvert", "ouverte", "sympathique",
        "friendly", "welcoming", "warm smile",
    ],
    "taquin": [
        "taquin", "taquine", "malicieux", "malicieuse", "espiègle", "malice",
        "ironie", "ironique", "clin d'œil", "sourire en coin", "moqueur", "moqueuse",
        "playful", "mischievous", "teasing",
    ],
    "mysterieux": [
        "mystérieux", "mystérieuse", "mystère", "énigme", "énigmatique",
        "secret", "secrète", "ombre", "voilé", "voilée", "cryptique",
        "mysterious", "enigmatic", "cryptic",
    ],
    "mefiant": [
        "méfiant", "méfiante", "méfiance", "suspect", "suspicion", "prudent",
        "prudente", "vigilant", "vigilante", "sur ses gardes", "alerte",
        "suspicious", "wary", "guarded",
    ],
    "fatigue": [
        "fatigué", "fatiguée", "fatigue", "épuisé", "épuisée", "épuisement",
        "las", "lasse", "lassitude", "exténué", "exténuée", "lourd",
        "tired", "exhausted", "weary",
    ],
    "distant": [
        "distant", "distante", "distance", "détaché", "détachée", "détachement",
        "froid", "froide", "réservé", "réservée", "fermé", "fermée",
        "cold", "detached", "aloof", "distant",
    ],
    "protecteur": [
        "protecteur", "protectrice", "protège", "protection", "garde", "défend",
        "veille sur", "shield", "surveille", "vigilant pour",
        "protective", "guarding", "shielding",
    ],
    "assertif": [
        "assertif", "assertive", "assurance", "sûr de lui", "sûre d'elle",
        "affirmé", "affirmée", "direct", "directe", "sans détour", "autoritaire",
        "assertive", "confident", "self-assured",
    ],
    "conciliant": [
        "conciliant", "conciliante", "compromis", "accord", "entente",
        "diplomate", "diplomatique", "apaise", "réconcilie", "pacificateur",
        "conciliatory", "diplomatic", "compromise",
    ],
    "creatif": [
        "créatif", "créative", "créativité", "imagination", "idée", "invente",
        "innov", "crée", "inspiration", "inspiré", "inspirée",
        "creative", "imaginative", "inspired",
    ],
    "formel": [
        "formel", "formelle", "officiel", "officielle", "protocole", "procédure",
        "cérémonieux", "cérémonieuse", "protocollaire", "rigide", "strict",
        "formal", "official", "ceremonious",
    ],
    "neutre": [
        "neutre", "neutral",
    ],
}


def detect_mood(response_text: str, available_moods: Optional[List[str]] = None) -> Optional[str]:
    """Detect the dominant mood from an assistant response.

    Extracts *italics* action text (weighted 2x) and scores all moods
    by keyword presence. Returns the highest scoring mood, or None
    if no clear mood is detected.

    Args:
        response_text: The assistant's full response text.
        available_moods: Optional list of moods that have images. If provided,
            only moods in this list are considered. If None, all moods are valid.

    Returns:
        Mood name string, or None if detection is inconclusive.
    """
    if not response_text or not response_text.strip():
        return None

    # Extract *italics* action text — most reliable emotional indicator
    action_chunks = re.findall(r'\*([^*]+)\*', response_text)
    action_text = " ".join(action_chunks).lower()

    # Full response text (lower) as secondary signal
    full_text = response_text.lower()

    scores: dict[str, int] = {}

    for mood, keywords in _MOOD_KEYWORDS.items():
        # Skip if mood has no image available
        if available_moods is not None and mood not in available_moods:
            continue

        score = 0
        for kw in keywords:
            kw_lower = kw.lower()
            # Action text counts double — it's the most reliable indicator
            if action_text:
                score += action_text.count(kw_lower) * 2
            score += full_text.count(kw_lower)

        if score > 0:
            scores[mood] = score

    if not scores:
        return None

    # Return highest scoring mood; require at least score 2 to avoid noise
    best_mood = max(scores, key=lambda m: scores[m])
    if scores[best_mood] < 2:
        return None

    return best_mood

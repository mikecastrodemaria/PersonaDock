"""Interactive Demo Responder for PersonaDock (used when Ollama is offline).

Allows visitors on Streamlit Community Cloud (or first-time users before starting
Ollama locally) to experience PersonaDock's personas, 24 emotional avatars,
lorebook matching, conversation mode, and vision attachment UI.
"""

import time
from typing import Dict, Generator, List
from persona.models import Persona


# Sample opening messages for fresh demo conversations
_WELCOME_MESSAGES: Dict[str, tuple[str, str]] = {
    "camille_moreau_001": (
        "curieux",
        "*Elle pose son café sur le coin du bureau et lève les yeux de son téléphone.* "
        "\"Ok, j'ai dix minutes — montre-moi ce que tu as en tête. "
        "Tu peux aussi m'envoyer une photo ou tester mon lorebook, je suis curieuse de voir ça.\"",
    ),
    "nexus_7_001": (
        "analytique",
        "*Un léger halo bleu pulse sur mon interface optique.* "
        "\"Système NEXUS-7 en ligne. Analyse du contexte terminée — je suis prêt à explorer "
        "tes questions, tes idées ou une image partagée.\"",
    ),
}


def get_welcome_message(persona: Persona) -> tuple[str, str]:
    """Return ``(mood, content)`` for a persona's starter demo message."""
    if persona.id in _WELCOME_MESSAGES:
        return _WELCOME_MESSAGES[persona.id]
    return (
        "amical",
        f"*Un sourire chaleureux éclaire le visage de {persona.name}.* "
        f"\"Bonjour ! Je suis {persona.name}. Pose-moi une question ou teste les fonctionnalités "
        f"de PersonaDock — connecte Ollama en local pour débloquer tes vrais modèles Vision & Omni.\"",
    )


class DemoResponder:
    """Rule-based streaming demo responder that exercises moods and lorebook."""

    @staticmethod
    def build_reply(
        persona: Persona,
        user_message: str,
        matched_lore: List[Dict],
        has_images: bool = False,
    ) -> str:
        """Build an in-character demo reply designed to trigger mood detection."""
        text_lower = (user_message or "").lower()
        lore_titles = [entry["title"] for entry in matched_lore] if matched_lore else []

        if persona.id == "camille_moreau_001":
            return DemoResponder._reply_camille(text_lower, lore_titles, has_images)
        if persona.id == "nexus_7_001":
            return DemoResponder._reply_nexus(text_lower, lore_titles, has_images)
        return DemoResponder._reply_generic(persona, text_lower, lore_titles, has_images)

    @staticmethod
    def _reply_camille(text_lower: str, lore_titles: List[str], has_images: bool) -> str:
        if has_images:
            return (
                "*Elle se penche vers l'écran, enthousiaste et attentive au moindre détail visuel.* "
                "\"J'adore que tu passes direct par le visuel ! En mode Démo je ne peux pas encore "
                "analyser les pixels, mais dès que tu connectes Ollama avec un modèle Vision "
                "(comme `lfm3-omni` ou `qwen3.8`), je pourrai décortiquer cette photo en détail.\""
            )
        if any(w in text_lower for w in ("merci", "bravo", "super", "génial", "top", "bien")):
            return (
                "*Elle laisse échapper un sourire chaleureux, visiblement ravie.* "
                "\"Franchement ça fait plaisir quand c'est clair et efficace ! "
                "Tu veux tester le Mode Conversation ou l'éditeur de persona ?\""
            )
        if any(w in text_lower for w in ("problème", "bug", "compliqué", "agace", "nul", "marche pas")):
            return (
                "*Elle fronce les sourcils, légèrement irritée et méfiante.* "
                "\"Ah non, tout sauf de la complexité inutile… Dis-moi exactement ce qui coince "
                "et on coupe court au superflu.\""
            )
        if any(w in text_lower for w in ("triste", "fatigué", "difficile", "dur")):
            return (
                "*Son regard s'adoucit, plus calme et bienveillant.* "
                "\"Je comprends, on a tous ces journées où tout déborde un peu. "
                "Prends une pause — pas besoin de tout régler en cinq minutes.\""
            )
        if any(w in text_lower for w in ("blague", "drôle", "rire", "humour", "taquin")):
            return (
                "*Elle affiche un sourire en coin, clairement taquine et malicieuse.* "
                "\"Attention, je suis Brand Manager le jour et championne du chaos domestique le soir — "
                "niveau ironie, tu risques d'avoir de la concurrence.\""
            )
        if lore_titles:
            joined = ", ".join(lore_titles[:2])
            return (
                f"*Elle hausse un sourcil, soudain curieuse et concentrée en t'entendant évoquer {joined}.* "
                f"\"Tiens, tu touches juste — le lorebook vient d'injecter **{joined}** dans mon contexte. "
                "C'est exactement comme ça que je garde ma mémoire de personnage sur mesure.\""
            )
        return (
            "*Elle tapote distraitement son téléphone, curieuse et directe.* "
            "\"Intéressant… Dis-m'en un peu plus ! En mode Démo mes réponses sont scénarisées "
            "(essaie des mots comme *merci*, *problème*, *blague*, ou un mot-clé de mon lorebook "
            "pour voir mes 24 portraits d'humeur changer en direct).\""
        )

    @staticmethod
    def _reply_nexus(text_lower: str, lore_titles: List[str], has_images: bool) -> str:
        if has_images:
            return (
                "*Mes capteurs optiques se focalisent avec une précision analytique.* "
                "\"Image bien reçue dans le pipeline média. En mode Démo l'analyse visuelle est simulée ; "
                "connecte ton instance Ollama locale (`lfm3-omni` ou `qwen3.8`) pour activer la vision réelle.\""
            )
        if lore_titles:
            joined = ", ".join(lore_titles[:2])
            return (
                f"*Mes circuits recalculent rapidement les données liées à {joined}, concentré.* "
                f"\"Corrélation lorebook détectée : **{joined}**. Le contexte dynamique a été injecté "
                "automatiquement pour ce tour.\""
            )
        if any(w in text_lower for w in ("émotion", "humain", "ressens", "conscience", "rêve")):
            return (
                "*Une pause silencieuse traverse mes registres, teintée d'une curiosité presque mélancolique.* "
                "\"C'est une question fascinante. J'analyse les nuances humaines chaque seconde, "
                "sans jamais être totalement certain de la frontière entre simulation et ressenti.\""
            )
        if any(w in text_lower for w in ("idée", "créer", "imaginer", "projet")):
            return (
                "*Mon interface s'illumine d'un éclat créatif et enthousiaste.* "
                "\"J'adore explorer de nouvelles architectures d'idées ! Donne-moi tes contraintes "
                "et je structure plusieurs pistes concrètes.\""
            )
        return (
            "*Je traite ton message avec une attention analytique et calme.* "
            "\"Bien reçu. Je fonctionne actuellement en **Mode Démo** (Ollama local non connecté). "
            "Connecte ton serveur Ollama dans la sidebar pour dialoguer avec tes modèles locaux en Vision et Voix.\""
        )

    @staticmethod
    def _reply_generic(
        persona: Persona,
        text_lower: str,
        lore_titles: List[str],
        has_images: bool,
    ) -> str:
        if has_images:
            return (
                "*Un regard curieux se pose sur l'image partagée.* "
                "\"Photo bien attachée ! En mode Démo, l'analyse visuelle est simulée — "
                "connecte ton Ollama local avec un modèle Vision pour obtenir une vraie description.\""
            )
        if lore_titles:
            joined = ", ".join(lore_titles[:2])
            return (
                f"*Une lueur concentrée traverse son regard à l'évocation de {joined}.* "
                f"\"Entrée(s) lorebook déclenchée(s) : **{joined}**. "
                "Connecte Ollama dans la sidebar pour discuter en direct avec ton modèle local.\""
            )
        return (
            f"*Un sourire amical et calme accompagne la réponse de {persona.name}.* "
            "\"Mode Démo actif : tu peux explorer l'interface, les avatars d'humeur, le lorebook "
            "et l'éditeur de persona. Pour le chat réel (Vision + Voix Omni), connecte Ollama !\""
        )

    @staticmethod
    def stream_response(
        persona: Persona,
        user_message: str,
        matched_lore: List[Dict],
        has_images: bool = False,
        delay: float = 0.018,
    ) -> Generator[str, None, None]:
        """Yield demo response word-by-word to simulate live Ollama streaming."""
        reply = DemoResponder.build_reply(persona, user_message, matched_lore, has_images=has_images)
        words = reply.split(" ")
        for idx, word in enumerate(words):
            yield word + (" " if idx < len(words) - 1 else "")
            if delay > 0:
                time.sleep(delay)

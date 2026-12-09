"""Out-of-character debrief of a persona conversation (marketing test readout).

After a dialogue, a separate analysis call steps OUT of the roleplay and
returns a structured grid: what the persona understood, objections, triggers,
interest / trust / purchase-intent scores and verbatim quotes.

The result is stored in ``conversation.options["_debrief"]`` (keys prefixed
with ``_`` are never sent to Ollama as inference options).
"""

import json
import re
from datetime import datetime
from typing import Dict, List, Optional

from core.logger import get_logger

_log = get_logger(__name__)

DEBRIEF_KEY = "_debrief"
MAX_TRANSCRIPT_CHARS = 24000  # ~6-7k tokens; older turns are dropped first
DEBRIEF_NUM_PREDICT = 900
DEBRIEF_TIMEOUT = 300  # seconds — large local models are slow on long transcripts

SCORE_FIELDS = ("interet", "confiance", "intention")
LIST_FIELDS = ("objections", "declencheurs", "verbatims", "recommandations")
TEXT_FIELDS = ("resume", "comprehension")

DEBRIEF_SCHEMA = {
    "type": "object",
    "properties": {
        "resume": {"type": "string"},
        "comprehension": {"type": "string"},
        "interet": {"type": "integer"},
        "confiance": {"type": "integer"},
        "intention": {"type": "integer"},
        "objections": {"type": "array", "items": {"type": "string"}},
        "declencheurs": {"type": "array", "items": {"type": "string"}},
        "verbatims": {"type": "array", "items": {"type": "string"}},
        "recommandations": {"type": "array", "items": {"type": "string"}},
    },
    "required": list(TEXT_FIELDS + SCORE_FIELDS + LIST_FIELDS),
}

_SYSTEM = (
    "Tu es un analyste d'études marketing qualitatives. Tu analyses la "
    "transcription d'un entretien entre un interlocuteur (marque, vendeur ou "
    "enquêteur) et un persona cible. Tu n'es PAS le persona : tu restes hors "
    "personnage, factuel et sans complaisance. Tu t'appuies uniquement sur la "
    "transcription et la fiche du persona. Si un point n'a pas été abordé dans "
    "l'échange, dis-le au lieu d'inventer. Réponds en français, en JSON."
)

_INSTRUCTIONS = """Analyse la réaction de {persona} à ce que {user} lui a présenté.

Renvoie un objet JSON avec exactement ces champs :
- "resume" : 2 à 3 phrases sur le déroulé et l'issue de l'échange.
- "comprehension" : ce que {persona} a compris de l'offre ou du message, et ce qui est resté flou.
- "interet" : entier de 0 à 10, intérêt manifesté par {persona}.
- "confiance" : entier de 0 à 10, confiance accordée à {user} et à son offre.
- "intention" : entier de 0 à 10, probabilité que {persona} passe à l'action (achat, essai, prise de contact).
- "objections" : freins et objections exprimés ou clairement sous-entendus (liste, vide si aucun).
- "declencheurs" : arguments ou moments qui ont fait progresser l'intérêt (liste, vide si aucun).
- "verbatims" : 2 à 5 citations EXACTES de {persona}, copiées mot pour mot depuis la transcription, sans les didascalies entre astérisques.
- "recommandations" : 2 à 4 pistes concrètes pour améliorer le message ou l'approche.

Barème : 0-3 = rejet ou indifférence, 4-6 = tiède ou partagé, 7-10 = adhésion nette. Une politesse n'est pas une intention d'achat : en cas de doute, note bas.

FICHE DU PERSONA :
{sheet}

TRANSCRIPTION :
{transcript}"""


def get_debrief(conv_options: Optional[Dict]) -> Optional[Dict]:
    """Return the stored debrief of a conversation, or None."""
    raw = (conv_options or {}).get(DEBRIEF_KEY)
    return raw if isinstance(raw, dict) and raw.get("resume") is not None else None


def set_debrief(conv_options: Optional[Dict], debrief: Optional[Dict]) -> Dict:
    """Return a copy of ``conv_options`` with the debrief stored (or removed)."""
    updated = dict(conv_options or {})
    if debrief is None:
        updated.pop(DEBRIEF_KEY, None)
    else:
        updated[DEBRIEF_KEY] = debrief
    return updated


def _strip_actions(text: str) -> str:
    """Remove *stage directions* so only spoken words remain."""
    cleaned = re.sub(r"(?<!\*)\*(?!\*)[^*\n]+?\*(?!\*)", " ", text or "")
    return re.sub(r"\s+", " ", cleaned).strip()


def build_transcript(
    messages: List[Dict],
    user_label: str,
    persona_label: str,
    max_chars: int = MAX_TRANSCRIPT_CHARS,
) -> str:
    """Flatten messages into ``Speaker: text`` lines, keeping the newest within budget."""
    lines: List[str] = []
    for m in messages:
        role = m.get("role")
        if role not in ("user", "assistant"):
            continue
        content = re.sub(r"\s+", " ", m.get("content") or "").strip()
        if not content:
            continue
        lines.append(f"{user_label if role == 'user' else persona_label} : {content}")

    kept: List[str] = []
    total = 0
    for line in reversed(lines):
        if kept and total + len(line) + 1 > max_chars:
            kept.insert(0, "[… début de l'échange omis …]")
            break
        kept.insert(0, line)
        total += len(line) + 1
    return "\n".join(kept)


def build_debrief_messages(
    persona_name: str,
    persona_sheet: str,
    messages: List[Dict],
    user_label: str = "Interlocuteur",
) -> List[Dict]:
    """Build the analysis prompt (system + user) for the debrief call."""
    transcript = build_transcript(messages, user_label, persona_name)
    return [
        {"role": "system", "content": _SYSTEM},
        {
            "role": "user",
            "content": _INSTRUCTIONS.format(
                persona=persona_name,
                user=user_label,
                sheet=(persona_sheet or "").strip()[:4000] or "(non fournie)",
                transcript=transcript,
            ),
        },
    ]


def _extract_json(text: str) -> Dict:
    """Parse a JSON object from model output (tolerates code fences / preamble)."""
    text = (text or "").strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise
        return json.loads(text[start:end + 1])


def normalize_debrief(raw: Dict, transcript_messages: Optional[List[Dict]] = None) -> Dict:
    """Coerce model output into the expected shape (clamped scores, clean lists).

    When ``transcript_messages`` is given, each verbatim is checked against what
    the persona actually said; quotes that cannot be found are flagged in
    ``verbatims_non_verifies`` instead of being presented as genuine.
    """
    if not isinstance(raw, dict):
        raise ValueError("Le débrief n'est pas un objet JSON")

    out: Dict = {}
    for f in TEXT_FIELDS:
        out[f] = str(raw.get(f) or "").strip()
    for f in SCORE_FIELDS:
        try:
            out[f] = max(0, min(10, int(round(float(raw.get(f))))))
        except (TypeError, ValueError):
            out[f] = None
    for f in LIST_FIELDS:
        val = raw.get(f)
        if isinstance(val, str):
            val = [val]
        # Drop empty items and exact repeats (small models loop), keep order
        out[f] = list(dict.fromkeys(str(v).strip() for v in (val or []) if str(v).strip()))

    if transcript_messages is not None:
        spoken = _fold(" ".join(
            _strip_actions(m.get("content", ""))
            for m in transcript_messages if m.get("role") == "assistant"
        ))
        verified, unverified = [], []
        for quote in out["verbatims"]:
            folded = _fold(_strip_actions(quote))
            (verified if folded and folded in spoken else unverified).append(quote)
        out["verbatims"] = verified
        out["verbatims_non_verifies"] = unverified
    return out


def _fold(text: str) -> str:
    """Normalise quotes, punctuation spacing and case for verbatim comparison."""
    text = (text or "").lower()
    text = re.sub(r"[\"“”«»]", "", text)
    text = text.replace("’", "'")
    text = re.sub(r"[…]|\.{3}", "", text)
    return re.sub(r"\s+", " ", text).strip(" .,;:!?")


def run_debrief(
    ollama_client,
    model_name: str,
    persona_name: str,
    persona_sheet: str,
    messages: List[Dict],
    user_label: str = "Interlocuteur",
) -> Dict:
    """Run the out-of-character analysis and return a normalized debrief dict.

    Raises:
        ValueError: if there is nothing to analyse or the model output is unusable.
    """
    exchanged = [m for m in messages if m.get("role") in ("user", "assistant")]
    if not any(m.get("role") == "assistant" for m in exchanged) or \
            not any(m.get("role") == "user" for m in exchanged):
        raise ValueError("Il faut au moins un échange complet pour générer un débrief.")

    prompt = build_debrief_messages(persona_name, persona_sheet, exchanged, user_label)
    prompt_tokens = sum(len(m["content"]) for m in prompt) // 3
    num_ctx = max(4096, -(-(prompt_tokens + DEBRIEF_NUM_PREDICT) // 1024) * 1024)

    raw_text = ollama_client.chat(
        model=model_name,
        messages=prompt,
        options={"temperature": 0.2, "num_predict": DEBRIEF_NUM_PREDICT, "num_ctx": num_ctx},
        stream=False,
        response_format=DEBRIEF_SCHEMA,
        timeout=DEBRIEF_TIMEOUT,
    )
    try:
        parsed = _extract_json(raw_text if isinstance(raw_text, str) else "")
    except json.JSONDecodeError as e:
        _log.warning(f"Debrief JSON parsing failed: {e}")
        raise ValueError("Le modèle n'a pas renvoyé un débrief exploitable. Réessaie ou change de modèle.") from e

    debrief = normalize_debrief(parsed, exchanged)
    debrief["model"] = model_name
    debrief["message_count"] = len(exchanged)
    debrief["generated_at"] = datetime.now().isoformat(timespec="seconds")
    _log.info(f"Debrief generated (model={model_name}, msgs={len(exchanged)})")
    return debrief

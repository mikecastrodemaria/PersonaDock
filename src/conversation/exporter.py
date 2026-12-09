"""Export a conversation (transcript, moods, generation settings, debrief)."""

import csv
import io
import re
from datetime import datetime
from typing import Dict, List, Optional

from config import APP_VERSION, MOOD_DISPLAY_NAMES


def _fmt_dt(value) -> str:
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    return str(value)[:16] if value else ""


def _rows(messages) -> List[Dict]:
    """Normalize Message objects / dicts into flat export rows."""
    rows = []
    for m in messages:
        if isinstance(m, dict):
            role, content = m.get("role"), m.get("content", "")
            meta = m.get("metadata") or {k: m[k] for k in ("mood", "gen") if k in m}
            created = m.get("created_at")
        else:
            role, content = m.role, m.content
            meta, created = (m.metadata or {}), m.created_at
        if role not in ("user", "assistant"):
            continue
        rows.append({
            "role": role,
            "content": content or "",
            "mood": meta.get("mood") or "",
            "gen": meta.get("gen") or {},
            "has_images": bool(meta.get("images")),
            "created_at": created,
        })
    return rows


def safe_filename(title: str, ext: str) -> str:
    """Filesystem-safe export filename."""
    slug = re.sub(r"[^\w\-]+", "_", title or "conversation", flags=re.UNICODE).strip("_")[:60]
    return f"personadock_{slug or 'conversation'}_{datetime.now():%Y%m%d_%H%M}.{ext}"


def export_markdown(
    title: str,
    persona_name: str,
    model_name: str,
    messages,
    debrief: Optional[Dict] = None,
    user_label: str = "Interlocuteur",
    created_at=None,
) -> str:
    """Render a shareable Markdown report of the conversation."""
    rows = _rows(messages)
    out: List[str] = [f"# {title}", ""]
    out += [
        f"- **Persona :** {persona_name}",
        f"- **Interlocuteur :** {user_label}",
        f"- **Modèle :** {model_name}",
    ]
    if created_at:
        out.append(f"- **Démarrée le :** {_fmt_dt(created_at)}")
    out.append(f"- **Messages :** {len(rows)}")

    gens = [r["gen"] for r in rows if r["gen"]]
    if gens:
        g = gens[-1]
        params = ", ".join(
            f"{k}={g[k]}" for k in ("temperature", "top_p", "num_predict", "num_ctx", "seed") if k in g
        )
        if params:
            out.append(f"- **Paramètres (dernière réponse) :** {params}")
    out.append(f"- **Export :** PersonaDock v{APP_VERSION}, {datetime.now():%Y-%m-%d %H:%M}")
    out.append("")

    if debrief:
        out += ["## Débrief (analyse hors personnage)", ""]
        if debrief.get("resume"):
            out += [debrief["resume"], ""]
        out += ["| Intérêt | Confiance | Intention |", "|:-:|:-:|:-:|"]
        out.append("| " + " | ".join(
            f"{debrief[k]}/10" if debrief.get(k) is not None else "n/d"
            for k in ("interet", "confiance", "intention")
        ) + " |")
        out.append("")
        if debrief.get("comprehension"):
            out += ["**Compréhension du message :** " + debrief["comprehension"], ""]
        for key, label in (
            ("objections", "Objections et freins"),
            ("declencheurs", "Déclencheurs"),
            ("recommandations", "Recommandations"),
        ):
            if debrief.get(key):
                out += [f"**{label}**", ""] + [f"- {x}" for x in debrief[key]] + [""]
        if debrief.get("verbatims"):
            out += ["**Verbatims**", ""] + [f"> {x}\n" for x in debrief["verbatims"]]
        if debrief.get("verbatims_non_verifies"):
            out += ["**Citations non retrouvées mot pour mot dans l'échange (à vérifier)**", ""]
            out += [f"- {x}" for x in debrief["verbatims_non_verifies"]] + [""]
        note = f"_Analyse générée par {debrief.get('model', 'un modèle local')}"
        if debrief.get("generated_at"):
            note += f" le {str(debrief['generated_at'])[:16].replace('T', ' ')}"
        if debrief.get("message_count") and debrief["message_count"] != len(rows):
            note += f", sur {debrief['message_count']} messages (la conversation en compte {len(rows)} depuis)"
        out += [note + ". Persona simulé : à recouper avec de vrais retours clients._", ""]

    moods = [r["mood"] for r in rows if r["role"] == "assistant" and r["mood"]]
    if moods:
        out += ["## Parcours d'humeur", ""]
        out.append(" → ".join(MOOD_DISPLAY_NAMES.get(m, m) for m in moods))
        out.append("")

    out += ["## Transcription", ""]
    for r in rows:
        speaker = user_label if r["role"] == "user" else persona_name
        tags = []
        if r["mood"]:
            tags.append(MOOD_DISPLAY_NAMES.get(r["mood"], r["mood"]))
        if r["has_images"]:
            tags.append("📷 image jointe")
        suffix = f" _({', '.join(tags)})_" if tags else ""
        out += [f"**{speaker}**{suffix}", "", r["content"].strip(), ""]
    return "\n".join(out).rstrip() + "\n"


def export_csv(messages, persona_name: str, user_label: str = "Interlocuteur") -> str:
    """One row per message — for spreadsheets and cross-conversation comparison."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "n", "date", "role", "locuteur", "humeur", "contenu",
        "modele", "temperature", "top_p", "num_predict", "num_ctx", "seed",
    ])
    for i, r in enumerate(_rows(messages), start=1):
        g = r["gen"]
        writer.writerow([
            i, _fmt_dt(r["created_at"]), r["role"],
            user_label if r["role"] == "user" else persona_name,
            r["mood"], r["content"],
            g.get("model", ""), g.get("temperature", ""), g.get("top_p", ""),
            g.get("num_predict", ""), g.get("num_ctx", ""), g.get("seed", ""),
        ])
    # BOM so Excel opens accented characters correctly
    return "﻿" + buf.getvalue()


# ---------------------------------------------------------------------------
# Panel (same stimulus, several personas)
# ---------------------------------------------------------------------------

def _score(debrief: Optional[Dict], key: str) -> str:
    val = (debrief or {}).get(key)
    return f"{val}/10" if val is not None else "n/d"


def panel_averages(results) -> Dict[str, Optional[float]]:
    """Mean of each score over the personas that have a debrief."""
    out: Dict[str, Optional[float]] = {}
    for key in ("interet", "confiance", "intention"):
        vals = [r.debrief[key] for r in results if r.debrief and r.debrief.get(key) is not None]
        out[key] = round(sum(vals) / len(vals), 1) if vals else None
    return out


def export_panel_markdown(
    label: str,
    user_messages: List[str],
    results,
    model_name: str,
    debrief_model: Optional[str] = None,
    seed: Optional[int] = None,
    user_label: str = "Interlocuteur",
) -> str:
    """Comparative report of a panel run."""
    out = [f"# Panel — {label}", ""]
    out += [
        f"- **Personas :** {len(results)}",
        f"- **Modèle (réponses) :** {model_name}",
    ]
    if debrief_model:
        out.append(f"- **Modèle (débrief) :** {debrief_model}")
    out.append(f"- **Seed :** {seed if seed else 'aléatoire'}")
    out.append(f"- **Export :** PersonaDock v{APP_VERSION}, {datetime.now():%Y-%m-%d %H:%M}")
    out += ["", "## Message testé", ""]
    for i, msg in enumerate(user_messages, start=1):
        if len(user_messages) > 1:
            out.append(f"**Message {i}**")
            out.append("")
        out += [msg.strip(), ""]

    out += ["## Comparatif", "", "| Persona | Intérêt | Confiance | Intention | Objection principale |",
            "|---|:-:|:-:|:-:|---|"]
    for r in results:
        if r.error:
            out.append(f"| {r.persona_name} | — | — | — | _Échec : {r.error}_ |")
            continue
        objections = (r.debrief or {}).get("objections") or []
        main_obj = objections[0].replace("|", "/") if objections else ("—" if r.debrief else "_débrief indisponible_")
        out.append(
            f"| {r.persona_name} | {_score(r.debrief, 'interet')} | {_score(r.debrief, 'confiance')} "
            f"| {_score(r.debrief, 'intention')} | {main_obj} |"
        )
    avg = panel_averages(results)
    if any(v is not None for v in avg.values()):
        out.append(
            "| **Moyenne** | " + " | ".join(
                f"**{avg[k]}**" if avg[k] is not None else "n/d"
                for k in ("interet", "confiance", "intention")
            ) + " | |"
        )
    out.append("")

    for r in results:
        out += [f"## {r.persona_name}", ""]
        if r.error:
            out += [f"_Génération en échec : {r.error}_", ""]
            continue
        for i, reply in enumerate(r.replies):
            mood = r.moods[i] if i < len(r.moods) else None
            tag = f" _({MOOD_DISPLAY_NAMES.get(mood, mood)})_" if mood else ""
            if len(user_messages) > 1 and i < len(user_messages):
                out += [f"**{user_label}** : {user_messages[i].strip()}", ""]
            out += [f"**{r.persona_name}**{tag}", "", reply.strip(), ""]
        d = r.debrief
        if not d:
            if r.debrief_error:
                out += [f"_Débrief en échec : {r.debrief_error}_", ""]
            continue
        if d.get("resume"):
            out += [f"**Débrief :** {d['resume']}", ""]
        if d.get("comprehension"):
            out += [f"**Compréhension :** {d['comprehension']}", ""]
        for key, lbl in (("objections", "Objections"), ("declencheurs", "Déclencheurs"),
                         ("recommandations", "Recommandations")):
            if d.get(key):
                out += [f"**{lbl}**", ""] + [f"- {x}" for x in d[key]] + [""]
        if d.get("verbatims"):
            out += ["**Verbatims**", ""] + [f"> {x}\n" for x in d["verbatims"]]

    out += ["---", "",
            "_Personas simulés par un modèle de langage : ces résultats orientent, "
            "ils ne remplacent pas de vrais retours clients._", ""]
    return "\n".join(out)


def export_panel_csv(results) -> str:
    """One row per persona: scores, moods, objections, replies."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "persona", "interet", "confiance", "intention", "humeurs",
        "objections", "declencheurs", "recommandations", "verbatims",
        "reponses", "erreur", "conversation_id",
    ])
    for r in results:
        d = r.debrief or {}
        writer.writerow([
            r.persona_name,
            d.get("interet", ""), d.get("confiance", ""), d.get("intention", ""),
            " > ".join(m for m in r.moods if m),
            " | ".join(d.get("objections", [])),
            " | ".join(d.get("declencheurs", [])),
            " | ".join(d.get("recommandations", [])),
            " | ".join(d.get("verbatims", [])),
            "\n---\n".join(r.replies),
            r.error or r.debrief_error or "",
            r.conversation_id or "",
        ])
    return "﻿" + buf.getvalue()

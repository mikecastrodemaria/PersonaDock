"""Panel tab: test one message on several personas and compare their reactions."""

import streamlit as st

from config import MOOD_DISPLAY_NAMES
from conversation.exporter import (
    export_panel_markdown, export_panel_csv, panel_averages, safe_filename,
)
from conversation.panel import (
    parse_stimulus, run_panel_for_persona, new_panel_id,
)
from ui.emotion_manager import get_existing_moods


def _score_cell(debrief, key):
    val = (debrief or {}).get(key)
    return val if val is not None else None


def _render_results(run: dict) -> None:
    results = run["results"]
    if not results:
        return
    done = len(results)
    st.markdown(f"### Résultats — {run['label']}")
    if done < run["expected"]:
        st.warning(
            f"Panel interrompu : {done} persona(s) sur {run['expected']}. "
            "Les conversations déjà jouées sont conservées."
        )

    rows = []
    for r in results:
        objections = (r.debrief or {}).get("objections") or []
        rows.append({
            "Persona": r.persona_name,
            "Intérêt": _score_cell(r.debrief, "interet"),
            "Confiance": _score_cell(r.debrief, "confiance"),
            "Intention": _score_cell(r.debrief, "intention"),
            "Humeur": " → ".join(
                MOOD_DISPLAY_NAMES.get(m, m) for m in r.moods if m
            ) or "—",
            "Objection principale": (
                f"Échec : {r.error}" if r.error
                else objections[0] if objections
                else ("—" if r.debrief else "débrief indisponible")
            ),
        })
    st.dataframe(rows, use_container_width=True, hide_index=True)

    avg = panel_averages(results)
    if any(v is not None for v in avg.values()):
        c1, c2, c3 = st.columns(3)
        for col, key, label in (
            (c1, "interet", "Intérêt moyen"), (c2, "confiance", "Confiance moyenne"),
            (c3, "intention", "Intention moyenne"),
        ):
            col.metric(label, f"{avg[key]}/10" if avg[key] is not None else "n/d")

    for r in results:
        with st.expander(f"🎭 {r.persona_name}", expanded=False):
            if r.error:
                st.error(f"Génération en échec : {r.error}")
                continue
            for i, reply in enumerate(r.replies):
                if len(run["messages"]) > 1 and i < len(run["messages"]):
                    st.caption(f"Message {i + 1} : {run['messages'][i]}")
                st.markdown(reply)
            d = r.debrief
            if d:
                st.divider()
                if d.get("resume"):
                    st.write(d["resume"])
                if d.get("comprehension"):
                    st.markdown(f"**Compréhension du message :** {d['comprehension']}")
                for key, label in (
                    ("objections", "🚧 Objections et freins"),
                    ("declencheurs", "✨ Déclencheurs"),
                    ("recommandations", "🛠️ Recommandations"),
                ):
                    if d.get(key):
                        st.markdown(f"**{label}**")
                        st.markdown("\n".join(f"- {x}" for x in d[key]))
                for quote in d.get("verbatims", []):
                    st.markdown(f"> {quote}")
            elif r.debrief_error:
                st.warning(f"Débrief en échec : {r.debrief_error}")
            st.caption(
                "Conversation enregistrée sous « "
                f"Panel · {run['label']} » dans la liste de {r.persona_name}."
            )

    user_label = st.session_state.settings_manager.get("user_name") or "Interlocuteur"
    col_md, col_csv = st.columns(2)
    with col_md:
        st.download_button(
            "📥 Rapport du panel (Markdown)",
            data=export_panel_markdown(
                run["label"], run["messages"], results, run["model"],
                debrief_model=run.get("debrief_model"), seed=run.get("seed"),
                user_label=user_label,
            ),
            file_name=safe_filename(f"panel_{run['label']}", "md"),
            mime="text/markdown",
            key="panel_export_md",
            use_container_width=True,
        )
    with col_csv:
        st.download_button(
            "📥 Scores du panel (CSV)",
            data=export_panel_csv(results),
            file_name=safe_filename(f"panel_{run['label']}", "csv"),
            mime="text/csv",
            key="panel_export_csv",
            use_container_width=True,
        )
    st.caption(
        "Personas simulés par un modèle de langage : ces résultats orientent, "
        "ils ne remplacent pas de vrais retours clients."
    )


def render_panel() -> None:
    """Render the Panel tab."""
    st.subheader("👥 Panel de personas")
    st.caption(
        "Envoie le même message à plusieurs personas, chacun dans une conversation neuve, "
        "puis compare leurs réactions et leurs débriefs."
    )

    connected = bool(st.session_state.get("ollama_connected"))
    model = st.session_state.get("selected_model")
    personas = st.session_state.get("available_personas") or []
    last_run = st.session_state.get("panel_run")

    if not connected or not model:
        st.info("Le panel nécessite Ollama connecté et un modèle sélectionné (sidebar).")
        if last_run:
            _render_results(last_run)
        return
    if not personas:
        st.info("Aucun persona disponible.")
        return

    by_id = {p.id: p for p in personas}
    selected_ids = st.multiselect(
        "Personas du panel",
        options=list(by_id.keys()),
        default=[p.id for p in personas if p.type == "roleplay"] or list(by_id.keys()),
        format_func=lambda pid: by_id[pid].name,
        key="panel_personas",
    )
    label = st.text_input(
        "Nom du test",
        key="panel_label",
        placeholder="ex. Pitch box de stockage — version A",
    )
    stimulus = st.text_area(
        "Message à tester",
        key="panel_stimulus",
        height=180,
        placeholder="Le message, pitch ou argumentaire à présenter aux personas…",
        help="Pour enchaîner plusieurs messages (relances), sépare-les par une ligne contenant seulement ---",
    )
    user_messages = parse_stimulus(stimulus)

    model_names = [m["name"] for m in st.session_state.get("available_models", [])] or [model]
    col_a, col_b = st.columns(2)
    with col_a:
        with_debrief = st.toggle("🧭 Débrief automatique", value=True, key="panel_with_debrief")
    with col_b:
        debrief_model = st.selectbox(
            "Modèle du débrief",
            options=model_names,
            index=model_names.index(model) if model in model_names else 0,
            key="panel_debrief_model",
            disabled=not with_debrief,
            help="Un modèle plus gros donne des scores plus fiables que celui qui joue les personas.",
        )

    seed = st.session_state.settings_manager.get("generation_seed")
    n_calls = (
        len(selected_ids) * (len(user_messages) + (1 if with_debrief else 0))
        if user_messages else 0
    )
    st.caption(
        f"Réponses jouées par `{model}` · seed {seed if seed else 'aléatoire'} · "
        f"{len(selected_ids)} persona(s) × {len(user_messages)} message(s)"
        + (f" → {n_calls} appels au modèle." if n_calls else ".")
    )

    launch = st.button(
        "▶️ Lancer le panel",
        type="primary",
        key="panel_launch",
        disabled=not (selected_ids and user_messages),
    )

    if launch:
        run = {
            "id": new_panel_id(),
            "label": (label or "").strip() or user_messages[0][:40],
            "messages": user_messages,
            "model": model,
            "debrief_model": debrief_model if with_debrief else None,
            "seed": seed,
            "expected": len(selected_ids),
            "results": [],
        }
        # Stored up front and filled as we go: an interruption keeps partial results
        st.session_state.panel_run = run
        progress = st.progress(0.0)
        status = st.empty()
        live = st.empty()
        settings = st.session_state.settings_manager
        for idx, pid in enumerate(selected_ids):
            persona = by_id[pid]

            def _stage(stage, _name=persona.name, _idx=idx):
                status.markdown(f"**{_name}** ({_idx + 1}/{len(selected_ids)}) — {stage}…")
                live.empty()

            result = run_panel_for_persona(
                persona,
                user_messages,
                ollama_client=st.session_state.ollama_client,
                conversation_manager=st.session_state.conversation_manager,
                model_name=model,
                panel_label=run["label"],
                panel_id=run["id"],
                max_context_tokens=int(settings.get("max_context_tokens", 3000)),
                user_name=settings.get("user_name"),
                user_language=settings.get("communication_language", "auto"),
                seed=seed,
                available_moods=get_existing_moods(persona),
                with_debrief=with_debrief,
                debrief_model=debrief_model,
                on_token=lambda text: live.markdown(text + "▌"),
                on_stage=_stage,
            )
            run["results"].append(result)
            progress.progress((idx + 1) / len(selected_ids))
        status.empty()
        live.empty()
        progress.empty()
        st.rerun()

    if last_run:
        st.divider()
        _render_results(last_run)

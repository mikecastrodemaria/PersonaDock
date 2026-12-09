"""Persona Editor for PersonaDock

Main editor UI that coordinates:
- General persona fields (name, type, prompts, etc.)
- Lorebook entry CRUD (via lorebook_editor)
- Emotion/avatar image management (via emotion_manager)
"""

import copy
import json
import yaml
import streamlit as st
from datetime import datetime

from config import PERSONAS_DIR, DEFAULT_NUM_PREDICT
from persona.models import Persona
from persona.manager import PersonaManager
from core.exceptions import PersonaValidationError, PersonaNotFoundError
from core.fr_normalizer import clean_lexicon, format_lexicon_text, parse_lexicon_text
from core.tts_client import detect_audio_format, resolve_voice
from ui import tts_helpers
from ui.lorebook_editor import render_lorebook_editor
from ui.emotion_manager import (
    render_emotion_manager,
    copy_avatar_directory,
    delete_avatar_directory,
)


# ---------------------------------------------------------------------------
# Session state helpers
# ---------------------------------------------------------------------------

def _init_editor_state():
    """Ensure editor-specific session state keys exist."""
    if "editor_persona" not in st.session_state:
        st.session_state.editor_persona = None
    if "editor_mode" not in st.session_state:
        st.session_state.editor_mode = None  # "create" | "edit"


def _get_manager() -> PersonaManager:
    """Get the PersonaManager from session state."""
    return st.session_state.persona_manager


def _refresh_personas():
    """Reload personas from disk and update session state."""
    manager = _get_manager()
    manager.clear_cache()
    st.session_state.available_personas = manager.list_personas(include_cache=False)


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def render_persona_editor():
    """Render the full Persona Editor tab.

    Called from main.py inside the "Persona Editor" tab.
    """
    _init_editor_state()

    st.markdown("## 🎨 Éditeur de Persona")

    # ── Persona selector + action buttons ────────────────────────────────
    _render_persona_selector()

    st.markdown("---")

    # ── Editor content ───────────────────────────────────────────────────
    persona = st.session_state.editor_persona

    if persona is None and st.session_state.editor_mode != "create":
        st.info(
            "👆 Sélectionnez un persona existant ou créez-en un nouveau pour commencer."
        )
        return

    # Sub-tabs for the different editor sections
    tab_general, tab_lorebook, tab_images = st.tabs(
        ["📝 Général", "📚 Lorebook", "🖼️ Images"]
    )

    with tab_general:
        _render_general_tab(persona)

    with tab_lorebook:
        render_lorebook_editor(persona)

    with tab_images:
        render_emotion_manager(persona)

    # ── Save / Action buttons ────────────────────────────────────────────
    st.markdown("---")
    _render_action_buttons(persona)


# ---------------------------------------------------------------------------
# Persona selector
# ---------------------------------------------------------------------------

def _render_persona_selector():
    """Render the persona selector, create buttons, and import."""

    # ── Import section ────────────────────────────────────────────────────
    uploaded_file = st.file_uploader(
        "📥 Importer un persona (JSON / YAML)",
        type=["json", "yaml", "yml"],
        key="editor_import_file",
    )
    if uploaded_file is not None:
        try:
            raw = uploaded_file.read().decode("utf-8")
            if uploaded_file.name.endswith((".yaml", ".yml")):
                data = yaml.safe_load(raw)
            else:
                data = json.loads(raw)

            manager = _get_manager()
            imported = manager.import_persona(data, overwrite=False)
            _refresh_personas()
            st.session_state.editor_persona = copy.deepcopy(imported)
            st.session_state.editor_mode = "edit"
            st.success(f"Persona '{imported.name}' importé avec succès !")
            st.rerun()
        except Exception as e:
            st.error(f"Erreur lors de l'import : {e}")

    # ── Selector row ──────────────────────────────────────────────────────
    col_select, col_new, col_template = st.columns([3, 1, 1])

    personas = st.session_state.available_personas or []

    with col_select:
        # Build selection list
        options = ["-- Sélectionner --"] + [p.get_display_name() for p in personas]

        # Find current index
        current_idx = 0
        if st.session_state.editor_persona and st.session_state.editor_mode == "edit":
            for i, p in enumerate(personas):
                if p.id == st.session_state.editor_persona.id:
                    current_idx = i + 1  # +1 because of "-- Sélectionner --"
                    break

        selected_idx = st.selectbox(
            "Persona à éditer",
            range(len(options)),
            index=current_idx,
            format_func=lambda i: options[i],
            key="editor_persona_select",
        )

        if selected_idx > 0:
            selected_persona = personas[selected_idx - 1]
            # Only reload if switching to a different persona
            if (
                st.session_state.editor_persona is None
                or st.session_state.editor_persona.id != selected_persona.id
                or st.session_state.editor_mode != "edit"
            ):
                st.session_state.editor_persona = copy.deepcopy(selected_persona)
                st.session_state.editor_mode = "edit"
                st.rerun()
        elif selected_idx == 0 and st.session_state.editor_mode == "edit":
            # Deselected
            st.session_state.editor_persona = None
            st.session_state.editor_mode = None

    with col_new:
        if st.button("➕ Nouveau", key="editor_new_persona", use_container_width=True):
            # Create a blank working persona (not saved yet)
            st.session_state.editor_persona = Persona(
                id="__new__",
                name="",
                type="roleplay",
                created_at=datetime.now(),
            )
            st.session_state.editor_mode = "create"
            st.rerun()

    with col_template:
        templates = _get_manager().list_templates()
        if templates:
            if st.button(
                "📋 Template",
                key="editor_from_template",
                use_container_width=True,
            ):
                st.session_state.show_template_dialog = True

    # Template selection dialog
    if st.session_state.get("show_template_dialog"):
        _render_template_dialog(templates)


def _render_template_dialog(templates):
    """Render inline template selection."""
    with st.container():
        st.markdown("#### Créer depuis un template")
        col_tpl, col_name, col_go = st.columns([2, 2, 1])

        with col_tpl:
            tpl_idx = st.selectbox(
                "Template",
                range(len(templates)),
                format_func=lambda i: templates[i],
                key="editor_template_choice",
            )

        with col_name:
            tpl_name = st.text_input(
                "Nom du nouveau persona",
                value="",
                key="editor_template_name",
                max_chars=100,
            )

        with col_go:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("Créer", key="editor_template_create", use_container_width=True):
                if not tpl_name.strip():
                    st.error("Entrez un nom pour le persona.")
                else:
                    try:
                        manager = _get_manager()
                        new_persona = manager.create_persona_from_template(
                            templates[tpl_idx], tpl_name.strip()
                        )
                        _refresh_personas()
                        st.session_state.editor_persona = copy.deepcopy(new_persona)
                        st.session_state.editor_mode = "edit"
                        st.session_state.show_template_dialog = False
                        st.success(f"Persona '{tpl_name}' créé depuis le template !")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erreur : {e}")

            if st.button("Annuler", key="editor_template_cancel", use_container_width=True):
                st.session_state.show_template_dialog = False
                st.rerun()


# ---------------------------------------------------------------------------
# General tab
# ---------------------------------------------------------------------------

def _render_general_tab(persona: Persona):
    """Render the general fields editor tab."""
    if persona is None:
        st.info("Aucun persona sélectionné.")
        return

    is_create = st.session_state.editor_mode == "create"

    # ── Metadata fields ──────────────────────────────────────────────────
    st.markdown("#### Identité")

    pid = persona.id  # used in all widget keys to force reset on persona change

    col_name, col_type = st.columns([2, 1])
    with col_name:
        persona.name = st.text_input(
            "Nom *",
            value=persona.name,
            key=f"editor_name_{pid}",
            max_chars=100,
            placeholder="Nom du persona",
        )
    with col_type:
        type_options = ["roleplay", "assistant", "narrator", "custom"]
        type_idx = type_options.index(persona.type) if persona.type in type_options else 0
        persona.type = st.selectbox(
            "Type",
            type_options,
            index=type_idx,
            key=f"editor_type_{pid}",
        )

    col_lang, col_model = st.columns([1, 1])
    with col_lang:
        lang_options = ["auto", "en", "fr", "bilingual"]
        lang_idx = lang_options.index(persona.language) if persona.language in lang_options else 0
        persona.language = st.selectbox(
            "Langue",
            lang_options,
            index=lang_idx,
            key=f"editor_language_{pid}",
        )
    with col_model:
        available_models = st.session_state.get("available_models", [])
        model_names = [m["name"] for m in available_models] if available_models else []
        model_options = ["(aucun)"] + model_names
        current_pref = persona.model_preference or ""
        model_idx = 0
        if current_pref and current_pref in model_names:
            model_idx = model_names.index(current_pref) + 1
        selected_model = st.selectbox(
            "Modèle préféré (optionnel)",
            model_options,
            index=model_idx,
            key=f"editor_model_pref_{pid}",
            help="Modèles disponibles depuis Ollama. Rafraîchir dans le sidebar si la liste est vide.",
        )
        persona.model_preference = selected_model if selected_model != "(aucun)" else None

    # ── Inference parameters ─────────────────────────────────────────────
    st.markdown("#### Paramètres d'inférence")

    col_temp, col_top_p = st.columns(2)
    with col_temp:
        persona.temperature = st.slider(
            "Temperature",
            0.0, 2.0,
            value=persona.temperature,
            step=0.05,
            key=f"editor_temperature_{pid}",
            help="Plus haut = plus créatif, plus bas = plus focalisé",
        )
    with col_top_p:
        persona.top_p = st.slider(
            "Top P",
            0.0, 1.0,
            value=persona.top_p,
            step=0.05,
            key=f"editor_top_p_{pid}",
        )

    col_num_predict, _ = st.columns(2)
    with col_num_predict:
        _default_label = f"Défaut global ({DEFAULT_NUM_PREDICT})"
        num_predict_options = {
            _default_label: None,
            "Très court (128)": 128,
            "Court (256)": 256,
            "Moyen (512)": 512,
            "Long (1024)": 1024,
            "Très long (2048)": 2048,
            "Maximum (4096)": 4096,
        }
        current_val = persona.num_predict
        current_label = next(
            (label for label, val in num_predict_options.items() if val == current_val),
            _default_label
        )
        selected_label = st.selectbox(
            "Longueur max des réponses",
            list(num_predict_options.keys()),
            index=list(num_predict_options.keys()).index(current_label),
            key=f"editor_num_predict_{pid}",
            help="Nombre maximum de tokens générés par réponse. 'Défaut global' utilise la valeur de config.py.",
        )
        persona.num_predict = num_predict_options[selected_label]

    # ── Voice (TTS) configuration ────────────────────────────────────────
    st.markdown("#### 🔊 Voix (TTS)")
    if not isinstance(persona.voice, dict):
        persona.voice = {"enabled": True, "voice": "default", "skip_actions": True}
    persona.voice.setdefault("server_voice", "")
    persona.voice["lexicon"] = clean_lexicon(persona.voice.get("lexicon"))

    ollama_client = st.session_state.get("ollama_client")
    speech_models = tts_helpers.ollama_speech_models()
    settings_mgr = st.session_state.get("settings_manager")
    saved_tts_model = settings_mgr.get("tts_model") if settings_mgr else None
    ollama_tts_model = (
        saved_tts_model
        if saved_tts_model in speech_models
        else (speech_models[0] if speech_models else None)
    )
    engine = tts_helpers.tts_engine()
    active_tts_model = tts_helpers.effective_tts_model()

    available_voices = (
        ollama_client.get_model_voices(ollama_tts_model)
        if ollama_client and ollama_tts_model
        else []
    )
    current_voice = persona.voice.get("voice") or "default"
    voice_options = list(dict.fromkeys(["default"] + available_voices + [current_voice]))

    col_voice, col_server_voice = st.columns(2)
    with col_voice:
        persona.voice["voice"] = st.selectbox(
            "Voix Ollama",
            voice_options,
            index=voice_options.index(current_voice),
            key=f"editor_voice_{pid}",
            help="Voix utilisée avec le moteur Ollama quand la voix est sur « Persona ».",
        )
    with col_server_voice:
        known_server_voices = tts_helpers.server_voices()
        current_server_voice = str(persona.voice.get("server_voice") or "")
        if known_server_voices:
            server_voice_options = list(dict.fromkeys([""] + known_server_voices + [current_server_voice]))
            persona.voice["server_voice"] = st.selectbox(
                "Voix serveur TTS",
                server_voice_options,
                index=server_voice_options.index(current_server_voice),
                format_func=lambda v, _d=tts_helpers.persona_default_server_voice(persona): (
                    v or f"(par défaut : {_d})"
                ),
                key=f"editor_server_voice_{pid}",
                help="Voix utilisée avec le moteur « Serveur TTS » (noms propres à ce serveur).",
            )
        else:
            persona.voice["server_voice"] = st.text_input(
                "Voix serveur TTS",
                value=current_server_voice,
                key=f"editor_server_voice_text_{pid}",
                placeholder="ex. ff_siwis",
                help="Nom de voix sur le serveur TTS externe. Configure le serveur dans "
                     "🎙️ Voix & Audio pour obtenir la liste.",
            ).strip()

    col_skip, col_test = st.columns([2.5, 1])
    with col_skip:
        persona.voice["skip_actions"] = st.toggle(
            "Ignorer `*actions*`",
            value=bool(persona.voice.get("skip_actions", True)),
            key=f"editor_voice_skip_actions_{pid}",
            help="Ne pas lire à voix haute les didascalies entre astérisques.",
        )
    with col_test:
        test_clicked = st.button(
            "▶️ Tester",
            key=f"editor_voice_test_{pid}",
            disabled=not bool(active_tts_model),
            use_container_width=True,
            help=(
                f"Écouter un extrait via {tts_helpers.tts_engine_label()}"
                if active_tts_model
                else "Aucun moteur vocal : modèle Ollama vocal (ex. lfm3-omni) ou serveur TTS externe."
            ),
        )

    with st.expander("📖 Lexique de prononciation", expanded=bool(persona.voice["lexicon"])):
        st.caption(
            "Une entrée par ligne : `mot = prononciation`. Pour les marques et les mots "
            "anglais mal prononcés. Mots entiers, casse ignorée ; complète le lexique global "
            "(🎙️ Voix & Audio) et l'emporte sur lui."
        )
        lexicon_text = st.text_area(
            "Lexique du persona",
            value=format_lexicon_text(persona.voice["lexicon"]),
            key=f"editor_voice_lexicon_{pid}",
            height=110,
            placeholder="iPhone = aïe-fone\nPersonaDock = personna doc",
            label_visibility="collapsed",
        )
        persona.voice["lexicon"] = parse_lexicon_text(lexicon_text)
        preview_line = st.text_input(
            "Aperçu de la prononciation",
            value="Le forfait passe à 49 € par mois, soit -20 %.",
            key=f"editor_voice_preview_{pid}",
        )
        st.caption("Texte envoyé à la voix :")
        st.code(
            tts_helpers.spoken_text(
                preview_line, persona, skip_actions=persona.voice["skip_actions"]
            ) or "—",
            language=None,
            wrap_lines=True,
        )

    if test_clicked and active_tts_model:
        sample_line = (
            f"Bonjour, je suis {persona.name}. Ravi de discuter avec toi."
            if persona.language in ("fr", "auto", "bilingual")
            else f"Hello, I am {persona.name}. Great to talk with you."
        )
        # The persona's own voice for the active engine (no global override)
        test_voice = resolve_voice(
            engine, None, persona.voice, tts_helpers.server_voices(),
            prefer_french=persona.language != "en",
        )
        with st.spinner(f"🔊 Génération d'un aperçu ({test_voice or 'voix par défaut'})..."):
            try:
                preview_audio = tts_helpers.synthesize(
                    tts_helpers.spoken_text(sample_line, persona),
                    voice=test_voice,
                    model=active_tts_model,
                )
                st.audio(preview_audio, format=detect_audio_format(preview_audio)[1], autoplay=True)
            except Exception as e:
                st.error(f"Erreur test vocal : {e}")

    # ── Content sections ─────────────────────────────────────────────────
    col_title, col_toggle = st.columns([3, 1])
    with col_title:
        st.markdown("#### Contenu")
    with col_toggle:
        edit_mode = st.toggle("✏️ Éditer", key=f"editor_edit_mode_{pid}", help="Basculer entre aperçu rendu et édition")

    if edit_mode:
        _render_content_editor(persona)
    else:
        _render_content_preview(persona)


def _render_content_editor(persona: Persona):
    """Render content fields as editable text areas (raw markdown)."""
    pid = persona.id

    persona.identity = st.text_area(
        "Identity (description du personnage)",
        value=persona.identity,
        height=150,
        key=f"editor_identity_{pid}",
        placeholder="Décrivez le personnage : apparence, personnalité, background...",
    )

    persona.system_prompt = st.text_area(
        "System Prompt *",
        value=persona.system_prompt,
        height=200,
        key=f"editor_system_prompt_{pid}",
        placeholder="Instructions pour le comportement du personnage...",
    )

    persona.style_guidelines = st.text_area(
        "Style Guidelines",
        value=persona.style_guidelines,
        height=100,
        key=f"editor_style_{pid}",
        placeholder="Ton, longueur des réponses, format (narration, dialogue, etc.)...",
    )

    persona.authors_note = st.text_area(
        "Author's Note (injecté à chaque tour)",
        value=persona.authors_note,
        height=80,
        key=f"editor_authors_note_{pid}",
        placeholder="Instruction courte appliquée à chaque réponse...",
    )

    persona.scenario = st.text_area(
        "Scenario (scène d'ouverture)",
        value=persona.scenario,
        height=120,
        key=f"editor_scenario_{pid}",
        placeholder="Scène initiale ou contexte de départ...",
    )


def _render_content_preview(persona: Persona):
    """Render content fields as formatted markdown (read-only preview)."""
    _preview_section("🪪 Identity", persona.identity)
    _preview_section("🧠 System Prompt", persona.system_prompt)
    _preview_section("🎨 Style Guidelines", persona.style_guidelines)
    _preview_section("📝 Author's Note", persona.authors_note)
    _preview_section("🎬 Scenario", persona.scenario)


def _preview_section(title: str, content: str):
    """Render a single content section as a styled, rendered markdown preview."""
    with st.expander(title, expanded=True):
        if content and content.strip():
            st.markdown(content)
        else:
            st.caption("*(vide)*")


# ---------------------------------------------------------------------------
# Action buttons
# ---------------------------------------------------------------------------

def _render_action_buttons(persona: Persona):
    """Render Save / Duplicate / Delete buttons."""
    if persona is None:
        return

    is_create = st.session_state.editor_mode == "create"

    if is_create:
        # Create mode: only Save
        if st.button(
            "💾 Créer le persona",
            key="editor_save_create",
            type="primary",
            use_container_width=True,
        ):
            _save_new_persona(persona)
    else:
        # Edit mode: Save, Duplicate, Delete, Export
        col_save, col_dup, col_export, col_del = st.columns([2, 1, 1, 1])

        with col_save:
            if st.button(
                "💾 Sauvegarder",
                key="editor_save",
                type="primary",
                use_container_width=True,
            ):
                _save_existing_persona(persona)

        with col_dup:
            if st.button(
                "📋 Dupliquer",
                key="editor_duplicate",
                use_container_width=True,
            ):
                st.session_state.show_duplicate_dialog = True

        with col_export:
            try:
                manager = _get_manager()
                export_data = manager.export_persona(persona.id)
                export_json = json.dumps(export_data, ensure_ascii=False, indent=2)
                st.download_button(
                    "📤 Exporter",
                    data=export_json,
                    file_name=f"{persona.id}.json",
                    mime="application/json",
                    key="editor_export",
                    use_container_width=True,
                )
            except Exception as e:
                st.error(f"Erreur d'export : {e}")

        with col_del:
            if st.button(
                "🗑️ Supprimer",
                key="editor_delete",
                type="secondary",
                use_container_width=True,
            ):
                st.session_state.show_delete_confirm = True

        # Duplicate dialog
        if st.session_state.get("show_duplicate_dialog"):
            _render_duplicate_dialog(persona)

        # Delete confirmation
        if st.session_state.get("show_delete_confirm"):
            _render_delete_confirm(persona)


def _save_new_persona(persona: Persona):
    """Create a brand-new persona from the editor fields."""
    if not persona.name.strip():
        st.error("Le nom est obligatoire.")
        return

    try:
        manager = _get_manager()
        new_persona = manager.create_persona(
            name=persona.name.strip(),
            system_prompt=persona.system_prompt,
            identity=persona.identity,
            persona_type=persona.type,
            temperature=persona.temperature,
            top_p=persona.top_p,
            language=persona.language,
            lorebook=persona.lorebook if persona.lorebook else None,
            style_guidelines=persona.style_guidelines,
            authors_note=persona.authors_note,
            scenario=persona.scenario,
            model_preference=persona.model_preference,
        )

        _refresh_personas()
        st.session_state.editor_persona = copy.deepcopy(new_persona)
        st.session_state.editor_mode = "edit"
        st.success(f"Persona '{new_persona.name}' créé ! ✅")
        st.rerun()

    except (PersonaValidationError, ValueError) as e:
        st.error(f"Erreur de validation : {e}")
    except Exception as e:
        st.error(f"Erreur inattendue : {e}")


def _save_existing_persona(persona: Persona):
    """Save modifications to an existing persona."""
    if not persona.name.strip():
        st.error("Le nom est obligatoire.")
        return

    try:
        manager = _get_manager()

        # Clean up empty model_preference
        if persona.model_preference == "":
            persona.model_preference = None

        manager.update_persona(persona)
        _refresh_personas()

        # If this is the currently selected chat persona, update it too
        if (
            st.session_state.selected_persona
            and st.session_state.selected_persona.id == persona.id
        ):
            st.session_state.selected_persona = copy.deepcopy(persona)

        st.success(f"Persona '{persona.name}' sauvegardé ! ✅")

    except (PersonaValidationError, PersonaNotFoundError) as e:
        st.error(f"Erreur : {e}")
    except Exception as e:
        st.error(f"Erreur inattendue : {e}")


def _render_duplicate_dialog(persona: Persona):
    """Render inline duplicate dialog."""
    st.markdown("#### Dupliquer le persona")
    col_name, col_go, col_cancel = st.columns([3, 1, 1])

    with col_name:
        dup_name = st.text_input(
            "Nom de la copie",
            value=f"{persona.name} (copie)",
            key="editor_dup_name",
            max_chars=100,
        )
    with col_go:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("Dupliquer", key="editor_dup_confirm", use_container_width=True):
            if not dup_name.strip():
                st.error("Entrez un nom.")
            else:
                try:
                    manager = _get_manager()
                    dup = manager.duplicate_persona(persona.id, dup_name.strip())

                    # Copy avatar images
                    copy_avatar_directory(persona.id, dup.id)

                    # Update avatar paths in the duplicate
                    if dup.avatar.get("default"):
                        ext = dup.avatar["default"].rsplit(".", 1)[-1]
                        dup.avatar["default"] = f"avatars/{dup.id}/default.{ext}"
                    new_moods = {}
                    for mood, path in dup.avatar.get("moods", {}).items():
                        ext = path.rsplit(".", 1)[-1]
                        new_moods[mood] = f"avatars/{dup.id}/{mood}.{ext}"
                    dup.avatar["moods"] = new_moods
                    manager.update_persona(dup)

                    _refresh_personas()
                    st.session_state.editor_persona = copy.deepcopy(dup)
                    st.session_state.editor_mode = "edit"
                    st.session_state.show_duplicate_dialog = False
                    st.success(f"Persona dupliqué : '{dup_name}' ✅")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erreur : {e}")

    with col_cancel:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("Annuler", key="editor_dup_cancel", use_container_width=True):
            st.session_state.show_duplicate_dialog = False
            st.rerun()


def _render_delete_confirm(persona: Persona):
    """Render delete confirmation dialog."""
    st.warning(
        f"⚠️ Supprimer **{persona.name}** ? "
        f"Cette action est irréversible et supprimera aussi toutes les images d'avatar."
    )
    col_yes, col_no = st.columns(2)

    with col_yes:
        if st.button(
            "🗑️ Oui, supprimer",
            key="editor_delete_confirm",
            type="primary",
            use_container_width=True,
        ):
            try:
                manager = _get_manager()
                persona_id = persona.id

                # Delete avatar directory
                delete_avatar_directory(persona_id)

                # Delete persona file
                manager.delete_persona(persona_id)

                _refresh_personas()
                st.session_state.editor_persona = None
                st.session_state.editor_mode = None
                st.session_state.show_delete_confirm = False

                # If deleted the currently active chat persona, clear it
                if (
                    st.session_state.selected_persona
                    and st.session_state.selected_persona.id == persona_id
                ):
                    st.session_state.selected_persona = None

                st.success("Persona supprimé.")
                st.rerun()
            except Exception as e:
                st.error(f"Erreur : {e}")

    with col_no:
        if st.button(
            "Annuler",
            key="editor_delete_cancel",
            use_container_width=True,
        ):
            st.session_state.show_delete_confirm = False
            st.rerun()

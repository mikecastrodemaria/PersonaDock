"""Lorebook Entry Editor for PersonaDock

Full CRUD editor for lorebook entries within the Persona Editor.
Modifies persona.lorebook in-place — caller must save to disk.
"""

import streamlit as st
from typing import List

from persona.models import Persona, LoreEntry


def render_lorebook_editor(persona: Persona):
    """Render the lorebook entries editor tab.

    Allows adding, editing, and deleting lorebook entries.
    Modifications are made in-place on persona.lorebook.
    The caller (persona_editor) handles persisting to disk.
    """
    if not persona:
        st.info("Sélectionnez un persona pour éditer son lorebook.")
        return

    entries = persona.lorebook

    # Header with count + add button
    col_header, col_add = st.columns([3, 1])
    with col_header:
        st.markdown(f"### 📚 Lorebook ({len(entries)} entrée{'s' if len(entries) != 1 else ''})")
    with col_add:
        if st.button("➕ Nouvelle entrée", key="lore_add_new", use_container_width=True):
            # Add a blank entry at the top
            new_entry = LoreEntry(
                title="Nouvelle entrée",
                keywords=["keyword"],
                priority=5,
                content="Contenu de l'entrée...",
                enabled=True,
            )
            persona.lorebook.insert(0, new_entry)
            st.rerun()

    if not entries:
        st.info(
            "Aucune entrée dans le lorebook. "
            "Cliquez sur '➕ Nouvelle entrée' pour commencer."
        )
        return

    # Sort entries by priority (descending) for display
    indexed_entries = list(enumerate(entries))
    indexed_entries.sort(key=lambda x: x[1].priority, reverse=True)

    # Render each entry in an expander
    entries_to_delete = []

    for original_idx, entry in indexed_entries:
        display_status = "✅" if entry.enabled else "❌"
        expander_label = f"{display_status} [{entry.priority}] {entry.title}"

        with st.expander(expander_label, expanded=False):
            _render_entry_form(persona, original_idx, entry, entries_to_delete)

    # Process deletions (after rendering to avoid index issues)
    if entries_to_delete:
        # Delete in reverse order to keep indices valid
        for idx in sorted(entries_to_delete, reverse=True):
            if 0 <= idx < len(persona.lorebook):
                persona.lorebook.pop(idx)
        st.rerun()


def _render_entry_form(
    persona: Persona,
    idx: int,
    entry: LoreEntry,
    entries_to_delete: list,
):
    """Render the edit form for a single lorebook entry."""
    prefix = f"lore_{idx}"

    # Title
    new_title = st.text_input(
        "Titre",
        value=entry.title,
        key=f"{prefix}_title",
        max_chars=100,
    )

    # Keywords
    keywords_str = st.text_input(
        "Keywords (séparés par des virgules)",
        value=", ".join(entry.keywords),
        key=f"{prefix}_keywords",
        help="Les mots-clés déclenchent l'injection de cette entrée dans le contexte.",
    )

    # Priority + Enabled on same row
    col_pri, col_enabled = st.columns([2, 1])
    with col_pri:
        new_priority = st.number_input(
            "Priorité",
            min_value=0,
            max_value=10,
            value=entry.priority,
            key=f"{prefix}_priority",
            help="Plus haut = injecté en premier (0-10)",
        )
    with col_enabled:
        new_enabled = st.checkbox(
            "Activé",
            value=entry.enabled,
            key=f"{prefix}_enabled",
        )

    # Content
    new_content = st.text_area(
        "Contenu",
        value=entry.content,
        height=150,
        key=f"{prefix}_content",
    )

    # Action buttons
    col_save, col_delete = st.columns([1, 1])

    with col_save:
        if st.button("💾 Appliquer", key=f"{prefix}_apply", use_container_width=True):
            # Parse keywords
            new_keywords = [k.strip() for k in keywords_str.split(",") if k.strip()]

            if not new_keywords:
                st.error("Au moins un keyword est requis.")
                return
            if not new_content.strip():
                st.error("Le contenu ne peut pas être vide.")
                return

            # Update entry in-place
            entry.title = new_title.strip() or "Sans titre"
            entry.keywords = new_keywords
            entry.priority = new_priority
            entry.content = new_content
            entry.enabled = new_enabled

            st.success(f"Entrée '{entry.title}' mise à jour.")

    with col_delete:
        if st.button(
            "🗑️ Supprimer",
            key=f"{prefix}_delete",
            type="secondary",
            use_container_width=True,
        ):
            entries_to_delete.append(idx)

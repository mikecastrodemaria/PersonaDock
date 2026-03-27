"""Emotion/Avatar Image Manager for PersonaDock

Handles uploading, displaying, replacing and removing avatar images
for persona moods/emotions.

Image storage: data/avatars/{persona_id}/{mood_name}.{ext}
Paths in frontmatter: relative to DATA_DIR (e.g., avatars/luna_001/default.png)
"""

import shutil
import streamlit as st
from pathlib import Path
from typing import Optional, List

from config import (
    AVATARS_DIR,
    DATA_DIR,
    AVATAR_MAX_SIZE_MB,
    AVATAR_ALLOWED_EXTENSIONS,
    MOOD_LIST,
    MOOD_DISPLAY_NAMES,
)
from persona.models import Persona


# ---------------------------------------------------------------------------
# Image file I/O helpers
# ---------------------------------------------------------------------------

def _get_avatar_dir(persona_id: str) -> Path:
    """Get the avatar directory for a persona, creating it if needed."""
    avatar_dir = AVATARS_DIR / persona_id
    avatar_dir.mkdir(parents=True, exist_ok=True)
    return avatar_dir


def save_avatar_image(persona_id: str, mood_name: str, uploaded_file) -> str:
    """Save an uploaded image to disk.

    Args:
        persona_id: The persona's unique ID.
        mood_name: Mood identifier (e.g., "default", "neutre", "triste").
        uploaded_file: Streamlit UploadedFile object.

    Returns:
        Relative path string (from DATA_DIR), e.g. "avatars/luna_001/neutre.png"

    Raises:
        ValueError: If file is too large or has wrong extension.
    """
    # Validate extension
    ext = uploaded_file.name.rsplit(".", 1)[-1].lower() if "." in uploaded_file.name else ""
    if ext not in AVATAR_ALLOWED_EXTENSIONS:
        raise ValueError(
            f"Extension '.{ext}' non autorisée. "
            f"Formats acceptés : {', '.join(AVATAR_ALLOWED_EXTENSIONS)}"
        )

    # Validate size
    data = uploaded_file.read()
    size_mb = len(data) / (1024 * 1024)
    if size_mb > AVATAR_MAX_SIZE_MB:
        raise ValueError(
            f"Image trop volumineuse ({size_mb:.1f} MB). "
            f"Maximum : {AVATAR_MAX_SIZE_MB} MB"
        )

    # Write to disk
    avatar_dir = _get_avatar_dir(persona_id)
    # Always save as the original extension
    target_path = avatar_dir / f"{mood_name}.{ext}"

    # Remove any existing file with different extension for this mood
    for old_ext in AVATAR_ALLOWED_EXTENSIONS:
        old_file = avatar_dir / f"{mood_name}.{old_ext}"
        if old_file.exists() and old_file != target_path:
            old_file.unlink()

    target_path.write_bytes(data)

    # Return relative path
    return str(Path("avatars") / persona_id / f"{mood_name}.{ext}")


def remove_avatar_image(persona_id: str, mood_name: str) -> bool:
    """Remove an avatar image from disk.

    Returns True if a file was deleted, False if none found.
    """
    avatar_dir = AVATARS_DIR / persona_id
    if not avatar_dir.exists():
        return False

    deleted = False
    for ext in AVATAR_ALLOWED_EXTENSIONS:
        img_file = avatar_dir / f"{mood_name}.{ext}"
        if img_file.exists():
            img_file.unlink()
            deleted = True

    return deleted


def get_avatar_path(persona: Persona, mood_name: str) -> Optional[Path]:
    """Resolve the absolute path to a mood's avatar image.

    Checks the persona's avatar dict first, then falls back to scanning disk.
    Returns None if no image exists.
    """
    # Check in persona metadata
    if mood_name == "default":
        rel_path = persona.avatar.get("default")
    else:
        rel_path = persona.avatar.get("moods", {}).get(mood_name)

    if rel_path:
        abs_path = DATA_DIR / rel_path
        if abs_path.exists():
            return abs_path

    # Fallback: scan disk for any matching file
    avatar_dir = AVATARS_DIR / persona.id
    if avatar_dir.exists():
        for ext in AVATAR_ALLOWED_EXTENSIONS:
            candidate = avatar_dir / f"{mood_name}.{ext}"
            if candidate.exists():
                return candidate

    return None


def get_existing_moods(persona: Persona) -> List[str]:
    """Get list of mood names that have images on disk."""
    avatar_dir = AVATARS_DIR / persona.id
    if not avatar_dir.exists():
        return []

    moods = []
    for mood in MOOD_LIST:
        for ext in AVATAR_ALLOWED_EXTENSIONS:
            if (avatar_dir / f"{mood}.{ext}").exists():
                moods.append(mood)
                break
    return moods


def get_available_moods(persona: Persona) -> List[str]:
    """Get moods that DON'T have an image yet (available for adding)."""
    existing = set(get_existing_moods(persona))
    return [m for m in MOOD_LIST if m not in existing]


def copy_avatar_directory(source_persona_id: str, target_persona_id: str):
    """Copy all avatar images from one persona to another (for duplication)."""
    source_dir = AVATARS_DIR / source_persona_id
    target_dir = AVATARS_DIR / target_persona_id

    if source_dir.exists() and any(source_dir.iterdir()):
        if target_dir.exists():
            shutil.rmtree(target_dir)
        shutil.copytree(source_dir, target_dir)


def delete_avatar_directory(persona_id: str):
    """Delete the entire avatar directory for a persona."""
    avatar_dir = AVATARS_DIR / persona_id
    if avatar_dir.exists():
        shutil.rmtree(avatar_dir)


# ---------------------------------------------------------------------------
# Streamlit UI rendering
# ---------------------------------------------------------------------------

def render_emotion_manager(persona: Persona):
    """Render the emotion/avatar image manager tab.

    Allows uploading, previewing, replacing and deleting avatar images.
    Modifies persona.avatar in-place (caller must save).
    """
    if not persona:
        st.info("Sélectionnez un persona pour gérer ses images.")
        return

    st.markdown("### 🖼️ Avatar par défaut")
    _render_default_avatar(persona)

    st.markdown("---")
    st.markdown("### 😊 Images d'émotions")
    _render_mood_grid(persona)

    st.markdown("---")
    st.markdown("### ➕ Ajouter une émotion")
    _render_add_mood_form(persona)


def _render_default_avatar(persona: Persona):
    """Render the default avatar section: preview + upload + remove."""
    col_preview, col_actions = st.columns([1, 2])

    with col_preview:
        default_path = get_avatar_path(persona, "default")
        if default_path:
            st.image(str(default_path), width=180, caption="Avatar actuel")
        else:
            st.markdown(
                '<div style="width:180px;height:180px;border:2px dashed #555;'
                'border-radius:12px;display:flex;align-items:center;'
                'justify-content:center;color:#888;font-size:48px;">🎭</div>',
                unsafe_allow_html=True,
            )
            st.caption("Aucun avatar")

    with col_actions:
        uploaded = st.file_uploader(
            "Changer l'avatar par défaut",
            type=AVATAR_ALLOWED_EXTENSIONS,
            key="upload_default_avatar",
        )
        if uploaded:
            try:
                rel_path = save_avatar_image(persona.id, "default", uploaded)
                persona.avatar["default"] = rel_path
                st.success("Avatar mis à jour !")
                st.rerun()
            except ValueError as e:
                st.error(str(e))

        if get_avatar_path(persona, "default"):
            if st.button("🗑️ Supprimer l'avatar", key="remove_default_avatar"):
                remove_avatar_image(persona.id, "default")
                persona.avatar["default"] = None
                st.success("Avatar supprimé.")
                st.rerun()


def _render_mood_grid(persona: Persona):
    """Render a grid of existing mood images with replace/remove actions."""
    existing_moods = get_existing_moods(persona)

    if not existing_moods:
        st.info("Aucune image d'émotion. Utilisez le formulaire ci-dessous pour en ajouter.")
        return

    st.caption(f"{len(existing_moods)} émotion(s) configurée(s)")

    # Display in a 4-column grid
    cols_per_row = 4
    for i in range(0, len(existing_moods), cols_per_row):
        cols = st.columns(cols_per_row)
        for j, col in enumerate(cols):
            idx = i + j
            if idx >= len(existing_moods):
                break

            mood = existing_moods[idx]
            display_name = MOOD_DISPLAY_NAMES.get(mood, mood)
            img_path = get_avatar_path(persona, mood)

            with col:
                if img_path:
                    st.image(str(img_path), width=128, caption=display_name)
                else:
                    st.markdown(f"**{display_name}**")
                    st.caption("Image manquante")

                # Replace button with file uploader
                replace_file = st.file_uploader(
                    "Remplacer",
                    type=AVATAR_ALLOWED_EXTENSIONS,
                    key=f"replace_mood_{mood}",
                    label_visibility="collapsed",
                )
                if replace_file:
                    try:
                        rel_path = save_avatar_image(persona.id, mood, replace_file)
                        persona.avatar.setdefault("moods", {})[mood] = rel_path
                        st.success(f"{display_name} remplacé !")
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))

                if st.button("🗑️", key=f"remove_mood_{mood}", help=f"Supprimer {display_name}"):
                    remove_avatar_image(persona.id, mood)
                    persona.avatar.get("moods", {}).pop(mood, None)
                    st.success(f"{display_name} supprimé.")
                    st.rerun()


def _render_add_mood_form(persona: Persona):
    """Render the form to add a new mood image."""
    available = get_available_moods(persona)

    if not available:
        st.success("Toutes les 24 émotions ont une image ! 🎉")
        return

    col_select, col_upload = st.columns([1, 2])

    with col_select:
        display_options = [MOOD_DISPLAY_NAMES.get(m, m) for m in available]
        selected_idx = st.selectbox(
            "Choisir l'émotion",
            range(len(available)),
            format_func=lambda i: display_options[i],
            key="add_mood_select",
        )
        selected_mood = available[selected_idx]

    with col_upload:
        new_file = st.file_uploader(
            "Image pour cette émotion",
            type=AVATAR_ALLOWED_EXTENSIONS,
            key="add_mood_upload",
        )

    if new_file and st.button("➕ Ajouter cette émotion", key="add_mood_confirm"):
        try:
            rel_path = save_avatar_image(persona.id, selected_mood, new_file)
            persona.avatar.setdefault("moods", {})[selected_mood] = rel_path
            st.success(f"{MOOD_DISPLAY_NAMES.get(selected_mood, selected_mood)} ajouté !")
            st.rerun()
        except ValueError as e:
            st.error(str(e))

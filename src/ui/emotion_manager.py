"""Emotion/Avatar Image Manager for PersonaDock

Handles uploading, displaying, replacing and removing avatar images
for persona moods/emotions.

Image storage: data/avatars/{persona_id}/{mood_name}.{ext}
Paths in frontmatter: relative to DATA_DIR (e.g., avatars/luna_001/default.png)
"""

import shutil
import io
import streamlit as st
from pathlib import Path
from typing import Optional, List
from PIL import Image

import re
from config import (
    AVATARS_DIR,
    DATA_DIR,
    AVATAR_MAX_SIZE_MB,
    AVATAR_ALLOWED_EXTENSIONS,
    AVATAR_TARGET_SIZE,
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
    """Save an uploaded image to disk, auto-resized to AVATAR_TARGET_SIZE.

    Images are resized to 512×512 using high-quality Lanczos resampling.
    JPG/JPEG are saved with 85% quality for optimal size.
    GIF files are kept as-is (may be animated).
    PNG/WebP are saved normally.

    Args:
        persona_id: The persona's unique ID.
        mood_name: Mood identifier (e.g., "default", "neutre", "triste").
        uploaded_file: Streamlit UploadedFile object.

    Returns:
        Relative path string (from DATA_DIR), e.g. "avatars/luna_001/neutre.jpg"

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

    # Validate size (before resize)
    data = uploaded_file.read()
    size_mb = len(data) / (1024 * 1024)
    if size_mb > AVATAR_MAX_SIZE_MB:
        raise ValueError(
            f"Image trop volumineuse ({size_mb:.1f} MB). "
            f"Maximum : {AVATAR_MAX_SIZE_MB} MB"
        )

    # Prepare avatar directory
    avatar_dir = _get_avatar_dir(persona_id)

    # Remove any existing file with different extension for this mood
    for old_ext in AVATAR_ALLOWED_EXTENSIONS:
        old_file = avatar_dir / f"{mood_name}.{old_ext}"
        if old_file.exists():
            old_file.unlink()

    # GIF: save as-is (may be animated, Pillow loses animation on resize)
    if ext == "gif":
        target_path = avatar_dir / f"{mood_name}.gif"
        target_path.write_bytes(data)
        return str(Path("avatars") / persona_id / f"{mood_name}.gif")

    # Open, resize, and save optimized
    img = Image.open(io.BytesIO(data))

    # Convert RGBA to RGB for JPG (no alpha channel support)
    if ext in ("jpg", "jpeg") and img.mode in ("RGBA", "P"):
        img = img.convert("RGB")

    # Resize to target size with high-quality resampling
    target_w, target_h = AVATAR_TARGET_SIZE
    if img.size != (target_w, target_h):
        img = img.resize((target_w, target_h), Image.LANCZOS)

    # Save with format-appropriate settings
    target_path = avatar_dir / f"{mood_name}.{ext}"

    if ext in ("jpg", "jpeg"):
        img.save(target_path, "JPEG", quality=85, optimize=True)
    elif ext == "png":
        img.save(target_path, "PNG", optimize=True)
    elif ext == "webp":
        img.save(target_path, "WEBP", quality=85)
    else:
        img.save(target_path)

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


def detect_mood_from_filename(filename: str) -> Optional[str]:
    """Detect a mood name from a filename.

    Supports patterns like:
      - NEXUS-7-neutre.jpg → neutre
      - nexus_calme.png → calme
      - en_colere.jpg → en_colere
      - persona-en_colere.webp → en_colere
      - enthousiaste.jpg → enthousiaste

    Checks compound moods first (e.g., en_colere) before single-word moods.
    Case-insensitive matching.
    """
    # Remove extension
    name = filename.rsplit(".", 1)[0] if "." in filename else filename
    name_lower = name.lower()

    # Sort moods by length descending so compound moods match first (en_colere before calme)
    sorted_moods = sorted(MOOD_LIST, key=len, reverse=True)

    for mood in sorted_moods:
        # Check if mood appears at the end after a separator (-, _, or start of string)
        # Pattern: (^|[-_])mood_name$
        pattern = r"(^|[-_])" + re.escape(mood) + r"$"
        if re.search(pattern, name_lower):
            return mood

    return None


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
    st.markdown("### 📦 Batch Upload")
    _render_batch_upload(persona)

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


def _render_batch_upload(persona: Persona):
    """Render batch upload: drop multiple files, auto-detect mood from filename.

    Expected naming: {anything}-{mood}.{ext} or {anything}_{mood}.{ext}
    Examples: NEXUS-7-neutre.jpg, avatar_calme.png, enthousiaste.webp
    """
    st.caption(
        "Uploadez plusieurs images d'un coup. Le nom de fichier doit contenir "
        "l'émotion : `persona-neutre.jpg`, `calme.png`, `en_colere.webp`, etc."
    )

    # Show naming reference in an expander
    with st.expander("📋 Noms d'émotions reconnus", expanded=False):
        mood_names = ", ".join(f"`{m}`" for m in MOOD_LIST)
        st.markdown(f"**24 émotions :** {mood_names}")
        st.markdown(
            "**Exemples de noms valides :**\n"
            "- `NEXUS-7-neutre.jpg` → 😐 Neutre\n"
            "- `avatar_enthousiaste.png` → 🤩 Enthousiaste\n"
            "- `en_colere.webp` → 😡 En colère\n"
            "- `melancolique.jpg` → 🥀 Mélancolique"
        )

    # Use a counter in session_state to reset the file uploader after import
    if "batch_upload_counter" not in st.session_state:
        st.session_state.batch_upload_counter = 0

    batch_files = st.file_uploader(
        "Sélectionner les images",
        type=AVATAR_ALLOWED_EXTENSIONS,
        accept_multiple_files=True,
        key=f"batch_mood_upload_{st.session_state.batch_upload_counter}",
    )

    if not batch_files:
        return

    # Analyze files: detect moods, show preview table
    results = []
    for f in batch_files:
        mood = detect_mood_from_filename(f.name)
        display = MOOD_DISPLAY_NAMES.get(mood, "❌ Non reconnu") if mood else "❌ Non reconnu"
        results.append({"file": f, "filename": f.name, "mood": mood, "display": display})

    # Show detection results
    detected = [r for r in results if r["mood"]]
    undetected = [r for r in results if not r["mood"]]

    if detected:
        st.markdown(f"**✅ {len(detected)} image(s) reconnue(s) :**")
        for r in detected:
            st.markdown(f"- `{r['filename']}` → {r['display']}")

    if undetected:
        st.warning(f"**⚠️ {len(undetected)} image(s) non reconnue(s) :**")
        for r in undetected:
            st.markdown(f"- `{r['filename']}` — émotion non détectée dans le nom")

    # Check for duplicates (same mood detected from multiple files)
    mood_counts = {}
    for r in detected:
        mood_counts.setdefault(r["mood"], []).append(r["filename"])
    duplicates = {m: files for m, files in mood_counts.items() if len(files) > 1}
    if duplicates:
        st.warning("**⚠️ Doublons détectés** (seul le dernier fichier sera utilisé) :")
        for mood, files in duplicates.items():
            st.markdown(f"- {MOOD_DISPLAY_NAMES.get(mood, mood)} : {', '.join(f'`{f}`' for f in files)}")

    # Check for moods that already exist (will be overwritten)
    existing = set(get_existing_moods(persona))
    overwrites = [r for r in detected if r["mood"] in existing]
    if overwrites:
        st.info(
            f"ℹ️ {len(overwrites)} émotion(s) existante(s) seront remplacées : "
            + ", ".join(MOOD_DISPLAY_NAMES.get(r["mood"], r["mood"]) for r in overwrites)
        )

    if not detected:
        st.error("Aucune émotion détectée. Vérifiez les noms de fichiers.")
        return

    # Import button
    if st.button(
        f"📦 Importer {len(detected)} émotion(s)",
        key="batch_import_confirm",
        type="primary",
    ):
        success_count = 0
        error_count = 0

        progress = st.progress(0, text="Import en cours...")
        for i, r in enumerate(detected):
            try:
                r["file"].seek(0)  # Reset file pointer
                rel_path = save_avatar_image(persona.id, r["mood"], r["file"])
                persona.avatar.setdefault("moods", {})[r["mood"]] = rel_path
                success_count += 1
            except ValueError as e:
                st.error(f"❌ `{r['filename']}` : {e}")
                error_count += 1
            progress.progress((i + 1) / len(detected), text=f"{i + 1}/{len(detected)}")

        progress.empty()

        if success_count:
            st.success(f"✅ {success_count} émotion(s) importée(s) avec succès !")
        if error_count:
            st.warning(f"⚠️ {error_count} erreur(s) lors de l'import.")

        # Bump counter to reset the file uploader widget (clears file list)
        st.session_state.batch_upload_counter += 1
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

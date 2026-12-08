"""Media manager for chat attachments (vision images and audio clips).

Stores media files on disk under ``data/media/{conversation_id}/`` so that
SQLite only keeps lightweight relative paths in ``messages.metadata_json``.
"""

import base64
import io
import shutil
import uuid
from pathlib import Path
from typing import Dict, Optional
from PIL import Image, ImageOps

from config import (
    DATA_DIR,
    MEDIA_DIR,
    CHAT_IMAGE_MAX_DIM,
    CHAT_IMAGE_MAX_SIZE_MB,
    CHAT_IMAGE_ALLOWED_EXTENSIONS,
)
from .logger import get_logger

_log = get_logger(__name__)


def _get_conversation_media_dir(conversation_id: str) -> Path:
    """Return (and create if needed) the media directory for a conversation."""
    safe_id = Path(conversation_id).name
    media_dir = MEDIA_DIR / safe_id
    media_dir.mkdir(parents=True, exist_ok=True)
    return media_dir


def save_chat_image(
    conversation_id: str,
    uploaded_file,
    max_dim: int = CHAT_IMAGE_MAX_DIM,
) -> Dict[str, object]:
    """Validate, orient, resize, and persist a chat image attachment.

    Converts WebP/exotic modes into JPEG (opaque) or PNG (alpha) so every
    Ollama vision runner (MLX, llama.cpp, GGML) accepts the payload reliably.

    Args:
        conversation_id: ID of the active conversation.
        uploaded_file: Streamlit UploadedFile (or file-like with ``.name`` and ``.read()``).
        max_dim: Maximum width or height in pixels.

    Returns:
        Dict with keys ``rel_path``, ``abs_path``, ``base64``, ``filename``,
        ``width``, ``height``.

    Raises:
        ValueError: If extension, size, or image content is invalid.
    """
    original_name = getattr(uploaded_file, "name", "image.png") or "image.png"
    ext = original_name.rsplit(".", 1)[-1].lower() if "." in original_name else ""
    if ext not in CHAT_IMAGE_ALLOWED_EXTENSIONS:
        raise ValueError(
            f"Format '.{ext}' non supporté. Formats acceptés : "
            f"{', '.join(CHAT_IMAGE_ALLOWED_EXTENSIONS)}"
        )

    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)
    raw_bytes = uploaded_file.read()
    size_mb = len(raw_bytes) / (1024 * 1024)
    if size_mb > CHAT_IMAGE_MAX_SIZE_MB:
        raise ValueError(
            f"Image '{original_name}' trop volumineuse ({size_mb:.1f} Mo, "
            f"max {CHAT_IMAGE_MAX_SIZE_MB} Mo)."
        )

    try:
        img = Image.open(io.BytesIO(raw_bytes))
        img = ImageOps.exif_transpose(img)
    except Exception as e:
        raise ValueError(f"Impossible de lire l'image '{original_name}': {e}") from e

    # Resize proportionally if larger than max_dim
    if max(img.size) > max_dim:
        img.thumbnail((max_dim, max_dim), Image.LANCZOS)

    has_alpha = img.mode in ("RGBA", "LA") or (
        img.mode == "P" and "transparency" in img.info
    )

    out_buf = io.BytesIO()
    if has_alpha:
        if img.mode != "RGBA":
            img = img.convert("RGBA")
        out_ext = "png"
        img.save(out_buf, format="PNG", optimize=True)
    else:
        if img.mode != "RGB":
            img = img.convert("RGB")
        out_ext = "jpg"
        img.save(out_buf, format="JPEG", quality=88, optimize=True)

    processed_bytes = out_buf.getvalue()
    media_dir = _get_conversation_media_dir(conversation_id)
    filename = f"img_{uuid.uuid4().hex[:12]}.{out_ext}"
    target_path = media_dir / filename
    target_path.write_bytes(processed_bytes)

    rel_path = str(Path("media") / Path(conversation_id).name / filename)
    b64_data = base64.b64encode(processed_bytes).decode("utf-8")

    _log.debug(
        f"Saved chat image {rel_path} ({img.size[0]}x{img.size[1]}, "
        f"{len(processed_bytes) // 1024} KB)"
    )

    return {
        "rel_path": rel_path,
        "abs_path": str(target_path),
        "base64": b64_data,
        "filename": original_name,
        "width": img.size[0],
        "height": img.size[1],
    }


def save_chat_audio(
    conversation_id: str,
    audio_bytes: bytes,
    ext: str = "wav",
    prefix: str = "aud",
) -> str:
    """Persist an audio clip (synthesized TTS or user voice input) to disk.

    Args:
        conversation_id: ID of the active conversation.
        audio_bytes: Raw audio bytes.
        ext: File extension (default ``wav``).
        prefix: Filename prefix (``aud`` for assistant TTS, ``usr`` for user recording).

    Returns:
        Relative path string (from ``DATA_DIR``), e.g. ``media/{conv_id}/aud_xxx.wav``.
    """
    clean_ext = ext.lstrip(".").lower() or "wav"
    media_dir = _get_conversation_media_dir(conversation_id)
    filename = f"{prefix}_{uuid.uuid4().hex[:12]}.{clean_ext}"
    target_path = media_dir / filename
    target_path.write_bytes(audio_bytes)

    rel_path = str(Path("media") / Path(conversation_id).name / filename)
    _log.debug(f"Saved chat audio {rel_path} ({len(audio_bytes) // 1024} KB)")
    return rel_path


def resolve_media_path(rel_path: str) -> Optional[Path]:
    """Resolve a relative media path to an existing absolute ``Path``.

    Returns ``None`` if the path does not exist or escapes ``DATA_DIR``.
    """
    if not rel_path:
        return None
    try:
        candidate = (DATA_DIR / rel_path).resolve()
        data_root = DATA_DIR.resolve()
        if data_root not in candidate.parents and candidate != data_root:
            return None
        return candidate if candidate.exists() else None
    except OSError:
        return None


def load_image_base64(rel_path: str) -> Optional[str]:
    """Read a persisted media file and return its base64 string, or ``None``."""
    abs_path = resolve_media_path(rel_path)
    if not abs_path:
        return None
    try:
        return base64.b64encode(abs_path.read_bytes()).decode("utf-8")
    except OSError as e:
        _log.warning(f"Cannot read media file {rel_path}: {e}")
        return None


def delete_conversation_media(conversation_id: str) -> None:
    """Delete all stored media files belonging to a conversation."""
    if not conversation_id:
        return
    media_dir = MEDIA_DIR / Path(conversation_id).name
    if media_dir.exists():
        try:
            shutil.rmtree(media_dir)
            _log.debug(f"Deleted media directory for conversation {conversation_id}")
        except OSError as e:
            _log.warning(f"Failed to delete media dir {media_dir}: {e}")

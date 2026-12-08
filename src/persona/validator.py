"""Validation for persona frontmatter and data"""

from datetime import datetime
from pathlib import Path
from typing import Dict, Any
from core.exceptions import PersonaValidationError


def validate_persona_frontmatter(metadata: Dict[str, Any], file_path: Path = None) -> Dict[str, Any]:
    """
    Validate persona frontmatter metadata

    Args:
        metadata: Frontmatter metadata dict
        file_path: Optional file path for error messages

    Returns:
        Validated metadata dict

    Raises:
        PersonaValidationError: If validation fails
    """
    file_info = f" in {file_path}" if file_path else ""

    # Required fields
    required_fields = ['id', 'name']
    for field in required_fields:
        if field not in metadata:
            raise PersonaValidationError(
                f"Missing required field '{field}'{file_info}"
            )
        if not metadata[field]:
            raise PersonaValidationError(
                f"Field '{field}' cannot be empty{file_info}"
            )

    # Validate ID format (alphanumeric + underscore + dash)
    persona_id = metadata['id']
    if not isinstance(persona_id, str):
        raise PersonaValidationError(f"ID must be a string{file_info}")

    import re
    if not re.match(r'^[a-zA-Z0-9_-]+$', persona_id):
        raise PersonaValidationError(
            f"ID '{persona_id}' contains invalid characters. "
            f"Use only letters, numbers, underscores, and dashes{file_info}"
        )

    # Validate name
    name = metadata['name']
    if not isinstance(name, str):
        raise PersonaValidationError(f"Name must be a string{file_info}")
    if len(name) > 100:
        raise PersonaValidationError(
            f"Name too long (max 100 characters){file_info}"
        )

    # Validate type (if present)
    if 'type' in metadata:
        valid_types = ['roleplay', 'assistant', 'narrator', 'custom']
        if metadata['type'] not in valid_types:
            raise PersonaValidationError(
                f"Invalid type '{metadata['type']}'. "
                f"Must be one of: {', '.join(valid_types)}{file_info}"
            )

    # Validate temperature
    if 'temperature' in metadata:
        temp = metadata['temperature']
        if not isinstance(temp, (int, float)):
            raise PersonaValidationError(
                f"Temperature must be a number{file_info}"
            )
        if not 0.0 <= temp <= 2.0:
            raise PersonaValidationError(
                f"Temperature {temp} out of range (must be 0.0-2.0){file_info}"
            )

    # Validate top_p
    if 'top_p' in metadata:
        top_p = metadata['top_p']
        if not isinstance(top_p, (int, float)):
            raise PersonaValidationError(
                f"top_p must be a number{file_info}"
            )
        if not 0.0 <= top_p <= 1.0:
            raise PersonaValidationError(
                f"top_p {top_p} out of range (must be 0.0-1.0){file_info}"
            )

    # Validate created_at (if present, convert to datetime)
    if 'created_at' in metadata and metadata['created_at']:
        created_at = metadata['created_at']
        if isinstance(created_at, str):
            try:
                metadata['created_at'] = datetime.fromisoformat(created_at)
            except ValueError:
                raise PersonaValidationError(
                    f"Invalid created_at format '{created_at}'. "
                    f"Use ISO format: YYYY-MM-DDTHH:MM:SSZ{file_info}"
                )
        elif not isinstance(created_at, datetime):
            raise PersonaValidationError(
                f"created_at must be a datetime or ISO string{file_info}"
            )

    # Validate version
    if 'version' in metadata:
        version = metadata['version']
        if not isinstance(version, (str, float, int)):
            raise PersonaValidationError(
                f"Version must be a string or number{file_info}"
            )
        metadata['version'] = str(version)

    # Validate avatar structure (if present)
    if 'avatar' in metadata:
        avatar = metadata['avatar']
        if not isinstance(avatar, dict):
            raise PersonaValidationError(
                f"Avatar must be a dict{file_info}"
            )
        # Ensure default and moods keys exist
        if 'default' not in avatar:
            avatar['default'] = None
        if 'moods' not in avatar:
            avatar['moods'] = {}
        elif not isinstance(avatar['moods'], dict):
            raise PersonaValidationError(
                f"Avatar moods must be a dict{file_info}"
            )

    # Validate mood_detection (if present)
    if 'mood_detection' in metadata:
        mood_detection = metadata['mood_detection']
        if not isinstance(mood_detection, dict):
            raise PersonaValidationError(
                f"mood_detection must be a dict{file_info}"
            )

        # Validate sensitivity
        if 'sensitivity' in mood_detection:
            sensitivity = mood_detection['sensitivity']
            if not isinstance(sensitivity, (int, float)):
                raise PersonaValidationError(
                    f"mood_detection.sensitivity must be a number{file_info}"
                )
            if not 0.0 <= sensitivity <= 1.0:
                raise PersonaValidationError(
                    f"mood_detection.sensitivity must be between 0.0 and 1.0{file_info}"
                )

        # Validate update_frequency
        if 'update_frequency' in mood_detection:
            freq = mood_detection['update_frequency']
            if not isinstance(freq, int):
                raise PersonaValidationError(
                    f"mood_detection.update_frequency must be an integer{file_info}"
                )
            if freq < 1:
                raise PersonaValidationError(
                    f"mood_detection.update_frequency must be >= 1{file_info}"
                )

    # Validate voice config (if present)
    if 'voice' in metadata and metadata['voice'] is not None:
        voice = metadata['voice']
        if not isinstance(voice, dict):
            raise PersonaValidationError(
                f"voice must be a dict{file_info}"
            )
        if 'voice' in voice and voice['voice'] is not None and not isinstance(voice['voice'], str):
            raise PersonaValidationError(
                f"voice.voice must be a string{file_info}"
            )

    return metadata


def validate_persona_id_unique(persona_id: str, existing_ids: list, exclude: str = None):
    """
    Check if persona ID is unique

    Args:
        persona_id: ID to check
        existing_ids: List of existing persona IDs
        exclude: Optional ID to exclude from check (for updates)

    Raises:
        PersonaValidationError: If ID is not unique
    """
    if exclude and persona_id == exclude:
        return

    if persona_id in existing_ids:
        raise PersonaValidationError(
            f"Persona ID '{persona_id}' already exists. "
            f"Please choose a unique ID."
        )

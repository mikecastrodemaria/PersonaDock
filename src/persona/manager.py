"""Persona management - CRUD operations"""

import json
import uuid
import shutil
from pathlib import Path
from typing import List, Optional, Dict
from datetime import datetime
from .parser import PersonaParser
from .models import Persona, LoreEntry
from .validator import validate_persona_id_unique
from core.exceptions import PersonaNotFoundError, PersonaValidationError
from config import AVATARS_DIR


class PersonaManager:
    """Manage persona creation, loading, and updates"""

    def __init__(self, personas_dir: Path):
        """
        Initialize persona manager

        Args:
            personas_dir: Directory containing persona .md files
        """
        self.personas_dir = personas_dir
        self.templates_dir = personas_dir / "templates"
        self._cache: Dict[str, Persona] = {}

        # Ensure directories exist
        self.personas_dir.mkdir(parents=True, exist_ok=True)
        self.templates_dir.mkdir(parents=True, exist_ok=True)

    def list_personas(self, include_cache: bool = True) -> List[Persona]:
        """
        List all available personas

        Args:
            include_cache: If True, use cached personas if available

        Returns:
            List of Persona objects, sorted by name
        """
        personas = []

        # Scan directory for .md files
        for md_file in self.personas_dir.glob("*.md"):
            # Skip templates directory
            if self.templates_dir in md_file.parents:
                continue

            try:
                # Check cache first
                if include_cache and md_file.name in self._cache:
                    # Verify file hasn't been modified
                    cached = self._cache[md_file.name]
                    current_mtime = datetime.fromtimestamp(md_file.stat().st_mtime)

                    if cached.last_modified == current_mtime:
                        personas.append(cached)
                        continue

                # Parse file
                persona = PersonaParser.parse_file(md_file)
                personas.append(persona)

                # Update cache
                self._cache[md_file.name] = persona

            except Exception as e:
                print(f"Warning: Error loading persona from {md_file}: {e}")
                continue

        # Sort by name
        personas.sort(key=lambda p: p.name.lower())

        return personas

    def get_persona(self, persona_id: str) -> Persona:
        """
        Get a specific persona by ID

        Args:
            persona_id: Persona ID to find

        Returns:
            Persona object

        Raises:
            PersonaNotFoundError: If persona not found
        """
        # Search in all personas
        personas = self.list_personas()

        for persona in personas:
            if persona.id == persona_id:
                return persona

        raise PersonaNotFoundError(f"Persona '{persona_id}' not found")

    def get_persona_by_name(self, name: str) -> Optional[Persona]:
        """
        Get persona by name (case-insensitive)

        Args:
            name: Persona name to find

        Returns:
            Persona object or None if not found
        """
        personas = self.list_personas()
        name_lower = name.lower()

        for persona in personas:
            if persona.name.lower() == name_lower:
                return persona

        return None

    def create_persona_from_template(
        self,
        template_name: str,
        new_name: str,
        new_id: Optional[str] = None
    ) -> Persona:
        """
        Create a new persona from a template

        Args:
            template_name: Template file name (without .md)
            new_name: Name for the new persona
            new_id: Optional custom ID (auto-generated if not provided)

        Returns:
            Created Persona object

        Raises:
            FileNotFoundError: If template not found
            PersonaValidationError: If ID already exists
        """
        # Find template
        template_path = self.templates_dir / f"{template_name}.md"
        if not template_path.exists():
            raise FileNotFoundError(
                f"Template '{template_name}' not found. "
                f"Available templates: {self.list_templates()}"
            )

        # Load template
        persona = PersonaParser.parse_file(template_path)

        # Generate new ID if not provided
        if new_id is None:
            new_id = self._generate_id(new_name)

        # Check ID uniqueness
        existing_ids = [p.id for p in self.list_personas()]
        validate_persona_id_unique(new_id, existing_ids)

        # Update persona
        persona.id = new_id
        persona.name = new_name
        persona.created_at = datetime.now()
        persona.file_path = self.personas_dir / f"{new_id}.md"

        # Save
        PersonaParser.save_file(persona, persona.file_path)

        # Clear cache
        self._cache.clear()

        return persona

    def create_persona(
        self,
        name: str,
        persona_id: Optional[str] = None,
        system_prompt: str = "",
        **kwargs
    ) -> Persona:
        """
        Create a new persona from scratch

        Args:
            name: Persona name
            persona_id: Optional custom ID
            system_prompt: System prompt
            **kwargs: Additional persona fields

        Returns:
            Created Persona object

        Raises:
            PersonaValidationError: If validation fails
        """
        # Generate ID if not provided
        if persona_id is None:
            persona_id = self._generate_id(name)

        # Check uniqueness
        existing_ids = [p.id for p in self.list_personas()]
        validate_persona_id_unique(persona_id, existing_ids)

        # Create persona object
        persona = Persona(
            id=persona_id,
            name=name,
            system_prompt=system_prompt,
            created_at=datetime.now(),
            file_path=self.personas_dir / f"{persona_id}.md",
            **kwargs
        )

        # Save
        PersonaParser.save_file(persona, persona.file_path)

        # Clear cache
        self._cache.clear()

        return persona

    def update_persona(self, persona: Persona) -> None:
        """
        Update an existing persona

        Args:
            persona: Persona object with updated data

        Raises:
            PersonaNotFoundError: If persona file doesn't exist
        """
        if not persona.file_path or not persona.file_path.exists():
            raise PersonaNotFoundError(
                f"Persona file not found: {persona.file_path}"
            )

        # Save
        PersonaParser.save_file(persona, persona.file_path)

        # Clear cache
        self._cache.clear()

    def delete_persona(self, persona_id: str) -> None:
        """
        Delete a persona

        Args:
            persona_id: ID of persona to delete

        Raises:
            PersonaNotFoundError: If persona not found
        """
        persona = self.get_persona(persona_id)

        if persona.file_path and persona.file_path.exists():
            persona.file_path.unlink()

        # Clean up avatar directory
        avatar_dir = AVATARS_DIR / persona_id
        if avatar_dir.exists():
            shutil.rmtree(avatar_dir)

        # Clear cache
        self._cache.clear()

    def duplicate_persona(
        self,
        persona_id: str,
        new_name: str,
        new_id: Optional[str] = None
    ) -> Persona:
        """
        Duplicate an existing persona

        Args:
            persona_id: ID of persona to duplicate
            new_name: Name for the duplicate
            new_id: Optional custom ID

        Returns:
            Duplicated Persona object
        """
        # Load original
        original = self.get_persona(persona_id)

        # Generate new ID
        if new_id is None:
            new_id = self._generate_id(new_name)

        # Check uniqueness
        existing_ids = [p.id for p in self.list_personas()]
        validate_persona_id_unique(new_id, existing_ids)

        # Create copy
        duplicate = Persona(
            id=new_id,
            name=new_name,
            type=original.type,
            model_preference=original.model_preference,
            temperature=original.temperature,
            top_p=original.top_p,
            created_at=datetime.now(),
            version=original.version,
            avatar=original.avatar.copy(),
            mood_detection=original.mood_detection.copy(),
            voice=original.voice.copy(),
            identity=original.identity,
            system_prompt=original.system_prompt,
            style_guidelines=original.style_guidelines,
            lorebook=original.lorebook.copy(),  # Shallow copy of list
            authors_note=original.authors_note,
            scenario=original.scenario,
            file_path=self.personas_dir / f"{new_id}.md"
        )

        # Copy avatar directory if it exists
        source_avatar_dir = AVATARS_DIR / persona_id
        if source_avatar_dir.exists() and any(source_avatar_dir.iterdir()):
            target_avatar_dir = AVATARS_DIR / new_id
            shutil.copytree(source_avatar_dir, target_avatar_dir)

            # Update avatar paths in duplicate
            if duplicate.avatar.get("default"):
                ext = duplicate.avatar["default"].rsplit(".", 1)[-1]
                duplicate.avatar["default"] = f"avatars/{new_id}/default.{ext}"
            new_moods = {}
            for mood_name, mood_path in duplicate.avatar.get("moods", {}).items():
                ext = mood_path.rsplit(".", 1)[-1]
                new_moods[mood_name] = f"avatars/{new_id}/{mood_name}.{ext}"
            duplicate.avatar["moods"] = new_moods

        # Save
        PersonaParser.save_file(duplicate, duplicate.file_path)

        # Clear cache
        self._cache.clear()

        return duplicate

    def list_templates(self) -> List[str]:
        """
        List available persona templates

        Returns:
            List of template names (without .md extension)
        """
        templates = []
        for md_file in self.templates_dir.glob("*.md"):
            templates.append(md_file.stem)
        return sorted(templates)

    def _generate_id(self, name: str) -> str:
        """
        Generate a unique persona ID from name

        Args:
            name: Persona name

        Returns:
            Generated ID (lowercase, underscores, with UUID suffix)
        """
        # Convert name to ID format
        base_id = name.lower()
        base_id = base_id.replace(' ', '_')
        base_id = ''.join(c for c in base_id if c.isalnum() or c == '_')

        # Add UUID suffix for uniqueness
        unique_suffix = str(uuid.uuid4())[:8]
        return f"{base_id}_{unique_suffix}"

    def export_persona(self, persona_id: str, format: str = "json") -> dict:
        """Export a persona as a dictionary (JSON-serializable).

        Args:
            persona_id: ID of the persona to export
            format: Export format hint ("json" or "yaml"), stored in metadata

        Returns:
            Dict with all persona fields ready for json.dumps or yaml.dump
        """
        persona = self.get_persona(persona_id)

        # Convert lorebook entries to list of dicts
        lorebook_data = []
        for entry in persona.lorebook:
            lorebook_data.append({
                "title": entry.title,
                "keywords": entry.keywords,
                "priority": entry.priority,
                "content": entry.content,
                "enabled": entry.enabled,
                "scope": entry.scope,
            })

        export_data = {
            "_format_version": "1.0",
            "_exported_at": datetime.now().isoformat(),
            "id": persona.id,
            "name": persona.name,
            "type": persona.type,
            "model_preference": persona.model_preference,
            "temperature": persona.temperature,
            "top_p": persona.top_p,
            "language": persona.language,
            "version": persona.version,
            "avatar": persona.avatar,
            "mood_detection": persona.mood_detection,
            "voice": persona.voice,
            "identity": persona.identity,
            "system_prompt": persona.system_prompt,
            "style_guidelines": persona.style_guidelines,
            "lorebook": lorebook_data,
            "authors_note": persona.authors_note,
            "scenario": persona.scenario,
        }

        return export_data

    def import_persona(self, data: dict, overwrite: bool = False) -> Persona:
        """Import a persona from a dictionary (loaded from JSON/YAML).

        Creates a new .md file. If overwrite=False and ID already exists,
        generates a new ID.

        Args:
            data: Dict with persona fields (from json.loads or yaml.safe_load)
            overwrite: If True, overwrite existing persona with same ID

        Returns:
            The created Persona object
        """
        # Extract fields with defaults for missing keys
        persona_id = data.get("id", self._generate_id(data.get("name", "imported")))
        name = data.get("name", "Imported Persona")

        # Check ID uniqueness
        existing_ids = [p.id for p in self.list_personas()]
        if persona_id in existing_ids:
            if overwrite:
                # Delete existing persona first
                self.delete_persona(persona_id)
            else:
                # Generate a new unique ID
                persona_id = self._generate_id(name)

        # Reconstruct lorebook entries
        lorebook = []
        for entry_data in data.get("lorebook", []):
            try:
                lore_entry = LoreEntry(
                    title=entry_data.get("title", "Untitled"),
                    keywords=entry_data.get("keywords", ["default"]),
                    priority=entry_data.get("priority", 0),
                    content=entry_data.get("content", "No content"),
                    enabled=entry_data.get("enabled", True),
                    scope=entry_data.get("scope", "global"),
                )
                lorebook.append(lore_entry)
            except (ValueError, TypeError):
                # Skip invalid entries
                continue

        # Create persona object
        persona = Persona(
            id=persona_id,
            name=name,
            type=data.get("type", "roleplay"),
            model_preference=data.get("model_preference"),
            temperature=data.get("temperature", 0.9),
            top_p=data.get("top_p", 0.95),
            language=data.get("language", "auto"),
            version=data.get("version", "1.0"),
            avatar=data.get("avatar", {"default": None, "moods": {}}),
            mood_detection=data.get("mood_detection", {
                "enabled": False,
                "sensitivity": 0.7,
                "update_frequency": 50,
            }),
            voice=data.get("voice", {
                "enabled": True,
                "voice": "default",
                "skip_actions": True,
            }),
            identity=data.get("identity", ""),
            system_prompt=data.get("system_prompt", ""),
            style_guidelines=data.get("style_guidelines", ""),
            lorebook=lorebook,
            authors_note=data.get("authors_note", ""),
            scenario=data.get("scenario", ""),
            created_at=datetime.now(),
            file_path=self.personas_dir / f"{persona_id}.md",
        )

        # Save to disk
        PersonaParser.save_file(persona, persona.file_path)

        # Clear cache
        self._cache.clear()

        return persona

    def clear_cache(self) -> None:
        """Clear the persona cache"""
        self._cache.clear()

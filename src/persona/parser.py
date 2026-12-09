"""Markdown parser for persona files"""

import frontmatter
import re
from pathlib import Path
from datetime import datetime
from typing import Dict, List
from .models import Persona, LoreEntry
from .validator import validate_persona_frontmatter
from core.fr_normalizer import clean_lexicon


class PersonaParser:
    """Parse persona Markdown files with frontmatter"""

    @staticmethod
    def parse_file(file_path: Path) -> Persona:
        """
        Parse a persona Markdown file

        Args:
            file_path: Path to the .md file

        Returns:
            Persona object

        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file format is invalid
        """
        if not file_path.exists():
            raise FileNotFoundError(f"Persona file not found: {file_path}")

        # Read file with frontmatter
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                post = frontmatter.load(f)
        except Exception as e:
            raise ValueError(f"Error reading file {file_path}: {e}")

        # Validate and extract metadata
        metadata = validate_persona_frontmatter(post.metadata, file_path)

        # Parse content sections
        sections = PersonaParser._parse_sections(post.content)

        # Parse lorebook
        lore_entries = PersonaParser._parse_lorebook(
            sections.get('Lorebook', '')
        )

        # Get file modification time
        last_modified = datetime.fromtimestamp(file_path.stat().st_mtime)

        # Merge voice config with defaults so partial YAML blocks stay valid
        raw_voice = metadata.get('voice') or {}
        voice_cfg = {
            'enabled': raw_voice.get('enabled', True),
            'voice': raw_voice.get('voice', 'default') or 'default',
            'skip_actions': raw_voice.get('skip_actions', True),
            'server_voice': str(raw_voice.get('server_voice') or ''),
            'lexicon': clean_lexicon(raw_voice.get('lexicon')),
        }

        # Create Persona object
        return Persona(
            # Metadata
            id=metadata['id'],
            name=metadata['name'],
            type=metadata.get('type', 'roleplay'),
            model_preference=metadata.get('model_preference'),
            temperature=metadata.get('temperature', 0.9),
            top_p=metadata.get('top_p', 0.95),
            num_predict=metadata.get('num_predict', None),
            language=metadata.get('language', 'auto'),
            created_at=metadata.get('created_at'),
            version=metadata.get('version', '1.0'),
            avatar=metadata.get('avatar', {'default': None, 'moods': {}}),
            mood_detection=metadata.get('mood_detection', {
                'enabled': False,
                'sensitivity': 0.7,
                'update_frequency': 50
            }),
            voice=voice_cfg,

            # Content sections
            identity=sections.get('Identity', ''),
            system_prompt=sections.get('System Prompt', ''),
            style_guidelines=sections.get('Style Guidelines', ''),
            lorebook=lore_entries,
            authors_note=sections.get("Author's Note", ''),
            scenario=sections.get('Scenario', ''),

            # File info
            file_path=file_path,
            last_modified=last_modified
        )

    @staticmethod
    def _parse_sections(content: str) -> Dict[str, str]:
        """
        Parse Markdown content into sections

        Args:
            content: Markdown content (after frontmatter)

        Returns:
            Dict mapping section titles to content
        """
        sections = {}
        current_section = None
        current_content = []

        lines = content.split('\n')

        for line in lines:
            # Check if this is a section header (# Title, not ## Subtitle)
            if line.startswith('# ') and not line.startswith('## '):
                # Save previous section
                if current_section:
                    sections[current_section] = '\n'.join(current_content).strip()

                # Start new section
                current_section = line[2:].strip()
                current_content = []
            else:
                # Add to current section
                if current_section:  # Only add if we're in a section
                    current_content.append(line)

        # Save last section
        if current_section:
            sections[current_section] = '\n'.join(current_content).strip()

        return sections

    @staticmethod
    def _parse_lorebook(lorebook_text: str) -> List[LoreEntry]:
        """
        Parse lorebook entries from Markdown

        Expected format:
        ## Entry: Title
        **Keywords:** keyword1, keyword2
        **Priority:** 5
        **Content:**
        Entry content here

        Args:
            lorebook_text: The Lorebook section content

        Returns:
            List of LoreEntry objects
        """
        entries = []

        if not lorebook_text.strip():
            return entries

        # Regex pattern to match entries
        # Matches: ## Entry: Title\n**Keywords:** ...\n**Priority:** ...\n**Content:**\n...
        pattern = re.compile(
            r'## Entry: (.+?)\n'  # Title
            r'\*\*Keywords:\*\* (.+?)\n'  # Keywords
            r'\*\*Priority:\*\* (\d+)\n'  # Priority
            r'\*\*Content:\*\*\n'  # Content marker
            r'(.+?)(?=\n## Entry:|\Z)',  # Content (until next entry or end)
            re.DOTALL | re.MULTILINE
        )

        for match in pattern.finditer(lorebook_text):
            title = match.group(1).strip()
            keywords_str = match.group(2).strip()
            priority = int(match.group(3))
            content = match.group(4).strip()

            # Parse keywords (comma-separated)
            keywords = [k.strip() for k in keywords_str.split(',') if k.strip()]

            try:
                entry = LoreEntry(
                    title=title,
                    keywords=keywords,
                    priority=priority,
                    content=content,
                    enabled=True
                )
                entries.append(entry)
            except ValueError as e:
                # Log warning but don't fail entire parse
                print(f"Warning: Invalid lore entry '{title}': {e}")
                continue

        return entries

    @staticmethod
    def save_file(persona: Persona, file_path: Path) -> None:
        """
        Save a persona to a Markdown file

        Args:
            persona: Persona object to save
            file_path: Path where to save the file
        """
        # Build frontmatter
        metadata = {
            'id': persona.id,
            'name': persona.name,
            'type': persona.type,
            'model_preference': persona.model_preference,
            'temperature': persona.temperature,
            'top_p': persona.top_p,
            'num_predict': persona.num_predict,
            'language': persona.language,
            'created_at': persona.created_at.isoformat() if persona.created_at else None,
            'version': persona.version,
            'avatar': persona.avatar,
            'mood_detection': persona.mood_detection,
            # Empty optional voice keys are left out to keep persona files tidy
            'voice': {
                k: v for k, v in (persona.voice or {}).items()
                if not (k in ('server_voice', 'lexicon') and not v)
            },
        }

        # Build content
        content_parts = []

        if persona.identity:
            content_parts.append(f"# Identity\n\n{persona.identity}")

        if persona.system_prompt:
            content_parts.append(f"\n\n---\n\n# System Prompt\n\n{persona.system_prompt}")

        if persona.style_guidelines:
            content_parts.append(f"\n\n---\n\n# Style Guidelines\n\n{persona.style_guidelines}")

        # Lorebook
        if persona.lorebook:
            lorebook_content = "\n\n---\n\n# Lorebook\n\n"
            for entry in persona.lorebook:
                keywords_str = ", ".join(entry.keywords)
                lorebook_content += f"## Entry: {entry.title}\n"
                lorebook_content += f"**Keywords:** {keywords_str}\n"
                lorebook_content += f"**Priority:** {entry.priority}\n"
                lorebook_content += f"**Content:**\n{entry.content}\n\n"
            content_parts.append(lorebook_content.rstrip())

        if persona.authors_note:
            content_parts.append(f"\n\n---\n\n# Author's Note\n\n{persona.authors_note}")

        if persona.scenario:
            content_parts.append(f"\n\n---\n\n# Scenario\n\n{persona.scenario}")

        content = ''.join(content_parts)

        # Create frontmatter post
        post = frontmatter.Post(content, **metadata)

        # Write to file
        file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(frontmatter.dumps(post))

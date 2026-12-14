"""Schema description for the Text-to-SQL prompt."""

from __future__ import annotations

from pathlib import Path

from text_to_sql.db import format_schema, get_schema


def build_schema_prompt(db_path: Path) -> str:
    """Build the schema portion of the Text-to-SQL system prompt."""
    schema = get_schema(db_path)
    return format_schema(schema)

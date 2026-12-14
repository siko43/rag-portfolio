"""SQLite database creation from open data (SCB population statistics)."""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path


def create_database(db_path: Path, csv_paths: list[Path]) -> None:
    """Create a SQLite database from CSV files.

    Each CSV becomes a table named after the file stem. The database is
    created fresh (overwriting any existing file).
    """
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(str(db_path))
    try:
        for csv_path in csv_paths:
            table_name = csv_path.stem.lower().replace("-", "_").replace(" ", "_")
            with csv_path.open(encoding="utf-8-sig") as f:
                reader = csv.reader(f)
                header = next(reader)
                # Sanitize column names
                columns = [c.strip().replace(" ", "_").replace("-", "_").lower() for c in header]
                col_defs = ", ".join(f'"{c}" TEXT' for c in columns)
                conn.execute(f'CREATE TABLE IF NOT EXISTS "{table_name}" ({col_defs})')

                placeholders = ", ".join("?" for _ in columns)
                insert_sql = (
                    f'INSERT INTO "{table_name}" ('
                    f"{', '.join(f'{c}' for c in columns)})"
                    f" VALUES ({placeholders})"
                )
                for row in reader:
                    conn.execute(insert_sql, row)
        conn.commit()
    finally:
        conn.close()


def get_schema(db_path: Path) -> dict[str, list[str]]:
    """Return {table_name: [column_name, ...]} for all tables in the database."""
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA query_only = ON")
    try:
        cur = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
        tables = [r[0] for r in cur.fetchall()]
        schema: dict[str, list[str]] = {}
        for table in tables:
            cur = conn.execute(f'PRAGMA table_info("{table}")')
            schema[table] = [r[1] for r in cur.fetchall()]
        return schema
    finally:
        conn.close()


def format_schema(schema: dict[str, list[str]]) -> str:
    """Format schema as a text description for the LLM prompt."""
    parts: list[str] = []
    for table, columns in schema.items():
        parts.append(f"Table: {table}")
        parts.append(f"  Columns: {', '.join(columns)}")
        parts.append("")
    return "\n".join(parts)

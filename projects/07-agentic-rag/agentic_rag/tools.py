"""Tools for the agentic RAG loop: document search, SQL execution, calculator."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Protocol


class ChatModel(Protocol):
    def chat(self, messages, system=None, temperature=0.0, max_tokens=512, tag=""): ...


@dataclass(frozen=True)
class ToolResult:
    tool: str
    success: bool
    result: str
    error: str | None = None


class DocumentSearchTool:
    """Search a Chroma index for relevant document chunks."""

    def __init__(self, index, embedder, k: int = 5):
        self.index = index
        self.embedder = embedder
        self.k = k

    def search(self, query: str) -> ToolResult:
        try:
            hits = self.index.search(query, k=self.k)
            if not hits:
                return ToolResult(
                    tool="document_search",
                    success=False,
                    result="",
                    error="No relevant documents found",
                )
            excerpts = "\n\n".join(
                f"[{n}] (sida {h.page})\n{h.text}" for n, h in enumerate(hits, start=1)
            )
            return ToolResult(tool="document_search", success=True, result=excerpts)
        except Exception as exc:
            return ToolResult(tool="document_search", success=False, result="", error=str(exc))


class SQLTool:
    """Execute a SQL query against a read-only SQLite database."""

    def __init__(self, db_path: str):
        self.db_path = db_path

    def execute(self, sql: str) -> ToolResult:
        import sqlite3

        try:
            import sqlparse
        except ImportError:
            return ToolResult(tool="sql", success=False, result="", error="sqlparse not available")

        # Validate SELECT-only
        try:
            parsed = sqlparse.parse(sql)
            if not parsed or len(parsed) != 1:
                return ToolResult(
                    tool="sql", success=False, result="", error="Multiple statements not allowed"
                )
            stmt = parsed[0]
            first_dml = None
            for token in stmt.tokens:
                if token.is_whitespace:
                    continue
                if token.ttype is not None and token.ttype.name in ("DML", "Keyword"):
                    first_dml = token.value.upper()
                    break
            if first_dml != "SELECT":
                return ToolResult(
                    tool="sql",
                    success=False,
                    result="",
                    error=f"Only SELECT allowed, got {first_dml}",
                )
        except Exception as exc:
            return ToolResult(tool="sql", success=False, result="", error=str(exc))

        try:
            conn = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True)
            try:
                conn.execute("PRAGMA query_only = ON")
                cur = conn.execute(sql)
                columns = [d[0] for d in cur.description] if cur.description else []
                rows = cur.fetchall()
                result = " | ".join(columns) + "\n"
                for row in rows[:10]:  # limit to 10 rows
                    result += " | ".join(str(v) for v in row) + "\n"
                return ToolResult(tool="sql", success=True, result=result)
            finally:
                conn.close()
        except sqlite3.Error as exc:
            return ToolResult(tool="sql", success=False, result="", error=str(exc))


class CalculatorTool:
    """Simple arithmetic calculator tool."""

    def calculate(self, expression: str) -> ToolResult:
        try:
            # Only allow safe characters
            if not re.match(r"^[0-9\s\+\-\*/\.\-\(\)]+$", expression):
                return ToolResult(
                    tool="calculator",
                    success=False,
                    result="",
                    error="Invalid characters in expression",
                )
            result = eval(expression, {"__builtins__": {}}, {})
            return ToolResult(tool="calculator", success=True, result=str(result))
        except Exception as exc:
            return ToolResult(tool="calculator", success=False, result="", error=str(exc))

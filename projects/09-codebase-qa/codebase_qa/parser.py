"""AST-based code parsing: split Python code per function and class.

Each chunk represents a real code entity (function or class) with exact
line numbers, so citations point to real source lines.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CodeChunk:
    text: str
    file: str
    start_line: int
    end_line: int
    name: str
    kind: str  # "function" or "class"

    @property
    def chunk_id(self) -> str:
        return f"{self.file}:{self.start_line}:{self.end_line}"


def parse_python_file(path: Path) -> list[CodeChunk]:
    """Parse a Python file into function and class chunks.

    Each top-level function and class definition becomes a separate chunk
    with its exact line range. Nested functions/classes are included in
    their parent's chunk (not extracted separately).
    """
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)

    chunks: list[CodeChunk] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            start = node.lineno
            end = node.end_lineno or start
            text = "\n".join(source.splitlines()[start - 1 : end])
            chunks.append(
                CodeChunk(
                    text=text,
                    file=str(path),
                    start_line=start,
                    end_line=end,
                    name=node.name,
                    kind="function",
                )
            )
        elif isinstance(node, ast.ClassDef):
            start = node.lineno
            end = node.end_lineno or start
            text = "\n".join(source.splitlines()[start - 1 : end])
            chunks.append(
                CodeChunk(
                    text=text,
                    file=str(path),
                    start_line=start,
                    end_line=end,
                    name=node.name,
                    kind="class",
                )
            )

    return chunks


def parse_python_files(paths: list[Path]) -> list[CodeChunk]:
    """Parse multiple Python files into code chunks."""
    chunks: list[CodeChunk] = []
    for path in paths:
        if path.suffix == ".py":
            chunks.extend(parse_python_file(path))
    return chunks

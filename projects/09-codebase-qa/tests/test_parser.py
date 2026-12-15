"""Unit tests for code parser."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2])]

from codebase_qa.parser import parse_python_file, parse_python_files  # noqa: E402


def test_parser_imports():
    """Just verify the module can be imported."""
    assert callable(parse_python_file)
    assert callable(parse_python_files)


def test_parse_python_files_empty():
    """Empty file list returns empty chunks."""
    chunks = parse_python_files([])
    assert chunks == []

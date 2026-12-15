"""Unit tests for agentic RAG tools."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2])]

from agentic_rag.tools import CalculatorTool  # noqa: E402


def test_calculator_addition():
    calc = CalculatorTool()
    result = calc.calculate("2 + 3")
    assert result.success is True
    assert result.result == "5"


def test_calculator_multiplication():
    calc = CalculatorTool()
    result = calc.calculate("4 * 5")
    assert result.success is True
    assert result.result == "20"


def test_calculator_invalid():
    calc = CalculatorTool()
    result = calc.calculate("import os")
    assert result.success is False
    assert result.error is not None

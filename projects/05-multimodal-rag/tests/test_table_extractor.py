"""Unit tests for table extraction."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2])]

from multimodal_rag.table_extractor import extract_tables_from_page  # noqa: E402


def test_extract_tables_with_numbers():
    text = "Namn Befolkning Area\nStockholm 975904 188\nGöteborg 593272 448\n"
    tables = extract_tables_from_page(text)
    assert len(tables) >= 1
    assert "Stockholm" in tables[0]


def test_extract_tables_no_numbers():
    text = "Detta är vanlig brödtext utan siffror i raderna."
    tables = extract_tables_from_page(text)
    assert tables == []


def test_extract_tables_empty():
    tables = extract_tables_from_page("")
    assert tables == []


def test_extract_tables_mixed():
    text = "Vanlig text rad.\nKolumn1 Kolumn2\nVärde1 100\nVärde2 200\nMer text utan siffror."
    tables = extract_tables_from_page(text)
    assert len(tables) >= 1

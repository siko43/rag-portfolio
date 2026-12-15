"""Unit tests for auth model."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2])]

from enterprise_kb.auth import AuthModel  # noqa: E402


def test_user_can_read_allowed_document():
    auth = AuthModel()
    auth.add_user("alice", ["group1", "group2"])
    auth.add_document("doc1", "Doc 1", ["group1"])
    assert auth.user_can_read("alice", "doc1") is True


def test_user_cannot_read_disallowed_document():
    auth = AuthModel()
    auth.add_user("alice", ["group1"])
    auth.add_document("doc1", "Doc 1", ["group2"])
    assert auth.user_can_read("alice", "doc1") is False


def test_unknown_user_cannot_read():
    auth = AuthModel()
    auth.add_document("doc1", "Doc 1", ["group1"])
    assert auth.user_can_read("unknown", "doc1") is False


def test_unknown_document_cannot_be_read():
    auth = AuthModel()
    auth.add_user("alice", ["group1"])
    assert auth.user_can_read("alice", "nonexistent") is False

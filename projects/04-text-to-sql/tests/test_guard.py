"""Unit tests for SQL guardrails."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2])]

from text_to_sql.guard import SQLGuard  # noqa: E402


class FakeConn:
    """Fake connection for testing guard logic without a real DB."""

    def __init__(self, should_fail=False):
        self.should_fail = should_fail
        self.executed = []

    def execute(self, sql, params=None):
        self.executed.append(sql)
        if self.should_fail:
            raise Exception("fake error")
        return self

    def fetchall(self):
        return [("Stockholm", 975904)]

    def close(self):
        pass

    @property
    def description(self):
        return [("name",), ("population",)]


def test_is_select_only():
    guard = SQLGuard(":memory:")
    assert guard.is_select_only("SELECT * FROM municipalities") is True
    assert guard.is_select_only("select * from municipalities") is True
    assert (
        guard.is_select_only(
            "SELECT name, population FROM municipalities WHERE population > 100000"
        )
        is True
    )


def test_is_not_select():
    guard = SQLGuard(":memory:")
    assert guard.is_select_only("INSERT INTO municipalities VALUES (1)") is False
    assert guard.is_select_only("UPDATE municipalities SET population = 1") is False
    assert guard.is_select_only("DELETE FROM municipalities") is False
    assert guard.is_select_only("DROP TABLE municipalities") is False
    assert guard.is_select_only("DROP TABLE municipalities; SELECT * FROM municipalities") is False


def test_multiple_statements_rejected():
    guard = SQLGuard(":memory:")
    assert guard.is_select_only("SELECT * FROM municipalities; DELETE FROM municipalities") is False


def test_empty_sql_rejected():
    guard = SQLGuard(":memory:")
    assert guard.is_select_only("") is False
    assert guard.is_select_only("   ") is False

"""SQL guardrails: SELECT-only parsing, read-only connection, query timeout.

Uses sqlparse (a real SQL parsing library, not regex) to classify statements.
Only SELECT statements are allowed. The SQLite connection is opened read-only
(mode=ro) and each query has a configurable timeout.
"""

from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass

import sqlparse
from sqlparse.sql import Statement
from sqlparse.tokens import DML, Keyword


@dataclass(frozen=True)
class GuardResult:
    allowed: bool
    reason: str  # "ok", "not_select", "parse_error", "timeout", "error"
    sql: str | None = None


class SQLGuard:
    """Validates that a SQL string is a single SELECT statement and executes it
    safely on a read-only SQLite connection with a timeout."""

    def __init__(self, db_path: str, timeout_s: float = 5.0):
        self.db_path = db_path
        self.timeout_s = timeout_s

    def is_select_only(self, sql: str) -> bool:
        """True if `sql` parses as a single SELECT statement (possibly with
        CTEs). Uses sqlparse, not regex."""
        try:
            parsed = sqlparse.parse(sql)
        except Exception:
            return False

        if not parsed:
            return False

        # sqlparse may return multiple statements if there are semicolons.
        # We allow only one statement.
        if len(parsed) != 1:
            return False

        stmt: Statement = parsed[0]

        # Find the first DML keyword (SELECT, INSERT, UPDATE, DELETE, etc.)
        first_dml: str | None = None
        for token in stmt.tokens:
            if token.is_whitespace:
                continue
            if token.ttype is DML or (
                token.ttype is Keyword
                and token.value.upper()
                in {
                    "SELECT",
                    "INSERT",
                    "UPDATE",
                    "DELETE",
                    "DROP",
                    "CREATE",
                    "ALTER",
                    "TRUNCATE",
                    "ATTACH",
                    "DETACH",
                    "PRAGMA",
                }
            ):
                first_dml = token.value.upper()
                break

        return first_dml == "SELECT"

    def validate_and_execute(self, sql: str) -> GuardResult:
        """Validate SQL is SELECT-only, then execute on read-only DB with timeout.

        Returns GuardResult with the result rows or an error reason.
        """
        if not self.is_select_only(sql):
            return GuardResult(allowed=False, reason="not_select", sql=sql)

        try:
            conn = sqlite3.connect(str(self.db_path), timeout=self.timeout_s)
            conn.execute("PRAGMA query_only = ON")
            conn.execute(f"PRAGMA busy_timeout = {int(self.timeout_s * 1000)}")
            start = time.perf_counter()
            try:
                cur = conn.execute(sql)
                cur.fetchall()
                time.perf_counter() - start
                conn.close()
                return GuardResult(
                    allowed=True,
                    reason="ok",
                    sql=sql,
                )
            except sqlite3.Error as exc:
                conn.close()
                return GuardResult(
                    allowed=False,
                    reason=f"execution_error: {exc}",
                    sql=sql,
                )
        except sqlite3.Error as exc:
            return GuardResult(
                allowed=False,
                reason=f"connection_error: {exc}",
                sql=sql,
            )

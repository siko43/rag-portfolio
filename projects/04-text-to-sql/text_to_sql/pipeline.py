"""Text-to-SQL pipeline: natural language question -> SQL -> result."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Protocol

from core.llm import LLMResponse
from text_to_sql.guard import GuardResult, SQLGuard


class ChatModel(Protocol):
    def chat(self, messages, system=None, temperature=0.0, max_tokens=512, tag=""): ...


@dataclass
class SQLAnswer:
    question: str
    language: str
    sql: str | None
    guard_result: GuardResult
    rows: list[tuple] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)
    execution_s: float = 0.0
    total_s: float = 0.0
    llm: LLMResponse | None = None


SYSTEM_PROMPT_TEMPLATE = """You translate natural language questions into SQL for a SQLite database.
Rules:
- Output ONLY a single SQL SELECT statement, nothing else.
- No markdown code fences, no explanations, no extra text.
- Only use tables and columns that exist in the schema.
- The database is read-only: never write INSERT, UPDATE, DELETE, DROP, etc.
- Keep queries simple: SELECT, WHERE, ORDER BY, LIMIT, basic JOINs.
- Answer in the same language as the question (Swedish or English).

Schema:
{schema}

Question: {question}
SQL:"""

LANGUAGE_WORDS = {
    "sv": {
        "och",
        "att",
        "det",
        "som",
        "är",
        "vad",
        "hur",
        "vilka",
        "vilken",
        "för",
        "när",
        "jag",
        "du",
    },
    "en": {
        "the",
        "and",
        "what",
        "how",
        "which",
        "is",
        "are",
        "of",
        "does",
        "who",
        "when",
        "i",
        "you",
    },
}


def detect_language(text: str) -> str:
    import re as _re

    words = set(_re.findall(r"\w+", text.lower()))
    sv = len(words & LANGUAGE_WORDS["sv"]) + (2 if _re.search(r"[åäö]", text.lower()) else 0)
    en = len(words & LANGUAGE_WORDS["en"])
    return "en" if en > sv else "sv"


class TextToSQLPipeline:
    def __init__(self, db_path: str, llm: ChatModel, guard: SQLGuard | None = None):
        self.db_path = db_path
        self.llm = llm
        self.guard = guard or SQLGuard(db_path, timeout_s=5.0)

    def ask(self, question: str) -> SQLAnswer:
        start = time.perf_counter()
        language = detect_language(question)

        import text_to_sql.schema as _schema

        schema_prompt = _schema.build_schema_prompt(__import__("pathlib").Path(self.db_path))
        system = SYSTEM_PROMPT_TEMPLATE.format(schema=schema_prompt, question=question)

        t0 = time.perf_counter()
        response = self.llm.chat(
            [{"role": "user", "content": question}],
            system=system,
            temperature=0.0,
            max_tokens=200,
            tag="text_to_sql",
        )
        llm_s = time.perf_counter() - t0

        sql = response.text.strip()
        # Strip code fences if present
        if sql.startswith("```"):
            sql = sql.split("```", 2)
            sql = sql[1] if len(sql) > 1 else ""
            if sql.startswith("sql"):
                sql = sql[3:].strip()
        sql = sql.strip().rstrip(";")

        guard_result = self.guard.validate_and_execute(sql)

        total_s = time.perf_counter() - start

        return SQLAnswer(
            question=question,
            language=language,
            sql=sql,
            guard_result=guard_result,
            execution_s=guard_result.allowed and (time.perf_counter() - start - llm_s) or 0.0,
            total_s=total_s,
            llm=response,
        )

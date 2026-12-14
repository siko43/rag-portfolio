"""LLM-as-judge for RAG answers: is the answer correct, and is it grounded in what was retrieved?

- correct:  the answer agrees with a human-written reference answer.
- grounded: every factual claim in the answer is stated in the excerpts the system was shown.

The judge must reply with a JSON object. Anything that cannot be parsed into exactly those
fields raises JudgeParseError: an unreadable verdict is counted as a failure by the caller,
never silently turned into a guess.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Protocol

from core.llm import LLMResponse

SYSTEM_PROMPT = """You are a strict evaluator of answers from a document question-answering system.
You get a question, a reference answer written by a human, the numbered excerpts the system
was shown, and the system's answer. Judge two things independently:

correct: Does the answer give the same answer to the question as the reference answer?
  Language and wording may differ. Extra details do not make it incorrect unless they
  contradict the reference.
grounded: Is every factual claim in the answer stated in the excerpts? A claim that is not in
  the excerpts makes the answer ungrounded, even if the claim might be true. Ignore the
  citation numbers like [2]; only check whether the content is supported by some excerpt.

Reply with only this JSON object and nothing else:
{"correct": true or false, "grounded": true or false, "reason": "one short sentence"}"""

_THINK = re.compile(r"<think>.*?</think>", re.DOTALL)
_JSON_OBJECT = re.compile(r"\{.*\}", re.DOTALL)


class JudgeParseError(ValueError):
    """The judge's reply was not the expected JSON verdict."""


class ChatModel(Protocol):
    def chat(
        self, messages, system=None, temperature=0.0, max_tokens=512, tag=""
    ) -> LLMResponse: ...


@dataclass(frozen=True)
class Verdict:
    correct: bool
    grounded: bool
    reason: str


def build_prompt(question: str, reference: str, excerpts: list[dict], answer: str) -> str:
    parts = [f"Question: {question}", f"Reference answer: {reference}", "Excerpts:"]
    parts += [f"[{e['n']}] ({e['file']}, page {e['page']})\n{e['text']}" for e in excerpts]
    parts.append(f"Answer to evaluate: {answer}")
    return "\n\n".join(parts)


def parse_verdict(text: str) -> Verdict:
    """Extract the JSON verdict. Tolerates code fences and <think> blocks around it."""
    cleaned = _THINK.sub("", text)
    match = _JSON_OBJECT.search(cleaned)
    if not match:
        raise JudgeParseError(f"no JSON object in reply: {text[:200]!r}")
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise JudgeParseError(f"invalid JSON: {match.group(0)[:200]!r}") from exc
    if not isinstance(data, dict):
        raise JudgeParseError("verdict is not an object")
    for key in ("correct", "grounded"):
        if not isinstance(data.get(key), bool):
            raise JudgeParseError(f"{key!r} must be true or false, got {data.get(key)!r}")
    return Verdict(data["correct"], data["grounded"], str(data.get("reason", "")))


def judge(
    llm: ChatModel,
    question: str,
    reference: str,
    excerpts: list[dict],
    answer: str,
    max_tokens: int = 300,
) -> tuple[Verdict, LLMResponse]:
    """One judge call. Raises JudgeParseError (with the response attached) on a bad reply."""
    response = llm.chat(
        [{"role": "user", "content": build_prompt(question, reference, excerpts, answer)}],
        system=SYSTEM_PROMPT,
        temperature=0.0,
        max_tokens=max_tokens,
        tag="judge",
    )
    try:
        return parse_verdict(response.text), response
    except JudgeParseError as exc:
        exc.response = response  # let the caller log tokens/latency of failed calls too
        raise

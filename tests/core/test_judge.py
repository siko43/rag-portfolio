import pytest

from core.judge import JudgeParseError, build_prompt, judge, parse_verdict
from core.llm import LLMResponse

EXCERPTS = [{"n": 1, "file": "a.pdf", "page": 3, "text": "Planen kortas till tre år."}]


class FakeLLM:
    def __init__(self, text):
        self.text, self.calls = text, []

    def chat(self, messages, system=None, temperature=0.0, max_tokens=512, tag=""):
        self.calls.append({"messages": messages, "system": system, "tag": tag})
        return LLMResponse(self.text, "fake", "fake", 100, 20, 0.5, 0.0)


def test_prompt_contains_all_parts_in_order():
    p = build_prompt("Hur länge?", "Tre år.", EXCERPTS, "Tre år [1].")
    assert p.index("Question:") < p.index("Reference answer:") < p.index("[1] (a.pdf, page 3)")
    assert p.endswith("Answer to evaluate: Tre år [1].")


@pytest.mark.parametrize(
    "reply",
    [
        '{"correct": true, "grounded": false, "reason": "x"}',
        '```json\n{"correct": true, "grounded": false, "reason": "x"}\n```',
        '<think>{"correct": false}</think>\n{"correct": true, "grounded": false, "reason": "x"}',
    ],
)
def test_parse_tolerates_fences_and_think_blocks(reply):
    v = parse_verdict(reply)
    assert (v.correct, v.grounded, v.reason) == (True, False, "x")


@pytest.mark.parametrize(
    "reply",
    [
        "The answer is correct.",
        '{"correct": "yes", "grounded": true}',
        '{"correct": true}',
        '{"correct": true, "grounded": true',
    ],
)
def test_parse_rejects_anything_else(reply):
    with pytest.raises(JudgeParseError):
        parse_verdict(reply)


def test_judge_call_uses_system_prompt_and_tag():
    llm = FakeLLM('{"correct": true, "grounded": true, "reason": "ok"}')
    verdict, response = judge(llm, "Q", "R", EXCERPTS, "A")
    assert verdict.correct and verdict.grounded
    assert "grounded" in llm.calls[0]["system"]
    assert llm.calls[0]["tag"] == "judge"
    assert response.input_tokens == 100


def test_bad_reply_raises_with_response_attached():
    with pytest.raises(JudgeParseError) as info:
        judge(FakeLLM("no idea"), "Q", "R", EXCERPTS, "A")
    assert info.value.response.output_tokens == 20

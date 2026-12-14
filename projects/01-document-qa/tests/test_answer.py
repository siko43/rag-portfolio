import pytest

from core.llm import LLMResponse
from doc_qa.answer import (
    QAPipeline,
    build_prompt,
    check_citations,
    detect_language,
    is_refusal,
)
from doc_qa.index import Hit

HITS = [
    Hit("a:p3:c0", "Utredningen föreslår ett kompetenscenter.", "a.pdf", 3, 0.91),
    Hit("b:p9:c4", "Räntetaket sätts till 20 procent.", "b.pdf", 9, 0.85),
]


class FakeRetriever:
    def __init__(self, hits):
        self.hits = hits

    def search(self, query, k=5):
        return self.hits[:k]


class FakeLLM:
    def __init__(self, text):
        self.text = text
        self.calls = []

    def chat(self, messages, system=None, temperature=0.0, max_tokens=512, tag=""):
        self.calls.append({"messages": messages, "system": system})
        return LLMResponse(self.text, "fake", "fake", 10, 5, 0.01, 0.0)


@pytest.mark.parametrize(
    "q,lang",
    [
        ("Vad föreslår utredningen?", "sv"),
        ("Hur stort är räntetaket?", "sv"),
        ("What does the inquiry propose?", "en"),
        ("Which agency is responsible?", "en"),
    ],
)
def test_detect_language(q, lang):
    assert detect_language(q) == lang


def test_prompt_numbers_excerpts_with_file_and_page():
    p = build_prompt("Fråga?", HITS)
    assert "[1] (a.pdf, page 3)" in p
    assert "[2] (b.pdf, page 9)" in p
    assert p.endswith("Question: Fråga?")


def test_check_citations_drops_invalid_and_keeps_order():
    text, nums = check_citations("A [2]. B [7]. C [1, 9].", n_hits=2)
    assert nums == [2, 1]
    assert text == "A [2]. B. C [1]."


@pytest.mark.parametrize("t", ["Jag vet inte.", "jag vet inte", "I don't know.", '"I don\'t know"'])
def test_is_refusal(t):
    assert is_refusal(t)


def test_is_refusal_false_for_real_answer():
    assert not is_refusal("Utredningen föreslår ett kompetenscenter [1].")


def test_answer_with_valid_citation_maps_file_and_page_from_metadata():
    llm = FakeLLM("Ett kompetenscenter föreslås [1].")
    a = QAPipeline(FakeRetriever(HITS), llm, min_score=0.5).ask("Vad föreslår utredningen?")
    assert not a.refused
    assert [(c.source, c.page) for c in a.citations] == [("a.pdf", 3)]
    assert "Swedish" in llm.calls[0]["system"]
    assert a.total_s >= a.retrieval_s


def test_low_score_refuses_without_calling_llm():
    llm = FakeLLM("should not be used")
    a = QAPipeline(FakeRetriever(HITS), llm, min_score=0.95).ask("What is proposed?")
    assert a.refused and a.refusal_reason == "low_score"
    assert a.text == "I don't know"
    assert llm.calls == []


def test_no_hits_refuses():
    a = QAPipeline(FakeRetriever([]), FakeLLM("x")).ask("Vad?")
    assert a.refusal_reason == "low_score" and a.top_score is None


def test_model_refusal_is_normalised():
    a = QAPipeline(FakeRetriever(HITS), FakeLLM("Jag vet inte."), min_score=0.5).ask("Vad?")
    assert a.refused and a.refusal_reason == "model_refused"
    assert a.text == "Jag vet inte"


def test_answer_without_valid_citation_becomes_refusal():
    llm = FakeLLM("Svaret är 42 [5].")
    a = QAPipeline(FakeRetriever(HITS), llm, min_score=0.5).ask("Vad är svaret?")
    assert a.refused and a.refusal_reason == "no_valid_citation"
    assert a.citations == []

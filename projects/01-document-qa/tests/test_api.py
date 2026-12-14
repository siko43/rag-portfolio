import uuid

import pytest
from conftest import make_pdf
from fastapi.testclient import TestClient

from core.llm import LLMResponse
from doc_qa.api import create_app
from doc_qa.index import VectorIndex
from doc_qa.service import QAService

TEXT = "The inquiry proposes that the payment plan should be three years long " * 3


class FakeLLM:
    def chat(self, messages, system=None, temperature=0.0, max_tokens=512, tag=""):
        return LLMResponse("The plan is three years [1].", "fake", "fake", 1, 1, 0.0, 0.0)


@pytest.fixture
def client(embedder):
    index = VectorIndex(embedder, collection=f"api{uuid.uuid4().hex}")
    service = QAService(index, FakeLLM(), size=50, overlap=10, k=3, min_score=0.1)
    return TestClient(create_app(service))


def upload(client, name, data):
    return client.post("/documents", files=[("files", (name, data, "application/pdf"))])


def test_upload_then_ask_returns_file_and_page(client):
    r = upload(client, "../../evil/sou.pdf", make_pdf(["intro " * 25, TEXT]))
    assert r.status_code == 200
    assert r.json()["indexed"][0] == {"file": "sou.pdf", "pages": 2, "chunks": 2}
    assert client.get("/documents").json() == {"documents": ["sou.pdf"]}

    body = client.post("/ask", json={"question": "How long is the payment plan?"}).json()
    assert body["refused"] is False
    assert body["citations"] == [{"n": 1, "file": "sou.pdf", "page": 2}]
    assert body["sources"][0]["page"] == 2


def test_rejects_non_pdf_and_broken_pdf(client):
    assert upload(client, "notes.txt", b"hello").status_code == 400
    r = upload(client, "broken.pdf", b"not a pdf")
    assert r.status_code == 400 and "could not read" in r.json()["detail"]


def test_ask_validates_input(client):
    assert client.post("/ask", json={"question": ""}).status_code == 422


def test_ask_with_no_documents_refuses(client):
    body = client.post("/ask", json={"question": "Vad föreslår utredningen?"}).json()
    assert body["refused"] and body["answer"] == "Jag vet inte"

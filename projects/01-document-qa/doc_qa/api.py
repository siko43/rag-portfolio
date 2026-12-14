"""HTTP API.

Run:  uv run uvicorn doc_qa.api:app --app-dir projects/01-document-qa
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, UploadFile
from pydantic import BaseModel, Field

from doc_qa.service import QAService, UploadError


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


class CitationOut(BaseModel):
    n: int
    file: str
    page: int


class SourceOut(BaseModel):
    file: str
    page: int
    score: float
    text: str


class AskResponse(BaseModel):
    answer: str
    refused: bool
    refusal_reason: str | None
    citations: list[CitationOut]
    sources: list[SourceOut]
    latency_s: float


def create_app(service: QAService) -> FastAPI:
    api = FastAPI(title="Document Q&A with Citations")

    @api.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @api.get("/documents")
    def documents() -> dict:
        return {"documents": service.documents()}

    @api.post("/documents")
    async def upload(files: list[UploadFile]) -> dict:
        indexed = []
        for f in files:
            try:
                indexed.append(service.add_pdf(f.filename or "upload.pdf", await f.read()))
            except UploadError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"indexed": indexed}

    @api.post("/ask", response_model=AskResponse)
    def ask(req: AskRequest) -> AskResponse:
        a = service.ask(req.question)
        return AskResponse(
            answer=a.text,
            refused=a.refused,
            refusal_reason=a.refusal_reason,
            citations=[CitationOut(n=c.n, file=c.source, page=c.page) for c in a.citations],
            sources=[
                SourceOut(file=h.source, page=h.page, score=h.score, text=h.text) for h in a.hits
            ],
            latency_s=a.total_s,
        )

    return api


def __getattr__(name: str):
    # `app` is built lazily so importing this module (e.g. in tests) loads no models.
    if name == "app":
        return create_app(QAService.from_settings())
    raise AttributeError(name)

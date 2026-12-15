FROM python:3.11-slim

WORKDIR /app

RUN pip install --no-cache-dir \
    chromadb>=1.5.9 \
    fastapi>=0.168.0 \
    httpx>=0.27 \
    pydantic>=2.0 \
    python-dotenv>=1.0 \
    pypdf>=7.3.1 \
    sentence-transformers>=3.0 \
    uvicorn>=0.56.0

COPY core/ ./core/
COPY projects/01-document-qa/ ./projects/01-document-qa/
COPY projects/10-production-rag-api/ ./projects/10-production-rag-api/
COPY data/ ./data/

# Pass secrets as environment variables at runtime, not during the image build.

EXPOSE 8000

CMD ["uvicorn", "projects.10-production-rag-api.production_rag_api.api:app", "--host", "0.0.0.0", "--port", "8000"]

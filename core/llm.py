"""One LLM client for every project.

All model calls go through `LLMClient.chat`, which
  1. sends the request to the configured provider (Ollama, Anthropic or OpenAI) over plain HTTP,
  2. measures wall-clock latency,
  3. reads token counts from the provider's response,
  4. computes cost from the configured price per million tokens,
  5. appends one JSON line per call to the log file.

Only metadata is logged (never prompts or answers), so the log cannot leak document content.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx

from core.config import Settings

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"
OPENAI_URL = "https://api.openai.com/v1/chat/completions"


class LLMError(RuntimeError):
    """The provider returned an error or an unexpected response."""


@dataclass(frozen=True)
class LLMResponse:
    text: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_s: float
    cost_usd: float | None  # None = price unknown (never guessed)


def compute_cost(
    provider: str,
    input_tokens: int,
    output_tokens: int,
    price_in: float | None,
    price_out: float | None,
) -> float | None:
    """Cost in USD. Local Ollama is free; a paid API with no configured price is unknown."""
    if provider == "ollama":
        return 0.0
    if price_in is None or price_out is None:
        return None
    return input_tokens / 1_000_000 * price_in + output_tokens / 1_000_000 * price_out


class LLMClient:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        self.settings = settings
        self._http = httpx.Client(timeout=settings.llm_timeout_s, transport=transport)

    def chat(
        self,
        messages: list[dict[str, str]],
        system: str | None = None,
        temperature: float = 0.0,
        max_tokens: int = 512,
        tag: str = "",
    ) -> LLMResponse:
        """Send a chat request. `messages` are {"role": "user"|"assistant", "content": str}.

        `tag` is a free label (e.g. "qa", "eval") written to the log to group calls.
        """
        provider = self.settings.llm_provider
        call = {
            "ollama": self._call_ollama,
            "anthropic": self._call_anthropic,
            "openai": self._call_openai,
        }[provider]

        start = time.perf_counter()
        text, input_tokens, output_tokens = call(messages, system, temperature, max_tokens)
        latency = time.perf_counter() - start

        response = LLMResponse(
            text=text,
            provider=provider,
            model=self.settings.llm_model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_s=latency,
            cost_usd=compute_cost(
                provider,
                input_tokens,
                output_tokens,
                self.settings.price_input_per_mtok,
                self.settings.price_output_per_mtok,
            ),
        )
        self._log(response, tag)
        return response

    # --- providers ---------------------------------------------------------

    def _post(self, url: str, payload: dict, headers: dict | None = None) -> dict:
        try:
            r = self._http.post(url, json=payload, headers=headers)
        except httpx.HTTPError as exc:
            raise LLMError(f"Request to {url} failed: {exc}") from exc
        if r.status_code >= 400:
            raise LLMError(f"{url} returned HTTP {r.status_code}: {r.text[:500]}")
        return r.json()

    def _call_ollama(self, messages, system, temperature, max_tokens):
        msgs = ([{"role": "system", "content": system}] if system else []) + messages
        payload = {
            "model": self.settings.llm_model,
            "messages": msgs,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
                "num_ctx": self.settings.ollama_num_ctx,
            },
        }
        # Reasoning models (e.g. qwen3) otherwise spend num_predict on hidden thinking.
        if self.settings.ollama_think is not None:
            payload["think"] = self.settings.ollama_think
        data = self._post(f"{self.settings.ollama_base_url}/api/chat", payload)
        try:
            return (
                data["message"]["content"],
                int(data.get("prompt_eval_count", 0)),
                int(data.get("eval_count", 0)),
            )
        except (KeyError, TypeError) as exc:
            raise LLMError(f"Unexpected Ollama response: {str(data)[:500]}") from exc

    def _call_anthropic(self, messages, system, temperature, max_tokens):
        if not self.settings.anthropic_api_key:
            raise LLMError("ANTHROPIC_API_KEY is not set")
        payload = {
            "model": self.settings.llm_model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": messages,
        }
        if system:
            payload["system"] = system
        data = self._post(
            ANTHROPIC_URL,
            payload,
            headers={
                "x-api-key": self.settings.anthropic_api_key,
                "anthropic-version": ANTHROPIC_VERSION,
            },
        )
        try:
            text = "".join(b["text"] for b in data["content"] if b.get("type") == "text")
            usage = data["usage"]
            return text, int(usage["input_tokens"]), int(usage["output_tokens"])
        except (KeyError, TypeError) as exc:
            raise LLMError(f"Unexpected Anthropic response: {str(data)[:500]}") from exc

    def _call_openai(self, messages, system, temperature, max_tokens):
        if not self.settings.openai_api_key:
            raise LLMError("OPENAI_API_KEY is not set")
        msgs = ([{"role": "system", "content": system}] if system else []) + messages
        data = self._post(
            OPENAI_URL,
            {
                "model": self.settings.llm_model,
                "messages": msgs,
                "temperature": temperature,
                "max_completion_tokens": max_tokens,
            },
            headers={"Authorization": f"Bearer {self.settings.openai_api_key}"},
        )
        try:
            usage = data["usage"]
            return (
                data["choices"][0]["message"]["content"],
                int(usage["prompt_tokens"]),
                int(usage["completion_tokens"]),
            )
        except (KeyError, TypeError, IndexError) as exc:
            raise LLMError(f"Unexpected OpenAI response: {str(data)[:500]}") from exc

    # --- logging -----------------------------------------------------------

    def _log(self, response: LLMResponse, tag: str) -> None:
        record = asdict(response)
        record.pop("text")
        record["tag"] = tag
        record["timestamp"] = datetime.now(UTC).isoformat(timespec="seconds")
        path = Path(self.settings.llm_log_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

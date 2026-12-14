"""Settings loaded from environment variables (and a local .env file)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

PROVIDERS = ("ollama", "anthropic", "openai")

# Used when LLM_MODEL is not set, so that switching provider is a one-line change.
DEFAULT_MODELS = {
    "ollama": "qwen2.5:7b",
    "anthropic": "claude-haiku-5-5",
    # No OpenAI default on purpose: set LLM_MODEL explicitly when using it.
}


class ConfigError(ValueError):
    """Raised when the environment holds an invalid configuration."""


@dataclass(frozen=True)
class Settings:
    llm_provider: str
    llm_model: str
    ollama_base_url: str
    ollama_num_ctx: int
    ollama_think: bool | None  # None = model default; False turns off reasoning output
    anthropic_api_key: str | None
    openai_api_key: str | None
    price_input_per_mtok: float | None
    price_output_per_mtok: float | None
    llm_timeout_s: float
    llm_log_path: str
    embedding_model: str


def _optional_float(name: str, env: dict[str, str]) -> float | None:
    raw = env.get(name, "").strip()
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be a number, got {raw!r}") from exc


def _optional_bool(name: str, env: dict[str, str]) -> bool | None:
    raw = env.get(name, "").strip().lower()
    if not raw:
        return None
    if raw in ("true", "1", "yes"):
        return True
    if raw in ("false", "0", "no"):
        return False
    raise ConfigError(f"{name} must be true or false, got {raw!r}")


def settings_from_env(env: dict[str, str]) -> Settings:
    """Build Settings from a mapping. Pure function, easy to test."""
    provider = env.get("LLM_PROVIDER", "ollama").strip().lower()
    if provider not in PROVIDERS:
        raise ConfigError(f"LLM_PROVIDER must be one of {PROVIDERS}, got {provider!r}")

    model = env.get("LLM_MODEL", "").strip() or DEFAULT_MODELS.get(provider, "")
    if not model:
        raise ConfigError(f"LLM_MODEL must be set when LLM_PROVIDER={provider}")

    return Settings(
        llm_provider=provider,
        llm_model=model,
        ollama_base_url=env.get("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/"),
        # Ollama's default context window is small; longer prompts are silently truncated.
        ollama_num_ctx=int(env.get("OLLAMA_NUM_CTX", "8192")),
        ollama_think=_optional_bool("OLLAMA_THINK", env),
        anthropic_api_key=env.get("ANTHROPIC_API_KEY") or None,
        openai_api_key=env.get("OPENAI_API_KEY") or None,
        price_input_per_mtok=_optional_float("LLM_PRICE_INPUT_PER_MTOK", env),
        price_output_per_mtok=_optional_float("LLM_PRICE_OUTPUT_PER_MTOK", env),
        llm_timeout_s=float(env.get("LLM_TIMEOUT_S", "120")),
        llm_log_path=env.get("LLM_LOG_PATH", "logs/llm_calls.jsonl"),
        embedding_model=env.get("EMBEDDING_MODEL", "intfloat/multilingual-e5-small"),
    )


def load_settings(env_file: str = ".env") -> Settings:
    """Read .env (if present) into the process environment, then build Settings."""
    load_dotenv(env_file, override=False)
    return settings_from_env(dict(os.environ))

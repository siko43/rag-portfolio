import pytest

from core.config import ConfigError, settings_from_env


def test_defaults_to_ollama_qwen():
    s = settings_from_env({})
    assert s.llm_provider == "ollama"
    assert s.llm_model == "qwen2.5:7b"
    assert s.price_input_per_mtok is None


def test_switching_provider_alone_picks_its_default_model():
    s = settings_from_env({"LLM_PROVIDER": "anthropic"})
    assert s.llm_model.startswith("claude-")


def test_explicit_model_overrides_default():
    s = settings_from_env({"LLM_PROVIDER": "ollama", "LLM_MODEL": "gemma3:4b"})
    assert s.llm_model == "gemma3:4b"


def test_openai_requires_explicit_model():
    with pytest.raises(ConfigError, match="LLM_MODEL"):
        settings_from_env({"LLM_PROVIDER": "openai"})


def test_unknown_provider_is_rejected():
    with pytest.raises(ConfigError, match="LLM_PROVIDER"):
        settings_from_env({"LLM_PROVIDER": "gpt"})


def test_bad_price_is_rejected():
    with pytest.raises(ConfigError, match="LLM_PRICE_INPUT_PER_MTOK"):
        settings_from_env({"LLM_PRICE_INPUT_PER_MTOK": "cheap"})


def test_empty_keys_become_none():
    s = settings_from_env({"ANTHROPIC_API_KEY": ""})
    assert s.anthropic_api_key is None


def test_ollama_think_is_optional_bool():
    assert settings_from_env({}).ollama_think is None
    assert settings_from_env({"OLLAMA_THINK": "false"}).ollama_think is False
    assert settings_from_env({"OLLAMA_THINK": "True"}).ollama_think is True
    with pytest.raises(ConfigError, match="OLLAMA_THINK"):
        settings_from_env({"OLLAMA_THINK": "maybe"})

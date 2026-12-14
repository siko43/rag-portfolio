import json

import httpx
import pytest

from core.config import settings_from_env
from core.llm import LLMClient, LLMError, compute_cost


def make_client(tmp_path, env, handler):
    env = {"LLM_LOG_PATH": str(tmp_path / "llm.jsonl"), **env}
    return LLMClient(settings_from_env(env), transport=httpx.MockTransport(handler))


def read_log(tmp_path):
    lines = (tmp_path / "llm.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def test_ollama_call_parses_tokens_and_logs_metadata_only(tmp_path):
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={"message": {"content": "Hej!"}, "prompt_eval_count": 12, "eval_count": 3},
        )

    client = make_client(tmp_path, {}, handler)
    r = client.chat([{"role": "user", "content": "secret question"}], system="sys", tag="t1")

    assert r.text == "Hej!"
    assert (r.input_tokens, r.output_tokens) == (12, 3)
    assert r.cost_usd == 0.0
    assert seen["url"].endswith("/api/chat")
    assert seen["body"]["messages"][0] == {"role": "system", "content": "sys"}
    assert seen["body"]["stream"] is False
    assert seen["body"]["options"]["num_ctx"] == 8192

    [record] = read_log(tmp_path)
    assert record["tag"] == "t1"
    assert record["input_tokens"] == 12
    assert "text" not in record
    assert "secret question" not in json.dumps(record)


def test_anthropic_call_uses_headers_and_prices(tmp_path):
    def handler(request):
        assert request.headers["x-api-key"] == "test-key"
        body = json.loads(request.content)
        assert body["system"] == "sys"
        return httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": "Svar"}],
                "usage": {"input_tokens": 1_000_000, "output_tokens": 500_000},
            },
        )

    env = {
        "LLM_PROVIDER": "anthropic",
        "ANTHROPIC_API_KEY": "test-key",
        "LLM_PRICE_INPUT_PER_MTOK": "1",
        "LLM_PRICE_OUTPUT_PER_MTOK": "4",
    }
    r = make_client(tmp_path, env, handler).chat([{"role": "user", "content": "q"}], system="sys")
    assert r.text == "Svar"
    assert r.cost_usd == pytest.approx(1 + 2)


def test_openai_call(tmp_path):
    def handler(request):
        assert request.headers["authorization"] == "Bearer k"
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "ok"}}],
                "usage": {"prompt_tokens": 5, "completion_tokens": 2},
            },
        )

    env = {"LLM_PROVIDER": "openai", "LLM_MODEL": "m", "OPENAI_API_KEY": "k"}
    r = make_client(tmp_path, env, handler).chat([{"role": "user", "content": "q"}])
    assert (r.text, r.input_tokens, r.output_tokens) == ("ok", 5, 2)
    assert r.cost_usd is None  # no price configured -> unknown, not 0


def test_http_error_is_raised_not_swallowed(tmp_path):
    client = make_client(tmp_path, {}, lambda req: httpx.Response(500, text="boom"))
    with pytest.raises(LLMError, match="HTTP 500"):
        client.chat([{"role": "user", "content": "q"}])


def test_missing_api_key_fails_before_request(tmp_path):
    def handler(request):
        raise AssertionError("should not be called")

    client = make_client(tmp_path, {"LLM_PROVIDER": "anthropic"}, handler)
    with pytest.raises(LLMError, match="ANTHROPIC_API_KEY"):
        client.chat([{"role": "user", "content": "q"}])


def test_malformed_response_raises(tmp_path):
    client = make_client(tmp_path, {}, lambda req: httpx.Response(200, json={"oops": 1}))
    with pytest.raises(LLMError, match="Unexpected Ollama response"):
        client.chat([{"role": "user", "content": "q"}])


def test_compute_cost():
    assert compute_cost("ollama", 10, 10, None, None) == 0.0
    assert compute_cost("anthropic", 10, 10, None, 1.0) is None
    assert compute_cost("openai", 2_000_000, 0, 0.5, 9.0) == pytest.approx(1.0)


def test_ollama_think_flag_is_sent_only_when_set(tmp_path):
    bodies = []

    def handler(request):
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json={"message": {"content": "x"}})

    make_client(tmp_path, {}, handler).chat([{"role": "user", "content": "q"}])
    make_client(tmp_path, {"OLLAMA_THINK": "false"}, handler).chat(
        [{"role": "user", "content": "q"}]
    )
    assert "think" not in bodies[0]
    assert bodies[1]["think"] is False

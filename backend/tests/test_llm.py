"""Provider selection and complete_json, with no network calls."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services import llm


def _clear_provider_env(monkeypatch):
    for name in (
        "AI_PROVIDER",
        "AI_MODEL",
        "AI_API_KEY",
        "AI_BASE_URL",
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "XAI_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)


def test_defaults_to_haiku_when_anthropic_key_is_set(monkeypatch):
    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant")
    assert llm.provider_name() == "anthropic"
    assert llm.model_name() == "claude-haiku-5-5"


def test_openai_key_alone_does_not_require_anthropic(monkeypatch):
    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai")
    assert llm.provider_name() == "openai"
    assert llm.model_name() == "gpt-4o-mini"
    llm.require_llm_config()


def test_xai_defaults_to_grok_4_3_not_flagship(monkeypatch):
    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("AI_PROVIDER", "xai")
    monkeypatch.setenv("XAI_API_KEY", "xai-key")
    assert llm.model_name() == "grok-4.3"
    assert llm.base_url("xai") == "https://api.x.ai/v1"


def test_ai_model_overrides_the_default(monkeypatch):
    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant")
    monkeypatch.setenv("AI_MODEL", "claude-sonnet-4-6")
    assert llm.model_name() == "claude-sonnet-4-6"


def test_missing_keys_names_every_provider(monkeypatch):
    _clear_provider_env(monkeypatch)
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        llm.require_llm_config()


@pytest.mark.asyncio
async def test_complete_json_uses_anthropic_messages(monkeypatch):
    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant")
    message = MagicMock()
    message.content = [MagicMock(text='{"ok": true}')]
    create = AsyncMock(return_value=message)
    client = MagicMock()
    client.messages.create = create
    with patch.object(llm, "AsyncAnthropic", return_value=client):
        result = await llm.complete_json("system", "user", 50)
    assert result == {"ok": True}
    assert create.await_args.kwargs["model"] == "claude-haiku-5-5"


@pytest.mark.asyncio
async def test_complete_json_posts_openai_chat(monkeypatch):
    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai")
    payload = {"choices": [{"message": {"content": json.dumps({"cover_letter": "Hi"})}}]}
    response = MagicMock(status_code=200)
    response.json.return_value = payload
    post = AsyncMock(return_value=response)

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            return await post(*args, **kwargs)

    with patch.object(llm.httpx, "AsyncClient", return_value=FakeClient()):
        result = await llm.complete_json("system", "user", 50)
    assert result == {"cover_letter": "Hi"}
    url = post.await_args.args[0]
    assert url == "https://api.openai.com/v1/chat/completions"
    assert post.await_args.kwargs["json"]["model"] == "gpt-4o-mini"

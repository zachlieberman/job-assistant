"""Model-agnostic JSON completions.

AI_PROVIDER selects anthropic, openai, openai-compat, or xai.
AI_MODEL overrides the cheap default for that provider.
The key is the provider's own variable, or AI_API_KEY when AI_PROVIDER is set.
"""

import json
import os
from typing import Any

import httpx
from anthropic import AsyncAnthropic
from dotenv import load_dotenv

load_dotenv()

PROVIDERS = ("anthropic", "openai", "openai-compat", "xai")

# Cheap defaults. Not Sonnet and not a Grok flagship.
DEFAULT_MODELS = {
    "anthropic": "claude-haiku-5-5",
    "openai": "gpt-4o-mini",
    "openai-compat": "gpt-4o-mini",
    "xai": "grok-4.3",
}

_DEFAULT_BASES = {
    "openai": "https://api.openai.com/v1",
    "xai": "https://api.x.ai/v1",
}

_ALIASES = {
    "claude": "anthropic",
    "grok": "xai",
    "openai_compat": "openai-compat",
    "openai-compatible": "openai-compat",
}

_KEY_ENV = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "openai-compat": "OPENAI_API_KEY",
    "xai": "XAI_API_KEY",
}


def provider_name() -> str:
    raw = os.getenv("AI_PROVIDER", "").strip().lower()
    if raw:
        name = _ALIASES.get(raw, raw)
        if name not in PROVIDERS:
            allowed = ", ".join(PROVIDERS)
            raise RuntimeError(f"AI_PROVIDER must be one of: {allowed}")
        return name
    if os.getenv("ANTHROPIC_API_KEY", "").strip():
        return "anthropic"
    if os.getenv("OPENAI_API_KEY", "").strip():
        return "openai"
    if os.getenv("XAI_API_KEY", "").strip():
        return "xai"
    if os.getenv("AI_API_KEY", "").strip():
        raise RuntimeError("AI_API_KEY is set but AI_PROVIDER is not — set AI_PROVIDER")
    raise RuntimeError(
        "No model provider is configured. Set ANTHROPIC_API_KEY, OPENAI_API_KEY, "
        "or XAI_API_KEY. Anthropic is not required when another provider is set."
    )


def model_name(provider: str | None = None) -> str:
    chosen = os.getenv("AI_MODEL", "").strip()
    if chosen:
        return chosen
    return DEFAULT_MODELS[provider or provider_name()]


def api_key(provider: str | None = None) -> str:
    name = provider or provider_name()
    specific = os.getenv(_KEY_ENV[name], "").strip()
    generic = os.getenv("AI_API_KEY", "").strip()
    key = specific or generic
    if not key:
        raise RuntimeError(
            f"{_KEY_ENV[name]} is not set for AI_PROVIDER={name}. "
            "You can set that variable or AI_API_KEY."
        )
    return key


def base_url(provider: str) -> str:
    override = os.getenv("AI_BASE_URL", "").strip()
    if provider == "openai-compat":
        if not override:
            raise RuntimeError("AI_BASE_URL is not set — required for AI_PROVIDER=openai-compat")
        return override.rstrip("/")
    if override and provider != "anthropic":
        return override.rstrip("/")
    return _DEFAULT_BASES[provider]


def require_llm_config() -> None:
    """Raise if the selected provider has no key. Used at startup."""
    name = provider_name()
    api_key(name)
    if name == "openai-compat":
        base_url(name)


def parse_json_content(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned
        cleaned = cleaned.rsplit("```", 1)[0].strip()
    try:
        value = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("Model returned invalid JSON") from None
        try:
            value = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError as exc:
            raise ValueError(f"Model returned invalid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError("Model returned invalid JSON")
    return value


async def _anthropic_text(system: str, user: str, max_tokens: int, model: str, key: str) -> str:
    kwargs: dict[str, Any] = {"api_key": key}
    override = os.getenv("AI_BASE_URL", "").strip()
    if override:
        kwargs["base_url"] = override
    client = AsyncAnthropic(**kwargs)
    response = await client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    parts = [block.text for block in response.content if getattr(block, "text", None)]
    if not parts:
        raise RuntimeError("Model returned an empty response")
    return "".join(parts)


def _error_detail(response: httpx.Response) -> str:
    try:
        body = response.json()
    except Exception:
        return ""
    err = body.get("error") if isinstance(body, dict) else None
    if isinstance(err, dict):
        return str(err.get("message") or "")[:200]
    if isinstance(err, str):
        return err[:200]
    return ""


async def _chat_text(
    *,
    url_base: str,
    key: str,
    model: str,
    system: str,
    user: str,
    max_tokens: int,
) -> str:
    payload = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "response_format": {"type": "json_object"},
    }
    async with httpx.AsyncClient(timeout=90) as client:
        response = await client.post(
            f"{url_base}/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json=payload,
        )
    if response.status_code >= 400:
        detail = _error_detail(response)
        suffix = f": {detail}" if detail else ""
        raise RuntimeError(f"Model request failed ({response.status_code}){suffix}")
    try:
        content = response.json()["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("Model returned an empty response") from exc
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("Model returned an empty response")
    return content


async def complete_json(system: str, user: str, max_tokens: int) -> dict[str, Any]:
    provider = provider_name()
    model = model_name(provider)
    key = api_key(provider)
    if provider == "anthropic":
        text = await _anthropic_text(system, user, max_tokens, model, key)
    else:
        text = await _chat_text(
            url_base=base_url(provider),
            key=key,
            model=model,
            system=system,
            user=user,
            max_tokens=max_tokens,
        )
    return parse_json_content(text)

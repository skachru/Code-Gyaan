"""Chat models via Anthropic (Claude API) or OpenRouter.

For learners: the agent talks to a model through `get_llm`, which returns a LangChain chat
model. Two providers are supported, and the API key decides which one is used:

- Anthropic: a key that starts with `sk-ant-` (ANTHROPIC_API_KEY). Calls go to the Claude API
  through `ChatAnthropic`, which uses Anthropic's official Python SDK.
- OpenRouter: any other key (OPENROUTER_API_KEY). One key fronts many providers, through
  OpenRouter's OpenAI-compatible endpoint.

With no key passed in, ANTHROPIC_API_KEY wins when both are set. LLM_PROVIDER=openrouter
overrides that.

Two tiers are named here instead of model ids: FAST for the many routine calls in the lessons,
STRONG for planning and review. Each provider maps them to its own models, so every lesson,
the UI and the tests follow a provider switch without changes. A full model id also works.
"""

from __future__ import annotations

import os

import httpx
from langchain_core.runnables import Runnable
from langchain_openai import ChatOpenAI

FAST = "fast"
STRONG = "strong"

ANTHROPIC = "anthropic"
OPENROUTER = "openrouter"
KEY_ENV = {ANTHROPIC: "ANTHROPIC_API_KEY", OPENROUTER: "OPENROUTER_API_KEY"}
MODELS = {
    ANTHROPIC: {FAST: "claude-sonnet-5-5", STRONG: "claude-opus-5-5"},
    OPENROUTER: {FAST: "openai/gpt-4.1-mini", STRONG: "anthropic/claude-sonnet-4.5"},
}
MODEL_NAMES = {
    "claude-sonnet-5-5": "Claude Sonnet 5.5",
    "claude-opus-5-5": "Claude Opus 5.5",
    "openai/gpt-4.1-mini": "GPT-4.1 Mini",
    "anthropic/claude-sonnet-4.5": "Claude Sonnet 4.5",
}

BASE_URL = "https://openrouter.ai/api/v1"
# Output room for whole generated files. Effort "high" because this agent writes and reviews
# code; Claude Opus 5.5 would otherwise default to "medium".
ANTHROPIC_MAX_TOKENS = 16000
ANTHROPIC_EFFORT = "high"

# gpt-4o-mini has no ZDR tool-calling endpoints; OpenRouter returns 404 and
# langchain-openai wraps it as OpenAIModelNotFoundError.
_OPENROUTER_FALLBACKS = (
    "openai/gpt-4.1-mini",
    "google/gemini-2.5-flash",
    "anthropic/claude-haiku-4.5",
)


def provider_for(api_key: str | None = None) -> str:
    """Name the provider: from the key's prefix if one is given, else from the environment."""
    if api_key:
        return ANTHROPIC if api_key.strip().startswith("sk-ant-") else OPENROUTER
    chosen = os.environ.get("LLM_PROVIDER", "").strip().lower()
    if chosen in KEY_ENV:
        return chosen
    return ANTHROPIC if os.environ.get("ANTHROPIC_API_KEY") else OPENROUTER


def model_id(model: str, provider: str) -> str:
    """Turn a tier (FAST or STRONG) into the provider's model id; pass a full id through."""
    return MODELS[provider].get(model, model)


def get_llm(model: str = FAST, temperature: float = 0.0, api_key: str | None = None):
    """Return a chat model for the chosen provider, or raise if its key is missing.

    `temperature` applies to OpenRouter only: current Claude models reject sampling settings.
    """
    provider = provider_for(api_key)
    key = (api_key or os.environ.get(KEY_ENV[provider], "")).strip()
    if not key:
        raise RuntimeError(
            "No API key. Copy .env.example to .env and set ANTHROPIC_API_KEY or OPENROUTER_API_KEY."
        )
    if provider == ANTHROPIC:
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(
            model=model_id(model, ANTHROPIC),
            api_key=key,
            max_tokens=ANTHROPIC_MAX_TOKENS,
            effort=ANTHROPIC_EFFORT,
        )
    full_id = model_id(model, OPENROUTER)
    fallbacks = [m for m in _OPENROUTER_FALLBACKS if m != full_id]
    return ChatOpenAI(
        model=full_id,
        api_key=key,
        base_url=BASE_URL,
        temperature=temperature,
        extra_body={"models": fallbacks, "route": "fallback"},
    )


def structured(llm, schema: type) -> Runnable:
    """Wrap a model so it returns instances of `schema` instead of free text."""
    if type(llm).__name__ == "ChatAnthropic":
        # Claude's native structured outputs. Current Claude models reject the forced tool
        # call that function_calling mode relies on.
        return llm.with_structured_output(schema, method="json_schema")
    # function_calling is the one method every OpenRouter provider translates;
    # json_schema mode is OpenAI-only.
    return llm.with_structured_output(schema, method="function_calling")


def check_models(models: tuple[str, ...] = (FAST, STRONG), client: httpx.Client | None = None,
                 provider: str = OPENROUTER, api_key: str | None = None) -> list[str]:
    """Return the model ids (tiers resolved) that the provider does not offer."""
    ids = [model_id(m, provider) for m in models]
    if provider == ANTHROPIC:
        import anthropic

        claude = anthropic.Anthropic(api_key=api_key)
        missing = []
        for full_id in ids:
            try:
                claude.models.retrieve(full_id)
            except anthropic.NotFoundError:
                missing.append(full_id)
        return missing
    client = client or httpx.Client(timeout=15)
    data = client.get(f"{BASE_URL}/models").json()["data"]
    available = {m["id"] for m in data}
    return [m for m in ids if m not in available]


def _result(ok: bool, message: str, label: str = "", usage=None, limit=None) -> dict:
    return {"ok": ok, "message": message, "label": label, "usage": usage, "limit": limit}


def _check_anthropic_key(key: str) -> dict:
    """Ask the Claude API whether a key is valid. It cannot see the account's credit balance."""
    import anthropic

    try:
        anthropic.Anthropic(api_key=key, max_retries=0, timeout=15).models.list(limit=1)
    except anthropic.AuthenticationError:
        return _result(False, "Anthropic says this key is not valid.")
    except anthropic.PermissionDeniedError:
        return _result(False, "Anthropic says this key may not list models.")
    except anthropic.APIStatusError as exc:
        return _result(False, f"Anthropic answered {exc.status_code}.")
    except anthropic.APIConnectionError as exc:
        return _result(False, f"Could not reach Anthropic: {exc}")
    return _result(True, "Key is valid (Anthropic). Credit is not checked.")


def check_key(api_key: str | None, client: httpx.Client | None = None) -> dict:
    """Ask the key's provider whether it is valid. Never raises; the answer is a dict.

    Returns {"ok": bool, "message": str, "label": str, "usage": float | None, "limit": float | None}.
    """
    key = (api_key or "").strip()
    if not key:
        return _result(False, "The key is empty.")
    if provider_for(key) == ANTHROPIC:
        return _check_anthropic_key(key)
    client = client or httpx.Client(timeout=15)
    try:
        response = client.get(f"{BASE_URL}/auth/key", headers={"Authorization": f"Bearer {key}"})
    except httpx.HTTPError as exc:
        return _result(False, f"Could not reach OpenRouter: {exc}")
    if response.status_code in (401, 403):
        return _result(False, "OpenRouter says this key is not valid.")
    if response.status_code != 200:
        return _result(False, f"OpenRouter answered {response.status_code}.")
    data = response.json().get("data", {})
    return _result(True, "Key is valid (OpenRouter).", str(data.get("label") or ""), data.get("usage"), data.get("limit"))

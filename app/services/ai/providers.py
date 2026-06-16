"""Configurable, multi-provider AI layer.

Each provider implements ``complete(system, prompt) -> (model, text)``. The
factory picks one by name; if no API key is configured it falls back to a
``NullProvider`` so the app never crashes and gives a clear, honest message.

This keeps clinical decision-support pluggable: add a provider by writing one
small class, no route changes required.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import httpx

from app.core.config import settings

_TIMEOUT = httpx.Timeout(45.0, connect=10.0)


class AIProvider(ABC):
    name: str = "base"

    @abstractmethod
    def complete(self, system: str, prompt: str) -> tuple[str, str]:
        """Return ``(model_name, completion_text)``."""

    @property
    @abstractmethod
    def configured(self) -> bool: ...


class NullProvider(AIProvider):
    name = "null"

    @property
    def configured(self) -> bool:
        return True

    def complete(self, system: str, prompt: str) -> tuple[str, str]:
        return (
            "none",
            "AI is not configured. Add an API key for Anthropic, OpenAI or "
            "Perplexity in your .env file to enable AI assistance. "
            "(This is a placeholder response so the workflow still works.)",
        )


class AnthropicProvider(AIProvider):
    name = "anthropic"

    @property
    def configured(self) -> bool:
        return bool(settings.anthropic_api_key)

    def complete(self, system: str, prompt: str) -> tuple[str, str]:
        model = settings.anthropic_model
        resp = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": settings.anthropic_api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": model,
                "max_tokens": 1024,
                "system": system,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        text = "".join(
            block.get("text", "") for block in data.get("content", [])
        ).strip()
        return model, text or "(empty response)"


class OpenAIProvider(AIProvider):
    name = "openai"

    @property
    def configured(self) -> bool:
        return bool(settings.openai_api_key)

    def complete(self, system: str, prompt: str) -> tuple[str, str]:
        model = settings.openai_model
        resp = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.openai_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        text = data["choices"][0]["message"]["content"].strip()
        return model, text


class PerplexityProvider(AIProvider):
    name = "perplexity"

    @property
    def configured(self) -> bool:
        return bool(settings.perplexity_api_key)

    def complete(self, system: str, prompt: str) -> tuple[str, str]:
        model = settings.perplexity_model
        resp = httpx.post(
            "https://api.perplexity.ai/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.perplexity_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        text = data["choices"][0]["message"]["content"].strip()
        return model, text


_REGISTRY: dict[str, type[AIProvider]] = {
    "anthropic": AnthropicProvider,
    "openai": OpenAIProvider,
    "perplexity": PerplexityProvider,
    "null": NullProvider,
}


def get_provider(name: str | None = None) -> AIProvider:
    """Resolve a provider, gracefully degrading to NullProvider."""
    chosen = (name or settings.ai_default_provider or "null").lower()
    provider = _REGISTRY.get(chosen, NullProvider)()
    if not provider.configured:
        return NullProvider()
    return provider

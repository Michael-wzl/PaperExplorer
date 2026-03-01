"""
LLM provider abstraction – swap between OpenAI, Azure, DeepSeek, Qwen (DashScope), Ollama, etc.
"""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from typing import AsyncIterator

from paperexplorer.config import LLMSettings, get_settings


# ── Message types ───────────────────────────────────────────

@dataclass
class Message:
    role: str  # system / user / assistant
    content: str


@dataclass
class LLMResponse:
    content: str
    model: str = ""
    usage: dict = field(default_factory=dict)


# ── Abstract base ───────────────────────────────────────────

class BaseLLM(abc.ABC):
    """All LLM providers must implement this interface."""

    def __init__(self, settings: LLMSettings | None = None):
        self.settings = settings or get_settings().llm

    @abc.abstractmethod
    async def chat(self, messages: list[Message], **kwargs) -> LLMResponse:
        ...

    @abc.abstractmethod
    async def stream(self, messages: list[Message], **kwargs) -> AsyncIterator[str]:
        ...

    async def ask(self, prompt: str, system: str = "", **kwargs) -> str:
        """Convenience: single-turn question → answer string."""
        msgs = []
        if system:
            msgs.append(Message(role="system", content=system))
        msgs.append(Message(role="user", content=prompt))
        resp = await self.chat(msgs, **kwargs)
        return resp.content


# ── OpenAI-compatible implementation ───────────────────────

class OpenAILLM(BaseLLM):
    """Works with OpenAI, Azure, DeepSeek, Qwen (DashScope), vLLM, and any OpenAI-compatible API."""

    def __init__(self, settings: LLMSettings | None = None):
        super().__init__(settings)
        self._client = None

    @property
    def client(self):
        if self._client is None:
            from openai import AsyncOpenAI

            kwargs: dict = {"api_key": self.settings.api_key}
            if self.settings.base_url:
                kwargs["base_url"] = self.settings.base_url
            self._client = AsyncOpenAI(**kwargs)
        return self._client

    def _build_params(self, messages: list[Message], **kwargs) -> dict:
        return {
            "model": kwargs.pop("model", self.settings.model),
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": kwargs.pop("temperature", self.settings.temperature),
            "max_tokens": kwargs.pop("max_tokens", self.settings.max_tokens),
            **kwargs,
        }

    async def chat(self, messages: list[Message], **kwargs) -> LLMResponse:
        params = self._build_params(messages, **kwargs)
        resp = await self.client.chat.completions.create(**params)
        choice = resp.choices[0]
        return LLMResponse(
            content=choice.message.content or "",
            model=resp.model,
            usage=resp.usage.model_dump() if resp.usage else {},
        )

    async def stream(self, messages: list[Message], **kwargs) -> AsyncIterator[str]:
        params = self._build_params(messages, stream=True, **kwargs)
        resp = await self.client.chat.completions.create(**params)
        async for chunk in resp:
            delta = chunk.choices[0].delta
            if delta and delta.content:
                yield delta.content


# ── Ollama implementation (local models) ───────────────────

class OllamaLLM(BaseLLM):
    """Talk to a local Ollama instance."""

    def __init__(self, settings: LLMSettings | None = None):
        super().__init__(settings)
        if not self.settings.base_url:
            self.settings.base_url = "http://localhost:11434"

    async def chat(self, messages: list[Message], **kwargs) -> LLMResponse:
        import httpx

        payload = {
            "model": kwargs.pop("model", self.settings.model),
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "options": {"temperature": self.settings.temperature},
        }
        async with httpx.AsyncClient(timeout=120) as client:
            r = await client.post(f"{self.settings.base_url}/api/chat", json=payload)
            r.raise_for_status()
            data = r.json()
        return LLMResponse(content=data["message"]["content"], model=data.get("model", ""))

    async def stream(self, messages: list[Message], **kwargs) -> AsyncIterator[str]:
        import httpx

        payload = {
            "model": kwargs.pop("model", self.settings.model),
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": True,
            "options": {"temperature": self.settings.temperature},
        }
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream("POST", f"{self.settings.base_url}/api/chat", json=payload) as resp:
                import json as _json

                async for line in resp.aiter_lines():
                    if line.strip():
                        data = _json.loads(line)
                        if "message" in data and data["message"].get("content"):
                            yield data["message"]["content"]


# ── DashScope / Qwen (阿里千问) implementation ─────────────────────────────────


class DashScopeLLM(BaseLLM):
    """Simple DashScope (Qwen) client using httpx to avoid compatibility/timeouts with AsyncOpenAI wrapper."""

    def __init__(self, settings: LLMSettings | None = None):
        super().__init__(settings)

    async def chat(self, messages: list[Message], **kwargs) -> LLMResponse:
        import httpx

        payload = {
            "model": kwargs.pop("model", self.settings.model),
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": kwargs.pop("temperature", self.settings.temperature),
            "max_tokens": kwargs.pop("max_tokens", self.settings.max_tokens),
        }

        headers = {"Authorization": f"Bearer {self.settings.api_key}"}

        async with httpx.AsyncClient(timeout=120) as client:
            r = await client.post(f"{self.settings.base_url}/chat/completions", json=payload, headers=headers)
            r.raise_for_status()
            data = r.json()

        # Try to extract content in OpenAI-like structure
        choice = (data.get("choices") or [None])[0]
        if choice is None:
            return LLMResponse(content=str(data), model=data.get("model", ""))

        message = choice.get("message") or {}
        content = message.get("content") or choice.get("text") or ""
        return LLMResponse(content=content, model=data.get("model", ""), usage=data.get("usage", {}))

    async def stream(self, messages: list[Message], **kwargs) -> AsyncIterator[str]:
        """Stream by consuming server-sent chunks, if DashScope supports it."""
        import httpx
        import json as _json

        payload = {
            "model": kwargs.pop("model", self.settings.model),
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": kwargs.pop("temperature", self.settings.temperature),
            "stream": True,
        }

        headers = {"Authorization": f"Bearer {self.settings.api_key}"}

        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream("POST", f"{self.settings.base_url}/chat/completions", json=payload, headers=headers) as resp:
                async for line in resp.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        part = _json.loads(line)
                    except Exception:
                        # Not JSON (could be plain text chunk)
                        yield line
                        continue
                    choice = (part.get("choices") or [None])[0]
                    if not choice:
                        continue
                    message = choice.get("delta") or choice.get("message") or {}
                    text = message.get("content") or message.get("text")
                    if text:
                        yield text


# ── Factory ─────────────────────────────────────────────────

_PROVIDERS: dict[str, type[BaseLLM]] = {
    "openai": OpenAILLM,
    "azure": OpenAILLM,
    "deepseek": OpenAILLM,
    "qwen": DashScopeLLM,         # 阿里千问 (DashScope)
    "dashscope": DashScopeLLM,    # alias
    "custom": OpenAILLM,
    "ollama": OllamaLLM,
}


class MockLLM(BaseLLM):
    """A tiny, deterministic mock LLM useful for tests and offline runs.

    Returns a simple JSON blob that mirrors the shape expected by
    AuthorProfiler. Activate by setting environment variable
    `LLM_PROVIDER=mock` or passing a settings object with provider='mock'.
    """

    async def chat(self, messages: list[Message], **kwargs) -> LLMResponse:
        # Build a minimal, safe JSON response that AuthorProfiler can parse.
        # Try to extract author name if available to make the mock slightly useful.
        author = "Unknown"
        if messages:
            # user message likely contains author/title; be forgiving
            for m in messages:
                if m.role == "user" and m.content:
                    # crude heuristic: name likely appears after 'Authors:' or 'authors='
                    import re

                    mtxt = m.content
                    m = re.search(r"Authors?:\s*([^\\n,.]{2,80})", mtxt, re.I)
                    if m:
                        author = m.group(1).split(',')[0].strip()
                        break
        payload = {
            "name": author,
            "affiliation": "Unknown",
            "short_intro": f"Mock profile for {author}",
            "research_areas": [],
            "notable_works": [],
            "collaborations": [],
            "confidence": "Low",
            "sources": [],
        }
        import json

        return LLMResponse(content=json.dumps(payload), model="mock")

    async def stream(self, messages: list[Message], **kwargs) -> AsyncIterator[str]:
        # For streaming, yield the same JSON in one chunk
        import json

        yield json.dumps({"name": "Unknown", "affiliation": "Unknown", "short_intro": "Mock"})


# Register mock provider for easy offline testing
_PROVIDERS["mock"] = MockLLM


def get_llm(settings: LLMSettings | None = None, secondary: bool = False) -> BaseLLM:
    """Factory: return the right LLM backend based on config."""
    s = settings or get_settings().llm
    # Shortcut: tests or CI can force a deterministic mock provider without
    # overwriting LLM_PROVIDER by setting PAPEREXPLORER_USE_MOCK_LLM=1 in env.
    import os
    if os.environ.get("PAPEREXPLORER_USE_MOCK_LLM"):
        return MockLLM(s)
    if secondary and s.secondary_provider:
        s = LLMSettings(
            provider=s.secondary_provider,
            model=s.secondary_model,
            api_key=s.secondary_api_key or s.api_key,
            base_url=s.base_url,
            temperature=s.temperature,
            max_tokens=s.max_tokens,
        )
    provider_key = s.provider.lower()
    cls = _PROVIDERS.get(provider_key, OpenAILLM)
    return cls(s)

"""HTTP client for the Ollama chat API. No model is downloaded here."""

import os
from dataclasses import dataclass

import httpx


class OllamaError(RuntimeError):
    """The configured model service could not provide a valid answer."""


@dataclass(frozen=True)
class ChatResult:
    content: str
    usage: dict[str, int | float]


def response_usage(data: dict) -> dict[str, int | float]:
    usage = {}
    for source, target in (("prompt_eval_count", "prompt_tokens"), ("eval_count", "completion_tokens")):
        value = data.get(source)
        if type(value) is int and value >= 0:
            usage[target] = value
    duration = data.get("total_duration")
    if type(duration) is int and duration >= 0:
        usage["total_duration_ms"] = duration / 1_000_000
    return usage


class OllamaClient:
    def __init__(self, base_url: str, model: str, timeout: float = 60, transport: httpx.BaseTransport | None = None):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.transport = transport

    @classmethod
    def from_env(cls) -> "OllamaClient":
        return cls(os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"), os.getenv("OLLAMA_MODEL", ""))

    def chat(self, messages: list[dict[str, str]]) -> str:
        return self.chat_with_usage(messages).content

    def chat_with_usage(self, messages: list[dict[str, str]]) -> ChatResult:
        if not self.model:
            raise OllamaError("OLLAMA_MODEL is not configured")
        try:
            with httpx.Client(timeout=self.timeout, transport=self.transport) as client:
                response = client.post(
                    f"{self.base_url}/api/chat",
                    json={"model": self.model, "messages": messages, "stream": False},
                )
                response.raise_for_status()
                data = response.json()
                content = data["message"]["content"]
                if not isinstance(content, str) or not content.strip():
                    raise ValueError("Empty model response")
                return ChatResult(content.strip(), response_usage(data))
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise OllamaError("Ollama request failed") from exc

"""HTTP client for llama-server (OpenAI-compatible chat completions).

``LlamaClient.generate(messages)`` mirrors :class:`~src.openrouter_client.OpenRouterClient`
so you can swap cloud vs local LLM in ``ChatSession`` with one constructor change.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

import requests

from .exceptions import LlamaClientError
from .llama_utils import extract_assistant_text

logger = logging.getLogger(__name__)

Message = dict[str, str]


class LlamaClient:
    """Client for ``POST /v1/chat/completions`` on a running llama-server."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8080",
        *,
        temperature: float = 0.2,
        max_tokens: int = 256,
        timeout: float = 300.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.temperature = temperature
        self.max_tokens = max_tokens
        self._timeout = timeout
        logger.info("LlamaClient initialized (base_url=%s)", self.base_url)

    @classmethod
    def from_config(cls, config: Any) -> "LlamaClient":
        """Build a client from :class:`~llama_config.LlamaConfig`."""
        return cls(
            config.base_url,
            temperature=config.temperature,
            max_tokens=config.effective_max_tokens,
            timeout=config.request_timeout_sec,
        )

    @property
    def chat_completions_url(self) -> str:
        return f"{self.base_url}/v1/chat/completions"

    def chat_completion(
        self,
        messages: list[Message],
        *,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> dict[str, Any]:
        """Return the full JSON body from llama-server."""
        if not messages:
            raise LlamaClientError("chat_completion() requires a non-empty messages list.")

        payload = {
            "messages": messages,
            "temperature": self.temperature if temperature is None else temperature,
            "max_tokens": self.max_tokens if max_tokens is None else max_tokens,
        }

        try:
            response = requests.post(
                self.chat_completions_url,
                json=payload,
                timeout=self._timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.RequestException as exc:
            raise LlamaClientError(f"llama-server request failed: {exc}") from exc
        except ValueError as exc:
            raise LlamaClientError(f"Invalid JSON from llama-server: {exc}") from exc

    def generate(self, messages: list[Message]) -> str:
        """Return assistant reply text only (drop-in for OpenRouterClient.generate).

        Uses :func:`~llama_utils.extract_assistant_text` so reasoning models still
        return usable text when ``content`` is empty.
        """
        data = self.chat_completion(messages)
        try:
            message = data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LlamaClientError(f"Unexpected llama-server response shape: {data}") from exc

        text, note = extract_assistant_text(message)
        if note:
            logger.warning("LlamaClient note: %s", note)
        if not text:
            raise LlamaClientError(note or "Empty assistant response.")
        return text

    def generate_with_meta(
        self, messages: list[Message]
    ) -> tuple[str, dict[str, Any], Optional[str]]:
        """Return ``(reply_text, full_response_json, optional_note)``."""
        data = self.chat_completion(messages)
        message = data["choices"][0]["message"]
        text, note = extract_assistant_text(message)
        return text, data, note

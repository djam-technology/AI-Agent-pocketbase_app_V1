"""LLM call layer.

``OpenRouterClient`` is the ONLY place in this codebase that talks to
OpenRouter. It knows nothing about PocketBase, users, or sessions -- it
just takes an already-formatted list of OpenAI-style chat messages and
returns the assistant's text.

This mirrors the request shape used in ``Resources/AI_Agent_test.ipynb``
(Cell 2), wrapped as a reusable, parametrized class so other providers
(OpenAI, Gemini direct, Claude, etc.) can later be swapped in behind the
same ``generate(messages) -> str`` interface without touching
``ChatSession``.
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Iterator
from typing import Any

import requests

from .exceptions import OpenRouterClientError

logger = logging.getLogger(__name__)

Message = dict[str, Any]


def _openrouter_text(content: Any) -> str:
    """Turn an OpenRouter content field into plain text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("text"):
                parts.append(str(item["text"]))
        return "".join(parts)
    return ""


def openrouter_headers(api_key: str) -> dict[str, str]:
    """Auth plus the app name OpenRouter uses for usage tracking.

    ``OPENROUTER_REFERER`` and ``OPENROUTER_TITLE`` come from ``.env``.
    """
    referer = os.getenv("OPENROUTER_REFERER", "https://localDjamAI.com").strip()
    title = os.getenv("OPENROUTER_TITLE", "DjamAI Local Chat").strip()
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "X-OpenRouter-Title": title,
    }
    if referer:
        headers["Referer"] = referer
        headers["HTTP-Referer"] = referer
    return headers


class OpenRouterClient:
    """Reusable client for the OpenRouter chat-completions API."""

    _ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"
    _EMBEDDINGS_ENDPOINT = "https://openrouter.ai/api/v1/embeddings"

    def _headers(self) -> dict[str, str]:
        return openrouter_headers(self._api_key)

    def __init__(
        self,
        api_key: str,
        model: str = "google/gemini-2.5-flash",
        temperature: float = 0.2,
        max_tokens: int = 4096,
        timeout: float = 60.0,
        embedding_model: str = "openai/text-embedding-3-small",
    ) -> None:
        """Initialize the OpenRouter client.

        Args:
            api_key: Your OpenRouter API key.
            model: Model identifier, e.g. ``"google/gemini-2.5-flash"``.
            temperature: Sampling temperature (0.0 = deterministic,
                1.0 = more creative).
            max_tokens: Maximum number of tokens in the response.
            timeout: HTTP request timeout, in seconds.
            embedding_model: Model identifier used by :meth:`embed`, e.g.
                ``"openai/text-embedding-3-small"``. OpenRouter exposes an
                OpenAI-compatible ``/embeddings`` endpoint, so the same
                API key covers both chat and embeddings.

        Raises:
            ValueError: If ``api_key`` is empty.
        """
        if not api_key:
            raise ValueError("OpenRouterClient requires a non-empty api_key.")

        self._api_key = api_key
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self._timeout = timeout
        self.embedding_model = embedding_model
        logger.info("OpenRouterClient initialized (model=%s)", model)

    def _chat_body(self, messages: list[Message], *, stream: bool, sampling: dict[str, Any]) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": sampling.get("temperature", self.temperature),
            "max_tokens": sampling.get("max_tokens", self.max_tokens),
        }
        if stream:
            body["stream"] = True
        frequency_penalty = sampling.get("frequency_penalty")
        if frequency_penalty is not None:
            body["frequency_penalty"] = frequency_penalty
        return body

    def generate(self, messages: list[Message], **sampling: Any) -> str:
        """Send a formatted conversation to OpenRouter and return the reply text.

        Args:
            messages: A list of OpenAI/OpenRouter-format messages, e.g.
                ``[{"role": "system", "content": "..."},
                {"role": "user", "content": "..."}]``.

        Returns:
            Only the assistant's response text (``choices[0].message.content``).

        Raises:
            OpenRouterClientError: If the HTTP call fails, the API returns
                a non-OK status, or the response cannot be parsed.
        """
        if not messages:
            raise OpenRouterClientError("generate() requires a non-empty messages list.")

        try:
            response = requests.post(
                self._ENDPOINT,
                headers=self._headers(),
                json=self._chat_body(messages, stream=False, sampling=sampling),
                timeout=self._timeout,
            )
        except requests.RequestException as exc:
            logger.error("OpenRouter request failed: %s", exc)
            raise OpenRouterClientError(f"OpenRouter request failed: {exc}") from exc

        if not response.ok:
            logger.error(
                "OpenRouter returned an error status %s: %s",
                response.status_code,
                response.text,
            )
            raise OpenRouterClientError(
                f"OpenRouter error {response.status_code}: {response.text}"
            )

        try:
            result: dict[str, Any] = response.json()
            content: str = result["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            logger.error("Failed to parse OpenRouter response: %s", exc)
            raise OpenRouterClientError(f"Failed to parse OpenRouter response: {exc}") from exc

        logger.info("OpenRouter generated a %d-character response", len(content))
        return content

    def stream_deltas(self, messages: list[Message], **sampling: Any) -> Iterator[str]:
        """Yield assistant text deltas from an OpenAI-style SSE stream."""
        if not messages:
            raise OpenRouterClientError("stream_deltas() requires a non-empty messages list.")
        try:
            response = requests.post(
                self._ENDPOINT,
                headers={**self._headers(), "Accept-Encoding": "identity"},
                json=self._chat_body(messages, stream=True, sampling=sampling),
                timeout=self._timeout,
                stream=True,
            )
        except requests.RequestException as exc:
            raise OpenRouterClientError(f"OpenRouter stream failed: {exc}") from exc
        if not response.ok:
            detail = response.text
            response.close()
            raise OpenRouterClientError(
                f"OpenRouter error {response.status_code}: {detail}"
            )
        produced = ""
        try:
            for line in response.iter_lines(decode_unicode=True):
                if not line or not line.startswith("data:"):
                    continue
                data = line[len("data:") :].strip()
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                except ValueError:
                    continue
                choices = chunk.get("choices") or []
                if not choices:
                    continue
                choice = choices[0]
                delta_obj = choice.get("delta") or {}
                content = delta_obj.get("content")
                if content is None:
                    content = (choice.get("message") or {}).get("content")
                text = _openrouter_text(content)
                if produced and text.startswith(produced):
                    text = text[len(produced) :]
                if text:
                    produced += text
                    yield text
        finally:
            response.close()

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Create embedding vectors for one or more texts.

        Calls OpenRouter's OpenAI-compatible ``/embeddings`` endpoint using
        :attr:`embedding_model`. Sending all texts in a single request keeps
        the number of round-trips low; callers that need batching should
        chunk their input before calling this method.

        Args:
            texts: The list of strings to embed. Must be non-empty.

        Returns:
            A list of embedding vectors, one per input text, in the same
            order as ``texts``.

        Raises:
            OpenRouterClientError: If the HTTP call fails, the API returns a
                non-OK status, or the response cannot be parsed.
        """
        if not texts:
            raise OpenRouterClientError("embed() requires a non-empty texts list.")

        try:
            response = requests.post(
                self._EMBEDDINGS_ENDPOINT,
                headers=self._headers(),
                json={
                    "model": self.embedding_model,
                    "input": texts,
                },
                timeout=self._timeout,
            )
        except requests.RequestException as exc:
            logger.error("OpenRouter embeddings request failed: %s", exc)
            raise OpenRouterClientError(
                f"OpenRouter embeddings request failed: {exc}"
            ) from exc

        if not response.ok:
            logger.error(
                "OpenRouter embeddings returned an error status %s: %s",
                response.status_code,
                response.text,
            )
            raise OpenRouterClientError(
                f"OpenRouter embeddings error {response.status_code}: {response.text}"
            )

        try:
            result: dict[str, Any] = response.json()
            vectors = [item["embedding"] for item in result["data"]]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            logger.error("Failed to parse OpenRouter embeddings response: %s", exc)
            raise OpenRouterClientError(
                f"Failed to parse OpenRouter embeddings response: {exc}"
            ) from exc

        logger.info("OpenRouter created %d embedding(s)", len(vectors))
        return vectors

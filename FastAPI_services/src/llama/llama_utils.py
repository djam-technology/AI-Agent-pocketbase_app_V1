"""Small helpers for local GGUF / llama-server chat responses."""

from __future__ import annotations

from typing import Any, Optional


def is_reasoning_model(model_name: str) -> bool:
    """Return True for R1 / DeepSeek-style models that emit ``reasoning_content``."""
    lower = (model_name or "").lower()
    return "r1" in lower or "deepseek" in lower


def default_max_tokens(model_name: str, *, reasoning: int = 768, instruct: int = 256) -> int:
    """Suggest ``max_tokens`` based on the model filename."""
    return reasoning if is_reasoning_model(model_name) else instruct


def extract_assistant_text(message: dict[str, Any]) -> tuple[str, Optional[str]]:
    """Return ``(text_to_show, optional_note)`` from a chat completion message.

    Reasoning models may put chain-of-thought in ``reasoning_content`` and the
    final answer in ``content``. If ``content`` is empty, fall back to reasoning.
    """
    content = (message.get("content") or "").strip()
    reasoning = (message.get("reasoning_content") or "").strip()

    if content:
        return content, None
    if reasoning:
        return reasoning, (
            "Only reasoning_content returned (no final answer in content). "
            "Increase max_tokens for R1 models or inspect reasoning_content."
        )
    return "", "Empty response — try increasing max_tokens."

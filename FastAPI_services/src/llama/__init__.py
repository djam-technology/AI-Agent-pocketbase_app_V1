"""Local llama.cpp integration (llama-server + HTTP client).

| Module | Role |
|--------|------|
| ``llama_config`` | Paths, ports, validation |
| ``llama_server_manager`` | Start/stop llama-server subprocess |
| ``llama_client`` | ``generate(messages) -> str`` (OpenAI-compatible HTTP) |
| ``llama_utils`` | Reasoning-model helpers |
"""

from .exceptions import LlamaClientError, LlamaServerError
from .llama_client import LlamaClient
from .llama_config import LlamaConfig, resolve_path
from .llama_server_manager import LlamaServerManager
from .llama_utils import default_max_tokens, extract_assistant_text, is_reasoning_model

__all__ = [
    "LlamaClient",
    "LlamaClientError",
    "LlamaConfig",
    "LlamaServerError",
    "LlamaServerManager",
    "default_max_tokens",
    "extract_assistant_text",
    "is_reasoning_model",
    "resolve_path",
]

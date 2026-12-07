"""Configuration for local llama.cpp / llama-server."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from ..env_load import load_app_env

from .exceptions import LlamaServerError
from .llama_utils import default_max_tokens, is_reasoning_model


def resolve_path(path_str: str, base_dir: Path) -> Path:
    """Resolve ``path_str`` relative to ``base_dir`` unless already absolute."""
    p = Path(path_str)
    return p if p.is_absolute() else (base_dir / p).resolve()


def _env(name: str, default: str = "") -> str:
    """Return stripped env value, or ``default`` when unset/blank."""
    value = os.getenv(name)
    if value is None or not str(value).strip():
        return default
    return str(value).strip()


def _env_int(name: str, default: int) -> int:
    raw = _env(name, "")
    if not raw:
        return default
    return int(raw)


def _env_float(name: str, default: float) -> float:
    raw = _env(name, "")
    if not raw:
        return default
    return float(raw)


@dataclass
class LlamaConfig:
    """Paths and HTTP settings for a local llama-server instance.

    Designed to be constructed explicitly (notebook, FastAPI, tests) or loaded
    from environment variables via :meth:`from_env`.
    """

    server_bin: Path
    model_path: Path
    host: str = "127.0.0.1"
    port: int = 8080
    start_timeout_sec: int = 180
    request_timeout_sec: float = 300.0
    temperature: float = 0.2
    max_tokens: Optional[int] = None
    mmproj_path: Optional[Path] = None

    @property
    def bin_dir(self) -> Path:
        return self.server_bin.parent

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    @property
    def health_url(self) -> str:
        return f"{self.base_url}/health"

    @property
    def chat_completions_url(self) -> str:
        return f"{self.base_url}/v1/chat/completions"

    @property
    def model_name(self) -> str:
        return self.model_path.name

    @property
    def is_reasoning_model(self) -> bool:
        return is_reasoning_model(self.model_name)

    @property
    def effective_max_tokens(self) -> int:
        if self.max_tokens is not None:
            return self.max_tokens
        return default_max_tokens(self.model_name)

    @classmethod
    def from_env(
        cls,
        base_dir: Optional[Path] = None,
        *,
        model_path: Optional[Path] = None,
        model_filename: str = "qwen2.5-1.5b-instruct-q4_k_m.gguf",
        models_dir: str = "Local_llm",
        env_file: Optional[Path] = None,
    ) -> "LlamaConfig":
        """Load config from ``.env.example`` + ``.env`` + code defaults.

        Args:
            base_dir: Directory for relative paths (defaults to ``Path.cwd()``).
                For the webapp, pass the pocketbase_app root so ``Local_llm/``
                and ``Local_llm/llama.cpp/...`` resolve correctly.
            model_path: Explicit GGUF path (wins over ``MODEL_PATH`` / filename).
            model_filename: GGUF file name when ``MODEL_PATH`` / ``model_path`` unset.
            models_dir: Folder containing GGUF files (relative to ``base_dir``).
            env_file: Explicit ``.env`` path; defaults to ``base_dir / ".env"``.
        """
        root = (base_dir or Path.cwd()).resolve()
        load_app_env(root, secret_file=env_file or root / ".env")

        server_bin = resolve_path(
            _env("LLAMA_SERVER_BIN", "Local_llm/llama.cpp/build/bin/llama-server"),
            root,
        )
        if model_path is not None:
            resolved_model = Path(model_path).resolve()
        elif _env("MODEL_PATH"):
            resolved_model = resolve_path(_env("MODEL_PATH"), root)
        else:
            resolved_model = resolve_path(
                f"{models_dir.rstrip('/')}/{model_filename}",
                root,
            )

        max_tokens_env = _env("LLAMA_MAX_TOKENS", "")
        max_tokens = int(max_tokens_env) if max_tokens_env.isdigit() else None

        return cls(
            server_bin=server_bin,
            model_path=resolved_model,
            host=_env("LLAMA_SERVER_HOST", "127.0.0.1"),
            port=_env_int("LLAMA_SERVER_PORT", 8080),
            start_timeout_sec=_env_int("LLAMA_START_TIMEOUT_SEC", 180),
            request_timeout_sec=_env_float("LLAMA_REQUEST_TIMEOUT_SEC", 300.0),
            temperature=_env_float("LLAMA_TEMPERATURE", 0.2),
            max_tokens=max_tokens,
        )

    def with_model_path(
        self, model_path: Path, mmproj_path: Optional[Path] = None
    ) -> "LlamaConfig":
        """Return a copy pointing at a different GGUF file and optional mmproj."""
        projector = Path(mmproj_path).resolve() if mmproj_path is not None else None
        return LlamaConfig(
            server_bin=self.server_bin,
            model_path=Path(model_path).resolve(),
            host=self.host,
            port=self.port,
            start_timeout_sec=self.start_timeout_sec,
            request_timeout_sec=self.request_timeout_sec,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            mmproj_path=projector,
        )

    def validate(self, *, require_model: bool = True) -> None:
        """Ensure binaries, shared libs, and (optionally) model file exist."""
        if not self.server_bin.is_file():
            raise FileNotFoundError(
                f"llama-server not found at {self.server_bin}. "
                "Build: cd llm/llama.cpp && cmake --build build --target llama-server"
            )

        server_impl = self.bin_dir / "libllama-server-impl.so"
        server_size_kb = self.server_bin.stat().st_size / 1024
        if server_size_kb < 100 and not server_impl.is_file():
            raise LlamaServerError(
                f"llama-server looks incomplete ({server_size_kb:.0f} KB) and "
                f"{server_impl.name} is missing. Rebuild llama-server."
            )

        if require_model and not self.model_path.is_file():
            raise FileNotFoundError(
                f"Model not found at {self.model_path}. "
                "Upload a GGUF via Settings or place it under Local_llm/."
            )
        if self.mmproj_path is not None and not self.mmproj_path.is_file():
            raise FileNotFoundError(
                f"mmproj file not found at {self.mmproj_path}."
            )

"""Process-wide llama-server lifecycle for on-demand local chat models."""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Optional

from .llama import LlamaClient, LlamaConfig, LlamaServerError, LlamaServerManager
from .local_models_catalog import app_root

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_manager: Optional[LlamaServerManager] = None
_loaded_model: Optional[Path] = None
_base_config: Optional[LlamaConfig] = None


def _get_base_config() -> LlamaConfig:
    global _base_config
    if _base_config is None:
        # Placeholder model path; ensure_model replaces it before start.
        placeholder = app_root() / "Local_llm" / ".placeholder.gguf"
        _base_config = LlamaConfig.from_env(
            app_root(),
            model_path=placeholder,
            models_dir="Local_llm",
            env_file=app_root() / ".env",
        )
        _base_config.validate(require_model=False)
    return _base_config


def ensure_model(model_path: Path) -> LlamaClient:
    """Start or switch llama-server to ``model_path``, then return a client.

    Restarts only when the process is down or a different GGUF is requested.
    """
    global _manager, _loaded_model

    path = Path(model_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Local model file not found: {path}")

    with _lock:
        base = _get_base_config()
        config = base.with_model_path(path)
        config.validate(require_model=True)

        need_start = (
            _manager is None
            or _loaded_model is None
            or _loaded_model != path
            or not _manager.is_reachable()
        )

        if need_start:
            if _manager is not None:
                try:
                    _manager.stop(also_by_port=True)
                except Exception as exc:  # noqa: BLE001 — best-effort cleanup
                    logger.warning("Error stopping previous llama-server: %s", exc)

            _manager = LlamaServerManager(config)
            try:
                _manager.start(replace_existing=True)
            except LlamaServerError:
                _manager = None
                _loaded_model = None
                raise
            _loaded_model = path
            logger.info("Local llama-server loaded model %s", path.name)
        else:
            # Keep manager config in sync for client settings.
            assert _manager is not None
            _manager.config = config

        assert _manager is not None
        return LlamaClient.from_config(_manager.config)


def stop_runtime() -> None:
    """Stop the managed llama-server (app shutdown)."""
    global _manager, _loaded_model
    with _lock:
        if _manager is not None:
            try:
                msg = _manager.stop(also_by_port=True)
                logger.info(msg)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Error stopping llama-server on shutdown: %s", exc)
            _manager = None
            _loaded_model = None

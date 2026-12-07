"""Local sentence-transformer embedding client for knowledge-base RAG."""

from __future__ import annotations

import json
import logging
import re
import shutil
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol

import numpy as np

logger = logging.getLogger(__name__)


class EmbeddingClient(Protocol):
    """Common interface for online and local embedding providers."""

    embedding_model: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


DEFAULT_LOCAL_EMBEDDING_MODEL = "intfloat/multilingual-e5-small"
_DEFAULT_MODELS: list[dict[str, Any]] = [
    {
        "id": DEFAULT_LOCAL_EMBEDDING_MODEL,
        "label": "Multilingual E5 Small",
        "directory": "multilingual-e5-small",
        "enabled": True,
    },
    {
        "id": "TaylorAI/bge-micro-v2",
        "label": "BGE Micro v2 (English)",
        "directory": "bge-micro-v2",
        "enabled": True,
    },
]
_DIR_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _catalog_path() -> Path:
    return _app_root() / "Local_llm" / "embedding_models.json"


def _directory_for(model_id: str) -> str:
    return _DIR_RE.sub("-", model_id).strip("-") or "embedding-model"


def load_embedding_catalog() -> list[dict[str, Any]]:
    path = _catalog_path()
    if not path.is_file():
        save_embedding_catalog([dict(item) for item in _DEFAULT_MODELS])
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raw = []
    models: list[dict[str, Any]] = []
    if isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                continue
            model_id = str(item.get("id") or "").strip()
            if not model_id or "/" not in model_id:
                continue
            models.append(
                {
                    "id": model_id,
                    "label": str(item.get("label") or model_id),
                    "directory": str(item.get("directory") or _directory_for(model_id)),
                    "enabled": bool(item.get("enabled", True)),
                }
            )
    if not models:
        models = [dict(item) for item in _DEFAULT_MODELS]
        save_embedding_catalog(models)
    return models


def save_embedding_catalog(models: list[dict[str, Any]]) -> None:
    path = _catalog_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(models, indent=2) + "\n", encoding="utf-8")


def embedding_model_info(model_id: str) -> dict[str, Any] | None:
    for item in load_embedding_catalog():
        if item["id"] == model_id:
            return item
    return None


def public_embedding_models() -> list[dict[str, Any]]:
    return [
        {"id": item["id"], "label": item["label"], "enabled": item["enabled"]}
        for item in load_embedding_catalog()
    ]


def add_embedding_model(model_id: str, label: str) -> list[dict[str, Any]]:
    model_id = model_id.strip()
    if not model_id or "/" not in model_id or any(ch in model_id for ch in "\n\r "):
        raise ValueError("Enter a Hugging Face model id such as intfloat/multilingual-e5-small.")
    models = load_embedding_catalog()
    if any(item["id"] == model_id for item in models):
        raise ValueError("That embedding model is already in the list.")
    models.append(
        {
            "id": model_id,
            "label": label.strip() or model_id,
            "directory": _directory_for(model_id),
            "enabled": True,
        }
    )
    save_embedding_catalog(models)
    return public_embedding_models()


def set_embedding_enabled(model_id: str, enabled: bool) -> list[dict[str, Any]]:
    models = load_embedding_catalog()
    found = False
    for item in models:
        if item["id"] == model_id:
            item["enabled"] = enabled
            found = True
    if not found:
        raise KeyError(model_id)
    save_embedding_catalog(models)
    return public_embedding_models()


def delete_embedding_model(model_id: str) -> list[dict[str, Any]]:
    models = load_embedding_catalog()
    target = next((item for item in models if item["id"] == model_id), None)
    if target is None:
        raise KeyError(model_id)
    remaining = [item for item in models if item["id"] != model_id]
    save_embedding_catalog(remaining)
    _load_model.cache_clear()
    directory = _directory_for(str(target["directory"]))
    folder = (_app_root() / "Local_llm" / directory).resolve()
    root = (_app_root() / "Local_llm").resolve()
    if folder != root and root in folder.parents and folder.is_dir():
        shutil.rmtree(folder)
    return public_embedding_models()


def _app_root() -> Path:
    return Path(__file__).resolve().parents[2]


@lru_cache(maxsize=8)
def _load_model(model_id: str) -> Any:
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError(
            "Local embeddings require sentence-transformers. "
            "Install the FastAPI_services requirements and restart the service."
        ) from exc

    model_info = embedding_model_info(model_id)
    if model_info is None:
        raise ValueError(f"Unsupported local embedding model: {model_id}")

    model_path = _app_root() / "Local_llm" / model_info["directory"]
    if (model_path / "modules.json").is_file():
        logger.info("Loading local embedding model from %s", model_path)
        return SentenceTransformer(str(model_path), local_files_only=True)

    logger.info("Downloading local embedding model %s on first use", model_id)
    model = SentenceTransformer(model_id)
    model_path.mkdir(parents=True, exist_ok=True)
    model.save(str(model_path))
    return model


class LocalEmbeddingClient:
    """Create embeddings locally with a cached Sentence Transformers model."""

    embedding_provider = "local"

    def __init__(self, model_id: str = DEFAULT_LOCAL_EMBEDDING_MODEL) -> None:
        if embedding_model_info(model_id) is None:
            raise ValueError(f"Unsupported local embedding model: {model_id}")
        self.embedding_model = model_id

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            raise ValueError("embed() requires a non-empty texts list.")

        model = _load_model(self.embedding_model)
        try:
            vectors = model.encode(
                texts,
                convert_to_numpy=True,
                show_progress_bar=False,
            )
        except Exception as exc:
            raise RuntimeError(
                f"Local embedding model '{self.embedding_model}' failed: {exc}"
            ) from exc

        array = np.asarray(vectors, dtype=float)
        if array.ndim == 1:
            array = array.reshape(1, -1)
        if array.shape[0] != len(texts):
            raise RuntimeError(
                f"Local embedding model returned {array.shape[0]} vectors "
                f"for {len(texts)} input texts."
            )
        return array.tolist()

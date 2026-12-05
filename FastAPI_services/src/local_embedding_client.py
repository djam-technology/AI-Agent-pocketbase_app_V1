"""Local sentence-transformer embedding client for knowledge-base RAG."""

from __future__ import annotations

import logging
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
LOCAL_EMBEDDING_MODELS: dict[str, dict[str, str]] = {
    DEFAULT_LOCAL_EMBEDDING_MODEL: {
        "label": "Multilingual E5 Small",
        "directory": "multilingual-e5-small",
    },
    "TaylorAI/bge-micro-v2": {
        "label": "BGE Micro v2 (English)",
        "directory": "bge-micro-v2",
    },
}


def _app_root() -> Path:
    return Path(__file__).resolve().parents[2]


@lru_cache(maxsize=len(LOCAL_EMBEDDING_MODELS))
def _load_model(model_id: str) -> Any:
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError(
            "Local embeddings require sentence-transformers. "
            "Install the FastAPI_services requirements and restart the service."
        ) from exc

    model_info = LOCAL_EMBEDDING_MODELS.get(model_id)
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
        if model_id not in LOCAL_EMBEDDING_MODELS:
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

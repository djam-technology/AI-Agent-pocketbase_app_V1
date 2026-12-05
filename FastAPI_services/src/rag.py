"""Retrieval half of the RAG pipeline (PocketBase-backed).

``RAG`` is a refactor of ``Resources/querykb_v2.py`` reduced to a **retriever**:
it loads candidate embedding chunks from PocketBase (optionally scoped by
company/topic/user), embeds the query, ranks chunks by cosine similarity, and
returns either the ranked hits or a ready-to-inject context string. The
reference implementation's one-shot ``askAI`` is intentionally omitted -- here
retrieval is consumed by :class:`~src.chat_session.ChatSession` so answers keep
full conversation memory.

PocketBase 0.39.8 has no native vector index, so similarity is computed in
Python (numpy) over the pre-filtered candidate set.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Optional

import numpy as np

from .exceptions import RAGError
from .local_embedding_client import EmbeddingClient
from .openrouter_client import OpenRouterClient
from .pocketbase_client import PocketBaseClient

logger = logging.getLogger(__name__)

Hit = tuple[float, str, dict[str, Any]]  # (score, text, metadata)


EmbeddingClientFactory = Callable[[str, Optional[str]], EmbeddingClient]


class RAG:
    """Cosine-similarity retriever over PocketBase-stored embeddings."""

    def __init__(
        self,
        pocketbase_client: PocketBaseClient,
        openrouter_client: Optional[OpenRouterClient] = None,
        *,
        embedding_client_factory: Optional[EmbeddingClientFactory] = None,
        company: Optional[str] = None,
        topic: Optional[str] = None,
        user_id: Optional[str] = None,
        auto_load: bool = False,
    ) -> None:
        """Initialize the retriever.

        Args:
            pocketbase_client: Source of the stored embedding chunks.
            openrouter_client: Backward-compatible online embedding client.
            embedding_client_factory: Creates a matching online or local
                embedding client based on the stored chunk metadata.
            company: Optional company scope applied when loading chunks.
            topic: Optional topic scope applied when loading chunks.
            user_id: Optional owner scope applied when loading chunks.
            auto_load: If True, load matching chunks into memory immediately.
        """
        self.pb = pocketbase_client
        self.llm = openrouter_client
        self.embedding_client_factory = embedding_client_factory
        self.company = company
        self.topic = topic
        self.user_id = user_id
        self._chunks: list[dict[str, Any]] = []
        if auto_load:
            self.load_embeddings()

    def load_embeddings(
        self,
        company: Optional[str] = None,
        topic: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> int:
        """Load candidate chunks from PocketBase into memory.

        Any argument left as ``None`` falls back to the value provided at
        construction time. Passing an explicit value overrides it and also
        updates the stored scope for later reloads.

        Args:
            company: Company scope override.
            topic: Topic scope override.
            user_id: Owner scope override.

        Returns:
            The number of chunks loaded.

        Raises:
            RAGError: If loading from PocketBase fails.
        """
        if company is not None:
            self.company = company
        if topic is not None:
            self.topic = topic
        if user_id is not None:
            self.user_id = user_id

        try:
            self._chunks = self.pb.load_embeddings(
                company=self.company, topic=self.topic, user_id=self.user_id
            )
        except Exception as exc:  # noqa: BLE001
            raise RAGError(f"Failed to load embeddings: {exc}") from exc

        logger.info(
            "RAG loaded %d chunk(s) (company=%s, topic=%s, user=%s)",
            len(self._chunks),
            self.company,
            self.topic,
            self.user_id,
        )
        return len(self._chunks)

    @property
    def is_loaded(self) -> bool:
        """Whether any candidate chunks are currently in memory."""
        return bool(self._chunks)

    @staticmethod
    def cosine_similarity(a: Any, b: Any) -> float:
        """Cosine similarity between two vectors.

        Args:
            a: First vector.
            b: Second vector.

        Returns:
            Similarity in ``[-1, 1]`` (``0.0`` if either vector is zero).
        """
        a, b = np.array(a, dtype=float), np.array(b, dtype=float)
        denom = np.linalg.norm(a) * np.linalg.norm(b)
        if denom == 0:
            return 0.0
        return float(np.dot(a, b) / denom)

    def search(self, query: str, top_k: int = 5) -> list[Hit]:
        """Return the ``top_k`` most similar chunks to ``query``.

        Lazily loads chunks (using the constructor scope) if none are in
        memory yet.

        Args:
            query: The search text.
            top_k: Number of hits to return.

        Returns:
            A list of ``(score, text, metadata)`` tuples, highest score first.

        Raises:
            RAGError: If there is nothing to search or embedding fails.
        """
        if not self._chunks:
            self.load_embeddings()
        if not self._chunks:
            raise RAGError(
                "No embeddings visible for "
                f"company={self.company!r}, topic={self.topic!r}. "
                "If documents exist for this knowledge base but retrieval fails for "
                "another user in the same company, open PocketBase Admin → "
                "Collections → embeddings → API Rules and set List/View to: "
                '@request.auth.id != "" && company = @request.auth.company '
                "(PocketBase returns an empty list when the List rule hides rows)."
            )

        configs = {
            self._embedding_config(item.get("metadata") or {}) for item in self._chunks
        }
        if len(configs) != 1:
            raise RAGError(
                "This knowledge base contains chunks created with different "
                "embedding models. Rebuild it using one embedding model."
            )
        provider, model = configs.pop()

        try:
            client = self._get_embedding_client(provider, model)
            query_vec = client.embed([query])[0]
        except Exception as exc:  # noqa: BLE001
            raise RAGError(f"Failed to embed query: {exc}") from exc

        scored: list[Hit] = []
        for item in self._chunks:
            score = self.cosine_similarity(query_vec, item["embedding"])
            scored.append((score, item.get("text", ""), item.get("metadata", {})))

        scored.sort(key=lambda x: x[0], reverse=True)
        return scored[:top_k]

    @staticmethod
    def _embedding_config(metadata: dict[str, Any]) -> tuple[str, Optional[str]]:
        provider = str(metadata.get("embedding_provider") or "online")
        model = metadata.get("embedding_model")
        return provider, str(model) if model else None

    def _get_embedding_client(
        self, provider: str, model: Optional[str]
    ) -> EmbeddingClient:
        if (
            provider == "online"
            and self.llm is not None
            and (model is None or self.llm.embedding_model == model)
        ):
            return self.llm
        if self.embedding_client_factory is not None:
            return self.embedding_client_factory(provider, model)
        if self.llm is not None and provider == "online":
            return self.llm
        raise RAGError(
            f"No embedding client is configured for provider={provider!r}, model={model!r}."
        )

    def retrieve_context(self, query: str, k: int = 5) -> str:
        """Return the top-k chunk texts joined into a single context string.

        This is the method consumed by :class:`~src.chat_session.ChatSession`
        to ground replies.

        Args:
            query: The user's question.
            k: Number of chunks to include.

        Returns:
            The concatenated chunk texts (empty string if nothing matches).
        """
        hits = self.search(query, top_k=k)
        return "\n\n".join(text for _, text, _ in hits)

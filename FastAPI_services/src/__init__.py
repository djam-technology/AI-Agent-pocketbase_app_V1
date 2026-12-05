"""Reusable building blocks for the PocketBase-backed AI chat assistant.

This package intentionally keeps concerns separate so the architecture can
grow (RAG, new LLM providers, new channels like WhatsApp/Telegram/Email/Voice)
without reshaping existing code:

- ``pocketbase_client``: all PocketBase persistence (users, chat history,
  documents, embeddings).
- ``openrouter_client``: Online Models chat + embeddings (OpenRouter).
- ``llama``: local llama-server client / process helpers.
- ``local_models_catalog``: Local_llm/ GGUF catalog (models.json).
- ``env_load``: load ``.env.example`` then gitignored ``.env``.
- ``llama_runtime``: on-demand llama-server singleton for chat.
- ``chat_session``: orchestration/memory glue, with optional RAG grounding.
- ``vector_store``: knowledge-base ingestion (load/chunk/embed/store).
- ``rag``: cosine-similarity retrieval over PocketBase-stored embeddings.
"""

from .chat_session import ChatSession
from .exceptions import (
    AuthenticationError,
    ChatSessionError,
    OpenRouterClientError,
    PocketBaseClientError,
    RAGError,
    VectorStoreError,
)
from .openrouter_client import OpenRouterClient
from .pocketbase_client import PocketBaseClient
from .rag import RAG
from .vector_store import VectorStore

__all__ = [
    "ChatSession",
    "PocketBaseClient",
    "OpenRouterClient",
    "VectorStore",
    "RAG",
    "PocketBaseClientError",
    "AuthenticationError",
    "OpenRouterClientError",
    "ChatSessionError",
    "VectorStoreError",
    "RAGError",
]

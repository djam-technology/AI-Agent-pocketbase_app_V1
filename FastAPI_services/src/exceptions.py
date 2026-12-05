"""Custom exception hierarchy for the AI chat assistant.

Keeping dedicated exception types lets callers (notebooks, future web/bot
front-ends) catch specific failure modes instead of relying on whatever
raw exception a third-party SDK or HTTP library happens to raise.
"""


class PocketBaseClientError(Exception):
    """Raised when a PocketBase operation fails (network, validation, etc.)."""


class AuthenticationError(PocketBaseClientError):
    """Raised when login fails or an operation requires an authenticated user."""


class OpenRouterClientError(Exception):
    """Raised when a call to the OpenRouter API fails or returns bad data."""


class ChatSessionError(Exception):
    """Raised when ``ChatSession`` is used incorrectly (e.g. no active session)."""


class PocketBaseServerError(Exception):
    """Raised when the local PocketBase server process fails to start or stop."""


class VectorStoreError(Exception):
    """Raised when building/storing a knowledge-base vector store fails."""


class RAGError(Exception):
    """Raised when a RAG retrieval operation fails or is misconfigured."""

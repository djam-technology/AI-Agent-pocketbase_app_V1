"""Conversation orchestration and memory management.

``ChatSession`` glues :class:`~src.pocketbase_client.PocketBaseClient`
(storage) and any LLM client that implements ``generate(messages) -> str``
(OpenRouter or local llama-server) together via dependency injection.
It contains no provider-specific code of its own -- it only knows how to:

1. Load previous messages for a session.
2. Append a new user message.
3. Ask the LLM client for a reply.
4. Persist the reply.
5. Keep an in-memory mirror of the conversation for fast access.

Because both dependencies are injected through the constructor, this
class is agnostic to the concrete storage backend or LLM provider, which
is what keeps the architecture open to future extensions (RAG, other LLM
providers, WhatsApp/Telegram/Email/Voice front-ends, etc.) without any
changes here.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Optional, Protocol, runtime_checkable

from .exceptions import ChatSessionError, RAGError
from .pocketbase_client import PocketBaseClient

if TYPE_CHECKING:  # avoid a hard import cycle / optional dependency at runtime
    from .rag import RAG

logger = logging.getLogger(__name__)

HistoryEntry = dict[str, str]  # {"role": ..., "message": ...}


@runtime_checkable
class ChatLLM(Protocol):
    """Minimal interface shared by OpenRouterClient and LlamaClient."""

    def generate(self, messages: list[dict[str, str]]) -> str: ...


class ChatSession:
    """Manages a single, persisted, multi-turn conversation."""

    def __init__(
        self,
        pocketbase_client: PocketBaseClient,
        llm_client: ChatLLM,
        system_prompt: str,
        rag: Optional["RAG"] = None,
        rag_top_k: int = 5,
    ) -> None:
        """Initialize a chat session manager.

        Args:
            pocketbase_client: Storage backend for users/chat history.
            llm_client: LLM backend used to generate replies
                (``OpenRouterClient`` or ``LlamaClient``).
            system_prompt: The system prompt sent with every request.
                Can be changed at any time via the ``system_prompt``
                attribute (e.g. ``session.system_prompt = "..."``).
            rag: Optional retriever (:class:`~src.rag.RAG`). When provided,
                each turn retrieves knowledge-base context for the user's
                message and injects it into that turn's system message,
                grounding replies without altering stored history/memory.
                Leave as ``None`` for plain (non-RAG) chat.
            rag_top_k: How many chunks to retrieve per turn when ``rag`` is set.
        """
        self.pb = pocketbase_client
        self.llm = llm_client
        self.system_prompt = system_prompt
        self.rag = rag
        self.rag_top_k = rag_top_k

        self.user_id: str | None = None
        self.session_id: str | None = None
        self.session_name: str | None = None
        self._history: list[HistoryEntry] = []

    # ------------------------------------------------------------------
    # Session lifecycle
    # ------------------------------------------------------------------
    def start_new_session(self, user_id: str, session_name: str | None = None) -> str:
        """Start a brand-new, empty chat session for a user.

        Args:
            user_id: Id of the ``users`` record starting the session.
            session_name: Optional display name for the session (e.g.
                entered by the user). Stored alongside every message
                saved in this session so it can later be shown by name
                in a session picker. Not persisted until the first
                message is saved.

        Returns:
            The newly generated session id.
        """
        self.user_id = user_id
        self.session_id = self.pb.create_session_id()
        self.session_name = session_name
        self._history = []
        logger.info("Started new session %s for user %s", self.session_id, user_id)
        return self.session_id

    def continue_session(self, user_id: str, session_id: str) -> list[HistoryEntry]:
        """Resume an existing chat session, reloading its history from PocketBase.

        Args:
            user_id: Id of the ``users`` record that owns the session.
            session_id: The session id to resume.

        Returns:
            The reloaded conversation history, oldest message first.
        """
        self.user_id = user_id
        self.session_id = session_id
        self.session_name = self.pb.get_session_name(user_id, session_id)
        self._history = self.pb.load_chat_history(user_id, session_id)
        logger.info(
            "Resumed session %s for user %s (%d prior message(s))",
            session_id,
            user_id,
            len(self._history),
        )
        return self._history

    # ------------------------------------------------------------------
    # Conversation
    # ------------------------------------------------------------------
    def chat(self, user_input: str) -> str:
        """Send a user message and return the assistant's reply.

        This method automatically:

        1. Persists the user message to PocketBase.
        2. Builds the full message payload (system prompt + optional
           retrieved knowledge-base context + history + new user message).
        3. Calls the LLM to generate a reply.
        4. Persists the assistant reply to PocketBase.
        5. Updates the in-memory history.

        When a :class:`~src.rag.RAG` retriever was injected, the relevant
        knowledge-base context is retrieved for ``user_input`` and appended
        to *this turn's* system message only. Stored history and the
        persisted messages are unchanged, so conversation memory is fully
        preserved.

        Args:
            user_input: The new message from the user.

        Returns:
            The assistant's reply text.

        Raises:
            ChatSessionError: If no session has been started/resumed yet.
        """
        if self.user_id is None or self.session_id is None:
            raise ChatSessionError(
                "No active session. Call start_new_session() or continue_session() first."
            )

        self.pb.save_message(
            self.user_id, self.session_id, "user", user_input, session_name=self.session_name
        )
        self._history.append({"role": "user", "message": user_input})

        system_content = self._build_system_content(user_input)
        payload = [{"role": "system", "content": system_content}]
        payload += [{"role": entry["role"], "content": entry["message"]} for entry in self._history]

        answer = self.llm.generate(payload)

        self.finish_turn(answer)
        return answer

    def begin_turn(self, user_input: str) -> list[dict[str, str]]:
        """Persist the user turn and return the text payload for the LLM.

        The caller may replace the last user ``content`` with multimodal parts
        (images) before streaming. Stored history stays plain text.
        """
        if self.user_id is None or self.session_id is None:
            raise ChatSessionError(
                "No active session. Call start_new_session() or continue_session() first."
            )
        stored = user_input.strip() or "[image]"
        self.pb.save_message(
            self.user_id, self.session_id, "user", stored, session_name=self.session_name
        )
        self._history.append({"role": "user", "message": stored})
        system_content = self._build_system_content(stored)
        payload: list[dict[str, str]] = [{"role": "system", "content": system_content}]
        payload += [
            {"role": entry["role"], "content": entry["message"]} for entry in self._history
        ]
        return payload

    def finish_turn(self, answer: str) -> None:
        """Persist the assistant reply after a streamed completion."""
        if self.user_id is None or self.session_id is None:
            raise ChatSessionError(
                "No active session. Call start_new_session() or continue_session() first."
            )
        text = (answer or "").strip()
        if not text:
            text = "(empty reply)"
        self.pb.save_message(
            self.user_id,
            self.session_id,
            "assistant",
            text,
            session_name=self.session_name,
        )
        self._history.append({"role": "assistant", "message": text})

    def _build_system_content(self, user_input: str) -> str:
        """Build this turn's system message, optionally grounded with RAG context.

        Without a retriever this simply returns the base ``system_prompt``.
        With one, it appends the retrieved knowledge-base context so the model
        answers from those sources. Retrieval failures are surfaced rather than
        silently degrading to plain chat.

        Args:
            user_input: The user's message for this turn.

        Returns:
            The system message content to send for this turn.
        """
        if self.rag is None:
            return self.system_prompt

        try:
            context = self.rag.retrieve_context(user_input, k=self.rag_top_k)
        except Exception as exc:  # noqa: BLE001 - preserve the failure for the caller
            logger.exception("RAG retrieval failed; refusing ungrounded chat")
            raise RAGError(f"RAG retrieval failed; no answer was generated: {exc}") from exc

        if not context.strip():
            raise RAGError("RAG returned no usable context; no answer was generated.")

        return (
            f"{self.system_prompt}\n\n"
            "Answer the user's current question using only the knowledge base "
            "context below. Ignore earlier assistant messages as factual sources. "
            "If the answer is not in this context, say you could not find it; "
            "do not guess or add outside facts. Answer in the language of the "
            "user's question.\n\n"
            f"--- Knowledge base context ---\n{context}\n--- End context ---"
        )

    # ------------------------------------------------------------------
    # Inspection helpers
    # ------------------------------------------------------------------
    def get_history(self) -> list[HistoryEntry]:
        """Return the in-memory conversation history for the active session.

        Returns:
            A list of ``{"role": ..., "message": ...}`` dicts, oldest first.
        """
        return list(self._history)

    def print_history(self) -> None:
        """Pretty-print the active session's conversation to stdout."""
        if not self._history:
            print("(no messages yet)")
            return
        for entry in self._history:
            print(f"[{entry['role']}] {entry['message']}")

    def clear_history(self) -> int:
        """Clear all persisted messages for the active session and reset in-memory history.

        The session id itself remains active and usable afterwards --
        only its messages are wiped, mirroring
        :meth:`~src.pocketbase_client.PocketBaseClient.clear_history`.

        Returns:
            The number of chathistory records deleted from PocketBase.

        Raises:
            ChatSessionError: If no session has been started/resumed yet.
        """
        if self.session_id is None:
            raise ChatSessionError(
                "No active session. Call start_new_session() or continue_session() first."
            )
        deleted = self.pb.clear_history(self.session_id)
        self._history = []
        logger.info("Cleared %d message(s) for session %s", deleted, self.session_id)
        return deleted

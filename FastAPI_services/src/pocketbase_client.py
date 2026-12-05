"""PocketBase persistence layer.

``PocketBaseClient`` is the ONLY place in this codebase that talks to
PocketBase. It knows nothing about LLMs, prompts, or OpenRouter -- it
simply authenticates users and reads/writes rows in the ``users`` and
``chathistory`` collections.

Keeping this isolated means the storage backend (PocketBase today) could
later be swapped for something else without touching ``OpenRouterClient``
or ``ChatSession``.
"""

from __future__ import annotations

import logging
import os
import uuid
from typing import Any, Optional

from pocketbase import PocketBase
from pocketbase.errors import ClientResponseError

try:  # FileUpload is only needed for optional document-file uploads.
    from pocketbase.models import FileUpload
except Exception:  # pragma: no cover - keeps import resilient across SDK versions
    FileUpload = None  # type: ignore[assignment]

from .exceptions import AuthenticationError, PocketBaseClientError

logger = logging.getLogger(__name__)

USERS_COLLECTION = "users"
CHATHISTORY_COLLECTION = "chathistory"
DOCUMENTS_COLLECTION = "documents"
EMBEDDINGS_COLLECTION = "embeddings"
# The chunk's text is stored under this column in the `embeddings`
# collection. Kept as a single constant so the PocketBase-specific column
# name can change without rippling into VectorStore/RAG, which only ever
# see the public "text" key returned/accepted by save_embeddings/load_embeddings.
EMBEDDINGS_TEXT_FIELD = "chunk_text"


class PocketBaseClient:
    """Thin, typed wrapper around the PocketBase Python SDK.

    Handles user authentication/registration and chat-history persistence
    for the ``users`` and ``chathistory`` collections described in the
    project spec. No AI/LLM logic lives here.
    """

    def __init__(self, base_url: str) -> None:
        """Initialize the PocketBase client.

        Args:
            base_url: Base URL of the running PocketBase instance,
                e.g. ``"http://127.0.0.1:8090"``.
        """
        self._base_url = base_url
        self._client = PocketBase(base_url)
        self._auth_record: Optional[dict[str, Any]] = None
        logger.info("PocketBaseClient initialized for %s", base_url)

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------
    def login(self, email: str, password: str) -> dict[str, Any]:
        """Authenticate a user against the ``users`` collection.

        Args:
            email: The user's email address.
            password: The user's password.

        Returns:
            The authenticated user record as a dict.

        Raises:
            AuthenticationError: If the credentials are invalid or the
                request otherwise fails.
        """
        try:
            auth_data = self._client.collection(USERS_COLLECTION).auth_with_password(
                email, password
            )
        except ClientResponseError as exc:
            message = self._describe_error(exc, f"Login for '{email}'", USERS_COLLECTION)
            logger.error(message)
            raise AuthenticationError(message) from exc
        except Exception as exc:  # noqa: BLE001 - surface any SDK error uniformly
            logger.error("Unexpected error during login for %s: %s", email, exc)
            raise AuthenticationError(f"Login failed for '{email}': {exc}") from exc

        record = self._record_to_dict(getattr(auth_data, "record", auth_data))
        self._auth_record = record
        logger.info("User '%s' logged in (id=%s)", email, record.get("id"))
        return record

    def authenticate_with_token(self, token: str) -> dict[str, Any]:
        """Authenticate using an existing PocketBase JWT (e.g. from the browser).

        Used by the FastAPI sidecar: the web UI logs in via the PocketBase JS
        SDK and forwards ``pb.authStore.token`` on each AI request. This method
        installs that token, validates it with ``auth-refresh``, and caches
        the user record so subsequent CRUD calls run as that user.

        Args:
            token: A non-empty PocketBase auth JWT.

        Returns:
            The authenticated user record as a dict.

        Raises:
            AuthenticationError: If the token is missing, expired, or rejected.
        """
        if not token or not str(token).strip():
            raise AuthenticationError("Missing PocketBase auth token.")

        try:
            self._client.auth_store.save(str(token).strip(), None)
            auth_data = self._client.collection(USERS_COLLECTION).auth_refresh()
        except ClientResponseError as exc:
            message = self._describe_error(exc, "Auth refresh with token", USERS_COLLECTION)
            logger.error(message)
            self._auth_record = None
            raise AuthenticationError(message) from exc
        except Exception as exc:  # noqa: BLE001
            logger.error("Unexpected error during token auth: %s", exc)
            self._auth_record = None
            raise AuthenticationError(f"Token authentication failed: {exc}") from exc

        record = self._record_to_dict(getattr(auth_data, "record", auth_data))
        self._auth_record = record
        logger.info(
            "Authenticated via token (id=%s, email=%s)",
            record.get("id"),
            record.get("email"),
        )
        return record

    def create_user(
        self,
        fullname: str,
        email: str,
        password: str,
        password_confirm: str,
        company: Optional[str] = None,
        role: Optional[str] = None,
        phone: Optional[str] = None,
    ) -> dict[str, Any]:
        """Register a new user in the ``users`` auth collection.

        Args:
            fullname: The user's full name.
            email: The user's email address.
            password: The account password.
            password_confirm: Must match ``password`` (required by
                PocketBase auth collections).
            company: Optional company name.
            role: Optional role label.
            phone: Optional phone number.

        Returns:
            The newly created user record as a dict.

        Raises:
            PocketBaseClientError: If the creation request fails
                (e.g. duplicate email, validation error).
        """
        payload: dict[str, Any] = {
            "fullname": fullname,
            "email": email,
            "password": password,
            "passwordConfirm": password_confirm,
            "emailVisibility": True,
        }
        if company is not None:
            payload["company"] = company
        if role is not None:
            payload["role"] = role
        if phone is not None:
            payload["phone"] = phone

        try:
            record = self._client.collection(USERS_COLLECTION).create(payload)
        except ClientResponseError as exc:
            message = self._describe_error(exc, f"Creating user '{email}'", USERS_COLLECTION)
            logger.error(message)
            raise PocketBaseClientError(message) from exc
        except Exception as exc:  # noqa: BLE001
            logger.error("Unexpected error creating user %s: %s", email, exc)
            raise PocketBaseClientError(f"Failed to create user '{email}': {exc}") from exc

        logger.info("Created new user '%s'", email)
        return self._record_to_dict(record)

    def get_user(self) -> dict[str, Any]:
        """Return the currently authenticated user's record.

        Returns:
            The cached user record from the most recent ``login`` call.

        Raises:
            AuthenticationError: If no user is currently logged in.
        """
        if self._auth_record is None:
            raise AuthenticationError("No authenticated user. Call login() first.")
        return self._auth_record

    def logout(self) -> None:
        """Log out the currently authenticated user.

        Clears both the SDK's internal auth store (token + model) and this
        client's cached user record. Safe to call even if no one is
        currently logged in.
        """
        self._client.auth_store.clear()
        self._auth_record = None
        logger.info("User logged out")

    @property
    def is_logged_in(self) -> bool:
        """Whether a user is currently authenticated on this client."""
        return self._auth_record is not None

    # ------------------------------------------------------------------
    # Chat session / history
    # ------------------------------------------------------------------
    @staticmethod
    def create_session_id() -> str:
        """Generate a new, unique chat session id.

        Returns:
            A string of the form ``"session_<uuid4>"``.
        """
        return f"session_{uuid.uuid4()}"

    def save_message(
        self,
        user_id: str,
        session_id: str,
        role: str,
        message: str,
        session_name: Optional[str] = None,
    ) -> dict[str, Any]:
        """Persist a single chat message to the ``chathistory`` collection.

        Args:
            user_id: Id of the ``users`` record this message belongs to.
            session_id: The chat session this message belongs to.
            role: One of ``"user"``, ``"assistant"``, or ``"system"``.
            message: The message text.
            session_name: Optional display name for this session. When
                given, it is stored alongside the message so the session
                can later be shown by name (e.g. in a session picker)
                instead of by its raw id.

        Returns:
            The created chathistory record as a dict.

        Raises:
            PocketBaseClientError: If the write fails.
        """
        payload: dict[str, Any] = {
            "user": user_id,
            "session_id": session_id,
            "role": role,
            "message": message,
        }
        if session_name is not None:
            payload["session_name"] = session_name
        try:
            record = self._client.collection(CHATHISTORY_COLLECTION).create(payload)
        except ClientResponseError as exc:
            message = self._describe_error(
                exc, f"Saving message (session={session_id}, role={role})", CHATHISTORY_COLLECTION
            )
            logger.error(message)
            raise PocketBaseClientError(message) from exc
        except Exception as exc:  # noqa: BLE001
            logger.error(
                "Unexpected error saving message (session=%s, role=%s): %s",
                session_id,
                role,
                exc,
            )
            raise PocketBaseClientError(f"Failed to save message: {exc}") from exc

        return self._record_to_dict(record)

    def load_chat_history(self, user_id: str, session_id: str) -> list[dict[str, Any]]:
        """Load all messages for a given user/session, oldest first.

        Args:
            user_id: Id of the ``users`` record.
            session_id: The chat session to load.

        Returns:
            A list of ``{"role": ..., "message": ...}`` dicts in
            chronological order.

        Raises:
            PocketBaseClientError: If the read fails.
        """
        query = {
            "filter": self._client.filter(
                "user = {:user_id} && session_id = {:session_id}",
                {"user_id": user_id, "session_id": session_id},
            ),
            "sort": "created",
        }
        try:
            records = self._client.collection(CHATHISTORY_COLLECTION).get_full_list(
                query_params=query
            )
        except ClientResponseError as exc:
            message = self._describe_error(
                exc, f"Loading chat history (session={session_id})", CHATHISTORY_COLLECTION
            )
            logger.error(message)
            raise PocketBaseClientError(message) from exc
        except Exception as exc:  # noqa: BLE001
            logger.error(
                "Unexpected error loading history (session=%s): %s", session_id, exc
            )
            raise PocketBaseClientError(f"Failed to load chat history: {exc}") from exc

        history = [self._record_to_dict(record) for record in records]
        return [{"role": r["role"], "message": r["message"]} for r in history]

    def list_sessions(self, user_id: str) -> list[dict[str, str]]:
        """List a user's chat sessions with their display name, most recent first.

        PocketBase filters have no native ``DISTINCT``, so this fetches all
        of the user's chathistory rows and de-duplicates client-side.

        Args:
            user_id: Id of the ``users`` record.

        Returns:
            A list of ``{"session_id": ..., "name": ...}`` dicts, ordered
            by most recent activity first. ``name`` falls back to the raw
            session id for sessions that were never given a
            ``session_name`` (e.g. saved before naming was supported).

        Raises:
            PocketBaseClientError: If the read fails.
        """
        query = {
            "filter": self._client.filter("user = {:user_id}", {"user_id": user_id}),
            "sort": "-created",
        }
        try:
            records = self._client.collection(CHATHISTORY_COLLECTION).get_full_list(
                query_params=query
            )
        except ClientResponseError as exc:
            message = self._describe_error(
                exc, f"Listing sessions for user '{user_id}'", CHATHISTORY_COLLECTION
            )
            logger.error(message)
            raise PocketBaseClientError(message) from exc
        except Exception as exc:  # noqa: BLE001
            logger.error(
                "Unexpected error listing sessions for user %s: %s", user_id, exc
            )
            raise PocketBaseClientError(f"Failed to list sessions: {exc}") from exc

        seen: set[str] = set()
        sessions: list[dict[str, str]] = []
        for record in records:
            data = self._record_to_dict(record)
            session_id = data.get("session_id")
            if session_id and session_id not in seen:
                seen.add(session_id)
                name = data.get("session_name") or session_id
                sessions.append({"session_id": session_id, "name": name})
        return sessions

    def get_session_name(self, user_id: str, session_id: str) -> Optional[str]:
        """Look up the display name stored for a session, if any.

        Args:
            user_id: Id of the ``users`` record that owns the session.
            session_id: The session to look up.

        Returns:
            The session's stored ``session_name``, or ``None`` if the
            session has no messages yet or was never given a name.

        Raises:
            PocketBaseClientError: If the read fails for a reason other
                than "no matching record found".
        """
        filter_str = self._client.filter(
            "user = {:user_id} && session_id = {:session_id}",
            {"user_id": user_id, "session_id": session_id},
        )
        try:
            record = self._client.collection(CHATHISTORY_COLLECTION).get_first_list_item(
                filter_str, {"sort": "-created"}
            )
        except ClientResponseError as exc:
            if getattr(exc, "status", None) == 404:
                return None
            message = self._describe_error(
                exc, f"Looking up session name (session={session_id})", CHATHISTORY_COLLECTION
            )
            logger.error(message)
            raise PocketBaseClientError(message) from exc
        except Exception as exc:  # noqa: BLE001
            logger.error(
                "Unexpected error looking up session name for %s: %s", session_id, exc
            )
            raise PocketBaseClientError(f"Failed to look up session name: {exc}") from exc

        return self._record_to_dict(record).get("session_name") or None

    def delete_session(self, session_id: str) -> int:
        """Permanently delete every message belonging to a session.

        Args:
            session_id: The chat session to remove.

        Returns:
            The number of chathistory records deleted.

        Raises:
            PocketBaseClientError: If listing or deleting records fails.
        """
        return self._delete_messages_by_session(session_id)

    def clear_history(self, session_id: str) -> int:
        """Clear all stored messages for a session, keeping the session id usable.

        Functionally equivalent to :meth:`delete_session` today, but kept
        as a distinct method so callers (e.g. ``ChatSession``) can express
        "reset this conversation" without implying the session itself is
        being torn down -- useful once sessions gain their own metadata.

        Args:
            session_id: The chat session whose messages should be cleared.

        Returns:
            The number of chathistory records deleted.

        Raises:
            PocketBaseClientError: If listing or deleting records fails.
        """
        return self._delete_messages_by_session(session_id)

    # ------------------------------------------------------------------
    # Knowledge base: documents
    # ------------------------------------------------------------------
    def create_document(
        self,
        user_id: str,
        *,
        company: str,
        topic: str,
        description: Optional[str] = None,
        title: Optional[str] = None,
        file_path: Optional[str] = None,
        processed: bool = False,
    ) -> dict[str, Any]:
        """Create a ``documents`` record describing a knowledge-base source.

        Args:
            user_id: Id of the ``users`` record that owns the document.
            company: Company/tenant this document belongs to.
            topic: Sub-grouping within the company (e.g. ``"HR"``).
            description: Optional free-text description.
            title: Optional human-friendly title.
            file_path: Optional path to a local file to upload into the
                record's ``file`` field. Requires the PocketBase SDK's
                ``FileUpload`` helper.
            processed: Whether the document's embeddings have been built
                already (defaults to ``False``).

        Returns:
            The created ``documents`` record as a dict.

        Raises:
            PocketBaseClientError: If the write fails, or a ``file_path``
                is given but the SDK cannot upload files.
        """
        payload: dict[str, Any] = {
            "user": user_id,
            "company": company,
            "topic": topic,
            "processed": processed,
        }
        if description is not None:
            payload["description"] = description
        if title is not None:
            payload["title"] = title
        if file_path is not None:
            if FileUpload is None:
                raise PocketBaseClientError(
                    "This PocketBase SDK build does not support FileUpload; "
                    "omit file_path or upgrade the 'pocketbase' package."
                )
            try:
                with open(file_path, "rb") as handle:
                    content = handle.read()
            except OSError as exc:
                raise PocketBaseClientError(
                    f"Could not read file '{file_path}': {exc}"
                ) from exc
            payload["file"] = FileUpload((os.path.basename(file_path), content))

        try:
            record = self._client.collection(DOCUMENTS_COLLECTION).create(payload)
        except ClientResponseError as exc:
            message = self._describe_error(
                exc, f"Creating document (company={company}, topic={topic})", DOCUMENTS_COLLECTION
            )
            logger.error(message)
            raise PocketBaseClientError(message) from exc
        except Exception as exc:  # noqa: BLE001
            logger.error("Unexpected error creating document: %s", exc)
            raise PocketBaseClientError(f"Failed to create document: {exc}") from exc

        return self._record_to_dict(record)

    def mark_document_processed(self, document_id: str, processed: bool = True) -> dict[str, Any]:
        """Flip a document's ``processed`` flag (e.g. after building embeddings).

        Args:
            document_id: Id of the ``documents`` record to update.
            processed: The new value for the ``processed`` field.

        Returns:
            The updated ``documents`` record as a dict.

        Raises:
            PocketBaseClientError: If the update fails.
        """
        try:
            record = self._client.collection(DOCUMENTS_COLLECTION).update(
                document_id, {"processed": processed}
            )
        except ClientResponseError as exc:
            message = self._describe_error(
                exc, f"Updating document '{document_id}'", DOCUMENTS_COLLECTION
            )
            logger.error(message)
            raise PocketBaseClientError(message) from exc
        except Exception as exc:  # noqa: BLE001
            logger.error("Unexpected error updating document %s: %s", document_id, exc)
            raise PocketBaseClientError(f"Failed to update document: {exc}") from exc

        return self._record_to_dict(record)

    def list_documents(
        self,
        user_id: Optional[str] = None,
        company: Optional[str] = None,
        topic: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """List ``documents`` records, optionally filtered by owner/company/topic.

        Args:
            user_id: If given, only documents owned by this user.
            company: If given, only documents for this company.
            topic: If given, only documents for this topic.

        Returns:
            A list of ``documents`` records as dicts, most recent first.

        Raises:
            PocketBaseClientError: If the read fails.
        """
        filter_str = self._build_scope_filter(user_id=user_id, company=company, topic=topic)
        query: dict[str, Any] = {"sort": "-created"}
        if filter_str:
            query["filter"] = filter_str
        try:
            records = self._client.collection(DOCUMENTS_COLLECTION).get_full_list(
                query_params=query
            )
        except ClientResponseError as exc:
            message = self._describe_error(
                exc, "Listing documents", DOCUMENTS_COLLECTION
            )
            logger.error(message)
            raise PocketBaseClientError(message) from exc
        except Exception as exc:  # noqa: BLE001
            logger.error("Unexpected error listing documents: %s", exc)
            raise PocketBaseClientError(f"Failed to list documents: {exc}") from exc

        return [self._record_to_dict(record) for record in records]

    # ------------------------------------------------------------------
    # Knowledge base: embeddings
    # ------------------------------------------------------------------
    def save_embeddings(self, rows: list[dict[str, Any]]) -> int:
        """Persist a batch of embedding rows to the ``embeddings`` collection.

        Each row should contain the keys ``document``, ``user``, ``company``,
        ``topic``, ``chunk_index``, ``text``, ``embedding`` (a list of floats)
        and ``metadata`` (a dict). Missing optional keys are simply omitted.
        ``text`` is translated to the collection's actual
        :data:`EMBEDDINGS_TEXT_FIELD` column (``chunk_text``) so callers
        never need to know the underlying PocketBase column name.

        Args:
            rows: The embedding rows to create.

        Returns:
            The number of rows successfully created.

        Raises:
            PocketBaseClientError: If any write fails.
        """
        created = 0
        for row in rows:
            payload = dict(row)
            if "text" in payload:
                payload[EMBEDDINGS_TEXT_FIELD] = payload.pop("text")
            try:
                self._client.collection(EMBEDDINGS_COLLECTION).create(payload)
                created += 1
            except ClientResponseError as exc:
                message = self._describe_error(
                    exc,
                    f"Saving embedding (chunk_index={row.get('chunk_index')})",
                    EMBEDDINGS_COLLECTION,
                )
                logger.error(message)
                raise PocketBaseClientError(message) from exc
            except Exception as exc:  # noqa: BLE001
                logger.error("Unexpected error saving embedding: %s", exc)
                raise PocketBaseClientError(f"Failed to save embedding: {exc}") from exc

        logger.info("Saved %d embedding row(s)", created)
        return created

    def load_embeddings(
        self,
        company: Optional[str] = None,
        topic: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Load candidate embedding chunks, optionally scoped by company/topic/user.

        This returns the stored vectors so a caller (e.g. ``RAG``) can rank
        them with cosine similarity in Python -- PocketBase 0.39.8 has no
        native vector search. Pre-filtering by company/topic/user keeps the
        candidate set small.

        Args:
            company: If given, only chunks tagged with this company.
            topic: If given, only chunks tagged with this topic.
            user_id: If given, only chunks owned by this user.

        Returns:
            A list of ``{"text": ..., "embedding": [...], "metadata": {...}}``
            dicts.

        Raises:
            PocketBaseClientError: If the read fails.
        """
        filter_str = self._build_scope_filter(user_id=user_id, company=company, topic=topic)
        query: dict[str, Any] = {"sort": "created"}
        if filter_str:
            query["filter"] = filter_str
        try:
            records = self._client.collection(EMBEDDINGS_COLLECTION).get_full_list(
                query_params=query
            )
        except ClientResponseError as exc:
            message = self._describe_error(
                exc, "Loading embeddings", EMBEDDINGS_COLLECTION
            )
            logger.error(message)
            raise PocketBaseClientError(message) from exc
        except Exception as exc:  # noqa: BLE001
            logger.error("Unexpected error loading embeddings: %s", exc)
            raise PocketBaseClientError(f"Failed to load embeddings: {exc}") from exc

        chunks: list[dict[str, Any]] = []
        for record in records:
            data = self._record_to_dict(record)
            chunks.append(
                {
                    "text": data.get(EMBEDDINGS_TEXT_FIELD, ""),
                    "embedding": data.get("embedding") or [],
                    "metadata": data.get("metadata") or {},
                }
            )
        return chunks

    def list_embedding_metadata(
        self,
        company: str,
        topic: str,
    ) -> list[dict[str, Any]]:
        """Load only embedding metadata for validating a knowledge-base model."""
        filter_str = self._build_scope_filter(company=company, topic=topic)
        query: dict[str, Any] = {"sort": "created", "fields": "metadata"}
        if filter_str:
            query["filter"] = filter_str
        try:
            records = self._client.collection(EMBEDDINGS_COLLECTION).get_full_list(
                query_params=query
            )
        except ClientResponseError as exc:
            message = self._describe_error(
                exc, "Loading embedding metadata", EMBEDDINGS_COLLECTION
            )
            logger.error(message)
            raise PocketBaseClientError(message) from exc
        except Exception as exc:  # noqa: BLE001
            logger.error("Unexpected error loading embedding metadata: %s", exc)
            raise PocketBaseClientError(
                f"Failed to load embedding metadata: {exc}"
            ) from exc

        metadata: list[dict[str, Any]] = []
        for record in records:
            value = self._record_to_dict(record).get("metadata")
            metadata.append(value if isinstance(value, dict) else {})
        return metadata

    def delete_embeddings_for_document(self, document_id: str) -> int:
        """Delete every ``embeddings`` row belonging to a document.

        Args:
            document_id: Id of the owning ``documents`` record.

        Returns:
            The number of embedding rows deleted.

        Raises:
            PocketBaseClientError: If listing or deleting fails.
        """
        query = {
            "filter": self._client.filter(
                "document = {:document_id}", {"document_id": document_id}
            )
        }
        try:
            records = self._client.collection(EMBEDDINGS_COLLECTION).get_full_list(
                query_params=query
            )
        except ClientResponseError as exc:
            message = self._describe_error(
                exc, f"Fetching embeddings for document '{document_id}'", EMBEDDINGS_COLLECTION
            )
            logger.error(message)
            raise PocketBaseClientError(message) from exc
        except Exception as exc:  # noqa: BLE001
            logger.error("Unexpected error fetching embeddings for %s: %s", document_id, exc)
            raise PocketBaseClientError(f"Failed to fetch embeddings: {exc}") from exc

        deleted = 0
        for record in records:
            record_id = self._record_to_dict(record).get("id")
            if not record_id:
                continue
            try:
                self._client.collection(EMBEDDINGS_COLLECTION).delete(record_id)
                deleted += 1
            except ClientResponseError as exc:
                message = self._describe_error(
                    exc, f"Deleting embedding '{record_id}'", EMBEDDINGS_COLLECTION
                )
                logger.error(message)
                raise PocketBaseClientError(message) from exc
            except Exception as exc:  # noqa: BLE001
                logger.error("Unexpected error deleting embedding %s: %s", record_id, exc)
                raise PocketBaseClientError(f"Failed to delete embedding {record_id}: {exc}") from exc

        logger.info("Deleted %d embedding(s) for document %s", deleted, document_id)
        return deleted

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _build_scope_filter(
        self,
        user_id: Optional[str] = None,
        company: Optional[str] = None,
        topic: Optional[str] = None,
    ) -> Optional[str]:
        """Build an AND-combined PocketBase filter from optional scope parts.

        Returns ``None`` when no scoping parameters are supplied (so callers
        can omit the ``filter`` key entirely).
        """
        clauses: list[str] = []
        if user_id is not None:
            clauses.append(self._client.filter("user = {:v}", {"v": user_id}))
        if company is not None:
            clauses.append(self._client.filter("company = {:v}", {"v": company}))
        if topic is not None:
            clauses.append(self._client.filter("topic = {:v}", {"v": topic}))
        if not clauses:
            return None
        return " && ".join(clauses)

    def _delete_messages_by_session(self, session_id: str) -> int:
        """Delete every chathistory record matching ``session_id``."""
        query = {
            "filter": self._client.filter(
                "session_id = {:session_id}", {"session_id": session_id}
            )
        }
        try:
            records = self._client.collection(CHATHISTORY_COLLECTION).get_full_list(
                query_params=query
            )
        except ClientResponseError as exc:
            message = self._describe_error(
                exc, f"Fetching messages for session '{session_id}'", CHATHISTORY_COLLECTION
            )
            logger.error(message)
            raise PocketBaseClientError(message) from exc
        except Exception as exc:  # noqa: BLE001
            logger.error(
                "Unexpected error fetching messages for session %s: %s", session_id, exc
            )
            raise PocketBaseClientError(f"Failed to fetch session messages: {exc}") from exc

        deleted = 0
        for record in records:
            data = self._record_to_dict(record)
            record_id = data.get("id")
            if not record_id:
                continue
            try:
                self._client.collection(CHATHISTORY_COLLECTION).delete(record_id)
                deleted += 1
            except ClientResponseError as exc:
                message = self._describe_error(
                    exc, f"Deleting record '{record_id}'", CHATHISTORY_COLLECTION
                )
                logger.error(message)
                raise PocketBaseClientError(message) from exc
            except Exception as exc:  # noqa: BLE001
                logger.error("Unexpected error deleting record %s: %s", record_id, exc)
                raise PocketBaseClientError(f"Failed to delete record {record_id}: {exc}") from exc

        logger.info("Deleted %d message(s) for session %s", deleted, session_id)
        return deleted

    def _describe_error(
        self, exc: ClientResponseError, action: str, collection: str
    ) -> str:
        """Turn a raw PocketBase error into an actionable message.

        A 403 on a fresh PocketBase instance almost always means the
        collection's API rule for that action is locked to superusers
        only (PocketBase's default for new auth/base collections), not a
        bug in this client. Surface that clearly so users don't have to
        dig through the SDK traceback to find the fix.

        Args:
            exc: The error raised by the SDK/HTTP layer.
            action: Short human description of what was being attempted,
                e.g. ``"Creating user 'a@b.com'"``.
            collection: The PocketBase collection name involved.

        Returns:
            A formatted, actionable error message.
        """
        if getattr(exc, "status", None) == 403:
            admin_url = self._base_url.rstrip("/") + "/_/"
            if collection == DOCUMENTS_COLLECTION and action.startswith(
                "Updating document"
            ):
                return (
                    f"{action} was rejected by PocketBase (403 Forbidden). The "
                    "embedding chunks were saved, but the document remains "
                    "unprocessed because PocketBase denied the final update. "
                    f"Open the PocketBase Admin UI ({admin_url}), go to "
                    "Collections -> documents -> Edit collection -> API Rules, "
                    "and set the Update rule to the company-scoped expression: "
                    "\"@request.auth.id != '' && company = @request.auth.company\". "
                    "The document's chunks were saved before this failure. "
                    "After fixing the rule, set this document's processed "
                    "field to true in the Admin UI; do not rebuild it, or you "
                    "may create duplicate chunks. Do not use an unrestricted rule."
                )
            return (
                f"{action} was rejected by PocketBase (403 Forbidden) on the "
                f"'{collection}' collection. This is a PocketBase API rule "
                f"restriction, not a bug in PocketBaseClient: by default new "
                f"collections only allow superusers to create/update/delete "
                f"records. Open the PocketBase Admin UI ({admin_url}), go to "
                f"Collections -> {collection} -> Edit collection -> API Rules, "
                f"and set the rule for this action ('{action}') to an appropriate "
                f"value. For company-shared records, scope it to the authenticated "
                f"user's company rather than allowing unrestricted access. "
                f"Original error: {exc}"
            )
        return f"{action} failed: {exc}"

    @staticmethod
    def _record_to_dict(record: Any) -> dict[str, Any]:
        """Normalize a PocketBase SDK record object into a plain dict.

        The ``pocketbase`` SDK may return pydantic-like model objects
        rather than plain dicts depending on version; this helper makes
        the rest of the codebase agnostic to that detail.
        """
        if isinstance(record, dict):
            return record
        if hasattr(record, "model_dump"):
            return record.model_dump()
        if hasattr(record, "__dict__"):
            return dict(record.__dict__)
        raise PocketBaseClientError(f"Unrecognized record type returned by SDK: {type(record)!r}")

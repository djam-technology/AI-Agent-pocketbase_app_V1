# Database Abstraction Layer

<cite>
**Referenced Files in This Document**
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [deps.py](file://FastAPI_services/deps.py)
- [main.py](file://FastAPI_services/main.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [exceptions.py](file://FastAPI_services/src/exceptions.py)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [Project Structure](#project-structure)
3. [Core Components](#core-components)
4. [Architecture Overview](#architecture-overview)
5. [Detailed Component Analysis](#detailed-component-analysis)
6. [Dependency Analysis](#dependency-analysis)
7. [Performance Considerations](#performance-considerations)
8. [Troubleshooting Guide](#troubleshooting-guide)
9. [Conclusion](#conclusion)

## Introduction
This document explains the PocketBaseClient abstraction layer that provides database operations for the AI service. It covers CRUD operations for users, chat sessions, messages, and knowledge base documents; connection handling patterns; error handling strategies; data validation rules; field mappings and type conversions between Python objects and PocketBase collections; examples of common operations; batch processing; query optimization techniques; and integration with authentication context and user-scoped data access.

## Project Structure
The persistence layer is implemented as a thin, typed wrapper around the PocketBase Python SDK. The FastAPI sidecar uses this client to persist chat history and knowledge-base artifacts while keeping LLM logic separate.

```mermaid
graph TB
subgraph "FastAPI Sidecar"
A["main.py<br/>Routes & Auth Context"]
B["deps.py<br/>AuthContext + token auth"]
C["chat_session.py<br/>Conversation orchestration"]
D["rag.py<br/>Retrieval over embeddings"]
E["vector_store.py<br/>Ingestion pipeline"]
end
subgraph "Persistence"
F["pocketbase_client.py<br/>PocketBaseClient"]
G["exceptions.py<br/>Custom exceptions"]
end
A --> B
A --> C
A --> D
A --> E
C --> F
D --> F
E --> F
F --> G
```

**Diagram sources**
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)
- [chat_session.py:1-120](file://FastAPI_services/src/chat_session.py#L1-L120)
- [rag.py:1-60](file://FastAPI_services/src/rag.py#L1-L60)
- [vector_store.py:1-170](file://FastAPI_services/src/vector_store.py#L1-L170)
- [pocketbase_client.py:1-120](file://FastAPI_services/src/pocketbase_client.py#L1-L120)
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)

**Section sources**
- [pocketbase_client.py:1-120](file://FastAPI_services/src/pocketbase_client.py#L1-L120)
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)

## Core Components
- PocketBaseClient: Central persistence client providing authentication, chat session/message CRUD, and knowledge base document/embedding operations.
- AuthContext: FastAPI dependency that validates the browser’s PocketBase JWT and returns a ready-to-use PocketBaseClient bound to the requesting user.
- ChatSession: Orchestrates conversation lifecycle, persists messages, and optionally integrates RAG retrieval per turn.
- RAG: Retrieves candidate embedding chunks from PocketBase, embeds queries, and ranks by cosine similarity.
- VectorStore: Ingests files, chunks text, generates embeddings, and stores results in PocketBase.

Key responsibilities:
- Authentication and token refresh via PocketBase.
- User-scoped filtering for all read/write operations.
- Field mapping between Python dicts and PocketBase collection fields.
- Robust error handling with actionable messages.
- Batched embedding storage and scoped queries.

**Section sources**
- [pocketbase_client.py:43-120](file://FastAPI_services/src/pocketbase_client.py#L43-L120)
- [deps.py:15-61](file://FastAPI_services/deps.py#L15-L61)
- [chat_session.py:44-120](file://FastAPI_services/src/chat_session.py#L44-L120)
- [rag.py:35-60](file://FastAPI_services/src/rag.py#L35-L60)
- [vector_store.py:125-170](file://FastAPI_services/src/vector_store.py#L125-L170)

## Architecture Overview
The system separates concerns across layers:
- HTTP routes validate inputs and enforce company scoping.
- AuthContext extracts and validates the PocketBase JWT, returning an authenticated PocketBaseClient.
- ChatSession manages conversation state and persists messages.
- RAG retrieves relevant knowledge-base context using embeddings stored in PocketBase.
- VectorStore ingests documents, chunks them, embeds, and persists vectors.

```mermaid
sequenceDiagram
participant Client as "Browser / API Caller"
participant FastAPI as "FastAPI Routes (main.py)"
participant Auth as "AuthContext (deps.py)"
participant PB as "PocketBaseClient"
participant CS as "ChatSession"
participant RAG as "RAG"
participant VS as "VectorStore"
Client->>FastAPI : POST /chat or /build
FastAPI->>Auth : get_auth_context()
Auth->>PB : authenticate_with_token(token)
PB-->>Auth : user record dict
Auth-->>FastAPI : AuthContext(pb, user_id, user)
FastAPI->>CS : start_new_session / continue_session
CS->>PB : save_message(...)
CS->>RAG : retrieve_context(...) (optional)
RAG->>PB : load_embeddings(company/topic/user)
PB-->>RAG : chunks
RAG-->>CS : context
CS-->>FastAPI : reply
FastAPI->>VS : build_and_store(...) (KB ingestion)
VS->>PB : create_document(...)
VS->>PB : save_embeddings(rows)
VS->>PB : mark_document_processed(document_id)
```

**Diagram sources**
- [main.py:1198-1237](file://FastAPI_services/main.py#L1198-L1237)
- [deps.py:39-61](file://FastAPI_services/deps.py#L39-L61)
- [pocketbase_client.py:97-137](file://FastAPI_services/src/pocketbase_client.py#L97-L137)
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [rag.py:149-182](file://FastAPI_services/src/rag.py#L149-L182)
- [vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)

## Detailed Component Analysis

### PocketBaseClient
Responsibilities:
- Authenticate users via password or existing JWT.
- Persist and load chat messages and sessions.
- Manage knowledge base documents and embeddings.
- Provide user/company/topic-scoped filters.
- Normalize SDK records into plain dicts.

Authentication
- login(email, password): authenticates against the users collection and caches the user record.
- authenticate_with_token(token): installs the browser’s PocketBase JWT, refreshes it, and caches the user record.
- create_user(...): registers a new user with optional company, role, phone.
- get_user(): returns the cached authenticated user record.
- logout(): clears SDK auth store and cached user record.

Chat sessions and messages
- create_session_id(): generates unique session ids.
- save_message(user_id, session_id, role, message, session_name): persists a single message.
- load_chat_history(user_id, session_id): loads messages oldest-first.
- list_sessions(user_id): lists distinct sessions with display names, most recent first.
- get_session_name(user_id, session_id): looks up optional session name.
- delete_session(session_id), clear_history(session_id): remove all messages for a session.

Knowledge base documents
- create_document(user_id, company, topic, description, title, file_path, processed): creates a document record and optionally uploads a file.
- mark_document_processed(document_id, processed=True): updates the processed flag.
- list_documents(user_id=None, company=None, topic=None): lists documents with optional scoping.

Embeddings
- save_embeddings(rows): persists a batch of embedding rows, translating the public “text” key to the internal column name.
- load_embeddings(company=None, topic=None, user_id=None): loads candidate chunks pre-filtered by scope.
- list_embedding_metadata(company, topic): loads only metadata for model validation.
- delete_embeddings_for_document(document_id): deletes all embeddings belonging to a document.

Field mappings and type conversions
- Public-facing keys like “text” are mapped to the actual PocketBase column “chunk_text” via EMBEDDINGS_TEXT_FIELD.
- _record_to_dict normalizes SDK models to plain dicts for compatibility across SDK versions.

Scoping and filters
- _build_scope_filter combines user_id, company, and topic clauses into an AND filter string.

Error handling
- All network/validation errors are wrapped into custom exceptions with actionable messages.
- _describe_error surfaces helpful guidance for 403 Forbidden due to PocketBase API rules.

Connection handling
- Each request path constructs a fresh PocketBaseClient instance; there is no explicit connection pooling in this layer. Connection reuse is delegated to the underlying SDK and HTTP transport.

Transaction management
- No explicit transactional boundaries are implemented at this layer. Deletions and updates are performed sequentially; callers should be aware that partial failures can leave intermediate states (e.g., embeddings saved before a final update fails).

Data validation
- Input validation occurs primarily at the FastAPI route layer (Pydantic models and checks). PocketBaseClient performs minimal payload construction and relies on PocketBase server-side validation.

Common operations and examples
- Save a message: call save_message with user_id, session_id, role, message, and optional session_name.
- Load history: call load_chat_history with user_id and session_id.
- List sessions: call list_sessions with user_id.
- Create document: call create_document with user_id, company, topic, and optional fields.
- Batch save embeddings: call save_embeddings with a list of row dicts containing required keys.

Query optimization techniques
- Use _build_scope_filter to restrict reads by user/company/topic.
- Prefer list_embedding_metadata when only metadata is needed to reduce payload size.
- Sort by created timestamps to ensure deterministic ordering.

```mermaid
classDiagram
class PocketBaseClient {
+login(email, password) dict
+authenticate_with_token(token) dict
+create_user(fullname, email, password, password_confirm, company?, role?, phone?) dict
+get_user() dict
+logout() void
+is_logged_in bool
+create_session_id() str
+save_message(user_id, session_id, role, message, session_name?) dict
+load_chat_history(user_id, session_id) list
+list_sessions(user_id) list
+get_session_name(user_id, session_id) str?
+delete_session(session_id) int
+clear_history(session_id) int
+create_document(user_id, company, topic, description?, title?, file_path?, processed?) dict
+mark_document_processed(document_id, processed) dict
+list_documents(user_id?, company?, topic?) list
+save_embeddings(rows) int
+load_embeddings(company?, topic?, user_id?) list
+list_embedding_metadata(company, topic) list
+delete_embeddings_for_document(document_id) int
-_build_scope_filter(user_id?, company?, topic?) str?
-_delete_messages_by_session(session_id) int
-_describe_error(exc, action, collection) str
-_record_to_dict(record) dict
}
```

**Diagram sources**
- [pocketbase_client.py:43-913](file://FastAPI_services/src/pocketbase_client.py#L43-L913)

**Section sources**
- [pocketbase_client.py:43-913](file://FastAPI_services/src/pocketbase_client.py#L43-L913)

### AuthContext and Authentication Integration
AuthContext encapsulates the authenticated PocketBaseClient, user_id, and user record. The FastAPI dependency get_auth_context:
- Extracts the Bearer token from the Authorization header.
- Validates format and presence.
- Instantiates PocketBaseClient with POCKETBASE_URL.
- Calls authenticate_with_token to validate the token and cache the user record.
- Returns AuthContext for downstream use.

User-scoped data access patterns:
- Downstream components receive user_id and user from AuthContext.
- All PocketBaseClient calls pass user_id and/or company/topic to enforce scoping.

```mermaid
sequenceDiagram
participant Route as "FastAPI Route"
participant Deps as "get_auth_context"
participant PB as "PocketBaseClient"
Route->>Deps : Depends(get_auth_context)
Deps->>Deps : extract_bearer_token(authorization)
Deps->>PB : authenticate_with_token(token)
PB-->>Deps : user record dict
Deps-->>Route : AuthContext(pb, user_id, user)
```

**Diagram sources**
- [deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)
- [pocketbase_client.py:97-137](file://FastAPI_services/src/pocketbase_client.py#L97-L137)

**Section sources**
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)
- [pocketbase_client.py:97-137](file://FastAPI_services/src/pocketbase_client.py#L97-L137)

### ChatSession Orchestration
ChatSession manages conversation lifecycle and integrates with PocketBaseClient:
- start_new_session(user_id, session_name?): generates session id and resets in-memory history.
- continue_session(user_id, session_id): reloads history and session name from PocketBase.
- chat(user_input): persists user message, builds system content (optionally with RAG context), calls LLM, persists assistant reply, updates in-memory history.
- begin_turn(user_input): persists user message and returns payload for streaming.
- finish_turn(answer): persists assistant reply after streaming.
- clear_history(): wipes persisted messages for the active session.

Integration with RAG:
- When a RAG retriever is provided, each turn’s system content includes retrieved context. Retrieval failures raise RAGError rather than silently degrading.

```mermaid
flowchart TD
Start([Start Turn]) --> Validate["Validate active session"]
Validate --> |Invalid| RaiseErr["Raise ChatSessionError"]
Validate --> |Valid| SaveUser["Persist user message"]
SaveUser --> BuildSystem["Build system content (with RAG if enabled)"]
BuildSystem --> CallLLM["Call LLM.generate(payload)"]
CallLLM --> FinishTurn["Persist assistant reply"]
FinishTurn --> UpdateHistory["Update in-memory history"]
UpdateHistory --> End([End Turn])
```

**Diagram sources**
- [chat_session.py:131-216](file://FastAPI_services/src/chat_session.py#L131-L216)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)

**Section sources**
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)

### RAG Retrieval Over Embeddings
RAG loads candidate embedding chunks from PocketBase, embeds the query, and ranks by cosine similarity:
- load_embeddings(): lazily loads chunks scoped by company/topic/user.
- retrieve_context(query, k): ensures chunks are loaded, validates consistent embedding config, embeds query, computes cosine similarity, and returns top-k hits.

Optimization notes:
- Pre-filtering by company/topic/user keeps candidate sets small.
- Cosine similarity is computed in Python since PocketBase lacks native vector search.

**Section sources**
- [rag.py:35-182](file://FastAPI_services/src/rag.py#L35-L182)

### VectorStore Ingestion Pipeline
VectorStore handles document ingestion, chunking, embedding, and storage:
- build_and_store(source_path, user_id, company, topic, description, upload_files): processes files, chunks text, embeds in batches, creates document records, saves embeddings, and marks documents processed.
- embed_chunks(chunks): batches embedding requests and augments chunks with vectors.

Batch processing:
- Chunks are embedded in batches controlled by batch_size to limit API payloads.

Field mapping:
- Each embedding row includes document, user, company, topic, chunk_index, text, embedding, and metadata. Metadata includes embedding_provider and embedding_model.

**Section sources**
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)

## Dependency Analysis
High-level dependencies:
- main.py depends on deps.get_auth_context and services (ChatSession, RAG, VectorStore).
- ChatSession depends on PocketBaseClient and an LLM provider.
- RAG depends on PocketBaseClient and an embedding client.
- VectorStore depends on PocketBaseClient and an embedding client.
- PocketBaseClient depends on the PocketBase SDK and custom exceptions.

```mermaid
graph LR
Main["main.py"] --> Deps["deps.py"]
Main --> Chat["chat_session.py"]
Main --> Rag["rag.py"]
Main --> VS["vector_store.py"]
Chat --> PB["pocketbase_client.py"]
Rag --> PB
VS --> PB
PB --> Ex["exceptions.py"]
```

**Diagram sources**
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)
- [chat_session.py:1-120](file://FastAPI_services/src/chat_session.py#L1-L120)
- [rag.py:1-60](file://FastAPI_services/src/rag.py#L1-L60)
- [vector_store.py:1-170](file://FastAPI_services/src/vector_store.py#L1-L170)
- [pocketbase_client.py:1-120](file://FastAPI_services/src/pocketbase_client.py#L1-L120)
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)

**Section sources**
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)
- [pocketbase_client.py:1-120](file://FastAPI_services/src/pocketbase_client.py#L1-L120)

## Performance Considerations
- Query scoping: Always pass user_id, company, and/or topic to minimize result sets.
- Metadata-only reads: Use list_embedding_metadata when only metadata is needed.
- Batch embedding: VectorStore embeds chunks in configurable batch sizes to reduce API overhead.
- Sorting: Use created timestamps for deterministic ordering and efficient listing.
- Connection handling: Each request instantiates a new PocketBaseClient; rely on SDK-level HTTP reuse. If connection pooling is required, consider wrapping the SDK client with a connection pool manager at a higher level.
- Transactional semantics: There are no explicit transactions. For critical sequences (e.g., document creation followed by embedding writes), implement caller-side retry and reconciliation logic to handle partial failures.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- 403 Forbidden on create/update/delete:
  - PocketBase defaults to superuser-only API rules for new collections. Update API Rules in the Admin UI to allow authenticated users within the same company.
  - The client’s _describe_error method provides detailed guidance and links to the Admin UI.
- Missing Authorization header:
  - Ensure the browser sends the PocketBase JWT as a Bearer token. The FastAPI dependency validates and rejects malformed headers.
- Empty retrieval results:
  - Verify that embeddings exist for the given company/topic and that List/View API rules expose them to the authenticated user.
- Partial ingestion state:
  - If embeddings were saved but the document remains unprocessed due to a failed update, manually set the processed flag in the Admin UI after fixing API rules.

Operational tips:
- Log levels: Enable INFO logging to trace authentication, session resumption, and ingestion steps.
- Error propagation: Custom exceptions (PocketBaseClientError, AuthenticationError, RAGError, VectorStoreError) provide structured error types for callers to catch specific failure modes.

**Section sources**
- [pocketbase_client.py:846-913](file://FastAPI_services/src/pocketbase_client.py#L846-L913)
- [deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)
- [rag.py:149-182](file://FastAPI_services/src/rag.py#L149-L182)
- [vector_store.py:478-552](file://FastAPI_services/src/vector_store.py#L478-L552)
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)

## Conclusion
PocketBaseClient provides a focused, typed abstraction over PocketBase for user authentication, chat session/message persistence, and knowledge base document/embedding management. It enforces user/company/topic scoping, maps fields consistently, and offers robust error handling with actionable messages. While it does not implement explicit connection pooling or transactions, it leverages the SDK’s HTTP behavior and encourages caller-side safeguards for critical sequences. Combined with AuthContext, ChatSession, RAG, and VectorStore, it enables secure, user-scoped, and scalable AI interactions backed by PocketBase.

[No sources needed since this section summarizes without analyzing specific files]
# Data Layer Architecture

<cite>
**Referenced Files in This Document**
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [no-cache.pb.js](file://pb_hooks/no-cache.pb.js)
- [README.md](file://README.md)
- [api.js](file://pb_public/js/api.js)
</cite>

## Update Summary
**Changes Made**
- Enhanced the PocketBase Hooks section with detailed cache control implementation
- Updated troubleshooting guide with browser cache prevention details
- Added comprehensive documentation of the no-cache.pb.js hook functionality
- Expanded performance considerations to include cache management implications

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
This document explains the data layer architecture for the PocketBase-backed AI agent application. It focuses on:
- The `PocketBaseClient` abstraction that centralizes authentication and all database operations.
- The data model for users, chat sessions, messages, knowledge-base documents, and vector embeddings.
- The RAG retrieval strategy using cosine similarity over pre-filtered embedding chunks stored in PocketBase.
- PocketBase hooks used to control browser caching for the static web app.
- Entity relationships, indexing considerations, and access patterns across layers.

The goal is to make the persistence design understandable for both developers and operators while remaining grounded in the actual implementation.

## Project Structure
The data layer spans three Python modules and one PocketBase JavaScript hook:
- `FastAPI_services/src/pocketbase_client.py`: The single PocketBase client used by the FastAPI sidecar.
- `FastAPI_services/src/vector_store.py`: Knowledge-base ingestion pipeline (document loading, chunking, embedding, storage).
- `FastAPI_services/src/rag.py`: Retrieval pipeline that loads candidate chunks, embeds queries, and ranks results.
- `pb_hooks/no-cache.pb.js`: A PocketBase router hook that disables browser caching for static assets while preserving API and admin endpoint caching behavior.

```mermaid
graph TB
subgraph "FastAPI Sidecar"
VST["VectorStore<br/>Ingestion"]
RAG["RAG<br/>Retrieval"]
PBC["PocketBaseClient<br/>Persistence"]
end
subgraph "PocketBase"
USERS["users"]
CHAT["chathistory"]
DOCS["documents"]
EMB["embeddings"]
HOOKS["no-cache.pb.js<br/>Cache Control"]
end
VST --> PBC
RAG --> PBC
PBC --> USERS
PBC --> CHAT
PBC --> DOCS
PBC --> EMB
HOOKS --> PB_STATIC["Static Assets<br/>Cache-Control: no-store"]
```

**Diagram sources**
- [pocketbase_client.py:32-40](file://FastAPI_services/src/pocketbase_client.py#L32-L40)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [no-cache.pb.js:3-14](file://pb_hooks/no-cache.pb.js#L3-L14)

**Section sources**
- [pocketbase_client.py:1-49](file://FastAPI_services/src/pocketbase_client.py#L1-L49)
- [vector_store.py:1-16](file://FastAPI_services/src/vector_store.py#L1-L16)
- [rag.py:1-13](file://FastAPI_services/src/rag.py#L1-L13)
- [no-cache.pb.js:1-15](file://pb_hooks/no-cache.pb.js#L1-L15)

## Core Components
- `PocketBaseClient`: Encapsulates authentication, user management, chat session/message CRUD, document metadata, and embedding row persistence. It normalizes SDK records, scopes queries by company/topic/user, and surfaces actionable errors when PocketBase API rules reject requests.
- `VectorStore`: Orchestrates document extraction, token-based chunking, batch embedding, and insertion into the `documents` and `embeddings` collections with tenant scoping.
- `RAG`: Loads candidate embedding chunks scoped by company/topic/user, embeds the query using a matching provider/model, computes cosine similarity, and returns ranked hits or a context string.
- PocketBase Hook (`no-cache.pb.js`): Disables browser caching for non-API/static routes so the frontend always revalidates, while preserving caching behavior for API endpoints and admin interfaces.

Key responsibilities:
- Authentication and session identity are established once per request via `authenticate_with_token`, then reused for all subsequent calls.
- Chat history is persisted per user and session; sessions can be listed, named, cleared, or deleted.
- Documents describe knowledge-base sources; embeddings store text chunks plus vectors and metadata.
- Retrieval filters candidates by tenant scope before computing similarity in Python because the current PocketBase version has no native vector search.
- Static asset caching is controlled through PocketBase hooks to prevent stale frontend execution when backend changes occur.

**Section sources**
- [pocketbase_client.py:43-223](file://FastAPI_services/src/pocketbase_client.py#L43-L223)
- [pocketbase_client.py:227-449](file://FastAPI_services/src/pocketbase_client.py#L227-L449)
- [pocketbase_client.py:453-775](file://FastAPI_services/src/pocketbase_client.py#L453-L775)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [vector_store.py:374-430](file://FastAPI_services/src/vector_store.py#L374-L430)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)
- [rag.py:35-116](file://FastAPI_services/src/rag.py#L35-L116)
- [rag.py:139-229](file://FastAPI_services/src/rag.py#L139-L229)
- [no-cache.pb.js:3-14](file://pb_hooks/no-cache.pb.js#L3-L14)

## Architecture Overview
The data layer follows a clean separation between ingestion, retrieval, and persistence:
- Ingestion: `VectorStore.build_and_store` reads files, extracts text, splits into chunks, embeds them, and persists both document metadata and embedding rows.
- Retrieval: `RAG.search` loads candidate chunks scoped by tenant, embeds the query, ranks by cosine similarity, and returns top-k hits.
- Persistence: `PocketBaseClient` provides typed methods for users, chat history, documents, and embeddings, including scoping helpers and error normalization.
- Cache Control: PocketBase hooks manage browser caching behavior for static assets while preserving API endpoint performance.

```mermaid
sequenceDiagram
participant UI as "Frontend"
participant API as "FastAPI Sidecar"
participant VS as "VectorStore"
participant PB as "PocketBaseClient"
participant HOOK as "no-cache.pb.js"
participant DB as "PocketBase"
UI->>API : "Upload source file(s)"
API->>VS : "build_and_store(source_path, user_id, company, topic)"
VS->>PB : "create_document(...)"
PB->>DB : "INSERT documents"
VS->>VS : "chunk_text() + embed_chunks()"
VS->>PB : "save_embeddings(rows)"
PB->>DB : "INSERT embeddings"
VS->>PB : "mark_document_processed(document_id)"
PB->>DB : "UPDATE documents.processed = true"
API-->>UI : "Summary {documents, chunks, files}"
Note over HOOK : Sets Cache-Control : no-store for static assets
```

**Diagram sources**
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)
- [pocketbase_client.py:453-551](file://FastAPI_services/src/pocketbase_client.py#L453-L551)
- [pocketbase_client.py:595-635](file://FastAPI_services/src/pocketbase_client.py#L595-L635)
- [no-cache.pb.js:3-14](file://pb_hooks/no-cache.pb.js#L3-L14)

## Detailed Component Analysis

### PocketBaseClient Abstraction
`PocketBaseClient` is the single integration point with PocketBase. It exposes:
- Authentication: `login`, `authenticate_with_token`, `create_user`, `get_user`, `logout`, `is_logged_in`.
- Chat sessions/messages: `save_message`, `load_chat_history`, `list_sessions`, `get_session_name`, `delete_session`, `clear_history`.
- Knowledge base documents: `create_document`, `mark_document_processed`, `list_documents`.
- Embeddings: `save_embeddings`, `load_embeddings`, `list_embedding_metadata`, `delete_embeddings_for_document`.
- Scoping helper: `_build_scope_filter(user_id, company, topic)` used by document and embedding queries.

Error handling wraps SDK responses into domain exceptions and includes guidance for fixing PocketBase API rules when 403 Forbidden occurs.

```mermaid
classDiagram
class PocketBaseClient {
-string _base_url
-PocketBase _client
-dict _auth_record
+__init__(base_url)
+login(email, password) dict
+authenticate_with_token(token) dict
+create_user(fullname, email, password, password_confirm, company?, role?, phone?) dict
+get_user() dict
+logout() void
+is_logged_in bool
+create_session_id() string
+save_message(user_id, session_id, role, message, session_name?) dict
+load_chat_history(user_id, session_id) list
+list_sessions(user_id) list
+get_session_name(user_id, session_id) string?
+delete_session(session_id) int
+clear_history(session_id) int
+create_document(user_id, company, topic, description?, title?, file_path?, processed?) dict
+mark_document_processed(document_id, processed?) dict
+list_documents(user_id?, company?, topic?) list
+save_embeddings(rows) int
+load_embeddings(company?, topic?, user_id?) list
+list_embedding_metadata(company, topic) list
+delete_embeddings_for_document(document_id) int
-_build_scope_filter(user_id?, company?, topic?) string?
-_delete_messages_by_session(session_id) int
-_describe_error(exc, action, collection) string
-_record_to_dict(record) dict
}
```

**Diagram sources**
- [pocketbase_client.py:43-223](file://FastAPI_services/src/pocketbase_client.py#L43-L223)
- [pocketbase_client.py:227-449](file://FastAPI_services/src/pocketbase_client.py#L227-L449)
- [pocketbase_client.py:453-775](file://FastAPI_services/src/pocketbase_client.py#L453-L775)
- [pocketbase_client.py:779-913](file://FastAPI_services/src/pocketbase_client.py#L779-L913)

Data modeling highlights:
- Users: Auth collection with custom fields such as `fullname`, `company`, `role`, `phone`.
- Chathistory: Per-user messages grouped by `session_id`; optional `session_name` for display.
- Documents: Tenant-scoped knowledge-base entries with `company`, `topic`, `processed`, optional file upload.
- Embeddings: Chunk-level rows with `document`, `user`, `company`, `topic`, `chunk_index`, `chunk_text`, `embedding`, and `metadata`.

Access patterns:
- All writes go through typed methods that normalize errors and log context.
- Reads use filter expressions built by `_build_scope_filter` to enforce tenant scoping at the database level.
- Session listing de-duplicates client-side because PocketBase lacks native DISTINCT.

**Section sources**
- [pocketbase_client.py:32-40](file://FastAPI_services/src/pocketbase_client.py#L32-L40)
- [pocketbase_client.py:66-223](file://FastAPI_services/src/pocketbase_client.py#L66-L223)
- [pocketbase_client.py:236-449](file://FastAPI_services/src/pocketbase_client.py#L236-L449)
- [pocketbase_client.py:453-775](file://FastAPI_services/src/pocketbase_client.py#L453-L775)
- [pocketbase_client.py:779-913](file://FastAPI_services/src/pocketbase_client.py#L779-L913)

### Vector Store (Ingestion Pipeline)
`VectorStore` ingests files from a folder or single file path, extracts text, splits into overlapping token-based chunks, embeds them in batches, and persists both document metadata and embedding rows.

Key behaviors:
- Supports PDF, DOCX, TXT, JSON, XLSX, XLS, and images (via OCR).
- Uses tiktoken for token-based chunking with configurable size and overlap.
- Batches embedding calls to reduce API overhead.
- Persists each embedding row with `document`, `user`, `company`, `topic`, `chunk_index`, `text`, `embedding`, and enriched `metadata` including provider/model.
- Marks documents processed only after successful embedding persistence.

```mermaid
flowchart TD
Start(["build_and_store"]) --> Validate["Validate source_path"]
Validate --> Extract["Extract pages/docs"]
Extract --> HasText{"Any extractable text?"}
HasText --> |No| Skip["Skip file and continue"]
HasText --> |Yes| Chunk["chunk_text() per page"]
Chunk --> Embed["embed_chunks() in batches"]
Embed --> PersistDoc["create_document(...)"]
PersistDoc --> PersistEmb["save_embeddings(rows)"]
PersistEmb --> MarkDone["mark_document_processed(document_id)"]
MarkDone --> Summary["Accumulate summary"]
Summary --> NextFile{"More files?"}
NextFile --> |Yes| Extract
NextFile --> |No| End(["Return summary"])
Skip --> NextFile
```

**Diagram sources**
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)
- [vector_store.py:374-430](file://FastAPI_services/src/vector_store.py#L374-L430)

**Section sources**
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [vector_store.py:176-373](file://FastAPI_services/src/vector_store.py#L176-L373)
- [vector_store.py:374-430](file://FastAPI_services/src/vector_store.py#L374-L430)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)

### RAG Retrieval Pipeline
`RAG` loads candidate embedding chunks scoped by company/topic/user, embeds the query using the same provider/model recorded in chunk metadata, computes cosine similarity, and returns ranked hits or a joined context string.

Important constraints:
- All chunks in a given knowledge base must share the same embedding provider/model; otherwise retrieval raises an error.
- Candidate filtering happens at the database level to keep the in-memory set small.
- Similarity is computed in Python because the current PocketBase version does not provide native vector search.

```mermaid
sequenceDiagram
participant Caller as "ChatSession / API"
participant R as "RAG"
participant PB as "PocketBaseClient"
participant EC as "EmbeddingClient"
Caller->>R : "search(query, top_k)"
R->>R : "load_embeddings(scope)"
R->>EC : "embed([query])"
EC-->>R : "query_vec"
loop For each chunk
R->>R : "cosine_similarity(query_vec, chunk.embedding)"
end
R-->>Caller : "top_k hits [(score, text, metadata)]"
```

**Diagram sources**
- [rag.py:35-116](file://FastAPI_services/src/rag.py#L35-L116)
- [rag.py:139-229](file://FastAPI_services/src/rag.py#L139-L229)
- [pocketbase_client.py:637-690](file://FastAPI_services/src/pocketbase_client.py#L637-L690)

**Section sources**
- [rag.py:35-116](file://FastAPI_services/src/rag.py#L35-L116)
- [rag.py:139-229](file://FastAPI_services/src/rag.py#L139-L229)

### PocketBase Hooks for Cache Control
The `no-cache.pb.js` hook implements comprehensive browser cache prevention for static assets while preserving API and admin endpoint caching behavior. This prevents browsers from serving stale static assets when the backend changes, ensuring the frontend always revalidates.

The hook uses PocketBase's `routerUse` middleware to intercept requests and conditionally set `Cache-Control: no-store` headers for non-API and non-admin paths. This approach maintains optimal performance for API endpoints while preventing stale frontend execution issues.

```mermaid
flowchart TD
Req["Incoming Request"] --> PathCheck{"Path starts with '/api/' or '/_'?"}
PathCheck --> |Yes| PassThrough["Pass through unchanged<br/>(Preserve API/Admin caching)"]
PathCheck --> |No| SetHeader["Set 'Cache-Control: no-store'<br/>(Prevent static asset caching)"]
SetHeader --> Response["Response with no-store header"]
PassThrough --> Response
```

**Diagram sources**
- [no-cache.pb.js:3-14](file://pb_hooks/no-cache.pb.js#L3-L14)

The implementation addresses a critical issue where browsers heuristically cache static files like `index.html`, JavaScript, and CSS without proper `Cache-Control` headers. When applications behind the same origin change (e.g., another project later uses the same port), browsers would execute previously cached frontend JavaScript, causing conflicts and unexpected behavior.

**Section sources**
- [no-cache.pb.js:1-15](file://pb_hooks/no-cache.pb.js#L1-L15)

## Dependency Analysis
High-level dependencies:
- `VectorStore` depends on `PocketBaseClient` for persistence and an `EmbeddingClient` for vector creation.
- `RAG` depends on `PocketBaseClient` for loading embeddings and optionally an `OpenRouterClient` or factory for embedding queries.
- Frontend JS uses PocketBase directly for chathistory browsing and relies on the FastAPI sidecar for authenticated AI/RAG operations.
- PocketBase hooks operate independently to manage browser caching behavior for static assets.

```mermaid
graph LR
VS["VectorStore"] --> PBC["PocketBaseClient"]
VS --> EC["EmbeddingClient"]
RAG["RAG"] --> PBC
RAG --> EC
FE["pb_public/js/api.js"] --> PBC
FE --> API["FastAPI /chat"]
HOOK["no-cache.pb.js"] --> STATIC["Static Assets<br/>Cache Control"]
```

**Diagram sources**
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [api.js:133-257](file://pb_public/js/api.js#L133-L257)
- [no-cache.pb.js:3-14](file://pb_hooks/no-cache.pb.js#L3-L14)

**Section sources**
- [vector_store.py:1-16](file://FastAPI_services/src/vector_store.py#L1-L16)
- [rag.py:1-13](file://FastAPI_services/src/rag.py#L1-L13)
- [api.js:133-257](file://pb_public/js/api.js#L133-L257)
- [no-cache.pb.js:1-15](file://pb_hooks/no-cache.pb.js#L1-L15)

## Performance Considerations
- Embedding load scope: Always pass company/topic/user to `load_embeddings` so the candidate set remains small. Unscoped loads can become expensive as the embeddings table grows.
- Batch embedding: `VectorStore.embed_chunks` batches requests to reduce API overhead; tune `batch_size` based on provider limits.
- Token chunking: Adjust `chunk_size` and `chunk_overlap` to balance context quality and vector count. Larger chunks increase memory and similarity cost.
- Cosine similarity: Computed in Python over loaded chunks; avoid searching very large candidate sets without scoping.
- File uploads: Optional `file_path` upload adds I/O; omit unless you need the original source attached to the document.
- Browser cache control: The `no-cache.pb.js` hook ensures static assets are never cached, which may slightly increase initial load times but prevents stale frontend execution. API endpoints and admin interfaces maintain their default caching behavior for optimal performance.

## Troubleshooting Guide
Common issues and resolutions:
- 403 Forbidden on create/update/delete: Usually caused by PocketBase API rules restricting actions to superusers. Fix the rule for the affected collection and ensure company scoping where appropriate. The client's error messages include admin URLs and exact rule suggestions.
- "No embeddings visible" during RAG: Ensure the `embeddings` List rule matches the same company-scoped expression as `documents`. If documents appear but retrieval fails, the embeddings List rule is likely too restrictive.
- Unprocessed documents after embedding: If the `documents` Update rule denies marking `processed = true`, chunks may already exist. Fix the rule and mark the document processed in Admin; do not rebuild unless existing chunks are removed.
- Browser cache of stale frontend: Confirm the `no-cache.pb.js` hook is active so static assets receive `Cache-Control: no-store`. If frontend appears outdated, verify the hook is properly installed and that the path check correctly identifies static assets versus API/admin endpoints.

Operational checks:
- Verify API rules for `chathistory`, `documents`, and `embeddings` match the documented expressions.
- Ensure every user sharing a knowledge base has the exact same `users.company` string as the documents/embeddings.
- When changing embedding models, create a new topic or delete the existing knowledge base and its chunks before rebuilding.
- Monitor browser developer tools to confirm `Cache-Control: no-store` headers are present for static assets and absent for API endpoints.

**Section sources**
- [pocketbase_client.py:846-896](file://FastAPI_services/src/pocketbase_client.py#L846-L896)
- [rag.py:155-166](file://FastAPI_services/src/rag.py#L155-L166)
- [README.md:362-410](file://README.md#L362-L410)
- [no-cache.pb.js:3-14](file://pb_hooks/no-cache.pb.js#L3-L14)

## Conclusion
The data layer cleanly separates ingestion, retrieval, and persistence:
- `PocketBaseClient` centralizes all PocketBase interactions, enforces tenant scoping, and provides robust error messaging.
- `VectorStore` implements a robust ingestion pipeline with multi-format support, token-based chunking, and batched embedding persistence.
- `RAG` performs efficient retrieval by pre-filtering candidates and computing similarity in Python.
- PocketBase hooks ensure reliable frontend behavior by disabling browser caching for static assets while preserving API endpoint performance.

For best results, configure API rules precisely, scope all reads by tenant, keep embedding providers/models consistent within a knowledge base, and rely on the cache control hook to prevent stale frontend execution issues.
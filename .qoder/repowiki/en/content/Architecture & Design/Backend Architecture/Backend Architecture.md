# Backend Architecture

<cite>
**Referenced Files in This Document**
- [main.py](file://FastAPI_services/main.py)
- [deps.py](file://FastAPI_services/deps.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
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
This document explains the backend architecture of the FastAPI AI service that powers chat, retrieval-augmented generation (RAG), and knowledge-base ingestion for a PocketBase-backed web application. The service is organized into clear layers:

- Route handlers in the FastAPI entrypoint manage HTTP requests, validation, and response formatting.
- Business logic classes orchestrate conversations, retrieval, and ingestion.
- Data access layers abstract PocketBase persistence and external LLM/embedding providers.

The design emphasizes dependency injection, separation of concerns, and robust error handling. It supports both online models via OpenRouter and local models through a runtime manager, with optional RAG grounding using cosine similarity over embeddings stored in PocketBase.

## Project Structure
The FastAPI service lives under `FastAPI_services`. The key modules are:

- `main.py`: FastAPI app, middleware, CORS, routes, request/response models, and lifecycle management.
- `deps.py`: Dependency helpers to extract and validate PocketBase JWT tokens and return an authenticated context.
- `src/chat_session.py`: Conversation orchestration and memory management.
- `src/rag.py`: Retrieval pipeline that loads chunks, embeds queries, and ranks by cosine similarity.
- `src/vector_store.py`: Knowledge-base ingestion pipeline (document loading, chunking, embedding, storage).
- `src/pocketbase_client.py`: Thin wrapper around PocketBase SDK for authentication and CRUD operations.
- `src/local_embedding_client.py`: Local sentence-transformer embedding client with model catalog management.
- `src/openrouter_client.py`: Client for OpenRouter chat completions and embeddings.
- `src/exceptions.py`: Custom exception hierarchy for consistent error handling.

```mermaid
graph TB
subgraph "HTTP Layer"
A["FastAPI Routes<br/>main.py"]
end
subgraph "Business Logic"
B["ChatSession<br/>chat_session.py"]
C["RAG<br/>rag.py"]
D["VectorStore<br/>vector_store.py"]
end
subgraph "Data Access"
E["PocketBaseClient<br/>pocketbase_client.py"]
F["OpenRouterClient<br/>openrouter_client.py"]
G["LocalEmbeddingClient<br/>local_embedding_client.py"]
end
A --> B
A --> C
A --> D
B --> E
B --> F
B --> G
C --> E
C --> F
C --> G
D --> E
D --> G
```

**Diagram sources**
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)
- [pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)

**Section sources**
- [main.py:1-1284](file://FastAPI_services/main.py#L1-L1284)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)

## Core Components
- ChatSession: Orchestrates conversation lifecycle, persists messages, builds system prompts, and optionally grounds replies with RAG context.
- RAG: Loads candidate embeddings from PocketBase, embeds queries, computes cosine similarity, and returns ranked hits or joined context.
- VectorStore: Ingests documents, splits into token-based chunks, creates embeddings, and stores them in PocketBase with metadata.
- PocketBaseClient: Authenticates users, manages sessions and history, and provides scoped queries for documents and embeddings.
- OpenRouterClient: Sends chat and embedding requests to OpenRouter, supporting streaming deltas.
- LocalEmbeddingClient: Provides local embeddings via cached SentenceTransformer models and manages a local model catalog.

Key responsibilities and interactions are defined below with diagrams and call sequences.

**Section sources**
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)
- [pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)

## Architecture Overview
The service uses FastAPI’s dependency injection to bind an authenticated PocketBase client to each route. Route handlers construct business objects (ChatSession, RAG, VectorStore) and inject dependencies like embedding clients and LLM clients. Middleware configures CORS based on environment variables. Authentication flows use PocketBase JWT tokens passed as Bearer headers.

```mermaid
sequenceDiagram
participant Client as "Browser"
participant FastAPI as "FastAPI Routes<br/>main.py"
participant Auth as "Auth Context<br/>deps.py"
participant PB as "PocketBaseClient<br/>pocketbase_client.py"
participant Session as "ChatSession<br/>chat_session.py"
participant RAG as "RAG<br/>rag.py"
participant VS as "VectorStore<br/>vector_store.py"
participant OR as "OpenRouterClient<br/>openrouter_client.py"
participant LE as "LocalEmbeddingClient<br/>local_embedding_client.py"
Client->>FastAPI : POST /v1/chat/completions
FastAPI->>Auth : get_auth_context()
Auth->>PB : authenticate_with_token(token)
PB-->>Auth : user record
Auth-->>FastAPI : AuthContext(pb, user_id, user)
FastAPI->>Session : continue_session(user_id, session_id)
alt RAG enabled
FastAPI->>RAG : init(company, topic, auto_load=True)
RAG->>PB : load_embeddings(company, topic)
RAG->>LE : embed(query)
LE-->>RAG : query vector
RAG-->>Session : context string
end
Session->>OR : generate(messages) or stream_deltas(messages)
OR-->>Session : reply text
Session->>PB : save_message(user, assistant)
Session-->>FastAPI : reply
FastAPI-->>Client : SSE events
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [deps.py:39-61](file://FastAPI_services/deps.py#L39-L61)
- [pocketbase_client.py:97-137](file://FastAPI_services/src/pocketbase_client.py#L97-L137)
- [chat_session.py:131-251](file://FastAPI_services/src/chat_session.py#L131-L251)
- [rag.py:139-229](file://FastAPI_services/src/rag.py#L139-L229)
- [openrouter_client.py:125-221](file://FastAPI_services/src/openrouter_client.py#L125-L221)
- [local_embedding_client.py:190-215](file://FastAPI_services/src/local_embedding_client.py#L190-L215)

## Detailed Component Analysis

### FastAPI Entry and Middleware
- App initialization sets title, version, and lifespan hooks for environment sync and runtime cleanup.
- CORS is configured dynamically from `POCKETBASE_URL` and optional `CORS_ORIGINS`, allowing only the expected origin and port.
- Environment helpers read/write `.env` keys for OpenRouter settings and prompts.
- Request/response models define typed schemas for chat, retrieve, and settings endpoints.

```mermaid
flowchart TD
Start(["App Startup"]) --> LoadEnv["Load .env and sync OpenRouter key"]
LoadEnv --> ConfigureCORS["Configure CORS origins from POCKETBASE_URL + CORS_ORIGINS"]
ConfigureCORS --> RegisterRoutes["Register routes and models"]
RegisterRoutes --> Ready(["Service Ready"])
```

**Diagram sources**
- [main.py:71-116](file://FastAPI_services/main.py#L71-L116)
- [main.py:119-185](file://FastAPI_services/main.py#L119-L185)

**Section sources**
- [main.py:71-116](file://FastAPI_services/main.py#L71-L116)
- [main.py:119-185](file://FastAPI_services/main.py#L119-L185)

### Authentication Flow via JWT Tokens
- `get_auth_context` extracts the Bearer token from the Authorization header, validates format, and authenticates against PocketBase using the provided token.
- On success, it returns an `AuthContext` containing the PocketBase client, user id, and user record.
- Missing or invalid tokens raise HTTP 401 errors.

```mermaid
sequenceDiagram
participant Client as "Browser"
participant FastAPI as "Route Handler"
participant Deps as "get_auth_context"
participant PB as "PocketBaseClient"
Client->>FastAPI : Request with Authorization : Bearer <token>
FastAPI->>Deps : get_auth_context(authorization)
Deps->>Deps : _extract_bearer_token()
Deps->>PB : authenticate_with_token(token)
PB-->>Deps : user record
Deps-->>FastAPI : AuthContext(pb, user_id, user)
```

**Diagram sources**
- [deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)
- [pocketbase_client.py:97-137](file://FastAPI_services/src/pocketbase_client.py#L97-L137)

**Section sources**
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)
- [pocketbase_client.py:97-137](file://FastAPI_services/src/pocketbase_client.py#L97-L137)

### Chat Orchestration with ChatSession
- `ChatSession` manages session lifecycle (`start_new_session`, `continue_session`), conversation turns (`begin_turn`, `finish_turn`), and persistence via PocketBase.
- It builds system content per turn, optionally injecting RAG context retrieved from `RAG.retrieve_context`.
- It maintains an in-memory mirror of the conversation for fast access while persisting plain text to storage.

```mermaid
classDiagram
class ChatSession {
+string user_id
+string session_id
+string session_name
+HistoryEntry[] _history
+start_new_session(user_id, session_name) string
+continue_session(user_id, session_id) HistoryEntry[]
+chat(user_input) string
+begin_turn(user_input) dict[]
+finish_turn(answer) void
-_build_system_content(user_input) string
+get_history() HistoryEntry[]
+clear_history() int
}
class PocketBaseClient {
+save_message(user_id, session_id, role, message, session_name) dict
+load_chat_history(user_id, session_id) dict[]
+get_session_name(user_id, session_id) string
+create_session_id() string
}
class RAG {
+retrieve_context(query, k) string
+search(query, top_k) Hit[]
}
ChatSession --> PocketBaseClient : "uses"
ChatSession --> RAG : "optional"
```

**Diagram sources**
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [pocketbase_client.py:236-448](file://FastAPI_services/src/pocketbase_client.py#L236-L448)
- [rag.py:139-229](file://FastAPI_services/src/rag.py#L139-L229)

**Section sources**
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)

### Retrieval-Augmented Generation (RAG)
- `RAG` loads candidate chunks from PocketBase filtered by company/topic/user, embeds the query using an embedding client, and computes cosine similarity to rank hits.
- It enforces a single embedding provider/model per knowledge base; mixed configs raise errors.
- `retrieve_context` joins top-k chunk texts into a context string consumed by `ChatSession`.

```mermaid
flowchart TD
Start(["RAG.search(query, top_k)"]) --> LoadChunks{"Chunks loaded?"}
LoadChunks --> |No| LoadFromPB["load_embeddings(company, topic, user_id)"]
LoadFromPB --> ValidateConfig["Validate embedding provider/model consistency"]
ValidateConfig --> EmbedQuery["embed([query])"]
EmbedQuery --> ComputeScores["cosine_similarity(query_vec, chunk.embedding)"]
ComputeScores --> SortHits["Sort by score descending"]
SortHits --> ReturnTopK["Return top_k hits"]
LoadChunks --> |Yes| EmbedQuery
```

**Diagram sources**
- [rag.py:71-229](file://FastAPI_services/src/rag.py#L71-L229)

**Section sources**
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)

### Knowledge Base Ingestion with VectorStore
- `VectorStore` loads supported file formats (PDF, DOCX, TXT, JSON, XLSX/XLS, images), extracts text (including OCR for images and scanned PDFs), splits into token-based chunks, and creates embeddings in batches.
- It persists chunks to PocketBase with metadata including document, user, company, topic, and embedding provider/model.
- It marks documents as processed after successful ingestion.

```mermaid
flowchart TD
Start(["build_and_store(source_path, user_id, company, topic)"]) --> ResolvePaths["Resolve file paths"]
ResolvePaths --> ExtractDocs["Extract documents per file type"]
ExtractDocs --> ChunkText["chunk_text(doc) -> chunks"]
ChunkText --> EmbedChunks["embed_chunks(chunks) -> embedded"]
EmbedChunks --> CreateDoc["pb.create_document(...)"]
CreateDoc --> SaveEmbeddings["pb.save_embeddings(rows)"]
SaveEmbeddings --> MarkProcessed["pb.mark_document_processed(document_id)"]
MarkProcessed --> Summary["Return summary"]
```

**Diagram sources**
- [vector_store.py:176-552](file://FastAPI_services/src/vector_store.py#L176-L552)
- [pocketbase_client.py:453-551](file://FastAPI_services/src/pocketbase_client.py#L453-L551)
- [pocketbase_client.py:595-690](file://FastAPI_services/src/pocketbase_client.py#L595-L690)

**Section sources**
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)

### Data Access Layer: PocketBaseClient
- `PocketBaseClient` wraps the PocketBase SDK, handling authentication (login and token refresh), user CRUD, session management, and scoped queries for documents and embeddings.
- It translates internal field names (e.g., `text`) to PocketBase column names (e.g., `chunk_text`) to decouple callers from schema details.
- Errors are wrapped in custom exceptions for consistent handling.

```mermaid
classDiagram
class PocketBaseClient {
+login(email, password) dict
+authenticate_with_token(token) dict
+create_user(fullname, email, password, password_confirm, company, role, phone) dict
+get_user() dict
+logout() void
+is_logged_in bool
+create_session_id() string
+save_message(user_id, session_id, role, message, session_name) dict
+load_chat_history(user_id, session_id) dict[]
+list_sessions(user_id) dict[]
+get_session_name(user_id, session_id) string
+delete_session(session_id) int
+clear_history(session_id) int
+create_document(user_id, company, topic, description, title, file_path, processed) dict
+mark_document_processed(document_id, processed) dict
+list_documents(user_id, company, topic) dict[]
+save_embeddings(rows) int
+load_embeddings(company, topic, user_id) dict[]
+list_embedding_metadata(company, topic) dict[]
+delete_embeddings_for_document(document_id) int
}
```

**Diagram sources**
- [pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)

**Section sources**
- [pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)

### Embedding Clients: OpenRouter and Local
- `OpenRouterClient` sends chat completions and embeddings to OpenRouter, supporting streaming deltas and configurable sampling parameters.
- `LocalEmbeddingClient` uses cached SentenceTransformer models from a local catalog, providing embeddings locally without network calls.
- Both implement the `EmbeddingClient` protocol, enabling interchangeable usage in RAG and VectorStore.

```mermaid
classDiagram
class EmbeddingClient {
<<protocol>>
+embedding_model string
+embed(texts) list[]float~~
}
class OpenRouterClient {
+model string
+temperature float
+max_tokens int
+embedding_model string
+generate(messages, **sampling) string
+stream_deltas(messages, **sampling) Iterator~string~
+embed(texts) list[]float~~
}
class LocalEmbeddingClient {
+embedding_provider string
+embedding_model string
+embed(texts) list[]float~~
}
EmbeddingClient <|.. OpenRouterClient
EmbeddingClient <|.. LocalEmbeddingClient
```

**Diagram sources**
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)

**Section sources**
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)

### API Endpoints and Async Patterns
- `/v1/chat/completions`: Streams OpenAI-style SSE events, integrates OCR for image attachments, constructs ChatSession and optional RAG, and persists assistant replies even on partial streams.
- `/chat`: Non-streaming chat endpoint returning a single reply.
- `/retrieve`: Returns ranked retrieval hits and joined context for a query within a company/topic scope.
- `/build`: Ingests uploaded files into the knowledge base, validates embedding model consistency, and returns ingestion summary.

```mermaid
sequenceDiagram
participant Client as "Browser"
participant FastAPI as "POST /v1/chat/completions"
participant Session as "ChatSession"
participant LLM as "OpenRouterClient/LlamaRuntime"
participant PB as "PocketBaseClient"
Client->>FastAPI : CompletionRequest(messages, rag, company, topic, ...)
FastAPI->>Session : continue_session(user_id, session_id)
alt RAG enabled
FastAPI->>Session : begin_turn(stored_text)
Session->>Session : _build_system_content(user_input)
Session->>LLM : stream_deltas(payload) or generate(payload)
LLM-->>Session : delta(s)
Session->>PB : save_message(assistant)
Session-->>FastAPI : parts
FastAPI-->>Client : SSE events
else No RAG
FastAPI->>Session : begin_turn(stored_text)
Session->>LLM : stream_deltas(payload) or generate(payload)
LLM-->>Session : delta(s)
Session->>PB : save_message(assistant)
Session-->>FastAPI : parts
FastAPI-->>Client : SSE events
end
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [chat_session.py:177-251](file://FastAPI_services/src/chat_session.py#L177-L251)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)

**Section sources**
- [main.py:950-1284](file://FastAPI_services/main.py#L950-L1284)

## Dependency Analysis
The service follows a layered dependency pattern:

- Route handlers depend on business logic classes (ChatSession, RAG, VectorStore).
- Business logic depends on data access layers (PocketBaseClient) and embedding/LLM clients (OpenRouterClient, LocalEmbeddingClient).
- Exceptions are centralized to provide consistent error semantics across layers.

```mermaid
graph TB
Routes["Routes<br/>main.py"] --> Session["ChatSession<br/>chat_session.py"]
Routes --> RAG["RAG<br/>rag.py"]
Routes --> VS["VectorStore<br/>vector_store.py"]
Session --> PB["PocketBaseClient<br/>pocketbase_client.py"]
Session --> OR["OpenRouterClient<br/>openrouter_client.py"]
Session --> LE["LocalEmbeddingClient<br/>local_embedding_client.py"]
RAG --> PB
RAG --> OR
RAG --> LE
VS --> PB
VS --> LE
Exceptions["Exceptions<br/>exceptions.py"] --> PB
Exceptions --> OR
Exceptions --> Session
Exceptions --> RAG
Exceptions --> VS
```

**Diagram sources**
- [main.py:34-60](file://FastAPI_services/main.py#L34-L60)
- [chat_session.py:26-31](file://FastAPI_services/src/chat_session.py#L26-L31)
- [rag.py:22-25](file://FastAPI_services/src/rag.py#L22-L25)
- [vector_store.py:27-29](file://FastAPI_services/src/vector_store.py#L27-L29)
- [pocketbase_client.py:28-28](file://FastAPI_services/src/pocketbase_client.py#L28-L28)
- [openrouter_client.py:25-25](file://FastAPI_services/src/openrouter_client.py#L25-L25)
- [exceptions.py:9-35](file://FastAPI_services/src/exceptions.py#L9-L35)

**Section sources**
- [main.py:34-60](file://FastAPI_services/main.py#L34-L60)
- [exceptions.py:9-35](file://FastAPI_services/src/exceptions.py#L9-L35)

## Performance Considerations
- Streaming responses reduce latency for long LLM outputs by yielding deltas as they arrive.
- Batched embedding creation minimizes API round-trips during knowledge-base ingestion.
- Token-based chunking balances context retention and embedding cost; chunk size and overlap are configurable.
- Local embedding models are cached via `lru_cache` to avoid repeated downloads and initializations.
- Cosine similarity ranking is computed in Python over pre-filtered candidate sets, keeping database queries lightweight.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and their handling:

- Missing or invalid Authorization header: HTTP 401 with detail explaining required Bearer token format.
- Unauthenticated or expired PocketBase token: HTTP 401 from `authenticate_with_token`.
- RAG misconfiguration (missing company/topic): HTTP 400 requiring both fields when RAG is enabled.
- Mixed embedding models in a knowledge base: RAGError raised when chunks use different providers/models.
- Tesseract OCR not installed or unreadable images: VectorStoreError surfaced to the client.
- Network failures to OpenRouter: OpenRouterClientError wrapped as HTTP 502 with detailed messages.
- File upload or ingestion failures: VectorStoreError/PocketBaseClientError mapped to HTTP 502.

Use logs to trace failures at each layer; exceptions are logged before being converted to HTTP responses.

**Section sources**
- [deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)
- [rag.py:155-182](file://FastAPI_services/src/rag.py#L155-L182)
- [vector_store.py:36-118](file://FastAPI_services/src/vector_store.py#L36-L118)
- [openrouter_client.py:143-172](file://FastAPI_services/src/openrouter_client.py#L143-L172)
- [main.py:1128-1151](file://FastAPI_services/main.py#L1128-L1151)
- [main.py:1274-1283](file://FastAPI_services/main.py#L1274-L1283)

## Conclusion
The FastAPI AI service implements a clean, modular architecture with clear separation between HTTP routing, business orchestration, and data access. Dependency injection ensures components like ChatSession, RAG, VectorStore, and embedding clients are instantiated with explicit dependencies, promoting testability and extensibility. Middleware and CORS are configured for secure cross-origin communication, while JWT-based authentication integrates seamlessly with PocketBase. Robust error handling and logging provide visibility into failures across layers. The async/await patterns and streaming responses enable efficient concurrent processing and low-latency user experiences.
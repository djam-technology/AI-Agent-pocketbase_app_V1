# Architecture & Design

<cite>
**Referenced Files in This Document**
- [main.py](file://FastAPI_services/main.py)
- [deps.py](file://FastAPI_services/deps.py)
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [local_models_catalog.py](file://FastAPI_services/src/local_models_catalog.py)
- [openrouter_keys.py](file://FastAPI_services/src/openrouter_keys.py)
- [env_load.py](file://FastAPI_services/src/env_load.py)
- [prompts.json](file://FastAPI_services/prompts.json)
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
This document describes the architecture and design of the DjamAI PocketBase App V1 system. It explains how the presentation layer (HTML/JS frontend served by PocketBase), application layer (FastAPI service), data access layer (PocketBaseClient), and external integration layer (OpenRouter, llama.cpp via llama-server) collaborate to deliver chat, retrieval-augmented generation (RAG), and knowledge-base ingestion. The document highlights key technical decisions including dependency injection, repository pattern for storage, strategy pattern for embedding providers, and protocol pattern for LLM clients. It also covers cross-cutting concerns such as security, monitoring, and scalability.

## Project Structure
The project is organized into:
- Presentation layer: HTML/JS assets under pb_public, served by PocketBase.
- Application layer: FastAPI service that owns LLM/RAG workflows and exposes REST endpoints.
- Data access layer: PocketBaseClient wrapping the PocketBase SDK for users, chat history, documents, and embeddings.
- External integration layer: OpenRouterClient for cloud LLMs/embeddings; llama.cpp client and runtime manager for local models.

```mermaid
graph TB
subgraph "Presentation Layer"
UI["HTML/JS Frontend"]
end
subgraph "Application Layer"
API["FastAPI Service<br/>Routes, CORS, Lifespan"]
DI["Dependency Injection<br/>AuthContext"]
CS["ChatSession<br/>Conversation Orchestration"]
RAG["RAG<br/>Retriever"]
VS["VectorStore<br/>Ingestion"]
end
subgraph "Data Access Layer"
PBC["PocketBaseClient<br/>users, chathistory, documents, embeddings"]
end
subgraph "External Integration Layer"
ORC["OpenRouterClient<br/>Chat + Embeddings"]
LLM["LlamaClient<br/>HTTP to llama-server"]
LR["LlamaRuntime<br/>Process Manager"]
end
UI --> API
API --> DI
API --> CS
CS --> PBC
CS --> RAG
RAG --> PBC
RAG --> ORC
RAG --> |Strategy| LEC["LocalEmbeddingClient"]
API --> VS
VS --> PBC
VS --> ORC
VS --> |Strategy| LEC
CS --> ORC
CS --> LLM
LLM --> LR
```

**Diagram sources**
- [main.py:71-116](file://FastAPI_services/main.py#L71-L116)
- [deps.py:15-60](file://FastAPI_services/deps.py#L15-L60)
- [chat_session.py:37-76](file://FastAPI_services/src/chat_session.py#L37-L76)
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [pocketbase_client.py:43-61](file://FastAPI_services/src/pocketbase_client.py#L43-L61)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [llama_client.py:24-39](file://FastAPI_services/src/llama/llama_client.py#L24-L39)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)

**Section sources**
- [main.py:1-116](file://FastAPI_services/main.py#L1-L116)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)

## Core Components
- FastAPI service: Initializes lifespan, CORS, environment loading, and routes for chat, retrieval, settings, and model management.
- Dependency injection: Extracts and validates PocketBase JWT from Authorization header, authenticates via PocketBaseClient, and returns an AuthContext.
- Chat orchestration: ChatSession manages session lifecycle, persists messages, builds prompts with optional RAG context, and delegates generation to a provider-agnostic LLM interface.
- Retrieval: RAG loads embeddings scoped by company/topic/user, embeds queries using a strategy-selected embedding client, ranks by cosine similarity, and returns context or hits.
- Ingestion: VectorStore loads documents, chunks text, embeds batches, and persists both documents and embeddings to PocketBase.
- Storage: PocketBaseClient provides authentication, user/session CRUD, and document/embedding persistence.
- LLM clients: OpenRouterClient implements chat and embeddings over HTTP; LlamaClient implements chat over HTTP to llama-server. Both conform to the ChatLLM protocol.
- Local runtime: LlamaRuntime ensures a single process-wide llama-server instance, starting/restarting when model/mmproj changes.

**Section sources**
- [main.py:71-116](file://FastAPI_services/main.py#L71-L116)
- [deps.py:15-60](file://FastAPI_services/deps.py#L15-L60)
- [chat_session.py:37-76](file://FastAPI_services/src/chat_session.py#L37-L76)
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [pocketbase_client.py:43-61](file://FastAPI_services/src/pocketbase_client.py#L43-L61)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [llama_client.py:24-39](file://FastAPI_services/src/llama/llama_client.py#L24-L39)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)

## Architecture Overview
The system follows a layered architecture:
- Presentation: PocketBase serves static HTML/JS. The browser holds a PocketBase JWT and calls the FastAPI sidecar.
- Application: FastAPI routes validate auth, construct requests, orchestrate chat/RAG, and stream responses.
- Data access: PocketBaseClient abstracts all PocketBase interactions.
- External integrations: OpenRouterClient and LlamaClient implement a common ChatLLM protocol; embedding strategies support online and local providers.

```mermaid
sequenceDiagram
participant Browser as "Browser (pb_public)"
participant API as "FastAPI main.py"
participant DI as "deps.get_auth_context"
participant PB as "PocketBaseClient"
participant CS as "ChatSession"
participant R as "RAG"
participant OR as "OpenRouterClient"
participant LL as "LlamaClient"
participant LS as "llama-server"
Browser->>API : POST /v1/chat (Bearer token)
API->>DI : get_auth_context(Authorization)
DI->>PB : authenticate_with_token(token)
PB-->>DI : user record
DI-->>API : AuthContext
API->>CS : start_new_session/continue_session
API->>CS : begin_turn(user_input)
alt RAG enabled
CS->>R : retrieve_context(query)
R->>PB : load_embeddings(company/topic/user)
R->>OR : embed([query]) or -> LEC : embed([query])
OR-->>R : query vector
R-->>CS : context string
end
CS->>OR : generate(system+history+user) or -> LL : generate(...)
OR-->>CS : reply text
LL->>LS : POST /v1/chat/completions (stream)
LS-->>LL : deltas
LL-->>CS : reply text
CS->>PB : save_message(user/assistant)
API-->>Browser : SSE reply stream
```

**Diagram sources**
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [deps.py:39-60](file://FastAPI_services/deps.py#L39-L60)
- [pocketbase_client.py:97-137](file://FastAPI_services/src/pocketbase_client.py#L97-L137)
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [rag.py:215-229](file://FastAPI_services/src/rag.py#L215-L229)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [llama_client.py:106-123](file://FastAPI_services/src/llama/llama_client.py#L106-L123)

## Detailed Component Analysis

### FastAPI Service and Routes
Responsibilities:
- Initialize lifespan to sync active OpenRouter key and stop local runtime on shutdown.
- Configure CORS based on POCKETBASE_URL and allow headers/methods.
- Provide health, model listing, settings for OpenRouter keys/models, local embedding models, and chat endpoints.
- Build LLM clients via factory functions that select online or local backends.

Key behaviors:
- _make_chat_llm selects OpenRouterClient or LlamaClient based on provider and catalog configuration.
- _make_embedding_client selects LocalEmbeddingClient or OpenRouterClient for embeddings.
- Prompts are loaded from prompts.json and injected into system messages.

Security and validation:
- Bearer token required; missing or malformed tokens return 401.
- Company scoping enforced for knowledge base operations.
- Model IDs validated against OpenRouter catalog before saving.

**Section sources**
- [main.py:71-116](file://FastAPI_services/main.py#L71-L116)
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [main.py:301-326](file://FastAPI_services/main.py#L301-L326)
- [main.py:329-352](file://FastAPI_services/main.py#L329-L352)
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [main.py:548-674](file://FastAPI_services/main.py#L548-L674)
- [main.py:677-780](file://FastAPI_services/main.py#L677-L780)
- [prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)

### Dependency Injection and Authentication
- get_auth_context extracts the Bearer token, instantiates PocketBaseClient, authenticates via token refresh, and returns AuthContext containing pb, user_id, and user.
- Missing or invalid tokens raise 401 errors.

**Section sources**
- [deps.py:15-60](file://FastAPI_services/deps.py#L15-L60)

### Data Access Layer: PocketBaseClient
Responsibilities:
- Authenticate users and manage sessions.
- Persist chat messages and list sessions.
- Manage documents and embeddings with scoping by user/company/topic.
- Translate internal field names (e.g., text -> chunk_text) to match PocketBase schema.

Design notes:
- All PocketBase interactions are isolated here, enabling future backend swaps without affecting AI logic.
- Error handling wraps SDK exceptions into domain-specific errors.

**Section sources**
- [pocketbase_client.py:43-61](file://FastAPI_services/src/pocketbase_client.py#L43-L61)
- [pocketbase_client.py:66-137](file://FastAPI_services/src/pocketbase_client.py#L66-L137)
- [pocketbase_client.py:236-327](file://FastAPI_services/src/pocketbase_client.py#L236-L327)
- [pocketbase_client.py:329-448](file://FastAPI_services/src/pocketbase_client.py#L329-L448)
- [pocketbase_client.py:453-590](file://FastAPI_services/src/pocketbase_client.py#L453-L590)
- [pocketbase_client.py:595-774](file://FastAPI_services/src/pocketbase_client.py#L595-L774)

### LLM Protocol Pattern: ChatLLM
- ChatLLM is a Protocol defining generate(messages) -> str.
- OpenRouterClient and LlamaClient both implement this interface, allowing ChatSession to be provider-agnostic.

```mermaid
classDiagram
class ChatLLM {
<<protocol>>
+generate(messages) str
}
class OpenRouterClient {
+model str
+temperature float
+max_tokens int
+embedding_model str
+generate(messages) str
+stream_deltas(messages) Iterator[str]
+embed(texts) list[list[float]]
}
class LlamaClient {
+base_url str
+temperature float
+max_tokens int
+generate(messages) str
+stream_deltas(messages) Iterator[str]
}
ChatLLM <|.. OpenRouterClient : "implements"
ChatLLM <|.. LlamaClient : "implements"
```

**Diagram sources**
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [llama_client.py:24-39](file://FastAPI_services/src/llama/llama_client.py#L24-L39)

**Section sources**
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [llama_client.py:106-123](file://FastAPI_services/src/llama/llama_client.py#L106-L123)

### Conversation Orchestration: ChatSession
Responsibilities:
- Start or continue sessions, persist user/assistant messages, build system prompt with optional RAG context, and call LLM.generate.
- Maintain in-memory history for fast access while preserving persisted state.

Design notes:
- Uses dependency injection for storage (PocketBaseClient) and LLM (OpenRouterClient/LlamaClient).
- RAG integration injects per-turn context without altering stored history.

```mermaid
flowchart TD
Start(["Begin Turn"]) --> SaveUser["Persist user message"]
SaveUser --> BuildSystem["Build system content<br/>with optional RAG context"]
BuildSystem --> CallLLM["Call LLM.generate(system+history+user)"]
CallLLM --> FinishTurn["Persist assistant reply"]
FinishTurn --> End(["Return reply"])
```

**Diagram sources**
- [chat_session.py:177-216](file://FastAPI_services/src/chat_session.py#L177-L216)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)

**Section sources**
- [chat_session.py:85-126](file://FastAPI_services/src/chat_session.py#L85-L126)
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [chat_session.py:177-216](file://FastAPI_services/src/chat_session.py#L177-L216)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)

### Retrieval-Augmented Generation: RAG
Responsibilities:
- Load candidate embeddings scoped by company/topic/user.
- Select embedding client via strategy (online OpenRouterClient or local LocalEmbeddingClient).
- Compute cosine similarity and return top-k hits or joined context.

Design notes:
- Strategy pattern for embedding providers via embedding_client_factory or fallback to provided OpenRouterClient.
- Validates that all chunks use the same embedding model; otherwise raises an error.

```mermaid
flowchart TD
S(["Search(query, top_k)"]) --> Load["Load embeddings if not loaded"]
Load --> Check{"Chunks present?"}
Check --> |No| RaiseErr["Raise RAGError"]
Check --> |Yes| Config["Resolve embedding config from metadata"]
Config --> Provider{"Provider == online and matches?"}
Provider --> |Yes| UseOR["Use OpenRouterClient.embed"]
Provider --> |No| Factory["Use embedding_client_factory(provider,model)"]
UseOR --> EmbedQ["Embed query"]
Factory --> EmbedQ
EmbedQ --> Rank["Compute cosine similarity"]
Rank --> Sort["Sort by score desc"]
Sort --> Return["Return top_k hits"]
```

**Diagram sources**
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [rag.py:198-213](file://FastAPI_services/src/rag.py#L198-L213)

**Section sources**
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [rag.py:71-115](file://FastAPI_services/src/rag.py#L71-L115)
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [rag.py:198-213](file://FastAPI_services/src/rag.py#L198-L213)
- [rag.py:215-229](file://FastAPI_services/src/rag.py#L215-L229)

### Knowledge Base Ingestion: VectorStore
Responsibilities:
- Load documents from supported formats (PDF, DOCX, TXT, JSON, XLSX/XLS, images).
- Chunk text using tiktoken with configurable size and overlap.
- Embed chunks in batches and persist to PocketBase with metadata including provider/model.

Design notes:
- Accepts any EmbeddingClient implementation (strategy pattern).
- OCR pipeline uses Tesseract for images and PDF pages lacking text layers.

**Section sources**
- [vector_store.py:36-107](file://FastAPI_services/src/vector_store.py#L36-L107)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [vector_store.py:176-316](file://FastAPI_services/src/vector_store.py#L176-L316)
- [vector_store.py:318-372](file://FastAPI_services/src/vector_store.py#L318-L372)
- [vector_store.py:377-430](file://FastAPI_services/src/vector_store.py#L377-L430)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)

### Embedding Strategy: Online vs Local
- OpenRouterClient embeds via OpenRouter’s OpenAI-compatible /embeddings endpoint.
- LocalEmbeddingClient uses cached SentenceTransformer models from Local_llm directory.
- RAG selects the appropriate client based on metadata and factory function.

```mermaid
classDiagram
class EmbeddingClient {
<<protocol>>
+embedding_model str
+embed(texts) list[list[float]]
}
class OpenRouterClient {
+embedding_model str
+embed(texts) list[list[float]]
}
class LocalEmbeddingClient {
+embedding_provider str
+embedding_model str
+embed(texts) list[list[float]]
}
EmbeddingClient <|.. OpenRouterClient : "implements"
EmbeddingClient <|.. LocalEmbeddingClient : "implements"
```

**Diagram sources**
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)
- [local_embedding_client.py:180-214](file://FastAPI_services/src/local_embedding_client.py#L180-L214)

**Section sources**
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [local_embedding_client.py:180-214](file://FastAPI_services/src/local_embedding_client.py#L180-L214)
- [rag.py:198-213](file://FastAPI_services/src/rag.py#L198-L213)

### Local LLM Runtime: llama.cpp Integration
- LlamaRuntime maintains a process-wide llama-server managed by LlamaServerManager.
- ensure_model starts or restarts the server when model or mmproj changes, then returns a LlamaClient configured via LlamaConfig.
- stop_runtime cleans up on application shutdown.

**Section sources**
- [llama_runtime.py:22-34](file://FastAPI_services/src/llama_runtime.py#L22-L34)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_runtime.py:94-107](file://FastAPI_services/src/llama_runtime.py#L94-L107)

### Settings and Keys Management
- OpenRouter keys are stored in openrouter_keys.json; the active key is synchronized into .env.
- Models and embedding configurations are persisted and validated against remote catalogs where applicable.
- Local models catalog supports adding, updating, enabling/disabling, and managing mmproj files.

**Section sources**
- [openrouter_keys.py:15-59](file://FastAPI_services/src/openrouter_keys.py#L15-L59)
- [openrouter_keys.py:62-127](file://FastAPI_services/src/openrouter_keys.py#L62-L127)
- [openrouter_keys.py:141-183](file://FastAPI_services/src/openrouter_keys.py#L141-L183)
- [local_models_catalog.py:47-94](file://FastAPI_services/src/local_models_catalog.py#L47-L94)
- [local_models_catalog.py:158-209](file://FastAPI_services/src/local_models_catalog.py#L158-L209)
- [local_models_catalog.py:212-389](file://FastAPI_services/src/local_models_catalog.py#L212-L389)

## Dependency Analysis
High-level dependencies:
- FastAPI depends on deps (auth), src modules (chat_session, rag, vector_store, openrouter_client, llama_runtime, local_models_catalog, openrouter_keys, env_load).
- ChatSession depends on PocketBaseClient and ChatLLM (OpenRouterClient or LlamaClient).
- RAG depends on PocketBaseClient and EmbeddingClient (OpenRouterClient or LocalEmbeddingClient).
- VectorStore depends on PocketBaseClient and EmbeddingClient.
- LlamaRuntime depends on LlamaServerManager and LlamaConfig.

```mermaid
graph TB
API["FastAPI main.py"] --> DEPS["deps.py"]
API --> CS["chat_session.py"]
API --> RAG["rag.py"]
API --> VS["vector_store.py"]
API --> ORC["openrouter_client.py"]
API --> LRM["llama_runtime.py"]
API --> LMC["local_models_catalog.py"]
API --> OK["openrouter_keys.py"]
API --> ENV["env_load.py"]
CS --> PBC["pocketbase_client.py"]
CS --> ORC
CS --> LLM["llama_client.py"]
RAG --> PBC
RAG --> ORC
RAG --> LEC["local_embedding_client.py"]
VS --> PBC
VS --> ORC
VS --> LEC
LRM --> LLM
```

**Diagram sources**
- [main.py:34-62](file://FastAPI_services/main.py#L34-L62)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)
- [chat_session.py:21-28](file://FastAPI_services/src/chat_session.py#L21-L28)
- [rag.py:15-25](file://FastAPI_services/src/rag.py#L15-L25)
- [vector_store.py:18-29](file://FastAPI_services/src/vector_store.py#L18-L29)
- [llama_runtime.py:1-11](file://FastAPI_services/src/llama_runtime.py#L1-L11)

**Section sources**
- [main.py:34-62](file://FastAPI_services/main.py#L34-L62)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)
- [chat_session.py:21-28](file://FastAPI_services/src/chat_session.py#L21-L28)
- [rag.py:15-25](file://FastAPI_services/src/rag.py#L15-L25)
- [vector_store.py:18-29](file://FastAPI_services/src/vector_store.py#L18-L29)
- [llama_runtime.py:1-11](file://FastAPI_services/src/llama_runtime.py#L1-L11)

## Performance Considerations
- Streaming responses: OpenRouterClient.stream_deltas and LlamaClient.stream_deltas enable low-latency incremental delivery to the frontend.
- Batched embeddings: VectorStore embeds chunks in configurable batch sizes to reduce API round-trips.
- Token-based chunking: tiktoken ensures consistent chunk sizing aligned with model token limits.
- Caching: Local embedding models are cached via lru_cache to avoid repeated downloads/loading.
- Process-wide runtime: LlamaRuntime avoids redundant server startups by tracking model/mmproj changes.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Missing Authorization header or invalid Bearer token: Ensure the browser sends the PocketBase JWT as Bearer token; check CORS and POCKETBASE_URL configuration.
- OpenRouter API key not set: Add or activate a key via Settings → Online models; verify OPENROUTER_API_KEY in .env.
- Unsupported local embedding model: Confirm model id exists in Local_llm/embedding_models.json and directory is present.
- RAG retrieval failures: Validate that embeddings exist for the current company/topic/user and that all chunks use the same embedding model.
- Local model file missing or llama-server startup failure: Verify GGUF path and mmproj availability; check logs for LlamaServerError details.

**Section sources**
- [deps.py:24-36](file://FastAPI_services/deps.py#L24-L36)
- [main.py:173-180](file://FastAPI_services/main.py#L173-L180)
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [rag.py:155-190](file://FastAPI_services/src/rag.py#L155-L190)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)

## Conclusion
DjamAI PocketBase App V1 employs a clean layered architecture with clear separation of concerns:
- Presentation layer focuses on UI and session management via PocketBase.
- Application layer orchestrates chat and RAG workflows through dependency-injected components.
- Data access layer isolates PocketBase interactions behind a typed client.
- External integration layer standardizes LLM and embedding providers via protocols and strategies.

This design enables extensibility (new LLM providers, embedding backends, front-end channels), maintainability (isolated responsibilities), and operational robustness (streaming, caching, process-wide runtime management). Cross-cutting concerns like security (JWT validation, company scoping), monitoring (logging throughout), and scalability (batching, streaming, caching) are addressed systematically.

[No sources needed since this section summarizes without analyzing specific files]
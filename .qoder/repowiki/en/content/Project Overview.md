# Project Overview

<cite>
**Referenced Files in This Document**
- [README.md](file://README.md)
- [FastAPI_services/main.py](file://FastAPI_services/main.py)
- [FastAPI_services/src/chat_session.py](file://FastAPI_services/src/chat_session.py)
- [FastAPI_services/src/rag.py](file://FastAPI_services/src/rag.py)
- [FastAPI_services/src/pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [FastAPI_services/src/openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [FastAPI_services/src/local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [FastAPI_services/src/llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [pb_public/index.html](file://pb_public/index.html)
- [pb_public/js/api.js](file://pb_public/js/api.js)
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
DjamAI PocketBase App V1 is an enterprise-grade AI chat assistant with Retrieval-Augmented Generation (RAG), multi-model support, and company-scoped knowledge base management. The application lets users authenticate through PocketBase, choose between online models via OpenRouter or local GGUF models served by llama.cpp, and optionally ground answers in a curated knowledge base. It provides a modern web interface for authentication, chat, knowledge base browsing and building, and model settings.

The system combines:
- A JavaScript ES6+ web frontend served by PocketBase.
- A FastAPI backend that orchestrates chat, retrieval, embeddings, and model lifecycle.
- PocketBase as the user, session, document, and embedding store.
- Optional online LLMs through OpenRouter.
- Optional local LLM runtime through llama.cpp.
- Local Sentence Transformers for knowledge-base embeddings.

This overview explains purpose, architecture, technology stack, features, and practical usage patterns consistent with the codebase.

## Project Structure
At a high level, the repository contains:
- `pb_public/`: Static web UI pages and client-side JavaScript.
- `FastAPI_services/`: FastAPI application and Python modules for chat, RAG, embeddings, and model management.
- `Local_llm/`: Local embedding model catalogs and optional GGUF model storage.
- `pb_hooks/`: PocketBase hooks such as cache control.
- `start_pocketbase_app.sh`: Launcher script that starts PocketBase and the FastAPI service together.

```mermaid
graph TB
Browser["Browser<br/>JavaScript ES6+"] --> PB["PocketBase<br/>Web UI + Auth + Collections"]
Browser --> API["FastAPI Service<br/>Chat / Retrieve / Build / Settings"]
API --> PB
API --> OR["OpenRouter<br/>Online Chat & Embeddings"]
API --> LLAMA["llama-server<br/>Local GGUF Runtime"]
API --> ST["Sentence Transformers<br/>Local Embeddings"]
```

**Diagram sources**
- [pb_public/index.html:1-77](file://pb_public/index.html#L1-L77)
- [pb_public/js/api.js:10-131](file://pb_public/js/api.js#L10-L131)
- [FastAPI_services/main.py:81-116](file://FastAPI_services/main.py#L81-L116)
- [FastAPI_services/src/openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [FastAPI_services/src/llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [FastAPI_services/src/local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)

**Section sources**
- [README.md:105-170](file://README.md#L105-L170)
- [FastAPI_services/main.py:1-13](file://FastAPI_services/main.py#L1-L13)

## Core Components
- Authentication and sessions: PocketBase manages users and JWT tokens; the browser SDK handles login and forwards the token to FastAPI.
- Chat orchestration: `ChatSession` persists messages, builds prompts, and calls either OpenRouter or a local llama.cpp client.
- RAG engine: `RAG` loads embeddings scoped by company/topic/user, embeds queries, computes cosine similarity, and returns ranked context.
- Embedding providers: `OpenRouterClient` for online embeddings; `LocalEmbeddingClient` for cached Sentence Transformers models.
- Local model runtime: `llama_runtime.ensure_model` starts or switches a process-wide llama-server instance for GGUF models.
- Web frontend: HTML pages and shared JS utilities call PocketBase directly for auth/history and FastAPI for AI operations.

Key responsibilities are isolated so providers can be swapped without changing higher-level logic.

**Section sources**
- [FastAPI_services/src/chat_session.py:1-19](file://FastAPI_services/src/chat_session.py#L1-L19)
- [FastAPI_services/src/rag.py:1-13](file://FastAPI_services/src/rag.py#L1-L13)
- [FastAPI_services/src/openrouter_client.py:1-13](file://FastAPI_services/src/openrouter_client.py#L1-L13)
- [FastAPI_services/src/local_embedding_client.py:1-25](file://FastAPI_services/src/local_embedding_client.py#L1-L25)
- [FastAPI_services/src/llama_runtime.py:1-19](file://FastAPI_services/src/llama_runtime.py#L1-L19)
- [pb_public/js/api.js:1-10](file://pb_public/js/api.js#L1-L10)

## Architecture Overview
The app runs two local processes:
- PocketBase serves static pages, authenticates users, and stores collections for users, chat history, documents, and embeddings.
- FastAPI exposes endpoints for chat, retrieval, knowledge-base build, and settings. It uses the authenticated PocketBase JWT to act on behalf of the logged-in user.

```mermaid
sequenceDiagram
participant User as "User"
participant Browser as "Browser JS"
participant PB as "PocketBase"
participant API as "FastAPI"
participant OR as "OpenRouter"
participant LLM as "llama-server"
participant ST as "Sentence Transformers"
User->>Browser : Open http : //127.0.0.1 : 8090/
Browser->>PB : Login/signup (users collection)
PB-->>Browser : JWT token
Browser->>API : POST /v1/chat/completions (Bearer PB JWT)
API->>API : ChatSession.build_system_content()
alt RAG enabled
API->>API : RAG.search(query)
API->>PB : load_embeddings(company/topic)
PB-->>API : chunks
API->>ST : embed(query) or API->>OR : embed(query)
ST-->>API : vector
OR-->>API : vector
API->>API : cosine_similarity ranking
end
alt provider == "online"
API->>OR : generate(messages)
OR-->>API : stream deltas
else provider == "local"
API->>LLM : ensure_model(model_path)
LLM-->>API : stream deltas
end
API-->>Browser : SSE text deltas
Browser->>PB : Save chathistory rows
```

**Diagram sources**
- [pb_public/js/api.js:215-361](file://pb_public/js/api.js#L215-L361)
- [FastAPI_services/main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [FastAPI_services/src/chat_session.py:131-176](file://FastAPI_services/src/chat_session.py#L131-L176)
- [FastAPI_services/src/rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [FastAPI_services/src/openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)
- [FastAPI_services/src/llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)

## Detailed Component Analysis

### Authentication and Session Management
- The browser logs in via PocketBase and attaches the JWT to every FastAPI request.
- FastAPI validates the token and derives the current user’s company for scoping.
- `ChatSession` creates or resumes sessions, persists user and assistant messages, and maintains an in-memory mirror for fast access.

```mermaid
classDiagram
class PocketBaseClient {
+login(email, password) dict
+authenticate_with_token(token) dict
+create_user(fullname, email, password, ...) dict
+save_message(user_id, session_id, role, message, session_name) dict
+load_chat_history(user_id, session_id) list
+list_sessions(user_id) list
+get_session_name(user_id, session_id) string?
+delete_session(session_id) int
+clear_history(session_id) int
}
class ChatSession {
+start_new_session(user_id, session_name) string
+continue_session(user_id, session_id) list
+chat(user_input) string
+begin_turn(user_input) list
+finish_turn(answer) void
+get_history() list
+clear_history() int
}
PocketBaseClient <.. ChatSession : "uses"
```

**Diagram sources**
- [FastAPI_services/src/pocketbase_client.py:43-223](file://FastAPI_services/src/pocketbase_client.py#L43-L223)
- [FastAPI_services/src/chat_session.py:44-176](file://FastAPI_services/src/chat_session.py#L44-L176)

**Section sources**
- [pb_public/js/api.js:26-101](file://pb_public/js/api.js#L26-L101)
- [FastAPI_services/src/pocketbase_client.py:97-137](file://FastAPI_services/src/pocketbase_client.py#L97-L137)
- [FastAPI_services/src/chat_session.py:85-127](file://FastAPI_services/src/chat_session.py#L85-L127)

### Chat System
- Non-streaming `/chat` and streaming `/v1/chat/completions` endpoints accept messages, images, and RAG options.
- `ChatSession` persists the user turn, builds the system prompt (optionally grounded with RAG), calls the selected LLM, and persists the assistant reply.
- Streaming responses are delivered as Server-Sent Events to the browser.

```mermaid
flowchart TD
Start([Receive Chat Request]) --> Validate["Validate provider and model"]
Validate --> ProviderCheck{"provider == 'online'?"}
ProviderCheck --> |Yes| UseOR["Use OpenRouterClient"]
ProviderCheck --> |No| UseLocal["Use llama_runtime.ensure_model"]
UseOR --> Generate["Generate reply (stream or non-stream)"]
UseLocal --> Generate
Generate --> Persist["Persist assistant reply"]
Persist --> End([Return response])
```

**Diagram sources**
- [FastAPI_services/main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [FastAPI_services/src/chat_session.py:131-176](file://FastAPI_services/src/chat_session.py#L131-L176)
- [FastAPI_services/src/openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [FastAPI_services/src/llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)

**Section sources**
- [FastAPI_services/main.py:358-371](file://FastAPI_services/main.py#L358-L371)
- [FastAPI_services/main.py:460-471](file://FastAPI_services/main.py#L460-L471)
- [FastAPI_services/src/chat_session.py:177-216](file://FastAPI_services/src/chat_session.py#L177-L216)

### Knowledge Base Operations
- Documents are created with company and topic tags. After chunking and embedding, the document is marked processed.
- Embeddings are stored per chunk with metadata including provider and model.
- Deletion removes both document records and their associated embeddings when permissions allow.

```mermaid
flowchart TD
Upload["Upload document"] --> Extract["Extract text (OCR if needed)"]
Extract --> Chunk["Split into overlapping chunks"]
Chunk --> Embed["Embed chunks in batches"]
Embed --> Store["Store embeddings in PocketBase"]
Store --> Mark["Mark document processed"]
Mark --> Ready["Knowledge base ready for RAG"]
```

**Diagram sources**
- [FastAPI_services/src/pocketbase_client.py:453-551](file://FastAPI_services/src/pocketbase_client.py#L453-L551)
- [FastAPI_services/src/pocketbase_client.py:595-635](file://FastAPI_services/src/pocketbase_client.py#L595-L635)
- [FastAPI_services/src/pocketbase_client.py:724-774](file://FastAPI_services/src/pocketbase_client.py#L724-L774)

**Section sources**
- [README.md:137-146](file://README.md#L137-L146)
- [FastAPI_services/src/pocketbase_client.py:553-590](file://FastAPI_services/src/pocketbase_client.py#L553-L590)

### RAG Engine
- `RAG` loads candidate chunks scoped by company/topic/user, ensures all chunks use the same embedding configuration, embeds the query, ranks by cosine similarity, and returns top-k hits.
- If retrieval fails or returns no usable context, chat refuses to answer ungrounded.

```mermaid
flowchart TD
Load["Load embeddings (company/topic/user)"] --> Check{"Chunks loaded?"}
Check --> |No| Error["Raise RAGError"]
Check --> |Yes| Config["Validate embedding config"]
Config --> EmbedQuery["Embed query"]
EmbedQuery --> Rank["Compute cosine similarity"]
Rank --> TopK["Return top_k hits"]
```

**Diagram sources**
- [FastAPI_services/src/rag.py:71-115](file://FastAPI_services/src/rag.py#L71-L115)
- [FastAPI_services/src/rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [FastAPI_services/src/rag.py:215-229](file://FastAPI_services/src/rag.py#L215-L229)

**Section sources**
- [FastAPI_services/src/rag.py:35-69](file://FastAPI_services/src/rag.py#L35-L69)
- [FastAPI_services/src/rag.py:192-213](file://FastAPI_services/src/rag.py#L192-L213)

### Model Management
- Online models: OpenRouter key management, active key selection, and model/embedding model validation against OpenRouter’s catalog.
- Local models: GGUF files are added to the catalog; `ensure_model` starts or switches llama-server on demand.
- Local embeddings: Hugging Face sentence-transformer models are listed, enabled/disabled, and cached locally.

```mermaid
classDiagram
class OpenRouterClient {
+generate(messages) string
+stream_deltas(messages) Iterator~string~
+embed(texts) list[]float~~
}
class LocalEmbeddingClient {
+embedding_model : string
+embed(texts) list[]float~~
}
class LlamaRuntime {
+ensure_model(model_path, mmproj_path) LlamaClient
+stop_runtime() void
}
OpenRouterClient <.. ChatSession : "optional provider"
LocalEmbeddingClient <.. RAG : "embedding provider"
LlamaRuntime <.. ChatSession : "local provider"
```

**Diagram sources**
- [FastAPI_services/src/openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [FastAPI_services/src/local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [FastAPI_services/src/llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)

**Section sources**
- [FastAPI_services/main.py:548-674](file://FastAPI_services/main.py#L548-L674)
- [FastAPI_services/main.py:677-780](file://FastAPI_services/main.py#L677-L780)
- [FastAPI_services/src/local_embedding_client.py:52-147](file://FastAPI_services/src/local_embedding_client.py#L52-L147)

### Web Frontend Integration
- The login page authenticates users via PocketBase and redirects to the chat page.
- Shared JS utilities send requests to FastAPI with the PocketBase JWT and handle streaming responses.
- Knowledge base pages list documents and trigger builds through FastAPI.

```mermaid
sequenceDiagram
participant UI as "index.html / chat.html"
participant JS as "api.js"
participant PB as "PocketBase"
participant API as "FastAPI"
UI->>JS : User submits credentials
JS->>PB : authWithPassword()
PB-->>JS : JWT
JS->>API : POST /v1/chat/completions (Bearer JWT)
API-->>JS : SSE deltas
JS->>PB : Save chathistory rows
```

**Diagram sources**
- [pb_public/index.html:1-77](file://pb_public/index.html#L1-L77)
- [pb_public/js/api.js:103-131](file://pb_public/js/api.js#L103-L131)
- [pb_public/js/api.js:215-361](file://pb_public/js/api.js#L215-L361)

**Section sources**
- [pb_public/js/api.js:137-212](file://pb_public/js/api.js#L137-L212)
- [pb_public/js/api.js:501-525](file://pb_public/js/api.js#L501-L525)

## Dependency Analysis
- FastAPI depends on:
  - `ChatSession` for conversation orchestration.
  - `RAG` for retrieval.
  - `OpenRouterClient` for online chat and embeddings.
  - `LocalEmbeddingClient` for local embeddings.
  - `llama_runtime` for local model lifecycle.
  - `PocketBaseClient` for persistence.
- Frontend depends on:
  - PocketBase JS SDK for auth and collections.
  - FastAPI endpoints for AI operations.

```mermaid
graph LR
Main["main.py"] --> ChatSession["chat_session.py"]
Main --> RAG["rag.py"]
Main --> OR["openrouter_client.py"]
Main --> LE["local_embedding_client.py"]
Main --> LR["llama_runtime.py"]
Main --> PBC["pocketbase_client.py"]
Frontend["pb_public/js/api.js"] --> Main
Frontend --> PBC
```

**Diagram sources**
- [FastAPI_services/main.py:34-60](file://FastAPI_services/main.py#L34-L60)
- [pb_public/js/api.js:1-10](file://pb_public/js/api.js#L1-L10)

**Section sources**
- [FastAPI_services/main.py:34-60](file://FastAPI_services/main.py#L34-L60)
- [pb_public/js/api.js:103-131](file://pb_public/js/api.js#L103-L131)

## Performance Considerations
- Similarity search is computed in Python over pre-filtered candidates because PocketBase has no native vector index. Keep company/topic filters tight to minimize memory and CPU usage.
- Local chat models run on CPU unless llama.cpp is rebuilt with GPU support. Prefer smaller instruct GGUF models (e.g., 0.4–1.1 GB) for reasonable latency.
- Embedding batching reduces network round-trips for online providers and improves throughput for local models.
- Streaming responses reduce perceived latency for long answers.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- Missing OPENROUTER_API_KEY: FastAPI raises an internal error directing users to add the key under Settings → Online models.
- Company mismatch: Access to knowledge bases requires the user’s company to match the document’s company exactly.
- RAG failures: If retrieval fails or returns no usable context, chat refuses to answer ungrounded. Verify embeddings exist and List rules hide rows correctly.
- Delete permission issues: Deleting processed documents requires permission to list and delete embedding chunks unless cascade deletes are configured.

**Section sources**
- [FastAPI_services/main.py:173-180](file://FastAPI_services/main.py#L173-L180)
- [FastAPI_services/main.py:333-352](file://FastAPI_services/main.py#L333-L352)
- [FastAPI_services/src/rag.py:155-166](file://FastAPI_services/src/rag.py#L155-L166)
- [README.md:362-410](file://README.md#L362-L410)

## Conclusion
DjamAI PocketBase App V1 delivers a secure, extensible enterprise AI chat assistant with RAG, multi-model support, and company-scoped knowledge bases. Its modular design isolates authentication, chat orchestration, retrieval, and model lifecycles, enabling straightforward integration of new providers and frontends. With careful configuration of models, embeddings, and PocketBase API rules, teams can deploy a robust, auditable AI assistant tailored to organizational needs.

[No sources needed since this section summarizes without analyzing specific files]
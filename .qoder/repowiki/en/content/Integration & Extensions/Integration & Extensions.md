# Integration & Extensions

<cite>
**Referenced Files in This Document**
- [README.md](file://README.md)
- [main.py](file://FastAPI_services/main.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [local_models_catalog.py](file://FastAPI_services/src/local_models_catalog.py)
- [prompts.json](file://FastAPI_services/prompts.json)
- [no-cache.pb.js](file://pb_hooks/no-cache.pb.js)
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
10. [Appendices](#appendices)

## Introduction
This document explains how to integrate and extend the DjamAI PocketBase App V1 system. It covers:
- External service integrations for OpenRouter online models, local Sentence Transformers embeddings, and llama.cpp GGUF chat models.
- The plugin-style embedding provider strategy, chat model protocol, and storage abstraction.
- Extension mechanisms for prompts, dynamic model registration, middleware, and PocketBase hooks.
- Step-by-step guides for adding models, implementing custom embedding providers, and extending the API.
- Best practices for compatibility and performance when adding extensions.

The FastAPI sidecar handles chat, retrieval, and knowledge-base ingestion. PocketBase provides authentication, sessions, documents, and embeddings. Local models run through a managed llama-server process, while online models are routed through OpenRouter.

## Project Structure
The application consists of:
- A static web UI served by PocketBase under `pb_public`.
- A FastAPI AI service under `FastAPI_services` that implements chat, RAG, and model management.
- Local model artifacts and catalogs under `Local_llm`.
- PocketBase JS hooks under `pb_hooks`.

```mermaid
graph TB
Browser["Browser"]
PB["PocketBase :8090<br/>Auth + UI + Collections"]
FA["FastAPI :8001<br/>Chat / Retrieve / Build"]
OR["OpenRouter API<br/>Online chat + embeddings"]
ST["Sentence Transformers<br/>Local embeddings"]
LLAMA["llama-server<br/>Local GGUF chat"]
Browser --> PB
Browser --> FA
FA --> PB
FA --> OR
FA --> ST
FA --> LLAMA
```

**Diagram sources**
- [README.md:68-86](file://README.md#L68-L86)
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)

**Section sources**
- [README.md:68-122](file://README.md#L68-L122)
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)

## Core Components
- Chat orchestration: `ChatSession` manages conversation lifecycle, persistence, and optional RAG grounding.
- Embedding providers: `EmbeddingClient` is a protocol implemented by `LocalEmbeddingClient` and `OpenRouterClient.embed`.
- Storage backend: `PocketBaseClient` abstracts user auth, chat history, documents, and embeddings.
- Retrieval: `RAG` loads chunks, embeds queries, ranks by cosine similarity, and returns context.
- Ingestion: `VectorStore` extracts text, chunks, embeds, and persists results with metadata.
- Online models: `OpenRouterClient` sends chat-completions and embeddings requests.
- Local models: `llama_runtime` manages a process-wide llama-server instance and returns a compatible client.
- Model catalog: `local_models_catalog` manages GGUF files, visibility, and mmproj projectors.

**Section sources**
- [chat_session.py:37-76](file://FastAPI_services/src/chat_session.py#L37-L76)
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [pocketbase_client.py:43-61](file://FastAPI_services/src/pocketbase_client.py#L43-L61)
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [local_models_catalog.py:158-202](file://FastAPI_services/src/local_models_catalog.py#L158-L202)

## Architecture Overview
The FastAPI app wires together providers and storage:
- Routes validate input, enforce company scoping, and select the chat or embedding provider.
- Chat routes build messages, optionally retrieve knowledge-base context, and stream or return replies.
- Knowledge-base build routes ingest documents, chunk them, embed them, and persist vectors tagged by company/topic/user.
- Settings routes manage OpenRouter keys, models, and local embedding models.

```mermaid
sequenceDiagram
participant Client as "Browser"
participant API as "FastAPI main.py"
participant Session as "ChatSession"
participant RAG as "RAG"
participant Store as "PocketBaseClient"
participant LLM as "OpenRouterClient or LlamaClient"
Client->>API : POST /v1/chat/completions
API->>API : Validate auth, provider, company
API->>Session : begin_turn(user_input)
Session->>Store : save_message(user, session, role, message)
Session->>Session : build system content (with RAG if enabled)
alt RAG enabled
Session->>RAG : retrieve_context(query, k)
RAG->>Store : load_embeddings(company, topic, user)
RAG->>LLM : embed([query])
LLM-->>RAG : query vector
RAG-->>Session : top-k context
end
Session->>LLM : generate(system + history + user)
LLM-->>Session : reply
Session->>Store : save_message(assistant, reply)
API-->>Client : stream or final reply
```

**Diagram sources**
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [chat_session.py:177-215](file://FastAPI_services/src/chat_session.py#L177-L215)
- [rag.py:139-229](file://FastAPI_services/src/rag.py#L139-L229)
- [pocketbase_client.py:236-287](file://FastAPI_services/src/pocketbase_client.py#L236-L287)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)

## Detailed Component Analysis

### OpenRouter Online Models
- Purpose: Provide online chat completions and embeddings via OpenRouter’s OpenAI-compatible endpoints.
- Key behaviors:
  - Headers include authorization and usage tracking from `.env`.
  - Non-streaming `generate` returns assistant text.
  - Streaming `stream_deltas` yields incremental tokens.
  - `embed` creates vectors using the configured embedding model.

```mermaid
classDiagram
class OpenRouterClient {
+string model
+float temperature
+int max_tokens
+string embedding_model
+generate(messages, sampling) string
+stream_deltas(messages, sampling) Iterator~string~
+embed(texts) list[]float~~
-_headers() dict
-_chat_body(messages, stream, sampling) dict
}
```

**Diagram sources**
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)

**Section sources**
- [openrouter_client.py:47-62](file://FastAPI_services/src/openrouter_client.py#L47-L62)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)

### Local Embedding Providers
- Purpose: Provide local embeddings using Sentence Transformers with a pluggable catalog.
- Key behaviors:
  - `EmbeddingClient` defines the common interface.
  - `LocalEmbeddingClient` caches models and encodes batches into vectors.
  - Catalog functions manage available models, enable/disable flags, and add/remove entries.
  - First use downloads and caches the model under `Local_llm/<directory>`.

```mermaid
classDiagram
class EmbeddingClient {
<<protocol>>
+string embedding_model
+embed(texts) list[]float~~
}
class LocalEmbeddingClient {
+string embedding_provider
+string embedding_model
+embed(texts) list[]float~~
}
class EmbeddingCatalog {
+load_embedding_catalog() list
+save_embedding_catalog(models) void
+add_embedding_model(model_id, label) list
+set_embedding_enabled(model_id, enabled) list
+delete_embedding_model(model_id) list
+public_embedding_models() list
+embedding_model_info(model_id) dict
}
EmbeddingClient <|.. LocalEmbeddingClient
```

**Diagram sources**
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [local_embedding_client.py:52-147](file://FastAPI_services/src/local_embedding_client.py#L52-L147)

**Section sources**
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [local_embedding_client.py:52-147](file://FastAPI_services/src/local_embedding_client.py#L52-L147)
- [local_embedding_client.py:154-177](file://FastAPI_services/src/local_embedding_client.py#L154-L177)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)

### llama.cpp Runtime for Local GGUF Models
- Purpose: Start, switch, and reuse a llama-server process for local chat models.
- Key behaviors:
  - `ensure_model` validates paths, builds config, starts or restarts the server when needed, and returns a compatible client.
  - Process-wide manager tracks loaded model and projector; shutdown stops the runtime.
  - Chat route validation checks catalog entry, file existence, and optional vision projector.

```mermaid
flowchart TD
Start(["ensure_model(model_path, mmproj_path)"]) --> Validate["Resolve and validate paths"]
Validate --> NeedStart{"Manager exists?<br/>Model changed?<br/>Reachable?"}
NeedStart --> |No| SyncConfig["Sync manager config"]
NeedStart --> |Yes| StopPrev["Stop previous manager"]
StopPrev --> StartNew["Create LlamaServerManager(config)"]
StartNew --> StartOK{"Started successfully?"}
StartOK --> |No| RaiseError["Raise LlamaServerError"]
StartOK --> |Yes| TrackLoaded["Track loaded model/mmproj"]
SyncConfig --> ReturnClient["Return LlamaClient.from_config"]
TrackLoaded --> ReturnClient
RaiseError --> End(["Exit"])
ReturnClient --> End
```

**Diagram sources**
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_runtime.py:94-107](file://FastAPI_services/src/llama_runtime.py#L94-L107)

**Section sources**
- [llama_runtime.py:22-34](file://FastAPI_services/src/llama_runtime.py#L22-L34)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_runtime.py:94-107](file://FastAPI_services/src/llama_runtime.py#L94-L107)

### Storage Backend Abstraction
- Purpose: Isolate PocketBase interactions behind a typed client.
- Key behaviors:
  - Authentication via password or JWT token refresh.
  - Chat session CRUD and listing.
  - Document creation, processing flag updates, and listing.
  - Embedding batch save/load and metadata-only listing.
  - Scope filters for company/topic/user isolation.

```mermaid
classDiagram
class PocketBaseClient {
+login(email, password) dict
+authenticate_with_token(token) dict
+create_user(...) dict
+get_user() dict
+logout() void
+is_logged_in bool
+save_message(user_id, session_id, role, message, session_name) dict
+load_chat_history(user_id, session_id) list
+list_sessions(user_id) list
+get_session_name(user_id, session_id) string
+delete_session(session_id) int
+clear_history(session_id) int
+create_document(...) dict
+mark_document_processed(document_id, processed) dict
+list_documents(...) list
+save_embeddings(rows) int
+load_embeddings(...) list
+list_embedding_metadata(company, topic) list
+delete_embeddings_for_document(document_id) int
}
```

**Diagram sources**
- [pocketbase_client.py:43-61](file://FastAPI_services/src/pocketbase_client.py#L43-L61)
- [pocketbase_client.py:66-137](file://FastAPI_services/src/pocketbase_client.py#L66-L137)
- [pocketbase_client.py:236-287](file://FastAPI_services/src/pocketbase_client.py#L236-L287)
- [pocketbase_client.py:453-551](file://FastAPI_services/src/pocketbase_client.py#L453-L551)
- [pocketbase_client.py:595-722](file://FastAPI_services/src/pocketbase_client.py#L595-L722)

**Section sources**
- [pocketbase_client.py:43-61](file://FastAPI_services/src/pocketbase_client.py#L43-L61)
- [pocketbase_client.py:66-137](file://FastAPI_services/src/pocketbase_client.py#L66-L137)
- [pocketbase_client.py:236-287](file://FastAPI_services/src/pocketbase_client.py#L236-L287)
- [pocketbase_client.py:453-551](file://FastAPI_services/src/pocketbase_client.py#L453-L551)
- [pocketbase_client.py:595-722](file://FastAPI_services/src/pocketbase_client.py#L595-L722)

### Chat Orchestration and RAG
- Purpose: Manage conversation memory, inject RAG context, and call the selected LLM.
- Key behaviors:
  - `ChatSession` persists user turns, builds system content, calls LLM, and persists assistant replies.
  - Optional RAG retrieves knowledge-base context per turn and fails loudly if no usable context is found.
  - `RAG` loads chunks, enforces single embedding model per knowledge base, embeds queries, and ranks hits.

```mermaid
flowchart TD
Begin(["ChatSession.chat(user_input)"]) --> PersistUser["Persist user message"]
PersistUser --> BuildSystem["Build system content"]
BuildSystem --> HasRAG{"RAG enabled?"}
HasRAG --> |No| CallLLM["Call LLM.generate(system + history + user)"]
HasRAG --> |Yes| Retrieve["RAG.retrieve_context(query, k)"]
Retrieve --> ContextOK{"Context non-empty?"}
ContextOK --> |No| FailRAG["Raise RAGError"]
ContextOK --> |Yes| AppendContext["Append context to system content"]
AppendContext --> CallLLM
CallLLM --> PersistAssistant["Persist assistant reply"]
PersistAssistant --> End(["Return reply"])
FailRAG --> End
```

**Diagram sources**
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [rag.py:139-229](file://FastAPI_services/src/rag.py#L139-L229)

**Section sources**
- [chat_session.py:37-76](file://FastAPI_services/src/chat_session.py#L37-L76)
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [rag.py:139-229](file://FastAPI_services/src/rag.py#L139-L229)

### Knowledge Base Ingestion
- Purpose: Extract text from multiple formats, chunk by tokens, embed in batches, and persist with metadata.
- Key behaviors:
  - Supports PDF, DOCX, TXT, JSON, XLSX, XLS, and images via OCR.
  - Token-based chunking uses tiktoken with configurable size and overlap.
  - Embeddings are stored with provider/model tags for later matching.
  - Documents are marked processed only after successful embedding and persistence.

```mermaid
flowchart TD
Start(["build_and_store(source_path, user_id, company, topic)"]) --> Resolve["Resolve file(s)"]
Resolve --> Extract["_extract_file(file)"]
Extract --> Chunks["chunk_text(doc)"]
Chunks --> Embed["embed_chunks(chunks)"]
Embed --> SaveDoc["create_document(user_id, company, topic, title, file_path?)"]
SaveDoc --> SaveEmbeddings["save_embeddings(rows with metadata)"]
SaveEmbeddings --> MarkProcessed["mark_document_processed(document_id)"]
MarkProcessed --> Summary["Return summary"]
Summary --> End(["Done"])
```

**Diagram sources**
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [vector_store.py:377-430](file://FastAPI_services/src/vector_store.py#L377-L430)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)

**Section sources**
- [vector_store.py:36-108](file://FastAPI_services/src/vector_store.py#L36-L108)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [vector_store.py:377-430](file://FastAPI_services/src/vector_store.py#L377-L430)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)

### Prompt System
- Purpose: Centralize chat wording and image OCR instructions outside environment variables.
- Key behaviors:
  - Prompts are read from `prompts.json` on each request.
  - System prompt applies to all chat turns; image OCR prompt is appended after Tesseract reads an attached image.
  - Errors reading or parsing the file surface as internal server errors.

**Section sources**
- [main.py:301-327](file://FastAPI_services/main.py#L301-L327)
- [prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)

### Model Catalog and Dynamic Registration
- Purpose: Manage local GGUF models, visibility, and optional vision projectors.
- Key behaviors:
  - Catalog persisted under `Local_llm/models.json`.
  - Sanitizes filenames and protects against path traversal.
  - Lists visible models for chat picker and full settings view.
  - Adds, updates, sets/clears mmproj, and deletes models safely.

**Section sources**
- [local_models_catalog.py:23-44](file://FastAPI_services/src/local_models_catalog.py#L23-L44)
- [local_models_catalog.py:47-108](file://FastAPI_services/src/local_models_catalog.py#L47-L108)
- [local_models_catalog.py:110-147](file://FastAPI_services/src/local_models_catalog.py#L110-L147)
- [local_models_catalog.py:158-202](file://FastAPI_services/src/local_models_catalog.py#L158-L202)
- [local_models_catalog.py:212-319](file://FastAPI_services/src/local_models_catalog.py#L212-L319)
- [local_models_catalog.py:322-389](file://FastAPI_services/src/local_models_catalog.py#L322-L389)

## Dependency Analysis
The FastAPI layer composes components through dependency injection:
- Routes depend on `ChatSession`, `RAG`, `VectorStore`, `OpenRouterClient`, `LocalEmbeddingClient`, and `llama_runtime`.
- `ChatSession` depends on `PocketBaseClient` and any `ChatLLM` implementation.
- `RAG` depends on `PocketBaseClient` and an `EmbeddingClientFactory` or `OpenRouterClient`.
- `VectorStore` depends on `PocketBaseClient` and an `EmbeddingClient`.

```mermaid
graph TB
Main["main.py routes"]
Session["ChatSession"]
RAG["RAG"]
VS["VectorStore"]
PB["PocketBaseClient"]
ORC["OpenRouterClient"]
LEC["LocalEmbeddingClient"]
LR["llama_runtime"]
LMC["local_models_catalog"]
Main --> Session
Main --> RAG
Main --> VS
Main --> ORC
Main --> LEC
Main --> LR
Main --> LMC
Session --> PB
Session --> ORC
RAG --> PB
RAG --> ORC
RAG --> LEC
VS --> PB
VS --> LEC
LR --> LMC
```

**Diagram sources**
- [main.py:34-60](file://FastAPI_services/main.py#L34-L60)
- [chat_session.py:47-76](file://FastAPI_services/src/chat_session.py#L47-L76)
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [local_models_catalog.py:158-202](file://FastAPI_services/src/local_models_catalog.py#L158-L202)

**Section sources**
- [main.py:34-60](file://FastAPI_services/main.py#L34-L60)
- [chat_session.py:47-76](file://FastAPI_services/src/chat_session.py#L47-L76)
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [local_models_catalog.py:158-202](file://FastAPI_services/src/local_models_catalog.py#L158-L202)

## Performance Considerations
- Embedding batching: `VectorStore.embed_chunks` batches texts to reduce API round-trips. Tune `batch_size` based on provider limits and memory.
- Token-based chunking: Use `chunk_size` and `chunk_overlap` to balance context continuity and vector count. Defaults are 1,000 tokens with 200-token overlap.
- Local embedding cache: `LocalEmbeddingClient._load_model` caches Sentence Transformers instances; avoid frequent reloads by reusing clients.
- llama-server lifecycle: `llama_runtime.ensure_model` avoids restarting when the same model and projector are already running. Switching models triggers a controlled restart.
- Retrieval scope: Pre-filter by company/topic/user to keep candidate sets small before computing cosine similarity in Python.
- CORS and origins: Derive allowed origins from `POCKETBASE_URL` and loopback aliases; avoid wildcard patterns.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- Missing OpenRouter key:
  - Symptom: Requests fail with a missing key error.
  - Action: Add or activate a key via Settings → Online models; ensure `OPENROUTER_API_KEY` is set.
- Invalid or unlisted OpenRouter model:
  - Symptom: Saving a model id fails during availability check.
  - Action: Verify the id exists on OpenRouter and matches the active key’s permissions.
- Local embedding model not found:
  - Symptom: “Unsupported local embedding model” error.
  - Action: Add the model id to the embedding catalog and ensure it is enabled.
- RAG returns no context:
  - Symptom: “RAG returned no usable context.”
  - Action: Confirm embeddings exist for the company/topic and that List rules allow access; rebuild the knowledge base with a single embedding model.
- PocketBase API rule issues:
  - Symptom: Deletion returns 404 or KB browse shows documents but zero embeddings.
  - Action: Ensure both `documents` and `embeddings` have company-scoped List/View and Update/Delete rules; verify users share the exact company string.
- Tesseract OCR failures:
  - Symptom: OCR errors or empty extracted text.
  - Action: Install Tesseract and language packs; ensure images are legible and within supported formats.
- llama-server startup failure:
  - Symptom: “Failed to start local model.”
  - Action: Check GGUF filename, path safety, and whether the file exists; ensure ports and resources are available.

**Section sources**
- [main.py:173-185](file://FastAPI_services/main.py#L173-L185)
- [main.py:591-631](file://FastAPI_services/main.py#L591-L631)
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [local_embedding_client.py:102-147](file://FastAPI_services/src/local_embedding_client.py#L102-L147)
- [rag.py:155-190](file://FastAPI_services/src/rag.py#L155-L190)
- [vector_store.py:36-108](file://FastAPI_services/src/vector_store.py#L36-L108)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)

## Conclusion
The DjamAI PocketBase App V1 integrates online and local AI services through a modular FastAPI sidecar. Its design separates concerns across chat orchestration, embedding strategies, storage abstraction, retrieval, ingestion, and model catalogs. Extensions should follow existing protocols and factory patterns to maintain compatibility. Careful configuration, scoping, and caching will preserve performance and reliability as new models and providers are added.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Step-by-Step Guides

#### Adding a New Online Chat Model
1. Obtain a valid OpenRouter API key and set it in Settings → Online models.
2. Confirm the model id is listed by the OpenRouter API.
3. Save the chat model id via the settings endpoint; the service validates availability and writes it to `.env`.
4. Select the model in the chat UI; streaming replies are delivered through `/v1/chat/completions`.

**Section sources**
- [main.py:548-574](file://FastAPI_services/main.py#L548-L574)
- [main.py:577-631](file://FastAPI_services/main.py#L577-L631)
- [main.py:634-674](file://FastAPI_services/main.py#L634-L674)

#### Adding a New Local GGUF Model
1. Place a single-file instruct GGUF under `Local_llm/`.
2. Upload the model via Settings → Installed local models; the catalog saves the entry and file.
3. Optionally attach an mmproj projector for vision-capable models.
4. Enable the model in Settings; the chat picker lists it if enabled.
5. On first use, `llama_runtime.ensure_model` starts or switches the llama-server process.

**Section sources**
- [local_models_catalog.py:212-246](file://FastAPI_services/src/local_models_catalog.py#L212-L246)
- [local_models_catalog.py:281-319](file://FastAPI_services/src/local_models_catalog.py#L281-L319)
- [local_models_catalog.py:158-202](file://FastAPI_services/src/local_models_catalog.py#L158-L202)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)

#### Implementing a Custom Embedding Provider
1. Implement the `EmbeddingClient` protocol with `embedding_model` and `embed(texts) -> list[list[float]]`.
2. Register the provider in the embedding catalog or expose it through a factory used by `RAG`.
3. Ensure metadata includes `embedding_provider` and `embedding_model` so retrieval selects the correct client.
4. Test batch encoding and shape normalization to match expected output dimensions.

**Section sources**
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [rag.py:198-213](file://FastAPI_services/src/rag.py#L198-L213)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)

#### Extending the API With Middleware
1. Add FastAPI middleware in `main.py` for cross-cutting concerns such as logging, rate limiting, or request tracing.
2. Keep CORS strict by deriving origins from `POCKETBASE_URL` and explicit `CORS_ORIGINS`; avoid wildcards.
3. Use lifespan handlers to initialize or clean up global resources like the llama-server runtime.

**Section sources**
- [main.py:71-86](file://FastAPI_services/main.py#L71-L86)
- [main.py:88-116](file://FastAPI_services/main.py#L88-L116)

#### Using PocketBase Hooks
- The `no-cache.pb.js` hook disables browser caching for static assets except `/api/` and `/_/`, preventing stale frontend execution when another project reuses the same origin.

**Section sources**
- [no-cache.pb.js:1-15](file://pb_hooks/no-cache.pb.js#L1-L15)

### Best Practices for Compatibility and Performance
- Keep provider interfaces stable: implement `ChatLLM` and `EmbeddingClient` contracts rather than calling external SDKs directly in business logic.
- Validate inputs early: reject invalid model ids, missing keys, and unsafe paths before invoking network or filesystem operations.
- Scope data rigorously: always filter by company/topic/user and enforce PocketBase API rules consistently.
- Cache where safe: reuse embedding models and llama-server instances; clear caches only when necessary.
- Log failures clearly: wrap network and I/O errors with descriptive messages to aid troubleshooting.
- Restart services after configuration changes: prompts and `.env` values require a service restart unless auto-reload is explicitly enabled.

[No sources needed since this section provides general guidance]
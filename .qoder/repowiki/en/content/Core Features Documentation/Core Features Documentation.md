# Core Features Documentation

<cite>
**Referenced Files in This Document**
- [README.md](file://README.md)
- [start_pocketbase_app.sh](file://start_pocketbase_app.sh)
- [FastAPI_services/main.py](file://FastAPI_services/main.py)
- [FastAPI_services/deps.py](file://FastAPI_services/deps.py)
- [FastAPI_services/prompts.json](file://FastAPI_services/prompts.json)
- [FastAPI_services/src/chat_session.py](file://FastAPI_services/src/chat_session.py)
- [FastAPI_services/src/rag.py](file://FastAPI_services/src/rag.py)
- [FastAPI_services/src/vector_store.py](file://FastAPI_services/src/vector_store.py)
- [FastAPI_services/src/pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [FastAPI_services/src/openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [FastAPI_services/src/local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [pb_public/js/api.js](file://pb_public/js/api.js)
- [pb_public/js/chat.js](file://pb_public/js/chat.js)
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
DjamAI PocketBase App V1 is a self-contained AI chat application with optional knowledge-base retrieval. The browser serves from PocketBase, while a FastAPI sidecar handles chat, retrieval, and knowledge-base ingestion. Users authenticate through PocketBase, choose an online or local language model, optionally ground answers using a company-scoped knowledge base, and persist conversation history. Knowledge bases are built by extracting text, chunking documents, embedding chunks, and storing vectors alongside metadata for cosine similarity search at query time.

## Project Structure
The project consists of:
- A static web UI served by PocketBase under `pb_public/`.
- A FastAPI service under `FastAPI_services/` that implements chat, RAG, and settings endpoints.
- Local model and embedding configuration under `Local_llm/`.
- A launcher script that starts both services and writes runtime configuration.

```mermaid
graph TB
Browser["Browser"] --> PB["PocketBase<br/>Static UI + Auth + Collections"]
Browser --> API["FastAPI Service<br/>Chat / Retrieve / Build / Settings"]
API --> PB
API --> OR["OpenRouter<br/>Online Chat + Embeddings"]
API --> LLM["llama-server<br/>Local GGUF Chat"]
API --> ST["Sentence Transformers<br/>Local Embeddings"]
```

**Diagram sources**
- [start_pocketbase_app.sh:138-183](file://start_pocketbase_app.sh#L138-L183)
- [FastAPI_services/main.py:81-116](file://FastAPI_services/main.py#L81-L116)

**Section sources**
- [README.md:68-122](file://README.md#L68-L122)
- [start_pocketbase_app.sh:1-196](file://start_pocketbase_app.sh#L1-L196)

## Core Components
- Authentication and session management: PocketBase users, JWT forwarding, and per-user chat history.
- Chat system: non-streaming and streaming endpoints, image OCR, prompt injection, and message persistence.
- Knowledge base: document ingestion, token-based chunking, embedding, and vector storage.
- RAG engine: cosine similarity retrieval over stored embeddings with context injection into the system prompt.
- Model management: online OpenRouter models and local GGUF models with on-demand server lifecycle.
- Settings: OpenRouter keys, model selection, local embedding catalog, and profile updates.

Key implementation highlights:
- FastAPI routes validate authentication via a Bearer PocketBase JWT and delegate work to domain classes.
- `ChatSession` orchestrates history, retrieval, and LLM calls.
- `RAG` loads scoped embeddings, embeds queries, ranks hits, and returns context strings.
- `VectorStore` extracts text, chunks, embeds, and persists rows tagged by company/topic/user.
- `PocketBaseClient` centralizes all database interactions.
- `OpenRouterClient` provides chat and embeddings; `LocalEmbeddingClient` provides offline embeddings.

**Section sources**
- [FastAPI_services/main.py:355-470](file://FastAPI_services/main.py#L355-L470)
- [FastAPI_services/src/chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [FastAPI_services/src/rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [FastAPI_services/src/vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)
- [FastAPI_services/src/pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)
- [FastAPI_services/src/openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [FastAPI_services/src/local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)

## Architecture Overview
The system uses a two-process architecture:
- PocketBase serves the UI, authenticates users, and stores collections (`users`, `chathistory`, `documents`, `embeddings`).
- FastAPI exposes REST endpoints, enforces CORS based on `POCKETBASE_URL`, validates the PocketBase JWT, and coordinates LLM providers and retrieval.

```mermaid
sequenceDiagram
participant U as "User"
participant PB as "PocketBase"
participant FE as "Frontend JS"
participant API as "FastAPI"
participant CS as "ChatSession"
participant R as "RAG"
participant L as "LLM Client"
U->>PB : Login (UI)
PB-->>FE : JWT token
U->>API : POST /v1/chat/completions (Bearer JWT)
API->>CS : begin_turn() + finish_turn()
CS->>R : retrieve_context(query)
R->>PB : load_embeddings(company/topic)
PB-->>R : chunks + vectors
R-->>CS : context string
CS->>L : generate(messages)
L-->>CS : reply
CS-->>API : reply
API-->>FE : SSE deltas
```

**Diagram sources**
- [FastAPI_services/main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [FastAPI_services/src/chat_session.py:177-216](file://FastAPI_services/src/chat_session.py#L177-L216)
- [FastAPI_services/src/rag.py:215-230](file://FastAPI_services/src/rag.py#L215-L230)
- [FastAPI_services/src/pocketbase_client.py:637-690](file://FastAPI_services/src/pocketbase_client.py#L637-L690)
- [FastAPI_services/src/openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)

## Detailed Component Analysis

### User Authentication and Session Management
- The frontend attaches the PocketBase JWT as `Authorization: Bearer <token>` for every AI request.
- FastAPI’s dependency extracts the token, authenticates against PocketBase, and returns an `AuthContext` containing the user record.
- Chat sessions are grouped by `session_id`; messages store `user`, `session_id`, `role`, and `message`. Display names are persisted alongside messages so sessions can be renamed.

```mermaid
classDiagram
class AuthContext {
+pb
+user_id
+user
}
class PocketBaseClient {
+authenticate_with_token(token) dict
+save_message(user_id, session_id, role, message) dict
+load_chat_history(user_id, session_id) list
+list_sessions(user_id) list
+get_session_name(user_id, session_id) str?
+clear_history(session_id) int
}
class ChatSession {
+start_new_session(user_id, session_name) str
+continue_session(user_id, session_id) list
+chat(user_input) str
+begin_turn(user_input) list
+finish_turn(answer) void
}
AuthContext --> PocketBaseClient : "uses"
ChatSession --> PocketBaseClient : "persists history"
```

**Diagram sources**
- [FastAPI_services/deps.py:15-61](file://FastAPI_services/deps.py#L15-L61)
- [FastAPI_services/src/pocketbase_client.py:97-137](file://FastAPI_services/src/pocketbase_client.py#L97-L137)
- [FastAPI_services/src/pocketbase_client.py:236-448](file://FastAPI_services/src/pocketbase_client.py#L236-L448)
- [FastAPI_services/src/chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)

Usage patterns:
- Frontend helper functions call `/models`, `/settings/*`, `/chat`, and `/retrieve` with the JWT attached.
- Session creation is client-side; the first assistant reply persists the display name.

**Section sources**
- [pb_public/js/api.js:94-131](file://pb_public/js/api.js#L94-L131)
- [pb_public/js/api.js:137-212](file://pb_public/js/api.js#L137-L212)
- [FastAPI_services/deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)
- [FastAPI_services/src/pocketbase_client.py:236-448](file://FastAPI_services/src/pocketbase_client.py#L236-L448)

### Chat System with Real-Time Streaming and Message Persistence
- Non-streaming endpoint: `POST /chat` returns a single reply.
- Streaming endpoint: `POST /v1/chat/completions` returns Server-Sent Events with delta content.
- Image attachments are decoded, OCR’d with Tesseract, and appended as text before calling the model.
- Prompts are loaded from `prompts.json`; the image OCR prompt is appended only for image turns.

```mermaid
flowchart TD
Start(["Receive chat request"]) --> Validate["Validate provider and model"]
Validate --> |local| CheckLocal["Resolve GGUF path and mmproj"]
Validate --> |online| UseOR["Use OpenRouterClient"]
CheckLocal --> EnsureModel["Ensure llama-server running"]
EnsureModel --> BuildPayload["Build system + history + user payload"]
UseOR --> BuildPayload
BuildPayload --> Stream{"Stream?"}
Stream --> |Yes| SSE["SSE deltas to browser"]
Stream --> |No| Reply["Return full reply"]
SSE --> Persist["Persist user + assistant messages"]
Reply --> Persist
Persist --> End(["Done"])
```

**Diagram sources**
- [FastAPI_services/main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [FastAPI_services/main.py:473-506](file://FastAPI_services/main.py#L473-L506)
- [FastAPI_services/src/chat_session.py:177-216](file://FastAPI_services/src/chat_session.py#L177-L216)

Parameters and behavior:
- `provider`: `"online"` or `"local"`.
- `local_model_id`: required when `provider` is `"local"`.
- `rag`, `company`, `topic`, `rag_top_k`: control retrieval scope and top-k.
- Image handling requires Tesseract; if no readable text is found, the request fails.

**Section sources**
- [FastAPI_services/main.py:358-470](file://FastAPI_services/main.py#L358-L470)
- [FastAPI_services/main.py:473-506](file://FastAPI_services/main.py#L473-L506)
- [FastAPI_services/prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)
- [FastAPI_services/src/vector_store.py:36-118](file://FastAPI_services/src/vector_store.py#L36-L118)

### Knowledge Base Management with Document Processing and Vector Storage
- Supported formats: PDF, DOCX, TXT, JSON, XLSX, XLS, and images. Scanned PDFs/images use OCR.
- Documents are chunked by tokens with overlap, embedded in batches, and stored in the `embeddings` collection with company/topic/user tags.
- After successful embedding, the owning `documents` row is marked `processed`.

```mermaid
flowchart TD
Ingest(["Upload file(s)"]) --> Extract["Extract text by format"]
Extract --> OCR{"Needs OCR?"}
OCR --> |Yes| DoOCR["Tesseract OCR"]
OCR --> |No| SkipOCR["Skip"]
DoOCR --> Chunk["Token-based chunking"]
SkipOCR --> Chunk
Chunk --> Embed["Batch embed chunks"]
Embed --> Store["Save embeddings + mark processed"]
Store --> Summary["Return summary"]
```

**Diagram sources**
- [FastAPI_services/src/vector_store.py:176-316](file://FastAPI_services/src/vector_store.py#L176-L316)
- [FastAPI_services/src/vector_store.py:377-430](file://FastAPI_services/src/vector_store.py#L377-L430)
- [FastAPI_services/src/vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)

Domain model notes:
- `documents` fields include `user`, `file`, `processed`, `company`, `topic`, `title`, `description`.
- `embeddings` fields include `document`, `user`, `company`, `topic`, `chunk_index`, `chunk_text`, `embedding`, `metadata`.

**Section sources**
- [FastAPI_services/src/vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)
- [FastAPI_services/src/pocketbase_client.py:453-551](file://FastAPI_services/src/pocketbase_client.py#L453-L551)
- [FastAPI_services/src/pocketbase_client.py:595-722](file://FastAPI_services/src/pocketbase_client.py#L595-L722)

### RAG Engine with Retrieval Algorithms and Context Injection
- Retrieval loads candidate chunks filtered by company/topic/user, embeds the query using the same provider/model recorded in chunk metadata, computes cosine similarity, and returns ranked hits.
- If multiple embedding models exist for the scope, retrieval rejects the query to avoid mixing incompatible vectors.
- On success, the top-k chunk texts are joined into a context string injected into the turn’s system prompt.

```mermaid
flowchart TD
Q(["Query text"]) --> Load["Load embeddings(company, topic, user)"]
Load --> Check{"Chunks present?"}
Check --> |No| Error["Raise RAGError"]
Check --> |Yes| Config["Detect embedding config from metadata"]
Config --> Same{"Single config?"}
Same --> |No| Error
Same --> |Yes| EmbedQ["Embed query"]
EmbedQ --> Rank["Cosine similarity ranking"]
Rank --> TopK["Select top-k"]
TopK --> Context["Join chunk texts"]
Context --> Inject["Inject into system prompt"]
```

**Diagram sources**
- [FastAPI_services/src/rag.py:139-230](file://FastAPI_services/src/rag.py#L139-L230)
- [FastAPI_services/src/chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)

Behavioral guarantees:
- Retrieval failures abort ungrounded chat rather than silently falling back.
- Empty context raises an error to prevent hallucination.

**Section sources**
- [FastAPI_services/src/rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [FastAPI_services/src/chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)

### Model Management Supporting Online and Local Models
- Online models: configured via OpenRouter key and model id; validated against the OpenRouter model list before saving.
- Local models: GGUF files uploaded through settings; the service resolves paths, checks enabled flags, and ensures `llama-server` is running.
- Vision capability is indicated by presence of an mmproj file.

```mermaid
classDiagram
class OpenRouterClient {
+model
+temperature
+max_tokens
+generate(messages) str
+stream_deltas(messages) Iterator[str]
+embed(texts) list[]float~~
}
class LocalEmbeddingClient {
+embedding_model
+embed(texts) list[]float~~
}
class ChatSession {
+llm
+system_prompt
+chat(user_input) str
}
OpenRouterClient <|.. ChatSession : "protocol"
LocalEmbeddingClient .. ChatSession : "used by RAG"
```

**Diagram sources**
- [FastAPI_services/src/openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [FastAPI_services/src/local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)
- [FastAPI_services/src/chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)

Configuration options:
- `OPENROUTER_MODEL`, `OPENROUTER_EMBEDDING_MODEL`, `OPENROUTER_API_KEY`.
- Local embedding catalog under `Local_llm/embedding_models.json`.
- Local GGUF catalog under `Local_llm/models.json`.

**Section sources**
- [FastAPI_services/main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [FastAPI_services/main.py:548-674](file://FastAPI_services/main.py#L548-L674)
- [FastAPI_services/src/local_embedding_client.py:52-147](file://FastAPI_services/src/local_embedding_client.py#L52-L147)

### Settings Configuration
- OpenRouter keys can be added, activated, and deleted; model ids are validated against the OpenRouter API before saving.
- Local embedding models can be searched, added, toggled, and removed; the active model is selected from the catalog.
- Profile updates write to the `users` collection and refresh the cached auth record.

Endpoints and behaviors:
- `GET /settings/openrouter`, `POST /settings/openrouter`, `DELETE /settings/openrouter/{key_id}`.
- `PUT /settings/openrouter/model` validates and writes `.env` keys.
- `GET /settings/local-embedding`, `PATCH /settings/local-embedding`, `DELETE /settings/local-embedding`.
- `GET /settings/models`, `POST /settings/models/local`, `PATCH /settings/models/local/{id}`, `DELETE /settings/models/local/{id}`.

**Section sources**
- [FastAPI_services/main.py:548-674](file://FastAPI_services/main.py#L548-L674)
- [FastAPI_services/main.py:677-780](file://FastAPI_services/main.py#L677-L780)
- [pb_public/js/api.js:386-499](file://pb_public/js/api.js#L386-L499)

## Dependency Analysis
High-level dependencies:
- `main.py` wires FastAPI routes to domain classes and clients.
- `deps.get_auth_context` validates the PocketBase JWT and constructs `AuthContext`.
- `ChatSession` depends on `PocketBaseClient` and any `ChatLLM` protocol implementer.
- `RAG` depends on `PocketBaseClient` and an embedding client factory or `OpenRouterClient`.
- `VectorStore` depends on `PocketBaseClient` and an embedding client.
- `OpenRouterClient` and `LocalEmbeddingClient` provide the embedding interface used by `RAG`.

```mermaid
graph LR
Main["FastAPI main.py"] --> Deps["deps.py"]
Main --> ChatSession["src/chat_session.py"]
Main --> RAG["src/rag.py"]
Main --> VS["src/vector_store.py"]
ChatSession --> PBC["src/pocketbase_client.py"]
RAG --> PBC
VS --> PBC
RAG --> ORC["src/openrouter_client.py"]
RAG --> LEC["src/local_embedding_client.py"]
```

**Diagram sources**
- [FastAPI_services/main.py:34-60](file://FastAPI_services/main.py#L34-L60)
- [FastAPI_services/deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)
- [FastAPI_services/src/chat_session.py:21-31](file://FastAPI_services/src/chat_session.py#L21-L31)
- [FastAPI_services/src/rag.py:15-26](file://FastAPI_services/src/rag.py#L15-L26)
- [FastAPI_services/src/vector_store.py:18-31](file://FastAPI_services/src/vector_store.py#L18-L31)

Coupling and cohesion:
- Each layer has a clear responsibility: routing/auth, session orchestration, retrieval, ingestion, and persistence.
- Provider interfaces (`ChatLLM`, `EmbeddingClient`) decouple providers from business logic.

Potential circular dependencies:
- `ChatSession` imports `RAG` only under `TYPE_CHECKING` to avoid hard cycles.

External integration points:
- PocketBase SDK for data access.
- OpenRouter HTTP API for chat and embeddings.
- Sentence Transformers for local embeddings.
- Tesseract OCR for scanned content.

**Section sources**
- [FastAPI_services/src/chat_session.py:21-31](file://FastAPI_services/src/chat_session.py#L21-L31)
- [FastAPI_services/src/rag.py:15-26](file://FastAPI_services/src/rag.py#L15-L26)
- [FastAPI_services/src/vector_store.py:18-31](file://FastAPI_services/src/vector_store.py#L18-L31)

## Performance Considerations
- Retrieval is computed in Python using numpy cosine similarity over pre-filtered candidates; keep company/topic scoping tight to reduce memory and CPU usage.
- Embedding batching reduces API round-trips; tune `batch_size` in `VectorStore` according to provider limits.
- Token-based chunking preserves context continuity; adjust `chunk_size` and `chunk_overlap` for document types.
- Local GGUF models run on CPU unless rebuilt with GPU support; prefer smaller instruct GGUFs for responsiveness.
- Streaming responses reduce perceived latency; ensure network stability between browser and FastAPI.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Missing or invalid Authorization header: ensure the browser sends `Authorization: Bearer <pocketbase_jwt>`.
- No embeddings visible: verify `documents` and `embeddings` List rules are company-scoped and users share the exact `company` string.
- Mixed embedding models: rebuild the knowledge base with a single embedding provider/model; retrieval rejects mixed configs.
- Tesseract not installed: install Tesseract binaries and language packs; OCR will fail otherwise.
- Local model missing or disabled: confirm GGUF path exists and the model is enabled in settings.
- CORS errors: confirm `POCKETBASE_URL` matches the page origin and allowed origins include loopback aliases.

Operational tips:
- Restart FastAPI after editing `prompts.json`.
- Use `/health` to verify the FastAPI service is up.
- For second users sharing a KB, ensure both `documents` and `embeddings` Update/Delete rules allow company-scoped operations.

**Section sources**
- [FastAPI_services/deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)
- [FastAPI_services/src/rag.py:155-175](file://FastAPI_services/src/rag.py#L155-L175)
- [FastAPI_services/src/vector_store.py:36-118](file://FastAPI_services/src/vector_store.py#L36-L118)
- [FastAPI_services/main.py:88-116](file://FastAPI_services/main.py#L88-L116)
- [README.md:362-410](file://README.md#L362-L410)

## Conclusion
DjamAI V1 cleanly separates concerns across authentication, chat orchestration, retrieval, ingestion, and model management. Its provider-agnostic interfaces make it straightforward to extend with new LLMs or embedding backends. Proper configuration of company scoping, embedding models, and permissions is essential for reliable RAG behavior. With streaming chat, grounded answers, and portable local models, the app balances usability and privacy while remaining easy to operate locally.
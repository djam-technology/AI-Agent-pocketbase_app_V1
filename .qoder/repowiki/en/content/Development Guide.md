# Development Guide

<cite>
**Referenced Files in This Document**
- [README.md](file://README.md)
- [start_pocketbase_app.sh](file://start_pocketbase_app.sh)
- [requirements.txt](file://FastAPI_services/requirements.txt)
- [main.py](file://FastAPI_services/main.py)
- [deps.py](file://FastAPI_services/deps.py)
- [env_load.py](file://FastAPI_services/src/env_load.py)
- [exceptions.py](file://FastAPI_services/src/exceptions.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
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
This guide explains how to develop, test, and contribute to the DjamAI PocketBase App V1. It covers environment setup (Python virtual environments, Node.js dependencies, local models), code structure and conventions, testing strategies, contribution workflows, debugging techniques, and performance analysis. The application consists of a static web UI served by PocketBase and a FastAPI AI service that handles chat, retrieval, and knowledge-base ingestion.

## Project Structure
The repository is organized into clear layers:
- Frontend: `pb_public/` contains HTML pages and JavaScript for login, chat, knowledge base, and settings.
- Backend API: `FastAPI_services/` hosts the FastAPI app and Python modules under `src/`.
- Local models: `Local_llm/` holds GGUF files, embedding model catalogs, and llama.cpp build artifacts.
- PocketBase resources: `pb_hooks/` contains JS hooks; `PocketBase/` holds the executable and database.
- Startup script: `start_pocketbase_app.sh` orchestrates PocketBase and FastAPI together.

```mermaid
graph TB
subgraph "Frontend"
PBUI["pb_public/*"]
end
subgraph "Backend"
FASTAPI["FastAPI main.py"]
DEPS["deps.py"]
SRC["src/*"]
end
subgraph "Data & Models"
PBDB["PocketBase pb_data/"]
LLM["Local_llm/*"]
end
subgraph "External"
OR["OpenRouter API"]
HF["Hugging Face API"]
end
PBUI --> FASTAPI
FASTAPI --> DEPS
FASTAPI --> SRC
SRC --> PBDB
SRC --> LLM
FASTAPI --> OR
FASTAPI --> HF
```

**Diagram sources**
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)
- [start_pocketbase_app.sh:1-196](file://start_pocketbase_app.sh#L1-L196)

**Section sources**
- [README.md:68-127](file://README.md#L68-L127)
- [start_pocketbase_app.sh:1-196](file://start_pocketbase_app.sh#L1-L196)

## Core Components
- FastAPI entrypoint and routes: `FastAPI_services/main.py` defines CORS, env handling, OpenRouter key management, model selection, chat endpoints, and RAG integration.
- Authentication dependency: `FastAPI_services/deps.py` extracts and validates the PocketBase JWT, returning an `AuthContext`.
- Environment loading: `FastAPI_services/src/env_load.py` loads `.env` from the project root.
- Custom exceptions: `FastAPI_services/src/exceptions.py` provides domain-specific exception types.
- Chat orchestration: `FastAPI_services/src/chat_session.py` manages sessions, history, and optional RAG grounding.
- Retrieval: `FastAPI_services/src/rag.py` performs cosine similarity search over stored embeddings.
- Ingestion: `FastAPI_services/src/vector_store.py` loads documents, chunks text, embeds, and persists vectors.
- Embedding providers: `FastAPI_services/src/local_embedding_client.py` implements local Sentence Transformers; `FastAPI_services/src/openrouter_client.py` implements online embeddings and chat via OpenRouter.

Key responsibilities:
- `main.py`: HTTP layer, request/response models, provider selection, prompts, and env file writes.
- `deps.py`: Bearer token extraction and PocketBase authentication.
- `chat_session.py`: Session lifecycle, message persistence, and RAG injection.
- `rag.py`: Candidate loading, query embedding, cosine ranking, and context assembly.
- `vector_store.py`: File parsing, OCR, chunking, batching, and storage.
- `local_embedding_client.py`: Model catalog, caching, and vector generation.
- `openrouter_client.py`: Chat completions, streaming deltas, and embeddings.

**Section sources**
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)
- [env_load.py:1-20](file://FastAPI_services/src/env_load.py#L1-L20)
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)
- [chat_session.py:1-293](file://FastAPI_services/src/chat_session.py#L1-L293)
- [rag.py:1-230](file://FastAPI_services/src/rag.py#L1-L230)
- [vector_store.py:1-552](file://FastAPI_services/src/vector_store.py#L1-L552)
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)

## Architecture Overview
The system runs two local services:
- PocketBase serves the static UI and stores users, chat history, documents, and embeddings.
- FastAPI exposes chat, retrieval, and build endpoints, authenticating requests with PocketBase JWTs and calling either OpenRouter or a local llama-server for chat, plus local or online embeddings for RAG.

```mermaid
sequenceDiagram
participant Browser as "Browser"
participant PB as "PocketBase : 8090"
participant API as "FastAPI : 8001"
participant OR as "OpenRouter"
participant LLM as "llama-server"
participant VS as "VectorStore/RAG"
Browser->>PB : GET / (static UI)
Browser->>API : POST /v1/chat/completions (Bearer PB JWT)
API->>API : deps.get_auth_context()
API->>VS : RAG.retrieve_context(query)
VS->>PB : load_embeddings(company/topic/user)
PB-->>VS : chunks
VS-->>API : context
alt Online chat
API->>OR : chat.completions(messages)
OR-->>API : stream deltas
API-->>Browser : SSE data : ...
else Local chat
API->>LLM : ensure_model + generate
LLM-->>API : tokens
API-->>Browser : SSE data : ...
end
API->>PB : save messages (user/assistant)
```

**Diagram sources**
- [main.py:512-800](file://FastAPI_services/main.py#L512-L800)
- [deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)
- [rag.py:139-230](file://FastAPI_services/src/rag.py#L139-L230)
- [vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)
- [openrouter_client.py:125-282](file://FastAPI_services/src/openrouter_client.py#L125-L282)

## Detailed Component Analysis

### FastAPI Service Entry and Routes
- Lifespan initializes OpenRouter key sync and stops the local runtime on shutdown.
- CORS is derived from `POCKETBASE_URL`, with loopback aliases and optional `CORS_ORIGINS`.
- Environment helpers read/write `.env` safely and validate keys.
- Provider selection supports both online and local chat backends, including validation of enabled models and file existence.
- Prompts are loaded from `prompts.json` per request.

```mermaid
flowchart TD
Start([Request]) --> Auth["Extract Bearer token<br/>Validate with PocketBase"]
Auth --> Provider{"provider?"}
Provider --> |online| MakeOnline["Create OpenRouterClient"]
Provider --> |local| MakeLocal["Resolve GGUF/mmproj<br/>ensure_model()"]
MakeOnline --> BuildPrompt["Load prompts.json<br/>Build system prompt"]
MakeLocal --> BuildPrompt
BuildPrompt --> RAGCheck{"RAG enabled?"}
RAGCheck --> |Yes| Retrieve["RAG.search() -> top_k"]
RAGCheck --> |No| CallLLM["Call LLM.generate()"]
Retrieve --> CallLLM
CallLLM --> Persist["Persist user/assistant messages"]
Persist --> End([Response])
```

**Diagram sources**
- [main.py:71-120](file://FastAPI_services/main.py#L71-L120)
- [main.py:119-180](file://FastAPI_services/main.py#L119-L180)
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [main.py:301-353](file://FastAPI_services/main.py#L301-L353)

**Section sources**
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)
- [main.py:119-180](file://FastAPI_services/main.py#L119-L180)
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [main.py:301-353](file://FastAPI_services/main.py#L301-L353)

### Authentication Dependency
- Extracts and validates the `Authorization: Bearer <token>` header.
- Instantiates a PocketBase client using `POCKETBASE_URL`.
- Authenticates the token and returns an `AuthContext` containing the client, user id, and user record.

```mermaid
classDiagram
class AuthContext {
+pb : PocketBaseClient
+user_id : str
+user : dict
}
class deps {
+get_auth_context(authorization) AuthContext
-_extract_bearer_token(authorization) str
}
deps --> AuthContext : "returns"
```

**Diagram sources**
- [deps.py:15-61](file://FastAPI_services/deps.py#L15-L61)

**Section sources**
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)

### Chat Session Orchestration
- Manages session lifecycle: start new or continue existing.
- Persists user and assistant messages to PocketBase.
- Builds system content with optional RAG grounding; raises errors if retrieval fails or returns no context.
- Provides inspection helpers and history clearing.

```mermaid
classDiagram
class ChatSession {
+start_new_session(user_id, session_name) str
+continue_session(user_id, session_id) list
+chat(user_input) str
+begin_turn(user_input) list
+finish_turn(answer) void
+get_history() list
+clear_history() int
-_build_system_content(user_input) str
}
class ChatLLM {
<<Protocol>>
+generate(messages) str
}
class RAG {
+retrieve_context(query, k) str
}
ChatSession --> ChatLLM : "uses"
ChatSession --> RAG : "optional"
```

**Diagram sources**
- [chat_session.py:37-293](file://FastAPI_services/src/chat_session.py#L37-L293)

**Section sources**
- [chat_session.py:1-293](file://FastAPI_services/src/chat_session.py#L1-L293)

### Retrieval (RAG)
- Loads candidate chunks scoped by company/topic/user.
- Validates that all chunks share one embedding configuration.
- Embeds the query and computes cosine similarity across candidates.
- Returns top-k hits or a joined context string for prompt injection.

```mermaid
flowchart TD
Load["load_embeddings()"] --> Check{"Chunks present?"}
Check --> |No| Error["Raise RAGError"]
Check --> |Yes| Config["Validate single embedding config"]
Config --> Embed["Embed query"]
Embed --> Score["Cosine similarity per chunk"]
Score --> Sort["Sort descending"]
Sort --> TopK["Return top_k hits"]
```

**Diagram sources**
- [rag.py:71-230](file://FastAPI_services/src/rag.py#L71-L230)

**Section sources**
- [rag.py:1-230](file://FastAPI_services/src/rag.py#L1-L230)

### Knowledge Base Ingestion (Vector Store)
- Loads supported formats: PDF, DOCX, TXT, JSON, XLSX, XLS, images.
- Performs OCR when needed (Tesseract).
- Chunks text using tiktoken with configurable size and overlap.
- Embeds in batches and persists rows to PocketBase with metadata.
- Marks documents processed after successful embedding.

```mermaid
flowchart TD
Start([build_and_store]) --> Validate["Validate source path"]
Validate --> Extract["_extract_file() per file"]
Extract --> Chunk["chunk_text()"]
Chunk --> Embed["embed_chunks()"]
Embed --> Persist["create_document() + save_embeddings()"]
Persist --> Mark["mark_document_processed()"]
Mark --> Summary["Return summary"]
```

**Diagram sources**
- [vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)

**Section sources**
- [vector_store.py:1-552](file://FastAPI_services/src/vector_store.py#L1-L552)

### Embedding Providers
- LocalEmbeddingClient:
  - Maintains a catalog of local models under `Local_llm/embedding_models.json`.
  - Caches Sentence Transformers models via `lru_cache`.
  - Downloads and saves models on first use.
- OpenRouterClient:
  - Implements chat completions and streaming deltas.
  - Implements embeddings via OpenRouter’s OpenAI-compatible endpoint.

```mermaid
classDiagram
class EmbeddingClient {
<<Protocol>>
+embedding_model : str
+embed(texts) list[]float~~
}
class LocalEmbeddingClient {
+embedding_provider : str
+embedding_model : str
+embed(texts) list[]float~~
}
class OpenRouterClient {
+model : str
+embedding_model : str
+generate(messages) str
+stream_deltas(messages) Iterator[str]
+embed(texts) list[]float~~
}
EmbeddingClient <|.. LocalEmbeddingClient
EmbeddingClient <|.. OpenRouterClient
```

**Diagram sources**
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)

**Section sources**
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)

### Environment Variables and Configuration
- `.env` is loaded at startup via `load_app_env()` and used throughout the service.
- The startup script sources `.env`, sets defaults, strips quotes/CR, and exports variables for both PocketBase and FastAPI.
- Some values are written back to `.env` by API routes (e.g., OpenRouter keys and model ids).

```mermaid
flowchart TD
EnvFile[".env"] --> Script["start_pocketbase_app.sh"]
Script --> Export["Export POCKETBASE_* / AI_SERVICE_* / OPENROUTER_*"]
Export --> FastAPI["FastAPI main.py"]
FastAPI --> LoadEnv["src/env_load.load_app_env()"]
LoadEnv --> Runtime["Runtime os.getenv(...)"]
```

**Diagram sources**
- [start_pocketbase_app.sh:17-85](file://start_pocketbase_app.sh#L17-L85)
- [env_load.py:15-20](file://FastAPI_services/src/env_load.py#L15-L20)
- [main.py:62-120](file://FastAPI_services/main.py#L62-L120)

**Section sources**
- [start_pocketbase_app.sh:17-85](file://start_pocketbase_app.sh#L17-L85)
- [env_load.py:1-20](file://FastAPI_services/src/env_load.py#L1-L20)
- [main.py:62-120](file://FastAPI_services/main.py#L62-L120)

## Dependency Analysis
High-level module relationships:
- `main.py` depends on `deps.py` for auth, and on `src/*` for business logic.
- `chat_session.py` depends on `pocketbase_client` and optionally `rag.py`.
- `rag.py` depends on `pocketbase_client` and an embedding client factory.
- `vector_store.py` depends on `pocketbase_client` and an embedding client.
- `local_embedding_client.py` and `openrouter_client.py` implement the `EmbeddingClient` protocol.

```mermaid
graph LR
MAIN["main.py"] --> DEPS["deps.py"]
MAIN --> CS["chat_session.py"]
MAIN --> RAG["rag.py"]
MAIN --> VS["vector_store.py"]
CS --> RAG
RAG --> LEC["local_embedding_client.py"]
RAG --> ORC["openrouter_client.py"]
VS --> LEC
VS --> ORC
```

**Diagram sources**
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)
- [chat_session.py:1-293](file://FastAPI_services/src/chat_session.py#L1-L293)
- [rag.py:1-230](file://FastAPI_services/src/rag.py#L1-L230)
- [vector_store.py:1-552](file://FastAPI_services/src/vector_store.py#L1-L552)
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)

**Section sources**
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)
- [chat_session.py:1-293](file://FastAPI_services/src/chat_session.py#L1-L293)
- [rag.py:1-230](file://FastAPI_services/src/rag.py#L1-L230)
- [vector_store.py:1-552](file://FastAPI_services/src/vector_store.py#L1-L552)
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)

## Performance Considerations
- Embeddings:
  - Batch embeddings to reduce round-trips; `VectorStore.embed_chunks` uses a configurable batch size.
  - Prefer local embeddings for high-throughput ingestion; cache Sentence Transformers models via `lru_cache`.
- Retrieval:
  - Cosine similarity is computed in Python over filtered candidates; keep company/topic scoping tight to minimize candidate set size.
- Streaming:
  - Use `/v1/chat/completions` streaming for responsive chat UX; avoid blocking calls where possible.
- Local models:
  - Choose small instruct GGUFs (~0.4–1.1 GB) for CPU inference; larger models degrade latency significantly.
- OCR:
  - Tesseract OCR adds overhead; scanned PDFs without text layers require OCR. Ensure Tesseract is installed and languages configured.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Missing `.env` or empty keys:
  - Ensure `.env` exists and contains required keys such as `OPENROUTER_API_KEY`; the service warns when it is missing.
- CORS failures:
  - Verify `POCKETBASE_URL` and optional `CORS_ORIGINS`; FastAPI derives allowed origins from these.
- Authentication errors:
  - Confirm the browser sends `Authorization: Bearer <PocketBase JWT>`; `deps.get_auth_context` enforces this.
- RAG “No embeddings available”:
  - Check PocketBase API rules for `documents` and `embeddings`; List/View must be company-scoped.
- Tesseract not found:
  - Install `tesseract-ocr` and language packs; `VectorStore` raises a descriptive error otherwise.
- Local model not starting:
  - Validate GGUF path and mmproj presence; `main.py` maps server errors to HTTP 502.

**Section sources**
- [main.py:119-180](file://FastAPI_services/main.py#L119-L180)
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)
- [rag.py:139-230](file://FastAPI_services/src/rag.py#L139-L230)
- [vector_store.py:36-118](file://FastAPI_services/src/vector_store.py#L36-L118)

## Conclusion
This guide outlined the development environment, architecture, core components, and operational concerns for contributing to the DjamAI PocketBase App V1. By following the setup steps, adhering to the coding conventions, and applying the troubleshooting tips, contributors can extend and maintain the system effectively.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Development Environment Setup
- Python virtual environment:
  - Create and activate `.venv` inside `FastAPI_services`, then install requirements.
- Node.js dependencies:
  - The frontend is static HTML/JS served by PocketBase; no npm build step is required.
- Local model preparation:
  - Place GGUF files under `Local_llm/` and register them in Settings.
  - For local embeddings, select a model in Settings; the first run downloads and caches it under `Local_llm/`.

**Section sources**
- [README.md:178-216](file://README.md#L178-L216)
- [README.md:274-284](file://README.md#L274-L284)
- [README.md:411-445](file://README.md#L411-L445)

### Testing Strategies
- Unit tests:
  - Test pure functions like `RAG.cosine_similarity`, `VectorStore.chunk_text`, and embedding client wrappers.
- Integration tests:
  - Mock PocketBase and external APIs; verify chat flow, RAG retrieval, and document ingestion pipelines.
- End-to-end tests:
  - Start services via `start_pocketbase_app.sh`, create collections, ingest documents, and exercise chat and retrieval through HTTP endpoints.

[No sources needed since this section provides general guidance]

### Contribution Guidelines
- Code review process:
  - Keep changes focused; include clear commit messages describing behavior and rationale.
- Pull request procedures:
  - Update relevant documentation and screenshots if UI behavior changes.
  - Ensure `.env` is not committed; add secrets only to local setups.
- Coding standards:
  - Use the custom exception hierarchy for domain errors.
  - Follow the dependency-injection pattern for storage and LLM clients.
  - Validate inputs and return appropriate HTTP status codes.

[No sources needed since this section provides general guidance]

### Debugging Techniques and Profiling
- Logging:
  - The FastAPI app configures logging with timestamps and levels; inspect logs for request flows and errors.
- Profiling:
  - Profile embedding and retrieval paths using standard Python profilers; focus on batch sizes and candidate filtering.
- Network tracing:
  - Enable verbose logging around OpenRouter and Hugging Face calls to diagnose timeouts and parse errors.

**Section sources**
- [main.py:64-68](file://FastAPI_services/main.py#L64-L68)
- [openrouter_client.py:143-172](file://FastAPI_services/src/openrouter_client.py#L143-L172)
- [openrouter_client.py:245-281](file://FastAPI_services/src/openrouter_client.py#L245-L281)
# Integration Architecture

<cite>
**Referenced Files in This Document**
- [main.py](file://FastAPI_services/main.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [openrouter_keys.py](file://FastAPI_services/src/openrouter_keys.py)
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
- [llama_config.py](file://FastAPI_services/src/llama/llama_config.py)
- [llama_server_manager.py](file://FastAPI_services/src/llama/llama_server_manager.py)
- [local_models_catalog.py](file://FastAPI_services/src/local_models_catalog.py)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [deps.py](file://FastAPI_services/deps.py)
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
This document explains the integration architecture for external services and third-party dependencies in the AI Agent PocketBase app. It covers:
- OpenRouter API integration for online LLM providers (client, authentication, streaming, model catalog).
- Local model integration using llama.cpp runtime (GGUF loading, process management, vision models with mmproj).
- Embedding provider abstraction supporting both local Sentence Transformers and online OpenRouter embeddings via a unified interface.
- OCR integration using Tesseract for image text extraction.
- Factory patterns used to create appropriate clients based on configuration.
- Integration flows, error handling strategies, fallback mechanisms, and performance optimizations.

## Project Structure
The FastAPI service acts as an orchestrator that wires together:
- Online LLM and embedding access through OpenRouter.
- Local LLM execution via a managed llama-server subprocess.
- A unified embedding abstraction for RAG retrieval and ingestion.
- OCR-powered document preprocessing.

```mermaid
graph TB
subgraph "FastAPI Service"
M["main.py"]
D["deps.py"]
CS["chat_session.py"]
RAG["rag.py"]
VS["vector_store.py"]
end
subgraph "Online Providers"
ORC["OpenRouterClient"]
ORK["openrouter_keys.py"]
end
subgraph "Local Runtime"
LR["llama_runtime.py"]
LCM["llama_client.py"]
LCFG["llama_config.py"]
LSM["llama_server_manager.py"]
LMCAT["local_models_catalog.py"]
end
subgraph "Embeddings"
LEC["LocalEmbeddingClient"]
end
M --> ORC
M --> LR
M --> LEC
M --> RAG
M --> VS
M --> CS
M --> D
ORC --> ORK
LR --> LCM
LR --> LCFG
LR --> LSM
LR --> LMCAT
RAG --> ORC
RAG --> LEC
VS --> LEC
```

**Diagram sources**
- [main.py:1-800](file://FastAPI_services/main.py#L1-L800)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [rag.py:1-230](file://FastAPI_services/src/rag.py#L1-L230)
- [vector_store.py:1-552](file://FastAPI_services/src/vector_store.py#L1-L552)
- [chat_session.py:1-293](file://FastAPI_services/src/chat_session.py#L1-L293)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)

**Section sources**
- [main.py:1-800](file://FastAPI_services/main.py#L1-L800)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)

## Core Components
- OpenRouterClient: HTTP client for chat completions and embeddings over OpenRouter’s OpenAI-compatible endpoints. Handles headers, timeouts, parsing, and streaming deltas.
- LlamaClient: HTTP client for a running llama-server instance, mirroring OpenRouter’s generate interface for drop-in replacement.
- LlamaServerManager: Subprocess manager that starts, stops, and health-checks llama-server; supports mmproj for vision models.
- LlamaConfig: Configuration dataclass for server paths, ports, timeouts, and model selection; validates binaries and model files.
- LocalEmbeddingClient: Local embedding provider backed by Sentence Transformers with a cached model loader and a JSON catalog.
- RAG: Retrieval component that loads chunks from PocketBase, embeds queries using the configured embedding client, and computes cosine similarity.
- VectorStore: Ingestion pipeline that extracts text (including OCR), chunks documents, embeds them, and persists to PocketBase with metadata.
- ChatSession: Conversation orchestration layer that composes system prompts, history, optional RAG context, and calls the injected LLM client.
- openrouter_keys: Persistent storage and .env synchronization for named OpenRouter API keys.

**Section sources**
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [rag.py:1-230](file://FastAPI_services/src/rag.py#L1-L230)
- [vector_store.py:1-552](file://FastAPI_services/src/vector_store.py#L1-L552)
- [chat_session.py:1-293](file://FastAPI_services/src/chat_session.py#L1-L293)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)

## Architecture Overview
The service exposes REST endpoints that route requests to either online or local backends. The factory functions in main.py select the correct client based on configuration and user input.

```mermaid
sequenceDiagram
participant Client as "HTTP Client"
participant API as "FastAPI (main.py)"
participant Factory as "_make_chat_llm / _make_embedding_client"
participant OR as "OpenRouterClient"
participant LR as "llama_runtime.ensure_model"
participant LM as "LlamaServerManager"
participant LC as "LlamaClient"
participant PB as "PocketBase"
Client->>API : POST /v1/chat/completions
API->>Factory : Select provider (online/local)
alt Provider = online
Factory->>OR : Construct with OPENROUTER_API_KEY
OR-->>API : generate(messages) -> str
else Provider = local
Factory->>LR : ensure_model(model_path, mmproj_path)
LR->>LM : start(replace_existing=True)
LM-->>LR : healthy
LR-->>Factory : LlamaClient.from_config(...)
Factory->>LC : generate(messages)
LC-->>API : reply text
end
API-->>Client : StreamingResponse or final reply
```

**Diagram sources**
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [openrouter_client.py:125-221](file://FastAPI_services/src/openrouter_client.py#L125-L221)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)
- [llama_client.py:106-176](file://FastAPI_services/src/llama/llama_client.py#L106-L176)

## Detailed Component Analysis

### OpenRouter API Integration
- Authentication: Headers include Authorization Bearer token plus app tracking fields derived from environment variables. Active key is synchronized into .env at startup.
- Chat Completions: Non-streaming generate() posts messages and returns assistant content; stream_deltas() parses SSE lines and yields incremental text.
- Embeddings: Uses OpenRouter’s /embeddings endpoint with a configurable embedding model.
- Model Catalog Management: Settings endpoints validate model IDs against OpenRouter’s /models list before persisting them to .env.

```mermaid
classDiagram
class OpenRouterClient {
+string api_key
+string model
+float temperature
+int max_tokens
+string embedding_model
+generate(messages) string
+stream_deltas(messages) Iterator~string~
+embed(texts) list[]float~~
}
class OpenRouterKeys {
+public_keys() list
+add_key(name, api_key) list
+set_active(key_id, active) list
+delete_key(key_id) list
+sync_active_key_to_env() void
}
OpenRouterClient --> OpenRouterKeys : "uses active key from .env"
```

**Diagram sources**
- [openrouter_client.py:47-282](file://FastAPI_services/src/openrouter_client.py#L47-L282)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)

**Section sources**
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [main.py:548-674](file://FastAPI_services/main.py#L548-L674)

### Local Model Integration (llama.cpp)
- GGUF Loading: LlamaConfig resolves model path and validates binary/model presence.
- Process Management: LlamaServerManager launches llama-server with model and optional mmproj, polls health URL, and handles restarts.
- Vision Models: mmproj path is passed to llama-server when present; visibility in the model catalog reflects whether mmproj exists.
- Client Abstraction: LlamaClient mirrors OpenRouterClient.generate() for seamless swapping.

```mermaid
flowchart TD
Start(["ensure_model(model_path, mmproj_path)"]) --> Validate["Validate config<br/>and resolve paths"]
Validate --> NeedStart{"Manager missing,<br/>model/mmproj changed,<br/>or not reachable?"}
NeedStart --> |Yes| StopPrev["Stop previous manager"]
StopPrev --> StartNew["Start LlamaServerManager(config)"]
StartNew --> HealthCheck{"Health OK?"}
HealthCheck --> |No| RaiseErr["Raise LlamaServerError"]
HealthCheck --> |Yes| ReturnClient["Return LlamaClient.from_config(config)"]
NeedStart --> |No| SyncCfg["Sync manager config"]
SyncCfg --> ReturnClient
```

**Diagram sources**
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_config.py:144-186](file://FastAPI_services/src/llama/llama_config.py#L144-L186)
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)

**Section sources**
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [local_models_catalog.py:158-189](file://FastAPI_services/src/local_models_catalog.py#L158-L189)

### Embedding Provider Abstraction
- Unified Interface: EmbeddingClient protocol defines embed(texts) -> vectors. Both LocalEmbeddingClient and OpenRouterClient implement it.
- Local Models: Sentence Transformers models are loaded from a JSON catalog under Local_llm, with caching and safe directory resolution.
- Online Models: OpenRouterClient provides embeddings via its /embeddings endpoint.
- Factory Pattern: _make_embedding_client selects provider and validates model availability.

```mermaid
classDiagram
class EmbeddingClient {
<<protocol>>
+embedding_model : string
+embed(texts) : list[]float~~
}
class LocalEmbeddingClient {
+embedding_provider : "local"
+embedding_model : string
+embed(texts) : list[]float~~
}
class OpenRouterClient {
+embedding_model : string
+embed(texts) : list[]float~~
}
EmbeddingClient <|.. LocalEmbeddingClient
EmbeddingClient <|.. OpenRouterClient
```

**Diagram sources**
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)
- [openrouter_client.py:223-282](file://FastAPI_services/src/openrouter_client.py#L223-L282)

**Section sources**
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [rag.py:198-213](file://FastAPI_services/src/rag.py#L198-L213)
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)

### OCR Integration (Tesseract)
- Image Preprocessing: Converts to grayscale, rescales small images, enhances contrast, and groups words into lines while preserving reading order.
- Text Extraction: Uses pytesseract with English+French languages; filters low-confidence tokens and collapses repeated side-by-side lines.
- Usage: Integrated in knowledge-base ingestion and chat attachments.

```mermaid
flowchart TD
IStart(["Image bytes"]) --> Load["Load image with PIL"]
Load --> Prepare["Grayscale + resize if small + autocontrast + enhance contrast"]
Prepare --> OCR["pytesseract.image_to_data(lang='eng+fra')"]
OCR --> Filter["Filter tokens with confidence >= 35"]
Filter --> Group["Group by line top coordinate"]
Group --> SortLines["Sort tokens left-to-right per line"]
SortLines --> Collapse["Collapse repeated half-lines"]
Collapse --> OEnd(["Rendered text"])
```

**Diagram sources**
- [vector_store.py:36-118](file://FastAPI_services/src/vector_store.py#L36-L118)

**Section sources**
- [vector_store.py:36-118](file://FastAPI_services/src/vector_store.py#L36-L118)

### Factory Patterns and Orchestration
- Chat Backend Factory: _make_chat_llm chooses between online OpenRouterClient and local LlamaClient based on provider and local model settings.
- Embedding Factory: _make_embedding_client selects LocalEmbeddingClient or OpenRouterClient based on provider and validated model.
- RAG Integration: RAG uses an embedding client factory to match stored chunk metadata (provider/model) and compute cosine similarity.

```mermaid
flowchart TD
FStart(["Request with provider + model"]) --> CheckProvider{"provider == 'online'?"}
CheckProvider --> |Yes| MakeOR["Create OpenRouterClient"]
CheckProvider --> |No| CheckLocal{"provider == 'local'?"}
CheckLocal --> |Yes| ResolveModel["Resolve GGUF + mmproj"]
ResolveModel --> EnsureLLM["llama_runtime.ensure_model(...)"]
EnsureLLM --> MakeLC["LlamaClient.from_config(...)"]
CheckLocal --> |No| Error["Bad request"]
MakeOR --> Done(["ChatLLM ready"])
MakeLC --> Done
```

**Diagram sources**
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [rag.py:198-213](file://FastAPI_services/src/rag.py#L198-L213)

**Section sources**
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [rag.py:1-230](file://FastAPI_services/src/rag.py#L1-L230)

## Dependency Analysis
- OpenRouterClient depends on environment-based headers and raises OpenRouterClientError on failures.
- LlamaClient depends on a running llama-server and raises LlamaClientError on network or parse errors.
- LlamaServerManager depends on OS-level process control and health checks; raises LlamaServerError on launch or timeout issues.
- LocalEmbeddingClient depends on sentence-transformers and a JSON catalog; raises RuntimeError on load/embed failures.
- RAG depends on PocketBase and an EmbeddingClient; raises RAGError on retrieval/embedding issues.
- VectorStore depends on tiktoken, optional PDF/docx/xlsx libraries, and Tesseract; raises VectorStoreError on ingestion failures.

```mermaid
graph TB
ORC["OpenRouterClient"] --> EXO["OpenRouterClientError"]
LCM["LlamaClient"] --> EXL["LlamaClientError"]
LSM["LlamaServerManager"] --> EXLS["LlamaServerError"]
LEC["LocalEmbeddingClient"] --> EXR["RuntimeError"]
RAG["RAG"] --> EXRA["RAGError"]
VS["VectorStore"] --> EXV["VectorStoreError"]
```

**Diagram sources**
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [rag.py:1-230](file://FastAPI_services/src/rag.py#L1-L230)
- [vector_store.py:1-552](file://FastAPI_services/src/vector_store.py#L1-L552)
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)

**Section sources**
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)

## Performance Considerations
- Streaming Responses: Use stream_deltas() for both OpenRouter and llama-client to reduce perceived latency and enable progressive UI updates.
- Batching Embeddings: VectorStore embeds chunks in batches to minimize API round-trips; tune batch_size for throughput vs memory.
- Model Caching: LocalEmbeddingClient caches SentenceTransformer instances; avoid reloading models per request.
- Timeouts: Configure request_timeout_sec for llama-client and OpenRouterClient to balance responsiveness and long-running tasks.
- Health Checks: LlamaServerManager polls health_url; increase start_timeout_sec for large quantized models.
- Tokenization: Chunking uses tiktoken with cl100k_base; adjust chunk_size and overlap to balance retrieval quality and cost.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- Missing OpenRouter Key: If OPENROUTER_API_KEY is not set, endpoints raise HTTP 500 with instructions to add a key in Settings.
- Invalid Model ID: Saving OpenRouter model/embedding model validates against /models; invalid IDs return HTTP 400.
- Local Model Not Found: Missing GGUF or disabled model results in HTTP 404/400; verify catalog and file existence.
- llama-server Launch Failure: LlamaServerError indicates missing binary, incomplete build, or health check timeout; rebuild llama-server or increase start_timeout_sec.
- Tesseract Not Installed: OCR raises VectorStoreError instructing installation of tesseract-ocr packages.
- RAG Retrieval Failures: RAGError surfaces when no context is returned or embedding client mismatch occurs; ensure consistent embedding provider/model across knowledge base.

**Section sources**
- [main.py:173-180](file://FastAPI_services/main.py#L173-L180)
- [main.py:591-631](file://FastAPI_services/main.py#L591-L631)
- [main.py:235-298](file://FastAPI_services/main.py#L235-L298)
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)
- [vector_store.py:64-76](file://FastAPI_services/src/vector_store.py#L64-L76)
- [rag.py:155-182](file://FastAPI_services/src/rag.py#L155-L182)

## Conclusion
The integration architecture cleanly separates concerns:
- Online LLM and embeddings are handled by OpenRouterClient with robust authentication and streaming support.
- Local LLM execution is managed by a dedicated llama-server lifecycle with vision model support via mmproj.
- Embeddings are abstracted behind a unified interface enabling seamless switching between local Sentence Transformers and online OpenRouter embeddings.
- OCR integrates Tesseract for robust text extraction from images and scanned PDFs.
- Factory patterns in main.py ensure the correct client is selected based on configuration, while comprehensive error handling and logging provide clear diagnostics.

[No sources needed since this section summarizes without analyzing specific files]
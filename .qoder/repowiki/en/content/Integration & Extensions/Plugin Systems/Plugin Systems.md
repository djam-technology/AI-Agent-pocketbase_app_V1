# Plugin Systems

<cite>
**Referenced Files in This Document**
- [main.py](file://FastAPI_services/main.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
- [llama_config.py](file://FastAPI_services/src/llama/llama_config.py)
- [llama_server_manager.py](file://FastAPI_services/src/llama/llama_server_manager.py)
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [local_models_catalog.py](file://FastAPI_services/src/local_models_catalog.py)
- [README.md](file://README.md)
- [README_fastapi.md](file://FastAPI_services/README_fastapi.md)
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
This document explains the plugin systems that enable extensibility in the DjamAI PocketBase App V1. It focuses on:
- The ChatLLM protocol interface for custom chat model providers
- The embedding provider strategy pattern for swapping embedding services
- The llama.cpp integration for local GGUF model support, including process management, memory optimization, and model loading
- Step-by-step guides to create custom plugins, implement required interfaces, and register new providers
- Examples from existing implementations and best practices for maintaining compatibility with the core system

The FastAPI service acts as an AI sidecar for the PocketBase webapp. It orchestrates chat, retrieval, knowledge-base ingestion, and local or online model selection while keeping provider-specific code isolated behind small, well-defined interfaces.

## Project Structure
At a high level:
- The browser communicates with PocketBase for authentication and stored data
- The browser calls FastAPI for chat, retrieval, and knowledge-base builds
- FastAPI selects between OpenRouter (online) and llama-server (local) for chat
- Embeddings can be produced by either OpenRouter or a local Sentence Transformers client
- A catalog manages local GGUF models and visibility; runtime ensures the correct llama-server is running

```mermaid
graph TB
Browser["Browser"] --> PB["PocketBase :8090"]
Browser --> API["FastAPI :8001"]
API --> PB
API --> OR["OpenRouter"]
API --> LS["llama-server :8080"]
API --> ST["Sentence Transformers"]
```

**Diagram sources**
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)
- [README.md:68-86](file://README.md#L68-L86)

**Section sources**
- [README.md:68-86](file://README.md#L68-L86)
- [README_fastapi.md:1-35](file://FastAPI_services/README_fastapi.md#L1-L35)

## Core Components
- ChatLLM protocol: a minimal interface that both OpenRouterClient and LlamaClient implement so ChatSession can call any provider without knowing its details
- Embedding provider strategy: EmbeddingClient protocol plus LocalEmbeddingClient and OpenRouterClient embed() method allow swapping embedding backends
- llama.cpp integration: LlamaConfig, LlamaServerManager, LlamaClient, and llama_runtime coordinate GGUF model lifecycle, process startup, health checks, and streaming responses
- RAG pipeline: VectorStore ingests documents and stores embeddings; RAG retrieves context using the same embedding provider used at build time
- Model catalogs: local_models_catalog tracks local GGUF files and visibility; local_embedding_client tracks local embedding models

Key responsibilities:
- main.py wires routes to providers via factory functions
- chat_session.py orchestrates conversation flow and injects the selected LLM client
- openrouter_client.py implements the chat and embedding contract for online providers
- llama_client.py mirrors the same chat contract for local GGUF models
- rag.py and vector_store.py implement retrieval and ingestion with provider-aware metadata

**Section sources**
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [llama_client.py:24-39](file://FastAPI_services/src/llama/llama_client.py#L24-L39)
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [rag.py:35-69](file://FastAPI_services/src/rag.py#L35-L69)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [local_models_catalog.py:158-189](file://FastAPI_services/src/local_models_catalog.py#L158-L189)

## Architecture Overview
The architecture uses dependency injection and protocols to keep the core agnostic to concrete providers.

```mermaid
classDiagram
class ChatLLM {
+generate(messages) str
}
class OpenRouterClient {
+model str
+temperature float
+max_tokens int
+embedding_model str
+generate(messages) str
+stream_deltas(messages) Iterator~str~
+embed(texts) list[]float~~
}
class LlamaClient {
+base_url str
+temperature float
+max_tokens int
+generate(messages) str
+stream_deltas(messages) Iterator~str~
}
class EmbeddingClient {
<<Protocol>>
+embedding_model str
+embed(texts) list[]float~~
}
class LocalEmbeddingClient {
+embedding_provider str
+embedding_model str
+embed(texts) list[]float~~
}
class ChatSession {
+llm ChatLLM
+system_prompt str
+chat(user_input) str
+begin_turn(user_input) dict[]
+finish_turn(answer) void
}
class RAG {
+load_embeddings() int
+search(query, top_k) Hit[]
+retrieve_context(query, k) str
}
class VectorStore {
+build_and_store(source_path, user_id, company, topic) dict
}
ChatLLM <|.. OpenRouterClient
ChatLLM <|.. LlamaClient
EmbeddingClient <|.. LocalEmbeddingClient
EmbeddingClient <|.. OpenRouterClient
ChatSession --> ChatLLM : "uses"
RAG --> EmbeddingClient : "uses"
VectorStore --> EmbeddingClient : "uses"
```

**Diagram sources**
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [llama_client.py:24-39](file://FastAPI_services/src/llama/llama_client.py#L24-L39)
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [rag.py:35-69](file://FastAPI_services/src/rag.py#L35-L69)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)

## Detailed Component Analysis

### ChatLLM Protocol Interface
ChatLLM defines the minimal contract for chat providers:
- generate(messages) -> str
- Both OpenRouterClient and LlamaClient implement this method
- ChatSession depends only on ChatLLM, not on specific providers

This design allows swapping providers at runtime through dependency injection.

```mermaid
sequenceDiagram
participant UI as "Browser"
participant API as "FastAPI"
participant CS as "ChatSession"
participant LLM as "ChatLLM Provider"
participant OR as "OpenRouter"
participant LS as "llama-server"
UI->>API : POST /v1/chat/completions
API->>CS : begin_turn(user_input)
CS-->>API : payload
API->>LLM : generate(payload)
alt Online provider
LLM->>OR : HTTP POST /chat/completions
OR-->>LLM : choices[0].message.content
else Local provider
LLM->>LS : HTTP POST /v1/chat/completions
LS-->>LLM : choices[0].message.content
end
LLM-->>CS : reply text
CS->>CS : finish_turn(reply)
CS-->>API : reply
API-->>UI : Streaming deltas or final reply
```

**Diagram sources**
- [main.py:459-471](file://FastAPI_services/main.py#L459-L471)
- [chat_session.py:177-197](file://FastAPI_services/src/chat_session.py#L177-L197)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [llama_client.py:106-123](file://FastAPI_services/src/llama/llama_client.py#L106-L123)

**Section sources**
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [llama_client.py:106-123](file://FastAPI_services/src/llama/llama_client.py#L106-L123)

### Embedding Provider Strategy Pattern
EmbeddingClient is a protocol that standardizes embedding behavior:
- embed(texts) -> list[list[float]]
- LocalEmbeddingClient implements it using Sentence Transformers
- OpenRouterClient also implements embed() against the OpenAI-compatible /embeddings endpoint

RAG and VectorStore depend on EmbeddingClient, allowing them to work with either backend transparently.

```mermaid
flowchart TD
Start(["Build Knowledge Base"]) --> LoadDocs["Load Documents"]
LoadDocs --> Chunk["Token-based Chunking"]
Chunk --> ChooseProvider{"Embedding Provider?"}
ChooseProvider --> |Local| LocalEmbed["LocalEmbeddingClient.embed()"]
ChooseProvider --> |Online| OnlineEmbed["OpenRouterClient.embed()"]
LocalEmbed --> Store["Persist chunks + vectors in PocketBase"]
OnlineEmbed --> Store
Store --> Done(["Document marked processed"])
```

**Diagram sources**
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [vector_store.py:402-430](file://FastAPI_services/src/vector_store.py#L402-L430)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [openrouter_client.py:223-282](file://FastAPI_services/src/openrouter_client.py#L223-L282)

**Section sources**
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [openrouter_client.py:223-282](file://FastAPI_services/src/openrouter_client.py#L223-L282)
- [rag.py:198-213](file://FastAPI_services/src/rag.py#L198-L213)

### llama.cpp Integration for Local GGUF Models
The llama.cpp integration consists of:
- LlamaConfig: configuration for server binary, model path, host/port, timeouts, sampling parameters, and optional mmproj
- LlamaServerManager: process lifecycle, environment setup, health checks, start/stop, and port cleanup
- LlamaClient: HTTP client mirroring OpenRouter’s chat interface, including streaming deltas
- llama_runtime: process-wide manager that starts or switches llama-server when the model or projector changes

```mermaid
classDiagram
class LlamaConfig {
+server_bin Path
+model_path Path
+host str
+port int
+start_timeout_sec int
+request_timeout_sec float
+temperature float
+max_tokens Optional~int~
+mmproj_path Optional~Path~
+from_env(base_dir, ...) LlamaConfig
+with_model_path(model_path, mmproj_path) LlamaConfig
+validate(require_model) void
}
class LlamaServerManager {
+config LlamaConfig
+is_process_running bool
+is_reachable(timeout) bool
+start(replace_existing) str
+stop(also_by_port) str
+stop_on_port(port) void
}
class LlamaClient {
+base_url str
+temperature float
+max_tokens int
+chat_completion(messages) dict
+generate(messages) str
+stream_deltas(messages) Iterator~str~
+from_config(config) LlamaClient
}
class llama_runtime {
+ensure_model(model_path, mmproj_path) LlamaClient
+stop_runtime() void
}
LlamaServerManager --> LlamaConfig : "uses"
LlamaClient --> LlamaConfig : "reads"
llama_runtime --> LlamaServerManager : "manages"
llama_runtime --> LlamaClient : "returns"
```

**Diagram sources**
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_runtime.py:37-107](file://FastAPI_services/src/llama_runtime.py#L37-L107)

#### Process Management and Health Checks
- LlamaServerManager.start launches llama-server with configured arguments and waits until health URL responds
- stop terminates the process and optionally kills lingering processes bound to the port
- is_reachable polls the health endpoint to detect readiness and failures

```mermaid
flowchart TD
Start(["ensure_model(model_path, mmproj_path)"]) --> Validate["Validate config and paths"]
Validate --> NeedStart{"Need start?"}
NeedStart --> |Yes| StopPrev["Stop previous manager if present"]
StopPrev --> Launch["Launch llama-server with args"]
Launch --> HealthLoop["Poll health URL until ready"]
HealthLoop --> Ready{"Healthy?"}
Ready --> |No| Error["Raise LlamaServerError"]
Ready --> |Yes| ReturnClient["Return LlamaClient.from_config"]
NeedStart --> |No| SyncConfig["Sync manager config"]
SyncConfig --> ReturnClient
```

**Diagram sources**
- [llama_runtime.py:37-107](file://FastAPI_services/src/llama_runtime.py#L37-L107)
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)

#### Memory Optimization and Model Loading
- LlamaConfig validates binaries and optional model/mmproj paths before launch
- Effective max tokens defaults based on model name when not explicitly set
- Large quantized models may require increased start timeout; Q4_K_M is recommended for CPU
- mmproj enables vision-capable models (e.g., SmolVLM projectors)

**Section sources**
- [llama_config.py:161-186](file://FastAPI_services/src/llama/llama_config.py#L161-L186)
- [llama_config.py:86-91](file://FastAPI_services/src/llama/llama_config.py#L86-L91)
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)
- [llama_runtime.py:37-107](file://FastAPI_services/src/llama_runtime.py#L37-L107)

### RAG Pipeline and Retrieval
RAG loads candidate chunks from PocketBase, embeds the query using the same provider/model recorded in chunk metadata, ranks by cosine similarity, and returns top-k hits or a joined context string.

```mermaid
sequenceDiagram
participant CS as "ChatSession"
participant R as "RAG"
participant EC as "EmbeddingClient"
participant PB as "PocketBase"
CS->>R : retrieve_context(query, k)
R->>PB : load_embeddings(company, topic, user)
PB-->>R : chunks[]
R->>EC : embed([query])
EC-->>R : query_vec
R->>R : cosine_similarity(query_vec, chunk.embedding)
R-->>CS : context string
```

**Diagram sources**
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [rag.py:215-230](file://FastAPI_services/src/rag.py#L215-L230)
- [vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)

**Section sources**
- [rag.py:35-69](file://FastAPI_services/src/rag.py#L35-L69)
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [rag.py:215-230](file://FastAPI_services/src/rag.py#L215-L230)

### Model Catalogs and Settings
- local_models_catalog manages local GGUF entries, visibility, and mmproj association
- public_embedding_models exposes available local embedding models
- main.py provides settings endpoints to manage OpenRouter keys, models, and local embedding models

**Section sources**
- [local_models_catalog.py:158-189](file://FastAPI_services/src/local_models_catalog.py#L158-L189)
- [local_embedding_client.py:95-147](file://FastAPI_services/src/local_embedding_client.py#L95-L147)
- [main.py:548-674](file://FastAPI_services/main.py#L548-L674)
- [main.py:677-780](file://FastAPI_services/main.py#L677-L780)

## Dependency Analysis
The core components are loosely coupled through protocols and factories:
- ChatSession depends on ChatLLM, not on OpenRouterClient or LlamaClient directly
- RAG depends on EmbeddingClient, not on LocalEmbeddingClient or OpenRouterClient directly
- main.py constructs providers via factory functions and passes them into ChatSession and RAG

```mermaid
graph TB
API["FastAPI Routes"] --> Factory["_make_chat_llm / _make_embedding_client"]
Factory --> ORC["OpenRouterClient"]
Factory --> LC["LlamaClient"]
Factory --> LEC["LocalEmbeddingClient"]
API --> CS["ChatSession"]
API --> RAG["RAG"]
CS --> ORC
CS --> LC
RAG --> ORC
RAG --> LEC
```

**Diagram sources**
- [main.py:187-221](file://FastAPI_services/main.py#L187-L221)
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [chat_session.py:44-76](file://FastAPI_services/src/chat_session.py#L44-L76)
- [rag.py:35-69](file://FastAPI_services/src/rag.py#L35-L69)

**Section sources**
- [main.py:187-221](file://FastAPI_services/main.py#L187-L221)
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)

## Performance Considerations
- Prefer smaller instruct GGUFs (Q4_K_M) for CPU inference; larger models increase startup time and memory usage
- Increase start_timeout_sec for large quants like Q8_0
- Use streaming deltas for better perceived latency in chat
- Batch embedding requests to reduce round-trips
- Cache Sentence Transformers models locally to avoid repeated downloads
- Ensure proper CORS and origin configuration to avoid unnecessary retries

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Missing or incomplete llama-server binary: validate server_bin and rebuild if necessary
- Model file missing: ensure GGUF exists under Local_llm and is registered in models.json
- Vision model without mmproj: attach a projector GGUF and verify resolve_mmproj_file succeeds
- Embedding provider mismatch: rebuild knowledge base with a single embedding provider/model per company/topic
- Tesseract OCR errors: install tesseract-ocr and language packs; ensure PATH includes Tesseract
- CORS or origin mismatches: configure POCKETBASE_URL and CORS_ORIGINS appropriately

**Section sources**
- [llama_config.py:161-186](file://FastAPI_services/src/llama/llama_config.py#L161-L186)
- [local_models_catalog.py:121-147](file://FastAPI_services/src/local_models_catalog.py#L121-L147)
- [rag.py:171-176](file://FastAPI_services/src/rag.py#L171-L176)
- [vector_store.py:36-108](file://FastAPI_services/src/vector_store.py#L36-L108)
- [main.py:88-116](file://FastAPI_services/main.py#L88-L116)

## Conclusion
The DjamAI PocketBase App V1 uses clear plugin boundaries:
- ChatLLM protocol decouples chat orchestration from provider specifics
- EmbeddingClient strategy enables swapping embedding services without changing RAG or VectorStore
- llama.cpp integration encapsulates process lifecycle, configuration, and streaming chat
- Catalogs and settings provide safe, validated management of local models and embedding models

Following these patterns makes it straightforward to add new providers while preserving compatibility with the core system.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Step-by-Step: Implementing a Custom Chat Provider
1. Create a new class implementing ChatLLM with generate(messages) -> str
2. Optionally implement stream_deltas(messages) for streaming
3. Add a factory function in main.py to construct your provider
4. Update _make_chat_llm to select your provider based on request parameters
5. Register any required environment variables or settings endpoints

**Section sources**
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)

### Step-by-Step: Implementing a Custom Embedding Provider
1. Create a new class implementing EmbeddingClient with embed(texts) -> list[list[float]]
2. Set embedding_provider and embedding_model attributes for metadata persistence
3. Add a factory function in main.py to construct your provider
4. Update _make_embedding_client to select your provider based on request parameters
5. Ensure RAG and VectorStore use the factory consistently

**Section sources**
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [rag.py:198-213](file://FastAPI_services/src/rag.py#L198-L213)

### Best Practices for Compatibility
- Keep provider interfaces minimal and stable (ChatLLM.generate, EmbeddingClient.embed)
- Persist provider and model identifiers in metadata for consistent retrieval
- Validate inputs and raise descriptive errors for unsupported configurations
- Use streaming where possible to improve UX
- Respect environment configuration and avoid hardcoding URLs or paths

**Section sources**
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [llama_client.py:106-123](file://FastAPI_services/src/llama/llama_client.py#L106-L123)
- [vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)
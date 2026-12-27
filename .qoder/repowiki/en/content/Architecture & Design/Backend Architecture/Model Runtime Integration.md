# Model Runtime Integration

<cite>
**Referenced Files in This Document**
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [local_models_catalog.py](file://FastAPI_services/src/local_models_catalog.py)
- [openrouter_keys.py](file://FastAPI_services/src/openrouter_keys.py)
- [llama/__init__.py](file://FastAPI_services/src/llama/__init__.py)
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
- [llama_config.py](file://FastAPI_services/src/llama/llama_config.py)
- [llama_server_manager.py](file://FastAPI_services/src/llama/llama_server_manager.py)
- [llama_utils.py](file://FastAPI_services/src/llama/llama_utils.py)
- [exceptions.py](file://FastAPI_services/src/exceptions.py)
- [llama/exceptions.py](file://FastAPI_services/src/llama/exceptions.py)
- [main.py](file://FastAPI_services/main.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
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
This document explains the model runtime integration layer that unifies local and online LLM providers. It covers:
- Local llama.cpp runtime management for GGUF models, including process lifecycle, memory considerations, and vision support via mmproj files.
- OpenRouter client implementation for online model access, API key management, and streaming response handling.
- Local embedding client for sentence-transformer models.
- The unified interface pattern across different model providers.
- Model catalog system and dynamic model switching capabilities.
- Examples of model initialization, request routing, and error handling for each provider type.

## Project Structure
The runtime integration is implemented under FastAPI services with clear separation between orchestration (FastAPI routes), provider clients, and local runtime management.

```mermaid
graph TB
subgraph "FastAPI Service"
M["main.py<br/>Routes & Orchestration"]
CS["chat_session.py<br/>Conversation Orchestration"]
end
subgraph "Local Runtime"
LR["llama_runtime.py<br/>Process-wide manager"]
LM["llama/__init__.py<br/>Exports"]
LC["llama_client.py<br/>HTTP client"]
LG["llama_config.py<br/>Config"]
LSM["llama_server_manager.py<br/>Subprocess manager"]
LU["llama_utils.py<br/>Helpers"]
end
subgraph "Online Providers"
ORC["openrouter_client.py<br/>OpenRouter client"]
ORK["openrouter_keys.py<br/>Key store"]
end
subgraph "Embeddings"
LEC["local_embedding_client.py<br/>Local embeddings"]
end
subgraph "Catalogs"
LMC["local_models_catalog.py<br/>GGUF + Online visibility"]
]
M --> CS
M --> LR
M --> ORC
M --> LEC
M --> LMC
LR --> LSM
LR --> LG
LR --> LC
LC --> LU
ORC --> ORK
LEC --> LMC
```

**Diagram sources**
- [main.py:1-800](file://FastAPI_services/main.py#L1-L800)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [chat_session.py:1-200](file://FastAPI_services/src/chat_session.py#L1-L200)

**Section sources**
- [main.py:1-800](file://FastAPI_services/main.py#L1-L800)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [chat_session.py:1-200](file://FastAPI_services/src/chat_session.py#L1-L200)

## Core Components
- Local llama.cpp runtime: process lifecycle, configuration, HTTP client, and helpers for reasoning models and streaming.
- OpenRouter client: chat completions, streaming deltas, embeddings, and header construction.
- Local embedding client: sentence-transformer caching, catalog management, and vector generation.
- Model catalogs: GGUF model registry, mmproj association, and online model visibility toggles.
- Unified interfaces: ChatLLM protocol and EmbeddingClient protocol ensure interchangeable providers.

**Section sources**
- [llama/__init__.py:1-28](file://FastAPI_services/src/llama/__init__.py#L1-L28)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [chat_session.py:1-200](file://FastAPI_services/src/chat_session.py#L1-L200)

## Architecture Overview
The FastAPI service orchestrates requests to either a local llama-server or OpenRouter, using a unified ChatLLM interface. Embeddings can be produced locally or via OpenRouter’s embeddings endpoint.

```mermaid
sequenceDiagram
participant Client as "HTTP Client"
participant API as "FastAPI main.py"
participant Session as "ChatSession"
participant Provider as "ChatLLM (OpenRouter/Llama)"
participant Local as "LlamaServerManager"
participant Catalog as "local_models_catalog"
participant Keys as "openrouter_keys"
Client->>API : POST /v1/completions (provider, local_model_id)
API->>Keys : sync_active_key_to_env()
API->>Catalog : find_local_model(local_model_id)
API->>Provider : _make_chat_llm(provider, local_model_id)
alt provider == "local"
API->>Local : ensure_model(model_path, mmproj_path)
Local->>Local : start/stop llama-server
Local-->>API : LlamaClient
else provider == "online"
API->>Provider : OpenRouterClient(api_key, model)
end
API->>Session : create session, continue_session(...)
Session->>Provider : generate(messages)
Provider-->>Session : reply text
Session-->>API : reply
API-->>Client : StreamingResponse or JSON reply
```

**Diagram sources**
- [main.py:1-800](file://FastAPI_services/main.py#L1-L800)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [chat_session.py:1-200](file://FastAPI_services/src/chat_session.py#L1-L200)

## Detailed Component Analysis

### Local llama.cpp Runtime Management
- Process lifecycle: A process-wide manager starts/stops llama-server, validates health, and replaces existing processes when needed.
- Configuration: Loads server binary path, host/port, timeouts, temperature, max tokens, and optional mmproj; supports environment-driven settings.
- Vision support: Passes --mmproj when an mmproj file is present; catalog resolves mmproj paths safely.
- Memory considerations: Large quantized models may require longer startup times; defaults suggest smaller quantizations for CPU.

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
+max_tokens int?
+mmproj_path Path?
+base_url str
+health_url str
+chat_completions_url str
+effective_max_tokens int
+is_reasoning_model bool
+from_env(base_dir, model_path, ...) LlamaConfig
+with_model_path(model_path, mmproj_path) LlamaConfig
+validate(require_model) void
}
class LlamaServerManager {
-config LlamaConfig
-_process Popen?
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
+chat_completion(messages, **sampling) dict
+generate(messages, **sampling) str
+stream_deltas(messages, **sampling) Iterator[str]
+from_config(config) LlamaClient
}
LlamaServerManager --> LlamaConfig : "uses"
LlamaClient --> LlamaConfig : "constructed from"
```

**Diagram sources**
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)

**Section sources**
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)

### OpenRouter Client Implementation
- Authentication: Headers include Bearer token and app metadata; active key is synced into .env at startup.
- Chat completions: Non-streaming generate returns assistant text; streaming stream_deltas yields incremental deltas.
- Embeddings: Uses OpenAI-compatible /embeddings endpoint with a configured embedding model.
- Error handling: Wraps network and parsing errors in a dedicated exception type.

```mermaid
sequenceDiagram
participant API as "FastAPI main.py"
participant ORC as "OpenRouterClient"
participant ORS as "OpenRouter API"
API->>ORC : generate(messages, sampling)
ORC->>ORS : POST /chat/completions (headers, body)
ORS-->>ORC : JSON response
ORC-->>API : assistant text
API->>ORC : stream_deltas(messages, sampling)
ORC->>ORS : POST /chat/completions (stream=True)
ORS-->>ORC : SSE data lines
ORC-->>API : yield delta text chunks
```

**Diagram sources**
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [main.py:1-800](file://FastAPI_services/main.py#L1-L800)

**Section sources**
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [main.py:1-800](file://FastAPI_services/main.py#L1-L800)

### Local Embedding Client
- Interface: Implements EmbeddingClient protocol for consistent usage across providers.
- Catalog: Manages Hugging Face model IDs, labels, directories, and enabled flags; persists to a JSON catalog.
- Caching: Uses LRU cache to load SentenceTransformer models once per process.
- Validation: Ensures non-empty inputs and correct output shapes.

```mermaid
flowchart TD
Start(["embed(texts)"]) --> Validate{"texts non-empty?"}
Validate --> |No| RaiseErr["Raise ValueError"]
Validate --> |Yes| LoadModel["Load cached SentenceTransformer"]
LoadModel --> Encode["Encode texts to vectors"]
Encode --> ShapeCheck{"Shape matches input count?"}
ShapeCheck --> |No| RaiseRuntime["Raise RuntimeError"]
ShapeCheck --> |Yes| ReturnVecs["Return list of vectors"]
```

**Diagram sources**
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)

**Section sources**
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)

### Unified Interface Pattern
- ChatLLM protocol: Both OpenRouterClient and LlamaClient implement generate(messages) -> str, enabling provider swapping without changing conversation logic.
- EmbeddingClient protocol: LocalEmbeddingClient and OpenRouterClient embed method both return list[list[float]].

```mermaid
classDiagram
class ChatLLM {
<<protocol>>
+generate(messages) str
}
class OpenRouterClient {
+generate(messages, **sampling) str
+stream_deltas(messages, **sampling) Iterator[str]
+embed(texts) list[list[float]]
}
class LlamaClient {
+generate(messages, **sampling) str
+stream_deltas(messages, **sampling) Iterator[str]
}
class EmbeddingClient {
<<protocol>>
+embedding_model str
+embed(texts) list[list[float]]
}
class LocalEmbeddingClient {
+embedding_provider str
+embed(texts) list[list[float]]
}
OpenRouterClient ..|> ChatLLM
LlamaClient ..|> ChatLLM
LocalEmbeddingClient ..|> EmbeddingClient
OpenRouterClient ..|> EmbeddingClient
```

**Diagram sources**
- [chat_session.py:1-200](file://FastAPI_services/src/chat_session.py#L1-L200)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)

**Section sources**
- [chat_session.py:1-200](file://FastAPI_services/src/chat_session.py#L1-L200)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)

### Model Catalog System and Dynamic Switching
- GGUF catalog: Stores display names, filenames, enabled flags, and mmproj associations; safe filename validation and path traversal protection.
- Online toggle: Exposes “Online Models” entry; visibility controlled by online_enabled flag.
- Dynamic switching: On each local request, ensure_model checks if the running server needs restart due to model/mmproj changes or reachability.

```mermaid
flowchart TD
A["Request with provider=local, local_model_id"] --> B["Find local model entry"]
B --> C{"Entry exists and enabled?"}
C --> |No| E404["404 Not Found"]
C --> |Yes| D["Resolve model file and mmproj"]
D --> E{"Files exist?"}
E --> |No| E500["500 Internal Server Error"]
E --> |Yes| F["ensure_model(path, mmproj)"]
F --> G{"Need restart?"}
G --> |Yes| H["Stop previous, start new llama-server"]
G --> |No| I["Reuse existing manager"]
H --> J["Return LlamaClient"]
I --> J
```

**Diagram sources**
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [main.py:1-800](file://FastAPI_services/main.py#L1-L800)

**Section sources**
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [main.py:1-800](file://FastAPI_services/main.py#L1-L800)

## Dependency Analysis
- FastAPI routes depend on:
  - ChatSession for conversation orchestration.
  - _make_chat_llm to select provider-specific client.
  - _make_embedding_client to select embedding provider.
  - local_models_catalog for GGUF entries and mmproj resolution.
  - openrouter_keys for active key synchronization.
- Local runtime depends on:
  - LlamaConfig for paths, ports, and timeouts.
  - LlamaServerManager for subprocess lifecycle and health checks.
  - LlamaClient for HTTP calls to llama-server.
- OpenRouter client depends on:
  - openrouter_headers for auth and metadata.
  - requests for HTTP transport.
- Embedding client depends on:
  - SentenceTransformer for local inference.
  - Catalog functions for model discovery and persistence.

```mermaid
graph TB
Main["main.py"] --> ChatSession["chat_session.py"]
Main --> MakeLLM["_make_chat_llm"]
Main --> MakeEmb["_make_embedding_client"]
MakeLLM --> Catalog["local_models_catalog.py"]
MakeLLM --> Runtime["llama_runtime.py"]
Runtime --> Manager["llama_server_manager.py"]
Runtime --> Config["llama_config.py"]
Runtime --> Client["llama_client.py"]
Main --> ORC["openrouter_client.py"]
ORC --> ORK["openrouter_keys.py"]
Main --> LEC["local_embedding_client.py"]
```

**Diagram sources**
- [main.py:1-800](file://FastAPI_services/main.py#L1-L800)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [chat_session.py:1-200](file://FastAPI_services/src/chat_session.py#L1-L200)

**Section sources**
- [main.py:1-800](file://FastAPI_services/main.py#L1-L800)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [chat_session.py:1-200](file://FastAPI_services/src/chat_session.py#L1-L200)

## Performance Considerations
- Local startup time: Large quantized models (e.g., Q8_0) may exceed default start timeout; increase LLAMA_START_TIMEOUT_SEC or use lighter quantizations like Q4_K_M.
- Streaming: Prefer stream_deltas for long responses to reduce latency and improve UX.
- Embeddings batching: Send multiple texts in one call to minimize round-trips; chunk large inputs before calling embed.
- Model reuse: ensure_model avoids restarting llama-server when the same model and mmproj are already loaded and reachable.
- Caching: Local embedding models are cached via LRU to avoid repeated downloads and loads.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- Missing API key: Ensure OPENROUTER_API_KEY is set; keys are managed via Settings and synced into .env at startup.
- Local model not found: Verify GGUF filename and presence under Local_llm; catalog sanitizes and protects paths.
- mmproj missing: If mmproj is absent, local mode starts without vision; check mmproj_filename and resolve_mmproj_file behavior.
- Health check failures: Check LLAMA_SERVER_BIN path, shared libraries, and port availability; manager logs detailed errors.
- Parsing errors: OpenRouter and llama-server responses must match expected shapes; exceptions wrap network and JSON parse issues.

**Section sources**
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)
- [llama/exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

## Conclusion
The integration layer provides a cohesive abstraction over local and online LLM providers, with robust lifecycle management for llama-server, secure API key handling for OpenRouter, and flexible embedding options. The unified interfaces enable seamless provider switching, while the catalog system supports dynamic model selection and vision capabilities through mmproj files. Proper error handling and performance tuning ensure reliable operation across diverse deployment scenarios.

[No sources needed since this section summarizes without analyzing specific files]
# Model Management

<cite>
**Referenced Files in This Document**
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [openrouter_keys.py](file://FastAPI_services/src/openrouter_keys.py)
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
- [llama_config.py](file://FastAPI_services/src/llama/llama_config.py)
- [llama_server_manager.py](file://FastAPI_services/src/llama/llama_server_manager.py)
- [local_models_catalog.py](file://FastAPI_services/src/local_models_catalog.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [models.json](file://Local_llm/models.json)
- [embedding_models.json](file://Local_llm/embedding_models.json)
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
This document explains the model management capabilities that support dual model sources:
- Online models through OpenRouter, including streaming responses, API key management, and request shaping.
- Local GGUF models served by a llama.cpp runtime process with dynamic switching, vision projector support, and health monitoring.

It also documents the ChatLLM protocol used to unify providers, dynamic model switching, configuration for model catalogs and embedding models, and troubleshooting guidance for common loading issues.

## Project Structure
The model management layer is implemented under FastAPI services and local model assets:
- OpenRouter client and key management live in `src/openrouter_client.py` and `src/openrouter_keys.py`.
- Local model orchestration lives in `src/llama_runtime.py`, which composes `LlamaConfig`, `LlamaServerManager`, and `LlamaClient`.
- The local model catalog is managed in `src/local_models_catalog.py` and persisted as `Local_llm/models.json`.
- Embedding model registration is stored in `Local_llm/embedding_models.json`.
- Conversation orchestration uses the `ChatLLM` protocol in `src/chat_session.py`.

```mermaid
graph TB
subgraph "OpenRouter"
ORC["OpenRouterClient"]
OKS["OpenRouter Keys"]
end
subgraph "Local Runtime"
LRM["llama_runtime.ensure_model()"]
LCFG["LlamaConfig"]
LSM["LlamaServerManager"]
LCL["LlamaClient"]
end
subgraph "Catalogs"
CAT["local_models_catalog"]
MJSON["Local_llm/models.json"]
EJSON["Local_llm/embedding_models.json"]
end
subgraph "Conversation"
CS["ChatSession"]
end
CS --> ORC
CS --> LCL
LRM --> LCFG
LRM --> LSM
LRM --> LCL
CAT --> MJSON
ORC --> OKS
```

**Diagram sources**
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [openrouter_keys.py:118-183](file://FastAPI_services/src/openrouter_keys.py#L118-L183)
- [llama_runtime.py:22-91](file://FastAPI_services/src/llama_runtime.py#L22-L91)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [local_models_catalog.py:158-202](file://FastAPI_services/src/local_models_catalog.py#L158-L202)
- [chat_session.py:37-75](file://FastAPI_services/src/chat_session.py#L37-L75)

**Section sources**
- [openrouter_client.py:1-109](file://FastAPI_services/src/openrouter_client.py#L1-L109)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [chat_session.py:1-293](file://FastAPI_services/src/chat_session.py#L1-L293)
- [models.json:1-27](file://Local_llm/models.json#L1-L27)
- [embedding_models.json:1-15](file://Local_llm/embedding_models.json#L1-L15)

## Core Components
- OpenRouterClient: HTTP client for chat completions and embeddings via OpenRouter’s OpenAI-compatible endpoints. It supports non-streaming and streaming delta responses, header construction with API keys, and error handling.
- OpenRouter Key Manager: Persists named API keys, enforces single-line validation, toggles active keys, and writes the active key into `.env`.
- llama_runtime: Process-wide manager that ensures a running llama-server instance for a given GGUF file, optionally with an mmproj projector for vision models. It handles startup, shutdown, and dynamic switching.
- LlamaConfig: Dataclass holding server binary path, model path, host/port, timeouts, sampling parameters, and optional mmproj path. Validates binaries and files.
- LlamaServerManager: Subprocess lifecycle for llama-server, including start, stop, port cleanup, and health polling.
- LlamaClient: HTTP client for llama-server’s `/v1/chat/completions`, mirroring OpenRouterClient’s interface so providers can be swapped transparently.
- Local Models Catalog: JSON-backed registry of local GGUF models, visibility flags, and mmproj associations. Provides safe filename resolution and path traversal protection.
- ChatLLM Protocol: Minimal interface (`generate(messages) -> str`) shared by OpenRouterClient and LlamaClient, enabling provider-agnostic conversation orchestration.

**Section sources**
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [openrouter_keys.py:15-183](file://FastAPI_services/src/openrouter_keys.py#L15-L183)
- [llama_runtime.py:22-107](file://FastAPI_services/src/llama_runtime.py#L22-L107)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [local_models_catalog.py:158-389](file://FastAPI_services/src/local_models_catalog.py#L158-L389)
- [chat_session.py:37-75](file://FastAPI_services/src/chat_session.py#L37-L75)

## Architecture Overview
The system provides two interchangeable LLM backends behind a unified protocol:
- Online: OpenRouterClient calls OpenRouter’s chat-completions and embeddings endpoints.
- Local: llama_runtime orchestrates LlamaServerManager and LlamaClient against a running llama-server process serving a GGUF model.

Dynamic model switching is handled by llama_runtime, which restarts or reconfigures the local server when the GGUF or mmproj changes. Vision support is enabled by passing an mmproj path alongside the language model GGUF.

```mermaid
sequenceDiagram
participant App as "Application"
participant Session as "ChatSession"
participant Provider as "ChatLLM (OpenRouterClient or LlamaClient)"
participant OR as "OpenRouter API"
participant LR as "llama_runtime.ensure_model()"
participant SM as "LlamaServerManager"
participant LS as "llama-server"
App->>Session : chat(user_input)
Session->>Provider : generate(messages)
alt Online Provider
Provider->>OR : POST /chat/completions
OR-->>Provider : response or SSE deltas
Provider-->>Session : assistant text
else Local Provider
Session->>LR : ensure_model(model_path, mmproj_path?)
LR->>SM : start(config)
SM->>LS : launch with -m and --mmproj
SM-->>LR : healthy
LR-->>Session : LlamaClient
Session->>Provider : generate(messages)
Provider->>LS : POST /v1/chat/completions
LS-->>Provider : response or SSE deltas
Provider-->>Session : assistant text
end
```

**Diagram sources**
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [openrouter_client.py:125-221](file://FastAPI_services/src/openrouter_client.py#L125-L221)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)
- [llama_client.py:106-176](file://FastAPI_services/src/llama/llama_client.py#L106-L176)

## Detailed Component Analysis

### OpenRouterClient: Streaming, Headers, and Embeddings
- Header construction includes Authorization, Content-Type, X-OpenRouter-Title, and optional Referer headers derived from environment variables.
- Non-streaming `generate()` posts messages and returns assistant content.
- Streaming `stream_deltas()` parses Server-Sent Events, deduplicates repeated prefixes, and yields incremental text.
- Embeddings use the OpenAI-compatible `/embeddings` endpoint with the configured embedding model.

```mermaid
flowchart TD
Start(["Call generate or stream_deltas"]) --> Validate["Validate messages list"]
Validate --> BuildHeaders["Build headers with API key and app metadata"]
BuildHeaders --> PostRequest["POST /chat/completions"]
PostRequest --> ResponseOK{"HTTP OK?"}
ResponseOK --> |No| RaiseError["Raise OpenRouterClientError"]
ResponseOK --> |Yes| ParseResponse["Parse JSON or SSE chunks"]
ParseResponse --> Deduplicate["Deduplicate repeated prefix in deltas"]
Deduplicate --> YieldText["Yield or return assistant text"]
YieldText --> End(["Done"])
```

**Diagram sources**
- [openrouter_client.py:47-62](file://FastAPI_services/src/openrouter_client.py#L47-L62)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)

**Section sources**
- [openrouter_client.py:47-282](file://FastAPI_services/src/openrouter_client.py#L47-L282)

### OpenRouter Key Management: Named Keys and Active Selection
- Keys are stored in a JSON file and synchronized into `.env` as `OPENROUTER_API_KEY`.
- Adding a key validates it is single-line and sets it as active; existing keys become inactive.
- Toggling active keys updates `.env`; deleting removes the entry and persists changes.
- Public listing excludes secrets and exposes id, name, and active flag.

```mermaid
flowchart TD
AddKey["Add key(name, api_key)"] --> Validate["Validate single-line key"]
Validate --> LoadStore["Load openrouter_keys.json"]
LoadStore --> DeactivateAll["Deactivate all existing keys"]
DeactivateAll --> AppendActive["Append new key as active"]
AppendActive --> Save["Write store + sync .env"]
Save --> ReturnPublic["Return public key list"]
```

**Diagram sources**
- [openrouter_keys.py:141-159](file://FastAPI_services/src/openrouter_keys.py#L141-L159)
- [openrouter_keys.py:104-121](file://FastAPI_services/src/openrouter_keys.py#L104-L121)

**Section sources**
- [openrouter_keys.py:15-183](file://FastAPI_services/src/openrouter_keys.py#L15-L183)

### llama_runtime: Local Model Lifecycle and Dynamic Switching
- `ensure_model(model_path, mmproj_path)` resolves paths, builds a config, validates, and starts or switches the llama-server process if needed.
- It tracks the currently loaded model and mmproj, restarting only when necessary.
- On failure, it resets state and raises errors; on success, it returns a ready `LlamaClient`.
- `stop_runtime()` performs best-effort cleanup on application shutdown.

```mermaid
flowchart TD
Entry(["ensure_model(model_path, mmproj_path)"]) --> Resolve["Resolve and validate paths"]
Resolve --> BuildConfig["Build LlamaConfig with model and optional mmproj"]
BuildConfig --> Validate["Validate binaries and files"]
Validate --> NeedStart{"Manager missing or changed?"}
NeedStart --> |Yes| StopPrev["Stop previous manager (best-effort)"]
StopPrev --> StartNew["Create LlamaServerManager and start(config)"]
StartNew --> Healthy{"Health check ok?"}
Healthy --> |No| ResetState["Reset manager and loaded paths"]
ResetState --> RaiseError["Raise LlamaServerError"]
Healthy --> |Yes| UpdateLoaded["Set _loaded_model/_mmproj and return LlamaClient"]
NeedStart --> |No| SyncConfig["Sync manager config and return LlamaClient"]
```

**Diagram sources**
- [llama_runtime.py:22-91](file://FastAPI_services/src/llama_runtime.py#L22-L91)
- [llama_config.py:144-186](file://FastAPI_services/src/llama/llama_config.py#L144-L186)
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)

**Section sources**
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)

### LlamaConfig: Paths, Timeouts, and Validation
- Loads settings from environment variables and defaults, resolving server binary and model paths.
- Computes effective max tokens based on model type and environment overrides.
- Validates presence of server binary, optional shared library, model file, and mmproj file.

```mermaid
classDiagram
class LlamaConfig {
+Path server_bin
+Path model_path
+str host
+int port
+int start_timeout_sec
+float request_timeout_sec
+float temperature
+Optional~int~ max_tokens
+Optional~Path~ mmproj_path
+base_url() str
+health_url() str
+chat_completions_url() str
+model_name() str
+is_reasoning_model() bool
+effective_max_tokens() int
+from_env(base_dir, model_path, model_filename, models_dir, env_file) LlamaConfig
+with_model_path(model_path, mmproj_path) LlamaConfig
+validate(require_model) void
}
```

**Diagram sources**
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)

**Section sources**
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)

### LlamaServerManager: Subprocess Lifecycle and Health Monitoring
- Starts llama-server with `-m` and optional `--mmproj`, sets LD_LIBRARY_PATH, and polls `/health`.
- Stops processes both by reference and by port, with graceful termination and fallback kill.
- Raises detailed errors on launch failures, early exits, or health-check timeouts.

```mermaid
sequenceDiagram
participant SM as "LlamaServerManager"
participant OS as "OS Process"
participant LS as "llama-server"
SM->>OS : Popen(llama-server -m ... [--mmproj ...])
loop Poll until healthy
SM->>LS : GET /health
LS-->>SM : 200 OK
end
Note over SM,LS : Server ready
SM->>OS : terminate()/kill() on stop
SM->>OS : pkill by port
```

**Diagram sources**
- [llama_server_manager.py:53-137](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L137)

**Section sources**
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)

### LlamaClient: OpenAI-Compatible Local Client
- Mirrors OpenRouterClient’s interface: `generate(messages)`, `stream_deltas(messages)`, and full JSON accessors.
- Uses `/v1/chat/completions` and parses SSE deltas similarly to the online client.
- Supports reasoning-model text extraction helpers.

```mermaid
classDiagram
class LlamaClient {
+str base_url
+float temperature
+int max_tokens
+chat_completion(messages, temperature, max_tokens, **sampling) dict
+generate(messages, **sampling) str
+generate_with_meta(messages) tuple
+stream_deltas(messages, **sampling) Iterator[str]
+from_config(config) LlamaClient
}
```

**Diagram sources**
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)

**Section sources**
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)

### Local Models Catalog: Registration, Visibility, and Vision Flags
- Persists `online_enabled` and `local_models` entries in `Local_llm/models.json`.
- Provides functions to add/update/delete models, set/clear mmproj, and resolve safe filenames with path-traversal protection.
- `list_chat_models()` returns visible models, marking vision capability when an mmproj exists.

```mermaid
flowchart TD
ListModels["list_chat_models()"] --> LoadCatalog["Load models.json"]
LoadCatalog --> IncludeOnline{"online_enabled?"}
IncludeOnline --> |Yes| AddOnline["Add 'online' entry"]
IncludeOnline --> |No| SkipOnline["Skip online entry"]
AddOnline --> IterateLocal["Iterate local_models"]
SkipOnline --> IterateLocal
IterateLocal --> CheckEnabled{"enabled?"}
CheckEnabled --> |No| Next["Skip"]
CheckEnabled --> |Yes| ResolveMM["Resolve mmproj and detect vision"]
ResolveMM --> AppendEntry["Append {id, provider='local', label, vision}"]
AppendEntry --> Done(["Return model list"])
```

**Diagram sources**
- [local_models_catalog.py:158-189](file://FastAPI_services/src/local_models_catalog.py#L158-L189)

**Section sources**
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [models.json:1-27](file://Local_llm/models.json#L1-L27)

### ChatLLM Protocol and Dynamic Provider Switching
- `ChatLLM` defines a minimal interface: `generate(messages) -> str`.
- Both `OpenRouterClient` and `LlamaClient` implement this interface, allowing `ChatSession` to switch providers without changing conversation logic.
- `ChatSession.chat()` builds system context, history, and user input, then delegates to the injected LLM client.

```mermaid
classDiagram
class ChatLLM {
<<protocol>>
+generate(messages) str
}
class OpenRouterClient {
+generate(messages, **sampling) str
+stream_deltas(messages, **sampling) Iterator[str]
+embed(texts) list
}
class LlamaClient {
+generate(messages, **sampling) str
+stream_deltas(messages, **sampling) Iterator[str]
}
class ChatSession {
+chat(user_input) str
+begin_turn(user_input) list
+finish_turn(answer) void
}
ChatSession --> ChatLLM : "depends on"
OpenRouterClient ..|> ChatLLM
LlamaClient ..|> ChatLLM
```

**Diagram sources**
- [chat_session.py:37-75](file://FastAPI_services/src/chat_session.py#L37-L75)
- [openrouter_client.py:125-221](file://FastAPI_services/src/openrouter_client.py#L125-L221)
- [llama_client.py:106-176](file://FastAPI_services/src/llama/llama_client.py#L106-L176)

**Section sources**
- [chat_session.py:37-293](file://FastAPI_services/src/chat_session.py#L37-L293)

## Dependency Analysis
- OpenRouterClient depends on environment-based headers and the OpenRouter API; it does not depend on PocketBase or session state.
- llama_runtime composes LlamaConfig, LlamaServerManager, and LlamaClient; it manages process lifecycle and dynamic switching.
- Local models catalog reads/writes `Local_llm/models.json` and provides safe path resolution.
- ChatSession depends on the ChatLLM protocol and storage backend, remaining provider-agnostic.

```mermaid
graph TB
ORC["OpenRouterClient"] --> ENV[".env OPENROUTER_*"]
OKS["openrouter_keys"] --> ENV
LRM["llama_runtime"] --> LCFG["LlamaConfig"]
LRM --> LSM["LlamaServerManager"]
LRM --> LCL["LlamaClient"]
CAT["local_models_catalog"] --> MJSON["Local_llm/models.json"]
CS["ChatSession"] --> ORC
CS --> LCL
```

**Diagram sources**
- [openrouter_client.py:47-62](file://FastAPI_services/src/openrouter_client.py#L47-L62)
- [openrouter_keys.py:15-183](file://FastAPI_services/src/openrouter_keys.py#L15-L183)
- [llama_runtime.py:22-91](file://FastAPI_services/src/llama_runtime.py#L22-L91)
- [llama_config.py:92-186](file://FastAPI_services/src/llama/llama_config.py#L92-L186)
- [llama_server_manager.py:53-137](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L137)
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [local_models_catalog.py:158-389](file://FastAPI_services/src/local_models_catalog.py#L158-L389)
- [chat_session.py:37-75](file://FastAPI_services/src/chat_session.py#L37-L75)

**Section sources**
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [chat_session.py:1-293](file://FastAPI_services/src/chat_session.py#L1-L293)

## Performance Considerations
- Streaming reduces perceived latency for long responses; prefer `stream_deltas()` for interactive UIs.
- Large quantized models (e.g., Q8_0) may require longer startup times; tune `start_timeout_sec` or choose smaller quants like Q4_K_M.
- Embedding requests batch multiple texts to minimize round-trips; chunk inputs at the caller level if needed.
- Avoid unnecessary model switches; llama_runtime only restarts when the model or mmproj changes or the server becomes unreachable.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- Missing or incomplete llama-server binary:
  - Ensure `LLAMA_SERVER_BIN` points to a built binary and rebuild if the size is too small or the shared library is missing.
- Model file not found:
  - Upload a GGUF via Settings or place it under `Local_llm/`; verify `MODEL_PATH` or default filename resolution.
- mmproj not found:
  - Confirm the mmproj filename is valid and present; avoid using the same filename as the language model GGUF.
- Health check timeout:
  - Increase `LLAMA_START_TIMEOUT_SEC` for large models; confirm ports are free and libraries are loadable.
- OpenRouter API errors:
  - Verify `OPENROUTER_API_KEY` is set and active; check status codes and response bodies logged by the client.
- Corrupt catalog:
  - If `models.json` is invalid, the loader resets to defaults; re-add models via the catalog APIs.

**Section sources**
- [llama_config.py:161-186](file://FastAPI_services/src/llama/llama_config.py#L161-L186)
- [llama_server_manager.py:97-116](file://FastAPI_services/src/llama/llama_server_manager.py#L97-L116)
- [openrouter_client.py:143-172](file://FastAPI_services/src/openrouter_client.py#L143-L172)
- [local_models_catalog.py:47-67](file://FastAPI_services/src/local_models_catalog.py#L47-L67)

## Conclusion
The model management layer unifies online and local LLM providers behind a consistent protocol. OpenRouterClient handles streaming, headers, and embeddings, while llama_runtime manages local GGUF lifecycles, vision projectors, and health monitoring. The local models catalog and embedding model registry provide flexible configuration, and the ChatLLM protocol enables seamless provider switching. With proper configuration and troubleshooting, the system supports robust, scalable model usage across environments.

[No sources needed since this section summarizes without analyzing specific files]
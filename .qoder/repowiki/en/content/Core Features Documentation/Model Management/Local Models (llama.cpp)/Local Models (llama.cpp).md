# Local Models (llama.cpp)

<cite>
**Referenced Files in This Document**
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [__init__.py](file://FastAPI_services/src/llama/__init__.py)
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
- [llama_config.py](file://FastAPI_services/src/llama/llama_config.py)
- [llama_server_manager.py](file://FastAPI_services/src/llama/llama_server_manager.py)
- [llama_utils.py](file://FastAPI_services/src/llama/llama_utils.py)
- [local_models_catalog.py](file://FastAPI_services/src/local_models_catalog.py)
- [models.json](file://Local_llm/models.json)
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
This document explains how local GGUF models are managed through the llama.cpp runtime in this project. It covers:
- Process lifecycle management for llama-server via the process-wide runtime wrapper.
- HTTP client usage for model inference and streaming responses.
- Concurrent instance management, configuration, and validation.
- GGUF catalog registration, model switching, and memory considerations.
- Setup instructions for compiling llama.cpp, preparing models, optimizing performance, and troubleshooting common issues.

## Project Structure
The local LLM integration is organized under FastAPI services with a dedicated llama package and a shared runtime wrapper. The GGUF catalog lives under Local_llm.

```mermaid
graph TB
subgraph "FastAPI Services"
LR["llama_runtime.py"]
subgraph "llama package"
LC["llama_client.py"]
LCFG["llama_config.py"]
LSM["llama_server_manager.py"]
LU["llama_utils.py"]
LINIT["llama/__init__.py"]
end
LMC["local_models_catalog.py"]
end
subgraph "Local_llm"
MJSON["models.json"]
end
LR --> LCFG
LR --> LSM
LR --> LC
LC --> LU
LSM --> LCFG
LMC --> MJSON
```

**Diagram sources**
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [models.json:1-27](file://Local_llm/models.json#L1-L27)

**Section sources**
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [models.json:1-27](file://Local_llm/models.json#L1-L27)

## Core Components
- Process-wide runtime wrapper: manages a single llama-server instance per process, handles startup/shutdown, health checks, and model switching.
- Client layer: OpenAI-compatible HTTP client for chat completions and streaming deltas.
- Server manager: launches, monitors, and stops the llama-server subprocess; performs health polling.
- Configuration: dataclass holding paths, ports, timeouts, sampling parameters, and validation helpers.
- Utilities: reasoning-model detection, default token sizing, assistant text extraction.
- Catalog: JSON-based registry of local GGUF files, including mmproj support and safe path handling.

Key responsibilities:
- Ensure a healthy llama-server is running for the requested GGUF.
- Provide a stable interface to callers that mirrors cloud clients.
- Validate binaries, libraries, and model files before starting.
- Persist and manage model metadata safely.

**Section sources**
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)

## Architecture Overview
The runtime ensures one llama-server process serves requests from the application. The client talks over HTTP to the server’s OpenAI-compatible endpoints. A manager controls the process lifecycle and health. A config object centralizes all settings and validates them. A catalog manages GGUF entries and optional multimodal projector files.

```mermaid
sequenceDiagram
participant App as "Application"
participant Runtime as "llama_runtime.ensure_model()"
participant Manager as "LlamaServerManager"
participant Server as "llama-server process"
participant Client as "LlamaClient"
App->>Runtime : ensure_model(model_path, mmproj?)
Runtime->>Runtime : validate config + paths
alt No running or changed model
Runtime->>Manager : start(replace_existing=True)
Manager->>Server : launch with -m --host --port [--mmproj]
Manager->>Manager : poll /health until ready
Manager-->>Runtime : ready message
else Running and reachable
Runtime->>Manager : update config
end
Runtime-->>App : LlamaClient.from_config(config)
App->>Client : generate(messages) or stream_deltas(...)
Client->>Server : POST /v1/chat/completions
Server-->>Client : JSON or SSE deltas
Client-->>App : text or streamed tokens
```

**Diagram sources**
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)
- [llama_client.py:77-176](file://FastAPI_services/src/llama/llama_client.py#L77-L176)

## Detailed Component Analysis

### Process Lifecycle: llama_runtime
- Maintains a global manager and loaded model state protected by a lock.
- Resolves base configuration once and overrides model path/mmproj per call.
- Restarts the server when:
  - No manager exists.
  - Model or mmproj changes.
  - Server is unreachable.
- On failure to start, resets state and raises an error.
- Provides a shutdown helper to stop the server on app exit.

```mermaid
flowchart TD
Start(["ensure_model(model_path, mmproj?)"]) --> Resolve["Resolve absolute paths"]
Resolve --> CheckFile{"Model file exists?"}
CheckFile --> |No| RaiseErr["Raise FileNotFoundError"]
CheckFile --> |Yes| BuildCfg["Build LlamaConfig with model + mmproj"]
BuildCfg --> Validate["Validate config and model"]
Validate --> NeedStart{"Need restart?"}
NeedStart --> |No| SyncCfg["Sync manager.config"]
NeedStart --> |Yes| StopPrev["Stop previous manager if any"]
StopPrev --> NewMgr["Create LlamaServerManager"]
NewMgr --> Launch["manager.start(replace_existing=True)"]
Launch --> Success{"Started?"}
Success --> |No| ResetState["Reset globals and raise"]
Success --> |Yes| SetLoaded["Set loaded model/mmproj"]
SyncCfg --> ReturnClient["Return LlamaClient.from_config"]
SetLoaded --> ReturnClient
ReturnClient --> End(["Done"])
RaiseErr --> End
ResetState --> End
```

**Diagram sources**
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)

**Section sources**
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)

### HTTP Client: llama_client
- Builds payloads mirroring OpenAI chat completions.
- Supports non-streaming and streaming modes.
- Extracts assistant text, handling reasoning models that emit reasoning_content.
- Wraps network errors into a typed exception.

```mermaid
classDiagram
class LlamaClient {
+string base_url
+float temperature
+int max_tokens
+chat_completion(messages, temperature?, max_tokens?, **sampling) dict
+generate(messages, **sampling) string
+generate_with_meta(messages) tuple
+stream_deltas(messages, **sampling) Iterator~string~
+from_config(config) LlamaClient
}
```

**Diagram sources**
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)

**Section sources**
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)

### Server Manager: llama_server_manager
- Starts llama-server with correct environment variables (LD_LIBRARY_PATH).
- Polls /health until ready or timeout.
- Stops processes gracefully and falls back to kill; also kills by port pattern.
- Returns status messages and logs readiness.

```mermaid
flowchart TD
SStart(["start(replace_existing)"]) --> Replace{"replace_existing and reachable?"}
Replace --> |Yes| KillPort["stop_on_port(port)"]
Replace --> |No| SkipKill["Skip"]
KillPort --> OwnRunning{"Own process running?"}
SkipKill --> OwnRunning
OwnRunning --> |Yes| StopOwn["stop(also_by_port=False)"]
OwnRunning --> |No| BuildArgs["Build argv: bin, -m, host, port, mmproj?"]
StopOwn --> BuildArgs
BuildArgs --> Launch["subprocess.Popen(..., env=bin_dir LD_LIBRARY_PATH)"]
Launch --> Poll["Poll /health until ready or timeout"]
Poll --> Ready{"Healthy?"}
Ready --> |Yes| LogReady["Log pid and URL"]
Ready --> |No| Timeout["Raise LlamaServerError"]
LogReady --> Done(["Return status"])
Timeout --> Done
```

**Diagram sources**
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)

**Section sources**
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)

### Configuration: llama_config
- Loads values from environment and defaults.
- Resolves relative paths against a base directory.
- Validates binary size and presence of shared library implementation.
- Computes effective max tokens based on model type.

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
+int max_tokens
+Path mmproj_path
+base_url() str
+health_url() str
+chat_completions_url() str
+model_name() str
+is_reasoning_model() bool
+effective_max_tokens() int
+from_env(base_dir?, model_path?, model_filename?, models_dir?, env_file?) LlamaConfig
+with_model_path(model_path, mmproj_path?) LlamaConfig
+validate(require_model?) void
}
```

**Diagram sources**
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)

**Section sources**
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)

### Utilities: llama_utils
- Detects reasoning models by name patterns.
- Suggests default max tokens for reasoning vs instruct models.
- Extracts assistant text, falling back to reasoning content when needed.

**Section sources**
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)

### Catalog: local_models_catalog and models.json
- Persists a JSON catalog under Local_llm/models.json.
- Sanitizes filenames and protects against path traversal.
- Supports adding, updating, enabling/disabling, and deleting local models.
- Manages mmproj attachments per model with safe resolution and cleanup.
- Exposes lists for UI and settings pages.

```mermaid
erDiagram
CATALOG {
boolean online_enabled
array local_models
}
LOCAL_MODEL {
string id PK
string display_name
string filename
boolean enabled
string mmproj_filename
}
CATALOG ||--o{ LOCAL_MODEL : contains
```

**Diagram sources**
- [local_models_catalog.py:37-94](file://FastAPI_services/src/local_models_catalog.py#L37-L94)
- [models.json:1-27](file://Local_llm/models.json#L1-L27)

**Section sources**
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [models.json:1-27](file://Local_llm/models.json#L1-L27)

## Dependency Analysis
High-level dependencies:
- llama_runtime depends on LlamaConfig, LlamaServerManager, LlamaClient, and the catalog root resolver.
- LlamaClient depends on requests and llama_utils.
- LlamaServerManager depends on LlamaConfig and requests for health checks.
- LlamaConfig depends on env_load and llama_utils.
- Catalog is independent but used by runtime to resolve app_root and Local_llm paths.

```mermaid
graph LR
LR["llama_runtime.py"] --> LCFG["llama_config.py"]
LR --> LSM["llama_server_manager.py"]
LR --> LC["llama_client.py"]
LC --> LU["llama_utils.py"]
LSM --> LCFG
LCFG --> LU
LR --> LMC["local_models_catalog.py"]
```

**Diagram sources**
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)

**Section sources**
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)

## Performance Considerations
- Quantization choice: Prefer Q4_K_M for CPU-bound environments; larger quantizations like Q8_0 increase load time and memory pressure.
- Token limits: Use effective_max_tokens derived from model type; reasoning models may need higher values.
- Timeouts: Increase start_timeout_sec for large models; adjust request_timeout_sec for long generations.
- Streaming: Use streaming mode for long outputs to reduce latency and improve UX.
- Library loading: Ensure LD_LIBRARY_PATH includes the llama-server bin directory so shared libraries resolve correctly.
- Port reuse: Replacing existing servers avoids orphaned processes and frees resources.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Missing llama-server binary:
  - Symptom: Validation fails indicating binary not found.
  - Action: Build llama-server and set LLAMA_SERVER_BIN accordingly.
- Incomplete build or missing libllama-server-impl.so:
  - Symptom: Server size too small and shared library missing.
  - Action: Rebuild llama-server target.
- Model file not found:
  - Symptom: Validation fails for model path.
  - Action: Upload GGUF via Settings or place it under Local_llm/.
- Health check timeout:
  - Symptom: Timed out waiting for /health.
  - Action: Increase start_timeout_sec; consider using smaller quantization.
- Empty assistant response:
  - Symptom: Response has no content.
  - Action: Increase max_tokens; inspect reasoning_content for reasoning models.
- Out-of-memory during load:
  - Symptom: Server exits before becoming healthy.
  - Action: Use smaller quantization, reduce context/tokens, ensure sufficient RAM, and avoid multiple heavy instances.
- Port conflicts:
  - Symptom: Existing server on port blocks new start.
  - Action: replace_existing=True will stop prior server; verify with stop_on_port behavior.

**Section sources**
- [llama_config.py:161-186](file://FastAPI_services/src/llama/llama_config.py#L161-L186)
- [llama_server_manager.py:97-116](file://FastAPI_services/src/llama/llama_server_manager.py#L97-L116)
- [llama_client.py:106-133](file://FastAPI_services/src/llama/llama_client.py#L106-L133)
- [llama_utils.py:19-36](file://FastAPI_services/src/llama/llama_utils.py#L19-L36)

## Conclusion
The local GGUF integration provides a robust, process-scoped runtime around llama-server with clear separation between lifecycle management, HTTP client usage, configuration validation, and catalog persistence. By following the setup and optimization guidance, teams can reliably run local models with predictable behavior and graceful error handling.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Setup Instructions
- Compile llama.cpp:
  - Build the llama-server target in the llama.cpp repository.
  - Ensure the resulting binary is discoverable via LLAMA_SERVER_BIN or the default path under Local_llm/llama.cpp/build/bin/llama-server.
- Prepare models:
  - Place GGUF files under Local_llm/.
  - Register models in Local_llm/models.json or use the catalog API to add/update entries.
  - For vision-capable models, attach an mmproj GGUF via the catalog API.
- Environment variables:
  - LLAMA_SERVER_BIN: Path to llama-server binary.
  - LLAMA_SERVER_HOST / LLAMA_SERVER_PORT: Bind address and port.
  - LLAMA_START_TIMEOUT_SEC: Seconds to wait for /health.
  - LLAMA_REQUEST_TIMEOUT_SEC: HTTP request timeout.
  - LLAMA_TEMPERATURE: Default sampling temperature.
  - LLAMA_MAX_TOKENS: Optional override for max output tokens.

[No sources needed since this section provides general guidance]

### Model Switching Mechanism
- Call ensure_model with the desired GGUF path and optional mmproj.
- If the server is already running with the same model and mmproj, the manager config is updated without restart.
- If the model or mmproj changes, or the server is unreachable, the runtime stops the old server and starts a new one.

**Section sources**
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)

### Memory Management for Large Models
- Prefer smaller quantizations (e.g., Q4_K_M) for CPU environments.
- Adjust max_tokens to avoid excessive context growth.
- Avoid running multiple heavy instances simultaneously.
- Monitor /health and process state; restart only when necessary.

[No sources needed since this section provides general guidance]
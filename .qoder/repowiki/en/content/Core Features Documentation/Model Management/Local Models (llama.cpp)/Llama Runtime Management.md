# Llama Runtime Management

<cite>
**Referenced Files in This Document**
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [llama_server_manager.py](file://FastAPI_services/src/llama/llama_server_manager.py)
- [llama_config.py](file://FastAPI_services/src/llama/llama_config.py)
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
- [exceptions.py](file://FastAPI_services/src/llama/exceptions.py)
- [llama_utils.py](file://FastAPI_services/src/llama/llama_utils.py)
- [local_models_catalog.py](file://FastAPI_services/src/local_models_catalog.py)
- [env_load.py](file://FastAPI_services/src/env_load.py)
- [main.py](file://FastAPI_services/main.py)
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
This document explains the llama_runtime module that manages the lifecycle of a local llama-server process for on-demand GGUF model loading. It covers how ensure_model starts or switches models, validates paths and projector files, restarts the server when needed, and cleans up resources. It also documents the process-wide singleton pattern, thread safety with locks, configuration inheritance from base_config, model switching logic, and error handling for failed server startups. Practical usage examples are included to show how to load models, switch between GGUF files, and handle memory constraints.

## Project Structure
The runtime is implemented as a small, focused layer over three core components:
- Configuration: LlamaConfig builds and validates settings, including model and projector paths.
- Process manager: LlamaServerManager launches, monitors, and stops the external llama-server binary.
- HTTP client: LlamaClient talks to the running server using OpenAI-compatible chat endpoints.

```mermaid
graph TB
A["FastAPI main.py<br/>lifespan + routes"] --> B["llama_runtime.py<br/>ensure_model / stop_runtime"]
B --> C["llama_config.py<br/>LlamaConfig.from_env / validate / with_model_path"]
B --> D["llama_server_manager.py<br/>LlamaServerManager.start / stop / is_reachable"]
D --> E["llama.cpp llama-server<br/>external process"]
B --> F["llama_client.py<br/>LlamaClient.from_config"]
C --> G["env_load.py<br/>.env loader"]
C --> H["llama_utils.py<br/>reasoning helpers"]
B --> I["local_models_catalog.py<br/>app_root()"]
```

**Diagram sources**
- [main.py:71-86](file://FastAPI_services/main.py#L71-L86)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_client.py:24-71](file://FastAPI_services/src/llama/llama_client.py#L24-L71)
- [env_load.py:15-20](file://FastAPI_services/src/env_load.py#L15-L20)
- [llama_utils.py:8-36](file://FastAPI_services/src/llama/llama_utils.py#L8-L36)
- [local_models_catalog.py:23-31](file://FastAPI_services/src/local_models_catalog.py#L23-L31)

**Section sources**
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_client.py:24-71](file://FastAPI_services/src/llama/llama_client.py#L24-L71)
- [main.py:71-86](file://FastAPI_services/main.py#L71-L86)

## Core Components
- llama_runtime: Provides a process-wide singleton manager for llama-server. It ensures a model is loaded, switches models safely, and shuts down cleanly.
- LlamaConfig: Immutable-ish dataclass holding server binary path, model path, host/port, timeouts, temperature, max_tokens, and optional mmproj path. Supports environment-based construction and safe copying with new model/projector.
- LlamaServerManager: Starts the llama-server subprocess, waits until it is healthy via HTTP health endpoint, and stops it gracefully (with port cleanup).
- LlamaClient: Thin HTTP client for chat completions and streaming responses against the running server.
- Exceptions: Custom exceptions for server and client errors.
- Utilities: Helpers for reasoning models and default token limits.
- Catalog and env loader: Provide app root resolution and .env loading used by config and runtime.

Key responsibilities:
- Path validation for GGUF and mmproj files.
- Automatic restart when model or projector changes, or when server becomes unreachable.
- Thread-safe access to the singleton manager.
- Resource cleanup on application shutdown.

**Section sources**
- [llama_runtime.py:15-107](file://FastAPI_services/src/llama_runtime.py#L15-L107)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_client.py:24-71](file://FastAPI_services/src/llama/llama_client.py#L24-L71)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)
- [llama_utils.py:8-36](file://FastAPI_services/src/llama/llama_utils.py#L8-L36)
- [local_models_catalog.py:23-31](file://FastAPI_services/src/local_models_catalog.py#L23-L31)
- [env_load.py:15-20](file://FastAPI_services/src/env_load.py#L15-L20)

## Architecture Overview
The runtime sits between FastAPI routes and the external llama-server process. ensure_model centralizes all startup and switching logic behind a lock, while stop_runtime guarantees clean shutdown during app lifespan teardown.

```mermaid
sequenceDiagram
participant API as "FastAPI route"
participant RT as "llama_runtime.ensure_model"
participant CFG as "LlamaConfig"
participant MGR as "LlamaServerManager"
participant SRV as "llama-server process"
participant CLI as "LlamaClient"
API->>RT : ensure_model(model_path, mmproj_path?)
RT->>RT : resolve paths, validate file exists
RT->>CFG : _get_base_config().with_model_path(...)
CFG-->>RT : validated config
RT->>MGR : start(replace_existing=True) if needed
MGR->>SRV : spawn process with args
MGR->>MGR : poll health_url until ready
MGR-->>RT : success message
RT->>CLI : LlamaClient.from_config(config)
CLI-->>API : client instance
```

**Diagram sources**
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_config.py:92-159](file://FastAPI_services/src/llama/llama_config.py#L92-L159)
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)
- [llama_client.py:63-71](file://FastAPI_services/src/llama/llama_client.py#L63-L71)

## Detailed Component Analysis

### llama_runtime: Singleton Manager and Lifecycle
- Process-wide state:
  - _manager: current LlamaServerManager instance
  - _loaded_model and _loaded_mmproj: last successfully loaded model and projector paths
  - _base_config: lazily created base configuration inherited across calls
  - _lock: threading.Lock guarding all mutations
- ensure_model:
  - Resolves and validates model_path; raises FileNotFoundError if missing.
  - Optionally resolves mmproj_path for vision models.
  - Builds a derived config from base_config with the requested model and projector.
  - Validates config (server binary, shared libs, model file, optional mmproj).
  - Determines need_start based on manager existence, model/projector change, and reachability.
  - On switch: stops previous manager (best-effort), creates new manager, starts it, and updates tracked state.
  - On reuse: keeps manager.config in sync so client inherits updated settings.
  - Returns a LlamaClient built from the manager’s config.
- stop_runtime:
  - Stops the managed server and clears global state. Called during FastAPI lifespan teardown.

```mermaid
flowchart TD
Start(["ensure_model entry"]) --> Resolve["Resolve model_path and optional mmproj_path"]
Resolve --> Exists{"Model file exists?"}
Exists --> |No| RaiseFile["Raise FileNotFoundError"]
Exists --> |Yes| BaseCfg["_get_base_config()"]
BaseCfg --> Derive["base.with_model_path(path, projector)"]
Derive --> Validate["config.validate(require_model=True)"]
Validate --> Decide{"need_start?"}
Decide --> |No| SyncCfg["Sync manager.config"]
Decide --> |Yes| StopPrev["Stop previous manager (best-effort)"]
StopPrev --> NewMgr["Create LlamaServerManager(config)"]
NewMgr --> StartMgr["manager.start(replace_existing=True)"]
StartMgr --> Success{"Start succeeded?"}
Success --> |No| ResetState["Reset globals and raise LlamaServerError"]
Success --> |Yes| TrackState["Set _loaded_model/_loaded_mmproj"]
TrackState --> ReturnClient["Return LlamaClient.from_config(config)"]
SyncCfg --> ReturnClient
RaiseFile --> End(["Exit"])
ReturnClient --> End
ResetState --> End
```

**Diagram sources**
- [llama_runtime.py:22-91](file://FastAPI_services/src/llama_runtime.py#L22-L91)

**Section sources**
- [llama_runtime.py:15-107](file://FastAPI_services/src/llama_runtime.py#L15-L107)

### LlamaConfig: Configuration Inheritance and Validation
- Construction:
  - from_env loads .env variables and resolves server_bin, model_path, host, port, timeouts, temperature, and max_tokens.
  - With explicit model_path override, it wins over MODEL_PATH and filename defaults.
- Copying:
  - with_model_path returns a new config pointing at a different GGUF and optional mmproj, preserving other settings.
- Validation:
  - Checks server binary presence and size sanity.
  - Optionally requires model file to exist.
  - Optionally checks mmproj file existence.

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
+bin_dir() Path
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
- [llama_config.py:92-186](file://FastAPI_services/src/llama/llama_config.py#L92-L186)

### LlamaServerManager: Process Lifecycle and Health Checks
- start:
  - Optionally stops any existing server on the same port.
  - Spawns llama-server with model path, host, port, and optional --mmproj.
  - Polls health_url until reachable or timeout.
  - Raises LlamaServerError on launch failure, early exit, or timeout.
- stop:
  - Terminates the process, waits with fallback kill, and optionally kills by port.
  - Warns if something still responds at health_url.
- Reachability:
  - is_reachable performs an HTTP GET to health_url with a short timeout.

```mermaid
flowchart TD
SStart(["start()"]) --> Replace{"replace_existing and reachable?"}
Replace --> |Yes| KillPort["stop_on_port(port)"]
Replace --> |No| CheckProc{"process running?"}
KillPort --> CheckProc
CheckProc --> |Yes| StopProc["stop(also_by_port=False)"]
CheckProc --> |No| BuildArgs["Build argv with model/host/port/mmproj"]
StopProc --> BuildArgs
BuildArgs --> Spawn["subprocess.Popen(..., stdout/stderr=DEVNULL)"]
Spawn --> Loop["Poll health_url until deadline"]
Loop --> Healthy{"Healthy?"}
Healthy --> |Yes| LogReady["Log readiness with pid/model"]
Healthy --> |No| Alive{"Process alive?"}
Alive --> |No| RaiseEarly["Raise LlamaServerError (early exit)"]
Alive --> |Yes| Sleep["sleep(0.5) and retry"]
Sleep --> Loop
LogReady --> Done(["Return status"])
RaiseEarly --> Done
```

**Diagram sources**
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)

**Section sources**
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)

### LlamaClient: HTTP Interface to llama-server
- from_config constructs a client with base_url, temperature, effective_max_tokens, and request timeout.
- chat_completion posts JSON to /v1/chat/completions and parses JSON response.
- generate extracts assistant text, supporting reasoning models via helper utilities.
- stream_deltas yields SSE chunks for streaming replies.

```mermaid
classDiagram
class LlamaClient {
+str base_url
+float temperature
+int max_tokens
+_timeout float
+from_config(config) LlamaClient
+chat_completions_url() str
+chat_completion(messages, ...) dict
+generate(messages, ...) str
+generate_with_meta(messages) tuple
+stream_deltas(messages, ...) Iterator~str~
}
```

**Diagram sources**
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)

**Section sources**
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)

### Integration Points and Error Handling
- FastAPI integration:
  - Lifespan calls stop_runtime on shutdown to release the managed server.
  - Chat routes resolve model and optional mmproj from catalog, then call ensure_model. Errors are mapped to HTTP status codes (e.g., 500 for missing files, 502 for server startup failures).
- Exception types:
  - LlamaServerError indicates server lifecycle issues.
  - LlamaClientError indicates HTTP or parsing failures.

```mermaid
sequenceDiagram
participant Route as "FastAPI route"
participant Cat as "local_models_catalog"
participant RT as "llama_runtime"
participant Mgr as "LlamaServerManager"
participant Err as "Exceptions"
Route->>Cat : find_local_model(id)
Cat-->>Route : entry{filename, mmproj_filename}
Route->>Cat : resolve_model_file / resolve_mmproj_file
Cat-->>Route : Path objects
Route->>RT : ensure_model(model_path, mmproj_path)
RT->>Mgr : start(replace_existing=True)
alt Startup fails
Mgr-->>RT : raises LlamaServerError
RT-->>Route : propagate
Route-->>Route : map to HTTP 502
else Success
Mgr-->>RT : ready
RT-->>Route : LlamaClient
end
```

**Diagram sources**
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

**Section sources**
- [main.py:71-86](file://FastAPI_services/main.py#L71-L86)
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

## Dependency Analysis
- llama_runtime depends on:
  - LlamaConfig for configuration and validation.
  - LlamaServerManager for process control.
  - LlamaClient for HTTP communication.
  - local_models_catalog.app_root for resolving project directories.
  - env_load indirectly via LlamaConfig.from_env.
- LlamaConfig depends on:
  - env_load for .env.
  - llama_utils for reasoning model detection and default tokens.
- LlamaServerManager depends on:
  - requests for health checks.
  - subprocess for spawning llama-server.
- LlamaClient depends on:
  - requests for HTTP calls.
  - llama_utils for assistant text extraction.

```mermaid
graph LR
RT["llama_runtime"] --> CFG["LlamaConfig"]
RT --> MGR["LlamaServerManager"]
RT --> CLI["LlamaClient"]
CFG --> ENV["env_load"]
CFG --> UTIL["llama_utils"]
MGR --> REQ["requests"]
MGR --> SUB["subprocess"]
CLI --> REQ
CLI --> UTIL
RT --> CAT["local_models_catalog"]
```

**Diagram sources**
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [env_load.py:1-20](file://FastAPI_services/src/env_load.py#L1-L20)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)

**Section sources**
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)

## Performance Considerations
- Model switching cost: Switching GGUF files triggers a full server restart. Prefer batching requests under one model to minimize restart overhead.
- Large quantization impact: Q8_0 models can be slow to become healthy on CPU. Increase start_timeout_sec or use smaller quants like Q4_K_M.
- Streaming vs non-streaming: Use stream_deltas for long responses to reduce latency and improve UX.
- Timeouts: Adjust request_timeout_sec for heavy workloads; adjust start_timeout_sec for large models.
- Memory constraints: If OOM occurs, choose smaller models or increase system memory. Monitor server logs for early termination.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Missing GGUF file:
  - Ensure the GGUF exists under Local_llm/ and is referenced correctly in the catalog.
  - ensure_model raises FileNotFoundError before attempting to start the server.
- Incomplete llama-server binary:
  - Validation detects small binaries and missing libllama-server-impl.so; rebuild llama-server.
- Server does not become healthy:
  - Check LLAMA_SERVER_BIN path, LD_LIBRARY_PATH, and model path.
  - Increase start_timeout_sec for large models.
- Port conflicts:
  - stop_on_port attempts to kill processes bound to the configured port; verify no stale servers remain.
- Vision model without projector:
  - If mmproj is missing, the server starts without vision; attach a valid mmproj to enable image understanding.
- Application shutdown leaks:
  - Ensure stop_runtime is called during lifespan teardown to release the managed server.

**Section sources**
- [llama_config.py:161-186](file://FastAPI_services/src/llama/llama_config.py#L161-L186)
- [llama_server_manager.py:53-137](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L137)
- [llama_runtime.py:37-107](file://FastAPI_services/src/llama_runtime.py#L37-L107)
- [main.py:71-86](file://FastAPI_services/main.py#L71-L86)

## Conclusion
The llama_runtime module provides a robust, thread-safe, process-wide manager for local llama-server instances. It validates inputs, handles projector files for vision models, automatically restarts when models change, and ensures clean shutdown. By leveraging LlamaConfig inheritance and LlamaServerManager lifecycle control, applications can switch GGUF models seamlessly while maintaining consistent behavior and clear error reporting.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Practical Usage Examples

- Load a GGUF model:
  - Resolve the GGUF path under Local_llm/.
  - Call ensure_model with the resolved path.
  - The function validates the file, builds a config, starts the server if needed, and returns a LlamaClient.

- Switch between different GGUF files:
  - Call ensure_model again with a different model path.
  - The runtime compares the new path and projector against the currently loaded ones.
  - If changed, it stops the previous server and starts a new one with the new model.

- Handle memory constraints:
  - Choose smaller quantizations (e.g., Q4_K_M) to reduce memory pressure.
  - Increase start_timeout_sec for large models.
  - Use streaming responses to avoid long blocking calls.

- Enable vision for a model:
  - Attach an mmproj file to the model entry in the catalog.
  - Pass the mmproj path to ensure_model alongside the model path.
  - The server will start with --mmproj if the file exists.

- Graceful shutdown:
  - Ensure stop_runtime is invoked during application teardown to terminate the managed server and free resources.

[No sources needed since this section provides general guidance]
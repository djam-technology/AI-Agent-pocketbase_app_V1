# Llama Runtime Integration

<cite>
**Referenced Files in This Document**
- [llama_server_manager.py](file://FastAPI_services/src/llama/llama_server_manager.py)
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
- [llama_config.py](file://FastAPI_services/src/llama/llama_config.py)
- [llama_utils.py](file://FastAPI_services/src/llama/llama_utils.py)
- [exceptions.py](file://FastAPI_services/src/llama/exceptions.py)
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [local_models_catalog.py](file://FastAPI_services/src/local_models_catalog.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [env_load.py](file://FastAPI_services/src/env_load.py)
- [main.py](file://FastAPI_services/main.py)
- [README.md](file://README.md)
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
This document explains the local GGUF model integration powered by llama.cpp. It covers how the application manages a local `llama-server` process, exposes an OpenAI-compatible HTTP interface for chat completions, configures sampling and timeouts, handles streaming responses, and provides robust error recovery and resource cleanup. It also includes setup guidance for running `llama-server`, preparing GGUF models, tuning performance, and troubleshooting common issues such as out-of-memory errors, model loading failures, and connection problems.

## Project Structure
The integration lives under `FastAPI_services/src/llama/` and is wired into the FastAPI service through `llama_runtime.py` and `main.py`. The key pieces are:

- Process lifecycle manager for `llama-server`
- Configuration loader from environment variables
- OpenAI-compatible HTTP client for chat completions
- Utilities for reasoning models and assistant text extraction
- Runtime singleton that starts or switches the server on demand
- Catalog of local GGUF models and mmproj projectors
- Chat session orchestration that integrates with both online and local providers

```mermaid
graph TB
subgraph "FastAPI Service"
A["main.py<br/>Routes + Streaming"]
B["llama_runtime.py<br/>Process-wide lifecycle"]
C["local_models_catalog.py<br/>GGUF catalog + mmproj"]
D["chat_session.py<br/>Conversation memory"]
end
subgraph "Llama Integration"
E["llama_server_manager.py<br/>Start / stop / health"]
F["llama_config.py<br/>Paths + env settings"]
G["llama_client.py<br/>OpenAI-compatible client"]
H["llama_utils.py<br/>Reasoning helpers"]
I["exceptions.py<br/>Custom errors"]
end
A --> B
B --> E
B --> F
B --> G
A --> C
A --> D
G --> H
G --> I
E --> I
F --> I
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_utils.py:8-36](file://FastAPI_services/src/llama/llama_utils.py#L8-L36)
- [local_models_catalog.py:150-189](file://FastAPI_services/src/local_models_catalog.py#L150-L189)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)

**Section sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_utils.py:8-36](file://FastAPI_services/src/llama/llama_utils.py#L8-L36)
- [local_models_catalog.py:150-189](file://FastAPI_services/src/local_models_catalog.py#L150-L189)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)

## Core Components
- LlamaServerManager: Starts, stops, and health-checks the external `llama-server` process. It sets shared library paths, waits for readiness, and enforces timeouts.
- LlamaConfig: Loads configuration from `.env` and code defaults, resolves paths, computes URLs, validates binaries and model files, and supports switching models without rebuilding everything.
- LlamaClient: An OpenAI-compatible HTTP client that posts to `/v1/chat/completions`, supports non-streaming and streaming responses, and extracts assistant text including reasoning-only outputs.
- LlamaRuntime: A process-wide manager that ensures a single `llama-server` instance is running for the selected GGUF and optional mmproj projector, restarting when needed.
- Local Models Catalog: Persists and validates GGUF filenames, mmproj attachments, and visibility flags; protects against path traversal.
- ChatSession: Orchestrates conversation history, RAG context injection, and persistence while remaining provider-agnostic (online or local).

**Section sources**
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [local_models_catalog.py:110-189](file://FastAPI_services/src/local_models_catalog.py#L110-L189)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)

## Architecture Overview
The FastAPI service exposes OpenAI-style endpoints. When a user selects a local model, the service resolves the GGUF file and optional mmproj, then uses `llama_runtime.ensure_model` to start or switch `llama-server`. Requests flow through `ChatSession`, which builds prompts and calls either an online client or `LlamaClient`. Streaming replies are returned as Server-Sent Events.

```mermaid
sequenceDiagram
participant Browser as "Browser"
participant FastAPI as "FastAPI main.py"
participant Catalog as "local_models_catalog.py"
participant Runtime as "llama_runtime.py"
participant Manager as "LlamaServerManager"
participant Client as "LlamaClient"
participant Server as "llama-server"
Browser->>FastAPI : POST /v1/chat/completions
FastAPI->>Catalog : find_local_model(id)
Catalog-->>FastAPI : {filename, mmproj_filename}
FastAPI->>Runtime : ensure_model(gguf_path, mmproj_path?)
Runtime->>Manager : start(replace_existing=True)
Manager->>Server : spawn process with -m <gguf> --host --port
Manager->>Server : GET /health until ready
Server-->>Manager : 200 OK
Manager-->>Runtime : ready
Runtime-->>FastAPI : LlamaClient.from_config()
FastAPI->>Client : stream_deltas(messages, sampling)
Client->>Server : POST /v1/chat/completions (stream=true)
Server-->>Client : SSE deltas
Client-->>FastAPI : delta content
FastAPI-->>Browser : SSE events
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [local_models_catalog.py:150-189](file://FastAPI_services/src/local_models_catalog.py#L150-L189)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)
- [llama_client.py:134-176](file://FastAPI_services/src/llama/llama_client.py#L134-L176)

## Detailed Component Analysis

### LlamaServerManager
Manages the external `llama-server` process lifecycle:
- Start: Builds command-line arguments, sets `LD_LIBRARY_PATH`, launches the process, and polls `/health` until healthy or timeout.
- Stop: Terminates the managed process and optionally kills any lingering process bound to the configured port.
- Health checks: Uses `requests.get` to verify reachability.

Key behaviors:
- Avoids pipe deadlocks by discarding stdout/stderr.
- Enforces startup timeout and raises a custom error if the server exits early or times out.
- Supports replacing an existing server on the same port.

```mermaid
flowchart TD
Start(["start()"]) --> CheckReplace{"replace_existing and reachable?"}
CheckReplace --> |Yes| KillExisting["stop_on_port(port)"]
CheckReplace --> |No| SkipKill["Skip kill"]
KillExisting --> Launch["subprocess.Popen(argv, env=LD_LIBRARY_PATH)"]
SkipKill --> Launch
Launch --> PollHealth["Poll /health every 0.5s"]
PollHealth --> Healthy{"Healthy?"}
Healthy --> |Yes| Ready["Return status message"]
Healthy --> |No| Running{"Process still running?"}
Running --> |No| FailEarly["Raise LlamaServerError"]
Running --> |Yes| Timeout{"Within start_timeout_sec?"}
Timeout --> |Yes| PollHealth
Timeout --> |No| FailTimeout["Raise LlamaServerError"]
```

**Diagram sources**
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)

**Section sources**
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)

### LlamaConfig
Holds all runtime configuration for a local `llama-server`:
- Paths: `server_bin`, `model_path`, optional `mmproj_path`.
- Network: `host`, `port`, derived `base_url`, `health_url`, `chat_completions_url`.
- Sampling and timeouts: `temperature`, `max_tokens`, `start_timeout_sec`, `request_timeout_sec`.
- Environment loading: `from_env` reads `.env` keys like `LLAMA_SERVER_BIN`, `MODEL_PATH`, `LLAMA_SERVER_HOST`, `LLAMA_SERVER_PORT`, `LLAMA_START_TIMEOUT_SEC`, `LLAMA_REQUEST_TIMEOUT_SEC`, `LLAMA_TEMPERATURE`, `LLAMA_MAX_TOKENS`.
- Validation: Ensures binary exists, is not incomplete, and optionally checks model and mmproj files.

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
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [env_load.py:15-20](file://FastAPI_services/src/env_load.py#L15-L20)

### LlamaClient
HTTP client mirroring OpenAI-compatible chat completions:
- Non-streaming: `chat_completion` returns full JSON body; `generate` extracts assistant text only.
- Streaming: `stream_deltas` yields incremental content tokens from SSE.
- Payload builder: Accepts `temperature`, `max_tokens`, `repeat_penalty`, and forwards `stream`.
- Reasoning support: Uses helper to fall back to `reasoning_content` when `content` is empty.

```mermaid
sequenceDiagram
participant Caller as "Caller"
participant Client as "LlamaClient"
participant Server as "llama-server"
Caller->>Client : generate(messages, sampling)
Client->>Client : _payload(messages, sampling)
Client->>Server : POST /v1/chat/completions (non-stream)
Server-->>Client : JSON response
Client->>Client : extract_assistant_text(message)
Client-->>Caller : reply text
Caller->>Client : stream_deltas(messages, sampling)
Client->>Server : POST /v1/chat/completions (stream=true)
loop SSE chunks
Server-->>Client : data : {"choices" : [{"delta" : {"content" : ...}}]}
Client-->>Caller : yield delta
end
```

**Diagram sources**
- [llama_client.py:41-176](file://FastAPI_services/src/llama/llama_client.py#L41-L176)
- [llama_utils.py:19-36](file://FastAPI_services/src/llama/llama_utils.py#L19-L36)

**Section sources**
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_utils.py:8-36](file://FastAPI_services/src/llama/llama_utils.py#L8-L36)

### LlamaRuntime
Process-wide manager ensuring a single `llama-server` instance per GGUF/mmproj combination:
- Validates GGUF and optional mmproj paths.
- Compares current state to decide whether to restart.
- Gracefully stops previous server before starting a new one.
- Returns a `LlamaClient` built from the active config.

```mermaid
flowchart TD
Ensure(["ensure_model(model_path, mmproj_path)"]) --> Validate["Validate paths exist"]
Validate --> BuildConfig["Build LlamaConfig.with_model_path(...)"]
BuildConfig --> Compare{"Need start?"}
Compare --> |No| SyncConfig["Sync manager.config"]
Compare --> |Yes| StopPrev["Stop previous manager (best-effort)"]
StopPrev --> StartNew["Create LlamaServerManager(config).start()"]
StartNew --> Success{"Started?"}
Success --> |Yes| ReturnClient["Return LlamaClient.from_config()"]
Success --> |No| Cleanup["Reset globals and raise"]
SyncConfig --> ReturnClient
```

**Diagram sources**
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)

**Section sources**
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)

### Local Models Catalog
Persists and validates GGUF files and mmproj projectors:
- Sanitizes filenames and prevents path traversal.
- Resolves mmproj files within `Local_llm/` or its subfolders.
- Tracks enabled/disabled models and vision capability based on mmproj presence.
- Provides APIs to add, update, delete, and attach/clear mmproj files.

```mermaid
flowchart TD
Add["add_local_model(display_name, filename, bytes)"] --> Sanitize["sanitize_gguf_filename()"]
Sanitize --> Resolve["resolve_model_file()"]
Resolve --> Write["Write GGUF to Local_llm/"]
Write --> Save["Save catalog entry"]
Attach["set_local_mmproj(model_id, filename, bytes)"] --> SanitizeMM["sanitize_gguf_filename()"]
SanitizeMM --> ResolveMM["resolve_mmproj_file()"]
ResolveMM --> WriteMM["Write mmproj to Local_llm/"]
WriteMM --> UpdateEntry["Update mmproj_filename in catalog"]
```

**Diagram sources**
- [local_models_catalog.py:110-189](file://FastAPI_services/src/local_models_catalog.py#L110-L189)
- [local_models_catalog.py:212-319](file://FastAPI_services/src/local_models_catalog.py#L212-L319)

**Section sources**
- [local_models_catalog.py:110-189](file://FastAPI_services/src/local_models_catalog.py#L110-L189)
- [local_models_catalog.py:212-319](file://FastAPI_services/src/local_models_catalog.py#L212-L319)

### ChatSession
Orchestrates multi-turn conversations:
- Persists user and assistant messages.
- Builds system prompt and appends retrieved knowledge base context when RAG is enabled.
- Calls the injected LLM client (`OpenRouterClient` or `LlamaClient`) via the `generate` protocol.
- Maintains in-memory history for fast access.

**Section sources**
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)

## Dependency Analysis
High-level dependencies between components:

```mermaid
graph LR
Main["main.py"] --> Runtime["llama_runtime.py"]
Runtime --> Manager["llama_server_manager.py"]
Runtime --> Config["llama_config.py"]
Runtime --> Client["llama_client.py"]
Client --> Utils["llama_utils.py"]
Client --> Ex["exceptions.py"]
Manager --> Ex
Config --> Ex
Main --> Catalog["local_models_catalog.py"]
Main --> Session["chat_session.py"]
Session --> Ex
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_utils.py:8-36](file://FastAPI_services/src/llama/llama_utils.py#L8-L36)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)
- [local_models_catalog.py:150-189](file://FastAPI_services/src/local_models_catalog.py#L150-L189)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)

**Section sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_utils.py:8-36](file://FastAPI_services/src/llama/llama_utils.py#L8-L36)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)
- [local_models_catalog.py:150-189](file://FastAPI_services/src/local_models_catalog.py#L150-L189)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)

## Performance Considerations
- Model size and quantization: Prefer single-file instruct GGUFs around 0.4–1.1 GB for CPU. Larger models load slower and may be impractical on CPU.
- Quantization choice: Q4_K_M offers a good balance; Q8_0 can be slow on CPU.
- Token limits: Use sensible `max_tokens`; reasoning models may need higher values.
- Timeouts: Tune `start_timeout_sec` for large quants; tune `request_timeout_sec` for long generations.
- Memory usage: Keep model sizes modest; avoid multi-shard or very large checkpoints.
- Streaming: Use streaming to reduce perceived latency and improve responsiveness.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:

- Out-of-memory errors
  - Reduce model size or switch to a smaller quantization.
  - Avoid multi-shard files and very large checkpoints.
  - Monitor system memory and consider using a smaller model family.

- Model loading failures
  - Ensure the GGUF file is a single-file instruct model.
  - Verify `MODEL_PATH` or uploaded filename resolves correctly.
  - Confirm `llama-server` binary is complete and shared libraries are available.

- Connection problems
  - Check `LLAMA_SERVER_HOST` and `LLAMA_SERVER_PORT` match where `llama-server` listens.
  - Verify `/health` responds before sending requests.
  - Increase `start_timeout_sec` if large models take time to initialize.

- Empty or partial responses
  - Increase `max_tokens`, especially for reasoning models.
  - Inspect `reasoning_content` fallback behavior.
  - For image OCR turns, ensure Tesseract finds readable text.

- Resource cleanup
  - On shutdown, the runtime stops the managed `llama-server`.
  - If a process remains, use port-based cleanup to free the port.

**Section sources**
- [llama_server_manager.py:53-137](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L137)
- [llama_config.py:161-186](file://FastAPI_services/src/llama/llama_config.py#L161-L186)
- [llama_client.py:106-176](file://FastAPI_services/src/llama/llama_client.py#L106-L176)
- [llama_runtime.py:94-107](file://FastAPI_services/src/llama_runtime.py#L94-L107)
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)

## Conclusion
The llama.cpp integration provides a robust, OpenAI-compatible local chat experience. It manages the `llama-server` lifecycle, validates configurations, streams responses efficiently, and integrates seamlessly with conversation memory and RAG. With careful model selection, quantization, and timeout tuning, it delivers responsive local inference suitable for small to medium workloads on CPU.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Setup Instructions
- Build `llama-server` inside the project folder following the repository’s build steps.
- Place a single-file instruct GGUF under `Local_llm/` and register it via Settings.
- Optionally attach an mmproj GGUF for vision-capable models.
- Configure `.env` keys for hosts, ports, timeouts, and sampling parameters.
- Start the app and select a local model in the UI; the service will start or switch `llama-server` automatically.

**Section sources**
- [README.md:441-467](file://README.md#L441-L467)
- [llama_config.py:92-142](file://FastAPI_services/src/llama/llama_config.py#L92-L142)
- [local_models_catalog.py:212-319](file://FastAPI_services/src/local_models_catalog.py#L212-L319)

### Configuration Options
- Temperature: Controls randomness; default is low for stability.
- Max tokens: Suggested defaults vary by model type; reasoning models may require more.
- Timeouts: Startup and request timeouts should reflect model size and hardware.
- Host/port: Must match where `llama-server` binds.
- Repeat penalty: Can help reduce repetition in generated text.

**Section sources**
- [llama_config.py:44-142](file://FastAPI_services/src/llama/llama_config.py#L44-L142)
- [llama_client.py:27-61](file://FastAPI_services/src/llama/llama_client.py#L27-L61)
- [main.py:1026-1037](file://FastAPI_services/main.py#L1026-L1037)

### Monitoring Approaches
- Health endpoint: Use `/health` to confirm service liveness.
- Server health: `LlamaServerManager.is_reachable` polls `/health` on the configured port.
- Logs: Enable logging to observe startup, streaming, and errors.
- Catalog inspection: List local models and mmproj attachments via Settings endpoints.

**Section sources**
- [main.py:512-514](file://FastAPI_services/main.py#L512-L514)
- [llama_server_manager.py:30-35](file://FastAPI_services/src/llama/llama_server_manager.py#L30-L35)
- [local_models_catalog.py:158-189](file://FastAPI_services/src/local_models_catalog.py#L158-L189)
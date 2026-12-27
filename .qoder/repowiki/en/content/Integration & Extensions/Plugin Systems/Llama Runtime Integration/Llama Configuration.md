# Llama Configuration

<cite>
**Referenced Files in This Document**
- [llama_config.py](file://FastAPI_services/src/llama/llama_config.py)
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
- [llama_server_manager.py](file://FastAPI_services/src/llama/llama_server_manager.py)
- [llama_utils.py](file://FastAPI_services/src/llama/llama_utils.py)
- [exceptions.py](file://FastAPI_services/src/llama/exceptions.py)
- [env_load.py](file://FastAPI_services/src/env_load.py)
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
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
This document explains the LlamaConfig system that manages llama.cpp runtime configuration for local GGUF models. It covers configuration file structure, environment variable overrides, dynamic configuration updates, model-specific settings such as temperature ranges and token limits, validation and default handling, inheritance patterns, programmatic setup, runtime modification, best practices, security considerations, migration procedures, and troubleshooting guidance.

The implementation is centered around a dataclass-based configuration object, environment-driven loading, process management for llama-server, and an OpenAI-compatible HTTP client. The system supports reasoning models, optional multimodal projector files, and safe defaults derived from model filenames.

## Project Structure
The relevant code lives under `FastAPI_services/src/llama/` with supporting runtime glue in `FastAPI_services/src/llama_runtime.py`. Environment loading is provided by `FastAPI_services/src/env_load.py`, and documentation references are in the project READMEs.

```mermaid
graph TB
A["FastAPI Services"] --> B["Llama Runtime<br/>llama_runtime.py"]
B --> C["LlamaConfig<br/>llama_config.py"]
B --> D["LlamaServerManager<br/>llama_server_manager.py"]
B --> E["LlamaClient<br/>llama_client.py"]
C --> F["Environment Loader<br/>env_load.py"]
C --> G["Utilities<br/>llama_utils.py"]
E --> H["llama-server HTTP API"]
D --> I["llama-server Process"]
```

**Diagram sources**
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [env_load.py:1-20](file://FastAPI_services/src/env_load.py#L1-L20)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)

**Section sources**
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [env_load.py:1-20](file://FastAPI_services/src/env_load.py#L1-L20)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [README.md:88-103](file://README.md#L88-L103)
- [README_fastapi.md:56-69](file://FastAPI_services/README_fastapi.md#L56-L69)

## Core Components
- LlamaConfig: Immutable-ish dataclass holding server paths, host/port, timeouts, sampling parameters, and optional mmproj path. Provides helpers to compute URLs, effective max tokens, and validation.
- LlamaServerManager: Lifecycle manager for the llama-server process, including start, stop, health checks, and environment preparation.
- LlamaClient: HTTP client for llama-server’s OpenAI-compatible chat completions endpoint, with streaming support and response parsing.
- Utilities: Helpers for reasoning model detection, default token limits, and assistant text extraction.
- Exceptions: Custom exceptions for server and client errors.
- Environment loader: Loads `.env` into the process environment without failing if missing.

Key responsibilities:
- Load configuration from `.env` and code defaults.
- Validate binaries, shared libraries, and model files.
- Start or reuse a llama-server process bound to configured host/port.
- Build requests with temperature, max_tokens, repeat_penalty, and stream flags.
- Provide per-request overrides while preserving base configuration.

**Section sources**
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_utils.py:8-36](file://FastAPI_services/src/llama/llama_utils.py#L8-L36)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)
- [env_load.py:15-20](file://FastAPI_services/src/env_load.py#L15-L20)

## Architecture Overview
The runtime composes configuration, process management, and HTTP communication.

```mermaid
sequenceDiagram
participant App as "Application"
participant Runtime as "llama_runtime.ensure_model"
participant Config as "LlamaConfig"
participant Manager as "LlamaServerManager"
participant Server as "llama-server"
participant Client as "LlamaClient"
App->>Runtime : ensure_model(model_path, mmproj_path?)
Runtime->>Config : from_env(base_dir, model_path?, models_dir, env_file)
Config-->>Runtime : validated config
Runtime->>Manager : start(replace_existing=True)
Manager->>Server : launch with -m model --host --port [--mmproj]
Manager->>Server : poll /health until ready
Manager-->>Runtime : ready message
Runtime->>Client : from_config(manager.config)
Client-->>App : client instance
App->>Client : generate(messages, sampling overrides?)
Client->>Server : POST /v1/chat/completions
Server-->>Client : JSON or SSE stream
Client-->>App : reply text or deltas
```

**Diagram sources**
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_config.py:92-142](file://FastAPI_services/src/llama/llama_config.py#L92-L142)
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)
- [llama_client.py:63-71](file://FastAPI_services/src/llama/llama_client.py#L63-L71)
- [llama_client.py:77-123](file://FastAPI_services/src/llama/llama_client.py#L77-L123)

## Detailed Component Analysis

### LlamaConfig
LlamaConfig encapsulates all runtime settings for llama-server and provides:
- Path resolution for server binary and model files.
- URL helpers for health and chat endpoints.
- Effective max tokens based on explicit setting or model filename heuristics.
- Reasoning model detection via model name.
- Validation of binaries, shared libraries, model, and optional mmproj.
- Environment-driven construction through `from_env`.
- Immutable-style update via `with_model_path`.

Configuration precedence:
- Explicit `model_path` argument wins over `MODEL_PATH` and default filename.
- Environment variables override defaults for host, port, timeouts, temperature, and max tokens.
- Defaults include loopback host, standard ports, reasonable timeouts, and conservative temperature.

Model-specific behavior:
- `effective_max_tokens` returns explicit value when set; otherwise uses heuristic based on model filename.
- `is_reasoning_model` detects R1/DeepSeek-style models by filename substring.

Validation rules:
- Server binary must exist.
- If binary size is small and shared library is missing, raise a specific error indicating incomplete build.
- Optional model check can be enforced.
- Optional mmproj path must exist when provided.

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
- [llama_config.py:16-186](file://FastAPI_services/src/llama/llama_config.py#L16-L186)
- [llama_utils.py:8-16](file://FastAPI_services/src/llama/llama_utils.py#L8-L16)

### LlamaServerManager
Manages the lifecycle of the llama-server process:
- Starts the process with `-m`, `--host`, `--port`, and optional `--mmproj`.
- Prepares environment so the server can find shared libraries via `LD_LIBRARY_PATH`.
- Polls `/health` until ready within `start_timeout_sec`.
- Stops processes gracefully and optionally kills lingering processes by port.
- Reports status messages and raises `LlamaServerError` on failures.

```mermaid
flowchart TD
Start(["Start"]) --> CheckReachable{"Already reachable?"}
CheckReachable --> |Yes| StopExisting["Stop existing by port"]
CheckReachable --> |No| PrepareEnv["Prepare LD_LIBRARY_PATH"]
StopExisting --> PrepareEnv
PrepareEnv --> Launch["Launch llama-server with args"]
Launch --> WaitHealth["Poll /health until ready"]
WaitHealth --> Healthy{"Healthy?"}
Healthy --> |Yes| Ready["Return ready message"]
Healthy --> |No| Timeout{"Timeout reached?"}
Timeout --> |No| WaitHealth
Timeout --> |Yes| Error["Raise LlamaServerError"]
```

**Diagram sources**
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)

**Section sources**
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)

### LlamaClient
HTTP client for llama-server’s OpenAI-compatible chat completions:
- Builds payloads with messages, temperature, max_tokens, repeat_penalty, and stream flag.
- Supports non-streaming and streaming responses.
- Extracts assistant text, handling reasoning models that emit `reasoning_content`.
- Raises `LlamaClientError` on network or JSON issues and malformed responses.

```mermaid
sequenceDiagram
participant Caller as "Caller"
participant Client as "LlamaClient"
participant Server as "llama-server"
Caller->>Client : chat_completion(messages, temperature?, max_tokens?, repeat_penalty?)
Client->>Client : _payload()
Client->>Server : POST /v1/chat/completions (JSON)
Server-->>Client : JSON response
Client-->>Caller : full JSON body
Caller->>Client : generate(messages, sampling?)
Client->>Client : extract_assistant_text(message)
Client-->>Caller : assistant text
```

**Diagram sources**
- [llama_client.py:41-61](file://FastAPI_services/src/llama/llama_client.py#L41-L61)
- [llama_client.py:77-123](file://FastAPI_services/src/llama/llama_client.py#L77-L123)
- [llama_utils.py:19-36](file://FastAPI_services/src/llama/llama_utils.py#L19-L36)

**Section sources**
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_utils.py:19-36](file://FastAPI_services/src/llama/llama_utils.py#L19-L36)

### Llama Runtime
Process-wide orchestration for on-demand local models:
- Lazily loads base configuration from `.env` with placeholder model path.
- Ensures model exists and validates before starting server.
- Reuses or restarts llama-server when model or mmproj changes or process is unreachable.
- Returns a `LlamaClient` built from current manager configuration.

```mermaid
flowchart TD
Entry(["ensure_model(model_path, mmproj_path?)"]) --> Validate["Validate model file"]
Validate --> BaseCfg["Get base config from .env"]
BaseCfg --> NewCfg["Create config with model_path and mmproj_path"]
NewCfg --> ValidateCfg["Validate config (require_model=True)"]
ValidateCfg --> NeedStart{"Need start?"}
NeedStart --> |Yes| StopPrev["Stop previous manager"]
StopPrev --> StartMgr["Start new LlamaServerManager"]
StartMgr --> Success{"Started?"}
Success --> |Yes| ReturnClient["Return LlamaClient.from_config"]
Success --> |No| RaiseErr["Raise LlamaServerError"]
NeedStart --> |No| SyncCfg["Sync manager.config"]
SyncCfg --> ReturnClient
```

**Diagram sources**
- [llama_runtime.py:22-91](file://FastAPI_services/src/llama_runtime.py#L22-L91)

**Section sources**
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)

## Dependency Analysis
Components depend on each other as follows:
- `llama_runtime` depends on `LlamaConfig`, `LlamaServerManager`, and `LlamaClient`.
- `LlamaConfig` depends on environment loader and utilities.
- `LlamaServerManager` depends on `LlamaConfig` and raises custom exceptions.
- `LlamaClient` depends on utilities for response parsing and raises custom exceptions.

```mermaid
graph LR
Runtime["llama_runtime.py"] --> Config["llama_config.py"]
Runtime --> Manager["llama_server_manager.py"]
Runtime --> Client["llama_client.py"]
Config --> Env["env_load.py"]
Config --> Utils["llama_utils.py"]
Manager --> Ex["exceptions.py"]
Client --> Ex
```

**Diagram sources**
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [env_load.py:1-20](file://FastAPI_services/src/env_load.py#L1-L20)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

**Section sources**
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [env_load.py:1-20](file://FastAPI_services/src/env_load.py#L1-L20)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

## Performance Considerations
- Use quantized GGUF models (e.g., Q4_K_M) for CPU performance. Larger models like Q8_0 load slower and may require increased startup timeout.
- Default temperature is conservative; increase for creativity but expect more variability.
- Set `max_tokens` explicitly for long outputs; otherwise, defaults are chosen based on model type.
- Increase `LLAMA_START_TIMEOUT_SEC` for large models or constrained CPUs.
- Avoid unnecessary restarts by reusing the same model/mmproj pair across requests.
- Streaming reduces perceived latency for long responses.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Missing server binary: Ensure `LLAMA_SERVER_BIN` points to a built `llama-server`; rebuild if necessary.
- Incomplete build: Small binary size and missing shared library indicate an incomplete build; rebuild llama-server.
- Model not found: Place the GGUF file at `MODEL_PATH` or under `Local_llm/` and verify `models.json` visibility.
- Health check timeout: Increase `LLAMA_START_TIMEOUT_SEC` or use a smaller quantization.
- Empty assistant response: For reasoning models, only `reasoning_content` may be present; increase `max_tokens` or inspect reasoning output.
- Network or JSON errors: Check llama-server availability and response format; wrap calls with proper error handling.

Best practices:
- Validate configuration early using `config.validate(require_model=True)` before starting the server.
- Keep `.env` secure; do not commit secrets.
- Use distinct hosts/ports per project to avoid conflicts.
- Restart services after changing prompts or environment variables.

Security considerations:
- Store sensitive keys (e.g., OpenRouter API key) in `.env` and never commit it.
- Restrict access to `.env` and model directories at the OS level.
- Avoid exposing llama-server beyond loopback unless explicitly required.

Migration procedures:
- When upgrading models, update `MODEL_PATH` or upload new GGUF via Settings.
- Update `LLAMA_TEMPERATURE` and `LLAMA_MAX_TOKENS` as needed for new models.
- After editing `prompts.json`, restart the service to pick up changes.

**Section sources**
- [llama_config.py:161-186](file://FastAPI_services/src/llama/llama_config.py#L161-L186)
- [llama_server_manager.py:97-116](file://FastAPI_services/src/llama/llama_server_manager.py#L97-L116)
- [llama_client.py:101-123](file://FastAPI_services/src/llama/llama_client.py#L101-L123)
- [llama_utils.py:19-36](file://FastAPI_services/src/llama/llama_utils.py#L19-L36)
- [README.md:241-266](file://README.md#L241-L266)
- [README_fastapi.md:76-85](file://FastAPI_services/README_fastapi.md#L76-L85)

## Conclusion
The LlamaConfig system provides a robust, environment-driven configuration layer for llama.cpp runtime. It combines clear defaults, model-aware heuristics, strict validation, and safe process management. By following the documented best practices and troubleshooting steps, operators can reliably run local GGUF models with predictable performance and minimal operational friction.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Configuration File Structure and Environment Variables
- `.env` is loaded by `load_app_env` and overrides process environment variables.
- Supported keys include:
  - `LLAMA_SERVER_BIN`: Path to llama-server binary.
  - `MODEL_PATH`: Absolute or relative path to GGUF model.
  - `LLAMA_SERVER_HOST` / `LLAMA_SERVER_PORT`: Host and port for llama-server.
  - `LLAMA_START_TIMEOUT_SEC`: Startup health-check timeout.
  - `LLAMA_REQUEST_TIMEOUT_SEC`: HTTP request timeout.
  - `LLAMA_TEMPERATURE`: Sampling temperature.
  - `LLAMA_MAX_TOKENS`: Maximum output tokens (optional).

Defaults and behavior:
- Host defaults to loopback; port defaults to 8080.
- Temperature defaults to a conservative value.
- Max tokens defaults based on model type; reasoning models get higher defaults.

**Section sources**
- [env_load.py:15-20](file://FastAPI_services/src/env_load.py#L15-L20)
- [llama_config.py:92-142](file://FastAPI_services/src/llama/llama_config.py#L92-L142)
- [llama_utils.py:14-16](file://FastAPI_services/src/llama/llama_utils.py#L14-L16)
- [README.md:88-103](file://README.md#L88-L103)
- [README_fastapi.md:56-69](file://FastAPI_services/README_fastapi.md#L56-L69)

### Programmatic Setup and Runtime Modification
- Create configuration via `LlamaConfig.from_env(...)` with optional explicit model path and environment file.
- Switch models at runtime using `config.with_model_path(model_path, mmproj_path)` and call `validate(...)`.
- Manage server lifecycle via `LlamaServerManager.start(...)` and `stop(...)`.
- Obtain a client via `LlamaClient.from_config(config)` and call `generate(...)` or `stream_deltas(...)`.

**Section sources**
- [llama_config.py:92-159](file://FastAPI_services/src/llama/llama_config.py#L92-L159)
- [llama_server_manager.py:53-137](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L137)
- [llama_client.py:63-176](file://FastAPI_services/src/llama/llama_client.py#L63-L176)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)

### Model-Specific Settings
- Temperature: Controlled by `LLAMA_TEMPERATURE`; default is conservative. Adjust per model quality needs.
- Token limits: Controlled by `LLAMA_MAX_TOKENS`; fallback uses `default_max_tokens` based on model filename.
- Reasoning models: Detected by filename; assistant text extraction falls back to `reasoning_content` when `content` is empty.

**Section sources**
- [llama_config.py:82-90](file://FastAPI_services/src/llama/llama_config.py#L82-L90)
- [llama_utils.py:8-16](file://FastAPI_services/src/llama/llama_utils.py#L8-L16)
- [llama_utils.py:19-36](file://FastAPI_services/src/llama/llama_utils.py#L19-L36)

### Configuration Validation and Defaults
- Validation ensures server binary exists, shared libraries are present, model file exists (when required), and mmproj exists (when provided).
- Defaults provide safe operation out-of-the-box; environment variables allow fine-tuning.

**Section sources**
- [llama_config.py:161-186](file://FastAPI_services/src/llama/llama_config.py#L161-L186)

### Configuration Inheritance Patterns
- Base configuration is loaded once and reused; per-model configuration is created via `with_model_path`, inheriting host, port, timeouts, temperature, and max tokens.
- Runtime switches replace the manager’s config while keeping base settings intact.

**Section sources**
- [llama_runtime.py:22-91](file://FastAPI_services/src/llama_runtime.py#L22-L91)
- [llama_config.py:144-159](file://FastAPI_services/src/llama/llama_config.py#L144-L159)
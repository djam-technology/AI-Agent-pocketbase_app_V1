# Llama Server Manager

<cite>
**Referenced Files in This Document**
- [llama_server_manager.py](file://FastAPI_services/src/llama/llama_server_manager.py)
- [llama_config.py](file://FastAPI_services/src/llama/llama_config.py)
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
- [llama_utils.py](file://FastAPI_services/src/llama/llama_utils.py)
- [exceptions.py](file://FastAPI_services/src/llama/exceptions.py)
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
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
This document explains the LlamaServerManager component that manages the lifecycle of a local llama-server subprocess. It covers how the server is started, monitored, and stopped; configuration options for model paths, GPU settings, context window size, and performance tuning; memory optimization strategies; resource cleanup procedures; and practical examples for initialization, health checking, and graceful shutdown. It also provides troubleshooting guidance for common issues such as port conflicts, memory exhaustion, and process crashes.

## Project Structure
The relevant code lives under FastAPI_services/src/llama and is orchestrated by a runtime module:

- LlamaConfig defines configuration and environment loading.
- LlamaServerManager starts, monitors, and stops the llama-server process.
- LlamaClient communicates with the running server via HTTP.
- LlamaRuntime coordinates process-wide lifecycle and switching between models.
- Exceptions define custom error types for server and client errors.
- Utilities provide helpers for reasoning models and token defaults.

```mermaid
graph TB
subgraph "LLM Integration"
A["LlamaConfig<br/>paths, URLs, timeouts"]
B["LlamaServerManager<br/>start / stop / health"]
C["LlamaClient<br/>HTTP chat API"]
D["LlamaRuntime<br/>process-wide lifecycle"]
E["llama_utils<br/>reasoning helpers"]
F["exceptions<br/>custom errors"]
end
D --> B
D --> A
D --> C
B --> A
B --> F
C --> F
A --> E
```

**Diagram sources**
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_runtime.py:1-106](file://FastAPI_services/src/llama_runtime.py#L1-L106)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

**Section sources**
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_runtime.py:1-106](file://FastAPI_services/src/llama_runtime.py#L1-L106)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

## Core Components
- LlamaConfig: Encapsulates server binary path, model path, host/port, timeouts, sampling parameters, and URL helpers. Supports loading from environment variables and validating binaries and model files.
- LlamaServerManager: Starts the llama-server subprocess, waits until it is healthy, checks reachability, and performs graceful or forced termination. Also supports killing any stray process on the configured port.
- LlamaClient: HTTP client for OpenAI-compatible chat completions, including streaming support and response extraction.
- LlamaRuntime: Process-wide manager that ensures a single managed llama-server instance, switches models safely, and handles startup/shutdown.
- llama_utils: Helpers to detect reasoning models and compute default max tokens.
- exceptions: Custom exceptions for server and client failures.

Key responsibilities:
- Start: Build command-line arguments from config, set LD_LIBRARY_PATH, launch subprocess, poll health endpoint until ready or timeout.
- Monitor: Periodic health check against /health; track process state.
- Stop: Terminate process, escalate to kill if needed, optionally kill by port, verify shutdown.

**Section sources**
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_runtime.py:1-106](file://FastAPI_services/src/llama_runtime.py#L1-L106)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

## Architecture Overview
The system composes configuration, process management, and HTTP communication into a cohesive flow. LlamaRuntime acts as the entry point for application code, ensuring a single managed llama-server instance and returning an LlamaClient for requests.

```mermaid
sequenceDiagram
participant App as "Application"
participant Runtime as "LlamaRuntime"
participant Config as "LlamaConfig"
participant Manager as "LlamaServerManager"
participant Server as "llama-server (subprocess)"
participant Client as "LlamaClient"
App->>Runtime : ensure_model(model_path, mmproj_path?)
Runtime->>Config : from_env(...) + validate()
alt Need start or switch
Runtime->>Manager : stop(also_by_port=True)
Runtime->>Manager : start(replace_existing=True)
Manager->>Server : spawn with args from Config
Manager->>Manager : poll /health until ready
Manager-->>Runtime : status message
else Already running
Runtime->>Manager : update config
end
Runtime-->>App : LlamaClient.from_config(config)
App->>Client : generate(messages)
Client->>Server : POST /v1/chat/completions
Server-->>Client : JSON response
Client-->>App : assistant text
```

**Diagram sources**
- [llama_runtime.py:22-91](file://FastAPI_services/src/llama_runtime.py#L22-L91)
- [llama_config.py:92-159](file://FastAPI_services/src/llama/llama_config.py#L92-L159)
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)
- [llama_client.py:63-123](file://FastAPI_services/src/llama/llama_client.py#L63-L123)

## Detailed Component Analysis

### LlamaServerManager
Manages the llama-server subprocess lifecycle. Responsibilities include:
- Starting the server with model path, host, port, optional mmproj, and environment setup.
- Health polling using GET /health until reachable or timeout.
- Graceful termination with escalation to SIGKILL if necessary.
- Port-based cleanup to handle orphaned processes.

```mermaid
classDiagram
class LlamaServerManager {
-config : LlamaConfig
-_process : Popen
+is_process_running() bool
+is_reachable(timeout) bool
+stop_on_port(port) void
+start(replace_existing) string
+stop(also_by_port) string
-_server_env() dict
}
class LlamaConfig {
+server_bin : Path
+model_path : Path
+host : str
+port : int
+start_timeout_sec : int
+request_timeout_sec : float
+temperature : float
+max_tokens : int?
+mmproj_path : Path?
+base_url : str
+health_url : str
+chat_completions_url : str
+validate(require_model) void
}
LlamaServerManager --> LlamaConfig : "uses"
```

**Diagram sources**
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)

Key behaviors:
- Environment preparation: Adds bin_dir to LD_LIBRARY_PATH so shared libraries resolve at runtime.
- Argument construction: Passes -m model_path, --host, --port, and optional --mmproj.
- Startup loop: Polls health endpoint every 0.5 seconds within start_timeout_sec.
- Shutdown: terminate then wait; on timeout, kill and wait again; optionally kill by port pattern.

Common failure modes handled:
- OSError when launching subprocess raises LlamaServerError.
- Early exit before health check raises LlamaServerError.
- Timeout waiting for health endpoint raises LlamaServerError with guidance about quantization and CPU speed.

**Section sources**
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)

### LlamaConfig
Defines all configuration for the local server and provides validation and URL helpers.

Highlights:
- Paths: server_bin, model_path, optional mmproj_path.
- Network: host, port, base_url, health_url, chat_completions_url.
- Timeouts and sampling: start_timeout_sec, request_timeout_sec, temperature, max_tokens.
- Environment loading: from_env reads LLAMA_SERVER_BIN, MODEL_PATH, LLAMA_SERVER_HOST, LLAMA_SERVER_PORT, LLAMA_START_TIMEOUT_SEC, LLAMA_REQUEST_TIMEOUT_SEC, LLAMA_TEMPERATURE, LLAMA_MAX_TOKENS.
- Validation: Ensures server binary exists, detects incomplete builds, and verifies model/mmproj files.

Configuration tips:
- Use Q4_K_M for faster CPU startup compared to Q8_0.
- Increase start_timeout_sec for large models or slow disks.
- Adjust request_timeout_sec for long generations.

**Section sources**
- [llama_config.py:16-186](file://FastAPI_services/src/llama/llama_config.py#L16-L186)

### LlamaClient
HTTP client for llama-server’s OpenAI-compatible chat API.

Highlights:
- Builds payloads with messages, temperature, max_tokens, repeat_penalty, and stream flag.
- chat_completion posts to /v1/chat/completions and returns full JSON.
- generate extracts assistant text, handling reasoning models via llama_utils.
- stream_deltas yields incremental content from SSE responses.

Usage patterns:
- Construct from LlamaConfig via from_config to inherit base_url, temperature, max_tokens, and timeout.
- Use generate for simple replies or stream_deltas for real-time output.

Error handling:
- Request failures raise LlamaClientError.
- Invalid JSON or unexpected response shape raise LlamaClientError.

**Section sources**
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)

### LlamaRuntime
Process-wide coordinator for llama-server lifecycle and model switching.

Highlights:
- Maintains a single LlamaServerManager instance per process.
- Switches models by stopping previous server and starting a new one when model or mmproj changes.
- Validates model paths before starting.
- Provides stop_runtime for clean shutdown.

Startup flow:
- Ensure model file exists.
- Build config via LlamaConfig.from_env and validate.
- If needed, stop existing server and start new one with replace_existing=True.
- Return LlamaClient built from updated config.

Shutdown flow:
- Call stop_runtime to terminate managed server and clear global state.

**Section sources**
- [llama_runtime.py:1-106](file://FastAPI_services/src/llama_runtime.py#L1-L106)

### Utility and Exception Modules
- llama_utils: Detects reasoning models (R1/DeepSeek) and computes default max_tokens based on model type.
- exceptions: Defines LlamaServerError and LlamaClientError for clear error propagation.

**Section sources**
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

## Dependency Analysis
High-level dependencies:
- LlamaServerManager depends on LlamaConfig for paths, URLs, and timeouts, and on exceptions for error signaling.
- LlamaRuntime depends on LlamaServerManager, LlamaConfig, and LlamaClient.
- LlamaClient depends on exceptions and llama_utils for response parsing.

```mermaid
graph LR
Config["LlamaConfig"] --> Manager["LlamaServerManager"]
Utils["llama_utils"] --> Config
Exceptions["exceptions"] --> Manager
Exceptions --> Client["LlamaClient"]
Runtime["LlamaRuntime"] --> Manager
Runtime --> Config
Runtime --> Client
```

**Diagram sources**
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_runtime.py:1-106](file://FastAPI_services/src/llama_runtime.py#L1-L106)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

**Section sources**
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_runtime.py:1-106](file://FastAPI_services/src/llama_runtime.py#L1-L106)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

## Performance Considerations
- Quantization choice: Large quants like Q8_0 are slower on CPU; prefer Q4_K_M for faster startup and lower memory usage.
- Context window and tokens: Set max_tokens appropriately; defaults vary for reasoning vs instruct models.
- Timeouts: Increase start_timeout_sec for large models; adjust request_timeout_sec for long generations.
- Shared libraries: Ensure LD_LIBRARY_PATH includes the server binary directory to avoid runtime load failures.
- Streaming: Use stream_deltas for interactive UX and to reduce perceived latency.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide

### Common Issues
- Port conflicts:
  - Symptom: Another llama-server occupies the configured port.
  - Resolution: The manager attempts to stop existing servers on the same port before starting. Use stop_on_port or stop_runtime to free the port.

- Memory exhaustion:
  - Symptom: Server exits early or becomes unresponsive during model load.
  - Resolution: Use smaller quantization (Q4_K_M), reduce max_tokens, and increase start_timeout_sec. Monitor system memory and consider offloading to GPU if available.

- Process crashes:
  - Symptom: Subprocess exits before health check passes.
  - Resolution: Verify LLAMA_SERVER_BIN path, model path, and shared library availability. Check logs and ensure the binary is not truncated.

- Startup timeout:
  - Symptom: Timed out waiting for /health.
  - Resolution: Increase start_timeout_sec or use a faster quantization. Validate model file existence and permissions.

### Startup Failure Checklist
- Confirm server binary exists and is executable.
- Validate model file path and permissions.
- Ensure LD_LIBRARY_PATH includes the binary directory.
- Verify host/port availability and firewall rules.
- Inspect logs for missing shared libraries or invalid model format.

### Health Checking and Monitoring
- Health endpoint: GET /health returns 200 when ready.
- Reachability: Use is_reachable to probe before issuing requests.
- Process state: Use is_process_running to confirm subprocess liveness.

### Graceful Shutdown
- Call stop_runtime to terminate the managed server and clear global state.
- For ad-hoc cleanup, call stop(also_by_port=True) to terminate and release ports.

**Section sources**
- [llama_server_manager.py:30-137](file://FastAPI_services/src/llama/llama_server_manager.py#L30-L137)
- [llama_runtime.py:94-106](file://FastAPI_services/src/llama_runtime.py#L94-L106)
- [llama_config.py:161-186](file://FastAPI_services/src/llama/llama_config.py#L161-L186)

## Conclusion
LlamaServerManager provides robust lifecycle management for a local llama-server subprocess, integrating configuration, health monitoring, and safe termination. Combined with LlamaConfig, LlamaClient, and LlamaRuntime, it offers a complete solution for initializing, operating, and shutting down local LLM services with clear error handling and performance tuning options. By following the configuration guidelines and troubleshooting steps, you can reliably run llama-server instances with predictable behavior and efficient resource usage.

[No sources needed since this section summarizes without analyzing specific files]
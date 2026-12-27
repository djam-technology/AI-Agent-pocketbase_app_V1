# Server Process Manager

<cite>
**Referenced Files in This Document**
- [llama_server_manager.py](file://FastAPI_services/src/llama/llama_server_manager.py)
- [llama_config.py](file://FastAPI_services/src/llama/llama_config.py)
- [exceptions.py](file://FastAPI_services/src/llama/exceptions.py)
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
- [llama_utils.py](file://FastAPI_services/src/llama/llama_utils.py)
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
This document explains the LlamaServerManager class that orchestrates a local llama-server subprocess lifecycle. It covers process spawning, argument construction, port allocation and conflict resolution, health monitoring, start with replace_existing behavior, graceful shutdown, resource cleanup, concurrent instance management, process isolation, system resource tracking, and troubleshooting guidance for common issues such as port conflicts, insufficient memory, and process crashes. It also provides examples of customizing server arguments and monitoring server status.

## Project Structure
The relevant code lives under FastAPI_services/src/llama:
- LlamaServerManager manages the llama-server process lifecycle.
- LlamaConfig defines paths, ports, timeouts, and URL helpers used by the manager and client.
- Exceptions define domain-specific errors raised during server operations.
- LlamaClient is an HTTP client that communicates with a running llama-server.
- llama_utils provides helper functions for model detection and response parsing.

```mermaid
graph TB
subgraph "Local LLM Integration"
LSM["LlamaServerManager<br/>Process lifecycle"]
LCfg["LlamaConfig<br/>Paths, ports, URLs"]
Ex["Exceptions<br/>LlamaServerError / LlamaClientError"]
LCl["LlamaClient<br/>HTTP API"]
Util["llama_utils<br/>Model helpers"]
end
LSM --> LCfg
LSM --> Ex
LCl --> LCfg
LCl --> Util
```

**Diagram sources**
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)

**Section sources**
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)

## Core Components
- LlamaServerManager: Spawns, monitors, and stops a llama-server subprocess; performs health checks; supports replacing existing servers on the same port.
- LlamaConfig: Holds binary path, model path, host/port, timeouts, and derived URLs (base_url, health_url).
- Exceptions: LlamaServerError for server lifecycle failures; LlamaClientError for HTTP call failures.
- LlamaClient: OpenAI-compatible chat completions client used to interact with a running server.
- llama_utils: Helpers for reasoning models and default token limits.

Key responsibilities:
- Constructing command-line arguments from configuration.
- Managing environment variables for shared libraries.
- Polling process liveness and HTTP health endpoint.
- Graceful termination with fallback kill.
- Optional global port-based cleanup via OS tooling.

**Section sources**
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)

## Architecture Overview
LlamaServerManager coordinates the external llama-server process using Python’s subprocess module and requests for HTTP health checks. Configuration is centralized in LlamaConfig, which exposes base_url and health_url. The manager constructs argv from config, sets LD_LIBRARY_PATH to include the binary directory, and waits until the server responds at the health endpoint within a timeout window.

```mermaid
sequenceDiagram
participant App as "Application"
participant Mgr as "LlamaServerManager"
participant Proc as "llama-server process"
participant Net as "HTTP Health Endpoint"
App->>Mgr : start(replace_existing=True)
alt Replace existing
Mgr->>Net : GET /health
Net-->>Mgr : 200 OK or error
opt Reachable
Mgr->>Proc : stop_on_port(port)
end
end
Mgr->>Proc : Popen(argv, env=LD_LIBRARY_PATH)
loop Until healthy or timeout
Mgr->>Proc : poll()
Mgr->>Net : GET /health
Net-->>Mgr : 200 OK or error
end
Mgr-->>App : Status message with pid and base_url
```

**Diagram sources**
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)
- [llama_config.py:66-76](file://FastAPI_services/src/llama/llama_config.py#L66-L76)

## Detailed Component Analysis

### LlamaServerManager Class
LlamaServerManager encapsulates the lifecycle of a single llama-server process. It tracks the process handle, exposes readiness checks, and provides start/stop methods.

Key behaviors:
- Process liveness: is_process_running checks if the subprocess is still alive.
- Health check: is_reachable performs an HTTP GET to the configured health_url.
- Port cleanup: stop_on_port uses an OS-level pattern match to terminate any process bound to the configured port.
- Environment setup: _server_env merges bin_dir into LD_LIBRARY_PATH so the server can find shared libraries.
- Start flow:
  - Optionally replaces an existing server on the same port.
  - Ensures no stale process handle remains.
  - Builds argv from config (binary, model path, host, port, optional mmproj).
  - Launches the process with stdout/stderr redirected to avoid pipe deadlocks.
  - Polls until healthy or timeout, raising LlamaServerError on failure.
- Stop flow:
  - Terminates the tracked process, waiting up to a short timeout, then kills if needed.
  - Optionally cleans up by port.
  - Warns if something still responds at health_url.

```mermaid
classDiagram
class LlamaServerManager {
+config : LlamaConfig
-_process : Popen
+is_process_running : bool
+is_reachable(timeout) : bool
+start(*, replace_existing) : str
+stop(*, also_by_port) : str
-_server_env() : dict
+stop_on_port(port) : void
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
+bin_dir : Path
+base_url : str
+health_url : str
+chat_completions_url : str
+model_name : str
+is_reasoning_model : bool
+effective_max_tokens : int
}
LlamaServerManager --> LlamaConfig : "uses"
```

**Diagram sources**
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)

#### Start Method Flow
The start method implements replace_existing semantics, builds arguments, launches the process, and polls until healthy.

```mermaid
flowchart TD
S(["start(replace_existing)"]) --> CheckReplace{"replace_existing and reachable?"}
CheckReplace --> |Yes| KillPort["stop_on_port(config.port)"]
CheckReplace --> |No| SkipKill["Skip"]
KillPort --> EnsureClean["Ensure tracked process stopped"]
SkipKill --> EnsureClean
EnsureClean --> BuildArgs["Build argv from config"]
BuildArgs --> Launch["subprocess.Popen(..., env=LD_LIBRARY_PATH)"]
Launch --> WaitLoop["Poll until healthy or timeout"]
WaitLoop --> Healthy{"is_reachable()?"}
Healthy --> |Yes| ReturnMsg["Return status message with pid/base_url"]
Healthy --> |No| Timeout{"Time left?"}
Timeout --> |Yes| WaitLoop
Timeout --> |No| RaiseErr["Raise LlamaServerError"]
```

**Diagram sources**
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)

#### Stop Method Flow
The stop method terminates the tracked process, optionally cleans up by port, and warns if the server is still reachable.

```mermaid
flowchart TD
T(["stop(also_by_port)"]) --> Running{"is_process_running?"}
Running --> |Yes| Terminate["terminate()"]
Terminate --> Wait["wait(timeout=10)"]
Wait --> TimedOut{"TimeoutExpired?"}
TimedOut --> |Yes| Kill["kill() then wait(5)"]
TimedOut --> |No| ClearHandle["Clear process handle"]
Kill --> ClearHandle
Running --> |No| MaybeByPort{"also_by_port?"}
ClearHandle --> MaybeByPort
MaybeByPort --> |Yes| ByPort["stop_on_port(config.port)"]
MaybeByPort --> |No| CheckReachable["Check health_url"]
ByPort --> CheckReachable
CheckReachable --> StillUp{"Still reachable?"}
StillUp --> |Yes| Warn["Return warning"]
StillUp --> |No| Done["Return success message"]
```

**Diagram sources**
- [llama_server_manager.py:118-137](file://FastAPI_services/src/llama/llama_server_manager.py#L118-L137)

**Section sources**
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)

### LlamaConfig
LlamaConfig centralizes all settings required to launch and communicate with llama-server. It resolves paths, computes URLs, and validates binaries and model files.

Important aspects:
- Paths: server_bin, model_path, optional mmproj_path.
- Network: host, port, derived base_url and health_url.
- Timeouts: start_timeout_sec for startup health polling; request_timeout_sec for HTTP calls.
- Model inference defaults: temperature, max_tokens, effective_max_tokens based on model type.
- Validation: ensures binary exists and is not incomplete; optionally checks model file presence.

Usage in manager:
- Provides server_bin, model_path, host, port, start_timeout_sec, and health_url.
- bin_dir is used to set LD_LIBRARY_PATH for the spawned process.

**Section sources**
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)

### Exceptions
Domain exceptions are raised when server lifecycle or HTTP interactions fail.

- LlamaServerError: Used by LlamaServerManager for spawn failures, early exit before health, and health timeout.
- LlamaClientError: Used by LlamaClient for HTTP failures and malformed responses.

**Section sources**
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

### LlamaClient
LlamaClient is an HTTP client that talks to a running llama-server using OpenAI-compatible endpoints. While not part of process management, it depends on LlamaConfig for base_url and timeouts.

Relevant points:
- Uses base_url and chat_completions_url from config.
- Raises LlamaClientError on network or JSON parsing failures.
- Supports streaming deltas for real-time output.

**Section sources**
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)

### llama_utils
Helper utilities used by config and client:
- is_reasoning_model detects R1/DeepSeek-style models.
- default_max_tokens suggests token limits based on model type.
- extract_assistant_text handles content vs reasoning_content.

**Section sources**
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)

## Dependency Analysis
LlamaServerManager depends on:
- LlamaConfig for paths, ports, timeouts, and URLs.
- subprocess for process creation and control.
- requests for health endpoint polling.
- exceptions for raising LlamaServerError.

LlamaConfig depends on:
- Environment loading utilities and helper functions.
- llama_utils for model-type detection and token defaults.

```mermaid
graph LR
LSM["LlamaServerManager"] --> LCfg["LlamaConfig"]
LSM --> Sub["subprocess"]
LSM --> Req["requests"]
LSM --> Ex["LlamaServerError"]
LCfg --> Util["llama_utils"]
LCfg --> Env["env_load"]
LCl["LlamaClient"] --> LCfg
LCl --> Util
LCl --> ExC["LlamaClientError"]
```

**Diagram sources**
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)

**Section sources**
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)

## Performance Considerations
- Startup time: Large quantized models (e.g., Q8_0) load slowly on CPU. Increase start_timeout_sec or use smaller quantizations like Q4_K_M to reduce startup latency.
- Health polling interval: The manager polls every 0.5 seconds; this balances responsiveness and overhead.
- I/O redirection: stdout/stderr are redirected to DEVNULL to avoid pipe-buffer deadlocks when the server emits verbose logs.
- Shared libraries: LD_LIBRARY_PATH is extended with bin_dir to ensure dynamic libraries resolve correctly without modifying system-wide settings.
- Concurrency: Each LlamaServerManager instance owns one subprocess handle. For multiple instances, ensure distinct ports to avoid conflicts.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide

Common issues and resolutions:

- Port conflicts:
  - Symptom: start fails or old server remains active.
  - Resolution: Use replace_existing=True to stop any server already responding on the configured port. If necessary, rely on stop_on_port to kill processes matching the port pattern. Verify with is_reachable after stopping.

- Insufficient memory:
  - Symptom: Process exits before becoming healthy.
  - Resolution: Reduce model size or quantization level; increase available RAM; consider swapping to a smaller model. Monitor system memory usage and adjust model selection accordingly.

- Process crashes or missing dependencies:
  - Symptom: LlamaServerError indicating early exit or library issues.
  - Resolution: Ensure LLAMA_SERVER_BIN points to a valid build; verify shared libraries exist in bin_dir; confirm model_path and optional mmproj_path exist. Validate with LlamaConfig.validate.

- Health endpoint unreachable:
  - Symptom: Timed out waiting for health_url.
  - Resolution: Increase start_timeout_sec; check host/port configuration; ensure firewall allows localhost access; inspect server logs if available.

- Stale processes after stop:
  - Symptom: Warning that something still responds at health_url.
  - Resolution: Call stop(also_by_port=True) to attempt OS-level cleanup; verify with is_reachable; manually kill lingering processes if needed.

Operational tips:
- Always check is_process_running and is_reachable before starting a new instance.
- Use LlamaConfig.validate to preflight binary and model availability.
- Log the returned status message from start to capture pid and base_url for later debugging.

**Section sources**
- [llama_server_manager.py:53-137](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L137)
- [llama_config.py:161-186](file://FastAPI_services/src/llama/llama_config.py#L161-L186)

## Conclusion
LlamaServerManager provides a robust, configurable way to manage a local llama-server subprocess. It constructs arguments from LlamaConfig, enforces health checks, supports replacing existing servers, and offers graceful shutdown with fallback kill. Proper configuration of ports, timeouts, and environment variables ensures reliable operation. For multi-instance deployments, isolate each instance with unique ports and validate configurations beforehand. When issues arise, consult the troubleshooting guide and leverage validation and health checks to diagnose problems quickly.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Examples

- Customizing server arguments:
  - Adjust host and port via LlamaConfig fields.
  - Provide an optional mmproj_path for multimodal models; it is appended to argv when present.
  - Tune start_timeout_sec and request_timeout_sec for large models or constrained environments.

- Monitoring server status:
  - Use is_process_running to check subprocess liveness.
  - Use is_reachable to verify HTTP health endpoint responsiveness.
  - After start, log the returned status message containing pid and base_url for quick reference.

- Concurrent instances:
  - Create separate LlamaServerManager instances per model or workload.
  - Assign distinct ports to avoid conflicts.
  - Manage lifecycle independently; stop each manager when done.

**Section sources**
- [llama_server_manager.py:22-137](file://FastAPI_services/src/llama/llama_server_manager.py#L22-L137)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
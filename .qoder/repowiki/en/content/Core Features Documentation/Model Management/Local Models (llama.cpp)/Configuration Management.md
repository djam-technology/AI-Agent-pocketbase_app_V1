# Configuration Management

<cite>
**Referenced Files in This Document**
- [llama_config.py](file://FastAPI_services/src/llama/llama_config.py)
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
- [llama_server_manager.py](file://FastAPI_services/src/llama/llama_server_manager.py)
- [llama_utils.py](file://FastAPI_services/src/llama/llama_utils.py)
- [exceptions.py](file://FastAPI_services/src/llama/exceptions.py)
- [env_load.py](file://FastAPI_services/src/env_load.py)
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [__init__.py](file://FastAPI_services/src/llama/__init__.py)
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
This document explains the LlamaConfig class and related modules that manage local llama-server configuration for a FastAPI-based AI sidecar. It covers environment variable parsing, model path resolution, validation, dynamic model switching via with_model_path, configuration inheritance patterns, default value handling, and how configurations flow into the HTTP client and server manager. It also provides practical guidance on creating configurations programmatically, loading from environment variables, validating model compatibility, and optimizing performance across hardware setups.

Note: The current implementation focuses on server binary location, model file selection, network endpoints, timeouts, sampling parameters (temperature), and token limits. Advanced llama.cpp flags such as n_gpu_layers, n_ctx, and threads are not exposed by LlamaConfig in this repository; they would be passed directly to llama-server if needed.

## Project Structure
The configuration subsystem lives under FastAPI_services/src/llama and integrates with the application runtime and HTTP client.

```mermaid
graph TB
subgraph "llama package"
LC["LlamaConfig<br/>llama_config.py"]
LM["LlamaServerManager<br/>llama_server_manager.py"]
CL["LlamaClient<br/>llama_client.py"]
U["llama_utils.py"]
E["exceptions.py"]
end
ENV["env_load.py"]
RT["llama_runtime.py"]
APP["main.py"]
LC --> ENV
LC --> U
LC --> E
LM --> LC
CL --> LC
RT --> LC
RT --> LM
RT --> CL
APP --> RT
```

**Diagram sources**
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)
- [env_load.py:1-20](file://FastAPI_services/src/env_load.py#L1-L20)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)

**Section sources**
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)

## Core Components
- LlamaConfig: A dataclass holding paths and HTTP settings for a local llama-server instance. It supports explicit construction or loading from environment variables via from_env. It exposes computed properties like base_url, health_url, chat_completions_url, model_name, is_reasoning_model, and effective_max_tokens. It includes with_model_path for dynamic model switching and validate for preflight checks.
- LlamaServerManager: Manages starting, stopping, and health-checking a local llama-server subprocess using a LlamaConfig.
- LlamaClient: An OpenAI-compatible HTTP client that can be constructed from a LlamaConfig via from_config.
- llama_utils: Helpers for reasoning-model detection and default max tokens.
- env_load: Loads .env values into the process environment.
- llama_runtime: Process-wide lifecycle management that ensures a single managed llama-server instance per selected model/mmproj.

Key responsibilities and relationships:
- LlamaConfig centralizes all tunables and derived URLs.
- LlamaServerManager consumes LlamaConfig to launch and monitor the server.
- LlamaClient.from_config builds an HTTP client using config-derived settings.
- llama_runtime orchestrates model switching and server lifecycle.

**Section sources**
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_client.py:24-75](file://FastAPI_services/src/llama/llama_client.py#L24-L75)
- [llama_utils.py:8-17](file://FastAPI_services/src/llama/llama_utils.py#L8-L17)
- [env_load.py:15-20](file://FastAPI_services/src/env_load.py#L15-L20)
- [llama_runtime.py:22-91](file://FastAPI_services/src/llama_runtime.py#L22-L91)

## Architecture Overview
The configuration-driven architecture connects environment variables to a validated LlamaConfig, which then drives server startup and client creation.

```mermaid
sequenceDiagram
participant App as "FastAPI app (main.py)"
participant Runtime as "llama_runtime.ensure_model"
participant Config as "LlamaConfig"
participant Manager as "LlamaServerManager"
participant Server as "llama-server"
participant Client as "LlamaClient"
App->>Runtime : ensure_model(model_path, mmproj_path)
Runtime->>Config : _get_base_config() -> from_env(...)
Runtime->>Config : with_model_path(path, projector)
Runtime->>Config : validate(require_model=True)
Runtime->>Manager : start(replace_existing=True)
Manager->>Server : spawn process with config args
Manager-->>Runtime : healthy or error
Runtime->>Client : from_config(manager.config)
Client-->>App : ready to call /v1/chat/completions
```

**Diagram sources**
- [llama_runtime.py:22-91](file://FastAPI_services/src/llama_runtime.py#L22-L91)
- [llama_config.py:92-186](file://FastAPI_services/src/llama/llama_config.py#L92-L186)
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)
- [llama_client.py:63-75](file://FastAPI_services/src/llama/llama_client.py#L63-L75)

## Detailed Component Analysis

### LlamaConfig Class
LlamaConfig encapsulates all configuration for a local llama-server instance. It is designed to be either explicitly constructed or loaded from environment variables.

Key attributes and behaviors:
- Paths and binaries: server_bin, model_path, optional mmproj_path.
- Network: host, port, and derived URLs (base_url, health_url, chat_completions_url).
- Timeouts: start_timeout_sec, request_timeout_sec.
- Sampling: temperature, max_tokens (with effective_max_tokens fallback based on model type).
- Model metadata: model_name, is_reasoning_model.
- Dynamic switching: with_model_path returns a new config pointing to a different GGUF and optional projector.
- Validation: validate checks server binary presence, shared library completeness, and model/mmproj existence.

Environment variable parsing:
- Uses helper functions to read string, integer, and float values from the environment with defaults.
- from_env loads .env via load_app_env, resolves server_bin and model_path relative to a base directory, and applies defaults for host, port, timeouts, and temperature.

Model path resolution:
- Priority order: explicit model_path argument > MODEL_PATH environment variable > models_dir/model_filename default.
- resolve_path converts relative paths to absolute paths based on a provided base_dir.

Default value handling:
- Defaults are defined both in the dataclass field initializers and in from_env when reading environment variables.
- effective_max_tokens uses default_max_tokens based on whether the model is a reasoning model.

Configuration inheritance patterns:
- with_model_path preserves all other settings while swapping model_path and mmproj_path.
- llama_runtime maintains a base config and derives per-request configs without mutating the base.

Validation details:
- Checks server_bin exists and is not a stub (size heuristic).
- Verifies libllama-server-impl.so presence when the binary appears incomplete.
- Ensures model file exists unless require_model=False.
- Validates mmproj file existence if provided.

Usage examples (by reference):
- Programmatic creation: construct LlamaConfig with explicit paths and settings.
- Loading from environment: use LlamaConfig.from_env with base_dir and optional overrides.
- Dynamic model switching: call with_model_path to create a new config for a different GGUF.
- Validating compatibility: call validate(require_model=True) before starting the server.

Impact on performance:
- temperature affects generation randomness.
- max_tokens controls response length and latency.
- request_timeout_sec governs client-side wait time.
- start_timeout_sec governs how long to wait for server readiness.

Note on advanced options:
- Parameters like n_gpu_layers, n_ctx, and threads are not part of LlamaConfig in this repository. If needed, pass them directly to llama-server when launching it.

**Section sources**
- [llama_config.py:16-42](file://FastAPI_services/src/llama/llama_config.py#L16-L42)
- [llama_config.py:44-91](file://FastAPI_services/src/llama/llama_config.py#L44-L91)
- [llama_config.py:92-142](file://FastAPI_services/src/llama/llama_config.py#L92-L142)
- [llama_config.py:144-159](file://FastAPI_services/src/llama/llama_config.py#L144-L159)
- [llama_config.py:161-186](file://FastAPI_services/src/llama/llama_config.py#L161-L186)
- [llama_utils.py:8-17](file://FastAPI_services/src/llama/llama_utils.py#L8-L17)
- [env_load.py:15-20](file://FastAPI_services/src/env_load.py#L15-L20)

#### LlamaConfig Class Diagram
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
+Optional[int] max_tokens
+Optional[Path] mmproj_path
+bin_dir Path
+base_url str
+health_url str
+chat_completions_url str
+model_name str
+is_reasoning_model bool
+effective_max_tokens int
+from_env(base_dir, model_path, model_filename, models_dir, env_file) LlamaConfig
+with_model_path(model_path, mmproj_path) LlamaConfig
+validate(require_model) None
}
```

**Diagram sources**
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)

### Environment Variable Parsing Flow
This flowchart illustrates how from_env reads environment variables and resolves paths.

```mermaid
flowchart TD
Start(["from_env entry"]) --> LoadEnv["load_app_env(root, secret_file)"]
LoadEnv --> ResolveBin["resolve_path(LLAMA_SERVER_BIN or default)"]
ResolveBin --> CheckExplicit{"model_path arg set?"}
CheckExplicit --> |Yes| UseArg["resolved_model = Path(model_path).resolve()"]
CheckExplicit --> |No| CheckEnv{"MODEL_PATH set?"}
CheckEnv --> |Yes| UseEnv["resolved_model = resolve_path(MODEL_PATH)"]
CheckEnv --> |No| UseDefault["resolved_model = resolve_path(models_dir/model_filename)"]
UseArg --> ReadMaxTokens["LLAMA_MAX_TOKENS -> Optional[int]"]
UseEnv --> ReadMaxTokens
UseDefault --> ReadMaxTokens
ReadMaxTokens --> BuildCfg["Build LlamaConfig with parsed values"]
BuildCfg --> End(["Return LlamaConfig"])
```

**Diagram sources**
- [llama_config.py:92-142](file://FastAPI_services/src/llama/llama_config.py#L92-L142)
- [env_load.py:15-20](file://FastAPI_services/src/env_load.py#L15-L20)

### Dynamic Model Switching with with_model_path
This sequence shows how llama_runtime uses with_model_path to switch models safely.

```mermaid
sequenceDiagram
participant Caller as "Caller"
participant Runtime as "llama_runtime.ensure_model"
participant Base as "_get_base_config()"
participant Cfg as "LlamaConfig"
participant Mgr as "LlamaServerManager"
participant Client as "LlamaClient"
Caller->>Runtime : ensure_model(path, projector)
Runtime->>Base : get base config
Base-->>Runtime : base LlamaConfig
Runtime->>Cfg : base.with_model_path(path, projector)
Runtime->>Cfg : validate(require_model=True)
Runtime->>Mgr : start(replace_existing=True)
Mgr-->>Runtime : started or error
Runtime->>Client : from_config(manager.config)
Client-->>Caller : ready client
```

**Diagram sources**
- [llama_runtime.py:22-91](file://FastAPI_services/src/llama_runtime.py#L22-L91)
- [llama_config.py:144-159](file://FastAPI_services/src/llama/llama_config.py#L144-L159)

### Validation Logic
The validate method enforces preflight checks before starting the server.

```mermaid
flowchart TD
VStart(["validate(require_model)"]) --> CheckBin["server_bin.is_file()?"]
CheckBin --> |No| ErrBin["raise FileNotFoundError"]
CheckBin --> |Yes| CheckImpl["Check libllama-server-impl.so and size heuristic"]
CheckImpl --> ImplOK{"Looks complete?"}
ImplOK --> |No| ErrImpl["raise LlamaServerError"]
ImplOK --> |Yes| CheckModel{"require_model and model exists?"}
CheckModel --> |No| ErrModel["raise FileNotFoundError"]
CheckModel --> |Yes| CheckMmproj{"mmproj_path set and exists?"}
CheckMmproj --> |No| ErrMmproj["raise FileNotFoundError"]
CheckMmproj --> |Yes| VEnd(["Validation passed"])
```

**Diagram sources**
- [llama_config.py:161-186](file://FastAPI_services/src/llama/llama_config.py#L161-L186)
- [exceptions.py:4-10](file://FastAPI_services/src/llama/exceptions.py#L4-L10)

### LlamaClient Integration
LlamaClient.from_config constructs an HTTP client using LlamaConfig-derived settings.

```mermaid
sequenceDiagram
participant Runtime as "llama_runtime"
participant Cfg as "LlamaConfig"
participant Client as "LlamaClient"
Runtime->>Cfg : provide config
Runtime->>Client : from_config(config)
Client->>Client : set base_url, temperature, max_tokens, timeout
Client-->>Runtime : client ready
```

**Diagram sources**
- [llama_client.py:63-75](file://FastAPI_services/src/llama/llama_client.py#L63-L75)
- [llama_config.py:62-91](file://FastAPI_services/src/llama/llama_config.py#L62-L91)

## Dependency Analysis
The following diagram maps module dependencies and usage relationships.

```mermaid
graph LR
LC["llama_config.py"] --> EU["env_load.py"]
LC --> LU["llama_utils.py"]
LC --> EX["exceptions.py"]
SM["llama_server_manager.py"] --> LC
CL["llama_client.py"] --> LC
RT["llama_runtime.py"] --> LC
RT --> SM
RT --> CL
MAIN["main.py"] --> RT
```

**Diagram sources**
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)
- [env_load.py:1-20](file://FastAPI_services/src/env_load.py#L1-L20)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)

**Section sources**
- [__init__.py:1-27](file://FastAPI_services/src/llama/__init__.py#L1-L27)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)

## Performance Considerations
- Temperature: Lower values reduce randomness and can improve determinism; higher values increase creativity but may slow convergence.
- Max tokens: Larger max_tokens increases latency and memory usage; effective_max_tokens adapts based on model type.
- Request timeout: Increase for large prompts or slower hardware; too low causes premature failures.
- Start timeout: Large quantized models on CPU can take longer to load; increase start_timeout_sec accordingly.
- Hardware-specific tuning: While n_gpu_layers, n_ctx, and threads are not exposed here, consider passing them directly to llama-server when launching it to optimize GPU offloading, context window, and CPU thread utilization.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- llama-server not found: Ensure LLAMA_SERVER_BIN points to a built binary or adjust the default path. Validate will raise FileNotFoundError if missing.
- Incomplete server binary: If the binary is too small and libllama-server-impl.so is missing, rebuild llama-server. Validate raises LlamaServerError.
- Model file missing: Place the GGUF under Local_llm or set MODEL_PATH. Validate raises FileNotFoundError when require_model=True.
- mmproj file missing: Provide a valid mmproj path or omit it; Validate raises FileNotFoundError if specified but absent.
- Server fails to become healthy: Increase start_timeout_sec; check logs and ensure LD_LIBRARY_PATH includes the bin directory (handled by LlamaServerManager).
- Client errors: LlamaClientError indicates HTTP failures or malformed responses; verify server is running and reachable.

Operational tips:
- Use with_model_path to switch models without restarting the entire application; llama_runtime handles restarts when needed.
- Keep base_dir consistent when calling from_env so relative paths resolve correctly.
- For reasoning models, rely on effective_max_tokens to avoid truncation.

**Section sources**
- [llama_config.py:161-186](file://FastAPI_services/src/llama/llama_config.py#L161-L186)
- [llama_server_manager.py:46-116](file://FastAPI_services/src/llama/llama_server_manager.py#L46-L116)
- [llama_client.py:93-123](file://FastAPI_services/src/llama/llama_client.py#L93-L123)
- [exceptions.py:4-10](file://FastAPI_services/src/llama/exceptions.py#L4-L10)

## Conclusion
LlamaConfig provides a robust, environment-aware configuration layer for managing local llama-server instances. It centralizes path resolution, environment parsing, validation, and dynamic model switching. Combined with LlamaServerManager and LlamaClient, it enables reliable, scalable local inference within the FastAPI application. For advanced hardware tuning, extend the launcher to pass additional llama-server flags as needed.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Supported Configuration Options
- server_bin: Path to llama-server binary.
- model_path: Path to GGUF model file.
- mmproj_path: Optional projector file for vision models.
- host, port: Network binding for llama-server.
- start_timeout_sec: Maximum seconds to wait for server readiness.
- request_timeout_sec: Client-side timeout for HTTP requests.
- temperature: Sampling temperature.
- max_tokens: Response length limit; effective_max_tokens provides a sensible default based on model type.

Environment variables consumed by from_env:
- LLAMA_SERVER_BIN: Override server binary path.
- MODEL_PATH: Override model path.
- LLAMA_SERVER_HOST: Override host.
- LLAMA_SERVER_PORT: Override port.
- LLAMA_START_TIMEOUT_SEC: Override start timeout.
- LLAMA_REQUEST_TIMEOUT_SEC: Override request timeout.
- LLAMA_TEMPERATURE: Override temperature.
- LLAMA_MAX_TOKENS: Override max tokens (optional).

Programmatic usage references:
- Creating a config explicitly: see LlamaConfig constructor fields.
- Loading from environment: see LlamaConfig.from_env.
- Switching models dynamically: see LlamaConfig.with_model_path.
- Validating configuration: see LlamaConfig.validate.

Integration references:
- Starting/stopping server: see LlamaServerManager.start and stop.
- Building a client from config: see LlamaClient.from_config.
- Runtime orchestration: see llama_runtime.ensure_model and stop_runtime.

**Section sources**
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_server_manager.py:53-137](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L137)
- [llama_client.py:63-75](file://FastAPI_services/src/llama/llama_client.py#L63-L75)
- [llama_runtime.py:22-107](file://FastAPI_services/src/llama_runtime.py#L22-L107)
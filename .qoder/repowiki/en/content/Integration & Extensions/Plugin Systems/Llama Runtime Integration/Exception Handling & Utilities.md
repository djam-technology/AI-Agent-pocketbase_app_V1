# Exception Handling & Utilities

<cite>
**Referenced Files in This Document**
- [exceptions.py](file://FastAPI_services/src/llama/exceptions.py)
- [llama_utils.py](file://FastAPI_services/src/llama/llama_utils.py)
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
- [llama_config.py](file://FastAPI_services/src/llama/llama_config.py)
- [llama_server_manager.py](file://FastAPI_services/src/llama/llama_server_manager.py)
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [__init__.py](file://FastAPI_services/src/llama/__init__.py)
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
This document explains exception handling and utility functions for the local llama integration layer. It covers custom exceptions, error codes and recovery strategies, utilities for text extraction and response parsing, logging patterns, propagation rules, user-friendly messages, examples of client-side handling, debugging techniques, log analysis, monitoring patterns, and guidelines for extending exceptions and adding new utilities.

## Project Structure
The llama integration is organized into focused modules:
- Exceptions define domain-specific errors for server lifecycle and HTTP client failures.
- Utilities provide model-aware helpers for reasoning models and response normalization.
- The HTTP client encapsulates request/response handling and maps low-level errors to domain exceptions.
- Configuration validates binaries, paths, and environment settings.
- Server manager controls process lifecycle and health checks.
- Runtime orchestrates on-demand startup and switching between models.

```mermaid
graph TB
subgraph "llama package"
A["exceptions.py"]
B["llama_utils.py"]
C["llama_client.py"]
D["llama_config.py"]
E["llama_server_manager.py"]
F["__init__.py"]
end
G["llama_runtime.py"]
F --> A
F --> B
F --> C
F --> D
F --> E
C --> A
C --> B
D --> A
D --> B
E --> A
E --> D
G --> C
G --> D
G --> E
```

**Diagram sources**
- [__init__.py:1-28](file://FastAPI_services/src/llama/__init__.py#L1-L28)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)

**Section sources**
- [__init__.py:1-28](file://FastAPI_services/src/llama/__init__.py#L1-L28)

## Core Components
- Custom exceptions:
  - LlamaServerError: raised when llama-server fails to start, stop, or become healthy.
  - LlamaClientError: raised when calls to llama-server’s HTTP API fail or return bad data.
- Utility functions:
  - is_reasoning_model(model_name): detects R1/DeepSeek-style models that emit reasoning_content.
  - default_max_tokens(model_name, ...): suggests max_tokens based on model type.
  - extract_assistant_text(message): normalizes assistant output from chat completion responses, returning (text_to_show, optional_note).

These components are used by the HTTP client and configuration/server management layers to produce consistent behavior and clear error semantics.

**Section sources**
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)

## Architecture Overview
The llama integration follows a layered design:
- Client layer: builds requests, parses responses, and raises domain exceptions.
- Config layer: resolves paths, reads environment variables, and validates prerequisites.
- Server manager: starts/stops the subprocess and performs health checks.
- Runtime: ensures a single managed server instance per model/mmproj combination and returns a configured client.

```mermaid
sequenceDiagram
participant App as "Application"
participant Runtime as "llama_runtime.ensure_model()"
participant Manager as "LlamaServerManager"
participant Config as "LlamaConfig"
participant Client as "LlamaClient"
participant Server as "llama-server"
App->>Runtime : ensure_model(model_path, mmproj_path)
Runtime->>Config : from_env(...) + validate()
Runtime->>Manager : start(replace_existing=True)
Manager->>Server : launch process
Manager-->>Runtime : ready or raise LlamaServerError
Runtime-->>App : LlamaClient.from_config(config)
App->>Client : generate(messages)
Client->>Server : POST /v1/chat/completions
Server-->>Client : JSON response
Client-->>App : assistant text or raise LlamaClientError
```

**Diagram sources**
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)
- [llama_client.py:77-123](file://FastAPI_services/src/llama/llama_client.py#L77-L123)
- [llama_config.py:92-142](file://FastAPI_services/src/llama/llama_config.py#L92-L142)

## Detailed Component Analysis

### Exception Classes and Error Codes
- LlamaServerError
  - Purpose: server lifecycle failures (launch, early exit, timeout, incomplete binary).
  - Typical triggers: missing binary, missing shared library, process exits before healthy, health check timeout.
  - Recovery strategies: rebuild llama-server, verify LD_LIBRARY_PATH, increase start_timeout_sec, switch to smaller quantization.
- LlamaClientError
  - Purpose: HTTP API call failures or malformed responses.
  - Typical triggers: network errors, non-2xx status, invalid JSON, unexpected response shape, empty assistant content.
  - Recovery strategies: retry with backoff, adjust max_tokens, inspect reasoning_content, validate message payload.

Error code mapping guidance:
- Use LlamaServerError for infrastructure/process issues.
- Use LlamaClientError for request/response issues.
- Include actionable context in messages (paths, URLs, sizes, timeouts).

```mermaid
classDiagram
class LlamaServerError {
+message
}
class LlamaClientError {
+message
}
LlamaServerError <|-- LlamaClientError : "no inheritance; sibling types"
```

**Diagram sources**
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

**Section sources**
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)
- [llama_server_manager.py:94-116](file://FastAPI_services/src/llama/llama_server_manager.py#L94-L116)
- [llama_client.py:93-123](file://FastAPI_services/src/llama/llama_client.py#L93-L123)

### Utility Functions: Text Extraction, Response Parsing, Data Transformation
- is_reasoning_model(model_name)
  - Detects reasoning-capable models by name heuristics.
- default_max_tokens(model_name, ...)
  - Suggests token budgets tailored to reasoning vs instruct models.
- extract_assistant_text(message)
  - Normalizes assistant output across reasoning/instruct variants.
  - Returns (text_to_show, optional_note) where note provides user-facing guidance if content is missing or only reasoning_content is present.

Usage pattern:
- In generate(), parse choices[0].message and pass it to extract_assistant_text.
- If note exists, log a warning and surface it to users.
- If text is empty, raise LlamaClientError with the note or a fallback message.

```mermaid
flowchart TD
Start(["extract_assistant_text(message)"]) --> GetContent["Read 'content' field"]
GetContent --> HasContent{"content non-empty?"}
HasContent --> |Yes| ReturnContent["Return (content, None)"]
HasContent --> |No| GetReasoning["Read 'reasoning_content' field"]
GetReasoning --> HasReasoning{"reasoning_content non-empty?"}
HasReasoning --> |Yes| ReturnReasoning["Return (reasoning_content, note)"]
HasReasoning --> |No| ReturnEmpty["Return ('', note)"]
```

**Diagram sources**
- [llama_utils.py:19-36](file://FastAPI_services/src/llama/llama_utils.py#L19-L36)
- [llama_client.py:106-123](file://FastAPI_services/src/llama/llama_client.py#L106-L123)

**Section sources**
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [llama_client.py:106-123](file://FastAPI_services/src/llama/llama_client.py#L106-L123)

### HTTP Client: Request Flow, Error Mapping, Streaming
- chat_completion():
  - Builds payload via _payload().
  - Sends POST to /v1/chat/completions.
  - Raises LlamaClientError on RequestException or ValueError (invalid JSON).
- generate():
  - Calls chat_completion(), extracts choices[0].message.
  - Uses extract_assistant_text() to normalize output.
  - Logs warnings for notes and raises LlamaClientError on empty text.
- stream_deltas():
  - Streams SSE lines, parses deltas, yields incremental text.
  - Raises LlamaClientError on stream connection failure.

```mermaid
sequenceDiagram
participant Caller as "Caller"
participant Client as "LlamaClient"
participant HTTP as "requests"
participant Server as "llama-server"
Caller->>Client : generate(messages)
Client->>HTTP : POST /v1/chat/completions
HTTP-->>Client : response or RequestException
alt success
Client->>Client : parse JSON, extract message
Client->>Client : extract_assistant_text(message)
Client-->>Caller : assistant text
else failure
Client-->>Caller : raise LlamaClientError
end
```

**Diagram sources**
- [llama_client.py:77-123](file://FastAPI_services/src/llama/llama_client.py#L77-L123)
- [llama_client.py:134-176](file://FastAPI_services/src/llama/llama_client.py#L134-L176)

**Section sources**
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)

### Configuration and Validation
- LlamaConfig:
  - Resolves paths relative to base_dir.
  - Reads environment variables for server bin, host/port, timeouts, temperature, max_tokens.
  - Validates presence of server binary, shared libraries, model file, and optional mmproj.
  - Provides effective_max_tokens using default_max_tokens() for model-aware defaults.
- resolve_path():
  - Ensures consistent path resolution for both absolute and relative inputs.

Validation outcomes:
- FileNotFoundError for missing binaries/models/mmproj.
- LlamaServerError for incomplete server build (missing libllama-server-impl.so).

```mermaid
flowchart TD
Start(["validate(require_model)"]) --> CheckBin["Check server_bin exists"]
CheckBin --> BinOK{"Exists?"}
BinOK --> |No| RaiseFileNotFound["Raise FileNotFoundError"]
BinOK --> |Yes| CheckImpl["Check libllama-server-impl.so size/presence"]
CheckImpl --> ImplOK{"OK?"}
ImplOK --> |No| RaiseServerErr["Raise LlamaServerError"]
ImplOK --> |Yes| CheckModel{"require_model and model exists?"}
CheckModel --> |No| RaiseFileNotFound2["Raise FileNotFoundError"]
CheckModel --> |Yes| CheckMmproj{"mmproj set and exists?"}
CheckMmproj --> |No| Done["Pass validation"]
CheckMmproj --> |Yes| Done
```

**Diagram sources**
- [llama_config.py:161-186](file://FastAPI_services/src/llama/llama_config.py#L161-L186)
- [llama_config.py:92-142](file://FastAPI_services/src/llama/llama_config.py#L92-L142)

**Section sources**
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)

### Server Manager: Lifecycle and Health Checks
- start():
  - Optionally stops existing server on port.
  - Launches subprocess with proper env (LD_LIBRARY_PATH) and cwd.
  - Waits until health endpoint responds or times out.
  - Raises LlamaServerError on launch failure, early exit, or timeout.
- stop():
  - Terminates/kills process and optionally kills by port.
  - Returns status messages including warnings if still reachable.

```mermaid
sequenceDiagram
participant Runtime as "llama_runtime"
participant Manager as "LlamaServerManager"
participant Proc as "subprocess.Popen"
participant Health as "/health"
Runtime->>Manager : start(replace_existing=True)
Manager->>Proc : spawn llama-server
loop until deadline
Manager->>Health : GET /health
alt reachable
Manager-->>Runtime : ready
else not reachable
Manager->>Manager : sleep(0.5)
end
end
alt timeout or early exit
Manager-->>Runtime : raise LlamaServerError
end
```

**Diagram sources**
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)
- [llama_server_manager.py:118-137](file://FastAPI_services/src/llama/llama_server_manager.py#L118-L137)

**Section sources**
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)

### Runtime Orchestration
- ensure_model():
  - Loads base config from environment.
  - Validates configuration.
  - Starts or reuses server depending on model/mmproj changes and reachability.
  - Returns a configured LlamaClient.
- stop_runtime():
  - Stops managed server on shutdown.

```mermaid
flowchart TD
Start(["ensure_model(model_path, mmproj_path)"]) --> ValidatePath["Validate model path exists"]
ValidatePath --> LoadBase["_get_base_config()"]
LoadBase --> WithModel["config.with_model_path(...)"]
WithModel --> ValidateCfg["config.validate(require_model=True)"]
ValidateCfg --> NeedStart{"Need start?"}
NeedStart --> |Yes| StopPrev["Stop previous manager (best-effort)"]
StopPrev --> StartNew["manager.start(replace_existing=True)"]
StartNew --> UpdateState["Update loaded model/mmproj"]
NeedStart --> |No| SyncCfg["Sync manager.config"]
UpdateState --> ReturnClient["Return LlamaClient.from_config(config)"]
SyncCfg --> ReturnClient
```

**Diagram sources**
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_runtime.py:94-107](file://FastAPI_services/src/llama_runtime.py#L94-L107)

**Section sources**
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)

## Dependency Analysis
- Package exports:
  - __init__.py exposes exceptions, client, config, server manager, and utilities.
- Internal dependencies:
  - llama_client depends on exceptions and utils.
  - llama_config depends on exceptions and utils.
  - llama_server_manager depends on exceptions and config.
  - llama_runtime depends on client, config, server manager, and exceptions.

```mermaid
graph LR
Init["__init__.py"] --> Ex["exceptions.py"]
Init --> Utils["llama_utils.py"]
Init --> Client["llama_client.py"]
Init --> Config["llama_config.py"]
Init --> Manager["llama_server_manager.py"]
Client --> Ex
Client --> Utils
Config --> Ex
Config --> Utils
Manager --> Ex
Manager --> Config
Runtime["llama_runtime.py"] --> Client
Runtime --> Config
Runtime --> Manager
```

**Diagram sources**
- [__init__.py:1-28](file://FastAPI_services/src/llama/__init__.py#L1-L28)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)

**Section sources**
- [__init__.py:1-28](file://FastAPI_services/src/llama/__init__.py#L1-L28)

## Performance Considerations
- Token budgeting:
  - Use default_max_tokens() to avoid overly long generations for reasoning models.
- Timeouts:
  - Tune request_timeout_sec for large prompts and slow CPU inference.
  - Increase start_timeout_sec for large quants on CPU.
- Streaming:
  - Prefer stream_deltas() for interactive UX to reduce perceived latency.
- Process management:
  - Reuse running server when possible; avoid unnecessary restarts.

## Troubleshooting Guide
Common issues and resolutions:
- Server does not start:
  - Verify LLAMA_SERVER_BIN path and permissions.
  - Ensure libllama-server-impl.so exists next to the binary.
  - Check LD_LIBRARY_PATH is set correctly by the manager.
- Health check timeout:
  - Increase start_timeout_sec.
  - Switch to smaller quantization (e.g., Q4_K_M).
- Empty assistant response:
  - Increase max_tokens.
  - For reasoning models, inspect reasoning_content and consider surfacing it to users.
- Invalid JSON or unexpected response shape:
  - Confirm server version compatibility.
  - Log full response body for diagnostics.

Logging patterns:
- Use module-level logger.info/warning/error consistently.
- Include actionable context in messages (paths, URLs, sizes, timeouts).
- When notes exist from extract_assistant_text(), log warnings and surface them to users.

Debugging techniques:
- Reproduce with minimal messages list.
- Inspect raw JSON from chat_completion() when generate() fails.
- Monitor process state and health endpoint during startup.

Monitoring error patterns:
- Track frequency of LlamaClientError vs LlamaServerError.
- Alert on repeated timeouts or early exits.
- Correlate with model switches and mmproj usage.

User-friendly error messages:
- Translate internal errors into concise, actionable guidance.
- Provide next steps (increase tokens, rebuild server, check paths).

Examples of exception handling in client code:
- Wrap generate() calls in try/except LlamaClientError to show friendly messages.
- On streaming failures, fall back to non-streaming generate().
- Surface notes from extract_assistant_text() as UI hints.

Guidelines for extending exception types:
- Keep hierarchy shallow and purpose-driven.
- Add specific subclasses only when distinct recovery strategies are needed.
- Always include contextual details in messages.

Adding new utility functions:
- Place pure helpers in llama_utils.py.
- Keep functions side-effect free and well-typed.
- Export through __init__.py for discoverability.

**Section sources**
- [llama_client.py:93-123](file://FastAPI_services/src/llama/llama_client.py#L93-L123)
- [llama_server_manager.py:94-116](file://FastAPI_services/src/llama/llama_server_manager.py#L94-L116)
- [llama_config.py:161-186](file://FastAPI_services/src/llama/llama_config.py#L161-L186)
- [llama_utils.py:19-36](file://FastAPI_services/src/llama/llama_utils.py#L19-L36)

## Conclusion
The llama integration layer uses a small, focused set of exceptions and utilities to deliver robust, predictable behavior. Clear separation between server lifecycle errors and HTTP client errors enables precise recovery strategies. Utility functions normalize outputs across model types, while configuration and runtime orchestration ensure reliable startup and switching. Following the logging, debugging, and extension guidelines will maintain reliability and clarity as the system evolves.

## Appendices
- Quick reference:
  - LlamaServerError: use for process/startup/health issues.
  - LlamaClientError: use for request/response issues.
  - extract_assistant_text(): always prefer over manual parsing.
  - default_max_tokens(): use for model-aware token budgets.
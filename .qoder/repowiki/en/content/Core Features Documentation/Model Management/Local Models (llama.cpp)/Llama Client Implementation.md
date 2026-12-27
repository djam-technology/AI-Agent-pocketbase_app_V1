# Llama Client Implementation

<cite>
**Referenced Files in This Document**
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
- [llama_config.py](file://FastAPI_services/src/llama/llama_config.py)
- [exceptions.py](file://FastAPI_services/src/llama/exceptions.py)
- [llama_utils.py](file://FastAPI_services/src/llama/llama_utils.py)
- [llama_server_manager.py](file://FastAPI_services/src/llama/llama_server_manager.py)
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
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

## Introduction
This document explains the LlamaClient class that provides an OpenAI-compatible HTTP interface to a local llama-server for GGUF model inference. It covers initialization from configuration, synchronous and streaming chat completion flows, parameter passing, error handling, and integration with the FastAPI service. The goal is to make the client’s behavior clear for both developers integrating it and operators troubleshooting issues.

## Project Structure
The LlamaClient lives in the local llama integration package and interacts with:
- Configuration via LlamaConfig
- Process lifecycle via LlamaServerManager
- Utilities for reasoning models and text extraction
- FastAPI endpoints that wrap streaming and non-streaming chat

```mermaid
graph TB
subgraph "Local LLM Integration"
LC["LlamaClient"]
CFG["LlamaConfig"]
SM["LlamaServerManager"]
UT["llama_utils"]
EX["exceptions"]
end
subgraph "App Layer"
RT["llama_runtime.ensure_model"]
CS["ChatSession"]
API["FastAPI /v1/chat/completions"]
end
CFG --> LC
SM --> RT
RT --> LC
CS --> LC
API --> CS
API --> RT
LC --> UT
LC --> EX
```

**Diagram sources**
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)

**Section sources**
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [llama_server_manager.py:1-137](file://FastAPI_services/src/llama/llama_server_manager.py#L1-L137)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [chat_session.py:1-293](file://FastAPI_services/src/chat_session.py#L1-L293)
- [main.py:1-1284](file://FastAPI_services/main.py#L1-L1284)

## Core Components
- LlamaClient: HTTP client for llama-server chat completions (synchronous and streaming).
- LlamaConfig: Dataclass holding server/model paths, host/port, timeouts, sampling defaults, and helpers.
- LlamaServerManager: Starts/stops the llama-server process and health-checks it.
- llama_utils: Helpers for reasoning models and extracting assistant text.
- exceptions: Custom exceptions for server/client errors.
- llama_runtime: Process-wide manager that ensures a running llama-server and returns a configured LlamaClient.
- ChatSession: Orchestrates conversation history and calls any ChatLLM (including LlamaClient).
- FastAPI main: Exposes /v1/chat/completions and /chat endpoints; wires streaming SSE back to clients.

Key responsibilities:
- Build payloads and send requests to llama-server’s /v1/chat/completions.
- Parse responses and extract assistant text, including reasoning-only models.
- Stream token deltas using Server-Sent Events (SSE).
- Provide a drop-in generate(messages) method compatible with ChatSession.

**Section sources**
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)

## Architecture Overview
The client integrates into a layered architecture:
- FastAPI routes accept user requests and build message payloads.
- ChatSession manages history and calls the injected LLM provider (OpenRouter or LlamaClient).
- For local models, llama_runtime ensures a running llama-server and returns a configured LlamaClient.
- LlamaClient sends JSON payloads to llama-server over HTTP and streams SSE deltas when requested.

```mermaid
sequenceDiagram
participant FE as "Frontend"
participant API as "FastAPI /v1/chat/completions"
participant CS as "ChatSession"
participant RT as "llama_runtime.ensure_model"
participant SM as "LlamaServerManager"
participant LC as "LlamaClient"
participant LS as "llama-server"
FE->>API : POST /v1/chat/completions {messages, stream}
API->>RT : ensure_model(model_path, mmproj)
RT->>SM : start() if needed
SM-->>RT : ready
RT-->>API : LlamaClient.from_config(config)
API->>CS : begin_turn(user_input)
CS-->>API : payload (system + history + user)
API->>LC : stream_deltas(payload) or generate(payload)
LC->>LS : POST /v1/chat/completions (stream=True)
LS-->>LC : SSE data : {...delta...}
LC-->>API : yield delta
API-->>FE : SSE data : {choices : [{delta : {content}}]}
API->>CS : finish_turn(full_text)
CS-->>API : persisted
API-->>FE : data : [DONE]
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_server_manager.py:53-116](file://FastAPI_services/src/llama/llama_server_manager.py#L53-L116)
- [llama_client.py:134-176](file://FastAPI_services/src/llama/llama_client.py#L134-L176)
- [chat_session.py:177-215](file://FastAPI_services/src/chat_session.py#L177-L215)

## Detailed Component Analysis

### LlamaClient
LlamaClient implements the OpenAI-compatible chat completions contract for llama-server.

Key behaviors:
- Initialization accepts base_url, temperature, max_tokens, and timeout.
- from_config builds a client from LlamaConfig fields.
- chat_completion posts JSON to /v1/chat/completions and returns full response dict.
- generate extracts assistant text from choices[0].message, supporting reasoning models.
- generate_with_meta returns reply text, full JSON, and optional note.
- stream_deltas yields token deltas from SSE stream, deduplicating overlapping content.

```mermaid
classDiagram
class LlamaClient {
+string base_url
+float temperature
+int max_tokens
-float _timeout
+from_config(config) LlamaClient
+chat_completions_url string
+chat_completion(messages, temperature, max_tokens, **sampling) dict
+generate(messages, **sampling) string
+generate_with_meta(messages) tuple
+stream_deltas(messages, **sampling) Iterator~string~
-_payload(messages, temperature, max_tokens, repeat_penalty, stream, **ignored) dict
}
class LlamaConfig {
+string host
+int port
+float request_timeout_sec
+float temperature
+int? max_tokens
+base_url string
+effective_max_tokens int
}
class LlamaUtils {
+extract_assistant_text(message) tuple
+is_reasoning_model(name) bool
+default_max_tokens(name, reasoning, instruct) int
}
LlamaClient --> LlamaConfig : "from_config()"
LlamaClient --> LlamaUtils : "extract_assistant_text()"
```

**Diagram sources**
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)

#### Synchronous chat completion flow
```mermaid
flowchart TD
Start([Call generate/messages]) --> BuildPayload["_payload() with messages, temperature, max_tokens"]
BuildPayload --> PostReq["POST /v1/chat/completions (json)"]
PostReq --> RespOK{"HTTP OK?"}
RespOK --> |No| RaiseNet["raise LlamaClientError(request failed)"]
RespOK --> |Yes| ParseJSON["response.json()"]
ParseJSON --> ExtractMsg["data['choices'][0]['message']"]
ExtractMsg --> ExtractText["extract_assistant_text(message)"]
ExtractText --> HasText{"text not empty?"}
HasText --> |No| RaiseEmpty["raise LlamaClientError(empty response)"]
HasText --> |Yes| ReturnText["return text"]
```

**Diagram sources**
- [llama_client.py:41-123](file://FastAPI_services/src/llama/llama_client.py#L41-L123)
- [llama_utils.py:19-36](file://FastAPI_services/src/llama/llama_utils.py#L19-L36)

#### Streaming SSE flow
```mermaid
flowchart TD
Start([Call stream_deltas]) --> BuildStreamPayload["_payload(stream=True)"]
BuildStreamPayload --> PostStream["POST /v1/chat/completions (stream=True)"]
PostStream --> IterateLines["iter_lines(decode_unicode=True)"]
IterateLines --> CheckLine{"line starts with 'data:' ?"}
CheckLine --> |No| IterateLines
CheckLine --> |Yes| ParseChunk["json.loads(data)"]
ParseChunk --> GetDelta{"choices[0].delta.content exists?"}
GetDelta --> |No| IterateLines
GetDelta --> |Yes| Dedup["deduplicate against produced prefix"]
Dedup --> YieldDelta["yield piece"]
YieldDelta --> IterateLines
IterateLines --> Done{"chunk == '[DONE]' ?"}
Done --> |Yes| CloseResp["response.close()"]
Done --> |No| IterateLines
CloseResp --> End([Iterator ends])
```

**Diagram sources**
- [llama_client.py:134-176](file://FastAPI_services/src/llama/llama_client.py#L134-L176)

#### Parameter passing and defaults
- Default temperature and max_tokens are stored on the client instance.
- Per-call overrides can be passed through generate/generate_with_meta/stream_deltas.
- repeat_penalty and other sampling kwargs are forwarded to llama-server via _payload.

**Section sources**
- [llama_client.py:27-61](file://FastAPI_services/src/llama/llama_client.py#L27-L61)
- [llama_client.py:77-123](file://FastAPI_services/src/llama/llama_client.py#L77-L123)
- [llama_client.py:134-176](file://FastAPI_services/src/llama/llama_client.py#L134-L176)

### LlamaConfig
LlamaConfig centralizes server and model settings used by LlamaClient and LlamaServerManager.

Highlights:
- Host/port/base_url and URLs for health and chat completions.
- effective_max_tokens chooses a sensible default based on model type.
- from_env loads values from environment variables and resolves file paths.
- validate checks binaries and model files exist.

Usage:
- LlamaClient.from_config reads base_url, temperature, effective_max_tokens, and request_timeout_sec.

**Section sources**
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_client.py:63-71](file://FastAPI_services/src/llama/llama_client.py#L63-L71)

### LlamaServerManager and Runtime
LlamaServerManager launches and monitors the llama-server subprocess, polling its health endpoint until ready.

llama_runtime.ensure_model:
- Validates model path and optional mmproj.
- Ensures a single process-wide manager is started/restarted when model or projector changes.
- Returns a configured LlamaClient via LlamaClient.from_config.

**Section sources**
- [llama_server_manager.py:19-137](file://FastAPI_services/src/llama/llama_server_manager.py#L19-L137)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)

### ChatSession Integration
ChatSession abstracts conversation orchestration and uses any ChatLLM implementation. LlamaClient implements the minimal generate(messages) -> str protocol, making it interchangeable with OpenRouterClient.

In streaming mode, FastAPI detects whether the LLM supports stream_deltas and adapts accordingly.

**Section sources**
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [chat_session.py:177-215](file://FastAPI_services/src/chat_session.py#L177-L215)
- [main.py:1038-1058](file://FastAPI_services/main.py#L1038-L1058)

### FastAPI Endpoints and SSE Wrapping
/v1/chat/completions:
- Accepts messages, session_id, rag flags, and provider selection.
- Builds ChatSession, begins turn, then either calls generate or stream_deltas.
- Streams SSE events to the client and persists final assistant text.

/chat:
- Non-streaming wrapper around ChatSession.chat.

Error mapping:
- LlamaClientError and LlamaServerError are surfaced as HTTP 502 Bad Gateway.

**Section sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [main.py:1086-1153](file://FastAPI_services/main.py#L1086-L1153)

## Dependency Analysis
High-level dependencies:
- LlamaClient depends on requests, logging, and local utilities.
- LlamaClient.from_config depends on LlamaConfig.
- LlamaRuntime depends on LlamaServerManager and LlamaConfig.
- FastAPI routes depend on ChatSession and LlamaRuntime.

```mermaid
graph LR
API["FastAPI Routes"] --> CS["ChatSession"]
API --> RT["llama_runtime"]
RT --> SM["LlamaServerManager"]
RT --> LC["LlamaClient"]
LC --> CFG["LlamaConfig"]
LC --> UT["llama_utils"]
LC --> EX["exceptions"]
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

**Section sources**
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [main.py:1-1284](file://FastAPI_services/main.py#L1-L1284)

## Performance Considerations
- Streaming reduces perceived latency by delivering tokens incrementally. Prefer stream_deltas for long responses.
- Large responses increase memory usage on both client and server sides; keep max_tokens reasonable.
- Use repeat_penalty and frequency_penalty judiciously to control repetition without excessive compute.
- Ensure request_timeout_sec is sufficient for large outputs; adjust via LlamaConfig.request_timeout_sec.
- Avoid unnecessary reinitialization; llama_runtime caches the manager and config per process.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and remedies:
- Network failures: LlamaClientError wraps requests.RequestException during chat_completion or stream_deltas. Verify llama-server is reachable and base_url is correct.
- Invalid JSON: LlamaClientError raised when response.json() fails; check llama-server logs and payload.
- Empty assistant response: LlamaClientError raised when no usable text is extracted; consider increasing max_tokens or checking reasoning_content fallback.
- Model unavailability: LlamaServerError indicates launch failure or health check timeout; verify binary, shared libraries, and model path.
- Streaming connection drops: The SSE loop closes the response in a finally block; partial replies are persisted by ChatSession.finish_turn.

Debugging tips:
- Enable INFO-level logging to see initialization and notes about reasoning-only responses.
- Inspect FastAPI logs for HTTP 502 details mapped from LlamaClientError/LlamaServerError.
- Confirm /health endpoint responds before sending chat requests.
- For reasoning models, ensure max_tokens accommodates reasoning_content plus final answer.

**Section sources**
- [llama_client.py:93-123](file://FastAPI_services/src/llama/llama_client.py#L93-L123)
- [llama_client.py:134-176](file://FastAPI_services/src/llama/llama_client.py#L134-L176)
- [llama_server_manager.py:97-116](file://FastAPI_services/src/llama/llama_server_manager.py#L97-L116)
- [main.py:1061-1083](file://FastAPI_services/main.py#L1061-L1083)
- [main.py:1128-1153](file://FastAPI_services/main.py#L1128-L1153)

## Conclusion
LlamaClient provides a clean, OpenAI-compatible interface to llama-server for GGUF-based local inference. It supports both synchronous and streaming chat completions, integrates seamlessly with ChatSession, and is managed at runtime by llama_runtime and LlamaServerManager. Proper configuration, parameter tuning, and error handling enable robust operation across varying model sizes and response lengths.

[No sources needed since this section summarizes without analyzing specific files]
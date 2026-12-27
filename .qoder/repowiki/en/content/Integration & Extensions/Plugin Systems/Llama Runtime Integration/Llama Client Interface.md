# Llama Client Interface

<cite>
**Referenced Files in This Document**
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
- [llama_config.py](file://FastAPI_services/src/llama/llama_config.py)
- [llama_utils.py](file://FastAPI_services/src/llama/llama_utils.py)
- [exceptions.py](file://FastAPI_services/src/llama/exceptions.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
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
This document describes the LlamaClient HTTP interface that provides OpenAI-compatible chat completions against a local llama-server. It covers client initialization parameters (base_url, temperature, max_tokens, timeout), synchronous and streaming APIs, response parsing, metadata extraction, error handling, retry guidance, connection management, and integration with ChatSession.

## Project Structure
The LlamaClient lives under the local LLM integration module alongside configuration, utilities, and exception types. The relevant files are:
- LlamaClient implementation and HTTP methods
- Configuration loader for environment-based settings
- Utilities for reasoning models and assistant text extraction
- Custom exceptions for client/server errors
- ChatSession orchestration that consumes any LLM provider implementing generate(messages) -> str

```mermaid
graph TB
subgraph "Local LLM Integration"
A["llama_client.py<br/>LlamaClient"]
B["llama_config.py<br/>LlamaConfig"]
C["llama_utils.py<br/>extract_assistant_text()"]
D["exceptions.py<br/>LlamaClientError"]
end
subgraph "Orchestration"
E["chat_session.py<br/>ChatSession"]
end
subgraph "Alternative Provider"
F["openrouter_client.py<br/>OpenRouterClient"]
end
A --> C
A --> D
B --> A
E --> A
E --> F
```

**Diagram sources**
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)
- [chat_session.py:37-75](file://FastAPI_services/src/chat_session.py#L37-L75)
- [openrouter_client.py:65-172](file://FastAPI_services/src/openrouter_client.py#L65-L172)

**Section sources**
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_config.py:1-186](file://FastAPI_services/src/llama/llama_config.py#L1-L186)
- [chat_session.py:1-293](file://FastAPI_services/src/chat_session.py#L1-L293)

## Core Components
- LlamaClient: HTTP client for /v1/chat/completions with OpenAI-compatible payload and SSE streaming.
- LlamaConfig: Environment-driven configuration used to construct LlamaClient via from_config().
- extract_assistant_text(): Helper to handle reasoning models and extract final answer or reasoning content.
- ChatLLM protocol: Minimal interface (generate(messages) -> str) implemented by both LlamaClient and OpenRouterClient.
- ChatSession: Orchestrates conversation history, RAG context injection, and calls llm.generate(payload).

Key responsibilities:
- Constructing request payloads with base defaults and per-call overrides.
- Handling full JSON responses and extracting assistant text.
- Streaming deltas over Server-Sent Events (SSE).
- Centralized error handling via LlamaClientError.

**Section sources**
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [chat_session.py:37-75](file://FastAPI_services/src/chat_session.py#L37-L75)

## Architecture Overview
LlamaClient is one of two interchangeable providers behind ChatSession’s ChatLLM protocol. ChatSession builds a message list (system prompt + history + optional RAG context) and calls llm.generate(payload). For advanced use cases, callers can also call chat_completion() directly to get the full JSON body or stream_deltas() for incremental text.

```mermaid
sequenceDiagram
participant App as "Application"
participant Session as "ChatSession"
participant Client as "LlamaClient"
participant Server as "llama-server"
App->>Session : chat(user_input)
Session->>Session : build system + history payload
Session->>Client : generate(payload)
Client->>Server : POST /v1/chat/completions (JSON)
Server-->>Client : 200 OK + JSON
Client-->>Session : assistant text
Session-->>App : reply text
Note over Client,Server : For streaming, use stream_deltas() instead of generate()
```

**Diagram sources**
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [llama_client.py:106-123](file://FastAPI_services/src/llama/llama_client.py#L106-L123)

## Detailed Component Analysis

### LlamaClient Initialization Parameters
- base_url: Base address of llama-server; trailing slash is stripped automatically.
- temperature: Sampling temperature; default 0.2; can be overridden per call.
- max_tokens: Maximum tokens; default 256; can be overridden per call.
- timeout: Request timeout in seconds; default 300.0.

Construction options:
- Direct construction: LlamaClient(base_url=..., temperature=..., max_tokens=..., timeout=...)
- From config: LlamaClient.from_config(LlamaConfig(...)) uses base_url, temperature, effective_max_tokens, and request_timeout_sec.

**Section sources**
- [llama_client.py:27-39](file://FastAPI_services/src/llama/llama_client.py#L27-L39)
- [llama_client.py:63-71](file://FastAPI_services/src/llama/llama_client.py#L63-L71)
- [llama_config.py:44-91](file://FastAPI_services/src/llama/llama_config.py#L44-L91)

### Request Payload Construction and Parameter Overrides
- _payload() validates non-empty messages and merges defaults with per-call overrides for temperature and max_tokens.
- Supports repeat_penalty when provided.
- stream flag is set to True for streaming requests.

Payload fields:
- messages: List of role/content dicts.
- temperature: Float override or default.
- max_tokens: Int override or default.
- stream: Boolean (True for streaming).
- repeat_penalty: Optional float.

**Section sources**
- [llama_client.py:41-61](file://FastAPI_services/src/llama/llama_client.py#L41-L61)

### Synchronous Completion: chat_completion()
- Builds payload and posts to /v1/chat/completions.
- Returns the full JSON body on success.
- Raises LlamaClientError on network errors or invalid JSON.

Usage pattern:
- Call chat_completion(messages, temperature=..., max_tokens=..., **sampling) to receive raw JSON.
- Inspect data["choices"][0]["message"] for content and metadata.

**Section sources**
- [llama_client.py:77-104](file://FastAPI_services/src/llama/llama_client.py#L77-L104)

### Assistant Text Extraction: generate()
- Calls chat_completion(), extracts choices[0].message, and uses extract_assistant_text() to return plain text.
- Handles reasoning models by falling back to reasoning_content if content is empty.
- Logs notes and raises LlamaClientError if no usable text is returned.

Integration:
- Implements ChatLLM.generate(messages) -> str, enabling drop-in replacement for OpenRouterClient.

**Section sources**
- [llama_client.py:106-123](file://FastAPI_services/src/llama/llama_client.py#L106-L123)
- [llama_utils.py:19-36](file://FastAPI_services/src/llama/llama_utils.py#L19-L36)
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)

### Metadata Extraction: generate_with_meta()
- Returns a tuple of (reply_text, full_response_json, optional_note).
- Useful when you need both the assistant text and the complete server response for logging or analytics.

**Section sources**
- [llama_client.py:125-132](file://FastAPI_services/src/llama/llama_client.py#L125-L132)

### Streaming Responses: stream_deltas()
- Posts with stream=True and iterates over SSE lines.
- Parses each line starting with "data:", decodes JSON chunks, and yields delta.content pieces.
- Deduplicates overlapping prefixes to avoid re-emitting already produced text.
- Ensures the response is closed in a finally block.

SSE parsing behavior:
- Skips blank lines and non-data lines.
- Stops at "[DONE]".
- Ignores malformed JSON chunks gracefully.

```mermaid
flowchart TD
Start(["stream_deltas entry"]) --> Build["Build payload with stream=True"]
Build --> Post["POST /v1/chat/completions (stream=True)"]
Post --> Status{"HTTP status OK?"}
Status --> |No| RaiseErr["Raise LlamaClientError"]
Status --> |Yes| Iterate["Iterate lines"]
Iterate --> LineCheck{"Line starts with 'data:'?"}
LineCheck --> |No| Iterate
LineCheck --> |Yes| Parse["Parse JSON chunk"]
Parse --> DoneCheck{"Chunk == '[DONE]'?"}
DoneCheck --> |Yes| CloseResp["Close response"]
DoneCheck --> |No| Extract["Extract delta.content"]
Extract --> Dedup{"Prefix dedup needed?"}
Dedup --> |Yes| Trim["Trim prefix"]
Dedup --> |No| Keep["Keep piece"]
Trim --> Yield["Yield piece"]
Keep --> Yield
Yield --> Iterate
CloseResp --> End(["Exit"])
```

**Diagram sources**
- [llama_client.py:134-176](file://FastAPI_services/src/llama/llama_client.py#L134-L176)

**Section sources**
- [llama_client.py:134-176](file://FastAPI_services/src/llama/llama_client.py#L134-L176)

### Error Handling Patterns
- Network and HTTP errors raise LlamaClientError wrapping the underlying requests.RequestException.
- Invalid JSON responses raise LlamaClientError wrapping ValueError.
- Unexpected response shapes in generate() raise LlamaClientError with details.
- Empty assistant responses raise LlamaClientError with a descriptive note.

Retry logic:
- No automatic retries are implemented in LlamaClient.
- Recommended approach: wrap calls in your own retry loop with exponential backoff for transient errors (e.g., timeouts, 5xx).

Connection management:
- Uses requests.post with explicit timeout.
- For streaming, ensures response.close() in a finally block.

**Section sources**
- [llama_client.py:93-104](file://FastAPI_services/src/llama/llama_client.py#L93-L104)
- [llama_client.py:112-123](file://FastAPI_services/src/llama/llama_client.py#L112-L123)
- [llama_client.py:134-176](file://FastAPI_services/src/llama/llama_client.py#L134-L176)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

### Integration with ChatSession
- ChatSession constructs a message list including system prompt, prior history, and optional RAG context.
- It calls llm.generate(payload) where llm can be LlamaClient or OpenRouterClient.
- For streaming workflows, begin_turn() returns the payload so callers can stream deltas and then finish_turn() persists the assembled reply.

```mermaid
sequenceDiagram
participant CS as "ChatSession"
participant LC as "LlamaClient"
participant LS as "llama-server"
CS->>CS : begin_turn(user_input)
CS->>LC : stream_deltas(payload)
LC->>LS : POST /v1/chat/completions (stream=True)
LS-->>LC : SSE deltas
LC-->>CS : yield delta.text
CS->>CS : assemble full reply
CS->>CS : finish_turn(reply)
```

**Diagram sources**
- [chat_session.py:177-215](file://FastAPI_services/src/chat_session.py#L177-L215)
- [llama_client.py:134-176](file://FastAPI_services/src/llama/llama_client.py#L134-L176)

**Section sources**
- [chat_session.py:131-215](file://FastAPI_services/src/chat_session.py#L131-L215)

### Usage Examples

Synchronous request:
- Use generate(messages) to get assistant text only.
- Use chat_completion(messages) to get the full JSON body for inspection.

Streaming request:
- Use stream_deltas(messages) to iterate over incremental text pieces.
- Assemble the full reply and persist it using finish_turn().

Parameter overrides:
- Pass temperature, max_tokens, repeat_penalty, or other sampling kwargs to chat_completion(), generate(), or stream_deltas() to override defaults for a single call.

**Section sources**
- [llama_client.py:77-132](file://FastAPI_services/src/llama/llama_client.py#L77-L132)
- [llama_client.py:134-176](file://FastAPI_services/src/llama/llama_client.py#L134-L176)
- [chat_session.py:131-215](file://FastAPI_services/src/chat_session.py#L131-L215)

## Dependency Analysis
LlamaClient depends on:
- requests for HTTP I/O
- LlamaClientError for consistent error signaling
- extract_assistant_text for robust assistant text extraction

It integrates with:
- LlamaConfig via from_config()
- ChatSession via the ChatLLM protocol

```mermaid
classDiagram
class LlamaClient {
+__init__(base_url, temperature, max_tokens, timeout)
+from_config(config)
+chat_completions_url
+chat_completion(messages, temperature, max_tokens, **sampling) dict
+generate(messages, **sampling) str
+generate_with_meta(messages) tuple
+stream_deltas(messages, **sampling) Iterator[str]
}
class LlamaConfig {
+base_url
+temperature
+effective_max_tokens
+request_timeout_sec
+from_env(...)
}
class ChatSession {
+chat(user_input) str
+begin_turn(user_input) list
+finish_turn(answer) void
}
class OpenRouterClient {
+generate(messages, **sampling) str
+stream_deltas(messages, **sampling) Iterator[str]
}
LlamaClient --> LlamaConfig : "constructed via from_config()"
ChatSession --> LlamaClient : "uses generate()/stream_deltas()"
ChatSession --> OpenRouterClient : "alternative provider"
```

**Diagram sources**
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [chat_session.py:37-75](file://FastAPI_services/src/chat_session.py#L37-L75)
- [openrouter_client.py:65-172](file://FastAPI_services/src/openrouter_client.py#L65-L172)

**Section sources**
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [chat_session.py:37-75](file://FastAPI_services/src/chat_session.py#L37-L75)
- [openrouter_client.py:65-172](file://FastAPI_services/src/openrouter_client.py#L65-L172)

## Performance Considerations
- Timeout tuning: Increase timeout for long-running generations; decrease for responsive UIs.
- Token limits: Adjust max_tokens based on model capabilities; reasoning models may require higher values.
- Streaming: Prefer stream_deltas() for large outputs to reduce latency and memory usage.
- Payload size: Keep message lists concise; excessive history increases token usage and latency.
- Deduplication: stream_deltas() avoids re-emitting already produced text, minimizing redundant processing.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Empty assistant response: Ensure max_tokens is sufficient; check extract_assistant_text() notes and logs.
- Invalid JSON from server: Verify llama-server version compatibility and response format.
- Network errors: Check base_url connectivity and firewall rules; implement retry logic in your application layer.
- Unexpected response shape: Validate choices[0].message structure; inspect full JSON via generate_with_meta().

Recommended patterns:
- Wrap calls in try/except LlamaClientError to surface meaningful messages.
- Log full responses during development using generate_with_meta().
- For streaming, ensure consumers handle partial deltas and finalize assembly before finish_turn().

**Section sources**
- [llama_client.py:106-132](file://FastAPI_services/src/llama/llama_client.py#L106-L132)
- [llama_utils.py:19-36](file://FastAPI_services/src/llama/llama_utils.py#L19-L36)
- [exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

## Conclusion
LlamaClient provides a clean, OpenAI-compatible interface for local llama-server interactions, supporting both synchronous and streaming modes. With parameter overrides, robust error handling, and seamless integration into ChatSession, it enables flexible and reliable local LLM usage. Adopt streaming for large outputs, tune timeouts and token limits per workload, and implement application-level retries for resilience.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### API Reference Summary
- LlamaClient.__init__(base_url, temperature, max_tokens, timeout)
- LlamaClient.from_config(config)
- LlamaClient.chat_completion(messages, temperature, max_tokens, **sampling) -> dict
- LlamaClient.generate(messages, **sampling) -> str
- LlamaClient.generate_with_meta(messages) -> (str, dict, Optional[str])
- LlamaClient.stream_deltas(messages, **sampling) -> Iterator[str]

**Section sources**
- [llama_client.py:27-176](file://FastAPI_services/src/llama/llama_client.py#L27-L176)
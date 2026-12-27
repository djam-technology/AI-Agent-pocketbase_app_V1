# LLM Client Integration

<cite>
**Referenced Files in This Document**
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [llama_config.py](file://FastAPI_services/src/llama/llama_config.py)
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [main.py](file://FastAPI_services/main.py)
- [exceptions.py](file://FastAPI_services/src/exceptions.py)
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

## Introduction
This document explains the LLM client integration patterns used by the application. It focuses on the ChatLLM protocol interface that defines a minimal contract for LLM clients, how both OpenRouterClient and LlamaClient implement this interface, and how dependency injection enables provider switching between online models via OpenRouter and local GGUF models served by llama-server. You will learn about the generate() method signature, message payload construction, error handling strategies, and configuration differences for each provider.

## Project Structure
The LLM integration lives primarily under FastAPI_services/src with two concrete providers:
- Online provider: OpenRouterClient (OpenRouter API)
- Local provider: LlamaClient (local llama-server HTTP endpoint)

ChatSession uses a Protocol-based interface to remain provider-agnostic. The FastAPI layer wires providers into requests through dependency helpers and runtime management for local models.

```mermaid
graph TB
subgraph "FastAPI Layer"
Main["main.py"]
Deps["deps.py"]
end
subgraph "Orchestration"
Session["ChatSession<br/>Protocol ChatLLM"]
end
subgraph "Providers"
OR["OpenRouterClient"]
LL["LlamaClient"]
end
subgraph "Local Runtime"
LR["llama_runtime.py"]
LCfg["LlamaConfig"]
end
Main --> Session
Main --> OR
Main --> LR
LR --> LCfg
LR --> LL
Session --> OR
Session --> LL
```

**Diagram sources**
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [openrouter_client.py:65-172](file://FastAPI_services/src/openrouter_client.py#L65-L172)
- [llama_client.py:24-123](file://FastAPI_services/src/llama/llama_client.py#L24-L123)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_config.py:44-90](file://FastAPI_services/src/llama/llama_config.py#L44-L90)

**Section sources**
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)

## Core Components
- ChatLLM Protocol: A minimal interface defining generate(messages) -> str. Both providers implement this so ChatSession can call any LLM backend without knowing details.
- OpenRouterClient: Implements ChatLLM and talks to OpenRouter’s chat-completions API. Provides generate(), stream_deltas(), and embed().
- LlamaClient: Implements ChatLLM and talks to a running llama-server over HTTP. Provides generate(), chat_completion(), stream_deltas(), and generate_with_meta().
- ChatSession: Orchestrates conversation lifecycle, builds payloads, persists history, and calls llm.generate(payload).
- LlamaConfig and llama_runtime: Configure and manage the local llama-server process and expose a factory to obtain a LlamaClient bound to a specific GGUF model.

Key responsibilities:
- Message payload construction is centralized in ChatSession, which appends system prompt, optional RAG context, and prior messages before calling llm.generate().
- Provider-specific request/response parsing happens inside each client.
- Error handling is encapsulated per provider with custom exceptions.

**Section sources**
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [openrouter_client.py:65-172](file://FastAPI_services/src/openrouter_client.py#L65-L172)
- [llama_client.py:24-123](file://FastAPI_services/src/llama/llama_client.py#L24-L123)
- [llama_config.py:44-90](file://FastAPI_services/src/llama/llama_config.py#L44-L90)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)

## Architecture Overview
The architecture follows a clean separation:
- ChatSession depends only on the ChatLLM Protocol.
- main.py selects the provider based on request parameters and constructs the appropriate client.
- For local models, llama_runtime ensures the llama-server process is running and returns a LlamaClient configured for the selected GGUF file.
- For online models, main.py constructs an OpenRouterClient using environment-configured keys and model identifiers.

```mermaid
sequenceDiagram
participant Client as "HTTP Client"
participant API as "FastAPI main.py"
participant Sess as "ChatSession"
participant Prov as "OpenRouterClient or LlamaClient"
participant Net as "OpenRouter / llama-server"
Client->>API : POST /chat or /v1/completions
API->>API : _make_chat_llm(provider, local_model_id)
alt provider == "online"
API->>Prov : OpenRouterClient(...)
else provider == "local"
API->>API : llama_runtime.ensure_model(path, mmproj)
API->>Prov : LlamaClient.from_config(config)
end
API->>Sess : ChatSession(pb, llm=Prov, system_prompt)
Sess->>Sess : build payload (system + history + user)
Sess->>Prov : generate(payload)
Prov->>Net : HTTP request
Net-->>Prov : JSON response
Prov-->>Sess : assistant text
Sess->>Sess : persist reply and update memory
Sess-->>API : reply
API-->>Client : response
```

**Diagram sources**
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [llama_client.py:106-123](file://FastAPI_services/src/llama/llama_client.py#L106-L123)

## Detailed Component Analysis

### ChatLLM Protocol Interface
The ChatLLM Protocol defines the minimal contract for LLM clients:
- generate(messages: list[dict[str, str]]) -> str

Both OpenRouterClient and LlamaClient implement this method, enabling ChatSession to be provider-agnostic.

```mermaid
classDiagram
class ChatLLM {
<<protocol>>
+generate(messages : list[dict]) str
}
class OpenRouterClient {
-_api_key : str
-model : str
-temperature : float
-max_tokens : int
-_timeout : float
-embedding_model : str
+__init__(api_key, model, temperature, max_tokens, timeout, embedding_model)
+generate(messages, **sampling) str
+stream_deltas(messages, **sampling) Iterator[str]
+embed(texts) list[list[float]]
}
class LlamaClient {
-base_url : str
-temperature : float
-max_tokens : int
-_timeout : float
+__init__(base_url, temperature, max_tokens, timeout)
+from_config(config) LlamaClient
+chat_completions_url : str
+chat_completion(messages, **kwargs) dict
+generate(messages, **sampling) str
+generate_with_meta(messages) tuple
+stream_deltas(messages, **sampling) Iterator[str]
}
ChatLLM <|.. OpenRouterClient : "implements"
ChatLLM <|.. LlamaClient : "implements"
```

**Diagram sources**
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [openrouter_client.py:65-172](file://FastAPI_services/src/openrouter_client.py#L65-L172)
- [llama_client.py:24-123](file://FastAPI_services/src/llama/llama_client.py#L24-L123)

**Section sources**
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [openrouter_client.py:65-172](file://FastAPI_services/src/openrouter_client.py#L65-L172)
- [llama_client.py:24-123](file://FastAPI_services/src/llama/llama_client.py#L24-L123)

### OpenRouterClient Implementation
OpenRouterClient implements ChatLLM and communicates with OpenRouter’s chat-completions API. Key behaviors:
- generate(messages, **sampling): Builds a chat body including model, messages, temperature, max_tokens, and optional streaming flag. Sends a POST request, parses choices[0].message.content, and returns plain text. Raises OpenRouterClientError on failures.
- stream_deltas(messages, **sampling): Streams SSE deltas and yields incremental text chunks.
- embed(texts): Uses OpenRouter’s OpenAI-compatible embeddings endpoint.

Message payload construction:
- _chat_body adds model, messages, temperature, max_tokens, and optionally stream and frequency_penalty.

Error handling:
- Network errors are caught and re-raised as OpenRouterClientError.
- Non-OK responses raise OpenRouterClientError with status and detail.
- Response parsing errors raise OpenRouterClientError.

Configuration:
- api_key required; model defaults to a Gemini identifier; temperature, max_tokens, timeout configurable.
- Embedding model configurable separately.

Usage pattern:
- Construct once per service instance or per request depending on key/model rotation needs.
- Use generate() for simple replies; use stream_deltas() for real-time UI updates.

**Section sources**
- [openrouter_client.py:32-62](file://FastAPI_services/src/openrouter_client.py#L32-L62)
- [openrouter_client.py:65-172](file://FastAPI_services/src/openrouter_client.py#L65-L172)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)

### LlamaClient Implementation
LlamaClient implements ChatLLM and communicates with a running llama-server over HTTP at /v1/chat/completions. Key behaviors:
- generate(messages, **sampling): Calls chat_completion(), extracts assistant text from choices[0].message, and handles reasoning models via extract_assistant_text. Returns plain text or raises LlamaClientError if empty or malformed.
- chat_completion(messages, **kwargs): Builds payload with messages, temperature, max_tokens, stream, and optional repeat_penalty. Posts to chat_completions_url and returns full JSON.
- stream_deltas(messages, **sampling): Streams SSE deltas and yields incremental text chunks.
- generate_with_meta(messages): Returns reply text, full JSON response, and optional note.

Message payload construction:
- _payload validates non-empty messages and sets temperature, max_tokens, stream, and repeat_penalty when provided.

Configuration:
- base_url defaults to http://127.0.0.1:8080; temperature, max_tokens, timeout configurable.
- from_config(config) builds a client from LlamaConfig.

Reasoning model support:
- extract_assistant_text falls back to reasoning_content when content is empty and warns about increasing max_tokens for reasoning models.

**Section sources**
- [llama_client.py:24-123](file://FastAPI_services/src/llama/llama_client.py#L24-L123)
- [llama_client.py:124-176](file://FastAPI_services/src/llama/llama_client.py#L124-L176)
- [llama_utils.py:8-36](file://FastAPI_services/src/llama/llama_utils.py#L8-L36)

### ChatSession Orchestration and Payload Construction
ChatSession manages session lifecycle, persists messages, builds payloads, and calls llm.generate():
- start_new_session(user_id, session_name): Creates a new session id and resets in-memory history.
- continue_session(user_id, session_id): Loads persisted history from PocketBase.
- chat(user_input): Persists user message, builds payload (system prompt + optional RAG context + history + user), calls llm.generate(), persists assistant reply, and updates memory.
- begin_turn(user_input): Persists user turn and returns payload for callers who want to modify content (e.g., multimodal images) before streaming.
- finish_turn(answer): Persists assistant reply and updates memory.
- _build_system_content(user_input): Appends RAG context to system message when retriever is provided; raises RAGError on retrieval failure or empty context.

Payload structure:
- First entry is system role with content built from system_prompt and optional knowledge base context.
- Followed by all prior messages in order, then the current user message.

Provider switching:
- ChatSession depends only on ChatLLM Protocol; no provider-specific code exists here.

**Section sources**
- [chat_session.py:44-81](file://FastAPI_services/src/chat_session.py#L44-L81)
- [chat_session.py:85-126](file://FastAPI_services/src/chat_session.py#L85-L126)
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [chat_session.py:177-216](file://FastAPI_services/src/chat_session.py#L177-L216)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)

### Local Model Runtime and Configuration
llama_runtime provides process-wide management of llama-server:
- ensure_model(model_path, mmproj_path): Validates paths, creates LlamaConfig, starts or restarts llama-server when needed, and returns a LlamaClient bound to the selected GGUF and optional projector.
- stop_runtime(): Stops managed llama-server during application shutdown.

LlamaConfig:
- Holds server_bin, model_path, host, port, timeouts, temperature, max_tokens, and optional mmproj_path.
- Properties include base_url, health_url, chat_completions_url, model_name, is_reasoning_model, effective_max_tokens.
- from_env(base_dir, model_path, model_filename, models_dir, env_file): Loads settings from .env and resolves paths.
- validate(require_model=True): Ensures binaries and model files exist.

Configuration differences vs OpenRouter:
- Local requires GGUF path, optional mmproj, and llama-server binary; online requires API key and model identifier.
- Local uses HTTP /v1/chat/completions against a local host/port; online uses OpenRouter’s HTTPS endpoint with Authorization header.

**Section sources**
- [llama_runtime.py:22-91](file://FastAPI_services/src/llama_runtime.py#L22-L91)
- [llama_runtime.py:94-107](file://FastAPI_services/src/llama_runtime.py#L94-L107)
- [llama_config.py:44-90](file://FastAPI_services/src/llama/llama_config.py#L44-L90)
- [llama_config.py:92-142](file://FastAPI_services/src/llama/llama_config.py#L92-L142)
- [llama_config.py:144-186](file://FastAPI_services/src/llama/llama_config.py#L144-L186)

### Dependency Injection and Provider Switching
main.py contains helper functions to construct providers:
- _make_llm(): Creates OpenRouterClient using OPENROUTER_API_KEY and OPENROUTER_MODEL, plus embedding model.
- _make_chat_llm(provider, local_model_id): Selects provider and constructs either OpenRouterClient or LlamaClient. For local, it resolves GGUF and mmproj paths, validates availability, and calls llama_runtime.ensure_model() to get a LlamaClient.

Usage patterns:
- Online: Set OPENROUTER_API_KEY and OPENROUTER_MODEL; provider="online".
- Local: Provide local_model_id pointing to a registered GGUF; provider="local".

This design allows switching providers at runtime without changing ChatSession or business logic.

**Section sources**
- [main.py:187-221](file://FastAPI_services/main.py#L187-L221)
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)

### Implementing Custom LLM Clients
To add a new provider:
- Implement the ChatLLM Protocol by providing a generate(messages: list[dict[str, str]]) -> str method.
- Optionally implement stream_deltas() for streaming support.
- Raise provider-specific exceptions for network and parsing errors.
- Register the provider in main.py’s _make_chat_llm() to enable selection via provider parameter.

Example steps:
- Create a new module with a class implementing generate().
- Add exception types similar to OpenRouterClientError or LlamaClientError.
- Wire provider selection in main.py and return the new client instance.

Best practices:
- Keep payload construction consistent with OpenAI-style messages.
- Handle streaming carefully and yield incremental text deltas.
- Validate inputs early and raise descriptive errors.

**Section sources**
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [llama_client.py:106-123](file://FastAPI_services/src/llama/llama_client.py#L106-L123)
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)

### Error Handling Strategies
- OpenRouterClientError: Raised for network errors, non-OK HTTP status, and JSON parsing failures in OpenRouterClient.
- LlamaClientError: Raised for network errors, invalid JSON, unexpected response shape, and empty assistant responses in LlamaClient.
- LlamaServerError: Raised when llama-server fails to start, stop, or become healthy.
- ChatSessionError: Raised when ChatSession methods are called without an active session.
- RAGError: Raised when RAG retrieval fails or returns no usable context.

Recommendations:
- Catch provider-specific exceptions at the API layer and convert to appropriate HTTP status codes.
- Log detailed diagnostics while avoiding sensitive data exposure.
- Surface actionable messages to users (e.g., missing API key, missing GGUF file).

**Section sources**
- [exceptions.py:17-34](file://FastAPI_services/src/exceptions.py#L17-L34)
- [llama_client.py:101-123](file://FastAPI_services/src/llama/llama_client.py#L101-L123)
- [llama_config.py:161-186](file://FastAPI_services/src/llama/llama_config.py#L161-L186)
- [chat_session.py:158-161](file://FastAPI_services/src/chat_session.py#L158-L161)
- [chat_session.py:234-241](file://FastAPI_services/src/chat_session.py#L234-L241)

## Dependency Analysis
The following diagram shows dependencies among core components involved in LLM client integration.

```mermaid
graph TB
Main["main.py"]
Session["ChatSession"]
OR["OpenRouterClient"]
LL["LlamaClient"]
LR["llama_runtime.py"]
LCfg["LlamaConfig"]
Utils["llama_utils.py"]
Ex["exceptions.py"]
Main --> Session
Main --> OR
Main --> LR
LR --> LCfg
LR --> LL
Session --> OR
Session --> LL
LL --> Utils
OR --> Ex
LL --> Ex
```

**Diagram sources**
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [openrouter_client.py:65-172](file://FastAPI_services/src/openrouter_client.py#L65-L172)
- [llama_client.py:24-123](file://FastAPI_services/src/llama/llama_client.py#L24-L123)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_config.py:44-90](file://FastAPI_services/src/llama/llama_config.py#L44-L90)
- [llama_utils.py:8-36](file://FastAPI_services/src/llama/llama_utils.py#L8-L36)
- [exceptions.py:17-34](file://FastAPI_services/src/exceptions.py#L17-L34)

**Section sources**
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [openrouter_client.py:65-172](file://FastAPI_services/src/openrouter_client.py#L65-L172)
- [llama_client.py:24-123](file://FastAPI_services/src/llama/llama_client.py#L24-L123)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_config.py:44-90](file://FastAPI_services/src/llama/llama_config.py#L44-L90)
- [llama_utils.py:8-36](file://FastAPI_services/src/llama/llama_utils.py#L8-L36)
- [exceptions.py:17-34](file://FastAPI_services/src/exceptions.py#L17-L34)

## Performance Considerations
- Streaming: Prefer stream_deltas() for responsive UIs; both providers support SSE streaming.
- Timeouts: Tune timeout values per provider; local models may require longer timeouts due to inference latency.
- Batching: For embeddings, batch texts to reduce round-trips; OpenRouterClient.embed() supports multiple inputs.
- Reasoning models: Increase max_tokens for reasoning models to avoid truncated outputs; llama_utils.default_max_tokens() suggests sensible defaults.
- Process reuse: llama_runtime ensures a single llama-server process is reused across requests; switching models triggers a controlled restart.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Missing OpenRouter API key: Ensure OPENROUTER_API_KEY is set; main.py checks and raises a clear error when absent.
- Invalid model identifier: Validate model ids against OpenRouter’s catalog before saving; main.py performs a check and surfaces errors.
- Local GGUF not found: Ensure GGUF path is correct and accessible; LlamaConfig.validate() raises FileNotFoundError with helpful hints.
- llama-server incomplete: If binary size is too small or shared library missing, rebuild llama-server; validation raises LlamaServerError.
- Empty assistant response: For reasoning models, increase max_tokens; extract_assistant_text() warns when only reasoning_content is present.
- RAG retrieval failure: RAGError is raised when retrieval fails or returns no context; inspect retriever configuration and logs.

Operational tips:
- Check health endpoints (/health for FastAPI, /health for llama-server).
- Inspect logs for provider-specific errors and HTTP status codes.
- Use generate_with_meta() to inspect full JSON responses for debugging.

**Section sources**
- [main.py:173-180](file://FastAPI_services/main.py#L173-L180)
- [main.py:591-631](file://FastAPI_services/main.py#L591-L631)
- [llama_config.py:161-186](file://FastAPI_services/src/llama/llama_config.py#L161-L186)
- [llama_utils.py:19-36](file://FastAPI_services/src/llama/llama_utils.py#L19-L36)
- [chat_session.py:234-241](file://FastAPI_services/src/chat_session.py#L234-L241)

## Conclusion
The LLM client integration leverages a minimal ChatLLM Protocol to abstract provider differences, enabling seamless switching between OpenRouter and local llama-server. ChatSession centralizes conversation orchestration and payload construction, while main.py wires providers through dependency injection. Robust error handling and configuration utilities make the system resilient and extensible. Adding new providers requires implementing the Protocol and registering the provider in main.py, preserving the open/closed principle for future enhancements.

[No sources needed since this section summarizes without analyzing specific files]
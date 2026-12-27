# OpenRouter API Integration

<cite>
**Referenced Files in This Document**
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [openrouter_keys.py](file://FastAPI_services/src/openrouter_keys.py)
- [exceptions.py](file://FastAPI_services/src/exceptions.py)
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

## Introduction
This document explains the OpenRouter API integration used by the DjamAI PocketBase App V1. It focuses on the OpenRouterClient class, authentication via environment variables, request formatting for chat completions and embeddings, streaming responses using Server-Sent Events (SSE), configuration options, error handling, and performance considerations. Practical usage patterns are described with references to the relevant source files.

## Project Structure
The OpenRouter integration is implemented in the FastAPI service layer and consumed by the application’s settings and chat endpoints:
- OpenRouter client implementation and helpers live under FastAPI services.
- The main FastAPI app wires environment variables into the client and exposes settings endpoints for keys and models.
- Custom exceptions define a dedicated error type for OpenRouter failures.

```mermaid
graph TB
subgraph "FastAPI Services"
A["main.py<br/>Routes & config"] --> B["openrouter_client.py<br/>OpenRouterClient"]
A --> C["openrouter_keys.py<br/>Key management"]
B --> D["exceptions.py<br/>OpenRouterClientError"]
end
subgraph "Environment"
E[".env<br/>OPENROUTER_API_KEY,<br/>OPENROUTER_MODEL,<br/>OPENROUTER_EMBEDDING_MODEL,<br/>OPENROUTER_TITLE,<br/>OPENROUTER_REFERER"]
end
A --> E
B --> E
C --> E
```

**Diagram sources**
- [main.py:170-221](file://FastAPI_services/main.py#L170-L221)
- [openrouter_client.py:47-109](file://FastAPI_services/src/openrouter_client.py#L47-L109)
- [openrouter_keys.py:15-121](file://FastAPI_services/src/openrouter_keys.py#L15-L121)
- [exceptions.py:17-19](file://FastAPI_services/src/exceptions.py#L17-L19)

**Section sources**
- [main.py:170-221](file://FastAPI_services/main.py#L170-L221)
- [openrouter_client.py:1-109](file://FastAPI_services/src/openrouter_client.py#L1-L109)
- [openrouter_keys.py:1-121](file://FastAPI_services/src/openrouter_keys.py#L1-L121)
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)

## Core Components
- OpenRouterClient: Encapsulates all calls to OpenRouter for chat completions and embeddings. It formats requests, handles headers, parses responses, and supports both non-streaming and streaming modes.
- openrouter_headers(): Builds Authorization and tracking headers from environment variables.
- openrouter_keys.py: Manages named OpenRouter API keys, activates one key, and writes it to .env so the runtime can read OPENROUTER_API_KEY.
- Exceptions: OpenRouterClientError provides a specific exception type for OpenRouter-related failures.

Key responsibilities:
- Authentication: Bearer token via OPENROUTER_API_KEY; optional tracking headers OPENROUTER_TITLE and OPENROUTER_REFERER.
- Chat generation: generate() returns full assistant text; stream_deltas() yields incremental tokens over SSE.
- Embeddings: embed() creates vectors for multiple texts in one call.

Configuration inputs:
- OPENROUTER_API_KEY: Required for online chat and embeddings.
- OPENROUTER_MODEL: Chat model id (e.g., google/gemini-2.5-flash).
- OPENROUTER_EMBEDDING_MODEL: Embedding model id (e.g., openai/text-embedding-3-small).
- OPENROUTER_TITLE and OPENROUTER_REFERER: Optional tracking headers sent with every request.

**Section sources**
- [openrouter_client.py:47-109](file://FastAPI_services/src/openrouter_client.py#L47-L109)
- [openrouter_client.py:111-282](file://FastAPI_services/src/openrouter_client.py#L111-L282)
- [openrouter_keys.py:15-121](file://FastAPI_services/src/openrouter_keys.py#L15-L121)
- [exceptions.py:17-19](file://FastAPI_services/src/exceptions.py#L17-L19)
- [main.py:170-221](file://FastAPI_services/main.py#L170-L221)

## Architecture Overview
The FastAPI app reads environment variables and constructs an OpenRouterClient instance. Chat routes use this client either synchronously or through a streaming generator that converts OpenRouter SSE deltas into server-sent events for the browser. Settings endpoints manage API keys and validate model ids against OpenRouter before saving them to .env.

```mermaid
sequenceDiagram
participant UI as "Browser"
participant API as "FastAPI main.py"
participant ORC as "OpenRouterClient"
participant OR as "OpenRouter API"
UI->>API : POST /chat (streaming)
API->>API : _make_llm() reads env vars
API->>ORC : stream_deltas(messages, sampling)
ORC->>OR : POST /chat/completions (stream=True)
OR-->>ORC : SSE data : {...} ... data : [DONE]
ORC-->>API : yield delta strings
API-->>UI : SSE data : {"choices" : [{"delta" : {"content" : ...}}]}
API-->>UI : SSE data : [DONE]
```

**Diagram sources**
- [main.py:170-221](file://FastAPI_services/main.py#L170-L221)
- [main.py:1046-1073](file://FastAPI_services/main.py#L1046-L1073)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)

## Detailed Component Analysis

### OpenRouterClient Class
OpenRouterClient is the single point of contact with OpenRouter. It accepts OpenAI-compatible messages and returns either a complete response or a stream of deltas.

Key behaviors:
- Initialization validates api_key and stores model, temperature, max_tokens, timeout, and embedding_model.
- Headers include Authorization, Content-Type, X-OpenRouter-Title, and optionally Referer/HTTP-Referer from environment.
- generate() performs a non-streaming chat completion and extracts the assistant content.
- stream_deltas() posts with stream=True, iterates SSE lines, decodes JSON chunks, and yields incremental text.
- embed() calls the OpenAI-compatible /embeddings endpoint and returns a list of vectors.

```mermaid
classDiagram
class OpenRouterClient {
+string _ENDPOINT
+string _EMBEDDINGS_ENDPOINT
-string _api_key
+string model
+float temperature
+int max_tokens
+float _timeout
+string embedding_model
+__init__(api_key, model, temperature, max_tokens, timeout, embedding_model)
+_headers() dict
+generate(messages, **sampling) string
+stream_deltas(messages, **sampling) Iterator~string~
+embed(texts) list[]float~~
-_chat_body(messages, stream, sampling) dict
}
```

**Diagram sources**
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [openrouter_client.py:111-282](file://FastAPI_services/src/openrouter_client.py#L111-L282)

#### Authentication and Headers
Headers are built from OPENROUTER_API_KEY and optional OPENROUTER_TITLE and OPENROUTER_REFERER. The Authorization header uses a Bearer token. Tracking headers help attribute usage to the application.

- openrouter_headers(api_key) sets Authorization, Content-Type, X-OpenRouter-Title, and conditionally Referer/HTTP-Referer.

**Section sources**
- [openrouter_client.py:47-62](file://FastAPI_services/src/openrouter_client.py#L47-L62)

#### Non-Streaming Generation: generate()
- Validates input messages.
- Posts to /chat/completions with model, messages, temperature, max_tokens, and optional frequency_penalty.
- Parses choices[0].message.content and returns it.
- Raises OpenRouterClientError on network errors, non-OK status, or parse failures.

```mermaid
flowchart TD
Start(["generate() entry"]) --> Validate["Validate messages not empty"]
Validate --> Post["POST /chat/completions<br/>with headers and body"]
Post --> Status{"response.ok?"}
Status --> |No| RaiseErr["Raise OpenRouterClientError"]
Status --> |Yes| Parse["Parse JSON and extract content"]
Parse --> Success["Return assistant text"]
RaiseErr --> End(["Exit"])
Success --> End
```

**Diagram sources**
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)

**Section sources**
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)

#### Streaming Response Handling: stream_deltas()
- Validates input messages.
- Posts to /chat/completions with stream=True and Accept-Encoding set to identity.
- Iterates SSE lines starting with "data:", skips invalid JSON, and extracts delta content.
- Yields incremental text fragments until "[DONE]" is received.
- Ensures response is closed in a finally block.

```mermaid
sequenceDiagram
participant Client as "Caller"
participant ORC as "OpenRouterClient.stream_deltas()"
participant OR as "OpenRouter API"
Client->>ORC : stream_deltas(messages, sampling)
ORC->>OR : POST /chat/completions (stream=True)
loop For each SSE line
OR-->>ORC : data : {...}
ORC->>ORC : json.loads(data), extract delta.content
ORC-->>Client : yield text fragment
end
OR-->>ORC : data : [DONE]
ORC-->>Client : StopIteration
```

**Diagram sources**
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)

**Section sources**
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)

#### Embeddings Generation: embed()
- Validates input texts.
- Calls /embeddings with model=embedding_model and input=texts.
- Returns a list of embedding vectors in order.
- Raises OpenRouterClientError on network errors, non-OK status, or parse failures.

```mermaid
flowchart TD
Start(["embed() entry"]) --> Validate["Validate texts not empty"]
Validate --> Post["POST /embeddings<br/>with headers and body"]
Post --> Status{"response.ok?"}
Status --> |No| RaiseErr["Raise OpenRouterClientError"]
Status --> |Yes| Parse["Parse JSON and collect embeddings"]
Parse --> Success["Return list of vectors"]
RaiseErr --> End(["Exit"])
Success --> End
```

**Diagram sources**
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)

**Section sources**
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)

### Configuration Requirements
Environment variables:
- OPENROUTER_API_KEY: Required for online chat and embeddings.
- OPENROUTER_MODEL: Chat model identifier (default: google/gemini-2.5-flash).
- OPENROUTER_EMBEDDING_MODEL: Embedding model identifier (default: openai/text-embedding-3-small).
- OPENROUTER_TITLE: Application title for usage tracking (default: DjamAI Local Chat).
- OPENROUTER_REFERER: Referrer URL for usage tracking (default: https://localDjamAI.com).

Model selection and parameters:
- Model id must be valid and visible to the active key; validation occurs when saving models.
- Temperature controls creativity (0.0 deterministic, 1.0 more creative).
- Max tokens limits response length.
- Timeout controls HTTP request timeouts.

Settings endpoints:
- Add and activate OpenRouter keys, which write OPENROUTER_API_KEY to .env.
- Save and validate OPENROUTER_MODEL and OPENROUTER_EMBEDDING_MODEL against OpenRouter’s model list.

**Section sources**
- [openrouter_client.py:47-62](file://FastAPI_services/src/openrouter_client.py#L47-L62)
- [openrouter_client.py:74-109](file://FastAPI_services/src/openrouter_client.py#L74-L109)
- [main.py:170-221](file://FastAPI_services/main.py#L170-L221)
- [main.py:590-674](file://FastAPI_services/main.py#L590-L674)
- [openrouter_keys.py:15-121](file://FastAPI_services/src/openrouter_keys.py#L15-L121)
- [README.md:250-267](file://README.md#L250-L267)
- [README.md:411-432](file://README.md#L411-L432)

### Error Handling Strategies
- OpenRouterClientError is raised for:
  - Network/request exceptions.
  - Non-OK HTTP status codes.
  - Invalid or unparseable responses.
- The FastAPI layer converts these into appropriate HTTP responses and SSE error events during streaming.

Best practices:
- Always check response.ok before parsing.
- Wrap JSON parsing in try/except to handle malformed payloads.
- Close streaming responses in finally blocks to avoid resource leaks.

**Section sources**
- [openrouter_client.py:143-172](file://FastAPI_services/src/openrouter_client.py#L143-L172)
- [openrouter_client.py:178-221](file://FastAPI_services/src/openrouter_client.py#L178-L221)
- [openrouter_client.py:245-281](file://FastAPI_services/src/openrouter_client.py#L245-L281)
- [exceptions.py:17-19](file://FastAPI_services/src/exceptions.py#L17-L19)
- [main.py:1046-1073](file://FastAPI_services/main.py#L1046-L1073)

### Rate Limiting Considerations
- The client does not implement explicit rate limiting; it relies on OpenRouter’s quotas and backoff behavior.
- Use reasonable timeouts and batch embeddings where possible to reduce round-trips.
- Avoid excessive concurrent requests; consider implementing retries with exponential backoff at the caller level if needed.

[No sources needed since this section provides general guidance]

### Performance Optimization Tips
- Batch texts in embed() to minimize round-trips.
- Tune temperature and max_tokens to balance quality and latency.
- Keep timeout values aligned with expected response times.
- Prefer streaming for long responses to improve perceived latency.

[No sources needed since this section provides general guidance]

## Dependency Analysis
OpenRouterClient depends on:
- Environment variables for authentication and tracking.
- requests library for HTTP communication.
- Custom exception OpenRouterClientError for consistent error signaling.

The FastAPI app depends on:
- openrouter_headers() for building headers.
- openrouter_keys.py for managing and activating API keys.
- Environment variables for model selection and embedding provider.

```mermaid
graph LR
ENV[".env"] --> ORC["OpenRouterClient"]
ENV --> API["main.py"]
API --> ORC
ORC --> EXC["OpenRouterClientError"]
API --> KEYS["openrouter_keys.py"]
```

**Diagram sources**
- [openrouter_client.py:47-62](file://FastAPI_services/src/openrouter_client.py#L47-L62)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [openrouter_keys.py:15-121](file://FastAPI_services/src/openrouter_keys.py#L15-L121)
- [main.py:170-221](file://FastAPI_services/main.py#L170-L221)

**Section sources**
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [openrouter_keys.py:1-121](file://FastAPI_services/src/openrouter_keys.py#L1-L121)
- [main.py:170-221](file://FastAPI_services/main.py#L170-L221)

## Performance Considerations
- Use streaming for long responses to reduce time-to-first-token.
- Batch embedding requests to minimize network overhead.
- Set appropriate timeouts to prevent hanging connections.
- Monitor OpenRouter usage labels (title/referer) for analytics and debugging.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Missing OPENROUTER_API_KEY: Ensure a key is added and activated in Settings → OpenRouter keys, which writes OPENROUTER_API_KEY to .env.
- Invalid model id: Validate the model against OpenRouter’s model list before saving; the app checks visibility for the active key.
- Streaming errors: Check SSE parsing and ensure response.close() is called; verify that deltas contain content fields.
- Embedding errors: Confirm OPENROUTER_EMBEDDING_MODEL matches the configured value and that the key has access.

Operational tips:
- Inspect logs for OpenRouterClientError details.
- Verify headers include Authorization and tracking fields.
- Use the settings endpoints to refresh model lists and confirm availability.

**Section sources**
- [main.py:170-221](file://FastAPI_services/main.py#L170-L221)
- [main.py:590-674](file://FastAPI_services/main.py#L590-L674)
- [openrouter_client.py:143-172](file://FastAPI_services/src/openrouter_client.py#L143-L172)
- [openrouter_client.py:178-221](file://FastAPI_services/src/openrouter_client.py#L178-L221)
- [openrouter_client.py:245-281](file://FastAPI_services/src/openrouter_client.py#L245-L281)
- [README.md:250-267](file://README.md#L250-L267)
- [README.md:411-432](file://README.md#L411-L432)

## Conclusion
The OpenRouter integration in DjamAI provides a clean, configurable interface for chat completions and embeddings. OpenRouterClient centralizes authentication, request formatting, and response handling, while the FastAPI layer manages environment configuration and exposes settings for keys and models. Proper error handling, streaming support, and thoughtful configuration enable reliable, performant AI interactions within the app.

[No sources needed since this section summarizes without analyzing specific files]
# Online Models (OpenRouter)

<cite>
**Referenced Files in This Document**
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [openrouter_keys.py](file://FastAPI_services/src/openrouter_keys.py)
- [exceptions.py](file://FastAPI_services/src/exceptions.py)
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
This document explains how online models are integrated through the OpenRouter API in this project. It focuses on the OpenRouterClient class, covering initialization parameters, authentication headers using OPENROUTER_REFERER and OPENROUTER_TITLE environment variables, request/response handling, non-streaming generation via generate(), real-time streaming via stream_deltas() using Server-Sent Events, and vector generation via embed(). It also provides configuration examples for different models such as google/gemini-2.5-flash, error handling strategies for network failures and rate limits, and troubleshooting guidance for invalid API keys and timeout errors.

## Project Structure
The OpenRouter integration is implemented in a dedicated client module and used by the FastAPI service layer. The key files are:
- openrouter_client.py: Implements OpenRouterClient with chat completion, streaming, and embeddings methods.
- openrouter_keys.py: Manages named OpenRouter API keys and synchronizes the active key into .env.
- exceptions.py: Defines OpenRouterClientError and other domain-specific exceptions.
- main.py: Wires the OpenRouterClient into the application, including model selection and provider routing.

```mermaid
graph TB
subgraph "FastAPI Service"
Main["main.py"]
end
subgraph "OpenRouter Integration"
Client["openrouter_client.py<br/>OpenRouterClient"]
Keys["openrouter_keys.py<br/>Key management"]
Exceptions["exceptions.py<br/>OpenRouterClientError"]
end
subgraph "External"
OR_API["OpenRouter API<br/>/chat/completions<br/>/embeddings"]
end
Main --> Client
Main --> Keys
Client --> OR_API
Client --> Exceptions
```

**Diagram sources**
- [main.py:187-195](file://FastAPI_services/main.py#L187-L195)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [exceptions.py:17-19](file://FastAPI_services/src/exceptions.py#L17-L19)

**Section sources**
- [main.py:187-195](file://FastAPI_services/main.py#L187-L195)
- [openrouter_client.py:1-109](file://FastAPI_services/src/openrouter_client.py#L1-L109)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)

## Core Components
- OpenRouterClient: A reusable HTTP client that encapsulates all interactions with OpenRouter’s chat completions and embeddings endpoints.
- Authentication headers: Built from an API key plus optional OPENROUTER_REFERER and OPENROUTER_TITLE environment variables for usage tracking.
- Methods:
  - generate(): Non-streaming chat completion returning assistant text.
  - stream_deltas(): Streaming chat completion yielding incremental text deltas via SSE.
  - embed(): Vector generation using OpenAI-compatible embeddings endpoint.

Key responsibilities:
- Construct request bodies with model, messages, temperature, max_tokens, and optional frequency_penalty.
- Handle HTTP errors, timeouts, and response parsing robustly.
- Provide consistent error signaling via OpenRouterClientError.

**Section sources**
- [openrouter_client.py:47-123](file://FastAPI_services/src/openrouter_client.py#L47-L123)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)
- [exceptions.py:17-19](file://FastAPI_services/src/exceptions.py#L17-L19)

## Architecture Overview
The application composes OpenRouterClient at runtime based on environment configuration and user-selected providers. When the provider is “online,” the service instantiates OpenRouterClient with the configured model and embedding model. Errors raised by the client propagate to the API layer and are translated into HTTP responses.

```mermaid
sequenceDiagram
participant App as "FastAPI App"
participant Factory as "_make_llm()"
participant Client as "OpenRouterClient"
participant OR as "OpenRouter API"
App->>Factory : Request online provider
Factory->>Client : Initialize(api_key, model, temperature, max_tokens, embedding_model)
App->>Client : generate(messages) or stream_deltas(messages) or embed(texts)
Client->>OR : POST /chat/completions or /embeddings
OR-->>Client : JSON response or SSE stream
Client-->>App : Text result or iterator of deltas or vectors
```

**Diagram sources**
- [main.py:187-195](file://FastAPI_services/main.py#L187-L195)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)

## Detailed Component Analysis

### OpenRouterClient Class
Responsibilities:
- Initialization with api_key, model, temperature, max_tokens, timeout, and embedding_model.
- Building authentication headers including Authorization, Content-Type, X-OpenRouter-Title, Referer, and HTTP-Referer.
- Sending requests to OpenRouter endpoints and parsing responses.
- Raising OpenRouterClientError on failures.

Initialization parameters:
- api_key: Required; must be non-empty.
- model: Chat model identifier (e.g., "google/gemini-2.5-flash").
- temperature: Sampling temperature.
- max_tokens: Maximum tokens in response.
- timeout: HTTP timeout in seconds.
- embedding_model: Embedding model identifier (e.g., "openai/text-embedding-3-small").

Authentication headers:
- Authorization: Bearer token using api_key.
- Content-Type: application/json.
- X-OpenRouter-Title: From OPENROUTER_TITLE env var (default provided).
- Referer and HTTP-Referer: From OPENROUTER_REFERER env var (default provided).

Request body construction:
- Includes model, messages, temperature, max_tokens, optional stream flag, and optional frequency_penalty.

Error handling:
- Network exceptions wrapped into OpenRouterClientError.
- Non-OK HTTP statuses raise OpenRouterClientError with status and body details.
- Response parsing errors raise OpenRouterClientError.

```mermaid
classDiagram
class OpenRouterClient {
+string _api_key
+string model
+float temperature
+int max_tokens
+float _timeout
+string embedding_model
+generate(messages, **sampling) str
+stream_deltas(messages, **sampling) Iterator~str~
+embed(texts) list[list[float]]
-_headers() dict[str,str]
-_chat_body(messages, stream, sampling) dict[str,Any]
}
class OpenRouterClientError {
}
OpenRouterClient ..> OpenRouterClientError : "raises"
```

**Diagram sources**
- [openrouter_client.py:65-123](file://FastAPI_services/src/openrouter_client.py#L65-L123)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)
- [exceptions.py:17-19](file://FastAPI_services/src/exceptions.py#L17-L19)

**Section sources**
- [openrouter_client.py:47-123](file://FastAPI_services/src/openrouter_client.py#L47-L123)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)
- [exceptions.py:17-19](file://FastAPI_services/src/exceptions.py#L17-L19)

### generate() Method (Non-Streaming)
Purpose:
- Send a formatted conversation to OpenRouter and return the assistant’s reply text.

Behavior:
- Validates that messages is non-empty.
- Builds request body with model, messages, temperature, max_tokens, and optional frequency_penalty.
- Sends POST to /chat/completions with authentication headers and timeout.
- Handles network exceptions and non-OK responses by raising OpenRouterClientError.
- Parses choices[0].message.content and returns it.

Use cases:
- Simple chat replies without streaming.
- Batch processing where latency is acceptable.

Error handling:
- Empty messages list raises OpenRouterClientError.
- Network failures raise OpenRouterClientError.
- Non-OK HTTP status raises OpenRouterClientError with status and body.
- Parsing failures raise OpenRouterClientError.

```mermaid
flowchart TD
Start(["generate() entry"]) --> Validate["Validate messages non-empty"]
Validate --> BuildBody["Build request body<br/>model, messages, temperature, max_tokens,<br/>optional frequency_penalty"]
BuildBody --> Post["POST /chat/completions<br/>with auth headers and timeout"]
Post --> NetOK{"Network OK?"}
NetOK --> |No| RaiseNet["Raise OpenRouterClientError<br/>network failure"]
NetOK --> |Yes| StatusOK{"HTTP status OK?"}
StatusOK --> |No| RaiseStatus["Raise OpenRouterClientError<br/>status + body"]
StatusOK --> |Yes| Parse["Parse JSON<br/>choices[0].message.content"]
Parse --> ParseOK{"Parsing OK?"}
ParseOK --> |No| RaiseParse["Raise OpenRouterClientError<br/>parse failure"]
ParseOK --> |Yes| ReturnText["Return assistant text"]
```

**Diagram sources**
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)

**Section sources**
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)

### stream_deltas() Method (Real-Time Token Delivery)
Purpose:
- Stream assistant text deltas from OpenRouter using Server-Sent Events (SSE).

Behavior:
- Validates that messages is non-empty.
- Sends POST to /chat/completions with stream=True and Accept-Encoding: identity.
- Iterates over SSE lines starting with "data:".
- Stops on "[DONE]" sentinel.
- Extracts delta content from each chunk and yields incremental text.
- Ensures response is closed in finally block.

Use cases:
- Real-time UI updates showing partial responses.
- Long-form generation where immediate feedback is desired.

Error handling:
- Empty messages list raises OpenRouterClientError.
- Network failures raise OpenRouterClientError.
- Non-OK HTTP status raises OpenRouterClientError and closes response.
- Malformed JSON chunks are skipped gracefully.

```mermaid
sequenceDiagram
participant Caller as "Caller"
participant Client as "OpenRouterClient"
participant OR as "OpenRouter API"
Caller->>Client : stream_deltas(messages)
Client->>OR : POST /chat/completions (stream=true)
loop SSE lines
OR-->>Client : data : {...chunk...}
Client->>Client : parse JSON, extract delta.content
Client-->>Caller : yield text delta
end
OR-->>Client : data : [DONE]
Client-->>Caller : stop iteration
```

**Diagram sources**
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)

**Section sources**
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)

### embed() Method (Vector Generation)
Purpose:
- Create embedding vectors for one or more texts using OpenRouter’s OpenAI-compatible /embeddings endpoint.

Behavior:
- Validates that texts is non-empty.
- Sends POST to /embeddings with model=embedding_model and input=texts.
- Handles network exceptions and non-OK responses by raising OpenRouterClientError.
- Parses response.data[].embedding and returns a list of vectors.

Use cases:
- Semantic search, similarity computation, and retrieval-augmented generation.

Error handling:
- Empty texts list raises OpenRouterClientError.
- Network failures raise OpenRouterClientError.
- Non-OK HTTP status raises OpenRouterClientError with status and body.
- Parsing failures raise OpenRouterClientError.

```mermaid
flowchart TD
Start(["embed() entry"]) --> Validate["Validate texts non-empty"]
Validate --> BuildReq["Build request<br/>model=embedding_model, input=texts"]
BuildReq --> Post["POST /embeddings<br/>with auth headers and timeout"]
Post --> NetOK{"Network OK?"}
NetOK --> |No| RaiseNet["Raise OpenRouterClientError<br/>network failure"]
NetOK --> |Yes| StatusOK{"HTTP status OK?"}
StatusOK --> |No| RaiseStatus["Raise OpenRouterClientError<br/>status + body"]
StatusOK --> |Yes| Parse["Parse JSON<br/>data[].embedding"]
Parse --> ParseOK{"Parsing OK?"}
ParseOK --> |No| RaiseParse["Raise OpenRouterClientError<br/>parse failure"]
ParseOK --> |Yes| ReturnVecs["Return list of vectors"]
```

**Diagram sources**
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)

**Section sources**
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)

### Key Management and Environment Variables
- OPENROUTER_API_KEY: Managed by openrouter_keys.py and synchronized into .env.
- OPENROUTER_REFERER: Sent as Referer and HTTP-Referer headers for usage tracking.
- OPENROUTER_TITLE: Sent as X-OpenRouter-Title header for app identification.
- OPENROUTER_MODEL: Used by main.py to select the chat model.
- OPENROUTER_EMBEDDING_MODEL: Used by main.py to select the embedding model.

Integration points:
- main.py constructs OpenRouterClient with values from environment variables and passes it to the chat pipeline.
- openrouter_keys.py maintains multiple named keys and ensures only one is active at a time.

**Section sources**
- [openrouter_client.py:47-62](file://FastAPI_services/src/openrouter_client.py#L47-L62)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [main.py:183-195](file://FastAPI_services/main.py#L183-L195)

## Dependency Analysis
- OpenRouterClient depends on:
  - requests for HTTP operations.
  - OpenRouterClientError for domain-specific error signaling.
  - Environment variables for headers and defaults.
- main.py depends on:
  - OpenRouterClient for online provider.
  - Environment variables for model and embedding model selection.
  - Exception types for translating errors into HTTP responses.

```mermaid
graph LR
Main["main.py"] --> Client["openrouter_client.py"]
Client --> Requests["requests library"]
Client --> Exceptions["exceptions.py"]
Main --> EnvVars["Environment Variables<br/>OPENROUTER_*"]
```

**Diagram sources**
- [main.py:187-195](file://FastAPI_services/main.py#L187-L195)
- [openrouter_client.py:15-27](file://FastAPI_services/src/openrouter_client.py#L15-L27)
- [exceptions.py:17-19](file://FastAPI_services/src/exceptions.py#L17-L19)

**Section sources**
- [main.py:187-195](file://FastAPI_services/main.py#L187-L195)
- [openrouter_client.py:15-27](file://FastAPI_services/src/openrouter_client.py#L15-L27)
- [exceptions.py:17-19](file://FastAPI_services/src/exceptions.py#L17-L19)

## Performance Considerations
- Use stream_deltas() for interactive scenarios to reduce perceived latency.
- Batch inputs for embed() to minimize round-trips; callers should chunk large lists before calling embed().
- Tune temperature and max_tokens per use case to balance quality and cost.
- Set appropriate timeout values to avoid long waits on slow networks.
- Prefer smaller models for faster responses when high accuracy is not critical.

## Troubleshooting Guide
Common issues and resolutions:
- Invalid API key:
  - Symptom: OpenRouterClientError with 401/403 status.
  - Resolution: Verify OPENROUTER_API_KEY is set correctly and active via openrouter_keys.py. Ensure no extra whitespace or quotes.
- Timeout errors:
  - Symptom: OpenRouterClientError indicating network timeout.
  - Resolution: Increase timeout parameter when initializing OpenRouterClient or reduce payload size. Check network connectivity.
- Rate limits:
  - Symptom: OpenRouterClientError with 429 status.
  - Resolution: Implement backoff and retry logic at the caller level. Reduce request frequency or switch to a lower-cost model.
- Parsing errors:
  - Symptom: OpenRouterClientError during response parsing.
  - Resolution: Inspect raw response body logged by the client. Confirm model compatibility and message format.

Operational tips:
- Use OPENROUTER_REFERER and OPENROUTER_TITLE to identify your app in OpenRouter dashboards.
- Monitor logs for OpenRouterClientError occurrences and correlate with HTTP status codes.
- For streaming, ensure clients handle SSE properly and close connections when done.

**Section sources**
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)

## Conclusion
The OpenRouterClient provides a clean, reusable interface to OpenRouter’s chat and embeddings APIs. It centralizes authentication, request construction, streaming, and error handling. By configuring environment variables and selecting appropriate models, you can integrate online models seamlessly into your application with robust error handling and performance-friendly options like streaming and batched embeddings.

## Appendices

### Configuration Examples
- Default chat model:
  - model="google/gemini-2.5-flash"
- Embedding model:
  - embedding_model="openai/text-embedding-3-small"
- Environment variables:
  - OPENROUTER_API_KEY: Your OpenRouter API key.
  - OPENROUTER_REFERER: Application referer URL for usage tracking.
  - OPENROUTER_TITLE: Application title for usage tracking.
  - OPENROUTER_MODEL: Chat model override.
  - OPENROUTER_EMBEDDING_MODEL: Embedding model override.

Usage patterns:
- Non-streaming chat: Call generate() with a list of messages.
- Streaming chat: Iterate over stream_deltas() to receive incremental text.
- Embeddings: Call embed() with a list of strings to obtain vectors.

**Section sources**
- [openrouter_client.py:74-109](file://FastAPI_services/src/openrouter_client.py#L74-L109)
- [main.py:183-195](file://FastAPI_services/main.py#L183-L195)
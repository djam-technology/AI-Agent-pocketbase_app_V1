# ChatLLM Protocol Interface

<cite>
**Referenced Files in This Document**
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
- [exceptions.py](file://FastAPI_services/src/exceptions.py)
- [llama_exceptions.py](file://FastAPI_services/src/llama/exceptions.py)
- [llama_utils.py](file://FastAPI_services/src/llama/llama_utils.py)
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
This document explains the ChatLLM protocol interface that enables custom chat model provider implementations. It covers the abstract interface methods, required configuration parameters, error handling patterns, and response format requirements. It also provides step-by-step guidance for implementing new providers using OpenRouterClient and LlamaClient as reference implementations, and details how providers integrate with the ChatSession class and are instantiated and managed by the FastAPI service.

## Project Structure
The relevant components live under FastAPI_services:
- src/chat_session.py defines the ChatLLM protocol and the ChatSession orchestrator.
- src/openrouter_client.py implements a cloud provider client.
- src/llama/llama_client.py implements a local server client.
- src/exceptions.py and src/llama/exceptions.py define exception types used across the system.
- src/llama/llama_utils.py contains helpers for reasoning models and text extraction.
- main.py wires everything together via dependency injection and exposes HTTP endpoints.

```mermaid
graph TB
subgraph "FastAPI Service"
A["main.py<br/>HTTP endpoints & provider factory"]
end
subgraph "Chat Orchestration"
B["src/chat_session.py<br/>ChatLLM Protocol + ChatSession"]
end
subgraph "Providers"
C["src/openrouter_client.py<br/>OpenRouterClient"]
D["src/llama/llama_client.py<br/>LlamaClient"]
end
subgraph "Utilities"
E["src/llama/llama_utils.py<br/>reasoning helpers"]
F["src/exceptions.py<br/>App exceptions"]
G["src/llama/exceptions.py<br/>Local LLM exceptions"]
end
A --> B
B --> C
B --> D
D --> E
A --> F
A --> G
```

**Diagram sources**
- [main.py:1-200](file://FastAPI_services/main.py#L1-L200)
- [chat_session.py:1-197](file://FastAPI_services/src/chat_session.py#L1-L197)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)
- [llama_exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

**Section sources**
- [main.py:1-200](file://FastAPI_services/main.py#L1-L200)
- [chat_session.py:1-197](file://FastAPI_services/src/chat_session.py#L1-L197)

## Core Components
- ChatLLM Protocol: A minimal typing.Protocol defining generate(messages) -> str. Optional stream_deltas() is supported by concrete clients to enable streaming.
- ChatSession: Orchestrates conversation lifecycle, persistence, RAG grounding, and calls into any ChatLLM implementation.
- OpenRouterClient: Implements ChatLLM.generate() and stream_deltas(), plus embed().
- LlamaClient: Implements ChatLLM.generate() and stream_deltas(), plus chat_completion() and generate_with_meta().

Key responsibilities:
- Providers must implement generate(messages) -> str.
- For streaming, providers should implement stream_deltas(messages) -> Iterator[str].
- ChatSession builds the message payload (system prompt + history), persists user/assistant messages, and optionally injects RAG context.

**Section sources**
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [chat_session.py:44-76](file://FastAPI_services/src/chat_session.py#L44-L76)
- [openrouter_client.py:65-172](file://FastAPI_services/src/openrouter_client.py#L65-L172)
- [llama_client.py:24-123](file://FastAPI_services/src/llama/llama_client.py#L24-L123)

## Architecture Overview
The FastAPI service instantiates a provider through a factory function and passes it to ChatSession. The session then calls generate() or stream_deltas() depending on availability.

```mermaid
sequenceDiagram
participant Client as "HTTP Client"
participant API as "FastAPI main.py"
participant Factory as "_make_chat_llm()"
participant Session as "ChatSession"
participant Provider as "OpenRouterClient / LlamaClient"
Client->>API : POST /v1/chat/completions
API->>Factory : _make_chat_llm(provider, local_model_id)
Factory-->>API : ChatLLM instance
API->>Session : new ChatSession(pb, llm, system_prompt, rag?, top_k)
API->>Session : continue_session(user_id, session_id)
API->>Session : begin_turn(user_input)
alt Provider has stream_deltas
API->>Provider : stream_deltas(payload, sampling)
Provider-->>API : Iterator[str] deltas
API-->>Client : SSE events with delta content
else Fallback to generate
API->>Provider : generate(payload, sampling)
Provider-->>API : str reply
API-->>Client : final delta event
end
API->>Session : finish_turn(reply)
```

**Diagram sources**
- [main.py:985-1083](file://FastAPI_services/main.py#L985-L1083)
- [main.py:1086-1153](file://FastAPI_services/main.py#L1086-L1153)
- [chat_session.py:131-197](file://FastAPI_services/src/chat_session.py#L131-L197)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)
- [llama_client.py:134-176](file://FastAPI_services/src/llama/llama_client.py#L134-L176)

## Detailed Component Analysis

### ChatLLM Protocol and ChatSession
- ChatLLM Protocol:
  - Required method: generate(messages: list[dict[str, str]]) -> str
  - Optional method: stream_deltas(messages: list[dict[str, str]], **sampling) -> Iterator[str]
- ChatSession:
  - Manages session lifecycle: start_new_session(), continue_session()
  - Conversation flow: chat(), begin_turn(), finish_turn()
  - Builds system content with optional RAG grounding
  - Persists messages and maintains in-memory history

```mermaid
classDiagram
class ChatLLM {
<<Protocol>>
+generate(messages) str
+stream_deltas(messages, **sampling) Iterator~str~
}
class ChatSession {
-pb : PocketBaseClient
-llm : ChatLLM
-system_prompt : str
-rag : RAG?
-rag_top_k : int
-user_id : str?
-session_id : str?
-session_name : str?
-_history : HistoryEntry[]
+start_new_session(user_id, session_name) str
+continue_session(user_id, session_id) HistoryEntry[]
+chat(user_input) str
+begin_turn(user_input) dict[]
+finish_turn(answer) void
+get_history() HistoryEntry[]
+clear_history() int
}
class OpenRouterClient {
+generate(messages, **sampling) str
+stream_deltas(messages, **sampling) Iterator~str~
+embed(texts) list[]float~~
}
class LlamaClient {
+generate(messages, **sampling) str
+stream_deltas(messages, **sampling) Iterator~str~
+chat_completion(messages, **kwargs) dict
+generate_with_meta(messages) tuple
}
ChatSession --> ChatLLM : "uses"
OpenRouterClient ..|> ChatLLM
LlamaClient ..|> ChatLLM
```

**Diagram sources**
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [chat_session.py:44-76](file://FastAPI_services/src/chat_session.py#L44-L76)
- [chat_session.py:131-197](file://FastAPI_services/src/chat_session.py#L131-L197)
- [openrouter_client.py:65-172](file://FastAPI_services/src/openrouter_client.py#L65-L172)
- [llama_client.py:24-123](file://FastAPI_services/src/llama/llama_client.py#L24-L123)

**Section sources**
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [chat_session.py:44-76](file://FastAPI_services/src/chat_session.py#L44-L76)
- [chat_session.py:131-197](file://FastAPI_services/src/chat_session.py#L131-L197)

### OpenRouterClient Reference Implementation
- Constructor parameters:
  - api_key: required
  - model: default "google/gemini-2.5-flash"
  - temperature: default 0.2
  - max_tokens: default 4096
  - timeout: default 60.0
  - embedding_model: default "openai/text-embedding-3-small"
- Methods:
  - generate(messages, **sampling) -> str
  - stream_deltas(messages, **sampling) -> Iterator[str]
  - embed(texts) -> list[list[float]]
- Error handling:
  - Raises OpenRouterClientError on network errors, non-OK status, or parse failures
- Response format:
  - Expects OpenAI-style JSON: choices[0].message.content
  - Streaming expects SSE lines starting with "data:", ending at "[DONE]"

```mermaid
flowchart TD
Start([Call generate]) --> Validate["Validate messages not empty"]
Validate --> BuildBody["Build chat body<br/>model, messages, temperature, max_tokens"]
BuildBody --> Post["POST /chat/completions"]
Post --> OK{"Response ok?"}
OK -- No --> RaiseErr["Raise OpenRouterClientError"]
OK -- Yes --> Parse["Parse JSON<br/>choices[0].message.content"]
Parse --> Return(["Return assistant text"])
```

**Diagram sources**
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)

**Section sources**
- [openrouter_client.py:65-172](file://FastAPI_services/src/openrouter_client.py#L65-L172)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)
- [openrouter_client.py:223-282](file://FastAPI_services/src/openrouter_client.py#L223-L282)
- [exceptions.py:17-19](file://FastAPI_services/src/exceptions.py#L17-L19)

### LlamaClient Reference Implementation
- Constructor parameters:
  - base_url: default "http://127.0.0.1:8080"
  - temperature: default 0.2
  - max_tokens: default 256
  - timeout: default 300.0
- Methods:
  - chat_completion(messages, **kwargs) -> dict
  - generate(messages, **sampling) -> str
  - generate_with_meta(messages) -> tuple[str, dict, Optional[str]]
  - stream_deltas(messages, **sampling) -> Iterator[str]
- Helpers:
  - from_config(config) builds client from LlamaConfig
  - llama_utils.extract_assistant_text handles reasoning models
- Error handling:
  - Raises LlamaClientError on request or parse failures
  - Raises LlamaServerError for server lifecycle issues (separate module)
- Response format:
  - Expects OpenAI-style JSON: choices[0].message.content or reasoning_content fallback

```mermaid
flowchart TD
Start([Call generate]) --> Payload["_payload()<br/>messages, temperature, max_tokens, stream=False"]
Payload --> Post["POST /v1/chat/completions"]
Post --> Status{"raise_for_status()"}
Status -- Fail --> RaiseLC["Raise LlamaClientError"]
Status -- Ok --> Extract["Extract choices[0].message"]
Extract --> Reasoning{"content empty?"}
Reasoning -- Yes --> UseReasoning["Use reasoning_content if present"]
Reasoning -- No --> ReturnText["Return content"]
UseReasoning --> ReturnText
ReturnText --> End([Return assistant text])
```

**Diagram sources**
- [llama_client.py:77-123](file://FastAPI_services/src/llama/llama_client.py#L77-L123)
- [llama_utils.py:19-36](file://FastAPI_services/src/llama/llama_utils.py#L19-L36)

**Section sources**
- [llama_client.py:24-123](file://FastAPI_services/src/llama/llama_client.py#L24-L123)
- [llama_client.py:134-176](file://FastAPI_services/src/llama/llama_client.py#L134-L176)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [llama_exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

### Integration Points with ChatSession
- ChatSession.chat():
  - Persists user message
  - Builds system content (with optional RAG context)
  - Calls llm.generate(payload)
  - Persists assistant reply and updates memory
- ChatSession.begin_turn():
  - Persists user message and returns payload for streaming
  - Allows caller to replace last user content with multimodal parts before streaming
- ChatSession.finish_turn():
  - Persists assistant reply after streaming completion

```mermaid
sequenceDiagram
participant Caller as "Caller"
participant Session as "ChatSession"
participant PB as "PocketBaseClient"
participant LLM as "ChatLLM"
Caller->>Session : begin_turn(user_input)
Session->>PB : save_message("user", ...)
Session->>Session : build system content (+RAG?)
Session-->>Caller : payload
alt Provider supports stream_deltas
Caller->>LLM : stream_deltas(payload, sampling)
loop each delta
LLM-->>Caller : delta text
end
Caller->>Session : finish_turn(full_reply)
Session->>PB : save_message("assistant", ...)
else Fallback to generate
Caller->>LLM : generate(payload, sampling)
LLM-->>Caller : full reply
Caller->>Session : finish_turn(reply)
Session->>PB : save_message("assistant", ...)
end
```

**Diagram sources**
- [chat_session.py:131-197](file://FastAPI_services/src/chat_session.py#L131-L197)
- [chat_session.py:199-216](file://FastAPI_services/src/chat_session.py#L199-L216)

**Section sources**
- [chat_session.py:131-197](file://FastAPI_services/src/chat_session.py#L131-L197)
- [chat_session.py:199-216](file://FastAPI_services/src/chat_session.py#L199-L216)

### Provider Instantiation and Management in main.py
- Factory function _make_chat_llm(provider, local_model_id):
  - Returns OpenRouterClient when provider == "online"
  - Returns LlamaClient when provider == "local"
  - Validates settings and raises HTTPException for invalid configurations
- Endpoint wiring:
  - POST /v1/chat/completions uses begin_turn() and checks for stream_deltas()
  - Falls back to generate() if stream_deltas() is not available
  - Uses finish_turn() to persist assistant replies
- Error mapping:
  - Catches ChatSessionError, OpenRouterClientError, LlamaClientError, LlamaServerError, PocketBaseClientError, RAGError, FileNotFoundError, OSError, ValueError
  - Converts to HTTP 502 Bad Gateway with detail string

```mermaid
flowchart TD
A["POST /v1/chat/completions"] --> B["_make_chat_llm(provider, local_model_id)"]
B --> C{"provider == 'online'?"}
C -- Yes --> D["OpenRouterClient(...)"]
C -- No --> E{"provider == 'local'?"}
E -- Yes --> F["LlamaClient.from_config(...)"]
E -- No --> G["HTTP 400 Bad Request"]
D --> H["ChatSession(pb, llm, system_prompt, rag?, top_k)"]
F --> H
H --> I["continue_session(user_id, session_id)"]
I --> J["begin_turn(user_input)"]
J --> K{"hasattr(stream_deltas)?"}
K -- Yes --> L["stream_deltas(payload, sampling)"]
K -- No --> M["generate(payload, sampling)"]
L --> N["finish_turn(reply)"]
M --> N
N --> O["StreamingResponse / ChatResponse"]
```

**Diagram sources**
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [main.py:985-1083](file://FastAPI_services/main.py#L985-L1083)
- [main.py:1086-1153](file://FastAPI_services/main.py#L1086-L1153)

**Section sources**
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [main.py:985-1083](file://FastAPI_services/main.py#L985-L1083)
- [main.py:1086-1153](file://FastAPI_services/main.py#L1086-L1153)

## Dependency Analysis
- ChatSession depends on:
  - PocketBaseClient for persistence
  - Any ChatLLM implementation (OpenRouterClient or LlamaClient)
  - Optional RAG retriever for knowledge-grounded responses
- OpenRouterClient depends on:
  - requests library for HTTP
  - OpenRouter headers and environment variables
- LlamaClient depends on:
  - requests library for HTTP
  - llama_utils for reasoning model handling
- main.py depends on:
  - Both provider classes
  - Exception types for error mapping
  - Environment and prompts configuration

```mermaid
graph LR
Main["main.py"] --> CS["ChatSession"]
CS --> ORC["OpenRouterClient"]
CS --> LC["LlamaClient"]
ORC --> EXO["OpenRouterClientError"]
LC --> EXL["LlamaClientError"]
Main --> EXA["App Exceptions"]
LC --> UTIL["llama_utils"]
```

**Diagram sources**
- [main.py:1-200](file://FastAPI_services/main.py#L1-L200)
- [chat_session.py:1-197](file://FastAPI_services/src/chat_session.py#L1-L197)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)
- [llama_exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

**Section sources**
- [main.py:1-200](file://FastAPI_services/main.py#L1-L200)
- [chat_session.py:1-197](file://FastAPI_services/src/chat_session.py#L1-L197)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [llama_utils.py:1-36](file://FastAPI_services/src/llama/llama_utils.py#L1-L36)
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)
- [llama_exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)

## Performance Considerations
- Streaming vs non-streaming:
  - Prefer stream_deltas() for low-latency UX; fall back to generate() when unavailable.
- Timeouts:
  - Tune timeout per provider (OpenRouterClient defaults to 60s; LlamaClient defaults to 300s).
- Token limits:
  - Respect max_tokens; for reasoning models, ensure sufficient tokens to capture both reasoning and final answer.
- Payload size:
  - Keep history concise; consider truncation strategies for long conversations.
- Network resilience:
  - Wrap HTTP calls with retries and circuit breakers at the service layer if needed.

## Troubleshooting Guide
Common errors and handling:
- No active session:
  - ChatSessionError raised when calling chat()/begin_turn()/finish_turn() without a started/resumed session.
- Provider-specific errors:
  - OpenRouterClientError: network failures, non-OK HTTP status, or JSON parse errors.
  - LlamaClientError: request failures or invalid JSON from llama-server.
  - LlamaServerError: server lifecycle issues (start/stop/health).
- RAG retrieval failures:
  - RAGError raised when retrieval fails or returns no usable context.
- Mapping to HTTP:
  - main.py catches these exceptions and returns HTTP 502 with detailed messages.

Best practices:
- Always validate inputs (non-empty messages/texts).
- Log errors with context (status codes, payloads where safe).
- Provide clear error messages to callers.
- Ensure streaming responses close connections in finally blocks.

**Section sources**
- [chat_session.py:158-161](file://FastAPI_services/src/chat_session.py#L158-L161)
- [chat_session.py:183-186](file://FastAPI_services/src/chat_session.py#L183-L186)
- [chat_session.py:201-204](file://FastAPI_services/src/chat_session.py#L201-L204)
- [openrouter_client.py:140-172](file://FastAPI_services/src/openrouter_client.py#L140-L172)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)
- [llama_client.py:106-123](file://FastAPI_services/src/llama/llama_client.py#L106-L123)
- [llama_client.py:134-176](file://FastAPI_services/src/llama/llama_client.py#L134-L176)
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)
- [llama_exceptions.py:1-10](file://FastAPI_services/src/llama/exceptions.py#L1-L10)
- [main.py:1128-1153](file://FastAPI_services/main.py#L1128-L1153)

## Conclusion
The ChatLLM protocol provides a clean abstraction over different chat model providers. Implementations only need to support generate(messages) -> str, with an optional stream_deltas() for streaming. ChatSession manages conversation state, persistence, and RAG integration, while main.py wires providers into HTTP endpoints and maps errors appropriately. Following the patterns shown by OpenRouterClient and LlamaClient ensures compatibility with the core system and robust error handling.
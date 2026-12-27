# Chat System

<cite>
**Referenced Files in This Document**
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [deps.py](file://FastAPI_services/deps.py)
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
This document explains the chat system component that orchestrates multi-turn conversations, persists history to PocketBase, optionally grounds replies with RAG context, and streams responses from either OpenRouter or a local llama-server. The central class is `ChatSession`, which uses dependency injection for storage and LLM clients so the same conversation logic works with multiple backends.

The FastAPI service exposes both a simple synchronous chat endpoint and an OpenAI-compatible streaming endpoint. Both endpoints authenticate requests through PocketBase tokens, construct a `ChatSession`, continue an existing session, build the message payload, call the injected LLM client, and persist assistant replies.

## Project Structure
The chat system lives under `FastAPI_services/src`. The most relevant files are:

- `src/chat_session.py`: Conversation orchestration, session lifecycle, history management, and RAG integration.
- `src/pocketbase_client.py`: Storage abstraction over PocketBase collections for users, chat history, documents, and embeddings.
- `src/openrouter_client.py`: Cloud LLM client implementing the shared `generate` protocol plus streaming deltas.
- `src/llama/llama_client.py`: Local llama-server client implementing the same `generate` protocol plus streaming deltas.
- `src/rag.py`: Retrieval-augmented generation helper that loads embeddings from PocketBase and returns ranked context.
- `FastAPI_services/deps.py`: FastAPI dependency that validates the PocketBase JWT and returns an authenticated `AuthContext`.
- `FastAPI_services/main.py`: HTTP routes that wire authentication, model selection, RAG scoping, `ChatSession`, and SSE streaming.

```mermaid
graph TB
Client["Web Client"] --> API["FastAPI main.py"]
API --> Deps["deps.py get_auth_context"]
Deps --> PB["PocketBaseClient"]
API --> Session["ChatSession"]
Session --> PB
Session --> LLM["OpenRouterClient or LlamaClient"]
Session --> RAG["RAG"]
RAG --> PB
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [deps.py:39-60](file://FastAPI_services/deps.py#L39-L60)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)

**Section sources**
- [main.py:1-1284](file://FastAPI_services/main.py#L1-L1284)
- [chat_session.py:1-293](file://FastAPI_services/src/chat_session.py#L1-L293)
- [pocketbase_client.py:1-800](file://FastAPI_services/src/pocketbase_client.py#L1-L800)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [rag.py:1-230](file://FastAPI_services/src/rag.py#L1-L230)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)

## Core Components
- `ChatLLM` protocol: A minimal interface requiring `generate(messages) -> str`. Both `OpenRouterClient` and `LlamaClient` implement it, allowing `ChatSession` to remain provider-agnostic.
- `ChatSession`: Manages user id, session id, optional session name, in-memory history, system prompt, optional RAG retriever, and methods for starting/resuming sessions, sending messages, beginning turns, finishing turns, inspecting history, and clearing history.
- `PocketBaseClient`: Provides authentication, session id generation, saving/loading chat history, listing sessions, getting session names, clearing history, and knowledge-base persistence helpers.
- `OpenRouterClient`: Implements `generate`, `stream_deltas`, and `embed` against OpenRouter’s chat-completions and embeddings endpoints.
- `LlamaClient`: Implements `generate`, `stream_deltas`, and full JSON completion against a running llama-server.
- `RAG`: Loads candidate embedding chunks from PocketBase, embeds queries using an online or local embedding client, ranks by cosine similarity, and returns top-k context strings.
- FastAPI dependencies and routes: `get_auth_context` extracts and validates the PocketBase JWT; `/v1/chat/completions` streams responses; `/chat` returns a single reply; `/retrieve` returns RAG hits.

**Section sources**
- [chat_session.py:37-293](file://FastAPI_services/src/chat_session.py#L37-L293)
- [pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [deps.py:15-60](file://FastAPI_services/deps.py#L15-L60)
- [main.py:950-1284](file://FastAPI_services/main.py#L950-L1284)

## Architecture Overview
The chat system follows a layered design:

- Presentation layer: FastAPI routes handle request validation, authentication, model selection, and response formatting.
- Orchestration layer: `ChatSession` coordinates persistence, history, system prompt construction, RAG context injection, and LLM calls.
- Provider layer: `OpenRouterClient` and `LlamaClient` implement the same `ChatLLM` protocol.
- Storage layer: `PocketBaseClient` abstracts all PocketBase operations.
- Retrieval layer: `RAG` loads embeddings, computes similarity, and returns context for grounding.

```mermaid
sequenceDiagram
participant UI as "Web UI"
participant API as "FastAPI /v1/chat/completions"
participant Auth as "get_auth_context"
participant PB as "PocketBaseClient"
participant CS as "ChatSession"
participant LLM as "OpenRouterClient or LlamaClient"
participant RAG as "RAG"
UI->>API : POST CompletionRequest
API->>Auth : Extract Bearer token
Auth->>PB : authenticate_with_token(token)
PB-->>Auth : user record
API->>CS : Construct with pb, llm, system_prompt, rag
API->>CS : continue_session(user_id, session_id)
CS->>PB : load_chat_history(user_id, session_id)
PB-->>CS : prior messages
API->>CS : begin_turn(stored_text)
CS->>PB : save_message(user, session, "user", text)
CS->>RAG : retrieve_context(query, k)
RAG->>PB : load_embeddings(company, topic, user)
PB-->>RAG : chunks
RAG-->>CS : context string
CS-->>API : payload with system + history
API->>LLM : generate(payload) or stream_deltas(payload)
LLM-->>API : reply or deltas
API->>CS : finish_turn(reply)
CS->>PB : save_message(user, session, "assistant", text)
API-->>UI : SSE events
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [deps.py:39-60](file://FastAPI_services/deps.py#L39-L60)
- [chat_session.py:131-216](file://FastAPI_services/src/chat_session.py#L131-L216)
- [rag.py:215-230](file://FastAPI_services/src/rag.py#L215-L230)
- [pocketbase_client.py:289-327](file://FastAPI_services/src/pocketbase_client.py#L289-L327)
- [openrouter_client.py:125-221](file://FastAPI_services/src/openrouter_client.py#L125-L221)
- [llama_client.py:106-176](file://FastAPI_services/src/llama/llama_client.py#L106-L176)

## Detailed Component Analysis

### ChatSession Class
`ChatSession` is the core orchestrator. It holds:
- `pb`: `PocketBaseClient` instance.
- `llm`: Any object implementing `ChatLLM.generate`.
- `system_prompt`: Base instruction sent with every turn.
- `rag`: Optional `RAG` retriever used to inject knowledge-base context into the current turn’s system message without altering stored history.
- `rag_top_k`: Number of chunks retrieved per turn.
- `user_id`, `session_id`, `session_name`, `_history`.

Key behaviors:
- `start_new_session(user_id, session_name)` creates a new session id and resets in-memory history.
- `continue_session(user_id, session_id)` reloads persisted history and session name.
- `chat(user_input)` persists the user message, builds the payload, calls `llm.generate`, then calls `finish_turn`.
- `begin_turn(user_input)` persists the user message, builds the payload, and returns it for callers who want to stream or modify content before calling the LLM.
- `finish_turn(answer)` persists the assistant reply and appends it to in-memory history.
- `_build_system_content(user_input)` returns base system prompt or augments it with RAG context. If retrieval fails or returns no usable context, it raises `RAGError`.
- Inspection helpers: `get_history`, `print_history`, `clear_history`.

```mermaid
classDiagram
class ChatLLM {
<<protocol>>
+generate(messages) str
}
class ChatSession {
-pb PocketBaseClient
-llm ChatLLM
-system_prompt str
-rag RAG
-rag_top_k int
-user_id str
-session_id str
-session_name str
-_history list
+start_new_session(user_id, session_name) str
+continue_session(user_id, session_id) list
+chat(user_input) str
+begin_turn(user_input) list
+finish_turn(answer) void
-_build_system_content(user_input) str
+get_history() list
+print_history() void
+clear_history() int
}
class PocketBaseClient {
+create_session_id() str
+save_message(user_id, session_id, role, message, session_name) dict
+load_chat_history(user_id, session_id) list
+get_session_name(user_id, session_id) str
+clear_history(session_id) int
}
class RAG {
+retrieve_context(query, k) str
+search(query, top_k) list
}
class OpenRouterClient {
+generate(messages) str
+stream_deltas(messages) Iterator
+embed(texts) list
}
class LlamaClient {
+generate(messages) str
+stream_deltas(messages) Iterator
}
ChatSession --> PocketBaseClient : "uses"
ChatSession --> ChatLLM : "depends on"
ChatSession --> RAG : "optional"
OpenRouterClient ..|> ChatLLM : "implements"
LlamaClient ..|> ChatLLM : "implements"
```

**Diagram sources**
- [chat_session.py:37-293](file://FastAPI_services/src/chat_session.py#L37-L293)
- [pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [llama_client.py:24-176](file://FastAPI_services/src/llama/llama_client.py#L24-L176)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)

**Section sources**
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)

### Session Lifecycle Management
- Start a new session:
  - Call `start_new_session(user_id, session_name)`.
  - Returns a new session id and clears in-memory history.
  - The session name is attached to subsequent messages but only becomes meaningful once messages exist.
- Resume an existing session:
  - Call `continue_session(user_id, session_id)`.
  - Loads prior messages from PocketBase and sets the session name if present.
  - Returns the reloaded history list.

Invalid session usage:
- Calling `chat`, `begin_turn`, `finish_turn`, or `clear_history` without first starting or continuing a session raises `ChatSessionError`.

Example patterns:
- Synchronous chat: create session, call `chat(message)`, receive assistant reply.
- Streaming chat: call `begin_turn(message)`, iterate deltas from `stream_deltas`, then call `finish_turn(full_reply)`.

**Section sources**
- [chat_session.py:85-126](file://FastAPI_services/src/chat_session.py#L85-L126)
- [chat_session.py:131-216](file://FastAPI_services/src/chat_session.py#L131-L216)

### Conversation Flow with begin_turn and finish_turn
The recommended flow for streaming is:
1. Validate input and select provider.
2. Construct `ChatSession` with `PocketBaseClient`, chosen LLM client, system prompt, and optional `RAG`.
3. Call `continue_session(user_id, session_id)`.
4. Call `begin_turn(stored_text)` to persist the user message and obtain the payload.
5. If OCR images were attached, augment the last user content with OCR text and image instructions.
6. Call `stream_deltas(payload)` if available; otherwise call `generate(payload)`.
7. Join deltas into a full reply and call `finish_turn(reply)`.
8. The route yields SSE events for each delta and a final `[DONE]` event.

```mermaid
flowchart TD
Start(["Start streaming chat"]) --> Validate["Validate session_id and user message"]
Validate --> SelectProvider{"provider == 'local'?"}
SelectProvider --> |Yes| MakeLocal["Ensure local model via llama_runtime"]
SelectProvider --> |No| MakeOnline["Create OpenRouterClient"]
MakeLocal --> BuildSession["Build ChatSession with pb, llm, system_prompt, rag"]
MakeOnline --> BuildSession
BuildSession --> Continue["continue_session(user_id, session_id)"]
Continue --> Begin["begin_turn(stored_text)"]
Begin --> HasOCR{"Images attached?"}
HasOCR --> |Yes| Augment["Augment last user content with OCR text and image prompt"]
HasOCR --> |No| StreamCheck["Check if LLM supports stream_deltas"]
Augment --> StreamCheck
StreamCheck --> Supports{"supports stream_deltas?"}
Supports --> |Yes| Iterate["Iterate deltas and yield SSE events"]
Supports --> |No| Generate["Call generate(payload) and yield one SSE event"]
Iterate --> Finish["finish_turn(full_reply)"]
Generate --> Finish
Finish --> Done(["Yield [DONE]"])
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [chat_session.py:177-216](file://FastAPI_services/src/chat_session.py#L177-L216)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)
- [llama_client.py:134-176](file://FastAPI_services/src/llama/llama_client.py#L134-L176)

**Section sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [chat_session.py:177-216](file://FastAPI_services/src/chat_session.py#L177-L216)

### Message Persistence Through PocketBaseClient Integration
`PocketBaseClient` is the single place that talks to PocketBase. For chat history:
- `save_message(user_id, session_id, role, message, session_name)` writes a row to the `chathistory` collection.
- `load_chat_history(user_id, session_id)` reads rows sorted by creation time and returns a list of `{role, message}` dicts.
- `get_session_name(user_id, session_id)` returns the latest stored session name or `None`.
- `list_sessions(user_id)` de-duplicates sessions by `session_id` and returns display names.
- `clear_history(session_id)` deletes all messages for a session while keeping the session id usable.

Errors from PocketBase are wrapped in `PocketBaseClientError` or `AuthenticationError`, depending on the operation.

**Section sources**
- [pocketbase_client.py:227-448](file://FastAPI_services/src/pocketbase_client.py#L227-L448)

### Real-Time Streaming Capabilities
Both LLM clients expose `stream_deltas(messages) -> Iterator[str]`:
- `OpenRouterClient.stream_deltas` posts with `stream=True`, iterates SSE lines, parses JSON deltas, deduplicates overlapping content, and yields incremental text.
- `LlamaClient.stream_deltas` posts with `stream=True`, iterates SSE lines, parses JSON deltas, and yields incremental text.

The FastAPI route detects whether the selected LLM client has `stream_deltas`. If yes, it iterates asynchronously and yields SSE events per delta. If not, it falls back to `generate` and yields the complete reply as a single delta event. On client abort or error, partial assistant text is saved to preserve progress.

**Section sources**
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)
- [llama_client.py:134-176](file://FastAPI_services/src/llama/llama_client.py#L134-L176)
- [main.py:1038-1083](file://FastAPI_services/main.py#L1038-L1083)

### ChatLLM Protocol Interface
`ChatLLM` is a typing `Protocol` requiring `generate(messages) -> str`. This allows `ChatSession` to work with any provider that implements the method. `OpenRouterClient` and `LlamaClient` both implement it, enabling seamless switching between cloud and local models.

**Section sources**
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [llama_client.py:106-123](file://FastAPI_services/src/llama/llama_client.py#L106-L123)

### System Prompt Handling
The system prompt is loaded from `prompts.json` via `_system_prompt()` in `main.py`. If missing, it falls back to a default helpful-assistant prompt. `ChatSession` stores the prompt and includes it as the first system message in every payload. When RAG is enabled, `_build_system_content` appends knowledge-base context and instructions to ground answers strictly in the provided context.

**Section sources**
- [main.py:301-322](file://FastAPI_services/main.py#L301-L322)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)

### RAG Context Injection
When `rag=True`, the route constructs a `RAG` instance scoped by company and topic, with an embedding client factory that selects local or online embedding providers based on metadata. `ChatSession._build_system_content` calls `rag.retrieve_context(user_input, k=rag_top_k)`. If retrieval fails or returns empty context, it raises `RAGError` rather than silently falling back to ungrounded chat.

`RAG.search` lazily loads embeddings, validates that all chunks use the same embedding provider/model, embeds the query, computes cosine similarity, sorts results, and returns top-k hits. `retrieve_context` joins the top-k texts into a single context string.

**Section sources**
- [main.py:990-1014](file://FastAPI_services/main.py#L990-L1014)
- [rag.py:71-230](file://FastAPI_services/src/rag.py#L71-L230)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)

### History Management
`ChatSession` maintains an in-memory `_history` list of `{role, message}` dicts. Every user and assistant message is appended after persistence. `get_history` returns a copy of this list. `clear_history` delegates to `PocketBaseClient.clear_history` and resets `_history`.

**Section sources**
- [chat_session.py:256-292](file://FastAPI_services/src/chat_session.py#L256-L292)
- [pocketbase_client.py:431-448](file://FastAPI_services/src/pocketbase_client.py#L431-L448)

### Dependency Injection Pattern
Storage and LLM clients are injected into `ChatSession` through its constructor. The FastAPI layer decides which LLM backend to use:
- `_make_chat_llm(provider, local_model_id)` returns `OpenRouterClient` for `"online"` or a `LlamaClient` wrapper from `llama_runtime.ensure_model` for `"local"`.
- `_make_embedding_client(provider, model)` returns `LocalEmbeddingClient` for `"local"` or `OpenRouterClient` for `"online"`.
- `get_auth_context` validates the PocketBase JWT and returns an `AuthContext` containing `pb`, `user_id`, and `user`.

This keeps `ChatSession` free of provider-specific code and makes future extensions straightforward.

**Section sources**
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [deps.py:39-60](file://FastAPI_services/deps.py#L39-L60)
- [chat_session.py:47-75](file://FastAPI_services/src/chat_session.py#L47-L75)

### Concrete Examples

#### Session Creation and Synchronous Exchange
- Create a session:
  - Use `start_new_session(user_id, session_name)` to obtain a session id.
  - Persist the session id in the client.
- Send a message:
  - Call `chat(message)`.
  - The method persists the user message, builds the payload, calls `llm.generate`, persists the assistant reply, and returns the reply.

Reference paths:
- [chat_session.py:85-104](file://FastAPI_services/src/chat_session.py#L85-L104)
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)

#### Streaming Exchange with begin_turn and finish_turn
- Start streaming:
  - Call `continue_session(user_id, session_id)`.
  - Call `begin_turn(stored_text)` to persist the user message and get the payload.
  - If images are attached, augment the last user content with OCR text and image prompt.
  - If the LLM supports `stream_deltas`, iterate deltas and append them.
  - Call `finish_turn("".join(parts))` to persist the full assistant reply.

Reference paths:
- [main.py:1015-1058](file://FastAPI_services/main.py#L1015-L1058)
- [chat_session.py:177-216](file://FastAPI_services/src/chat_session.py#L177-L216)

#### Error Handling for Invalid Sessions
- Calling `chat`, `begin_turn`, `finish_turn`, or `clear_history` without a started/resumed session raises `ChatSessionError`.
- The FastAPI route catches known exceptions and returns HTTP 502 with details.

Reference paths:
- [chat_session.py:158-161](file://FastAPI_services/src/chat_session.py#L158-L161)
- [chat_session.py:183-186](file://FastAPI_services/src/chat_session.py#L183-L186)
- [chat_session.py:201-204](file://FastAPI_services/src/chat_session.py#L201-L204)
- [main.py:1128-1151](file://FastAPI_services/main.py#L1128-L1151)

### Integration With OpenRouter and Local Llama-Server Clients
- OpenRouter:
  - `OpenRouterClient.generate` posts to OpenRouter’s chat-completions endpoint and returns assistant text.
  - `OpenRouterClient.stream_deltas` yields incremental text from SSE.
  - `OpenRouterClient.embed` creates vectors for RAG.
- Local llama-server:
  - `LlamaClient.generate` posts to `/v1/chat/completions` and returns assistant text.
  - `LlamaClient.stream_deltas` yields incremental text from SSE.
  - `LlamaClient.chat_completion` returns the full JSON body when needed.

Reference paths:
- [openrouter_client.py:125-282](file://FastAPI_services/src/openrouter_client.py#L125-L282)
- [llama_client.py:77-176](file://FastAPI_services/src/llama/llama_client.py#L77-L176)

## Dependency Analysis
The chat system depends on:
- FastAPI routes for request handling and SSE streaming.
- `deps.get_auth_context` for PocketBase JWT validation.
- `PocketBaseClient` for authentication, session management, and history persistence.
- `ChatSession` for conversation orchestration.
- `OpenRouterClient` or `LlamaClient` for LLM generation and streaming.
- `RAG` for knowledge-base retrieval when enabled.

```mermaid
graph LR
Main["main.py routes"] --> Deps["deps.py"]
Main --> Session["ChatSession"]
Session --> PB["PocketBaseClient"]
Session --> LLM["OpenRouterClient or LlamaClient"]
Session --> RAG["RAG"]
RAG --> PB
```

**Diagram sources**
- [main.py:950-1284](file://FastAPI_services/main.py#L950-L1284)
- [deps.py:39-60](file://FastAPI_services/deps.py#L39-L60)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)

**Section sources**
- [main.py:950-1284](file://FastAPI_services/main.py#L950-L1284)
- [deps.py:39-60](file://FastAPI_services/deps.py#L39-L60)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)

## Performance Considerations
- Streaming reduces perceived latency by yielding deltas as they arrive.
- RAG loads embeddings into memory per request when `auto_load=True`; scope by company/topic/user to keep candidate sets small.
- Embedding similarity is computed in Python because PocketBase lacks native vector search; pre-filtering mitigates cost.
- LLM timeouts differ: OpenRouter defaults to 60 seconds; llama-server defaults to 300 seconds. Tune these values based on model size and network conditions.
- Clearing history does not delete the session id, allowing reuse without reloading large histories unnecessarily.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- No active session:
  - Ensure `start_new_session` or `continue_session` is called before `chat`, `begin_turn`, `finish_turn`, or `clear_history`.
  - Reference: [chat_session.py:158-161](file://FastAPI_services/src/chat_session.py#L158-L161), [chat_session.py:183-186](file://FastAPI_services/src/chat_session.py#L183-L186), [chat_session.py:201-204](file://FastAPI_services/src/chat_session.py#L201-L204).
- Missing or invalid PocketBase token:
  - The Authorization header must be `Bearer <token>`. Invalid tokens raise `AuthenticationError`.
  - Reference: [deps.py:24-36](file://FastAPI_services/deps.py#L24-L36), [deps.py:43-60](file://FastAPI_services/deps.py#L43-L60).
- RAG retrieval failures:
  - If retrieval throws an exception or returns empty context, `ChatSession._build_system_content` raises `RAGError`.
  - Ensure embeddings exist for the requested company/topic and that the embedding provider/model matches across chunks.
  - Reference: [chat_session.py:234-241](file://FastAPI_services/src/chat_session.py#L234-L241), [rag.py:155-182](file://FastAPI_services/src/rag.py#L155-L182).
- Empty assistant response:
  - `LlamaClient.generate` raises `LlamaClientError` when the response contains no usable text.
  - Reference: [llama_client.py:118-123](file://FastAPI_services/src/llama/llama_client.py#L118-L123).
- Network or API errors:
  - `OpenRouterClient` wraps HTTP and parsing errors in `OpenRouterClientError`.
  - Reference: [openrouter_client.py:143-172](file://FastAPI_services/src/openrouter_client.py#L143-L172), [openrouter_client.py:178-221](file://FastAPI_services/src/openrouter_client.py#L178-L221).
- FastAPI error mapping:
  - Known exceptions are logged and returned as HTTP 502 with details.
  - Reference: [main.py:1128-1151](file://FastAPI_services/main.py#L1128-L1151).

**Section sources**
- [chat_session.py:158-241](file://FastAPI_services/src/chat_session.py#L158-L241)
- [deps.py:24-60](file://FastAPI_services/deps.py#L24-L60)
- [rag.py:155-182](file://FastAPI_services/src/rag.py#L155-L182)
- [llama_client.py:118-123](file://FastAPI_services/src/llama/llama_client.py#L118-L123)
- [openrouter_client.py:143-221](file://FastAPI_services/src/openrouter_client.py#L143-L221)
- [main.py:1128-1151](file://FastAPI_services/main.py#L1128-L1151)

## Conclusion
The chat system cleanly separates concerns:
- `ChatSession` manages conversation state, persistence, and RAG integration.
- `PocketBaseClient` isolates storage logic.
- `OpenRouterClient` and `LlamaClient` share a common `ChatLLM` protocol.
- FastAPI routes handle authentication, model selection, and streaming.

This design enables easy extension to additional LLM providers, alternative storage backends, and richer front-end integrations while preserving consistent session behavior and reliable error handling.

[No sources needed since this section summarizes without analyzing specific files]
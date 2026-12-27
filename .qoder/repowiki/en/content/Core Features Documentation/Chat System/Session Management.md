# Session Management

<cite>
**Referenced Files in This Document**
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [main.py](file://FastAPI_services/main.py)
- [deps.py](file://FastAPI_services/deps.py)
- [exceptions.py](file://FastAPI_services/src/exceptions.py)
- [api.js](file://pb_public/js/api.js)
- [chat.js](file://pb_public/js/chat.js)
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
This document explains the chat session management functionality used by the AI assistant service. It focuses on the ChatSession class lifecycle, including creating new conversations and resuming existing ones, how user_id and session_id are tracked, how session_name is handled, and how sessions relate to users in PocketBase. It also covers error handling for invalid or missing sessions, persistence and retrieval patterns, dependency injection for storage abstraction, and integration with the broader FastAPI chat system.

## Project Structure
The session management logic lives primarily in the FastAPI services layer:
- ChatSession orchestrates conversation state, LLM calls, and persistence through a storage client.
- PocketBaseClient provides the only direct access to PocketBase collections for users and chathistory.
- FastAPI routes construct ChatSession instances using dependency injection and expose chat endpoints.
- The browser-side JavaScript mirrors session listing, history loading, and deletion operations against PocketBase.

```mermaid
graph TB
Browser["Browser UI<br/>chat.js / api.js"] --> FastAPI["FastAPI Service<br/>main.py"]
FastAPI --> ChatSession["ChatSession<br/>src/chat_session.py"]
ChatSession --> Storage["PocketBaseClient<br/>src/pocketbase_client.py"]
Storage --> PB["PocketBase Server<br/>users + chathistory"]
ChatSession --> LLM["LLM Client<br/>OpenRouter or Local Llama"]
```

**Diagram sources**
- [main.py:35-60](file://FastAPI_services/main.py#L35-L60)
- [chat_session.py:44-80](file://FastAPI_services/src/chat_session.py#L44-L80)
- [pocketbase_client.py:43-61](file://FastAPI_services/src/pocketbase_client.py#L43-L61)
- [api.js:137-212](file://pb_public/js/api.js#L137-L212)
- [chat.js:540-740](file://pb_public/js/chat.js#L540-L740)

**Section sources**
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)
- [chat_session.py:1-80](file://FastAPI_services/src/chat_session.py#L1-L80)
- [pocketbase_client.py:1-61](file://FastAPI_services/src/pocketbase_client.py#L1-L61)
- [api.js:137-212](file://pb_public/js/api.js#L137-L212)
- [chat.js:540-740](file://pb_public/js/chat.js#L540-L740)

## Core Components
- ChatSession: Manages a single multi-turn conversation, tracks user_id, session_id, session_name, and an in-memory history mirror. Provides start_new_session() and continue_session() for lifecycle control, plus chat(), begin_turn(), finish_turn(), get_history(), print_history(), and clear_history().
- PocketBaseClient: Thin wrapper around the PocketBase SDK that authenticates users and persists chat messages under the chathistory collection. Exposes create_session_id(), save_message(), load_chat_history(), list_sessions(), get_session_name(), delete_session(), and clear_history().
- FastAPI main module: Builds ChatSession instances per request, wires dependencies (storage, LLM, optional RAG), and exposes chat endpoints.
- Browser API and chat scripts: Mirror session listing, history loading, clearing, and deletion directly against PocketBase.

Key responsibilities:
- Lifecycle: Start and resume sessions; validate active session before any turn.
- Persistence: Save and load messages; maintain session_name alongside messages.
- State: Keep user_id, session_id, session_name, and in-memory _history consistent.
- Integration: Use dependency injection to swap storage and LLM backends without changing ChatSession.

**Section sources**
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [pocketbase_client.py:43-449](file://FastAPI_services/src/pocketbase_client.py#L43-L449)
- [main.py:358-471](file://FastAPI_services/main.py#L358-L471)
- [api.js:137-212](file://pb_public/js/api.js#L137-L212)
- [chat.js:540-740](file://pb_public/js/chat.js#L540-L740)

## Architecture Overview
The session architecture separates concerns across layers:
- Presentation: Browser UI lists sessions, loads history, and sends messages.
- API: FastAPI validates authentication, constructs ChatSession, and handles streaming responses.
- Orchestration: ChatSession coordinates message persistence, LLM generation, and optional RAG context.
- Storage: PocketBaseClient writes and reads chathistory rows scoped by user_id and session_id.

```mermaid
sequenceDiagram
participant UI as "Browser UI"
participant API as "FastAPI Route"
participant CS as "ChatSession"
participant PB as "PocketBaseClient"
participant DB as "PocketBase"
participant LLM as "LLM Client"
UI->>API : POST /v1/chat {session_id, message, provider}
API->>PB : authenticate_with_token(token)
PB-->>API : AuthContext(user_id, user)
API->>CS : __init__(pb, llm, system_prompt, rag?)
API->>CS : continue_session(user_id, session_id)
CS->>PB : get_session_name(user_id, session_id)
PB-->>CS : session_name?
CS->>PB : load_chat_history(user_id, session_id)
PB->>DB : query chathistory
DB-->>PB : records
PB-->>CS : history
API->>CS : chat(message)
CS->>PB : save_message(user_id, session_id, "user", message)
PB->>DB : insert record
CS->>LLM : generate(system + history + user)
LLM-->>CS : reply
CS->>PB : save_message(user_id, session_id, "assistant", reply)
PB->>DB : insert record
CS-->>API : reply
API-->>UI : Streaming reply
```

**Diagram sources**
- [main.py:358-471](file://FastAPI_services/main.py#L358-L471)
- [deps.py:39-61](file://FastAPI_services/deps.py#L39-L61)
- [chat_session.py:131-176](file://FastAPI_services/src/chat_session.py#L131-L176)
- [pocketbase_client.py:236-327](file://FastAPI_services/src/pocketbase_client.py#L236-L327)

## Detailed Component Analysis

### ChatSession Lifecycle and State
ChatSession encapsulates a single conversation. Its constructor accepts injected dependencies:
- pocketbase_client: Storage backend for users and chat history.
- llm_client: Any object implementing generate(messages) -> str.
- system_prompt: Base prompt sent with every request.
- rag: Optional retriever that augments the current turn’s system content.
- rag_top_k: Number of knowledge chunks retrieved per turn when RAG is enabled.

State fields:
- user_id: Owner of the session.
- session_id: Unique identifier for the conversation.
- session_name: Optional display name persisted alongside messages.
- _history: In-memory list of {"role": ..., "message": ...} entries.

Lifecycle methods:
- start_new_session(user_id, session_name=None): Creates a new session id via PocketBaseClient.create_session_id(), sets user_id, session_name, and resets in-memory history. Returns the new session_id.
- continue_session(user_id, session_id): Resumes an existing session by loading session_name and full history from PocketBase. Returns the loaded history.

Turn methods:
- chat(user_input): Validates active session, persists user message, builds payload (system + history + user), calls LLM.generate(), then finishes the turn by persisting assistant reply and updating memory.
- begin_turn(user_input): Persists user input and returns the text payload for streaming callers who may replace content with multimodal parts before calling finish_turn().
- finish_turn(answer): Persists assistant reply and updates memory.

Inspection helpers:
- get_history(): Returns a copy of in-memory history.
- print_history(): Pretty-prints history to stdout.
- clear_history(): Deletes all messages for the active session and resets memory.

Error handling:
- If no active session exists, methods raise ChatSessionError instructing callers to call start_new_session() or continue_session() first.
- RAG retrieval failures raise RAGError rather than silently degrading to plain chat.

```mermaid
classDiagram
class ChatSession {
+str user_id
+str session_id
+str session_name
-HistoryEntry[] _history
+start_new_session(user_id, session_name) str
+continue_session(user_id, session_id) HistoryEntry[]
+chat(user_input) str
+begin_turn(user_input) dict[]
+finish_turn(answer) void
+get_history() HistoryEntry[]
+print_history() void
+clear_history() int
-_build_system_content(user_input) str
}
class PocketBaseClient {
+create_session_id() str
+save_message(user_id, session_id, role, message, session_name) dict
+load_chat_history(user_id, session_id) dict[]
+list_sessions(user_id) dict[]
+get_session_name(user_id, session_id) str|None
+delete_session(session_id) int
+clear_history(session_id) int
}
class ChatLLM {
<<protocol>>
+generate(messages) str
}
ChatSession --> PocketBaseClient : "uses"
ChatSession --> ChatLLM : "calls generate()"
```

**Diagram sources**
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [pocketbase_client.py:227-449](file://FastAPI_services/src/pocketbase_client.py#L227-L449)

**Section sources**
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [exceptions.py:21-23](file://FastAPI_services/src/exceptions.py#L21-L23)

### Session Creation Patterns
Common patterns for starting a new conversation:
- Create a unique session id via PocketBaseClient.create_session_id().
- Set user_id to the authenticated user.
- Optionally set session_name for display purposes; it is stored alongside each message so it can be shown later even if no messages exist yet.
- Reset in-memory history to ensure a clean slate.

Example flow:
- Call start_new_session(user_id, session_name).
- Persist the first user message; session_name is attached to the first saved message.
- Continue with chat() or begin_turn()/finish_turn() for streaming.

**Section sources**
- [chat_session.py:85-104](file://FastAPI_services/src/chat_session.py#L85-L104)
- [pocketbase_client.py:227-235](file://FastAPI_services/src/pocketbase_client.py#L227-L235)

### Resuming Existing Sessions
To resume a conversation:
- Provide user_id and session_id.
- Load session_name via get_session_name(user_id, session_id).
- Load full history via load_chat_history(user_id, session_id).
- Return the loaded history to the caller.

If the session has no prior messages, history will be empty and session_name may be None until the first message is saved.

**Section sources**
- [chat_session.py:106-126](file://FastAPI_services/src/chat_session.py#L106-L126)
- [pocketbase_client.py:378-415](file://FastAPI_services/src/pocketbase_client.py#L378-L415)
- [pocketbase_client.py:289-327](file://FastAPI_services/src/pocketbase_client.py#L289-L327)

### User and Session Relationship in PocketBase
Sessions are represented as multiple chathistory rows linked to a users record:
- Each row includes user, session_id, role, message, and optionally session_name.
- Queries filter by user and session_id to isolate a conversation.
- list_sessions() de-duplicates by session_id and shows the most recent activity first, falling back to raw session_id when session_name is absent.

```mermaid
erDiagram
USERS {
string id PK
string email UK
string fullname
string company
string role
string phone
}
CHATHISTORY {
string id PK
string user FK
string session_id
string role
string message
string session_name
datetime created
}
USERS ||--o{ CHATHISTORY : "owns many messages"
```

**Diagram sources**
- [pocketbase_client.py:236-327](file://FastAPI_services/src/pocketbase_client.py#L236-L327)
- [pocketbase_client.py:329-376](file://FastAPI_services/src/pocketbase_client.py#L329-L376)

**Section sources**
- [pocketbase_client.py:236-327](file://FastAPI_services/src/pocketbase_client.py#L236-L327)
- [pocketbase_client.py:329-376](file://FastAPI_services/src/pocketbase_client.py#L329-L376)

### Dependency Injection Pattern for Storage Abstraction
ChatSession receives its storage backend and LLM client via constructor parameters:
- pocketbase_client: A PocketBaseClient instance.
- llm_client: Any object implementing ChatLLM.generate(messages) -> str.

This design keeps ChatSession agnostic to concrete providers, enabling future extensions such as different storage backends or additional LLM clients without modifying orchestration logic.

In FastAPI:
- Dependencies extract the PocketBase JWT, authenticate via PocketBaseClient.authenticate_with_token(token), and build an AuthContext containing pb, user_id, and user.
- Routes construct ChatSession with pb, an LLM client chosen by provider, system_prompt, and optional RAG configuration.

```mermaid
flowchart TD
Start(["Request"]) --> Extract["Extract Bearer token"]
Extract --> Auth["Authenticate with PocketBaseClient"]
Auth --> BuildCtx["Build AuthContext(pb, user_id, user)"]
BuildCtx --> MakeLLM["Create LLM client based on provider"]
MakeLLM --> MakeSession["Instantiate ChatSession(pb, llm, system_prompt, rag?)"]
MakeSession --> UseSession["Call continue_session/start_new_session/chat"]
UseSession --> End(["Response"])
```

**Diagram sources**
- [deps.py:39-61](file://FastAPI_services/deps.py#L39-L61)
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [chat_session.py:47-80](file://FastAPI_services/src/chat_session.py#L47-L80)

**Section sources**
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [chat_session.py:47-80](file://FastAPI_services/src/chat_session.py#L47-L80)

### Error Handling for Invalid or Missing Sessions
- ChatSessionError: Raised when chat(), begin_turn(), finish_turn(), or clear_history() are called without an active session. Callers must invoke start_new_session() or continue_session() first.
- PocketBaseClientError: Raised for network, validation, or SDK errors during save/load/list/clear/delete operations.
- AuthenticationError: Raised when login or token-based authentication fails.
- RAGError: Raised when RAG retrieval fails or returns no usable context; prevents ungrounded replies.

Best practices:
- Always validate that user_id and session_id are set before sending messages.
- Catch ChatSessionError at route boundaries and return appropriate HTTP status codes.
- Surface underlying PocketBaseClientError details for debugging while sanitizing sensitive data.

**Section sources**
- [chat_session.py:158-161](file://FastAPI_services/src/chat_session.py#L158-L161)
- [chat_session.py:183-186](file://FastAPI_services/src/chat_session.py#L183-L186)
- [chat_session.py:201-204](file://FastAPI_services/src/chat_session.py#L201-L204)
- [chat_session.py:285-288](file://FastAPI_services/src/chat_session.py#L285-L288)
- [pocketbase_client.py:270-287](file://FastAPI_services/src/pocketbase_client.py#L270-L287)
- [pocketbase_client.py:310-327](file://FastAPI_services/src/pocketbase_client.py#L310-L327)
- [exceptions.py:9-35](file://FastAPI_services/src/exceptions.py#L9-L35)

### Persistence and Retrieval Details
- Saving messages: PocketBaseClient.save_message(user_id, session_id, role, message, session_name) inserts a chathistory row. session_name is included when provided.
- Loading history: PocketBaseClient.load_chat_history(user_id, session_id) filters by user and session_id, sorts by created, and returns role/message pairs.
- Listing sessions: PocketBaseClient.list_sessions(user_id) fetches all rows for a user, de-duplicates by session_id, and returns session_id/name pairs ordered by most recent activity.
- Getting session name: PocketBaseClient.get_session_name(user_id, session_id) returns the latest session_name for the session or None if not present.
- Clearing history: PocketBaseClient.clear_history(session_id) deletes all messages for a session while keeping the session id usable.

Browser mirroring:
- api.js implements listSessions(), loadHistory(), clearHistory(), deleteSession(), renameSession(), and deleteAllChats() against PocketBase, matching server behavior.

**Section sources**
- [pocketbase_client.py:236-327](file://FastAPI_services/src/pocketbase_client.py#L236-L327)
- [pocketbase_client.py:329-449](file://FastAPI_services/src/pocketbase_client.py#L329-L449)
- [api.js:137-212](file://pb_public/js/api.js#L137-L212)

### Integration with the Broader Chat System
FastAPI routes integrate ChatSession into the overall system:
- Authentication: deps.get_auth_context extracts and validates the PocketBase JWT, returning AuthContext with pb, user_id, and user.
- LLM selection: _make_chat_llm chooses between online OpenRouter and local Llama runtime based on provider and model settings.
- Request models: ChatRequest and CompletionRequest carry session_id, session_name, rag flags, company/topic scoping, rag_top_k, and provider/local_model_id.
- Streaming: CompletionMessage supports both text and image_url parts; begin_turn() allows replacing last user content with multimodal parts before finish_turn().

```mermaid
sequenceDiagram
participant Client as "Client"
participant FastAPI as "FastAPI"
participant Deps as "Auth Context"
participant Session as "ChatSession"
participant Storage as "PocketBaseClient"
participant LLM as "LLM"
Client->>FastAPI : POST /v1/completion {messages, stream, session_id, provider}
FastAPI->>Deps : get_auth_context(authorization)
Deps-->>FastAPI : AuthContext(pb, user_id, user)
FastAPI->>Session : __init__(pb, llm, system_prompt, rag?)
FastAPI->>Session : continue_session(user_id, session_id)
Session->>Storage : load_chat_history(user_id, session_id)
Storage-->>Session : history
loop Stream chunks
FastAPI->>Session : begin_turn(text_or_image)
Session->>Storage : save_message(user_id, session_id, "user", stored)
Session-->>FastAPI : payload
FastAPI->>LLM : generate(payload)
LLM-->>FastAPI : chunk
FastAPI-->>Client : SSE chunk
end
FastAPI->>Session : finish_turn(final_answer)
Session->>Storage : save_message(user_id, session_id, "assistant", answer)
```

**Diagram sources**
- [main.py:455-502](file://FastAPI_services/main.py#L455-L502)
- [deps.py:39-61](file://FastAPI_services/deps.py#L39-L61)
- [chat_session.py:177-216](file://FastAPI_services/src/chat_session.py#L177-L216)
- [pocketbase_client.py:236-327](file://FastAPI_services/src/pocketbase_client.py#L236-L327)

**Section sources**
- [main.py:358-471](file://FastAPI_services/main.py#L358-L471)
- [main.py:455-502](file://FastAPI_services/main.py#L455-L502)
- [deps.py:39-61](file://FastAPI_services/deps.py#L39-L61)
- [chat_session.py:177-216](file://FastAPI_services/src/chat_session.py#L177-L216)

## Dependency Analysis
- ChatSession depends on:
  - PocketBaseClient for storage operations.
  - ChatLLM protocol for generating replies.
  - Optional RAG for grounding responses.
- PocketBaseClient depends on:
  - PocketBase SDK for authentication and CRUD operations.
  - Exception types for uniform error reporting.
- FastAPI depends on:
  - deps.get_auth_context for authentication.
  - _make_chat_llm for provider-specific LLM instantiation.
  - ChatSession for conversation orchestration.

```mermaid
graph LR
FastAPI["FastAPI main.py"] --> ChatSession["ChatSession"]
ChatSession --> PocketBaseClient["PocketBaseClient"]
ChatSession --> ChatLLM["ChatLLM Protocol"]
ChatSession --> RAG["RAG (optional)"]
PocketBaseClient --> PocketBaseSDK["PocketBase SDK"]
FastAPI --> Deps["deps.get_auth_context"]
```

**Diagram sources**
- [main.py:35-60](file://FastAPI_services/main.py#L35-L60)
- [chat_session.py:21-31](file://FastAPI_services/src/chat_session.py#L21-L31)
- [pocketbase_client.py:13-28](file://FastAPI_services/src/pocketbase_client.py#L13-L28)
- [deps.py:1-12](file://FastAPI_services/deps.py#L1-L12)

**Section sources**
- [main.py:35-60](file://FastAPI_services/main.py#L35-L60)
- [chat_session.py:21-31](file://FastAPI_services/src/chat_session.py#L21-L31)
- [pocketbase_client.py:13-28](file://FastAPI_services/src/pocketbase_client.py#L13-L28)
- [deps.py:1-12](file://FastAPI_services/deps.py#L1-L12)

## Performance Considerations
- History loading: load_chat_history retrieves all rows for a user/session and sorts by created. For very long histories, consider pagination or trimming older messages to reduce payload size.
- Session listing: list_sessions fetches all rows for a user and de-duplicates client-side. Large user histories increase network and processing cost; consider indexing or server-side distinct queries if needed.
- Streaming: begin_turn()/finish_turn() support streaming to reduce latency; keep in-memory history concise to avoid large payloads.
- RAG retrieval: retrieve_context(k) can be expensive; tune rag_top_k and scope embeddings by company/topic/user to limit candidate sets.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- No active session:
  - Symptom: ChatSessionError raised when calling chat(), begin_turn(), finish_turn(), or clear_history().
  - Resolution: Ensure start_new_session() or continue_session() was called with valid user_id and session_id.
- Authentication failures:
  - Symptom: AuthenticationError from authenticate_with_token(token).
  - Resolution: Verify Authorization header contains a valid PocketBase JWT; check POCKETBASE_URL and token expiry.
- Message save/load errors:
  - Symptom: PocketBaseClientError during save_message or load_chat_history.
  - Resolution: Check PocketBase connectivity, schema constraints, and permissions; inspect logs for detailed messages.
- RAG retrieval failures:
  - Symptom: RAGError indicating retrieval failed or returned no usable context.
  - Resolution: Validate embedding availability, company/topic/user scoping, and rag_top_k; ensure embeddings were built for documents.

**Section sources**
- [chat_session.py:158-161](file://FastAPI_services/src/chat_session.py#L158-L161)
- [chat_session.py:183-186](file://FastAPI_services/src/chat_session.py#L183-L186)
- [chat_session.py:201-204](file://FastAPI_services/src/chat_session.py#L201-L204)
- [chat_session.py:285-288](file://FastAPI_services/src/chat_session.py#L285-L288)
- [pocketbase_client.py:270-287](file://FastAPI_services/src/pocketbase_client.py#L270-L287)
- [pocketbase_client.py:310-327](file://FastAPI_services/src/pocketbase_client.py#L310-L327)
- [exceptions.py:9-35](file://FastAPI_services/src/exceptions.py#L9-L35)

## Conclusion
ChatSession provides a clean, injectable interface for managing multi-turn conversations. It enforces lifecycle rules, maintains consistent state across user_id, session_id, and session_name, and integrates seamlessly with PocketBase for persistence. The dependency injection pattern enables swapping storage and LLM backends without altering orchestration logic. Proper error handling ensures robust operation, while browser-side scripts mirror session management behaviors for a cohesive user experience.

[No sources needed since this section summarizes without analyzing specific files]
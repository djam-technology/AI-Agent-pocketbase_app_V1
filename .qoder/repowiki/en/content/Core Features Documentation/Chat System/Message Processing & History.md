# Message Processing & History

<cite>
**Referenced Files in This Document**
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [exceptions.py](file://FastAPI_services/src/exceptions.py)
- [main.py](file://FastAPI_services/main.py)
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
This document explains how message processing and conversation history are implemented across the system. It focuses on:
- Streaming turn lifecycle via begin_turn() and finish_turn()
- Synchronous interaction via chat()
- Persistence through PocketBaseClient integration
- The HistoryEntry data structure and role handling (user/assistant/system)
- In-memory vs database history maintenance
- System prompt construction with optional RAG context injection
- History inspection helpers: get_history(), print_history(), clear_history()
- Example message flow patterns and error handling scenarios

## Project Structure
The relevant modules for message processing and history management live under FastAPI_services/src:
- ChatSession orchestrates turns, builds payloads, and maintains in-memory history.
- PocketBaseClient persists messages and manages sessions.
- RAG provides retrieval-based context injection into the system prompt.
- main.py wires streaming endpoints that use ChatSession.begin_turn()/finish_turn().
- Frontend JS files mirror persistence operations and render streamed responses.

```mermaid
graph TB
subgraph "Backend"
CS["ChatSession<br/>turn orchestration"]
PB["PocketBaseClient<br/>persistence"]
RAG["RAG<br/>retrieval"]
API["FastAPI main.py<br/>streaming endpoints"]
end
subgraph "Frontend"
JS_API["api.js<br/>history helpers"]
JS_CHAT["chat.js<br/>UI + streaming"]
end
API --> CS
CS --> PB
CS --> RAG
JS_CHAT --> JS_API
JS_API --> PB
```

**Diagram sources**
- [chat_session.py:1-293](file://FastAPI_services/src/chat_session.py#L1-L293)
- [pocketbase_client.py:1-913](file://FastAPI_services/src/pocketbase_client.py#L1-L913)
- [rag.py:1-230](file://FastAPI_services/src/rag.py#L1-L230)
- [main.py:985-1044](file://FastAPI_services/main.py#L985-L1044)
- [api.js:133-212](file://pb_public/js/api.js#L133-L212)
- [chat.js:700-765](file://pb_public/js/chat.js#L700-L765)

**Section sources**
- [chat_session.py:1-293](file://FastAPI_services/src/chat_session.py#L1-L293)
- [pocketbase_client.py:1-913](file://FastAPI_services/src/pocketbase_client.py#L1-L913)
- [rag.py:1-230](file://FastAPI_services/src/rag.py#L1-L230)
- [main.py:985-1044](file://FastAPI_services/main.py#L985-L1044)
- [api.js:133-212](file://pb_public/js/api.js#L133-L212)
- [chat.js:700-765](file://pb_public/js/chat.js#L700-L765)

## Core Components
- ChatSession: Manages a single persisted multi-turn conversation. It loads prior messages, appends new user input, constructs the LLM payload (system + history), calls the LLM, persists the assistant reply, and updates in-memory history.
- PocketBaseClient: Thin wrapper around PocketBase SDK for authentication and CRUD on users/chathistory collections. Provides save_message(), load_chat_history(), list_sessions(), clear_history(), etc.
- RAG: Retriever that loads embedding chunks from PocketBase, embeds the query, ranks by cosine similarity, and returns concatenated context text for grounding.
- Exceptions: Custom exception hierarchy for clearer error handling (e.g., ChatSessionError, RAGError, PocketBaseClientError).

Key responsibilities:
- Turn lifecycle: begin_turn() prepares and persists the user turn; finish_turn() persists the assistant reply.
- Payload assembly: _build_system_content() composes the system message, optionally injecting RAG context.
- History model: HistoryEntry is a simple dict with keys "role" and "message". Roles include "user", "assistant", and "system".

**Section sources**
- [chat_session.py:34-80](file://FastAPI_services/src/chat_session.py#L34-L80)
- [chat_session.py:131-215](file://FastAPI_services/src/chat_session.py#L131-L215)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [pocketbase_client.py:236-327](file://FastAPI_services/src/pocketbase_client.py#L236-L327)
- [rag.py:139-229](file://FastAPI_services/src/rag.py#L139-L229)
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)

## Architecture Overview
The architecture separates concerns cleanly:
- ChatSession depends on an injected LLM client and PocketBaseClient. It does not know provider specifics.
- PocketBaseClient encapsulates all storage interactions.
- RAG is optional and only affects the current turn’s system message, not stored history.
- FastAPI endpoints stream deltas to clients while persisting both sides of each turn.

```mermaid
classDiagram
class ChatSession {
-pb : PocketBaseClient
-llm : ChatLLM
-system_prompt : str
-rag : RAG?
-rag_top_k : int
-user_id : str?
-session_id : str?
-session_name : str?
-_history : list[HistoryEntry]
+start_new_session(user_id, session_name?) str
+continue_session(user_id, session_id) list[HistoryEntry]
+chat(user_input) str
+begin_turn(user_input) list[dict[str,str]]
+finish_turn(answer) void
+get_history() list[HistoryEntry]
+print_history() void
+clear_history() int
-_build_system_content(user_input) str
}
class PocketBaseClient {
+save_message(user_id, session_id, role, message, session_name?) dict
+load_chat_history(user_id, session_id) list[dict]
+list_sessions(user_id) list[dict]
+clear_history(session_id) int
+delete_session(session_id) int
}
class RAG {
+retrieve_context(query, k) str
+search(query, top_k) list[Hit]
}
ChatSession --> PocketBaseClient : "persists messages"
ChatSession --> RAG : "optional grounding"
```

**Diagram sources**
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [pocketbase_client.py:236-448](file://FastAPI_services/src/pocketbase_client.py#L236-L448)
- [rag.py:35-229](file://FastAPI_services/src/rag.py#L35-L229)

## Detailed Component Analysis

### HistoryEntry and Role Handling
- HistoryEntry is defined as a dictionary with two string fields: "role" and "message".
- Roles used:
  - "user": User-provided content.
  - "assistant": Model-generated replies.
  - "system": System-level instructions (not persisted in chathistory by default; constructed per turn).
- In-memory history mirrors persisted messages for fast access during a session.

Practical implications:
- When building the LLM payload, the system message is prepended, followed by the full in-memory history converted to {"role": ..., "content": ...} entries.
- Stored history excludes system prompts; only user and assistant messages are saved.

**Section sources**
- [chat_session.py:34-80](file://FastAPI_services/src/chat_session.py#L34-L80)
- [chat_session.py:163-175](file://FastAPI_services/src/chat_session.py#L163-L175)
- [pocketbase_client.py:236-287](file://FastAPI_services/src/pocketbase_client.py#L236-L287)

### Synchronous Interaction: chat()
Flow:
1. Validate active session.
2. Persist user message to PocketBase.
3. Append user entry to in-memory history.
4. Build system content (optionally with RAG context).
5. Assemble payload: system + history.
6. Call LLM.generate(payload).
7. Persist assistant reply via finish_turn().
8. Return assistant reply.

Notes:
- RAG context is injected only into this turn’s system message; it does not alter stored history.
- Errors like missing session raise ChatSessionError.

**Section sources**
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [exceptions.py:21-23](file://FastAPI_services/src/exceptions.py#L21-L23)

### Streaming Conversations: begin_turn() and finish_turn()
Purpose:
- Support streaming UIs where the server emits incremental tokens.
- Split the turn into two phases: preparation and completion.

begin_turn():
- Validates active session.
- Normalizes user input (empty becomes "[image]" placeholder).
- Persists user message to PocketBase.
- Appends user entry to in-memory history.
- Builds system content (with optional RAG context).
- Returns a payload list ready for the LLM: [{"role":"system","content":...}, ...history].

finish_turn():
- Validates active session.
- Normalizes assistant answer (empty becomes "(empty reply)").
- Persists assistant message to PocketBase.
- Appends assistant entry to in-memory history.

Integration with FastAPI streaming:
- The endpoint creates a ChatSession, resumes the session, calls begin_turn(), streams deltas from the LLM, then calls finish_turn() after completion.

```mermaid
sequenceDiagram
participant Client as "Browser"
participant API as "FastAPI /chat-stream"
participant Session as "ChatSession"
participant PB as "PocketBaseClient"
participant LLM as "LLM Provider"
Client->>API : POST /chat-stream {sessionId, message, options}
API->>Session : continue_session(userId, sessionId)
API->>Session : begin_turn(stored_text)
Session->>PB : save_message(role="user")
Session-->>API : payload (system + history)
API->>LLM : stream_deltas(payload)
loop Stream deltas
LLM-->>API : delta chunk
API-->>Client : SSE delta
end
API->>Session : finish_turn(full_reply)
Session->>PB : save_message(role="assistant")
API-->>Client : final event
```

**Diagram sources**
- [main.py:985-1044](file://FastAPI_services/main.py#L985-L1044)
- [chat_session.py:177-215](file://FastAPI_services/src/chat_session.py#L177-L215)
- [pocketbase_client.py:236-287](file://FastAPI_services/src/pocketbase_client.py#L236-L287)

**Section sources**
- [chat_session.py:177-215](file://FastAPI_services/src/chat_session.py#L177-L215)
- [main.py:985-1044](file://FastAPI_services/main.py#L985-L1044)

### System Prompt Construction and RAG Context Injection
_build_system_content():
- If no RAG retriever is provided, returns the base system_prompt unchanged.
- With RAG:
  - Calls rag.retrieve_context(user_input, k=rag_top_k).
  - On failure or empty context, raises RAGError to avoid ungrounded answers.
  - Composes a strict instruction block instructing the model to answer using only the provided knowledge base context and to respond in the user’s language.

RAG.retrieve_context():
- Lazily loads embeddings if needed.
- Embeds the query and computes cosine similarity against candidate chunks.
- Returns top-k chunk texts joined into a single string.

```mermaid
flowchart TD
Start(["_build_system_content(user_input)"]) --> CheckRAG{"RAG configured?"}
CheckRAG --> |No| ReturnBase["Return base system_prompt"]
CheckRAG --> |Yes| Retrieve["rag.retrieve_context(user_input, k)"]
Retrieve --> ErrorCheck{"Retrieval OK and non-empty?"}
ErrorCheck --> |No| RaiseErr["Raise RAGError"]
ErrorCheck --> |Yes| Compose["Compose system message with context"]
Compose --> ReturnGrounded["Return grounded system message"]
```

**Diagram sources**
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [rag.py:139-229](file://FastAPI_services/src/rag.py#L139-L229)

**Section sources**
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [rag.py:139-229](file://FastAPI_services/src/rag.py#L139-L229)

### Message Persistence via PocketBaseClient
Persistence responsibilities:
- save_message(): Writes a row to chathistory with user, session_id, role, message, and optional session_name.
- load_chat_history(): Reads all messages for a user/session sorted by creation time and maps them to {"role": ..., "message": ...}.
- list_sessions(): Lists distinct sessions for a user with display names.
- clear_history(): Deletes all messages for a session while keeping the session id usable.

In-memory vs database:
- In-memory: ChatSession._history holds the current session’s messages for fast payload assembly.
- Database: PocketBaseClient persists every user and assistant message. System prompts are not persisted.

```mermaid
erDiagram
CHATHISTORY {
string id PK
string user FK
string session_id
enum role
string message
string session_name
timestamp created
}
USERS {
string id PK
string email UK
string fullname
}
USERS ||--o{ CHATHISTORY : "owns"
```

**Diagram sources**
- [pocketbase_client.py:236-327](file://FastAPI_services/src/pocketbase_client.py#L236-L327)
- [pocketbase_client.py:329-376](file://FastAPI_services/src/pocketbase_client.py#L329-L376)
- [pocketbase_client.py:431-448](file://FastAPI_services/src/pocketbase_client.py#L431-L448)

**Section sources**
- [pocketbase_client.py:236-327](file://FastAPI_services/src/pocketbase_client.py#L236-L327)
- [pocketbase_client.py:329-376](file://FastAPI_services/src/pocketbase_client.py#L329-L376)
- [pocketbase_client.py:431-448](file://FastAPI_services/src/pocketbase_client.py#L431-L448)

### History Inspection Methods
- get_history(): Returns a shallow copy of the in-memory history list.
- print_history(): Pretty-prints the in-memory history to stdout.
- clear_history(): Clears persisted messages for the active session and resets in-memory history; returns number of deleted records.

These methods provide quick debugging and UX affordances without altering the underlying session identity.

**Section sources**
- [chat_session.py:256-292](file://FastAPI_services/src/chat_session.py#L256-L292)
- [pocketbase_client.py:431-448](file://FastAPI_services/src/pocketbase_client.py#L431-L448)

### Frontend Integration Patterns
- api.js mirrors backend persistence operations:
  - listSessions(), loadHistory(), clearHistory(), deleteSession(), renameSession(), deleteAllChats().
- chat.js drives the UI:
  - Renders loaded history.
  - Streams assistant deltas and finalizes bubbles.
  - Supports regenerating last turn by deleting the most recent assistant/user rows.

These ensure consistent behavior between direct PocketBase usage in the browser and backend-mediated flows.

**Section sources**
- [api.js:133-212](file://pb_public/js/api.js#L133-L212)
- [chat.js:700-765](file://pb_public/js/chat.js#L700-L765)

## Dependency Analysis
High-level dependencies:
- ChatSession depends on PocketBaseClient for persistence and on an LLM client implementing generate(messages).
- ChatSession optionally depends on RAG for grounding.
- FastAPI main.py composes ChatSession with providers and exposes streaming endpoints.
- Frontend JS interacts directly with PocketBase for listing/loading/clearing history and also calls the FastAPI sidecar for AI features.

```mermaid
graph LR
Main["main.py"] --> CS["ChatSession"]
CS --> PB["PocketBaseClient"]
CS --> RAG["RAG"]
FE_API["api.js"] --> PB
FE_CHAT["chat.js"] --> FE_API
FE_CHAT --> Main
```

**Diagram sources**
- [main.py:985-1044](file://FastAPI_services/main.py#L985-L1044)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [pocketbase_client.py:1-913](file://FastAPI_services/src/pocketbase_client.py#L1-L913)
- [rag.py:1-230](file://FastAPI_services/src/rag.py#L1-L230)
- [api.js:133-212](file://pb_public/js/api.js#L133-L212)
- [chat.js:700-765](file://pb_public/js/chat.js#L700-L765)

**Section sources**
- [main.py:985-1044](file://FastAPI_services/main.py#L985-L1044)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [pocketbase_client.py:1-913](file://FastAPI_services/src/pocketbase_client.py#L1-L913)
- [rag.py:1-230](file://FastAPI_services/src/rag.py#L1-L230)
- [api.js:133-212](file://pb_public/js/api.js#L133-L212)
- [chat.js:700-765](file://pb_public/js/chat.js#L700-L765)

## Performance Considerations
- In-memory history avoids repeated DB reads during a session, reducing latency when assembling payloads.
- RAG retrieval performs cosine similarity in Python over pre-filtered candidates; scoping by company/topic/user reduces candidate set size.
- Streaming reduces perceived latency by emitting deltas before the full response completes.
- Clearing history uses batch deletion; consider pagination for very large histories if necessary.

## Troubleshooting Guide
Common issues and resolutions:
- No active session:
  - Symptom: ChatSessionError raised when calling chat(), begin_turn(), finish_turn(), or clear_history().
  - Resolution: Ensure start_new_session() or continue_session() was called first.
- RAG retrieval failures:
  - Symptom: RAGError raised when retrieval fails or returns empty context.
  - Resolution: Verify embeddings exist for the specified company/topic; check embedding model consistency; confirm PocketBase API rules allow reading embeddings.
- Empty assistant reply:
  - Behavior: finish_turn() stores "(empty reply)" if the model returns nothing.
  - Resolution: Inspect LLM logs and sampling parameters; consider retry or regenerate.
- Image-only inputs:
  - Behavior: begin_turn() stores "[image]" placeholder when user_input is empty.
  - Resolution: Provide OCR text or adjust prompt strategy for multimodal flows.

**Section sources**
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)
- [chat_session.py:158-215](file://FastAPI_services/src/chat_session.py#L158-L215)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [rag.py:155-190](file://FastAPI_services/src/rag.py#L155-L190)

## Conclusion
The system implements a clean separation between orchestration (ChatSession), persistence (PocketBaseClient), and optional grounding (RAG). Streaming support is achieved by splitting turns into begin_turn() and finish_turn(), enabling incremental delivery while maintaining durable history. The HistoryEntry structure and role handling keep payloads consistent and predictable, while inspection helpers aid debugging and UX control.
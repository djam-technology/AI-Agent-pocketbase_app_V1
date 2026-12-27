# Chat Session Management

<cite>
**Referenced Files in This Document**
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [exceptions.py](file://FastAPI_services/src/exceptions.py)
- [main.py](file://FastAPI_services/main.py)
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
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
This document explains the ChatSession class and its role in conversation orchestration and state management. It covers session lifecycle (creation, continuation, cleanup), message persistence, streaming responses, integration with both online (OpenRouter) and local (llama.cpp) LLM providers through a shared ChatLLM protocol, RAG-based context injection, and image processing support for OCR-enhanced conversations.

## Project Structure
The chat system is implemented as a FastAPI sidecar that orchestrates:
- ChatSession for conversation orchestration and memory
- OpenRouterClient for online LLM calls and embeddings
- Local llama.cpp runtime via LlamaClient for on-device models
- PocketBaseClient for user authentication and chat history persistence
- RAG retriever for knowledge-base grounding
- LocalEmbeddingClient for local embedding generation

```mermaid
graph TB
Client["Web Client"] --> API["FastAPI Routes"]
API --> CS["ChatSession"]
CS --> PB["PocketBaseClient"]
CS --> LLM["ChatLLM Protocol"]
LLM --> ORC["OpenRouterClient"]
LLM --> LC["LlamaClient"]
CS --> RAG["RAG Retriever"]
RAG --> EMB["EmbeddingClient"]
EMB --> ORE["Online Embeddings (OpenRouterClient.embed)"]
EMB --> LE["LocalEmbeddingClient"]
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [llama_client.py:24-146](file://FastAPI_services/src/llama/llama_client.py#L24-L146)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)

**Section sources**
- [main.py:1-1284](file://FastAPI_services/main.py#L1-L1284)
- [chat_session.py:1-293](file://FastAPI_services/src/chat_session.py#L1-L293)

## Core Components
- ChatSession: Orchestrates conversation lifecycle, persists messages, builds payloads, integrates RAG, and exposes inspection helpers.
- ChatLLM Protocol: Minimal interface for LLM backends to implement generate(messages) -> str.
- OpenRouterClient: Online LLM client with non-streaming generate and streaming stream_deltas; also provides embeddings.
- LlamaClient: Local llama.cpp HTTP client implementing the same generate interface and streaming deltas.
- PocketBaseClient: Persistence layer for users, chathistory, documents, and embeddings.
- RAG: Retrieval component that loads chunks, embeds queries, ranks by cosine similarity, and returns context strings.
- LocalEmbeddingClient: Local sentence-transformer embedding provider used by RAG.

**Section sources**
- [chat_session.py:37-293](file://FastAPI_services/src/chat_session.py#L37-L293)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [llama_client.py:24-146](file://FastAPI_services/src/llama/llama_client.py#L24-L146)
- [pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)

## Architecture Overview
ChatSession sits at the center of the chat flow. It coordinates:
- Loading or creating sessions
- Persisting user and assistant messages
- Building system + history payloads
- Invoking an LLM backend via ChatLLM.generate or streaming deltas
- Optionally injecting RAG context into the current turn’s system message
- Cleaning up partial results if the client aborts mid-stream

```mermaid
sequenceDiagram
participant UI as "Web UI"
participant API as "FastAPI /v1/chat/completions"
participant CS as "ChatSession"
participant PB as "PocketBaseClient"
participant LLM as "ChatLLM (OpenRouter/Llama)"
participant R as "RAG"
UI->>API : POST messages + session_id
API->>CS : continue_session(user_id, session_id)
API->>CS : begin_turn(user_text_or_ocr)
CS->>PB : save_message(role="user")
CS->>R : retrieve_context(user_input) (optional)
CS-->>API : payload(system+history)
API->>LLM : generate(payload) or stream_deltas(payload)
LLM-->>API : reply text or deltas
API->>CS : finish_turn(reply)
CS->>PB : save_message(role="assistant")
API-->>UI : SSE deltas then [DONE]
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [chat_session.py:131-216](file://FastAPI_services/src/chat_session.py#L131-L216)
- [rag.py:215-230](file://FastAPI_services/src/rag.py#L215-L230)
- [openrouter_client.py:174-222](file://FastAPI_services/src/openrouter_client.py#L174-L222)
- [llama_client.py:134-146](file://FastAPI_services/src/llama/llama_client.py#L134-L146)

## Detailed Component Analysis

### ChatSession Class
Responsibilities:
- Session lifecycle: start_new_session, continue_session
- Conversation: chat, begin_turn, finish_turn
- System content building with optional RAG grounding
- History inspection and clearing

Key behaviors:
- Maintains in-memory _history list for fast access while persisting all turns to PocketBase.
- Ensures a valid active session before any operation; raises ChatSessionError otherwise.
- When RAG is provided, retrieves context per turn and injects it into the system message without altering stored history.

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
-_history : HistoryEntry[]
+start_new_session(user_id, session_name) str
+continue_session(user_id, session_id) HistoryEntry[]
+chat(user_input) str
+begin_turn(user_input) dict[]
+finish_turn(answer) void
-_build_system_content(user_input) str
+get_history() HistoryEntry[]
+print_history() void
+clear_history() int
}
class ChatLLM {
<<protocol>>
+generate(messages) str
}
class RAG {
+retrieve_context(query, k) str
}
class PocketBaseClient {
+save_message(...)
+load_chat_history(...)
+clear_history(session_id)
}
ChatSession --> ChatLLM : "uses"
ChatSession --> RAG : "optional"
ChatSession --> PocketBaseClient : "persists"
```

**Diagram sources**
- [chat_session.py:37-293](file://FastAPI_services/src/chat_session.py#L37-L293)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [pocketbase_client.py:236-448](file://FastAPI_services/src/pocketbase_client.py#L236-L448)

**Section sources**
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)

### ChatLLM Protocol and Providers
- ChatLLM defines a minimal interface: generate(messages) -> str.
- OpenRouterClient implements generate and stream_deltas for online models.
- LlamaClient implements generate and stream_deltas for local llama.cpp servers.

```mermaid
classDiagram
class ChatLLM {
<<protocol>>
+generate(messages) str
}
class OpenRouterClient {
+generate(messages, **sampling) str
+stream_deltas(messages, **sampling) Iterator~str~
+embed(texts) list[]float~~
}
class LlamaClient {
+generate(messages, **sampling) str
+stream_deltas(messages, **sampling) Iterator~str~
}
ChatLLM <|.. OpenRouterClient
ChatLLM <|.. LlamaClient
```

**Diagram sources**
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [openrouter_client.py:125-222](file://FastAPI_services/src/openrouter_client.py#L125-L222)
- [llama_client.py:106-146](file://FastAPI_services/src/llama/llama_client.py#L106-L146)

**Section sources**
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [llama_client.py:24-146](file://FastAPI_services/src/llama/llama_client.py#L24-L146)

### Streaming Response Implementation
The FastAPI route supports real-time token delivery:
- For clients supporting streaming, it uses ChatLLM.stream_deltas when available.
- Deltas are wrapped as Server-Sent Events and streamed to the client.
- If the client aborts mid-stream, partial assistant text is persisted to avoid losing progress.

```mermaid
flowchart TD
Start([Route Entry]) --> Validate["Validate session_id and user message"]
Validate --> BuildLLM["Build ChatLLM (online/local)"]
BuildLLM --> Continue["Continue session and build payload"]
Continue --> StreamCheck{"Has stream_deltas?"}
StreamCheck --> |Yes| StreamLoop["Iterate deltas and yield SSE events"]
StreamCheck --> |No| Generate["Call generate and wrap as single delta"]
StreamLoop --> FinishTurn["Persist assistant reply"]
Generate --> FinishTurn
FinishTurn --> Done([SSE [DONE]])
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [openrouter_client.py:174-222](file://FastAPI_services/src/openrouter_client.py#L174-L222)
- [llama_client.py:134-146](file://FastAPI_services/src/llama/llama_client.py#L134-L146)

**Section sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)

### Message History Management
- User messages are persisted immediately upon begin_turn or chat.
- Assistant replies are persisted after completion or during streaming via finish_turn.
- In-memory _history mirrors persisted rows for fast access and payload construction.
- clear_history wipes persisted messages and resets in-memory history while keeping the session id usable.

**Section sources**
- [chat_session.py:131-216](file://FastAPI_services/src/chat_session.py#L131-L216)
- [pocketbase_client.py:236-448](file://FastAPI_services/src/pocketbase_client.py#L236-L448)

### Session Metadata Handling
- Session id is generated and tracked per user.
- Optional session_name is stored alongside messages for display purposes.
- continue_session loads existing history and session name from storage.

**Section sources**
- [chat_session.py:85-126](file://FastAPI_services/src/chat_session.py#L85-L126)
- [pocketbase_client.py:329-415](file://FastAPI_services/src/pocketbase_client.py#L329-L415)

### Integration with RAG Engine
- When enabled, each turn’s system message includes retrieved knowledge-base context.
- Retrieval failures raise RAGError to prevent ungrounded answers.
- Context is appended only to the current turn’s system message; stored history remains unchanged.

```mermaid
flowchart TD
A["User input"] --> B["_build_system_content"]
B --> C{"RAG configured?"}
C --> |No| D["Return base system_prompt"]
C --> |Yes| E["Retrieve top-k chunks"]
E --> F{"Context empty?"}
F --> |Yes| G["Raise RAGError"]
F --> |No| H["Append context block to system prompt"]
```

**Diagram sources**
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [rag.py:139-230](file://FastAPI_services/src/rag.py#L139-L230)

**Section sources**
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)

### Image Processing Capabilities
- The streaming route accepts images embedded as data URLs.
- Images are OCR’d using Tesseract and prepended to the user message for multimodal prompts.
- Sampling parameters are adjusted for OCR-heavy prompts.

**Section sources**
- [main.py:473-502](file://FastAPI_services/main.py#L473-L502)
- [main.py:973-1037](file://FastAPI_services/main.py#L973-L1037)

### Examples of Usage Patterns
- Session creation and continuation:
  - Create a new session id and call continue_session with user_id and session_id.
  - Or use start_new_session to initialize a fresh session.
- Sending a message:
  - Use chat(message) for simple synchronous replies.
  - Or use begin_turn + finish_turn for streaming flows.
- Continuing a conversation:
  - Load history via continue_session and send subsequent messages; history is preserved across turns.

These patterns are wired by the FastAPI routes:
- Non-streaming: /chat endpoint constructs ChatSession, continues session, and calls chat.
- Streaming: /v1/chat/completions constructs ChatSession, continues session, calls begin_turn, streams deltas, and finishes turn.

**Section sources**
- [main.py:1086-1153](file://FastAPI_services/main.py#L1086-L1153)
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)

## Dependency Analysis
- ChatSession depends on:
  - PocketBaseClient for persistence
  - ChatLLM implementations (OpenRouterClient or LlamaClient)
  - Optional RAG retriever
- RAG depends on:
  - PocketBaseClient for embedding chunks
  - EmbeddingClient factory to select online or local embedding provider
- LocalEmbeddingClient provides local embeddings; OpenRouterClient can provide online embeddings.
- Llama runtime manages process-wide llama-server lifecycle and returns a LlamaClient instance.

```mermaid
graph LR
CS["ChatSession"] --> PB["PocketBaseClient"]
CS --> LLM["ChatLLM"]
LLM --> ORC["OpenRouterClient"]
LLM --> LC["LlamaClient"]
CS --> R["RAG"]
R --> PB
R --> EC["EmbeddingClient"]
EC --> ORE["OpenRouterClient.embed"]
EC --> LE["LocalEmbeddingClient"]
```

**Diagram sources**
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)
- [llama_runtime.py:37-107](file://FastAPI_services/src/llama_runtime.py#L37-L107)

**Section sources**
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)
- [llama_runtime.py:37-107](file://FastAPI_services/src/llama_runtime.py#L37-L107)

## Performance Considerations
- Streaming reduces perceived latency by delivering tokens incrementally.
- RAG retrieval happens per turn; consider caching or preloading embeddings for high-frequency topics.
- Local embedding model loading is cached to avoid repeated downloads.
- Llama server lifecycle is managed process-wide to minimize startup overhead.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common errors and handling:
- No active session: ChatSessionError raised when calling chat/begin_turn/finish_turn without starting or continuing a session.
- RAG retrieval failure: RAGError raised when retrieval fails or returns no context; prevents ungrounded answers.
- OpenRouter errors: OpenRouterClientError raised for network issues, non-OK status, or parse errors.
- Local model errors: LlamaServerError or LlamaClientError for server startup or response parsing issues.
- PocketBase errors: PocketBaseClientError for auth or CRUD failures.

Mitigations:
- Ensure start_new_session or continue_session is called before sending messages.
- Verify company/topic for RAG-enabled requests.
- Check OPENROUTER_API_KEY and model availability.
- Confirm GGUF/mmproj files exist for local models.

**Section sources**
- [chat_session.py:158-161](file://FastAPI_services/src/chat_session.py#L158-L161)
- [chat_session.py:234-241](file://FastAPI_services/src/chat_session.py#L234-L241)
- [openrouter_client.py:140-172](file://FastAPI_services/src/openrouter_client.py#L140-L172)
- [llama_client.py:106-123](file://FastAPI_services/src/llama/llama_client.py#L106-L123)
- [pocketbase_client.py:236-448](file://FastAPI_services/src/pocketbase_client.py#L236-L448)
- [exceptions.py:9-35](file://FastAPI_services/src/exceptions.py#L9-L35)

## Conclusion
ChatSession provides a clean, provider-agnostic orchestration layer for multi-turn conversations. It persists history, supports streaming, integrates RAG for grounded answers, and accommodates image inputs via OCR. By adhering to the ChatLLM protocol, it seamlessly switches between online and local LLM backends while maintaining consistent behavior and error handling.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### API Endpoints Using ChatSession
- POST /chat: Synchronous chat using ChatSession.chat.
- POST /v1/chat/completions: Streaming chat using ChatSession.begin_turn and finish_turn with SSE.

**Section sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [main.py:1086-1153](file://FastAPI_services/main.py#L1086-L1153)
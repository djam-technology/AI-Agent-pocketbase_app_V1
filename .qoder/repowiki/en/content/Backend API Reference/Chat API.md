# Chat API

<cite>
**Referenced Files in This Document**
- [main.py](file://FastAPI_services/main.py)
- [deps.py](file://FastAPI_services/deps.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [exceptions.py](file://FastAPI_services/src/exceptions.py)
- [api.js](file://pb_public/js/api.js)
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
This document provides detailed API documentation for the chat endpoints that power real-time and non-streaming conversations, including:
- Streaming responses via Server-Sent Events (SSE) on /v1/chat/completions
- Non-streaming responses on /chat
- Request/response schemas, message formats, session management, provider selection (online/local), image processing with OCR, RAG integration parameters, authentication, company-based access control, error handling strategies, client implementation guidelines, and performance tips.

The FastAPI service acts as an AI sidecar to a PocketBase-backed web app. It handles LLM calls (OpenRouter or local models), RAG retrieval, knowledge-base build, and persistence of chat history.

## Project Structure
Key files involved in chat APIs:
- FastAPI routes and request/response models are defined in main.py
- Authentication dependency is implemented in deps.py
- Session orchestration and memory management live in src/chat_session.py
- OpenRouter client for online chat/embeddings is in src/openrouter_client.py
- RAG retriever logic is in src/rag.py
- PocketBase persistence layer is in src/pocketbase_client.py
- Custom exceptions are in src/exceptions.py
- Frontend streaming client usage is in pb_public/js/api.js

```mermaid
graph TB
Client["Browser Client"] --> FastAPI["FastAPI Service<br/>Routes in main.py"]
FastAPI --> Auth["Auth Dependency<br/>deps.py"]
FastAPI --> ChatSession["ChatSession<br/>src/chat_session.py"]
FastAPI --> RAG["RAG Retriever<br/>src/rag.py"]
FastAPI --> PB["PocketBaseClient<br/>src/pocketbase_client.py"]
FastAPI --> OR["OpenRouterClient<br/>src/openrouter_client.py"]
FastAPI --> LocalLLM["Local LLM Runtime<br/>llama_runtime"]
PB --> Store[("PocketBase DB")]
OR --> OnlineModels["Online Models"]
LocalLLM --> GGUF["GGUF Model Files"]
```

**Diagram sources**
- [main.py:950-1153](file://FastAPI_services/main.py#L950-L1153)
- [deps.py:15-60](file://FastAPI_services/deps.py#L15-L60)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)

**Section sources**
- [main.py:1-1284](file://FastAPI_services/main.py#L1-L1284)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)
- [chat_session.py:1-293](file://FastAPI_services/src/chat_session.py#L1-L293)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [rag.py:1-230](file://FastAPI_services/src/rag.py#L1-L230)
- [pocketbase_client.py:1-800](file://FastAPI_services/src/pocketbase_client.py#L1-L800)
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)
- [api.js:259-361](file://pb_public/js/api.js#L259-L361)

## Core Components
- ChatRequest and CompletionRequest define the input schemas for /chat and /v1/chat/completions respectively.
- ChatResponse defines the non-streaming response schema for /chat.
- ChatSession orchestrates conversation lifecycle, persistence, and optional RAG grounding.
- OpenRouterClient provides generate() and stream_deltas() for online model interactions.
- RAG provides cosine-similarity retrieval over PocketBase embeddings.
- PocketBaseClient persists messages, sessions, documents, and embeddings.

**Section sources**
- [main.py:358-471](file://FastAPI_services/main.py#L358-L471)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [pocketbase_client.py:227-449](file://FastAPI_services/src/pocketbase_client.py#L227-L449)

## Architecture Overview
The chat flow supports both streaming and non-streaming modes, with provider selection (online vs local), optional RAG grounding, and company-scoped access control.

```mermaid
sequenceDiagram
participant C as "Client"
participant F as "FastAPI (/v1/chat/completions)"
participant A as "Auth (deps.py)"
participant S as "ChatSession"
participant R as "RAG (optional)"
participant O as "OpenRouterClient"
participant P as "PocketBaseClient"
C->>F : POST /v1/chat/completions (CompletionRequest)
F->>A : get_auth_context()
A-->>F : AuthContext(user_id, user, pb)
F->>F : Validate session_id, messages, images
alt RAG enabled
F->>P : _require_company_access(auth, company)
F->>R : Create RAG(company, topic, auto_load=True)
end
F->>S : continue_session(user_id, session_id)
F->>S : begin_turn(stored_text + OCR if any)
opt Stream supported by LLM
F->>O : stream_deltas(messages, sampling)
O-->>F : Iterator of text deltas
F-->>C : SSE events {choices : [{delta : {content}}]}
else No stream support
F->>O : generate(messages)
O-->>F : Full reply
F-->>C : SSE event with full content
end
F->>S : finish_turn(full_reply)
F-->>C : data : [DONE]
```

**Diagram sources**
- [main.py:950-1153](file://FastAPI_services/main.py#L950-L1153)
- [deps.py:39-60](file://FastAPI_services/deps.py#L39-L60)
- [chat_session.py:131-216](file://FastAPI_services/src/chat_session.py#L131-L216)
- [rag.py:215-230](file://FastAPI_services/src/rag.py#L215-L230)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)
- [pocketbase_client.py:236-327](file://FastAPI_services/src/pocketbase_client.py#L236-L327)

## Detailed Component Analysis

### Endpoints

#### POST /v1/chat/completions (Streaming)
- Purpose: Stream assistant replies using OpenAI-style SSE and persist the turn in chathistory.
- Authentication: Required via Bearer token from PocketBase JWT.
- Request body: CompletionRequest
  - messages: list of CompletionMessage (role, content). The last user message may include multimodal parts (text and image_url).
  - stream: boolean (default true).
  - session_id: string (required).
  - session_name: optional string.
  - rag: boolean (optional). When true, requires company and topic.
  - company: string (required when rag=true).
  - topic: string (required when rag=true).
  - rag_top_k: integer (default 5, range 1..20).
  - provider: "online" | "local" (default "online").
  - local_model_id: string (required when provider="local").
- Response: StreamingResponse with media_type "text/event-stream".
  - Each SSE event: data: {"choices":[{"delta":{"content":"..."}}]}
  - Final event: data: [DONE]
  - Error events: data: {"error":{"message":"..."}}
- Provider selection:
  - "online": Uses OpenRouterClient; requires OPENROUTER_API_KEY and configured model.
  - "local": Requires local_model_id; validates catalog entry, file existence, and optional mmproj for vision.
- Image processing and OCR:
  - If the last user message includes image_url parts, server decodes base64 data:image URLs and runs OCR via Tesseract.
  - OCR text is appended to the stored user message and optionally injected into the system prompt for this turn.
  - If OCR returns no readable text, a 400 error is returned.
- RAG integration:
  - When rag=true, company and topic are required; company access is validated against the authenticated user's company.
  - RAG loads embeddings scoped by company/topic/user and injects context into the turn’s system message.
  - Retrieval failures raise errors rather than silently degrading.
- Connection handling:
  - SSE headers include Cache-Control: no-cache, Connection: keep-alive, X-Accel-Buffering: no.
  - On client abort (GeneratorExit), partial assistant reply is persisted.

**Section sources**
- [main.py:358-471](file://FastAPI_services/main.py#L358-L471)
- [main.py:473-507](file://FastAPI_services/main.py#L473-L507)
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)

#### POST /chat (Non-Streaming)
- Purpose: Send a single-turn message and receive a complete reply without streaming.
- Authentication: Required via Bearer token from PocketBase JWT.
- Request body: ChatRequest
  - session_id: string (required).
  - message: string (required).
  - session_name: optional string.
  - rag: boolean (optional). When true, requires company and topic.
  - company: string (required when rag=true).
  - topic: string (required when rag=true).
  - rag_top_k: integer (default 5, range 1..20).
  - provider: "online" | "local" (default "online").
  - local_model_id: string (required when provider="local").
- Response: ChatResponse
  - reply: string (assistant’s full reply).
- Behavior:
  - Validates session_id and message.
  - Creates ChatLLM based on provider.
  - Optionally constructs RAG with company/topic scoping.
  - Persists user message, builds payload (system + history), calls LLM, persists assistant reply.

**Section sources**
- [main.py:358-372](file://FastAPI_services/main.py#L358-L372)
- [main.py:1086-1153](file://FastAPI_services/main.py#L1086-L1153)

### Message Formats and Multimodal Support
- CompletionMessage.content can be:
  - A plain string (text-only).
  - An array of ContentPart objects:
    - type: "text" with text field.
    - type: "image_url" with image_url.url as a data:image/*;base64 URL.
- Images must be data:image/...;base64 URLs; otherwise a 400 error is raised.
- OCR is performed on the first image; if no readable text is found, a 400 error is returned.

**Section sources**
- [main.py:449-502](file://FastAPI_services/main.py#L449-L502)
- [main.py:973-983](file://FastAPI_services/main.py#L973-L983)

### Session Management
- Sessions are identified by session_id and optionally named via session_name.
- ChatSession methods:
  - start_new_session(user_id, session_name): creates a new session id and resets in-memory history.
  - continue_session(user_id, session_id): resumes existing session, loads history from PocketBase.
  - chat(user_input): persists user message, builds payload, calls LLM, persists assistant reply.
  - begin_turn(user_input): persists user row once and returns payload for LLM; used before streaming.
  - finish_turn(answer): persists assistant reply after streamed completion.
  - clear_history(session_id): deletes all messages for the session but keeps session id usable.
- History is stored in chathistory collection with fields user, session_id, role, message, and optional session_name.

**Section sources**
- [chat_session.py:85-293](file://FastAPI_services/src/chat_session.py#L85-L293)
- [pocketbase_client.py:236-449](file://FastAPI_services/src/pocketbase_client.py#L236-L449)

### Provider Selection (Online/Local)
- Provider "online":
  - Uses OpenRouterClient with model and embedding model configured via environment variables.
  - Requires OPENROUTER_API_KEY; otherwise a 500 error is raised.
  - Online models can be toggled via settings; disabled state raises 400.
- Provider "local":
  - Requires local_model_id; validates catalog entry, enabled flag, and GGUF file presence.
  - Optional mmproj file enables vision; missing mmproj logs a warning and starts without vision.
  - Errors starting local model return 502.

**Section sources**
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)

### RAG Integration Parameters
- RAG is optional and grounded per turn:
  - rag: boolean to enable retrieval.
  - company: string scope; validated against authenticated user’s company.
  - topic: string scope within company.
  - rag_top_k: number of chunks to retrieve (default 5, range 1..20).
- RAG behavior:
  - Loads embeddings scoped by company/topic/user.
  - Computes cosine similarity in Python; ranks top-k hits.
  - Injects retrieved context into the turn’s system message; stored history remains unchanged.
  - Retrieval failures raise RAGError; no silent degradation.

**Section sources**
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [main.py:993-1007](file://FastAPI_services/main.py#L993-L1007)
- [main.py:1100-1115](file://FastAPI_services/main.py#L1100-L1115)

### Authentication and Company-Based Access Control
- Authentication:
  - All chat endpoints require Authorization: Bearer <PocketBase_JWT>.
  - deps.get_auth_context extracts and validates the token, returning AuthContext with pb, user_id, and user.
- Company access:
  - _require_company_access ensures the requested company matches the authenticated user’s company.
  - Missing user company or empty company raises 400; mismatch raises 403.

**Section sources**
- [deps.py:24-60](file://FastAPI_services/deps.py#L24-L60)
- [main.py:329-352](file://FastAPI_services/main.py#L329-L352)

### Error Handling Strategies
- Validation errors: 400 Bad Request for missing/invalid fields (session_id, message, company/topic when rag=true, invalid image format).
- Authentication errors: 401 Unauthorized for missing/invalid Bearer token.
- Provider configuration errors: 400/404/502 depending on missing keys, disabled models, or failed local model startup.
- RAG errors: 502 Bad Gateway for retrieval failures or misconfiguration.
- Streaming errors: SSE error events with message details; partial replies saved on client abort.

**Section sources**
- [main.py:173-180](file://FastAPI_services/main.py#L173-L180)
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [main.py:1128-1151](file://FastAPI_services/main.py#L1128-L1151)
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)

### Streaming Implementation Using SSE
- Server-side:
  - StreamingResponse yields SSE events formatted as data: {json} followed by blank line.
  - Deltas are yielded as they arrive from the LLM stream; final [DONE] event signals completion.
  - Headers ensure no caching and keep-alive connection.
- Client-side:
  - Browser fetches /v1/chat/completions with stream:true.
  - Reads response.body with ReadableStream reader, decodes chunks, splits by "\n\n", parses data: lines.
  - Accumulates full text and invokes onDelta callback with incremental updates.
  - Handles errors by parsing parsed.error.message and propagating partial text.

**Section sources**
- [main.py:505-507](file://FastAPI_services/main.py#L505-L507)
- [main.py:985-1083](file://FastAPI_services/main.py#L985-L1083)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)
- [api.js:259-361](file://pb_public/js/api.js#L259-L361)

### Image Processing Capabilities and OCR Integration
- Images are embedded as data:image/*;base64 URLs in content.parts.
- Server decodes base64, runs OCR via Tesseract, and appends extracted text to the stored user message.
- If OCR finds no readable text, a 400 error is returned.
- OCR prompt can be customized via prompts.json; sampling parameters are adjusted for OCR turns.

**Section sources**
- [main.py:473-502](file://FastAPI_services/main.py#L473-L502)
- [main.py:973-983](file://FastAPI_services/main.py#L973-L983)
- [main.py:1020-1037](file://FastAPI_services/main.py#L1020-L1037)

### WebSocket Alternatives
- Current implementation uses HTTP SSE for streaming; there is no WebSocket endpoint in the analyzed code.
- For WebSocket alternatives, clients can implement long-polling or use SSE-compatible libraries; the server does not expose a WebSocket route.

[No sources needed since this section doesn't analyze specific source files]

### Performance Optimization Tips
- Use streaming to reduce perceived latency and improve UX.
- Tune rag_top_k to balance relevance and retrieval cost.
- Prefer local models for privacy and reduced network latency; ensure GGUF files are present and mmproj attached for vision.
- Reuse sessions to maintain context without rebuilding payloads.
- Avoid large images; ensure OCR produces readable text to prevent retries.
- Configure CORS origins appropriately to avoid cross-origin overhead.

[No sources needed since this section provides general guidance]

## Dependency Analysis

```mermaid
classDiagram
class FastAPI_Routes {
+POST "/v1/chat/completions"
+POST "/chat"
}
class Auth_Dependency {
+get_auth_context()
}
class ChatSession {
+start_new_session()
+continue_session()
+begin_turn()
+finish_turn()
+chat()
}
class RAG {
+retrieve_context()
+search()
}
class OpenRouterClient {
+generate()
+stream_deltas()
}
class PocketBaseClient {
+save_message()
+load_chat_history()
+list_sessions()
+clear_history()
}
FastAPI_Routes --> Auth_Dependency : "Depends"
FastAPI_Routes --> ChatSession : "Uses"
FastAPI_Routes --> RAG : "Optional"
FastAPI_Routes --> PocketBaseClient : "Persists"
ChatSession --> PocketBaseClient : "Reads/Writes"
ChatSession --> OpenRouterClient : "Calls LLM"
RAG --> PocketBaseClient : "Loads Embeddings"
```

**Diagram sources**
- [main.py:950-1153](file://FastAPI_services/main.py#L950-L1153)
- [deps.py:39-60](file://FastAPI_services/deps.py#L39-L60)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [pocketbase_client.py:236-449](file://FastAPI_services/src/pocketbase_client.py#L236-L449)

**Section sources**
- [main.py:950-1153](file://FastAPI_services/main.py#L950-L1153)
- [deps.py:39-60](file://FastAPI_services/deps.py#L39-L60)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [pocketbase_client.py:236-449](file://FastAPI_services/src/pocketbase_client.py#L236-L449)

## Performance Considerations
- Streaming reduces time-to-first-token and improves responsiveness.
- RAG retrieval cost scales with rag_top_k and embedding size; tune accordingly.
- Local model startup can incur latency; pre-warm models where possible.
- OCR adds processing time; ensure high-quality images to minimize retries.
- SSE headers prevent buffering and caching issues in proxies.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- Missing Authorization header: Ensure Bearer token is sent; check browser auth store.
- Empty session_id or message: Validate request body before sending.
- RAG requires company and topic: Include both when rag=true; verify user profile has company set.
- OCR failure: Provide clearer images; ensure data:image/...;base64 format.
- Local model errors: Confirm local_model_id exists, is enabled, and GGUF/mmproj files are present.
- Streaming errors: Inspect SSE error events; handle partial text gracefully.

**Section sources**
- [deps.py:24-60](file://FastAPI_services/deps.py#L24-L60)
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [main.py:1128-1151](file://FastAPI_services/main.py#L1128-L1151)
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)

## Conclusion
The chat API provides robust streaming and non-streaming endpoints with strong authentication, company-based access control, multimodal support, and RAG integration. Proper session management, provider selection, and error handling ensure reliable real-time chat experiences. Clients should implement SSE consumers, handle partial responses, and optimize parameters like rag_top_k and provider choice for performance.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Request/Response Schemas Summary
- CompletionRequest:
  - messages: list of CompletionMessage
  - stream: boolean
  - session_id: string
  - session_name: string (optional)
  - rag: boolean
  - company: string (required when rag=true)
  - topic: string (required when rag=true)
  - rag_top_k: integer (1..20)
  - provider: "online" | "local"
  - local_model_id: string (required when provider="local")
- ChatRequest:
  - session_id: string
  - message: string
  - session_name: string (optional)
  - rag: boolean
  - company: string (required when rag=true)
  - topic: string (required when rag=true)
  - rag_top_k: integer (1..20)
  - provider: "online" | "local"
  - local_model_id: string (required when provider="local")
- ChatResponse:
  - reply: string

**Section sources**
- [main.py:358-471](file://FastAPI_services/main.py#L358-L471)

### Client Implementation Guidelines
- Use fetch with stream:true and read response.body with ReadableStream.
- Parse SSE blocks split by "\n\n", extract data: lines, parse JSON.
- Handle error events and propagate partial text.
- Attach images as data:image/...;base64 URLs in content.parts.
- Include Authorization: Bearer <token> header.

**Section sources**
- [api.js:259-361](file://pb_public/js/api.js#L259-L361)
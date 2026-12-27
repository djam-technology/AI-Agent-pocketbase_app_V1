# Chat Interface & Conversational UI

<cite>
**Referenced Files in This Document**
- [chat.html](file://pb_public/chat.html)
- [chat.js](file://pb_public/js/chat.js)
- [style.css](file://pb_public/css/style.css)
- [api.js](file://pb_public/js/api.js)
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
This document explains the chat interface and conversational UI of the DjamAI PocketBase App V1. It covers the HTML layout, JavaScript module architecture for real-time streaming, message persistence, session management, RAG integration, image attachments, export features, and mobile responsiveness. The implementation uses a FastAPI sidecar to provide OpenAI-compatible streaming endpoints and integrates with PocketBase for authentication and history storage.

## Project Structure
The chat feature is composed of:
- A static HTML page that defines the sidebar, model controls, RAG controls, sources panel, chat thread, and input composer.
- A client-side JavaScript module that manages sessions, renders messages, handles streaming responses, and persists conversation history via PocketBase.
- Shared API helpers that wrap PocketBase SDK calls and communicate with the FastAPI sidecar for chat, retrieval, and knowledge base operations.
- CSS styles providing a responsive dark theme layout, including mobile breakpoints.

```mermaid
graph TB
subgraph "Browser"
H["chat.html"]
JS["chat.js"]
API["api.js"]
CSS["style.css"]
end
subgraph "Server"
FASTAPI["FastAPI main.py"]
PB["PocketBase (chathistory, documents, embeddings)"]
end
H --> JS
H --> API
H --> CSS
JS --> API
API --> FASTAPI
API --> PB
FASTAPI --> PB
```

**Diagram sources**
- [chat.html:1-100](file://pb_public/chat.html#L1-L100)
- [chat.js:1-906](file://pb_public/js/chat.js#L1-L906)
- [api.js:1-838](file://pb_public/js/api.js#L1-L838)
- [style.css:1-1002](file://pb_public/css/style.css#L1-L1002)
- [main.py:1-1284](file://FastAPI_services/main.py#L1-L1284)

**Section sources**
- [chat.html:1-100](file://pb_public/chat.html#L1-L100)
- [style.css:184-590](file://pb_public/css/style.css#L184-L590)

## Core Components
- HTML layout: Sidebar with user info, new chat form, session list, model selection, RAG toggles, navigation, and logout; main area with sources panel, chat thread, and input composer with image attachment and send/stop controls.
- Client JS: Session state, model/RAG configuration, markdown rendering, CSV/Word export, message append/update, streaming SSE consumer, image handling, and session CRUD.
- API layer: PocketBase wrappers for auth and chathistory; HTTP fetch wrapper for FastAPI endpoints; streaming consumer for /v1/chat/completions; retrieve context endpoint for RAG.
- Server FastAPI: OpenAI-compatible streaming endpoint returning SSE events, OCR for images, RAG retrieval, and persistence of turns into chathistory.

Key responsibilities:
- chat.html: Defines UI structure and includes scripts/styles.
- chat.js: Orchestrates UI interactions, streaming, and persistence.
- api.js: Encapsulates network calls and data transformations.
- style.css: Provides responsive layout and visual styling.
- main.py: Implements streaming chat, RAG retrieval, and knowledge base build endpoints.

**Section sources**
- [chat.html:10-98](file://pb_public/chat.html#L10-L98)
- [chat.js:8-43](file://pb_public/js/chat.js#L8-L43)
- [api.js:10-131](file://pb_public/js/api.js#L10-L131)
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)

## Architecture Overview
The chat UI communicates with a FastAPI sidecar for AI workloads while using PocketBase for authentication and persistent chat history. Streaming responses are delivered as Server-Sent Events (SSE) from the server and consumed by the browser’s ReadableStream reader.

```mermaid
sequenceDiagram
participant U as "User"
participant UI as "chat.js"
participant API as "api.js"
participant S as "FastAPI main.py"
participant LLM as "LLM Provider / Local Runtime"
participant DB as "PocketBase chathistory"
U->>UI : Type message + attach image
UI->>API : streamMessage(sessionId, text, options)
API->>S : POST /v1/chat/completions (JSON body, Authorization)
S->>DB : begin_turn(user row)
S->>LLM : stream_deltas(payload)
loop SSE chunks
LLM-->>S : delta tokens
S-->>API : data : {choices : [{delta : {content}}]}
API-->>UI : onDelta(full so far)
UI->>UI : update assistant bubble
end
S->>DB : finish_turn(assistant row)
S-->>API : data : [DONE]
API-->>UI : final reply
UI->>DB : refreshSessions()
```

**Diagram sources**
- [chat.js:767-885](file://pb_public/js/chat.js#L767-L885)
- [api.js:259-361](file://pb_public/js/api.js#L259-L361)
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)

## Detailed Component Analysis

### HTML Page Structure (chat.html)
- Sidebar:
  - User label and collapse toggle.
  - New chat form with optional name input.
  - Session list container.
  - Model selection dropdown with hints for online/local models.
  - RAG controls: checkbox to enable grounding, company/topic selects, hint area.
  - Navigation links and logout button.
- Main area:
  - Sources panel for RAG hits.
  - Chat thread container with empty hint.
  - Input bar with:
    - Image preview area.
    - Attach button (PNG/JPG/WEBP).
    - Textarea with auto-resize and paste support.
    - Stop button (hidden until streaming).
    - Send button (disabled until input or image).

Accessibility and UX:
- Labels and aria attributes for attach button and sidebar toggle.
- Placeholder instructions for Enter/Shift+Enter and paste behavior.
- Hidden utility classes for conditional visibility.

**Section sources**
- [chat.html:10-98](file://pb_public/chat.html#L10-L98)

### Client Module Architecture (chat.js)
Responsibilities:
- DOM references and initialization.
- Session state: currentSessionId, currentSessionName, sessions array.
- Model selection parsing and localStorage persistence.
- Markdown rendering and table-to-CSV/Word export utilities.
- Message rendering: appendMessage, setBubbleText, actions (Copy, Export to Excel/CSV, Export to Word).
- RAG UI: loadKnowledgeBasesForRag, fillSelect, refreshTopicOptions, show/hide sources.
- Image handling: acceptImageFile, FileReader, paste handler, preview, remove.
- Session lifecycle: rename, share, delete, refresh, select.
- Streaming: AbortController-based stop, dropLastTurn for regenerate, sendTurn orchestration.

Key flows:
- Sending a turn:
  - Validate RAG requirements and selected model.
  - Optionally retrieve context and display sources.
  - Append user bubble (with optional image).
  - Create assistant bubble placeholder.
  - Start streaming via App.streamMessage with onDelta callback.
  - On completion, render final markdown and add Regenerate action.
  - Handle errors and partial content on abort or failure.

Streaming behavior:
- Uses AbortController to allow stopping mid-stream.
- Updates assistant bubble incrementally with plain text during streaming.
- After completion, re-renders as markdown and attaches actions.
- Persists session metadata and refreshes session list.

Export functionality:
- Extracts table rows from assistant replies.
- Generates CSV with BOM for Excel compatibility.
- Generates .doc file containing table or paragraph fallback.

Mobile responsiveness:
- CSS media queries adjust layout for small screens.
- Composer grid adapts columns and positions actions below input.

**Section sources**
- [chat.js:47-110](file://pb_public/js/chat.js#L47-L110)
- [chat.js:188-254](file://pb_public/js/chat.js#L188-L254)
- [chat.js:316-362](file://pb_public/js/chat.js#L316-L362)
- [chat.js:364-442](file://pb_public/js/chat.js#L364-L442)
- [chat.js:444-527](file://pb_public/js/chat.js#L444-L527)
- [chat.js:540-698](file://pb_public/js/chat.js#L540-L698)
- [chat.js:700-746](file://pb_public/js/chat.js#L700-L746)
- [chat.js:755-885](file://pb_public/js/chat.js#L755-L885)
- [chat.js:887-905](file://pb_public/js/chat.js#L887-L905)

### API Layer (api.js)
Responsibilities:
- PocketBase SDK initialization and auth helpers.
- AI service URL resolution with CORS-friendly defaults.
- Auth headers injection for all AI requests.
- chathistory CRUD: listSessions, loadHistory, clearHistory, deleteSession, renameSession, deleteAllChats.
- AI endpoints:
  - sendMessage: non-streaming chat (legacy path).
  - streamMessage: OpenAI-compatible streaming via /v1/chat/completions.
  - retrieveContext: RAG retrieval.
  - Settings and model management endpoints.

Streaming consumer:
- Reads response body with ReadableStream reader.
- Decodes chunks, splits by SSE block boundaries, parses JSON deltas.
- Calls onDelta with accumulated full text.
- Handles errors including partial content exposure.

Error handling:
- Normalizes error messages from different sources.
- Throws structured errors with status and detail fields.

**Section sources**
- [api.js:10-131](file://pb_public/js/api.js#L10-L131)
- [api.js:137-212](file://pb_public/js/api.js#L137-L212)
- [api.js:215-242](file://pb_public/js/api.js#L215-L242)
- [api.js:244-257](file://pb_public/js/api.js#L244-L257)
- [api.js:259-361](file://pb_public/js/api.js#L259-L361)
- [api.js:378-384](file://pb_public/js/api.js#L378-L384)
- [api.js:501-518](file://pb_public/js/api.js#L501-L518)

### Server Implementation (main.py)
Responsibilities:
- FastAPI app with CORS configured for PocketBase origin.
- Authentication context dependency.
- Chat streaming endpoint:
  - Validates session_id and user message.
  - Supports inline images via data URLs and OCR extraction.
  - Initializes ChatSession with optional RAG.
  - Streams deltas via SSE; supports both non-streaming and streaming backends.
  - Persists user and assistant turns; saves partial on client abort.
- Non-streaming chat endpoint for legacy usage.
- Retrieve endpoint for RAG context retrieval.
- Knowledge base build endpoint for embedding ingestion.

Streaming details:
- Yields SSE blocks formatted as data: {...} followed by blank line.
- Emits [DONE] marker at end.
- Exposes error events with partial content when available.
- Ensures partial assistant reply is persisted if stream is interrupted.

**Section sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [main.py:1086-1153](file://FastAPI_services/main.py#L1086-L1153)
- [main.py:1156-1195](file://FastAPI_services/main.py#L1156-L1195)
- [main.py:1198-1284](file://FastAPI_services/main.py#L1198-L1284)

### Styling and Responsiveness (style.css)
Highlights:
- Dark theme variables and consistent component styles.
- Layout: flexbox sidebar + main; collapsible sidebar with class toggling.
- Chat thread: scrollable, message bubbles with roles and error states.
- Composer: grid layout with attach button, textarea, and actions.
- Mobile breakpoints:
  - Stack layout vertically under 800px.
  - Adjust message max-width and composer grid columns.
  - Move actions below input on small screens.

**Section sources**
- [style.css:1-16](file://pb_public/css/style.css#L1-L16)
- [style.css:184-244](file://pb_public/css/style.css#L184-L244)
- [style.css:384-452](file://pb_public/css/style.css#L384-L452)
- [style.css:475-559](file://pb_public/css/style.css#L475-L559)
- [style.css:561-590](file://pb_public/css/style.css#L561-L590)

## Dependency Analysis
Client-side dependencies:
- chat.html loads vendor PocketBase SDK, app-config.js, api.js, and chat.js.
- chat.js depends on App object exposed by api.js for auth, chathistory, and AI endpoints.
- api.js depends on PocketBase SDK and fetch for AI service communication.

Server-side dependencies:
- main.py depends on FastAPI, Pydantic, and internal modules for chat sessions, RAG, vector store, and local model runtime.
- Integrates with PocketBase for chathistory and knowledge base collections.

Coupling and cohesion:
- chat.js encapsulates UI logic and delegates networking to api.js.
- api.js centralizes all external calls and error normalization.
- main.py isolates AI workflows and persistence, exposing clean REST/SSE interfaces.

Potential circular dependencies:
- None detected between client modules; chat.js imports App from api.js only.

External integrations:
- OpenRouter or local LLM runtime via FastAPI.
- PocketBase for auth and data persistence.

```mermaid
graph LR
CHATJS["chat.js"] --> APIJS["api.js"]
APIJS --> POCKETBASE["PocketBase SDK"]
APIJS --> FASTAPI["FastAPI /v1/chat/completions"]
FASTAPI --> CHATSESSION["ChatSession"]
FASTAPI --> RAG["RAG"]
FASTAPI --> VECTORSTORE["VectorStore"]
FASTAPI --> LLAMARUNTIME["Local LLM Runtime"]
CHATSESSION --> POCKETBASE
RAG --> POCKETBASE
VECTORSTORE --> POCKETBASE
```

**Diagram sources**
- [chat.js:1-906](file://pb_public/js/chat.js#L1-L906)
- [api.js:1-838](file://pb_public/js/api.js#L1-L838)
- [main.py:1-1284](file://FastAPI_services/main.py#L1-L1284)

**Section sources**
- [chat.html:94-98](file://pb_public/chat.html#L94-L98)
- [api.js:1-131](file://pb_public/js/api.js#L1-L131)
- [main.py:1-86](file://FastAPI_services/main.py#L1-L86)

## Performance Considerations
- Long conversations:
  - Avoid re-rendering entire thread; appendMessage updates only new nodes.
  - Use dataset.raw to preserve original text for copy/export without re-parsing.
  - Debounce heavy operations like CSV/Word generation if needed for very large replies.
- Streaming efficiency:
  - Incremental DOM updates via setBubbleText minimize layout thrash.
  - AbortController allows early termination to free resources.
- Image handling:
  - Enforce size limits (8 MB) and type validation to prevent memory spikes.
  - FileReader reads once and previews locally; no network upload until send.
- Mobile responsiveness:
  - CSS media queries reduce layout complexity on small screens.
  - Composer grid collapses actions below input to save horizontal space.
- Network resilience:
  - Error normalization surfaces meaningful messages.
  - Partial content preserved on abort or error to avoid losing progress.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- No models enabled:
  - Ensure Online Models or a local GGUF is enabled in Settings.
  - Check model catalog endpoint and CORS configuration.
- RAG not working:
  - Verify company and topic are set in profile and selected in sidebar.
  - Confirm knowledge bases exist for the company/topic.
- Streaming errors:
  - Inspect SSE error events for partial content.
  - Validate Authorization header and AI service URL.
- Image attachment failures:
  - Ensure PNG/JPG/WEBP format and under 8 MB.
  - If OCR fails, use a sharper image.
- Session persistence:
  - Confirm chathistory collection rules allow read/write for authenticated users.
  - Use rename/delete functions to manage session metadata.

**Section sources**
- [chat.js:316-355](file://pb_public/js/chat.js#L316-L355)
- [chat.js:491-527](file://pb_public/js/chat.js#L491-L527)
- [chat.js:860-884](file://pb_public/js/chat.js#L860-L884)
- [api.js:73-84](file://pb_public/js/api.js#L73-L84)
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)

## Conclusion
The chat interface combines a clean, responsive UI with robust client-side state management and server-side streaming. The design separates concerns across HTML, client JS, API helpers, and FastAPI services, enabling scalable real-time conversations, RAG grounding, image attachments, and export capabilities. Proper error handling, partial persistence, and mobile-first styling ensure a reliable user experience across devices.

[No sources needed since this section summarizes without analyzing specific files]
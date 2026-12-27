# Frontend Architecture

<cite>
**Referenced Files in This Document**
- [index.html](file://pb_public/index.html)
- [chat.html](file://pb_public/chat.html)
- [knowledge.html](file://pb_public/knowledge.html)
- [settings.html](file://pb_public/settings.html)
- [api.js](file://pb_public/js/api.js)
- [login.js](file://pb_public/js/login.js)
- [chat.js](file://pb_public/js/chat.js)
- [knowledge.js](file://pb_public/js/knowledge.js)
- [settings.js](file://pb_public/js/settings.js)
- [style.css](file://pb_public/css/style.css)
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
This document explains the frontend architecture of the web-based AI chat application. The UI is a set of plain HTML pages with vanilla JavaScript modules and a single shared CSS stylesheet. Each page loads:
- PocketBase SDK
- A generated configuration script that sets the FastAPI service URL
- A shared API module that wraps both PocketBase and FastAPI calls
- A page-specific controller that wires DOM events to API functions

The design emphasizes separation of concerns:
- api.js provides all data access, authentication helpers, and FastAPI wrappers
- login.js handles sign-in and sign-up flows
- chat.js manages sessions, streaming replies, RAG controls, image attachment, and export actions
- knowledge.js browses and builds company-scoped knowledge bases
- settings.js manages profile, OpenRouter keys, local models, and embedding models

## Project Structure
The frontend lives under pb_public/:
- index.html: Login and signup
- chat.html: Chat interface with sidebar, model selection, RAG controls, and message composer
- knowledge.html: Browse and build knowledge bases
- settings.html: Profile, models, and chat data management
- js/: Modular JavaScript files (api.js, login.js, chat.js, knowledge.js, settings.js)
- css/style.css: Dark theme, responsive layout, and component styles

```mermaid
graph TB
subgraph "Pages"
IDX["index.html"]
CHAT["chat.html"]
KB["knowledge.html"]
SET["settings.html"]
end
subgraph "Shared JS"
API["js/api.js"]
end
subgraph "Page JS"
LOGIN["js/login.js"]
CHATJS["js/chat.js"]
KBJ["js/knowledge.js"]
SETJS["js/settings.js"]
end
subgraph "Styles"
CSS["css/style.css"]
end
IDX --> API
IDX --> LOGIN
CHAT --> API
CHAT --> CHATJS
KB --> API
KB --> KBJ
SET --> API
SET --> SETJS
IDX --> CSS
CHAT --> CSS
KB --> CSS
SET --> CSS
```

**Diagram sources**
- [index.html:71-74](file://pb_public/index.html#L71-L74)
- [chat.html:94-97](file://pb_public/chat.html#L94-L97)
- [knowledge.html:116-119](file://pb_public/knowledge.html#L116-L119)
- [settings.html:194-197](file://pb_public/settings.html#L194-L197)

**Section sources**
- [index.html:1-77](file://pb_public/index.html#L1-L77)
- [chat.html:1-100](file://pb_public/chat.html#L1-L100)
- [knowledge.html:1-122](file://pb_public/knowledge.html#L1-L122)
- [settings.html:1-200](file://pb_public/settings.html#L1-L200)

## Core Components
- Shared API layer (api.js): Initializes PocketBase client, resolves AI service URL, enforces auth, exposes helpers for sessions, history, profiles, knowledge bases, models, embeddings, and FastAPI endpoints. It also implements streaming chat via fetch ReadableStream.
- Login controller (login.js): Handles switching between login/signup views, form validation, PocketBase password auth, and redirecting to chat after success.
- Chat controller (chat.js): Manages session list, message rendering, markdown rendering, CSV/Word export, RAG toggle and company/topic selection, model selection, image attachment and preview, streaming responses, and stop/cancel behavior.
- Knowledge controller (knowledge.js): Prefills company from user profile, lists knowledge bases grouped by company/topic, shows details and documents, deletes documents and their chunks, and builds embeddings via FormData upload.
- Settings controller (settings.js): Loads and updates profile, manages OpenRouter keys and models, adds and configures local GGUF models, manages local embedding models, and bulk-deletes chats.

Key responsibilities and interactions are detailed in the next sections.

**Section sources**
- [api.js:1-131](file://pb_public/js/api.js#L1-L131)
- [login.js:1-91](file://pb_public/js/login.js#L1-L91)
- [chat.js:1-120](file://pb_public/js/chat.js#L1-L120)
- [knowledge.js:1-60](file://pb_public/js/knowledge.js#L1-L60)
- [settings.js:1-128](file://pb_public/js/settings.js#L1-L128)

## Architecture Overview
The frontend uses a simple SPA-like pattern across multiple HTML pages. Each page includes the same shared scripts in order:
1. PocketBase SDK
2. app-config.js (generated at runtime)
3. api.js (shared API wrapper)
4. Page-specific controller

Communication patterns:
- PocketBase: Direct SDK calls for auth, chathistory CRUD, users profile, documents, and embeddings.
- FastAPI sidecar: Fetch-based JSON APIs for chat, retrieval, and knowledge base building. Auth is passed as Bearer token derived from PocketBase JWT.

```mermaid
sequenceDiagram
participant Browser as "Browser"
participant PB as "PocketBase"
participant API as "FastAPI /api"
participant LLM as "LLM Provider"
Browser->>PB : "authWithPassword(email, password)"
PB-->>Browser : "JWT + record"
Browser->>API : "POST /v1/chat/completions (Bearer JWT)"
API->>LLM : "Forward request"
LLM-->>API : "Streaming tokens"
API-->>Browser : "SSE stream"
Browser->>PB : "GET chathistory (filter by user/session)"
PB-->>Browser : "History rows"
```

**Diagram sources**
- [login.js:27-50](file://pb_public/js/login.js#L27-L50)
- [api.js:103-131](file://pb_public/js/api.js#L103-L131)
- [api.js:259-361](file://pb_public/js/api.js#L259-L361)
- [api.js:137-212](file://pb_public/js/api.js#L137-L212)

## Detailed Component Analysis

### Shared API Module (api.js)
Responsibilities:
- Initialize PocketBase client using window.location.origin
- Resolve AI_SERVICE_URL from app-config or fallback
- Enforce authentication and redirect if not logged in
- Provide helpers for current user identity, labels, logout, banners, error formatting
- Generate unique session IDs
- Attach Authorization header using PocketBase JWT
- Wrap FastAPI calls with aiFetch, including error normalization
- Expose PocketBase helpers for chathistory: listSessions, loadHistory, clearHistory, deleteSession, renameSession, deleteAllChats
- Expose FastAPI helpers for chat, retrieve, build, models, embeddings, and settings
- Implement streaming chat using fetch ReadableStream and SSE parsing
- Manage knowledge bases scoped by company and topic, including listing, details, and deletion

Data flow highlights:
- sendMessage and streamMessage construct payloads and call FastAPI endpoints
- streamMessage parses SSE blocks, accumulates deltas, and invokes onDelta callbacks
- listKnowledgeBases groups documents by company/topic and aggregates counts
- getKnowledgeBaseDetails returns document list and chunk count; validates company scoping
- deleteDocument removes associated embeddings before deleting the document

Error handling:
- errorMessage normalizes PocketBase and FastAPI errors
- aiFetch throws structured errors with status and detail
- streamMessage throws partial error objects when server reports an error mid-stream

State and persistence:
- localStorage used for selected model and sidebar collapse state
- PocketBase authStore holds token and record; normalized via normalizeUserRecord

```mermaid
flowchart TD
Start(["Call streamMessage"]) --> BuildBody["Build JSON body<br/>messages, rag, provider"]
BuildBody --> Fetch["fetch(AI_SERVICE_URL + '/v1/chat/completions')"]
Fetch --> OK{"Response ok?"}
OK -- No --> ThrowErr["Throw error with detail/status"]
OK -- Yes --> Reader["Get ReadableStreamReader"]
Reader --> Loop["Read chunks"]
Loop --> Parse["Parse SSE 'data:' lines"]
Parse --> Delta{"Has delta content?"}
Delta -- Yes --> OnDelta["Invoke opts.onDelta(fullText)"]
Delta -- No --> Loop
OnDelta --> Loop
Loop --> Done{"chunk.done?"}
Done -- No --> Loop
Done -- Yes --> Return["Return full text"]
```

**Diagram sources**
- [api.js:259-361](file://pb_public/js/api.js#L259-L361)

**Section sources**
- [api.js:1-131](file://pb_public/js/api.js#L1-L131)
- [api.js:137-212](file://pb_public/js/api.js#L137-L212)
- [api.js:214-361](file://pb_public/js/api.js#L214-L361)
- [api.js:520-696](file://pb_public/js/api.js#L520-L696)
- [api.js:698-784](file://pb_public/js/api.js#L698-L784)

### Login Controller (login.js)
Responsibilities:
- Redirect already authenticated users to chat.html
- Toggle between login and signup views
- Handle login form submission: authenticate via PocketBase, refresh record, then navigate to chat.html
- Handle signup form submission: create user, show success banner, switch back to login view

Event handling:
- Click handlers for toggling views
- Form submit handlers with disabled button during async operations
- Error banners shown via App.showBanner/App.hideBanner

Integration:
- Uses App.pb.collection("users") for auth and creation
- Relies on App.redirectIfLoggedIn and App.errorMessage

**Section sources**
- [login.js:1-91](file://pb_public/js/login.js#L1-L91)

### Chat Controller (chat.js)
Responsibilities:
- Render user label and handle logout
- Manage session list, new chat creation, rename, share, delete
- Load and render chat history
- Append messages, support markdown rendering, and add action buttons (Copy, Export CSV, Export Word)
- Model selection with localStorage persistence and vision hint
- Image attachment with validation, preview, paste support, and size/type checks
- RAG controls: toggle, company/topic dropdowns, loading knowledge bases, showing sources panel
- Send turn logic: validate inputs, optional RAG retrieval, streaming response, stop/cancel
- Sidebar collapse state persisted in localStorage

DOM manipulation strategies:
- Centralized appendMessage and setBubbleText for consistent message bubbles
- Dynamic creation of elements for menus, actions, and previews
- Event delegation for dynamic items (session menu close on global click)

Data binding patterns:
- State variables hold sessions, current session, knowledge bases, chat models, pending image
- UI reflects state through render functions (renderModelSelect, renderSessionList, etc.)

Client-server communication:
- App.listChatModels, App.retrieveContext, App.streamMessage, App.loadHistory, App.renameSession, App.deleteSession, App.deleteHistoryRecord

```mermaid
sequenceDiagram
participant User as "User"
participant Chat as "chat.js"
participant API as "api.js"
participant PB as "PocketBase"
participant FA as "FastAPI"
User->>Chat : "Submit message"
Chat->>Chat : "Validate RAG/company/topic/model"
alt RAG enabled
Chat->>API : "retrieveContext(query, options)"
API->>FA : "POST /retrieve"
FA-->>API : "hits[]"
API-->>Chat : "hits"
Chat->>Chat : "showSources(hits)"
end
Chat->>API : "streamMessage(sessionId, message, options)"
API->>FA : "POST /v1/chat/completions (stream)"
FA-->>API : "SSE tokens"
API-->>Chat : "onDelta(fullText)"
Chat->>Chat : "appendMessage('assistant', fullText)"
Chat->>PB : "loadHistory(sessionId)"
PB-->>Chat : "history rows"
```

**Diagram sources**
- [chat.js:767-800](file://pb_public/js/chat.js#L767-L800)
- [api.js:259-361](file://pb_public/js/api.js#L259-L361)
- [api.js:159-169](file://pb_public/js/api.js#L159-L169)

**Section sources**
- [chat.js:1-120](file://pb_public/js/chat.js#L1-L120)
- [chat.js:188-254](file://pb_public/js/chat.js#L188-L254)
- [chat.js:316-355](file://pb_public/js/chat.js#L316-L355)
- [chat.js:364-442](file://pb_public/js/chat.js#L364-L442)
- [chat.js:491-527](file://pb_public/js/chat.js#L491-L527)
- [chat.js:540-617](file://pb_public/js/chat.js#L540-L617)
- [chat.js:619-698](file://pb_public/js/chat.js#L619-L698)
- [chat.js:700-728](file://pb_public/js/chat.js#L700-L728)
- [chat.js:730-746](file://pb_public/js/chat.js#L730-L746)
- [chat.js:748-800](file://pb_public/js/chat.js#L748-L800)

### Knowledge Controller (knowledge.js)
Responsibilities:
- Prefill company from user profile
- Status banners for info and errors
- Update embedding provider visibility and options
- Refresh knowledge base list grouped by company/topic
- Show details for selected KB: summary, documents, and delete actions
- Delete document and its embedding chunks
- Build embeddings: collect FormData, send to FastAPI, display result, refresh list
- Load default local embedding model options

Data binding patterns:
- knowledgeBases array drives select options and details view
- kbOptionValue/parseKbOptionValue encode company/topic into select values

File upload mechanism:
- FormData includes file, company, topic, description, embedding_provider, embedding_model, upload_file flag
- Calls App.buildKnowledgeBase(formData)

**Section sources**
- [knowledge.js:1-60](file://pb_public/js/knowledge.js#L1-L60)
- [knowledge.js:77-122](file://pb_public/js/knowledge.js#L77-L122)
- [knowledge.js:124-213](file://pb_public/js/knowledge.js#L124-L213)
- [knowledge.js:215-241](file://pb_public/js/knowledge.js#L215-L241)
- [knowledge.js:249-304](file://pb_public/js/knowledge.js#L249-L304)
- [knowledge.js:306-331](file://pb_public/js/knowledge.js#L306-L331)

### Settings Controller (settings.js)
Responsibilities:
- Load and fill profile fields from cached record and live refresh
- Validate and save profile fields including optional password change
- Bulk delete all chats with confirmation
- Manage OpenRouter keys: add, list, toggle active, delete
- Save OpenRouter chat model and embedding model
- Manage local models: list, enable/disable, rename, delete, upload mmproj projector
- Add local model via .gguf upload
- Search and add local embedding models from Hugging Face catalog
- Toggle online models visibility

Event handling:
- Inline status indicators for save states
- FlashButton helper for temporary feedback
- Async form submissions with disabled states and error handling

Integration points:
- App.updateProfile, App.deleteAllChats
- App.addOpenRouterKey, App.setOpenRouterKeyActive, App.deleteOpenRouterKey
- App.getOpenRouterModel, App.saveOpenRouterModel, App.saveOpenRouterEmbeddingModel
- App.getSettingsModels, App.setOnlineModelsEnabled
- App.addLocalModel, App.updateLocalModel, App.deleteLocalModel, App.uploadMmproj, App.clearMmproj
- App.getLocalEmbeddingModel, App.searchLocalEmbeddingModels, App.addLocalEmbeddingModel, App.setLocalEmbeddingEnabled, App.deleteLocalEmbeddingModel

**Section sources**
- [settings.js:1-128](file://pb_public/js/settings.js#L1-L128)
- [settings.js:130-185](file://pb_public/js/settings.js#L130-L185)
- [settings.js:187-203](file://pb_public/js/settings.js#L187-L203)
- [settings.js:205-275](file://pb_public/js/settings.js#L205-L275)
- [settings.js:277-414](file://pb_public/js/settings.js#L277-L414)
- [settings.js:416-585](file://pb_public/js/settings.js#L416-L585)
- [settings.js:587-725](file://pb_public/js/settings.js#L587-L725)

## Dependency Analysis
Module dependencies:
- All pages depend on api.js for shared functionality
- login.js depends on api.js for PocketBase auth helpers
- chat.js depends on api.js for sessions, history, models, RAG, and streaming
- knowledge.js depends on api.js for knowledge base operations
- settings.js depends on api.js for profile, models, embeddings, and settings

External dependencies:
- PocketBase SDK loaded per page
- app-config.js provides AI_SERVICE_URL
- style.css provides consistent theming and responsive layout

Coupling and cohesion:
- High cohesion within each page controller focused on its feature area
- Low coupling between controllers; they communicate only via api.js
- Centralized error handling and auth enforcement reduce duplication

Potential circular dependencies:
- None observed; controllers import nothing but rely on global App exposed by api.js

```mermaid
graph LR
API["api.js"] --> |exposes| APP["window.App"]
LOGIN["login.js"] --> APP
CHATJS["chat.js"] --> APP
KBJ["knowledge.js"] --> APP
SETJS["settings.js"] --> APP
CHATJS --> |uses| API
KBJ --> |uses| API
SETJS --> |uses| API
LOGIN --> |uses| API
```

**Diagram sources**
- [api.js:786-838](file://pb_public/js/api.js#L786-L838)
- [login.js:1-91](file://pb_public/js/login.js#L1-L91)
- [chat.js:1-120](file://pb_public/js/chat.js#L1-L120)
- [knowledge.js:1-60](file://pb_public/js/knowledge.js#L1-L60)
- [settings.js:1-128](file://pb_public/js/settings.js#L1-L128)

**Section sources**
- [api.js:786-838](file://pb_public/js/api.js#L786-L838)

## Performance Considerations
- Streaming chat avoids waiting for full responses; onDelta updates UI incrementally
- Markdown rendering is lightweight and limited to basic bold/code/pre blocks
- Image attachments are validated client-side for type and size to prevent large uploads
- Session list and model selects are rendered efficiently with minimal reflows
- LocalStorage persists model selection and sidebar state to avoid repeated network calls
- Knowledge base browsing groups documents by company/topic to reduce UI complexity

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Authentication redirects: requireAuth redirects to index.html if not logged in; ensure PocketBase authStore is valid
- AI service errors: aiFetch normalizes errors; check err.status and err.detail for root cause
- Streaming not available: streamMessage throws if res.body is missing; ensure browser supports ReadableStream
- RAG retrieval failures: hide sources and show error; verify company/topic match and embeddings exist
- Knowledge base permissions: ensure documents and embeddings List/View rules include company scoping; update rule if chunks are hidden
- Delete permission errors: documents Delete rule must allow company-scoped deletions; unprocessed docs skip embeddings query

Actionable checks:
- Verify CORS allows your origin for FastAPI
- Confirm app-config.js sets correct AI_SERVICE_URL
- Ensure PocketBase collections have correct API rules
- Check Tesseract installation for OCR-dependent features

**Section sources**
- [api.js:26-38](file://pb_public/js/api.js#L26-L38)
- [api.js:103-131](file://pb_public/js/api.js#L103-L131)
- [api.js:297-312](file://pb_public/js/api.js#L297-L312)
- [knowledge.js:148-158](file://pb_public/js/knowledge.js#L148-L158)

## Conclusion
The frontend follows a clean, modular architecture with a shared API layer and page-specific controllers. It integrates PocketBase for authentication and data persistence while delegating AI workloads to a FastAPI sidecar. The design supports real-time streaming, RAG grounding, image OCR, and robust error handling. Responsive CSS ensures usability across devices, and localStorage provides lightweight persistence for user preferences.

[No sources needed since this section summarizes without analyzing specific files]
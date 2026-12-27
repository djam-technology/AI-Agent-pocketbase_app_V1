# Frontend Documentation

<cite>
**Referenced Files in This Document**
- [index.html](file://pb_public/index.html)
- [chat.html](file://pb_public/chat.html)
- [knowledge.html](file://pb_public/knowledge.html)
- [settings.html](file://pb_public/settings.html)
- [api.js](file://pb_public/js/api.js)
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
10. [Appendices](#appendices)

## Introduction
This document explains the frontend of the DjamAI PocketBase App V1. It covers the JavaScript module architecture, HTML page structure, user interaction patterns, real-time streaming, file upload handling, responsive design, styling guidelines, and accessibility compliance. The app uses a shared API wrapper to communicate with both PocketBase for authentication and chat history, and a FastAPI sidecar for chat, retrieval-augmented generation (RAG), knowledge base ingestion, and model settings.

## Project Structure
The frontend is organized as static HTML pages under `pb_public`, each loading:
- A vendor SDK for PocketBase
- An optional generated configuration script
- The shared API wrapper
- A page-specific controller script
- A single global stylesheet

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
CHATJS["js/chat.js"]
KBJS["js/knowledge.js"]
SETJS["js/settings.js"]
end
subgraph "Styles"
CSS["css/style.css"]
end
IDX --> API
CHAT --> API
CHAT --> CHATJS
KB --> API
KB --> KBJS
SET --> API
SET --> SETJS
CHAT --> CSS
KB --> CSS
SET --> CSS
IDX --> CSS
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
- api.js: Shared PocketBase client wrapper and FastAPI HTTP helpers. Exposes functions for auth, sessions, chat, RAG retrieval, knowledge base operations, profile management, and model/embedding settings.
- chat.js: Chat UI controller. Manages sessions, message rendering, RAG controls, image attachment, streaming responses, export utilities, and sidebar behavior.
- knowledge.js: Knowledge base UI controller. Handles browsing bases, building embeddings from files, selecting embedding providers, and deleting documents.
- settings.js: Settings UI controller. Manages profile updates, OpenRouter keys and models, local GGUF models, vision projectors, local embedding models, and bulk chat deletion.

Key responsibilities:
- Authentication and session persistence via PocketBase
- Real-time streaming chat via server-sent events
- File uploads for images and knowledge documents
- Responsive layout with collapsible sidebar
- Accessible forms, labels, and status banners

**Section sources**
- [api.js:1-838](file://pb_public/js/api.js#L1-L838)
- [chat.js:1-906](file://pb_public/js/chat.js#L1-L906)
- [knowledge.js:1-332](file://pb_public/js/knowledge.js#L1-L332)
- [settings.js:1-725](file://pb_public/js/settings.js#L1-L725)

## Architecture Overview
The frontend follows a thin-page-controller pattern:
- Each page loads `api.js` once and then its own controller.
- Controllers call `App.*` methods that encapsulate PocketBase and FastAPI calls.
- Chat uses streaming to render assistant replies incrementally.
- Knowledge and Settings pages manage data through form submissions and dynamic lists.

```mermaid
sequenceDiagram
participant User as "User"
participant Page as "HTML Page"
participant Controller as "Page JS (chat/knowledge/settings)"
participant API as "api.js (App)"
participant PB as "PocketBase"
participant FA as "FastAPI Sidecar"
User->>Page : Load page
Page->>Controller : Initialize DOM + listeners
Controller->>API : requireAuth() / loadProfile()
API->>PB : authStore / users collection
PB-->>API : Auth record / profile
API-->>Controller : Normalized user
User->>Controller : Send message
Controller->>API : streamMessage(...)
API->>FA : POST /v1/chat/completions (stream)
FA-->>API : SSE chunks
API-->>Controller : onDelta(textSoFar)
Controller->>Page : Append bubble + update text
API->>PB : Save chathistory rows
PB-->>API : OK
```

**Diagram sources**
- [chat.html:94-97](file://pb_public/chat.html#L94-L97)
- [api.js:103-131](file://pb_public/js/api.js#L103-L131)
- [api.js:259-361](file://pb_public/js/api.js#L259-L361)
- [chat.js:767-885](file://pb_public/js/chat.js#L767-L885)

## Detailed Component Analysis

### API Module (api.js)
Responsibilities:
- PocketBase initialization and auth helpers
- AI service URL resolution and authenticated fetch wrapper
- Session CRUD and history helpers
- Streaming chat over SSE
- Knowledge base listing, details, and deletion
- Profile normalization and updates
- Model and embedding settings endpoints

Important behaviors:
- Auth guard redirects unauthenticated users to login
- Error messages are normalized across PocketBase and FastAPI errors
- Streaming parser handles SSE blocks, partial content, and abort signals
- Company scoping ensures users only see their company’s knowledge bases

```mermaid
flowchart TD
Start(["App API Entry"]) --> AuthCheck{"Is user logged in?"}
AuthCheck --> |No| Redirect["Redirect to index.html"]
AuthCheck --> |Yes| Route{"Which operation?"}
Route --> |Chat| Stream["streamMessage(path='/v1/chat/completions')"]
Route --> |History| PBHist["PocketBase chathistory"]
Route --> |KB| KBOps["documents/embeddings collections"]
Route --> |Settings| FASet["FastAPI /settings/*"]
Stream --> SSE["Parse SSE deltas<br/>onDelta(full)"]
SSE --> Persist["Save user/assistant rows"]
KBOps --> Scope["Filter by user.company"]
FASet --> Models["Models, keys, embeddings"]
```

**Diagram sources**
- [api.js:26-38](file://pb_public/js/api.js#L26-L38)
- [api.js:103-131](file://pb_public/js/api.js#L103-L131)
- [api.js:259-361](file://pb_public/js/api.js#L259-L361)
- [api.js:554-696](file://pb_public/js/api.js#L554-L696)
- [api.js:751-784](file://pb_public/js/api.js#L751-L784)

**Section sources**
- [api.js:1-838](file://pb_public/js/api.js#L1-L838)

### Chat Interface (chat.html + chat.js)
Features:
- Sidebar with user label, new chat form, session list, model selector, RAG controls, navigation, and logout
- Main area with sources panel, chat thread, and composer with image attachment
- Real-time streaming responses with stop support
- Export reply to CSV or Word
- Markdown-like rendering for assistant replies
- Vision hint when an image is attached

Interaction flow:
- Selecting a session loads its history and renders bubbles
- Sending a message triggers RAG retrieval if enabled, shows sources, streams assistant reply, saves history, and refreshes sessions
- Image paste or file selection validates type and size, previews, and attaches to the next message

```mermaid
sequenceDiagram
participant U as "User"
participant C as "chat.js"
participant A as "api.js"
participant F as "FastAPI"
participant P as "PocketBase"
U->>C : Submit message (+ optional image)
C->>A : retrieveContext(company, topic)
A->>F : POST /retrieve
F-->>A : hits[]
A-->>C : hits[]
C->>C : showSources(hits)
C->>A : streamMessage(sessionId, text, options)
A->>F : POST /v1/chat/completions (SSE)
F-->>A : delta chunks
A-->>C : onDelta(full)
C->>C : setBubbleText(assistant, full, markdown)
C->>P : Save user/assistant rows
P-->>C : OK
C->>C : refreshSessions()
```

**Diagram sources**
- [chat.html:10-99](file://pb_public/chat.html#L10-L99)
- [chat.js:767-885](file://pb_public/js/chat.js#L767-L885)
- [api.js:259-361](file://pb_public/js/api.js#L259-L361)
- [api.js:501-518](file://pb_public/js/api.js#L501-L518)

Accessibility highlights:
- Buttons have aria-labels where needed
- Inputs use labels and placeholders
- Status hints use semantic classes for error/info banners

Responsive considerations:
- Sidebar collapses below 800px; main area adapts
- Composer grid reflows on small screens

**Section sources**
- [chat.html:1-100](file://pb_public/chat.html#L1-L100)
- [chat.js:1-906](file://pb_public/js/chat.js#L1-L906)

### Knowledge Base Management (knowledge.html + knowledge.js)
Features:
- Browse existing knowledge bases grouped by company/topic
- View document counts, processed counts, and chunk counts
- Build embeddings from uploaded files with local or online embedding provider
- Delete documents and associated embedding chunks

Workflow:
- Prefill company from user profile
- Load knowledge bases scoped by company
- On select, show details and per-document actions
- On build, validate inputs, send FormData, display summary, and refresh list

```mermaid
flowchart TD
KStart(["Knowledge Page Load"]) --> Prefill["Prefill company from profile"]
Prefill --> List["listKnowledgeBases()"]
List --> Select{"Select base?"}
Select --> |Yes| Details["getKnowledgeBaseDetails(company, topic)"]
Details --> RenderDocs["Render docs + delete buttons"]
Select --> |No| Empty["Show empty state"]
KStart --> BuildForm["Build form submit"]
BuildForm --> Validate["Validate file/company/topic/provider"]
Validate --> Upload["buildKnowledgeBase(formData)"]
Upload --> Summary["Display summary + refresh list"]
```

**Diagram sources**
- [knowledge.html:10-122](file://pb_public/knowledge.html#L10-L122)
- [knowledge.js:35-49](file://pb_public/js/knowledge.js#L35-L49)
- [knowledge.js:77-122](file://pb_public/js/knowledge.js#L77-L122)
- [knowledge.js:124-213](file://pb_public/js/knowledge.js#L124-L213)
- [knowledge.js:249-304](file://pb_public/js/knowledge.js#L249-L304)

**Section sources**
- [knowledge.html:1-122](file://pb_public/knowledge.html#L1-L122)
- [knowledge.js:1-332](file://pb_public/js/knowledge.js#L1-L332)

### Settings and Configuration (settings.html + settings.js)
Features:
- Profile editing with validation and password change
- OpenRouter key management (add, activate/deactivate, delete)
- OpenRouter chat and embedding model configuration
- Local GGUF model management (add, rename, enable/disable, delete, vision projector upload/remove)
- Local embedding model search/add and visibility toggle
- Bulk delete all chats

Key flows:
- Load profile from cached auth store, then refresh live
- Manage OpenRouter keys and selected model
- Add local models and configure vision projectors
- Search Hugging Face for embedding models and add them locally

```mermaid
sequenceDiagram
participant U as "User"
participant S as "settings.js"
participant A as "api.js"
participant PB as "PocketBase"
participant FA as "FastAPI"
U->>S : Open Settings
S->>A : getProfile()
A->>PB : authRefresh / users.getOne
PB-->>A : record
A-->>S : normalized user
S->>S : Fill profile form
U->>S : Submit profile
S->>A : updateProfile(fields)
A->>PB : users.update
PB-->>A : updated
A-->>S : saved
U->>S : Add local model / mmproj
S->>A : addLocalModel / uploadMmproj
A->>FA : POST /settings/models/local*
FA-->>A : result
A-->>S : success
```

**Diagram sources**
- [settings.html:10-200](file://pb_public/settings.html#L10-L200)
- [settings.js:86-128](file://pb_public/js/settings.js#L86-L128)
- [settings.js:130-185](file://pb_public/js/settings.js#L130-L185)
- [settings.js:403-427](file://pb_public/js/settings.js#L403-L427)
- [settings.js:587-611](file://pb_public/js/settings.js#L587-L611)
- [settings.js:689-719](file://pb_public/js/settings.js#L689-L719)

**Section sources**
- [settings.html:1-200](file://pb_public/settings.html#L1-L200)
- [settings.js:1-725](file://pb_public/js/settings.js#L1-L725)

## Dependency Analysis
- Pages depend on:
  - `vendor/pocketbase.umd.js` for PocketBase SDK
  - `app-config.js` for runtime config (e.g., AI_SERVICE_URL)
  - `js/api.js` for shared API surface
  - Page-specific JS controllers
  - `css/style.css` for global styles

- Controllers depend on:
  - `App.*` methods from `api.js`
  - DOM elements by id
  - Browser APIs: fetch, FileReader, AbortController, localStorage, clipboard

```mermaid
graph LR
CHATHTML["chat.html"] --> CHATJS["chat.js"]
KBHTML["knowledge.html"] --> KBJS["knowledge.js"]
SETHTML["settings.html"] --> SETJS["settings.js"]
CHATJS --> API["api.js"]
KBJS --> API
SETJS --> API
API --> PBSDK["PocketBase SDK"]
API --> FA["FastAPI Sidecar"]
```

**Diagram sources**
- [chat.html:94-97](file://pb_public/chat.html#L94-L97)
- [knowledge.html:116-119](file://pb_public/knowledge.html#L116-L119)
- [settings.html:194-197](file://pb_public/settings.html#L194-L197)
- [api.js:1-10](file://pb_public/js/api.js#L1-L10)

**Section sources**
- [chat.html:1-100](file://pb_public/chat.html#L1-L100)
- [knowledge.html:1-122](file://pb_public/knowledge.html#L1-L122)
- [settings.html:1-200](file://pb_public/settings.html#L1-L200)
- [api.js:1-838](file://pb_public/js/api.js#L1-L838)

## Performance Considerations
- Streaming chat avoids long blocking requests and provides immediate feedback.
- History loading filters by user and session to reduce payload size.
- Knowledge base listing groups documents by company/topic to minimize UI complexity.
- Image attachments are validated client-side for type and size to prevent large uploads.
- Sidebar collapse state is persisted in localStorage to avoid repeated layout work.
- Avoid unnecessary re-renders by updating bubble text in place during streaming.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Unauthenticated access: Users are redirected to login automatically. Ensure `authStore.isValid` is true before accessing protected pages.
- No models available: Enable Online Models or add a local GGUF in Settings; the chat model selector will show a hint when none are enabled.
- RAG not working: Ensure both Company and Topic are selected when RAG is toggled on; verify knowledge bases exist for the current company.
- Embedding chunks missing: If documents are visible but chunk count is zero, ensure the embeddings collection List/View rule allows the current user’s company.
- Streaming errors: Check network connectivity and FastAPI availability; partial content may be shown before error banner.
- Profile save failures: Confirm required fields (full name, email) and password rules; old password is required when changing password.

**Section sources**
- [api.js:26-38](file://pb_public/js/api.js#L26-L38)
- [api.js:103-131](file://pb_public/js/api.js#L103-L131)
- [api.js:259-361](file://pb_public/js/api.js#L259-L361)
- [knowledge.js:148-158](file://pb_public/js/knowledge.js#L148-L158)
- [settings.js:130-185](file://pb_public/js/settings.js#L130-L185)

## Conclusion
The frontend is a modular, accessible, and responsive application built around a shared API layer. It integrates PocketBase for identity and chat history, and a FastAPI sidecar for AI features. The code emphasizes clear separation of concerns, robust error handling, and user-friendly interactions such as streaming, image attachment, and export utilities.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Styling Guidelines and CSS Organization
- Use CSS custom properties for colors, spacing, and radii to maintain consistency.
- Reuse button, input, and banner classes for consistent UX.
- Layout relies on flexbox and grid; responsive breakpoints adjust sidebar and forms.
- Keep hidden utility class usage minimal and purposeful.

**Section sources**
- [style.css:1-1002](file://pb_public/css/style.css#L1-L1002)

### Accessibility Compliance
- All interactive elements have descriptive labels or aria attributes where needed.
- Forms use explicit labels and appropriate input types.
- Status messages use semantic banner classes for visual distinction.
- Keyboard navigation works for primary actions; Enter submits messages.

**Section sources**
- [chat.html:10-99](file://pb_public/chat.html#L10-L99)
- [knowledge.html:10-122](file://pb_public/knowledge.html#L10-L122)
- [settings.html:10-200](file://pb_public/settings.html#L10-L200)

### Usage Examples and Integration Patterns
- Authentication: Call `App.requireAuth()` at page start to enforce login.
- Chat: Use `App.streamMessage(sessionId, message, sessionName, options)` with `onDelta` to render incremental text.
- RAG: Before sending, call `App.retrieveContext(query, {company, topic})` and display returned hits.
- Knowledge: Build embeddings with `App.buildKnowledgeBase(formData)` and refresh lists afterward.
- Settings: Update profile with `App.updateProfile(fields)` and manage models via `App.addLocalModel`, `App.uploadMmproj`, and related setters.

**Section sources**
- [api.js:259-361](file://pb_public/js/api.js#L259-L361)
- [api.js:501-525](file://pb_public/js/api.js#L501-L525)
- [api.js:751-784](file://pb_public/js/api.js#L751-L784)
- [chat.js:767-885](file://pb_public/js/chat.js#L767-L885)
- [knowledge.js:249-304](file://pb_public/js/knowledge.js#L249-L304)
- [settings.js:130-185](file://pb_public/js/settings.js#L130-L185)
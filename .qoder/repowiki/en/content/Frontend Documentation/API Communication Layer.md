# API Communication Layer

<cite>
**Referenced Files in This Document**
- [api.js](file://pb_public/js/api.js)
- [chat.js](file://pb_public/js/chat.js)
- [main.py](file://FastAPI_services/main.py)
- [README.md](file://README.md)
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

The API communication layer connects the PocketBase web application to two backend systems:

- **PocketBase** for authentication, chat history, user profiles, and knowledge-base document metadata.
- **FastAPI** for AI chat, retrieval, model settings, and knowledge-base ingestion.

The browser-side entry point is `pb_public/js/api.js`. It exposes a global `App` object that other pages use to call both PocketBase and FastAPI endpoints. The FastAPI service under `FastAPI_services/main.py` implements the server-side routes, request validation, authentication context, streaming responses, and integration with OpenRouter, local models, and PocketBase collections.

This document explains how requests are built, authenticated, sent, parsed, streamed, and handled when errors occur. It also maps frontend methods to backend routes and provides guidance for debugging, performance tuning, and safe extension.

## Project Structure

The relevant parts of the project are:

| Area | Role |
|---|---|
| `pb_public/js/api.js` | Shared API wrapper for PocketBase and FastAPI. Exposes `App` for login, chat, settings, and knowledge-base operations. |
| `pb_public/js/chat.js` | Chat UI logic. Calls `App.sendMessage`, `App.streamMessage`, `App.retrieveContext`, and related helpers. |
| `FastAPI_services/main.py` | FastAPI application. Defines `/chat`, `/v1/chat/completions`, `/retrieve`, `/build`, model and settings routes, and streaming SSE handling. |
| `README.md` | High-level architecture, configuration, route table, and troubleshooting notes. |

```mermaid
graph TB
Browser["Browser UI<br/>chat.js"] --> ApiJs["Shared API wrapper<br/>api.js"]
ApiJs --> PocketBase["PocketBase<br/>users, chathistory, documents, embeddings"]
ApiJs --> FastAPI["FastAPI sidecar<br/>/chat, /v1/chat/completions, /retrieve, /build"]
FastAPI --> OpenRouter["OpenRouter API"]
FastAPI --> LocalLLM["Local llama-server"]
FastAPI --> Embeddings["Sentence Transformers"]
FastAPI --> PBData["PocketBase collections"]
```

**Diagram sources**
- [api.js:10-24](file://pb_public/js/api.js#L10-L24)
- [api.js:103-131](file://pb_public/js/api.js#L103-L131)
- [api.js:215-361](file://pb_public/js/api.js#L215-L361)
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)
- [main.py:358-471](file://FastAPI_services/main.py#L358-L471)
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)

**Section sources**
- [api.js:1-24](file://pb_public/js/api.js#L1-L24)
- [main.py:1-13](file://FastAPI_services/main.py#L1-L13)
- [README.md:68-122](file://README.md#L68-L122)

## Core Components

### Shared API wrapper

The shared wrapper initializes a PocketBase client and computes the FastAPI URL. It then exposes helper functions for authentication, error formatting, session management, and all AI-related calls.

Key responsibilities:

- Resolve `AI_SERVICE_URL` from `window.AI_SERVICE_URL` or derive it from the page origin.
- Read the PocketBase JWT from `pb.authStore.token`.
- Attach an `Authorization: Bearer <token>` header to every FastAPI call.
- Parse JSON responses or wrap non-JSON text into a `detail` field.
- Throw structured errors with `status`, `detail`, and `response` fields.
- Stream Server-Sent Events for real-time chat replies.

```mermaid
flowchart TD
Start(["Call App method"]) --> AuthCheck{"Authenticated?"}
AuthCheck --> |No| Redirect["Redirect to index.html"]
AuthCheck --> |Yes| BuildHeaders["Build headers with Authorization Bearer token"]
BuildHeaders --> ChooseEndpoint{"PocketBase or FastAPI?"}
ChooseEndpoint --> |PocketBase| PBCall["Use PocketBase SDK"]
ChooseEndpoint --> |FastAPI| FetchCall["Use fetch(AI_SERVICE_URL + path)"]
FetchCall --> ParseResponse["Parse JSON or wrap text as detail"]
ParseResponse --> StatusOK{"res.ok?"}
StatusOK --> |No| ThrowError["Throw Error with status, detail, response"]
StatusOK --> |Yes| ReturnData["Return parsed data"]
```

**Diagram sources**
- [api.js:26-32](file://pb_public/js/api.js#L26-L32)
- [api.js:94-101](file://pb_public/js/api.js#L94-L101)
- [api.js:103-131](file://pb_public/js/api.js#L103-L131)

**Section sources**
- [api.js:10-24](file://pb_public/js/api.js#L10-L24)
- [api.js:26-32](file://pb_public/js/api.js#L26-L32)
- [api.js:73-84](file://pb_public/js/api.js#L73-L84)
- [api.js:94-101](file://pb_public/js/api.js#L94-L101)
- [api.js:103-131](file://pb_public/js/api.js#L103-L131)

### Authentication and token injection

Authentication is managed by PocketBase. The browser keeps a JWT in `pb.authStore`. Every FastAPI request uses `authHeaders()` to copy existing headers and add `Authorization: Bearer <token>` when available.

Important behaviors:

- If no token exists, `requireAuth()` redirects to the login page.
- `currentUserId()` returns the authenticated record ID.
- `currentUserLabel()` returns a display name derived from `fullname`, `email`, or `id`.
- `logout()` clears the auth store and redirects.

```mermaid
sequenceDiagram
participant Page as "Chat page"
participant Api as "api.js"
participant PB as "PocketBase"
participant FastAPI as "FastAPI"
Page->>Api : requireAuth()
Api->>PB : read pb.authStore
PB-->>Api : token and record
Api->>Page : redirect if invalid
Page->>Api : sendMessage(...)
Api->>Api : authHeaders()
Api->>FastAPI : POST /chat with Authorization Bearer
FastAPI-->>Api : reply or error
Api-->>Page : reply or errorMessage(err)
```

**Diagram sources**
- [api.js:26-32](file://pb_public/js/api.js#L26-L32)
- [api.js:40-55](file://pb_public/js/api.js#L40-L55)
- [api.js:94-101](file://pb_public/js/api.js#L94-L101)
- [api.js:215-242](file://pb_public/js/api.js#L215-L242)

**Section sources**
- [api.js:26-32](file://pb_public/js/api.js#L26-L32)
- [api.js:40-55](file://pb_public/js/api.js#L40-L55)
- [api.js:94-101](file://pb_public/js/api.js#L94-L101)

### Request and response handling

The central HTTP helper is `aiFetch(path, options)`. It:

1. Merges caller-provided headers with the current authorization header.
2. Calls `fetch(AI_SERVICE_URL + path)`.
3. Reads the full response as text.
4. Attempts to parse JSON; otherwise wraps raw text as `{ detail: text }`.
5. Throws an error when `res.ok` is false.
6. Returns parsed JSON on success.

Non-streaming FastAPI wrappers include:

- `sendMessage(sessionId, message, sessionName, options)` → `POST /chat`
- `retrieveContext(query, options)` → `POST /retrieve`
- `buildKnowledgeBase(formData)` → `POST /build`
- Settings and model endpoints such as `listChatModels`, `getSettingsModels`, `addOpenRouterKey`, `saveOpenRouterModel`, `addLocalModel`, and others.

**Section sources**
- [api.js:103-131](file://pb_public/js/api.js#L103-L131)
- [api.js:215-242](file://pb_public/js/api.js#L215-L242)
- [api.js:363-525](file://pb_public/js/api.js#L363-L525)

### Streaming response handling

Streaming is implemented by `streamMessage(sessionId, message, sessionName, options)`. It targets the OpenAI-compatible endpoint `/v1/chat/completions` and reads a Server-Sent Events stream.

Processing steps:

- Build a completion body with messages, `stream: true`, session metadata, RAG flags, provider selection, and optional image content.
- Send the request with `authHeaders({ "Content-Type": "application/json" })`.
- Check `res.ok`; if not, parse error text and throw.
- Use `res.body.getReader()` and `TextDecoder` to accumulate chunks.
- Split input by double newlines, extract lines starting with `data:`, skip `[DONE]`, and parse each JSON block.
- Accumulate `choices[0].delta.content` into a growing string.
- Call `opts.onDelta(full)` after each delta so the UI can update incrementally.
- Return the complete assembled text.

```mermaid
sequenceDiagram
participant ChatUI as "chat.js"
participant Api as "api.js"
participant FastAPI as "FastAPI"
ChatUI->>Api : streamMessage(sessionId, message, options)
Api->>FastAPI : POST /v1/chat/completions with Authorization Bearer
FastAPI-->>Api : SSE stream of data : { choices[0].delta.content }
loop For each chunk
Api->>Api : decode, split blocks, parse data lines
Api->>ChatUI : onDelta(fullTextSoFar)
end
FastAPI-->>Api : stream ends
Api-->>ChatUI : final full text
```

**Diagram sources**
- [api.js:259-361](file://pb_public/js/api.js#L259-L361)

**Section sources**
- [api.js:259-361](file://pb_public/js/api.js#L259-L361)

### API endpoint abstraction

The module abstracts FastAPI endpoints behind named functions. Each function builds a typed body, sets appropriate headers, and delegates to `aiFetch` or a direct `fetch` call.

| Frontend method | Backend path | Method | Purpose |
|---|---|---|---|
| `sendMessage` | `/chat` | POST | Non-streaming chat reply. |
| `streamMessage` | `/v1/chat/completions` | POST | Streaming chat using SSE. |
| `retrieveContext` | `/retrieve` | POST | RAG retrieval with company/topic filtering. |
| `buildKnowledgeBase` | `/build` | POST | Ingest file into documents and embeddings. |
| `listChatModels` | `/models` | GET | List configured chat models. |
| `getSettingsModels` | `/settings/models` | GET | Get online/local model settings. |
| `addOpenRouterKey` | `/settings/openrouter` | POST | Add and activate an OpenRouter key. |
| `setOpenRouterKeyActive` | `/settings/openrouter/{keyId}/active` | POST | Toggle key activation. |
| `deleteOpenRouterKey` | `/settings/openrouter/{keyId}` | DELETE | Remove an OpenRouter key. |
| `getOpenRouterModel` | `/settings/openrouter/model` | GET | Read active chat model. |
| `saveOpenRouterModel` | `/settings/openrouter/model` | PUT | Save chat or embedding model id. |
| `getLocalEmbeddingModel` | `/settings/local-embedding` | GET | Read local embedding model info. |
| `searchLocalEmbeddingModels` | `/settings/local-embedding/search` | GET | Search Hugging Face sentence-transformer models. |
| `addLocalEmbeddingModel` | `/settings/local-embedding` | POST | Add a local embedding model. |
| `setLocalEmbeddingEnabled` | `/settings/local-embedding` | PATCH | Enable or disable a local embedding model. |
| `deleteLocalEmbeddingModel` | `/settings/local-embedding` | DELETE | Remove a local embedding model. |
| `addLocalModel` | `/settings/models/local` | POST | Upload a GGUF model. |
| `updateLocalModel` | `/settings/models/local/{modelId}` | PATCH | Update display name or enabled flag. |
| `deleteLocalModel` | `/settings/models/local/{modelId}` | DELETE | Remove a local model. |
| `uploadMmproj` | `/settings/models/local/{modelId}/mmproj` | POST | Upload vision projector. |
| `clearMmproj` | `/settings/models/local/{modelId}/mmproj` | DELETE | Remove vision projector. |

**Section sources**
- [api.js:215-242](file://pb_public/js/api.js#L215-L242)
- [api.js:363-525](file://pb_public/js/api.js#L363-L525)
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [main.py:548-800](file://FastAPI_services/main.py#L548-L800)

### Integration with FastAPI backend services

FastAPI defines Pydantic request and response models and enforces type validation before business logic runs. The main chat-related models are:

- `ChatRequest`: session, message, optional RAG flags, company/topic, top-k, provider, and local model id.
- `ChatResponse`: single `reply` string.
- `CompletionRequest`: messages array, stream flag, session metadata, RAG flags, provider, and local model id.
- `RetrieveRequest` and `RetrieveResponse`: query, company/topic, top-k, context string, and hit list.

Provider selection is handled by `_make_chat_llm(provider, local_model_id)`:

- `online` uses OpenRouter unless disabled in settings.
- `local` validates the model catalog, checks enabled state, resolves the GGUF file, optionally loads an mmproj, and starts or reuses the llama runtime.
- Invalid inputs return `400 Bad Request`.
- Missing files or failed local model startup return `404 Not Found` or `502 Bad Gateway`.

CORS is configured from `POCKETBASE_URL` and optional `CORS_ORIGINS`. Only the configured origin and its loopback aliases are allowed.

**Section sources**
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [main.py:358-471](file://FastAPI_services/main.py#L358-L471)
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)

### Error code mapping

Errors flow from FastAPI to the browser through HTTP status codes and structured bodies.

| Condition | FastAPI behavior | Browser behavior |
|---|---|---|
| Missing or invalid request body | Pydantic raises `422 Unprocessable Entity` | `aiFetch` reads text, wraps it as `detail`, throws `Error` with `status` and `detail`. |
| Invalid provider or missing required field | Raises `HTTPException(400)` | Thrown as `Error.status === 400` with `detail`. |
| Local model not found | Raises `HTTPException(404)` | Thrown as `Error.status === 404`. |
| Local model startup failure | Raises `HTTPException(502)` | Thrown as `Error.status === 502`. |
| Network or CORS failure | `fetch` rejects or returns non-OK response | `aiFetch` throws with `status` and `detail`. |
| Stream error from server | SSE payload contains `error` | `streamMessage` throws with `partial` text accumulated so far. |

The browser helper `errorMessage(err)` prefers `err.response.message`, then `err.detail`, then `err.message`, and finally falls back to `String(err)`.

**Section sources**
- [api.js:73-84](file://pb_public/js/api.js#L73-L84)
- [api.js:103-131](file://pb_public/js/api.js#L103-L131)
- [api.js:297-309](file://pb_public/js/api.js#L297-L309)
- [api.js:342-346](file://pb_public/js/api.js#L342-L346)
- [main.py:173-180](file://FastAPI_services/main.py#L173-L180)
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)

### Retry mechanisms and timeout configurations

The current implementation does not implement automatic retry or exponential backoff. Requests rely on native browser behavior:

- `aiFetch` performs one `fetch` call per request.
- `streamMessage` supports cancellation through `options.signal`, which allows the UI to abort an ongoing stream.
- No explicit `timeout` option is passed to `fetch`, so default browser timeouts apply.
- FastAPI external calls such as OpenRouter and Hugging Face searches use `requests` with `timeout=30`.

Recommended improvements:

- Add a small retry wrapper for transient network failures.
- Distinguish retryable errors (e.g., 502, 503, timeout) from client errors (e.g., 400, 401, 403).
- Add a configurable timeout for long-running chat and build operations.
- Surface partial results when a stream is interrupted.

**Section sources**
- [api.js:103-131](file://pb_public/js/api.js#L103-L131)
- [api.js:291-296](file://pb_public/js/api.js#L291-L296)
- [main.py:602-612](file://FastAPI_services/main.py#L602-L612)
- [main.py:710-724](file://FastAPI_services/main.py#L710-L724)

## Architecture Overview

The API layer follows a clear separation of concerns:

- The browser owns UI state and user interactions.
- `api.js` owns request construction, authentication, parsing, and error normalization.
- FastAPI owns business logic, provider selection, RAG, and external integrations.
- PocketBase stores users, chat history, documents, and embeddings.

```mermaid
graph TB
subgraph Browser
ChatJS["chat.js"]
ApiJS["api.js"]
PBSDK["PocketBase SDK"]
end
subgraph FastAPIService
Routes["FastAPI routes"]
Models["Pydantic models"]
Providers["Online and local providers"]
RAG["RAG and vector store"]
end
subgraph External
OpenRouter["OpenRouter"]
LlamaServer["llama-server"]
HF["Hugging Face"]
end
ChatJS --> ApiJS
ApiJS --> PBSDK
ApiJS --> Routes
Routes --> Models
Routes --> Providers
Routes --> RAG
Providers --> OpenRouter
Providers --> LlamaServer
RAG --> HF
Routes --> PBSDK
```

**Diagram sources**
- [api.js:10-24](file://pb_public/js/api.js#L10-L24)
- [api.js:103-131](file://pb_public/js/api.js#L103-L131)
- [api.js:215-361](file://pb_public/js/api.js#L215-L361)
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [main.py:358-471](file://FastAPI_services/main.py#L358-L471)

## Detailed Component Analysis

### api.js module structure

The module is organized into four logical groups:

1. **Initialization and environment**
   - PocketBase instance creation.
   - `AI_SERVICE_URL` resolution.
   - Auth helpers.

2. **Shared utilities**
   - Banner helpers.
   - Error formatter.
   - Session ID generator.
   - Header builder.

3. **PocketBase helpers**
   - Session listing, loading, clearing, renaming, and deletion.
   - Profile reading and updating.
   - Knowledge-base browsing scoped by company.

4. **FastAPI wrappers**
   - Chat, streaming chat, retrieval, build.
   - Model and settings endpoints.
   - Local and online embedding endpoints.

```mermaid
classDiagram
class App {
+pb
+AI_SERVICE_URL
+requireAuth()
+currentUserId()
+currentUserLabel()
+logout()
+sendMessage(...)
+streamMessage(...)
+retrieveContext(...)
+buildKnowledgeBase(...)
+listChatModels()
+getSettingsModels()
+getProfile()
+updateProfile(fields)
}
class AiFetch {
+aiFetch(path, options)
+authHeaders(extra)
+errorMessage(err)
}
class ChatFlow {
+sendMessage(...)
+streamMessage(...)
+retrieveContext(...)
}
class SettingsFlow {
+listChatModels()
+getSettingsModels()
+addOpenRouterKey(...)
+saveOpenRouterModel(...)
+addLocalModel(...)
+updateLocalModel(...)
}
App --> AiFetch : "uses"
App --> ChatFlow : "exposes"
App --> SettingsFlow : "exposes"
```

**Diagram sources**
- [api.js:10-24](file://pb_public/js/api.js#L10-L24)
- [api.js:73-131](file://pb_public/js/api.js#L73-L131)
- [api.js:215-361](file://pb_public/js/api.js#L215-L361)
- [api.js:363-525](file://pb_public/js/api.js#L363-L525)
- [api.js:698-784](file://pb_public/js/api.js#L698-L784)

**Section sources**
- [api.js:1-24](file://pb_public/js/api.js#L1-L24)
- [api.js:73-131](file://pb_public/js/api.js#L73-L131)
- [api.js:215-361](file://pb_public/js/api.js#L215-L361)
- [api.js:363-525](file://pb_public/js/api.js#L363-L525)
- [api.js:698-784](file://pb_public/js/api.js#L698-L784)
- [api.js:786-838](file://pb_public/js/api.js#L786-L838)

### chat.js integration

`chat.js` consumes the `App` API to render sessions, load models, attach images, enable RAG, send messages, and display streaming replies.

Key integration points:

- `loadChatModels()` calls `App.listChatModels()` and renders the model selector.
- `sendTurn(...)` validates RAG selection, parses the selected model, optionally calls `App.retrieveContext(...)`, and then sends the message.
- Image attachment is validated for type and size, converted to a data URL, and passed through `streamMessage` as an image content part.
- Errors are shown through `appendMessage("error", ...)` using `App.errorMessage(err)`.

```mermaid
flowchart TD
UserInput["User types message"] --> Validate["Validate session, model, and RAG"]
Validate --> RAGToggle{"RAG enabled?"}
RAGToggle --> |Yes| Retrieve["App.retrieveContext(company, topic)"]
RAGToggle --> |No| SkipRetrieve["Skip retrieve"]
Retrieve --> ShowSources["Show retrieved chunks"]
SkipRetrieve --> HideSources["Hide sources"]
ShowSources --> Send["App.streamMessage or App.sendMessage"]
HideSources --> Send
Send --> StreamOrReply["Stream deltas or receive reply"]
StreamOrReply --> Render["Render assistant bubble"]
```

**Diagram sources**
- [chat.js:341-355](file://pb_public/js/chat.js#L341-L355)
- [chat.js:767-800](file://pb_public/js/chat.js#L767-L800)
- [chat.js:784-796](file://pb_public/js/chat.js#L784-L796)

**Section sources**
- [chat.js:341-355](file://pb_public/js/chat.js#L341-L355)
- [chat.js:767-800](file://pb_public/js/chat.js#L767-L800)

### FastAPI route analysis

FastAPI routes validate inputs, enforce company access where needed, select providers, and return structured responses.

Important patterns:

- `Depends(get_auth_context)` extracts the authenticated PocketBase user.
- `_require_company_access(auth, company)` enforces tenant isolation for knowledge-base operations.
- `_make_chat_llm(provider, local_model_id)` selects OpenRouter or local llama-server.
- `_sse(payload)` formats Server-Sent Events.
- `/health` provides liveness without authentication.
- `/v1/models` and `/models` expose the chat model catalog.
- `/settings/*` manages OpenRouter keys, models, and local embedding models.

```mermaid
flowchart TD
Request["Incoming FastAPI request"] --> Validate["Pydantic model validation"]
Validate --> Auth["Extract AuthContext"]
Auth --> CompanyCheck{"Company-scoped route?"}
CompanyCheck --> |Yes| RequireCompany["_require_company_access"]
CompanyCheck --> |No| ProviderSelect["Select provider"]
RequireCompany --> ProviderSelect
ProviderSelect --> Online{"provider == 'online'?"}
Online --> |Yes| OpenRouterClient["OpenRouterClient"]
Online --> |No| LocalClient["Local model validation and runtime"]
OpenRouterClient --> Response["Structured response or SSE"]
LocalClient --> Response
```

**Diagram sources**
- [main.py:329-352](file://FastAPI_services/main.py#L329-L352)
- [main.py:358-471](file://FastAPI_services/main.py#L358-L471)
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [main.py:548-800](file://FastAPI_services/main.py#L548-L800)

**Section sources**
- [main.py:329-352](file://FastAPI_services/main.py#L329-L352)
- [main.py:358-471](file://FastAPI_services/main.py#L358-L471)
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [main.py:548-800](file://FastAPI_services/main.py#L548-L800)

## Dependency Analysis

The API layer has three main dependency directions:

1. **Frontend to PocketBase**
   - Used for authentication, chat history, user profile, documents, and embeddings.
   - Handled directly through the PocketBase SDK.

2. **Frontend to FastAPI**
   - Used for chat, streaming chat, retrieval, build, and settings.
   - All calls go through `aiFetch` or direct `fetch` with `Authorization: Bearer`.

3. **FastAPI to external services**
   - OpenRouter for online chat and embeddings.
   - llama-server for local GGUF chat.
   - Hugging Face for embedding model search.
   - PocketBase collections for RAG storage.

```mermaid
graph LR
ApiJS["api.js"] --> PB["PocketBase SDK"]
ApiJS --> FastAPI["FastAPI routes"]
FastAPI --> OpenRouter["OpenRouter"]
FastAPI --> Llama["llama-runtime"]
FastAPI --> HF["Hugging Face"]
FastAPI --> Collections["documents, embeddings"]
```

**Diagram sources**
- [api.js:10-24](file://pb_public/js/api.js#L10-L24)
- [api.js:103-131](file://pb_public/js/api.js#L103-L131)
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [main.py:602-612](file://FastAPI_services/main.py#L602-L612)
- [main.py:710-724](file://FastAPI_services/main.py#L710-L724)

**Section sources**
- [api.js:103-131](file://pb_public/js/api.js#L103-L131)
- [main.py:187-298](file://FastAPI_services/main.py#L187-L298)
- [main.py:602-612](file://FastAPI_services/main.py#L602-L612)
- [main.py:710-724](file://FastAPI_services/main.py#L710-L724)

## Performance Considerations

### Caching strategies

- Static assets are served with `Cache-Control: no-store` except for `/api/` and `/_/`. This prevents stale UI from being cached when multiple apps share an address.
- The browser caches the PocketBase auth token in memory and the selected model in `localStorage`.
- FastAPI reads prompts from `prompts.json` per request rather than caching them globally.
- There is no application-level HTTP cache for chat or retrieval responses.

Recommendations:

- Cache model lists and settings for a short TTL.
- Avoid caching chat responses because they depend on session, RAG context, and provider state.
- Consider debouncing repeated RAG retrievals for identical queries within a session.

### Streaming efficiency

- Streaming avoids waiting for the full response, improving perceived latency.
- The browser accumulates tokens and updates the UI incrementally.
- Large images are validated client-side before upload to avoid unnecessary network usage.

### Timeouts and retries

- No automatic retry is implemented.
- No explicit `fetch` timeout is set.
- External FastAPI calls have `timeout=30` for OpenRouter and Hugging Face.
- Long-running operations should consider adding a visible timeout and cancellation UI.

### Memory and CPU considerations

- Streaming buffers the full response in memory.
- Image OCR and embedding generation run on the FastAPI process.
- Local models may consume significant CPU and RAM.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide

### Common API errors

| Symptom | Likely cause | Where to check |
|---|---|---|
| `Invalid login credentials` at admin URL | Logged into PocketBase Admin instead of the chat app | README URLs section |
| `Your user profile has no company set` | Missing `company` field in user profile | `api.js` profile and KB functions |
| `You can only access knowledge bases for your own company` | Company mismatch between user and document | FastAPI `_require_company_access` |
| `OPENROUTER_API_KEY is not set` | No active OpenRouter key | FastAPI `_require_api_key` |
| `Could not reach OpenRouter` | Network or API key issue | FastAPI model validation |
| `Streaming is not available in this browser` | Missing `ReadableStream` support | `streamMessage` |
| Delete returns “resource wasn't found” | PocketBase delete rule denies access | README PocketBase rules section |

### Debugging techniques

1. Open the browser DevTools Network tab and inspect `AI_SERVICE_URL`.
2. Confirm the `Authorization: Bearer` header is present.
3. Check FastAPI logs for `HTTPException` details.
4. Verify CORS origins match `POCKETBASE_URL`.
5. Test `/health` without authentication.
6. Compare `App.errorMessage(err)` output with the raw `err.detail`.
7. For streaming issues, inspect SSE `data:` lines and confirm `[DONE]` termination.

**Section sources**
- [api.js:73-84](file://pb_public/js/api.js#L73-L84)
- [api.js:297-312](file://pb_public/js/api.js#L297-L312)
- [main.py:173-180](file://FastAPI_services/main.py#L173-L180)
- [main.py:329-352](file://FastAPI_services/main.py#L329-L352)
- [README.md:488-501](file://README.md#L488-L501)
- [README.md:397-410](file://README.md#L397-L410)

## Conclusion

The API communication layer cleanly separates browser concerns, PocketBase persistence, and FastAPI AI logic. `api.js` provides a consistent interface for authentication, request building, error normalization, and streaming. FastAPI enforces types, tenant isolation, provider selection, and structured error responses.

For production use, consider adding retry logic, explicit timeouts, response caching for stable metadata, and richer telemetry for streaming interruptions. The current design is already well suited for incremental improvement because most behavior is centralized in `api.js` and FastAPI route handlers.

[No sources needed since this section summarizes without analyzing specific files]
# Authentication & Session Management

<cite>
**Referenced Files in This Document**
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [deps.py](file://FastAPI_services/deps.py)
- [main.py](file://FastAPI_services/main.py)
- [api.js](file://pb_public/js/api.js)
- [login.js](file://pb_public/js/login.js)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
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
This document explains authentication and session management for the application. It covers:
- JWT-based user authentication through PocketBase
- Token validation and refresh on the FastAPI sidecar
- Company-based access control for multi-tenant isolation
- User profile management
- The `PocketBaseClient` wrapper and its CRUD operations for users and chat sessions
- Session ID generation and secure data isolation between companies
- Login/logout workflows, middleware integration, and production security considerations

The system has two runtime components:
- PocketBase serves the web UI, authenticates users, and stores `users`, `chathistory`, `documents`, and `embeddings`.
- FastAPI is an AI sidecar that validates the browser’s PocketBase JWT, performs chat/retrieval/knowledge-base work, and calls PocketBase as the authenticated user.

## Project Structure
Authentication and session-related code spans three layers:
- Browser layer: PocketBase JS SDK login, token forwarding to FastAPI, and client-side session handling.
- FastAPI layer: Bearer token extraction, token refresh via PocketBase, company access checks, and request routing.
- Persistence layer: `PocketBaseClient` wraps PocketBase SDK calls for auth, chat history, documents, and embeddings.

```mermaid
graph TB
Browser["Browser<br/>PocketBase JS SDK"] --> PB["PocketBase<br/>Auth + Collections"]
Browser --> API["FastAPI Sidecar<br/>Bearer JWT + Routes"]
API --> PB
API --> LLM["LLM Providers<br/>OpenRouter / llama-server"]
```

**Diagram sources**
- [api.js:1-131](file://pb_public/js/api.js#L1-L131)
- [deps.py:24-60](file://FastAPI_services/deps.py#L24-L60)
- [main.py:950-1153](file://FastAPI_services/main.py#L950-L1153)
- [pocketbase_client.py:43-137](file://FastAPI_services/src/pocketbase_client.py#L43-L137)

**Section sources**
- [README.md:68-122](file://README.md#L68-L122)
- [api.js:1-131](file://pb_public/js/api.js#L1-L131)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)

## Core Components
- `PocketBaseClient`: Python wrapper around the PocketBase SDK. Handles login, token-based authentication, logout, user creation, and chat/document/embedding persistence.
- `AuthContext` and `get_auth_context`: FastAPI dependency that extracts the `Authorization: Bearer <token>` header, validates it with PocketBase, and returns a ready-to-use authenticated client plus user metadata.
- Browser helpers in `api.js`: Create/refresh tokens, attach them to requests, manage chat sessions, and call FastAPI endpoints.
- `ChatSession`: Manages session lifecycle, including creating new sessions, continuing existing ones, and persisting turns.

Key responsibilities:
- Authentication: password login (browser), token refresh (FastAPI).
- Authorization: enforce per-user and per-company scoping.
- Sessions: generate IDs, load/save history, list sessions, clear/delete.
- Profile: read/update user fields including company.

**Section sources**
- [pocketbase_client.py:43-223](file://FastAPI_services/src/pocketbase_client.py#L43-L223)
- [deps.py:15-61](file://FastAPI_services/deps.py#L15-L61)
- [api.js:26-131](file://pb_public/js/api.js#L26-L131)
- [chat_session.py:85-107](file://FastAPI_services/src/chat_session.py#L85-L107)

## Architecture Overview
The authentication flow uses PocketBase’s JWT. The browser logs in directly against PocketBase and forwards the resulting token to FastAPI. FastAPI validates the token by refreshing it through PocketBase, then enforces business rules such as company access before calling storage or LLM services.

```mermaid
sequenceDiagram
participant U as "User"
participant B as "Browser<br/>PocketBase JS SDK"
participant PB as "PocketBase"
participant F as "FastAPI<br/>get_auth_context"
participant S as "PocketBaseClient"
U->>B : Enter email/password
B->>PB : authWithPassword()
PB-->>B : JWT + record
B->>F : POST /v1/chat/completions with Authorization : Bearer <JWT>
F->>S : authenticate_with_token(JWT)
S->>PB : auth_refresh()
PB-->>S : refreshed record
S-->>F : user dict
F->>F : _require_company_access(...)
F->>PB : CRUD as authenticated user
PB-->>F : scoped results
F-->>B : response or streamed SSE
```

**Diagram sources**
- [login.js:27-50](file://pb_public/js/login.js#L27-L50)
- [api.js:94-131](file://pb_public/js/api.js#L94-L131)
- [deps.py:24-60](file://FastAPI_services/deps.py#L24-L60)
- [pocketbase_client.py:97-137](file://FastAPI_services/src/pocketbase_client.py#L97-L137)
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)

## Detailed Component Analysis

### PocketBaseClient Wrapper
`PocketBaseClient` centralizes all PocketBase interactions. It provides:
- Authentication: `login`, `authenticate_with_token`, `logout`, `is_logged_in`, `get_user`.
- Chat sessions: `create_session_id`, `save_message`, `load_chat_history`, `list_sessions`, `get_session_name`, `delete_session`, `clear_history`.
- Knowledge base: `create_document`, `mark_document_processed`, `list_documents`, embedding persistence and retrieval helpers.
- Internal helpers: `_build_scope_filter`, `_describe_error`, `_record_to_dict`.

Important behaviors:
- Token-based auth installs the token into the SDK’s auth store and refreshes it to validate and cache the user record.
- Errors are normalized into `AuthenticationError` or `PocketBaseClientError` with actionable messages, especially for 403 PocketBase API rule issues.
- Scoping filters combine user/company/topic constraints for documents and embeddings.

```mermaid
classDiagram
class PocketBaseClient {
-_base_url : str
-_client : PocketBase
-_auth_record : Optional[dict]
+__init__(base_url)
+login(email, password) dict
+authenticate_with_token(token) dict
+create_user(fullname, email, password, password_confirm, company?, role?, phone?) dict
+get_user() dict
+logout() void
+is_logged_in bool
+create_session_id() str
+save_message(user_id, session_id, role, message, session_name?) dict
+load_chat_history(user_id, session_id) list
+list_sessions(user_id) list
+get_session_name(user_id, session_id) str?
+delete_session(session_id) int
+clear_history(session_id) int
+create_document(user_id, company, topic, description?, title?, file_path?, processed?) dict
+mark_document_processed(document_id, processed) dict
+list_documents(user_id?, company?, topic?) list
+save_embeddings(rows) int
+load_embeddings(company?, topic?, user_id?) list
+list_embedding_metadata(company, topic) list
+delete_embeddings_for_document(document_id) int
-_build_scope_filter(user_id?, company?, topic?) str?
-_describe_error(exc, action, collection) str
-_record_to_dict(record) dict
}
```

**Diagram sources**
- [pocketbase_client.py:43-913](file://FastAPI_services/src/pocketbase_client.py#L43-L913)

**Section sources**
- [pocketbase_client.py:43-223](file://FastAPI_services/src/pocketbase_client.py#L43-L223)
- [pocketbase_client.py:227-449](file://FastAPI_services/src/pocketbase_client.py#L227-L449)
- [pocketbase_client.py:453-774](file://FastAPI_services/src/pocketbase_client.py#L453-L774)
- [pocketbase_client.py:779-913](file://FastAPI_services/src/pocketbase_client.py#L779-L913)

### FastAPI Authentication Middleware and Dependency
FastAPI does not implement its own JWT verification. Instead, it delegates to PocketBase:
- `get_auth_context` reads the `Authorization` header, ensures it is a valid `Bearer` token, constructs a `PocketBaseClient`, and calls `authenticate_with_token`.
- On success, it returns an `AuthContext` containing the authenticated client, user id, and user record.
- Invalid or missing tokens result in `401 Unauthorized`.

```mermaid
flowchart TD
Start(["Request"]) --> Extract["Extract Authorization header"]
Extract --> Valid{"Valid Bearer token?"}
Valid --> |No| Unauthorized["HTTP 401 Unauthorized"]
Valid --> |Yes| Refresh["PocketBaseClient.authenticate_with_token(token)"]
Refresh --> Success{"Refresh succeeded?"}
Success --> |No| Unauthorized
Success --> BuildCtx["Build AuthContext(pb, user_id, user)"]
BuildCtx --> Route["Route handler runs with AuthContext"]
```

**Diagram sources**
- [deps.py:24-60](file://FastAPI_services/deps.py#L24-L60)
- [pocketbase_client.py:97-137](file://FastAPI_services/src/pocketbase_client.py#L97-L137)

**Section sources**
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)

### Company-Based Access Control
Multi-tenant isolation is enforced at multiple levels:
- PocketBase API rules scope `chathistory` to the authenticated user and `documents`/`embeddings` to the authenticated user’s company.
- FastAPI adds an extra check for knowledge-base operations using `_require_company_access`, which compares the requested company with the authenticated user’s company.

```mermaid
flowchart TD
A["Incoming request with company"] --> B["_user_company(auth)"]
B --> C{"User has company set?"}
C --> |No| E400["HTTP 400: Update profile first"]
C --> |Yes| D{"Requested == user.company?"}
D --> |No| E403["HTTP 403: Only your company"]
D --> |Yes| Allow["Proceed with company-scoped queries"]
```

**Diagram sources**
- [main.py:329-352](file://FastAPI_services/main.py#L329-L352)
- [README.md:362-402](file://README.md#L362-L402)

**Section sources**
- [main.py:329-352](file://FastAPI_services/main.py#L329-L352)
- [README.md:362-402](file://README.md#L362-L402)

### User Registration and Profile Management
- Registration: The browser creates a user via PocketBase JS SDK. The backend also exposes `create_user` for server-side registration when needed.
- Profile: The browser can read and update the current user’s profile, including `fullname`, `email`, `company`, `role`, and `phone`. Updates keep the browser’s cached record in sync.

```mermaid
sequenceDiagram
participant UI as "Settings Page"
participant JS as "api.js"
participant PB as "PocketBase"
UI->>JS : updateProfile(fields)
JS->>PB : users.update(uid, payload)
PB-->>JS : updated record
JS->>JS : pb.authStore.save(token, updated)
JS-->>UI : success
```

**Diagram sources**
- [api.js:698-784](file://pb_public/js/api.js#L698-L784)
- [pocketbase_client.py:139-193](file://FastAPI_services/src/pocketbase_client.py#L139-L193)

**Section sources**
- [api.js:698-784](file://pb_public/js/api.js#L698-L784)
- [pocketbase_client.py:139-193](file://FastAPI_services/src/pocketbase_client.py#L139-L193)

### Session ID Generation and Persistence
- Session IDs are generated as `session_<uuid4>` strings. Both the browser and backend use this convention.
- Chat history is persisted per user and session. The backend loads history, appends assistant replies, and persists both user and assistant rows.

```mermaid
flowchart TD
New["Start new chat"] --> Gen["Generate session_id = 'session_<uuid>'"]
Gen --> StoreUser["Save user message row"]
StoreUser --> Stream["Stream assistant reply"]
Stream --> StoreAssistant["Save assistant message row"]
StoreAssistant --> End["Session persisted"]
```

**Diagram sources**
- [pocketbase_client.py:227-235](file://FastAPI_services/src/pocketbase_client.py#L227-L235)
- [api.js:86-92](file://pb_public/js/api.js#L86-L92)
- [main.py:985-1083](file://FastAPI_services/main.py#L985-L1083)

**Section sources**
- [pocketbase_client.py:227-235](file://FastAPI_services/src/pocketbase_client.py#L227-L235)
- [api.js:86-92](file://pb_public/js/api.js#L86-L92)
- [main.py:985-1083](file://FastAPI_services/main.py#L985-L1083)

### Login and Logout Workflows
- Login: The browser calls PocketBase `authWithPassword`, optionally refreshes to ensure the full record is available, then navigates to the chat page.
- Logout: The browser clears the PocketBase auth store and redirects to the sign-in page. Backend logout clears the SDK auth store and cached user record.

```mermaid
sequenceDiagram
participant User as "User"
participant Login as "login.js"
participant PB as "PocketBase"
participant Chat as "chat.html"
User->>Login : Submit credentials
Login->>PB : authWithPassword(email, password)
PB-->>Login : JWT + record
Login->>PB : authRefresh() (best-effort)
Login->>Chat : Redirect to chat page
User->>Chat : Click logout
Chat->>PB : authStore.clear()
Chat->>Login : Redirect to index.html
```

**Diagram sources**
- [login.js:27-50](file://pb_public/js/login.js#L27-L50)
- [api.js:52-55](file://pb_public/js/api.js#L52-L55)
- [pocketbase_client.py:208-217](file://FastAPI_services/src/pocketbase_client.py#L208-L217)

**Section sources**
- [login.js:27-50](file://pb_public/js/login.js#L27-L50)
- [api.js:52-55](file://pb_public/js/api.js#L52-L55)
- [pocketbase_client.py:208-217](file://FastAPI_services/src/pocketbase_client.py#L208-L217)

### Request Authentication and CORS
- Every protected FastAPI route requires `Depends(get_auth_context)`.
- CORS is configured to allow only origins derived from `POCKETBASE_URL`, plus loopback aliases and optional `CORS_ORIGINS`. Credentials are allowed so the browser can send the JWT.

```mermaid
flowchart TD
Origin["Browser origin"] --> Check["CORS policy check"]
Check --> Allowed{"Origin matches POCKETBASE_URL or CORS_ORIGINS?"}
Allowed --> |Yes| Headers["Allow Authorization header"]
Allowed --> |No| Block["Reject request"]
Headers --> Auth["get_auth_context validates JWT"]
```

**Diagram sources**
- [main.py:88-116](file://FastAPI_services/main.py#L88-L116)
- [deps.py:24-60](file://FastAPI_services/deps.py#L24-L60)

**Section sources**
- [main.py:88-116](file://FastAPI_services/main.py#L88-L116)

## Dependency Analysis
- `deps.get_auth_context` depends on `PocketBaseClient.authenticate_with_token`.
- Route handlers depend on `AuthContext` for user identity and company.
- `PocketBaseClient` depends on the PocketBase SDK and raises domain-specific errors (`AuthenticationError`, `PocketBaseClientError`).
- Browser `api.js` depends on PocketBase JS SDK and FastAPI endpoints; it attaches the JWT to every AI service request.

```mermaid
graph LR
deps["deps.get_auth_context"] --> pbc["PocketBaseClient"]
main["main routes"] --> deps
apijs["pb_public/js/api.js"] --> main
pbc --> sdk["PocketBase SDK"]
```

**Diagram sources**
- [deps.py:24-60](file://FastAPI_services/deps.py#L24-L60)
- [main.py:950-1153](file://FastAPI_services/main.py#L950-L1153)
- [api.js:94-131](file://pb_public/js/api.js#L94-L131)
- [pocketbase_client.py:43-137](file://FastAPI_services/src/pocketbase_client.py#L43-L137)

**Section sources**
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)
- [main.py:950-1153](file://FastAPI_services/main.py#L950-L1153)
- [api.js:94-131](file://pb_public/js/api.js#L94-L131)
- [pocketbase_client.py:43-137](file://FastAPI_services/src/pocketbase_client.py#L43-L137)

## Performance Considerations
- Token refresh happens once per request because each FastAPI request constructs a fresh `PocketBaseClient` and calls `authenticate_with_token`. This keeps state isolated per request but incurs one network round-trip to PocketBase.
- Chat history listing and session de-duplication occur in Python for `list_sessions`; this is acceptable for typical session counts but could be optimized if lists grow large.
- Embedding retrieval pre-filters by company/topic/user to reduce candidate sets before cosine similarity computation in Python.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- 401 Unauthorized: Missing or invalid `Authorization: Bearer <token>`. Ensure the browser sends `pb.authStore.token` and that the token is still valid.
- 403 Forbidden on collections: PocketBase API rules restrict access. For `documents` and `embeddings`, ensure the company-scoped rules are applied. For `chathistory`, ensure create rules require `@request.body.user = @request.auth.id`.
- Knowledge base visible but RAG fails: If documents exist but no embeddings are returned, verify the `embeddings` List rule is company-scoped.
- Partial assistant replies: If the client aborts streaming, the backend saves a partial assistant row to avoid losing progress.

**Section sources**
- [deps.py:24-60](file://FastAPI_services/deps.py#L24-L60)
- [pocketbase_client.py:846-896](file://FastAPI_services/src/pocketbase_client.py#L846-L896)
- [README.md:362-402](file://README.md#L362-L402)
- [main.py:1067-1074](file://FastAPI_services/main.py#L1067-L1074)

## Conclusion
Authentication relies on PocketBase JWTs validated by FastAPI through `authenticate_with_token`. Authorization combines PocketBase API rules with FastAPI’s `_require_company_access` to enforce multi-tenant isolation. Sessions are identified by stable `session_<uuid>` values and persisted per user. User profiles include a company field used for tenant scoping. For production, ensure strict CORS configuration, proper API rules, and careful handling of token lifetimes and error messages.

[No sources needed since this section summarizes without analyzing specific files]
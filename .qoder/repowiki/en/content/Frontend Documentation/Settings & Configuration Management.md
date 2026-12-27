# Settings & Configuration Management

<cite>
**Referenced Files in This Document**
- [settings.html](file://pb_public/settings.html)
- [settings.js](file://pb_public/js/settings.js)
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
This document explains the settings and configuration management interface for the DjamAI PocketBase App V1. It covers:
- The structure and behavior of the settings page
- User profile editing, password updates, and account controls
- OpenRouter API key management and activation
- Chat model and embedding model selection
- Local GGUF model registration, visibility toggles, and vision projector attachment
- Secure credential storage via a backend .env file
- Form validation, data sanitization, error handling, and user feedback

The implementation is split between a browser-side HTML/JavaScript UI and a FastAPI sidecar that persists configuration to a local `.env` file and exposes REST endpoints consumed by the frontend.

## Project Structure
The settings feature spans three primary files:
- `pb_public/settings.html`: Defines the settings page layout and form elements
- `pb_public/js/settings.js`: Implements client-side logic, validation, and calls to shared API helpers
- `pb_public/js/api.js`: Provides shared PocketBase and FastAPI wrappers used by all pages
- `FastAPI_services/main.py`: Exposes configuration endpoints and writes secrets safely into `.env`

```mermaid
graph TB
subgraph "Browser"
HTML["settings.html"]
JS["settings.js"]
API["api.js"]
end
subgraph "Backend"
FASTAPI["FastAPI main.py"]
ENV[".env (gitignored)"]
end
HTML --> JS
JS --> API
API --> FASTAPI
FASTAPI --> ENV
```

**Diagram sources**
- [settings.html:1-200](file://pb_public/settings.html#L1-L200)
- [settings.js:1-725](file://pb_public/js/settings.js#L1-L725)
- [api.js:1-838](file://pb_public/js/api.js#L1-L838)
- [main.py:1-1284](file://FastAPI_services/main.py#L1-L1284)

**Section sources**
- [settings.html:1-200](file://pb_public/settings.html#L1-L200)
- [settings.js:1-725](file://pb_public/js/settings.js#L1-L725)
- [api.js:1-838](file://pb_public/js/api.js#L1-L838)
- [main.py:1-1284](file://FastAPI_services/main.py#L1-L1284)

## Core Components
- Profile section: Full name, email, company, role, phone, and optional password update
- OpenRouter keys: Add, list, activate/deactivate, delete
- Online models: Toggle visibility in chat sidebar; set chat and embedding model IDs
- Local models: Upload GGUF, rename, enable/disable, attach/remove mmproj, delete
- Local embeddings: Search Hugging Face, add, enable/disable, delete
- Chats: Bulk delete all chats for the current user

These components are wired through forms in `settings.html`, handled by event listeners and state updates in `settings.js`, and persisted or validated by endpoints in `main.py`.

**Section sources**
- [settings.html:32-189](file://pb_public/settings.html#L32-L189)
- [settings.js:86-723](file://pb_public/js/settings.js#L86-L723)
- [main.py:548-947](file://FastAPI_services/main.py#L548-L947)

## Architecture Overview
The settings page uses a layered architecture:
- Presentation layer (`settings.html`) renders sections and inputs
- Client controller (`settings.js`) validates input, updates UI, and calls API helpers
- Shared transport (`api.js`) attaches authentication headers and routes requests to either PocketBase or the FastAPI sidecar
- Backend service (`main.py`) validates inputs, checks external catalogs, and persists configuration securely

```mermaid
sequenceDiagram
participant U as "User"
participant S as "settings.js"
participant A as "api.js"
participant F as "FastAPI main.py"
participant E as ".env"
U->>S : Submit "Add OpenRouter key"
S->>S : Validate name/key
S->>A : addOpenRouterKey(name, key)
A->>F : POST /settings/openrouter
F->>E : Write OPENROUTER_API_KEY
F-->>A : {keys}
A-->>S : {keys}
S->>S : Render key list + status
```

**Diagram sources**
- [settings.js:587-611](file://pb_public/js/settings.js#L587-L611)
- [api.js:390-396](file://pb_public/js/api.js#L390-L396)
- [main.py:558-574](file://FastAPI_services/main.py#L558-L574)

## Detailed Component Analysis

### Settings Page Layout and Sections
The settings page is organized into sections:
- Profile: Account fields and password update
- Models: OpenRouter keys, chat model, embedding model, installed local models, add local model, local embedding model search
- Chats: Delete all chats

Each section includes status containers for success/error messages and inline save indicators.

```mermaid
flowchart TD
Start(["Page Load"]) --> Profile["Load and fill profile"]
Profile --> Keys["Load OpenRouter keys and model settings"]
Keys --> LocalModels["Load local models and online toggle"]
LocalModels --> Embeddings["Load local embedding models"]
Embeddings --> Ready(["UI Ready"])
```

**Diagram sources**
- [settings.html:32-189](file://pb_public/settings.html#L32-L189)
- [settings.js:721-723](file://pb_public/js/settings.js#L721-L723)

**Section sources**
- [settings.html:32-189](file://pb_public/settings.html#L32-L189)

### User Profile Management
Profile editing supports:
- Required fields: full name and email
- Optional fields: company, role, phone
- Password change requires current password and matching new password confirmation
- On success, the button shows a temporary “Saved” state and clears password fields

Validation and persistence:
- Frontend trims inputs and enforces required fields
- If any password field is present, it requires old password and matching new password
- Updates call `App.updateProfile(fields)` which sends only changed fields and refreshes the auth store

```mermaid
flowchart TD
Enter(["Enter profile fields"]) --> Validate["Trim and validate required fields"]
Validate --> HasPassword{"Any password field?"}
HasPassword --> |No| BuildPayload["Build payload without password"]
HasPassword --> |Yes| CheckOld["Require current password"]
CheckOld --> MatchNew{"New password matches confirm?"}
MatchNew --> |No| ShowError["Show inline error"]
MatchNew --> |Yes| BuildWithPass["Build payload with old/new/confirm"]
BuildPayload --> Save["Call updateProfile()"]
BuildWithPass --> Save
Save --> Feedback["Update button state and show status"]
```

**Diagram sources**
- [settings.js:130-185](file://pb_public/js/settings.js#L130-L185)
- [api.js:751-784](file://pb_public/js/api.js#L751-L784)

**Section sources**
- [settings.html:32-85](file://pb_public/settings.html#L32-L85)
- [settings.js:86-185](file://pb_public/js/settings.js#L86-L185)
- [api.js:751-784](file://pb_public/js/api.js#L751-L784)

### OpenRouter API Key Management
Users can:
- Add a named key
- List keys (names and active flags only)
- Activate or deactivate a key
- Delete a key

Security considerations:
- The server never returns the secret value
- Adding a key writes it to `.env` and sets the active key
- Activation toggles the active flag and syncs the environment

```mermaid
sequenceDiagram
participant UI as "settings.js"
participant API as "api.js"
participant SVC as "FastAPI main.py"
participant ENV as ".env"
UI->>API : listOpenRouterKeys()
API->>SVC : GET /settings/openrouter
SVC-->>API : {keys}
API-->>UI : {keys}
UI->>API : setOpenRouterKeyActive(id, active)
API->>SVC : POST /settings/openrouter/{id}/active
SVC->>ENV : Update active key
SVC-->>API : {keys}
API-->>UI : {keys}
UI->>API : deleteOpenRouterKey(id)
API->>SVC : DELETE /settings/openrouter/{id}
SVC->>ENV : Remove key
SVC-->>API : {keys}
API-->>UI : {keys}
```

**Diagram sources**
- [settings.js:205-275](file://pb_public/js/settings.js#L205-L275)
- [api.js:386-460](file://pb_public/js/api.js#L386-L460)
- [main.py:548-807](file://FastAPI_services/main.py#L548-L807)

**Section sources**
- [settings.html:92-109](file://pb_public/settings.html#L92-L109)
- [settings.js:205-275](file://pb_public/js/settings.js#L205-L275)
- [api.js:386-460](file://pb_public/js/api.js#L386-L460)
- [main.py:548-807](file://FastAPI_services/main.py#L548-L807)

### Model Selection Interfaces
The settings page manages:
- Online model toggle for chat sidebar visibility
- Chat model ID saved as `OPENROUTER_MODEL`
- Embedding model ID saved as `OPENROUTER_EMBEDDING_MODEL`

Validation:
- Model IDs must contain a slash and no whitespace
- The server checks the active key against OpenRouter’s catalog before saving
- Errors surface inline under each form

```mermaid
flowchart TD
Input(["Enter model id"]) --> Validate["Strip and check format"]
Validate --> Valid{"Valid format?"}
Valid --> |No| Error["Show inline error"]
Valid --> |Yes| CheckCatalog["Check OpenRouter catalog"]
CheckCatalog --> Found{"Model listed?"}
Found --> |No| CatalogError["Return 400 with reason"]
Found --> |Yes| Persist["Write .env key"]
Persist --> Success["Return saved values"]
```

**Diagram sources**
- [settings.js:613-667](file://pb_public/js/settings.js#L613-L667)
- [main.py:577-674](file://FastAPI_services/main.py#L577-L674)

**Section sources**
- [settings.html:111-138](file://pb_public/settings.html#L111-L138)
- [settings.js:613-667](file://pb_public/js/settings.js#L613-L667)
- [api.js:406-454](file://pb_public/js/api.js#L406-L454)
- [main.py:577-674](file://FastAPI_services/main.py#L577-L674)

### Installed Local Models
Local models are GGUF files stored on the machine. Users can:
- Upload a GGUF file with a display name
- Rename a model
- Enable or disable visibility in chat
- Attach or remove a vision projector (mmproj)
- Delete a model

Behavior:
- Display name changes persist on blur
- Enabling/disabling toggles visibility immediately
- Vision projector upload accepts `.gguf` files
- Deletion removes both model entry and associated files

```mermaid
flowchart TD
Upload(["Upload GGUF"]) --> ValidateName["Validate display name and extension"]
ValidateName --> Save["Persist model entry"]
Save --> Render["Render row with actions"]
Render --> Rename["On blur: rename if changed"]
Render --> Toggle["On change: enable/disable"]
Render --> Mmproj["Attach/remove mmproj"]
Render --> Delete["Delete model and files"]
```

**Diagram sources**
- [settings.js:416-585](file://pb_public/js/settings.js#L416-L585)
- [main.py:835-947](file://FastAPI_services/main.py#L835-L947)

**Section sources**
- [settings.html:141-176](file://pb_public/settings.html#L141-L176)
- [settings.js:416-585](file://pb_public/js/settings.js#L416-L585)
- [api.js:470-499](file://pb_public/js/api.js#L470-L499)
- [main.py:835-947](file://FastAPI_services/main.py#L835-L947)

### Local Embedding Models
Users can:
- Search Hugging Face sentence-transformer models
- Add a model (downloaded lazily on first use)
- Enable or hide a model
- Delete a model

Validation:
- Search query must be at least two characters
- Adding a model calls the backend to register and return updated model lists

```mermaid
flowchart TD
Query(["Search query"]) --> Len{"Length >= 2?"}
Len --> |No| Hint["Show hint"]
Len --> |Yes| Search["GET /settings/local-embedding/search?q=..."]
Search --> Results["Render results with 'Add model'"]
Results --> Add["POST /settings/local-embedding"]
Add --> Updated["Render updated model list"]
```

**Diagram sources**
- [settings.js:351-401](file://pb_public/js/settings.js#L351-L401)
- [main.py:696-736](file://FastAPI_services/main.py#L696-L736)

**Section sources**
- [settings.html:162-175](file://pb_public/settings.html#L162-L175)
- [settings.js:351-401](file://pb_public/js/settings.js#L351-L401)
- [api.js:418-446](file://pb_public/js/api.js#L418-L446)
- [main.py:696-736](file://FastAPI_services/main.py#L696-L736)

### Chats Cleanup
Users can delete all chats for the current account. The action:
- Requires confirmation
- Calls `App.deleteAllChats()`
- Shows a count of deleted messages

```mermaid
sequenceDiagram
participant U as "User"
participant S as "settings.js"
participant A as "api.js"
participant PB as "PocketBase"
U->>S : Click "Delete all chats"
S->>U : Confirm dialog
U-->>S : Confirmed
S->>A : deleteAllChats()
A->>PB : Delete chathistory rows for user
PB-->>A : Count
A-->>S : Count
S->>S : Show status with count
```

**Diagram sources**
- [settings.js:187-203](file://pb_public/js/settings.js#L187-L203)
- [api.js:203-212](file://pb_public/js/api.js#L203-L212)

**Section sources**
- [settings.html:179-189](file://pb_public/settings.html#L179-L189)
- [settings.js:187-203](file://pb_public/js/settings.js#L187-L203)
- [api.js:203-212](file://pb_public/js/api.js#L203-L212)

## Dependency Analysis
Client-side dependencies:
- `settings.html` loads `vendor/pocketbase.umd.js`, `app-config.js`, `js/api.js`, and `js/settings.js`
- `settings.js` depends on `App` from `api.js` for PocketBase and FastAPI operations
- `api.js` initializes the PocketBase SDK and computes the AI service URL

Server-side dependencies:
- `main.py` imports authentication context, model catalog, OpenRouter clients, and local embedding utilities
- Endpoints write to `.env` using safe helpers that avoid multi-line values and preserve system prompt block placement

```mermaid
graph LR
HTML["settings.html"] --> SETTINGS["settings.js"]
SETTINGS --> API["api.js"]
API --> POCKETBASE["PocketBase SDK"]
API --> FASTAPI["FastAPI main.py"]
FASTAPI --> CATALOG["local_models_catalog"]
FASTAPI --> ORKEYS["openrouter_keys"]
FASTAPI --> ENV[".env"]
```

**Diagram sources**
- [settings.html:194-197](file://pb_public/settings.html#L194-L197)
- [api.js:1-25](file://pb_public/js/api.js#L1-L25)
- [main.py:1-62](file://FastAPI_services/main.py#L1-L62)

**Section sources**
- [settings.html:194-197](file://pb_public/settings.html#L194-L197)
- [api.js:1-25](file://pb_public/js/api.js#L1-L25)
- [main.py:1-62](file://FastAPI_services/main.py#L1-L62)

## Performance Considerations
- Inline status updates and button flashing provide immediate feedback without blocking the UI
- Model listing and key listing are lightweight reads; heavy operations like adding local models involve file I/O on the server
- Streaming chat is not part of settings but shares the same API transport; settings endpoints are synchronous and fast
- Avoid unnecessary re-renders by updating only affected DOM nodes and reusing render functions

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Profile save fails: Ensure full name and email are non-empty; if changing password, include current password and matching new password
- OpenRouter key errors: Verify the key is non-empty; activation and deletion require valid key IDs; server may reject invalid names or missing keys
- Model save errors: Model IDs must follow provider/model format and be listed in OpenRouter’s catalog; ensure an active key exists
- Local model upload errors: File must have a `.gguf` extension; display name cannot be empty
- Local embedding search errors: Query must be at least two characters; network failures to Hugging Face surface as gateway errors

**Section sources**
- [settings.js:130-185](file://pb_public/js/settings.js#L130-L185)
- [settings.js:587-611](file://pb_public/js/settings.js#L587-L611)
- [settings.js:613-667](file://pb_public/js/settings.js#L613-L667)
- [settings.js:689-719](file://pb_public/js/settings.js#L689-L719)
- [main.py:577-674](file://FastAPI_services/main.py#L577-L674)
- [main.py:696-736](file://FastAPI_services/main.py#L696-L736)

## Conclusion
The settings interface provides a comprehensive configuration experience for managing user profiles, OpenRouter credentials, online and local models, and knowledge base embeddings. Validation and error handling are implemented on both the client and server sides, ensuring robustness and clear user feedback. Credentials are stored securely in a gitignored `.env` file, and dynamic model switching is supported through catalog checks and environment updates.

[No sources needed since this section summarizes without analyzing specific files]
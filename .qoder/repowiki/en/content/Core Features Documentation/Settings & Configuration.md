# Settings & Configuration

<cite>
**Referenced Files in This Document**
- [main.py](file://FastAPI_services/main.py)
- [openrouter_keys.py](file://FastAPI_services/src/openrouter_keys.py)
- [local_models_catalog.py](file://FastAPI_services/src/local_models_catalog.py)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [env_load.py](file://FastAPI_services/src/env_load.py)
- [prompts.json](file://FastAPI_services/prompts.json)
- [models.json](file://Local_llm/models.json)
- [embedding_models.json](file://Local_llm/embedding_models.json)
- [settings.html](file://pb_public/settings.html)
- [settings.js](file://pb_public/js/settings.js)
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
This document explains how settings and configuration are managed across the application. It covers user profile storage, OpenRouter API key management, local and online model configuration, embedding provider selection, and custom prompts. It also documents the settings API endpoints, validation rules, environment variable handling, runtime updates, and the relationship between the frontend settings UI and backend storage. Practical examples show how to add models, configure embeddings, and customize system prompts.

## Project Structure
The settings subsystem spans three layers:
- Frontend UI: HTML form and JavaScript client for user interactions.
- FastAPI sidecar: REST endpoints that validate inputs, update persistent files, and coordinate with external services.
- Persistent stores: JSON catalogs for models and embeddings, a .env file for secrets, and prompts.json for prompt text.

```mermaid
graph TB
subgraph "Frontend"
UI["settings.html"]
JS["settings.js"]
APIJS["api.js"]
end
subgraph "FastAPI Sidecar"
MAIN["main.py"]
ORKEYS["openrouter_keys.py"]
LMCAT["local_models_catalog.py"]
LEMBED["local_embedding_client.py"]
ENVLOAD["env_load.py"]
PROMPTS["prompts.json"]
end
subgraph "Persistent Stores"
MODELSJSON["Local_llm/models.json"]
EMBEDJSON["Local_llm/embedding_models.json"]
DOTENV[".env"]
end
UI --> JS
JS --> APIJS
APIJS --> MAIN
MAIN --> ORKEYS
MAIN --> LMCAT
MAIN --> LEMBED
MAIN --> ENVLOAD
MAIN --> PROMPTS
ORKEYS --> DOTENV
LMCAT --> MODELSJSON
LEMBED --> EMBEDJSON
```

**Diagram sources**
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [local_models_catalog.py:1-120](file://FastAPI_services/src/local_models_catalog.py#L1-L120)
- [local_embedding_client.py:1-120](file://FastAPI_services/src/local_embedding_client.py#L1-L120)
- [env_load.py:1-20](file://FastAPI_services/src/env_load.py#L1-L20)
- [prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)
- [models.json:1-27](file://Local_llm/models.json#L1-L27)
- [embedding_models.json:1-15](file://Local_llm/embedding_models.json#L1-L15)
- [settings.html:1-200](file://pb_public/settings.html#L1-L200)
- [settings.js:1-725](file://pb_public/js/settings.js#L1-L725)
- [api.js:1-200](file://pb_public/js/api.js#L1-L200)

**Section sources**
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)
- [settings.html:1-200](file://pb_public/settings.html#L1-L200)
- [settings.js:1-725](file://pb_public/js/settings.js#L1-L725)
- [api.js:1-200](file://pb_public/js/api.js#L1-L200)

## Core Components
- Environment loading: Loads .env at startup and exposes helpers to read/write variables safely.
- OpenRouter key store: Manages named keys, activation, and writes the active key into .env.
- Local model catalog: Persists GGUF entries, visibility toggles, and mmproj attachments under Local_llm/.
- Embedding catalog: Lists supported Sentence Transformers models, enables/disables them, and downloads on first use.
- Prompts registry: Centralizes chat and OCR prompts from prompts.json.
- Settings API: Endpoints to manage keys, models, embeddings, and environment variables.

**Section sources**
- [env_load.py:1-20](file://FastAPI_services/src/env_load.py#L1-L20)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [local_embedding_client.py:1-200](file://FastAPI_services/src/local_embedding_client.py#L1-L200)
- [prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)
- [main.py:119-185](file://FastAPI_services/main.py#L119-L185)

## Architecture Overview
The frontend renders the Settings page and calls the FastAPI sidecar through api.js. The sidecar validates requests, persists configuration to JSON catalogs or .env, and coordinates with external APIs (OpenRouter, Hugging Face). On startup, the service syncs the active OpenRouter key into .env so downstream clients can read it from the process environment.

```mermaid
sequenceDiagram
participant User as "User"
participant UI as "settings.html + settings.js"
participant Client as "api.js"
participant API as "FastAPI main.py"
participant Store as "openrouter_keys.py / catalogs"
participant Env as ".env"
participant HF as "Hugging Face / OpenRouter"
User->>UI : Edit settings
UI->>Client : Call App.* methods
Client->>API : HTTP request with Bearer token
API->>Store : Validate and persist config
Store-->>API : Updated state
API->>Env : Write OPENROUTER_* variables
API->>HF : Optional validation (model listing)
HF-->>API : Validation result
API-->>Client : JSON response
Client-->>UI : Update UI state
```

**Diagram sources**
- [main.py:548-674](file://FastAPI_services/main.py#L548-L674)
- [openrouter_keys.py:118-183](file://FastAPI_services/src/openrouter_keys.py#L118-L183)
- [local_models_catalog.py:205-278](file://FastAPI_services/src/local_models_catalog.py#L205-L278)
- [local_embedding_client.py:102-147](file://FastAPI_services/src/local_embedding_client.py#L102-L147)
- [settings.js:587-667](file://pb_public/js/settings.js#L587-L667)
- [api.js:103-131](file://pb_public/js/api.js#L103-L131)

## Detailed Component Analysis

### Environment Variables and Secrets Handling
- Startup loads .env from the app root; missing files are ignored.
- Helpers write single-line values into .env and update the process environment immediately.
- Chat and embedding providers read their configuration from environment variables such as OPENROUTER_MODEL, OPENROUTER_EMBEDDING_MODEL, and LOCAL_EMBEDDING_MODEL.
- A helper enforces that required keys exist before calling external services.

```mermaid
flowchart TD
Start(["Service start"]) --> LoadEnv["Load .env if present"]
LoadEnv --> SyncKey["Sync active OpenRouter key into .env"]
SyncKey --> Ready(["Service ready"])
Ready --> ReadVars["Read OPENROUTER_* and LOCAL_EMBEDDING_MODEL"]
ReadVars --> UseProvider["Create provider client"]
```

**Diagram sources**
- [env_load.py:15-20](file://FastAPI_services/src/env_load.py#L15-L20)
- [main.py:71-78](file://FastAPI_services/main.py#L71-L78)
- [main.py:119-185](file://FastAPI_services/main.py#L119-L185)

**Section sources**
- [env_load.py:1-20](file://FastAPI_services/src/env_load.py#L1-L20)
- [main.py:119-185](file://FastAPI_services/main.py#L119-L185)

### OpenRouter API Key Management
- Keys are stored in a dedicated JSON file alongside the app root.
- Adding a key makes it active and writes it into .env.
- Listing returns only id, name, and active flag; the secret is never exposed.
- Activation toggles the active flag and rewrites .env accordingly.
- Deletion removes the entry and updates .env.

```mermaid
classDiagram
class OpenRouterKeys {
+public_keys() list
+add_key(name, api_key) list
+set_active(key_id, active) list
+delete_key(key_id) list
+sync_active_key_to_env() void
}
class EnvFile {
+write OPENROUTER_API_KEY
+clear OPENROUTER_API_KEY
}
OpenRouterKeys --> EnvFile : "writes active key"
```

**Diagram sources**
- [openrouter_keys.py:15-183](file://FastAPI_services/src/openrouter_keys.py#L15-L183)

**Section sources**
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [main.py:548-574](file://FastAPI_services/main.py#L548-L574)
- [main.py:783-807](file://FastAPI_services/main.py#L783-L807)

### Model Configuration and Runtime Selection
- Online Models visibility is controlled by an enabled flag in the local catalog.
- Local models are persisted with display names, filenames, enabled flags, and optional mmproj attachments.
- The settings endpoint returns both online and local model metadata; PATCH toggles visibility.
- Chat routes select the provider based on request parameters and validate availability.

```mermaid
flowchart TD
A["GET /settings/models"] --> B["Load catalog"]
B --> C{"online_enabled?"}
C --> |Yes| D["Include 'Online Models'"]
C --> |No| E["Skip 'Online Models'"]
D --> F["Return models"]
E --> F
F --> G["PATCH /settings/models/online"]
G --> H["Update catalog"]
```

**Diagram sources**
- [local_models_catalog.py:158-209](file://FastAPI_services/src/local_models_catalog.py#L158-L209)
- [main.py:810-832](file://FastAPI_services/main.py#L810-L832)

**Section sources**
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [main.py:810-947](file://FastAPI_services/main.py#L810-L947)

### Embedding Provider Selection and Management
- Local embeddings are managed via a catalog of Sentence Transformers models.
- Models can be added, enabled/disabled, and deleted; deletion removes downloaded folders when safe.
- The current model is resolved from environment or catalog defaults.
- Build and retrieve flows validate that existing knowledge bases use the same provider/model pair.

```mermaid
flowchart TD
S(["Start"]) --> Q["Query current model"]
Q --> R{"LOCAL_EMBEDDING_MODEL set and enabled?"}
R --> |Yes| U["Use configured model"]
R --> |No| V["Pick first enabled catalog model"]
V --> W["Fallback to default"]
U --> X["Create LocalEmbeddingClient"]
W --> X
X --> Y["Embed texts"]
```

**Diagram sources**
- [local_embedding_client.py:52-147](file://FastAPI_services/src/local_embedding_client.py#L52-L147)
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [main.py:677-693](file://FastAPI_services/main.py#L677-L693)

**Section sources**
- [local_embedding_client.py:1-200](file://FastAPI_services/src/local_embedding_client.py#L1-L200)
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [main.py:677-780](file://FastAPI_services/main.py#L677-L780)

### Custom Prompts Through prompts.json
- System chat and image OCR prompts are loaded from prompts.json.
- If prompts.json is unreadable or malformed, endpoints return an error.
- Missing keys fall back to safe defaults.

```mermaid
flowchart TD
P(["Load prompts.json"]) --> J{"Valid JSON object?"}
J --> |No| E["Return 500 with detail"]
J --> |Yes| K["Normalize values to strings"]
K --> L["Provide chat_system_prompt and image_ocr_prompt"]
```

**Diagram sources**
- [main.py:301-327](file://FastAPI_services/main.py#L301-L327)
- [prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)

**Section sources**
- [main.py:301-327](file://FastAPI_services/main.py#L301-L327)
- [prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)

### Settings API Endpoints
- OpenRouter keys: list, add, activate/deactivate, delete.
- OpenRouter model selection: get and save chat and embedding model ids after validating against OpenRouter’s model list.
- Local models: list, enable/disable, upload GGUF, attach/remove mmproj, delete.
- Local embeddings: list, search Hugging Face, add, toggle enabled, delete.
- Environment variables: written securely into .env and updated in-process.

```mermaid
sequenceDiagram
participant FE as "settings.js"
participant API as "main.py"
participant OR as "openrouter_keys.py"
participant CAT as "local_models_catalog.py"
participant EMB as "local_embedding_client.py"
FE->>API : GET /settings/openrouter
API->>OR : public_keys()
OR-->>API : keys[]
API-->>FE : {keys}
FE->>API : PUT /settings/openrouter/model
API->>API : Validate ids against OpenRouter
API->>API : _write_env_key(...)
API-->>FE : {model?, embedding_model?}
FE->>API : POST /settings/models/local
API->>CAT : add_local_model(...)
CAT-->>API : entry
API-->>FE : LocalModelSettings
FE->>API : PATCH /settings/local-embedding
API->>EMB : set_embedding_enabled(...)
EMB-->>API : models[]
API-->>FE : {model, models}
```

**Diagram sources**
- [main.py:548-674](file://FastAPI_services/main.py#L548-L674)
- [main.py:810-947](file://FastAPI_services/main.py#L810-L947)
- [main.py:688-780](file://FastAPI_services/main.py#L688-L780)

**Section sources**
- [main.py:548-674](file://FastAPI_services/main.py#L548-L674)
- [main.py:688-780](file://FastAPI_services/main.py#L688-L780)
- [main.py:810-947](file://FastAPI_services/main.py#L810-L947)

### Frontend Settings UI and Backend Storage Relationship
- The Settings page renders forms for profile, OpenRouter keys, chat model, embedding model, local models, and local embeddings.
- settings.js calls api.js helpers which send authenticated requests to the FastAPI sidecar.
- Responses update the UI inline and show status banners.
- Credentials are never echoed back; only identifiers and flags are returned.

```mermaid
flowchart TD
HTML["settings.html"] --> JS["settings.js"]
JS --> APIJS["api.js aiFetch"]
APIJS --> ENDPOINTS["FastAPI /settings/*"]
ENDPOINTS --> STORES["JSON catalogs + .env"]
STORES --> ENDPOINTS
ENDPOINTS --> APIJS
APIJS --> JS
JS --> HTML
```

**Diagram sources**
- [settings.html:1-200](file://pb_public/settings.html#L1-L200)
- [settings.js:1-725](file://pb_public/js/settings.js#L1-L725)
- [api.js:103-131](file://pb_public/js/api.js#L103-L131)
- [main.py:548-674](file://FastAPI_services/main.py#L548-L674)

**Section sources**
- [settings.html:1-200](file://pb_public/settings.html#L1-L200)
- [settings.js:1-725](file://pb_public/js/settings.js#L1-L725)
- [api.js:1-200](file://pb_public/js/api.js#L1-L200)

## Dependency Analysis
- main.py depends on openrouter_keys, local_models_catalog, local_embedding_client, env_load, and prompts.json.
- openrouter_keys writes to .env and maintains a separate keys JSON file.
- local_models_catalog reads/writes Local_llm/models.json and resolves GGUF/mmproj paths safely.
- local_embedding_client reads/writes Local_llm/embedding_models.json and manages cached Sentence Transformers models.
- Frontend settings.js relies on api.js for authenticated fetches to the FastAPI sidecar.

```mermaid
graph LR
MAIN["main.py"] --> ORK["openrouter_keys.py"]
MAIN --> LMC["local_models_catalog.py"]
MAIN --> LEC["local_embedding_client.py"]
MAIN --> ENV["env_load.py"]
MAIN --> PROM["prompts.json"]
ORK --> DOTENV[".env"]
LMC --> MJSON["Local_llm/models.json"]
LEC --> EJSON["Local_llm/embedding_models.json"]
FE["settings.js + api.js"] --> MAIN
```

**Diagram sources**
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [local_models_catalog.py:1-120](file://FastAPI_services/src/local_models_catalog.py#L1-L120)
- [local_embedding_client.py:1-120](file://FastAPI_services/src/local_embedding_client.py#L1-L120)
- [env_load.py:1-20](file://FastAPI_services/src/env_load.py#L1-L20)
- [prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)
- [settings.js:1-725](file://pb_public/js/settings.js#L1-L725)
- [api.js:1-200](file://pb_public/js/api.js#L1-L200)

**Section sources**
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [local_models_catalog.py:1-120](file://FastAPI_services/src/local_models_catalog.py#L1-L120)
- [local_embedding_client.py:1-120](file://FastAPI_services/src/local_embedding_client.py#L1-L120)
- [env_load.py:1-20](file://FastAPI_services/src/env_load.py#L1-L20)
- [prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)
- [settings.js:1-725](file://pb_public/js/settings.js#L1-L725)
- [api.js:1-200](file://pb_public/js/api.js#L1-L200)

## Performance Considerations
- Prompt loading is lightweight but should remain small and valid JSON to avoid parsing overhead.
- OpenRouter model validation performs a network call; cache results where appropriate in your deployment.
- Local embedding models are cached via an LRU cache; reuse instances to avoid repeated downloads.
- Catalog writes use atomic replace patterns to reduce corruption risk during concurrent updates.
- Streaming chat responses minimize memory usage by yielding deltas rather than buffering full replies.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- Missing OpenRouter key: The service requires OPENROUTER_API_KEY; add a key via Settings → Online models.
- Invalid model id: Saving a model id validates against OpenRouter’s model list; ensure the id exists and is accessible with the active key.
- Corrupt catalogs: If models.json or embedding_models.json is invalid, the service resets to defaults and logs warnings.
- File path safety: GGUF and mmproj filenames are sanitized; path traversal is rejected.
- Knowledge base conflicts: Building a knowledge base with a different embedding provider/model than existing chunks raises a conflict error.

**Section sources**
- [main.py:173-185](file://FastAPI_services/main.py#L173-L185)
- [main.py:581-631](file://FastAPI_services/main.py#L581-L631)
- [local_models_catalog.py:110-147](file://FastAPI_services/src/local_models_catalog.py#L110-L147)
- [local_embedding_client.py:102-147](file://FastAPI_services/src/local_embedding_client.py#L102-L147)
- [main.py:1224-1252](file://FastAPI_services/main.py#L1224-L1252)

## Conclusion
The settings subsystem centralizes configuration across environment variables, JSON catalogs, and prompts. The frontend provides a secure, user-friendly interface while the backend enforces validation, persistence, and safe credential handling. By following the documented endpoints and practices, you can reliably manage models, embeddings, and prompts for diverse use cases.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Practical Examples

- Add a new local model
  - Upload a .gguf file via the “Add a local model” form.
  - Backend saves the file under Local_llm/, creates a catalog entry, and returns the new model settings.
  - Reference: [main.py:835-861](file://FastAPI_services/main.py#L835-L861), [local_models_catalog.py:212-246](file://FastAPI_services/src/local_models_catalog.py#L212-L246)

- Configure OpenRouter chat and embedding models
  - Enter model ids in the Settings page; the backend validates them against OpenRouter and writes OPENROUTER_MODEL and OPENROUTER_EMBEDDING_MODEL into .env.
  - Reference: [main.py:645-674](file://FastAPI_services/main.py#L645-L674)

- Select a local embedding provider
  - Search Hugging Face for sentence-transformer models, add one, then toggle its enabled flag.
  - Reference: [main.py:696-780](file://FastAPI_services/main.py#L696-L780), [local_embedding_client.py:102-147](file://FastAPI_services/src/local_embedding_client.py#L102-L147)

- Customize system prompts
  - Edit prompts.json to change chat_system_prompt or image_ocr_prompt.
  - Reference: [prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6), [main.py:301-327](file://FastAPI_services/main.py#L301-L327)

- Manage OpenRouter keys securely
  - Add a key; it becomes active and is written into .env. Only id, name, and active flag are returned to the frontend.
  - Reference: [openrouter_keys.py:141-183](file://FastAPI_services/src/openrouter_keys.py#L141-L183), [main.py:548-574](file://FastAPI_services/main.py#L548-L574)

- Toggle Online Models visibility
  - Use the checkbox in Settings to enable or disable “Online Models”.
  - Reference: [main.py:822-832](file://FastAPI_services/main.py#L822-L832), [local_models_catalog.py:205-209](file://FastAPI_services/src/local_models_catalog.py#L205-L209)
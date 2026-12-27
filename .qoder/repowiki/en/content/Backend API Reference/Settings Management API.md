# Settings Management API

<cite>
**Referenced Files in This Document**
- [FastAPI_services/main.py](file://FastAPI_services/main.py)
- [FastAPI_services/src/openrouter_keys.py](file://FastAPI_services/src/openrouter_keys.py)
- [FastAPI_services/src/local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [FastAPI_services/src/local_models_catalog.py](file://FastAPI_services/src/local_models_catalog.py)
- [pb_public/js/settings.js](file://pb_public/js/settings.js)
- [pb_public/js/api.js](file://pb_public/js/api.js)
- [openrouter_keys.json](file://openrouter_keys.json)
- [Local_llm/models.json](file://Local_llm/models.json)
- [.env.example](file://.env.example)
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

This document describes the settings management endpoints that configure OpenRouter access and local embedding models for the PocketBase AI application. It covers:

- OpenRouter key lifecycle: add, list, activate, deactivate, and delete.
- OpenRouter model configuration: chat model and embedding model selection with validation against OpenRouter.
- Local embedding model lifecycle: search, add, enable or hide, and remove.
- Environment synchronization: how `.env` is updated without exposing secrets through the API.
- Security patterns: secret storage, public metadata only, input validation, and path safety.
- Programmatic usage, backup, restore, and environment migration guidance.

The settings UI lives in `pb_public/`, while the FastAPI service under `FastAPI_services/` owns the actual configuration logic.

## Project Structure

Settings-related behavior spans four layers:

| Layer | Responsibility | Key files |
|---|---|---|
| Browser UI | Forms, status banners, and client calls | `pb_public/js/settings.js`, `pb_public/js/api.js` |
| FastAPI routes | Request validation, persistence, and external checks | `FastAPI_services/main.py` |
| OpenRouter key store | Named keys, active flag, `.env` sync | `FastAPI_services/src/openrouter_keys.py`, `openrouter_keys.json` |
| Local embedding catalog | Default models, add/enable/delete, cached download | `FastAPI_services/src/local_embedding_client.py` |
| Local GGUF catalog | Chat model visibility and file safety | `FastAPI_services/src/local_models_catalog.py`, `Local_llm/models.json` |

```mermaid
graph TB
Browser["Browser Settings Page<br/>pb_public/js/settings.js"] --> ApiClient["pb_public/js/api.js"]
ApiClient --> FastApi["FastAPI Settings Routes<br/>FastAPI_services/main.py"]
FastApi --> KeyStore["OpenRouter Key Store<br/>src/openrouter_keys.py"]
FastApi --> EnvFile[".env File"]
FastApi --> EmbeddingCatalog["Local Embedding Catalog<br/>src/local_embedding_client.py"]
FastApi --> LocalCatalog["Local GGUF Catalog<br/>src/local_models_catalog.py"]
FastApi --> OpenRouter["OpenRouter Models API"]
FastApi --> HuggingFace["Hugging Face Models API"]
```

**Diagram sources**
- [FastAPI_services/main.py:548-807](file://FastAPI_services/main.py#L548-L807)
- [FastAPI_services/src/openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [FastAPI_services/src/local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [FastAPI_services/src/local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [pb_public/js/settings.js:205-725](file://pb_public/js/settings.js#L205-L725)
- [pb_public/js/api.js:406-446](file://pb_public/js/api.js#L406-L446)

**Section sources**
- [FastAPI_services/main.py:1-86](file://FastAPI_services/main.py#L1-L86)
- [pb_public/js/settings.js:1-725](file://pb_public/js/settings.js#L1-L725)
- [pb_public/js/api.js:406-446](file://pb_public/js/api.js#L406-L446)

## Core Components

### OpenRouter Key Management

The OpenRouter key system stores named keys in `openrouter_keys.json` and keeps exactly one active key synchronized into the `.env` variable `OPENROUTER_API_KEY`. The API never returns a stored key value; it returns only `id`, `name`, and `active`.

Key operations:

| Operation | Route | Method | Purpose |
|---|---|---|---|
| List keys | `/settings/openrouter` | GET | Returns names and active flags only |
| Add key | `/settings/openrouter` | POST | Adds a named key and makes it active |
| Activate or deactivate | `/settings/openrouter/{key_id}/active` | POST | Toggles the active flag |
| Delete key | `/settings/openrouter/{key_id}` | DELETE | Removes a key by id |

When a key is added or activated, `_apply_env` writes the active key into `.env` and updates the process environment. When no key is active, the `.env` line is cleared to an empty value.

```mermaid
sequenceDiagram
participant UI as "Settings UI"
participant API as "FastAPI /settings/openrouter"
participant Keys as "openrouter_keys.py"
participant Env as ".env"
UI->>API : "POST /settings/openrouter {name, api_key}"
API->>Keys : "add_key(name, api_key)"
Keys->>Env : "Write OPENROUTER_API_KEY"
Keys-->>API : "public_keys()"
API-->>UI : "{keys}"
```

**Diagram sources**
- [FastAPI_services/main.py:558-574](file://FastAPI_services/main.py#L558-L574)
- [FastAPI_services/src/openrouter_keys.py:141-159](file://FastAPI_services/src/openrouter_keys.py#L141-L159)
- [FastAPI_services/src/openrouter_keys.py:104-116](file://FastAPI_services/src/openrouter_keys.py#L104-L116)

**Section sources**
- [FastAPI_services/main.py:548-574](file://FastAPI_services/main.py#L548-L574)
- [FastAPI_services/main.py:783-807](file://FastAPI_services/main.py#L783-L807)
- [FastAPI_services/src/openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [openrouter_keys.json:1-9](file://openrouter_keys.json#L1-L9)

### OpenRouter Model Configuration

Two model identifiers are managed separately:

- `OPENROUTER_MODEL`: the default chat model.
- `OPENROUTER_EMBEDDING_MODEL`: the default online embedding model.

Both are validated before being written to `.env`. Validation requires:

1. A non-empty identifier.
2. A forward slash separating provider and model name.
3. No newline, carriage return, or leading/trailing whitespace.
4. Presence in the OpenRouter model list returned by `https://openrouter.ai/api/v1/models`.

Embedding model validation requests the same endpoint with `output_modalities=embeddings`.

| Operation | Route | Method | Behavior |
|---|---|---|---|
| Get configured models | `/settings/openrouter/model` | GET | Returns current `model` and `embedding_model` |
| Save chat or embedding model | `/settings/openrouter/model` | PUT | Validates against OpenRouter, then writes `.env` |

If neither field is sent, the request fails with a 400 error. If OpenRouter cannot be reached, the route returns a 502 gateway error. If the model is not listed, the route returns a 400 error naming the missing model.

```mermaid
flowchart TD
Start(["PUT /settings/openrouter/model"]) --> CheckFields{"model or embedding_model provided?"}
CheckFields --> |No| Error400["Return 400: Enter a model id or embedding model id."]
CheckFields --> |Yes| ValidateId["Validate format and strip whitespace"]
ValidateId --> CallOpenRouter["GET https://openrouter.ai/api/v1/models"]
CallOpenRouter --> Reachable{"Request succeeded?"}
Reachable --> |No| Error502["Return 502: Could not reach OpenRouter."]
Reachable --> |Yes| Listed{"Model present in response?"}
Listed --> |No| Error400Missing["Return 400: OpenRouter has no active model."]
Listed --> |Yes| WriteEnv["_write_env_key() updates .env and os.environ"]
WriteEnv --> ReturnSaved["Return saved fields"]
```

**Diagram sources**
- [FastAPI_services/main.py:645-674](file://FastAPI_services/main.py#L645-L674)
- [FastAPI_services/main.py:581-631](file://FastAPI_services/main.py#L581-L631)
- [FastAPI_services/main.py:130-159](file://FastAPI_services/main.py#L130-L159)

**Section sources**
- [FastAPI_services/main.py:577-674](file://FastAPI_services/main.py#L577-L674)
- [.env.example:21-27](file://.env.example#L21-L27)

### Local Embedding Model Management

Local embedding models are tracked in `Local_llm/embedding_models.json`. The built-in defaults are:

| Model ID | Label | Enabled by Default |
|---|---|---:|
| `intfloat/multilingual-e5-small` | Multilingual E5 Small | Yes |
| `TaylorAI/bge-micro-v2` | BGE Micro v2 (English) | Yes |

The active local embedding model is selected in this order:

1. `LOCAL_EMBEDDING_MODEL` if it exists in the catalog and is enabled.
2. The first enabled model in the catalog.
3. `DEFAULT_LOCAL_EMBEDDING_MODEL` as a fallback.

| Operation | Route | Method | Input | Response |
|---|---|---|---|---|
| Get current model and catalog | `/settings/local-embedding` | GET | None | `{ model, models }` |
| Search Hugging Face sentence-transformer models | `/settings/local-embedding/search?q=` | GET | Query string | `{ results }` |
| Add model | `/settings/local-embedding` | POST | `{ model }` | `{ model, models }` |
| Toggle enabled | `/settings/local-embedding` | PATCH | `{ model, enabled }` | `{ model, models }` |
| Remove model | `/settings/local-embedding?model=` | DELETE | Query parameter | `{ model, models }` |

Adding a model validates that the identifier contains a forward slash and does not contain newlines or spaces. Removing a model clears the LRU cache and deletes its downloaded directory when the folder is inside `Local_llm/`.

```mermaid
flowchart TD
Start(["PATCH /settings/local-embedding"]) --> LoadCatalog["Load Local_llm/embedding_models.json"]
LoadCatalog --> FindModel{"Model id found?"}
FindModel --> |No| NotFound["Return 404: Model not found."]
FindModel --> |Yes| UpdateFlag["Set enabled flag"]
UpdateFlag --> SaveCatalog["Save embedding_models.json"]
SaveCatalog --> ClearCache["Clear _load_model cache"]
ClearCache --> ReturnModels["Return current model and public models"]
```

**Diagram sources**
- [FastAPI_services/main.py:757-767](file://FastAPI_services/main.py#L757-L767)
- [FastAPI_services/src/local_embedding_client.py:121-147](file://FastAPI_services/src/local_embedding_client.py#L121-L147)

**Section sources**
- [FastAPI_services/main.py:677-780](file://FastAPI_services/main.py#L677-L780)
- [FastAPI_services/src/local_embedding_client.py:26-147](file://FastAPI_services/src/local_embedding_client.py#L26-L147)

### Local GGUF Chat Model Management

Local chat models are separate from embedding models. They live in `Local_llm/models.json` and control whether a GGUF file appears in the chat picker.

| Operation | Route | Method | Purpose |
|---|---|---|---|
| Get settings catalog | `/settings/models` | GET | Online toggle plus full local model list |
| Enable or disable online models | `/settings/models/online` | PATCH | Controls whether “Online Models” appears |
| Upload GGUF | `/settings/models/local` | POST | Saves file and adds catalog entry |
| Rename or toggle visibility | `/settings/models/local/{model_id}` | PATCH | Updates display name and enabled flag |
| Delete GGUF and catalog entry | `/settings/models/local/{model_id}` | DELETE | Removes file and record |
| Attach vision projector | `/settings/models/local/{model_id}/mmproj` | POST | Stores mmproj GGUF next to the model |
| Remove vision projector | `/settings/models/local/{model_id}/mmproj` | DELETE | Unlinks mmproj reference |

GGUF filenames are sanitized to match `[A-Za-z0-9._-]+\.gguf`. Path resolution rejects traversal outside `Local_llm/`.

**Section sources**
- [FastAPI_services/main.py:810-947](file://FastAPI_services/main.py#L810-L947)
- [FastAPI_services/src/local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [Local_llm/models.json:1-27](file://Local_llm/models.json#L1-L27)

## Architecture Overview

The settings flow separates three concerns:

1. **Public metadata**: names, ids, labels, and enabled flags.
2. **Secrets**: OpenRouter API keys remain in `openrouter_keys.json` and `.env`.
3. **Runtime configuration**: `.env` variables and JSON catalogs determine which models are used at runtime.

```mermaid
graph TB
subgraph "Browser"
SettingsPage["Settings Page<br/>pb_public/js/settings.js"]
ApiModule["api.js helpers"]
end
subgraph "FastAPI Service"
SettingsRoutes["Settings Routes<br/>main.py"]
KeyManager["OpenRouter Key Manager"]
EmbeddingManager["Local Embedding Manager"]
LocalModelManager["Local GGUF Manager"]
end
subgraph "Persistence"
EnvFile[".env"]
KeyJson["openrouter_keys.json"]
EmbeddingJson["Local_llm/embedding_models.json"]
LocalJson["Local_llm/models.json"]
end
subgraph "External APIs"
OpenRouterAPI["OpenRouter /models"]
HuggingFaceAPI["Hugging Face /models"]
end
SettingsPage --> ApiModule
ApiModule --> SettingsRoutes
SettingsRoutes --> KeyManager
SettingsRoutes --> EmbeddingManager
SettingsRoutes --> LocalModelManager
KeyManager --> EnvFile
KeyManager --> KeyJson
EmbeddingManager --> EmbeddingJson
LocalModelManager --> LocalJson
SettingsRoutes --> OpenRouterAPI
SettingsRoutes --> HuggingFaceAPI
```

**Diagram sources**
- [FastAPI_services/main.py:548-947](file://FastAPI_services/main.py#L548-L947)
- [FastAPI_services/src/openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [FastAPI_services/src/local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [FastAPI_services/src/local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)

## Detailed Component Analysis

### OpenRouter Key Lifecycle

The key lifecycle is intentionally strict:

- Adding a key requires a non-empty, single-line value.
- Adding a key deactivates all existing keys and activates the new one.
- Activating a key copies its value into `.env`.
- Deactivating all keys clears `.env`.
- Deleting a key removes it from `openrouter_keys.json` and re-applies the active-key rule.

```mermaid
classDiagram
class OpenRouterKeyStore {
+sync_active_key_to_env() void
+public_keys() list
+add_key(name, api_key) list
+set_active(key_id, active) list
+delete_key(key_id) list
-_load() list
-_save(items) void
-_apply_env(items) void
-_write_env_key(value) void
-_clear_env_key() void
}
class FastApiSettings {
+list_openrouter_keys() dict
+add_openrouter_key(body) dict
+set_openrouter_key_active(key_id, body) dict
+delete_openrouter_key(key_id) dict
}
FastApiSettings --> OpenRouterKeyStore : "uses"
```

**Diagram sources**
- [FastAPI_services/src/openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [FastAPI_services/main.py:548-807](file://FastAPI_services/main.py#L548-L807)

**Section sources**
- [FastAPI_services/src/openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [FastAPI_services/main.py:548-807](file://FastAPI_services/main.py#L548-L807)

### OpenRouter Model Validation Flow

Model saving performs two validations before touching `.env`:

1. Format validation ensures the identifier looks like `provider/model-name`.
2. Remote validation confirms the model is visible to the active OpenRouter key.

```mermaid
sequenceDiagram
participant UI as "Settings UI"
participant API as "FastAPI /settings/openrouter/model"
participant Validator as "_openrouter_model_is_listed"
participant OpenRouter as "OpenRouter API"
participant Env as ".env"
UI->>API : "PUT { model or embedding_model }"
API->>Validator : "Validate id and call remote list"
Validator->>OpenRouter : "GET /api/v1/models"
OpenRouter-->>Validator : "data array"
Validator-->>API : "Success or error"
API->>Env : "_write_env_key()"
API-->>UI : "saved fields"
```

**Diagram sources**
- [FastAPI_services/main.py:645-674](file://FastAPI_services/main.py#L645-L674)
- [FastAPI_services/main.py:591-631](file://FastAPI_services/main.py#L591-L631)

**Section sources**
- [FastAPI_services/main.py:581-674](file://FastAPI_services/main.py#L581-L674)

### Local Embedding Model Lifecycle

The embedding model lifecycle supports discovery, registration, toggling, and cleanup.

```mermaid
flowchart TD
Search["GET /settings/local-embedding/search?q="] --> HF["Hugging Face sentence-transformer search"]
HF --> Results["{ results }"]
Results --> Add["POST /settings/local-embedding { model }"]
Add --> Catalog["Add to Local_llm/embedding_models.json"]
Catalog --> Active["Select active model"]
Active --> Toggle["PATCH /settings/local-embedding { model, enabled }"]
Toggle --> Catalog
Catalog --> Remove["DELETE /settings/local-embedding?model="]
Remove --> Cleanup["Delete directory and clear cache"]
```

**Diagram sources**
- [FastAPI_services/main.py:696-780](file://FastAPI_services/main.py#L696-L780)
- [FastAPI_services/src/local_embedding_client.py:102-147](file://FastAPI_services/src/local_embedding_client.py#L102-L147)

**Section sources**
- [FastAPI_services/main.py:677-780](file://FastAPI_services/main.py#L677-L780)
- [FastAPI_services/src/local_embedding_client.py:52-147](file://FastAPI_services/src/local_embedding_client.py#L52-L147)

### Environment Variable Synchronization

Environment synchronization happens in three places:

| Trigger | Action |
|---|---|
| Process start | `lifespan` calls `sync_active_key_to_env()` |
| Add or activate key | `_apply_env` writes `OPENROUTER_API_KEY` |
| Save chat or embedding model | `_write_env_key` updates `OPENROUTER_MODEL` or `OPENROUTER_EMBEDDING_MODEL` |

The `.env` file is treated as application state, not source code. Secrets are never echoed back through the API. The active key is inserted before the chat system prompt block so that comments and prompts stay readable.

```mermaid
stateDiagram-v2
[*] --> Loaded
Loaded --> SyncActive : "Process lifespan"
SyncActive --> HasActiveKey : "Active key exists"
SyncActive --> EmptyKey : "No active key"
HasActiveKey --> WrittenEnv : "Write OPENROUTER_API_KEY"
EmptyKey --> ClearedEnv : "Write OPENROUTER_API_KEY=''"
WrittenEnv --> Ready
ClearedEnv --> Ready
Ready --> WrittenEnv : "Add or activate key"
Ready --> ClearedEnv : "Deactivate all keys"
```

**Diagram sources**
- [FastAPI_services/main.py:71-78](file://FastAPI_services/main.py#L71-L78)
- [FastAPI_services/src/openrouter_keys.py:104-120](file://FastAPI_services/src/openrouter_keys.py#L104-L120)
- [FastAPI_services/main.py:130-170](file://FastAPI_services/main.py#L130-L170)

**Section sources**
- [FastAPI_services/main.py:71-78](file://FastAPI_services/main.py#L71-L78)
- [FastAPI_services/main.py:119-170](file://FastAPI_services/main.py#L119-L170)
- [FastAPI_services/src/openrouter_keys.py:104-120](file://FastAPI_services/src/openrouter_keys.py#L104-L120)

### Security Considerations

| Concern | Implementation |
|---|---|
| Secret exposure | `public_keys()` returns only `id`, `name`, and `active`; `api_key` is excluded |
| Single-line secrets | API key and `.env` values reject newlines and carriage returns |
| Model identity validation | Chat and embedding models must contain a forward slash and pass OpenRouter listing |
| Path safety | GGUF filenames are sanitized and resolved under `Local_llm/` |
| External network calls | OpenRouter and Hugging Face calls use timeouts and return 502 on failure |
| CORS policy | Allowed origins are derived from `POCKETBASE_URL`, not wildcarded |
| Process isolation | `.env` is gitignored and rewritten only by trusted backend code |

**Section sources**
- [FastAPI_services/src/openrouter_keys.py:123-127](file://FastAPI_services/src/openrouter_keys.py#L123-L127)
- [FastAPI_services/main.py:130-170](file://FastAPI_services/main.py#L130-L170)
- [FastAPI_services/main.py:581-631](file://FastAPI_services/main.py#L581-L631)
- [FastAPI_services/src/local_models_catalog.py:110-147](file://FastAPI_services/src/local_models_catalog.py#L110-L147)
- [FastAPI_services/main.py:88-116](file://FastAPI_services/main.py#L88-L116)

### Programmatic Configuration Management

The browser helper functions show the intended programmatic shape:

| Client function | Route | Method |
|---|---|---|
| `getOpenRouterModel()` | `/settings/openrouter/model` | GET |
| `saveOpenRouterModel(model)` | `/settings/openrouter/model` | PUT |
| `getLocalEmbeddingModel()` | `/settings/local-embedding` | GET |
| `searchLocalEmbeddingModels(query)` | `/settings/local-embedding/search?q=` | GET |
| `addLocalEmbeddingModel(model)` | `/settings/local-embedding` | POST |
| `setLocalEmbeddingEnabled(model, enabled)` | `/settings/local-embedding` | PATCH |
| `deleteLocalEmbeddingModel(model)` | `/settings/local-embedding?model=` | DELETE |

Programmatic clients should:

1. Authenticate using the same session or JWT pattern expected by the FastAPI service.
2. Read current settings before mutating.
3. Treat 400 errors as user input problems.
4. Treat 404 errors as missing resources.
5. Treat 502 errors as transient external failures.
6. Retry failed OpenRouter or Hugging Face checks after network recovery.

**Section sources**
- [pb_public/js/api.js:406-446](file://pb_public/js/api.js#L406-L446)
- [pb_public/js/settings.js:205-725](file://pb_public/js/settings.js#L205-L725)

### Backup and Restore Procedures

#### OpenRouter Keys

Backup `openrouter_keys.json` and `.env`. Restore by copying both files back into place and restarting the FastAPI service so `sync_active_key_to_env()` rewrites the process environment.

#### Local Embedding Models

Backup:

- `Local_llm/embedding_models.json`
- Downloaded model directories under `Local_llm/`

Restore:

1. Copy `embedding_models.json`.
2. Copy downloaded model folders.
3. Restart the service so the LRU cache and model loader see the restored files.

#### Local GGUF Chat Models

Backup:

- `Local_llm/models.json`
- All referenced `.gguf` files
- Any attached mmproj files

Restore:

1. Copy `models.json`.
2. Copy GGUF and mmproj files.
3. Restart the service so the catalog is reloaded.

#### Environment Variables

Backup `.env`. Do not commit it. Use `.env.example` as a template and fill environment-specific values such as host, port, model ids, and secrets.

**Section sources**
- [FastAPI_services/src/openrouter_keys.py:15-24](file://FastAPI_services/src/openrouter_keys.py#L15-L24)
- [FastAPI_services/src/local_embedding_client.py:44-85](file://FastAPI_services/src/local_embedding_client.py#L44-L85)
- [FastAPI_services/src/local_models_catalog.py:33-107](file://FastAPI_services/src/local_models_catalog.py#L33-L107)
- [.env.example:1-30](file://.env.example#L1-L30)

### Migration Between Environments

Use this sequence when moving settings between development, staging, and production:

1. Stop the FastAPI service.
2. Back up `.env`, `openrouter_keys.json`, `Local_llm/models.json`, and `Local_llm/embedding_models.json`.
3. Copy secrets and model data to the target machine.
4. Adjust host, port, and URL values in `.env`.
5. Verify OpenRouter model ids still exist in the target account.
6. Start the service and confirm `sync_active_key_to_env()` succeeds.
7. Test `/settings/openrouter/model` save with a known model id.
8. Test `/settings/local-embedding` search and add.
9. Confirm local embedding directories exist after first use.
10. Confirm local GGUF files resolve under `Local_llm/`.

If a model id was removed from OpenRouter, the save operation will fail with a 400 error naming the missing model. Re-run the model list check before migrating large batches of settings.

**Section sources**
- [FastAPI_services/main.py:591-631](file://FastAPI_services/main.py#L591-L631)
- [FastAPI_services/main.py:696-736](file://FastAPI_services/main.py#L696-L736)
- [FastAPI_services/src/local_embedding_client.py:154-177](file://FastAPI_services/src/local_embedding_client.py#L154-L177)

## Dependency Analysis

```mermaid
graph LR
Main["FastAPI main.py"] --> Keys["openrouter_keys.py"]
Main --> Embedding["local_embedding_client.py"]
Main --> Catalog["local_models_catalog.py"]
Keys --> Env[".env"]
Keys --> KeyJson["openrouter_keys.json"]
Embedding --> EmbeddingJson["Local_llm/embedding_models.json"]
Catalog --> LocalJson["Local_llm/models.json"]
Main --> OpenRouter["OpenRouter API"]
Main --> HuggingFace["Hugging Face API"]
```

**Diagram sources**
- [FastAPI_services/main.py:548-947](file://FastAPI_services/main.py#L548-L947)
- [FastAPI_services/src/openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [FastAPI_services/src/local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [FastAPI_services/src/local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)

**Section sources**
- [FastAPI_services/main.py:548-947](file://FastAPI_services/main.py#L548-L947)
- [FastAPI_services/src/openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [FastAPI_services/src/local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [FastAPI_services/src/local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)

## Performance Considerations

- OpenRouter and Hugging Face calls use a 30-second timeout. Network failures return 502 rather than hanging the request.
- Local embedding models are loaded once per process through an LRU cache.
- First use of a local embedding model downloads and caches the model under `Local_llm/`.
- Saving settings writes small JSON or `.env` files; these are fast but should not be called in tight loops.
- Listing OpenRouter models triggers a network call every time a chat or embedding model is saved. Batch saves where possible.
- Local GGUF uploads read the entire file into memory before writing. Large GGUF files should be uploaded individually.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide

| Symptom | Likely Cause | Resolution |
|---|---|---|
| `OPENROUTER_API_KEY is not set` | No active key | Add a key or activate an existing one under Settings → Online models |
| `OpenRouter has no active model named X` | Model id missing or revoked | Check the OpenRouter dashboard and save a valid id |
| `Could not reach OpenRouter` | Network or DNS failure | Retry after network recovery; check proxy and firewall rules |
| `Enter a Hugging Face model id such as intfloat/multilingual-e5-small` | Invalid embedding id format | Use a provider/name format with a forward slash |
| `Model not found` | Missing local embedding id | Add the model first, then toggle or delete it |
| `Invalid GGUF filename` | Unsafe or unsupported extension | Use letters, numbers, dots, dashes, underscores, and `.gguf` |
| `Model path escapes Local_llm/` | Path traversal attempt | Use only allowed filenames under `Local_llm/` |
| `Corrupt models.json` | Bad JSON file | The catalog resets to defaults on load |
| `Local embeddings require sentence-transformers` | Missing Python dependency | Install requirements and restart the service |

**Section sources**
- [FastAPI_services/main.py:173-180](file://FastAPI_services/main.py#L173-L180)
- [FastAPI_services/main.py:591-631](file://FastAPI_services/main.py#L591-L631)
- [FastAPI_services/main.py:696-736](file://FastAPI_services/main.py#L696-L736)
- [FastAPI_services/src/local_models_catalog.py:110-128](file://FastAPI_services/src/local_models_catalog.py#L110-L128)
- [FastAPI_services/src/local_embedding_client.py:154-167](file://FastAPI_services/src/local_embedding_client.py#L154-L167)

## Conclusion

The settings management API separates public configuration from secrets. OpenRouter keys are stored securely and synchronized into `.env` only for the active key. Chat and embedding models are validated against OpenRouter before being persisted. Local embedding models are discovered through Hugging Face, registered in a JSON catalog, and downloaded lazily. Local GGUF chat models are protected by filename sanitization and path resolution.

For reliable operation, validate model ids before saving, keep `.env` out of version control, back up all JSON catalogs and downloaded model files, and restart the service after restoring secrets or model data.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Endpoint Summary

| Route | Method | Auth | Description |
|---|---|---|---|
| `/settings/openrouter` | GET | Required | List key names and active flags |
| `/settings/openrouter` | POST | Required | Add a named OpenRouter key |
| `/settings/openrouter/{key_id}/active` | POST | Required | Activate or deactivate a key |
| `/settings/openrouter/{key_id}` | DELETE | Required | Delete a key |
| `/settings/openrouter/model` | GET | Required | Get chat and embedding model ids |
| `/settings/openrouter/model` | PUT | Required | Save and validate chat or embedding model |
| `/settings/local-embedding` | GET | Required | Get current local embedding model and catalog |
| `/settings/local-embedding/search` | GET | Required | Search Hugging Face sentence-transformer models |
| `/settings/local-embedding` | POST | Required | Add a local embedding model |
| `/settings/local-embedding` | PATCH | Required | Toggle local embedding model enabled flag |
| `/settings/local-embedding` | DELETE | Required | Remove a local embedding model |
| `/settings/models` | GET | Required | Get online toggle and local GGUF catalog |
| `/settings/models/online` | PATCH | Required | Enable or disable online chat models |
| `/settings/models/local` | POST | Required | Upload a GGUF chat model |
| `/settings/models/local/{model_id}` | PATCH | Required | Rename or toggle local model visibility |
| `/settings/models/local/{model_id}` | DELETE | Required | Delete a local GGUF model |
| `/settings/models/local/{model_id}/mmproj` | POST | Required | Attach a vision projector |
| `/settings/models/local/{model_id}/mmproj` | DELETE | Required | Remove a vision projector |

**Section sources**
- [FastAPI_services/main.py:548-947](file://FastAPI_services/main.py#L548-L947)